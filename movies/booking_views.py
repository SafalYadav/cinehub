from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .models import (
    Reservation,
    ReservationSeat,
    Seat,
    Show,
    BookingSeat,
)

from .services import (
    reserve_seats,
    confirm_booking,
    cancel_reservation,
    release_expired_reservations,
)


@login_required
def seat_selection(request, show_id):

    release_expired_reservations()

    show = get_object_or_404(Show, id=show_id)

    seats = Seat.objects.filter(
        screen=show.screen
    ).order_by(
        "row",
        "number"
    )

    # Check seats from both Reservation (BOOKED status) and Booking (confirmed bookings)
    # This ensures permanently booked seats are never available
    booked_reservation_seats = ReservationSeat.objects.filter(
        reservation__show=show,
        reservation__status="BOOKED"
    ).values_list(
        "seat_id",
        flat=True
    )
    
    # Also check BookingSeat for confirmed bookings
    booked_booking_seats = BookingSeat.objects.filter(
        booking__show=show,
        booking__status="CONFIRMED"
    ).values_list(
        "seat_id",
        flat=True
    )
    
    # Combine both sets of booked seats
    booked = set(list(booked_reservation_seats)) | set(list(booked_booking_seats))

    reserved = ReservationSeat.objects.filter(
        reservation__show=show,
        reservation__status="RESERVED"
    ).values_list(
        "seat_id",
        flat=True
    )

    return render(
        request,
        "movies/seat_selection.html",
        {
            "show": show,
            "seats": seats,
            "booked": list(booked),
            "reserved": list(reserved),
        },
    )


@login_required
def reserve(request, show_id):

    if request.method != "POST":
        return redirect("seat_selection", show_id=show_id)

    show = get_object_or_404(Show, id=show_id)

    seat_ids = request.POST.getlist("seats")

    if not seat_ids:
        messages.error(
            request,
            "Please select at least one seat."
        )
        return redirect(
            "seat_selection",
            show_id=show.id
        )

    try:

        reservation = reserve_seats(
            request.user,
            show,
            seat_ids
        )

        return redirect(
            "payment_page",
            reservation.id
        )

    except Exception as e:

        messages.error(
            request,
            str(e)
        )

        return redirect(
            "seat_selection",
            show.id
        )


@login_required
def payment_page(request, reservation_id):
    reservation = get_object_or_404(
        Reservation,
        id=reservation_id,
        user=request.user
    )
    total_amount = reservation.show.price * reservation.reserved_seats.count()
    return render(
        request,
        "movies/payment.html",
        {
            "reservation": reservation,
            "total_amount": total_amount,
        }
    )

@login_required
def confirm_reservation(request, reservation_id):

    reservation = get_object_or_404(
        Reservation,
        id=reservation_id,
        user=request.user
    )

    try:

        confirm_booking(reservation)

        messages.success(
            request,
            "Booking successful."
        )

    except Exception as e:

        messages.error(
            request,
            str(e)
        )

    return redirect("movie_list")


@login_required
def cancel_booking(request, reservation_id):

    reservation = get_object_or_404(
        Reservation,
        id=reservation_id,
        user=request.user
    )

    cancel_reservation(reservation)

    messages.success(
        request,
        "Reservation cancelled."
    )

    return redirect("movie_list")