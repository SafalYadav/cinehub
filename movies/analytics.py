import csv
from datetime import datetime, timedelta
from decimal import Decimal

from django.db.models import (
    Sum, Count, Avg, F, ExpressionWrapper, FloatField,
    Case, When, Value, IntegerField, DateField,
    Q, OuterRef, Subquery, Exists
)
from django.db.models.functions import (
    TruncDate, TruncHour, TruncDay, TruncWeek, TruncMonth, TruncYear,
    ExtractHour, ExtractMonth, ExtractYear
)
from django.http import HttpResponse
from django.utils import timezone

from .models import (
    Booking, Payment, Movie, Theater, Show, Reservation,
    ReservationSeat, Seat
)


class AnalyticsService:
    """
    Analytics service for generating admin dashboard reports.
    Uses optimized Django ORM queries for performance with large datasets.
    """
    
    @staticmethod
    def get_revenue_by_period(period='daily', start_date=None, end_date=None):
        """
        Get revenue statistics by time period.
        
        Args:
            period: 'daily', 'weekly', 'monthly', 'yearly'
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            QuerySet with revenue data
        """
        queryset = Booking.objects.filter(status='CONFIRMED')
        
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        trunc_func = {
            'daily': TruncDay,
            'weekly': TruncWeek,
            'monthly': TruncMonth,
            'yearly': TruncYear,
        }.get(period, TruncDay)
        
        return queryset.annotate(
            period=trunc_func('created_at')
        ).values('period').annotate(
            total_revenue=Sum('total_amount'),
            booking_count=Count('id')
        ).order_by('period')
    
    @staticmethod
    def get_booking_trend(days=30):
        """
        Get booking trend over specified number of days.
        Optimized with only() to reduce memory usage.
        
        Args:
            days: Number of days to analyze
        
        Returns:
            QuerySet with daily booking counts
        """
        start_date = timezone.now() - timedelta(days=days)
        
        return Booking.objects.filter(
            created_at__gte=start_date,
            status='CONFIRMED'
        ).annotate(
            date=TruncDate('created_at')
        ).values('date').annotate(
            booking_count=Count('id'),
            revenue=Sum('total_amount')
        ).order_by('date').only('date', 'booking_count', 'revenue')
    
    @staticmethod
    def get_occupancy_rate(start_date=None, end_date=None):
        """
        Calculate theater occupancy rate.
        
        Args:
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            Dictionary with occupancy statistics
        """
        queryset = Show.objects.all()
        
        if start_date:
            queryset = queryset.filter(show_datetime__gte=start_date)
        if end_date:
            queryset = queryset.filter(show_datetime__lte=end_date)
        
        # Calculate total seats and booked seats per show
        shows_data = []
        for show in queryset:
            total_seats = show.screen.seats.count()
            booked_seats = ReservationSeat.objects.filter(
                reservation__show=show,
                reservation__status='BOOKED'
            ).count()
            
            if total_seats > 0:
                occupancy_rate = (booked_seats / total_seats) * 100
            else:
                occupancy_rate = 0
            
            shows_data.append({
                'show_id': show.id,
                'movie': show.movie.title,
                'theater': show.screen.theater.name,
                'screen': show.screen.name,
                'show_datetime': show.show_datetime,
                'total_seats': total_seats,
                'booked_seats': booked_seats,
                'occupancy_rate': round(occupancy_rate, 2)
            })
        
        return shows_data
    
    @staticmethod
    def get_most_booked_movies(limit=10, start_date=None, end_date=None):
        """
        Get most booked movies.
        Optimized with only() to reduce memory usage.
        
        Args:
            limit: Number of results to return
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            QuerySet with movie booking statistics
        """
        queryset = Booking.objects.filter(status='CONFIRMED')
        
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        return queryset.values('movie__title').annotate(
            booking_count=Count('id'),
            total_revenue=Sum('total_amount'),
            total_seats=Sum('seat_count')
        ).order_by('-booking_count')[:limit].only(
            'movie__title', 'booking_count', 'total_revenue', 'total_seats'
        )
    
    @staticmethod
    def get_top_theatres(limit=10, start_date=None, end_date=None):
        """
        Get top performing theatres.
        Optimized with only() to reduce memory usage.
        
        Args:
            limit: Number of results to return
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            QuerySet with theatre performance statistics
        """
        queryset = Booking.objects.filter(status='CONFIRMED')
        
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        return queryset.values('theatre__name', 'theatre__location').annotate(
            booking_count=Count('id'),
            total_revenue=Sum('total_amount'),
            total_seats=Sum('seat_count')
        ).order_by('-total_revenue')[:limit].only(
            'theatre__name', 'theatre__location', 'booking_count', 'total_revenue', 'total_seats'
        )
    
    @staticmethod
    def get_peak_booking_hours(start_date=None, end_date=None):
        """
        Get peak booking hours.
        Optimized with only() to reduce memory usage.
        
        Args:
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            QuerySet with hourly booking distribution
        """
        queryset = Booking.objects.filter(status='CONFIRMED')
        
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        return queryset.annotate(
            hour=ExtractHour('created_at')
        ).values('hour').annotate(
            booking_count=Count('id')
        ).order_by('hour').only('hour', 'booking_count')
    
    @staticmethod
    def get_cancellation_statistics(start_date=None, end_date=None):
        """
        Get cancellation statistics.
        
        Args:
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            Dictionary with cancellation statistics
        """
        queryset = Reservation.objects.all()
        
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        total_reservations = queryset.count()
        cancelled_reservations = queryset.filter(status='CANCELLED').count()
        
        if total_reservations > 0:
            cancellation_rate = (cancelled_reservations / total_reservations) * 100
        else:
            cancellation_rate = 0
        
        return {
            'total_reservations': total_reservations,
            'cancelled_reservations': cancelled_reservations,
            'cancellation_rate': round(cancellation_rate, 2)
        }
    
    @staticmethod
    def get_refund_statistics(start_date=None, end_date=None):
        """
        Get refund statistics.
        
        Args:
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            Dictionary with refund statistics
        """
        queryset = Payment.objects.all()
        
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        total_payments = queryset.count()
        refunded_payments = queryset.filter(status='REFUNDED').count()
        total_refund_amount = queryset.filter(
            status='REFUNDED'
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        
        if total_payments > 0:
            refund_rate = (refunded_payments / total_payments) * 100
        else:
            refund_rate = 0
        
        return {
            'total_payments': total_payments,
            'refunded_payments': refunded_payments,
            'refund_rate': round(refund_rate, 2),
            'total_refund_amount': total_refund_amount
        }
    
    @staticmethod
    def get_user_growth(days=30):
        """
        Get user growth over specified number of days.
        
        Args:
            days: Number of days to analyze
        
        Returns:
            QuerySet with daily user registration counts
        """
        from django.contrib.auth import get_user_model
        User = get_user_model()
        
        start_date = timezone.now() - timedelta(days=days)
        
        return User.objects.filter(
            date_joined__gte=start_date
        ).annotate(
            date=TruncDate('date_joined')
        ).values('date').annotate(
            user_count=Count('id')
        ).order_by('date')
    
    @staticmethod
    def get_average_booking_value(start_date=None, end_date=None):
        """
        Get average booking value.
        
        Args:
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            Dictionary with average booking statistics
        """
        queryset = Booking.objects.filter(status='CONFIRMED')
        
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        stats = queryset.aggregate(
            avg_booking_value=Avg('total_amount'),
            avg_seats_per_booking=Avg('seat_count'),
            total_bookings=Count('id'),
            total_revenue=Sum('total_amount')
        )
        
        return {
            'avg_booking_value': round(stats['avg_booking_value'] or 0, 2),
            'avg_seats_per_booking': round(stats['avg_seats_per_booking'] or 0, 2),
            'total_bookings': stats['total_bookings'] or 0,
            'total_revenue': stats['total_revenue'] or 0
        }
    
    @staticmethod
    def get_dashboard_summary(start_date=None, end_date=None):
        """
        Get comprehensive dashboard summary.
        
        Args:
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            Dictionary with all key metrics
        """
        queryset = Booking.objects.filter(status='CONFIRMED')
        
        if start_date:
            queryset = queryset.filter(created_at__gte=start_date)
        if end_date:
            queryset = queryset.filter(created_at__lte=end_date)
        
        summary = queryset.aggregate(
            total_revenue=Sum('total_amount'),
            total_bookings=Count('id'),
            total_seats_booked=Sum('seat_count'),
            avg_booking_value=Avg('total_amount')
        )
        
        # Get additional statistics
        cancellation_stats = AnalyticsService.get_cancellation_statistics(start_date, end_date)
        refund_stats = AnalyticsService.get_refund_statistics(start_date, end_date)
        
        return {
            'total_revenue': summary['total_revenue'] or 0,
            'total_bookings': summary['total_bookings'] or 0,
            'total_seats_booked': summary['total_seats_booked'] or 0,
            'avg_booking_value': round(summary['avg_booking_value'] or 0, 2),
            'cancellation_rate': cancellation_stats['cancellation_rate'],
            'refund_rate': refund_stats['refund_rate'],
            'total_refunds': refund_stats['total_refund_amount']
        }
    
    @staticmethod
    def export_analytics_to_csv(analytics_type, start_date=None, end_date=None):
        """
        Export analytics data to CSV.
        
        Args:
            analytics_type: Type of analytics to export
            start_date: Optional start date filter
            end_date: Optional end date filter
        
        Returns:
            HttpResponse with CSV file
        """
        response = HttpResponse(content_type='text/csv')
        filename = f'analytics_{analytics_type}_{timezone.now().strftime("%Y%m%d")}.csv'
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        
        writer = csv.writer(response)
        
        if analytics_type == 'revenue':
            writer.writerow(['Date', 'Revenue', 'Booking Count'])
            data = AnalyticsService.get_revenue_by_period('daily', start_date, end_date)
            for row in data:
                writer.writerow([row['period'], row['total_revenue'], row['booking_count']])
        
        elif analytics_type == 'bookings':
            writer.writerow(['Date', 'Booking Count', 'Revenue'])
            data = AnalyticsService.get_booking_trend(30)
            for row in data:
                writer.writerow([row['date'], row['booking_count'], row['revenue']])
        
        elif analytics_type == 'movies':
            writer.writerow(['Movie', 'Booking Count', 'Revenue', 'Seats Booked'])
            data = AnalyticsService.get_most_booked_movies(50, start_date, end_date)
            for row in data:
                writer.writerow([
                    row['movie__title'],
                    row['booking_count'],
                    row['total_revenue'],
                    row['total_seats']
                ])
        
        elif analytics_type == 'theatres':
            writer.writerow(['Theatre', 'Location', 'Booking Count', 'Revenue', 'Seats Booked'])
            data = AnalyticsService.get_top_theatres(50, start_date, end_date)
            for row in data:
                writer.writerow([
                    row['theatre__name'],
                    row['theatre__location'],
                    row['booking_count'],
                    row['total_revenue'],
                    row['total_seats']
                ])
        
        elif analytics_type == 'occupancy':
            writer.writerow([
                'Show ID', 'Movie', 'Theatre', 'Screen', 'Show DateTime',
                'Total Seats', 'Booked Seats', 'Occupancy Rate %'
            ])
            data = AnalyticsService.get_occupancy_rate(start_date, end_date)
            for row in data:
                writer.writerow([
                    row['show_id'],
                    row['movie'],
                    row['theater'],
                    row['screen'],
                    row['show_datetime'],
                    row['total_seats'],
                    row['booked_seats'],
                    row['occupancy_rate']
                ])
        
        return response