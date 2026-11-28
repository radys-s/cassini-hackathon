"""SIMULATION: plant a slick behind a real ship and ask the ranking to find that ship.

    uv run scripts/slick_planted.py 2024-09-16 2024-10-15 2024-07-30 2024-08-06 2024-03-20

Real detections have no known source, so they cannot show whether the ranking works. Here
a vessel from the real AIS of a survey day "lays" a synthetic slick: a stretch of its real
track, 1 to 10 hours old, carried to the image time with the survey's current field plus
an independent velocity error at the model's measured size. The unchanged ranking and the
unchanged shifted controls are then run with every ship of the day.

This is an optimistic test under assumed conditions (AIS on, a fresh line, our drift error
is right). It validates no real detection. Protocol: docs/slick-leads.md.

Needs the survey inputs of each day (data/ais, data/slicks). Writes
data/slicks/planted-<day>.json and planted-summary.json. Vessel identities are not written.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from cassini import drift, drift_data, slick

ROOT = Path(__file__).resolve().parent.parent
PER_DAY = 40
SEED = 0
LOOKBACK_H = 12.0
AGE_H = (1.0, 10.0)
LENGTH_KM = (5.0, 15.0)
MIN_SPEED_KN = 5.0
MAX_GAP_S = 900.0
MIN_LENGTH_M = 3000.0
AGE_BINS = ((1, 4), (4, 7), (7, 10))

_spec = importlib.util.spec_from_file_location("slick_survey", ROOT / "scripts" / "slick_survey.py")
survey = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(survey)


def stretch(track: dict, t_newest: float, length_m: float, t_from: float) -> dict | None:
    """The part of a track that ends at the last fix at or before `t_newest` and reaches
    back `length_m`. None unless the ship is under way throughout, without AIS gaps, and
    the stretch starts after `t_from`."""
    t, lat, lon, sog = track["t"], track["lat"], track["lon"], track["sog"]
    end = int(np.searchsorted(t, t_newest, side="right")) - 1
    if end < 1:
        return None
    total, start = 0.0, end
    while total < length_m:
        if start == 0 or t[start] - t[start - 1] > MAX_GAP_S or t[start - 1] < t_from:
            return None
        total += float(drift.distance_m(lat[start - 1], lon[start - 1], lat[start], lon[start]))
        start -= 1
    part = slice(start, end + 1)
    if not np.all(np.isfinite(sog[part])) or float(sog[part].min()) < MIN_SPEED_KN:
        return None
    return {"t": t[part], "lat": lat[part], "lon": lon[part]}


def plant(part: dict, forcing: drift.Forcing, t_image: float, error_ms: tuple[float, float]):
    """Carry a stretch of track to the image time and add a constant velocity error.
    Returns the planted line as [[lon, lat], ...], newest end last."""
    dense = slick.densify(part)
    lat, lon = drift.advect_points(forcing, dense["lat"], dense["lon"], dense["t"], t_image)
    age = t_image - dense["t"]
    dlat, dlon = drift.metres_to_degrees(error_ms[0] * age, error_ms[1] * age, lat)
    return [[float(x), float(y)] for x, y in zip(lon + dlon, lat + dlat, strict=True)]


def near_box(prepared: list[dict], s_lat: np.ndarray, s_lon: np.ndarray) -> list[dict]:
    """Ships with at least five track points in the survey's box around the slick."""
    box = (s_lon.min() - 0.5, s_lat.min() - 0.4, s_lon.max() + 0.5, s_lat.max() + 0.4)
    out = []
    for v in prepared:
        inside = (
            (v["track_lon"] >= box[0])
            & (v["track_lon"] <= box[2])
            & (v["track_lat"] >= box[1])
            & (v["track_lat"] <= box[3])
        )
        if int(inside.sum()) >= 5:
            out.append(v)
    return out


def position(leads: list[dict], source: str) -> dict:
    """Where the true ship stands among the ranked leads."""
    true = next((v for v in leads if v["mmsi"] == source), None)
    if true is None:
        return {"rank": None, "true_coverage": 0.0, "tied_or_better": len(leads)}
    return {
        "rank": 1 + sum(v["coverage"] > true["coverage"] for v in leads),
        "true_coverage": round(float(true["coverage"]), 2),
        "tied_or_better": sum(v["coverage"] >= true["coverage"] for v in leads) - 1,
    }


