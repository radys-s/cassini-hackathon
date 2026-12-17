"""Hold the drift model against something a satellite saw, not against news reports.

    uv run scripts/drift_observed.py --case kerch2024

1. Downloads the Sentinel-1 radar scene of the case (public, no account).
2. Traces the dark streak inside the hand-picked window: a candidate slick trailing from
   the wreck. This is an interpretation of an image, labelled as such.
3. Runs the drift model for a steady leak from the upstream end of the streak over the
   hours before the overpass, with no knowledge of the image.
4. Compares the direction of the modelled plume with the direction of the streak.

Outputs in data/drift/<case>/: s1_vv_db.npy, s1_meta.json, s1_overlay.png, observed.json.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import numpy as np
from drift_replay import CASES, iso

from cassini import drift, drift_data, drift_obs

ROOT = Path(__file__).resolve().parent.parent
WINDAGE_CASES = {
    "current only": (0.0, 0.0),
    "oil default 1-3.5 % of wind": (drift.OIL.windage_min, drift.OIL.windage_max),
    "3 % of wind": (0.03, 0.03),
}


def plume(forcing, source, t_scene: float, leak_hours: float, windage: tuple) -> dict:
    """Steady leak at `source` for `leak_hours` before `t_scene`; where is the head?"""
    params = drift.DriftParams("oil", windage[0], windage[1], diffusion_m2s=2.0)
    res = drift.simulate(
        forcing,
        source[0],
        source[1],
        t_scene - leak_hours * 3600,
        hours=leak_hours,
        params=params,
        n=3000,
        dt_s=300,
        release_radius_m=50,
        release_hours=leak_hours,
        output_every_s=leak_hours * 3600,
        seed=1,
    )
    lat, lon = res.lat[-1], res.lon[-1]
    dist = drift.distance_m(source[0], source[1], lat, lon)
    head = dist >= np.quantile(dist, 0.9)
    head_lat, head_lon = float(lat[head].mean()), float(lon[head].mean())
    return {
        "bearing_deg": round(drift_obs.bearing_deg(source[0], source[1], head_lat, head_lon), 1),
        "head_km": round(float(dist[head].mean()) / 1000, 1),
        "head": [head_lat, head_lon],
        "lat": [round(float(v), 5) for v in lat[::10]],
        "lon": [round(float(v), 5) for v in lon[::10]],
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--case", default="kerch2024", choices=sorted(CASES))
    ap.add_argument("--leak-hours", type=float, default=6.0)
    args = ap.parse_args()
    case = CASES[args.case]
    cfg = case["s1"]
    out = ROOT / "data" / "drift" / args.case

    if (out / "s1_vv_db.npy").exists():
        db = np.load(out / "s1_vv_db.npy", allow_pickle=False)
        meta = json.loads((out / "s1_meta.json").read_text())
    else:
        db, meta = drift_obs.fetch_s1_vv_db(cfg["item"], cfg["bbox"])
        out.mkdir(parents=True, exist_ok=True)
        np.save(out / "s1_vv_db.npy", db)
        (out / "s1_meta.json").write_text(json.dumps(meta, indent=1))
    t_scene = datetime.fromisoformat(meta["datetime"]).timestamp()

    points = drift_obs.drop_outliers(
        drift_obs.trace_dark_streak(db, cfg["bbox"], cfg["streak_window"])
    )
    if len(points) < 5:
        raise SystemExit("no streak found in the window")
    west, east = points[0], points[-1]
    observed_bearing = drift_obs.bearing_deg(west["lat"], west["lon"], east["lat"], east["lon"])
    length_km = float(drift.distance_m(west["lat"], west["lon"], east["lat"], east["lon"])) / 1000
    print(f"scene {meta['item']}  {meta['datetime']}")
    print(
        f"streak: {len(points)} points, {length_km:.1f} km, bearing west->east "
        f"{observed_bearing:.0f} deg, mean contrast "
        f"{np.mean([p['contrast_db'] for p in points]):.1f} dB"
    )

    forcing = drift_data.fetch_forcing(
        case["bbox"], case["start"], case["end"], cache=out / "forcing.json"
    )
    source = (west["lat"], west["lon"])
    uc, vc, uw, vw = forcing.sample(t_scene, np.array([source[0]]), np.array([source[1]]))
    wind_to = float(np.degrees(np.arctan2(uw, vw))[0] % 360)
    current_to = float(np.degrees(np.arctan2(uc, vc))[0] % 360)
    print(
        f"forcing at the scene time: wind {float(np.hypot(uw, vw)[0]):.1f} m/s towards "
        f"{wind_to:.0f}, current {float(np.hypot(uc, vc)[0]):.2f} m/s towards {current_to:.0f}"
    )
    runs = {}
    for label, windage in WINDAGE_CASES.items():
        run = plume(forcing, source, t_scene, args.leak_hours, windage)
        run["difference_deg"] = round(
            drift_obs.angle_between(run["bearing_deg"], observed_bearing), 1
        )
        runs[label] = run
        print(
            f"  model, {label:28} plume towards {run['bearing_deg']:5.1f} deg, "
            f"off by {run['difference_deg']:4.1f} deg, head at {run['head_km']} km"
        )

    result = {
        "scene": meta,
        "streak": {
            "kind": "observed, interpreted",
            "method": "darkest row per column inside a hand-picked window, 5 px smoothing, "
            ">= 1 dB darker than the column median",
            "caveat": "low contrast in a rough sea; a dark radar streak is a candidate "
            "slick, not confirmed oil",
            "window": list(cfg["streak_window"]),
            "points": points,
            "length_km": round(length_km, 1),
            "bearing_deg": round(observed_bearing, 1),
        },
        "model": {
            "kind": "predicted",
            "assumption": "steady leak from the western end of the streak for "
            f"{args.leak_hours:g} h before the overpass",
            "source": list(source),
            "forcing": forcing.source,
            "wind_towards_deg": round(wind_to),
            "current_towards_deg": round(current_to),
            "runs": runs,
        },
        "scene_time": iso(t_scene),
    }
    (out / "observed.json").write_text(json.dumps(result, indent=1), encoding="utf-8")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    # Half resolution keeps the map file small; the analysis above used the full grid.
    half = np.nan_to_num(db, nan=-30.0)[: db.shape[0] // 2 * 2, : db.shape[1] // 2 * 2]
    half = half.reshape(half.shape[0] // 2, 2, half.shape[1] // 2, 2).mean(axis=(1, 3))
    plt.imsave(out / "s1_overlay.png", half, cmap="gray", vmin=-22, vmax=-5)
    print(f"wrote {out / 'observed.json'}")


if __name__ == "__main__":
    main()
