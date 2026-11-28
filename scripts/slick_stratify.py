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
WIND_WINDOW = (3.0, 10.0)  # m/s; outside it, look-alikes (calm) or broken-up slicks (rough)


def slick_wind(items: list[dict], wind: list[dict]) -> dict[int, float]:
    """10 m wind speed (m/s) at each slick's centroid and image hour: nearest Open-Meteo
    grid point and nearest hour. `items` = Cerulean listing, `wind` = the "wind" part of
    the survey's forcing cache."""
    lat = np.array([w["latitude"] for w in wind])
    lon = np.array([w["longitude"] for w in wind])
    out = {}
    for item in items:
        pts = [p for f in item["centerlines"]["features"] for p in _coords(f["geometry"])]
        c_lon, c_lat = np.mean(pts, axis=0)
        k = int(np.argmin((lat - c_lat) ** 2 + ((lon - c_lon) * np.cos(np.radians(c_lat))) ** 2))
        hours = [t[:13] for t in wind[k]["hourly"]["time"]]
        stamp = item["slick_timestamp"]
        hour = stamp[:13] if int(stamp[14:16]) < 30 else _next_hour(stamp[:13])
        if hour not in hours:  # image after the last cached hour: use the last one
            hour = hours[-1]
        out[item["id"]] = float(wind[k]["hourly"]["wind_speed_10m"][hours.index(hour)])
    return out


def _coords(geometry: dict) -> list:
    if geometry["type"] == "LineString":
        return geometry["coordinates"]
    return [p for line in geometry["coordinates"] for p in line]


def _next_hour(hour: str) -> str:
    from datetime import datetime, timedelta

    return (datetime.fromisoformat(hour) + timedelta(hours=1)).isoformat()[:13]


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


def paired(rows: list[dict], n_perm: int = 10000, seed: int = 0) -> dict:
    """Paired gap over slicks with at least one control: mean of (real_i - mean controls_i),
    each as a strong-match indicator, plus a permutation p-value: under the null the real
    line is exchangeable with its own controls, so each permutation picks one of the
    slick's lines at random as "real"."""
    usable = [r for r in rows if r["controls_with_drift"]]
    if not usable:
        return {"slicks": 0, "scenes": 0, "gap_pp": 0.0, "p_value": None}
    lines = [np.array([r["best_with_drift"], *r["controls_with_drift"]]) >= STRONG for r in usable]

    def gap(pick: list[int]) -> float:
        return float(
            np.mean([ln[k] - np.mean(np.delete(ln, k)) for ln, k in zip(lines, pick, strict=True)])
        )

    observed = gap([0] * len(lines))
    rng = np.random.default_rng(seed)
    perms = [gap([int(rng.integers(ln.size)) for ln in lines]) for _ in range(n_perm)]
    p_value = (1 + sum(v >= observed - 1e-12 for v in perms)) / (n_perm + 1)
    return {
        "slicks": len(usable),
        "scenes": len({r["time"][:16] for r in usable}),
        "gap_pp": round(100 * observed, 1),
        "p_value": round(p_value, 4),
    }


def verdict(r: dict) -> str:
    """Strict gate (used for the blind day): pass, fail, or no verdict when too small."""
    if r["slicks"] < 10 or r["controls"] == 0:
        return "no verdict"
    ok = r["gap_pp"] >= 25 and r["real_rate"] >= 2 * r["control_rate"]
    return "pass" if ok else "fail"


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


def in_wind(rows: list[dict]) -> list[dict]:
    return [r for r in rows if WIND_WINDOW[0] <= r["wind_ms"] <= WIND_WINDOW[1]]


def evaluate(discovery: list[dict], held_out: list[dict] | None) -> dict:
    threshold = float(np.median([r["vessels_nearby"] for r in discovery]))
    low, high = split(discovery, "vessels_nearby", threshold)
    result = {
        "threshold_vessels": threshold,
        "discovery": {"all": rates(discovery), "low": rates(low), "high": rates(high)},
    }
    result["discovery_pass"] = discovery_passes(result["discovery"]["low"])
    result["discovery_paired"] = {"all": paired(discovery), "low": paired(low)}
    if held_out is not None:
        h_low, h_high = split(held_out, "vessels_nearby", threshold)
        result["held_out"] = {
            "all": rates(held_out),
            "low": rates(h_low),
            "high": rates(h_high),
        }
        result["held_out_pass"] = held_out_passes(result["held_out"]["low"])
        result["held_out_verdict_strict"] = verdict(result["held_out"]["low"])
        result["held_out_paired"] = {"all": paired(held_out), "low": paired(h_low)}
    if all("wind_ms" in r for r in discovery):
        result["wind"] = {"window_ms": list(WIND_WINDOW), "discovery": rates(in_wind(discovery))}
        result["wind_discovery_pass"] = discovery_passes(result["wind"]["discovery"])
        if held_out is not None and all("wind_ms" in r for r in held_out):
            result["wind"]["held_out"] = rates(in_wind(held_out))
            result["wind_held_out_pass"] = held_out_passes(result["wind"]["held_out"])
            result["wind_held_out_verdict_strict"] = verdict(result["wind"]["held_out"])
            result["wind"]["held_out_paired"] = paired(in_wind(held_out))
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


def load(survey: Path) -> list[dict]:
    """Survey rows plus `wind_ms`, read from the survey's cached Cerulean and forcing files
    next to it (data/slicks/cerulean-<date>.json, forcing-<date>.json)."""
    data = json.loads(survey.read_text(encoding="utf-8"))
    rows = data["rows"]
    listing = survey.parent / f"cerulean-{data['date']}.json"
    forcing = survey.parent / f"forcing-{data['date']}.json"
    if listing.exists() and forcing.exists():
        items = json.loads(listing.read_text(encoding="utf-8"))
        wind = slick_wind(items, json.loads(forcing.read_text())["wind"])
        for r in rows:
            r["wind_ms"] = wind[r["id"]]
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("discovery", type=Path)
    ap.add_argument("--held-out", type=Path)
    args = ap.parse_args()
    disc = load(args.discovery)
    held = load(args.held_out) if args.held_out else None
    print(json.dumps(evaluate(disc, held), indent=1))


if __name__ == "__main__":
    main()
