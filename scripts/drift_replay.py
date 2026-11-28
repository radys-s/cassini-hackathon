"""Replay a historical spill (or a person overboard) and report where and when it lands.

Example, the Kerch Strait tanker spill of 15 December 2024:

    uv run scripts/drift_replay.py --case kerch2024 --hours 120

Outputs go to data/drift/<case>/: result.json (summary with provenance), particles.geojson
(final positions), map.png. Nothing here is an observation: it is a model prediction
driven by reanalysis currents and wind, to be compared with what was reported.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from cassini import drift, drift_data

ROOT = Path(__file__).resolve().parent.parent

# Release points and reported landfalls are filled from cited sources in docs/oil-drift.md.
CASES = {
    "kerch2024": {
        "title": "Kerch Strait tanker spill, 15 Dec 2024",
        "bbox": (35.2, 43.9, 38.6, 46.0),
        "start": "2024-12-14",
        "end": "2024-12-25",
        "releases": [
            # Position: NOAA IncidentNews 10889 ("approximate"). Time: 06:00 GMT as used by
            # the published MEDSLIK runs (EGU25-6129); no official time was found.
            {"name": "Volgoneft-212", "lat": 45.0842, "lon": 36.5713, "t0": "2024-12-15T06:00"},
        ],
        # Volgoneft-239 grounded 18-80 m from the shore near Cape Panagiya; at ~8 km grid
        # resolution a release there beaches at once, so it is left out of the replay.
        "release_hours": 24.0,  # assumption: the wreck leaked for a day
        "places": {
            "Volna": (45.12, 36.70),
            "Veselovka": (45.13, 36.90),
            "Blagoveshchenskaya": (45.05, 37.12),
            "Vityazevo": (44.99, 37.26),
            "Anapa": (44.89, 37.32),
            "Cape Takil (Crimea)": (45.10, 36.45),
            "Tuzla Island": (45.27, 36.55),
        },
        # First reports of oil ashore (Krasnodar governor via Meduza 17 Dec 2024; CEOBS).
        "reported": {
            "Veselovka": "2024-12-17 morning",
            "Blagoveshchenskaya": "2024-12-17 morning",
            "Volna": "2024-12-17",
            "Vityazevo": "2024-12-17",
            "Anapa": "2024-12-17 to 18",
            "Cape Takil (Crimea)": "after 2024-12-20",
            "Tuzla Island": "2025-01-10",
        },
        # Radar scene used for the independent check in scripts/drift_observed.py. It is
        # the acquisition behind the International Charter activation 937 slick map.
        "s1": {
            "item": "S1A_IW_GRDH_1SDV_20241218T034044_20241218T034109_057041_070294_rtc",
            "bbox": (36.2, 44.7, 37.6, 45.35),
            # Window around the streak, picked by eye on the full scene.
            "streak_window": (36.535, 45.05, 36.66, 45.08),
        },
    },
    # Second case, run blind: added after the model was frozen on the Kerch case and before
    # this case was ever run. Protocol and outcome in docs/oil-drift.md.
    "tobago2024": {
        "title": "Gulfstream barge spill, Tobago, 7 Feb 2024",
        "bbox": (-69.6, 10.4, -60.0, 13.6),
        "start": "2024-02-06",
        "end": "2024-03-01",
        "step_deg": 0.25,
        "coast_res_deg": 0.002,
        "map_hours": 528.0,
        "wide_view": True,
        "releases": [
            # The barge lodged on a reef 150-200 m south of Cove, south-west Tobago (TEMA via
            # Noonsite; CEDRE). The release point is put 1 km off that shore so that the
            # 500 m release disc is at sea. Day of the first report: 7 Feb 2024; the hour is
            # not known, noon UTC is used.
            {"name": "Gulfstream", "lat": 11.123, "lon": -60.790, "t0": "2024-02-07T12:00"},
        ],
        # The wreck leaked for weeks (Maritime Executive: stopped by 7 March).
        "release_hours": 480.0,
        "places": {
            "Sorobon (Bonaire)": (12.092, -68.236),
            "Lagun (Bonaire)": (12.181, -68.220),
        },
        # Bonaire government statement of Monday 26 Feb 2024 (AP): oil on the east coast.
        "reported": {
            "Sorobon (Bonaire)": "2024-02-26",
            "Lagun (Bonaire)": "2024-02-26",
        },
    },
}


def land_test(case: dict, out: Path, coast: str = "worldcover"):
    """Land mask for a case and a line saying where it comes from."""
    if coast == "worldcover":
        res = case.get("coast_res_deg", 0.0005)
        water = drift_data.fetch_worldcover_water(
            case["bbox"], out / "worldcover_water.npy", res_deg=res
        )
        return (
            drift_data.raster_land_test(water, case["bbox"]),
            drift_data.WORLDCOVER_SOURCE + f", resampled to about {res * 111_000:.0f} m",
        )
    return (
        drift_data.land_mask(case["bbox"], ROOT / "data" / "ne_10m_land.geojson"),
        "Natural Earth 1:10m land polygons (coast off by up to several km)",
    )


# Model variants for the ensemble: (wind drag range, refloat half-life in hours).
# Wind drag: the oil-model convention of 1-3.5 % and a low 0-1 % (the SMOC current already
# contains wave drift, and both independent checks favour little extra drag).
VARIANTS = [
    (windage, refloat)
    for windage in ((0.0, 0.01), (0.01, 0.035))
    for refloat in (None, 1.0, 6.0, 24.0)
]


def ensemble(case: dict, forcing, is_land, hours: float, n: int, radius_m: float) -> dict:
    """Run every variant and say, per coastal place, how many reach it and when.

    The share of variants is not a probability: the variants are not equally likely
    and nothing here is calibrated. It shows which conclusions survive the assumptions.
    """
    rel = case["releases"][0]
    firsts: dict[str, list] = {name: [] for name in case["places"]}
    shares: dict[str, list] = {name: [] for name in case["places"]}
    for k, (windage, refloat) in enumerate(VARIANTS):
        params = replace(
            drift.OIL, windage_min=windage[0], windage_max=windage[1], refloat_half_life_h=refloat
        )
        res = drift.simulate(
            forcing,
            rel["lat"],
            rel["lon"],
            epoch(rel["t0"]),
            hours=hours,
            params=params,
            n=n,
            release_hours=case["release_hours"],
            is_land=is_land,
            seed=100 + k,
        )
        for name, a in drift.arrivals(res, case["places"], radius_m).items():
            # Arrival = 0.5 % of the particles ashore there; fewer are stray particles.
            firsts[name].append(a["onset"])
            shares[name].append(a["share"])
    places = {}
    for name in case["places"]:
        hits = [t for t in firsts[name] if t is not None]
        places[name] = {
            "variants_reaching": len(hits),
            "variants": len(VARIANTS),
            "earliest_onset": min(hits) if hits else None,
            "latest_onset": max(hits) if hits else None,
            "median_share": float(np.median(shares[name])),
        }
    return {
        "kind": "predicted",
        "variants": [{"windage": list(w), "refloat_half_life_h": r} for w, r in VARIANTS],
        "hours": hours,
        "particles": n,
        "onset_share": 0.005,
        "places": places,
    }


def epoch(iso: str) -> float:
    return datetime.fromisoformat(iso).replace(tzinfo=UTC).timestamp()


def iso(t: float | None) -> str | None:
    return None if t is None else datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%d %H:%M UTC")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--case", default="kerch2024", choices=sorted(CASES))
    ap.add_argument("--hours", type=float, default=120.0)
    ap.add_argument("--particles", type=int, default=2000)
    ap.add_argument("--radius-km", type=float, default=6.0, help="match radius around a place")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--windage-min", type=float, default=drift.OIL.windage_min)
    ap.add_argument("--windage-max", type=float, default=drift.OIL.windage_max)
    ap.add_argument(
        "--refloat-hours",
        type=float,
        default=None,
        help="half-life for stranded oil to wash off again (default: it stays ashore)",
    )
    ap.add_argument(
        "--coast",
        default="worldcover",
        choices=["worldcover", "naturalearth"],
        help="land mask: ESA WorldCover at ~50 m (default) or coarse Natural Earth",
    )
    ap.add_argument(
        "--ensemble", action="store_true", help="run all model variants and write ensemble.json"
    )
    ap.add_argument("--tag", default="", help="suffix for the output files of a scenario")
    args = ap.parse_args()

    case = CASES[args.case]
    out = ROOT / "data" / "drift" / args.case
    out.mkdir(parents=True, exist_ok=True)
    forcing = drift_data.fetch_forcing(
        case["bbox"],
        case["start"],
        case["end"],
        step_deg=case.get("step_deg", 0.1),
        cache=out / "forcing.json",
    )
    is_land, land_source = land_test(case, out, args.coast)

    if args.ensemble:
        ens = ensemble(case, forcing, is_land, args.hours, args.particles, args.radius_km * 1000)
        ens.update({"case": case["title"], "forcing": forcing.source, "land": land_source})
        (out / "ensemble.json").write_text(json.dumps(ens, indent=1), encoding="utf-8")
        print(f"{len(VARIANTS)} model variants, {args.hours:.0f} h")
        ranked = sorted(ens["places"].items(), key=lambda kv: kv[1]["earliest_onset"] or 9e18)
        for name, p in ranked:
            rep = case.get("reported", {}).get(name, "-")
            when = (
                f"{iso(p['earliest_onset'])} .. {iso(p['latest_onset'])}"
                if p["variants_reaching"]
                else "not reached"
            )
            print(f"  {name:22} {p['variants_reaching']}/{p['variants']}  {when}  | reported {rep}")
        print(f"wrote {out / 'ensemble.json'}")
        return

    params = replace(
        drift.OIL,
        windage_min=args.windage_min,
        windage_max=args.windage_max,
        refloat_half_life_h=args.refloat_hours,
    )
    summary = {
        "case": case["title"],
        "kind": "predicted",
        "forcing": forcing.source,
        "land": land_source,
        "params": params.__dict__,
        "particles_per_release": args.particles,
        "windage": [args.windage_min, args.windage_max],
        "reported_first_oil_ashore": case.get("reported", {}),
        "releases": [],
    }
    features = []
    for k, rel in enumerate(case["releases"]):
        res = drift.simulate(
            forcing,
            rel["lat"],
            rel["lon"],
            epoch(rel["t0"]),
            hours=args.hours,
            params=params,
            n=args.particles,
            release_hours=case["release_hours"],
            is_land=is_land,
            seed=args.seed + k,
        )
        arr = drift.arrivals(res, case["places"], radius_m=args.radius_km * 1000)
        print(f"\n{rel['name']} released {rel['t0']} UTC, {args.hours:.0f} h")
        print(
            f"  beached {res.fraction(drift.BEACHED):.0%}, still at sea "
            f"{res.fraction(drift.AFLOAT):.0%}, left the grid {res.fraction(drift.OUT_OF_DOMAIN):.0%}"
        )
        for name, a in sorted(arr.items(), key=lambda kv: kv[1]["onset"] or 9e18):
            rep = case.get("reported", {}).get(name, "-")
            print(f"  {name:22} share {a['share']:5.1%}  from {iso(a['onset'])}  | reported {rep}")
        summary["releases"].append(
            {
                **rel,
                "beached": res.fraction(drift.BEACHED),
                "afloat": res.fraction(drift.AFLOAT),
                "left_grid": res.fraction(drift.OUT_OF_DOMAIN),
                "arrivals": {
                    n: {
                        "share": a["share"],
                        "onset": iso(a["onset"]),
                        "first_particle": iso(a["first"]),
                        "median": iso(a["median"]),
                    }
                    for n, a in arr.items()
                },
            }
        )
        for la, lo, st, bt in zip(
            res.lat[-1], res.lon[-1], res.status, res.beached_at, strict=True
        ):
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [round(lo, 5), round(la, 5)]},
                    "properties": {
                        "release": rel["name"],
                        "status": ["afloat", "beached", "left_grid"][int(st)],
                        "beached_at": iso(None if np.isnan(bt) else float(bt)),
                        "kind": "predicted",
                    },
                }
            )
    suffix = f"_{args.tag}" if args.tag else ""
    (out / f"result{suffix}.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    (out / f"particles{suffix}.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8"
    )
    print(f"\nwrote {out / f'result{suffix}.json'}")


if __name__ == "__main__":
    main()
