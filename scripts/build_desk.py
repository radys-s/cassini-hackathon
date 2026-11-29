"""Build the demo pages: Second Look (vessel leads) and the wider lead desk.

    uv run scripts/build_desk.py

Reads the outputs of the other scripts under data/ and writes app/index.html (Second
Look: slick-to-ship audit by day, plus the zone screening module), app/other.html (the
wider lead desk: coast at risk, land change) and app/kerch.html. All self-contained.

To show the demo, open the checked-in app/index.html: it needs no build. Rebuilding needs
the git-ignored survey files in data/slicks/; without them this script stops before it
writes anything. Each lead carries its source, its error and how
often a lead like it appears by chance. Nothing is invented here: a lead whose input file
is missing is left out and the script says so.

Inputs (run these first, see docs/oil-drift.md, docs/slick-leads.md, docs/ideas/border-triage.md):
    data/pairs/turow/                 scripts/s2_pair.py, s2_ndvi.py, border_triage.py
    data/drift/kerch2024/             scripts/drift_replay.py --ensemble, drift_observed.py, drift_map.py
    data/slicks/                      scripts/slick_survey.py (2, 4, 6, 12 h), slick_leads.py
"""

from __future__ import annotations

import base64
import io
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "desk_template.html"
LOOK_TEMPLATE = Path(__file__).resolve().parent / "second_look_template.html"
ATLAS_TEMPLATE = ROOT / "scripts" / "atlas_template.html"
APP = ROOT / "app"

S2 = "Copernicus Sentinel-2 L2A, 10 m (public COGs via Element84 Earth Search)"
S1 = "Copernicus Sentinel-1, 10 m radar"
CMEMS = "Copernicus Marine surface current (SMOC) and ECMWF wind via Open-Meteo, hourly, ~8 km"


def day(t: float) -> str:
    d = datetime.fromtimestamp(t, UTC)
    return f"{d.day} {d.strftime('%b %H:%M')}"


def png_uri(rgb: np.ndarray) -> str:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    buffer = io.BytesIO()
    plt.imsave(buffer, rgb, format="png")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()


def file_uri(path: Path) -> str:
    kind = "jpeg" if path.suffix.lower() in (".jpg", ".jpeg") else "png"
    return f"data:image/{kind};base64," + base64.b64encode(path.read_bytes()).decode()


def turow_leads() -> list[dict]:
    pair = ROOT / "data" / "pairs" / "turow"
    if not (pair / "leads.json").exists():
        print("skip land change: data/pairs/turow/leads.json is missing")
        return []
    import rasterio

    queue = json.loads((pair / "leads.json").read_text(encoding="utf-8"))
    meta = json.loads((pair / "meta.json").read_text(encoding="utf-8"))
    chips = {}
    for when in ("before", "after"):
        with rasterio.open(pair / f"{when}.tif") as src:
            names = src.descriptions
            rgb = np.stack([src.read(names.index(b) + 1) for b in ("red", "green", "blue")], -1)
        chips[when] = np.clip(rgb.astype(float) / 2500.0, 0, 1)

    def boxed(image: np.ndarray, bounds: list[int]) -> np.ndarray:
        """Draw the lead's pixel box; bounds are [col0, row0, col1, row1]."""
        out = image.copy()
        c0, r0, c1, r1 = bounds
        r1, c1 = min(r1, out.shape[0] - 1), min(c1, out.shape[1] - 1)
        colour = np.array([1.0, 0.24, 0.6])
        for t in range(2):
            out[max(r0 - t, 0), c0:c1] = colour
            out[min(r1 + t, out.shape[0] - 1), c0:c1] = colour
            out[r0:r1, max(c0 - t, 0)] = colour
            out[r0:r1, min(c1 + t, out.shape[1] - 1)] = colour
        return out

    # Area range of the top patch across thresholds, from docs/ideas/border-triage.md.
    documented_range = {1: (10.59, 20.01)}
    leads = []
    for item in queue[:3]:
        ha = item["area_m2"] / 10_000
        low_high = documented_range.get(item["id"])
        leads.append(
            {
                "id": f"land-{item['id']}",
                "domain": "Land change",
                "title": f"Vegetation loss, {ha:.1f} ha",
                "place": "Turów mine edge, Czech-Polish-German border",
                "when": "24 Jul 2021 to 21 Jul 2024",
                "summary": f"NDVI fell by {item['mean_change']:.2f} on average over "
                f"{item['pixel_count']} connected pixels (queue rank {item['id']} of {len(queue)}).",
                "facts": [
                    ["observed", f"Change footprint of {ha:.2f} ha at an NDVI threshold of 0.30"],
                ],
                "source": [
                    ["Sensor", S2],
                    ["Before", meta["before"]["id"] + ", " + item["before_timestamp"]],
                    ["After", meta["after"]["id"] + ", " + item["after_timestamp"]],
                    ["Valid pixels on both dates", "99.29 % of the window"],
                    ["Licence", "Copernicus Sentinel data, free and open"],
                ],
                "error": (
                    f"Area between {low_high[0]} and {low_high[1]} ha when the threshold moves "
                    "from 0.35 to 0.25; the patch stays in the same place."
                    if low_high
                    else "Area range across thresholds not computed for this patch."
                ),
                "chance": "Not measured: two dates only and no labelled set. Same-season "
                "scenes were chosen because harvest alone changes most farmland between June "
                "and August.",
                "confirm": [
                    "A second sensor (Sentinel-1) or a third date",
                    "Mining permit boundary and OpenStreetMap",
                    "A site visit with a geotagged photo",
                ],
                "figure": {
                    "type": "pair",
                    "before": png_uri(boxed(chips["before"], item["pixel_bounds"])),
                    "after": png_uri(boxed(chips["after"], item["pixel_bounds"])),
                    "caption": "Sentinel-2 true colour, 2021 (left) and 2024 (right). "
                    "The box is the lead's pixel footprint.",
                },
            }
        )
    return leads


