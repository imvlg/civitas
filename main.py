
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote
import webbrowser

import pandas as pd

from src.data_loader import load_city_data, city_slug
from src.classifier import classify_places, classification_summary
from src.analysis import analyze_grid, summarize_grid
from src.visualization import create_dashboard


DEFAULT_CELL_SIZE = 500

FUNCTIONS = [
    "education",
    "healthcare",
    "transport",
    "commerce",
    "public_services",
    "culture_leisure",
]


class QuietHTTPRequestHandler(SimpleHTTPRequestHandler):
    """HTTP handler without repetitive request logs."""

    def log_message(self, format, *args):
        pass


def start_local_server(directory):
    """
    Create a local HTTP server on an automatically selected port.
    The server binds only to localhost.
    """

    directory = Path(directory).resolve()

    handler = partial(
        QuietHTTPRequestHandler,
        directory=str(directory),
    )

    return ThreadingHTTPServer(
        ("127.0.0.1", 0),
        handler,
    )


def choose_cell_size():
    print("\nGRID CELL SIZE")
    print("1. 250 m — detailed analysis")
    print("2. 500 m — standard analysis (recommended)")
    print("3. 1000 m — general overview")

    choice = input("\nChoose resolution [2]: ").strip()

    sizes = {
        "1": 250,
        "2": 500,
        "3": 1000,
        "": DEFAULT_CELL_SIZE,
    }

    if choice not in sizes:
        print("Invalid choice. Using 500 m.")
        return DEFAULT_CELL_SIZE

    return sizes[choice]


def print_classification_summary(summary, places):
    print("\nCLASSIFICATION SUMMARY")
    print("-" * 45)

    print(f"Total places: {summary['total']:,}")
    print(f"Classified: {summary['classified']:,}")
    print(f"Unclassified: {summary['unclassified']:,}")
    print(f"Coverage: {summary['coverage_percent']:.2f}%")

    print("\nFUNCTION DISTRIBUTION")
    print("-" * 45)

    distribution = (
        places["function"]
        .value_counts()
        .reindex(FUNCTIONS, fill_value=0)
    )

    print(distribution.to_string())


def print_analysis_summary(summary, grid):
    print("\nSPATIAL ANALYSIS")
    print("-" * 45)

    print(f"Grid cells: {summary['grid_cells']:,}")
    print(f"City area: {summary['city_area_km2']:.2f} km²")
    print(f"Classified objects: {summary['classified_objects']:,}")

    print("\nFUNCTIONAL DENSITY")
    print("-" * 45)

    print(
        f"City-wide density: "
        f"{summary['city_functional_density']:.2f} objects/km²"
    )

    print(
        f"Mean cell density: "
        f"{summary['mean_cell_density']:.2f} objects/km²"
    )

    print("\nFUNCTIONAL PRESENCE")
    print("-" * 45)

    print(
        f"Occupied cells: "
        f"{summary['occupied_cells']:,} "
        f"({summary['occupied_cells_percent']:.2f}%)"
    )

    print(
        f"Empty cells: "
        f"{summary['empty_cells']:,} "
        f"({summary['empty_cells_percent']:.2f}%)"
    )

    print(
        f"Mean presence across all cells: "
        f"{summary['mean_presence_all_cells']:.3f} / 6"
    )

    print(
        f"Mean presence in occupied cells: "
        f"{summary['mean_presence_occupied_cells']:.3f} / 6"
    )

    print("\nFUNCTIONAL DIVERSITY — SHANNON")
    print("-" * 45)

    print(
        f"City-wide Shannon entropy: "
        f"{summary['city_shannon_entropy']}"
    )

    print(
        f"City-wide normalized Shannon: "
        f"{summary['city_shannon_normalized']}"
    )

    print(
        f"Mean local Shannon entropy: "
        f"{summary['mean_local_shannon_entropy']}"
    )

    print(
        f"Mean local normalized Shannon: "
        f"{summary['mean_local_shannon_normalized']}"
    )

    print(
        f"Cells with calculated Shannon: "
        f"{summary['shannon_cells']:,} "
        f"({summary['shannon_cells_percent_of_all']:.2f}%)"
    )

    print("\nFUNCTION TOTALS")
    print("-" * 45)

    for function, count in summary["function_totals"].items():
        print(f"{function}: {count:,}")

    print("\nDOMINANT FUNCTIONS")
    print("-" * 45)

    print(
        grid["dominant_function"]
        .value_counts(dropna=False)
        .to_string()
    )


