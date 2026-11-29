import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "slick_drift_score", Path(__file__).resolve().parent.parent / "scripts" / "slick_drift_score.py"
)
ds = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ds)


def test_place_counts_only_ships_that_score_higher():
    scores = {"a": 3.0, "b": 2.0, "c": 2.0, "d": 0.0}
    assert ds.place(scores, "a") == 1
    assert ds.place(scores, "b") == 2  # a tie shares the better place
    assert ds.place(scores, "d") is None  # no score means not ranked
    assert ds.place(scores, "missing") is None


def test_combine_gives_mean_best_and_one_scenario_for_the_whole_slick():
    calm = {"a": 1.0, "b": 0.5}
    windy = {"a": 0.0, "b": 2.0, "c": 0.4}
    out = ds.combine([calm, windy])
    assert out["mean"] == {"a": 0.5, "b": 1.25, "c": 0.2}
    assert out["best"] == {"a": 1.0, "b": 2.0, "c": 0.4}
    assert out["per_slick"] == windy  # the scenario whose best ship fits best
