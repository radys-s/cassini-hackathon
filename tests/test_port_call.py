import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    "port_call", Path(__file__).resolve().parent.parent / "scripts" / "port_call.py"
)
pc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pc)

BERTH = (10.2302, 56.1461)
T = 1_000_000.0


def track(length, lon=BERTH[0], lat=BERTH[1], sog=0.0, offset=30.0, kind="Cargo"):
    return {
        "t": np.array([T - 3600.0, T + offset]),
        "lat": np.array([lat, lat]),
        "lon": np.array([lon, lon]),
        "sog": np.array([sog, sog]),
        "length_m": length,
        "ship_type": kind,
    }


def test_berthed_picks_a_long_stationary_ship_at_the_berth_and_hides_its_identity():
    ship = pc.berthed({"219000001": track(229.0), "219000002": track(170.0)}, T, BERTH)
    assert ship["length_m"] == 229.0 and ship["fix_offset_s"] == 30
    assert ship["vessel"].startswith("V-") and "219000001" not in str(ship)


def test_berthed_rejects_short_moving_late_or_distant_ships():
    tracks = {
        "short": track(120.0),
        "moving": track(200.0, sog=6.0),
        "late": track(200.0, offset=1200.0),
        "far": track(200.0, lon=BERTH[0] + 0.01),  # about 620 m east
        "no_speed": track(200.0, sog=np.nan),
    }
    assert pc.berthed(tracks, T, BERTH) is None


def test_brightness_is_the_mean_of_the_3x3_neighbourhood():
    rgb = np.zeros((3, 9, 9))
    rgb[:, 3:6, 3:6] = 90.0
    assert pc.brightness(rgb, 4, 4) == 90.0
    assert pc.brightness(rgb, 0, 0) == 0.0


def test_verdict_never_says_contradicted():
    assert pc.verdict(True, 99.0) == "supported"
    assert pc.verdict(False, 13.0) == "no call, image agrees"
    assert pc.verdict(True, 13.0) == "cannot tell"
    assert pc.verdict(False, 99.0) == "cannot tell"
