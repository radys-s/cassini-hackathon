"""Fit v2: the ship ranking with modelled drift and the ship's type taken into account.

    uv run scripts/slick_fit2.py            # every slick the map view shows (skips done ones)
    uv run scripts/slick_fit2.py 3474746    # one detection, recomputed

The page's frozen score (cassini.slick.likelihood via slick_likelihood.py) ranks ships by
the track as sailed. This is a second, separate score next to it; the frozen one is not
changed. The rule below was fixed before any result of this script was looked at:

    fit_v2(ship) = drift_fit(ship) * type_weight(ship)

  drift_fit    the mean of the frozen likelihood score over five drift scenarios: every
               track point carried to the image time by the modelled surface current plus
               wind drag of 0, 1, 2, 3 and 4 % of the 10 m wind (the range NOAA's GNOME
               documentation gives for oil). The wind drag is unknown, so it is averaged
               over. If a case has no cached forcing or its forcing has no wind, drift_fit
               is the as-sailed score and the case is marked "drift": false.
  type_weight  from the ship kind and length the ship declared (TYPE_WEIGHTS):
               sailing boat or pleasure craft        0.1
               any ship with declared length < 15 m  0.1
               unknown type                          1.0  (missing data must not punish)
               everything else                       1.0  (tanker, cargo, passenger,
                                                           fishing, tug, service, fast, other)

Why this simple: the only thing we have grounds for is that a small private boat is an
unlikely source of an oily discharge long enough to be seen from space. We have no evidence
that would rank a tanker above a cargo ship or a fishing vessel, so they all weigh the same.
The type and length are self-declared by the crew and can be wrong or missing.

Types are looked up only for ships that can matter: those with drift_fit above zero and the
ten keyed ships. US cases: the NOAA MarineCadastre daily file. Danish rows: the type and
length columns of the rows. Others: Kystverket static information; Global Fishing Watch
only if fewer than ten ships are then still unknown (needs GFW_API_TOKEN).

Forcing is read from the caches other scripts wrote (slick_drift_variants.py); this script
downloads no forcing. Ships get the same keys (A, B, ...) as in slick_drift_variants.py
(the ten best of the as-sailed ranking), so the page can join them.

Output: data/slicks/fit2/case-<id>.json per slick and data/slicks/fit2/summary.json.
The summary is evaluated on the same reviewed cases as the headline numbers, so it is not
an independent test. No vessel identity is written or printed.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from cassini import config, drift_data, forcing_open, slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
TARGET = OUT / "fit2"
SHARES = (0.0, 0.01, 0.02, 0.03, 0.04)
KEEP = 10
LEAD_FIT = 1.0
SMOC_STEP_DEG = 0.2  # the grid slick_drift_variants.py cached the SMOC forcing on
SMALL_M = 15.0
# The whole type rule. "small" applies to any kind with a declared length under SMALL_M.
TYPE_WEIGHTS = {
    "sailing": 0.1,
    "pleasure": 0.1,
    "small": 0.1,
    "unknown": 1.0,
    "default": 1.0,
}
KYST_CHUNK = 200
GFW_MAX_UNKNOWN = 10
NOTE = (
    "rule fixed before the run; evaluated on the same reviewed cases as the headline "
    "numbers, so not an independent test"
)


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def type_weight(info: dict | None) -> float:
    """The weight for a ship from its declared kind and length (`info` as written by
    slick_ship_types.described; None when nothing is known)."""
    kind = (info or {}).get("kind")
    length = (info or {}).get("length_m")
    if kind in ("sailing", "pleasure"):
        return TYPE_WEIGHTS[kind]
    if length is not None and 0 < float(length) < SMALL_M:
        return TYPE_WEIGHTS["small"]
    if kind is None:
        return TYPE_WEIGHTS["unknown"]
    return TYPE_WEIGHTS.get(kind, TYPE_WEIGHTS["default"])


def weight_class(info: dict | None) -> str:
    """Which line of the rule applied: "down", "full" (known kind) or "unknown"."""
    if type_weight(info) < 1.0:
        return "down"
    return "full" if (info or {}).get("kind") else "unknown"


def mean_fit(per_scenario: list[dict[str, float]]) -> dict[str, float]:
    """Each ship's mean score over the scenarios; a scenario without the ship counts as 0."""
    ships = set().union(*per_scenario) if per_scenario else set()
    return {m: float(np.mean([s.get(m, 0.0) for s in per_scenario])) for m in ships}


def fit_v2(drift_fit: dict[str, float], types: dict[str, dict]) -> dict[str, float]:
    return {m: value * type_weight(types.get(m)) for m, value in drift_fit.items()}


def place(scores: dict[str, float], reference: str | None) -> int | None:
    """1-based place of `reference` among ships with a score above zero; None if it has none."""
    if reference is None or scores.get(reference, 0.0) <= 0:
        return None
    return 1 + sum(1 for value in scores.values() if value > scores[reference])


