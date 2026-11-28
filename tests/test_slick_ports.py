"""Next port of call: which notified voyage is chosen for a ship."""

import importlib.util
import sys
from datetime import UTC, datetime
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "slick_ports.py"
spec = importlib.util.spec_from_file_location("slick_ports", SCRIPT)
ports = importlib.util.module_from_spec(spec)
sys.modules["slick_ports"] = ports
spec.loader.exec_module(ports)

IMAGE = datetime(2024, 10, 1, 17, 20, tzinfo=UTC)


def voyage(origin, destination, etd, eta):
    return {
        "origin": origin,
        "destination": destination,
        "etd": etd,
        "eta": eta,
        "shiptypenor": "Tanker",
        "length": 100,
        "mmsi": "257000000",
        "shipname": "SECRET",
    }


def test_voyage_under_way_at_the_image_time_wins():
    chosen = ports.pick(
        [
            voyage("C", "D", "2024-10-05T00:00:00+00:00", "2024-10-06T00:00:00+00:00"),
            voyage("A", "B", "2024-10-01T03:20:00+00:00", "2024-10-03T21:00:00+00:00"),
        ],
        IMAGE,
    )
    assert chosen["destination"] == "B" and chosen["status"] == "under way"


def test_otherwise_the_first_voyage_after_the_image():
    chosen = ports.pick(
        [
            voyage("A", "B", "2024-09-20T00:00:00+00:00", "2024-09-22T00:00:00+00:00"),
            voyage("E", "F", "2024-10-09T00:00:00+00:00", "2024-10-10T00:00:00+00:00"),
            voyage("C", "D", "2024-10-05T00:00:00+00:00", "2024-10-06T00:00:00+00:00"),
        ],
        IMAGE,
    )
    assert chosen["destination"] == "D" and chosen["status"] == "next voyage"


def test_no_voyage_after_the_image_gives_nothing():
    old = [voyage("A", "B", "2024-09-20T00:00:00+00:00", "2024-09-22T00:00:00+00:00")]
    assert ports.pick(old, IMAGE) is None
    assert ports.summary(None, IMAGE) is None


def test_summary_counts_hours_and_never_names_the_vessel():
    row = ports.summary(
        ports.pick(
            [voyage("A", "B", "2024-10-01T03:20:00+00:00", "2024-10-03T21:00:00+00:00")], IMAGE
        ),
        IMAGE,
    )
    assert row["hours_after_image"] == 52 and row["eta_utc"] == "2024-10-03 21:00"
    assert "SECRET" not in str(row) and "257000000" not in str(row)
