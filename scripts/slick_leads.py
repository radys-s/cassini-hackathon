"""Which ships are worth asking about a slick that a radar satellite saw?

    uv run scripts/slick_leads.py --slick 3357603

1. Takes one slick detection from SkyTruth Cerulean (Sentinel-1 based, public API).
2. Reads the public Danish AIS archive for that day (download it first, see below).
3. Carries every ship track to the time of the image with the drift model and ranks the
   ships by how much of the slick their drifted track explains.

Output: data/slicks/<id>/leads.json and map.png. Vessel identities are replaced by
pseudonyms. The list is a set of leads for an inspector, not evidence against anyone.

AIS file (about 0.9 GB per day), e.g. for 19 May 2024:
    curl -o data/ais/aisdk-2024-05-19.zip \
      http://aisdata.ais.dk.s3.eu-central-1.amazonaws.com/2024/aisdk-2024-05-19.zip
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import requests
import shapely
import shapely.geometry

from cassini import drift_data, slick

ROOT = Path(__file__).resolve().parent.parent
AIS_SOURCE = "Danish Maritime Authority, historical AIS data (aisdata.ais.dk)"
SLICK_SOURCE = "SkyTruth Cerulean slick detection on Copernicus Sentinel-1"


def iso(t: float | None) -> str | None:
    return None if t is None else datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H:%M UTC")


def fetch_slick(slick_id: int, cache: Path) -> dict:
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    resp = requests.get(slick.CERULEAN, params={"id": slick_id, "f": "json"}, timeout=120)
    resp.raise_for_status()
    found = [item for item in resp.json() if item["id"] == slick_id]
    if not found:
        raise SystemExit(f"slick {slick_id} not found in Cerulean")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(found[0]), encoding="utf-8")
    return found[0]


def outline(geometry) -> list[np.ndarray]:
    """Outer rings of a (Multi)Polygon as arrays of [lon, lat]. Cerulean returns EWKT text
    in its JSON output and GeoJSON in its GeoJSON output; both are accepted."""
    if isinstance(geometry, str):
        geometry = shapely.geometry.mapping(shapely.from_wkt(geometry.split(";")[-1]))
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    return [np.array(polygon[0]) for polygon in polygons]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--slick", type=int, default=3357603, help="Cerulean slick id")
    ap.add_argument("--lookback-hours", type=float, default=12.0)
    ap.add_argument("--margin-deg", type=float, default=0.35)
    ap.add_argument("--windage", type=float, default=0.0, help="extra wind drag, fraction")
    ap.add_argument("--top", type=int, default=8)
    args = ap.parse_args()

    out = ROOT / "data" / "slicks" / str(args.slick)
    item = fetch_slick(args.slick, out / "slick.json")
    t_image = datetime.fromisoformat(item["slick_timestamp"]).replace(tzinfo=UTC).timestamp()
    lines = [f["geometry"]["coordinates"] for f in item["centerlines"]["features"]]
    s_lat, s_lon, s_axis = slick.line_points(lines)
    bbox = (
        round(float(s_lon.min()) - args.margin_deg, 1),
        round(float(s_lat.min()) - args.margin_deg, 1),
        round(float(s_lon.max()) + args.margin_deg, 1),
        round(float(s_lat.max()) + args.margin_deg, 1),
    )
    day = datetime.fromtimestamp(t_image, UTC).date()
    print(
        f"slick {args.slick}: {item['slick_timestamp']} UTC, {item['length'] / 1000:.1f} km long, "
        f"{item['area'] / 1e6:.2f} km2, machine confidence {item['machine_confidence']:.2f}"
    )
    print(f"scene {item['s1_scene_id']}")

    # AIS: the day of the image, and the day before if that file is there too.
    t_from = t_image - args.lookback_hours * 3600
    tracks: dict[str, dict] = {}
    covered_from = None
    for d in (day - timedelta(days=1), day):
        path = ROOT / "data" / "ais" / f"aisdk-{d.isoformat()}.zip"
        if not path.exists():
            continue
        part = slick.read_ais(path, bbox, t_from, t_image)
        day_start = datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp()
        covered_from = max(t_from, day_start) if covered_from is None else covered_from
        for mmsi, track in part.items():
            if mmsi in tracks:
                for key in ("t", "lat", "lon", "sog"):
                    tracks[mmsi][key] = np.concatenate([tracks[mmsi][key], track[key]])
            else:
                tracks[mmsi] = track
    if covered_from is None:
        raise SystemExit(f"no AIS file for {day} in data/ais (see the docstring)")
    hours = (t_image - covered_from) / 3600
    print(f"AIS: {len(tracks)} vessels in the box during the {hours:.1f} h before the image")

    forcing = drift_data.fetch_forcing(
        bbox, (day - timedelta(days=1)).isoformat(), day.isoformat(), cache=out / "forcing.json"
    )
    uc, vc, uw, vw = forcing.sample(
        t_image, np.array([float(s_lat.mean())]), np.array([float(s_lon.mean())])
    )
    sea = {
        "current_ms": round(float(np.hypot(uc, vc)[0]), 2),
        "current_towards_deg": round(float(np.degrees(np.arctan2(uc, vc))[0] % 360)),
        "wind_ms": round(float(np.hypot(uw, vw)[0]), 1),
        "wind_towards_deg": round(float(np.degrees(np.arctan2(uw, vw))[0] % 360)),
    }
    print(
        f"sea state at the image time: current {sea['current_ms']} m/s towards "
        f"{sea['current_towards_deg']}, wind {sea['wind_ms']} m/s towards {sea['wind_towards_deg']}"
    )

    leads = slick.rank_vessels(
        tracks, s_lat, s_lon, forcing, t_image, windage=args.windage, slick_axis=s_axis
    )
    their = set(item.get("source_type_1_ids") or [])
    matching = [v for v in leads if v["coverage"] >= 0.5]
    print(f"\n{len(matching)} of {len(leads)} vessels explain at least half of the slick")
    print(
        f"  {'vessel':9} {'type':14} {'len m':>5}  {'slick explained':>15}  {'no drift':>8}  "
        f"{'off by':>7}  passed (UTC)        on SkyTruth's list"
    )
    rows = []
    for v in leads[: args.top]:
        on_list = v["mmsi"] in their
        length = f"{v['length_m']:.0f}" if v["length_m"] else "?"
        off = f"{v['mean_distance_m']:.0f} m" if v["mean_distance_m"] is not None else "-"
        passed = (
            f"{iso(v['passed_from'])[11:16]}-{iso(v['passed_to'])[11:16]}"
            if v["passed_from"]
            else "-"
        )
        print(
            f"  {v['vessel']:9} {v['ship_type'][:14]:14} {length:>5}  {v['coverage']:>15.0%}  "
            f"{v['coverage_without_drift']:>8.0%}  {off:>7}  {passed:19} {'yes' if on_list else 'no'}"
        )
        rows.append(
            {
                "vessel": v["vessel"],
                "ship_type": v["ship_type"],
                "length_m": v["length_m"],
                "slick_explained": round(v["coverage"], 3),
                "slick_explained_without_drift": round(v["coverage_without_drift"], 3),
                "mean_distance_m": None
                if v["mean_distance_m"] is None
                else round(v["mean_distance_m"]),
                "passed_from": iso(v["passed_from"]),
                "passed_to": iso(v["passed_to"]),
                "also_a_skytruth_candidate": on_list,
            }
        )

    result = {
        "slick": {
            "kind": "observed (third-party machine detection, not confirmed oil)",
            "source": SLICK_SOURCE,
            "id": item["id"],
            "url": item.get("slick_url"),
            "time": iso(t_image),
            "scene": item["s1_scene_id"],
            "length_km": round(item["length"] / 1000, 1),
            "area_km2": round(item["area"] / 1e6, 2),
            "machine_confidence": round(item["machine_confidence"], 2),
        },
        "ais": {
            "kind": "observed",
            "source": AIS_SOURCE,
            "vessels_in_box": len(tracks),
            "hours_before_image": round(hours, 1),
            "bbox": list(bbox),
        },
        "drift": {"kind": "predicted", "forcing": forcing.source, "windage": args.windage, **sea},
        "leads": rows,
        "vessels_explaining_half_or_more": len(matching),
        "caveat": "Leads for inspection, not evidence. Ships share lanes, AIS can be absent, "
        "and the detection is not confirmed oil. Vessel identities are pseudonymised.",
    }
    (out / "leads.json").write_text(json.dumps(result, indent=1), encoding="utf-8")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 9))
    for v in leads[3:40]:
        ax.plot(v["track_lon"], v["track_lat"], color="0.8", lw=0.6, zorder=1)
    for ring in outline(item["geometry"]):
        ax.fill(ring[:, 0], ring[:, 1], color="#ff3d9a", alpha=0.55, lw=0, zorder=3)
    ax.plot([], [], color="#ff3d9a", lw=6, alpha=0.55, label="slick on Sentinel-1 (observed)")
    for v, colour in zip(leads[:3], ("#1f6feb", "#f0883e", "#2da44e"), strict=False):
        label = f"{v['vessel']} ({v['ship_type']}): {v['coverage']:.0%} of the slick"
        ax.plot(v["track_lon"], v["track_lat"], color=colour, lw=1.0, ls=":", zorder=4)
        ax.plot(v["drifted_lon"], v["drifted_lat"], color=colour, lw=1.8, zorder=5, label=label)
    ax.plot([], [], color="0.3", lw=1.0, ls=":", label="AIS track as sailed (observed)")
    ax.plot([], [], color="0.3", lw=1.8, label="same track carried to the image time (predicted)")
    pad = 0.06
    ax.set_xlim(s_lon.min() - pad * 1.7, s_lon.max() + pad * 1.7)
    ax.set_ylim(s_lat.min() - pad, s_lat.max() + pad)
    ax.set_aspect(1 / np.cos(np.radians(float(s_lat.mean()))))
    ax.set_title(f"Slick {args.slick}, {iso(t_image)}: ships whose track explains it")
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.legend(loc="best", fontsize=8)
    ax.grid(alpha=0.3)
    fig.savefig(out / "map.png", dpi=130, bbox_inches="tight")
    print(f"\nwrote {out / 'leads.json'} and map.png")


if __name__ == "__main__":
    main()
