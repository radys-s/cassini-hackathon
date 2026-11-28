"""Likelihood ranking of ships for a slick, on planted slicks (known answer) and real ones.

    uv run scripts/slick_likelihood.py planted 2024-09-16      # SIMULATION, same slicks as slick_planted.py
    uv run scripts/slick_likelihood.py real 2024-09-16         # the day's Cerulean detections

The coverage score counts a slick point as explained when a drifted track is within a
tolerance that grows with the age of the pass, so in busy water many ships tie at 100 %.
`cassini.slick.likelihood` weighs each pass by how tightly it predicts the slick, so a
recent close pass beats an old one that is merely within tolerance.

For every slick (and every shifted control) this writes the top ship's score, the margin
over the second ship and, for planted slicks, where the true ship stands. Outputs:
data/slicks/lik-planted-<day>.json and lik-real-<day>.json. No vessel identity is written.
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


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pl = _load("slick_planted")
survey = pl.survey
BOX_DEG = (0.5, 0.4)  # the survey's box around a slick, in lon and lat


def background(s_lat: np.ndarray, s_lon: np.ndarray) -> float:
    """Uniform density over the survey's box around the slick, per square metre."""
    width = (
        (s_lon.max() - s_lon.min() + 2 * BOX_DEG[0])
        * 111_320.0
        * np.cos(np.radians(float(s_lat.mean())))
    )
    height = (s_lat.max() - s_lat.min() + 2 * BOX_DEG[1]) * 111_320.0
    return 1.0 / float(width * height)


def rank(near: list[dict], s_lat, s_lon, s_axis) -> list[tuple[str, float]]:
    """Ships sorted by likelihood score, best first."""
    b = background(s_lat, s_lon)
    lo_lat, hi_lat = s_lat.min() - 0.15, s_lat.max() + 0.15
    lo_lon, hi_lon = s_lon.min() - 0.25, s_lon.max() + 0.25
    out = []
    for v in near:
        close = (
            (v["drifted_lat"] >= lo_lat)
            & (v["drifted_lat"] <= hi_lat)
            & (v["drifted_lon"] >= lo_lon)
            & (v["drifted_lon"] <= hi_lon)
        )
        if int(close.sum()) < 2:
            out.append((v["mmsi"], 0.0))
            continue
        value = slick.likelihood(
            s_lat, s_lon, v["drifted_lat"], v["drifted_lon"], v["age_s"], b, slick_axis=s_axis
        )
        out.append((v["mmsi"], value))
    return sorted(out, key=lambda x: -x[1])


def top(ranked: list[tuple[str, float]]) -> dict:
    first = ranked[0][1] if ranked else 0.0
    second = ranked[1][1] if len(ranked) > 1 else 0.0
    return {"top": round(first, 3), "margin": round(first - second, 3)}


def evaluate(prepared, s_lat, s_lon, s_axis, is_land, source: str | None = None) -> dict:
    """Score one slick and its shifted controls."""
    ranked = rank(pl.near_box(prepared, s_lat, s_lon), s_lat, s_lon, s_axis)
    row = {"vessels_nearby": len(ranked), **top(ranked)}
    if source is not None:
        place = next((i for i, (m, _) in enumerate(ranked) if m == source), None)
        row["true_rank"] = None if place is None else place + 1
    controls = []
    for km in survey.SHIFTS_KM:
        for east, north in ((km, 0), (-km, 0), (0, km), (0, -km)):
            c_lat, c_lon = survey.moved(s_lat, s_lon, east, north)
            if survey.usable_control(c_lat, c_lon, s_lat, s_lon, is_land):
                controls.append(
                    top(rank(pl.near_box(prepared, c_lat, c_lon), c_lat, c_lon, s_axis))
                )
    row["controls"] = controls
    return row


