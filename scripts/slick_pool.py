"""Pool slick surveys over several days: how precise is "no better than a shifted control"?

    uv run scripts/slick_pool.py data/slicks/survey-2024-09-16-12h.json [more files ...]

Reads the JSON written by scripts/slick_survey.py and reports, over all given days:

- the strong-match rate of detected slicks and of their shifted controls (pooled),
- the paired gap: mean over slicks of (real strong - mean of that slick's controls),
- a threshold-free number: the probability that a detected slick scores higher than one of
  its own shifted controls, ties counted half (0.5 = the score carries no information),
- 95 % intervals by bootstrap over image times, because slicks on one image share ships.

Protocol and reading: docs/slick-leads.md. Writes data/slicks/pooled-<n>days.json.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def per_slick(rows: list[dict], level: float) -> list[dict]:
    """Per-slick numbers; a slick without any usable control cannot be paired."""
    out = []
    for r in rows:
        controls = np.asarray(r["controls_with_drift"], dtype=float)
        real = float(r["best_with_drift"])
        item = {"image": r["time"][:16], "real_strong": real >= level, "n_controls": controls.size}
        if controls.size:
            item["controls_strong"] = int((controls >= level).sum())
            item["gap"] = float(item["real_strong"]) - item["controls_strong"] / controls.size
            item["beats"] = float(((real > controls) + 0.5 * (real == controls)).mean())
        out.append(item)
    return out


def estimates(items: list[dict]) -> dict:
    paired = [i for i in items if i["n_controls"]]
    n_controls = sum(i["n_controls"] for i in paired)
    return {
        "real_rate": float(np.mean([i["real_strong"] for i in items])) if items else np.nan,
        "control_rate": sum(i["controls_strong"] for i in paired) / n_controls
        if n_controls
        else np.nan,
        "paired_gap": float(np.mean([i["gap"] for i in paired])) if paired else np.nan,
        "beats_control": float(np.mean([i["beats"] for i in paired])) if paired else np.nan,
    }


def bootstrap(items: list[dict], draws: int = 2000, seed: int = 0) -> dict:
    """Percentile 95 % intervals, resampling whole image times with replacement."""
    rng = np.random.default_rng(seed)
    groups: dict[str, list[dict]] = {}
    for i in items:
        groups.setdefault(i["image"], []).append(i)
    keys = list(groups)
    samples = {"paired_gap": [], "beats_control": [], "real_rate": [], "control_rate": []}
    for _ in range(draws):
        picked = [x for k in rng.choice(len(keys), len(keys)) for x in groups[keys[k]]]
        est = estimates(picked)
        for name, values in samples.items():
            values.append(est[name])
    return {
        name: [float(v) for v in np.nanpercentile(values, [2.5, 97.5])]
        for name, values in samples.items()
    }


def pool(surveys: list[dict]) -> dict:
    items = []
    for s in surveys:
        items += per_slick(s["rows"], s["strong_match_level"])
    paired = [i for i in items if i["n_controls"]]
    return {
        "days": sorted(s["date"] for s in surveys),
        "slicks": len(items),
        "slicks_with_controls": len(paired),
        "controls": sum(i["n_controls"] for i in paired),
        "image_times": len({i["image"] for i in items}),
        "real_strong": int(sum(i["real_strong"] for i in items)),
        "controls_strong": int(sum(i["controls_strong"] for i in paired)),
        **estimates(items),
        "interval_95": bootstrap(items),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("surveys", nargs="+", type=Path)
    ap.add_argument("--tag", default=None, help="name for the output file")
    args = ap.parse_args()
    surveys = [json.loads(p.read_text(encoding="utf-8")) for p in args.surveys]
    result = pool(surveys)
    result["per_day"] = [
        {k: v for k, v in pool([s]).items() if k != "interval_95"} for s in surveys
    ]
    tag = args.tag or f"{len(surveys)}days"
    path = ROOT / "data" / "slicks" / f"pooled-{tag}.json"
    path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(result, indent=1))
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
