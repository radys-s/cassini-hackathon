import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "build_all", Path(__file__).resolve().parent.parent / "scripts" / "build_all.py"
)
ba = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ba  # dataclasses look their module up while it is being built
spec.loader.exec_module(ba)


def step(**kwargs):
    base = {"name": "test", "script": "scripts/nothing.py"}
    return ba.Step(**{**base, **kwargs})


def test_previous_day_crosses_month_and_year():
    assert ba._previous_day("2024-03-01") == "2024-02-29"
    assert ba._previous_day("2025-01-01") == "2024-12-31"


def test_missing_reports_absent_inputs_env_and_script(tmp_path, monkeypatch):
    monkeypatch.setattr(ba, "ROOT", tmp_path)
    monkeypatch.delenv("GFW_API_TOKEN", raising=False)
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "ais-2024-05-19.zip").write_text("x")
    s = step(
        needs=("data/ais-2024-05-*.zip", "data/ais-2024-06-01.zip"),
        env=("GFW_API_TOKEN",),
    )
    assert s.missing() == ["scripts/nothing.py", "data/ais-2024-06-01.zip", "env:GFW_API_TOKEN"]

    monkeypatch.setenv("GFW_API_TOKEN", "secret")
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "nothing.py").write_text("")
    (tmp_path / "data" / "ais-2024-06-01.zip").write_text("x")
    assert s.missing() == []


def test_up_to_date_requires_every_output(tmp_path, monkeypatch):
    monkeypatch.setattr(ba, "ROOT", tmp_path)
    (tmp_path / "data").mkdir()
    s = step(outputs=("data/a.json", "data/b.json"))
    assert not s.up_to_date()
    (tmp_path / "data" / "a.json").write_text("{}")
    assert not s.up_to_date()
    (tmp_path / "data" / "b.json").write_text("{}")
    assert s.up_to_date()
    assert not step(outputs=()).up_to_date()


def test_status_prefers_skip_then_ok_then_run(tmp_path, monkeypatch):
    monkeypatch.setattr(ba, "ROOT", tmp_path)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "nothing.py").write_text("")
    s = step(outputs=("data/out.json",))
    assert ba.status(s)[0] == "RUN"
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "out.json").write_text("{}")
    assert ba.status(s)[0] == "OK"
    s = step(needs=("data/missing.zip",), outputs=("data/out.json",))
    state, reason = ba.status(s)
    assert state == "SKIP" and "data/missing.zip" in reason


def test_selected_filters_by_name_substring():
    steps = [step(name="survey-a"), step(name="survey-b"), step(name="build-desk")]
    assert [s.name for s in ba.selected(steps, ["survey"], [])] == ["survey-a", "survey-b"]
    assert [s.name for s in ba.selected(steps, [], ["survey-b"])] == ["survey-a", "build-desk"]
    assert [s.name for s in ba.selected(steps, ["survey"], ["survey-a"])] == ["survey-b"]
    assert ba.selected(steps, ["nope"], []) == []


def test_command_uses_the_current_interpreter_and_repo_path():
    s = step(script="scripts/x.py", args=("--date", "2024-05-19"))
    command = s.command()
    assert command[0] == ba.sys.executable
    assert command[1] == str(ba.ROOT / "scripts" / "x.py")
    assert command[2:] == ["--date", "2024-05-19"]
    custom = step(script="scripts/y.py", runner=("uv", "run", "--with", "pyarrow"))
    assert custom.command()[:4] == ["uv", "run", "--with", "pyarrow"]


def test_manifest_scripts_exist_and_outputs_are_declared():
    for s in ba.steps():
        assert (ba.ROOT / s.script).exists(), s.script
        if not s.always:
            assert s.outputs, s.name


def test_manifest_runs_producers_before_consumers():
    names = [s.name for s in ba.steps()]
    assert names.count("survey-2024-05-19-12h") == 1
    assert names.index("survey-2024-05-19-12h") < names.index("slick-pool-all7")
    assert names.index("port-sweep-aarhus") < names.index("build-desk")
    assert names[-2:] == ["build-desk", "atlas-offline"]


def test_survey_day_that_feeds_the_chance_table_has_every_lookback():
    names = [s.name for s in ba.survey_steps()]
    for hours in ba.LOOKBACKS:
        assert f"survey-{ba.CHANCE_DAY}-{hours}h" in names
    assert not any(n.startswith("survey-2024-06-24-2h") for n in names)


def test_desk_preflight_requires_every_displayed_survey(tmp_path, monkeypatch):
    monkeypatch.setattr(ba, "ROOT", tmp_path)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/build_desk.py").touch()
    folder = tmp_path / "data/slicks"
    folder.mkdir(parents=True)
    for date in ba.PAGE_DAYS[:-1]:
        (folder / f"survey-{date}-12h.json").touch()
    desk = ba.app_steps()[0]
    assert desk.missing() == [f"data/slicks/survey-{ba.PAGE_DAYS[-1]}-12h.json"]


def test_keep_going_does_not_package_after_a_failed_stage(tmp_path, monkeypatch):
    from argparse import Namespace
    from subprocess import CalledProcessError

    monkeypatch.setattr(ba, "ROOT", tmp_path)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/nothing.py").touch()
    calls = []

    def run(command, **kwargs):
        calls.append(command[-1])
        if command[-1] == "failure":
            raise CalledProcessError(1, command)

    monkeypatch.setattr(ba.subprocess, "run", run)
    steps = [
        step(name=name, args=(name,))
        for name in ("failure", "diagnostic", "build-desk", "atlas-offline")
    ]
    args = Namespace(force=False, dry_run=False, timeout=10, keep_going=True, strict=False)
    assert ba.run_steps(steps, args) == 1
    assert calls == ["failure", "diagnostic"]
