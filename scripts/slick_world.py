"""Every slick detection SkyTruth Cerulean made worldwide in one week, for the globe.

    uv run scripts/slick_world.py                          # the seven days up to today (UTC)
    uv run scripts/slick_world.py 2026-11-22 2026-11-29    # a chosen period (end exclusive)

Context for the map view: the slicks we rank ships for are a few places with open AIS, the
detections themselves are global. Each detection gets a priority for a human look from
three things Cerulean reports, by a rule fixed before looking at the result:

  +1  the detection model is at least 90 % confident
  +1  the slick is at least 10 km long
  +1  it is thin and line-like (Polsby-Popper compactness 0.1 or less), the shape a moving
      ship leaves

  high = all three, medium = two, low = one or none.

This is a priority for looking, not a measure of harm: radar shows the area of a slick, not
how much oil it holds. The detections are automatic and unreviewed; some are not oil and
some come from platforms or natural seeps. We rank ships for none of them here.

Source: api.cerulean.skytruth.org, collection public.slick_plus (CC BY-SA 4.0, credit
SkyTruth Cerulean; made from Copernicus Sentinel-1). Output: data/slicks/world-week.json.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

from cassini import slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks" / "world-week.json"
FIELDS = "id,slick_timestamp,machine_confidence,length,area,polsby_popper,source_type_1_ids"
CONFIDENT, LONG_M, THIN = 0.9, 10_000.0, 0.1
PAGE = 500


def priority(confidence, length_m, compactness) -> int:
    """How many of the three signs a detection has (0 to 3)."""
    return (
        int((confidence or 0) >= CONFIDENT)
        + int((length_m or 0) >= LONG_M)
        + int(compactness is not None and compactness <= THIN)
    )


def tier(points: int) -> str:
    return "high" if points == 3 else "medium" if points == 2 else "low"


def row(feature: dict) -> list | None:
    """[lon, lat, tier, length km, area km2, confidence, vessel candidate listed] from one
    feature whose geometry is the detection's bounding box."""
    p = feature["properties"]
    ring = (feature.get("geometry") or {}).get("coordinates", [[]])[0]
    if len(ring) < 4:
        return None
    lons, lats = [q[0] for q in ring], [q[1] for q in ring]
    points = priority(p.get("machine_confidence"), p.get("length"), p.get("polsby_popper"))
    return [
        round((min(lons) + max(lons)) / 2, 3),
        round((min(lats) + max(lats)) / 2, 3),
        tier(points),
        round((p.get("length") or 0) / 1000, 1),
        round((p.get("area") or 0) / 1e6, 1),
        round(p.get("machine_confidence") or 0, 2),
        bool(p.get("source_type_1_ids")),
    ]


def main() -> None:
    days = [a for a in sys.argv[1:] if len(a) == 10 and a[4] == "-"]
    end = datetime.fromisoformat(days[1]).date() if len(days) > 1 else datetime.now(UTC).date()
    start = datetime.fromisoformat(days[0]).date() if days else end - timedelta(days=7)
    period = f"{start}T00:00:00Z/{end}T00:00:00Z"
    rows, offset, matched = [], 0, None
    while True:
        reply = requests.get(
            slick.CERULEAN,
            params={
                "datetime": period,
                "limit": PAGE,
                "offset": offset,
                "properties": FIELDS,
                "bbox-only": "true",
                "sortby": "id",
            },
            timeout=300,
        )
        reply.raise_for_status()
        body = reply.json()
        matched = body.get("numberMatched", matched)
        page = body["features"]
        rows += [r for r in map(row, page) if r]
        offset += len(page)
        print(f"{offset} of {matched}", flush=True)
        if len(page) < PAGE:
            break
    counts = {name: sum(r[2] == name for r in rows) for name in ("high", "medium", "low")}
    doc = {
        "from": start.isoformat(),
        "to": (end - timedelta(days=1)).isoformat(),
        "read_utc": f"{datetime.now(UTC):%Y-%m-%d %H:%M}",
        "count": len(rows),
        "tiers": counts,
        "with_vessel_candidate": sum(r[6] for r in rows),
        "rule": {"confident": CONFIDENT, "long_km": LONG_M / 1000, "thin": THIN},
        "points": rows,
    }
    OUT.write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    print({k: v for k, v in doc.items() if k != "points"})


if __name__ == "__main__":
    main()
