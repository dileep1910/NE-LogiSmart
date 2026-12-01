
from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import Q

from locations.models import Location


class Route(models.Model):
    TRANSPORT_CHOICES = [
        ("Road", "Road"),
        ("Rail", "Rail"),
        ("Air", "Air"),
    ]

    source = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="outgoing_routes",
        null=True,
        blank=True,
    )
    destination = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="incoming_routes",
        null=True,
        blank=True,
    )
    transport_type = models.CharField(max_length=20, choices=TRANSPORT_CHOICES)
    distance_km = models.FloatField(
        validators=[MinValueValidator(0.1)]
    )
    estimated_time_hours = models.FloatField(
        validators=[MinValueValidator(0.1)]
    )
    estimated_cost = models.FloatField(
        validators=[MinValueValidator(0)]
    )
    reliability_score = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        help_text="Reliability score from 1 to 100",
    )
    accessibility_score = models.PositiveIntegerField(
        default=50,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
        help_text="Accessibility score from 1 to 100",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.source} to {self.destination} ({self.transport_type})"


class VehicleCostProfile(models.Model):
    """
    Standard vehicle profiles have no owner.
    Customized profiles belong to an individual user.
    """

    VEHICLE_CATEGORIES = [
        ("truck", "Truck"),
        ("light_truck", "Light Truck"),
        ("van", "Van"),
        ("pickup", "Pickup"),
        ("other", "Other"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="vehicle_cost_profiles",
        null=True,
        blank=True,
    )
    base_profile = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        related_name="customized_profiles",
        null=True,
        blank=True,
    )
    vehicle_name = models.CharField(max_length=100)
    vehicle_category = models.CharField(
        max_length=20,
        choices=VEHICLE_CATEGORIES,
        default="truck",
    )
    max_payload_kg = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    mileage_kmpl = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
        help_text="Fuel efficiency in kilometres per litre",
    )
    average_speed_kmph = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=40.00,
        validators=[MinValueValidator(0.01)],
        help_text="Assumed average speed for planning estimates, not live traffic speed",
    )
    fuel_price_per_litre = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    maintenance_cost_per_km = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    driver_cost_per_hour = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    default_toll_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    other_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["vehicle_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["vehicle_name"],
                condition=Q(owner__isnull=True),
                name="unique_standard_vehicle_name",
            ),
            models.UniqueConstraint(
                fields=["owner", "vehicle_name"],
                condition=Q(owner__isnull=False),
                name="unique_user_vehicle_name",
            ),
        ]

    def __str__(self):
        if self.owner:
            return f"{self.vehicle_name} ({self.owner})"
        return f"{self.vehicle_name} (Standard)"


class RouteSearchHistory(models.Model):
    """
    Stores a user's route search and an immutable snapshot
    of the route alternatives and cost assumptions.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="route_search_history",
    )
    source = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="route_search_origins",
    )
    destination = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="route_search_destinations",
    )
    selected_preference = models.CharField(max_length=30)

    vehicle_profile = models.ForeignKey(
        VehicleCostProfile,
        on_delete=models.SET_NULL,
        related_name="searches",
        null=True,
        blank=True,
    )
    vehicle_name_snapshot = models.CharField(max_length=100, blank=True)
    cargo_weight_kg = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )

    mileage_kmpl = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0.01)],
    )
    average_speed_kmph = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0.01)],
    )
    fuel_price_per_litre = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    maintenance_cost_per_km = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    driver_cost_per_hour = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    toll_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    other_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )

    estimated_total_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    route_snapshot = models.JSONField(
        default=list,
        help_text="Snapshot of generated route alternatives and their estimates",
    )
    searched_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-searched_at"]
        indexes = [
            models.Index(fields=["user", "-searched_at"]),
        ]

    def __str__(self):
        return (
            f"{self.user} - {self.source} to {self.destination} "
            f"({self.searched_at:%Y-%m-%d %H:%M})"
        )


class SavedRoute(models.Model):
    """
    Stores a user's bookmarked route with a snapshot
    of the route and its estimated cost.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_routes",
    )
    search_history = models.ForeignKey(
        RouteSearchHistory,
        on_delete=models.SET_NULL,
        related_name="saved_routes",
        null=True,
        blank=True,
    )
    vehicle_profile = models.ForeignKey(
        VehicleCostProfile,
        on_delete=models.SET_NULL,
        related_name="saved_routes",
        null=True,
        blank=True,
    )
    route_name = models.CharField(max_length=150, blank=True)
    source = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="saved_route_origins",
    )
    destination = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="saved_route_destinations",
    )
    distance_km = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )
    estimated_total_cost = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    route_snapshot = models.JSONField(
        default=dict,
        help_text="Snapshot of the selected route and its cost estimate",
    )
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-saved_at"]
        indexes = [
            models.Index(fields=["user", "-saved_at"]),
        ]

    def __str__(self):
        name = self.route_name or f"{self.source} to {self.destination}"
        return f"{self.user} - {name}"
