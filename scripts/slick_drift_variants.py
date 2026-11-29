"""Drift variants of every shown slick, for the switch in the map view.

    uv run scripts/slick_drift_variants.py            # every slick the map view shows
    uv run scripts/slick_drift_variants.py 3474746    # one detection
    uv run scripts/slick_drift_variants.py --cached   # only cases whose forcing is cached
    uv run scripts/slick_drift_variants.py --open     # current from HYCOM

For each slick the same ships are prepared six ways, all fixed in advance:
  none     the track as sailed
  current  each track point carried to the image time by the surface current
  wind1..4 the same plus wind drag of 1, 2, 3 and 4 % of the 10 m wind
           (the range NOAA's GNOME documentation gives for oil)
and ranked with the same frozen score. The ten best ships of the "none" ranking get a key
(A, B, ...) that is the same ship in every variant, so the page can draw one ship in all
views. Per variant the file also has the place of SkyTruth's candidate, the key of the
ship that ranks first, and the mean distance from the slick to ship A's line.

This is a sensitivity display, not a test: it shows how much the picture and the ranking
depend on the drift assumption. The numbers on the page stay those of the "none" run.

Forcing: surface current (Copernicus Marine SMOC) and 10 m wind via Open-Meteo, cached
per case in data/slicks/case-<id>-forcing.json; a case without cached forcing is fetched
(quota permitting) or skipped. With --open the current is HYCOM instead
(cassini.forcing_open; no quota) and the wind is asked from Open-Meteo once; without wind
only the current variant is written, and a later --open run adds the wind variants. Each output file names the forcing it used. Output: data/slicks/drift-variants/case-<id>.json.
No vessel identity is written.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import requests

from cassini import drift, drift_data, forcing_open, slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
TARGET = OUT / "drift-variants"
WINDAGE = {"wind1": 0.01, "wind2": 0.02, "wind3": 0.03, "wind4": 0.04}
KEEP = 10
LEAD_FIT = 1.0


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def window(v: dict, s_lat: np.ndarray, s_lon: np.ndarray) -> list[list[float]]:
    """The part of a prepared track near the slick, thinned, oldest point first (the same
    window the case picture uses)."""
    inside = (
        (v["drifted_lat"] >= s_lat.min() - 0.12)
        & (v["drifted_lat"] <= s_lat.max() + 0.12)
        & (v["drifted_lon"] >= s_lon.min() - 0.2)
        & (v["drifted_lon"] <= s_lon.max() + 0.2)
        & (v["age_s"] >= 0)
    )
    idx = np.flatnonzero(inside)
    idx = idx[:: max(1, idx.size // 60)]
    return [
        [round(float(v["drifted_lon"][i]), 4), round(float(v["drifted_lat"][i]), 4)] for i in idx
    ]


def mean_gap_km(s_lat: np.ndarray, s_lon: np.ndarray, track: list[list[float]]) -> float | None:
    if len(track) < 2:
        return None
    line = np.array(track)
    gap = drift.distance_m(s_lat[:, None], s_lon[:, None], line[None, :, 1], line[None, :, 0])
    return round(float(gap.min(axis=1).mean()) / 1000, 2)


def variants(result: dict, tracks: dict, forcing, reference: str | None, case, lik) -> dict:
    lines = result["scene"]["lines"]
    s_lat, s_lon, s_axis = slick.line_points(lines)
    t_image = datetime.fromisoformat(result["image_utc"]).replace(tzinfo=UTC).timestamp()
    prepared = {"none": case.undrifted(tracks, t_image)}
    if forcing is not None:
        prepared["current"] = slick.drift_tracks(tracks, forcing, t_image)
        for name, share in WINDAGE.items() if np.any(forcing.u_wind) else ():
            prepared[name] = slick.drift_tracks(tracks, forcing, t_image, windage=share)
    keys: dict[str, str] = {}
    out = {}
    for name, ships in prepared.items():
        ranked = lik.rank(lik.pl.near_box(ships, s_lat, s_lon), s_lat, s_lon, s_axis)
        if name == "none":
            keys = {mmsi: chr(65 + i) for i, (mmsi, _score) in enumerate(ranked[:KEEP])}
        by_vessel = {v["mmsi"]: v for v in ships}
        score = dict(ranked)
        order = [m for m, value in ranked if value > 0]
        rows = [
            {
                "key": key,
                "score": round(float(score.get(mmsi, 0.0)), 2),
                "track": window(by_vessel[mmsi], s_lat, s_lon),
            }
            for mmsi, key in keys.items()
            if mmsi in by_vessel
        ]
        first = next((r for r in rows if r["key"] == "A"), None)
        out[name] = {
            "ships": rows,
            "reference_rank": case.place_of(order, reference) if reference else None,
            "top_key": keys.get(ranked[0][0]) if ranked and ranked[0][1] > 0 else None,
            "mean_gap_km": mean_gap_km(s_lat, s_lon, first["track"]) if first else None,
        }
    return out


def displayed() -> list[Path]:
    files = list(OUT.glob("case-*-nodrift.json"))
    manifest = OUT / "fresh-list.json"
    if manifest.exists():
        scan = json.loads(manifest.read_text(encoding="utf-8"))
        ids = scan["ids"] if isinstance(scan, dict) else scan
        files += [OUT / f"fresh-{i}-nodrift.json" for i in ids]
    pilot = OUT / "dk-list.json"  # detections in Danish waters (slick_case.py --dk)
    if pilot.exists():
        ids = json.loads(pilot.read_text(encoding="utf-8"))["ids"]
        files += [OUT / f"dk-{i}-nodrift.json" for i in ids]
    return [f for f in files if f.exists()]


def main() -> None:
    case, lik = _load("slick_case"), _load("slick_likelihood")
    only = {a for a in sys.argv[1:] if a.isdigit()}
    cached_only = "--cached" in sys.argv
    open_sources = "--open" in sys.argv
    TARGET.mkdir(parents=True, exist_ok=True)
    for path in sorted(displayed()):
        result = json.loads(path.read_text(encoding="utf-8"))
        case_id = result["case"]
        target = TARGET / f"case-{case_id}.json"
        ais = OUT / f"case-{case_id}-ais.json"
        fresh = path.name.startswith("fresh")
        tops = result.get("likelihood_top") or []
        shown = "scene" in result and (not fresh or (tops and tops[0]["score"] >= LEAD_FIT))
        if only and str(case_id) not in only:
            continue
        if target.exists() and not only:
            # Done, unless an --open run can now add the wind that was missing.
            done = json.loads(target.read_text(encoding="utf-8"))
            if not open_sources or "wind1" in done["variants"] or "HYCOM" not in done["forcing"]:
                continue
        if not shown or not ais.exists():
            continue
        cache = OUT / f"case-{case_id}-forcing.json"
        if cached_only and not cache.exists():
            continue
        rows = json.loads(ais.read_text(encoding="utf-8"))
        tracks = {m: t for m, t in case.to_tracks(rows).items() if t["t"].size >= 5}
        if not tracks:
            continue
        day = datetime.fromisoformat(result["image_utc"]).date()
        try:
            forcing = (
                forcing_open.fetch_forcing(
                    tuple(result["box"]),
                    day,
                    cache=TARGET / f"forcing-open-{case_id}.npz",
                    wind_url=drift_data.RECENT_WIND_URL if fresh else drift_data.ARCHIVE_URL,
                )
                if open_sources
                else drift_data.fetch_forcing(
                    tuple(result["box"]),
                    (day - timedelta(days=1)).isoformat(),
                    day.isoformat(),
                    step_deg=0.2,
                    cache=cache,
                    wind_url=drift_data.RECENT_WIND_URL if fresh else drift_data.ARCHIVE_URL,
                )
            )
        except (requests.RequestException, ValueError, KeyError) as error:
            print(f"{case_id}: no forcing ({type(error).__name__}), skipped", flush=True)
            continue
        # Only the reviewed cases have a reference answer; fresh and Danish ones are leads.
        reference = case.top_candidate(case_id)[0] if path.name.startswith("case") else None
        found = variants(result, tracks, forcing, reference, case, lik)
        doc = {"case": case_id, "forcing": forcing.source, "variants": found}
        target.write_text(json.dumps(doc), encoding="utf-8")
        print(case_id, {k: (v["reference_rank"], v["top_key"], v["mean_gap_km"]) for k, v in found.items()},
              flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
