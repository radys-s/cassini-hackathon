import importlib.util
from pathlib import Path

import numpy as np

from cassini import drift, slick

spec = importlib.util.spec_from_file_location(
    "slick_planted", Path(__file__).resolve().parent.parent / "scripts" / "slick_planted.py"
)
pl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pl)

T_IMAGE = 12 * 3600.0


def forcing(u=0.0):
    times = np.arange(13) * 3600.0
    lats, lons = np.array([54.0, 58.0]), np.array([9.0, 14.0])
    zero = np.zeros((13, 2, 2))
    return drift.Forcing(times, lats, lons, np.full((13, 2, 2), u), zero, zero, zero, "test")


def northbound(lon, lat0=55.0, sog=10.0, start=0.0, minutes=720):
    """One fix a minute, about 10 knots due north."""
    t = start + np.arange(minutes) * 60.0
    lat = lat0 + (sog * 0.5144 * (t - start)) / 111_320.0
    return {"t": t, "lat": lat, "lon": np.full(t.size, lon), "sog": np.full(t.size, sog)}


def test_stretch_reaches_back_the_asked_length():
    part = pl.stretch(northbound(10.0), T_IMAGE - 2 * 3600, 8000.0, 0.0)
    length = drift.distance_m(part["lat"][0], part["lon"][0], part["lat"][-1], part["lon"][-1])
    assert 8000 <= float(length) < 8400
    assert part["t"][-1] <= T_IMAGE - 2 * 3600


def test_stretch_rejects_slow_gappy_or_too_early_tracks():
    slow = northbound(10.0, sog=3.0)
    assert pl.stretch(slow, T_IMAGE - 3600, 2000.0, 0.0) is None
    gappy = northbound(10.0)
    gappy = {k: np.delete(v, slice(500, 530)) for k, v in gappy.items()}  # a 30 min hole
    assert pl.stretch(gappy, gappy["t"][505], 5000.0, 0.0) is None
    assert pl.stretch(northbound(10.0), 600.0, 8000.0, 0.0) is None  # would start before t_from


def test_plant_adds_the_velocity_error_in_proportion_to_age():
    part = pl.stretch(northbound(10.0), T_IMAGE - 2 * 3600, 6000.0, 0.0)
    clean = pl.plant(part, forcing(), T_IMAGE, (0.0, 0.0))
    shifted = pl.plant(part, forcing(), T_IMAGE, (0.1, 0.0))
    newest_m = drift.distance_m(clean[-1][1], clean[-1][0], shifted[-1][1], shifted[-1][0])
    oldest_m = drift.distance_m(clean[0][1], clean[0][0], shifted[0][1], shifted[0][0])
    assert abs(float(newest_m) - 0.1 * 2 * 3600) < 40
    assert float(oldest_m) > float(newest_m)


def test_the_planting_ship_is_ranked_first_among_other_traffic():
    tracks = {
        "source": northbound(10.0),
        "parallel_far": northbound(10.5),
        "other": northbound(11.0, lat0=55.5),
    }
    f = forcing(0.1)
    prepared = slick.drift_tracks(tracks, f, T_IMAGE)
    part = pl.stretch(tracks["source"], T_IMAGE - 3 * 3600, 8000.0, 0.0)
    line = pl.plant(part, f, T_IMAGE, (0.05, -0.05))
    s_lat, s_lon, s_axis = slick.line_points([line])
    leads = slick.rank_prepared(pl.near_box(prepared, s_lat, s_lon), s_lat, s_lon, T_IMAGE, s_axis)
    where = pl.position(leads, "source")
    assert where["rank"] == 1 and where["tied_or_better"] == 0
    assert where["true_coverage"] >= 0.8


def test_position_when_the_source_is_missing_or_tied():
    leads = [{"mmsi": "a", "coverage": 1.0}, {"mmsi": "b", "coverage": 1.0}]
    assert pl.position(leads, "b") == {"rank": 1, "true_coverage": 1.0, "tied_or_better": 1}
    assert pl.position(leads, "zzz")["rank"] is None


def test_summarise_counts_ranks_and_controls():
    rows = [
        {"age_h": 2.0, "rank": 1, "tied_or_better": 0, "true_coverage": 1.0, "best": 1.0,
         "controls": [0.9, 0.1], "vessels_nearby": 100},
        {"age_h": 8.0, "rank": 4, "tied_or_better": 3, "true_coverage": 0.5, "best": 0.9,
         "controls": [], "vessels_nearby": 300},
    ]  # fmt: skip
    s = pl.summarise(rows)
    assert s["all"]["planted"] == 2 and s["all"]["true_ship_rank_1"] == 1
    assert s["all"]["true_ship_top_3"] == 1 and s["all"]["strong_match_by_any_ship"] == 2
    assert s["all"]["controls"] == 2 and s["all"]["controls_strong"] == 1
    assert s["all"]["paired_gap"] == 0.5
    assert s["by_age_h"]["1-4"]["planted"] == 1 and s["by_age_h"]["7-10"]["planted"] == 1
    assert s["by_age_h"]["4-7"] == {"planted": 0}
