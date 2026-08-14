from django.contrib.auth.decorators import login_required
from django.db.models import Q, Count, Avg, Case, When, IntegerField
from django.shortcuts import render
from django.utils import timezone
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

from .models import Movie, Genre, Language, Theater, Show


def movie_discovery(request):
    """
    Movie discovery page with advanced search, filters, and sorting.
    """
    # Get all movies with optimized queries
    movies = Movie.objects.annotate(
        booking_count=Count('bookings', filter=Q(bookings__status='CONFIRMED')),
        avg_rating=Avg('bookings__payment__amount')  # Using payment amount as proxy for rating
    ).select_related('language').prefetch_related('genres')
    
    # Search functionality
    search_query = request.GET.get('search', '')
    if search_query:
        movies = movies.filter(
            Q(title__icontains=search_query) |
            Q(description__icontains=search_query)
        )
    
    # Filters
    genre_filter = request.GET.get('genre')
    if genre_filter:
        movies = movies.filter(genres__name=genre_filter)
    
    language_filter = request.GET.get('language')
    if language_filter:
        movies = movies.filter(language__code=language_filter)
    
    city_filter = request.GET.get('city')
    if city_filter:
        movies = movies.filter(shows__screen__theater__location__icontains=city_filter).distinct()
    
    theatre_filter = request.GET.get('theatre')
    if theatre_filter:
        movies = movies.filter(shows__screen__theater__name=theatre_filter).distinct()
    
    rating_filter = request.GET.get('rating')
    if rating_filter:
        try:
            movies = movies.filter(average_rating__gte=float(rating_filter))
        except (ValueError, TypeError):
            pass
    
    # Date filter for show timing
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    if date_from:
        movies = movies.filter(shows__show_datetime__gte=date_from).distinct()
    if date_to:
        movies = movies.filter(shows__show_datetime__lte=date_to).distinct()
    
    # Sorting
    sort_by = request.GET.get('sort', 'popularity')
    if sort_by == 'popularity':
        movies = movies.annotate(
            popularity_score=Count('bookings') + Count('shows')
        ).order_by('-popularity_score', '-is_trending')
    elif sort_by == 'newest':
        movies = movies.order_by('-release_date')
    elif sort_by == 'rating':
        movies = movies.order_by('-average_rating')
    elif sort_by == 'price_low':
        movies = movies.annotate(
            min_price=Case(
                When(shows__isnull=False, then='shows__price'),
                default=999999
            )
        ).order_by('min_price')
    elif sort_by == 'price_high':
        movies = movies.annotate(
            max_price=Case(
                When(shows__isnull=False, then='shows__price'),
                default=0
            )
        ).order_by('-max_price')
    
    # Get filter options for dropdowns
    genres = Genre.objects.all()
    languages = Language.objects.all()
    theatres = Theater.objects.all()
    
    # Pagination
    page = request.GET.get('page', 1)
    paginator = Paginator(movies, 12)  # 12 movies per page
    
    try:
        movies_page = paginator.page(page)
    except PageNotAnInteger:
        movies_page = paginator.page(1)
    except EmptyPage:
        movies_page = paginator.page(paginator.num_pages)
    
    context = {
        'movies': movies_page,
        'genres': genres,
        'languages': languages,
        'theatres': theatres,
        'search_query': search_query,
        'selected_genre': genre_filter,
        'selected_language': language_filter,
        'selected_city': city_filter,
        'selected_theatre': theatre_filter,
        'selected_rating': rating_filter,
        'selected_sort': sort_by,
        'date_from': date_from,
        'date_to': date_to,
        'total_results': movies.count(),
    }
    
    return render(request, 'movies/movie_discovery.html', context)


@login_required
def movie_search(request):
    """
    AJAX endpoint for dynamic search results.
    """
    search_query = request.GET.get('q', '')
    
    if not search_query:
        from django.http import JsonResponse
        return JsonResponse({'results': []})
    
    movies = Movie.objects.filter(
        Q(title__icontains=search_query) |
        Q(description__icontains=search_query)
    ).select_related('language')[:10]
    
    results = []
    for movie in movies:
        results.append({
            'id': movie.id,
            'title': movie.title,
            'poster': movie.posters.first().image.url if movie.posters.exists() else None,
            'rating': str(movie.average_rating),
            'release_date': movie.release_date.strftime('%Y-%m-%d'),
        })
    
    from django.http import JsonResponse
    return JsonResponse({'results': results})