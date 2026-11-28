"""Minute-by-minute position estimates between sparse AIS reports, scored on dense AIS.

We take one day of the Danish AIS archive (fixes every few seconds), pretend each ship only
reports every `--every` minutes (default 20, like thin satellite AIS), estimate its
position every minute in between, and compare against the withheld dense fixes.

    uv run scripts/ais_nowcast.py data/ais/aisdk-2024-05-18.zip --hours 8

Prints median / 90th-percentile error by predictor and minutes since the last report, and
the learned model against dead reckoning hour by hour (does it improve the longer it
runs?). Writes the summary to data/nowcast/<day>-<every>min.json.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from cassini import nowcast as nc

ROOT = Path(__file__).resolve().parents[1]
MIN_SOG_KN = 2.0  # ships under way; a moored ship is trivially predictable


def _clock(text: str, days: dict) -> float:
    day = text[:10]
    if day not in days:
        days[day] = datetime.strptime(day, "%d/%m/%Y").replace(tzinfo=UTC).timestamp()
    return days[day] + int(text[11:13]) * 3600 + int(text[14:16]) * 60 + int(text[17:19])


def _number(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        return np.nan


def read_tracks(zip_path: Path, hours: float, thin_s: float = 10.0) -> dict[str, dict]:
    """Class A tracks with speed and course from the first `hours` of one daily file."""
    raw_tracks: dict[str, dict[str, list]] = {}
    days: dict = {}
    t_end = None
    with zipfile.ZipFile(zip_path) as archive, archive.open(archive.infolist()[0]) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace"))
        next(reader)
        for row in reader:
            if len(row) < 9 or row[1] != "Class A":
                continue
            t = _clock(row[0], days)
            t_end = t_end or t + hours * 3600
            if t > t_end:
                break  # the file is in time order
            try:
                lat, lon = float(row[3]), float(row[4])
            except ValueError:
                continue
            if not (-90 < lat < 90 and -180 < lon < 180):
                continue
            tr = raw_tracks.setdefault(
                row[2], {"t": [], "lat": [], "lon": [], "sog": [], "cog": []}
            )
            if tr["t"] and t - tr["t"][-1] < thin_s:
                continue
            sog, cog = _number(row[7]), _number(row[8])
            if not (0 <= sog < 102.3):
                sog = np.nan  # 102.3 kn means "not available"
            if not (0 <= cog < 360):
                cog = np.nan  # 360 means "not available"
            for key, val in zip(("t", "lat", "lon", "sog", "cog"), (t, lat, lon, sog, cog)):
                tr[key].append(val)
    return {
        mmsi: {k: np.asarray(v, dtype=float) for k, v in tr.items()}
        for mmsi, tr in raw_tracks.items()
        if len(tr["t"]) > 20
    }


def _stats(err: np.ndarray) -> dict:
    if len(err) == 0:
        return {"n": 0}
    return {
        "n": len(err),
        "median_m": round(float(np.median(err)), 1),
        "p90_m": round(float(np.percentile(err, 90)), 1),
    }


def _buckets(every_min: float) -> list[int]:
    """Minutes since the last report to tabulate: the start, three quarters, and the end."""
    last = max(1, int(np.ceil(every_min)) - 1)
    return sorted({1, *(max(1, round(last * f)) for f in (0.25, 0.5, 0.75)), last})


def summarise(res: dict, t_first: float, every_min: float) -> dict:
    names = ("hold", "dr", "turn", "learned")
    minutes = np.round(res["tau"] / 60).astype(int)
    by_minute = {
        str(m): {n: _stats(res[n][minutes == m]) for n in names} for m in _buckets(every_min)
    }
    hour = ((res["t"] - t_first) // 3600).astype(int)
    by_hour = {}
    for h in np.unique(hour):
        sel = hour == h
        by_hour[str(int(h) + 1)] = {
            **{n: _stats(res[n][sel]) for n in ("dr", "turn", "learned")},
            "learned_beats_dr_share": round(
                float(np.mean(res["learned"][sel] < res["dr"][sel])), 3
            ),
        }
    return {
        "all": {n: _stats(res[n]) for n in names},
        "by_minute_since_report": by_minute,
        "by_hour_of_run": by_hour,
        "learned_coef": [round(float(c), 4) for c in res["coef"]]
        if np.all(np.isfinite(res["coef"]))
        else None,
        "learned_updates": int(res["updates"]),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("zip", type=Path)
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--every", type=float, default=20.0, help="report cadence, minutes")
    ap.add_argument("--prior", type=float, default=20.0, help="ridge prior weight")
    ap.add_argument("--huber", type=float, default=None, help="robust update scale, metres")
    ap.add_argument("--per-vessel", action="store_true", help="one learned model per ship")
    args = ap.parse_args()

    tracks = read_tracks(args.zip, args.hours)
    items = [
        {**it, "id": mmsi}
        for mmsi, tr in tracks.items()
        for it in nc.intervals(tr, args.every * 60)
        if it["sog"] >= MIN_SOG_KN
    ]
    if args.huber is not None and args.huber <= 0:
        ap.error("--huber must be positive")
    if not items:
        raise SystemExit("no intervals at this cadence and duration; try more --hours")
    res = nc.run(items, prior_weight=args.prior, huber_m=args.huber, per_vessel=args.per_vessel)
    out = {
        "source": args.zip.name,
        "hours": args.hours,
        "report_every_min": args.every,
        "learning": {"prior": args.prior, "huber_m": args.huber, "per_vessel": args.per_vessel},
        "vessels_read": len(tracks),
        "intervals": len(items),
        **summarise(res, min(it["t0"] for it in items), args.every),
    }
    tag = (f"-huber{args.huber:g}" if args.huber is not None else "") + (
        "-vessel" if args.per_vessel else ""
    )
    dest = ROOT / "data" / "nowcast" / f"{args.zip.stem}-{args.every:g}min{tag}.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
