"""Build the interactive replay map for a drift case: one self-contained HTML file.

    uv run scripts/drift_replay.py --case kerch2024 --ensemble --hours 192
    uv run scripts/drift_observed.py --case kerch2024    # radar scene and streak
    uv run scripts/drift_map.py --case kerch2024

Writes data/drift/<case>/demo.html. Open it in a browser (needs internet for the base
map tiles). Three kinds of information are kept visibly apart: predicted (the model),
observed (Sentinel-1 radar) and reported (first sightings in the news).
"""

from __future__ import annotations

import argparse
import base64
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import requests
from drift_replay import CASES, epoch, iso, land_test

from cassini import drift, drift_data

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "drift_map_template.html"

SCENARIOS = {
    "sticky": {
        "label": "Oil stays where it lands",
        "note": "A stranded particle never leaves the shore (OpenDrift default).",
        "refloat_h": None,
    },
    "refloat": {
        "label": "Oil can wash off again",
        "note": "Stranded particles wash off with a 1 h half-life (as in NOAA GNOME) and "
        "move on when wind and current carry them seaward.",
        "refloat_h": 1.0,
    },
}


LEAFLET = "https://unpkg.com/leaflet@1.9.4/dist/leaflet"


def inline_leaflet(html: str) -> str:
    """Put the map library inside the file, so the demo opens without a CDN. Falls back to
    the CDN tags when the library cannot be fetched. Leaflet is BSD-2-Clause."""
    vendor = ROOT / "data" / "vendor"
    parts = {}
    for ext in ("css", "js"):
        path = vendor / f"leaflet-1.9.4.{ext}"
        if not path.exists():
            try:
                resp = requests.get(f"{LEAFLET}.{ext}", timeout=60)
                resp.raise_for_status()
            except requests.RequestException:
                return html
            vendor.mkdir(parents=True, exist_ok=True)
            path.write_text(resp.text, encoding="utf-8")
        parts[ext] = path.read_text(encoding="utf-8")
    html = html.replace(
        f'<link rel="stylesheet" href="{LEAFLET}.css">', f"<style>{parts['css']}</style>"
    )
    return html.replace(f'<script src="{LEAFLET}.js"></script>', f"<script>{parts['js']}</script>")


def land_overlay(out: Path) -> str | None:
    """Grey land / dark sea picture from the WorldCover mask, shown under the base map so
    the coast is still there when map tiles cannot be loaded."""
    path = out / "worldcover_water.npy"
    if not path.exists():
        return None
    import io

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    water = np.load(path, allow_pickle=False)[::4, ::4]
    rgba = np.zeros((*water.shape, 4), dtype=np.uint8)
    rgba[water] = (14, 26, 38, 255)
    rgba[~water] = (58, 66, 74, 255)
    buffer = io.BytesIO()
    plt.imsave(buffer, rgba, format="png")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def run_scenario(
    case: dict, forcing, is_land, refloat_h, hours: float, n: int, shown: int, seed: int
) -> dict:
    """Run with `n` particles (arrival statistics) and keep every k-th one for drawing."""
    params = replace(drift.OIL, refloat_half_life_h=refloat_h)
    rel = case["releases"][0]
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
        seed=seed,
    )
    arr = drift.arrivals(res, case["places"], radius_m=6000)
    k = max(1, n // shown)
    return {
        "lat": np.round(res.lat[:, ::k], 4).tolist(),
        "lon": np.round(res.lon[:, ::k], 4).tolist(),
        "state": res.state[:, ::k].tolist(),
        "particles": n,
        "arrivals": {k: {"share": v["share"], "first": v["onset"]} for k, v in arr.items()},
        "ashore_final": res.fraction(drift.BEACHED),
        "params": {
            "windage": [params.windage_min, params.windage_max],
            "diffusion_m2s": params.diffusion_m2s,
            "current_error_ms": params.current_error_ms,
            "refloat_half_life_h": refloat_h,
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--case", default="kerch2024", choices=sorted(CASES))
    ap.add_argument("--hours", type=float, default=None, help="default: 144, or the case's")
    ap.add_argument("--particles", type=int, default=2000)
    ap.add_argument("--shown", type=int, default=500, help="particles drawn on the map")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    case = CASES[args.case]
    args.hours = args.hours or case.get("map_hours", 144.0)
    out = ROOT / "data" / "drift" / args.case
    forcing = drift_data.fetch_forcing(
        case["bbox"],
        case["start"],
        case["end"],
        step_deg=case.get("step_deg", 0.1),
        cache=out / "forcing.json",
    )
    is_land, land_source = land_test(case, out)
    rel = case["releases"][0]
    t0 = epoch(rel["t0"])
    steps = round(args.hours)

    data = {
        "title": case["title"],
        "t0": t0,
        "step_s": 3600,
        "steps": steps,
        "release": {**rel, "release_hours": case["release_hours"]},
        "places": {k: list(v) for k, v in case["places"].items()},
        "reported": case.get("reported", {}),
        "forcing": forcing.source,
        "land": land_source,
        "bbox": list(case["bbox"]),
        "wide": bool(case.get("wide_view")),
        "land_overlay": land_overlay(out),
        "scenarios": {},
        "observed": None,
    }
    for key, sc in SCENARIOS.items():
        run = run_scenario(
            case,
            forcing,
            is_land,
            sc["refloat_h"],
            args.hours,
            args.particles,
            args.shown,
            args.seed,
        )
        data["scenarios"][key] = {**sc, **run}
        print(f"{key}: ashore at the end {run['ashore_final']:.0%}")
        for name, a in run["arrivals"].items():
            print(f"   {name:22} first {iso(a['first'])}  share {a['share']:.1%}")

    ensemble_path = out / "ensemble.json"
    data["ensemble"] = (
        json.loads(ensemble_path.read_text(encoding="utf-8")) if ensemble_path.exists() else None
    )
    if data["ensemble"] is None:
        print("no ensemble.json: run scripts/drift_replay.py --ensemble to add the variant range")

    observed_path = out / "observed.json"
    if observed_path.exists():
        obs = json.loads(observed_path.read_text(encoding="utf-8"))
        png = (out / "s1_overlay.png").read_bytes()
        data["observed"] = {
            "scene": obs["scene"],
            "scene_epoch": epoch(obs["scene_time"].replace(" UTC", "").replace(" ", "T")),
            "streak": obs["streak"],
            "model": obs["model"],
            "overlay": "data:image/png;base64," + base64.b64encode(png).decode(),
        }
    else:
        print("no observed.json: run scripts/drift_observed.py to add the radar layer")

    html = inline_leaflet(TEMPLATE.read_text(encoding="utf-8")).replace(
        "/*DATA*/null", json.dumps(data, separators=(",", ":"))
    )
    (out / "demo.html").write_text(html, encoding="utf-8")
    print(f"wrote {out / 'demo.html'} ({len(html) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
