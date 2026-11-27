
import re
import subprocess

import geopandas as gpd

from pathlib import Path


CACHE_DIR = Path("cache")
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def city_slug(city_name):
    """
    Create a filesystem-safe filename from a city name.
    Supports both Latin and Cyrillic characters.
    """

    slug = city_name.lower().strip()
    slug = re.sub(r"[^\w-]+", "_", slug, flags=re.UNICODE)
    slug = slug.strip("_")

    if not slug:
        raise ValueError(
            "City name cannot produce a valid cache filename."
        )

    return slug[:100]


def validate_boundary(boundary):
    """
    Validate and normalize a city boundary.
    """

    if boundary.empty:
        raise ValueError("City boundary is empty.")

    if boundary.crs is None:
        raise ValueError("City boundary has no CRS.")

    boundary = boundary.to_crs("EPSG:4326")

    boundary = boundary[
        boundary.geometry.notna()
        & ~boundary.geometry.is_empty
    ].copy()

    if boundary.empty:
        raise ValueError("City boundary contains no valid geometries.")

    city_geometry = boundary.geometry.union_all()

    if city_geometry.is_empty:
        raise ValueError("Could not combine city boundary geometries.")

    if city_geometry.geom_type not in {
        "Polygon",
        "MultiPolygon",
    }:
        raise ValueError(
            "The selected location does not have a polygon boundary. "
            "Try a more specific city name."
        )

    return gpd.GeoDataFrame(
        {"name": ["city_boundary"]},
        geometry=[city_geometry],
        crs="EPSG:4326",
    )


def load_city_boundary(city_name):
    """
    Find a city's administrative boundary using OSM geocoding.
    """

    import osmnx as ox

    print("Loading city boundaries...")

    try:
        boundary = ox.geocode_to_gdf(city_name)
    except Exception as error:
        raise RuntimeError(
            f"Could not retrieve boundary for '{city_name}': {error}"
        ) from error

    return validate_boundary(boundary)


def download_overture_places(boundary, city_name):
    """
    Download Overture Places within the city's bounding box.

    Raw data is cached to avoid repeated downloads.
    """

    slug = city_slug(city_name)

    raw_path = CACHE_DIR / f"{slug}_places_raw.geojson"

    if raw_path.exists() and raw_path.stat().st_size > 0:
        print("Using cached Overture data...")
        return gpd.read_file(raw_path)

    print("Preparing Overture download...")

    minx, miny, maxx, maxy = boundary.total_bounds

    bbox = f"{minx},{miny},{maxx},{maxy}"

    print(f"Downloading Overture Places for {city_name}...")
    print(f"Bounding box: {bbox}")

    command = [
        "overturemaps",
        "download",
        f"--bbox={bbox}",
        "--type=place",
        "-f",
        "geojson",
        "-o",
        str(raw_path),
    ]

    try:
        subprocess.run(
            command,
            check=True,
            timeout=1800,
        )

    except FileNotFoundError as error:
        raise RuntimeError(
            "Overture Maps CLI was not found. "
            "Make sure the civitas environment is active "
            "and overturemaps is installed."
        ) from error

    except subprocess.TimeoutExpired as error:
        raise RuntimeError(
            "Overture download timed out after 30 minutes."
        ) from error

    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            f"Overture download failed: {error}"
        ) from error

    if not raw_path.exists() or raw_path.stat().st_size == 0:
        raise RuntimeError(
            "Overture download produced an empty file."
        )

    print("Reading downloaded data...")

    places = gpd.read_file(raw_path)

    if places.empty:
        raise ValueError(
            "Overture returned no places for this bounding box."
        )

    return places


def clip_places_to_boundary(places, boundary):
    """
    Select places whose representative points fall inside
    the city boundary.

    Original place geometries are preserved rather than clipped.
    """

    print("Selecting places inside city boundary...")

    if places.empty:
        raise ValueError("Places dataset is empty.")

    if places.crs is None:
        raise ValueError("Places dataset has no CRS.")

    if boundary.crs is None:
        raise ValueError("City boundary has no CRS.")

    places = places[
        places.geometry.notna()
        & ~places.geometry.is_empty
    ].copy()

    if places.empty:
        raise ValueError("Places dataset contains no valid geometries.")

    metric_crs = boundary.estimate_utm_crs()

    if metric_crs is None:
        raise ValueError(
            "Could not determine a suitable metric CRS for this city."
        )

    boundary_m = boundary.to_crs(metric_crs)
    places_m = places.to_crs(metric_crs)

    city_geometry = boundary_m.geometry.union_all()

    representative_points = places_m.geometry.representative_point()

    inside = representative_points.intersects(city_geometry)

    selected = places.loc[inside.to_numpy()].copy()

    if selected.empty:
        raise ValueError(
            "No Overture places were found inside the city boundary."
        )

    return selected.to_crs("EPSG:4326")


def load_city_data(city_name):
    """
    Complete city data loading workflow.

    Returns:
        boundary: city boundary GeoDataFrame
        places: Overture places selected by representative point
    """

    if not isinstance(city_name, str) or not city_name.strip():
        raise ValueError("A valid city name must be provided.")

    city_name = city_name.strip()
    slug = city_slug(city_name)

    boundary_path = CACHE_DIR / f"{slug}_boundary.geojson"

    clipped_path = CACHE_DIR / f"{slug}_places_clipped_v2.geojson"

    print(f"\nLoading data for {city_name}...")

    if boundary_path.exists():
        print("Using cached city boundary...")
        boundary = gpd.read_file(boundary_path)
        boundary = validate_boundary(boundary)
    else:
        boundary = load_city_boundary(city_name)

        boundary.to_file(
            boundary_path,
            driver="GeoJSON",
        )

    if clipped_path.exists():
        print("Using cached clipped places...")
        places = gpd.read_file(clipped_path)

    else:
        raw_places = download_overture_places(
            boundary,
            city_name,
        )

        # 3. Select places inside the city.
        places = clip_places_to_boundary(
            raw_places,
            boundary,
        )

        places.to_file(
            clipped_path,
            driver="GeoJSON",
        )

    if places.empty:
        raise ValueError(
            "No places available for spatial analysis."
        )

    print("\nCITY DATA SUMMARY")
    print("-" * 40)
    print(f"City: {city_name}")
    print(f"Boundary features: {len(boundary):,}")
    print(f"Places inside boundary: {len(places):,}")

    return boundary, places
