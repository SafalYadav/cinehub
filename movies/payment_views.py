import json
import os
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse, FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.conf import settings
from .models import Payment, Booking, Reservation
from .payment_service import PaymentService, BookingService
from .payment_gateway import mock_gateway
from .ticket_service import TicketService

@login_required
@require_POST
def create_payment_order(request):
    """
    Create a payment order for a reservation.
    API endpoint for frontend to initiate payment.
    """
    try:
        data = json.loads(request.body)
        reservation_id = data.get('reservation_id')
        
        if not reservation_id:
            return JsonResponse({'success': False, 'error': 'Missing reservation_id'}, status=400)
        
        from .models import Reservation
        reservation = get_object_or_404(
            Reservation,
            id=reservation_id,
            user=request.user,
            status="RESERVED"
        )
        
        # Check if reservation is expired
        if reservation.is_expired:
            return JsonResponse({'success': False, 'error': 'Reservation expired'}, status=400)
        
        # Check if payment already exists
        existing_payment = Payment.objects.filter(
            reservation=reservation,
            status__in=["CREATED", "PENDING"]
        ).first()
        
        if existing_payment:
            # Return existing payment
            return JsonResponse({
                'success': True,
                'order_id': existing_payment.gateway_order_id,
                'payment_id': existing_payment.gateway_payment_id,
                'amount': float(existing_payment.amount),
                'currency': existing_payment.currency
            })
        
        # Calculate amount
        seat_count = reservation.reserved_seats.count()
        amount = reservation.show.price * seat_count
        
        # Create payment order
        payment = PaymentService.create_payment_order(reservation, amount)
        
        # Initiate payment
        payment = PaymentService.initiate_payment(payment)
        
        return JsonResponse({
            'success': True,
            'order_id': payment.gateway_order_id,
            'payment_id': payment.gateway_payment_id,
            'amount': float(payment.amount),
            'currency': payment.currency
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@csrf_exempt
@require_POST
def payment_webhook(request):
    """
    Webhook endpoint for payment gateway notifications.
    This endpoint verifies the signature and processes the payment.
    """
    try:
        payload = json.loads(request.body)
        signature = request.headers.get('X-Webhook-Signature', '')
        
        if not signature:
            return JsonResponse({'success': False, 'error': 'Missing signature'}, status=400)
        
        # Process webhook
        success, message = PaymentService.process_webhook(payload, signature)
        
        if success:
            return JsonResponse({'success': True, 'message': message})
        else:
            return JsonResponse({'success': False, 'error': message}, status=400)
            
    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def payment_success(request, reservation_id):
    """
    Payment success page (after client-side payment completion).
    Note: Actual booking confirmation happens via webhook.
    """
    reservation = get_object_or_404(
        Reservation,
        id=reservation_id,
        user=request.user
    )
    
    # Check payment status
    payment = Payment.objects.filter(reservation=reservation).first()
    
    if payment and payment.status == "SUCCESS":
        messages.success(request, "Payment successful! Your booking is confirmed.")
        return redirect('booking_history')
    elif payment and payment.status == "PENDING":
        messages.info(request, "Payment is being processed. Please wait for confirmation.")
        return redirect('booking_history')
    else:
        messages.error(request, "Payment failed or was cancelled.")
        return redirect('movie_list')


@login_required
def payment_failure(request, reservation_id):
    """
    Payment failure page.
    """
    reservation = get_object_or_404(
        Reservation,
        id=reservation_id,
        user=request.user
    )
    
    messages.error(request, "Payment failed. Please try again.")
    return redirect('payment_page', reservation_id=reservation_id)


@login_required
@require_POST
def retry_payment(request):
    """
    Retry payment for a failed/cancelled reservation.
    """
    try:
        data = json.loads(request.body)
        reservation_id = data.get('reservation_id')
        
        if not reservation_id:
            return JsonResponse({'success': False, 'error': 'Missing reservation_id'}, status=400)
        
        from .models import Reservation
        reservation = get_object_or_404(
            Reservation,
            id=reservation_id,
            user=request.user
        )
        
        # Retry payment
        payment = PaymentService.retry_payment(reservation)
        
        # Initiate payment
        payment = PaymentService.initiate_payment(payment)
        
        return JsonResponse({
            'success': True,
            'order_id': payment.gateway_order_id,
            'payment_id': payment.gateway_payment_id,
            'amount': float(payment.amount),
            'currency': payment.currency
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
def booking_history(request):
    """
    Show user's booking history.
    """
    bookings = BookingService.get_user_bookings(request.user)
    
    return render(
        request,
        'movies/booking_history.html',
        {'bookings': bookings}
    )


@login_required
def payment_history(request):
    """
    Show user's payment history.
    """
    payments = BookingService.get_user_payment_history(request.user)
    
    return render(
        request,
        'movies/payment_history.html',
        {'payments': payments}
    )


@login_required
def booking_details(request, booking_id):
    """
    Show detailed booking information.
    """
    try:
        booking = BookingService.get_booking_details(booking_id)
        
        # Check if user owns this booking
        if booking.user != request.user:
            messages.error(request, "You don't have permission to view this booking.")
            return redirect('booking_history')
        
        return render(
            request,
            'movies/booking_details.html',
            {'booking': booking}
        )
        
    except Booking.DoesNotExist:
        messages.error(request, "Booking not found.")
        return redirect('booking_history')


@login_required
def payment_details(request, payment_id):
    """
    Show detailed payment information.
    """
    try:
        payment = BookingService.get_payment_details(payment_id)
        
        # Check if user owns this payment
        if payment.user != request.user:
            messages.error(request, "You don't have permission to view this payment.")
            return redirect('payment_history')
        
        return render(
            request,
            'movies/payment_details.html',
            {'payment': payment}
        )
        
    except Payment.DoesNotExist:
        messages.error(request, "Payment not found.")
        return redirect('payment_history')


@login_required
def download_ticket(request, booking_id):
    """
    Download ticket PDF for a booking.
    """
    try:
        booking = BookingService.get_booking_details(booking_id)
        
        # Check if user owns this booking or is staff
        if booking.user != request.user and not request.user.is_staff:
            messages.error(request, "You don't have permission to download this ticket.")
            return redirect('booking_history')
        
        # Ensure ticket exists
        ticket_path = TicketService.get_ticket_path(booking)
        if not os.path.exists(ticket_path):
            TicketService.generate_ticket_pdf(booking)
        
        if os.path.exists(ticket_path):
            return FileResponse(
                open(ticket_path, 'rb'),
                content_type='application/pdf',
                as_attachment=True,
                filename=f"ticket_{booking.booking_id}.pdf"
            )
        else:
            messages.error(request, "Ticket not found.")
            return redirect('booking_details', booking_id=booking_id)
            
    except Booking.DoesNotExist:
        messages.error(request, "Booking not found.")
        return redirect('booking_history')
    except Exception as e:
        messages.error(request, f"Error downloading ticket: {str(e)}")
        return redirect('booking_details', booking_id=booking_id)


# ============================================================================
# ADMIN/DEVELOPER ENDPOINTS FOR SIMULATION
# ============================================================================

@require_POST
def simulate_payment_success(request):
    """
    Simulate successful payment (for testing).
    """
    try:
        data = json.loads(request.body)
        payment_id = data.get('payment_id')
        
        if not payment_id:
            return JsonResponse({'success': False, 'error': 'Missing payment_id'}, status=400)
        
        payment = get_object_or_404(Payment, gateway_payment_id=payment_id)
        
        # Process payment in gateway
        mock_gateway.process_payment(payment_id, success=True)
        
        # Generate and send webhook
        webhook_payload, signature = mock_gateway.generate_webhook_payload(payment_id, "payment.captured")
        
        # Process webhook
        success, message = PaymentService.process_webhook(
            webhook_payload,
            signature
        )
        
        if success:
            return JsonResponse({'success': True, 'message': message})
        else:
            return JsonResponse({'success': False, 'error': message}, status=400)
            
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def simulate_payment_failure(request):
    """
    Simulate failed payment (for testing).
    """
    try:
        data = json.loads(request.body)
        payment_id = data.get('payment_id')
        
        if not payment_id:
            return JsonResponse({'success': False, 'error': 'Missing payment_id'}, status=400)
        
        payment = get_object_or_404(Payment, gateway_payment_id=payment_id)
        
        # Process payment in gateway
        mock_gateway.process_payment(payment_id, success=False)
        
        # Generate and send webhook
        webhook_payload, signature = mock_gateway.generate_webhook_payload(payment_id, "payment.failed")
        
        # Process webhook
        success, message = PaymentService.process_webhook(
            webhook_payload,
            signature
        )
        
        if success:
            return JsonResponse({'success': True, 'message': message})
        else:
            return JsonResponse({'success': False, 'error': message}, status=400)
            
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def simulate_payment_cancellation(request):
    """
    Simulate cancelled payment (for testing).
    """
    try:
        data = json.loads(request.body)
        payment_id = data.get('payment_id')
        
        if not payment_id:
            return JsonResponse({'success': False, 'error': 'Missing payment_id'}, status=400)
        
        payment = get_object_or_404(Payment, gateway_payment_id=payment_id)
        
        # Cancel payment in gateway
        mock_gateway.cancel_payment(payment_id)
        
        # Generate and send webhook
        webhook_payload, signature = mock_gateway.generate_webhook_payload(payment_id, "payment.cancelled")
        
        # Process webhook
        success, message = PaymentService.process_webhook(
            webhook_payload,
            signature
        )
        
        if success:
            return JsonResponse({'success': True, 'message': message})
        else:
            return JsonResponse({'success': False, 'error': message}, status=400)
            
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def simulate_refund(request):
    """
    Simulate refund (for testing).
    """
    try:
        data = json.loads(request.body)
        payment_id = data.get('payment_id')
        amount = data.get('amount')  # Optional, if not provided full refund
        
        if not payment_id:
            return JsonResponse({'success': False, 'error': 'Missing payment_id'}, status=400)
        
        payment = get_object_or_404(Payment, gateway_payment_id=payment_id)
        
        # Process refund
        refund_amount = Decimal(amount) if amount else None
        PaymentService.refund_payment(payment, refund_amount)
        
        return JsonResponse({'success': True, 'message': 'Refund processed'})
            
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@require_POST
def simulate_duplicate_webhook(request):
    """
    Simulate duplicate webhook (for testing idempotency).
    """
    try:
        data = json.loads(request.body)
        payment_id = data.get('payment_id')
        
        if not payment_id:
            return JsonResponse({'success': False, 'error': 'Missing payment_id'}, status=400)
        
        payment = get_object_or_404(Payment, gateway_payment_id=payment_id)
        
        # Generate webhook
        webhook_payload, signature = mock_gateway.generate_webhook_payload(payment_id, "payment.captured")
        
        # Process webhook twice
        success1, message1 = PaymentService.process_webhook(
            webhook_payload,
            signature
        )
        
        success2, message2 = PaymentService.process_webhook(
            webhook_payload,
            signature
        )
        
        return JsonResponse({
            'success': True,
            'first_call': {'success': success1, 'message': message1},
            'second_call': {'success': success2, 'message': message2}
        })
            
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)