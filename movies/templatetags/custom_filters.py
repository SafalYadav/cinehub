from django import template
from django.db.models import Sum, Count, Q
from django.contrib.auth import get_user_model
from movies.models import Movie, Show, Booking, Reservation, Seat, Payment, Theater, Screen

register = template.Library()
User = get_user_model()


@register.filter
def multiply(value, arg):
    """Multiply the value by the argument."""
    try:
        return float(value) * float(arg)
    except (ValueError, TypeError):
        return 0


@register.filter
def mul(value, arg):
    """Alias for multiply filter."""
    return multiply(value, arg)


@register.simple_tag
def get_admin_stats():
    """
    Compute live summary metrics from existing database records.
    """
    total_movies = Movie.objects.count()
    total_bookings = Booking.objects.count()
    total_reservations = Reservation.objects.count()
    total_users = User.objects.count()
    
    confirmed_bookings = Booking.objects.filter(status='CONFIRMED')
    total_revenue = confirmed_bookings.aggregate(total=Sum('total_amount'))['total'] or 0
    total_seats_booked = confirmed_bookings.aggregate(total=Sum('seat_count'))['total'] or 0
    
    active_shows = Show.objects.count()
    total_theaters = Theater.objects.count()
    total_screens = Screen.objects.count()
    total_seats = Seat.objects.count()
    
    recent_bookings = Booking.objects.select_related(
        'user', 'movie', 'theatre', 'show'
    ).order_by('-created_at')[:6]
    
    return {
        'total_movies': total_movies,
        'total_bookings': total_bookings,
        'total_reservations': total_reservations,
        'total_users': total_users,
        'total_revenue': total_revenue,
        'total_seats_booked': total_seats_booked,
        'active_shows': active_shows,
        'total_theaters': total_theaters,
        'total_screens': total_screens,
        'total_seats': total_seats,
        'recent_bookings': recent_bookings,
    }