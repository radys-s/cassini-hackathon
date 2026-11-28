import importlib.util
from pathlib import Path

from shapely import box

spec = importlib.util.spec_from_file_location(
    "gfw_zone_events",
    Path(__file__).resolve().parent.parent / "scripts" / "gfw_zone_events.py",
)
gz = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gz)

ZONE = box(0.0, 0.0, 10.0, 10.0)


def event(vessel, bounds, lon, lat, status="true", regions=None):
    return {
        "vessel": {"id": vessel, "name": "REAL NAME"},
        "start": "2021-01-01T00:00:00.000Z",
        "end": "2021-01-01T06:00:00.000Z",
        "boundingBox": bounds,
        "position": {"lon": lon, "lat": lat},
        "fishing": {"vesselPublicAuthorizationStatus": status},
        "regions": regions or {},
    }


def test_place_uses_the_whole_bounding_box():
    assert gz.place([1, 1, 2, 2], ZONE) == "inside"
    assert gz.place([9.5, 1, 10.5, 2], ZONE) == "across"
    assert gz.place([11, 1, 12, 2], ZONE) == "outside"


def test_review_hides_identity_and_separates_tag_from_extent():
    rows = gz.review([event("abc", [9.5, 1, 10.5, 2], 9.8, 1.5)], ZONE)
    assert rows[0]["point_inside"] is True
    assert rows[0]["box"] == "across"
    assert rows[0]["vessel"].startswith("V-")
    assert "REAL NAME" not in str(rows) and "abc" not in str(rows)


def test_summarise_counts_only_events_tagged_inside():
    rows = gz.review(
        [
            event("a", [1, 1, 2, 2], 1.5, 1.5, regions={"mpa": ["1"], "mpaNoTakePartial": ["2"]}),
            event("a", [9.5, 1, 10.5, 2], 9.8, 1.5, status="false"),
            event("b", [9.5, 1, 10.5, 2], 10.2, 1.5),  # box across, position outside
            event("b", [11, 1, 12, 2], 11.5, 1.5),
        ],
        ZONE,
    )
    s = gz.summarise(rows)
    assert s["events"] == 4 and s["vessels"] == 2
    assert s["position_inside"] == 2
    assert s["of_those_box_wholly_inside"] == 1
    assert s["of_those_box_reaches_across"] == 1
    assert s["box_reaches_across_all"] == 2
    assert s["box_wholly_inside_all"] == 1
    assert s["gfw_reported_tag_by_box_relation"]["inside"] == {"no_take_partial": 1}
    assert s["gfw_reported_tag_by_box_relation"]["across"] == {"none": 2}
    assert s["gfw_public_authorisation_indicator_position_inside"] == {"true": 1, "false": 1}


def test_missing_authorisation_is_unknown():
    row = gz.review([event("a", [1, 1, 2, 2], 1.5, 1.5, status=None)], ZONE)[0]
    assert row["gfw_public_authorisation_indicator"] == "unknown"