def kerch_leads() -> list[dict]:
    out = ROOT / "data" / "drift" / "kerch2024"
    if not (out / "ensemble.json").exists():
        print("skip coast leads: data/drift/kerch2024/ensemble.json is missing")
        return []
    ens = json.loads((out / "ensemble.json").read_text(encoding="utf-8"))
    reported = {
        "Veselovka": "17 Dec, morning",
        "Blagoveshchenskaya": "17 Dec, morning",
        "Vityazevo": "17 Dec",
        "Anapa": "17 to 18 Dec",
        "Cape Takil (Crimea)": "after 20 Dec",
    }
    has_map = (out / "demo.html").exists()
    if has_map:
        (APP / "kerch.html").write_text(
            (out / "demo.html").read_text(encoding="utf-8"), encoding="utf-8"
        )
    leads = []
    for name, when_reported in reported.items():
        place = ens["places"][name]
        if not place["variants_reaching"]:
            continue
        window = f"{day(place['earliest_onset'])} to {day(place['latest_onset'])} UTC"
        leads.append(
            {
                "id": "coast-" + name.split()[0].lower(),
                "domain": "Coast at risk",
                "title": f"Inspect {name}",
                "place": "Black Sea coast south-east of the Kerch Strait",
                "when": f"Oil expected {window}",
                "summary": f"{place['variants_reaching']} of {place['variants']} model variants "
                f"bring oil ashore within 6 km of {name}.",
                "facts": [
                    ["predicted", f"Oil arrives {window}"],
                    ["reported", f"First sighting: {when_reported} 2024"],
                ],
                "source": [
                    [
                        "Release",
                        "45.0842 N, 36.5713 E from 15 Dec 2024 06:00 UTC (NOAA IncidentNews 10889; EGU25-6129)",
                    ],
                    ["Forcing", CMEMS],
                    ["Coastline", "ESA WorldCover 2021, used at about 50 m"],
                    [
                        "Model",
                        "2,000 particles, 8 variants (2 wind-drag ranges x 4 shoreline behaviours)",
                    ],
                ],
                "error": "Current error of 0.09 m/s per particle, fitted on two days of NOAA "
                "drifting buoys; on three held-out days the real buoy was inside the 95 % circle "
                "in 88-100 % of cases. Using that number in the Black Sea is an assumption.",
                "chance": f"{place['variants_reaching']} of {place['variants']} variants is a "
                "robustness check, not a probability. On open-ocean buoys the model did not beat "
                "'it stays where it is'.",
                "confirm": [
                    "Shoreline survey with geotagged photos",
                    "Next Sentinel-1 or Sentinel-2 pass",
                    "Reports from local authorities",
                ],
                "figure": {"type": "frame", "src": "kerch.html"} if has_map else None,
            }
        )
    obs_path = out / "observed.json"
    if obs_path.exists():
        obs = json.loads(obs_path.read_text(encoding="utf-8"))
        runs = obs["model"]["runs"]
        low = runs["current only"]["bearing_deg"]
        high = runs["oil default 1-3.5 % of wind"]["bearing_deg"]
        shot = ROOT / "docs" / "assets" / "drift-kerch-radar-check.jpg"
        leads.append(
            {
                "id": "radar-streak",
                "domain": "Slick on radar",
                "title": f"Dark streak, {obs['streak']['length_km']} km, at the wreck",
                "place": "South of the Kerch Strait",
                "when": obs["scene_time"],
                "summary": f"Streak heads {obs['streak']['bearing_deg']:.0f} deg; a modelled leak "
                f"from its western end heads {low:.0f} to {high:.0f} deg.",
                "facts": [
                    [
                        "observed",
                        (
                            f"Streak traced on the radar image, mean contrast "
                            f"{np.mean([p['contrast_db'] for p in obs['streak']['points']]):.1f} dB"
                        ),
                    ],
                    [
                        "predicted",
                        (
                            f"Leak plume towards {low:.0f} deg (current only) to "
                            f"{high:.0f} deg (with wind drag)"
                        ),
                    ],
                ],
                "source": [
                    ["Sensor", S1 + " (RTC via Microsoft Planetary Computer)"],
                    ["Scene", obs["scene"]["item"]],
                    ["Method", obs["streak"]["method"]],
                    ["Forcing", CMEMS],
                ],
                "error": "Directional agreement only, over about six hours. "
                + obs["streak"]["caveat"].capitalize()
                + ".",
                "chance": "Not measured. The comparison assumes the leak is at the western "
                "end; with the source at the other end the model would be wrong by about 180 deg.",
                "confirm": [
                    "The slick map of International Charter activation 937 (same acquisition)",
                    "A later radar pass",
                    "Position of the wreck from the salvage operation",
                ],
                "figure": {
                    "type": "image",
                    "src": file_uri(shot),
                    "caption": "Streak (pink) and modelled leak (blue) on the radar image.",
                }
                if shot.exists()
                else None,
            }
        )
    return leads