def keyed_rows(
    keys: dict[str, str],
    sailed: dict[str, float],
    drifted: dict[str, float],
    types: dict[str, dict],
) -> list[dict]:
    rows = []
    for mmsi, key in keys.items():
        weight = type_weight(types.get(mmsi))
        rows.append(
            {
                "key": key,
                "fit_sailed": round(sailed.get(mmsi, 0.0), 3),
                "fit_drift": round(drifted.get(mmsi, 0.0), 3),
                "type_weight": weight,
                "fit_v2": round(drifted.get(mmsi, 0.0) * weight, 3),
            }
        )
    return rows


def order_v2(keys: dict[str, str], v2: dict[str, float]) -> list[str]:
    """The keys sorted by fit_v2, best first; ties keep the as-sailed order (A before B)."""
    return [keys[m] for m in sorted(keys, key=lambda m: (-v2.get(m, 0.0), keys[m]))]


def top_keyed(keys: dict[str, str], v2: dict[str, float]) -> bool:
    """True if the best ship by fit_v2 among all ships is one of the keyed ones. With no
    ship above zero nothing outranks the keyed ships, so that is True as well."""
    best = max(v2.values(), default=0.0)
    if best <= 0:
        return True
    return any(v2.get(m, 0.0) >= best for m in keys)


def summarise(docs: list[dict]) -> dict:
    """Counts over the reviewed cases whose reference vessel is in our AIS."""
    rows = [d for d in docs if d.get("group") == "case" and d.get("reference_in_ais")]

    def block(name: str, subset: list[dict]) -> dict:
        places = [d[name] for d in subset]
        return {
            "first": sum(p == 1 for p in places),
            "top_three": sum(p is not None and p <= 3 for p in places),
            "no_score": sum(p is None for p in places),
        }

    names = {
        "as_sailed": "reference_place_sailed",
        "drift_only": "reference_place_drift",
        "fit_v2": "reference_place_v2",
    }
    with_drift = [d for d in rows if d["drift"]]
    weights = {"down": 0, "full": 0, "unknown": 0}
    for d in docs:
        for name, count in d.get("weight_counts", {}).items():
            weights[name] += count
    return {
        "note": NOTE,
        "slicks": len(docs),
        "reviewed_with_reference_in_ais": len(rows),
        "reviewed_with_drift": len(with_drift),
        **{label: block(name, rows) for label, name in names.items()},
        "with_drift_only": {label: block(name, with_drift) for label, name in names.items()},
        "changed": [
            {
                "case": d["case"],
                "sailed": d["reference_place_sailed"],
                "drift_only": d["reference_place_drift"],
                "v2": d["reference_place_v2"],
            }
            for d in rows
            if d["reference_place_sailed"] != d["reference_place_v2"]
        ],
        "top_v2_not_keyed": sum(not d["top_v2_keyed"] for d in docs),
        "top_v2_not_keyed_cases": [d["case"] for d in docs if not d["top_v2_keyed"]],
        "cases_without_drift": [d["case"] for d in docs if not d["drift"]],
        "weight_counts_scoring_ships": weights,
    }


def cached_forcing(case_id, result: dict):
    """(forcing, "hycom" | "smoc") from the caches slick_drift_variants.py wrote, or
    (None, None). Never downloads: a missing cache means no drift for the case."""
    done = OUT / "drift-variants" / f"case-{case_id}.json"
    if not done.exists():
        return None, None
    source = json.loads(done.read_text(encoding="utf-8"))["forcing"]
    box = tuple(result["box"])
    if "HYCOM" in source:
        cache = OUT / "drift-variants" / f"forcing-open-{case_id}.npz"
        if not cache.exists():
            return None, None
        wind = cache.with_name(cache.stem + "-wind.npz")
        day = datetime.fromisoformat(result["image_utc"]).date()
        forcing = forcing_open.fetch_forcing(
            box, day, cache=cache, wind_url=drift_data.ARCHIVE_URL if wind.exists() else None
        )
        return forcing, "hycom"
    cache = OUT / f"case-{case_id}-forcing.json"
    if not cache.exists():
        return None, None
    try:
        saved = json.loads(cache.read_text(encoding="utf-8"))
        lons = np.round(np.arange(box[0], box[2] + 1e-9, SMOC_STEP_DEG), 4)
        lats = np.round(np.arange(box[1], box[3] + 1e-9, SMOC_STEP_DEG), 4)
        if len(saved["marine"]) != len(lats) * len(lons):
            return None, None
        return drift_data.build_forcing(saved["marine"], saved["wind"], lats, lons), "smoc"
    except (ValueError, KeyError, TypeError):
        return None, None