def summarise(rows: list[dict], level: float = survey.STRONG) -> dict:
    def block(items: list[dict]) -> dict:
        n = len(items)
        if not n:
            return {"planted": 0}
        paired = [r for r in items if r["controls"]]
        controls = [c for r in paired for c in r["controls"]]
        return {
            "planted": n,
            "true_ship_rank_1": sum(r["rank"] == 1 for r in items),
            "true_ship_rank_1_alone": sum(
                r["rank"] == 1 and not r["tied_or_better"] for r in items
            ),
            "true_ship_top_3": sum(r["rank"] is not None and r["rank"] <= 3 for r in items),
            "strong_match_by_any_ship": sum(r["best"] >= level for r in items),
            "true_ship_strong": sum(r["true_coverage"] >= level for r in items),
            "controls": len(controls),
            "controls_strong": sum(c >= level for c in controls),
            "paired_gap": float(
                np.mean(
                    [
                        (r["best"] >= level) - np.mean(np.array(r["controls"]) >= level)
                        for r in paired
                    ]
                )
            )
            if paired
            else None,
            "median_ships_nearby": float(np.median([r["vessels_nearby"] for r in items])),
        }

    out = {"all": block(rows), "by_age_h": {}}
    for lo, hi in AGE_BINS:
        out["by_age_h"][f"{lo}-{hi}"] = block([r for r in rows if lo <= r["age_h"] < hi])
    return out


def run_day(date: str) -> list[dict]:
    out = ROOT / "data" / "slicks"
    items = json.loads((out / f"cerulean-{date}.json").read_text(encoding="utf-8"))
    stamps = [i["slick_timestamp"] for i in items if (i["length"] or 0) >= MIN_LENGTH_M]
    t_image = datetime.fromisoformat(max(stamps)).replace(tzinfo=UTC).timestamp()
    t_from = t_image - LOOKBACK_H * 3600
    tracks, _ = survey.load_tracks(date, out)
    before = (datetime.fromisoformat(date) - timedelta(days=1)).date().isoformat()
    forcing = drift_data.fetch_forcing(
        survey.AREA, before, date, step_deg=0.2, cache=out / f"forcing-{date}.json"
    )
    is_land = drift_data.land_mask(survey.AREA, ROOT / "data" / "ne_10m_land.geojson")

    window = {}
    for mmsi, tr in tracks.items():
        keep = (tr["t"] >= t_from) & (tr["t"] <= t_image)
        if keep.sum() >= 5:
            window[mmsi] = {**tr, **{k: tr[k][keep] for k in ("t", "lat", "lon", "sog")}}
    prepared = slick.drift_tracks(window, forcing, t_image)
    print(f"{date}: image {max(stamps)}, {len(prepared)} ships in the 12 h window")

    rng = np.random.default_rng([SEED, int(date.replace("-", ""))])
    keys = sorted(window)
    rows, tries = [], 0
    while len(rows) < PER_DAY and tries < PER_DAY * 400:
        tries += 1
        source = keys[int(rng.integers(len(keys)))]
        age_h = float(rng.uniform(*AGE_H))
        length_m = float(rng.uniform(*LENGTH_KM)) * 1000
        error = (float(rng.normal(0, drift.MEASURED_CURRENT_ERROR_MS)),) * 1 + (
            float(rng.normal(0, drift.MEASURED_CURRENT_ERROR_MS)),
        )
        part = stretch(window[source], t_image - age_h * 3600, length_m, t_from)
        if part is None:
            continue
        line = plant(part, forcing, t_image, error)
        s_lat, s_lon, s_axis = slick.line_points([line])
        inside = (
            (s_lon >= survey.AREA[0])
            & (s_lon <= survey.AREA[2])
            & (s_lat >= survey.AREA[1])
            & (s_lat <= survey.AREA[3])
        ).all()
        if not inside or is_land(s_lat, s_lon).any():
            continue
        near = near_box(prepared, s_lat, s_lon)
        leads = slick.rank_prepared(near, s_lat, s_lon, t_image, s_axis)
        controls = []
        for km in survey.SHIFTS_KM:
            for east, north in ((km, 0), (-km, 0), (0, km), (0, -km)):
                c_lat, c_lon = survey.moved(s_lat, s_lon, east, north)
                if survey.usable_control(c_lat, c_lon, s_lat, s_lon, is_land):
                    c_near = near_box(prepared, c_lat, c_lon)
                    c_leads = slick.rank_prepared(c_near, c_lat, c_lon, t_image, s_axis)
                    controls.append(round(float(c_leads[0]["coverage"]), 2) if c_leads else 0.0)
        rows.append(
            {
                "day": date,
                "age_h": round(age_h, 2),
                "length_km": round(length_m / 1000, 1),
                "vessels_nearby": len(near),
                "best": round(float(leads[0]["coverage"]), 2) if leads else 0.0,
                **position(leads, source),
                "controls": controls,
            }
        )
    print(f"{date}: {len(rows)} planted after {tries} draws")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dates", nargs="+")
    args = ap.parse_args()
    out = ROOT / "data" / "slicks"
    rows = []
    for date in args.dates:
        path = out / f"planted-{date}.json"
        if not path.exists():
            path.write_text(json.dumps(run_day(date), indent=1), encoding="utf-8")
        rows += json.loads(path.read_text(encoding="utf-8"))
    result = {
        "simulated": True,
        "label": "Planted slicks behind real ships; optimistic test under assumed conditions",
        "days": args.dates,
        "per_day": PER_DAY,
        "seed": SEED,
        "error_ms": drift.MEASURED_CURRENT_ERROR_MS,
        **summarise(rows),
    }
    (out / "planted-summary.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
