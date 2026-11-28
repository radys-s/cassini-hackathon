"""What a satellite actually saw, to hold against a drift prediction.

Sentinel-1 radar shows floating oil as a dark patch: the film damps the small waves that
scatter the radar signal back. The same darkness comes from calm water, rain cells, algae
and ship wakes, and in strong wind the contrast almost disappears. So a traced streak is
a candidate slick, labelled as an interpretation, never as confirmed oil.

Data: Sentinel-1 RTC (terrain-corrected backscatter, 10 m) from the Microsoft Planetary
Computer, which needs no account, only a signed URL.
"""

from __future__ import annotations

import numpy as np

PC_STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
S1_SOURCE = "Copernicus Sentinel-1 GRD, RTC product via Microsoft Planetary Computer"

BBox = tuple[float, float, float, float]


def fetch_s1_vv_db(item_id: str, bbox: BBox, res_deg: float = 0.0005) -> tuple[np.ndarray, dict]:
    """VV backscatter in dB for `bbox` (lon0, lat0, lon1, lat1) on a regular lat/lon grid,
    row 0 = north. Pixels are averaged down from 10 m to `res_deg` (0.0005 deg ~ 50 m),
    which also reduces speckle. Returns (array, provenance)."""
    import planetary_computer
    import rasterio
    from pystac_client import Client
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT

    client = Client.open(PC_STAC, modifier=planetary_computer.sign_inplace)
    item = next(client.search(collections=["sentinel-1-rtc"], ids=[item_id]).items())
    width = round((bbox[2] - bbox[0]) / res_deg)
    height = round((bbox[3] - bbox[1]) / res_deg)
    transform = from_bounds(*bbox, width, height)
    with (
        rasterio.open(item.assets["vv"].href) as src,
        WarpedVRT(
            src,
            crs="EPSG:4326",
            transform=transform,
            width=width,
            height=height,
            resampling=Resampling.average,
        ) as vrt,
    ):
        linear = vrt.read(1)
    db = 10.0 * np.log10(np.where(linear > 0, linear, np.nan))
    meta = {
        "kind": "observed",
        "source": S1_SOURCE,
        "item": item.id,
        "datetime": item.properties["datetime"],
        "orbit": item.properties.get("sat:orbit_state"),
        "polarisation": "VV",
        "native_resolution_m": 10.0,
        "grid_resolution_deg": res_deg,
        "bbox": list(bbox),
        "licence": "Copernicus Sentinel data, free, full and open (attribution required)",
    }
    return db.astype(np.float32), meta


def box_mean(a: np.ndarray, k: int) -> np.ndarray:
    """k x k moving average with edge padding; NaN-free input expected."""
    pad = np.pad(a, k // 2, mode="edge")
    acc = np.zeros(a.shape, dtype=float)
    for i in range(k):
        for j in range(k):
            acc += pad[i : i + a.shape[0], j : j + a.shape[1]]
    return acc / (k * k)


def trace_dark_streak(
    db: np.ndarray,
    bbox: BBox,
    window: BBox,
    step_px: int = 4,
    smooth_px: int = 5,
    min_contrast_db: float = 1.0,
) -> list[dict]:
    """Follow a roughly east-west dark streak inside `window`.

    For every `step_px` columns the darkest row of the smoothed image is taken; the point
    is kept when it is at least `min_contrast_db` darker than the median of its column.
    A human picks the window: this helper measures the streak, it does not find oil.
    Returns points west to east: {"lat", "lon", "contrast_db"}.
    """
    res_y = (bbox[3] - bbox[1]) / db.shape[0]
    res_x = (bbox[2] - bbox[0]) / db.shape[1]
    r0 = max(0, round((bbox[3] - window[3]) / res_y))
    r1 = min(db.shape[0], round((bbox[3] - window[1]) / res_y))
    c0 = max(0, round((window[0] - bbox[0]) / res_x))
    c1 = min(db.shape[1], round((window[2] - bbox[0]) / res_x))
    cut = db[r0:r1, c0:c1].astype(float)
    cut = np.where(np.isnan(cut), np.nanmedian(cut), cut)
    smooth = box_mean(cut, smooth_px)
    points = []
    for c in range(0, smooth.shape[1] - step_px + 1, step_px):
        column = smooth[:, c : c + step_px].mean(axis=1)
        r = int(np.argmin(column))
        contrast = float(np.median(column) - column[r])
        if contrast >= min_contrast_db:
            points.append(
                {
                    "lat": float(bbox[3] - (r0 + r + 0.5) * res_y),
                    "lon": float(bbox[0] + (c0 + c + step_px / 2) * res_x),
                    "contrast_db": round(contrast, 2),
                }
            )
    return points


def drop_outliers(points: list[dict], max_jump_deg: float = 0.004) -> list[dict]:
    """Keep points whose latitude is close to the running median of their neighbours."""
    if len(points) < 5:
        return points
    lats = np.array([p["lat"] for p in points])
    keep = []
    for i, p in enumerate(points):
        near = lats[max(0, i - 3) : i + 4]
        if abs(p["lat"] - np.median(near)) <= max_jump_deg:
            keep.append(p)
    return keep


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compass bearing from point 1 to point 2 (flat-earth; fine for a few km)."""
    dy = lat2 - lat1
    dx = (lon2 - lon1) * np.cos(np.radians((lat1 + lat2) / 2))
    return float(np.degrees(np.arctan2(dx, dy)) % 360)


def angle_between(a: float, b: float) -> float:
    """Smallest absolute difference of two compass bearings, in degrees."""
    return abs((a - b + 180.0) % 360.0 - 180.0)
