"""Slicks with a known appearance window: does dating a slick rescue track matching?

    uv run scripts/slick_fresh.py 2024-09-16 2024-10-15 2024-07-30 2024-08-06 2024-03-20

Sentinel-1 images the survey area twice on these days, about 11 hours apart. An evening
detection that lies inside the morning scene's footprint, with no morning detection within
10 km, was laid between the two passes ("dated"). Its source must be inside the survey's
12 h look-back. This script classifies every eligible detection and pools the unchanged
survey scores per class with scripts/slick_pool.py.

Protocol and reading: docs/slick-leads.md. Needs data/slicks/cerulean-<day>.json and
survey-<day>-12h.json. Scene footprints come from the Copernicus Data Space STAC catalogue
and are cached in data/slicks/s1-scenes-<day>.json. Writes data/slicks/fresh-<tag>.json.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import requests
from shapely.geometry import Point, shape

from cassini import drift

ROOT = Path(__file__).resolve().parent.parent
STAC = "https://stac.dataspace.copernicus.eu/v1/search"
AREA = (9.5, 54.3, 13.5, 58.1)
EARLIER_H = (3.0, 13.0)
NEAR_M = 10_000.0
MIN_LENGTH_M = 3000.0

_spec = importlib.util.spec_from_file_location("slick_pool", ROOT / "scripts" / "slick_pool.py")
pool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pool)


def stamp(text: str) -> float:
    t = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=UTC)).timestamp()


def points(item: dict) -> np.ndarray:
    """All centre-line vertices of a detection as an (n, 2) array of lon, lat."""
    out = []
    for feature in item["centerlines"]["features"]:
        geometry = feature["geometry"]
        lines = (
            [geometry["coordinates"]]
            if geometry["type"] == "LineString"
            else geometry["coordinates"]
        )
        for line in lines:
            out += [(p[0], p[1]) for p in line]
    return np.array(out, dtype=float)


def classify(item: dict, items: list[dict], scenes: list[tuple[float, object]]) -> str:
    """'dated', 'seen before' or 'undated' for one detection.

    `scenes` = (acquisition time, footprint) of the day's Sentinel-1 scenes; `items` = every
    detection of the day, any length.
    """
    t = stamp(item["slick_timestamp"])
    pts = points(item)
    centre = Point(float(pts[:, 0].mean()), float(pts[:, 1].mean()))
    lo, hi = EARLIER_H[0] * 3600, EARLIER_H[1] * 3600
    if not any(lo <= t - s_t <= hi and footprint.contains(centre) for s_t, footprint in scenes):
        return "undated"
    for other in items:
        if not lo <= t - stamp(other["slick_timestamp"]) <= hi:
            continue
        o = points(other)
        gap = drift.distance_m(pts[:, 1][:, None], pts[:, 0][:, None], o[:, 1][None], o[:, 0][None])
        if float(gap.min()) <= NEAR_M:
            return "seen before"
    return "dated"


def scenes_of(day: str) -> list[tuple[float, object]]:
    cache = ROOT / "data" / "slicks" / f"s1-scenes-{day}.json"
    if not cache.exists():
        r = requests.post(
            STAC,
            json={
                "collections": ["sentinel-1-grd"],
                "bbox": list(AREA),
                "datetime": f"{day}T00:00:00Z/{day}T23:59:59Z",
                "limit": 100,
            },
            timeout=120,
        )
        r.raise_for_status()
        cache.write_text(json.dumps(r.json()), encoding="utf-8")
    features = json.loads(cache.read_text(encoding="utf-8"))["features"]
    return [(stamp(f["properties"]["datetime"]), shape(f["geometry"])) for f in features]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("days", nargs="+")
    ap.add_argument("--tag", default=None)
    args = ap.parse_args()
    folder = ROOT / "data" / "slicks"
    by_class: dict[str, list[dict]] = {"dated": [], "seen before": [], "undated": []}
    counts = []
    for day in args.days:
        items = json.loads((folder / f"cerulean-{day}.json").read_text(encoding="utf-8"))
        survey = json.loads((folder / f"survey-{day}-12h.json").read_text(encoding="utf-8"))
        rows = {r["id"]: r for r in survey["rows"]}
        scenes = scenes_of(day)
        day_count = {"day": day, "dated": 0, "seen before": 0, "undated": 0}
        for item in items:
            if (item["length"] or 0) < MIN_LENGTH_M or item["id"] not in rows:
                continue
            label = classify(item, items, scenes)
            day_count[label] += 1
            by_class[label] += pool.per_slick([rows[item["id"]]], survey["strong_match_level"])
        counts.append(day_count)
    result = {"days": args.days, "counts_per_day": counts, "classes": {}}
    for label, items_ in by_class.items():
        paired = [i for i in items_ if i["n_controls"]]
        result["classes"][label] = {
            "slicks": len(items_),
            "paired": len(paired),
            "real_strong": int(sum(i["real_strong"] for i in items_)),
            "controls": sum(i["n_controls"] for i in paired),
            "controls_strong": int(sum(i["controls_strong"] for i in paired)),
            "image_times": len({i["image"] for i in items_}),
            **(pool.estimates(items_) if items_ else {}),
            "interval_95": pool.bootstrap(items_) if items_ else {},
        }
    d = result["classes"]["dated"]
    if d["paired"] < 10:
        result["verdict"] = "no verdict (fewer than 10 paired dated slicks)"
    elif d["paired_gap"] >= 0.25 and d["interval_95"]["paired_gap"][0] > 0:
        result["verdict"] = "dating helps"
    else:
        result["verdict"] = "dating does not rescue track matching here"
    tag = args.tag or f"{len(args.days)}days"
    path = folder / f"fresh-{tag}.json"
    path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
