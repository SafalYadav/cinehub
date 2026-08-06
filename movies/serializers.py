from rest_framework import serializers
from .models import (
    Movie, Theater, Screen, Show, Seat, Reservation, 
    ReservationSeat, Payment, PaymentTransaction, Booking, BookingSeat
)


class MovieSerializer(serializers.ModelSerializer):
    class Meta:
        model = Movie
        fields = ['id', 'title', 'slug', 'description', 'duration', 
                  'release_date', 'age_certification', 'trailer_url', 
                  'average_rating', 'is_trending']
        read_only_fields = ['slug']


class TheaterSerializer(serializers.ModelSerializer):
    class Meta:
        model = Theater
        fields = ['id', 'name', 'location']


class ScreenSerializer(serializers.ModelSerializer):
    theater_name = serializers.CharField(source='theater.name', read_only=True)
    
    class Meta:
        model = Screen
        fields = ['id', 'name', 'theater', 'theater_name']


class ShowSerializer(serializers.ModelSerializer):
    movie_title = serializers.CharField(source='movie.title', read_only=True)
    screen_name = serializers.CharField(source='screen.name', read_only=True)
    theater_name = serializers.CharField(source='screen.theater.name', read_only=True)
    
    class Meta:
        model = Show
        fields = ['id', 'movie', 'movie_title', 'screen', 'screen_name', 
                  'theater_name', 'show_datetime', 'price']


class SeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seat
        fields = ['id', 'screen', 'row', 'number']


class ReservationSeatSerializer(serializers.ModelSerializer):
    seat_row = serializers.CharField(source='seat.row', read_only=True)
    seat_number = serializers.IntegerField(source='seat.number', read_only=True)
    
    class Meta:
        model = ReservationSeat
        fields = ['id', 'seat', 'seat_row', 'seat_number']


class ReservationSerializer(serializers.ModelSerializer):
    reserved_seats = ReservationSeatSerializer(many=True, read_only=True)
    movie_title = serializers.CharField(source='show.movie.title', read_only=True)
    theatre_name = serializers.CharField(source='show.screen.theater.name', read_only=True)
    screen_name = serializers.CharField(source='show.screen.name', read_only=True)
    show_datetime = serializers.DateTimeField(source='show.show_datetime', read_only=True)
    
    class Meta:
        model = Reservation
        fields = ['id', 'user', 'show', 'movie_title', 'theatre_name', 
                  'screen_name', 'show_datetime', 'status', 'payment_status', 
                  'reserved_until', 'reserved_seats', 'created_at', 'updated_at']
        read_only_fields = ['user', 'created_at', 'updated_at']


class PaymentTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentTransaction
        fields = ['id', 'payment', 'transaction_type', 'gateway_transaction_id', 
                  'amount', 'status', 'created_at']
        read_only_fields = ['created_at']


class PaymentSerializer(serializers.ModelSerializer):
    transactions = PaymentTransactionSerializer(many=True, read_only=True)
    movie_title = serializers.CharField(source='reservation.show.movie.title', read_only=True)
    
    class Meta:
        model = Payment
        fields = ['id', 'user', 'reservation', 'movie_title', 'gateway_order_id', 
                  'gateway_payment_id', 'transaction_id', 'status', 'amount', 
                  'currency', 'gateway_response', 'webhook_received', 
                  'webhook_received_at', 'transactions', 'created_at', 'updated_at']
        read_only_fields = ['user', 'gateway_order_id', 'gateway_payment_id', 
                           'transaction_id', 'created_at', 'updated_at']


class BookingSeatSerializer(serializers.ModelSerializer):
    seat_row = serializers.CharField(source='seat.row', read_only=True)
    seat_number = serializers.IntegerField(source='seat.number', read_only=True)
    
    class Meta:
        model = BookingSeat
        fields = ['id', 'seat', 'seat_row', 'seat_number', 'price']


class BookingSerializer(serializers.ModelSerializer):
    booking_seats = BookingSeatSerializer(many=True, read_only=True)
    movie_title = serializers.CharField(source='movie.title', read_only=True)
    theatre_name = serializers.CharField(source='theatre.name', read_only=True)
    screen_name = serializers.CharField(source='screen.name', read_only=True)
    show_datetime = serializers.DateTimeField(source='show.show_datetime', read_only=True)
    payment_status = serializers.CharField(source='payment.status', read_only=True)
    
    class Meta:
        model = Booking
        fields = ['id', 'booking_id', 'user', 'movie', 'movie_title', 
                  'theatre', 'theatre_name', 'screen', 'screen_name', 
                  'show', 'show_datetime', 'reservation', 'payment', 
                  'payment_status', 'status', 'total_amount', 'seat_count', 
                  'booking_seats', 'created_at', 'updated_at']
        read_only_fields = ['user', 'booking_id', 'created_at', 'updated_at']


class CreatePaymentOrderSerializer(serializers.Serializer):
    reservation_id = serializers.IntegerField()


class RetryPaymentSerializer(serializers.Serializer):
    reservation_id = serializers.IntegerField()


class WebhookSerializer(serializers.Serializer):
    event = serializers.CharField()
    payload = serializers.DictField()
    signature = serializers.CharField(required=False)


class PaymentSimulationSerializer(serializers.Serializer):
    payment_id = serializers.CharField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)