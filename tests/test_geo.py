import pytest

from cassini.geo import AOIS, parse_bbox


def test_named_aoi():
    assert parse_bbox("prague") == AOIS["prague"]


def test_numeric_bbox():
    assert parse_bbox("14.3, 50.0, 14.6, 50.15") == (14.3, 50.0, 14.6, 50.15)


@pytest.mark.parametrize("bad", ["14,50,14", "14.6,50,14.3,50.1", "14,95,15,96", "prag"])
def test_rejects_bad_bbox(bad):
    with pytest.raises(ValueError):
        parse_bbox(bad)