def scene(prepared, s_lat, s_lon, s_axis, line, source: str, keep: int = 10) -> dict:
    """What an exercise screen needs for one planted slick: the line and, for the best
    `keep` ships, the part of the drifted track near the slick. Ships are labelled A, B, ...
    in ranked order; no identity is written."""
    near = {v["mmsi"]: v for v in pl.near_box(prepared, s_lat, s_lon)}
    ranked = rank(list(near.values()), s_lat, s_lon, s_axis)
    lo_lat, hi_lat = s_lat.min() - 0.12, s_lat.max() + 0.12
    lo_lon, hi_lon = s_lon.min() - 0.2, s_lon.max() + 0.2
    ships = []
    for place, (mmsi, value) in enumerate(ranked[:keep]):
        v = near[mmsi]
        inside = (
            (v["drifted_lat"] >= lo_lat)
            & (v["drifted_lat"] <= hi_lat)
            & (v["drifted_lon"] >= lo_lon)
            & (v["drifted_lon"] <= hi_lon)
            & (v["age_s"] >= 0)
        )
        idx = np.flatnonzero(inside)
        idx = idx[:: max(1, idx.size // 60)]
        ages = v["age_s"][inside] / 3600 if inside.any() else np.array([0.0])
        ships.append(
            {
                "label": chr(ord("A") + place),
                "score": round(value, 2),
                "is_source": mmsi == source,
                "type": v["ship_type"],
                "passed_h_before": [round(float(ages.min()), 1), round(float(ages.max()), 1)],
                "track": [
                    [round(float(v["drifted_lon"][i]), 4), round(float(v["drifted_lat"][i]), 4)]
                    for i in idx
                ],
            }
        )
    return {
        "line": [[round(x, 4), round(y, 4)] for x, y in line],
        "box": [round(float(b), 3) for b in (lo_lon, lo_lat, hi_lon, hi_lat)],
        "ships": ships,
    }


def setup(date: str, t_image: float):
    out = ROOT / "data" / "slicks"
    tracks, _ = survey.load_tracks(date, out)
    before = (datetime.fromisoformat(date) - timedelta(days=1)).date().isoformat()
    forcing = drift_data.fetch_forcing(
        survey.AREA, before, date, step_deg=0.2, cache=out / f"forcing-{date}.json"
    )
    is_land = drift_data.land_mask(survey.AREA, ROOT / "data" / "ne_10m_land.geojson")
    t_from = t_image - pl.LOOKBACK_H * 3600
    window = {}
    for mmsi, tr in tracks.items():
        keep = (tr["t"] >= t_from) & (tr["t"] <= t_image)
        if keep.sum() >= 5:
            window[mmsi] = {**tr, **{k: tr[k][keep] for k in ("t", "lat", "lon", "sog")}}
    return window, slick.drift_tracks(window, forcing, t_image), forcing, is_land, t_from


def image_times(date: str) -> list[str]:
    items = json.loads((ROOT / "data" / "slicks" / f"cerulean-{date}.json").read_text("utf-8"))
    return sorted({i["slick_timestamp"] for i in items if (i["length"] or 0) >= pl.MIN_LENGTH_M})


def planted_day(date: str, seed: int = pl.SEED, scenes: int = 0) -> list[dict]:
    """Planted slicks drawn as in scripts/slick_planted.py (same draw order; with the
    default seed, the same slicks). The first `scenes` slicks also carry what an exercise
    screen needs to draw them."""
    t_image = datetime.fromisoformat(image_times(date)[-1]).replace(tzinfo=UTC).timestamp()
    window, prepared, forcing, is_land, t_from = setup(date, t_image)
    rng = np.random.default_rng([seed, int(date.replace("-", ""))])
    keys = sorted(window)
    rows, tries = [], 0
    while len(rows) < pl.PER_DAY and tries < pl.PER_DAY * 400:
        tries += 1
        source = keys[int(rng.integers(len(keys)))]
        age_h = float(rng.uniform(*pl.AGE_H))
        length_m = float(rng.uniform(*pl.LENGTH_KM)) * 1000
        error = (
            float(rng.normal(0, drift.MEASURED_CURRENT_ERROR_MS)),
            float(rng.normal(0, drift.MEASURED_CURRENT_ERROR_MS)),
        )
        part = pl.stretch(window[source], t_image - age_h * 3600, length_m, t_from)
        if part is None:
            continue
        line = pl.plant(part, forcing, t_image, error)
        s_lat, s_lon, s_axis = slick.line_points([line])
        inside = (
            (s_lon >= survey.AREA[0])
            & (s_lon <= survey.AREA[2])
            & (s_lat >= survey.AREA[1])
            & (s_lat <= survey.AREA[3])
        ).all()
        if not inside or is_land(s_lat, s_lon).any():
            continue
        row = {
            "day": date,
            "age_h": round(age_h, 2),
            "length_km": round(length_m / 1000, 1),
            **evaluate(prepared, s_lat, s_lon, s_axis, is_land, source),
        }
        if len(rows) < scenes:
            row["scene"] = scene(prepared, s_lat, s_lon, s_axis, line, source)
        rows.append(row)
    return rows


def real_day(date: str) -> list[dict]:
    items = json.loads((ROOT / "data" / "slicks" / f"cerulean-{date}.json").read_text("utf-8"))
    items = [i for i in items if (i["length"] or 0) >= pl.MIN_LENGTH_M]
    rows = []
    for stamp in sorted({i["slick_timestamp"] for i in items}):
        t_image = datetime.fromisoformat(stamp).replace(tzinfo=UTC).timestamp()
        _, prepared, _, is_land, _ = setup(date, t_image)
        for item in (i for i in items if i["slick_timestamp"] == stamp):
            lines = [f["geometry"]["coordinates"] for f in item["centerlines"]["features"]]
            s_lat, s_lon, s_axis = slick.line_points(lines)
            rows.append(
                {
                    "day": date,
                    "id": item["id"],
                    "time": stamp,
                    "length_km": round(item["length"] / 1000, 1),
                    **evaluate(prepared, s_lat, s_lon, s_axis, is_land),
                }
            )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=("planted", "real"))
    ap.add_argument("dates", nargs="+")
    ap.add_argument("--seed", type=int, default=pl.SEED, help="planted mode: random seed")
    ap.add_argument("--scenes", type=int, default=0, help="planted mode: slicks to export")
    args = ap.parse_args()
    tag = args.mode if args.seed == pl.SEED else f"{args.mode}-seed{args.seed}"
    for date in args.dates:
        path = ROOT / "data" / "slicks" / f"lik-{tag}-{date}.json"
        if path.exists():
            print(f"{path.name} exists, skipped")
            continue
        if args.mode == "planted":
            rows = planted_day(date, args.seed, args.scenes)
        else:
            rows = real_day(date)
        path.write_text(json.dumps(rows, indent=1), encoding="utf-8")
        print(f"wrote {path.name}: {len(rows)} slicks")


if __name__ == "__main__":
    main()
