import os
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.core.files.storage import default_storage
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from .models import Booking
from .qr_service import QRCodeService


class TicketService:
    """
    Service for generating professional PDF tickets for movie bookings.
    """
    
    @staticmethod
    def get_ticket_path(booking):
        """
        Get the absolute file system path for a booking's ticket PDF.
        """
        filename = f"ticket_{booking.booking_id}.pdf"
        return os.path.join(str(settings.MEDIA_ROOT), 'tickets', filename)
    
    @staticmethod
    def get_ticket_url(booking):
        """
        Get the public URL for a booking's ticket PDF.
        """
        filename = f"ticket_{booking.booking_id}.pdf"
        return f"{settings.MEDIA_URL}tickets/{filename}"

    @staticmethod
    def generate_ticket_pdf(booking):
        """
        Generate a professional PDF ticket for a booking.
        
        Args:
            booking: Booking instance
        
        Returns:
            File path to the generated PDF
        """
        # Create tickets directory if it doesn't exist
        tickets_dir = os.path.join(str(settings.MEDIA_ROOT), 'tickets')
        os.makedirs(tickets_dir, exist_ok=True)
        
        # Generate PDF filename & path
        filepath = TicketService.get_ticket_path(booking)
        
        # Create PDF document
        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18
        )
        
        # Build the ticket content
        story = TicketService._build_ticket_content(booking)
        
        # Generate the PDF
        doc.build(story)
        
        return filepath
    
    @staticmethod
    def _build_ticket_content(booking):
        """Build the content for the PDF ticket."""
        story = []
        styles = getSampleStyleSheet()
        
        # Custom styles
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1a1a2e'),
            alignment=TA_CENTER,
            spaceAfter=20
        )
        
        subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=styles['Heading2'],
            fontSize=18,
            textColor=colors.HexColor('#16213e'),
            alignment=TA_CENTER,
            spaceAfter=15
        )
        
        normal_style = ParagraphStyle(
            'CustomNormal',
            parent=styles['Normal'],
            fontSize=12,
            textColor=colors.HexColor('#333333'),
            spaceAfter=10
        )
        
        # Header - CinemaHub branding
        header = Paragraph("🎬 CineHub Cinema", title_style)
        story.append(header)
        story.append(Spacer(1, 20))
        
        # Booking ID and Status
        booking_info = Paragraph(
            f"<b>Booking ID:</b> {booking.booking_id}<br/>"
            f"<b>Status:</b> {booking.status}",
            normal_style
        )
        story.append(booking_info)
        story.append(Spacer(1, 20))
        
        # Movie Information
        movie_section = Paragraph("🎥 Movie Information", subtitle_style)
        story.append(movie_section)
        
        movie_title = booking.movie.title if booking.movie else "N/A"
        duration_str = f"{booking.movie.duration} minutes" if booking.movie and booking.movie.duration else "N/A"
        rating_str = f"{booking.movie.average_rating}/10" if booking.movie and booking.movie.average_rating else "N/A"
        lang_str = booking.movie.language.name if (booking.movie and booking.movie.language) else "English"
        
        movie_data = [
            ['Movie Name:', movie_title],
            ['Duration:', duration_str],
            ['Rating:', rating_str],
            ['Language:', lang_str],
        ]
        
        movie_table = Table(movie_data, colWidths=[2*inch, 4*inch])
        movie_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#4f46e5')),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f8fafc')),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#e2e8f0')),
        ]))
        
        story.append(movie_table)
        story.append(Spacer(1, 20))
        
        # Show Information
        show_section = Paragraph("🎬 Show Details", subtitle_style)
        story.append(show_section)
        
        theatre_name = booking.theatre.name if booking.theatre else "Main Cinema"
        location_str = booking.theatre.location if booking.theatre else "Auditorium"
        screen_name = booking.screen.name if booking.screen else "Screen 1"
        show_time_str = booking.show.show_datetime.strftime('%Y-%m-%d %H:%M') if (booking.show and booking.show.show_datetime) else "N/A"
        
        show_data = [
            ['Theatre:', theatre_name],
            ['Location:', location_str],
            ['Screen:', screen_name],
            ['Show Time:', show_time_str],
        ]
        
        show_table = Table(show_data, colWidths=[2*inch, 4*inch])
        show_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#1e293b')),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f8fafc')),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#e2e8f0')),
        ]))
        
        story.append(show_table)
        story.append(Spacer(1, 20))
        
        # Seat Information
        seats_section = Paragraph("💺 Seat Information", subtitle_style)
        story.append(seats_section)
        
        booking_seats = list(booking.booking_seats.all())
        if booking_seats:
            seats_list = ", ".join([f"{bs.seat.row}{bs.seat.number}" for bs in booking_seats if bs.seat])
            first_price = booking_seats[0].price
        else:
            seats_list = "Standard"
            first_price = booking.show.price if booking.show else booking.total_amount
            
        seats_data = [
            ['Seats Booked:', seats_list],
            ['Total Seats:', str(booking.seat_count)],
            ['Price per Seat:', f"₹{first_price}"],
        ]
        
        seats_table = Table(seats_data, colWidths=[2*inch, 4*inch])
        seats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#7c3aed')),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f8fafc')),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#e2e8f0')),
        ]))
        
        story.append(seats_table)
        story.append(Spacer(1, 20))
        
        # Payment Information
        payment_section = Paragraph("💳 Payment Details", subtitle_style)
        story.append(payment_section)
        
        payment_status = booking.payment.status if booking.payment else 'CONFIRMED'
        created_str = booking.created_at.strftime('%Y-%m-%d %H:%M') if booking.created_at else 'N/A'
        
        payment_data = [
            ['Total Amount:', f"₹{booking.total_amount}"],
            ['Payment Status:', payment_status],
            ['Booking Date:', created_str],
        ]
        
        payment_table = Table(payment_data, colWidths=[2*inch, 4*inch])
        payment_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#059669')),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f8fafc')),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#e2e8f0')),
        ]))
        
        story.append(payment_table)
        story.append(Spacer(1, 30))
        
        # QR Code
        qr_section = Paragraph("📱 Scan for Verification", subtitle_style)
        story.append(qr_section)
        
        # Generate QR code
        qr_code_path = QRCodeService.generate_qr_code(booking.booking_id)
        
        if qr_code_path and os.path.exists(qr_code_path):
            qr_image = Image(qr_code_path, width=2*inch, height=2*inch)
            qr_image.hAlign = 'CENTER'
            story.append(qr_image)
            story.append(Spacer(1, 10))
        
        qr_instruction = Paragraph(
            "Scan this QR code at the theatre entrance for verification",
            ParagraphStyle('QRInstruction', parent=styles['Normal'], alignment=TA_CENTER, fontSize=10)
        )
        story.append(qr_instruction)
        story.append(Spacer(1, 30))
        
        # Footer
        footer = Paragraph(
            "Thank you for choosing CineHub! Enjoy your movie! 🍿",
            ParagraphStyle('Footer', parent=styles['Normal'], alignment=TA_CENTER, fontSize=14, textColor=colors.HexColor('#4f46e5'))
        )
        story.append(footer)
        
        # Terms and conditions
        terms = Paragraph(
            "<i>This ticket is non-transferable and non-refundable. "
            "Please arrive 15 minutes before showtime. "
            "Valid ID proof required for entry.</i>",
            ParagraphStyle('Terms', parent=styles['Normal'], alignment=TA_CENTER, fontSize=8, textColor=colors.gray)
        )
        story.append(terms)
        
        return story
    
    @staticmethod
    def generate_and_save_ticket(booking):
        """
        Generate and save ticket PDF for a booking.
        
        Args:
            booking: Booking instance
        
        Returns:
            URL to the generated ticket PDF
        """
        filepath = TicketService.get_ticket_path(booking)
        
        if not os.path.exists(filepath):
            TicketService.generate_ticket_pdf(booking)
        
        return TicketService.get_ticket_url(booking)