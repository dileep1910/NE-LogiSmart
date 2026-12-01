
from django.urls import path
from . import views

app_name = "locations"

urlpatterns = [
    path("states/", views.get_states, name="get_states"),
    path("districts/", views.get_districts, name="get_districts"),
    path("locations/", views.get_locations, name="get_locations"),
]
