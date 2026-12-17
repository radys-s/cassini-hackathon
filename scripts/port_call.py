"""Port call check: does a Sentinel-2 image agree with what AIS says about a berth?

    uv run scripts/port_call.py

For one berth and several Sentinel-2 passes it asks two independent sources the same
question. AIS: is a ship of at least 150 m reporting itself stationary at this berth within
15 minutes of the pass? Image: is the 10 m pixel neighbourhood at that position an object
or water? Verdict per pass: "supported" (AIS reports a ship and the image shows an object
there), "no call, image agrees" (no ship reported, water), otherwise "cannot tell". There
is no "contradicted" verdict: cloud, shadow or a short gap can explain a mismatch.

At 10 m the image shows that something ship-sized is there, never which ship. Vessels are
written as pseudonyms with a length class and type only.

Needs the day's Danish AIS cache in data/slicks/ais-<day>.npz (scripts/slick_survey.py).
Sentinel-2 L2A true-colour COGs are read from the public Earth Search catalogue. Writes
data/portcall/card.json with the crops embedded.
"""

from __future__ import annotations

import base64
import io
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import rasterio
import requests
from PIL import Image, ImageDraw
from rasterio.warp import transform
from rasterio.windows import from_bounds

from cassini import drift, slick
from cassini.secure_cache import load_tracks

ROOT = Path(__file__).resolve().parent.parent
STAC = "https://earth-search.aws.element84.com/v1/search"
CASE = {
    "port": "Aarhus, Denmark",
    "berth": (10.2302, 56.1461),  # lon, lat of the berth examined
    "days": ("2024-05-18", "2024-07-30", "2024-08-06", "2024-10-15"),
}
MIN_LENGTH_M = 150.0
MAX_FIX_OFFSET_S = 900.0
MAX_BERTH_DISTANCE_M = 200.0
MAX_SPEED_KN = 0.5
OBJECT_BRIGHTNESS = 40.0  # mean of the 8-bit true-colour bands; open water here is 10-20
CROP_HALF_M = 700.0


def berthed(tracks: dict, t_pass: float, berth: tuple[float, float]) -> dict | None:
    """The longest vessel of at least 150 m that AIS shows stationary at the berth at the
    pass time, or None."""
    best = None
    for mmsi, tr in tracks.items():
        if not tr["length_m"] or tr["length_m"] < MIN_LENGTH_M or tr["t"].size == 0:
            continue
        i = int(np.argmin(np.abs(tr["t"] - t_pass)))
        offset = float(tr["t"][i] - t_pass)
        if abs(offset) > MAX_FIX_OFFSET_S or not tr["sog"][i] <= MAX_SPEED_KN:
            continue
        gap = float(drift.distance_m(tr["lat"][i], tr["lon"][i], berth[1], berth[0]))
        if gap > MAX_BERTH_DISTANCE_M:
            continue
        if best is None or tr["length_m"] > best["length_m"]:
            best = {
                "vessel": slick.pseudonym(mmsi),
                "length_m": float(tr["length_m"]),
                "type": tr["ship_type"] or "unknown",
                "lon": float(tr["lon"][i]),
                "lat": float(tr["lat"][i]),
                "fix_offset_s": round(offset),
            }
    return best


def brightness(rgb: np.ndarray, row: int, col: int) -> float:
    """Mean of the three bands over the 3 x 3 pixels (30 m) around a position."""
    patch = rgb[:, max(0, row - 1) : row + 2, max(0, col - 1) : col + 2]
    return float(patch.mean())


def verdict(ais_reports_ship: bool, value: float) -> str:
    object_seen = value >= OBJECT_BRIGHTNESS
    if ais_reports_ship and object_seen:
        return "supported"
    if not ais_reports_ship and not object_seen:
        return "no call, image agrees"
    return "cannot tell"


