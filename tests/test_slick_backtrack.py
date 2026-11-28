import importlib.util
from pathlib import Path

import numpy as np

from cassini.drift import Forcing

spec = importlib.util.spec_from_file_location(
    "slick_backtrack", Path(__file__).resolve().parent.parent / "scripts" / "slick_backtrack.py"
)
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)


def steady(u: float, v: float, wind_u: float = 0.0) -> Forcing:
    shape = (3, 2, 2)
    return Forcing(
        times=np.array([0.0, 50_000.0, 100_000.0]),
        lats=np.array([59.0, 61.0]),
        lons=np.array([4.0, 6.0]),
        u_cur=np.full(shape, u),
        v_cur=np.full(shape, v),
        u_wind=np.full(shape, wind_u),
        v_wind=np.zeros(shape),
    )


def test_backtrack_moves_against_a_steady_northward_current():
    rows = bt.backtrack(steady(0.0, 0.5), [60.0], [5.0], 90_000.0, steps=6, step_s=600.0)
    assert len(rows) == 7
    assert rows[0][0][0] == 60.0  # the first row is the slick at image time
    south_m = (60.0 - rows[-1][0][0]) * 111_195
    assert abs(south_m - 0.5 * 3600) < 20  # one hour back at 0.5 m/s is 1.8 km south
    assert abs(rows[-1][1][0] - 5.0) < 1e-9


def test_backtrack_adds_the_wind_share():
    calm = bt.backtrack(steady(0.0, 0.0, 10.0), [60.0], [5.0], 90_000.0, 6, 600.0)
    windy = bt.backtrack(steady(0.0, 0.0, 10.0), [60.0], [5.0], 90_000.0, 6, 600.0, windage=0.03)
    assert calm[-1][1][0] == 5.0
    assert windy[-1][1][0] < 5.0  # an eastward wind: the water came from the west


def test_nearest_reports_the_closest_moment_and_skips_unknown_positions():
    rows = [(np.array([60.0]), np.array([5.0])), (np.array([60.0]), np.array([5.01]))]
    ship = [None, [5.01, 60.0], [5.2, 60.0]]  # index 2 is image time, index 1 ten minutes before
    assert bt.nearest(rows, ship, image_index=2) == {"km": 0.0, "min_before": 10}
    assert bt.nearest(rows, [None, None, None], image_index=2) is None


def test_thin_keeps_line_ends_and_limits_the_points():
    lines = [[[5.0 + i / 100, 60.0] for i in range(200)], [[6.0, 60.0], [6.1, 60.0]]]
    kept = bt.thin(lines, limit=20)
    assert sum(len(k) for k in kept) <= 26
    assert kept[0][0].tolist() == [5.0, 60.0] and kept[0][-1].tolist() == [6.99, 60.0]
    assert len(kept[1]) == 2
