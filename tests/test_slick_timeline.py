import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    "slick_timeline", Path(__file__).resolve().parent.parent / "scripts" / "slick_timeline.py"
)
tl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tl)


def test_resample_interpolates_and_leaves_long_gaps_and_ends_empty():
    t = np.array([0.0, 600.0, 6000.0, 6600.0])  # a 90-minute silence in the middle
    lat = np.array([0.0, 1.0, 2.0, 3.0])
    grid = np.array([-10.0, 0.0, 300.0, 600.0, 3000.0, 6300.0, 6600.0, 7000.0])
    out_lat, out_lon = tl.resample(t, lat, lat * 10, grid)
    expected = [np.nan, 0.0, 0.5, 1.0, np.nan, 2.5, 3.0, np.nan]
    np.testing.assert_allclose(out_lat, expected)
    np.testing.assert_allclose(out_lon, np.array(expected) * 10)


def test_steps_drops_unknown_and_far_positions():
    lat = np.array([60.0, np.nan, 70.0])
    lon = np.array([5.0, 5.0, 5.0])
    assert tl.steps(lat, lon, (4.0, 59.0, 6.0, 61.0)) == [[5.0, 60.0], None, None]
