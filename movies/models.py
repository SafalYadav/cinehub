import secrets
from datetime import timedelta
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify


def reservation_expiry():
    return timezone.now() + timedelta(minutes=2)


class Genre(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(blank=True, unique=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Language(models.Model):
    name = models.CharField(max_length=50)
    code = models.CharField(max_length=10, unique=True)

    def __str__(self):
        return self.name


class CastMember(models.Model):
    name = models.CharField(max_length=150)
    photo = models.ImageField(upload_to="cast/", blank=True, null=True)
    bio = models.TextField(blank=True)
    dob = models.DateField(blank=True, null=True)

    def __str__(self):
        return self.name


class Movie(models.Model):
    AGE_CHOICES = [
        ("U", "U"),
        ("U/A", "U/A"),
        ("A", "A"),
    ]

    title = models.CharField(max_length=255)
    slug = models.SlugField(blank=True, unique=True)
    genres = models.ManyToManyField(Genre)
    language = models.ForeignKey(
        Language,
        on_delete=models.CASCADE
    )
    cast = models.ManyToManyField(
        CastMember,
        blank=True
    )
    description = models.TextField()
    duration = models.PositiveIntegerField(
        help_text="Duration in minutes"
    )
    release_date = models.DateField()
    age_certification = models.CharField(
        max_length=10,
        choices=AGE_CHOICES
    )
    trailer_url = models.URLField()
    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        default=0
    )
    is_trending = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class MoviePoster(models.Model):
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name="posters"
    )
    image = models.ImageField(
        upload_to="movies/"
    )
    is_primary = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.movie.title} Poster"


# ---------------------------
# THEATER
# ---------------------------
class Theater(models.Model):
    name = models.CharField(max_length=200)
    location = models.CharField(max_length=255)

    def __str__(self):
        return self.name


Theatre = Theater



# ---------------------------
# SCREEN
# ---------------------------
class Screen(models.Model):
    theater = models.ForeignKey(
        Theater,
        on_delete=models.CASCADE,
        related_name="screens"
    )
    name = models.CharField(max_length=100)

    def __str__(self):
        return f"{self.theater.name} - {self.name}"


# ---------------------------
# SHOW
# ---------------------------
class Show(models.Model):
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name="shows"
    )
    screen = models.ForeignKey(
        Screen,
        on_delete=models.CASCADE,
        related_name="shows"
    )
    show_datetime = models.DateTimeField()
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2
    )

    def __str__(self):
        return f"{self.movie.title} ({self.show_datetime})"


# ---------------------------
# SEAT
# ---------------------------
class Seat(models.Model):
    screen = models.ForeignKey(
        Screen,
        on_delete=models.CASCADE,
        related_name="seats"
    )
    row = models.CharField(
        max_length=5
    )
    number = models.PositiveIntegerField()

    class Meta:
        ordering = ["row", "number"]
        unique_together = (
            "screen",
            "row",
            "number"
        )

    def __str__(self):
        return f"{self.row}{self.number}"


