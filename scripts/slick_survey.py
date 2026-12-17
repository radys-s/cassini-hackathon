"""Survey every slick detection of one day: how many can be tied to a ship track at all?

    uv run scripts/slick_survey.py --date 2024-05-19

For each SkyTruth Cerulean detection in Danish waters on that day it ranks the ships as
`slick_leads.py` does, once with the drift model and once with the raw tracks. It adds
controls: the same slick shifted by 12 and 20 km, where no ship is known to have laid it.
Controls are not known negatives (a shifted line can land on another real track), but if
shifted slicks are "explained" as often as real ones, a match means little.

Needs the Danish AIS files of that day and the day before in data/ais/ (see
scripts/slick_leads.py). Writes data/slicks/survey-<date>-<hours>h.json.
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import requests

from cassini import drift, drift_data, slick
from cassini.secure_cache import load_tracks as read_tracks
from cassini.secure_cache import save_tracks

ROOT = Path(__file__).resolve().parent.parent
AREA = (9.5, 54.3, 13.5, 58.1)  # Kattegat, the Belts, western Baltic (inside AIS coverage)
# Shifts must exceed the largest match tolerance (0.5 km + 0.18 m/s x 12 h = 8.3 km),
# otherwise a shifted slick is still "on" the same old track.
SHIFTS_KM = (12.0, 20.0)
STRONG = 0.8


def moved(lat: np.ndarray, lon: np.ndarray, east_km: float, north_km: float) -> tuple:
    dlat, dlon = drift.metres_to_degrees(
        np.full(lat.size, east_km * 1000.0), np.full(lat.size, north_km * 1000.0), lat
    )
    return lat + dlat, lon + dlon


def usable_control(c_lat, c_lon, s_lat, s_lon, is_land) -> bool:
    """A shifted slick is kept only if it is inside the survey area, fully at sea, and
    not lying along the original (a shift along the slick's own direction)."""
    inside = (
        (c_lon >= AREA[0]) & (c_lon <= AREA[2]) & (c_lat >= AREA[1]) & (c_lat <= AREA[3])
    ).all()
    if not inside or is_land(c_lat, c_lon).any():
        return False
    gap = drift.distance_m(c_lat[:, None], c_lon[:, None], s_lat[None, :], s_lon[None, :])
    return float((gap.min(axis=1) < 1000.0).mean()) <= 0.2


def best(prepared, s_lat, s_lon, s_axis, t_image) -> dict:
    """Best ship with drift and, independently, best ship without drift."""
    leads = slick.rank_prepared(prepared, s_lat, s_lon, t_image, s_axis)
    if not leads:
        return {"drift": 0.0, "raw": 0.0, "same_ship": None, "strong": 0}
    by_raw = max(leads, key=lambda v: v["coverage_without_drift"])
    return {
        "drift": leads[0]["coverage"],
        "raw": by_raw["coverage_without_drift"],
        "same_ship": leads[0]["mmsi"] == by_raw["mmsi"],
        "strong": sum(1 for v in leads if v["coverage"] >= STRONG),
    }


def load_tracks(date: str, out: Path) -> tuple[dict, float]:
    """Tracks of the day and the day before (when that file exists), merged per vessel.
    Returns (tracks, time from which AIS is available)."""
    day = datetime.fromisoformat(date).replace(tzinfo=UTC)
    tracks: dict[str, dict] = {}
    available_from = None
    for d in (day - timedelta(days=1), day):
        name = d.date().isoformat()
        cache = out / f"ais-{name}.npz"
        source = ROOT / "data" / "ais" / f"aisdk-{name}.zip"
        if cache.exists():
            part = read_tracks(cache)
        elif source.exists():
            part = slick.read_ais(source, AREA, d.timestamp(), d.timestamp() + 86400)
            save_tracks(cache, part)
        else:
            continue
        if available_from is None:
            available_from = d.timestamp()
        for mmsi, track in part.items():
            if mmsi in tracks:
                for key in ("t", "lat", "lon", "sog"):
                    tracks[mmsi][key] = np.concatenate([tracks[mmsi][key], track[key]])
                tracks[mmsi]["ship_type"] = tracks[mmsi]["ship_type"] or track["ship_type"]
                tracks[mmsi]["length_m"] = tracks[mmsi]["length_m"] or track["length_m"]
            else:
                tracks[mmsi] = track
    if available_from is None:
        raise SystemExit(f"no AIS file for {date} in data/ais")
    return tracks, available_from


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--date", default="2024-05-19")
    ap.add_argument("--lookback-hours", type=float, default=12.0)
    ap.add_argument("--min-length-km", type=float, default=3.0)
    args = ap.parse_args()

    out = ROOT / "data" / "slicks"
    out.mkdir(parents=True, exist_ok=True)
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

    tracks, ais_from = load_tracks(args.date, out)
    before = (datetime.fromisoformat(args.date) - timedelta(days=1)).date().isoformat()
    forcing = drift_data.fetch_forcing(
        AREA, before, args.date, step_deg=0.2, cache=out / f"forcing-{args.date}.json"
    )
    is_land = drift_data.land_mask(AREA, ROOT / "data" / "ne_10m_land.geojson")
    print(f"{len(items)} slicks of at least {args.min_length_km:g} km, {len(tracks)} vessels")

    rows = []
    for item in sorted(items, key=lambda i: i["slick_timestamp"]):
        t_image = datetime.fromisoformat(item["slick_timestamp"]).replace(tzinfo=UTC).timestamp()
        lines = [f["geometry"]["coordinates"] for f in item["centerlines"]["features"]]
        s_lat, s_lon, s_axis = slick.line_points(lines)
        t_from = max(ais_from, t_image - args.lookback_hours * 3600)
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
        prepared = slick.drift_tracks(near, forcing, t_image)
        real = best(prepared, s_lat, s_lon, s_axis, t_image)
        controls = []
        for km in SHIFTS_KM:
            for east, north in ((km, 0), (-km, 0), (0, km), (0, -km)):
                c_lat, c_lon = moved(s_lat, s_lon, east, north)
                if usable_control(c_lat, c_lon, s_lat, s_lon, is_land):
                    controls.append(best(prepared, c_lat, c_lon, s_axis, t_image))
        row = {
            "id": item["id"],
            "time": item["slick_timestamp"],
            "length_km": round(item["length"] / 1000, 1),
            "machine_confidence": round(item["machine_confidence"], 2),
            "cerulean_class": item["cls"],
            "hours_of_ais": round((t_image - t_from) / 3600, 1),
            "vessels_nearby": len(near),
            "best_with_drift": round(real["drift"], 2),
            "best_without_drift": round(real["raw"], 2),
            "same_ship_wins_both": real["same_ship"],
            "vessels_over_80": real["strong"],
            "controls_with_drift": [round(c["drift"], 2) for c in controls],
            "controls_without_drift": [round(c["raw"], 2) for c in controls],
        }
        rows.append(row)
        ctrl = row["controls_with_drift"]
        print(
            f"{row['time'][11:16]} {row['id']} {row['length_km']:5.1f} km  ships {len(near):3d}  "
            f"drift {real['drift']:4.0%}  no drift {real['raw']:4.0%}  >=80%: {real['strong']}  "
            f"controls ({len(ctrl)}): max {max(ctrl, default=0):4.0%}"
        )

    def share(values, level) -> float:
        return round(float(np.mean(np.array(values) >= level)), 3) if len(values) else 0.0

    real_d = [r["best_with_drift"] for r in rows]
    real_r = [r["best_without_drift"] for r in rows]
    ctrl_d = [c for r in rows for c in r["controls_with_drift"]]
    ctrl_r = [c for r in rows for c in r["controls_without_drift"]]
    summary = {
        "date": args.date,
        "area": list(AREA),
        "slicks": len(rows),
        "lookback_hours": args.lookback_hours,
        "strong_match_level": STRONG,
        "real_strong_with_drift": int(sum(v >= STRONG for v in real_d)),
        "real_strong_without_drift": int(sum(v >= STRONG for v in real_r)),
        "real_half_with_drift": int(sum(v >= 0.5 for v in real_d)),
        "controls": len(ctrl_d),
        "controls_strong_share_with_drift": share(ctrl_d, STRONG),
        "controls_strong_share_without_drift": share(ctrl_r, STRONG),
        "controls_half_share_with_drift": share(ctrl_d, 0.5),
        "note": "Controls are shifted copies of the slicks (12 and 20 km, four directions), "
        "dropped when outside the area, on land or along the original line. They are not "
        "known negatives. Slicks are machine detections without human review, not confirmed "
        "oil. No vessel is named.",
        "sources": {
            "slicks": "SkyTruth Cerulean API, public.slick_plus",
            "ais": "Danish Maritime Authority historical AIS (aisdata.ais.dk)",
            "forcing": forcing.source,
        },
        "rows": rows,
    }
    print(
        f"\nreal slicks with a ship explaining >= 80 %: {summary['real_strong_with_drift']} of "
        f"{len(rows)} with drift, {summary['real_strong_without_drift']} without"
    )
    print(
        f"shifted controls reaching >= 80 %: {summary['controls_strong_share_with_drift']:.0%} "
        f"of {len(ctrl_d)} with drift, {summary['controls_strong_share_without_drift']:.0%} without"
    )
    (out / f"survey-{args.date}-{args.lookback_hours:g}h.json").write_text(
        json.dumps(summary, indent=1), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
