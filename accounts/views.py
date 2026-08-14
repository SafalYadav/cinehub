from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Sum
from movies.models import Booking

User = get_user_model()


def register_view(request):
    if request.user.is_authenticated:
        return redirect('movie_list')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()

        if not username:
            username = email.split('@')[0] if email else ''

        if not username or not email or not password:
            messages.error(request, 'Please fill in all required fields.')
            return render(request, 'accounts/register.html')

        if password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'accounts/register.html')

        if User.objects.filter(username=username).exists():
            messages.error(request, 'A user with that username already exists.')
            return render(request, 'accounts/register.html')

        if User.objects.filter(email=email).exists():
            messages.error(request, 'A user with that email already exists.')
            return render(request, 'accounts/register.html')

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name
        )
        login(request, user)
        messages.success(request, f'Welcome to CineHub, {user.first_name or user.username}!')
        return redirect('movie_list')

    return render(request, 'accounts/register.html')


@login_required
def profile_view(request):
    user = request.user
    if request.method == 'POST':
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        new_password = request.POST.get('password', '').strip()

        if email:
            if User.objects.filter(email=email).exclude(id=user.id).exists():
                messages.error(request, 'That email is already in use by another account.')
            else:
                user.email = email
                user.first_name = first_name
                user.last_name = last_name
                if new_password:
                    user.set_password(new_password)
                    user.save()
                    login(request, user)
                else:
                    user.save()
                messages.success(request, 'Profile updated successfully!')
                return redirect('accounts:profile')
        else:
            messages.error(request, 'Email cannot be empty.')

    bookings = Booking.objects.filter(user=user).select_related('movie', 'theatre', 'screen', 'show', 'payment')
    confirmed_bookings = bookings.filter(status='CONFIRMED')
    total_spent = confirmed_bookings.aggregate(total=Sum('total_amount'))['total'] or 0
    movies_watched = confirmed_bookings.values('movie').distinct().count()

    context = {
        'user': user,
        'bookings': bookings,
        'total_spent': f"{total_spent:.2f}",
        'movies_watched': movies_watched,
    }
    return render(request, 'accounts/profile.html', context)
