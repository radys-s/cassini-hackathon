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
