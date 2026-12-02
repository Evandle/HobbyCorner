"""
URL configuration for HobbyCorner project.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", include("apps.login.urls")),
    path("register/", include("apps.register.urls")),
    path("profile/", include("apps.profile.urls")),
    path("settings/", include("apps.user_settings.urls")),
    path("hubs/", include("apps.hubs.urls")),
    path("chat/", include("apps.chat.urls")),
    path("discover/", include("apps.discovery.urls")),
    path("", include("apps.safety.urls")),
    path("", include("apps.ratings.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("", include("apps.home.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
