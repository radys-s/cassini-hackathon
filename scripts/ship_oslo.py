"""Held-out check of the frozen ship detector on the inner Oslofjord.

    uv run scripts/ship_oslo.py

The detector and both thresholds come from data/ml/ship-model.pkl (trained on Danish May
2024 chips, `scripts/ship_model.py`); nothing is refitted here. Chips are cut with the
same rules (`scripts/ship_chips.py`) from the four Sentinel-2 scenes the port sweep fixed
before reading any image (Honza's held-out Oslo protocol, scene ids below), with ship
labels from the Norwegian Coastal Administration's open AIS (Kystdatahuset). AIS is
fetched for a box well beyond the sweep box, so "no AIS" chips are kept 1 km from
vessels outside it too.

Writes data/ml/ship-oslo.json: ships found and false alarms on no-AIS water for the
learned detector and the brightness rule, per pass and in total.
"""

from __future__ import annotations

import json
import sys
import zlib
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import rasterio
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ship_chips as sc

from cassini import chips as ch
from cassini.secure_cache import load_pickle, load_tracks, save_tracks

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "data" / "ml" / "ship-model.pkl"  # written by scripts/ship_model.py
SWEEP_BOX = (10.55, 59.80, 10.80, 59.92)
AIS_BOX = (10.15, 59.60, 11.20, 60.12)  # ~20 km beyond the sweep box on every side
SCENES = (
    "S2B_32VNM_20240521_0_L2A",
    "S2B_32VNM_20240812_0_L2A",
    "S2A_32VNM_20240913_0_L2A",
    "S2B_32VNM_20241028_0_L2A",
)
KYST = "https://kystdatahuset.kystverket.no/ws/api/ais/"
ITEM = "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/"


def norwegian_tracks(t_pass: float, cache: Path) -> dict:
    """Fixes within 10 minutes of the pass, in the shape `cassini.chips` expects."""
    if cache.exists():
        return load_tracks(cache)
    when = datetime.fromtimestamp(t_pass, UTC)
    stamp = "%Y%m%d%H%M"
    r = requests.post(
        KYST + "positions/within-bbox-time",
        json={
            "bbox": ",".join(str(v) for v in AIS_BOX),
            "start": (when - timedelta(seconds=ch.NEAR_GAP_S)).strftime(stamp),
            "end": (when + timedelta(seconds=ch.NEAR_GAP_S + 60)).strftime(stamp),
            "minSpeed": 0,
        },
        timeout=300,
    )
    r.raise_for_status()
    fixes: dict[str, list] = {}
    for row in r.json()["data"]:  # mmsi, time, lon, lat, cog, sog, ...
        t = datetime.fromisoformat(row[1]).replace(tzinfo=UTC).timestamp()
        cog = np.nan if row[4] is None else float(row[4])
        sog = np.nan if row[5] is None else float(row[5])
        fixes.setdefault(str(row[0]), []).append((t, row[3], row[2], sog, cog))
    tracks = {}
    for mmsi, rows in fixes.items():
        t, lat, lon, sog, cog = (
            np.array(c, dtype=float) for c in zip(*sorted(set(rows)), strict=True)
        )
        tracks[mmsi] = {
            "t": t,
            "lat": lat,
            "lon": lon,
            "sog": sog,
            "cog": cog,
            "class": "?",
            "length_m": np.nan,
            "type": "",
        }
    cache.parent.mkdir(parents=True, exist_ok=True)
    save_tracks(cache, tracks)
    return tracks


def score(frozen: dict, x: np.ndarray, y: np.ndarray) -> dict:
    base = np.array([ch.peak_contrast(c) for c in x])
    learned = frozen["model"].predict_proba(ch.features(x))[:, 1]
    out = {}
    for name, s, thr in (
        ("learned_trees", learned, frozen["threshold_learned"]),
        ("baseline_peak_contrast", base, frozen["threshold_baseline"]),
    ):
        hit = s > thr
        out[name] = {
            "ships_found": int(hit[y == 1].sum()),
            "false_alarms": int(hit[y == 0].sum()),
        }
    return out


def main() -> None:
    frozen = load_pickle(MODEL)
    xs, ys, passes = [], [], []
    with rasterio.Env(**sc.GDAL_ENV):
        for scene_id in SCENES:
            item = requests.get(ITEM + scene_id, timeout=60).json()
            t = sc.when(item)
            tracks = norwegian_tracks(t, ROOT / "data" / "ml" / "oslo" / f"ais-{scene_id}.npz")
            rng = np.random.default_rng([1, zlib.crc32(scene_id.encode())])
            got = sc.tile_chips(item, tracks, rng)
            x = np.asarray(got["x"], dtype=np.uint16).reshape(-1, 4, ch.CHIP, ch.CHIP)
            y = np.asarray(got["y"], dtype=int)
            row = {
                "scene": scene_id,
                "ship_chips": int(y.sum()),
                "no_ais_chips": int((y == 0).sum()),
                "vessels_reported": got["vessels_reported"],
                **(score(frozen, x, y) if len(y) else {}),
            }
            passes.append(row)
            print(json.dumps(row), flush=True)
            xs.append(x)
            ys.append(y)
    x, y = np.concatenate(xs), np.concatenate(ys)
    out = {
        "frozen_model_trained_on": frozen["trained_on"],
        "ship_chips": int(y.sum()),
        "no_ais_chips": int((y == 0).sum()),
        "total": score(frozen, x, y),
        "passes": passes,
        "note": "Chips come from whole 1024-px blocks that contain a reported ship, so some lie "
        "outside the sweep box but inside the AIS box.",
    }
    (ROOT / "data" / "ml" / "ship-oslo.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "passes"}, indent=1))


if __name__ == "__main__":
    main()
