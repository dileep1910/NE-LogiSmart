
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from .models import Location


NORTHEAST_STATES = [
    "Arunachal Pradesh",
    "Assam",
    "Manipur",
    "Meghalaya",
    "Mizoram",
    "Nagaland",
    "Sikkim",
    "Tripura",
]


@require_GET
def get_states(request):
    return JsonResponse({"states": NORTHEAST_STATES})


@require_GET
def get_districts(request):
    state = request.GET.get("state", "").strip()

    if state not in NORTHEAST_STATES:
        return JsonResponse({"districts": []})

    districts = (
        Location.objects
        .filter(state__iexact=state)
        .exclude(district="")
        .values_list("district", flat=True)
        .distinct()
        .order_by("district")
    )

    return JsonResponse({"districts": list(districts)})


@require_GET
def get_locations(request):
    state = request.GET.get("state", "").strip()
    district = request.GET.get("district", "").strip()

    if state not in NORTHEAST_STATES:
        return JsonResponse({"locations": []})

    queryset = Location.objects.filter(state__iexact=state)

    if district:
        queryset = queryset.filter(district__iexact=district)

    locations = (
        queryset
        .exclude(name="")
        .values_list("name", flat=True)
        .distinct()
        .order_by("name")
    )

    return JsonResponse({"locations": list(locations)})
