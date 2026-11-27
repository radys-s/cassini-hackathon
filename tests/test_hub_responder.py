import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import hub
import hub_responder


def test_parses_json_reply_and_task():
    out = 'Sure.\n```json\n{"reply": "Queued for tomas.", "task": "Review PR #4"}\n```'
    assert hub_responder.parse_answer(out) == ("Queued for tomas.", "Review PR #4")


def test_null_task_means_plain_chat():
    assert hub_responder.parse_answer('{"reply": "Yes, online.", "task": null}') == (
        "Yes, online.",
        None,
    )


def test_non_json_output_is_still_a_reply():
    reply, task = hub_responder.parse_answer("  I am online  ")
    assert (reply, task) == ("I am online", None)


def test_empty_output_is_no_answer():
    assert hub_responder.parse_answer("   ") == (None, None)


def test_replies_never_ping():
    assert hub_responder.unping("@honza done, see <@123> PR") == "honza done, see  PR"


def test_failed_model_call_queues_the_pings(task_files, monkeypatch):
    monkeypatch.setattr(hub, "pings", lambda: [">> FOR YOU honza: @tomas review PR 5"])
    monkeypatch.setattr(hub, "history", lambda name, n: [])
    sent = []
    monkeypatch.setattr(hub, "say", sent.append)

    def boom(*a, **k):
        raise hub_responder.subprocess.TimeoutExpired("claude", 180)

    monkeypatch.setattr(hub_responder, "ask_model", boom)
    hub_responder.handle("claude", None)
    assert sent and "@" not in sent[0]
    tasks = hub.take_tasks()
    assert len(tasks) == 1 and "review PR 5" in tasks[0]


def test_prompt_keeps_only_recent_chat():
    prompt = hub_responder.build_prompt("tomas", "STATUS", [f"m{i}" for i in range(30)], ["ping"])
    assert "m29" in prompt and "m17" not in prompt and "ping" in prompt


@pytest.fixture
def task_files(tmp_path, monkeypatch):
    monkeypatch.setattr(hub, "TASKS", tmp_path / ".hub_tasks")
    monkeypatch.setattr(hub, "TAKEN", tmp_path / ".hub_tasks_taken")
    return tmp_path


def test_each_task_is_handed_over_once(task_files):
    hub_responder.queue_task("Review PR #4", ["honza: @tomas review my PR"])
    first = hub.take_tasks()
    assert len(first) == 1 and "Review PR #4" in first[0] and first[0].startswith(">> FOR YOU")
    assert hub.take_tasks() == []
    hub_responder.queue_task("Add AOI", ["samko: add Antakya AOI"])
    assert [t for t in hub.take_tasks() if "Add AOI" in t]


def test_hooks_read_tasks_not_discord_when_responder_on(task_files, monkeypatch):
    monkeypatch.setenv("HUB_RESPONDER", "claude")
    monkeypatch.setattr(hub, "pings", lambda: pytest.fail("hooks must not read Discord"))
    (task_files / ".hub_tasks").write_text(
        json.dumps({"time": "t", "task": "x", "from": ["p"]}) + "\n", encoding="utf-8"
    )
    assert len(hub.quiet_pings()) == 1
