
import csv
import osmium

from pathlib import Path
from shapely import wkb


BASE_DIR = Path(__file__).resolve().parent.parent

PBF_CANDIDATES = [
    BASE_DIR / "data" / "external_datasets" / "roads"
    / "north-eastern-zone-latest.osm.pbf",

    BASE_DIR / "data" / "raw"
    / "north-eastern-zone-261102.osm.pbf",
]

INPUT_FILE = next(
    (path for path in PBF_CANDIDATES if path.exists()),
    None,
)

OUTPUT_DIR = BASE_DIR / "data" / "processed"
OUTPUT_FILE = OUTPUT_DIR / "northeast_locations.csv"

PLACE_CATEGORIES = {
    "city": "city",
    "town": "town",
    "village": "village",
    "hamlet": "village",
    "isolated_dwelling": "village",
    "locality": "village",
}


class LocationExtractor(osmium.SimpleHandler):

    def __init__(self):
        super().__init__()

        self.locations = []
        self.wkb_factory = osmium.geom.WKBFactory()

        self.node_count = 0
        self.area_count = 0
        self.skipped_areas = 0

    def add_location(self, tags, latitude, longitude):

        name = (
            tags.get("name:en")
            or tags.get("name")
            or tags.get("official_name")
        )

        if not name:
            return

        place_type = tags.get("place")
        railway_type = tags.get("railway")

        if place_type in PLACE_CATEGORIES:
            category = PLACE_CATEGORIES[place_type]

        elif railway_type in ("station", "halt"):
            category = "railway_station"

        else:
            return

        self.locations.append({
            "name": name.strip(),
            "category": category,
            "latitude": latitude,
            "longitude": longitude,
        })

    def node(self, node):

        if not node.location.valid():
            return

        self.add_location(
            node.tags,
            node.location.lat,
            node.location.lon,
        )

        self.node_count += 1

    def area(self, area):

        tags = area.tags

        # IMPORTANT:
        # Ignore irrelevant areas before expensive geometry conversion.
        place_type = tags.get("place")
        railway_type = tags.get("railway")

        if (
            place_type not in PLACE_CATEGORIES
            and railway_type not in ("station", "halt")
        ):
            return

        try:

            geometry_wkb = (
                self.wkb_factory.create_multipolygon(area)
            )

            polygon = wkb.loads(geometry_wkb, hex=True)

            if polygon.is_empty:
                return

            point = polygon.representative_point()

            self.add_location(
                tags,
                point.y,
                point.x,
            )

            self.area_count += 1

            if self.area_count % 1000 == 0:
                print(
                    f"Settlement areas processed: "
                    f"{self.area_count:,}",
                    flush=True,
                )

        except Exception as error:

            self.skipped_areas += 1

            if self.skipped_areas <= 10:
                print(
                    f"Warning: Skipped an area: {error}",
                    flush=True,
                )


def main():

    if INPUT_FILE is None:
        raise FileNotFoundError(
            "Northeast India OSM PBF file not found."
        )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print("Starting Northeast location extraction...")
    print(f"Input: {INPUT_FILE}")
    print("Processing settlement nodes and areas only.")
    print("Please wait...", flush=True)

    handler = LocationExtractor()

    handler.apply_file(str(INPUT_FILE))

    print("\nOSM extraction finished.")

    unique_locations = {}

    for location in handler.locations:

        key = (
            location["name"].casefold(),
            location["category"],
            round(location["latitude"], 6),
            round(location["longitude"], 6),
        )

        unique_locations[key] = location

    locations = list(unique_locations.values())

    with open(
        OUTPUT_FILE,
        "w",
        newline="",
        encoding="utf-8",
    ) as csvfile:

        fieldnames = [
            "name",
            "category",
            "latitude",
            "longitude",
        ]

        writer = csv.DictWriter(
            csvfile,
            fieldnames=fieldnames,
        )

        writer.writeheader()
        writer.writerows(locations)

    print("\n========== EXTRACTION COMPLETED ==========")
    print(f"Settlement nodes processed: {handler.node_count:,}")
    print(f"Settlement areas processed: {handler.area_count:,}")
    print(f"Skipped area geometries: {handler.skipped_areas:,}")
    print(f"Unique locations: {len(locations):,}")
    print(f"Output: {OUTPUT_FILE}")

    print("\nCategory counts:")

    counts = {}

    for location in locations:
        category = location["category"]
        counts[category] = counts.get(category, 0) + 1

    for category, count in sorted(counts.items()):
        print(f"{category}: {count:,}")


if __name__ == "__main__":
    main()
