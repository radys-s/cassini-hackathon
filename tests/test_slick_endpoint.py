import importlib.util
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location(
    "slick_endpoint", Path(__file__).resolve().parent.parent / "scripts" / "slick_endpoint.py"
)
ep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ep)

# A slick laid by a ship sailing north along 10.0 E; the newest end is the northern one.
LINE = [[10.0, 56.00], [10.0, 56.02], [10.0, 56.04]]
T = 1_000_000.0


def track(lat0, lat1, lon=10.0, dt=600.0, sog=10.0, lon1=None):
    return {
        "t": np.array([T - dt / 2, T + dt / 2]),
        "lat": np.array([lat0, lat1]),
        "lon": np.array([lon, lon if lon1 is None else lon1]),
        "sog": np.array([sog, sog]),
    }


def test_line_ends_point_outwards():
    ends = ep.line_ends([LINE])
    north = next(e for e in ends if e[0] == 56.04)
    south = next(e for e in ends if e[0] == 56.00)
    assert north[2] == pytest.approx(0.0, abs=0.1)
    assert south[2] == pytest.approx(180.0, abs=0.1)


def test_line_ends_skip_repeated_vertices_and_degenerate_lines():
    ends = ep.line_ends([[[10.0, 56.0], [10.0, 56.04], [10.0, 56.04]], [[9.0, 55.0], [9.0, 55.0]]])
    assert len(ends) == 2  # the degenerate second line gives none
    assert max(e[0] for e in ends) == 56.04


def test_vessels_at_needs_fixes_on_both_sides_within_15_minutes():
    tracks = {
        "ok": track(56.035, 56.050),
        "gap": track(56.035, 56.050, dt=1200.0),
        "before_only": {**track(56.0, 56.01), "t": np.array([T - 600.0, T - 60.0])},
    }
    state = ep.vessels_at(tracks, T)
    assert state["keys"] == ["ok"]
    assert state["lat"][0] == pytest.approx(56.0425)
    assert state["course"][0] == pytest.approx(0.0, abs=0.1)


def test_ship_at_the_head_sailing_away_is_a_hit():
    state = ep.vessels_at({"a": track(56.040, 56.046)}, T)  # at 56.043, ~330 m past the end
    assert ep.hits(ep.line_ends([LINE]), state) == {"a"}


def test_no_hit_when_slow_far_or_crossing():
    ends = ep.line_ends([LINE])
    slow = ep.vessels_at({"a": track(56.040, 56.046, sog=2.0)}, T)
    far = ep.vessels_at({"a": track(56.060, 56.066)}, T)  # more than 2 km north of the end
    crossing = ep.vessels_at({"a": track(56.043, 56.043, lon=9.995, lon1=10.005)}, T)
    towards = ep.vessels_at({"a": track(56.046, 56.040)}, T)  # sailing south into the slick
    for state in (slow, far, crossing, towards):
        assert ep.hits(ends, state) == set()


def test_ship_at_the_tail_sailing_backwards_along_it_is_also_a_hit():
    # the rule is symmetric: either end may be the newest one
    state = ep.vessels_at({"a": track(56.000, 55.994)}, T)
    assert ep.hits(ep.line_ends([LINE]), state) == {"a"}


def test_shift_lines_moves_every_vertex():
    moved = ep.shift_lines([LINE], 12.0, 0.0)
    assert [p[1] for p in moved[0]] == pytest.approx([56.00, 56.02, 56.04])
    assert moved[0][0][0] - 10.0 == pytest.approx(
        12.0 / (111.32 * np.cos(np.radians(56.0))), rel=0.02
    )


def test_summarise_pass_and_fail():
    strong = [
        {"time": f"2024-01-01T{h:02d}:00:00", "real": 1, "controls": [0, 0, 0, 0]}
        for h in range(12)
    ]
    s = ep.summarise(strong)
    assert s["paired_slicks"] == 12 and s["real_hits_paired"] == 12 and s["control_hits"] == 0
    assert s["permutation_p"] < 0.05 and s["verdict"] == "pass"

    null = [
        {"time": f"2024-01-01T{h:02d}:00:00", "real": h % 2, "controls": [1, 0]} for h in range(12)
    ]
    assert ep.summarise(null)["verdict"] == "fail"

    few = strong[:5] + [{"time": "2024-01-02T00:00:00", "real": 1, "controls": []}]
    s = ep.summarise(few)
    assert s["eligible_slicks"] == 6 and s["paired_slicks"] == 5
    assert s["verdict"].startswith("no verdict")
