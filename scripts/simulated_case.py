"""One SIMULATED slick case for the map view, to show what drift does to a ranking.

Nothing in it is observed: the slick, the five ships, the current and the wind are all made up
here, from a fixed recipe, so the picture is the same on every build. The case carries
``"simulated": True`` and the map view labels it as a simulated example everywhere it appears;
it is not counted in any number on the page.

The story it shows: Ship A pumped out along a 24 km stretch six to seven hours before the
image, and the water carried the slick about ten kilometres away from A's track. Ship B sailed
right along where the slick lies now, but eleven hours before. Ranked on the tracks as sailed,
B fits best. Carried to the image time by the same current and wind, A's track lands on the
slick and B's moves far off.

    uv run scripts/simulated_case.py     # prints the fits
"""

from __future__ import annotations

import math
from itertools import pairwise

CASE_ID = 9000001
LON0, LAT0 = 3.6, 56.6  # open water in the central North Sea
KM_LAT = 111.2
KM_LON = 111.3 * math.cos(math.radians(LAT0))
STEP_H = 1 / 6  # ten minutes
WIND = (7.0 * 0.8, 7.0 * 0.6)  # m/s, blowing towards the north-east
TRUE_WIND_SHARE = 0.02  # the share of the wind speed the simulated slick was moved by
WIND_SHARES = (1, 2, 3, 4)  # per cent, the fan the page draws
SCORE_TOP, SCORE_KM = (
    3.2,
    3.0,
)  # fit = SCORE_TOP * exp(-gap_km / SCORE_KM); a recipe, not the real scorer

# label, kind, length m, a point (km) passed at hour t (before the image), heading, km/h
SHIPS = [
    ("A", "Oil/Chemical Tanker", 128, (-9.0, -4.0), -6.5, (0.6, 0.8), 22.0),
    ("C", "General Cargo Ship", 90, (2.0, 9.0), -3.0, (1.0, 0.05), 20.0),
    ("D", "Container Ship", 180, (16.0, 0.0), -8.0, (-0.1, 1.0), 30.0),
    ("E", "Fishing Vessel", 24, (-14.0, -12.0), -5.0, (0.9, -0.3), 5.0),
]
DISCHARGE = (-7.05, -5.95)  # hours before the image, Ship A


def current(x: float, y: float) -> tuple[float, float]:
    """A made-up steady current in m/s: eastward, with a gentle meander."""
    return 0.30 + 0.10 * math.sin(y / 12.0), 0.12 * math.cos(x / 15.0)


def carried(x: float, y: float, hours: float, wind_share: float) -> tuple[float, float]:
    """Where water that was at (x, y) ``hours`` before the image is at the image time."""
    steps = max(1, round(hours / STEP_H))
    dt = hours / steps
    for _ in range(steps):
        u, v = current(x, y)
        x += (u + wind_share * WIND[0]) * 3.6 * dt
        y += (v + wind_share * WIND[1]) * 3.6 * dt
    return x, y


def lonlat(p: tuple[float, float]) -> list[float]:
    return [round(LON0 + p[0] / KM_LON, 4), round(LAT0 + p[1] / KM_LAT, 4)]


def at(ship, hour: float) -> tuple[float, float]:
    _, _, _, point, t0, heading, speed = ship
    n = math.hypot(*heading)
    return (
        point[0] + heading[0] / n * speed * (hour - t0),
        point[1] + heading[1] / n * speed * (hour - t0),
    )


def gap_km(slick, line) -> float:
    """Mean distance from the slick's points to a polyline."""

    def to_segment(p, a, b):
        ax, ay, bx, by = a[0], a[1], b[0], b[1]
        dx, dy = bx - ax, by - ay
        k = (
            0.0
            if dx == dy == 0
            else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
        )
        return math.hypot(p[0] - ax - k * dx, p[1] - ay - k * dy)

    return sum(min(to_segment(p, a, b) for a, b in pairwise(line)) for p in slick) / len(slick)


def score(gap: float) -> float:
    return SCORE_TOP * math.exp(-gap / SCORE_KM)


