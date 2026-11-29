"""Where the ships were, step by step, around the time of each slick's radar image.

    uv run scripts/slick_timeline.py            # every slick the map view shows
    uv run scripts/slick_timeline.py 3163202    # one detection

For the time slider in the map view: the positions of the ships near a slick every ten
minutes, from 12 hours before the radar image to 3 hours after it. The 12 hours before are
the AIS positions the ranking already used. The 3 hours after are fetched here, from the
same sources (Kystverket Kystdatahuset; the NOAA MarineCadastre daily file for US cases,
which ends at midnight UTC, so a late image has less than 3 hours after it).

A position between two AIS reports is a straight-line interpolation, and is left out when
the reports are more than an hour apart. Nothing here is used in the ranking.

The ten best-fitting ships carry the same keys (A, B, ...) as in slick_drift_variants.py;
other ships near the slick are included without a key. No vessel identity is written.
Output: data/slicks/timeline/case-<id>.json.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import requests

from cassini import drift, slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
TARGET = OUT / "timeline"
BEFORE_H, AFTER_H, STEP_MIN = 12, 3, 10
MAX_GAP_S = 3600
KEEP = 10
OTHERS = 30  # unkeyed ships kept, nearest to the slick first
LEAD_FIT = 1.0
PAD_LAT, PAD_LON = 0.6, 1.2  # positions farther than this from the slick are not written


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def resample(t: np.ndarray, lat: np.ndarray, lon: np.ndarray, grid: np.ndarray):
    """Positions at the `grid` times by straight-line interpolation between the reports on
    either side; NaN where there is no report on one side or they are over an hour apart."""
    after = np.searchsorted(t, grid, side="left")
    ok = (after > 0) & (after < t.size)
    hit = (after < t.size) & (t[np.minimum(after, t.size - 1)] == grid)
    a = np.clip(after - 1, 0, t.size - 1)
    b = np.clip(after, 0, t.size - 1)
    a = np.where(hit, b, a)
    span = t[b] - t[a]
    ok = (ok | hit) & (span <= MAX_GAP_S)
    w = np.where(span > 0, (grid - t[a]) / np.where(span > 0, span, 1), 0.0)
    out_lat = np.where(ok, lat[a] + (lat[b] - lat[a]) * w, np.nan)
    out_lon = np.where(ok, lon[a] + (lon[b] - lon[a]) * w, np.nan)
    return out_lat, out_lon


def steps(lat: np.ndarray, lon: np.ndarray, box: tuple) -> list:
    """[lon, lat] per step, None where unknown or outside `box` = (lon0, lat0, lon1, lat1)."""
    inside = (lon >= box[0]) & (lon <= box[2]) & (lat >= box[1]) & (lat <= box[3])
    return [
        [round(float(x), 4), round(float(y), 4)] if keep else None
        for x, y, keep in zip(lon, lat, inside & ~np.isnan(lat), strict=True)
    ]


def main() -> None:
    case, lik, variants = (_load(n) for n in ("slick_case", "slick_likelihood", "slick_drift_variants"))  # fmt: skip
    only = {a for a in sys.argv[1:] if a.isdigit()}
    TARGET.mkdir(parents=True, exist_ok=True)
    for path in sorted(variants.displayed()):
        result = json.loads(path.read_text(encoding="utf-8"))
        case_id = result["case"]
        target = TARGET / f"case-{case_id}.json"
        ais = OUT / f"case-{case_id}-ais.json"
        fresh = path.name.startswith("fresh")
        tops = result.get("likelihood_top") or []
        shown = "scene" in result and (not fresh or (tops and tops[0]["score"] >= LEAD_FIT))
        if (only and str(case_id) not in only) or (target.exists() and not only):
            continue
        if not shown or not ais.exists():
            continue
        rows = json.loads(ais.read_text(encoding="utf-8"))
        before = {m: t for m, t in case.to_tracks(rows).items() if t["t"].size >= 5}
        if not before:
            continue
        when = datetime.fromisoformat(result["image_utc"]).replace(tzinfo=UTC)
        t_image = when.timestamp()
        s_lat, s_lon, s_axis = slick.line_points(result["scene"]["lines"])
        ranked = lik.rank(
            lik.pl.near_box(case.undrifted(before, t_image), s_lat, s_lon), s_lat, s_lon, s_axis
        )
        keys = {str(mmsi): chr(65 + i) for i, (mmsi, _score) in enumerate(ranked[:KEEP])}

        us = len(rows[0]) == 6  # NOAA rows; Kystdatahuset rows have twelve columns
        t_to = t_image + AFTER_H * 3600
        if us:  # the daily file ends at midnight UTC
            t_to = min(t_to, when.replace(hour=23, minute=59, second=59).timestamp())
        after_h = round((t_to - t_image) / 3600, 1)
        later = []
        try:
            danish = len(rows[0]) == 9
            fetch = case.fetch_noaa if us else case.fetch_dma if danish else case.fetch_ais
            later = fetch(tuple(result["box"]), t_image, t_to, TARGET / f"after-{case_id}.json")
        except (requests.RequestException, ValueError, SystemExit, OSError) as error:
            print(f"{case_id}: nothing after the image ({type(error).__name__})", flush=True)
            after_h = 0.0
        tracks = case.to_tracks(rows + later)

        grid = t_image + np.arange(-BEFORE_H * 60, AFTER_H * 60 + 1, STEP_MIN) * 60.0
        box = (
            s_lon.min() - PAD_LON,
            s_lat.min() - PAD_LAT,
            s_lon.max() + PAD_LON,
            s_lat.max() + PAD_LAT,
        )
        ships = []
        for mmsi, track in tracks.items():
            if mmsi not in keys and mmsi not in before:
                continue  # a ship first seen after the image says nothing about the source
            lat, lon = resample(track["t"], track["lat"], track["lon"], grid)
            points = steps(lat, lon, box)
            if not any(points):
                continue
            seen = ~np.isnan(lat)
            gap = drift.distance_m(lat[seen][:, None], lon[seen][:, None], s_lat[None, :], s_lon[None, :])  # fmt: skip
            ships.append((keys.get(mmsi), float(gap.min()), points))
        keyed = sorted((s for s in ships if s[0]), key=lambda s: s[0])
        others = sorted((s for s in ships if not s[0]), key=lambda s: s[1])[:OTHERS]
        doc = {
            "case": case_id,
            "step_min": STEP_MIN,
            "from_min": -BEFORE_H * 60,
            "after_h": after_h,
            "ships": [{"key": key, "p": points} for key, _gap, points in keyed + others],
        }
        target.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
        size = target.stat().st_size // 1024
        print(f"{case_id}: {len(keyed)} keyed + {len(others)} other ships, {after_h} h after, {size} kB", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
