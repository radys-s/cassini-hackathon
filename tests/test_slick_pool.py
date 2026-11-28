import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "slick_pool", Path(__file__).resolve().parent.parent / "scripts" / "slick_pool.py"
)
sp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sp)


def row(time, best, controls):
    return {"time": time, "best_with_drift": best, "controls_with_drift": controls}


def survey(date, rows):
    return {"date": date, "strong_match_level": 0.8, "rows": rows}


def test_per_slick_gap_and_beats():
    items = sp.per_slick([row("2024-01-01T05:40:10", 0.9, [0.9, 0.5, 1.0, 0.1])], 0.8)
    assert items[0]["image"] == "2024-01-01T05:40"
    assert items[0]["real_strong"] and items[0]["controls_strong"] == 2
    assert items[0]["gap"] == pytest.approx(0.5)
    # beats 0.5 and 0.1, ties 0.9, loses to 1.0 -> (2 + 0.5) / 4
    assert items[0]["beats"] == pytest.approx(0.625)


def test_slick_without_controls_counts_for_the_real_rate_only():
    result = sp.pool(
        [
            survey(
                "2024-01-01",
                [
                    row("2024-01-01T05:40:00", 1.0, []),
                    row("2024-01-01T05:40:00", 0.2, [0.9, 0.9]),
                ],
            )
        ]
    )
    assert result["slicks"] == 2 and result["slicks_with_controls"] == 1
    assert result["real_rate"] == pytest.approx(0.5)
    assert result["control_rate"] == pytest.approx(1.0)
    assert result["paired_gap"] == pytest.approx(-1.0)
    assert result["beats_control"] == pytest.approx(0.0)


def test_clear_signal_gives_interval_above_zero():
    rows = [row(f"2024-01-01T{h:02d}:00:00", 1.0, [0.1, 0.2, 0.3]) for h in range(12)]
    result = sp.pool([survey("2024-01-01", rows)])
    assert result["paired_gap"] == pytest.approx(1.0)
    assert result["beats_control"] == pytest.approx(1.0)
    assert result["interval_95"]["paired_gap"][0] > 0.9
    assert result["image_times"] == 12


def test_bootstrap_resamples_images_not_slicks():
    # one image with a strong positive gap, one with a strong negative gap: the interval
    # must span both, which it would not if slicks were resampled as independent
    rows = [row("2024-01-01T05:00:00", 1.0, [0.1])] * 20 + [
        row("2024-01-01T17:00:00", 0.1, [1.0])
    ] * 20
    interval = sp.pool([survey("2024-01-01", rows)])["interval_95"]["paired_gap"]
    assert interval[0] == pytest.approx(-1.0) and interval[1] == pytest.approx(1.0)
