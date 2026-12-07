
from django.urls import path

from . import views

app_name = "contact_messages"

urlpatterns = [
    path(
        "",
        views.admin_inbox,
        name="admin_inbox",
    ),
]
