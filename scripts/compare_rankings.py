"""Compare ranking strategies on the blind slick cases.

    uv run scripts/compare_rankings.py
    uv run scripts/compare_rankings.py data/slicks --output data/slicks/ranking-comparison.json

Reads `case-<id>.json` (with drift) and `case-<id>-nodrift.json` written by
`scripts/slick_case.py`. For each case it records the rank of the reported vessel
under the likelihood model and the coverage model, then aggregates top-1, top-3 and
the median rank per strategy and per region. When `cases-summary*.json` are present
it also compares the with-drift and no-drift summaries.

Compare drift settings on the paired block only. Top-k counts use reviewed cases
as the denominator, including missing ranks as misses. Median and mean use ranked
cases only. The reference is the reported candidate, not verified attribution.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_cases(folder: Path, suffix: str) -> list[dict]:
    pattern = re.compile(rf"case-[0-9]+{re.escape(suffix)}\.json")
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(folder.glob("case-*.json"))
        if pattern.fullmatch(path.name)
    ]


def region(row: dict) -> str:
    return "US waters" if row.get("box", [0])[0] < -30 else "Norway"


def ranks(rows: list[dict], field: str) -> list[int]:
    out = []
    for row in rows:
        if row.get("vessels_within_reach", 0) <= 0:
            continue
        value = row.get(field)
        if value is None:
            continue
        out.append(int(value))
    return out


def aggregate(rows: list[dict], field: str) -> dict:
    values = ranks(rows, field)
    if not values:
        return {
            "cases": 0,
            "reviewed": len(rows),
            "top1": 0,
            "top3": 0,
            "median_rank": None,
            "mean_rank": None,
        }
    return {
        "cases": len(values),
        "reviewed": len(rows),
        "top1": sum(v <= 1 for v in values),
        "top3": sum(v <= 3 for v in values),
        "median_rank": statistics.median(values),
        "mean_rank": round(statistics.fmean(values), 2),
    }


def run(folder: Path) -> dict:
    with_drift = load_cases(folder, "")
    without_drift = load_cases(folder, "-nodrift")

    result: dict = {
        "folder": str(folder),
        "with_drift": {
            "cases": len(with_drift),
            "likelihood": aggregate(with_drift, "reported_rank_likelihood"),
            "coverage": aggregate(with_drift, "reported_rank_coverage"),
            "by_region": {},
        },
        "without_drift": {
            "cases": len(without_drift),
            "likelihood": aggregate(without_drift, "reported_rank_likelihood"),
            "coverage": aggregate(without_drift, "reported_rank_coverage"),
            "by_region": {},
        },
    }

    for label, rows in (("with_drift", with_drift), ("without_drift", without_drift)):
        for name in sorted({region(r) for r in rows}):
            part = [r for r in rows if region(r) == name]
            result[label]["by_region"][name] = {
                "likelihood": aggregate(part, "reported_rank_likelihood"),
                "coverage": aggregate(part, "reported_rank_coverage"),
            }

    drift_by_case = {row["case"]: row for row in with_drift}
    raw_by_case = {row["case"]: row for row in without_drift}
    paired_ids = sorted(drift_by_case.keys() & raw_by_case.keys())
    result["paired"] = {
        "reviewed": len(paired_ids),
        **{
            name: {
                strategy: aggregate(
                    [by_case[case] for case in paired_ids], f"reported_rank_{strategy}"
                )
                for strategy in ("likelihood", "coverage")
            }
            for name, by_case in (("with_drift", drift_by_case), ("without_drift", raw_by_case))
        },
    }

    summaries = {}
    for path in sorted(folder.glob("cases-summary*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        block = data.get("all", {})
        summaries[path.name] = {
            "drift_applied": data.get("drift_applied"),
            "attempted": data.get("attempted"),
            "completed": data.get("completed"),
            "named_in_ais": block.get("named_vessel_in_open_ais"),
            **{
                key: block.get(key)
                for key in ("likelihood_top1", "likelihood_top3", "coverage_top1", "coverage_top3")
            },
        }
    if summaries:
        result["summaries"] = summaries

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("folder", nargs="?", type=Path, default=ROOT / "data" / "slicks")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    result = run(args.folder)
    print(json.dumps(result, indent=1))
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
