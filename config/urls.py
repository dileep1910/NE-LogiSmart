
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from . import views


urlpatterns = [
    path("admin/", admin.site.urls),

    # Homepage
    path("", views.home, name="home"),

    # Accounts
    path("accounts/", include("accounts.urls")),

    # Logistics
    path("logistics/", include("logistics.urls")),

    # News and Incidents
    path("news/", include("news.urls")),

    # Locations
    path("locations/", include("locations.urls")),

    # Admin Contact Inbox
    path(
        "contact-messages/",
        include("contact_messages.urls"),
    ),
]


# Serve uploaded media files during development only
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
