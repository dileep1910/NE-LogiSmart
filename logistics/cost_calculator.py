
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


MONEY_PLACES = Decimal("0.01")


class CostCalculationError(ValueError):
    """Raised when vehicle or cost calculation inputs are invalid."""


def _decimal(value, field_name):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise CostCalculationError(f"Invalid value for {field_name}.")

    if not result.is_finite():
        raise CostCalculationError(
            f"{field_name} must be a finite number."
        )

    return result


def _money(value):
    return value.quantize(
        MONEY_PLACES,
        rounding=ROUND_HALF_UP,
    )


def validate_vehicle_capacity(cargo_weight_kg, max_payload_kg):
    cargo_weight = _decimal(cargo_weight_kg, "Cargo weight")
    capacity = _decimal(max_payload_kg, "Vehicle capacity")

    if cargo_weight < 0:
        raise CostCalculationError(
            "Cargo weight cannot be negative."
        )

    if capacity <= 0:
        raise CostCalculationError(
            "Vehicle capacity must be greater than zero."
        )

    if cargo_weight > capacity:
        raise CostCalculationError(
            f"Cargo weight ({cargo_weight} kg) exceeds vehicle "
            f"capacity ({capacity} kg)."
        )

    return {
        "valid": True,
        "cargo_weight_kg": float(cargo_weight),
        "max_payload_kg": float(capacity),
        "remaining_capacity_kg": float(capacity - cargo_weight),
    }


def calculate_route_cost(
    distance_km,
    estimated_time_hours,
    vehicle_profile,
    cargo_weight_kg=0,
):
    """Calculate estimated operating cost for one route."""

    def get_value(field):
        if isinstance(vehicle_profile, dict):
            return vehicle_profile.get(field)

        return getattr(vehicle_profile, field, None)

    distance = _decimal(distance_km, "Distance")
    duration = _decimal(
        estimated_time_hours,
        "Estimated travel time",
    )

    if distance <= 0:
        raise CostCalculationError(
            "Route distance must be greater than zero."
        )

    if duration < 0:
        raise CostCalculationError(
            "Travel time cannot be negative."
        )

    capacity_result = validate_vehicle_capacity(
        cargo_weight_kg,
        get_value("max_payload_kg"),
    )

    mileage = _decimal(
        get_value("mileage_kmpl"),
        "Mileage",
    )
    fuel_price = _decimal(
        get_value("fuel_price_per_litre"),
        "Fuel price",
    )
    maintenance_rate = _decimal(
        get_value("maintenance_cost_per_km"),
        "Maintenance cost",
    )
    driver_rate = _decimal(
        get_value("driver_cost_per_hour"),
        "Driver cost",
    )
    toll_cost = _decimal(
        get_value("default_toll_cost"),
        "Toll cost",
    )
    other_cost = _decimal(
        get_value("other_cost"),
        "Other expenses",
    )

    if mileage <= 0:
        raise CostCalculationError(
            "Vehicle mileage must be greater than zero."
        )

    cost_inputs = {
        "fuel price": fuel_price,
        "maintenance cost": maintenance_rate,
        "driver cost": driver_rate,
        "toll cost": toll_cost,
        "other expenses": other_cost,
    }

    for name, value in cost_inputs.items():
        if value < 0:
            raise CostCalculationError(
                f"{name} cannot be negative."
            )

    fuel_required = distance / mileage
    fuel_cost = fuel_required * fuel_price
    maintenance_cost = distance * maintenance_rate
    driver_cost = duration * driver_rate

    total_cost = (
        fuel_cost
        + maintenance_cost
        + driver_cost
        + toll_cost
        + other_cost
    )

    rounded_total = _money(total_cost)

    return {
        "currency": "INR",
        "distance_km": float(distance),
        "estimated_time_hours": float(duration),
        "cargo_capacity": capacity_result,
        "fuel": {
            "fuel_required_litres": round(
                float(fuel_required), 2
            ),
            "fuel_price_per_litre": float(fuel_price),
            "cost": float(_money(fuel_cost)),
        },
        "maintenance_cost": float(_money(maintenance_cost)),
        "driver_cost": float(_money(driver_cost)),
        "toll_cost": float(_money(toll_cost)),
        "other_cost": float(_money(other_cost)),
        "total_cost": float(rounded_total),

        # Standardized field for route ranking.
        "estimated_cost_inr": float(rounded_total),
    }


def calculate_cost_for_routes(
    routes,
    vehicle_profile,
    cargo_weight_kg=0,
):
    """Calculate costs for multiple generated alternative routes."""

    results = []

    for route in routes:
        route_result = dict(route)

        try:
            cost = calculate_route_cost(
                distance_km=route.get("distance_km"),
                estimated_time_hours=route.get(
                    "estimated_time_hours"
                ),
                vehicle_profile=vehicle_profile,
                cargo_weight_kg=cargo_weight_kg,
            )

            route_result["cost_estimate"] = cost
            route_result["estimated_cost_inr"] = (
                cost["estimated_cost_inr"]
            )
            route_result["cost_error"] = None

        except CostCalculationError as exc:
            route_result["cost_estimate"] = None
            route_result["estimated_cost_inr"] = None
            route_result["cost_error"] = str(exc)

        results.append(route_result)

    return results
