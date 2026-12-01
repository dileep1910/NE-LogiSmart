
from django.contrib import admin

from .models import (
    Route,
    VehicleCostProfile,
    RouteSearchHistory,
    SavedRoute,
)


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = (
        "source",
        "destination",
        "transport_type",
        "distance_km",
        "estimated_time_hours",
        "estimated_cost",
        "reliability_score",
        "accessibility_score",
    )

    list_filter = (
        "transport_type",
        "source",
        "destination",
    )

    search_fields = (
        "source__name",
        "destination__name",
    )

    ordering = ("source", "destination")


@admin.register(VehicleCostProfile)
class VehicleCostProfileAdmin(admin.ModelAdmin):
    list_display = (
        "vehicle_name",
        "vehicle_category",
        "owner",
        "max_payload_kg",
        "mileage_kmpl",
        "average_speed_kmph",
        "fuel_price_per_litre",
        "is_active",
    )

    list_filter = (
        "vehicle_category",
        "is_active",
    )

    search_fields = (
        "vehicle_name",
        "owner__username",
    )

    ordering = ("vehicle_name",)

    fieldsets = (
        (
            "Vehicle Information",
            {
                "fields": (
                    "vehicle_name",
                    "vehicle_category",
                    "owner",
                    "base_profile",
                    "is_active",
                )
            },
        ),
        (
            "Vehicle Capacity and Performance",
            {
                "fields": (
                    "max_payload_kg",
                    "mileage_kmpl",
                    "average_speed_kmph",
                )
            },
        ),
        (
            "Operating Costs (INR)",
            {
                "fields": (
                    "fuel_price_per_litre",
                    "maintenance_cost_per_km",
                    "driver_cost_per_hour",
                    "default_toll_cost",
                    "other_cost",
                )
            },
        ),
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )


@admin.register(RouteSearchHistory)
class RouteSearchHistoryAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "source",
        "destination",
        "selected_preference",
        "vehicle_name_snapshot",
        "estimated_total_cost",
        "searched_at",
    )

    list_filter = (
        "selected_preference",
        "searched_at",
    )

    search_fields = (
        "user__username",
        "source__name",
        "destination__name",
        "vehicle_name_snapshot",
    )

    date_hierarchy = "searched_at"

    ordering = ("-searched_at",)

    list_select_related = (
        "user",
        "source",
        "destination",
        "vehicle_profile",
    )

    readonly_fields = (
        "user",
        "source",
        "destination",
        "selected_preference",
        "vehicle_profile",
        "vehicle_name_snapshot",
        "cargo_weight_kg",
        "mileage_kmpl",
        "average_speed_kmph",
        "fuel_price_per_litre",
        "maintenance_cost_per_km",
        "driver_cost_per_hour",
        "toll_cost",
        "other_cost",
        "estimated_total_cost",
        "route_snapshot",
        "searched_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SavedRoute)
class SavedRouteAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "route_name",
        "source",
        "destination",
        "distance_km",
        "estimated_total_cost",
        "saved_at",
    )

    list_filter = (
        "saved_at",
    )

    search_fields = (
        "user__username",
        "route_name",
        "source__name",
        "destination__name",
    )

    date_hierarchy = "saved_at"

    ordering = ("-saved_at",)

    list_select_related = (
        "user",
        "source",
        "destination",
        "vehicle_profile",
        "search_history",
    )

    readonly_fields = (
        "user",
        "search_history",
        "vehicle_profile",
        "route_name",
        "source",
        "destination",
        "distance_km",
        "estimated_total_cost",
        "route_snapshot",
        "saved_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
