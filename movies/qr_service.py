import os
from django.conf import settings
import qrcode
from qrcode.image.pil import PilImage


class QRCodeService:
    """
    Service for generating QR codes for booking verification.
    """
    
    @staticmethod
    def generate_qr_code(booking_id, size=300):
        """
        Generate a QR code for a booking.
        
        Args:
            booking_id: Booking ID
            size: Size of the QR code in pixels
        
        Returns:
            File path to the generated QR code image
        """
        # Create QR codes directory if it doesn't exist
        qr_dir = os.path.join(settings.MEDIA_ROOT, 'qrcodes')
        os.makedirs(qr_dir, exist_ok=True)
        
        # Generate QR code filename
        filename = f"qr_{booking_id}.png"
        filepath = os.path.join(qr_dir, filename)
        
        # Check if QR code already exists
        if os.path.exists(filepath):
            return filepath
        
        # Create QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        
        # Add booking data to QR code
        qr.add_data(f"BOOKING:{booking_id}")
        qr.make(fit=True)
        
        # Create QR code image
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Save QR code
        img.save(filepath)
        
        return filepath
    
    @staticmethod
    def get_qr_code_url(booking_id):
        """Get the URL for a booking's QR code."""
        filename = f"qr_{booking_id}.png"
        return f"{settings.MEDIA_URL}qrcodes/{filename}"
    
    @staticmethod
    def verify_booking_qr(qr_data):
        """
        Verify a booking from QR code data.
        
        Args:
            qr_data: Data extracted from QR code
        
        Returns:
            Booking instance if valid, None otherwise
        """
        from .models import Booking
        
        try:
            # Extract booking ID from QR data
            if qr_data.startswith("BOOKING:"):
                booking_id = qr_data.split(":")[1]
                return Booking.objects.select_related(
                    'user', 'movie', 'theatre', 'screen', 'show', 'payment'
                ).prefetch_related('booking_seats__seat').get(booking_id=booking_id)
        except (IndexError, Booking.DoesNotExist):
            return None
        
        return None