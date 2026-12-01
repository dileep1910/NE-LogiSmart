
import json
import requests
import pandas as pd

from pathlib import Path
from shapely.geometry import shape, Point


BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    BASE_DIR / "data" / "processed"
    / "northeast_locations.csv"
)

BOUNDARY_DIR = BASE_DIR / "data" / "boundaries"

BOUNDARY_FILE = (
    BOUNDARY_DIR / "india_adm1_boundaries.geojson"
)

# This filename matches your existing import_locations.py.
OUTPUT_FILE = (
    BASE_DIR / "data" / "processed"
    / "northeast_final_locations.csv"
)

API_URL = (
    "https://www.geoboundaries.org/api/current/"
    "gbOpen/IND/ADM1/"
)

NORTHEAST_STATES = {
    "arunachal pradesh",
    "assam",
    "manipur",
    "meghalaya",
    "mizoram",
    "nagaland",
    "sikkim",
    "tripura",
}


def download_boundaries():

    if BOUNDARY_FILE.exists():
        print("Using existing state boundary file.")
        return

    print("Fetching Indian state boundaries...")

    response = requests.get(API_URL, timeout=60)
    response.raise_for_status()

    metadata = response.json()

    download_url = (
        metadata.get("simplifiedGeometryGeoJSON")
        or metadata.get("gjDownloadURL")
    )

    if not download_url:
        raise ValueError(
            "Boundary GeoJSON download URL not found."
        )

    boundary_response = requests.get(
        download_url,
        timeout=120,
    )

    boundary_response.raise_for_status()

    BOUNDARY_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    with open(BOUNDARY_FILE, "wb") as file:
        file.write(boundary_response.content)

    print("Boundary download completed.")


def load_state_boundaries():

    with open(
        BOUNDARY_FILE,
        "r",
        encoding="utf-8",
    ) as file:

        geojson_data = json.load(file)

    boundaries = {}

    for feature in geojson_data["features"]:

        properties = feature.get("properties", {})

        state_name = (
            properties.get("shapeName")
            or properties.get("NAME_1")
            or properties.get("name")
        )

        if not state_name:
            continue

        normalized_name = " ".join(
            state_name.lower().split()
        )

        if normalized_name not in NORTHEAST_STATES:
            continue

        polygon = shape(feature["geometry"])

        if not polygon.is_valid:
            polygon = polygon.buffer(0)

        if not polygon.is_empty:
            boundaries[normalized_name] = polygon

    missing = NORTHEAST_STATES - set(boundaries)

    if missing:
        raise ValueError(
            "Missing Northeast state boundaries: "
            + ", ".join(sorted(missing))
        )

    print(
        f"Successfully loaded {len(boundaries)} "
        "Northeast state boundaries."
    )

    return boundaries


def find_state(latitude, longitude, boundaries):

    point = Point(longitude, latitude)

    for state_name, polygon in boundaries.items():

        if polygon.covers(point):
            return state_name.title()

    return ""


def main():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Location CSV not found: {INPUT_FILE}"
        )

    print("Loading extracted location dataset...")

    df = pd.read_csv(INPUT_FILE)

    required_columns = {
        "name",
        "category",
        "latitude",
        "longitude",
    }

    if not required_columns.issubset(df.columns):
        raise ValueError(
            "Input CSV is missing required columns."
        )

    df["latitude"] = pd.to_numeric(
        df["latitude"],
        errors="coerce",
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"],
        errors="coerce",
    )

    df = df.dropna(
        subset=[
            "name",
            "latitude",
            "longitude",
        ]
    ).copy()

    download_boundaries()

    boundaries = load_state_boundaries()

    print("\nMatching locations to Northeast states...")

    df["state"] = [
        find_state(latitude, longitude, boundaries)
        for latitude, longitude in zip(
            df["latitude"],
            df["longitude"],
        )
    ]

    unmatched = df[df["state"] == ""].copy()

    # Only retain locations belonging to the eight states.
    final_df = df[df["state"] != ""].copy()

    final_df = final_df[
        [
            "name",
            "category",
            "state",
            "latitude",
            "longitude",
        ]
    ]

    final_df = final_df.drop_duplicates(
        subset=[
            "name",
            "category",
            "latitude",
            "longitude",
        ]
    )

    final_df.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8",
    )

    print("\n================================")
    print("STATE ENRICHMENT COMPLETED")
    print("================================")

    print(f"Extracted records: {len(df)}")
    print(f"Northeast records: {len(final_df)}")
    print(f"Unmatched/excluded: {len(unmatched)}")

    print("\nLocations by state:")

    print(
        final_df["state"]
        .value_counts()
        .sort_index()
        .to_string()
    )

    print("\nLocations by category:")

    print(
        final_df["category"]
        .value_counts()
        .to_string()
    )

    print("\nFinal CSV:")
    print(OUTPUT_FILE)


if __name__ == "__main__":
    main()
