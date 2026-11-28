"""Ship at the head of the slick: is a moving ship found at the end of a detected slick?

    uv run scripts/slick_endpoint.py 2024-09-16 2024-10-15 2024-07-30 2024-08-06 2024-03-20

The registered endpoint rule (docs/slick-leads.md, docs/slick-stratify.md). A vessel hits
an end of a slick's centre line if, at the image time, it is within 1 km of that end,
moves at 3 knots or more, and its course is within 25 degrees of the outward tangent
(the direction a ship that had just laid the slick would be sailing). The same rule is
applied to the slick's shifted controls.

Needs the survey inputs of each day in data/slicks/ and data/ais/ (scripts/slick_survey.py).
Writes data/slicks/endpoint-<tag>.json. Vessel identities are never written.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from cassini import drift, drift_data, drift_obs

ROOT = Path(__file__).resolve().parent.parent
MAX_FIX_GAP_S = 15 * 60
MAX_DISTANCE_M = 1000.0
MIN_SPEED_KN = 3.0
MAX_ANGLE_DEG = 25.0
MIN_LENGTH_M = 3000.0

_spec = importlib.util.spec_from_file_location("slick_survey", ROOT / "scripts" / "slick_survey.py")
survey = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(survey)


def vessels_at(tracks: dict[str, dict], t_image: float) -> dict:
    """State of every vessel with two fixes spanning `t_image` at most 15 minutes apart.

    Returns arrays: lat, lon (interpolated), speed_kn (interpolated speed over ground),
    course (bearing from the earlier fix to the later one) and the vessel keys.
    """
    lat, lon, speed, course, keys = [], [], [], [], []
    for key, tr in tracks.items():
        t = tr["t"]
        i = int(np.searchsorted(t, t_image, side="left"))
        if i == 0 or i >= t.size:
            continue  # no fix on one side of the image time
        gap = t[i] - t[i - 1]
        if gap <= 0 or gap > MAX_FIX_GAP_S:
            continue
        w = (t_image - t[i - 1]) / gap
        sog = tr["sog"][i - 1] + w * (tr["sog"][i] - tr["sog"][i - 1])
        if not np.isfinite(sog):
            continue
        lat.append(tr["lat"][i - 1] + w * (tr["lat"][i] - tr["lat"][i - 1]))
        lon.append(tr["lon"][i - 1] + w * (tr["lon"][i] - tr["lon"][i - 1]))
        speed.append(sog)
        course.append(
            drift_obs.bearing_deg(tr["lat"][i - 1], tr["lon"][i - 1], tr["lat"][i], tr["lon"][i])
        )
        keys.append(key)
    return {
        "lat": np.array(lat),
        "lon": np.array(lon),
        "speed_kn": np.array(speed),
        "course": np.array(course),
        "keys": keys,
    }


def line_ends(lines: list[list[list[float]]]) -> list[tuple[float, float, float]]:
    """Both ends of every centre line as (lat, lon, outward tangent in degrees). The tangent
    runs from the first distinct inward vertex to the end. Lines with one distinct point
    have no direction and are skipped."""
    ends = []
    for line in lines:
        for seq in (line, line[::-1]):  # seq[-1] is the end
            end = seq[-1]
            inward = next((p for p in reversed(seq[:-1]) if p[0] != end[0] or p[1] != end[1]), None)
            if inward is None:
                continue
            ends.append(
                (end[1], end[0], drift_obs.bearing_deg(inward[1], inward[0], end[1], end[0]))
            )
    return ends


def hits(ends: list[tuple[float, float, float]], state: dict) -> set:
    """Vessel keys that satisfy the endpoint rule at one or more ends."""
    found = set()
    if not state["keys"]:
        return found
    moving = state["speed_kn"] >= MIN_SPEED_KN
    for lat, lon, tangent in ends:
        near = drift.distance_m(state["lat"], state["lon"], lat, lon) <= MAX_DISTANCE_M
        for k in np.flatnonzero(near & moving):
            if drift_obs.angle_between(float(state["course"][k]), tangent) <= MAX_ANGLE_DEG:
                found.add(state["keys"][k])
    return found


def shift_lines(lines, east_km: float, north_km: float):
    out = []
    for line in lines:
        lat = np.array([p[1] for p in line], dtype=float)
        lon = np.array([p[0] for p in line], dtype=float)
        c_lat, c_lon = survey.moved(lat, lon, east_km, north_km)
        out.append([[float(x), float(y)] for x, y in zip(c_lon, c_lat, strict=True)])
    return out


def paired_gap(rows: list[dict]) -> float:
    paired = [r for r in rows if r["controls"]]
    if not paired:
        return float("nan")
    return float(np.mean([r["real"] - np.mean(r["controls"]) for r in paired]))


def permutation_p(rows: list[dict], draws: int = 10000, seed: int = 0) -> float:
    """One-sided: how often a random relabelling within each slick gives a paired gap at
    least as large as observed."""
    paired = [r for r in rows if r["controls"]]
    if not paired:
        return float("nan")
    observed = paired_gap(paired)
    rng = np.random.default_rng(seed)
    pools = [np.array([r["real"], *r["controls"]], dtype=float) for r in paired]
    count = 0
    for _ in range(draws):
        total = 0.0
        for pool in pools:
            k = rng.integers(pool.size)
            total += pool[k] - (pool.sum() - pool[k]) / (pool.size - 1)
        count += total / len(pools) >= observed - 1e-12
    return (count + 1) / (draws + 1)


def summarise(rows: list[dict]) -> dict:
    paired = [r for r in rows if r["controls"]]
    controls = [c for r in paired for c in r["controls"]]
    real_hits = int(sum(r["real"] for r in paired))
    real_rate = real_hits / len(paired) if paired else float("nan")
    control_rate = float(np.mean(controls)) if controls else float("nan")
    p = permutation_p(rows)
    enough = len(paired) >= 10
    passed = bool(enough and real_hits >= 5 and real_rate >= 5 * control_rate and p < 0.05)
    return {
        "eligible_slicks": len(rows),
        "paired_slicks": len(paired),
        "real_hits_all_eligible": int(sum(r["real"] for r in rows)),
        "real_hits_paired": real_hits,
        "controls": len(controls),
        "control_hits": int(sum(controls)),
        "real_rate": real_rate,
        "control_rate": control_rate,
        "paired_gap": paired_gap(rows),
        "permutation_p": p,
        "image_times": len({r["time"][:16] for r in rows}),
        "verdict": "pass" if passed else "fail" if enough else "no verdict (fewer than 10 paired)",
    }


def run_day(date: str) -> tuple[list[dict], set]:
    out = ROOT / "data" / "slicks"
    items = json.loads((out / f"cerulean-{date}.json").read_text(encoding="utf-8"))
    items = [i for i in items if (i["length"] or 0) >= MIN_LENGTH_M]
    tracks, _ = survey.load_tracks(date, out)
    is_land = drift_data.land_mask(survey.AREA, ROOT / "data" / "ne_10m_land.geojson")
    rows, vessels, states = [], set(), {}
    for item in sorted(items, key=lambda i: i["slick_timestamp"]):
        stamp = item["slick_timestamp"]
        t_image = datetime.fromisoformat(stamp).replace(tzinfo=UTC).timestamp()
        if stamp not in states:
            states[stamp] = vessels_at(tracks, t_image)
        state = states[stamp]
        lines = [f["geometry"]["coordinates"] for f in item["centerlines"]["features"]]
        s_lat, s_lon, _ = survey.slick.line_points(lines)
        found = hits(line_ends(lines), state)
        vessels |= set(found)  # the vessel key alone, so a ship on two days counts once
        controls = []
        for km in survey.SHIFTS_KM:
            for east, north in ((km, 0), (-km, 0), (0, km), (0, -km)):
                c_lat, c_lon = survey.moved(s_lat, s_lon, east, north)
                if survey.usable_control(c_lat, c_lon, s_lat, s_lon, is_land):
                    moved_lines = shift_lines(lines, east, north)
                    controls.append(int(bool(hits(line_ends(moved_lines), state))))
        rows.append(
            {
                "id": item["id"],
                "time": stamp,
                "length_km": round(item["length"] / 1000, 1),
                "vessels_with_spanning_fixes": len(state["keys"]),
                "real": int(bool(found)),
                "vessels_hitting": len(found),
                "controls": controls,
            }
        )
    return rows, vessels


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dates", nargs="+")
    ap.add_argument("--tag", default=None)
    args = ap.parse_args()
    all_rows, all_vessels, per_day = [], set(), []
    for date in args.dates:
        rows, vessels = run_day(date)
        all_rows += rows
        all_vessels |= vessels
        per_day.append({"date": date, **summarise(rows)})
        print(f"{date}: {len(rows)} slicks, {sum(r['real'] for r in rows)} real hits")
    result = {
        "days": args.dates,
        "rule": {
            "max_distance_m": MAX_DISTANCE_M,
            "min_speed_kn": MIN_SPEED_KN,
            "max_angle_deg": MAX_ANGLE_DEG,
            "max_fix_gap_s": MAX_FIX_GAP_S,
        },
        **summarise(all_rows),
        "distinct_vessels_among_real_hits": len(all_vessels),
        "per_day": per_day,
        "rows": all_rows,
    }
    tag = args.tag or f"{len(args.dates)}days"
    path = ROOT / "data" / "slicks" / f"endpoint-{tag}.json"
    path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1))
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
