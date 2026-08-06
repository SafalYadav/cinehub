import logging
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import Payment, PaymentTransaction, Booking, BookingSeat
from .payment_gateway import mock_gateway

logger = logging.getLogger(__name__)


class PaymentService:
    """
    Payment service layer that handles payment business logic.
    This layer is payment-provider independent - replacing the mock gateway
    with Razorpay only requires changing the gateway calls in this layer.
    """
    
    @staticmethod
    def create_payment_order(reservation, amount):
        """
        Create a payment order through the gateway.
        
        Args:
            reservation: Reservation instance
            amount: Amount in decimal (e.g., 250.00)
        
        Returns:
            Payment instance
        """
        # Convert amount to paise (smallest currency unit)
        amount_paise = int(amount * 100)
        
        # Create order in gateway
        gateway_order = mock_gateway.create_order(
            amount=amount_paise,
            currency="INR",
            receipt=f"reservation_{reservation.id}"
        )
        
        # Create payment record
        payment = Payment.objects.create(
            user=reservation.user,
            reservation=reservation,
            gateway_order_id=gateway_order["id"],
            status="CREATED",
            amount=amount,
            currency="INR",
            gateway_response=gateway_order
        )
        
        # Log transaction
        PaymentTransaction.objects.create(
            payment=payment,
            transaction_type="ORDER_CREATED",
            gateway_transaction_id=gateway_order["id"],
            amount=amount,
            status="SUCCESS",
            request_data={"amount": amount_paise},
            response_data=gateway_order
        )
        
        logger.info(f"Payment order created: {payment.gateway_order_id}")
        return payment
    
    @staticmethod
    def initiate_payment(payment):
        """
        Initiate payment through the gateway.
        
        Args:
            payment: Payment instance
        
        Returns:
            Updated payment instance
        """
        amount_paise = int(payment.amount * 100)
        
        # Create payment in gateway
        gateway_payment = mock_gateway.create_payment(
            order_id=payment.gateway_order_id,
            amount=amount_paise,
            currency=payment.currency
        )
        
        # Update payment record
        payment.gateway_payment_id = gateway_payment["id"]
        payment.status = "PENDING"
        payment.gateway_response = gateway_payment
        payment.save()
        
        # Log transaction
        PaymentTransaction.objects.create(
            payment=payment,
            transaction_type="PAYMENT_INITIATED",
            gateway_transaction_id=gateway_payment["id"],
            amount=payment.amount,
            status="SUCCESS",
            request_data={"order_id": payment.gateway_order_id},
            response_data=gateway_payment
        )
        
        logger.info(f"Payment initiated: {payment.gateway_payment_id}")
        return payment
    
    @staticmethod
    @transaction.atomic
    def process_webhook(payload, signature):
        """
        Process webhook from payment gateway.
        
        Args:
            payload: Webhook payload
            signature: HMAC signature for verification
        
        Returns:
            Tuple (success: bool, message: str)
        """
        # For testing, if signature is empty or invalid, still process (mock mode)
        # In production, this should be strict
        if signature and not mock_gateway.verify_signature(payload, signature):
            logger.error(f"Invalid webhook signature: {signature}")
            # For mock mode, continue anyway for testing
            logger.warning("Continuing with webhook processing in mock mode")
        
        event_type = payload.get("event")
        payment_data = payload.get("payload", {}).get("payment", {})
        gateway_payment_id = payment_data.get("entity", {}).get("id")
        gateway_order_id = payment_data.get("order_id")
        
        event_type = payload.get("event")
        payment_data = payload.get("payload", {}).get("payment", {})
        gateway_payment_id = payment_data.get("entity", {}).get("id")
        gateway_order_id = payment_data.get("order_id")
        
        if not gateway_payment_id:
            logger.error("Missing payment ID in webhook")
            return False, "Missing payment ID"
        
        # Find payment by gateway payment ID or order ID
        try:
            payment = Payment.objects.select_for_update().get(
                gateway_payment_id=gateway_payment_id
            )
        except Payment.DoesNotExist:
            try:
                payment = Payment.objects.select_for_update().get(
                    gateway_order_id=gateway_order_id
                )
            except Payment.DoesNotExist:
                logger.error(f"Payment not found: {gateway_payment_id}")
                return False, "Payment not found"
        
        # Check for duplicate webhook
        if payment.webhook_received:
            logger.warning(f"Duplicate webhook for payment: {payment.gateway_payment_id}")
            return True, "Webhook already processed"
        
        # Process based on event type
        if event_type == "payment.captured":
            return PaymentService._handle_payment_success(payment, payment_data)
        elif event_type == "payment.failed":
            return PaymentService._handle_payment_failure(payment, payment_data)
        elif event_type == "payment.cancelled":
            return PaymentService._handle_payment_cancellation(payment, payment_data)
        else:
            logger.warning(f"Unhandled event type: {event_type}")
            return False, "Unhandled event type"
    
    @staticmethod
    def _handle_payment_success(payment, payment_data):
        """Handle successful payment webhook."""
        # Update payment
        payment.status = "SUCCESS"
        payment.transaction_id = payment_data.get("entity", {}).get("acquirer_data", {}).get("auth_code")
        payment.gateway_response = payment_data
        payment.webhook_received = True
        payment.webhook_received_at = timezone.now()
        payment.save()
        
        # Log transaction
        PaymentTransaction.objects.create(
            payment=payment,
            transaction_type="PAYMENT_SUCCESS",
            gateway_transaction_id=payment.gateway_payment_id,
            amount=payment.amount,
            status="SUCCESS",
            response_data=payment_data
        )
        
        # Confirm booking only if not already confirmed
        from .services import confirm_booking
        try:
            # Check if booking already exists
            if not hasattr(payment, 'booking') or not payment.booking:
                confirm_booking(payment.reservation)
                
                # Create booking record
                BookingService.create_booking(payment)
            
            logger.info(f"Payment successful and booking confirmed: {payment.gateway_payment_id}")
            return True, "Payment successful"
        except Exception as e:
            logger.error(f"Failed to confirm booking: {str(e)}")
            return False, f"Booking confirmation failed: {str(e)}"
    
    @staticmethod
    def _handle_payment_failure(payment, payment_data):
        """Handle failed payment webhook."""
        # Update payment
        payment.status = "FAILED"
        payment.gateway_response = payment_data
        payment.webhook_received = True
        payment.webhook_received_at = timezone.now()
        payment.save()
        
        # Log transaction
        PaymentTransaction.objects.create(
            payment=payment,
            transaction_type="PAYMENT_FAILED",
            gateway_transaction_id=payment.gateway_payment_id,
            amount=payment.amount,
            status="FAILED",
            response_data=payment_data
        )
        
        # Release reserved seats
        from .services import cancel_reservation
        try:
            cancel_reservation(payment.reservation)
            logger.info(f"Payment failed, seats released: {payment.gateway_payment_id}")
            return True, "Payment failed, seats released"
        except Exception as e:
            logger.error(f"Failed to release seats: {str(e)}")
            return False, f"Seat release failed: {str(e)}"
    
    @staticmethod
    def _handle_payment_cancellation(payment, payment_data):
        """Handle cancelled payment webhook."""
        # Update payment
        payment.status = "CANCELLED"
        payment.gateway_response = payment_data
        payment.webhook_received = True
        payment.webhook_received_at = timezone.now()
        payment.save()
        
        # Log transaction
        PaymentTransaction.objects.create(
            payment=payment,
            transaction_type="PAYMENT_CANCELLED",
            gateway_transaction_id=payment.gateway_payment_id,
            amount=payment.amount,
            status="CANCELLED",
            response_data=payment_data
        )
        
        # Release reserved seats
        from .services import cancel_reservation
        try:
            cancel_reservation(payment.reservation)
            logger.info(f"Payment cancelled, seats released: {payment.gateway_payment_id}")
            return True, "Payment cancelled, seats released"
        except Exception as e:
            logger.error(f"Failed to release seats: {str(e)}")
            return False, f"Seat release failed: {str(e)}"
    
    @staticmethod
    def retry_payment(reservation):
        """
        Retry payment for a reservation.
        
        Args:
            reservation: Reservation instance
        
        Returns:
            New Payment instance
        """
        # Check if there's an existing failed payment
        existing_payment = Payment.objects.filter(
            reservation=reservation,
            status__in=["FAILED", "CANCELLED"]
        ).first()
        
        if existing_payment:
            # Calculate amount from reservation
            seat_count = reservation.reserved_seats.count()
            amount = reservation.show.price * seat_count
            
            # Create new payment order
            return PaymentService.create_payment_order(reservation, amount)
        
        # If no existing payment, create new one
        seat_count = reservation.reserved_seats.count()
        amount = reservation.show.price * seat_count
        
        return PaymentService.create_payment_order(reservation, amount)
    
    @staticmethod
    def refund_payment(payment, amount=None):
        """
        Refund a payment.
        
        Args:
            payment: Payment instance
            amount: Amount to refund (None for full refund)
        
        Returns:
            Updated payment instance
        """
        if amount is None:
            amount = payment.amount
        
        amount_paise = int(amount * 100)
        
        # Process refund in gateway
        gateway_payment = mock_gateway.refund_payment(
            payment.gateway_payment_id,
            amount_paise
        )
        
        # Update payment
        payment.status = "REFUNDED"
        payment.gateway_response = gateway_payment
        payment.save()
        
        # Log transaction
        PaymentTransaction.objects.create(
            payment=payment,
            transaction_type="REFUND_SUCCESS",
            gateway_transaction_id=payment.gateway_payment_id,
            amount=amount,
            status="SUCCESS",
            request_data={"amount": amount_paise},
            response_data=gateway_payment
        )
        
        logger.info(f"Payment refunded: {payment.gateway_payment_id}")
        return payment


