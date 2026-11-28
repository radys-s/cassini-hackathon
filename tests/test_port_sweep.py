import importlib.util
from pathlib import Path

import numpy as np

spec = importlib.util.spec_from_file_location(
    "port_sweep", Path(__file__).resolve().parent.parent / "scripts" / "port_sweep.py"
)
ps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ps)

T = 1_000_000.0
BOX = (10.0, 56.0, 10.2, 56.2)


def track(times, lats, lons, sog=5.0, length=80.0, kind="Cargo"):
    n = len(times)
    return {
        "t": np.array(times, dtype=float),
        "lat": np.array(lats, dtype=float),
        "lon": np.array(lons, dtype=float),
        "sog": np.full(n, sog),
        "length_m": length,
        "ship_type": kind,
    }


def test_position_interpolates_between_fixes_on_both_sides():
    lat, lon, _, gap, both = ps.position(track([T - 100, T + 300], [56.0, 56.4], [10.0, 10.4]), T)
    assert np.isclose(lat, 56.1) and np.isclose(lon, 10.1) and gap == 100 and both


def test_position_uses_one_close_fix_and_rejects_stale_ones():
    at = ps.position(track([T - 5000, T + 60], [56.0, 56.1], [10.0, 10.1]), T)
    assert at[0] == 56.1 and at[3] == 60 and at[4] is False
    assert ps.position(track([T - 5000, T + 5000], [56.0, 56.1], [10.0, 10.1]), T) is None
    assert ps.position(track([], [], []), T) is None


def test_vessels_in_keeps_only_the_box_and_hides_identity():
    tracks = {
        "219000001": track([T - 10, T + 10], [56.1, 56.1], [10.1, 10.1]),
        "219000002": track([T - 10, T + 10], [57.0, 57.0], [10.1, 10.1]),
        "219000003": track([T - 9000], [56.1], [10.1]),
    }
    found = ps.vessels_in(tracks, T, BOX)
    assert len(found) == 1 and found[0]["vessel"].startswith("V-")
    assert "219000001" not in str(found)


def test_erode_and_dilate_move_the_edge_by_whole_pixels():
    mask = np.zeros((9, 9), dtype=bool)
    mask[2:7, 2:7] = True
    assert ps.erode(mask, 1).sum() == 9 and ps.erode(mask, 3).sum() == 0
    assert ps.dilate(mask, 1).sum() == 49
    assert ps.erode(np.ones((4, 4), dtype=bool), 1).sum() == 4  # the frame counts as off


def test_blobs_joins_diagonal_neighbours_only():
    mask = np.zeros((6, 6), dtype=bool)
    mask[0, 0] = mask[1, 1] = mask[4, 4] = True
    assert sorted(len(g) for g in ps.blobs(mask)) == [1, 2]


def test_groups_links_nearby_pixels_and_a_long_chain_is_a_streak():
    mask = np.zeros((50, 120), dtype=bool)
    mask[40, 5:110:8] = True  # a dotted line about 1 km long
    mask[2, 2] = True
    found = sorted(ps.groups(mask, 5), key=len)
    assert [len(g) for g in found] == [1, 14]
    assert ps.extent_m(found[1]) > ps.STREAK_M > ps.extent_m(found[0])


def test_check_vessel_needs_bright_water_pixels_that_were_dark_before():
    nir = np.full((30, 30), 80.0)
    darkest = np.full((30, 30), 70.0)
    water = np.ones((30, 30), dtype=bool)
    assert ps.check_vessel(15, 15, 0.0, nir, darkest, water, 230.0) == "cannot tell"
    nir[14:16, 16:19] = 900.0  # a hull beside the reported position
    assert ps.check_vessel(15, 15, 0.0, nir, darkest, water, 230.0) == "supported"
    assert ps.check_vessel(15, 15, 0.0, nir, nir.copy(), water, 230.0) == "cannot tell"
    assert ps.check_vessel(15, 15, 0.0, nir, darkest, ~water, 230.0) == "cannot tell"
    assert ps.check_vessel(15, 2, 0.0, nir, darkest, water, 230.0) == "cannot tell"


def test_explained_picks_the_nearest_vessel_within_reach():
    blob = np.array([[1000.0, 1000.0], [1010.0, 1000.0]])
    vessels = [(1400.0, 1000.0, 200.0), (1080.0, 1000.0, 0.0), (5000.0, 5000.0, 300.0)]
    assert ps.explained(blob, vessels) == 1
    assert ps.explained(blob, vessels[2:]) is None


def test_summarise_counts_both_directions():
    result = {
        "vessels": [
            {"verdict": "supported", "length_m": 120.0, "position_known": True},
            {"verdict": "cannot tell", "length_m": 9.0, "position_known": False},
            {"verdict": "supported", "length_m": None, "position_known": True},
        ],
        "objects": [
            {"vessel": "V-1", "extent_m": 130},
            {"vessel": None, "extent_m": 30},
            {"vessel": None, "extent_m": 90},
        ],
    }
    out = ps.summarise(result)
    assert (out["vessels_reporting"], out["vessels_supported"]) == (3, 2)
    assert (out["vessels_50m_plus"], out["vessels_50m_plus_supported"]) == (1, 1)
    assert (out["objects_with_ais"], out["objects_without_ais"]) == (1, 2)
    assert out["objects_without_ais_50m_plus"] == 1


def test_known_position_rejects_a_moving_vessel_with_one_distant_fix():
    assert ps.known_position(10.0, 400.0, True)
    assert ps.known_position(0.0, 800.0, False)
    assert ps.known_position(10.0, 5.0, False)
    assert not ps.known_position(10.0, 400.0, False)
    assert not ps.known_position(float("nan"), 400.0, False)


def test_queue_lists_unreported_objects_largest_first_with_a_crop_each():
    rgb = np.zeros((3, 60, 60), dtype=np.uint8)
    passes = [
        {
            "day": "2024-05-18",
            "pass_utc": "2024-05-18T10:35:00",
            "objects": [
                {
                    "vessel": None,
                    "pixels": 4,
                    "peak_nir": 900,
                    "extent_m": 30,
                    "lon": 10.1,
                    "lat": 56.1,
                    "row": 10,
                    "col": 10,
                },
                {
                    "vessel": "V-1",
                    "pixels": 50,
                    "peak_nir": 900,
                    "extent_m": 120,
                    "lon": 10.1,
                    "lat": 56.1,
                    "row": 20,
                    "col": 20,
                },
                {
                    "vessel": None,
                    "pixels": 9,
                    "peak_nir": 700,
                    "extent_m": 50,
                    "lon": 10.1,
                    "lat": 56.1,
                    "row": 2,
                    "col": 58,
                },
            ],
        }
    ]
    out = ps.queue(passes, {"2024-05-18": rgb})
    assert [q["pixels"] for q in out] == [9, 4] and [q["place"] for q in out] == [1, 2]
    assert all(q["image"].startswith("data:image/jpeg;base64,") for q in out)
    assert "vessel" not in out[0]


def test_regions_keep_the_same_rules_and_name_their_role():
    assert ps.REGIONS["aarhus"]["role"] == "development"
    assert ps.REGIONS["oslo"]["role"] == "held-out"
    assert all(len(r["scenes"]) == 4 for r in ps.REGIONS.values())
