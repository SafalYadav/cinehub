from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404

from .models import Movie
from .recommendation_service import RecommendationService


@login_required
def user_recommendations(request):
    """
    Show personalized movie recommendations for the logged-in user.
    """
    recommendations = RecommendationService.get_user_recommendations(request.user, limit=12)
    
    context = {
        'recommendations': recommendations,
    }
    
    return render(request, 'movies/recommendations.html', context)


@login_required
def similar_movies(request, movie_id):
    """
    Show movies similar to a given movie.
    """
    movie = get_object_or_404(Movie, id=movie_id)
    similar_movies = RecommendationService.get_similar_movies(movie, limit=8)
    
    context = {
        'movie': movie,
        'similar_movies': similar_movies,
    }
    
    return render(request, 'movies/similar_movies.html', context)