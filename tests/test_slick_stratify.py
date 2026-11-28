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
        "time": "2024-05-19T10:00:00",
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


def test_wind_window_group_and_sampling():
    rows = [dict(row(10, 0.9, [0.0]), wind_ms=5.0) for _ in range(10)]
    rows += [dict(row(10, 0.0, [0.9]), wind_ms=1.0) for _ in range(10)]
    res = st.evaluate(rows, None)
    assert res["wind"]["discovery"]["slicks"] == 10
    assert res["wind_discovery_pass"] is True

    wind = [
        {
            "latitude": 55.0,
            "longitude": 10.0,
            "hourly": {
                "time": ["2024-05-19T10:00", "2024-05-19T11:00"],
                "wind_speed_10m": [2.0, 6.0],
            },
        },
        {
            "latitude": 57.0,
            "longitude": 12.0,
            "hourly": {
                "time": ["2024-05-19T10:00", "2024-05-19T11:00"],
                "wind_speed_10m": [9.0, 9.5],
            },
        },
    ]
    item = {
        "id": 1,
        "slick_timestamp": "2024-05-19T10:41:00",
        "centerlines": {
            "features": [
                {"geometry": {"type": "LineString", "coordinates": [[10.0, 55.0], [10.1, 55.1]]}}
            ]
        },
    }
    assert st.slick_wind([item], wind) == {1: 6.0}


def test_paired_gap_and_permutation():
    signal = [dict(row(1, 0.9, [0.0] * 5), time=f"2024-05-19T10:{i:02d}") for i in range(12)]
    res = st.paired(signal, n_perm=2000)
    assert res["slicks"] == 12 and res["gap_pp"] == 100.0
    assert res["p_value"] < 0.01
    null = [dict(row(1, 0.9, [0.9] * 5), time="2024-05-19T10:00") for _ in range(12)]
    res = st.paired(null, n_perm=500)
    assert res["gap_pp"] == 0.0 and res["p_value"] == 1.0 and res["scenes"] == 1


def test_strict_verdict_no_verdict_when_small():
    assert (
        st.verdict({"slicks": 9, "controls": 20, "gap_pp": 90, "real_rate": 1, "control_rate": 0})
        == "no verdict"
    )
    assert (
        st.verdict(
            {"slicks": 10, "controls": 20, "gap_pp": 20, "real_rate": 0.4, "control_rate": 0.2}
        )
        == "fail"
    )
    assert (
        st.verdict(
            {"slicks": 10, "controls": 20, "gap_pp": 30, "real_rate": 0.5, "control_rate": 0.2}
        )
        == "pass"
    )
