"""Second look at "fishing inside a protected zone": can each public event record be placed?

    uv run scripts/gfw_zone_events.py --year 2021

Global Fishing Watch publishes apparent-fishing events from AIS, each with one position and
the bounding box of the track during the event. This script asks what the record supports
under one fixed geometry: is the whole bounding box inside the zone, wholly outside, or
does it reach across the boundary? Our own single-point comparator (the response position)
is reported next to it.

Global Fishing Watch's own region tags are a separate, reported classification: for
apparent-fishing events they are computed from the track points, against other boundary
layers (WDPA). They are counted here as reported and never mixed with the box relation.
Its public-authorisation indicator covers listed high-seas/RFMO registries only, so any
permit conclusion in Galápagos needs Ecuadorian records. It is kept as reported and never
read as "unauthorised".

- wholly inside: the event took place in the zone (by this geometry).
- reaches across: the record cannot say how much of the event, if any, was inside. The
  bounding box is larger than the track, so this class is "cannot be placed", not "crossed".
- wholly outside.

Apparent fishing is a model's reading of AIS movement. Being inside the zone is not an
offence by itself: that needs the dated rule and the vessel's authorisation. The zone is the
archived study geometry (Paolo et al., CC BY 4.0), not a legal reconstruction.

Needs GFW_API_TOKEN in .env (free, non-commercial terms) and the boundary archive
data/gfw-study/galapagos_mpa_boundaries.csv.zip (docs/ideas/maritime-monitoring.md).
Raw events hold vessel names and stay in data/gfw/ (git-ignored). The summary holds
pseudonyms only: data/gfw/zone-events-<year>.json.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import requests
from shapely import Point, box, from_wkt, make_valid, prepare

from cassini import config, slick

ROOT = Path(__file__).resolve().parent.parent
API = "https://gateway.api.globalfishingwatch.org/v3/events"
DATASET = "public-global-fishing-events:latest"
ZONE_ID = "901"  # "Galápagos - Conservation Zone" in the study archive
MARGIN_DEG = 0.5


def load_zone(archive: Path, zone_id: str = ZONE_ID):
    csv.field_size_limit(8_000_000)
    with (
        ZipFile(archive) as z,
        z.open("galapagos_mpa_boundaries.csv") as file,
        io.TextIOWrapper(file, encoding="utf-8-sig") as text,
    ):
        for row in csv.DictReader(text):
            if row["mpa_id"] == zone_id:
                return make_valid(from_wkt(row["mpa_boundary_wkt"]))
    raise SystemExit(f"zone {zone_id} is not in {archive}")


def place(bounds: list[float], zone) -> str:
    """Where the event's bounding box (lon0, lat0, lon1, lat1) lies relative to the zone."""
    lon0, lat0, lon1, lat1 = bounds
    extent = box(lon0, lat0, lon1, lat1)
    if zone.contains(extent):
        return "inside"
    if zone.intersects(extent):
        return "across"
    return "outside"


def review(events: list[dict], zone) -> list[dict]:
    """One row per event: where its box lies, and where the single-position tag puts it."""
    rows = []
    for e in events:
        status = (e.get("fishing") or {}).get("vesselPublicAuthorizationStatus")
        regions = e.get("regions") or {}
        if regions.get("mpaNoTake"):
            reported = "no_take"
        elif regions.get("mpaNoTakePartial"):
            reported = "no_take_partial"
        elif regions.get("mpa"):
            reported = "other_protected_area"
        else:
            reported = "none"
        rows.append(
            {
                "vessel": slick.pseudonym(str(e["vessel"]["id"])),
                "start": e["start"],
                "end": e["end"],
                "box": place(e["boundingBox"], zone),
                "point_inside": bool(
                    zone.contains(Point(e["position"]["lon"], e["position"]["lat"]))
                ),
                "gfw_reported_tag": reported,
                "gfw_public_authorisation_indicator": status or "unknown",
            }
        )
    return rows


def summarise(rows: list[dict]) -> dict:
    tagged = [r for r in rows if r["point_inside"]]
    by_box = Counter(r["box"] for r in tagged)
    cross = {}
    for relation in ("inside", "across", "outside"):
        cross[relation] = dict(Counter(r["gfw_reported_tag"] for r in rows if r["box"] == relation))
    return {
        "events": len(rows),
        "vessels": len({r["vessel"] for r in rows}),
        "position_inside": len(tagged),
        "of_those_box_wholly_inside": by_box["inside"],
        "of_those_box_reaches_across": by_box["across"],
        "box_wholly_inside_all": sum(r["box"] == "inside" for r in rows),
        "box_reaches_across_all": sum(r["box"] == "across" for r in rows),
        "gfw_reported_tag_by_box_relation": cross,
        "gfw_public_authorisation_indicator_position_inside": dict(
            Counter(r["gfw_public_authorisation_indicator"] for r in tagged)
        ),
    }


def fetch(year: int, bounds: tuple[float, float, float, float], cache: Path) -> list[dict]:
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    lon0, lat0, lon1, lat1 = bounds
    ring = [[lon0, lat0], [lon1, lat0], [lon1, lat1], [lon0, lat1], [lon0, lat0]]
    body = {
        "datasets": [DATASET],
        "startDate": f"{year}-01-01",
        "endDate": f"{year + 1}-01-01",  # the API treats endDate as exclusive
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }
    headers = {"Authorization": f"Bearer {config.env('GFW_API_TOKEN')}"}
    events, offset = [], 0
    while offset is not None:
        r = requests.post(
            API, headers=headers, json=body, params={"limit": 500, "offset": offset}, timeout=180
        )
        r.raise_for_status()
        page = r.json()
        events += page["entries"]
        offset = page.get("nextOffset")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(events), encoding="utf-8")
    return events


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--year", type=int, default=2021)
    args = ap.parse_args()

    zone = load_zone(ROOT / "data" / "gfw-study" / "galapagos_mpa_boundaries.csv.zip")
    prepare(zone)
    w, s, e, n = zone.bounds
    bounds = (w - MARGIN_DEG, s - MARGIN_DEG, e + MARGIN_DEG, n + MARGIN_DEG)
    out = ROOT / "data" / "gfw"
    events = fetch(args.year, bounds, out / f"fishing-events-raw-{args.year}-full.json")
    rows = review(events, zone)
    result = {
        "year": args.year,
        "query_bounds": [round(v, 3) for v in bounds],
        "zone": "Galápagos - Conservation Zone, archived study geometry (id 901)",
        "sources": {
            "events": "Global Fishing Watch Events API v3, " + DATASET,
            "zone": "Paolo et al. analysis archive, figshare 24309475 v4, CC BY 4.0",
        },
        "note": "Apparent fishing is a model reading of AIS. A position inside the zone is "
        "not an offence by itself. A bounding box is larger than the track, so 'across' "
        "means the record cannot place the event, not that the vessel crossed.",
        **summarise(rows),
        "rows": rows,
    }
    path = out / f"zone-events-{args.year}.json"
    path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, indent=1))
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
