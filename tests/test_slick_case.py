import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "slick_case", Path(__file__).resolve().parent.parent / "scripts" / "slick_case.py"
)
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)


def test_to_tracks_groups_rows_by_vessel_sorts_them_and_drops_duplicates():
    rows = [
        [111, "2024-01-23T17:01:00", 4.2, 63.6, 0, 9.0],
        [111, "2024-01-23T17:00:00", 4.1, 63.5, 0, 8.0],
        [111, "2024-01-23T17:00:00", 4.1, 63.5, 0, 8.0],
        [222, "2024-01-23T17:00:30", 5.0, 64.0, 0, 0.0],
    ]
    tracks = sc.to_tracks(rows)
    assert set(tracks) == {"111", "222"}
    assert tracks["111"]["t"].size == 2 and tracks["111"]["t"][0] < tracks["111"]["t"][1]
    assert tracks["111"]["lat"][0] == 63.5 and tracks["111"]["lon"][0] == 4.1


def test_undrifted_leaves_the_track_where_the_ship_sailed():
    tracks = sc.to_tracks(
        [[111, f"2024-01-23T17:0{m}:00", 4.1 + 0.001 * m, 63.5, 0, 8.0] for m in range(6)]
    )
    prepared = sc.undrifted(tracks, tracks["111"]["t"][-1] + 600)
    assert (prepared[0]["drifted_lat"] == prepared[0]["track_lat"]).all()
    assert prepared[0]["age_s"].min() == 600


def test_summarise_counts_a_missing_or_unranked_named_vessel_as_a_miss():
    def case(rank, reach, in_ais=True, label="Vessel, coincident"):
        return {
            "skytruth_label": label,
            "vessels_in_fetch": reach,
            "vessels_within_reach": reach,
            "reported_in_ais": in_ais,
            "reported_rank_likelihood": rank,
            "reported_rank_coverage": rank,
            "coverage_strong": 0,
            "controls": [{"top": 0.0, "best_coverage": 0.0}, {"top": 0.4, "best_coverage": 0.9}],
        }

    out = sc.summarise([case(1, 20), case(2, 12), case(None, 5), case(None, 0, in_ais=False)])
    assert out["all"]["cases"] == 4 and out["all"]["with_any_open_ais"] == 3
    assert out["all"]["likelihood_top1"] == 1 and out["all"]["likelihood_top3"] == 2
    assert out["all"]["controls"] == 8 and out["all"]["controls_strong_coverage"] == 4
    assert out["crowded"]["cases"] == 2 and out["crowded"]["likelihood_top1"] == 1
