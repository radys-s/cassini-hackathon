"""Record live AIS positions from Finland's open Digitraffic API (no key) to daily files.

    uv run scripts/ais_record.py                 # poll every 60 s until stopped
    uv run scripts/ais_record.py --once          # one poll, for a check

Why: a slick seen by Sentinel-1 before Sunday can then be run through slick_survey-style
matching as a fresh blind case, with AIS we recorded ourselves. Coverage is the Finnish
AIS network (Gulf of Finland, Archipelago Sea, Gulf of Bothnia). Data: Fintraffic /
Digitraffic, CC BY 4.0.

Writes data/ais-live/digitraffic-YYYY-MM-DD.jsonl.gz, one line per new position:
{"mmsi", "t" (unix s, position time), "lat", "lon", "sog", "cog", "heading", "nav"}.
A vessel is written again only when its position time changes.
"""

from __future__ import annotations

import argparse
import gzip
import json
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

URL = "https://meri.digitraffic.fi/api/ais/v1/locations"
ROOT = Path(__file__).resolve().parent.parent
HEADERS = {"Digitraffic-User": "cassini-hackathon-recorder", "Accept-Encoding": "gzip"}


def fetch() -> dict:
    req = urllib.request.Request(URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
    return json.loads(raw)


def new_rows(collection: dict, seen: dict[int, int]) -> list[dict]:
    """Positions whose time differs from the last one stored for that vessel."""
    rows = []
    for feature in collection.get("features", []):
        p = feature["properties"]
        t_ms = p.get("timestampExternal")
        if t_ms is None or seen.get(p["mmsi"]) == t_ms:
            continue
        seen[p["mmsi"]] = t_ms
        lon, lat = feature["geometry"]["coordinates"][:2]
        rows.append(
            {
                "mmsi": p["mmsi"],
                "t": t_ms / 1000.0,
                "lat": lat,
                "lon": lon,
                "sog": p.get("sog"),
                "cog": p.get("cog"),
                "heading": p.get("heading"),
                "nav": p.get("navStat"),
            }
        )
    return rows


def write(rows: list[dict], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"digitraffic-{datetime.now(UTC).date().isoformat()}.jsonl.gz"
    with gzip.open(path, "at", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--interval", type=float, default=60.0)
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    out_dir = ROOT / "data" / "ais-live"
    seen: dict[int, int] = {}
    while True:
        try:
            rows = new_rows(fetch(), seen)
            path = write(rows, out_dir)
            print(f"{datetime.now(UTC):%H:%M:%S} +{len(rows)} positions -> {path.name}", flush=True)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            print(f"{datetime.now(UTC):%H:%M:%S} error: {exc}", flush=True)
        if args.once:
            break
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
