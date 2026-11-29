"""Each slick carried backwards in time, for the time slider in the map view.

    uv run scripts/slick_backtrack.py            # every slick the map view shows
    uv run scripts/slick_backtrack.py 3163202    # one detection

The radar shows where the slick is at image time. This asks the reverse question of the
drift views: where was the water that holds the slick now, 1, 2, ... 12 hours earlier?
Every point of the slick is moved back along the modelled surface current (and, in a second
view, the current plus 3 % of the 10 m wind). A ship that was on that moving line at the
same moment is where a discharge that ended up in the slick could have entered the water.

It is a model, not an observation: the slick did not exist as this whole line earlier, and
the error of the current grows with every hour back (about 0.3 km per hour for the 0.09 m/s
the ranking assumes). Nothing here enters the ranking.

Uses the forcing each case already has (slick_drift_variants.py; no download) and the timed
ship positions of slick_timeline.py to find, per keyed ship, the moment it was nearest to
the back-tracked slick. Output: data/slicks/backtrack/case-<id>.json. No vessel identity.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from cassini import drift, drift_data, forcing_open, slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
TARGET = OUT / "backtrack"
HOURS, STEP_MIN, STORE_EVERY = 12, 10, 2  # computed every 10 min, written every 20
WIND_SHARE = 0.03
MAX_POINTS = 60  # per slick, over all its lines
LEAD_FIT = 1.0


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def backtrack(forcing, lat, lon, t_image: float, steps: int, step_s: float, windage: float = 0.0):
    """Positions of the points at t_image, t_image - step_s, ... (steps + 1 rows), moved
    against the current (plus `windage` of the wind) in 5-minute sub-steps."""
    lat = np.array(lat, dtype=float)
    lon = np.array(lon, dtype=float)
    rows = [(lat.copy(), lon.copy())]
    t, sub = t_image, 300.0
    for _ in range(steps):
        for _ in range(int(step_s / sub)):
            uc, vc, uw, vw = forcing.sample(t, lat, lon)
            dlat, dlon = drift.metres_to_degrees(
                -(uc + windage * uw) * sub, -(vc + windage * vw) * sub, lat
            )
            lat += dlat
            lon += dlon
            t -= sub
        rows.append((lat.copy(), lon.copy()))
    return rows


def thin(lines: list, limit: int = MAX_POINTS) -> list[np.ndarray]:
    """The slick's lines as arrays of [lon, lat], thinned to about `limit` points in all."""
    total = sum(len(line) for line in lines)
    every = max(1, int(np.ceil(total / limit)))
    kept = []
    for line in lines:
        points = np.array(line, dtype=float)
        pick = sorted(set(range(0, len(points), every)) | {len(points) - 1})
        if len(pick) > 1:
            kept.append(points[pick])
    return kept


def written(rows: list, cuts: np.ndarray) -> list:
    """Every second row as lines of [lon, lat], split back into the slick's own lines."""
    out = []
    for lat, lon in rows[::STORE_EVERY]:
        out.append(
            [
                [[round(float(x), 4), round(float(y), 4)] for x, y in zip(xs, ys, strict=True)]
                for xs, ys in zip(np.split(lon, cuts), np.split(lat, cuts), strict=True)
            ]
        )
    return out


def nearest(rows: list, ship: list, image_index: int) -> dict | None:
    """When a ship (positions per 10-minute step, None where unknown) was nearest to the
    back-tracked slick: the distance and how long before the image."""
    best = None
    for k, (lat, lon) in enumerate(rows):
        j = image_index - k
        if j < 0 or j >= len(ship) or not ship[j]:
            continue
        gap = float(drift.distance_m(ship[j][1], ship[j][0], lat, lon).min())
        if best is None or gap < best[0]:
            best = (gap, k)
    if best is None:
        return None
    return {"km": round(best[0] / 1000, 1), "min_before": best[1] * STEP_MIN}


def main() -> None:
    variants = _load("slick_drift_variants")
    only = {a for a in sys.argv[1:] if a.isdigit()}
    TARGET.mkdir(parents=True, exist_ok=True)
    for path in sorted(variants.displayed()):
        result = json.loads(path.read_text(encoding="utf-8"))
        case_id = result["case"]
        target = TARGET / f"case-{case_id}.json"
        fresh = path.name.startswith("fresh")
        tops = result.get("likelihood_top") or []
        shown = "scene" in result and (not fresh or (tops and tops[0]["score"] >= LEAD_FIT))
        done = OUT / "drift-variants" / f"case-{case_id}.json"
        if (only and str(case_id) not in only) or (target.exists() and not only):
            continue
        if not shown or not done.exists():
            continue
        source = json.loads(done.read_text(encoding="utf-8"))["forcing"]
        when = datetime.fromisoformat(result["image_utc"]).replace(tzinfo=UTC)
        day, box = when.date(), tuple(result["box"])
        wind_url = drift_data.RECENT_WIND_URL if fresh else drift_data.ARCHIVE_URL
        if "HYCOM" in source:
            cache = OUT / "drift-variants" / f"forcing-open-{case_id}.npz"
            if not cache.exists():
                continue
            forcing = forcing_open.fetch_forcing(box, day, cache=cache, wind_url=wind_url)
        else:
            cache = OUT / f"case-{case_id}-forcing.json"
            if not cache.exists():
                continue
            forcing = drift_data.fetch_forcing(
                box, (day - timedelta(days=1)).isoformat(), day.isoformat(), 0.2, cache, wind_url
            )
        lines = thin(result["scene"]["lines"])
        if not lines:
            continue
        cuts = np.cumsum([len(line) for line in lines])[:-1]
        lon, lat = np.concatenate(lines)[:, 0], np.concatenate(lines)[:, 1]
        steps = HOURS * 60 // STEP_MIN
        views = {"current": backtrack(forcing, lat, lon, when.timestamp(), steps, STEP_MIN * 60)}
        if np.any(forcing.u_wind):
            views["wind"] = backtrack(
                forcing, lat, lon, when.timestamp(), steps, STEP_MIN * 60, WIND_SHARE
            )

        # Where every point of the full slick line was, for the nearest-approach figures.
        s_lat, s_lon, _axis = slick.line_points(result["scene"]["lines"])
        full = backtrack(forcing, s_lat, s_lon, when.timestamp(), steps, STEP_MIN * 60)
        meets = {}
        timed = OUT / "timeline" / f"case-{case_id}.json"
        if timed.exists():
            moving = json.loads(timed.read_text(encoding="utf-8"))
            image_index = -moving["from_min"] // moving["step_min"]
            for ship in moving["ships"]:
                found = ship["key"] and nearest(full, ship["p"], image_index)
                if found:
                    meets[ship["key"]] = found
        doc = {
            "case": case_id,
            "step_min": STEP_MIN * STORE_EVERY,
            "wind_pct": round(WIND_SHARE * 100),
            "forcing": source,
            "views": {name: written(rows, cuts) for name, rows in views.items()},
            "meets": meets,
        }
        target.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
        first = meets.get("A")
        moved = float(drift.distance_m(lat, lon, *views["current"][-1]).mean()) / 1000
        print(f"{case_id}: views {list(views)}, moved {moved:.1f} km in {HOURS} h, Ship A {first}, {target.stat().st_size // 1024} kB", flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
