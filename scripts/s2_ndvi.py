"""Derive two cloud-masked NDVI rasters from an existing scripts/s2_pair.py output."""

import argparse
import json
from pathlib import Path

import numpy as np
import rasterio

from cassini.s2pair import write_single_band


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pair", type=Path)
    args = parser.parse_args()
    metadata = json.loads((args.pair / "meta.json").read_text(encoding="utf-8"))
    layers = []
    for when in ("before", "after"):
        with (
            rasterio.open(args.pair / f"{when}.tif") as scene,
            rasterio.open(args.pair / f"{when}_cloud.tif") as cloud,
        ):
            if (scene.shape, scene.transform, scene.crs) != (
                cloud.shape,
                cloud.transform,
                cloud.crs,
            ):
                parser.error(f"{when} scene and cloud mask must share a grid")
            names = scene.descriptions
            red = scene.read(names.index("red") + 1).astype(np.float32)
            nir = scene.read(names.index("nir") + 1).astype(np.float32)
            valid = (red > 0) & (nir > 0) & (cloud.read(1) == 0)
            ndvi = np.divide(nir - red, nir + red, out=np.full_like(nir, np.nan), where=valid)
            write_single_band(
                args.pair / f"{when}_ndvi.tif",
                ndvi,
                scene.transform,
                scene.crs,
                "NDVI",
                metadata[when],
            )
            layers.append(ndvi)
    print(f"Paired valid coverage: {np.isfinite(layers[0] - layers[1]).mean():.2%}")


if __name__ == "__main__":
    main()
