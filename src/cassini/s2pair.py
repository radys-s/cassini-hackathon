"""Two Sentinel-2 scenes of the same place on one pixel grid, ready for change detection.

Reads public cloud-optimised GeoTIFFs (Sentinel-2 L2A on AWS via the Earth Search STAC
catalogue), so no account is needed. Only the pixels inside the bounding box are fetched.
Both dates are resampled onto the same 10 m UTM grid, so pixel (r, c) is the same ground
cell in both arrays and a change detector never has to deal with georeferencing.

Every pair carries its provenance: scene ids, acquisition times, cloud cover, resolution.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import rasterio
from pystac_client import Client
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform_bounds

STAC_URL = "https://earth-search.aws.element84.com/v1"
COLLECTION = "sentinel-2-l2a"
SOURCE = "Copernicus Sentinel-2 L2A, public COGs on AWS via Element84 Earth Search"
DEFAULT_BANDS = ("red", "green", "blue", "nir")
SCL_CLOUD = (3, 8, 9, 10)  # cloud shadow, cloud medium/high probability, thin cirrus

BBox = tuple[float, float, float, float]


def utm_epsg(lon: float, lat: float) -> int:
    """EPSG code of the UTM zone for a point (WGS84)."""
    zone = int((lon + 180) // 6) + 1
    return (32600 if lat >= 0 else 32700) + zone


def target_grid(bbox: BBox, epsg: int, res: float = 10.0) -> tuple:
    """Grid covering `bbox` (lon/lat) in UTM, snapped to multiples of `res` metres.

    Snapping to the Sentinel-2 pixel lattice means 10 m bands are read without resampling.
    Returns (affine transform, width, height).
    """
    west, south, east, north = transform_bounds("EPSG:4326", CRS.from_epsg(epsg), *bbox)
    x0 = math.floor(west / res) * res
    y1 = math.ceil(north / res) * res
    width = math.ceil((east - x0) / res)
    height = math.ceil((y1 - south) / res)
    return from_origin(x0, y1, res, res), width, height


def rank_scenes(items: list[dict], target: datetime, prefer_tile: str | None = None) -> list[dict]:
    """Order candidate scenes: same MGRS tile as the partner first (same viewing geometry,
    fewer false changes), then closest in time to `target`, then least cloudy."""

    def key(item: dict) -> tuple:
        p = item["properties"]
        when = datetime.fromisoformat(p["datetime"])
        other_tile = prefer_tile is not None and p.get("grid:code") != prefer_tile
        return (other_tile, abs((when - target).total_seconds()), p.get("eo:cloud_cover", 100))

    return sorted(items, key=key)


def find_scene(
    bbox: BBox,
    date: str,
    window_days: int = 15,
    max_cloud: float = 20.0,
    prefer_tile: str | None = None,
) -> dict:
    """Best scene for `bbox` near `date` (YYYY-MM-DD): see `rank_scenes`.

    Cloud cover is for the whole 110 km tile; check `cloud_fraction` of the read window.
    """
    target = datetime.fromisoformat(date).replace(tzinfo=UTC)
    span = timedelta(days=window_days)
    search = Client.open(STAC_URL).search(
        collections=[COLLECTION],
        bbox=bbox,
        datetime=f"{(target - span).date()}/{(target + span).date()}",
        query={"eo:cloud_cover": {"lte": max_cloud}},
        max_items=100,
    )
    items = [item.to_dict() for item in search.items()]
    if not items:
        raise LookupError(f"no Sentinel-2 scene within {window_days} days of {date} for {bbox}")
    return rank_scenes(items, target, prefer_tile)[0]


def read_on_grid(href: str, epsg: int, transform, width: int, height: int, nearest=False):
    """Read one single-band COG resampled onto the target grid (nodata 0 outside the scene)."""
    with (
        rasterio.open(href) as src,
        WarpedVRT(
            src,
            crs=CRS.from_epsg(epsg),
            transform=transform,
            width=width,
            height=height,
            resampling=Resampling.nearest if nearest else Resampling.bilinear,
        ) as vrt,
    ):
        return vrt.read(1)


def native_epsg(properties: dict) -> int | None:
    """EPSG of the scene's own grid; STAC writes it as `proj:epsg` or `proj:code`."""
    if properties.get("proj:epsg"):
        return int(properties["proj:epsg"])
    code = properties.get("proj:code") or ""
    return int(code.split(":")[1]) if code.upper().startswith("EPSG:") else None


