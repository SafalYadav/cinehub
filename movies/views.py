from django.shortcuts import render, get_object_or_404

from .models import Movie


def movie_list(request):
    movies = Movie.objects.all()

    trending_movies = Movie.objects.filter(
        is_trending=True
    )

    return render(
        request,
        "movies/movie_list.html",
        {
            "movies": movies,
            "trending_movies": trending_movies,
        },
    )


def movie_detail(request, pk):

    movie = get_object_or_404(
        Movie,
        pk=pk
    )

    recommended_movies = Movie.objects.filter(
        genres__in=movie.genres.all()
    ).exclude(
        id=movie.id
    ).distinct()[:4]

    show = movie.shows.first()

    return render(
        request,
        "movies/movie_detail.html",
        {
            "movie": movie,
            "recommended_movies": recommended_movies,
            "show": show,
        },
    )