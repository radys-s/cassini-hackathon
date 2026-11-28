"""Does the drift model beat "it stays where it is"? A held-out test on real drifters.

    uv run scripts/drift_benchmark.py

Data: NOAA Global Drifter Program hourly positions (public domain), Atlantic west of
Iberia, 1-7 September 2022, 13 buoys. From each daily 06:00 UTC position the model
forecasts ahead without seeing the rest of the track. The error is the distance between
the centre of the particle cloud and where the buoy really was.

Baselines: "persistence" (the buoy does not move) and "linear" (it keeps the velocity of
the previous six hours). The model is run with no wind drag and with 1 % wind drag, for
all buoys; nothing is fitted to the tracks. Buoys that lost their drogue (sea anchor)
float at the surface like debris; buoys with a drogue follow the water at 15 m depth.

Second question: is the stated uncertainty honest? The width of the particle cloud is
set from the first two start days only (one number: the error of the current field) and
then checked on the other three: how often is the real buoy inside the circle that holds
95 % of the particles?

Writes data/drift/drifters/benchmark.json and prints the tables.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import requests

from cassini import drift, drift_data

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "drift" / "drifters"
ERDDAP = (
    "https://erddap.aoml.noaa.gov/gdp/erddap/tabledap/drifter_hourly_qc.csvp"
    "?ID,time,latitude,longitude,drogue_lost_date"
    "&time%3E=2022-08-31T18%3A00%3A00Z&time%3C=2022-09-07T00%3A00%3A00Z"
    "&latitude%3E=35&latitude%3C=48&longitude%3E=-15&longitude%3C=-7"
)
SOURCE = "NOAA Global Drifter Program, hourly quality-controlled positions (AOML ERDDAP)"
STARTS = [f"2022-09-0{d}T06:00:00Z" for d in range(1, 6)]
HORIZONS_H = (6, 12, 24, 48)
MODELS = {"model, current only": 0.0, "model, current + 1 % wind": 0.01}
TRAIN_STARTS = STARTS[:2]
SURFACE = "no drogue (surface)"
RAYLEIGH_MEDIAN = 1.1774  # median distance of a 2-D normal cloud = 1.1774 sigma


def ts(text: str) -> float:
    return datetime.fromisoformat(text).astimezone(UTC).timestamp()


def load_tracks() -> dict[str, dict]:
    path = OUT / "drifters.csv"
    if not path.exists():
        OUT.mkdir(parents=True, exist_ok=True)
        path.write_bytes(requests.get(ERDDAP, timeout=180).content)
    tracks: dict[str, dict] = defaultdict(lambda: {"pos": {}, "drogue_lost": None})
    with path.open(encoding="utf-8") as fh:
        for row in csv.reader(list(fh)[1:]):
            track = tracks[row[0]]
            track["pos"][ts(row[1])] = (float(row[2]), float(row[3]))
            track["drogue_lost"] = ts(row[4]) if row[4] else None
    return tracks


def forecast(forcing, lat0, lon0, t0, windage: float, current_error: float) -> drift.DriftResult:
    params = drift.DriftParams(
        "buoy", windage, windage, diffusion_m2s=10.0, current_error_ms=current_error
    )
    return drift.simulate(
        forcing,
        lat0,
        lon0,
        t0,
        hours=max(HORIZONS_H),
        params=params,
        n=400,
        release_radius_m=100.0,
        seed=1,
    )


def main() -> None:
    tracks = load_tracks()
    starts = []  # (forcing, group, start text, t0, positions)
    for buoy, track in sorted(tracks.items()):
        pos = track["pos"]
        lats = [p[0] for p in pos.values()]
        lons = [p[1] for p in pos.values()]
        bbox = (
            round(min(lons) - 0.6, 1),
            round(min(lats) - 0.6, 1),
            round(max(lons) + 0.6, 1),
            round(max(lats) + 0.6, 1),
        )
        forcing = drift_data.fetch_forcing(
            bbox, "2022-08-31", "2022-09-07", cache=OUT / f"forcing_{buoy}.json"
        )
        for start in STARTS:
            t0 = ts(start)
            if t0 not in pos or (t0 - 6 * 3600) not in pos:
                continue
            drogued = track["drogue_lost"] is None or track["drogue_lost"] > t0 + 48 * 3600
            starts.append((forcing, "with drogue" if drogued else SURFACE, start, t0, pos))

    # 1. Point error against the baselines, all start days, nothing fitted.
    errors: dict[tuple, list[float]] = defaultdict(list)
    train_24h = []
    for forcing, group, start, t0, pos in starts:
        lat0, lon0 = pos[t0]
        lat_b, lon_b = pos[t0 - 6 * 3600]
        runs = {m: forecast(forcing, lat0, lon0, t0, w, 0.0) for m, w in MODELS.items()}
        for h in HORIZONS_H:
            if t0 + h * 3600 not in pos:
                continue
            lat_t, lon_t = pos[t0 + h * 3600]
            found = {
                "persistence": float(drift.distance_m(lat0, lon0, lat_t, lon_t)),
                "linear": float(
                    drift.distance_m(
                        lat0 + (lat0 - lat_b) * h / 6, lon0 + (lon0 - lon_b) * h / 6, lat_t, lon_t
                    )
                ),
            }
            for name, res in runs.items():
                area = drift.search_area(res, h)
                found[name] = float(drift.distance_m(area["lat"], area["lon"], lat_t, lon_t))
            for g in (group, "all buoys"):
                for name, value in found.items():
                    errors[(g, h, name)].append(value)
            if h == 24 and group == SURFACE and start in TRAIN_STARTS:
                train_24h.append(found["model, current only"])

    methods = ["persistence", "linear", *MODELS]
    table = []
    print(f"{len(starts)} forecasts from {len(tracks)} buoys. Median error in km, lower is better.")
    for group in ("all buoys", SURFACE, "with drogue"):
        print(f"\n{group}")
        print(f"  {'after':>6} {'n':>3}  " + "  ".join(f"{m:>26}" for m in methods))
        for h in HORIZONS_H:
            row = {"group": group, "hours": h, "n": len(errors[(group, h, "persistence")])}
            if row["n"] == 0:
                continue
            for m in methods:
                row[m] = round(float(np.median(errors[(group, h, m)])) / 1000, 2)
            table.append(row)
            print(f"  {h:>4} h {row['n']:>3}  " + "  ".join(f"{row[m]:>26.2f}" for m in methods))

    # 2. Uncertainty: one number from the first two days, checked on the other three.
    sigma = float(np.median(train_24h)) / (RAYLEIGH_MEDIAN * 24 * 3600)
    print(
        f"\nCurrent error set from {len(train_24h)} surface-buoy forecasts of "
        f"{', '.join(s[:10] for s in TRAIN_STARTS)}: {sigma:.3f} m/s per component"
    )
    coverage = []
    print("Held-out days: share of real buoy positions inside the 95 % circle")
    print(
        f"  {'after':>6} {'n':>3}  {'random walk only':>18}  {'with current error':>20}  radius km"
    )
    for h in HORIZONS_H:
        hits = {"narrow": [], "calibrated": []}
        radii = []
        for forcing, group, start, t0, pos in starts:
            if group != SURFACE or start in TRAIN_STARTS or t0 + h * 3600 not in pos:
                continue
            lat_t, lon_t = pos[t0 + h * 3600]
            for key, err in (("narrow", 0.0), ("calibrated", sigma)):
                area = drift.search_area(forecast(forcing, *pos[t0], t0, 0.0, err), h)
                miss = float(drift.distance_m(area["lat"], area["lon"], lat_t, lon_t))
                hits[key].append(miss <= area["radius_m"])
                if key == "calibrated":
                    radii.append(area["radius_m"] / 1000)
        if not hits["narrow"]:
            continue
        row = {
            "hours": h,
            "n": len(hits["narrow"]),
            "inside_95_random_walk_only": round(float(np.mean(hits["narrow"])), 2),
            "inside_95_with_current_error": round(float(np.mean(hits["calibrated"])), 2),
            "median_radius_km": round(float(np.median(radii)), 1),
        }
        coverage.append(row)
        print(
            f"  {h:>4} h {row['n']:>3}  {row['inside_95_random_walk_only']:>18.0%}  "
            f"{row['inside_95_with_current_error']:>20.0%}  {row['median_radius_km']:>8.1f}"
        )

    result = {
        "kind": "benchmark against observed tracks",
        "tracks": SOURCE,
        "tracks_url": ERDDAP,
        "forcing": drift_data.SOURCE,
        "starts": STARTS,
        "note": "Point errors: nothing fitted. Uncertainty: one number fitted on the first "
        "two start days, checked on the other three. Small sample, one week, one region. "
        "Drifters are not people, rafts or oil.",
        "point_error_median_km": table,
        "current_error_ms": round(sigma, 3),
        "current_error_fitted_on": TRAIN_STARTS,
        "held_out_coverage_surface_buoys": coverage,
    }
    (OUT / "benchmark.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(f"\nwrote {OUT / 'benchmark.json'}")


if __name__ == "__main__":
    main()
