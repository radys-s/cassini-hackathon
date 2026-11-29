"""Chance check for one slick: how often does a copy of it, moved to other open
water nearby, find a ship that fits as well as the best ship fits the real slick?

    uv run scripts/slick_chance.py            # every slick the map view shows
    uv run scripts/slick_chance.py 3163202    # one detection

For each slick the line is copied to 16 compass directions at 8 to 20 km and the same
ships (the cached AIS of the case, tracks as sailed, no drift) are ranked again with the
same scorer. A copy is dropped if it touches land, if it lies along the original slick
(more than 20 % of it within 1 km: it would find the same ship), or if its search box
leaves the area AIS was fetched for. Farther than 20 km is not possible without fetching
more AIS, so this measures chance matches in the same local traffic, nothing wider.

"As good" means the copy's best ship scores at least the real slick's best ship. With a
few dozen copies this is still a coarse rate, not a probability, and it says nothing
about whether the detection is oil. Output: data/slicks/chance-<id>.json. No vessel
identity is written.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path

from cassini import drift, drift_data, slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
DISTANCES_KM = (8, 10, 12, 14, 16, 18, 20)
DIRECTIONS = 16
ALONG_M, ALONG_SHARE = 1000.0, 0.2
LEAD_FIT = 1.0  # as in build_desk.py: only slicks shown with a fitting ship are checked


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def shifts() -> list[tuple[float, float]]:
    """(east_km, north_km) of every copy."""
    return [
        (d * math.sin(2 * math.pi * k / DIRECTIONS), d * math.cos(2 * math.pi * k / DIRECTIONS))
        for d in DISTANCES_KM
        for k in range(DIRECTIONS)
    ]


def along_original(c_lat, c_lon, s_lat, s_lon) -> bool:
    gap = drift.distance_m(c_lat[:, None], c_lon[:, None], s_lat[None, :], s_lon[None, :])
    return float((gap.min(axis=1) < ALONG_M).mean()) > ALONG_SHARE


def inside_fetch(c_lat, c_lon, box, reach=(0.5, 0.4)) -> bool:
    """The copy's search box (as near_box draws it) lies inside the fetched AIS box."""
    return (
        c_lon.min() - reach[0] >= box[0] - 1e-6
        and c_lat.min() - reach[1] >= box[1] - 1e-6
        and c_lon.max() + reach[0] <= box[2] + 1e-6
        and c_lat.max() + reach[1] <= box[3] + 1e-6
    )


def check(result: dict, ais_rows: list, case, lik, survey) -> dict:
    lines = result["scene"]["lines"]
    s_lat, s_lon, s_axis = slick.line_points(lines)
    t_image = case.datetime.fromisoformat(result["image_utc"]).replace(tzinfo=case.UTC).timestamp()
    tracks = {m: t for m, t in case.to_tracks(ais_rows).items() if t["t"].size >= 5}
    prepared = case.undrifted(tracks, t_image)
    real = lik.rank(lik.pl.near_box(prepared, s_lat, s_lon), s_lat, s_lon, s_axis)
    top = real[0][1] if real else 0.0
    box = result["box"]
    is_land = drift_data.land_mask(tuple(box), ROOT / "data" / "ne_10m_land.geojson")
    skipped = {"land": 0, "along_original": 0, "outside_ais": 0}
    scores = []
    for east, north in shifts():
        c_lat, c_lon = survey.moved(s_lat, s_lon, east, north)
        if not inside_fetch(c_lat, c_lon, box):
            skipped["outside_ais"] += 1
        elif is_land(c_lat, c_lon).any():
            skipped["land"] += 1
        elif along_original(c_lat, c_lon, s_lat, s_lon):
            skipped["along_original"] += 1
        else:
            ranked = lik.rank(lik.pl.near_box(prepared, c_lat, c_lon), c_lat, c_lon, s_axis)
            scores.append(ranked[0][1] if ranked else 0.0)
    return {
        "case": result["case"],
        "top": round(top, 3),
        "copies": len(scores),
        "as_good": sum(s >= top for s in scores),
        "fit_1_or_more": sum(s >= LEAD_FIT for s in scores),
        "skipped": skipped,
        "distances_km": list(DISTANCES_KM),
        "directions": DIRECTIONS,
    }


def displayed() -> list[Path]:
    files = list(OUT.glob("case-*-nodrift.json"))
    manifest = OUT / "fresh-list.json"
    if manifest.exists():
        scan = json.loads(manifest.read_text(encoding="utf-8"))
        ids = scan["ids"] if isinstance(scan, dict) else scan
        files += [OUT / f"fresh-{i}-nodrift.json" for i in ids]
    pilot = OUT / "dk-list.json"  # detections in Danish waters (slick_case.py --dk)
    if pilot.exists():
        ids = json.loads(pilot.read_text(encoding="utf-8"))["ids"]
        files += [OUT / f"dk-{i}-nodrift.json" for i in ids]
    return [f for f in files if f.exists()]


def main() -> None:
    case, lik, survey = _load("slick_case"), _load("slick_likelihood"), _load("slick_survey")
    only = {a for a in sys.argv[1:] if a.isdigit()}
    for path in sorted(displayed()):
        result = json.loads(path.read_text(encoding="utf-8"))
        case_id = result["case"]
        target = OUT / f"chance-{case_id}.json"
        ais = OUT / f"case-{case_id}-ais.json"
        if (only and str(case_id) not in only) or (target.exists() and not only):
            continue
        tops = result.get("likelihood_top") or []
        if "scene" not in result or not tops or tops[0]["score"] < LEAD_FIT or not ais.exists():
            continue
        row = check(result, json.loads(ais.read_text(encoding="utf-8")), case, lik, survey)
        target.write_text(json.dumps(row), encoding="utf-8")
        print(case_id, f"fit {row['top']}", f"{row['as_good']} of {row['copies']} as good",
              row["skipped"], flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
