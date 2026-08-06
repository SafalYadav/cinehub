from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes, action
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from .models import (
    Movie, Theater, Screen, Show, Seat, Reservation,
    ReservationSeat, Payment, Booking, BookingSeat
)
from .serializers import (
    MovieSerializer, TheaterSerializer, ScreenSerializer, ShowSerializer,
    SeatSerializer, ReservationSerializer, PaymentSerializer,
    BookingSerializer, CreatePaymentOrderSerializer, RetryPaymentSerializer,
    WebhookSerializer, PaymentSimulationSerializer
)
from .payment_service import PaymentService, BookingService
from .services import reserve_seats, release_expired_reservations
from .analytics import AnalyticsService


class MovieViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for movies."""
    queryset = Movie.objects.all()
    serializer_class = MovieSerializer
    permission_classes = [IsAuthenticated]


class TheaterViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for theaters."""
    queryset = Theater.objects.all()
    serializer_class = TheaterSerializer
    permission_classes = [IsAuthenticated]


class ScreenViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for screens."""
    queryset = Screen.objects.select_related('theater').all()
    serializer_class = ScreenSerializer
    permission_classes = [IsAuthenticated]


class ShowViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for shows."""
    queryset = Show.objects.select_related('movie', 'screen', 'screen__theater').all()
    serializer_class = ShowSerializer
    permission_classes = [IsAuthenticated]


class SeatViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for seats."""
    queryset = Seat.objects.select_related('screen').all()
    serializer_class = SeatSerializer
    permission_classes = [IsAuthenticated]


class ReservationViewSet(viewsets.ModelViewSet):
    """API endpoint for reservations."""
    serializer_class = ReservationSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Reservation.objects.filter(user=self.request.user).select_related(
            'show__movie', 'show__screen', 'show__screen__theater'
        ).prefetch_related('reserved_seats__seat')
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
    
    @action(detail=False, methods=['post'])
    def reserve_seats(self, request):
        """Reserve seats for a show."""
        show_id = request.data.get('show_id')
        seat_ids = request.data.get('seat_ids')
        
        if not show_id or not seat_ids:
            return Response(
                {'error': 'show_id and seat_ids are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            from .models import Show
            show = get_object_or_404(Show, id=show_id)
            reservation = reserve_seats(request.user, show, seat_ids)
            serializer = self.get_serializer(reservation)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for payments."""
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Payment.objects.filter(user=self.request.user).select_related(
            'reservation__show__movie'
        ).prefetch_related('transactions')
    
    @action(detail=False, methods=['post'])
    def create_order(self, request):
        """Create a payment order."""
        serializer = CreatePaymentOrderSerializer(data=request.data)
        if serializer.is_valid():
            try:
                reservation_id = serializer.validated_data['reservation_id']
                from .models import Reservation
                reservation = get_object_or_404(
                    Reservation,
                    id=reservation_id,
                    user=request.user,
                    status="RESERVED"
                )
                
                # Check if reservation is expired
                if reservation.is_expired:
                    return Response(
                        {'error': 'Reservation expired'},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                
                # Calculate amount
                seat_count = reservation.reserved_seats.count()
                amount = reservation.show.price * seat_count
                
                # Create payment order
                payment = PaymentService.create_payment_order(reservation, amount)
                
                # Initiate payment
                payment = PaymentService.initiate_payment(payment)
                
                return Response({
                    'order_id': payment.gateway_order_id,
                    'payment_id': payment.gateway_payment_id,
                    'amount': float(payment.amount),
                    'currency': payment.currency
                }, status=status.HTTP_201_CREATED)
            except Exception as e:
                return Response(
                    {'error': str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=False, methods=['post'])
    def retry(self, request):
        """Retry payment for a failed reservation."""
        serializer = RetryPaymentSerializer(data=request.data)
        if serializer.is_valid():
            try:
                reservation_id = serializer.validated_data['reservation_id']
                from .models import Reservation
                reservation = get_object_or_404(
                    Reservation,
                    id=reservation_id,
                    user=request.user
                )
                
                # Retry payment
                payment = PaymentService.retry_payment(reservation)
                
                # Initiate payment
                payment = PaymentService.initiate_payment(payment)
                
                return Response({
                    'order_id': payment.gateway_order_id,
                    'payment_id': payment.gateway_payment_id,
                    'amount': float(payment.amount),
                    'currency': payment.currency
                }, status=status.HTTP_201_CREATED)
            except Exception as e:
                return Response(
                    {'error': str(e)},
                    status=status.HTTP_400_BAD_REQUEST
                )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class BookingViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for bookings."""
    serializer_class = BookingSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Booking.objects.filter(user=self.request.user).select_related(
            'movie', 'theatre', 'screen', 'show', 'payment', 'reservation'
        ).prefetch_related('booking_seats__seat')
    
    @action(detail=False, methods=['get'])
    def history(self, request):
        """Get booking history."""
        bookings = BookingService.get_user_bookings(request.user)
        serializer = self.get_serializer(bookings, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def details(self, request, pk=None):
        """Get booking details."""
        try:
            booking = BookingService.get_booking_details(pk)
            if booking.user != request.user:
                return Response(
                    {'error': 'Permission denied'},
                    status=status.HTTP_403_FORBIDDEN
                )
            serializer = self.get_serializer(booking)
            return Response(serializer.data)
        except Booking.DoesNotExist:
            return Response(
                {'error': 'Booking not found'},
                status=status.HTTP_404_NOT_FOUND
            )


# Admin-only API endpoints
@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_summary(request):
    """Get analytics summary (admin only)."""
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    summary = AnalyticsService.get_dashboard_summary(start_date, end_date)
    return Response(summary)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_revenue(request):
    """Get revenue analytics (admin only)."""
    period = request.query_params.get('period', 'daily')
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    data = AnalyticsService.get_revenue_by_period(period, start_date, end_date)
    return Response(list(data))


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_booking_trend(request):
    """Get booking trend (admin only)."""
    days = int(request.query_params.get('days', 30))
    data = AnalyticsService.get_booking_trend(days)
    return Response(list(data))


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_most_booked_movies(request):
    """Get most booked movies (admin only)."""
    limit = int(request.query_params.get('limit', 10))
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    data = AnalyticsService.get_most_booked_movies(limit, start_date, end_date)
    return Response(list(data))


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_top_theatres(request):
    """Get top theatres (admin only)."""
    limit = int(request.query_params.get('limit', 10))
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    data = AnalyticsService.get_top_theatres(limit, start_date, end_date)
    return Response(list(data))


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_peak_hours(request):
    """Get peak booking hours (admin only)."""
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    data = AnalyticsService.get_peak_booking_hours(start_date, end_date)
    return Response(list(data))


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_cancellation_stats(request):
    """Get cancellation statistics (admin only)."""
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    data = AnalyticsService.get_cancellation_statistics(start_date, end_date)
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_refund_stats(request):
    """Get refund statistics (admin only)."""
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    data = AnalyticsService.get_refund_statistics(start_date, end_date)
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_user_growth(request):
    """Get user growth (admin only)."""
    days = int(request.query_params.get('days', 30))
    data = AnalyticsService.get_user_growth(days)
    return Response(list(data))


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_avg_booking_value(request):
    """Get average booking value (admin only)."""
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    data = AnalyticsService.get_average_booking_value(start_date, end_date)
    return Response(data)


@api_view(['GET'])
@permission_classes([IsAdminUser])
def analytics_occupancy(request):
    """Get occupancy rate (admin only)."""
    start_date = request.query_params.get('start_date')
    end_date = request.query_params.get('end_date')
    
    data = AnalyticsService.get_occupancy_rate(start_date, end_date)
    return Response(data)


# Webhook endpoint (no authentication required)
@api_view(['POST'])
@permission_classes([])
def payment_webhook_api(request):
    """Handle payment webhook from gateway."""
    serializer = WebhookSerializer(data=request.data)
    if serializer.is_valid():
        payload = serializer.validated_data
        signature = request.headers.get('X-Webhook-Signature', '')
        
        # Process webhook
        success, message = PaymentService.process_webhook(payload, signature)
        
        if success:
            return Response({'success': True, 'message': message})
        else:
            return Response(
                {'success': False, 'error': message},
                status=status.HTTP_400_BAD_REQUEST
            )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# Simulation endpoints (for testing)
@api_view(['POST'])
@permission_classes([IsAdminUser])
def simulate_payment_success(request):
    """Simulate successful payment (admin only)."""
    serializer = PaymentSimulationSerializer(data=request.data)
    if serializer.is_valid():
        try:
            payment_id = serializer.validated_data['payment_id']
            payment = get_object_or_404(Payment, gateway_payment_id=payment_id)
            
            # Process payment in gateway
            from .payment_gateway import mock_gateway
            mock_gateway.process_payment(payment_id, success=True)
            
            # Generate and send webhook
            webhook_payload, signature = mock_gateway.generate_webhook_payload(payment_id, "payment.captured")
            
            # Process webhook
            success, message = PaymentService.process_webhook(
                webhook_payload,
                signature
            )
            
            if success:
                return Response({'success': True, 'message': message})
            else:
                return Response(
                    {'success': False, 'error': message},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([IsAdminUser])
def simulate_payment_failure(request):
    """Simulate failed payment (admin only)."""
    serializer = PaymentSimulationSerializer(data=request.data)
    if serializer.is_valid():
        try:
            payment_id = serializer.validated_data['payment_id']
            payment = get_object_or_404(Payment, gateway_payment_id=payment_id)
            
            # Process payment in gateway
            from .payment_gateway import mock_gateway
            mock_gateway.process_payment(payment_id, success=False)
            
            # Generate and send webhook
            webhook_payload, signature = mock_gateway.generate_webhook_payload(payment_id, "payment.failed")
            
            # Process webhook
            success, message = PaymentService.process_webhook(
                webhook_payload,
                signature
            )
            
            if success:
                return Response({'success': True, 'message': message})
            else:
                return Response(
                    {'success': False, 'error': message},
                    status=status.HTTP_400_BAD_REQUEST
                )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)