def lookup_types(wanted: set[str], rows: list[list], when: datetime, types, token) -> dict:
    """Kind and length per vessel id for `wanted`, from the source that fits the AIS rows."""
    if not wanted:
        return {}
    if len(rows[0]) == 9:  # Danish rows carry the broadcast type and length
        found: dict[str, dict] = {}
        for row in rows:
            vessel = str(row[0])
            if vessel in wanted and vessel not in found and (row[7] or row[8]):
                info = types.described(types.kind_of_text(row[7]), row[8], "AIS static data (DMA)")
                if info:
                    found[vessel] = info
        return found
    if len(rows[0]) == 6:  # NOAA rows
        return types.from_noaa(wanted, when)
    found = {}
    ordered = sorted(wanted)
    for i in range(0, len(ordered), KYST_CHUNK):
        found |= types.from_kystverket(set(ordered[i : i + KYST_CHUNK]))
    missing = sorted(m for m in wanted if not (found.get(m) or {}).get("kind"))
    if token and len(missing) < GFW_MAX_UNKNOWN:
        for vessel in missing:
            info = types.from_gfw(vessel, token)
            if info and (info["kind"] or vessel not in found):
                found[vessel] = info
    return found


def run_case(path: Path, case, lik, types, token) -> dict | None:
    result = json.loads(path.read_text(encoding="utf-8"))
    case_id = result["case"]
    ais = OUT / f"case-{case_id}-ais.json"
    group = path.name.split("-")[0]
    tops = result.get("likelihood_top") or []
    shown = "scene" in result and (group != "fresh" or (tops and tops[0]["score"] >= LEAD_FIT))
    if not shown or not ais.exists():
        return None
    rows = json.loads(ais.read_text(encoding="utf-8"))
    tracks = {m: t for m, t in case.to_tracks(rows).items() if t["t"].size >= 5}
    if not tracks:
        return None
    s_lat, s_lon, s_axis = slick.line_points(result["scene"]["lines"])
    when = datetime.fromisoformat(result["image_utc"]).replace(tzinfo=UTC)

    def ranked(ships: list) -> list[tuple[str, float]]:
        return lik.rank(lik.pl.near_box(ships, s_lat, s_lon), s_lat, s_lon, s_axis)

    as_sailed = ranked(case.undrifted(tracks, when.timestamp()))
    keys = {str(m): chr(65 + i) for i, (m, _score) in enumerate(as_sailed[:KEEP])}
    sailed = {str(m): float(v) for m, v in as_sailed}

    forcing, source = cached_forcing(case_id, result)
    drift = forcing is not None and bool(np.any(forcing.u_wind))
    if drift:
        drifted = mean_fit(
            [
                {
                    str(m): float(v)
                    for m, v in ranked(
                        slick.drift_tracks(tracks, forcing, when.timestamp(), windage=share)
                    )
                }
                for share in SHARES
            ]
        )
    else:
        drifted = dict(sailed)

    scoring = {m for m, v in drifted.items() if v > 0}
    found = lookup_types(scoring | set(keys), rows, when, types, token)
    v2 = fit_v2(drifted, found)
    counts = {"down": 0, "full": 0, "unknown": 0}
    for vessel in scoring:
        counts[weight_class(found.get(vessel))] += 1
    doc = {
        "case": case_id,
        "group": group,
        "drift": drift,
        "forcing": source if drift else None,
        "ships": keyed_rows(keys, sailed, drifted, found),
        "order_v2": order_v2(keys, v2),
        "top_v2_keyed": top_keyed(keys, v2),
        "scoring_ships": len(scoring),
        "weight_counts": counts,
    }
    if group == "case":
        reference = case.top_candidate(case_id)[0]
        reference = str(reference) if reference else None
        doc["reference_in_ais"] = reference in tracks
        doc["reference_place_sailed"] = place(sailed, reference)
        doc["reference_place_drift"] = place(drifted, reference)
        doc["reference_place_v2"] = place(v2, reference)
    return doc


def main() -> None:
    case, lik = _load("slick_case"), _load("slick_likelihood")
    variants, types = _load("slick_drift_variants"), _load("slick_ship_types")
    only = {a for a in sys.argv[1:] if a.isdigit()}
    token = config.env("GFW_API_TOKEN", required=False)  # without it: no GFW lookup
    TARGET.mkdir(parents=True, exist_ok=True)
    for path in sorted(variants.displayed()):
        case_id = json.loads(path.read_text(encoding="utf-8"))["case"]
        target = TARGET / f"case-{case_id}.json"
        if (only and str(case_id) not in only) or (target.exists() and not only):
            continue
        doc = run_case(path, case, lik, types, token)
        if doc is None:
            continue
        target.write_text(json.dumps(doc), encoding="utf-8")
        shown = {k: doc.get(k) for k in ("drift", "forcing", "order_v2", "top_v2_keyed",
                                         "reference_place_sailed", "reference_place_drift",
                                         "reference_place_v2", "weight_counts")}  # fmt: skip
        print(case_id, shown, flush=True)
    docs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(TARGET.glob("case-*.json"))]
    summary = summarise(docs)
    (TARGET / "summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
