"""Adjudicated fishing cases against Global Fishing Watch's open event feed.

    uv run scripts/gfw_cases.py

Two questions, both on real data:

1. Replay. For each publicly adjudicated case (authority press release, court outcome),
   does GFW's open feed hold apparent-fishing events of that vessel in the stated period,
   and do they carry the one GFW tag we wrote down for the case before querying? Outcome
   per case: "tagged events", "events, none tagged" or "no events".
2. Base rate. Around each case with tagged events, every vessel with apparent-fishing
   events in the same period: how many carry the same tag. A tag that everybody nearby
   also carries does not single anyone out.

A GFW tag is GFW's own classification, computed from an event's mean position; it is not
a boundary test and not a legal finding. `geometry` records the team's separate check of
the event positions against the dated legal polygons (WGS84 geodesic edges, from the
byelaw schedules), done after the replay. The court outcome is the independent source.

Vessel identities are read from data/gfw/cases-private.json (git-ignored; built by hand
from the cited public releases: {"A": {"mmsi": "..."}, ...}). Outputs are pseudonymous:
data/gfw/cases.json. Needs GFW_API_TOKEN in .env (free, non-commercial terms; credit
"Powered by Global Fishing Watch").
"""

from __future__ import annotations

import json
from pathlib import Path

import requests

from cassini import config

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "gfw"
API = "https://gateway.api.globalfishingwatch.org/v3"
DATASET = "public-global-fishing-events:latest"
IDENTITY = "public-global-vessel-identity:latest"
NOT_MATCHING = "not_matching_relevant_public_authorization"

# Window end dates are exclusive (the API's convention). `expect` was fixed before querying
# for A to D; E and F had been seen earlier and are marked as such.
CASES = [
    {
        "key": "A",
        "geometry": "No events to check.",
        "title": "Wester Ross MPA, Scotland",
        "period": "18 July 2019",
        "window": ("2019-07-17", "2019-07-20"),
        "outcome": "Court found the skipper guilty of illegal fishing in the protected area.",
        "source": "https://www.copfs.gov.uk/about-copfs/news/skipper-fined-for-illegal-fishing-in-protected-area/",
        "expect": "mpa",
        "seen_before": False,
    },
    {
        "key": "B",
        "geometry": "3 of 18 event positions lie inside the byelaw's specified area (16 and 18 January); the fourth tagged event is outside.",
        "title": "The Canyons MCZ, England",
        "period": "January 2024",
        "window": ("2024-01-01", "2024-02-01"),
        "outcome": "Guilty plea; three set-gillnet incursions supported by VMS.",
        "source": "https://www.gov.uk/government/news/mmo-secures-a-second-successful-mpa-byelaw-prosecution",
        "expect": "mpa",
        "seen_before": False,
    },
    {
        "key": "C",
        "geometry": "Three tagged events from one adjudicated case; all three event centres lie outside the gear-restriction polygons.",
        "title": "Offshore Brighton MCZ, England",
        "period": "April 2024",
        "window": ("2024-04-01", "2024-05-01"),
        "outcome": "Guilty plea for using bottom-towed gear.",
        "source": "https://www.gov.uk/government/news/first-ever-mpa-byelaw-prosecution-secures-guilty-plea-and-40000-financial-order",
        "expect": "mpa",
        "seen_before": False,
    },
    {
        "key": "D",
        "geometry": "The three tagged events fall on 28 May, the date in the charge; the location in the bay named in court is not established.",
        "title": "Irish territorial sea (12 nm)",
        "period": "May 2021",
        "window": ("2021-05-01", "2021-06-01"),
        "outcome": "Guilty plea for unauthorised fishing inside Irish territorial waters.",
        "source": "https://www.sfpa.ie/Portals/0/Press%20Release_Spanish%20Fishing%20Master%20Convicted%20and%20Fined%20for%20Unauthorised%20Fishing%20Operations%20within%20Irish%20Territorial%20Waters.pdf",
        "expect": "eez12Nm",
        "seen_before": False,
    },
    {
        "key": "E",
        "geometry": "No polygon in the public case; not checked.",
        "title": "Rockall, NEAFC Regulatory Area",
        "period": "14 to 19 May 2020",
        "window": ("2020-05-14", "2020-05-20"),
        "outcome": "Guilty plea for fishing without NEAFC authorisation.",
        "source": "https://www.sfpa.ie/Who-We-Are/News/Details/master-of-fishing-vessel-fined-for-illegal-fishing-activity",
        "expect": "authorisation",
        "seen_before": True,
    },
    {
        "key": "F",
        "geometry": "0 of 6 event positions lie inside the closed cells.",
        "title": "Dogger Bank scallop closure, England",
        "period": "July 2020",
        "window": ("2020-06-29", "2020-08-01"),
        "outcome": "Aerial photographs and VMS placed the vessel dredging in the closed area; the master admitted it.",
        "source": "https://www.gov.uk/government/organisations/marine-management-organisation",
        "expect": "closure cells",
        "seen_before": True,
    },
]
# Base-rate boxes. E was fixed before querying; B, C and D were drawn around the tagged
# positions after the replay, so those three screens are descriptive.
SCREENS = {
    "B": (-10.5, 47.9, -9.0, 49.0),
    "C": (-1.2, 49.9, 0.3, 50.6),
    "D": (-11.5, 50.9, -9.5, 52.0),
    "E": (-16.5, 55.5, -13.0, 57.5),
}
SCREEN_WINDOWS = {"E": ("2020-05-01", "2020-06-01")}  # others use the case window