def simulated_case() -> dict:
    ship_a = SHIPS[0]
    slick = []
    for i in range(41):
        hour = DISCHARGE[0] + (DISCHARGE[1] - DISCHARGE[0]) * i / 40
        x, y = carried(*at(ship_a, hour), -hour, TRUE_WIND_SHARE)
        slick.append(
            (x + 0.15 * math.sin(i * 0.9), y + 0.12 * math.cos(i * 0.6))
        )  # a little raggedness
    # Ship B: a straight course through the two ends of the slick, eleven hours before the image
    (x0, y0), (x1, y1) = slick[0], slick[-1]
    length = math.hypot(x1 - x0, y1 - y0)
    ship_b = (
        "B",
        "Bulk Carrier",
        190,
        ((x0 + x1) / 2, (y0 + y1) / 2),
        -11.0,
        (x0 - x1, y0 - y1),
        24.0,
    )
    ships = [ship_a, ship_b, *SHIPS[1:]]
    half = 30.0  # km: the stretch of each track that is kept

    out = []
    for ship in ships:
        label, kind, metres, _, t0, _, speed = ship
        span = half / speed
        hours = [t for t in (t0 - span + 2 * span * i / 60 for i in range(61)) if t <= 0]
        track = [at(ship, t) for t in hours]
        drift = [carried(*p, -t, 0.0) for p, t in zip(track, hours, strict=True)]
        winds = {
            pct: [carried(*p, -t, pct / 100) for p, t in zip(track, hours, strict=True)]
            for pct in WIND_SHARES
        }
        sailed = score(gap_km(slick, track))
        drifted = sum(score(gap_km(slick, line)) for line in (drift, *winds.values())) / (
            1 + len(winds)
        )
        near = [
            t
            for t, p in zip(hours, track, strict=True)
            if min(math.hypot(p[0] - q[0], p[1] - q[1]) for q in slick) < 12
        ]
        out.append(
            {
                "label": label,
                "score": round(sailed, 2),
                "is_source": False,
                "type": "simulated",
                "passed_h_before": [round(-max(near), 1), round(-min(near), 1)]
                if near
                else [round(-t0, 1), round(-t0, 1)],
                "track": [lonlat(p) for p in track],
                "drift": [lonlat(p) for p in drift],
                "wind": [
                    {"pct": pct, "track": [lonlat(p) for p in line]} for pct, line in winds.items()
                ],
                "fit2": {"v2": round(drifted, 3), "drift": round(drifted, 3), "weight": 1.0},
                "kind": kind,
                "length_m": metres,
                "unlikely": False,
                "_gaps": (
                    gap_km(slick, track),
                    gap_km(slick, drift),
                    [gap_km(slick, w) for w in winds.values()],
                ),
                "_ship": ship,
            }
        )
    out.sort(key=lambda s: -s["score"])  # letters follow the as-sailed order, as in the real cases
    renamed = {s["label"]: "ABCDE"[i] for i, s in enumerate(out)}
    for s in out:
        s["label"] = renamed[s["label"]]
    culprit = next(s for s in out if s["_ship"] is ship_a)
    best_sailed, best_drift = out[0], max(out, key=lambda s: s["fit2"]["v2"])
    steps = range(-72, 19)  # twelve hours before to three hours after, every ten minutes
    timeline = [
        {"label": s["label"], "p": [lonlat(at(s["_ship"], k / 6)) for k in steps]} for s in out
    ]
    # The slick as it grows and drifts, one line per timeline step: the water released so far,
    # carried from its release to that moment. At the image time it is the slick above.
    releases = [DISCHARGE[0] + (DISCHARGE[1] - DISCHARGE[0]) * i / 40 for i in range(41)]
    growth = []
    for k in steps:
        hour = k / 6
        line = []
        for i, released in enumerate(releases):
            if released > hour:
                break
            age = hour - released
            x, y = carried(*at(ship_a, released), age, TRUE_WIND_SHARE)
            ragged = min(1.0, age / 3.0)
            line.append(
                lonlat(
                    (x + 0.15 * math.sin(i * 0.9) * ragged, y + 0.12 * math.cos(i * 0.6) * ragged)
                )
            )
        growth.append(line if len(line) > 1 else [])
    xs = [p[0] for p in slick]
    ys = [p[1] for p in slick]
    box = [*lonlat((min(xs) - 14, min(ys) - 12)), *lonlat((max(xs) + 8, max(ys) + 10))]
    gaps = out[0]["_gaps"]  # the page's sentence is about Ship A's line
    for s in out:
        s.pop("_gaps", None)
        s.pop("_ship")
    return {
        "id": CASE_ID,
        "simulated": True,
        "culprit": culprit["label"],
        "image_utc": "2026-11-28T06:00:00",  # a scenario date; the page still labels the case simulated
        "length_km": round(length, 1),
        "label": "Simulated example",
        "vessels": len(out),
        "named_in_ais": False,
        "rank": None,
        "box": box,
        "ships": out,
        "lines": [[lonlat(p) for p in slick]],
        "variants": {
            "none": {"gap_km": f"{gaps[0]:.1f}", "top_keys": [best_sailed["label"]]},
            "wind": {
                "gap_km": f"{min(gaps[2]):.1f} to {max(gaps[2]):.1f}",
                "top_keys": [best_drift["label"]],
            },
        },
        "forcing": "simulated",
        "fit2_drift": True,
        "timeline": {"step_min": 10, "from_min": -720, "after_h": 3.0, "ships": timeline},
        "growth": growth,
    }


if __name__ == "__main__":
    case = simulated_case()
    print(f"simulated slick, {case['length_km']} km, discharged by Ship {case['culprit']}")
    for s in case["ships"]:
        print(
            f"  Ship {s['label']} {s['kind']:<22} as sailed {s['score']:.2f}   with drift {s['fit2']['v2']:.2f}   passed {s['passed_h_before']} h before"
        )
    print(case["variants"])
