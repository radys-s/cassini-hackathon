import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    "slick_radar", Path(__file__).resolve().parent.parent / "scripts" / "slick_radar.py"
)
radar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(radar)


def _sea(seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).normal(-18.0, 1.0, (300, 300)).astype(np.float32)


def test_bright_objects_finds_a_ship_and_places_it():
    db = _sea()
    db[100:103, 200:204] = 8.0
    bbox = (5.0, 60.0, 5.0 + 300 * radar.RES_DEG, 60.0 + 300 * radar.RES_DEG)
    found = radar.bright_objects(db, bbox)
    assert len(found) == 1
    assert found[0]["pixels"] == 12
    assert abs(found[0]["lon"] - (5.0 + 202 * radar.RES_DEG)) < 2 * radar.RES_DEG
    assert abs(found[0]["lat"] - (bbox[3] - 101.5 * radar.RES_DEG)) < 2 * radar.RES_DEG


def test_bright_objects_ignores_plain_sea_and_large_patches():
    db = _sea(1)
    assert radar.bright_objects(db, (0, 0, 1, 1)) == []
    db[50:120, 50:120] = 5.0  # land-sized
    assert radar.bright_objects(db, (0, 0, 1, 1)) == []


def test_reported_positions_carries_a_moving_ship_forward():
    tracks = {
        "moving": {
            "t": np.array([0.0, 300.0]),
            "lat": np.array([60.0, 60.01]),
            "lon": np.array([5.0, 5.0]),
        },
        "stale": {"t": np.array([-100.0]), "lat": np.array([61.0]), "lon": np.array([6.0])},
    }
    seen = radar.reported_positions(tracks, 600.0)
    assert len(seen) == 1
    assert abs(seen[0]["lat"] - 60.02) < 1e-9
    assert seen[0]["age_s"] == 300


def test_match_gives_one_object_per_vessel():
    objects = [
        {"lat": 60.0, "lon": 5.0},
        {"lat": 60.003, "lon": 5.0},
        {"lat": 60.5, "lon": 5.0},
    ]
    radar.match(objects, [{"lat": 60.0005, "lon": 5.0, "age_s": 30}])
    assert [o["ais"] for o in objects] == ["ais", "shared", "none"]
    assert objects[0]["ais_age_s"] == 30


def test_near_any():
    here = {"lat": 60.0, "lon": 5.0}
    assert radar.near_any(here, [{"lat": 60.005, "lon": 5.0}], 1000.0)
    assert not radar.near_any(here, [{"lat": 60.05, "lon": 5.0}], 1000.0)
    assert not radar.near_any(here, [], 1000.0)
