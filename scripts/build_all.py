"""Rebuild every data input behind the demo pages, in dependency order.

    uv run scripts/build_all.py --list
    uv run scripts/build_all.py --dry-run
    uv run scripts/build_all.py
    uv run scripts/build_all.py --only survey --force

The manifest below is the single place that says which script produces which file.
A step is skipped, with the reason, when its script, an input file or a required
environment variable is missing. Steps whose outputs already exist are skipped unless
`--force` is given. `--strict` turns any skip into a failure, which is useful in CI.

Raw inputs are not downloaded here: the Danish AIS archives, the GFW boundary archive and
the private case MMSI file are large or access-controlled. `docs/pipeline.md` lists them
and the commands that fetch them. Everything that is produced from them is in this
manifest.
"""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Days shown on the lead desk, in the order the page uses them.
PAGE_DAYS = (
    "2024-06-24",
    "2024-05-19",
    "2024-09-16",
    "2024-10-15",
    "2024-07-30",
    "2024-08-06",
    "2024-03-20",
)
# The first day also feeds the chance table, so it needs every look-back.
CHANCE_DAY = "2024-05-19"
LOOKBACKS = (2, 4, 6, 12)
# The registered endpoint and planted-slick follow-up.
FOLLOW_UP_DAYS = ("2024-09-16", "2024-10-15", "2024-07-30", "2024-08-06", "2024-03-20")
# Days whose AIS cache the port modules read.
PORT_DAYS = ("2024-05-18", "2024-07-30", "2024-08-06", "2024-10-15")


@dataclass(frozen=True)
class Step:
    """One script invocation and the files it needs and writes."""

    name: str
    script: str
    args: tuple[str, ...] = ()
    needs: tuple[str, ...] = ()
    outputs: tuple[str, ...] = ()
    env: tuple[str, ...] = ()
    always: bool = False
    runner: tuple[str, ...] = ("python",)
    note: str = ""

    def command(self) -> list[str]:
        runner = [sys.executable if part == "python" else part for part in self.runner]
        return [*runner, str(ROOT / self.script), *self.args]

    def missing(self) -> list[str]:
        """Inputs that are not on disk, including a missing script."""
        absent = []
        if not (ROOT / self.script).exists():
            absent.append(self.script)
        for pattern in self.needs:
            if not any(ROOT.glob(pattern)):
                absent.append(pattern)
        absent.extend(f"env:{name}" for name in self.env if not os.getenv(name))
        return absent

    def up_to_date(self) -> bool:
        return bool(self.outputs) and all(any(ROOT.glob(p)) for p in self.outputs)


def survey_steps() -> list[Step]:
    steps = []
    for date in PAGE_DAYS:
        hours = LOOKBACKS if date == CHANCE_DAY else (12,)
        for lookback in hours:
            previous = _previous_day(date)
            steps.append(
                Step(
                    name=f"survey-{date}-{lookback}h",
                    script="scripts/slick_survey.py",
                    args=("--date", date, "--lookback-hours", str(lookback)),
                    needs=(
                        f"data/ais/aisdk-{date}.zip",
                        f"data/ais/aisdk-{previous}.zip",
                    ),
                    outputs=(f"data/slicks/survey-{date}-{lookback}h.json",),
                    note="SkyTruth detections plus drifted AIS and shifted controls",
                )
            )
    return steps


def _previous_day(date: str) -> str:
    from datetime import date as date_type
    from datetime import timedelta

    return (date_type.fromisoformat(date) - timedelta(days=1)).isoformat()


