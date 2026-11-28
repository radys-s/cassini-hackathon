"""Build the labelled Sentinel-2 ship chip dataset from the Danish AIS days we hold.

    uv run scripts/ship_chips.py --ais-dir data/ais [--max-tiles N]

For every clear (< 30 % cloud) Sentinel-2 L2A tile over Danish waters on an AIS day, cut
"ship" chips around vessels whose AIS fix is within 60 s of the image, and "no AIS" chips
on open water at least 1 km from any reported vessel (`src/cassini/chips.py` has the
rules). Only the 1024 x 1024 image blocks that contain a ship are read.

Writes data/ml/ship-chips.npz (chips as uint16 [N, 4, 16, 16], band order blue, green,
red, nir; labels; metadata without vessel identity) and data/ml/ship-chips.json (tiles,
counts, sources). Imagery: Copernicus Sentinel-2 L2A via the public Earth Search
catalogue. AIS: Danish Maritime Authority archive.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import zlib
from datetime import datetime
from pathlib import Path

import numpy as np
import rasterio
import requests
from rasterio.enums import Resampling
from rasterio.warp import transform
from rasterio.windows import Window

from cassini import chips as ch

ROOT = Path(__file__).resolve().parent.parent
STAC = "https://earth-search.aws.element84.com/v1/search"
BBOX = [8.0, 54.5, 13.0, 57.8]  # Danish waters
DAYS = ("2024-05-18", "2024-05-19", "2024-06-23", "2024-06-24")
BLOCK = 1024
BANDS = ("blue", "green", "red", "nir")
NEG_PER_POS = 2
NEG_MAX_PER_BLOCK = 20
GDAL_ENV = {
    "GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR",
    "GDAL_HTTP_MAX_RETRY": "5",
    "GDAL_HTTP_RETRY_DELAY": "2",
    "GDAL_HTTP_TIMEOUT": "30",  # without it a stalled connection hangs the run forever
}
CACHE = ROOT / "data" / "ml" / "tiles"


def tiles(day: str) -> list[dict]:
    r = requests.post(
        STAC,
        json={
            "collections": ["sentinel-2-l2a"],
            "bbox": BBOX,
            "datetime": f"{day}T00:00:00Z/{day}T23:59:59Z",
            "limit": 100,
            "query": {"eo:cloud_cover": {"lt": 30}},
        },
        timeout=60,
    )
    r.raise_for_status()
    features = r.json()["features"]
    if len(features) >= 100:
        raise RuntimeError(f"{day}: 100+ tiles, the search needs paging")
    return features


def when(item: dict) -> float:
    return datetime.fromisoformat(item["properties"]["datetime"]).timestamp()


def vessel_pixels(tracks: dict, t: float, src) -> list[dict]:
    """Every vessel AIS places within 10 minutes of t, as (row, col) on the tile grid,
    including vessels just off the tile (they still keep "no AIS" chips away)."""
    found = []
    for track in tracks.values():
        at = ch.position_at(track, t)
        if at is not None:
            found.append({"lat": at[0], "lon": at[1], "gap": at[2], "track": track})
    if not found:
        return []
    xs, ys = transform("EPSG:4326", src.crs, [f["lon"] for f in found], [f["lat"] for f in found])
    inv = ~src.transform
    for f, x, y in zip(found, xs, ys, strict=True):
        col, row = inv * (x, y)
        f["row"], f["col"] = int(np.floor(row)), int(np.floor(col))
    margin = ch.CLEAR_M / 10.0
    return [
        f
        for f in found
        if -margin <= f["row"] < src.height + margin and -margin <= f["col"] < src.width + margin
    ]


def tile_chips(item: dict, tracks: dict, rng: np.random.Generator) -> dict:
    t = when(item)
    out = {"x": [], "y": [], "length_m": [], "sog": [], "gap_s": [], "cls": []}
    with rasterio.open(item["assets"]["nir"]["href"]) as nir:
        vessels = vessel_pixels(tracks, t, nir)
        inside = [v for v in vessels if 0 <= v["row"] < nir.height and 0 <= v["col"] < nir.width]
        pos = [v for v in inside if v["gap"] <= ch.POS_GAP_S]
        blocks = sorted({(v["row"] // BLOCK, v["col"] // BLOCK) for v in pos})
        srcs: dict = {}
        scl = None
        try:
            srcs = {b: rasterio.open(item["assets"][b]["href"]) for b in BANDS if b != "nir"}
            srcs["nir"] = nir
            scl = rasterio.open(item["assets"]["scl"]["href"])
            for br, bc in blocks:
                r0, c0 = br * BLOCK, bc * BLOCK
                h, w = min(BLOCK, nir.height - r0), min(BLOCK, nir.width - c0)
                win = Window(c0, r0, w, h)
                cube = np.stack([srcs[b].read(1, window=win) for b in BANDS])
                scl10 = scl.read(
                    1,
                    window=Window(c0 / 2, r0 / 2, w / 2, h / 2),
                    out_shape=(h, w),
                    resampling=Resampling.nearest,
                )
                occupied = np.array([(v["row"] - r0, v["col"] - c0) for v in vessels])
                n_pos = 0
                for v in pos:
                    if (v["row"] // BLOCK, v["col"] // BLOCK) != (br, bc):
                        continue
                    r, c = v["row"] - r0 - ch.CHIP // 2, v["col"] - c0 - ch.CHIP // 2
                    if not ch.ring_ok(scl10, r, c):
                        continue
                    out["x"].append(cube[:, r : r + ch.CHIP, c : c + ch.CHIP])
                    out["y"].append(1)
                    out["length_m"].append(v["track"]["length_m"])
                    out["sog"].append(v["track"]["sog"][np.argmin(np.abs(v["track"]["t"] - t))])
                    out["gap_s"].append(v["gap"])
                    out["cls"].append(v["track"]["class"])
                    n_pos += 1
                n_neg = min(NEG_MAX_PER_BLOCK, NEG_PER_POS * max(n_pos, 1))
                for r, c in ch.negative_spots(scl10, occupied, n_neg, rng):
                    out["x"].append(cube[:, r : r + ch.CHIP, c : c + ch.CHIP])
                    out["y"].append(0)
                    for key, val in (
                        ("length_m", np.nan),
                        ("sog", np.nan),
                        ("gap_s", np.nan),
                        ("cls", ""),
                    ):
                        out[key].append(val)
        finally:
            for s in srcs.values():
                if s is not nir:
                    s.close()
            if scl is not None:
                scl.close()
    out["vessels_reported"] = len(inside)
    out["vessels_positive_candidates"] = len(pos)
    out["blocks_read"] = len(blocks)
    return out


def rules_key(seed: int) -> str:
    """Changes whenever the seed or a labelling rule changes, so the cache never serves
    chips built under other rules."""
    rules = (
        seed,
        ch.CHIP,
        ch.POS_GAP_S,
        ch.NEAR_GAP_S,
        ch.CLEAR_M,
        ch.SCL_BAD,
        BLOCK,
        NEG_PER_POS,
        NEG_MAX_PER_BLOCK,
        "v2",
    )
    return hashlib.sha1(repr(rules).encode()).hexdigest()[:8]


def cached_tile(item: dict, tracks: dict, rng: np.random.Generator, seed: int) -> dict:
    """tile_chips, saved per tile so an interrupted build resumes where it stopped."""
    path = CACHE / f"{item['id']}-{rules_key(seed)}.npz"
    if path.exists():
        z = np.load(path, allow_pickle=False)
        got = {k: list(z[k]) for k in ("x", "y", "length_m", "sog", "gap_s", "cls")}
        got.update(
            {
                k: int(z[k])
                for k in ("vessels_reported", "vessels_positive_candidates", "blocks_read")
            }
        )
        return got
    got = tile_chips(item, tracks, rng)
    CACHE.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.stem + ".tmp.npz")
    np.savez_compressed(
        tmp,
        x=np.asarray(got["x"], dtype=np.uint16).reshape(-1, 4, ch.CHIP, ch.CHIP),
        **{k: np.asarray(got[k], dtype=float) for k in ("y", "length_m", "sog", "gap_s")},
        cls=np.asarray(got["cls"], dtype=str),
        **{k: got[k] for k in ("vessels_reported", "vessels_positive_candidates", "blocks_read")},
    )
    os.replace(tmp, path)  # a killed write never leaves a half file under the real name
    return got


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ais-dir", type=Path, default=ROOT / "data" / "ais")
    ap.add_argument("--max-tiles", type=int, default=None, help="per day, for a quick test")
    ap.add_argument("--seed", type=int, default=1)
    args = ap.parse_args()

    cols: dict[str, list] = {
        k: [] for k in ("x", "y", "length_m", "sog", "gap_s", "cls", "day", "tile")
    }
    manifest = []
    with rasterio.Env(**GDAL_ENV):
        for day in DAYS:
            zip_path = args.ais_dir / f"aisdk-{day}.zip"
            if not zip_path.exists():
                print(f"{day}: no AIS file, skipped")
                continue
            items = tiles(day)[: args.max_tiles]
            if not items:
                continue
            times = [when(i) for i in items]
            tracks = ch.read_ais_window(zip_path, min(times) - 900, max(times) + 900)
            for item in items:
                tile_rng = np.random.default_rng([args.seed, zlib.crc32(item["id"].encode())])
                got = cached_tile(item, tracks, tile_rng, args.seed)
                n = len(got["y"])
                for key in ("x", "y", "length_m", "sog", "gap_s", "cls"):
                    cols[key].extend(got[key])
                cols["day"].extend([day] * n)
                cols["tile"].extend([item["id"]] * n)
                row = {
                    "day": day,
                    "tile": item["id"],
                    "time": item["properties"]["datetime"],
                    "cloud_pct": item["properties"]["eo:cloud_cover"],
                    "ship_chips": int(sum(got["y"])),
                    "no_ais_chips": int(n - sum(got["y"])),
                    **{
                        k: got[k]
                        for k in ("vessels_reported", "vessels_positive_candidates", "blocks_read")
                    },
                }
                manifest.append(row)
                print(json.dumps(row), flush=True)
    dest = ROOT / "data" / "ml"
    dest.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        dest / "ship-chips.npz",
        x=np.asarray(cols["x"], dtype=np.uint16).reshape(-1, 4, ch.CHIP, ch.CHIP),
        y=np.asarray(cols["y"], dtype=np.int8),
        length_m=np.asarray(cols["length_m"], dtype=float),
        sog=np.asarray(cols["sog"], dtype=float),
        gap_s=np.asarray(cols["gap_s"], dtype=float),
        cls=np.asarray(cols["cls"], dtype=str),
        day=np.asarray(cols["day"], dtype=str),
        tile=np.asarray(cols["tile"], dtype=str),
    )
    summary = {
        "chips": len(cols["y"]),
        "ship": int(sum(cols["y"])),
        "no_ais": int(len(cols["y"]) - sum(cols["y"])),
        "bands": BANDS,
        "chip_px": ch.CHIP,
        "rules": {"pos_gap_s": ch.POS_GAP_S, "clear_m": ch.CLEAR_M, "near_gap_s": ch.NEAR_GAP_S},
        "sources": {
            "imagery": "Copernicus Sentinel-2 L2A (contains modified Copernicus Sentinel data 2024), Earth Search",
            "ais": "Danish Maritime Authority AIS archive (aisdk), vessel identity removed",
        },
        "tiles": manifest,
    }
    (dest / "ship-chips.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k != "tiles"}, indent=1))


if __name__ == "__main__":
    main()
