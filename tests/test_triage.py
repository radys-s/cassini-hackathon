import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin

from cassini.triage import rank_changes


def test_ranks_connected_change_and_preserves_provenance():
    before = np.zeros((5, 6))
    after = before.copy()
    after[1:3, 2:4] = 2
    after[4, 5] = 9
    leads = rank_changes(
        before,
        after,
        before_timestamp="2026-01-01",
        after_timestamp="2026-01-06",
        source="sentinel-2",
        spatial_resolution_m=10,
        threshold=1,
        min_pixels=3,
    )
    assert len(leads) == 1
    assert leads[0]["pixel_count"] == 4
    assert leads[0]["pixel_bounds"] == (2, 1, 4, 3)
    assert leads[0]["area_m2"] == 400
    assert leads[0]["status"] == "unverified"
    assert leads[0]["source"] == "sentinel-2"


def test_invalid_pixels_are_ignored():
    before = np.ones((2, 2))
    after = np.full((2, 2), np.nan)
    assert (
        rank_changes(
            before,
            after,
            before_timestamp="a",
            after_timestamp="b",
            source="test",
            spatial_resolution_m=10,
            threshold=0.1,
        )
        == []
    )


def test_requires_aligned_2d_arrays():
    with pytest.raises(ValueError):
        rank_changes(
            np.zeros((2, 2)),
            np.zeros((2, 3)),
            before_timestamp="a",
            after_timestamp="b",
            source="test",
            spatial_resolution_m=10,
            threshold=1,
        )


def test_cli_masks_numeric_nodata_and_rejects_mismatched_crs(tmp_path):
    before = tmp_path / "before.tif"
    after = tmp_path / "after.tif"
    output = tmp_path / "leads.json"
    profile = {
        "driver": "GTiff",
        "width": 2,
        "height": 2,
        "count": 1,
        "dtype": "int16",
        "nodata": -9999,
        "transform": from_origin(400000, 5600000, 10, 10),
    }
    with rasterio.open(before, "w", crs="EPSG:32633", **profile) as dataset:
        dataset.write(np.full((2, 2), 100, dtype=np.int16), 1)

    script = Path(__file__).resolve().parents[1] / "scripts" / "border_triage.py"
    command = [
        sys.executable,
        str(script),
        str(before),
        str(after),
        "--source",
        "synthetic test",
        "--before-date",
        "2021-07-24",
        "--after-date",
        "2024-07-23",
        "--resolution",
        "10",
        "--threshold",
        "20",
        "--min-pixels",
        "1",
        "--output",
        str(output),
    ]
    pixels = np.array([[140, -9999], [100, 100]], dtype=np.int16)
    with rasterio.open(after, "w", crs="EPSG:32633", **profile) as dataset:
        dataset.write(pixels, 1)
    subprocess.run(command, check=True, capture_output=True, text=True)
    leads = json.loads(output.read_text(encoding="utf-8"))
    assert len(leads) == 1
    assert leads[0]["pixel_bounds"] == [0, 0, 1, 1]

    with rasterio.open(after, "w", crs="EPSG:32634", **profile) as dataset:
        dataset.write(pixels, 1)
    invalid = subprocess.run(command, check=False, capture_output=True, text=True)
    assert invalid.returncode == 2
    assert "identical shape and georeferencing" in invalid.stderr
