
from django.urls import path
from . import views

urlpatterns = [
    path("route-planner/", views.route_planner, name="route_planner"),

    path(
        "fuel-emergency/",
        views.fuel_emergency,
        name="fuel_emergency",
    ),

    path(
        "cost-estimator/",
        views.cost_estimator,
        name="cost_estimator",
    ),

    path("save-route/", views.save_route, name="save_route"),
    path("history/", views.route_history, name="route_history"),
    path("saved-routes/", views.saved_routes, name="saved_routes"),
    path(
        "saved-routes/<int:saved_route_id>/delete/",
        views.delete_saved_route,
        name="delete_saved_route",
    ),
]
