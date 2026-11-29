"""The Earth of the pitch page: the demo's own base map, reprojected for a sphere.

    uv run scripts/pitch3d/earth_texture.py

The map view's offline build keeps a world mosaic of Sentinel-2 cloudless by EOX in Web
Mercator (app/atlas-offline/atlas-img/base-world.jpg, written by scripts/atlas_offline.py).
A sphere needs latitude on a linear scale, so each output row takes the Mercator row of its
latitude. Beyond 85 degrees, where Web Mercator ends, the last row is repeated.

Output: app/pitch/earth.jpg (4096 x 2048). Credit on the page: Sentinel-2 cloudless by EOX,
contains modified Copernicus Sentinel data 2020.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent.parent
SOURCE = ROOT / "app" / "atlas-offline" / "atlas-img" / "base-world.jpg"
OUT = ROOT / "app" / "pitch" / "earth.jpg"


def mercator_rows(height: int, source_height: int) -> np.ndarray:
    """For each row of an equirectangular image, the row of a Web Mercator image."""
    lat = np.radians(90 - (np.arange(height) + 0.5) * 180 / height)
    lat = np.clip(lat, -np.radians(85.0511), np.radians(85.0511))
    y = (1 - np.log(np.tan(lat) + 1 / np.cos(lat)) / np.pi) / 2
    return np.clip((y * source_height).astype(int), 0, source_height - 1)


def main() -> None:
    world = np.asarray(Image.open(SOURCE).convert("RGB"))
    out = world[mercator_rows(2048, world.shape[0])]
    Image.fromarray(out).save(OUT, quality=84)
    print(f"wrote {OUT}: {out.shape[1]} x {out.shape[0]}, {OUT.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
