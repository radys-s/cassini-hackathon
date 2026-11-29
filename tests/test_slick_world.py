import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "slick_world", Path(__file__).resolve().parent.parent / "scripts" / "slick_world.py"
)
sw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sw)


def test_priority_counts_the_three_signs():
    assert sw.priority(0.95, 21_000, 0.07) == 3
    assert sw.priority(0.95, 21_000, 0.4) == 2  # confident and long, but a blob
    assert sw.priority(0.5, 2_000, 0.05) == 1
    assert sw.priority(None, None, None) == 0  # missing values never add a sign
    assert [sw.tier(n) for n in (3, 2, 1, 0)] == ["high", "medium", "low", "low"]


def test_row_takes_the_centre_of_the_bounding_box():
    box = [[[-91.7, -0.6], [-91.7, -0.5], [-91.5, -0.5], [-91.5, -0.6], [-91.7, -0.6]]]
    props = {
        "machine_confidence": 0.952,
        "length": 21450.3,
        "area": 9_198_059.0,
        "polsby_popper": 0.07,
        "source_type_1_ids": [12],
    }
    feature = {"geometry": {"type": "Polygon", "coordinates": box}, "properties": props}
    assert sw.row(feature) == [-91.6, -0.55, "high", 21.5, 9.2, 0.95, True]
    assert sw.row({"geometry": None, "properties": props}) is None
