from django.contrib import admin
from django.db.models import Sum, Count

from .models import (
    Genre,
    Language,
    CastMember,
    Movie,
    MoviePoster,
    Theater,
    Screen,
    Show,
    Seat,
    Reservation,
    ReservationSeat,
    Payment,
    PaymentTransaction,
    Booking,
    BookingSeat,
)


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "code")


@admin.register(CastMember)
class CastMemberAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "dob")


class MoviePosterInline(admin.TabularInline):
    model = MoviePoster
    extra = 1


@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "language",
        "release_date",
        "average_rating",
        "is_trending",
    )

    list_filter = (
        "language",
        "age_certification",
        "is_trending",
    )

    search_fields = ("title",)

    prepopulated_fields = {
        "slug": ("title",)
    }

    inlines = [MoviePosterInline]


@admin.register(Theater)
class TheaterAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "location",
    )


@admin.register(Screen)
class ScreenAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "theater",
    )


@admin.register(Show)
class ShowAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "movie",
        "screen",
        "show_datetime",
        "price",
    )

    list_filter = (
        "screen",
        "movie",
    )


@admin.register(Seat)
class SeatAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "screen",
        "row",
        "number",
    )

    list_filter = (
        "screen",
    )

    ordering = (
        "screen",
        "row",
        "number",
    )


class ReservationSeatInline(admin.TabularInline):
    model = ReservationSeat
    extra = 0


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "show",
        "status",
        "payment_status",
        "reserved_until",
        "is_expired",
        "created_at",
    )

    list_filter = (
        "status",
        "payment_status",
        "created_at",
    )

    search_fields = (
        "user__username",
        "show__movie__title",
    )

    readonly_fields = (
        "is_expired",
        "created_at",
        "updated_at",
    )

    inlines = [
        ReservationSeatInline,
    ]

    ordering = ["-created_at"]

    actions = ['release_expired', 'mark_as_cancelled']

    def release_expired(self, request, queryset):
        from .services import release_expired_reservations
        release_expired_reservations()
        self.message_user(request, "Expired reservations have been released.")
    release_expired.short_description = "Release all expired reservations"

    def mark_as_cancelled(self, request, queryset):
        count = queryset.update(status="CANCELLED", payment_status="FAILED")
        self.message_user(request, f"{count} reservations marked as cancelled.")
    mark_as_cancelled.short_description = "Mark selected reservations as cancelled"


@admin.register(ReservationSeat)
class ReservationSeatAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "reservation",
        "seat",
    )


# ---------------------------
# PAYMENT ADMIN
# ---------------------------

class PaymentTransactionInline(admin.TabularInline):
    model = PaymentTransaction
    extra = 0
    readonly_fields = ('transaction_type', 'gateway_transaction_id', 'amount', 'status', 'created_at')


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "gateway_order_id",
        "gateway_payment_id",
        "user",
        "booking",
        "status",
        "amount",
        "currency",
        "webhook_received",
        "created_at",
    )

    list_filter = (
        "status",
        "currency",
        "webhook_received",
        "created_at",
    )

    search_fields = (
        "gateway_order_id",
        "gateway_payment_id",
        "transaction_id",
        "user__username",
    )

    readonly_fields = (
        "gateway_order_id",
        "gateway_payment_id",
        "transaction_id",
        "gateway_response",
        "webhook_received",
        "webhook_received_at",
        "created_at",
        "updated_at",
    )

    inlines = [PaymentTransactionInline]

    ordering = ["-created_at"]

    actions = ['mark_as_refunded']

    def mark_as_refunded(self, request, queryset):
        from .payment_service import PaymentService
        count = 0
        for payment in queryset.filter(status='SUCCESS'):
            try:
                PaymentService.refund_payment(payment)
                count += 1
            except Exception as e:
                self.message_user(request, f"Error refunding payment {payment.gateway_order_id}: {str(e)}")
        self.message_user(request, f"{count} payments marked as refunded.")
    mark_as_refunded.short_description = "Mark selected payments as refunded"


@admin.register(PaymentTransaction)
class PaymentTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "payment",
        "transaction_type",
        "gateway_transaction_id",
        "amount",
        "status",
        "created_at",
    )

    list_filter = (
        "transaction_type",
        "status",
        "created_at",
    )

    search_fields = (
        "payment__gateway_order_id",
        "payment__gateway_payment_id",
        "gateway_transaction_id",
    )

    readonly_fields = (
        "payment",
        "transaction_type",
        "gateway_transaction_id",
        "amount",
        "status",
        "request_data",
        "response_data",
        "created_at",
    )

    ordering = ["-created_at"]


# ---------------------------
# BOOKING ADMIN
# ---------------------------

class BookingSeatInline(admin.TabularInline):
    model = BookingSeat
    extra = 0
    readonly_fields = ('seat', 'price')


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "booking_id",
        "user",
        "movie",
        "theatre",
        "screen",
        "show",
        "payment",
        "status",
        "total_amount",
        "seat_count",
        "created_at",
    )

    list_filter = (
        "status",
        "movie",
        "theatre",
        "created_at",
    )

    search_fields = (
        "booking_id",
        "user__username",
        "movie__title",
        "theatre__name",
        "payment__gateway_order_id",
    )

    readonly_fields = (
        "booking_id",
        "created_at",
        "updated_at",
    )

    inlines = [BookingSeatInline]

    ordering = ["-created_at"]

    actions = ['calculate_total_revenue']

    def calculate_total_revenue(self, request, queryset):
        total = queryset.aggregate(total=Sum('total_amount'))['total'] or 0
        count = queryset.count()
        self.message_user(request, f"Total revenue for {count} bookings: ₹{total}")
    calculate_total_revenue.short_description = "Calculate total revenue for selected bookings"


@admin.register(BookingSeat)
class BookingSeatAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "booking",
        "seat",
        "price",
    )

    list_filter = (
        "booking__movie",
        "booking__theatre",
    )

    search_fields = (
        "booking__booking_id",
        "seat__row",
        "seat__number",
    )

    readonly_fields = ("price",)