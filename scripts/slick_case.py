"""Blind replay of slicks whose source SkyTruth's analysts named: do our frozen scorers
rank the same ship?

    uv run scripts/slick_case.py            # every analyst-labelled vessel slick
    uv run scripts/slick_case.py 3474746    # one detection
    uv run scripts/slick_case.py --no-drift # same, tracks left where the ships sailed
    uv run scripts/slick_case.py --us --no-drift  # 2023 cases in US waters, NOAA AIS
    uv run scripts/slick_case.py --fresh 30       # detections of the last 30 days, as leads
    uv run scripts/slick_case.py --fresh 7 --drift 5733933  # chosen leads again, with drift

Cases: SkyTruth Cerulean detections in the box -2,56,32,72 from 2023 to 2025 whose analyst
label contains "Vessel" (coincident, recent, old) and that carry a source vessel. One of
them, 3474746 (Sentinel-1, 2024-01-23 17:20:18 UTC, Norwegian Sea), was reported publicly
(SkyTruth blog, 6 October 2025). The reference answer is SkyTruth's attribution (their AIS
matcher plus an analyst), not a court finding and not ground truth. Cerulean lists several
candidate vessels per slick; the reference used here is its best-ranked vessel candidate
only.

The replay ranks every vessel the open Norwegian AIS shows near the slick in the 12 hours
before the image with the two scorers frozen at commit 7988348 (coverage score and the
likelihood-inspired ranking), and scores shifted control slicks the same way. The source
named by SkyTruth is read only after the ranking is done, to report its rank. A case whose
named vessel is missing from the open AIS counts as a miss.

AIS: Norwegian Coastal Administration, Kystdatahuset open API (no login). Writes
data/slicks/case-<id>.json per case and data/slicks/cases-summary.json, with pseudonymised
vessels.
"""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import sys
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import requests

from cassini import drift_data, slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
SOURCES = "https://api.cerulean.skytruth.org/collections/public.source_plus/items"
KYST = "https://kystdatahuset.kystverket.no/ws/api/ais/positions/within-bbox-time"
CASES_BOX = "-2,56,32,72"
CASES_PERIOD = "2023-01-01T00:00:00Z/2025-12-31T23:59:59Z"
NOAA = "https://coast.noaa.gov/htdata/CMSP/AISDataHandler"
US_BOXES = ((-98.0, 18.0, -65.0, 46.0), (-130.0, 30.0, -116.0, 49.0))
REFERENCE = "cerulean best-ranked vessel candidate"  # what a hit is scored against
VESSEL_CLASSES = (5, 6, 7, 8)  # Vessel; Vessel, old; Vessel, recent; Vessel, coincident
LOOKBACK_H = 12.0
BOX_DEG = (0.5, 0.4)
MARGIN_DEG = (0.9, 0.6)  # AIS and currents are fetched this far beyond the slick
SHIFTS_KM = (12.0, 20.0)
STRONG = 0.8


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def to_tracks(rows: list[list]) -> dict[str, dict]:
    """Kystdatahuset rows (mmsi, time, lon, lat, cog, sog, ...) as tracks by vessel."""
    by_vessel: dict[str, list] = {}
    for row in rows:
        t = datetime.fromisoformat(row[1]).replace(tzinfo=UTC).timestamp()
        by_vessel.setdefault(str(row[0]), []).append((t, row[3], row[2], row[5]))
    tracks = {}
    for mmsi, fixes in by_vessel.items():
        fixes = sorted(set(fixes))
        t, lat, lon, sog = (np.array(column, dtype=float) for column in zip(*fixes, strict=True))
        tracks[mmsi] = {
            "t": t,
            "lat": lat,
            "lon": lon,
            "sog": sog,
            "length_m": None,
            "ship_type": "unknown",
        }
    return tracks


