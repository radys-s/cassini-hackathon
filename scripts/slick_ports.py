"""Where the best-ranked ships of each slick were heading: the next port of call.

    uv run scripts/slick_ports.py          # every displayed case and fresh lead
    uv run scripts/slick_ports.py 3514980  # one detection

A satellite sees a slick hours after the ship has gone, so nobody meets that ship at sea.
The actionable question is where it will be next. For the three best-ranked ships of a
case this asks the Norwegian Coastal Administration's open voyage register (SafeSeaNet
Norway notifications, via Kystdatahuset, NLOD licence) for the voyage that was under way
at the time of the radar image, or the next one notified after it.

What it is: a notified destination and estimated time of arrival, as filed by the ship or
its agent. Not a position, not a confirmation that the ship arrived, and only voyages
that touch a Norwegian port are in the register. A ranking is a lead, not a finding.

Ships stay pseudonymous: the vessel's identity is matched in memory only (from the
git-ignored AIS cache) and never written. Output: data/slicks/ports-<id>.json, one entry
per ship label of the case's picture.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import requests

from cassini import slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
VOYAGES = "https://kystdatahuset.kystverket.no/ws/api/voyage/for-ships/by-mmsi"
SHIPS = 3  # best-ranked ships looked up per case
WINDOW_DAYS = 10


def parse(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp).astimezone(UTC)


def pick(voyages: list[dict], t_image: datetime) -> dict | None:
    """The voyage under way at the image time, else the first one that starts after it."""
    usable = [v for v in voyages if v.get("etd") and v.get("eta") and v.get("destination")]
    usable.sort(key=lambda v: v["etd"])
    for v in usable:
        if parse(v["etd"]) <= t_image <= parse(v["eta"]):
            return {**v, "status": "under way"}
    for v in usable:
        if parse(v["etd"]) > t_image:
            return {**v, "status": "next voyage"}
    return None


def summary(voyage: dict | None, t_image: datetime) -> dict | None:
    """What the page shows for one ship; nothing that names the vessel."""
    if voyage is None:
        return None
    eta = parse(voyage["eta"])
    return {
        "status": voyage["status"],
        "origin": voyage.get("origin"),
        "destination": voyage["destination"],
        "etd_utc": f"{parse(voyage['etd']):%Y-%m-%d %H:%M}",
        "eta_utc": f"{eta:%Y-%m-%d %H:%M}",
        "hours_after_image": round((eta - t_image).total_seconds() / 3600),
        "ship_type": voyage.get("shiptypenor"),
        "length_m": voyage.get("length"),
    }


def voyages_of(mmsis: list[str], t_image: datetime) -> dict[str, list[dict]]:
    r = requests.post(
        VOYAGES,
        json={
            "mmsiIds": [int(m) for m in mmsis],
            "startTime": f"{t_image - timedelta(days=WINDOW_DAYS):%Y-%m-%dT%H:%M:%S}",
            "endTime": f"{t_image + timedelta(days=WINDOW_DAYS):%Y-%m-%dT%H:%M:%S}",
        },
        timeout=180,
    )
    r.raise_for_status()
    found: dict[str, list[dict]] = {m: [] for m in mmsis}
    for v in r.json().get("data") or []:
        found.setdefault(str(v.get("mmsi")), []).append(v)
    return found


def ports(result: dict, ais_rows: list[list]) -> list[dict]:
    """One entry per best-ranked ship, labelled as in the case's picture (A, B, C)."""
    t_image = datetime.fromisoformat(result["image_utc"]).replace(tzinfo=UTC)
    wanted = [v["vessel"] for v in result["likelihood_top"][:SHIPS]]
    by_name = {slick.pseudonym(m): m for m in {str(r[0]) for r in ais_rows}}
    mmsis = [by_name[w] for w in wanted if w in by_name and by_name[w].isdigit()]
    found = voyages_of(mmsis, t_image) if mmsis else {}
    rows = []
    for place, name in enumerate(wanted):
        mmsi = by_name.get(name)
        rows.append(
            {"label": chr(65 + place), "port": summary(pick(found.get(mmsi, []), t_image), t_image)}
        )
    return rows


def displayed() -> list[Path]:
    """Result files behind the page: the Norwegian checked cases and the latest scan."""
    files = [f for f in OUT.glob("case-*-nodrift.json")]
    manifest = OUT / "fresh-list.json"
    if manifest.exists():
        scan = json.loads(manifest.read_text(encoding="utf-8"))
        ids = scan["ids"] if isinstance(scan, dict) else scan
        files += [OUT / f"fresh-{i}-nodrift.json" for i in ids]
    return [f for f in files if f.exists()]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # port names are not ASCII
    only = {a for a in sys.argv[1:] if a.isdigit()}
    done = with_port = 0
    for path in sorted(displayed()):
        result = json.loads(path.read_text(encoding="utf-8"))
        case_id = result["case"]
        if (only and str(case_id) not in only) or "scene" not in result:
            continue
        if result["box"][0] < -30:  # US waters: not in the Norwegian register
            continue
        target = OUT / f"ports-{case_id}.json"
        ais = OUT / f"case-{case_id}-ais.json"
        if (target.exists() and not only) or not ais.exists():
            continue
        try:
            rows = ports(result, json.loads(ais.read_text(encoding="utf-8")))
        except requests.RequestException as error:
            print(f"{case_id}: failed ({type(error).__name__})", flush=True)
            continue
        target.write_text(json.dumps(rows, indent=1), encoding="utf-8")
        done += 1
        with_port += any(r["port"] for r in rows)
        first = rows[0]["port"] if rows else None
        print(case_id, result["image_utc"][:16], "ship A:",
              f"{first['status']} to {first['destination']}, ETA {first['eta_utc']}" if first else "no notified voyage",
              flush=True)  # fmt: skip
    print(f"{done} cases looked up, {with_port} with at least one notified voyage")


if __name__ == "__main__":
    main()
