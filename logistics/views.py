
import json
import logging
from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Q
from django.shortcuts import render, redirect, get_object_or_404

from logistics.models import (
    VehicleCostProfile,
    RouteSearchHistory,
    SavedRoute,
)

from logistics.cost_calculator import (
    calculate_cost_for_routes,
    calculate_route_cost,
    validate_vehicle_capacity,
    CostCalculationError,
)

from logistics.facility_matching import attach_facilities_to_routes
from logistics.alternative_routes import generate_alternative_routes
from logistics.route_ranking import rank_routes, PREFERENCES

from locations.models import Location

from accessibility.intelligence import evaluate_road_connectivity
from accessibility.risk_engine import assess_route_risk


logger = logging.getLogger(__name__)


def _attach_route_risk(route):
    """Attach risk assessment information to a route."""

    route = dict(route)

    try:
        assessment = assess_route_risk(route)
        final_score = assessment.get("risk_score")

        route.update({
            "risk_score": final_score,
            "risk_score_available": final_score is not None,
            "risk_level": assessment.get(
                "risk_level", "insufficient_data"
            ),
            "risk_label": assessment.get(
                "risk_label", "Insufficient Data"
            ),
            "risk_color": assessment.get("risk_color", "grey"),
            "data_completeness": (
                assessment.get("data_completeness") or 0
            ),
            "provisional_risk_score": assessment.get(
                "provisional_risk_score"
            ),
            "risk_factors": assessment.get("risk_factors", {}),
            "risk_message": assessment.get(
                "message",
                "Risk assessment information unavailable."
            ),
        })

        if final_score is None:
            route["risk_score"] = None
            route["risk_score_available"] = False

    except Exception:
        logger.exception(
            "Risk assessment failed for route: %s",
            route.get("name", "Unknown route")
        )

        route.update({
            "risk_score": None,
            "risk_score_available": False,
            "risk_level": "insufficient_data",
            "risk_label": "Insufficient Data",
            "risk_color": "grey",
            "data_completeness": 0,
            "provisional_risk_score": None,
            "risk_factors": {},
            "risk_message": (
                "Risk assessment could not be completed. "
                "Do not interpret this route as hazard-free."
            ),
        })

    return route


def _build_history_snapshot(routes):
    """Create a JSON-safe snapshot of route alternatives."""

    snapshot = []

    for route_index, route in enumerate(routes):
        snapshot.append({
            "route_index": route_index,
            "name": route.get("name"),
            "distance_km": route.get("distance_km"),
            "estimated_time_hours": route.get(
                "estimated_time_hours"
            ),
            "node_count": route.get("node_count"),
            "coordinates": route.get("coordinates", []),
            "risk_score": route.get("risk_score"),
            "risk_level": route.get("risk_level"),
            "risk_label": route.get("risk_label"),
            "cost_estimate": route.get("cost_estimate"),
            "estimated_cost_inr": route.get(
                "estimated_cost_inr"
            ),
            "cost_error": route.get("cost_error"),
            "facilities": route.get("facilities", {}),
        })

    return json.loads(
        json.dumps(snapshot, cls=DjangoJSONEncoder)
    )


def _get_available_vehicle_profiles(user):
    """
    Return active standard profiles and profiles belonging
    to the currently authenticated user.
    """

    return (
        VehicleCostProfile.objects
        .filter(is_active=True)
        .filter(
            Q(owner__isnull=True) | Q(owner=user)
        )
        .order_by("vehicle_name")
    )