def fetch_ais(box: tuple, t_from: float, t_to: float, cache: Path) -> list[list]:
    """All positions in the box between two times, one hour per request."""
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    rows = []
    start = datetime.fromtimestamp(t_from, UTC)
    end = datetime.fromtimestamp(t_to, UTC) + timedelta(minutes=1)
    while start < end:
        stop = min(start + timedelta(hours=1), end)
        r = requests.post(
            KYST,
            json={
                "bbox": ",".join(str(v) for v in box),
                "start": start.strftime("%Y%m%d%H%M"),
                "end": stop.strftime("%Y%m%d%H%M"),
                "minSpeed": 0,
            },
            timeout=300,
        )
        r.raise_for_status()
        body = r.json()
        if not body.get("success"):
            raise SystemExit(f"AIS request failed: {body.get('msg')}")
        rows += body["data"]
        start = stop
    cache.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def fetch_noaa(box: tuple, t_from: float, t_to: float, cache: Path) -> list[list]:
    """The same rows as fetch_ais, from NOAA MarineCadastre's daily file for US waters
    (one file per UTC day; the look-back must not cross midnight)."""
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    day = datetime.fromtimestamp(t_to, UTC)
    if datetime.fromtimestamp(t_from, UTC).date() != day.date():
        raise ValueError("look-back crosses midnight: two NOAA files would be needed")
    name = f"AIS_{day:%Y_%m_%d}.zip"
    local = ROOT / "data" / "ais" / "noaa" / name
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        with requests.get(f"{NOAA}/{day:%Y}/{name}", stream=True, timeout=600) as r:
            r.raise_for_status()
            part = local.with_suffix(".part")
            with part.open("wb") as out:
                for chunk in r.iter_content(1 << 20):
                    out.write(chunk)
            part.replace(local)
    start, stop = (
        datetime.fromtimestamp(t, UTC).strftime("%Y-%m-%dT%H:%M:%S") for t in (t_from, t_to)
    )
    rows = []
    with zipfile.ZipFile(local) as archive, archive.open(archive.namelist()[0]) as raw:
        for row in csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace")):
            if not start <= row["BaseDateTime"] <= stop:
                continue
            lat, lon = float(row["LAT"]), float(row["LON"])
            if box[0] <= lon <= box[2] and box[1] <= lat <= box[3]:
                speed = float(row["SOG"]) if row["SOG"] else None
                rows.append([row["MMSI"], row["BaseDateTime"], lon, lat, None, speed])
    cache.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def fetch_dma(box: tuple, t_from: float, t_to: float, cache: Path) -> list[list]:
    """The same rows as fetch_ais, from the Danish Maritime Authority's daily AIS files
    (data/ais/aisdk-<date>.zip, one per UTC day; download lines in scripts/slick_leads.py).
    Three more columns follow: "dk", then the ship type and length the ship broadcast."""
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    rows = []
    day = datetime.fromtimestamp(t_from, UTC).date()
    while day <= datetime.fromtimestamp(t_to, UTC).date():
        source = ROOT / "data" / "ais" / f"aisdk-{day.isoformat()}.zip"
        if not source.exists():
            raise ValueError(f"Danish AIS file missing: {source.name}")
        for mmsi, track in slick.read_ais(source, box, t_from, t_to).items():
            for t, lat, lon, sog in zip(track["t"], track["lat"], track["lon"], track["sog"], strict=True):  # fmt: skip
                stamp = datetime.fromtimestamp(float(t), UTC).strftime("%Y-%m-%dT%H:%M:%S")
                speed = None if np.isnan(sog) else float(sog)
                rows.append([mmsi, stamp, float(lon), float(lat), None, speed, "dk",
                             track["ship_type"] or None, track["length_m"]])  # fmt: skip
        day += timedelta(days=1)
    cache.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def listed_detection(case_id: int) -> dict | None:
    """A detection's record from a Cerulean day listing already on disk
    (data/slicks/cerulean-<date>.json, written by slick_survey.py)."""
    for listing in sorted(OUT.glob("cerulean-2*.json")):
        for feature in json.loads(listing.read_text(encoding="utf-8")):
            item = feature.get("properties", feature)
            if item.get("id") == case_id:
                return item
    return None


