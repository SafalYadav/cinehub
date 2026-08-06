from django.db.models import Count, Q, F, Case, When, Value, IntegerField
from django.utils import timezone
from datetime import timedelta

from .models import Movie, Booking, Genre, Language


class RecommendationService:
    """
    Recommendation engine for personalized movie suggestions.
    """
    
    @staticmethod
    def get_user_recommendations(user, limit=10):
        """
        Get personalized movie recommendations for a user.
        
        Args:
            user: User instance
            limit: Number of recommendations to return
        
        Returns:
            QuerySet of recommended movies
        """
        # Get user's booking history
        user_bookings = Booking.objects.filter(
            user=user,
            status='CONFIRMED'
        ).select_related('movie', 'movie__language').prefetch_related('movie__genres')
        
        # If user has no booking history, return trending movies
        if not user_bookings.exists():
            return RecommendationService._get_trending_movies(limit)
        
        # Get user's preferences from booking history
        preferred_genres = RecommendationService._get_preferred_genres(user)
        preferred_languages = RecommendationService._get_preferred_languages(user)
        recently_watched = RecommendationService._get_recently_watched(user)
        
        # Get movies not yet watched by user
        watched_movie_ids = user_bookings.values_list('movie_id', flat=True)
        
        # Build recommendation query
        recommended_movies = Movie.objects.exclude(
            id__in=watched_movie_ids
        ).select_related('language').prefetch_related('genres')
        
        # Score movies based on multiple factors
        recommended_movies = recommended_movies.annotate(
            # Genre match score
            genre_score=Case(
                *[When(genres__name=genre, then=Value(1)) for genre in preferred_genres],
                default=Value(0),
                output_field=IntegerField()
            ),
            # Language match score
            language_score=Case(
                *[When(language__code=lang, then=Value(1)) for lang in preferred_languages],
                default=Value(0),
                output_field=IntegerField()
            ),
            # Trending score
            trending_score=Case(
                When(is_trending=True, then=Value(1)),
                default=Value(0),
                output_field=IntegerField()
            ),
            # New release score (within last 30 days)
            new_release_score=Case(
                When(release_date__gte=timezone.now() - timedelta(days=30), then=Value(1)),
                default=Value(0),
                output_field=IntegerField()
            ),
        ).annotate(
            total_score=F('genre_score') + F('language_score') + F('trending_score') + F('new_release_score')
        ).order_by('-total_score', '-average_rating', '-release_date')
        
        return recommended_movies[:limit]
    
    @staticmethod
    def _get_preferred_genres(user, limit=3):
        """Get user's most frequently watched genres."""
        from django.db.models import Count
        
        genre_counts = Genre.objects.filter(
            movie__bookings__user=user,
            movie__bookings__status='CONFIRMED'
        ).annotate(
            booking_count=Count('movie__bookings')
        ).order_by('-booking_count')[:limit]
        
        return [genre.name for genre in genre_counts]
    
    @staticmethod
    def _get_preferred_languages(user, limit=2):
        """Get user's most frequently watched languages."""
        from django.db.models import Count
        
        language_counts = Language.objects.filter(
            movie__bookings__user=user,
            movie__bookings__status='CONFIRMED'
        ).annotate(
            booking_count=Count('movie__bookings')
        ).order_by('-booking_count')[:limit]
        
        return [lang.code for lang in language_counts]
    
    @staticmethod
    def _get_recently_watched(user, limit=5):
        """Get user's recently watched movies."""
        recent_bookings = Booking.objects.filter(
            user=user,
            status='CONFIRMED'
        ).select_related('movie').order_by('-created_at')[:limit]
        
        return [booking.movie for booking in recent_bookings]
    
    @staticmethod
    def _get_trending_movies(limit=10):
        """Get trending movies for new users."""
        return Movie.objects.filter(
            is_trending=True
        ).select_related('language').prefetch_related('genres').order_by('-average_rating')[:limit]
    
    @staticmethod
    def get_similar_movies(movie, limit=8):
        """
        Get movies similar to a given movie.
        
        Args:
            movie: Movie instance
            limit: Number of similar movies to return
        
        Returns:
            QuerySet of similar movies
        """
        # Get genres of the given movie
        movie_genres = movie.genres.values_list('name', flat=True)
        
        # Get movies with similar genres
        similar_movies = Movie.objects.filter(
            genres__name__in=movie_genres
        ).exclude(
            id=movie.id
        ).select_related('language').prefetch_related('genres').annotate(
            genre_match_count=Count('genres')
        ).filter(
            genres__name__in=movie_genres
        ).order_by('-genre_match_count', '-average_rating').distinct()[:limit]
        
        return similar_movies
    
    @staticmethod
    def get_movies_by_genre(genre_name, limit=10):
        """Get top movies in a specific genre."""
        return Movie.objects.filter(
            genres__name=genre_name
        ).select_related('language').prefetch_related('genres').order_by('-average_rating')[:limit]
    
    @staticmethod
    def get_upcoming_releases(limit=10):
        """Get upcoming movie releases."""
        return Movie.objects.filter(
            release_date__gt=timezone.now()
        ).select_related('language').prefetch_related('genres').order_by('release_date')[:limit]