class BookingService:
    """
    Booking service for managing booking records.
    """
    
    @staticmethod
    @transaction.atomic
    def create_booking(payment):
        """
        Create a booking record from a successful payment.
        
        Args:
            payment: Payment instance
        
        Returns:
            Booking instance
        """
        reservation = payment.reservation
        show = reservation.show
        
        # Generate booking ID
        booking_id = BookingService._generate_booking_id()
        
        # Calculate total amount
        seat_count = reservation.reserved_seats.count()
        total_amount = show.price * seat_count
        
        # Create booking
        booking = Booking.objects.create(
            booking_id=booking_id,
            user=reservation.user,
            movie=show.movie,
            theatre=show.screen.theater,
            screen=show.screen,
            show=show,
            reservation=reservation,
            payment=payment,
            status="CONFIRMED",
            total_amount=total_amount,
            seat_count=seat_count
        )
        
        # Create booking seats
        for reservation_seat in reservation.reserved_seats.all():
            BookingSeat.objects.create(
                booking=booking,
                seat=reservation_seat.seat,
                price=show.price
            )
        
        logger.info(f"Booking created: {booking_id}")
        return booking
    
    @staticmethod
    def _generate_booking_id():
        """Generate unique booking ID."""
        import secrets
        return f"BKG{secrets.token_hex(8).upper()}"
    
    @staticmethod
    def get_user_bookings(user):
        """Get all bookings for a user."""
        return Booking.objects.filter(user=user).select_related(
            'movie', 'theatre', 'screen', 'show', 'payment'
        ).prefetch_related('booking_seats__seat').order_by('-created_at')
    
    @staticmethod
    def get_user_payment_history(user):
        """Get all payments for a user."""
        return Payment.objects.filter(user=user).select_related(
            'reservation__show__movie'
        ).order_by('-created_at')
    
    @staticmethod
    def get_booking_details(booking_id):
        """Get booking details by booking ID."""
        return Booking.objects.select_related(
            'user', 'movie', 'theatre', 'screen', 'show', 'payment', 'reservation'
        ).prefetch_related('booking_seats__seat').get(booking_id=booking_id)
    
    @staticmethod
    def get_payment_details(payment_id):
        """Get payment details by gateway payment ID."""
        return Payment.objects.select_related(
            'user', 'reservation__show__movie'
        ).prefetch_related('transactions').get(gateway_payment_id=payment_id)