import os
import logging
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

# Try to import Celery, but handle gracefully if not available
try:
    from config import celery_app
    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    celery_app = None

logger = logging.getLogger(__name__)


# Only define Celery tasks if Celery is available
if CELERY_AVAILABLE:
    @celery_app.task(
        bind=True,
        max_retries=3,
        default_retry_delay=60,
        autoretry_for=(Exception,)
    )
    def send_booking_confirmation_email(self, booking_id):
        """
        Send booking confirmation email with PDF ticket attachment.
        This task runs asynchronously using Celery.
        
        Args:
            booking_id: ID of the booking
        """
        from django.conf import settings
        from .models import Booking
        from .ticket_service import TicketService
        
        try:
            # Get booking with all related data
            booking = Booking.objects.select_related(
                'user', 'movie', 'theatre', 'screen', 'show', 'payment'
            ).prefetch_related('booking_seats__seat').get(id=booking_id)
            
            # Generate ticket PDF
            ticket_url = TicketService.generate_and_save_ticket(booking)
            ticket_path = ticket_url.replace(settings.MEDIA_URL, settings.MEDIA_ROOT)
            
            # Prepare email content
            subject = f"🎬 Booking Confirmed - {booking.movie.title}"
            
            # Render HTML email template
            html_content = render_to_string('movies/emails/booking_confirmation.html', {
                'booking': booking,
                'ticket_url': ticket_url,
            })
            
            # Plain text version
            text_content = render_to_string('movies/emails/booking_confirmation.txt', {
                'booking': booking,
                'ticket_url': ticket_url,
            })
            
            # Create email
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[booking.user.email],
            )
            
            email.attach_alternative(html_content, "text/html")
            
            # Attach PDF ticket
            if ticket_path and os.path.exists(ticket_path):
                email.attach_file(
                    ticket_path,
                    f"ticket_{booking.booking_id}.pdf",
                    'application/pdf'
                )
            
            # Send email
            email.send()
            
            logger.info(f"Booking confirmation email sent to {booking.user.email} for booking {booking.booking_id}")
            return {'success': True, 'message': 'Email sent successfully'}
            
        except Exception as e:
            logger.error(f"Failed to send booking confirmation email for booking {booking_id}: {str(e)}")
            # Retry will be handled by Celery
            raise
    
    @celery_app.task(
        bind=True,
        max_retries=3,
        default_retry_delay=60,
        autoretry_for=(Exception,)
    )
    def send_payment_failed_email(self, payment_id):
        """
        Send payment failure notification email.
        
        Args:
            payment_id: ID of the payment
        """
        from django.conf import settings
        from .models import Payment
        
        try:
            payment = Payment.objects.select_related(
                'user', 'reservation__show__movie'
            ).get(id=payment_id)
            
            subject = f"💳 Payment Failed - {payment.reservation.show.movie.title}"
            
            html_content = render_to_string('movies/emails/payment_failed.html', {
                'payment': payment,
            })
            
            text_content = render_to_string('movies/emails/payment_failed.txt', {
                'payment': payment,
            })
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[payment.user.email],
            )
            
            email.attach_alternative(html_content, "text/html")
            email.send()
            
            logger.info(f"Payment failed email sent to {payment.user.email} for payment {payment.gateway_order_id}")
            return {'success': True, 'message': 'Email sent successfully'}
            
        except Exception as e:
            logger.error(f"Failed to send payment failed email for payment {payment_id}: {str(e)}")
            raise
    
    @celery_app.task(
        bind=True,
        max_retries=3,
        default_retry_delay=60,
        autoretry_for=(Exception,)
    )
    def send_refund_confirmation_email(self, payment_id):
        """
        Send refund confirmation email.
        
        Args:
            payment_id: ID of the payment
        """
        from django.conf import settings
        from .models import Payment
        
        try:
            payment = Payment.objects.select_related(
                'user', 'reservation__show__movie'
            ).get(id=payment_id)
            
            subject = f"💰 Refund Processed - {payment.reservation.show.movie.title}"
            
            html_content = render_to_string('movies/emails/refund_confirmation.html', {
                'payment': payment,
            })
            
            text_content = render_to_string('movies/emails/refund_confirmation.txt', {
                'payment': payment,
            })
            
            email = EmailMultiAlternatives(
                subject=subject,
                body=text_content,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[payment.user.email],
            )
            
            email.attach_alternative(html_content, "text/html")
            email.send()
            
            logger.info(f"Refund confirmation email sent to {payment.user.email} for payment {payment.gateway_order_id}")
            return {'success': True, 'message': 'Email sent successfully'}
            
        except Exception as e:
            logger.error(f"Failed to send refund confirmation email for payment {payment_id}: {str(e)}")
            raise


