import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "hub", Path(__file__).resolve().parent.parent / "scripts" / "hub.py"
)
hub = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hub)

USERS = {"tomas": "11", "honza": "22", "lordkroko": "33"}


def test_name_becomes_a_real_ping():
    text, ids = hub.mentions("@Tomas the tile is ready", USERS, my_id="22")
    assert text == "<@11> the tile is ready"
    assert ids == ["11"]


def test_own_name_stays_plain_text():
    text, ids = hub.mentions("@honza is on it, @tomas", USERS, my_id="22")
    assert text == "@honza is on it, <@11>"
    assert ids == ["11"]


def test_unknown_name_is_not_sent():
    with pytest.raises(SystemExit) as e:
        hub.mentions("@nobody hello", USERS, my_id="22")
    assert "@nobody" in str(e.value)


def test_everyone_is_refused():
    with pytest.raises(SystemExit):
        hub.mentions("@everyone look", USERS, my_id="22")


def test_backticks_and_emails_are_left_alone():
    text = "run `@tomas` and mail a@b.cz"
    assert hub.mentions(text, USERS, my_id="22") == (text, [])


def test_line_marks_a_ping_for_this_bot():
    m = {
        "content": "<@22>  check\nthe AOI",
        "mentions": [{"id": "22", "username": "Herz1c_Claude"}],
        "author": {"username": "lordkroko"},
        "timestamp": "2026-11-27T19:39:00.000000+00:00",
        "attachments": [{}],
    }
    assert hub.line(m, my_id="22") == (
        ">> FOR YOU 11-27 19:39 lordkroko: @Herz1c_Claude check the AOI +1 file(s)"
    )
    assert not hub.line(m, my_id="11").startswith(">>")