def slick_leads() -> tuple[list[dict], list[dict]]:
    out = ROOT / "data" / "slicks"
    table = []
    for hours in (2, 4, 6, 12):
        files = sorted(out.glob(f"survey-*-{hours}h.json"))
        if not files:
            continue
        s = json.loads(files[-1].read_text(encoding="utf-8"))
        table.append(
            {
                "hours": hours,
                "slicks": s["slicks"],
                "real": s["real_strong_with_drift"],
                "real_share": s["real_strong_with_drift"] / s["slicks"],
                "controls": s["controls"],
                "control_share": s["controls_strong_share_with_drift"],
            }
        )
    if not table:
        print("skip slick leads: no data/slicks/survey-*.json")
        return [], []
    longest = table[-1]
    chance = (
        f"Measured. With a {longest['hours']} h look-back a ship 'explains' at least 80 % of "
        f"{longest['real']} of {longest['slicks']} real detections, and of "
        f"{longest['control_share']:.0%} of {longest['controls']} control slicks shifted "
        "12-20 km away. A match here is no better than chance."
    )
    leads = []
    case = out / "3357603" / "leads.json"
    if case.exists():
        c = json.loads(case.read_text(encoding="utf-8"))
        top = c["leads"][0] if c["leads"] else None
        best = f"{top['slick_explained']:.0%}" if top else "0 %"
        picture = out / "3357603" / "map.png"
        leads.append(
            {
                "id": "slick-3357603",
                "domain": "Slick source",
                "title": "No ship runs along this slick"
                if not top or top["slick_explained"] < 0.5
                else f"{c['vessels_explaining_half_or_more']} ships match this slick; none is a finding",
                "place": "Kiel Bay, western Baltic",
                "when": c["slick"]["time"],
                "summary": f"{c['slick']['length_km']} km detection; the best of "
                f"{c['ais']['vessels_in_box']} ships explains {best} of it.",
                "facts": [
                    [
                        "observed",
                        (
                            f"Slick detection, machine confidence "
                            f"{c['slick']['machine_confidence']}, no human review"
                        ),
                    ],
                    [
                        "observed",
                        (
                            f"{c['ais']['vessels_in_box']} ships on AIS in the "
                            f"{c['ais']['hours_before_image']} h before the image"
                        ),
                    ],
                    ["predicted", "Each ship track carried to the image time with the drift model"],
                ],
                "source": [
                    ["Slick", "SkyTruth Cerulean detection " + str(c["slick"]["id"])],
                    ["Scene", c["slick"]["scene"]],
                    ["Ships", c["ais"]["source"]],
                    ["Forcing", CMEMS],
                ],
                "error": "A slick point counts as explained within 0.5 km + 0.18 m/s x the age "
                "of the track point, and only where the slick runs along the track (25 deg).",
                "chance": chance,
                "confirm": [
                    "A ship visible at the head of the slick in the same image",
                    "Port-state inspection records",
                    "A sample from the water",
                ],
                "figure": {
                    "type": "image",
                    "src": file_uri(picture),
                    "caption": "Slick (pink), ship tracks as sailed (dotted) and carried "
                    "to the image time (solid). Vessel names are pseudonyms.",
                }
                if picture.exists()
                else None,
            }
        )
    return leads, table


# Days whose protocol was committed before the run (docs/slick-stratify.md, docs/slick-leads.md)
BLIND_DAYS = {"2024-06-24", "2024-09-16", "2024-10-15", "2024-07-30", "2024-08-06", "2024-03-20"}
# Days shown on the page, first one opens by default. Further surveyed days are added here
# only once their whole pre-registered batch has finished (docs/slick-leads.md).
PAGE_DAYS = (
    "2024-06-24",
    "2024-05-19",
    "2024-09-16",
    "2024-10-15",
    "2024-07-30",
    "2024-08-06",
    "2024-03-20",
)


def survey_days(folder: Path | None = None, only: tuple[str, ...] | None = PAGE_DAYS) -> list[dict]:
    """One entry per surveyed day (12 h look-back), straight from the survey. `only` lists
    the days to show, in order; None takes every survey file, newest first."""
    days = []
    folder = folder or ROOT / "data" / "slicks"
    if only is None:
        paths = sorted(folder.glob("survey-*-12h.json"), reverse=True)
    else:
        paths = [folder / f"survey-{d}-12h.json" for d in only]
        paths = [p for p in paths if p.exists()]
    for path in paths:
        s = json.loads(path.read_text(encoding="utf-8"))
        level = s["strong_match_level"]
        rows = [
            {
                "id": r["id"],
                "time": r["time"],
                "length_km": r["length_km"],
                "confidence": r["machine_confidence"],
                "vessels_nearby": r["vessels_nearby"],
                "real": r["best_with_drift"],
                "controls": r["controls_with_drift"],
            }
            for r in s["rows"]
        ]
        days.append(
            {
                "date": s["date"],
                "blind": s["date"] in BLIND_DAYS,
                "level": level,
                "lookback_hours": s["lookback_hours"],
                "slicks": len(rows),
                "real_strong": sum(r["real"] >= level for r in rows),
                "controls": sum(len(r["controls"]) for r in rows),
                "controls_strong": sum(c >= level for r in rows for c in r["controls"]),
                "rows": rows,
            }
        )
    if not days:
        print("skip slick audit: no data/slicks/survey-*-12h.json")
    return days


