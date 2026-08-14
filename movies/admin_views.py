# admin_views.py
import csv
from datetime import datetime, timedelta
from decimal import Decimal
from django.shortcuts import render
from django.http import HttpResponse, JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Sum, Count, F, DecimalField, IntegerField, Value
from django.db.models.functions import (
    TruncDate, TruncWeek, TruncMonth, TruncYear, ExtractHour, Coalesce
)
from django.utils import timezone

from .models import Booking, Show, Movie, Theater


def get_analytics_data(start_date, end_date, period='daily'):
    bookings_qs = Booking.objects.filter(
        created_at__date__gte=start_date,
        created_at__date__lte=end_date
    )

    confirmed_bookings = bookings_qs.filter(status='CONFIRMED')
    cancelled_bookings = bookings_qs.filter(status='CANCELLED')
    refunded_bookings = bookings_qs.filter(status='REFUNDED')

    total_bookings = confirmed_bookings.count()
    all_status_count = bookings_qs.count()

    total_revenue = float(confirmed_bookings.aggregate(
        total=Coalesce(Sum('total_amount'), Value(0, output_field=DecimalField()), output_field=DecimalField())
    )['total'] or 0)

    total_seats_booked = int(confirmed_bookings.aggregate(
        total=Coalesce(Sum('seat_count'), Value(0, output_field=IntegerField()), output_field=IntegerField())
    )['total'] or 0)

    avg_booking_value = (
        round(total_revenue / total_bookings, 2) if total_bookings > 0 else 0.0
    )

    cancellation_count = cancelled_bookings.count()
    refund_count = refunded_bookings.count()

    cancellation_rate = (
        round((cancellation_count / all_status_count * 100), 2) if all_status_count > 0 else 0.0
    )
    refund_rate = (
        round((refund_count / all_status_count * 100), 2) if all_status_count > 0 else 0.0
    )

    total_refunds = float(refunded_bookings.aggregate(
        total=Coalesce(Sum('total_amount'), Value(0, output_field=DecimalField()), output_field=DecimalField())
    )['total'] or 0)

    summary = {
        'total_revenue': total_revenue,
        'total_bookings': total_bookings,
        'total_seats_booked': total_seats_booked,
        'avg_booking_value': avg_booking_value,
        'cancellation_rate': cancellation_rate,
        'refund_rate': refund_rate,
        'total_refunds': total_refunds,
    }

    trunc_map = {
        'daily': TruncDate('created_at'),
        'weekly': TruncWeek('created_at'),
        'monthly': TruncMonth('created_at'),
        'yearly': TruncYear('created_at'),
    }
    trunc_func = trunc_map.get(period, TruncDate('created_at'))

    revenue_data = (
        confirmed_bookings
        .annotate(period=trunc_func)
        .values('period')
        .annotate(total_revenue=Coalesce(Sum('total_amount'), Value(0, output_field=DecimalField()), output_field=DecimalField()))
        .order_by('period')
    )

    booking_trend = (
        confirmed_bookings
        .annotate(date=TruncDate('created_at'))
        .values('date')
        .annotate(booking_count=Count('id'))
        .order_by('date')
    )

    peak_hours = (
        confirmed_bookings
        .annotate(hour=ExtractHour('created_at'))
        .values('hour')
        .annotate(booking_count=Count('id'))
        .order_by('hour')
    )

    movies_data = (
        confirmed_bookings
        .values('movie__title')
        .annotate(
            booking_count=Count('id'),
            total_seats=Coalesce(Sum('seat_count'), Value(0, output_field=IntegerField()), output_field=IntegerField()),
            total_revenue=Coalesce(Sum('total_amount'), Value(0, output_field=DecimalField()), output_field=DecimalField()),
        )
        .order_by('-total_revenue')[:10]
    )

    theatres_data = (
        confirmed_bookings
        .values('theatre__name', 'theatre__location')
        .annotate(
            booking_count=Count('id'),
            total_seats=Coalesce(Sum('seat_count'), Value(0, output_field=IntegerField()), output_field=IntegerField()),
            total_revenue=Coalesce(Sum('total_amount'), Value(0, output_field=DecimalField()), output_field=DecimalField()),
        )
        .order_by('-total_revenue')[:10]
    )

    shows_qs = Show.objects.filter(
        show_datetime__date__gte=start_date,
        show_datetime__date__lte=end_date
    ).select_related('movie', 'screen', 'screen__theater')[:20]

    # Fallback to all available shows if date filter yields 0 shows
    if not shows_qs.exists():
        shows_qs = Show.objects.all().select_related('movie', 'screen', 'screen__theater')[:20]

    occupancy_data = []
    for show in shows_qs:
        total_seats = show.screen.seats.count() if show.screen else 0
        booked_seats = (
            Booking.objects.filter(show=show, status='CONFIRMED')
            .aggregate(booked=Coalesce(Sum('seat_count'), Value(0, output_field=IntegerField()), output_field=IntegerField()))['booked']
        ) or 0
        occupancy_rate = (
            round((booked_seats / total_seats * 100), 1) if total_seats > 0 else 0.0
        )

        occupancy_data.append({
            'movie': show.movie.title if show.movie else 'N/A',
            'theater': show.screen.theater.name if show.screen and show.screen.theater else 'N/A',
            'screen': show.screen.name if show.screen else 'Screen 1',
            'show_datetime': show.show_datetime.strftime('%d %b %Y, %I:%M %p') if show.show_datetime else '',
            'total_seats': total_seats,
            'booked_seats': booked_seats,
            'occupancy_rate': occupancy_rate,
        })

    occupancy_data.sort(key=lambda x: x['occupancy_rate'], reverse=True)
    formatted_revenue_data = []
    for r in revenue_data:
        p = r['period']
        if isinstance(p, str):
            try:
                p = datetime.strptime(p[:10], '%Y-%m-%d')
            except ValueError:
                pass
        p_str = p.strftime('%d %b') if hasattr(p, 'strftime') else str(p)
        formatted_revenue_data.append({'period': p_str, 'total_revenue': r['total_revenue']})

    formatted_booking_trend = []
    for b in booking_trend:
        d = b['date']
        if isinstance(d, str):
            try:
                d = datetime.strptime(d[:10], '%Y-%m-%d')
            except ValueError:
                pass
        d_str = d.strftime('%d %b') if hasattr(d, 'strftime') else str(d)
        formatted_booking_trend.append({'date': d_str, 'booking_count': b['booking_count']})

    formatted_movies_data = []
    for m in movies_data:
        formatted_movies_data.append({
            'movie__title': m['movie__title'],
            'show__movie__title': m['movie__title'],
            'booking_count': m['booking_count'],
            'total_seats': m['total_seats'],
            'total_revenue': m['total_revenue'],
        })

    return {
        'summary': summary,
        'revenue_data': formatted_revenue_data,
        'booking_trend': formatted_booking_trend,
        'peak_hours': list(peak_hours),
        'movies_data': formatted_movies_data,
        'theatres_data': list(theatres_data),
        'occupancy_data': occupancy_data,
    }