def scene_meta(item: dict) -> dict:
    p = item["properties"]
    return {
        "id": item["id"],
        "datetime": p["datetime"],
        "platform": p.get("platform"),
        "tile": p.get("grid:code"),
        "tile_cloud_cover_pct": p.get("eo:cloud_cover"),
        "sun_elevation_deg": p.get("view:sun_elevation"),
        "boa_offset_applied": p.get("earthsearch:boa_offset_applied"),
        "processing_baseline": p.get("s2:processing_baseline"),
        "native_epsg": native_epsg(p),
        "stac_item": f"{STAC_URL}/collections/{COLLECTION}/items/{item['id']}",
        "kind": "observed",
    }


def load_pair(
    bbox: BBox,
    before: str,
    after: str,
    bands: tuple[str, ...] = DEFAULT_BANDS,
    window_days: int = 15,
    max_cloud: float = 20.0,
) -> dict:
    """Two aligned reflectance stacks (bands, height, width; uint16, 0 = no data) plus
    the cloud masks from the scene classification and full provenance."""
    first = find_scene(bbox, before, window_days, max_cloud)
    second = find_scene(
        bbox, after, window_days, max_cloud, prefer_tile=first["properties"].get("grid:code")
    )
    epsg = utm_epsg((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
    transform, width, height = target_grid(bbox, epsg)

    out: dict = {"transform": transform, "crs": f"EPSG:{epsg}", "bands": list(bands)}
    for name, item in (("before", first), ("after", second)):
        stack = [
            read_on_grid(item["assets"][b]["href"], epsg, transform, width, height) for b in bands
        ]
        scl = read_on_grid(item["assets"]["scl"]["href"], epsg, transform, width, height, True)
        cloud = np.isin(scl, SCL_CLOUD)
        meta = scene_meta(item)
        meta["assets"] = {b: item["assets"][b]["href"] for b in (*bands, "scl")}
        # 10 m bands of a scene in the target UTM zone land on the grid untouched; a scene
        # from the neighbouring zone is reprojected (bilinear) and that is recorded here.
        meta["resampled"] = meta["native_epsg"] != epsg
        meta["cloud_fraction_in_window"] = float(cloud.mean())
        meta["nodata_fraction_in_window"] = float((stack[0] == 0).mean())
        out[name] = np.stack(stack)
        out[f"{name}_cloud"] = cloud
        out[f"{name}_meta"] = meta
    out["meta"] = {
        "source": SOURCE,
        "licence": "Copernicus Sentinel data, free, full and open (attribution required)",
        "resolution_m": 10.0,
        "bbox": list(bbox),
        "crs": out["crs"],
        "bands": list(bands),
        "before": out["before_meta"],
        "after": out["after_meta"],
        "same_tile": out["before_meta"]["tile"] == out["after_meta"]["tile"],
        "any_resampled": out["before_meta"]["resampled"] or out["after_meta"]["resampled"],
        "search": {
            "catalogue": STAC_URL,
            "max_tile_cloud_pct": max_cloud,
            "window_days": window_days,
        },
        "cloud_mask": "scene classification classes 3, 8, 9, 10 (20 m, nearest neighbour)",
    }
    return out


def write_geotiff(path: Path, array: np.ndarray, transform, crs: str, bands: list[str], tags: dict):
    """Save a (bands, height, width) stack with band names and provenance tags."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=array.shape[1],
        width=array.shape[2],
        count=array.shape[0],
        dtype=array.dtype,
        crs=crs,
        transform=transform,
        nodata=0,
        compress="deflate",
    ) as dst:
        dst.write(array)
        dst.descriptions = tuple(bands)
        dst.update_tags(**{k: str(v) for k, v in tags.items()})


def masked_band(stack: np.ndarray, bands: list[str], band: str, cloud: np.ndarray) -> np.ndarray:
    """One band as float32 with NaN where there is no data or the scene classification
    says cloud or shadow. This is the single-band input a change detector expects."""
    layer = stack[bands.index(band)].astype(np.float32)
    layer[(stack[bands.index(band)] == 0) | cloud] = np.nan
    return layer


def write_single_band(path: Path, layer: np.ndarray, transform, crs: str, name: str, tags: dict):
    """Save a float32 single-band GeoTIFF with NaN as the explicit nodata value."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=layer.shape[0],
        width=layer.shape[1],
        count=1,
        dtype="float32",
        crs=crs,
        transform=transform,
        nodata=float("nan"),
        compress="deflate",
    ) as dst:
        dst.write(layer.astype(np.float32), 1)
        dst.descriptions = (name,)
        dst.update_tags(**{k: str(v) for k, v in tags.items()})