def pooled_summary() -> dict | None:
    """All surveyed days together (scripts/slick_pool.py) and the endpoint rule
    (scripts/slick_endpoint.py). Left out when either file is missing."""
    folder = ROOT / "data" / "slicks"
    pooled, endpoint = folder / "pooled-all7.json", folder / "endpoint-new5.json"
    if not (pooled.exists() and endpoint.exists()):
        print("pooled summary left out: run scripts/slick_pool.py and scripts/slick_endpoint.py")
        return None
    a = json.loads(pooled.read_text(encoding="utf-8"))
    e = json.loads(endpoint.read_text(encoding="utf-8"))
    return {
        "days": len(a["days"]),
        "slicks": a["slicks"],
        "real_strong": a["real_strong"],
        "controls": a["controls"],
        "controls_strong": a["controls_strong"],
        "image_times": a["image_times"],
        "paired_gap": a["paired_gap"],
        "paired_gap_95": a["interval_95"]["paired_gap"],
        "beats_control": a["beats_control"],
        "beats_control_95": a["interval_95"]["beats_control"],
        "endpoint": {
            "days": len(e["days"]),
            "paired": e["paired_slicks"],
            "real_hits": e["real_hits_paired"],
            "controls": e["controls"],
            "control_hits": e["control_hits"],
            "p": e["permutation_p"],
            "verdict": e["verdict"],
        },
    }


def exercise_module() -> dict | None:
    """SIMULATED exercise cases and the held-out shortlist numbers
    (scripts/slick_likelihood.py planted <days> --seed 1 --scenes 3)."""
    files = sorted((ROOT / "data" / "slicks").glob("lik-planted-seed1-*.json"))
    if not files:
        print("exercise module left out: no data/slicks/lik-planted-seed1-*.json")
        return None
    rows = [r for f in files for r in json.loads(f.read_text(encoding="utf-8"))]
    young = [r for r in rows if r["age_h"] < 4]

    def within(items: list[dict], k: int) -> int:
        return sum(r["true_rank"] is not None and r["true_rank"] <= k for r in items)

    cases = [
        {
            "day": r["day"],
            "age_h": r["age_h"],
            "length_km": r["length_km"],
            "vessels_nearby": r["vessels_nearby"],
            "true_rank": r["true_rank"],
            **r["scene"],
        }
        for r in rows
        if "scene" in r
    ]
    return {
        "planted": len(rows),
        "days": len(files),
        "median_nearby": float(np.median([r["vessels_nearby"] for r in rows])),
        "top": {str(k): within(rows, k) for k in (1, 3, 5, 10, 20)},
        "young": len(young),
        "young_top": {str(k): within(young, k) for k in (1, 3, 5, 10, 20)},
        "cases": cases,
    }


def port_module() -> dict | None:
    """Port call check card (scripts/port_call.py)."""
    card = ROOT / "data" / "portcall" / "card.json"
    if not card.exists():
        print("port call module left out: run scripts/port_call.py")
        return None
    return json.loads(card.read_text(encoding="utf-8"))


def sweep_module() -> list[dict] | None:
    """Whole-region sweeps (scripts/port_sweep.py): the development region first, then
    any held-out region."""
    folder = ROOT / "data" / "portcall"
    files = [folder / "sweep.json", *sorted(folder.glob("sweep-*.json"))]
    sweeps = [json.loads(f.read_text(encoding="utf-8")) for f in files if f.exists()]
    if not sweeps:
        print("port sweep module left out: run scripts/port_sweep.py")
        return None
    return sweeps


def cases_module() -> dict | None:
    """Blind replay of slicks whose source SkyTruth's analysts named
    (scripts/slick_case.py). Uses the registered with-drift results when every case has
    one, otherwise the declared no-drift run."""
    folder = ROOT / "data" / "slicks"
    plain = {f.stem: f for f in folder.glob("case-*.json") if f.stem.count("-") == 1}
    nodrift = {f.stem[: -len("-nodrift")]: f for f in folder.glob("case-*-nodrift.json")}
    if not nodrift and not plain:
        print("real cases module left out: run scripts/slick_case.py")
        return None
    drift_on = bool(plain) and set(nodrift) <= set(plain)
    files = plain if drift_on else nodrift
    rows = [json.loads(f.read_text(encoding="utf-8")) for _, f in sorted(files.items())]
    rows.sort(key=lambda r: r["image_utc"])
    ranked = [r for r in rows if r["vessels_within_reach"] > 0]

    def first(items: list[dict], k: int) -> int:
        return sum((r["reported_rank_likelihood"] or 99) <= k for r in items)

    crowded = [r for r in ranked if r["vessels_within_reach"] >= 10]
    controls = [c for r in ranked for c in r["controls"]]

    def region(r: dict) -> str:
        return "US waters, 2023 (NOAA AIS)" if r["box"][0] < -30 else "Norway, 2023 to 2025"

    sets = []
    for name in sorted({region(r) for r in rows}):
        part = [r for r in rows if region(r) == name]
        can = [r for r in part if r["vessels_within_reach"] > 0]
        sets.append(
            {
                "name": name,
                "total": len(part),
                "ranked": len(can),
                "present": sum(r["reported_in_ais"] for r in can),
                "top1": first(can, 1),
                "top3": first(can, 3),
            }
        )
    replica = folder / "cases-summary-drift-tomas.json"
    with_drift = None
    if replica.exists():  # the registered with-drift run, done on a teammate's machine
        block = json.loads(replica.read_text(encoding="utf-8"))["all"]
        with_drift = {
            "present": block["named_vessel_in_open_ais"],
            "top1": block["likelihood_top1"],
            "top3": block["likelihood_top3"],
        }
    return {
        "drift_applied": drift_on,
        "with_drift": with_drift,
        "sets": sets,
        "total": len(rows),
        "no_ais": sum(r["vessels_in_fetch"] == 0 for r in rows),
        "none_in_reach": sum(
            r["vessels_in_fetch"] > 0 and r["vessels_within_reach"] == 0 for r in rows
        ),
        "ranked": len(ranked),
        "named_in_ais": sum(r["reported_in_ais"] for r in ranked),
        "top1": first(ranked, 1),
        "top3": first(ranked, 3),
        "crowded": len(crowded),
        "crowded_top1": first(crowded, 1),
        "crowded_median": float(np.median([r["vessels_within_reach"] for r in crowded]))
        if crowded
        else 0,
        "most_vessels": max((r["vessels_within_reach"] for r in ranked), default=0),
        "coincident": sum(r["skytruth_label"] == "Vessel, coincident" for r in ranked),
        "controls": len(controls),
        "controls_strong": sum(c["best_coverage"] >= 0.8 for c in controls),
        "real_strong": sum(r["coverage_strong"] > 0 for r in ranked),
        "beats_controls": sum(
            bool(r["likelihood_top"])
            and r["likelihood_top"][0]["score"] > max(c["top"] for c in r["controls"])
            for r in ranked
        ),
        "cases": [
            {
                "id": r["case"],
                "image_utc": r["image_utc"],
                "length_km": r["length_km"],
                "label": r["skytruth_label"],
                "vessels": r["vessels_within_reach"],
                "named_in_ais": r["reported_in_ais"],
                "rank": r["reported_rank_likelihood"],
                **r["scene"],
            }
            for r in ranked
            if "scene" in r
        ],
    }


