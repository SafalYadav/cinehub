from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import (
    Reservation,
    ReservationSeat,
    Seat,
    Payment,
    Booking,
    BookingSeat,
)


def release_expired_reservations():
    """
    Release all expired reservations.
    """

    expired = Reservation.objects.filter(
        status="RESERVED",
        reserved_until__lt=timezone.now()
    )

    expired.update(
        status="CANCELLED"
    )


@transaction.atomic
def reserve_seats(user, show, seat_ids):
    """
    Reserve seats with duplicate booking protection.
    Uses select_for_update() to prevent race conditions.
    """
    # Remove expired reservations first
    release_expired_reservations()

    # Check for duplicate reservation attempt
    # Look for existing pending reservation for same user and show
    existing_reservation = Reservation.objects.filter(
        user=user,
        show=show,
        status="RESERVED",
        payment_status="PENDING",
        reserved_until__gt=timezone.now()
    ).first()

    if existing_reservation:
        # Check if seats are the same
        existing_seat_ids = list(
            existing_reservation.reserved_seats.values_list('seat_id', flat=True)
        )
        if set(existing_seat_ids) == set(map(int, seat_ids)):
            # Duplicate request - return existing reservation
            return existing_reservation

    reservation = Reservation.objects.create(
        user=user,
        show=show,
        status="RESERVED",
        payment_status="PENDING",
        reserved_until=timezone.now() + timedelta(minutes=2),
    )

    seats = Seat.objects.select_for_update().filter(
        id__in=seat_ids,
        screen=show.screen
    )

    if seats.count() != len(seat_ids):
        raise Exception("Invalid seat selection.")

    for seat in seats:

        # Check if seat is already reserved or booked via Reservation
        already_reserved = ReservationSeat.objects.filter(
            seat=seat,
            reservation__show=show,
            reservation__status__in=["RESERVED", "BOOKED"]
        ).exists()
        
        # Also check if seat is booked via Booking (permanent booking)
        already_booked = BookingSeat.objects.filter(
            seat=seat,
            booking__show=show,
            booking__status="CONFIRMED"
        ).exists()

        if already_reserved or already_booked:
            raise Exception(f"Seat {seat} is already reserved or booked.")

        ReservationSeat.objects.create(
            reservation=reservation,
            seat=seat
        )

    return reservation


@transaction.atomic
def confirm_booking(reservation):

    release_expired_reservations()

    reservation.refresh_from_db()

    if reservation.status != "RESERVED":
        raise Exception("Reservation is no longer valid.")

    if reservation.is_expired:
        reservation.status = "CANCELLED"
        reservation.save()
        raise Exception("Reservation expired.")

    reservation.status = "BOOKED"
    reservation.payment_status = "PAID"
    reservation.save()

    return reservation


@transaction.atomic
def cancel_reservation(reservation):
    """
    Cancel a reservation and release seats.
    """
    reservation.refresh_from_db()

    reservation.status = "CANCELLED"
    reservation.payment_status = "FAILED"
    reservation.save()

    return reservation


@transaction.atomic
def release_seats_for_payment_failure(reservation):
    """
    Release seats when payment fails.
    This is called from the payment webhook handler.
    """
    reservation.refresh_from_db()
    
    # Only release if not already booked
    if reservation.status == "RESERVED":
        reservation.status = "CANCELLED"
        reservation.payment_status = "FAILED"
        reservation.save()
    
    return reservation


@transaction.atomic
def release_seats_for_payment_cancellation(reservation):
    """
    Release seats when payment is cancelled.
    """
    reservation.refresh_from_db()
    
    # Only release if not already booked
    if reservation.status == "RESERVED":
        reservation.status = "CANCELLED"
        reservation.payment_status = "FAILED"
        reservation.save()
    
    return reservation