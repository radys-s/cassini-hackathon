"""Survey every slick detection of one day: how many can be tied to a ship track at all?

    uv run scripts/slick_survey.py --date 2024-05-19

For each SkyTruth Cerulean detection in Danish waters on that day it ranks the ships as
`slick_leads.py` does, and adds a control: the same slick moved sideways by a few
kilometres, where no ship laid it. If moved slicks are "explained" as often as real ones,
a match means little. Writes data/slicks/survey-<date>.json.

Needs the Danish AIS file of that day in data/ais/ (see scripts/slick_leads.py).
"""

from __future__ import annotations

import argparse
import json
import pickle
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import requests

from cassini import drift, drift_data, slick

ROOT = Path(__file__).resolve().parent.parent
AREA = (9.5, 54.3, 13.5, 58.0)  # Kattegat, the Belts, western Baltic (inside AIS coverage)
SHIFTS_KM = (4.0, 8.0)


def moved(lat: np.ndarray, lon: np.ndarray, east_km: float, north_km: float) -> tuple:
    dlat, dlon = drift.metres_to_degrees(
        np.full(lat.size, east_km * 1000.0), np.full(lat.size, north_km * 1000.0), lat
    )
    return lat + dlat, lon + dlon


def best_coverage(tracks, s_lat, s_lon, forcing, t_image) -> tuple[float, float, int]:
    leads = slick.rank_vessels(tracks, s_lat, s_lon, forcing, t_image)
    if not leads:
        return 0.0, 0.0, 0
    strong = sum(1 for v in leads if v["coverage"] >= 0.8)
    return leads[0]["coverage"], leads[0]["coverage_without_drift"], strong


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--date", default="2024-05-19")
    ap.add_argument("--lookback-hours", type=float, default=12.0)
    ap.add_argument("--min-length-km", type=float, default=3.0)
    args = ap.parse_args()

    out = ROOT / "data" / "slicks"
    out.mkdir(parents=True, exist_ok=True)
    day0 = datetime.fromisoformat(args.date).replace(tzinfo=UTC).timestamp()

    listing = out / f"cerulean-{args.date}.json"
    if not listing.exists():
        resp = requests.get(
            slick.CERULEAN,
            params={
                "bbox": ",".join(str(v) for v in AREA),
                "datetime": f"{args.date}T00:00:00Z/{args.date}T23:59:59Z",
                "limit": 500,
                "f": "json",
            },
            timeout=180,
        )
        resp.raise_for_status()
        listing.write_text(json.dumps(resp.json()), encoding="utf-8")
    items = json.loads(listing.read_text(encoding="utf-8"))
    items = [i for i in items if (i["length"] or 0) >= args.min_length_km * 1000]

    ais_cache = out / f"ais-{args.date}.pkl"
    if ais_cache.exists():
        tracks = pickle.loads(ais_cache.read_bytes())
    else:
        tracks = slick.read_ais(
            ROOT / "data" / "ais" / f"aisdk-{args.date}.zip", AREA, day0, day0 + 86400
        )
        ais_cache.write_bytes(pickle.dumps(tracks))
    forcing = drift_data.fetch_forcing(
        AREA, args.date, args.date, step_deg=0.2, cache=out / f"forcing-{args.date}.json"
    )
    print(f"{len(items)} slicks of at least {args.min_length_km:g} km, {len(tracks)} vessels")

    rows = []
    for item in sorted(items, key=lambda i: i["slick_timestamp"]):
        t_image = datetime.fromisoformat(item["slick_timestamp"]).replace(tzinfo=UTC).timestamp()
        lines = [f["geometry"]["coordinates"] for f in item["centerlines"]["features"]]
        s_lat, s_lon = slick.line_points(lines)
        t_from = max(day0, t_image - args.lookback_hours * 3600)
        box = (s_lon.min() - 0.5, s_lat.min() - 0.4, s_lon.max() + 0.5, s_lat.max() + 0.4)
        near = {}
        for mmsi, tr in tracks.items():
            keep = (
                (tr["t"] >= t_from)
                & (tr["t"] <= t_image)
                & (tr["lon"] >= box[0])
                & (tr["lon"] <= box[2])
                & (tr["lat"] >= box[1])
                & (tr["lat"] <= box[3])
            )
            if keep.sum() >= 5:
                near[mmsi] = {**tr, **{k: tr[k][keep] for k in ("t", "lat", "lon", "sog")}}
        real, real_raw, strong = best_coverage(near, s_lat, s_lon, forcing, t_image)
        controls = []
        for km in SHIFTS_KM:
            for east, north in ((km, 0), (-km, 0), (0, km), (0, -km)):
                c_lat, c_lon = moved(s_lat, s_lon, east, north)
                controls.append(best_coverage(near, c_lat, c_lon, forcing, t_image)[0])
        row = {
            "id": item["id"],
            "time": item["slick_timestamp"],
            "length_km": round(item["length"] / 1000, 1),
            "machine_confidence": round(item["machine_confidence"], 2),
            "cerulean_class": item["cls"],
            "hours_of_ais": round((t_image - t_from) / 3600, 1),
            "vessels_nearby": len(near),
            "best_coverage": round(real, 2),
            "best_coverage_without_drift": round(real_raw, 2),
            "vessels_over_80": strong,
            "control_best_coverages": [round(c, 2) for c in controls],
        }
        rows.append(row)
        print(
            f"{row['time'][11:16]} {row['id']} {row['length_km']:5.1f} km  ships {len(near):3d}  "
            f"best {real:4.0%} (no drift {real_raw:4.0%})  >=80%: {strong}  "
            f"moved slick: median {np.median(controls):4.0%} max {max(controls):4.0%}"
        )

    real = np.array([r["best_coverage"] for r in rows])
    ctrl = np.array([c for r in rows for c in r["control_best_coverages"]])
    summary = {
        "date": args.date,
        "slicks": len(rows),
        "real_over_80": int((real >= 0.8).sum()),
        "real_over_50": int((real >= 0.5).sum()),
        "control_trials": int(ctrl.size),
        "control_over_80_share": round(float((ctrl >= 0.8).mean()), 3),
        "control_over_50_share": round(float((ctrl >= 0.5).mean()), 3),
        "note": "Controls are the same slicks moved 4 and 8 km in four directions. Slicks "
        "are machine detections, not confirmed oil. No vessel is named.",
        "rows": rows,
    }
    print(
        f"\nreal slicks with a ship explaining >=80 %: {summary['real_over_80']} of {len(rows)}; "
        f">=50 %: {summary['real_over_50']}"
    )
    print(
        f"moved slicks reaching >=80 %: {summary['control_over_80_share']:.0%} of "
        f"{ctrl.size} trials; >=50 %: {summary['control_over_50_share']:.0%}"
    )
    (out / f"survey-{args.date}.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
