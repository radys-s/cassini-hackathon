"""Forcing fields and a land mask for `cassini.drift`, from open sources without a login.

- Surface current: Open-Meteo Marine API, which serves the Copernicus Marine "SMOC"
  merged surface current (general circulation + tides + Stokes drift), hourly, ~8 km.
- Wind at 10 m: Open-Meteo Archive API (ECMWF ERA5 / IFS reanalysis), hourly.
- Land: Natural Earth 1:10m land polygons (public domain). Coarse: the coastline can be
  off by several hundred metres, so beaching positions are good to about a kilometre.

Licences are recorded in docs/data-sources.md.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
import requests
import shapely
from shapely.geometry import box, shape

from cassini.drift import Forcing

MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
# The reanalysis archive lags about five days. For recent days the same variables
# come from the weather-model API (analysis and short forecasts, not reanalysis).
RECENT_WIND_URL = "https://api.open-meteo.com/v1/forecast"
LAND_URL = (
    "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
    "ne_10m_land.geojson"
)
SOURCE = (
    "current: Copernicus Marine SMOC via Open-Meteo Marine API; "
    "wind: ECMWF reanalysis via Open-Meteo Archive API (sea grid cells)"
)
CHUNK = 80  # locations per request


def direction_to_uv(speed: np.ndarray, direction_deg: np.ndarray, comes_from: bool) -> tuple:
    """Speed and compass direction -> eastward/northward components of the flow.

    Ocean currents are reported as the direction they flow TOWARDS, winds as the
    direction they come FROM. Output is always the direction of travel.
    """
    rad = np.radians(np.asarray(direction_deg, dtype=float) + (180.0 if comes_from else 0.0))
    speed = np.asarray(speed, dtype=float)
    return speed * np.sin(rad), speed * np.cos(rad)


def fill_nan_nearest(field: np.ndarray) -> np.ndarray:
    """Replace NaN cells (land in the ocean model) by the nearest valid cell of the same
    time step, so interpolation next to the coast does not drag values to zero."""
    out = field.copy()
    ny, nx = field.shape[-2:]
    yy, xx = np.mgrid[0:ny, 0:nx]
    for t in range(field.shape[0]):
        bad = np.isnan(out[t])
        if not bad.any():
            continue
        if bad.all():
            out[t] = 0.0
            continue
        gy, gx = yy[~bad], xx[~bad]
        for y, x in zip(yy[bad], xx[bad], strict=True):
            k = np.argmin((gy - y) ** 2 + (gx - x) ** 2)
            out[t, y, x] = out[t, gy[k], gx[k]]
    return out


def build_forcing(marine: list[dict], wind: list[dict], lats: np.ndarray, lons: np.ndarray):
    """Turn per-location Open-Meteo responses (row-major over lats x lons) into a Forcing."""
    ny, nx = len(lats), len(lons)
    stamps = marine[0]["hourly"]["time"]
    times = np.array([datetime.fromisoformat(s).replace(tzinfo=UTC).timestamp() for s in stamps])

    def grid(responses: list[dict], key: str) -> np.ndarray:
        cols = [np.array(r["hourly"][key], dtype=float) for r in responses]
        return np.stack(cols, axis=1).reshape(len(times), ny, nx)

    u_cur, v_cur = direction_to_uv(
        grid(marine, "ocean_current_velocity") / 3.6,  # km/h -> m/s
        grid(marine, "ocean_current_direction"),
        comes_from=False,
    )
    u_wind, v_wind = direction_to_uv(
        grid(wind, "wind_speed_10m"), grid(wind, "wind_direction_10m"), comes_from=True
    )
    return Forcing(
        times=times,
        lats=np.asarray(lats, dtype=float),
        lons=np.asarray(lons, dtype=float),
        u_cur=fill_nan_nearest(u_cur),
        v_cur=fill_nan_nearest(v_cur),
        u_wind=fill_nan_nearest(u_wind),
        v_wind=fill_nan_nearest(v_wind),
        source=SOURCE,
    )


def _get(url: str, params: dict) -> list[dict]:
    for attempt in range(4):
        resp = requests.get(url, params=params, timeout=120)
        if resp.status_code == 429:
            time.sleep(20 * (attempt + 1))
            continue
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, list) else [data]
    resp.raise_for_status()
    return []


def fetch_forcing(
    bbox: tuple[float, float, float, float],
    start: str,
    end: str,
    step_deg: float = 0.1,
    cache: Path | None = None,
    wind_url: str = ARCHIVE_URL,
) -> Forcing:
    """Download hourly current and wind for `bbox` = (lon0, lat0, lon1, lat1) between the
    ISO dates `start` and `end` (UTC, inclusive). Responses are cached as JSON."""
    lons = np.round(np.arange(bbox[0], bbox[2] + 1e-9, step_deg), 4)
    lats = np.round(np.arange(bbox[1], bbox[3] + 1e-9, step_deg), 4)
    marine_options = {"hourly": "ocean_current_velocity,ocean_current_direction"}
    wind_options = {
        "hourly": "wind_speed_10m,wind_direction_10m",
        "wind_speed_unit": "ms",
        # The default picks a land cell near the coast, where the wind is weaker.
        "cell_selection": "sea",
    }
    request = {
        "lats": lats.tolist(),
        "lons": lons.tolist(),
        "start_date": start,
        "end_date": end,
        "timezone": "UTC",
        "marine": [MARINE_URL, marine_options],
        "wind": [wind_url, wind_options],
    }
    first = datetime.fromisoformat(start)
    hours = (datetime.fromisoformat(end) - first).days * 24 + 24
    stamps = [(first + timedelta(hours=i)).isoformat(timespec="minutes") for i in range(hours)]

    def validated(marine: list[dict], wind: list[dict]) -> Forcing:
        expected = len(lats) * len(lons)
        for responses in (marine, wind):
            if len(responses) != expected or any(r["hourly"]["time"] != stamps for r in responses):
                raise ValueError("Forcing response does not match the requested grid and UTC hours")
        return build_forcing(marine, wind, lats, lons)

    if cache is not None and cache.exists():
        try:
            saved = json.loads(cache.read_text(encoding="utf-8"))
            # A cache written before requests were recorded is accepted if it has exactly
            # the requested number of grid points and UTC hours (it is one file per case).
            if saved.get("request", request) == request:
                return validated(saved["marine"], saved["wind"])
        except (ValueError, KeyError, TypeError, AttributeError):
            pass  # An unreadable or legacy cache must be fetched again.

    pts = [(la, lo) for la in lats for lo in lons]
    marine, wind = [], []
    for i in range(0, len(pts), CHUNK):
        chunk = pts[i : i + CHUNK]
        where = {
            "latitude": ",".join(str(p[0]) for p in chunk),
            "longitude": ",".join(str(p[1]) for p in chunk),
            "start_date": start,
            "end_date": end,
            "timezone": "UTC",
        }
        marine += _get(MARINE_URL, {**where, **marine_options})
        wind += _get(wind_url, {**where, **wind_options})
    forcing = validated(marine, wind)
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile("w", encoding="utf-8", dir=cache.parent, delete=False) as temp:
            pending = Path(temp.name)
            try:
                json.dump({"request": request, "marine": marine, "wind": wind}, temp)
                temp.close()
                pending.replace(cache)
            finally:
                pending.unlink(missing_ok=True)
    return forcing


def land_mask(bbox: tuple[float, float, float, float], geojson_path: Path):
    """Return `is_land(lat, lon)` for the area, from Natural Earth land polygons.

    Downloads the file once to `geojson_path` if it is missing.
    """
    if not geojson_path.exists():
        geojson_path.parent.mkdir(parents=True, exist_ok=True)
        geojson_path.write_bytes(requests.get(LAND_URL, timeout=300).content)
    area = box(*bbox)
    parts = []
    for feature in json.loads(geojson_path.read_text(encoding="utf-8"))["features"]:
        geom = shape(feature["geometry"])
        if geom.intersects(area):
            parts.append(geom.intersection(area))
    land = shapely.union_all(parts) if parts else shapely.Polygon()
    shapely.prepare(land)

    def is_land(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
        return shapely.contains_xy(land, np.asarray(lon), np.asarray(lat))

    return is_land


WORLDCOVER_SOURCE = (
    "ESA WorldCover 2021 v200 (10 m land cover from Sentinel-1 and Sentinel-2, CC BY 4.0) "
    "via Microsoft Planetary Computer"
)
WORLDCOVER_WATER = 80


def raster_land_test(water: np.ndarray, bbox: tuple[float, float, float, float]):
    """`is_land(lat, lon)` from a boolean water raster (row 0 = north) covering `bbox`.
    Points outside the raster count as sea."""
    height, width = water.shape
    res_y = (bbox[3] - bbox[1]) / height
    res_x = (bbox[2] - bbox[0]) / width

    def is_land(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
        row = np.floor((bbox[3] - np.asarray(lat)) / res_y).astype(int)
        col = np.floor((np.asarray(lon) - bbox[0]) / res_x).astype(int)
        inside = (row >= 0) & (row < height) & (col >= 0) & (col < width)
        out = np.zeros(np.shape(lat), dtype=bool)
        out[inside] = ~water[row[inside], col[inside]]
        return out

    return is_land


def fetch_worldcover_water(
    bbox: tuple[float, float, float, float], cache: Path, res_deg: float = 0.0005
) -> np.ndarray:
    """Boolean water raster for `bbox` from ESA WorldCover, resampled (mode) to `res_deg`
    (0.0005 deg ~ 50 m). Open sea without a WorldCover tile counts as water. Cached as .npy.
    """
    if cache.exists():
        return np.load(cache, allow_pickle=False)
    import planetary_computer
    import rasterio
    from pystac_client import Client
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT

    width = round((bbox[2] - bbox[0]) / res_deg)
    height = round((bbox[3] - bbox[1]) / res_deg)
    transform = from_bounds(*bbox, width, height)
    client = Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )
    items = client.search(
        collections=["esa-worldcover"],
        bbox=bbox,
        query={"esa_worldcover:product_version": {"eq": "2.0.0"}},
    ).items()
    cover = np.zeros((height, width), dtype=np.uint8)  # 0 = no data = open sea
    for item in items:
        with (
            rasterio.open(item.assets["map"].href) as src,
            WarpedVRT(
                src,
                crs="EPSG:4326",
                transform=transform,
                width=width,
                height=height,
                resampling=Resampling.mode,
            ) as vrt,
        ):
            part = vrt.read(1)
        cover = np.where(part > 0, part, cover)
    water = (cover == WORLDCOVER_WATER) | (cover == 0)
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.save(cache, water)
    return water
