import numpy as np

from cassini import drift_obs

BBOX = (36.0, 45.0, 36.2, 45.1)  # 400 x 200 px at 0.0005 deg


def _scene_with_streak():
    rng = np.random.default_rng(0)
    db = rng.normal(-10.0, 0.8, (200, 400))
    rows = (100 - np.arange(400) * 0.05).astype(int)  # rises to the north going east
    for c in range(80, 320):
        db[rows[c] - 1 : rows[c] + 2, c] -= 3.0
    return db


def test_trace_follows_a_dark_streak_and_ignores_plain_sea():
    db = _scene_with_streak()
    pts = drift_obs.drop_outliers(
        drift_obs.trace_dark_streak(db, BBOX, (36.0, 45.0, 36.2, 45.1), min_contrast_db=1.5)
    )
    lons = [p["lon"] for p in pts]
    assert len(pts) > 40
    assert 36.039 < min(lons) < 36.045 and 36.155 < max(lons) < 36.161
    first, last = pts[0], pts[-1]
    assert last["lat"] > first["lat"]  # the streak rises to the north
    assert abs(first["lat"] - (45.1 - 96.5 * 0.0005)) < 0.002


def test_no_streak_means_no_points():
    db = np.random.default_rng(1).normal(-10.0, 0.8, (200, 400))
    assert drift_obs.trace_dark_streak(db, BBOX, BBOX, min_contrast_db=1.5) == []


def test_bearing_and_angle_difference():
    assert abs(drift_obs.bearing_deg(45.0, 36.0, 45.0, 36.1) - 90.0) < 0.1
    assert abs(drift_obs.bearing_deg(45.0, 36.0, 45.1, 36.0) - 0.0) < 0.1
    assert drift_obs.angle_between(350.0, 10.0) == 20.0
    assert drift_obs.angle_between(85.0, 99.0) == 14.0
