from datetime import datetime, timedelta

from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone

from .analytics import AnalyticsService


@staff_member_required
def analytics_dashboard(request):
    """
    Admin analytics dashboard.
    Only accessible by staff users.
    """
    # Get date filters from request
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')
    
    start_date = None
    end_date = None
    
    if start_date_str:
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    
    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    
    # Default to last 30 days if no filter
    if not start_date and not end_date:
        start_date = (timezone.now() - timedelta(days=30)).date()
        end_date = timezone.now().date()
    
    # Get analytics data
    summary = AnalyticsService.get_dashboard_summary(start_date, end_date)
    booking_trend = AnalyticsService.get_booking_trend(30)
    most_booked_movies = AnalyticsService.get_most_booked_movies(10, start_date, end_date)
    top_theatres = AnalyticsService.get_top_theatres(10, start_date, end_date)
    peak_hours = AnalyticsService.get_peak_booking_hours(start_date, end_date)
    cancellation_stats = AnalyticsService.get_cancellation_statistics(start_date, end_date)
    refund_stats = AnalyticsService.get_refund_statistics(start_date, end_date)
    user_growth = AnalyticsService.get_user_growth(30)
    avg_booking_value = AnalyticsService.get_average_booking_value(start_date, end_date)
    
    context = {
        'summary': summary,
        'booking_trend': list(booking_trend),
        'most_booked_movies': list(most_booked_movies),
        'top_theatres': list(top_theatres),
        'peak_hours': list(peak_hours),
        'cancellation_stats': cancellation_stats,
        'refund_stats': refund_stats,
        'user_growth': list(user_growth),
        'avg_booking_value': avg_booking_value,
        'start_date': start_date,
        'end_date': end_date,
    }
    
    return render(request, 'admin/analytics_dashboard.html', context)


@staff_member_required
def analytics_api(request):
    """
    API endpoint for analytics data (for AJAX calls).
    """
    analytics_type = request.GET.get('type')
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')
    
    start_date = None
    end_date = None
    
    if start_date_str:
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    
    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    
    if analytics_type == 'revenue':
        period = request.GET.get('period', 'daily')
        data = AnalyticsService.get_revenue_by_period(period, start_date, end_date)
        return JsonResponse({'data': list(data)})
    
    elif analytics_type == 'booking_trend':
        days = int(request.GET.get('days', 30))
        data = AnalyticsService.get_booking_trend(days)
        return JsonResponse({'data': list(data)})
    
    elif analytics_type == 'most_booked_movies':
        limit = int(request.GET.get('limit', 10))
        data = AnalyticsService.get_most_booked_movies(limit, start_date, end_date)
        return JsonResponse({'data': list(data)})
    
    elif analytics_type == 'top_theatres':
        limit = int(request.GET.get('limit', 10))
        data = AnalyticsService.get_top_theatres(limit, start_date, end_date)
        return JsonResponse({'data': list(data)})
    
    elif analytics_type == 'peak_hours':
        data = AnalyticsService.get_peak_booking_hours(start_date, end_date)
        return JsonResponse({'data': list(data)})
    
    elif analytics_type == 'cancellation_stats':
        data = AnalyticsService.get_cancellation_statistics(start_date, end_date)
        return JsonResponse({'data': data})
    
    elif analytics_type == 'refund_stats':
        data = AnalyticsService.get_refund_statistics(start_date, end_date)
        return JsonResponse({'data': data})
    
    elif analytics_type == 'user_growth':
        days = int(request.GET.get('days', 30))
        data = AnalyticsService.get_user_growth(days)
        return JsonResponse({'data': list(data)})
    
    elif analytics_type == 'avg_booking_value':
        data = AnalyticsService.get_average_booking_value(start_date, end_date)
        return JsonResponse({'data': data})
    
    elif analytics_type == 'occupancy_rate':
        data = AnalyticsService.get_occupancy_rate(start_date, end_date)
        return JsonResponse({'data': data})
    
    else:
        return JsonResponse({'error': 'Invalid analytics type'}, status=400)


@staff_member_required
def export_analytics(request):
    """
    Export analytics data to CSV.
    """
    analytics_type = request.GET.get('type')
    start_date_str = request.GET.get('start_date')
    end_date_str = request.GET.get('end_date')
    
    start_date = None
    end_date = None
    
    if start_date_str:
        try:
            start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    
    if end_date_str:
        try:
            end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    
    return AnalyticsService.export_analytics_to_csv(analytics_type, start_date, end_date)