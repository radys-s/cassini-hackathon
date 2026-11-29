"""Type and length of the ships shown for each slick, from AIS static data.

    uv run scripts/slick_ship_types.py            # every slick the map view shows
    uv run scripts/slick_ship_types.py 3163202    # one detection

The ranking uses only where and when a ship sailed. This adds what kind of ship it is, so
a reader can see that the best-fitting track belongs to a tanker or to a sailing boat. It
does not change any score.

Sources, in this order:
  US cases      the VesselType code and Length columns of the NOAA MarineCadastre daily file
                the positions came from (what the ship itself broadcast).
  other cases   Kystverket Kystdatahuset static information for the MMSI (register ship
                type, AIS type code and length), then Global Fishing Watch vessel identity
                (class and length from registries or GFW's classifier, shown as an
                estimate; needs GFW_API_TOKEN).

The type is self-declared by the crew and can be wrong or missing. Ships get the same keys
(A, B, ...) as in slick_drift_variants.py, so the page can join them. Output:
data/slicks/ship-types/case-<id>.json with kind, label, length and source per key.
No vessel identity is written.
"""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import sys
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import requests

from cassini import config, slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
TARGET = OUT / "ship-types"
KEEP = 10
LEAD_FIT = 1.0
KYST = "https://kystdatahuset.kystverket.no/ws/api/ais/statinfo/for-mmsis-time"
GFW = "https://gateway.api.globalfishingwatch.org/v3/vessels/search"
GFW_IDENTITY = "public-global-vessel-identity:latest"

LABELS = {
    "tanker": "Tanker",
    "cargo": "Cargo ship",
    "passenger": "Passenger ship",
    "fishing": "Fishing vessel",
    "tug": "Tug or towing vessel",
    "service": "Service vessel",
    "fast": "High-speed craft",
    "sailing": "Sailing boat",
    "pleasure": "Pleasure craft",
    "other": "Other vessel",
}
# Small private boats: an oily discharge long enough to see from space is unlikely from them.
UNLIKELY = {"sailing", "pleasure"}
GFW_KINDS = {
    "CARGO": "cargo",
    "FISHING": "fishing",
    "PASSENGER": "passenger",
    "BUNKER": "tanker",
    "CARRIER": "cargo",
    "SUPPORT": "service",
    "SEISMIC_VESSEL": "service",
    "OTHER_NON_FISHING": "other",
    "OTHER": "other",
}


def kind_of_code(code) -> str | None:
    """The AIS ship-type code (ITU-R M.1371, 0 to 99) as one of our kinds; None if the
    code says nothing."""
    try:
        code = int(float(code))
    except (TypeError, ValueError):
        return None
    if code == 1019:  # MarineCadastre's own code for recreational craft
        return "pleasure"
    if not 20 <= code <= 99:
        return None
    if code == 30:
        return "fishing"
    if code in (31, 32, 52):
        return "tug"
    if code == 36:
        return "sailing"
    if code == 37:
        return "pleasure"
    if code in (33, 34, 35) or 50 <= code <= 59:
        return "service"
    for first, kind in ((40, "fast"), (60, "passenger"), (70, "cargo"), (80, "tanker")):
        if first <= code < first + 10:
            return kind
    return "other"


def kind_of_text(text: str | None) -> str | None:
    """A register's or classifier's ship-type description as one of our kinds."""
    text = (text or "").lower().replace("_", " ")
    if "non fishing" in text or "gear" in text:  # GFW: not a fishing vessel; a gear buoy
        return "other"
    for words, kind in (
        (("tanker", "lng", "lpg", "gas carrier", "bunker"), "tanker"),
        (("sail",), "sailing"),
        (("yacht", "pleasure", "recreation"), "pleasure"),
        (("fish", "trawl", "seiner", "longline", "purse", "pots and traps", "set gillnet"), "fishing"),
        (("tug", "towing"), "tug"),
        (("passenger", "ferry", "cruise"), "passenger"),
        (("cargo", "container", "bulk", "reefer", "vehicles carrier", "carrier"), "cargo"),
        (("supply", "offshore", "research", "standby", "patrol", "pilot", "dredg", "seismic",
          "rescue", "well", "cable", "survey", "support", "anchor handling", "work/repair"), "service"),
    ):  # fmt: skip
        if any(word in text for word in words):
            return kind
    return None


def described(kind: str | None, length, source: str, label: str | None = None) -> dict | None:
    try:
        length = round(float(length)) if length not in (None, "", 0, "0") else None
    except (TypeError, ValueError):
        length = None
    if kind is None and not length:
        return None
    return {
        "kind": kind,
        "label": label or (LABELS[kind] if kind else None),
        "length_m": length or None,
        "unlikely": kind in UNLIKELY,
        "source": source,
    }


def from_noaa(mmsis: set[str], day: datetime) -> dict[str, dict]:
    """Type code and length the ships broadcast, from the daily file. Stops when all are found."""
    local = ROOT / "data" / "ais" / "noaa" / f"AIS_{day:%Y_%m_%d}.zip"
    found: dict[str, dict] = {}
    if not local.exists():
        return found
    with zipfile.ZipFile(local) as archive, archive.open(archive.namelist()[0]) as raw:
        for row in csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace")):
            mmsi = row["MMSI"]
            if mmsi in mmsis and mmsi not in found and (row["VesselType"] or row["Length"]):
                info = described(
                    kind_of_code(row["VesselType"]), row["Length"], "AIS static data (NOAA)"
                )
                if info:
                    found[mmsi] = info
                    if len(found) == len(mmsis):
                        break
    return found


