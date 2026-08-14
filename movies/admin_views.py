from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from .analytics import AnalyticsService


@staff_member_required
def analytics_dashboard(request):
    """
    Render the analytics dashboard with KPIs, charts, and tables.
    """
    # Get date filters from request
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    period = request.GET.get('period', 'daily')

    # Parse dates if provided
    if start_date:
        try:
            from datetime import datetime
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        except ValueError:
            start_date = None

    if end_date:
        try:
            from datetime import datetime
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            end_date = None

    # Get analytics data
    summary = AnalyticsService.get_dashboard_summary(start_date, end_date)
    revenue_data = AnalyticsService.get_revenue_by_period(period, start_date, end_date)
    booking_trend = AnalyticsService.get_booking_trend(days=30)
    movies_data = AnalyticsService.get_most_booked_movies(limit=10, start_date=start_date, end_date=end_date)
    theatres_data = AnalyticsService.get_top_theatres(limit=10, start_date=start_date, end_date=end_date)
    peak_hours = AnalyticsService.get_peak_booking_hours(start_date=start_date, end_date=end_date)
    occupancy_data = AnalyticsService.get_occupancy_rate(start_date=start_date, end_date=end_date)
    cancellation_stats = AnalyticsService.get_cancellation_statistics(start_date=start_date, end_date=end_date)
    refund_stats = AnalyticsService.get_refund_statistics(start_date=start_date, end_date=end_date)
    user_growth = AnalyticsService.get_user_growth(days=30)

    context = {
        'summary': summary,
        'revenue_data': revenue_data,
        'booking_trend': booking_trend,
        'movies_data': movies_data,
        'theatres_data': theatres_data,
        'peak_hours': peak_hours,
        'occupancy_data': occupancy_data,
        'cancellation_stats': cancellation_stats,
        'refund_stats': refund_stats,
        'user_growth': user_growth,
        'start_date': start_date,
        'end_date': end_date,
        'period': period,
    }

    return render(request, 'admin/analytics_dashboard.html', context)


@staff_member_required
def analytics_api(request):
    """
    API endpoint for analytics data (JSON response).
    """
    import json

    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')

    if start_date:
        try:
            from datetime import datetime
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        except ValueError:
            start_date = None

    if end_date:
        try:
            from datetime import datetime
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            end_date = None

    data = {
        'summary': AnalyticsService.get_dashboard_summary(start_date, end_date),
        'booking_trend': list(AnalyticsService.get_booking_trend(days=30)),
        'movies_data': list(AnalyticsService.get_most_booked_movies(limit=10, start_date=start_date, end_date=end_date)),
        'theatres_data': list(AnalyticsService.get_top_theatres(limit=10, start_date=start_date, end_date=end_date)),
        'peak_hours': list(AnalyticsService.get_peak_booking_hours(start_date=start_date, end_date=end_date)),
        'occupancy_data': AnalyticsService.get_occupancy_rate(start_date=start_date, end_date=end_date),
        'cancellation_stats': AnalyticsService.get_cancellation_statistics(start_date=start_date, end_date=end_date),
        'refund_stats': AnalyticsService.get_refund_statistics(start_date=start_date, end_date=end_date),
        'user_growth': list(AnalyticsService.get_user_growth(days=30)),
    }

    return HttpResponse(json.dumps(data, default=str), content_type='application/json')


@staff_member_required
def export_analytics(request):
    """
    Export analytics data to CSV.
    """
    analytics_type = request.GET.get('type', 'revenue')
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')

    if start_date:
        try:
            from datetime import datetime
            start_date = datetime.strptime(start_date, '%Y-%m-%d').date()
        except ValueError:
            start_date = None

    if end_date:
        try:
            from datetime import datetime
            end_date = datetime.strptime(end_date, '%Y-%m-%d').date()
        except ValueError:
            end_date = None

    return AnalyticsService.export_analytics_to_csv(analytics_type, start_date, end_date)