@login_required(login_url="accounts:login")
def route_planner(request):

    locations = Location.objects.all().order_by(
        "state",
        "name"
    )

    vehicle_profiles = _get_available_vehicle_profiles(
        request.user
    )

    selected_preference = "shortest"

    context = {
        "locations": locations,
        "vehicle_profiles": vehicle_profiles,

        "source": "",
        "destination": "",

        "submitted": False,
        "error": "",
        "history_error": "",

        "source_location": None,
        "destination_location": None,

        "vehicle_profile": None,

        "route_result": None,
        "selected_route": None,

        "alternative_routes": [],
        "route_count": 0,

        "source_accessibility": None,
        "destination_accessibility": None,

        "selected_preference": selected_preference,
        "route_preferences": PREFERENCES,

        "ranking_available": False,
        "ranking_message": "",

        "selected_vehicle_id": "",
        "cargo_weight_kg": "0",

        "capacity_result": None,

        "history_saved": False,
        "history_id": None,
    }

    if request.method == "POST":

        source_id = request.POST.get(
            "source", ""
        ).strip()

        destination_id = request.POST.get(
            "destination", ""
        ).strip()

        selected_preference = request.POST.get(
            "preference", "shortest"
        ).strip().lower()

        vehicle_id = request.POST.get(
            "vehicle_profile", ""
        ).strip()

        cargo_weight_input = request.POST.get(
            "cargo_weight_kg", "0"
        ).strip()

        if selected_preference not in PREFERENCES:
            selected_preference = "shortest"

        context.update({
            "source": source_id,
            "destination": destination_id,
            "selected_preference": selected_preference,
            "selected_vehicle_id": vehicle_id,
            "cargo_weight_kg": cargo_weight_input,
        })

        try:
            # 1. Validate source and destination

            source_location = locations.get(
                pk=int(source_id)
            )

            destination_location = locations.get(
                pk=int(destination_id)
            )

            context["source_location"] = source_location
            context["destination_location"] = destination_location

            if source_location.pk == destination_location.pk:
                raise ValueError(
                    "Source and destination cannot be the same."
                )

            # 2. Validate vehicle selection

            if not vehicle_id:
                raise CostCalculationError(
                    "Please select a vehicle before calculating costs."
                )

            allowed_profiles = _get_available_vehicle_profiles(
                request.user
            )

            vehicle_profile = allowed_profiles.get(
                pk=int(vehicle_id)
            )

            context["vehicle_profile"] = vehicle_profile

            # 3. Validate cargo and vehicle capacity

            capacity_result = validate_vehicle_capacity(
                cargo_weight_input,
                vehicle_profile.max_payload_kg,
            )

            try:
                cargo_weight = Decimal(cargo_weight_input)
            except (InvalidOperation, TypeError, ValueError):
                raise CostCalculationError(
                    "Please enter a valid cargo weight."
                )

            if not cargo_weight.is_finite():
                raise CostCalculationError(
                    "Cargo weight must be a finite number."
                )

            context["capacity_result"] = capacity_result

            # 4. Validate average vehicle speed

            average_speed = Decimal(
                str(vehicle_profile.average_speed_kmph)
            )

            if (
                not average_speed.is_finite()
                or average_speed <= 0
            ):
                raise CostCalculationError(
                    "Vehicle average speed must be greater than zero."
                )

            # 5. Generate alternative routes

            alternative_routes = generate_alternative_routes(
                source_location,
                destination_location,
            )

            if not alternative_routes:
                raise ValueError(
                    "No road route could be calculated between "
                    "the selected locations."
                )

            # 6. Assess risk and estimate travel time

            assessed_routes = []

            for route in alternative_routes:

                route = _attach_route_risk(route)

                try:
                    distance = Decimal(
                        str(route.get("distance_km"))
                    )
                except (InvalidOperation, TypeError, ValueError):
                    raise CostCalculationError(
                        "A generated route has an invalid distance."
                    )

                if not distance.is_finite() or distance <= 0:
                    raise CostCalculationError(
                        "A generated route has an invalid distance."
                    )

                estimated_time = distance / average_speed

                route["estimated_time_hours"] = float(
                    estimated_time
                )

                assessed_routes.append(route)

            # 7. Calculate cost for every route

            costed_routes = calculate_cost_for_routes(
                assessed_routes,
                vehicle_profile,
                cargo_weight,
            )

            for route in costed_routes:

                cost_estimate = route.get("cost_estimate")

                if cost_estimate:
                    route["estimated_cost_inr"] = (
                        cost_estimate.get("estimated_cost_inr")
                    )
                else:
                    route["estimated_cost_inr"] = None

            # 8. Rank alternative routes

            ranking_result = rank_routes(
                costed_routes,
                selected_preference,
            )

            ranked_routes = ranking_result["routes"]

            # 9. Attach nearby facilities

            ranked_routes = attach_facilities_to_routes(
                ranked_routes,
                corridor_km=5.0,
            )

            if not ranked_routes:
                raise ValueError(
                    "No valid routes were available for ranking."
                )

            # 10. Select best-ranked route

            selected_route = ranked_routes[0]

            route_result = selected_route.get(
                "route_data"
            )

            # 11. Evaluate endpoint accessibility

            source_accessibility = (
                evaluate_road_connectivity(source_location)
            )

            destination_accessibility = (
                evaluate_road_connectivity(destination_location)
            )

            # 12. Save authenticated user's history

            history_saved = False
            history_error = ""

            try:
                selected_cost = selected_route.get(
                    "cost_estimate"
                )

                if not selected_cost:
                    raise CostCalculationError(
                        "The selected route does not have "
                        "a valid cost estimate."
                    )

                history_snapshot = _build_history_snapshot(
                    ranked_routes
                )

                history_record = RouteSearchHistory.objects.create(
                    user=request.user,
                    source=source_location,
                    destination=destination_location,

                    selected_preference=selected_preference,

                    vehicle_profile=vehicle_profile,
                    vehicle_name_snapshot=(
                        vehicle_profile.vehicle_name
                    ),

                    cargo_weight_kg=cargo_weight,

                    mileage_kmpl=(
                        vehicle_profile.mileage_kmpl
                    ),

                    average_speed_kmph=average_speed,

                    fuel_price_per_litre=(
                        vehicle_profile.fuel_price_per_litre
                    ),

                    maintenance_cost_per_km=(
                        vehicle_profile.maintenance_cost_per_km
                    ),

                    driver_cost_per_hour=(
                        vehicle_profile.driver_cost_per_hour
                    ),

                    toll_cost=(
                        vehicle_profile.default_toll_cost
                    ),

                    other_cost=(
                        vehicle_profile.other_cost
                    ),

                    estimated_total_cost=Decimal(
                        str(selected_cost["total_cost"])
                    ),

                    route_snapshot=history_snapshot,
                )

                history_saved = True
                context["history_id"] = history_record.pk

            except Exception:
                logger.exception(
                    "Route calculation succeeded but "
                    "history saving failed."
                )

                history_error = (
                    "Your routes were calculated successfully, "
                    "but your search history could not be saved."
                )

            # 13. Update page context

            context.update({
                "route_result": route_result,
                "selected_route": selected_route,

                "alternative_routes": ranked_routes,
                "route_count": len(ranked_routes),

                "source_accessibility": source_accessibility,
                "destination_accessibility": (
                    destination_accessibility
                ),

                "ranking_available": ranking_result["available"],
                "ranking_message": ranking_result["message"],

                "submitted": True,

                "history_saved": history_saved,
                "history_error": history_error,
            })

        except CostCalculationError as error:

            context["error"] = str(error)

        except (
            ValueError,
            Location.DoesNotExist,
            VehicleCostProfile.DoesNotExist,
        ) as error:

            context["error"] = str(error) or (
                "Please select valid source, destination "
                "and vehicle values."
            )

        except FileNotFoundError:

            context["error"] = (
                "The road network files could not be found. "
                "Please check the routing data files."
            )

        except OSError:

            logger.exception(
                "Road network loading failed."
            )

            context["error"] = (
                "The road network could not be loaded. "
                "Please check the available system resources "
                "and data files."
            )

        except Exception:

            logger.exception(
                "Route planner request failed."
            )

            context["error"] = (
                "An unexpected error occurred while calculating "
                "your route. Please try again."
            )

    return render(
        request,
        "logistics/route_planner.html",
        context
    )