def headers() -> dict:
    return {"Authorization": f"Bearer {config.env('GFW_API_TOKEN')}"}


def vessel_ids(mmsi: str) -> list[str]:
    """Every GFW vessel id that the identity registry lists for an MMSI."""
    r = requests.get(
        f"{API}/vessels/search",
        headers=headers(),
        params={"query": mmsi, "datasets[0]": IDENTITY, "limit": 20},
        timeout=120,
    )
    r.raise_for_status()
    ids = set()
    for entry in r.json().get("entries", []):
        for record in entry.get("selfReportedInfo", []):
            if str(record.get("ssvid")) == str(mmsi):
                ids.add(record["id"])
    return sorted(ids)


def events(body: dict) -> list[dict]:
    found, offset = [], 0
    while offset is not None:
        r = requests.post(
            f"{API}/events",
            headers=headers(),
            json={"datasets": [DATASET], **body},
            params={"limit": 500, "offset": offset},
            timeout=180,
        )
        r.raise_for_status()
        page = r.json()
        found += page["entries"]
        offset = page.get("nextOffset")
    return found


def in_dogger_closure(lat: float, lon: float) -> bool:
    """The eight closed ICES rectangles of the 2020 Dogger Bank scallop closure."""
    return (54.0 <= lat < 54.5 and 1.0 <= lon < 3.0) or (54.5 <= lat < 55.5 and 1.0 <= lon < 4.0)


def tagged(event: dict, expect: str) -> bool:
    """Whether one event carries the tag written down for its case."""
    if expect == "authorisation":
        return event["fishing"].get("vesselPublicAuthorizationStatus") == NOT_MATCHING
    if expect == "closure cells":
        return in_dogger_closure(event["position"]["lat"], event["position"]["lon"])
    return bool(event["regions"].get(expect))


def outcome(rows: list[dict]) -> str:
    if not rows:
        return "no events"
    return "tagged events" if any(r["tagged"] for r in rows) else "events, none tagged"


def strip(event: dict, expect: str) -> dict:
    """One event without the vessel's identity."""
    regions = event["regions"]
    return {
        "start": event["start"][:16],
        "end": event["end"][:16],
        "lat": round(event["position"]["lat"], 3),
        "lon": round(event["position"]["lon"], 3),
        "tagged": tagged(event, expect),
        "gfw_mpa": len(regions.get("mpa") or []),
        "gfw_no_take": len(regions.get("mpaNoTake") or []),
        "gfw_12nm": len(regions.get("eez12Nm") or []),
        "gfw_authorisation": event["fishing"].get("vesselPublicAuthorizationStatus"),
    }


