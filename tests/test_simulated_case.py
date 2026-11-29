import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from simulated_case import simulated_case


def test_case_is_flagged_and_identity_free():
    case = simulated_case()
    assert case["simulated"] is True
    assert case["label"] == "Simulated example"
    assert all(set(s) >= {"label", "track", "drift", "wind", "fit2"} for s in case["ships"])
    assert all(s["type"] == "simulated" for s in case["ships"])


def test_drift_changes_who_fits_best():
    case = simulated_case()
    sailed = max(case["ships"], key=lambda s: s["score"])
    drifted = max(case["ships"], key=lambda s: s["fit2"]["v2"])
    assert sailed["label"] == "A"
    assert drifted["label"] == case["culprit"] != "A"
    assert drifted["fit2"]["v2"] > 2 > sailed["fit2"]["v2"]


def test_same_on_every_build():
    assert simulated_case() == simulated_case()