@login_required(login_url="accounts:login")
def save_route(request):
    """Save one route from a history record owned by the current user."""

    if request.method != "POST":
        return redirect("route_planner")

    history_id = request.POST.get("history_id", "").strip()
    route_index_input = request.POST.get("route_index", "").strip()
    requested_name = request.POST.get("route_name", "").strip()

    history = get_object_or_404(
        RouteSearchHistory,
        pk=history_id,
        user=request.user,
    )

    try:
        route_index = int(route_index_input)
    except (TypeError, ValueError):
        return redirect("route_planner")

    snapshot = history.route_snapshot

    if (
        not isinstance(snapshot, list)
        or not (0 <= route_index < len(snapshot))
    ):
        return redirect("route_planner")

    route_data = snapshot[route_index]

    if not isinstance(route_data, dict):
        return redirect("route_planner")

    try:
        distance = Decimal(
            str(route_data.get("distance_km"))
        )

        if not distance.is_finite() or distance <= 0:
            raise ValueError

    except (InvalidOperation, TypeError, ValueError):
        return redirect("route_planner")

    cost_data = route_data.get("cost_estimate") or {}

    try:
        total_cost = Decimal(
            str(
                cost_data.get(
                    "total_cost",
                    route_data.get("estimated_cost_inr", 0)
                ) or 0
            )
        )

        if not total_cost.is_finite() or total_cost < 0:
            total_cost = Decimal("0")

    except (InvalidOperation, TypeError, ValueError):
        total_cost = Decimal("0")

    route_title = requested_name[:150] or str(
        route_data.get("name") or "Saved route"
    )[:150]

    existing = SavedRoute.objects.filter(
        user=request.user,
        search_history=history,
        route_snapshot__route_index=route_index,
    ).first()

    if existing is None:

        saved_snapshot = dict(route_data)
        saved_snapshot["route_index"] = route_index

        SavedRoute.objects.create(
            user=request.user,
            search_history=history,
            vehicle_profile=history.vehicle_profile,
            route_name=route_title,
            source=history.source,
            destination=history.destination,
            distance_km=distance,
            estimated_total_cost=total_cost,
            route_snapshot=saved_snapshot,
        )

    return redirect("saved_routes")


