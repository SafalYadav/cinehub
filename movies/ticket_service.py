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
    def generate_ticket_pdf(booking):
        """
        Generate a professional PDF ticket for a booking.
        
        Args:
            booking: Booking instance
        
        Returns:
            File path to the generated PDF
        """
        # Create tickets directory if it doesn't exist
        tickets_dir = os.path.join(settings.MEDIA_ROOT, 'tickets')
        os.makedirs(tickets_dir, exist_ok=True)
        
        # Generate PDF filename
        filename = f"ticket_{booking.booking_id}.pdf"
        filepath = os.path.join(tickets_dir, filename)
        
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
        
        movie_data = [
            ['Movie Name:', booking.movie.title],
            ['Duration:', f"{booking.movie.duration} minutes"],
            ['Rating:', f"{booking.movie.average_rating}/10"],
            ['Language:', booking.movie.language.name],
        ]
        
        movie_table = Table(movie_data, colWidths=[2*inch, 4*inch])
        movie_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e94560')),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f5f5f5')),
            ('GRID', (0, 0), (-1, -1), 1, colors.gray),
        ]))
        
        story.append(movie_table)
        story.append(Spacer(1, 20))
        
        # Show Information
        show_section = Paragraph("🎬 Show Details", subtitle_style)
        story.append(show_section)
        
        show_data = [
            ['Theatre:', booking.theatre.name],
            ['Location:', booking.theatre.location],
            ['Screen:', booking.screen.name],
            ['Show Time:', booking.show.show_datetime.strftime('%Y-%m-%d %H:%M')],
        ]
        
        show_table = Table(show_data, colWidths=[2*inch, 4*inch])
        show_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#0f3460')),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f5f5f5')),
            ('GRID', (0, 0), (-1, -1), 1, colors.gray),
        ]))
        
        story.append(show_table)
        story.append(Spacer(1, 20))
        
        # Seat Information
        seats_section = Paragraph("💺 Seat Information", subtitle_style)
        story.append(seats_section)
        
        seats_list = ", ".join([f"{seat.seat.row}{seat.seat.number}" for seat in booking.booking_seats.all()])
        seats_data = [
            ['Seats Booked:', seats_list],
            ['Total Seats:', str(booking.seat_count)],
            ['Price per Seat:', f"₹{booking.booking_seats.first().price}"],
        ]
        
        seats_table = Table(seats_data, colWidths=[2*inch, 4*inch])
        seats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#533483')),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f5f5f5')),
            ('GRID', (0, 0), (-1, -1), 1, colors.gray),
        ]))
        
        story.append(seats_table)
        story.append(Spacer(1, 20))
        
        # Payment Information
        payment_section = Paragraph("💳 Payment Details", subtitle_style)
        story.append(payment_section)
        
        payment_data = [
            ['Total Amount:', f"₹{booking.total_amount}"],
            ['Payment Status:', booking.payment.status if booking.payment else 'N/A'],
            ['Booking Date:', booking.created_at.strftime('%Y-%m-%d %H:%M')],
        ]
        
        payment_table = Table(payment_data, colWidths=[2*inch, 4*inch])
        payment_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#2b9348')),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, -1), 12),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
            ('BACKGROUND', (1, 0), (1, -1), colors.HexColor('#f5f5f5')),
            ('GRID', (0, 0), (-1, -1), 1, colors.gray),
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
            ParagraphStyle('Footer', parent=styles['Normal'], alignment=TA_CENTER, fontSize=14, textColor=colors.HexColor('#e94560'))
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
    def get_ticket_url(booking):
        """Get the URL for a booking's ticket PDF."""
        filename = f"ticket_{booking.booking_id}.pdf"
        return f"{settings.MEDIA_URL}tickets/{filename}"
    
    @staticmethod
    def generate_and_save_ticket(booking):
        """
        Generate and save ticket PDF for a booking.
        
        Args:
            booking: Booking instance
        
        Returns:
            URL to the generated ticket PDF
        """
        # Check if ticket already exists
        filename = f"ticket_{booking.booking_id}.pdf"
        filepath = os.path.join(settings.MEDIA_ROOT, 'tickets', filename)
        
        if os.path.exists(filepath):
            return TicketService.get_ticket_url(booking)
        
        # Generate new ticket
        TicketService.generate_ticket_pdf(booking)
        
        return TicketService.get_ticket_url(booking)