# ---------------------------
# RESERVATION
# ---------------------------
class Reservation(models.Model):
    STATUS_CHOICES = [
        ("RESERVED", "Reserved"),
        ("BOOKED", "Booked"),
        ("CANCELLED", "Cancelled"),
    ]
    PAYMENT_CHOICES = [
        ("PENDING", "Pending"),
        ("PAID", "Paid"),
        ("FAILED", "Failed"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reservations"
    )
    show = models.ForeignKey(
        Show,
        on_delete=models.CASCADE,
        related_name="reservations"
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="RESERVED"
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_CHOICES,
        default="PENDING"
    )
    reserved_until = models.DateTimeField(
        default=reservation_expiry
    )
    created_at = models.DateTimeField(
        auto_now_add=True
    )
    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_expired(self):
        return (
            self.status == "RESERVED"
            and timezone.now() > self.reserved_until
        )

    def __str__(self):
        return f"{self.user.username} | {self.show}"


# ---------------------------
# RESERVATION SEAT
# ---------------------------
class ReservationSeat(models.Model):
    reservation = models.ForeignKey(
        Reservation,
        on_delete=models.CASCADE,
        related_name="reserved_seats"
    )
    seat = models.ForeignKey(
        Seat,
        on_delete=models.CASCADE,
        related_name="reservation_seats"
    )

    class Meta:
        unique_together = ("reservation", "seat")

    def __str__(self):
        return f"{self.reservation} -> {self.seat}"


# ---------------------------
# PAYMENT MODELS
# ---------------------------
class Payment(models.Model):
    STATUS_CHOICES = [
        ("CREATED", "Created"),
        ("PENDING", "Pending"),
        ("SUCCESS", "Success"),
        ("FAILED", "Failed"),
        ("CANCELLED", "Cancelled"),
        ("REFUNDED", "Refunded"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="payments"
    )
    reservation = models.ForeignKey(
        Reservation,
        on_delete=models.CASCADE,
        related_name="payments"
    )
    gateway_order_id = models.CharField(
        max_length=100,
        unique=True,
        db_index=True
    )
    gateway_payment_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True
    )
    transaction_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="CREATED"
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    currency = models.CharField(
        max_length=3,
        default="INR"
    )
    gateway_response = models.JSONField(
        null=True,
        blank=True
    )
    webhook_received = models.BooleanField(
        default=False
    )
    webhook_received_at = models.DateTimeField(
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )
    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["reservation", "status"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.gateway_order_id} - {self.status}"


class PaymentTransaction(models.Model):
    TRANSACTION_TYPE_CHOICES = [
        ("ORDER_CREATED", "Order Created"),
        ("PAYMENT_INITIATED", "Payment Initiated"),
        ("PAYMENT_SUCCESS", "Payment Success"),
        ("PAYMENT_FAILED", "Payment Failed"),
        ("PAYMENT_CANCELLED", "Payment Cancelled"),
        ("REFUND_INITIATED", "Refund Initiated"),
        ("REFUND_SUCCESS", "Refund Success"),
        ("WEBHOOK_RECEIVED", "Webhook Received"),
    ]

    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name="transactions"
    )
    transaction_type = models.CharField(
        max_length=30,
        choices=TRANSACTION_TYPE_CHOICES
    )
    gateway_transaction_id = models.CharField(
        max_length=100,
        null=True,
        blank=True
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )
    status = models.CharField(
        max_length=20
    )
    request_data = models.JSONField(
        null=True,
        blank=True
    )
    response_data = models.JSONField(
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["payment", "transaction_type"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.payment.gateway_order_id} - {self.transaction_type}"


# ---------------------------
# BOOKING MODELS
# ---------------------------
class Booking(models.Model):
    STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("CONFIRMED", "Confirmed"),
        ("CANCELLED", "Cancelled"),
        ("FAILED", "Failed"),
    ]

    EMAIL_STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("SENT", "Sent"),
        ("FAILED", "Failed"),
        ("RETRYING", "Retrying"),
    ]

    booking_id = models.CharField(
        max_length=20,
        unique=True,
        db_index=True
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bookings"
    )
    movie = models.ForeignKey(
        Movie,
        on_delete=models.CASCADE,
        related_name="bookings"
    )
    theatre = models.ForeignKey(
        Theater,
        on_delete=models.CASCADE,
        related_name="bookings"
    )
    screen = models.ForeignKey(
        Screen,
        on_delete=models.CASCADE,
        related_name="bookings"
    )
    show = models.ForeignKey(
        Show,
        on_delete=models.CASCADE,
        related_name="bookings"
    )
    reservation = models.OneToOneField(
        Reservation,
        on_delete=models.CASCADE,
        related_name="booking",
        null=True,
        blank=True
    )
    payment = models.OneToOneField(
        Payment,
        on_delete=models.CASCADE,
        related_name="booking",
        null=True,
        blank=True
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="PENDING"
    )
    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    seat_count = models.PositiveIntegerField(
        default=0
    )
    ticket_generated = models.BooleanField(
        default=False
    )
    ticket_generated_at = models.DateTimeField(
        null=True,
        blank=True
    )
    ticket_path = models.CharField(
        max_length=255,
        null=True,
        blank=True
    )
    email_sent = models.BooleanField(
        default=False
    )
    email_sent_at = models.DateTimeField(
        null=True,
        blank=True
    )
    email_status = models.CharField(
        max_length=20,
        choices=EMAIL_STATUS_CHOICES,
        default="PENDING"
    )
    email_retry_count = models.PositiveIntegerField(
        default=0
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )
    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["movie", "status"]),
            models.Index(fields=["theatre", "status"]),
            models.Index(fields=["show", "status"]),
            models.Index(fields=["created_at"]),
            models.Index(fields=["booking_id"]),
        ]

    def __str__(self):
        return f"{self.booking_id} - {self.movie.title}"


class BookingSeat(models.Model):
    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="booking_seats"
    )
    seat = models.ForeignKey(
        Seat,
        on_delete=models.CASCADE,
        related_name="booking_seats"
    )
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2
    )

    class Meta:
        unique_together = ("booking", "seat")
        indexes = [
            models.Index(fields=["booking", "seat"]),
        ]

    def __str__(self):
        return f"{self.booking.booking_id} - {self.seat}"