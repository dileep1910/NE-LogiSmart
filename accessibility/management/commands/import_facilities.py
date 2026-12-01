
import time

import requests

from django.core.management.base import BaseCommand, CommandError

from accessibility.models import Facility


OVERPASS_URL = "https://overpass-api.de/api/interpreter"

STATES = [
    "Arunachal Pradesh",
    "Assam",
    "Manipur",
    "Meghalaya",
    "Mizoram",
    "Nagaland",
    "Sikkim",
    "Tripura",
]

AMENITY_CATEGORIES = {
    "fuel": Facility.Category.FUEL_STATION,
    "hospital": Facility.Category.HOSPITAL,
    "police": Facility.Category.POLICE_STATION,
}


def build_query(state):
    """Build an Overpass query for the selected state."""

    return f"""
    [out:json][timeout:180];

    area
        ["name"="{state}"]
        ["boundary"="administrative"]
        ["admin_level"="4"]
        ->.searchArea;

    (
        nwr["amenity"~"^(fuel|hospital|police)$"](area.searchArea);
    );

    out center tags;
    """


def get_coordinates(element):
    """Extract coordinates from an OSM node, way or relation."""

    if element.get("type") == "node":
        return element.get("lat"), element.get("lon")

    center = element.get("center", {})

    return center.get("lat"), center.get("lon")


def build_address(tags):
    """Build an address from available OSM address tags."""

    if tags.get("addr:full"):
        return tags["addr:full"]

    parts = [
        tags.get("addr:housenumber"),
        tags.get("addr:street"),
        tags.get("addr:suburb"),
        tags.get("addr:city"),
        tags.get("addr:district"),
        tags.get("addr:state"),
        tags.get("addr:postcode"),
    ]

    return ", ".join(part for part in parts if part)


class Command(BaseCommand):
    help = (
        "Import fuel stations, hospitals and police stations "
        "from OpenStreetMap for Northeast India."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--state",
            type=str,
            choices=STATES,
            help="Import facilities for only one state."
        )

        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Fetch and count records without saving them."
        )

    def fetch_state_data(self, state):
        """Fetch OSM data with retries."""

        query = build_query(state)

        headers = {
            "User-Agent": "NE-LogiSmart/1.0 (educational project)"
        }

        for attempt in range(1, 4):
            try:
                response = requests.post(
                    OVERPASS_URL,
                    data={"data": query},
                    headers=headers,
                    timeout=(20, 240),
                )

                response.raise_for_status()

                return response.json().get("elements", [])

            except requests.RequestException as error:
                self.stderr.write(
                    self.style.WARNING(
                        f"{state}: attempt {attempt}/3 failed: {error}"
                    )
                )

                if attempt == 3:
                    raise CommandError(
                        f"Could not fetch OSM data for {state}."
                    ) from error

                time.sleep(attempt * 5)

        return []

    def save_facility(self, element, state):
        """Create or update one facility."""

        tags = element.get("tags", {})

        amenity = tags.get("amenity")
        category = AMENITY_CATEGORIES.get(amenity)

        if not category:
            return False

        latitude, longitude = get_coordinates(element)

        if latitude is None or longitude is None:
            return False

        name = (
            tags.get("name")
            or tags.get("brand")
            or tags.get("operator")
            or f"Unnamed {amenity.title()}"
        )

        external_id = (
            f"{element.get('type')}/{element.get('id')}"
        )

        defaults = {
            "category": category,
            "name": name,
            "brand": tags.get("brand", ""),
            "address": build_address(tags),
            "latitude": latitude,
            "longitude": longitude,
            "phone": (
                tags.get("phone")
                or tags.get("contact:phone", "")
            ),
            "website": (
                tags.get("website")
                or tags.get("contact:website", "")
            ),
            "metadata": {
                "state": state,
                "osm_type": element.get("type"),
                "osm_id": element.get("id"),
                "osm_tags": tags,
            },
            "is_active": True,
        }

        Facility.objects.update_or_create(
            source="OpenStreetMap",
            external_id=external_id,
            defaults=defaults,
        )

        return True

    def handle(self, *args, **options):
        selected_states = (
            [options["state"]]
            if options["state"]
            else STATES
        )

        dry_run = options["dry_run"]

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    "DRY RUN: No database records will be saved."
                )
            )

        total_fetched = 0
        total_saved = 0
        total_skipped = 0

        for index, state in enumerate(selected_states):

            self.stdout.write(
                self.style.NOTICE(
                    f"\nFetching facilities for {state}..."
                )
            )

            elements = self.fetch_state_data(state)

            fetched = len(elements)
            saved = 0
            skipped = 0

            for element in elements:

                if dry_run:
                    tags = element.get("tags", {})
                    amenity = tags.get("amenity")

                    if (
                        amenity in AMENITY_CATEGORIES
                        and get_coordinates(element)[0] is not None
                        and get_coordinates(element)[1] is not None
                    ):
                        saved += 1
                    else:
                        skipped += 1

                else:
                    if self.save_facility(element, state):
                        saved += 1
                    else:
                        skipped += 1

            total_fetched += fetched
            total_saved += saved
            total_skipped += skipped

            self.stdout.write(
                f"Fetched: {fetched} | "
                f"{'Would import' if dry_run else 'Processed'}: {saved} | "
                f"Skipped: {skipped}"
            )

            if index < len(selected_states) - 1:
                time.sleep(2)

        self.stdout.write("\n" + "=" * 45)
        self.stdout.write(f"Total fetched: {total_fetched}")
        self.stdout.write(f"Total {'eligible' if dry_run else 'processed'}: {total_saved}")
        self.stdout.write(f"Total skipped: {total_skipped}")

        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    "Dry run completed. No records were saved."
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    "Facility import completed."
                )
            )