def fishing_cases_module() -> dict | None:
    """Adjudicated fishing cases against GFW's event feed (scripts/gfw_cases.py)."""
    path = ROOT / "data" / "gfw" / "cases.json"
    if not path.exists():
        print("fishing cases module left out: run scripts/gfw_cases.py")
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def zone_module() -> dict | None:
    """Area screening near a protected zone. Numbers from scripts/mpa_grid_review.py."""
    picture = ROOT / "docs" / "assets" / "galapagos-boundary-review.png"
    if not picture.exists():
        print("skip zone module: docs/assets/galapagos-boundary-review.png is missing")
        return None
    events = None
    summary = ROOT / "data" / "gfw" / "zone-events-2021.json"
    if summary.exists():
        e = json.loads(summary.read_text(encoding="utf-8"))
        events = {
            "year": e["year"],
            "events": e["events"],
            "vessels": e["vessels"],
            "tagged": e["position_inside"],
            "inside": e["of_those_box_wholly_inside"],
            "across": e["of_those_box_reaches_across"],
            "reported": e["gfw_reported_tag_by_box_relation"],
        }
    else:
        print("zone module: no data/gfw/zone-events-2021.json, record-level table left out")
    return {
        "events": events,
        "overlap": 108,
        "crossing": 80,
        "inside": 28,
        "north_overlap": 45,
        "north_inside": 21,
        "figure": file_uri(picture),
    }


# Where the map goes for a fishing case with no event to show (lon, lat of the named area).
FISHING_PLACES = {
    "A": (-5.6, 57.9),
    "B": (-9.75, 48.42),
    "C": (-0.47, 50.23),
    "D": (-10.52, 51.44),
    "E": (-15.1, 56.5),
    "F": (2.5, 54.7),
}


# A fresh detection is shown as a lead only if the best ship's fit score reaches this.
# Chosen on 28 Nov AFTER looking at the data: below about 1.0 the best track typically
# lies kilometres from the slick, while 23 of the 24 checked cases where our first ship
# agrees with SkyTruth score 1.29 or more. A display rule, not a validated threshold.
LEAD_FIT = 1.0


# Radar objects smaller than this are not shown: on 28 Nov the 2 to 4 pixel ones were
# mostly skerries and sea clutter near the coast (86 in one Lofoten box). Chosen after
# looking at the pictures; it also hides small boats.
RADAR_MIN_PIXELS = 5


def modelled_drift(case_id: int, fresh: bool) -> list[dict]:
    """Ships of the with-drift run of a case, if one exists: each track there is where a
    discharge from that ship would have drifted to by image time (wind and current,
    modelled). Looked for in our own results first, then in a teammate's export of the
    same run (data/slicks/from-tomas-drift/, git-ignored)."""
    folder = ROOT / "data" / "slicks"
    name = f"{'fresh' if fresh else 'case'}-{case_id}.json"
    for f in (folder / name, folder / "from-tomas-drift" / name):
        if f.exists():
            r = json.loads(f.read_text(encoding="utf-8"))
            if r.get("drift_applied") and "scene" in r:
                return r["scene"]["ships"]
    return []


def track_gap_km(a: list, b: list) -> float:
    """Mean distance from the points of track `a` to the nearest point of track `b`."""
    k = math.cos(math.radians(a[0][1]))
    return sum(
        min(math.hypot((p[0] - q[0]) * 111.2 * k, (p[1] - q[1]) * 111.2) for q in b) for p in a
    ) / len(a)


def pair_by_shape(ships: list[dict], others: list[dict], reach_km: float = 8.0) -> dict[int, int]:
    """Index of each displayed ship -> index of the same ship in another run's list.

    Ships carry no identity and their letters are local to each run, so runs are paired by
    track shape. A pair is accepted only if each is the other's nearest track, they lie
    within `reach_km`, and the next-nearest track is at least 1.5 times farther.
    """
    gap = {
        (i, j): track_gap_km(d["track"], s["track"])
        for i, s in enumerate(ships)
        if len(s["track"]) > 1
        for j, d in enumerate(others)
        if len(d["track"]) > 1
    }
    pairs = {}
    for i in range(len(ships)):
        mine = sorted((g, j) for (a, j), g in gap.items() if a == i)
        if not mine or mine[0][0] > reach_km:
            continue
        if len(mine) > 1 and mine[1][0] < 1.5 * mine[0][0]:
            continue
        j = mine[0][1]
        theirs = sorted((g, a) for (a, b), g in gap.items() if b == j)
        if theirs[0][1] == i and (len(theirs) == 1 or theirs[1][0] >= 1.5 * theirs[0][0]):
            pairs[i] = j
    return pairs