def us_cases() -> list[dict]:
    """Analyst-labelled vessel slicks of 2023 in US waters whose image is at 13:00 UTC or
    later, so that one NOAA daily file covers the look-back."""
    cache = OUT / "cerulean-world-hitl-vessel.json"
    if not cache.exists():
        found = []
        for cls in VESSEL_CLASSES:
            r = requests.get(
                slick.CERULEAN,
                params={
                    "datetime": "2023-01-01T00:00:00Z/2023-12-31T23:59:59Z",
                    "limit": 9000,
                    "hitl_cls": cls,
                },
                timeout=600,
            )
            r.raise_for_status()
            found += r.json()["features"]
        cache.write_text(json.dumps(found), encoding="utf-8")
    items = []
    for feature in json.loads(cache.read_text(encoding="utf-8")):
        item = feature["properties"]
        ring = feature["geometry"]["coordinates"]
        while isinstance(ring[0][0], list):
            ring = ring[0]
        lon = sum(q[0] for q in ring) / len(ring)
        lat = sum(q[1] for q in ring) / len(ring)
        inside = any(w <= lon <= e and s <= lat <= n for w, s, e, n in US_BOXES)
        late = int(item["slick_timestamp"][11:13]) >= 13
        if inside and late and item["slick_timestamp"].startswith("2023"):
            items.append(item)
    return sorted(items, key=lambda i: (i["slick_timestamp"], i["id"]))


def place_of(ranked: list, key: str) -> int | None:
    return next((i + 1 for i, item in enumerate(ranked) if item == key), None)


def cases() -> list[dict]:
    """Every analyst-labelled vessel slick with a named source, oldest first."""
    cache = OUT / "cerulean-norway-hitl-vessel.json"
    if not cache.exists():
        found = []
        for cls in VESSEL_CLASSES:
            r = requests.get(
                slick.CERULEAN,
                params={
                    "bbox": CASES_BOX,
                    "datetime": CASES_PERIOD,
                    "limit": 2000,
                    "hitl_cls": cls,
                },
                timeout=300,
            )
            r.raise_for_status()
            found += r.json()["features"]
        cache.write_text(json.dumps(found), encoding="utf-8")
    items = [f["properties"] for f in json.loads(cache.read_text(encoding="utf-8"))]
    items = [i for i in items if i.get("source_type_1_ids")]
    return sorted(items, key=lambda i: (i["slick_timestamp"], i["id"]))


