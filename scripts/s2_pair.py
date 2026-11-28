"""Fetch a before/after Sentinel-2 pair on one pixel grid. No account needed.

    uv run scripts/s2_pair.py 14.40,50.06,14.46,50.10 2024-05-01 2025-05-01 --name prague-test

Writes data/pairs/<name>/before.tif, after.tif (bands red, green, blue, nir; uint16
reflectance x10000, 0 = no data), before_cloud.tif, after_cloud.tif (1 = cloud or shadow)
and meta.json with scene ids, times, cloud fractions and source. For change detectors that
want one layer it also writes before_<band>.tif and after_<band>.tif (float32, NaN where
there is no data or cloud). The two rasters share
CRS, transform and shape, so they can go straight into a change detector.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from cassini import s2pair
from cassini.geo import parse_bbox

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "bbox", help="west,south,east,north in degrees, or a name from cassini.geo.AOIS"
    )
    ap.add_argument("before", help="YYYY-MM-DD")
    ap.add_argument("after", help="YYYY-MM-DD")
    ap.add_argument("--name", default="pair")
    ap.add_argument("--window-days", type=int, default=15)
    ap.add_argument("--max-cloud", type=float, default=20.0)
    ap.add_argument(
        "--single-band",
        default="nir",
        choices=s2pair.DEFAULT_BANDS,
        help="also write <when>_<band>.tif: float32, NaN = no data or cloud (default nir, B08)",
    )
    args = ap.parse_args()

    pair = s2pair.load_pair(
        parse_bbox(args.bbox),
        args.before,
        args.after,
        window_days=args.window_days,
        max_cloud=args.max_cloud,
    )
    out = ROOT / "data" / "pairs" / args.name
    for when in ("before", "after"):
        meta = pair[f"{when}_meta"]
        s2pair.write_geotiff(
            out / f"{when}.tif", pair[when], pair["transform"], pair["crs"], pair["bands"], meta
        )
        s2pair.write_geotiff(
            out / f"{when}_cloud.tif",
            pair[f"{when}_cloud"].astype(np.uint8)[None],
            pair["transform"],
            pair["crs"],
            ["cloud_or_shadow"],
            meta,
        )
        s2pair.write_single_band(
            out / f"{when}_{args.single_band}.tif",
            s2pair.masked_band(pair[when], pair["bands"], args.single_band, pair[f"{when}_cloud"]),
            pair["transform"],
            pair["crs"],
            args.single_band,
            meta,
        )
        print(
            f"{when:6} {meta['id']}  {meta['datetime'][:19]}  tile cloud {meta['tile_cloud_cover_pct']:.1f} %"
            f"  cloud in window {meta['cloud_fraction_in_window']:.1%}"
            f"  no data {meta['nodata_fraction_in_window']:.1%}"
        )
    (out / "meta.json").write_text(json.dumps(pair["meta"], indent=1), encoding="utf-8")
    print(f"shape {pair['before'].shape}, {pair['crs']}, same tile: {pair['meta']['same_tile']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
