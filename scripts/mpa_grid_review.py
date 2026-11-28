"""Summarize spatial attribution limits in the Paolo et al. 2017–2021 archive.

Run with uv run --with pyarrow scripts/mpa_grid_review.py data/gfw-study.
"""

import argparse
import csv
import io
import json
from pathlib import Path
from zipfile import ZipFile

from pyarrow import feather
from shapely import box, from_wkt, make_valid, prepare


def summarize(grid, geometry):
    """Count positive evidence cells without allocating their contents across boundaries."""
    west, south, east, north = geometry.bounds
    window = grid.filter(
        (grid["lon_index"].to_numpy() < east * 5)
        & (grid["lon_index"].to_numpy() + 1 > west * 5)
        & (grid["lat_index"].to_numpy() < north * 5)
        & (grid["lat_index"].to_numpy() + 1 > south * 5)
    )
    counts = {
        "observed_cells": 0,
        "positive_cells_inside": 0,
        "positive_cells_straddling": 0,
    }
    prepare(geometry)
    for row in window.to_pylist():
        if row["overpasses_2017_2021"] <= 0:
            continue
        lon, lat = row["lon_index"], row["lat_index"]
        cell = box(lon / 5, lat / 5, (lon + 1) / 5, (lat + 1) / 5)
        if not geometry.intersects(cell) or geometry.touches(cell):
            continue
        counts["observed_cells"] += 1
        if row["dark_fishing"] > 0:
            key = "positive_cells_inside" if geometry.covers(cell) else "positive_cells_straddling"
            counts[key] += 1
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_directory", type=Path)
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
            results.append(
                {
                    "archive_zone_id": zone["mpa_id"],
                    "archive_zone": zone["mpa_name"],
                    "archive_no_take": zone["no_take"],
                    **summarize(grid, geometry),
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
