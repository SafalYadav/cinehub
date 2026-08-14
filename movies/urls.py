from django.urls import path, include
from rest_framework.routers import DefaultRouter

from . import views
from . import booking_views
from . import payment_views
from . import api_views
from . import discovery_views
from . import recommendation_views
from . import admin_views

# API Router
router = DefaultRouter()
router.register(r'movies', api_views.MovieViewSet, basename='movie')
router.register(r'theaters', api_views.TheaterViewSet, basename='theater')
router.register(r'screens', api_views.ScreenViewSet, basename='screen')
router.register(r'shows', api_views.ShowViewSet, basename='show')
router.register(r'seats', api_views.SeatViewSet, basename='seat')
router.register(r'reservations', api_views.ReservationViewSet, basename='reservation')
router.register(r'payments', api_views.PaymentViewSet, basename='payment')
router.register(r'bookings', api_views.BookingViewSet, basename='booking')

urlpatterns = [

    path("", views.movie_list, name="movie_list"),

    path(
        "movie/<int:pk>/",
        views.movie_detail,
        name="movie_detail"
    ),

    path(
        "discover/",
        discovery_views.movie_discovery,
        name="movie_discovery"
    ),

    path(
        "movie-search/",
        discovery_views.movie_search,
        name="movie_search"
    ),

    path(
        "recommendations/",
        recommendation_views.user_recommendations,
        name="user_recommendations"
    ),

    path(
        "movie/<int:movie_id>/similar/",
        recommendation_views.similar_movies,
        name="similar_movies"
    ),

    path(
        "show/<int:show_id>/seats/",
        booking_views.seat_selection,
        name="seat_selection"
    ),

    path(
        "show/<int:show_id>/reserve/",
        booking_views.reserve,
        name="reserve"
    ),

    path(
        "payment/<int:reservation_id>/",
        booking_views.payment_page,
        name="payment_page"
    ),

    path(
        "reservation/<int:reservation_id>/confirm/",
        booking_views.confirm_reservation,
        name="confirm_booking"
    ),

    path(
        "reservation/<int:reservation_id>/cancel/",
        booking_views.cancel_booking,
        name="cancel_booking"
    ),

    # Payment API endpoints
    path(
        "api/payment/create-order/",
        payment_views.create_payment_order,
        name="create_payment_order"
    ),

    path(
        "api/payment/webhook/",
        payment_views.payment_webhook,
        name="payment_webhook"
    ),

    path(
        "api/payment/retry/",
        payment_views.retry_payment,
        name="retry_payment"
    ),

    # Payment pages
    path(
        "payment/success/<int:reservation_id>/",
        payment_views.payment_success,
        name="payment_success"
    ),

    path(
        "payment/failure/<int:reservation_id>/",
        payment_views.payment_failure,
        name="payment_failure"
    ),

    # Booking and payment history
    path(
        "bookings/",
        payment_views.booking_history,
        name="booking_history"
    ),

    path(
        "payments/",
        payment_views.payment_history,
        name="payment_history"
    ),

    path(
        "booking/<str:booking_id>/",
        payment_views.booking_details,
        name="booking_details"
    ),

    path(
        "payment/details/<str:payment_id>/",
        payment_views.payment_details,
        name="payment_details"
    ),

    path(
        "booking/<str:booking_id>/download-ticket/",
        payment_views.download_ticket,
        name="download_ticket"
    ),

    # Simulation endpoints (for testing)
    path(
        "api/simulate/payment-success/",
        payment_views.simulate_payment_success,
        name="simulate_payment_success"
    ),

    path(
        "api/simulate/payment-failure/",
        payment_views.simulate_payment_failure,
        name="simulate_payment_failure"
    ),

    path(
        "api/simulate/payment-cancellation/",
        payment_views.simulate_payment_cancellation,
        name="simulate_payment_cancellation"
    ),

    path(
        "api/simulate/refund/",
        payment_views.simulate_refund,
        name="simulate_refund"
    ),

    path(
        "api/simulate/duplicate-webhook/",
        payment_views.simulate_duplicate_webhook,
        name="simulate_duplicate_webhook"
    ),

    # REST API endpoints
    path("api/", include(router.urls)),

    # Admin Analytics Dashboard
    path("admin/analytics/", admin_views.analytics_dashboard, name="analytics_dashboard"),
    path("admin/analytics/api/", admin_views.analytics_api, name="analytics_api"),
    path("admin/analytics/export/", admin_views.export_analytics, name="export_analytics"),

    # Admin Analytics API
    path("api/analytics/summary/", api_views.analytics_summary, name="analytics_summary"),
    path("api/analytics/revenue/", api_views.analytics_revenue, name="analytics_revenue"),
    path("api/analytics/booking-trend/", api_views.analytics_booking_trend, name="analytics_booking_trend"),
    path("api/analytics/most-booked-movies/", api_views.analytics_most_booked_movies, name="analytics_most_booked_movies"),
    path("api/analytics/top-theatres/", api_views.analytics_top_theatres, name="analytics_top_theatres"),
    path("api/analytics/peak-hours/", api_views.analytics_peak_hours, name="analytics_peak_hours"),
    path("api/analytics/cancellation-stats/", api_views.analytics_cancellation_stats, name="analytics_cancellation_stats"),
    path("api/analytics/refund-stats/", api_views.analytics_refund_stats, name="analytics_refund_stats"),
    path("api/analytics/user-growth/", api_views.analytics_user_growth, name="analytics_user_growth"),
    path("api/analytics/avg-booking-value/", api_views.analytics_avg_booking_value, name="analytics_avg_booking_value"),
    path("api/analytics/occupancy/", api_views.analytics_occupancy, name="analytics_occupancy"),
    path("api/analytics/webhook/", api_views.payment_webhook_api, name="payment_webhook_api"),
    path("api/analytics/simulate-success/", api_views.simulate_payment_success, name="api_simulate_success"),
    path("api/analytics/simulate-failure/", api_views.simulate_payment_failure, name="api_simulate_failure"),

]