"""Compare same-orbit Sentinel-1 RTC backscatter over Mariupol in 2022."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import planetary_computer
import rasterio
from matplotlib.colors import TwoSlopeNorm
from pystac_client import Client
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform as transform_coords
from shapely.geometry import box

from cassini.sar import compute_change_db

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTIONS = ("sentinel-1-rtc", "sentinel-1-grd")
# A 5 km square centered between Azovstal and central Mariupol / the drama theatre.
CENTER_LON, CENTER_LAT = 37.579, 47.102
HALF_SIZE_M = 2_500
PIXEL_SIZE_M = 10
RELATIVE_ORBIT = 94
OUTPUT = Path("docs/assets/spike-s1-mariupol.png")


def select_items(catalog: Client, start: str, end: str, collection: str) -> list:
    aoi = box(37.49, 47.07, 37.61, 47.13)
    items = list(
        catalog.search(
            collections=[collection],
            intersects=aoi,
            datetime=f"{start}/{end}",
            query={"sat:relative_orbit": {"eq": RELATIVE_ORBIT}},
            limit=100,
        ).items()
    )
    items.sort(key=lambda item: item.datetime or datetime.min.replace(tzinfo=UTC))
    if len(items) <= 3:
        return items
    indexes = np.linspace(0, len(items) - 1, num=3).round().astype(int)
    return [items[index] for index in indexes]


def read_vv(item, transform, crs: str, width: int, height: int) -> np.ndarray:
    asset = item.assets.get("vv")
    if asset is None:
        raise ValueError(f"{item.id} has no VV asset")
    # WarpedVRT reads only the source COG blocks needed for this 5 km target window.
    with (
        rasterio.open(asset.href) as source,
        WarpedVRT(
            source,
            crs=crs,
            transform=transform,
            width=width,
            height=height,
            resampling=rasterio.enums.Resampling.bilinear,
            nodata=np.nan,
            dtype="float32",
        ) as window,
    ):
        return window.read(1, masked=True).filled(np.nan)


def median_composite(items: list, transform, crs: str, width: int, height: int) -> np.ndarray:
    stack = np.stack([read_vv(item, transform, crs, width, height) for item in items])
    stack[~np.isfinite(stack) | (stack <= 0)] = np.nan
    with np.errstate(all="ignore"):
        return np.nanmedian(stack, axis=0)


def main() -> None:
    catalog = Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)
    chosen = None
    for collection in COLLECTIONS:
        before = select_items(catalog, "2022-01-01", "2022-02-28", collection)
        after = select_items(catalog, "2022-06-01", "2022-08-31", collection)
        if len(before) >= 2 and len(after) >= 2:
            chosen = collection, before, after
            break
    if chosen is None:
        raise RuntimeError("Could not find at least two matching scenes in each period")

    collection, before_items, after_items = chosen
    center_x, center_y = transform_coords("EPSG:4326", "EPSG:32637", [CENTER_LON], [CENTER_LAT])
    center_x, center_y = center_x[0], center_y[0]
    width = height = round((2 * HALF_SIZE_M) / PIXEL_SIZE_M)
    transform = from_origin(
        center_x - HALF_SIZE_M,
        center_y + HALF_SIZE_M,
        PIXEL_SIZE_M,
        PIXEL_SIZE_M,
    )
    before = median_composite(before_items, transform, "EPSG:32637", width, height)
    after = median_composite(after_items, transform, "EPSG:32637", width, height)
    change_db = compute_change_db(before, after)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.8), constrained_layout=True)
    extent = [-HALF_SIZE_M / 1000, HALF_SIZE_M / 1000, -HALF_SIZE_M / 1000, HALF_SIZE_M / 1000]
    before_db = 10 * np.log10(np.where(before > 0, before, np.nan))
    after_db = 10 * np.log10(np.where(after > 0, after, np.nan))
    for ax, image, title in zip(
        axes[:2],
        [before_db, after_db],
        ["Before · Jan–Feb 2022", "After · Jun–Aug 2022"],
        strict=True,
    ):
        ax.imshow(image, cmap="gray", vmin=-25, vmax=5, extent=extent, origin="upper")
        ax.set_title(title)
        ax.set_xlabel("km east of AOI centre")
        ax.set_ylabel("km north of AOI centre")
    change_image = axes[2].imshow(
        change_db,
        cmap="RdBu_r",
        norm=TwoSlopeNorm(vmin=-8, vcenter=0, vmax=8),
        extent=extent,
        origin="upper",
    )
    axes[2].set_title("VV change · 10 log₁₀(after / before) dB")
    axes[2].set_xlabel("km east of AOI centre")
    axes[2].set_ylabel("km north of AOI centre")
    fig.colorbar(change_image, ax=axes[2], label="dB")
    locations = {
        "Drama theatre": (37.5490, 47.0956),
        "Azovstal": (37.608435, 47.108469),
    }
    for longitude, latitude in locations.values():
        east, north = transform_coords("EPSG:4326", "EPSG:32637", [longitude], [latitude])
        x, y = (east[0] - center_x) / 1_000, (north[0] - center_y) / 1_000
        for ax in axes:
            ax.scatter(x, y, marker="+", s=80, linewidths=1.4, color="yellow")
    for label, (longitude, latitude) in locations.items():
        east, north = transform_coords("EPSG:4326", "EPSG:32637", [longitude], [latitude])
        x, y = (east[0] - center_x) / 1_000, (north[0] - center_y) / 1_000
        offset = (-58, 5) if label == "Azovstal" else (5, 5)
        axes[2].annotate(label, (x, y), xytext=offset, textcoords="offset points", color="yellow")
    fig.suptitle(
        f"Mariupol Sentinel-1 {collection.removeprefix('sentinel-1-').upper()} · "
        f"VV · relative orbit {RELATIVE_ORBIT}\n"
        "5 × 5 km median composites; red = increased backscatter, blue = decreased",
        fontsize=12,
    )
    fig.savefig(OUTPUT, dpi=180)
    print(f"Saved {OUTPUT}")
    print(f"Collection: {collection}; relative orbit: {RELATIVE_ORBIT}; polarisation: VV")
    for label, items in [("before", before_items), ("after", after_items)]:
        print(f"{label} ({len(items)} scenes):")
        for item in items:
            print(f"  {item.id} · {item.datetime.date()}")


if __name__ == "__main__":
    main()