class EmailService:
    """
    Service class for triggering email tasks.
    Handles both synchronous (test mode) and asynchronous (production) email sending.
    """
    
    @staticmethod
    def _is_test_mode():
        """Check if running in test mode."""
        # Check if test settings are being used
        from django.conf import settings
        if hasattr(settings, 'CELERY_TASK_ALWAYS_EAGER') and settings.CELERY_TASK_ALWAYS_EAGER:
            return True
        # Check if test command is in sys.argv
        import sys
        if 'test' in sys.argv:
            return True
        return False
    
    @staticmethod
    def send_booking_confirmation(booking):
        """
        Trigger booking confirmation email.
        Synchronous in test mode, asynchronous in production.
        
        Args:
            booking: Booking instance
        """
        if not CELERY_AVAILABLE or EmailService._is_test_mode():
            # Execute synchronously (test mode or Celery not available)
            _send_booking_confirmation_sync(booking.id)
        else:
            # Execute asynchronously via Celery
            send_booking_confirmation_email.delay(booking.id)
    
    @staticmethod
    def send_payment_failure(payment):
        """
        Trigger payment failure email.
        Synchronous in test mode, asynchronous in production.
        
        Args:
            payment: Payment instance
        """
        if not CELERY_AVAILABLE or EmailService._is_test_mode():
            # Execute synchronously (test mode or Celery not available)
            _send_payment_failed_sync(payment.id)
        else:
            # Execute asynchronously via Celery
            send_payment_failed_email.delay(payment.id)
    
    @staticmethod
    def send_refund_confirmation(payment):
        """
        Trigger refund confirmation email.
        Synchronous in test mode, asynchronous in production.
        
        Args:
            payment: Payment instance
        """
        if not CELERY_AVAILABLE or EmailService._is_test_mode():
            # Execute synchronously (test mode or Celery not available)
            _send_refund_confirmation_sync(payment.id)
        else:
            # Execute asynchronously via Celery
            send_refund_confirmation_email.delay(payment.id)


# Synchronous fallback functions for test mode
def _send_booking_confirmation_sync(booking_id):
    """Synchronous version of booking confirmation email for test mode."""
    from django.conf import settings
    from .models import Booking
    from .ticket_service import TicketService
    
    try:
        booking = Booking.objects.select_related(
            'user', 'movie', 'theatre', 'screen', 'show', 'payment'
        ).prefetch_related('booking_seats__seat').get(id=booking_id)
        
        # Skip ticket generation in test mode if disabled
        if getattr(settings, 'TICKET_GENERATION_ENABLED', True):
            ticket_url = TicketService.generate_and_save_ticket(booking)
        else:
            ticket_url = None
        
        subject = f"🎬 Booking Confirmed - {booking.movie.title}"
        
        html_content = render_to_string('movies/emails/booking_confirmation.html', {
            'booking': booking,
            'ticket_url': ticket_url,
        })
        
        text_content = render_to_string('movies/emails/booking_confirmation.txt', {
            'booking': booking,
            'ticket_url': ticket_url,
        })
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[booking.user.email],
        )
        
        email.attach_alternative(html_content, "text/html")
        
        if ticket_url:
            ticket_path = ticket_url.replace(settings.MEDIA_URL, settings.MEDIA_ROOT)
            if ticket_path and os.path.exists(ticket_path):
                email.attach_file(
                    ticket_path,
                    f"ticket_{booking.booking_id}.pdf",
                    'application/pdf'
                )
        
        email.send()
        logger.info(f"Booking confirmation email sent (sync) to {booking.user.email} for booking {booking.booking_id}")
        
    except Exception as e:
        logger.error(f"Failed to send booking confirmation email (sync) for booking {booking_id}: {str(e)}")


def _send_payment_failed_sync(payment_id):
    """Synchronous version of payment failure email for test mode."""
    from django.conf import settings
    from .models import Payment
    
    try:
        payment = Payment.objects.select_related(
            'user', 'reservation__show__movie'
        ).get(id=payment_id)
        
        subject = f"💳 Payment Failed - {payment.reservation.show.movie.title}"
        
        html_content = render_to_string('movies/emails/payment_failed.html', {
            'payment': payment,
        })
        
        text_content = render_to_string('movies/emails/payment_failed.txt', {
            'payment': payment,
        })
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[payment.user.email],
        )
        
        email.attach_alternative(html_content, "text/html")
        email.send()
        
        logger.info(f"Payment failed email sent (sync) to {payment.user.email} for payment {payment.gateway_order_id}")
        
    except Exception as e:
        logger.error(f"Failed to send payment failed email (sync) for payment {payment_id}: {str(e)}")


def _send_refund_confirmation_sync(payment_id):
    """Synchronous version of refund confirmation email for test mode."""
    from django.conf import settings
    from .models import Payment
    
    try:
        payment = Payment.objects.select_related(
            'user', 'reservation__show__movie'
        ).get(id=payment_id)
        
        subject = f"💰 Refund Processed - {payment.reservation.show.movie.title}"
        
        html_content = render_to_string('movies/emails/refund_confirmation.html', {
            'payment': payment,
        })
        
        text_content = render_to_string('movies/emails/refund_confirmation.txt', {
            'payment': payment,
        })
        
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_content,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[payment.user.email],
        )
        
        email.attach_alternative(html_content, "text/html")
        email.send()
        
        logger.info(f"Refund confirmation email sent (sync) to {payment.user.email} for payment {payment.gateway_order_id}")
        
    except Exception as e:
        logger.error(f"Failed to send refund confirmation email (sync) for payment {payment_id}: {str(e)}")