@login_required(login_url="accounts:login")
def route_history(request):
    """Show only the current user's route searches."""

    history_items = (
        RouteSearchHistory.objects
        .filter(user=request.user)
        .select_related("source", "destination", "vehicle_profile")
        .order_by("-searched_at")
    )

    return render(
        request,
        "logistics/route_history.html",
        {"history_items": history_items},
    )


@login_required(login_url="accounts:login")
def saved_routes(request):
    """Show only the current user's saved routes."""

    saved_items = (
        SavedRoute.objects
        .filter(user=request.user)
        .select_related("source", "destination", "vehicle_profile")
        .order_by("-saved_at")
    )

    return render(
        request,
        "logistics/saved_routes.html",
        {"saved_items": saved_items},
    )


@login_required(login_url="accounts:login")
def delete_saved_route(request, saved_route_id):
    """Delete a bookmark only when it belongs to the current user."""

    if request.method == "POST":
        saved_item = get_object_or_404(
            SavedRoute,
            pk=saved_route_id,
            user=request.user,
        )
        saved_item.delete()

    return redirect("saved_routes")


# ============================================================
# INDEPENDENT FUEL STATIONS & EMERGENCY SERVICES PAGE
# ============================================================

@login_required(login_url="accounts:login")
def fuel_emergency(request):
    """
    Count fuel stations, hospitals and police stations
    along the road corridor between selected locations.

    This page does not display route-planning results.
    """

    locations = Location.objects.all().order_by("state", "name")

    context = {
        "locations": locations,
        "source": "",
        "destination": "",
        "source_location": None,
        "destination_location": None,
        "submitted": False,
        "error": "",
        "fuel_station_count": 0,
        "hospital_count": 0,
        "police_station_count": 0,
    }

    if request.method == "POST":

        source_id = request.POST.get("source", "").strip()
        destination_id = request.POST.get("destination", "").strip()

        context.update({
            "source": source_id,
            "destination": destination_id,
        })

        try:
            source_location = locations.get(pk=int(source_id))
            destination_location = locations.get(pk=int(destination_id))

            context["source_location"] = source_location
            context["destination_location"] = destination_location

            if source_location.pk == destination_location.pk:
                raise ValueError(
                    "Source and destination cannot be the same."
                )

            routes = generate_alternative_routes(
                source_location,
                destination_location,
            )

            if not routes:
                raise ValueError(
                    "No road route could be calculated between "
                    "the selected locations."
                )

            routes = attach_facilities_to_routes(
                routes,
                corridor_km=5.0,
            )

            facility_ids = {
                "fuel_station": set(),
                "hospital": set(),
                "police_station": set(),
            }

            for route in routes:

                facilities = route.get("facilities") or {}

                for category in facility_ids:

                    for facility in facilities.get(category, []):

                        facility_id = facility.get("id")

                        if facility_id is not None:
                            facility_ids[category].add(facility_id)

            context.update({
                "fuel_station_count": len(
                    facility_ids["fuel_station"]
                ),
                "hospital_count": len(
                    facility_ids["hospital"]
                ),
                "police_station_count": len(
                    facility_ids["police_station"]
                ),
                "submitted": True,
            })

        except (
            ValueError,
            Location.DoesNotExist,
            TypeError,
        ) as error:

            context["error"] = str(error) or (
                "Please select valid source and destination locations."
            )

        except FileNotFoundError:

            context["error"] = (
                "Road network data files could not be found."
            )

        except Exception:

            logger.exception(
                "Fuel and emergency services lookup failed."
            )

            context["error"] = (
                "An unexpected error occurred while checking "
                "nearby facilities. Please try again."
            )

    return render(
        request,
        "logistics/fuel_emergency.html",
        context,
    )