@staff_member_required
def analytics_dashboard(request):
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    period = request.GET.get('period', 'daily')
    theatre_id = request.GET.get('theatre_id', '')

    today = timezone.now().date()
    try:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date() if start_date_str else (today - timedelta(days=30))
    except ValueError:
        start_date = today - timedelta(days=30)
    try:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date() if end_date_str else today
    except ValueError:
        end_date = today

    data = get_analytics_data(start_date, end_date, period)
    
    # Flatten summary metrics into top level context
    summary = data.get('summary', {})
    data.update({
        'total_revenue': summary.get('total_revenue', 0),
        'total_bookings': summary.get('total_bookings', 0),
        'total_seats': summary.get('total_seats_booked', 0),
        'avg_ticket_price': summary.get('avg_booking_value', 0),
        'cancellation_rate': summary.get('cancellation_rate', 0),
        'refund_rate': summary.get('refund_rate', 0),
        'total_refunds': summary.get('total_refunds', 0),
        'most_booked_movies': data.get('movies_data', []),
        'theatres_list': Theater.objects.all(),
        'selected_theatre': int(theatre_id) if theatre_id and theatre_id.isdigit() else None,
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'period': period,
    })

    return render(request, 'admin/analytics_dashboard.html', data)


@staff_member_required
def analytics_api(request):
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')
    period = request.GET.get('period', 'daily')

    today = timezone.now().date()
    try:
        start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date() if start_date_str else (today - timedelta(days=30))
    except ValueError:
        start_date = today - timedelta(days=30)
    try:
        end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date() if end_date_str else today
    except ValueError:
        end_date = today

    data = get_analytics_data(start_date, end_date, period)
    return JsonResponse(data, safe=False)


@staff_member_required
def export_analytics(request):
    start_date_str = request.GET.get('start_date', '')
    end_date_str = request.GET.get('end_date', '')

    bookings = Booking.objects.filter(status='CONFIRMED').select_related(
        'user', 'movie', 'theatre', 'screen', 'show'
    )

    if start_date_str:
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
            bookings = bookings.filter(created_at__date__gte=start_date)
        except ValueError:
            pass
    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
            bookings = bookings.filter(created_at__date__lte=end_date)
        except ValueError:
            pass

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="cinehub_revenue_{timezone.now().strftime("%Y%m%d")}.csv"'

    writer = csv.writer(response)
    writer.writerow([
        'Booking ID', 'User', 'Movie', 'Theatre',
        'Seats Booked', 'Total Amount', 'Booking Date'
    ])

    for b in bookings:
        writer.writerow([
            b.booking_id,
            b.user.username if b.user else 'Guest',
            b.movie.title if b.movie else (b.show.movie.title if b.show and b.show.movie else 'N/A'),
            b.theatre.name if b.theatre else 'N/A',
            b.seat_count,
            f"{b.total_amount:.2f}",
            b.created_at.strftime('%Y-%m-%d %H:%M:%S') if b.created_at else '',
        ])

    return response