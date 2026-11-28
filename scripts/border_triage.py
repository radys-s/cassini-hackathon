"""Rank coherent changes in two aligned raster scenes.

Example:
    uv run scripts/border_triage.py before.tif after.tif --source sentinel-2
        --before-date 2026-10-01 --after-date 2026-10-06 --resolution 10
        --threshold 0.15 --output leads.json

This is an analyst queue. A lead is not evidence of smuggling or other crime.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import rasterio

from cassini.triage import rank_changes

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("before", type=Path)
parser.add_argument("after", type=Path)
parser.add_argument("--source", required=True)
parser.add_argument("--before-date", required=True)
parser.add_argument("--after-date", required=True)
parser.add_argument("--resolution", type=float, required=True, help="pixel size in metres")
parser.add_argument(
    "--threshold", type=float, required=True, help="absolute change in raster units"
)
parser.add_argument("--min-pixels", type=int, default=4)
parser.add_argument("--output", type=Path, default=Path("data/change-leads.json"))
args = parser.parse_args()

with rasterio.open(args.before) as before_src, rasterio.open(args.after) as after_src:
    if (
        before_src.shape != after_src.shape
        or before_src.transform != after_src.transform
        or before_src.crs is None
        or before_src.crs != after_src.crs
    ):
        parser.error("before and after must have identical shape and georeferencing")
    before = before_src.read(1, masked=True).astype(float).filled(np.nan)
    after = after_src.read(1, masked=True).astype(float).filled(np.nan)

try:
    leads = rank_changes(
        before,
        after,
        before_timestamp=args.before_date,
        after_timestamp=args.after_date,
        source=args.source,
        spatial_resolution_m=args.resolution,
        threshold=args.threshold,
        min_pixels=args.min_pixels,
    )
except ValueError as exc:
    parser.error(str(exc))
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(leads, indent=2) + "\n", encoding="utf-8")
print(f"Wrote {len(leads)} unverified change lead(s) to {args.output}")