def from_kystverket(mmsis: set[str]) -> dict[str, dict]:
    """Kystverket's static information for the MMSIs. The table holds one row per ship and
    period of validity, so it is asked for the whole period it can cover; the last row with
    a usable type wins. The register's own description is kept as the label."""
    body = {
        "mmsiIds": [int(m) for m in mmsis],
        "start": "202001010000",
        "end": f"{datetime.now(UTC):%Y%m%d}0000",
    }
    try:
        reply = requests.post(KYST, json=body, timeout=180)
        reply.raise_for_status()
        rows = reply.json().get("data") or []
    except (requests.RequestException, ValueError):
        return {}
    found = {}
    for row in rows:
        text = (row.get("shiptypelevel5") or "").strip() or None
        kind = kind_of_text(text) or kind_of_code(row.get("type"))
        info = described(
            kind,
            row.get("length"),
            "AIS and ship register (Kystverket)",
            label=text if kind else None,
        )
        if info and (info["kind"] or str(row["mmsi"]) not in found):
            found[str(row["mmsi"])] = info
    return found


def from_gfw(mmsi: str, token: str) -> dict | None:
    try:
        reply = requests.get(
            GFW,
            headers={"Authorization": f"Bearer {token}"},
            params={"query": mmsi, "datasets[0]": GFW_IDENTITY, "limit": 5},
            timeout=120,
        )
        reply.raise_for_status()
        entries = reply.json().get("entries", [])
    except (requests.RequestException, ValueError):
        return None
    classes, lengths = set(), set()
    for entry in entries:
        if not any(str(s.get("ssvid")) == mmsi for s in entry.get("selfReportedInfo", [])):
            continue
        for combined in entry.get("combinedSourcesInfo", []):
            fine = {c.get("value") for c in combined.get("vesselClassSc", [])}
            coarse = {c.get("name") for c in combined.get("shiptypes", [])}
            classes |= fine or coarse
            lengths |= {c.get("value") for c in combined.get("bestLengthM", [])}
    classes.discard(None)
    lengths.discard(None)
    # GFW's class comes from registries or from its own classifier. Two different classes for
    # one MMSI (the number was reused or sources disagree) are left unknown.
    kinds = {kind_of_text(c) or GFW_KINDS.get(c) or "other" for c in classes}
    kind = kinds.pop() if len(kinds) == 1 else None
    name = classes.pop().replace("_", " ").capitalize() if len(classes) == 1 else None
    label = f"{name} (GFW estimate)" if kind and name else None
    length = lengths.pop() if len(lengths) == 1 else None
    return described(kind, length, "Global Fishing Watch vessel identity (estimate)", label=label)


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    case, lik, variants = (
        _load("slick_case"),
        _load("slick_likelihood"),
        _load("slick_drift_variants"),
    )
    only = {a for a in sys.argv[1:] if a.isdigit()}
    token = config.env("GFW_API_TOKEN", required=False)  # without it: no GFW lookup
    TARGET.mkdir(parents=True, exist_ok=True)
    for path in sorted(variants.displayed()):
        result = json.loads(path.read_text(encoding="utf-8"))
        case_id = result["case"]
        target = TARGET / f"case-{case_id}.json"
        ais = OUT / f"case-{case_id}-ais.json"
        fresh = path.name.startswith("fresh")
        tops = result.get("likelihood_top") or []
        shown = "scene" in result and (not fresh or (tops and tops[0]["score"] >= LEAD_FIT))
        if (only and str(case_id) not in only) or (target.exists() and not only):
            continue
        if not shown or not ais.exists():
            continue
        rows = json.loads(ais.read_text(encoding="utf-8"))
        tracks = {m: t for m, t in case.to_tracks(rows).items() if t["t"].size >= 5}
        if not tracks:
            continue
        s_lat, s_lon, s_axis = slick.line_points(result["scene"]["lines"])
        when = datetime.fromisoformat(result["image_utc"]).replace(tzinfo=UTC)
        ships = case.undrifted(tracks, when.timestamp())
        ranked = lik.rank(lik.pl.near_box(ships, s_lat, s_lon), s_lat, s_lon, s_axis)
        keys = {str(mmsi): chr(65 + i) for i, (mmsi, _score) in enumerate(ranked[:KEEP])}
        wanted = set(keys)
        us = len(rows[0]) == 6  # NOAA rows; Kystdatahuset rows have twelve columns
        if len(rows[0]) == 9:  # Danish rows carry the broadcast type and length
            found = {}
            for row in rows:
                if str(row[0]) in wanted and str(row[0]) not in found and (row[7] or row[8]):
                    info = described(kind_of_text(row[7]), row[8], "AIS static data (DMA)",
                                     label=row[7] if kind_of_text(row[7]) else None)  # fmt: skip
                    if info:
                        found[str(row[0])] = info
        else:
            found = from_noaa(wanted, when) if us else from_kystverket(wanted)
        for mmsi in sorted(wanted - set(found)):
            info = from_gfw(mmsi, token) if token else None
            if info:
                found[mmsi] = info
        doc = {"case": case_id, "ships": {keys[m]: found[m] for m in sorted(found, key=keys.get)}}
        target.write_text(json.dumps(doc), encoding="utf-8")
        summary = " ".join(f"{k}:{v['kind'] or '?'}" for k, v in doc["ships"].items())
        print(f"{case_id}: {len(doc['ships'])} of {len(keys)} | {summary}", flush=True)


if __name__ == "__main__":
    main()
