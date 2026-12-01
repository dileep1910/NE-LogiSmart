
from math import cos, radians

from shapely.geometry import LineString, Point

from accessibility.models import Facility


EARTH_RADIUS_M = 6371000.0
DEFAULT_CORRIDOR_KM = 5.0


def _empty_results():
    return {
        "fuel_station": [],
        "hospital": [],
        "police_station": [],
    }


def _project_coordinates(coordinates, reference_latitude):
    """
    Convert latitude/longitude into local planar coordinates
    measured in metres.
    """

    reference_latitude = radians(reference_latitude)

    return [
        (
            radians(float(point["longitude"]))
            * EARTH_RADIUS_M
            * cos(reference_latitude),

            radians(float(point["latitude"]))
            * EARTH_RADIUS_M
        )
        for point in coordinates
    ]


def find_facilities_near_route(
    route_coordinates,
    corridor_km=DEFAULT_CORRIDOR_KM
):
    """
    Find active facilities within corridor_km of a route.

    Returns facilities grouped by category, with approximate
    distance from the route in kilometres.
    """

    if not route_coordinates or len(route_coordinates) < 2:
        return _empty_results()

    try:
        latitudes = [
            float(point["latitude"])
            for point in route_coordinates
        ]

        longitudes = [
            float(point["longitude"])
            for point in route_coordinates
        ]

        if not all(
            -90 <= lat <= 90 for lat in latitudes
        ):
            return _empty_results()

        if not all(
            -180 <= lon <= 180 for lon in longitudes
        ):
            return _empty_results()

        corridor_km = float(corridor_km)

        if corridor_km <= 0:
            return _empty_results()

    except (KeyError, TypeError, ValueError):
        return _empty_results()

    reference_latitude = sum(latitudes) / len(latitudes)

    latitude_margin = corridor_km / 110.574

    longitude_margin = corridor_km / (
        111.320 * max(
            abs(cos(radians(reference_latitude))),
            0.1
        )
    )

    candidates = Facility.objects.filter(
        is_active=True,
        latitude__gte=min(latitudes) - latitude_margin,
        latitude__lte=max(latitudes) + latitude_margin,
        longitude__gte=min(longitudes) - longitude_margin,
        longitude__lte=max(longitudes) + longitude_margin,
    )

    try:
        projected_route = _project_coordinates(
            route_coordinates,
            reference_latitude
        )

        route_line = LineString(projected_route)

    except (ValueError, TypeError):
        return _empty_results()

    if route_line.is_empty or not route_line.is_valid:
        return _empty_results()

    results = _empty_results()

    corridor_meters = corridor_km * 1000.0

    for facility in candidates.iterator():

        try:
            facility_latitude = float(facility.latitude)
            facility_longitude = float(facility.longitude)

            if not (
                -90 <= facility_latitude <= 90
                and -180 <= facility_longitude <= 180
            ):
                continue

            projected_point = _project_coordinates(
                [{
                    "latitude": facility_latitude,
                    "longitude": facility_longitude,
                }],
                reference_latitude
            )[0]

            facility_point = Point(projected_point)

            distance_meters = route_line.distance(
                facility_point
            )

            if distance_meters > corridor_meters:
                continue

            category = facility.category

            if category not in results:
                continue

            results[category].append({
                "id": facility.pk,
                "name": facility.name,
                "brand": facility.brand,
                "category": category,
                "address": facility.address,
                "latitude": facility_latitude,
                "longitude": facility_longitude,
                "phone": facility.phone,
                "website": facility.website,
                "source": facility.source,
                "distance_from_route_km": round(
                    distance_meters / 1000.0,
                    2
                ),
            })

        except (TypeError, ValueError):
            continue

    for category in results:
        results[category].sort(
            key=lambda item: item["distance_from_route_km"]
        )

    return results


def attach_facilities_to_routes(
    routes,
    corridor_km=DEFAULT_CORRIDOR_KM
):
    """
    Attach nearby facilities to every alternative route.
    """

    for route in routes:

        route_data = route.get("route_data") or {}

        coordinates = route_data.get("coordinates", [])

        facilities = find_facilities_near_route(
            coordinates,
            corridor_km
        )

        route["facilities"] = facilities

        route["facility_count"] = sum(
            len(items)
            for items in facilities.values()
        )

        route_data["facilities"] = facilities
        route_data["facility_count"] = route["facility_count"]

        route["route_data"] = route_data

    return routes
