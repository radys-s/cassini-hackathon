"""Summarize spatial attribution limits in the Paolo et al. 2017–2021 archive.

Run with uv run --with pyarrow scripts/mpa_grid_review.py data/gfw-study.
"""

import argparse
import csv
import io
import json
from pathlib import Path
from zipfile import ZipFile

import matplotlib
from pyarrow import feather
from shapely import box, from_wkt, make_valid, prepare


def review_cells(grid, geometry):
    """Classify observed cells with positive-area overlap."""
    west, south, east, north = geometry.bounds
    window = grid.filter(
        (grid["lon_index"].to_numpy() < east * 5)
        & (grid["lon_index"].to_numpy() + 1 > west * 5)
        & (grid["lat_index"].to_numpy() < north * 5)
        & (grid["lat_index"].to_numpy() + 1 > south * 5)
    )
    cells = {"inside": [], "straddling": [], "other": []}
    prepare(geometry)
    for row in window.to_pylist():
        if row["overpasses_2017_2021"] <= 0:
            continue
        lon, lat = row["lon_index"], row["lat_index"]
        cell = box(lon / 5, lat / 5, (lon + 1) / 5, (lat + 1) / 5)
        if not geometry.intersects(cell) or geometry.touches(cell):
            continue
        if row["dark_fishing"] <= 0:
            cells["other"].append(cell)
        else:
            key = "inside" if geometry.covers(cell) else "straddling"
            cells[key].append(cell)
    return cells


def polygon_parts(geometry):
    if geometry.geom_type == "Polygon":
        yield geometry
    elif geometry.geom_type in {"GeometryCollection", "MultiPolygon"}:
        for part in geometry.geoms:
            yield from polygon_parts(part)


def plot_review(output, geometry, cells):
    """Render the two evidence rules on the same map extent."""
    matplotlib.use("Agg")
    from matplotlib import pyplot as plt
    from matplotlib.patches import Patch, Rectangle

    fig, axes = plt.subplots(1, 2, figsize=(10.8, 6.2), sharex=True, sharey=True)
    colors = {"inside": "#087c74", "straddling": "#e7a241", "other": "#dbe1e5"}
    inside = len(cells["inside"])
    total = inside + len(cells["straddling"])
    for ax, include_straddling, title in zip(
        axes,
        (True, False),
        (
            f"Any overlap · {total} positive cells",
            f"Entire cell inside · {inside} positive cells",
        ),
        strict=True,
    ):
        for label in ("other", "straddling", "inside"):
            color = colors[label] if label != "straddling" or include_straddling else "#f1f2f3"
            for cell in cells[label]:
                west, south, east, north = cell.bounds
                ax.add_patch(
                    Rectangle(
                        (west, south),
                        east - west,
                        north - south,
                        facecolor=color,
                        edgecolor="white",
                        linewidth=0.4,
                    )
                )
        for polygon in polygon_parts(geometry):
            for ring in (polygon.exterior, *polygon.interiors):
                ax.plot(*ring.xy, color="#202b3a", linewidth=0.85)
        ax.autoscale_view()
        ax.set(aspect="equal", title=title, xlabel="Longitude (°)")
        ax.spines[["right", "top"]].set_visible(False)
    axes[0].set_ylabel("Latitude (°)")
    fig.suptitle("Galápagos Conservation Zone · Sentinel-1 activity grid, 2017–2021")
    legend = [
        Patch(facecolor=colors["inside"], label="Positive, inside"),
        Patch(facecolor=colors["straddling"], label="Positive, crosses boundary (faded at right)"),
        Patch(facecolor=colors["other"], label="Observed, no positive score"),
        Patch(facecolor="none", edgecolor="#202b3a", label="Archived zone boundary"),
    ]
    fig.legend(handles=legend, loc="lower center", bbox_to_anchor=(0.5, 0.09), ncol=2)
    fig.text(
        0.5,
        0.04,
        "Positive indicates a model-weighted AIS-unmatched fishing score above zero. "
        "Paolo et al. · CC BY 4.0",
        ha="center",
        fontsize=9,
    )
    fig.subplots_adjust(bottom=0.27, top=0.86)
    fig.savefig(output, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_directory", type=Path)
    parser.add_argument("--figure", type=Path, help="save a Conservation Zone comparison PNG")
    args = parser.parse_args()
    grid = feather.read_table(
        args.archive_directory / "raster_5th_degree.feather",
        columns=["lat_index", "lon_index", "dark_fishing", "overpasses_2017_2021"],
    )
    csv.field_size_limit(8_000_000)
    results = []
    with (
        ZipFile(args.archive_directory / "galapagos_mpa_boundaries.csv.zip") as archive,
        archive.open("galapagos_mpa_boundaries.csv") as file,
        io.TextIOWrapper(file, encoding="utf-8-sig") as text,
    ):
        for zone in csv.DictReader(text):
            geometry = make_valid(from_wkt(zone["mpa_boundary_wkt"]))
            cells = review_cells(grid, geometry)
            if args.figure and zone["mpa_id"] == "901":
                plot_review(args.figure, geometry, cells)
            results.append(
                {
                    "archive_zone_id": zone["mpa_id"],
                    "archive_zone": zone["mpa_name"],
                    "archive_no_take": zone["no_take"],
                    "observed_cells": sum(map(len, cells.values())),
                    "positive_cells_inside": len(cells["inside"]),
                    "positive_cells_straddling": len(cells["straddling"]),
                }
            )
    print(
        json.dumps(
            {
                "source": "Paolo et al., Figshare 24309475 v4, CC BY 4.0",
                "observation_period": "2017–2021",
                "cell_width_degrees": 0.2,
                "positive_cell_definition": "positive model-weighted AIS-unmatched fishing score",
                "zones": results,
            },
            indent=2,
            ensure_ascii=True,
        )
    )


if __name__ == "__main__":
    main()