def with_drift(ships: list[dict], drifted: list[dict]) -> list[dict]:
    """Attach the modelled (current only) track of another run to the same displayed ship:
    a modelled track is its sailed track moved by a few kilometres."""
    pairs = pair_by_shape(ships, drifted)
    return [
        {**s, "drift": drifted[pairs[i]]["track"]} if i in pairs else s for i, s in enumerate(ships)
    ]


WIND_VARIANTS = ("wind1", "wind2", "wind3", "wind4")  # 1 to 4 % of the 10 m wind


def _span(values: list) -> str | None:
    """'0.4' or '0.3 to 0.9' for the page."""
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    return f"{values[0]}" if values[0] == values[-1] else f"{values[0]} to {values[-1]}"


def with_variants(case: dict) -> dict:
    """Attach the drift variants of one case (data/slicks/drift-variants/case-<id>.json):
    the same ships carried by the current alone and by the current plus 1 to 4 % wind.

    The file's ships have a key that is the same in every variant. Its "none" variant is
    the sailed track, so it is paired to the displayed ships by shape (the tracks are the
    same, reach 0.5 km) and the other variants follow by key.
    """
    f = ROOT / "data" / "slicks" / "drift-variants" / f"case-{case['id']}.json"
    if not f.exists():
        return case
    doc = json.loads(f.read_text(encoding="utf-8"))
    variants = doc["variants"]
    if "none" not in variants:
        return case
    base = variants["none"]["ships"]
    # Type and length each ship declares on AIS (slick_ship_types.py), by the same key.
    types = ROOT / "data" / "slicks" / "ship-types" / f"case-{case['id']}.json"
    kinds = json.loads(types.read_text(encoding="utf-8"))["ships"] if types.exists() else {}
    pairs = pair_by_shape(case["ships"], base, reach_km=0.5)
    by_key = {
        name: {s["key"]: s["track"] for s in v["ships"] if len(s["track"]) > 1}
        for name, v in variants.items()
    }
    # Fit v2 (slick_fit2.py): the score with modelled drift and the ship's type, by key.
    second = ROOT / "data" / "slicks" / "fit2" / f"case-{case['id']}.json"
    fit2 = json.loads(second.read_text(encoding="utf-8")) if second.exists() else {}
    by_fit2 = {s["key"]: s for s in fit2.get("ships", [])}
    ships, labels = [], {}
    for i, s in enumerate(case["ships"]):
        key = base[pairs[i]]["key"] if i in pairs else None
        s = dict(s)
        if key is not None and key in by_key.get("current", {}):
            s["drift"] = by_key["current"][key]
        fan = [
            {"pct": int(name[4:]), "track": by_key[name][key]}
            for name in WIND_VARIANTS
            if key is not None and key in by_key.get(name, {})
        ]
        if fan:
            s["wind"] = fan
        if key is not None:
            labels[key] = s["label"]
            if key in by_fit2:
                f2 = by_fit2[key]
                s["fit2"] = {"v2": f2["fit_v2"], "drift": f2["fit_drift"], "weight": f2["type_weight"]}  # fmt: skip
        declared = kinds.get(key)
        if declared:
            s["kind"] = declared.get("label")
            s["length_m"] = declared.get("length_m")
            s["unlikely"] = bool(declared.get("unlikely"))
        ships.append(s)
    shown = {}
    for mode, names in (("none", ("none",)), ("current", ("current",)), ("wind", WIND_VARIANTS)):
        have = [variants[n] for n in names if n in variants]
        gap = _span([v.get("mean_gap_km") for v in have])
        if gap:
            shown[mode] = {
                "gap_km": gap,
                "reference_rank": _span([v.get("reference_rank") for v in have]),
                "top_keys": sorted({v["top_key"] for v in have if v.get("top_key")}),
            }
    # Which current and wind data the modelled lines used; the page names it.
    forcing = "hycom" if "HYCOM" in doc.get("forcing", "") else "smoc"
    out = {**case, "ships": ships, "variants": shown, "forcing": forcing}
    # Ship positions every few minutes around the image time (slick_timeline.py), for the
    # time slider. A keyed ship takes the letter of the displayed ship it was paired to.
    if by_fit2:
        out["fit2_drift"] = bool(fit2.get("drift"))
    timed = ROOT / "data" / "slicks" / "timeline" / f"case-{case['id']}.json"
    if timed.exists():
        t = json.loads(timed.read_text(encoding="utf-8"))
        moving = [{"label": labels.get(s["key"]), "p": s["p"]} for s in t["ships"]]
        if moving:
            out["timeline"] = {
                "step_min": t["step_min"],
                "from_min": t["from_min"],
                "after_h": t["after_h"],
                "ships": moving,
            }
    return out