def crop(href: str, lon: float, lat: float) -> tuple[np.ndarray, int, int]:
    """True-colour crop around a position, and the position's row and column in it."""
    with rasterio.open(href) as src:
        x, y = transform("EPSG:4326", src.crs, [lon], [lat])
        window = from_bounds(
            x[0] - CROP_HALF_M, y[0] - CROP_HALF_M, x[0] + CROP_HALF_M, y[0] + CROP_HALF_M,
            src.transform,
        )  # fmt: skip
        rgb = src.read([1, 2, 3], window=window)
    return rgb, rgb.shape[1] // 2, rgb.shape[2] // 2


def picture(rgb: np.ndarray, row: int, col: int, length_m: float | None) -> str:
    """The crop enlarged four times with the examined position ringed, as a JPEG data URI."""
    scale = 4
    image = Image.fromarray(np.moveaxis(rgb, 0, -1)).resize(
        (rgb.shape[2] * scale, rgb.shape[1] * scale), Image.NEAREST
    )
    draw = ImageDraw.Draw(image)
    cx, cy = (col + 0.5) * scale, (row + 0.5) * scale
    draw.ellipse([cx - 26, cy - 26, cx + 26, cy + 26], outline=(58, 160, 255), width=3)
    if length_m:
        bar = length_m / 10.0 * scale
        y = image.height - 18
        draw.line([14, y, 14 + bar, y], fill=(255, 255, 255), width=4)
        draw.text((14, y - 16), f"{length_m:.0f} m", fill=(255, 255, 255))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=88)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def scene(day: str, berth: tuple[float, float]) -> dict | None:
    r = requests.post(
        STAC,
        json={
            "collections": ["sentinel-2-l2a"],
            "bbox": [berth[0] - 0.02, berth[1] - 0.02, berth[0] + 0.02, berth[1] + 0.02],
            "datetime": f"{day}T00:00:00Z/{day}T23:59:59Z",
            "limit": 5,
        },
        timeout=60,
    )
    r.raise_for_status()
    features = sorted(r.json()["features"], key=lambda f: f["properties"]["eo:cloud_cover"])
    return features[0] if features else None


def main() -> None:
    passes = []
    for day in CASE["days"]:
        item = scene(day, CASE["berth"])
        cache = ROOT / "data" / "slicks" / f"ais-{day}.npz"
        if item is None or not cache.exists():
            print(f"{day}: skipped (no scene or no AIS cache)")
            continue
        when = item["properties"]["datetime"]
        t_pass = datetime.fromisoformat(when).timestamp()
        ship = berthed(load_tracks(cache), t_pass, CASE["berth"])
        lon, lat = (ship["lon"], ship["lat"]) if ship else CASE["berth"]
        rgb, row, col = crop(item["assets"]["visual"]["href"], lon, lat)
        value = brightness(rgb, row, col)
        entry = {
            "day": day,
            "pass_utc": when[:19],
            "scene": item["id"],
            "tile_cloud_percent": round(item["properties"]["eo:cloud_cover"], 1),
            "ais": {k: v for k, v in ship.items() if k not in ("lon", "lat")} if ship else None,
            "brightness": round(value, 1),
            "verdict": verdict(ship is not None, value),
            "image": picture(rgb, row, col, ship["length_m"] if ship else None),
        }
        passes.append(entry)
        print({k: v for k, v in entry.items() if k != "image"})
    out = ROOT / "data" / "portcall"
    out.mkdir(parents=True, exist_ok=True)
    card = {
        "port": CASE["port"],
        "rule": {
            "min_length_m": MIN_LENGTH_M,
            "max_fix_offset_s": MAX_FIX_OFFSET_S,
            "max_berth_distance_m": MAX_BERTH_DISTANCE_M,
            "object_brightness": OBJECT_BRIGHTNESS,
        },
        "sources": {
            "image": "Copernicus Sentinel-2 L2A true colour, 10 m (Element84 Earth Search COGs)",
            "ais": "Danish Maritime Authority historical AIS",
        },
        "passes": passes,
    }
    (out / "card.json").write_text(json.dumps(card), encoding="utf-8")
    print(f"wrote {out / 'card.json'}: {len(passes)} passes")


if __name__ == "__main__":
    main()
