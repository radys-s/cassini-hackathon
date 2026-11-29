import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "slick_fit2", Path(__file__).resolve().parent.parent / "scripts" / "slick_fit2.py"
)
f2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f2)


def test_type_weight_downweights_only_small_private_boats():
    assert f2.type_weight({"kind": "sailing", "length_m": 40}) == 0.1
    assert f2.type_weight({"kind": "pleasure", "length_m": None}) == 0.1
    for kind in ("tanker", "cargo", "passenger", "fishing", "tug", "service", "fast", "other"):
        assert f2.type_weight({"kind": kind, "length_m": 90}) == 1.0
        assert f2.type_weight({"kind": kind, "length_m": None}) == 1.0


def test_type_weight_unknown_is_not_punished():
    assert f2.type_weight(None) == 1.0
    assert f2.type_weight({}) == 1.0
    assert f2.type_weight({"kind": None, "length_m": 120}) == 1.0


def test_type_weight_length_under_15_m_applies_to_any_kind():
    assert f2.type_weight({"kind": "fishing", "length_m": 14}) == 0.1
    assert f2.type_weight({"kind": None, "length_m": 9}) == 0.1
    assert f2.type_weight({"kind": "fishing", "length_m": 15}) == 1.0  # 15 m is not under 15 m
    assert f2.type_weight({"kind": "cargo", "length_m": 0}) == 1.0  # 0 means not declared


def test_weight_class_names_the_line_of_the_rule():
    assert f2.weight_class({"kind": "sailing", "length_m": None}) == "down"
    assert f2.weight_class({"kind": "tanker", "length_m": 180}) == "full"
    assert f2.weight_class(None) == "unknown"
    assert f2.weight_class({"kind": None, "length_m": 30}) == "unknown"


def test_mean_fit_counts_a_missing_scenario_as_zero():
    out = f2.mean_fit([{"a": 1.0, "b": 0.5}, {"b": 2.0, "c": 0.4}])
    assert out == pytest.approx({"a": 0.5, "b": 1.25, "c": 0.2})
    assert f2.mean_fit([]) == {}


def test_fit_v2_is_drift_fit_times_type_weight():
    drift = {"a": 4.0, "b": 3.0, "c": 2.0}
    types = {"a": {"kind": "sailing", "length_m": 12}, "b": {"kind": "tanker", "length_m": 180}}
    assert f2.fit_v2(drift, types) == pytest.approx({"a": 0.4, "b": 3.0, "c": 2.0})


def test_place_counts_only_ships_that_score_higher():
    scores = {"a": 3.0, "b": 2.0, "c": 2.0, "d": 0.0}
    assert f2.place(scores, "a") == 1
    assert f2.place(scores, "b") == 2
    assert f2.place(scores, "d") is None
    assert f2.place(scores, "missing") is None
    assert f2.place(scores, None) is None


def test_order_v2_sorts_keys_by_fit_and_keeps_sailed_order_on_ties():
    keys = {"a": "A", "b": "B", "c": "C", "d": "D"}
    v2 = {"a": 0.4, "b": 3.0, "c": 3.0, "x": 9.0}
    assert f2.order_v2(keys, v2) == ["B", "C", "A", "D"]


def test_top_keyed_is_false_when_an_unkeyed_ship_is_best():
    keys = {"a": "A", "b": "B"}
    assert f2.top_keyed(keys, {"a": 0.4, "b": 3.0, "x": 2.0}) is True
    assert f2.top_keyed(keys, {"a": 0.4, "b": 3.0, "x": 9.0}) is False
    assert f2.top_keyed(keys, {"a": 0.0}) is True  # nothing scores, nothing outranks


def test_keyed_rows_round_to_three_decimals():
    rows = f2.keyed_rows(
        {"a": "A", "b": "B"},
        {"a": 2.12345, "b": 1.0},
        {"a": 1.98765},
        {"a": {"kind": "pleasure", "length_m": 10}},
    )
    assert rows[0] == {
        "key": "A",
        "fit_sailed": 2.123,
        "fit_drift": 1.988,
        "type_weight": 0.1,
        "fit_v2": 0.199,
    }
    assert rows[1] == {
        "key": "B",
        "fit_sailed": 1.0,
        "fit_drift": 0.0,
        "type_weight": 1.0,
        "fit_v2": 0.0,
    }


def test_summarise_counts_reviewed_cases_with_the_reference_in_ais():
    def doc(case, group, in_ais, sailed, drift, v2, keyed=True, has_drift=True):
        return {
            "case": case,
            "group": group,
            "drift": has_drift,
            "top_v2_keyed": keyed,
            "reference_in_ais": in_ais,
            "reference_place_sailed": sailed,
            "reference_place_drift": drift,
            "reference_place_v2": v2,
            "weight_counts": {"down": 1, "full": 2, "unknown": 3},
        }

    docs = [
        doc(1, "case", True, 1, 1, 1),
        doc(2, "case", True, 4, 2, 1),
        doc(3, "case", True, 2, None, None, has_drift=False),
        doc(4, "case", False, None, None, None),
        {"case": 5, "group": "fresh", "drift": True, "top_v2_keyed": False, "weight_counts": {}},
    ]
    out = f2.summarise(docs)
    assert out["reviewed_with_reference_in_ais"] == 3
    assert out["as_sailed"] == {"first": 1, "top_three": 2, "no_score": 0}
    assert out["drift_only"] == {"first": 1, "top_three": 2, "no_score": 1}
    assert out["fit_v2"] == {"first": 2, "top_three": 2, "no_score": 1}
    assert out["with_drift_only"]["as_sailed"] == {"first": 1, "top_three": 1, "no_score": 0}
    assert [c["case"] for c in out["changed"]] == [2, 3]
    assert out["top_v2_not_keyed"] == 1
    assert out["cases_without_drift"] == [3]
    assert out["weight_counts_scoring_ships"] == {"down": 4, "full": 8, "unknown": 12}
