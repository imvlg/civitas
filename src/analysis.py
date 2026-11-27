
import geopandas as gpd
import numpy as np

from shapely.geometry import box


FUNCTIONS = [
    "education",
    "healthcare",
    "transport",
    "commerce",
    "public_services",
    "culture_leisure",
]

COUNT_COLUMNS = [
    f"count_{function}"
    for function in FUNCTIONS
]


def prepare_metric_data(boundary, places):
    if boundary.empty:
        raise ValueError("City boundary is empty.")

    if boundary.crs is None or places.crs is None:
        raise ValueError("Both datasets must have a defined CRS.")

    metric_crs = boundary.estimate_utm_crs()

    if metric_crs is None:
        raise ValueError("Could not determine a suitable metric CRS.")

    boundary_m = boundary.to_crs(metric_crs)
    places_m = places.to_crs(metric_crs)

    boundary_m = boundary_m[
        boundary_m.geometry.notna()
        & ~boundary_m.geometry.is_empty
    ].copy()

    places_m = places_m[
        places_m.geometry.notna()
        & ~places_m.geometry.is_empty
    ].copy()

    if boundary_m.empty:
        raise ValueError("No valid city boundary geometries.")

    if places_m.empty:
        raise ValueError("No valid place geometries.")

    return boundary_m, places_m


def create_grid(boundary, cell_size=500):
    if cell_size <= 0:
        raise ValueError("Cell size must be greater than zero.")

    city = boundary.geometry.union_all()

    if city.is_empty:
        raise ValueError("City boundary geometry is empty.")

    minx, miny, maxx, maxy = city.bounds

    cells = []
    grid_id = 0

    for x in np.arange(minx, maxx, cell_size):
        for y in np.arange(miny, maxy, cell_size):
            cell = box(
                x,
                y,
                x + cell_size,
                y + cell_size,
            )

            clipped = cell.intersection(city)

            if clipped.is_empty or clipped.area <= 0:
                continue

            cells.append({
                "grid_id": grid_id,
                "geometry": clipped,
            })

            grid_id += 1

    if not cells:
        raise ValueError("Could not create grid for this city.")

    return gpd.GeoDataFrame(
        cells,
        geometry="geometry",
        crs=boundary.crs,
    )


def calculate_entropy(counts):
    """
    Calculate Shannon entropy and normalized Shannon entropy.

    Empty cells return NaN.
    Non-empty cells are calculated without a minimum
    observation threshold.
    """

    values = np.asarray(counts, dtype=float)
    total = values.sum()

    if total == 0:
        return np.nan, np.nan

    probabilities = values[values > 0] / total

    entropy = -np.sum(
        probabilities * np.log(probabilities)
    )

    normalized = entropy / np.log(len(FUNCTIONS))

    return float(entropy), float(normalized)


def determine_dominant_function(counts):
    """
    Return the dominant function.

    If multiple functions share the maximum count,
    return 'mixed'. Empty cells return None.
    """

    values = np.asarray(counts, dtype=int)

    maximum = values.max()

    if maximum == 0:
        return None

    winners = np.where(values == maximum)[0]

    if len(winners) > 1:
        return "mixed"

    return FUNCTIONS[int(winners[0])]