def atlas(look: dict) -> dict | None:
    """Data for the map-first page (app/atlas.html): the same results as the desk, with
    coordinates instead of embedded pictures. Copies the unmarked Sentinel-2 overlays next
    to the page."""
    if not (look["sweep"] and look["cases"] and look["fishing"]):
        print("atlas left out: needs the port sweep, the real cases and the fishing cases")
        return None
    target = APP / "atlas-img"
    target.mkdir(exist_ok=True)
    ports = []
    for sweep in look["sweep"]:
        passes = []
        for q in sweep["passes"]:
            if "overlay" not in q:
                print("atlas left out: rerun scripts/port_sweep.py for the map overlays")
                return None
            source = ROOT / "data" / "portcall" / q["overlay"]
            (target / q["overlay"]).write_bytes(source.read_bytes())
            passes.append(
                {
                    "day": q["day"],
                    "pass_utc": q["pass_utc"],
                    "overlay": q["overlay"],
                    "corners": q["corners"],
                    "summary": q["summary"],
                    "vessels": [
                        {k: v[k] for k in ("lon", "lat", "verdict", "length_m", "type")}
                        for v in q["vessels"]
                    ],
                    "objects": [
                        {
                            "lon": o["lon"],
                            "lat": o["lat"],
                            "extent_m": o["extent_m"],
                            "pixels": o["pixels"],
                            "vessel": o["vessel"] is not None,
                        }
                        for o in q["objects"]
                    ],
                }
            )
        ports.append(
            {
                "region": sweep["region"],
                "role": sweep.get("role", "development"),
                "bbox": sweep["bbox"],
                "controls": sweep["empty_position_controls"],
                "passes": passes,
            }
        )
    fishing = {
        "screens": {
            k: {"vessels": v["vessels"], "vessels_tagged": v["vessels_tagged"]}
            for k, v in look["fishing"]["screens"].items()
        },
        "cases": [{**c, "where": FISHING_PLACES[c["key"]]} for c in look["fishing"]["cases"]],
    }
    # Fresh detections ranked as leads (scripts/slick_case.py --fresh N): no reference answer,
    # so they are listed apart from the checked cases and never counted in any score.
    fresh, scan = [], None
    manifest = ROOT / "data" / "slicks" / "fresh-list.json"
    if manifest.exists():  # only the ids of the latest scan, never older files left on disk
        scan = json.loads(manifest.read_text(encoding="utf-8"))
        if isinstance(scan, list):  # written by the first version of the scan
            stamp = datetime.fromtimestamp(manifest.stat().st_mtime, UTC)
            scan = {"scanned_utc": f"{stamp:%Y-%m-%d %H:%M}", "days": 7, "ids": scan}
    for case_id in scan["ids"] if scan else []:
        f = ROOT / "data" / "slicks" / f"fresh-{case_id}-nodrift.json"
        if not f.exists():
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        if "scene" in r and r["scene"]["ships"] and r["likelihood_top"][0]["score"] >= LEAD_FIT:
            fresh.append(
                {
                    "id": r["case"],
                    "image_utc": r["image_utc"],
                    "length_km": r["length_km"],
                    "label": "not reviewed",
                    "vessels": r["vessels_within_reach"],
                    "named_in_ais": False,
                    "rank": None,
                    "fresh": True,
                    "top_score": r["likelihood_top"][0]["score"],
                    **r["scene"],
                }
            )
    fresh.sort(key=lambda c: c["image_utc"], reverse=True)
    for c in fresh:
        for ship in c["ships"]:
            ship["is_source"] = False  # Cerulean's own guess is not shown as an answer
    # Detections in Danish waters ranked with the Danish AIS archive (slick_case.py --dk):
    # a pilot outside the reviewed pool. Leads only, never counted in any score.
    pilot, listing = [], ROOT / "data" / "slicks" / "dk-list.json"
    for case_id in (
        json.loads(listing.read_text(encoding="utf-8"))["ids"] if listing.exists() else []
    ):
        f = ROOT / "data" / "slicks" / f"dk-{case_id}-nodrift.json"
        if not f.exists():
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        if "scene" in r and r["scene"]["ships"] and r["likelihood_top"][0]["score"] >= LEAD_FIT:
            pilot.append(
                {
                    "id": r["case"],
                    "image_utc": r["image_utc"],
                    "length_km": r["length_km"],
                    "label": "not reviewed",
                    "vessels": r["vessels_within_reach"],
                    "named_in_ais": False,
                    "rank": None,
                    "fresh": True,  # shown the way fresh leads are: no reference, no score
                    "region": "Danish waters",
                    "top_score": r["likelihood_top"][0]["score"],
                    **r["scene"],
                }
            )
    for c in pilot:
        for ship in c["ships"]:
            ship["is_source"] = False
    cases = fresh + pilot + [dict(c) for c in look["cases"]["cases"]]
    for c in cases:  # next port of call of the best-ranked ships (scripts/slick_ports.py)
        port_file = ROOT / "data" / "slicks" / f"ports-{c['id']}.json"
        if not port_file.exists():
            continue
        by_label = {
            r["label"]: r["port"] for r in json.loads(port_file.read_text(encoding="utf-8"))
        }
        c["ships"] = [{**s, "port": by_label.get(s["label"])} for s in c["ships"]]
        stamp = datetime.fromtimestamp(port_file.stat().st_mtime, UTC)
        c["ports_checked"] = f"{stamp:%Y-%m-%d %H:%M}"  # when the register was read
    for c in cases:  # what the radar image itself shows (scripts/slick_radar.py)
        run = ROOT / "data" / "slicks" / f"radar-{c['id']}.json"
        if run.exists():
            r = json.loads(run.read_text(encoding="utf-8"))
            c["radar"] = {
                "image_utc": r["image"]["datetime"][:16].replace("T", " "),
                "other_pass": (r["fixed_checked_against"] or "")[:10],
                "reporting": r["vessels_reporting"],
                "objects": [
                    [
                        o["lon"],
                        o["lat"],
                        "fixed" if o["fixed"] else o["ais"],
                        o["km_to_slick"],
                    ]
                    for o in r["objects"]
                    if o["pixels"] >= RADAR_MIN_PIXELS
                ],
            }
    for c in cases:  # chance check per slick (scripts/slick_chance.py)
        run = ROOT / "data" / "slicks" / f"chance-{c['id']}.json"
        if run.exists():
            r = json.loads(run.read_text(encoding="utf-8"))
            if r["copies"]:
                c["chance"] = {"as_good": r["as_good"], "of": r["copies"]}
    for c in cases:  # how sure SkyTruth itself is of its best candidate (score only)
        listed = ROOT / "data" / "slicks" / f"case-{c['id']}-sources.json"
        if c.get("fresh") or not listed.exists():
            continue
        rows = [r for r in json.loads(listed.read_text()) if r["source_type"] == "VESSEL"]
        if rows:
            best = min(rows, key=lambda r: r["source_rank"])
            c["ref_score"] = round(best["source_collated_score"], 2)
            c["ref_listed"] = len(rows)
    for c in cases:
        c["ships"] = with_drift(c["ships"], modelled_drift(c["id"], bool(c.get("fresh"))))
    cases = [with_variants(c) for c in cases]
    slicks = {
        **look["cases"],
        "cases": cases,
        "drift_cases": sum(any("drift" in s for s in c["ships"]) for c in cases),
        "fresh": len(fresh),
        "pilot": len(pilot),
        "fresh_scan": {k: scan[k] for k in ("scanned_utc", "days")} if scan else None,
        "fresh_scanned": len(scan["ids"]) if scan else 0,
        "fit_min": LEAD_FIT,
    }
    # Every Cerulean detection worldwide in one week (scripts/slick_world.py): context on
    # the globe. Unreviewed, and no ships are ranked for them.
    second = ROOT / "data" / "slicks" / "fit2" / "summary.json"
    if second.exists():
        s2 = json.loads(second.read_text(encoding="utf-8"))
        slicks["fit2"] = {
            "cases": s2["reviewed_with_reference_in_ais"],
            "first": s2["fit_v2"]["first"],
            "top3": s2["fit_v2"]["top_three"],
            "sailed_first": s2["as_sailed"]["first"],
            "sailed_top3": s2["as_sailed"]["top_three"],
        }
    world_file = ROOT / "data" / "slicks" / "world-week.json"
    if world_file.exists():
        world = json.loads(world_file.read_text(encoding="utf-8"))
        slicks["world"] = {
            **{k: world[k] for k in ("from", "to", "read_utc", "count", "tiers", "rule")},
            "with_vessel_candidate": world["with_vessel_candidate"],
            # lon, lat, tier (h/m/l), length km
            "points": [[p[0], p[1], p[2][0], p[3]] for p in world["points"]],
        }
    # One simulated example (scripts/simulated_case.py), added after every count above so it is
    # in no number on the page. The page labels it as simulated wherever it shows.
    sys.path.insert(0, str(Path(__file__).resolve().parent))  # also when imported by the tests
    from simulated_case import simulated_case

    slicks["cases"] = [simulated_case(), *slicks["cases"]]
    return {"built": look["built"], "ports": ports, "slicks": slicks, "fishing": fishing}