def fresh_cases(days: int) -> list[dict]:
    """Recent Cerulean detections in Norwegian waters that no analyst has ruled out:
    model confidence at least 0.9 and at least 10 km long, or with a vessel candidate
    listed by Cerulean itself; newest first. These have no
    reference answer; a ranking for them is a lead, never a score."""
    end = datetime.now(UTC)
    start = end - timedelta(days=days)
    found, offset = [], 0
    while True:
        r = requests.get(
            slick.CERULEAN,
            params={
                "bbox": CASES_BOX,
                "datetime": f"{start:%Y-%m-%dT%H:%M:%SZ}/{end:%Y-%m-%dT%H:%M:%SZ}",
                "limit": 500,
                "offset": offset,
            },
            timeout=300,
        )
        r.raise_for_status()
        page = r.json()["features"]
        found += page
        offset += len(page)
        if len(page) < 500:
            break
    items = [f["properties"] for f in found]
    items = [
        i
        for i in items
        if (i.get("hitl_cls") is None or i["hitl_cls"] in VESSEL_CLASSES)
        and (
            ((i.get("machine_confidence") or 0) >= 0.9 and (i.get("length") or 0) >= 10000)
            or i.get("source_type_1_ids")  # Cerulean itself lists a vessel candidate
        )
    ]
    kept = []
    for item in items:  # only where the open Norwegian AIS reaches (not the Baltic)
        lines = item["centerlines"]
        lines = json.loads(lines) if isinstance(lines, str) else lines
        points = lines["features"][0]["geometry"]["coordinates"]
        while isinstance(points[0][0], list):
            points = points[0]
        lon, lat = points[len(points) // 2][:2]
        if (lon <= 12.5 and lat >= 57.5) or lat >= 66.5:
            kept.append(item)
    return sorted(kept, key=lambda i: (i["slick_timestamp"], i["id"]), reverse=True)


def undrifted(tracks: dict[str, dict], t_image: float) -> list[dict]:
    """Tracks prepared as slick.drift_tracks does, but left where the ship sailed."""
    prepared = []
    for mmsi, track in tracks.items():
        dense = slick.densify(track)
        prepared.append(
            {
                "mmsi": mmsi,
                "ship_type": "unknown",
                "length_m": None,
                "fixes": int(track["t"].size),
                "age_s": t_image - dense["t"],
                "drifted_lat": dense["lat"],
                "drifted_lon": dense["lon"],
                "track_lat": dense["lat"],
                "track_lon": dense["lon"],
            }
        )
    return prepared


def top_candidate(case_id: int) -> tuple[str | None, int]:
    """SkyTruth's best-ranked vessel candidate for a slick, and how many vessel candidates
    it lists. A slick's `source_type_1_ids` is a list of candidates, not one named ship;
    the ranking of those candidates is in Cerulean's source collection."""
    cache = OUT / f"case-{case_id}-sources.json"
    if not cache.exists():
        r = requests.get(SOURCES, params={"slick_id": case_id, "limit": 50}, timeout=120)
        r.raise_for_status()
        rows = [f["properties"] for f in r.json()["features"]]
        keep = ("mmsi_or_structure_id", "source_type", "source_rank", "source_collated_score")
        cache.write_text(json.dumps([{k: row.get(k) for k in keep} for row in rows]))
    rows = [r for r in json.loads(cache.read_text()) if r["source_type"] == "VESSEL"]
    rows.sort(key=lambda r: r["source_rank"])
    return (str(rows[0]["mmsi_or_structure_id"]) if rows else None), len(rows)


def run_case(
    item: dict, lik, survey, drift_on: bool = True, fetch=fetch_ais, prefix: str = "case"
) -> dict:
    case_id = item["id"]
    saved = OUT / (f"{prefix}-{case_id}.json" if drift_on else f"{prefix}-{case_id}-nodrift.json")
    if saved.exists():
        earlier = json.loads(saved.read_text(encoding="utf-8"))
        if earlier.get("reference") == REFERENCE:  # never reuse a result scored another way
            return earlier
    centerlines = item["centerlines"]
    if isinstance(centerlines, str):
        centerlines = json.loads(centerlines)
    lines = [f["geometry"]["coordinates"] for f in centerlines["features"]]
    s_lat, s_lon, s_axis = slick.line_points(lines)
    t_image = datetime.fromisoformat(item["slick_timestamp"]).replace(tzinfo=UTC).timestamp()
    t_from = t_image - LOOKBACK_H * 3600
    box = (
        round(float(s_lon.min()) - MARGIN_DEG[0], 2),
        round(float(s_lat.min()) - MARGIN_DEG[1], 2),
        round(float(s_lon.max()) + MARGIN_DEG[0], 2),
        round(float(s_lat.max()) + MARGIN_DEG[1], 2),
    )
    rows = fetch(box, t_from, t_image, OUT / f"case-{case_id}-ais.json")
    tracks = {m: t for m, t in to_tracks(rows).items() if t["t"].size >= 5}
    day = datetime.fromtimestamp(t_image, UTC).date()
    prepared = []
    if tracks and not drift_on:
        prepared = undrifted(tracks, t_image)
    elif tracks:  # no open AIS here at all: nothing to drift, so no currents are fetched
        forcing = drift_data.fetch_forcing(
            box,
            (day - timedelta(days=1)).isoformat(),
            day.isoformat(),
            step_deg=0.2,
            cache=OUT / f"case-{case_id}-forcing.json",
            # a fresh detection is newer than the reanalysis archive reaches
            wind_url=drift_data.RECENT_WIND_URL if prefix == "fresh" else drift_data.ARCHIVE_URL,
        )
        prepared = slick.drift_tracks(tracks, forcing, t_image)
    near = lik.pl.near_box(prepared, s_lat, s_lon)

    by_likelihood = lik.rank(near, s_lat, s_lon, s_axis)
    by_coverage = slick.rank_prepared(near, s_lat, s_lon, t_image, s_axis)
    controls = []
    for km in SHIFTS_KM:
        for east, north in ((km, 0), (-km, 0), (0, km), (0, -km)):
            c_lat, c_lon = survey.moved(s_lat, s_lon, east, north)
            c_near = lik.pl.near_box(prepared, c_lat, c_lon)
            c_cov = slick.rank_prepared(c_near, c_lat, c_lon, t_image, s_axis)
            controls.append(
                {
                    "shift_km": [east, north],
                    "best_coverage": round(c_cov[0]["coverage"], 3) if c_cov else 0.0,
                    **lik.top(lik.rank(c_near, c_lat, c_lon, s_axis)),
                }
            )

    # Only now: SkyTruth's best-ranked vessel candidate for this slick.
    best, listed = top_candidate(case_id)
    reported = [best] if best else []
    lik_order = [m for m, v in by_likelihood if v > 0]
    cov_order = [v["mmsi"] for v in by_coverage if v["coverage"] > 0]
    ranks_lik = [r for r in (place_of(lik_order, m) for m in reported) if r]
    ranks_cov = [r for r in (place_of(cov_order, m) for m in reported) if r]
    result = {
        "case": case_id,
        "reference": REFERENCE,
        "drift_applied": drift_on,
        "image_utc": item["slick_timestamp"],
        "length_km": round((item["length"] or 0) / 1000, 1),
        "skytruth_label": item.get("hitl_cls_name"),
        "box": box,
        "vessels_in_fetch": len(tracks),
        "vessels_within_reach": len(near),
        "likelihood_top": [
            {"vessel": slick.pseudonym(m), "score": round(v, 3), "reported_source": m in reported}
            for m, v in by_likelihood[:10]
        ],
        "coverage_top": [
            {
                "vessel": v["vessel"],
                "coverage": round(v["coverage"], 3),
                "coverage_without_drift": round(v["coverage_without_drift"], 3),
                "reported_source": v["mmsi"] in reported,
            }
            for v in by_coverage[:10]
        ],
        "coverage_strong": sum(v["coverage"] >= STRONG for v in by_coverage),
        "skytruth_vessel_candidates": listed,
        "reported_in_ais": any(m in tracks for m in reported),
        "reported_rank_likelihood": min(ranks_lik) if ranks_lik else None,
        "reported_rank_coverage": min(ranks_cov) if ranks_cov else None,
        "controls": controls,
    }
    if near and (reported or prefix != "case"):
        # What the page draws: the slick and the ten best-ranked drifted tracks, labelled
        # A, B, ... in ranked order. Built after the ranking; no identity is written.
        flat = [point for line in lines for point in line]
        picture = lik.scene(prepared, s_lat, s_lon, s_axis, flat, reported[0] if reported else None)
        for ship in picture["ships"]:
            ship["is_source"] = False
        for place, (mmsi, _) in enumerate(by_likelihood[: len(picture["ships"])]):
            picture["ships"][place]["is_source"] = mmsi in reported
        picture["lines"] = [[[round(x, 4), round(y, 4)] for x, y in line] for line in lines]
        del picture["line"]
        result["scene"] = picture
    saved.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return result


def summarise(results: list[dict]) -> dict:
    """Counts over every case; a named vessel that is unranked or missing is a miss."""

    def within(key: str, k: int, rows: list[dict]) -> int:
        return sum(r[key] is not None and r[key] <= k for r in rows)

    def block(rows: list[dict]) -> dict:
        controls = [c for r in rows for c in r["controls"]]
        return {
            "cases": len(rows),
            "with_any_open_ais": sum(r["vessels_in_fetch"] > 0 for r in rows),
            "named_vessel_in_open_ais": sum(r["reported_in_ais"] for r in rows),
            "likelihood_top1": within("reported_rank_likelihood", 1, rows),
            "likelihood_top3": within("reported_rank_likelihood", 3, rows),
            "coverage_top1": within("reported_rank_coverage", 1, rows),
            "coverage_top3": within("reported_rank_coverage", 3, rows),
            "median_vessels_within_reach": float(
                np.median([r["vessels_within_reach"] for r in rows]) if rows else 0
            ),
            "cases_with_10_plus_vessels": sum(r["vessels_within_reach"] >= 10 for r in rows),
            "controls": len(controls),
            "controls_with_any_likelihood_score": sum(c["top"] > 0 for c in controls),
            "controls_strong_coverage": sum(c["best_coverage"] >= STRONG for c in controls),
            "real_strong_coverage": sum(r["coverage_strong"] > 0 for r in rows),
        }

    labels = sorted({r["skytruth_label"] for r in results})
    return {
        "all": block(results),
        "by_label": {k: block([r for r in results if r["skytruth_label"] == k]) for k in labels},
        "crowded": block([r for r in results if r["vessels_within_reach"] >= 10]),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    lik = _load("slick_likelihood")
    survey = _load("slick_survey")
    drift_on = "--no-drift" not in sys.argv
    us = "--us" in sys.argv
    if "--fresh" in sys.argv:  # recent detections as leads: ranked, never scored
        days = int(sys.argv[sys.argv.index("--fresh") + 1])
        with_drift = "--drift" in sys.argv  # off by default: a scan is many requests
        only = {int(a) for a in sys.argv[1:] if a.isdigit() and int(a) != days}
        done = []
        for item in fresh_cases(days):
            if only and item["id"] not in only:
                continue
            try:
                result = run_case(item, lik, survey, with_drift, fetch_ais, prefix="fresh")
            except (requests.RequestException, ValueError, KeyError) as error:
                print(f"{item['id']}: failed ({type(error).__name__}: {error})", flush=True)
                continue
            done.append(result["case"])
            if with_drift:  # an extra run of chosen detections: the scan's manifest stays
                print(result["case"], "with drift, scene", "scene" in result, flush=True)
                continue
            # The manifest of THIS scan, rewritten as it goes: the page shows only these ids.
            manifest = {
                "scanned_utc": f"{datetime.now(UTC):%Y-%m-%d %H:%M}",
                "days": days,
                "ids": done,
            }
            (OUT / "fresh-list.json").write_text(json.dumps(manifest), encoding="utf-8")
            print(result["case"], result["image_utc"][:16], f"{result['length_km']} km",
                  "ais", result["vessels_in_fetch"], "in reach", result["vessels_within_reach"],
                  "scene", "scene" in result, flush=True)  # fmt: skip
        return
    if "--dk" in sys.argv:  # chosen detections in Danish waters: leads, never scored
        done = []
        for case_id in [int(a) for a in sys.argv[1:] if a.isdigit()]:
            item = listed_detection(case_id)
            if item is None:
                print(f"{case_id}: not in a Cerulean day listing on disk")
                continue
            result = run_case(item, lik, survey, False, fetch_dma, prefix="dk")
            done.append(result["case"])
            tops = result.get("likelihood_top") or []
            print(result["case"], result["image_utc"][:16], f"{result['length_km']} km",
                  "in reach", result["vessels_within_reach"], "scene", "scene" in result,
                  "top fits", [t["score"] for t in tops[:2]], flush=True)  # fmt: skip
        manifest = OUT / "dk-list.json"
        ids = json.loads(manifest.read_text(encoding="utf-8"))["ids"] if manifest.exists() else []
        manifest.write_text(json.dumps({"ids": sorted(set(ids) | set(done))}), encoding="utf-8")
        return
    wanted = {int(a) for a in sys.argv[1:] if a.isdigit()}
    items = [i for i in (us_cases() if us else cases()) if not wanted or i["id"] in wanted]
    results = []
    for item in items:
        try:
            result = run_case(item, lik, survey, drift_on, fetch_noaa if us else fetch_ais)
        except (requests.RequestException, ValueError, KeyError) as error:
            print(f"{item['id']}: failed ({type(error).__name__}: {error})")
            continue
        results.append(result)
        print(
            result["case"], result["image_utc"][:16], result["skytruth_label"],
            f"{result['length_km']} km", "in reach", result["vessels_within_reach"],
            "named in AIS", result["reported_in_ais"],
            "rank lik", result["reported_rank_likelihood"],
            "rank cov", result["reported_rank_coverage"],
        )  # fmt: skip
    summary = {
        "drift_applied": drift_on,
        "reference": REFERENCE,
        "attempted": len(items),
        "completed": len(results),
        **summarise(results),
    }
    name = "cases-summary.json" if drift_on else "cases-summary-nodrift.json"
    if us:
        name = name.replace("cases-summary", "cases-summary-us")
    if not wanted:
        (OUT / name).write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
