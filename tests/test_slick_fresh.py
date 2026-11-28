import importlib.util
from pathlib import Path

from shapely.geometry import box

spec = importlib.util.spec_from_file_location(
    "slick_fresh", Path(__file__).resolve().parent.parent / "scripts" / "slick_fresh.py"
)
sf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sf)

MORNING = "2024-06-24T05:40:00"
EVENING = "2024-06-24T16:53:00"


def slick(id_, time, lon, lat):
    line = {"type": "LineString", "coordinates": [[lon, lat], [lon, lat + 0.03]]}
    return {
        "id": id_,
        "slick_timestamp": time,
        "centerlines": {"features": [{"geometry": line}]},
    }


def scenes(footprint):
    return [(sf.stamp(MORNING + "Z"), footprint), (sf.stamp(EVENING + "Z"), box(9, 54, 14, 59))]


def test_evening_slick_inside_the_morning_scene_with_nothing_nearby_is_dated():
    target = slick(1, EVENING, 11.0, 56.0)
    far_morning = slick(2, MORNING, 11.5, 56.0)  # about 31 km east
    label = sf.classify(target, [target, far_morning], scenes(box(10, 55, 12, 57)))
    assert label == "dated"


def test_morning_detection_within_10_km_means_seen_before():
    target = slick(1, EVENING, 11.0, 56.0)
    near_morning = slick(2, MORNING, 11.1, 56.0)  # about 6 km east
    label = sf.classify(target, [target, near_morning], scenes(box(10, 55, 12, 57)))
    assert label == "seen before"


def test_outside_the_morning_footprint_is_undated():
    target = slick(1, EVENING, 13.0, 56.0)
    assert sf.classify(target, [target], scenes(box(10, 55, 12, 57))) == "undated"


def test_morning_slicks_and_same_pass_neighbours_do_not_date_anything():
    morning = slick(1, MORNING, 11.0, 56.0)
    assert sf.classify(morning, [morning], scenes(box(10, 55, 12, 57))) == "undated"
    target = slick(2, EVENING, 11.0, 56.0)
    same_pass = slick(3, EVENING, 11.05, 56.0)  # a neighbour in the same image is not "before"
    assert sf.classify(target, [target, same_pass], scenes(box(10, 55, 12, 57))) == "dated"


def test_points_reads_multilinestrings():
    item = {
        "centerlines": {
            "features": [
                {
                    "geometry": {
                        "type": "MultiLineString",
                        "coordinates": [[[10, 56], [10, 56.1]], [[10.2, 56], [10.2, 56.1]]],
                    }
                }
            ]
        }
    }
    assert sf.points(item).shape == (4, 2)