# ============================================================
# INDEPENDENT TRANSPORTATION COST ESTIMATOR PAGE
# ============================================================

@login_required(login_url="accounts:login")
def cost_estimator(request):
    """
    Estimate transportation cost independently.

    Internally uses the shortest generated road route,
    but displays only the final estimated cost.
    """

    locations = Location.objects.all().order_by("state", "name")

    vehicle_profiles = _get_available_vehicle_profiles(
        request.user
    )

    context = {
        "locations": locations,
        "vehicle_profiles": vehicle_profiles,
        "source": "",
        "destination": "",
        "selected_vehicle_id": "",
        "cargo_weight_kg": "0",
        "submitted": False,
        "error": "",
        "estimated_cost": None,
    }

    if request.method == "POST":

        source_id = request.POST.get("source", "").strip()
        destination_id = request.POST.get("destination", "").strip()
        vehicle_id = request.POST.get("vehicle_profile", "").strip()
        cargo_weight_input = request.POST.get(
            "cargo_weight_kg", "0"
        ).strip()

        context.update({
            "source": source_id,
            "destination": destination_id,
            "selected_vehicle_id": vehicle_id,
            "cargo_weight_kg": cargo_weight_input,
        })

        try:
            # 1. Validate source and destination.

            source_location = locations.get(pk=int(source_id))
            destination_location = locations.get(pk=int(destination_id))

            if source_location.pk == destination_location.pk:
                raise ValueError(
                    "Source and destination cannot be the same."
                )

            # 2. Validate vehicle ownership and availability.

            if not vehicle_id:
                raise CostCalculationError(
                    "Please select a vehicle."
                )

            vehicle_profile = (
                _get_available_vehicle_profiles(request.user)
                .get(pk=int(vehicle_id))
            )

            # 3. Validate cargo weight and vehicle capacity.

            cargo_weight = Decimal(cargo_weight_input)

            if not cargo_weight.is_finite() or cargo_weight < 0:
                raise CostCalculationError(
                    "Enter a valid non-negative cargo weight."
                )

            validate_vehicle_capacity(
                cargo_weight,
                vehicle_profile.max_payload_kg,
            )

            # 4. Validate average vehicle speed.

            average_speed = Decimal(
                str(vehicle_profile.average_speed_kmph)
            )

            if (
                not average_speed.is_finite()
                or average_speed <= 0
            ):
                raise CostCalculationError(
                    "The selected vehicle has an invalid average speed."
                )

            # 5. Generate road routes internally.

            routes = generate_alternative_routes(
                source_location,
                destination_location,
            )

            if not routes:
                raise ValueError(
                    "No road route could be calculated between "
                    "the selected locations."
                )

            # 6. Select the shortest generated route.

            shortest_route = min(
                routes,
                key=lambda route: float(route["distance_km"]),
            )

            distance = Decimal(
                str(shortest_route["distance_km"])
            )

            if not distance.is_finite() or distance <= 0:
                raise CostCalculationError(
                    "The calculated road distance is invalid."
                )

            # 7. Calculate estimated travel duration.

            estimated_time = distance / average_speed

            # 8. Calculate total transportation cost.

            cost_result = calculate_route_cost(
                distance,
                estimated_time,
                vehicle_profile,
                cargo_weight,
            )

            total_cost = Decimal(
                str(cost_result["total_cost"])
            )

            if not total_cost.is_finite() or total_cost < 0:
                raise CostCalculationError(
                    "The calculated transportation cost is invalid."
                )

            # Only the final cost is passed to the template.

            context.update({
                "estimated_cost": total_cost,
                "submitted": True,
            })

        except CostCalculationError as error:

            context["error"] = str(error)

        except (
            ValueError,
            InvalidOperation,
            TypeError,
            Location.DoesNotExist,
            VehicleCostProfile.DoesNotExist,
            KeyError,
            ZeroDivisionError,
        ) as error:

            context["error"] = str(error) or (
                "Please enter valid location, vehicle and cargo details."
            )

        except FileNotFoundError:

            context["error"] = (
                "Road network data files could not be found."
            )

        except Exception:

            logger.exception(
                "Independent cost estimation failed."
            )

            context["error"] = (
                "An unexpected error occurred while estimating "
                "transportation cost. Please try again."
            )

    return render(
        request,
        "logistics/cost_estimator.html",
        context,
    )