def replay(case: dict, mmsi: str) -> dict:
    ids = vessel_ids(mmsi)
    found = []
    if ids:
        found = events(
            {"startDate": case["window"][0], "endDate": case["window"][1], "vessels": ids}
        )
    rows = sorted((strip(e, case["expect"]) for e in found), key=lambda r: r["start"])
    return {
        **{
            k: case[k]
            for k in ("key", "title", "period", "window", "outcome", "source", "expect", "geometry")
        },
        "seen_before": case["seen_before"],
        "gfw_ids_found": len(ids),
        "events": rows,
        "events_tagged": sum(r["tagged"] for r in rows),
        "result": outcome(rows),
    }


def screen(box: tuple, window: tuple, case_ids: set[str], expect: str) -> dict:
    """Every vessel with apparent-fishing events in a box and period: how many carry the
    case's expected GFW tag on at least one event."""
    lon0, lat0, lon1, lat1 = box
    ring = [[lon0, lat0], [lon1, lat0], [lon1, lat1], [lon0, lat1], [lon0, lat0]]
    found = events(
        {
            "startDate": window[0],
            "endDate": window[1],
            "geometry": {"type": "Polygon", "coordinates": [ring]},
        }
    )
    vessels: dict[str, dict] = {}
    for event in found:
        v = vessels.setdefault(
            event["vessel"]["id"], {"events": 0, "tagged": 0, "flag": event["vessel"]["flag"]}
        )
        v["events"] += 1
        v["tagged"] += tagged(event, expect)
    flagged = {k: v for k, v in vessels.items() if v["tagged"]}
    ranked = sorted(flagged.items(), key=lambda kv: (-kv[1]["tagged"], kv[0]))
    return {
        "box": box,
        "window": window,
        "expect": expect,
        "events": len(found),
        "events_tagged": sum(v["tagged"] for v in vessels.values()),
        "vessels": len(vessels),
        "vessels_tagged": len(flagged),
        "case_vessel_tagged": any(k in case_ids for k in flagged),
        "case_vessel_place": next(
            (i + 1 for i, (k, _) in enumerate(ranked) if k in case_ids), None
        ),
        "tagged": [
            {
                "vessel": f"Vessel {i + 1}",
                "flag": v["flag"],
                "events_tagged": v["tagged"],
                "events": v["events"],
                "adjudicated_case": k in case_ids,
            }
            for i, (k, v) in enumerate(ranked[:15])
        ],
    }


def main() -> None:
    private = OUT / "cases-private.json"
    if not private.exists():
        raise SystemExit(f"Missing {private}: the MMSI of each case, from the cited releases.")
    identities = json.loads(private.read_text(encoding="utf-8"))
    cases = []
    for case in CASES:
        mmsi = identities.get(case["key"], {}).get("mmsi")
        if not mmsi:
            print(f"case {case['key']}: no MMSI on file, skipped")
            continue
        result = replay(case, mmsi)
        cases.append(result)
        print(case["key"], case["title"], "|", result["gfw_ids_found"], "ids |",
              len(result["events"]), "events,", result["events_tagged"], "tagged |", result["result"])  # fmt: skip
    by_key = {c["key"]: c for c in CASES}
    screens = {}
    for key, box in SCREENS.items():
        if key not in identities:
            continue
        ids = set(vessel_ids(identities[key]["mmsi"]))
        window = SCREEN_WINDOWS.get(key, by_key[key]["window"])
        screens[key] = screen(box, window, ids, by_key[key]["expect"])
        print("screen", key, by_key[key]["title"], "|", screens[key]["vessels"], "vessels,",
              screens[key]["vessels_tagged"], "with the tag |", screens[key]["events"], "events,",
              screens[key]["events_tagged"], "tagged | case vessel place", screens[key]["case_vessel_place"])  # fmt: skip
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cases.json").write_text(
        json.dumps({"cases": cases, "screens": screens}, indent=1), encoding="utf-8"
    )
    print(f"wrote {OUT / 'cases.json'}")


if __name__ == "__main__":
    main()