def save_outputs(
    grid,
    summary,
    classification,
    output_dir,
    cell_size,
):
    output_dir.mkdir(parents=True, exist_ok=True)

    geojson_path = output_dir / "civitas_analysis.geojson"
    csv_path = output_dir / "civitas_analysis.csv"
    summary_path = output_dir / "civitas_summary.csv"

    grid.to_file(
        geojson_path,
        driver="GeoJSON",
    )

    grid.drop(columns="geometry").to_csv(
        csv_path,
        index=False,
    )

    summary_row = {
        key: value
        for key, value in summary.items()
        if key != "function_totals"
    }

    summary_row.update({
        f"count_{function}": count
        for function, count in summary["function_totals"].items()
    })

    summary_row.update({
        f"classification_{key}": value
        for key, value in classification.items()
    })

    summary_row["cell_size_m"] = cell_size

    pd.DataFrame([summary_row]).to_csv(
        summary_path,
        index=False,
    )

    return geojson_path, csv_path, summary_path


def main():

    city_name = input("\nEnter city name: ").strip()

    if not city_name:
        print("City name cannot be empty.")
        return

    cell_size = choose_cell_size()

    project_dir = Path.cwd().resolve()

    output_dir = project_dir / "outputs" / city_slug(city_name)
    output_dir.mkdir(parents=True, exist_ok=True)

    server = None

    try:
        print("\n[1/4] LOADING CITY DATA")

        boundary, places = load_city_data(city_name)

        print("\n[2/4] CLASSIFYING URBAN FUNCTIONS")

        places = classify_places(places)
        classification = classification_summary(places)

        print_classification_summary(
            classification,
            places,
        )

        print("\n[3/4] ANALYZING CITY STRUCTURE")

        grid = analyze_grid(
            places,
            boundary,
            cell_size=cell_size,
        )

        summary = summarize_grid(grid)

        print_analysis_summary(
            summary,
            grid,
        )

        print("\n[4/4] CREATING DASHBOARD")

        dashboard_path = output_dir / "civitas_dashboard.html"

        create_dashboard(
            grid=grid,
            city_name=city_name,
            output_path=str(dashboard_path),
        )

        geojson_path, csv_path, summary_path = save_outputs(
            grid=grid,
            summary=summary,
            classification=classification,
            output_dir=output_dir,
            cell_size=cell_size,
        )

        print("\n" + "=" * 50)
        print("ANALYSIS COMPLETE")
        print("=" * 50)

        print(f"\nCity: {city_name}")
        print(f"Resolution: {cell_size} m")

        print(f"\nDashboard: {dashboard_path}")
        print(f"GeoJSON:   {geojson_path}")
        print(f"Grid CSV:  {csv_path}")
        print(f"Summary:   {summary_path}")

        print("\nStarting local dashboard server...")

        server = start_local_server(project_dir)

        host, port = server.server_address

        relative_dashboard = dashboard_path.resolve().relative_to(
            project_dir
        )

        dashboard_url = (
            f"http://{host}:{port}/"
            + quote(relative_dashboard.as_posix(), safe="/")
        )

        print(f"\nDashboard URL: {dashboard_url}")
        print("Opening interactive dashboard...")
        print("\nThe local server is running.")
        print("Keep this terminal open while using the map.")
        print("Press Ctrl+C here to stop civitas.")

        webbrowser.open(dashboard_url)

        server.serve_forever(poll_interval=0.5)

    except KeyboardInterrupt:
        print("\nStopping civitas...")

    except Exception as error:
        print(f"\nERROR: {error}")
        print(
            "\nCheck the error message. "
            "No completed analysis should be assumed."
        )

    finally:
        if server is not None:
            server.server_close()

        print("Local dashboard server stopped.")


if __name__ == "__main__":
    main()
