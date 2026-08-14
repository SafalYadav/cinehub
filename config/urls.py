from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from movies import admin_views

urlpatterns = [
    # Custom Admin Analytics Dashboard (must precede default admin catch-all)
    path("admin/analytics/", admin_views.analytics_dashboard, name="analytics_dashboard"),
    path("admin/analytics/api/", admin_views.analytics_api, name="analytics_api"),
    path("admin/analytics/export/", admin_views.export_analytics, name="export_analytics"),
    path("admin/", admin.site.urls),
    path("", include("movies.urls")),
    path("accounts/", include("accounts.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)