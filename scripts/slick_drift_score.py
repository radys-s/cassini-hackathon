"""EXPERIMENT: would putting current and wind into the score change the result?

    uv run scripts/slick_drift_score.py

The page ranks ships by the track as sailed. Here every ship's track is first carried to
the image time by the modelled current with 0, 1, 2, 3 and 4 % wind drag (five drift
scenarios), each scored with the same frozen likelihood, and the five scores are combined
in three ways:

  mean      the average over the scenarios: the wind drag is unknown, so integrate over it
  best      each ship's best scenario (optimistic: a ship gets the drag that suits it)
  per_slick one wind drag for the whole slick, the scenario whose best ship fits best

The place of SkyTruth Cerulean's top candidate is reported for each, next to the as-sailed
ranking. This is run on the same reviewed cases the headline numbers come from, and the
combination rules were written after seeing those numbers: read it as tuned on the reported
cases, a sensitivity result and not an independent test. It changes nothing on the page.

Uses the forcing already cached per case (slick_drift_variants.py); no download.
Output: data/slicks/drift-score.json (counts and per-case places; no vessel identity).
"""

from __future__ import annotations

import importlib.util
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

from cassini import drift_data, forcing_open, slick

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
SHARES = (0.0, 0.01, 0.02, 0.03, 0.04)


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def place(scores: dict[str, float], reference: str) -> int | None:
    """1-based place of `reference` among ships with a score above zero; None if it has none."""
    if scores.get(reference, 0.0) <= 0:
        return None
    return 1 + sum(1 for value in scores.values() if value > scores[reference])


def combine(per_scenario: list[dict[str, float]]) -> dict[str, dict[str, float]]:
    """The three combined scores per ship from the per-scenario scores."""
    ships = set().union(*per_scenario)
    table = {m: [scenario.get(m, 0.0) for scenario in per_scenario] for m in ships}
    chosen = int(np.argmax([max(scenario.values(), default=0.0) for scenario in per_scenario]))
    return {
        "mean": {m: float(np.mean(v)) for m, v in table.items()},
        "best": {m: float(np.max(v)) for m, v in table.items()},
        "per_slick": dict(per_scenario[chosen]),
    }


def main() -> None:
    case, lik = _load("slick_case"), _load("slick_likelihood")
    rows = []
    for path in sorted(OUT.glob("case-*-nodrift.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        case_id = result["case"]
        done = OUT / "drift-variants" / f"case-{case_id}.json"
        ais = OUT / f"case-{case_id}-ais.json"
        if "scene" not in result or not done.exists() or not ais.exists():
            continue
        reference = case.top_candidate(case_id)[0]
        tracks = {
            m: t
            for m, t in case.to_tracks(json.loads(ais.read_text(encoding="utf-8"))).items()
            if t["t"].size >= 5
        }
        if not reference or str(reference) not in tracks:
            continue
        when = datetime.fromisoformat(result["image_utc"]).replace(tzinfo=UTC)
        day, box = when.date(), tuple(result["box"])
        source = json.loads(done.read_text(encoding="utf-8"))["forcing"]
        if "HYCOM" in source:
            forcing = forcing_open.fetch_forcing(
                box,
                day,
                cache=OUT / "drift-variants" / f"forcing-open-{case_id}.npz",
                wind_url=drift_data.ARCHIVE_URL,
            )
        else:
            forcing = drift_data.fetch_forcing(
                box,
                (day - timedelta(days=1)).isoformat(),
                day.isoformat(),
                0.2,
                OUT / f"case-{case_id}-forcing.json",
            )
        if not np.any(forcing.u_wind):
            continue
        s_lat, s_lon, s_axis = slick.line_points(result["scene"]["lines"])

        def scored(ships: list, s_lat=s_lat, s_lon=s_lon, s_axis=s_axis) -> dict[str, float]:
            ranked = lik.rank(lik.pl.near_box(ships, s_lat, s_lon), s_lat, s_lon, s_axis)
            return {str(m): float(v) for m, v in ranked}

        sailed = scored(case.undrifted(tracks, when.timestamp()))
        scenarios = [
            scored(slick.drift_tracks(tracks, forcing, when.timestamp(), windage=share))
            for share in SHARES
        ]
        places = {"as_sailed": place(sailed, str(reference))}
        places |= {f"wind{round(s * 100)}": place(sc, str(reference)) for s, sc in zip(SHARES, scenarios, strict=True)}  # fmt: skip
        places |= {name: place(sc, str(reference)) for name, sc in combine(scenarios).items()}
        rows.append(
            {"case": case_id, "forcing": "hycom" if "HYCOM" in source else "smoc", **places}
        )
        print(case_id, places, flush=True)

    names = [k for k in rows[0] if k not in ("case", "forcing")] if rows else []
    summary = {
        name: {
            "first": sum(r[name] == 1 for r in rows),
            "top_three": sum(r[name] is not None and r[name] <= 3 for r in rows),
            "no_score": sum(r[name] is None for r in rows),
        }
        for name in names
    }
    doc = {
        "note": "tuned on the reported cases; a sensitivity result, not an independent test",
        "cases": len(rows),
        "summary": summary,
        "rows": rows,
    }
    (OUT / "drift-score.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(json.dumps({"cases": len(rows), **summary}, indent=1))


if __name__ == "__main__":
    main()