def analyze_grid(places, boundary, cell_size=500):
    """
    Calculate urban functional indicators for every grid cell.

    Metrics:
    - object_count
    - functional_density
    - functional_presence
    - dominant_function
    - Shannon entropy
    - normalized Shannon entropy
    - counts for all six functional groups

    Shannon entropy is calculated for every non-empty cell.
    No arbitrary reliability threshold is applied.
    """

    boundary_m, places_m = prepare_metric_data(
        boundary,
        places,
    )

    if "function" not in places_m.columns:
        raise ValueError(
            "Places must contain a 'function' column. "
            "Run classify_places() first."
        )

    valid = places_m[
        places_m["function"].isin(FUNCTIONS)
        & places_m.geometry.is_valid
    ].copy()

    if valid.empty:
        raise ValueError(
            "No classified places available for analysis."
        )

    grid = create_grid(
        boundary_m,
        cell_size,
    )

    city = boundary_m.geometry.union_all()

    valid.geometry = (
        valid.geometry
        .intersection(city)
        .representative_point()
    )

    valid = valid[
        valid.geometry.notna()
        & ~valid.geometry.is_empty
    ].copy()

    if valid.empty:
        raise ValueError(
            "No classified places remain inside the city boundary."
        )

    valid = valid.reset_index(drop=True)
    valid["_place_id"] = np.arange(len(valid))

    joined = gpd.sjoin(
        valid,
        grid[["grid_id", "geometry"]],
        how="inner",
        predicate="intersects",
    )

    joined = (
        joined
        .sort_values("grid_id")
        .drop_duplicates(
            subset="_place_id",
            keep="first",
        )
    )

    counts = (
        joined
        .groupby(["grid_id", "function"])
        .size()
        .unstack(fill_value=0)
    )

    counts = counts.reindex(
        columns=FUNCTIONS,
        fill_value=0,
    )

    counts.columns = COUNT_COLUMNS

    grid = grid.merge(
        counts,
        left_on="grid_id",
        right_index=True,
        how="left",
    )

    grid[COUNT_COLUMNS] = (
        grid[COUNT_COLUMNS]
        .fillna(0)
        .astype(int)
    )

    grid["object_count"] = grid[COUNT_COLUMNS].sum(axis=1)

    grid["area_km2"] = (
        grid.geometry.area / 1_000_000
    )

    if (grid["area_km2"] <= 0).any():
        raise ValueError(
            "Grid contains cells with zero or negative area."
        )

    grid["functional_density"] = (
        grid["object_count"] / grid["area_km2"]
    )

    grid["functional_presence"] = (
        grid[COUNT_COLUMNS] > 0
    ).sum(axis=1)

    grid["dominant_function"] = grid[
        COUNT_COLUMNS
    ].apply(
        determine_dominant_function,
        axis=1,
    )

    entropy_results = grid[COUNT_COLUMNS].apply(
        calculate_entropy,
        axis=1,
        result_type="expand",
    )

    grid["shannon_entropy"] = entropy_results[0]
    grid["shannon_normalized"] = entropy_results[1]

    return grid


def summarize_grid(grid):
    """
    Produce descriptive city-level statistics.

    City-wide Shannon entropy is calculated from the
    combined counts of all six functional groups.

    Mean local Shannon entropy is calculated across
    non-empty grid cells only.
    """

    if grid.empty:
        raise ValueError("Cannot summarize an empty grid.")

    total_area = float(grid["area_km2"].sum())
    total_objects = int(grid["object_count"].sum())

    if total_area <= 0:
        raise ValueError("Total grid area must be positive.")

    occupied = grid[
        grid["object_count"] > 0
    ]

    empty = grid[
        grid["object_count"] == 0
    ]

    function_totals = {
        function: int(grid[column].sum())
        for function, column in zip(
            FUNCTIONS,
            COUNT_COLUMNS,
        )
    }

    city_counts = [
        function_totals[function]
        for function in FUNCTIONS
    ]

    city_entropy, city_entropy_normalized = (
        calculate_entropy(city_counts)
    )

    # Local entropy statistics for non-empty cells.
    local_entropy = occupied[
        "shannon_entropy"
    ].dropna()

    local_entropy_normalized = occupied[
        "shannon_normalized"
    ].dropna()

    mean_local_entropy = (
        float(local_entropy.mean())
        if not local_entropy.empty
        else None
    )

    mean_local_entropy_normalized = (
        float(local_entropy_normalized.mean())
        if not local_entropy_normalized.empty
        else None
    )

    return {
        "grid_cells": len(grid),

        "city_area_km2": round(
            total_area,
            2,
        ),

        "classified_objects": total_objects,

        "city_functional_density": round(
            total_objects / total_area,
            2,
        ),

        "mean_cell_density": round(
            float(grid["functional_density"].mean()),
            2,
        ),

        "occupied_cells": len(occupied),

        "occupied_cells_percent": round(
            len(occupied) / len(grid) * 100,
            2,
        ),

        "empty_cells": len(empty),

        "empty_cells_percent": round(
            len(empty) / len(grid) * 100,
            2,
        ),

        "mean_presence_all_cells": round(
            float(grid["functional_presence"].mean()),
            3,
        ),

        "mean_presence_occupied_cells": (
            round(
                float(occupied["functional_presence"].mean()),
                3,
            )
            if not occupied.empty
            else None
        ),

        "city_shannon_entropy": (
            round(city_entropy, 3)
            if not np.isnan(city_entropy)
            else None
        ),

        "city_shannon_normalized": (
            round(city_entropy_normalized, 3)
            if not np.isnan(city_entropy_normalized)
            else None
        ),

        "mean_local_shannon_entropy": (
            round(mean_local_entropy, 3)
            if mean_local_entropy is not None
            else None
        ),

        "mean_local_shannon_normalized": (
            round(mean_local_entropy_normalized, 3)
            if mean_local_entropy_normalized is not None
            else None
        ),

        "shannon_cells": len(local_entropy),

        "shannon_cells_percent_of_all": round(
            len(local_entropy) / len(grid) * 100,
            2,
        ),

        "function_totals": function_totals,
    }
