from django.contrib import admin
from django.urls import path, include  # 1. Add 'include' here
from django.conf import settings
from django.conf.urls.static import static
from movies import admin_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("admin/analytics/", admin_views.analytics_dashboard, name="analytics_dashboard"),
    path("admin/analytics/api/", admin_views.analytics_api, name="analytics_api"),
    path("admin/analytics/export/", admin_views.export_analytics, name="export_analytics"),
    path("", include("movies.urls")),  # 2. Connect the movies app to root '/'
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)