def data_steps() -> list[Step]:
    """Every non-survey data step, in dependency order."""
    surveys = tuple(f"data/slicks/survey-{d}-12h.json" for d in PAGE_DAYS)
    follow = tuple(f"data/slicks/survey-{d}-12h.json" for d in FOLLOW_UP_DAYS)
    port_cache = tuple(f"data/slicks/ais-{d}.npz" for d in PORT_DAYS)
    return [
        Step(
            name="slick-lead-3357603",
            script="scripts/slick_leads.py",
            args=("--slick", "3357603"),
            needs=("data/ais/aisdk-2024-05-19.zip", "data/ais/aisdk-2024-05-18.zip"),
            outputs=("data/slicks/3357603/leads.json", "data/slicks/3357603/map.png"),
            note="one worked slick-to-ship lead with a map",
        ),
        Step(
            name="slick-pool-all7",
            script="scripts/slick_pool.py",
            args=(*surveys, "--tag", "all7"),
            needs=surveys,
            outputs=("data/slicks/pooled-all7.json",),
            note="pooled coverage and the paired control gap",
        ),
        Step(
            name="slick-endpoint-new5",
            script="scripts/slick_endpoint.py",
            args=(*FOLLOW_UP_DAYS, "--tag", "new5"),
            needs=follow,
            outputs=("data/slicks/endpoint-new5.json",),
            note="registered endpoint rule on the five follow-up days",
        ),
        Step(
            name="slick-likelihood-seed1",
            script="scripts/slick_likelihood.py",
            args=("planted", *FOLLOW_UP_DAYS, "--seed", "1", "--scenes", "3"),
            needs=follow,
            outputs=tuple(f"data/slicks/lik-planted-seed1-{d}.json" for d in FOLLOW_UP_DAYS),
            note="SIMULATED planted slicks; the desk labels this module as an exercise",
        ),
        Step(
            name="slick-cases",
            script="scripts/slick_case.py",
            args=("--no-drift",),
            outputs=("data/slicks/cases-summary-nodrift.json",),
            note="blind replay of analyst-labelled slicks; fetches Norwegian AIS",
        ),
        Step(
            name="slick-cases-us",
            script="scripts/slick_case.py",
            args=("--us", "--no-drift"),
            outputs=("data/slicks/cases-summary-us-nodrift.json",),
            note="blind replay in US waters; fetches NOAA AIS",
        ),
        Step(
            name="port-call",
            script="scripts/port_call.py",
            needs=port_cache,
            outputs=("data/portcall/card.json",),
            note="one berth, four passes",
        ),
        Step(
            name="port-sweep-aarhus",
            script="scripts/port_sweep.py",
            needs=port_cache,
            outputs=("data/portcall/sweep.json",),
            note="development region; writes overlays and the inspection queue",
        ),
        Step(
            name="port-sweep-oslo",
            script="scripts/port_sweep.py",
            args=("oslo",),
            outputs=("data/portcall/sweep-oslo.json",),
            note="held-out second port; fetches Norwegian AIS",
        ),
        Step(
            name="gfw-cases",
            script="scripts/gfw_cases.py",
            needs=("data/gfw/cases-private.json",),
            outputs=("data/gfw/cases.json",),
            env=("GFW_API_TOKEN",),
            note="adjudicated fishing cases; needs the private MMSI file and a GFW token",
        ),
        Step(
            name="gfw-zone-2021",
            script="scripts/gfw_zone_events.py",
            args=("--year", "2021"),
            needs=("data/gfw-study/galapagos_mpa_boundaries.csv.zip",),
            outputs=("data/gfw/zone-events-2021.json",),
            env=("GFW_API_TOKEN",),
            note="record-level events around the archived Galapagos zone",
        ),
        Step(
            name="turow-pair",
            script="scripts/s2_pair.py",
            args=("14.89,50.90,14.94,50.94", "2021-07-24", "2024-07-21", "--name", "turow"),
            outputs=(
                "data/pairs/turow/meta.json",
                "data/pairs/turow/before.tif",
                "data/pairs/turow/after.tif",
            ),
            note="same-tile Sentinel-2 pair, no login",
        ),
        Step(
            name="turow-ndvi",
            script="scripts/s2_ndvi.py",
            args=("data/pairs/turow",),
            needs=("data/pairs/turow/meta.json",),
            outputs=(
                "data/pairs/turow/before_ndvi.tif",
                "data/pairs/turow/after_ndvi.tif",
            ),
        ),
        Step(
            name="turow-triage",
            script="scripts/border_triage.py",
            args=(
                "data/pairs/turow/before_ndvi.tif",
                "data/pairs/turow/after_ndvi.tif",
                "--source",
                "sentinel-2",
                "--before-date",
                "2021-07-24",
                "--after-date",
                "2024-07-21",
                "--resolution",
                "10",
                "--threshold",
                "0.30",
                "--min-pixels",
                "12",
                "--output",
                "data/pairs/turow/leads.json",
            ),
            needs=("data/pairs/turow/before_ndvi.tif", "data/pairs/turow/after_ndvi.tif"),
            outputs=("data/pairs/turow/leads.json",),
            note="analyst queue, not a finding",
        ),
        Step(
            name="drift-kerch-ensemble",
            script="scripts/drift_replay.py",
            args=("--case", "kerch2024", "--ensemble", "--hours", "192"),
            outputs=("data/drift/kerch2024/ensemble.json",),
        ),
        Step(
            name="drift-kerch-observed",
            script="scripts/drift_observed.py",
            args=("--case", "kerch2024"),
            outputs=("data/drift/kerch2024/observed.json",),
        ),
        Step(
            name="drift-kerch-map",
            script="scripts/drift_map.py",
            args=("--case", "kerch2024"),
            needs=("data/drift/kerch2024/ensemble.json",),
            outputs=("data/drift/kerch2024/demo.html",),
        ),
        Step(
            name="drift-benchmark",
            script="scripts/drift_benchmark.py",
            outputs=("data/drift/drifters/benchmark.json",),
            note="held-out NOAA drifter check; optional for the demo",
        ),
        Step(
            name="galapagos-review",
            script="scripts/mpa_grid_review.py",
            args=("data/gfw-study", "--figure", "docs/assets/galapagos-boundary-review.png"),
            needs=("data/gfw-study/raster_5th_degree.feather",),
            outputs=("docs/assets/galapagos-boundary-review.png",),
            runner=("uv", "run", "--with", "pyarrow"),
            note="needs pyarrow; the checked-in figure is enough for the demo",
        ),
    ]


