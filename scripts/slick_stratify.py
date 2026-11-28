"""Pre-registered split test on slick survey results (docs/slick-stratify.md).

    uv run scripts/slick_stratify.py data/slicks/survey-2024-05-19-12h.json \
        --held-out data/slicks/survey-2024-06-24-12h.json

Reads the JSON written by scripts/slick_survey.py. The primary split is traffic density:
slicks with `vessels_nearby` at or below the discovery day's median. The same threshold in
ships is applied to the held-out day. Length and Cerulean confidence splits are printed as
exploratory only.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

STRONG = 0.8


def rates(rows: list[dict]) -> dict:
    """Strong-match rate of the real slicks and of their own shifted controls."""
    real = [r["best_with_drift"] >= STRONG for r in rows]
    ctrl = [c >= STRONG for r in rows for c in r["controls_with_drift"]]
    real_rate = float(np.mean(real)) if real else 0.0
    ctrl_rate = float(np.mean(ctrl)) if ctrl else 0.0
    return {
        "slicks": len(rows),
        "controls": len(ctrl),
        "real_rate": round(real_rate, 3),
        "control_rate": round(ctrl_rate, 3),
        "gap_pp": round(100 * (real_rate - ctrl_rate), 1),
    }


def discovery_passes(r: dict) -> bool:
    return (
        r["slicks"] >= 10
        and r["gap_pp"] >= 25
        and r["real_rate"] >= 2 * r["control_rate"]
        and r["controls"] > 0
    )


def held_out_passes(r: dict) -> bool:
    return r["slicks"] >= 8 and r["gap_pp"] >= 15 and r["controls"] > 0


def split(rows: list[dict], key: str, threshold: float) -> tuple[list, list]:
    low = [r for r in rows if r[key] <= threshold]
    high = [r for r in rows if r[key] > threshold]
    return low, high


def evaluate(discovery: list[dict], held_out: list[dict] | None) -> dict:
    threshold = float(np.median([r["vessels_nearby"] for r in discovery]))
    low, high = split(discovery, "vessels_nearby", threshold)
    result = {
        "threshold_vessels": threshold,
        "discovery": {"all": rates(discovery), "low": rates(low), "high": rates(high)},
    }
    result["discovery_pass"] = discovery_passes(result["discovery"]["low"])
    if held_out is not None:
        h_low, h_high = split(held_out, "vessels_nearby", threshold)
        result["held_out"] = {
            "all": rates(held_out),
            "low": rates(h_low),
            "high": rates(h_high),
        }
        result["held_out_pass"] = held_out_passes(result["held_out"]["low"])
    exploratory = {}
    for name, key, cut in (
        ("length_km", "length_km", 10.0),
        (
            "machine_confidence",
            "machine_confidence",
            float(np.median([r["machine_confidence"] for r in discovery])),
        ),
    ):
        lo, hi = split(discovery, key, cut)
        exploratory[name] = {"cut": cut, "low": rates(lo), "high": rates(hi)}
    result["exploratory_not_evidence"] = exploratory
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("discovery", type=Path)
    ap.add_argument("--held-out", type=Path)
    args = ap.parse_args()
    disc = json.loads(args.discovery.read_text(encoding="utf-8"))["rows"]
    held = json.loads(args.held_out.read_text(encoding="utf-8"))["rows"] if args.held_out else None
    print(json.dumps(evaluate(disc, held), indent=1))


if __name__ == "__main__":
    main()
