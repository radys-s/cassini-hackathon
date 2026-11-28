"""Compare ranking strategies on the blind slick cases.

    uv run scripts/compare_rankings.py
    uv run scripts/compare_rankings.py data/slicks --output data/slicks/ranking-comparison.json

Reads `case-<id>.json` (with drift) and `case-<id>-nodrift.json` written by
`scripts/slick_case.py`. For each case it records the rank of the reported vessel
under the likelihood model and the coverage model, then aggregates top-1, top-3 and
the median rank per strategy and per region. When `cases-summary*.json` are present
it also compares the with-drift and no-drift summaries.

A lead is not evidence of attribution. This is a method check, not a finding.
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_cases(folder: Path, suffix: str) -> list[dict]:
    files = sorted(folder.glob(f"case-*{suffix}.json"))
    rows = []
    for path in files:
        if path.name.count("-") not in (1, 2):
            continue
        # case-<id>.json and case-<id>-nodrift.json only; skip *-sources, *-ais, etc.
        stem = path.stem
        if stem.endswith(("-sources", "-ais", "-forcing")):
            continue
        if suffix == "" and stem.endswith("-nodrift"):
            continue
        if suffix == "-nodrift" and not stem.endswith("-nodrift"):
            continue
        rows.append(json.loads(path.read_text(encoding="utf-8")))
    return rows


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
        return {"cases": 0, "top1": 0, "top3": 0, "median_rank": None, "mean_rank": None}
    return {
        "cases": len(values),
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

    # Summary-level comparison when the summary files exist.
    summaries = {}
    for path in sorted(folder.glob("cases-summary*.json")):
        try:
            summaries[path.name] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
    if summaries:
        result["summaries"] = {
            name: {
                "drift_applied": data.get("drift_applied"),
                "with_drift_top1": (data.get("with_drift") or {}).get("top1"),
                "with_drift_top3": (data.get("with_drift") or {}).get("top3"),
                "total": data.get("total"),
                "named_in_ais": data.get("present"),
            }
            for name, data in summaries.items()
        }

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