def app_steps() -> list[Step]:
    return [
        Step(
            name="build-desk",
            script="scripts/build_desk.py",
            needs=tuple(f"data/slicks/survey-{date}-12h.json" for date in PAGE_DAYS),
            always=True,
            note="writes app/index.html, app/other.html, app/kerch.html and app/atlas.html",
        ),
        Step(
            name="atlas-offline",
            script="scripts/atlas_offline.py",
            needs=("app/atlas.html",),
            always=True,
            note="writes app/atlas-offline/atlas.html with bundled tiles",
        ),
    ]


def steps() -> list[Step]:
    return [*survey_steps(), *data_steps(), *app_steps()]


def selected(all_steps: list[Step], only: list[str], skip: list[str]) -> list[Step]:
    def matches(step: Step, tokens: list[str]) -> bool:
        return any(token in step.name for token in tokens)

    return [
        step
        for step in all_steps
        if (not only or matches(step, only)) and not (skip and matches(step, skip))
    ]


def status(step: Step) -> tuple[str, str]:
    missing = step.missing()
    if missing:
        return "SKIP", "missing " + ", ".join(missing)
    if step.up_to_date():
        return "OK", "outputs exist"
    return "RUN", ""


def list_steps(all_steps: list[Step]) -> int:
    width = max(len(step.name) for step in all_steps)
    for step in all_steps:
        state, reason = status(step)
        print(f"{state:4}  {step.name:<{width}}  {reason}")
        if step.note:
            print(f"      {step.note}")
    return 0


def run_steps(all_steps: list[Step], args: argparse.Namespace) -> int:
    ran = skipped = failed = 0
    strict_skip = False
    for step in all_steps:
        if (failed or (args.strict and strict_skip)) and step.name in {
            "build-desk",
            "atlas-offline",
        }:
            print(f"skip  {step.name}: an earlier stage failed or lacked a required input")
            skipped += 1
            continue
        state, reason = status(step)
        if state == "SKIP":
            print(f"skip  {step.name}: {reason}")
            skipped += 1
            strict_skip = strict_skip or bool(step.missing())
            continue
        if state == "OK" and not args.force:
            print(f"skip  {step.name}: outputs exist (use --force to rerun)")
            skipped += 1
            continue

        command = step.command()
        print(f"\n== {step.name} ==")
        print("$ " + shlex.join(command))
        if args.dry_run:
            ran += 1
            continue
        try:
            subprocess.run(command, cwd=ROOT, check=True, timeout=args.timeout)
        except subprocess.TimeoutExpired:
            print(f"FAIL  {step.name}: timed out after {args.timeout}s")
            failed += 1
            if not args.keep_going:
                break
        except subprocess.CalledProcessError as error:
            print(f"FAIL  {step.name}: exit {error.returncode}")
            failed += 1
            if not args.keep_going:
                break
        else:
            ran += 1
            print(f"done  {step.name}")

    print(f"\n{ran} ran, {skipped} skipped, {failed} failed")
    if failed:
        return 1
    if args.strict and strict_skip:
        print("strict: a step was skipped because an input is missing")
        return 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--list", action="store_true", help="show every step and its state")
    parser.add_argument("--dry-run", action="store_true", help="print commands, run nothing")
    parser.add_argument("--only", action="append", default=[], help="run steps matching a name")
    parser.add_argument("--skip", action="append", default=[], help="skip steps matching a name")
    parser.add_argument("--force", action="store_true", help="rerun even when outputs exist")
    parser.add_argument("--keep-going", action="store_true", help="continue after a failure")
    parser.add_argument("--strict", action="store_true", help="fail when an input is missing")
    parser.add_argument("--timeout", type=int, default=3600, help="seconds per step")
    args = parser.parse_args()

    env_file = ROOT / ".env"
    if env_file.exists():
        from dotenv import load_dotenv

        load_dotenv(env_file)

    all_steps = selected(steps(), args.only, args.skip)
    if not all_steps:
        parser.error("no step matches --only/--skip")
    if args.list:
        raise SystemExit(list_steps(all_steps))
    raise SystemExit(run_steps(all_steps, args))


if __name__ == "__main__":
    main()
