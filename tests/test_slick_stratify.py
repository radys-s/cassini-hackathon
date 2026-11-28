import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "slick_stratify", Path(__file__).resolve().parent.parent / "scripts" / "slick_stratify.py"
)
st = importlib.util.module_from_spec(spec)
spec.loader.exec_module(st)


def row(vessels, best, controls, length=5.0, conf=0.5):
    return {
        "vessels_nearby": vessels,
        "best_with_drift": best,
        "controls_with_drift": controls,
        "length_km": length,
        "machine_confidence": conf,
    }


def test_rates_count_own_controls():
    r = st.rates([row(10, 0.9, [0.9, 0.1]), row(10, 0.2, [0.1, 0.1])])
    assert r == {
        "slicks": 2,
        "controls": 4,
        "real_rate": 0.5,
        "control_rate": 0.25,
        "gap_pp": 25.0,
    }


def test_low_traffic_signal_passes_and_threshold_is_reused():
    low = [row(50, 0.9, [0.1, 0.2]) for _ in range(10)]
    high = [row(500, 0.9, [0.9, 0.9]) for _ in range(10)]
    held = [row(40, 0.9, [0.1]) for _ in range(8)] + [row(600, 0.1, [0.9])]
    res = st.evaluate(low + high, held)
    assert res["threshold_vessels"] == 275.0
    assert res["discovery_pass"] is True
    assert res["held_out"]["low"]["slicks"] == 8
    assert res["held_out_pass"] is True


def test_chance_level_fails():
    rows = [row(v, 0.9 if v % 2 else 0.1, [0.9, 0.1]) for v in range(1, 25)]
    res = st.evaluate(rows, None)
    assert res["discovery_pass"] is False
    assert "held_out" not in res


def test_small_group_fails_even_with_big_gap():
    rows = [row(1, 0.9, [0.0]) for _ in range(5)] + [row(9, 0.0, [0.0]) for _ in range(5)]
    res = st.evaluate(rows, None)
    assert res["discovery"]["low"]["slicks"] == 5
    assert res["discovery_pass"] is False
