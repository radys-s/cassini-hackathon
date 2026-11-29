import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "build_desk", Path(__file__).resolve().parent.parent / "scripts" / "build_desk.py"
)
bd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bd)


def survey(date, rows):
    return {
        "date": date,
        "lookback_hours": 12.0,
        "strong_match_level": 0.8,
        "rows": [
            {
                "id": i,
                "time": f"{date}T05:00:00",
                "length_km": 5.0,
                "machine_confidence": 0.5,
                "vessels_nearby": 10,
                "best_with_drift": best,
                "controls_with_drift": controls,
            }
            for i, (best, controls) in enumerate(rows)
        ],
    }


def test_survey_days_counts_strong_matches_from_rows(tmp_path):
    rows = [(1.0, [0.81, 0.2]), (0.79, [0.8]), (0.8, [])]
    (tmp_path / "survey-2024-06-24-12h.json").write_text(json.dumps(survey("2024-06-24", rows)))
    (tmp_path / "survey-2024-05-19-12h.json").write_text(json.dumps(survey("2024-05-19", rows)))
    (tmp_path / "survey-2024-05-19-6h.json").write_text(json.dumps(survey("2024-05-19", rows)))

    days = bd.survey_days(tmp_path, only=None)

    assert [d["date"] for d in days] == ["2024-06-24", "2024-05-19"]  # newest first, 12 h only
    assert days[0]["blind"] and not days[1]["blind"]
    assert days[0]["slicks"] == 3
    assert days[0]["real_strong"] == 2  # the threshold itself counts as strong
    assert days[0]["controls"] == 3
    assert days[0]["controls_strong"] == 2


def test_survey_days_is_empty_without_files(tmp_path):
    assert bd.survey_days(tmp_path) == []


def test_survey_days_shows_only_listed_days_in_order(tmp_path):
    for date in ("2024-05-19", "2024-06-24", "2024-09-16"):
        (tmp_path / f"survey-{date}-12h.json").write_text(json.dumps(survey(date, [(1.0, [])])))

    days = bd.survey_days(tmp_path, only=("2024-06-24", "2024-05-19", "2024-01-01"))

    assert [d["date"] for d in days] == ["2024-06-24", "2024-05-19"]


def _track(lat: float, lon0: float = 5.0) -> list:
    return [[lon0 + 0.02 * i, lat] for i in range(20)]


def test_with_drift_pairs_by_shape_not_by_letter():
    ships = [{"label": "A", "track": _track(60.0)}, {"label": "B", "track": _track(60.5)}]
    drifted = [{"label": "A", "track": _track(60.51)}, {"label": "B", "track": _track(60.01)}]
    out = bd.with_drift(ships, drifted)
    assert out[0]["drift"] == drifted[1]["track"]
    assert out[1]["drift"] == drifted[0]["track"]


def test_with_drift_refuses_an_ambiguous_pair():
    ships = [{"label": "A", "track": _track(60.0)}, {"label": "B", "track": _track(60.004)}]
    out = bd.with_drift(ships, [{"label": "A", "track": _track(60.002)}])
    assert all("drift" not in s for s in out)


def test_with_variants_joins_by_key_after_pairing_the_sailed_tracks(tmp_path, monkeypatch):
    monkeypatch.setattr(bd, "ROOT", tmp_path)
    folder = tmp_path / "data" / "slicks" / "drift-variants"
    folder.mkdir(parents=True)

    def ships(shift):  # the other run lists the two ships in the opposite order
        return [
            {"key": "A", "track": _track(60.5 + shift)},
            {"key": "B", "track": _track(60.0 + shift)},
        ]

    variants = {
        "none": {"ships": ships(0.0), "mean_gap_km": 0.9, "reference_rank": 1},
        "current": {"ships": ships(0.01), "mean_gap_km": 0.4, "reference_rank": 1},
        "wind1": {"ships": ships(0.02), "mean_gap_km": 0.3, "reference_rank": 1},
        "wind4": {"ships": ships(0.05), "mean_gap_km": 0.8, "reference_rank": 2},
    }
    (folder / "case-7.json").write_text(json.dumps({"variants": variants}))
    types = tmp_path / "data" / "slicks" / "ship-types"
    types.mkdir()
    second = tmp_path / "data" / "slicks" / "fit2"
    second.mkdir()
    scored = {"key": "B", "fit_sailed": 2.0, "fit_drift": 1.5, "type_weight": 0.1, "fit_v2": 0.15}
    (second / "case-7.json").write_text(json.dumps({"drift": True, "ships": [scored]}))
    timed = tmp_path / "data" / "slicks" / "timeline"
    timed.mkdir()
    moving = [{"key": "B", "p": [[5.0, 60.0], None]}, {"key": None, "p": [None, [5.1, 60.1]]}]
    doc = {"step_min": 10, "from_min": -720, "after_h": 3.0, "ships": moving}
    (timed / "case-7.json").write_text(json.dumps(doc))
    declared = {"B": {"label": "Sailing boat", "length_m": 12, "unlikely": True}}
    (types / "case-7.json").write_text(json.dumps({"ships": declared}))
    case = {
        "id": 7,
        "ships": [{"label": "A", "track": _track(60.0)}, {"label": "B", "track": _track(60.5)}],
    }
    out = bd.with_variants(case)
    assert out["ships"][0]["drift"] == _track(60.01)
    assert [w["pct"] for w in out["ships"][0]["wind"]] == [1, 4]
    assert out["ships"][1]["wind"][1]["track"] == _track(60.55)
    assert out["variants"]["wind"] == {
        "gap_km": "0.3 to 0.8",
        "reference_rank": "1 to 2",
        "top_keys": [],
    }
    assert out["variants"]["current"]["gap_km"] == "0.4"
    assert out["forcing"] == "smoc"
    # displayed ship 0 is the file's ship B; ship 1 has no declared type
    assert (out["ships"][0]["kind"], out["ships"][0]["unlikely"]) == ("Sailing boat", True)
    assert "kind" not in out["ships"][1]
    # the timed ship with key B is displayed ship A; the unkeyed one has no letter
    assert [m["label"] for m in out["timeline"]["ships"]] == ["A", None]
    assert out["timeline"]["after_h"] == 3.0
    # fit v2 follows the same key; the back-traced slick is no longer on the page
    assert out["ships"][0]["fit2"] == {"v2": 0.15, "drift": 1.5, "weight": 0.1}
    assert "fit2" not in out["ships"][1] and out["fit2_drift"] is True
    assert "back" not in out and "meet" not in out["ships"][0]


def test_with_variants_leaves_a_case_without_a_file_alone(tmp_path, monkeypatch):
    monkeypatch.setattr(bd, "ROOT", tmp_path)
    case = {"id": 8, "ships": []}
    assert bd.with_variants(case) is case
