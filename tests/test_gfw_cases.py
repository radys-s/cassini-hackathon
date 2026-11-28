import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "gfw_cases", Path(__file__).resolve().parent.parent / "scripts" / "gfw_cases.py"
)
gc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gc)


def event(lat=50.0, lon=0.0, mpa=(), near=(), status="matching", name="SECRET NAME"):
    return {
        "start": "2024-04-01T05:36:00.000Z",
        "end": "2024-04-01T22:06:00.000Z",
        "position": {"lat": lat, "lon": lon},
        "regions": {"mpa": list(mpa), "eez12Nm": list(near), "mpaNoTake": []},
        "fishing": {"vesselPublicAuthorizationStatus": status},
        "vessel": {"id": "abc", "name": name, "ssvid": "123456789", "flag": "FRA"},
    }


def test_tagged_uses_the_one_tag_written_down_for_the_case():
    assert gc.tagged(event(mpa=["555"]), "mpa") and not gc.tagged(event(), "mpa")
    assert gc.tagged(event(near=["IRL"]), "eez12Nm") and not gc.tagged(event(mpa=["1"]), "eez12Nm")
    assert gc.tagged(event(status=gc.NOT_MATCHING), "authorisation")
    assert not gc.tagged(event(), "authorisation")


def test_dogger_closure_cells():
    assert gc.in_dogger_closure(54.2, 2.5) and gc.in_dogger_closure(55.0, 3.5)
    assert not gc.in_dogger_closure(54.2, 3.5) and not gc.in_dogger_closure(53.9, 2.0)
    assert gc.tagged(event(lat=54.7, lon=1.5), "closure cells")


def test_outcome_has_three_levels():
    assert gc.outcome([]) == "no events"
    assert gc.outcome([{"tagged": False}]) == "events, none tagged"
    assert gc.outcome([{"tagged": False}, {"tagged": True}]) == "tagged events"


def test_strip_drops_the_identity():
    row = gc.strip(event(mpa=["1", "2"]), "mpa")
    assert row["tagged"] and row["gfw_mpa"] == 2 and row["start"] == "2024-04-01T05:36"
    assert "SECRET" not in str(row) and "123456789" not in str(row)


def test_every_case_has_a_source_and_a_window():
    assert [c["key"] for c in gc.CASES] == list("ABCDEF")
    assert all(
        c["source"].startswith("https://") and c["window"][0] < c["window"][1] for c in gc.CASES
    )
    assert [c["seen_before"] for c in gc.CASES] == [False, False, False, False, True, True]