def main() -> None:
    APP.mkdir(exist_ok=True)
    built = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    look = {
        "built": built,
        "days": survey_days(),
        "pooled": pooled_summary(),
        "exercise": exercise_module(),
        "port": port_module(),
        "fishing": fishing_cases_module(),
        "cases": cases_module(),
        "sweep": sweep_module(),
        "zone": zone_module(),
    }
    if not look["days"]:
        # data/ is git-ignored: on a clean checkout there is nothing to build from, and
        # writing would replace the checked-in page with an empty one.
        raise SystemExit(
            "No data/slicks/survey-*-12h.json found, app/index.html left untouched. "
            "Open the checked-in app/index.html, or run scripts/slick_survey.py first."
        )
    html = LOOK_TEMPLATE.read_text(encoding="utf-8").replace(
        "/*DATA*/null", json.dumps(look, separators=(",", ":"))
    )
    (APP / "index.html").write_text(html, encoding="utf-8")
    print(
        f"wrote {APP / 'index.html'}: {len(look['days'])} surveyed days, "
        f"zone module {'on' if look['zone'] else 'off'}, {len(html) / 1e6:.1f} MB"
    )

    data = atlas(look)
    if data:
        html = ATLAS_TEMPLATE.read_text(encoding="utf-8").replace(
            "/*DATA*/null", json.dumps(data, separators=(",", ":"))
        )
        (APP / "atlas.html").write_text(html, encoding="utf-8")
        print(f"wrote {APP / 'atlas.html'}: {len(html) / 1e6:.1f} MB")

    slicks, table = slick_leads()
    leads = [*kerch_leads(), *slicks, *turow_leads()]
    for lead in leads:
        lead["status"] = "unverified"
    data = {"built": built, "leads": leads, "chance_table": table}
    html = TEMPLATE.read_text(encoding="utf-8").replace(
        "/*DATA*/null", json.dumps(data, separators=(",", ":"))
    )
    (APP / "other.html").write_text(html, encoding="utf-8")
    kinds = sorted({lead["domain"] for lead in leads})
    print(
        f"wrote {APP / 'other.html'}: {len(leads)} leads ({', '.join(kinds)}), "
        f"{len(html) / 1e6:.1f} MB"
    )


if __name__ == "__main__":
    main()
