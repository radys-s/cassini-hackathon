"""Minute-by-minute ship position estimates between sparse AIS reports.

Open-sea AIS often reaches us only every ~20 minutes (satellite AIS, thin coverage).
Between two reports we estimate where the ship is once a minute, and when the next real
report arrives we snap back to it. The estimates are predictions with an error, not new
observations.

Predictors, all using only reports that have already arrived:
- ``hold``: the ship stays at its last report.
- ``dr``: dead reckoning, straight line at the reported speed and course.
- ``turn``: constant turn rate, taken from the course change between the last two reports.
- ``learned``: ``c1 * dr + c2 * (turn - dr)``, with (c1, c2) fitted online by recursive
  least squares. Each new report is a label for the interval that just ended, so the model
  keeps learning the longer it runs. This is online supervised learning, not reinforcement
  learning: there is no action and no reward, only a prediction and its error.

Positions are local metres (east, north) relative to the last report.
"""

from __future__ import annotations

import numpy as np

KNOT_MS = 0.514444
MAX_COURSE_JUMP_RAD = np.radians(90.0)  # bigger change between two reports: no turn estimate


def wrap_rad(a: float) -> float:
    return (a + np.pi) % (2 * np.pi) - np.pi


def dr(sog_kn: float, cog_deg: float, tau_s: np.ndarray) -> np.ndarray:
    """Straight-line displacement (east, north) after tau seconds. Shape (len(tau), 2)."""
    v = sog_kn * KNOT_MS
    th = np.radians(cog_deg)
    tau = np.asarray(tau_s, dtype=float)
    return np.stack([v * tau * np.sin(th), v * tau * np.cos(th)], axis=-1)


def turn(sog_kn: float, cog_deg: float, omega: float, tau_s: np.ndarray) -> np.ndarray:
    """Constant-turn displacement. Course measured clockwise from north, omega in rad/s."""
    if abs(omega) < 1e-7:
        return dr(sog_kn, cog_deg, tau_s)
    v = sog_kn * KNOT_MS
    th = np.radians(cog_deg)
    tau = np.asarray(tau_s, dtype=float)
    east = v / omega * (np.cos(th) - np.cos(th + omega * tau))
    north = v / omega * (np.sin(th + omega * tau) - np.sin(th))
    return np.stack([east, north], axis=-1)


def turn_rate(prev_cog: float, prev_t: float, cog: float, t: float) -> float:
    """Turn rate from two reported courses; 0 when the course jumped too far to trust."""
    if t <= prev_t:
        return 0.0
    jump = wrap_rad(np.radians(cog - prev_cog))
    if abs(jump) > MAX_COURSE_JUMP_RAD:
        return 0.0  # a U-turn, a glitch or an aliased loop: we cannot tell, so assume straight
    return float(jump / (t - prev_t))


class OnlineBlend:
    """Recursive least squares for y = c1 * a + c2 * b, with a ridge prior at (1, 0).

    a, b, y are 2-vectors (east, north); each update adds two rows. The prior weight is in
    pseudo-observations of 1 km displacement, so early on the model behaves like plain
    dead reckoning and moves away only as evidence piles up.
    """

    def __init__(self, prior_weight: float = 20.0):
        scale = 1000.0**2 * prior_weight
        self.xtx = np.eye(2) * scale
        self.xty = np.array([1.0, 0.0]) * scale
        self.n = 0

    @property
    def coef(self) -> np.ndarray:
        return np.linalg.solve(self.xtx, self.xty)

    def predict(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        c1, c2 = self.coef
        return c1 * a + c2 * b

    def update(self, a: np.ndarray, b: np.ndarray, y: np.ndarray, huber_m: float | None = None):
        """Add one report. With `huber_m`, a report the model misses by more than that many
        metres counts with weight huber_m / miss, so one bad fix cannot drag the fit."""
        x = np.stack([np.asarray(a), np.asarray(b)], axis=-1)  # (2 rows, 2 features)
        y = np.asarray(y)
        w = 1.0
        if huber_m is not None:
            miss = float(np.hypot(*(x @ self.coef - y)))
            w = min(1.0, huber_m / miss) if miss > 0 else 1.0
        self.xtx += w * (x.T @ x)
        self.xty += w * (x.T @ y)
        self.n += 1


def local_m(lat0: float, lon0: float, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Equirectangular east/north metres around (lat0, lon0); fine for tens of km."""
    r = 6_371_000.0
    east = np.radians(np.asarray(lon) - lon0) * r * np.cos(np.radians(lat0))
    north = np.radians(np.asarray(lat) - lat0) * r
    return np.stack([east, north], axis=-1)


def reports_from(track: dict, every_s: float, window_s: float = 60.0) -> list[int]:
    """Indices of the fixes we pretend to receive: the first fix in each `every_s` slot
    (within `window_s` of the slot start), so reports come about every `every_s`."""
    t = track["t"]
    out: list[int] = []
    if len(t) == 0:
        return out
    slot = t[0] - (t[0] % every_s)
    i = 0
    while slot <= t[-1]:
        while i < len(t) and t[i] < slot:
            i += 1
        if i < len(t) and t[i] < slot + window_s:
            out.append(i)
        slot += every_s
    return out


def truth_at(track: dict, times: np.ndarray, max_gap_s: float = 60.0) -> np.ndarray:
    """True lat/lon at `times` by linear interpolation between dense fixes; NaN where the
    surrounding fixes are more than `max_gap_s` apart."""
    t, lat, lon = track["t"], track["lat"], track["lon"]
    j = np.clip(np.searchsorted(t, times), 1, len(t) - 1)
    gap = t[j] - t[j - 1]
    ok = (gap <= max_gap_s) & (times >= t[0]) & (times <= t[-1])
    frac = np.where(gap > 0, (times - t[j - 1]) / np.where(gap > 0, gap, 1), 0.0)
    la = lat[j - 1] + frac * (lat[j] - lat[j - 1])
    lo = lon[j - 1] + frac * (lon[j] - lon[j - 1])
    la[~ok] = np.nan
    lo[~ok] = np.nan
    return np.stack([la, lo], axis=-1)


def intervals(track: dict, every_s: float, step_s: float = 60.0) -> list[dict]:
    """For each pair of consecutive reports (with one report before them for the turn rate),
    the minute targets in between, the truth there, and the label at the next report."""
    idx = reports_from(track, every_s)
    out = []
    for p, i, n in zip(idx, idx[1:], idx[2:], strict=False):
        t, lat, lon = track["t"], track["lat"], track["lon"]
        sog, cog = track["sog"][i], track["cog"][i]
        if not (np.isfinite(sog) and np.isfinite(cog) and np.isfinite(track["cog"][p])):
            continue
        if t[n] - t[i] > every_s * 1.5 or t[i] - t[p] > every_s * 1.5:
            continue  # a report went missing: not the regular cadence we are testing
        tau = np.arange(step_s, t[n] - t[i], step_s)
        truth = truth_at(track, t[i] + tau)
        keep = np.isfinite(truth[:, 0])
        if not keep.any():
            continue
        out.append(
            {
                "t0": float(t[i]),
                "t1": float(t[n]),
                "sog": float(sog),
                "cog": float(cog),
                "omega": turn_rate(track["cog"][p], t[p], cog, t[i]),
                "tau": tau[keep],
                "truth_m": local_m(lat[i], lon[i], truth[keep, 0], truth[keep, 1]),
                "next_m": local_m(lat[i], lon[i], lat[n], lon[n]),
            }
        )
    return out


def run(
    items: list[dict],
    prior_weight: float = 20.0,
    huber_m: float | None = None,
    per_vessel: bool = False,
) -> dict[str, np.ndarray]:
    """Replay every interval in time order. The learned model predicts an interval with the
    coefficients it had at that interval's start and learns from a report only once that
    report's time has passed. `per_vessel` keeps one model per item "id" (each ship learns
    from its own reports only). Returns per-target errors (m) and target metadata."""
    models: dict = {}

    def model_for(item: dict) -> OnlineBlend:
        key = item.get("id") if per_vessel else None
        if key not in models:
            models[key] = OnlineBlend(prior_weight)
        return models[key]

    starts = sorted(range(len(items)), key=lambda k: items[k]["t0"])
    ends = sorted(range(len(items)), key=lambda k: items[k]["t1"])
    e = 0
    rows: dict[str, list] = {k: [] for k in ("hold", "dr", "turn", "learned", "tau", "t")}
    for k in starts:
        it = items[k]
        while e < len(ends) and items[ends[e]]["t1"] <= it["t0"]:
            done = items[ends[e]]
            dt = np.array([done["t1"] - done["t0"]])
            a = dr(done["sog"], done["cog"], dt)[0]
            b = turn(done["sog"], done["cog"], done["omega"], dt)[0] - a
            model_for(done).update(a, b, done["next_m"], huber_m)
            e += 1
        a = dr(it["sog"], it["cog"], it["tau"])
        b = turn(it["sog"], it["cog"], it["omega"], it["tau"]) - a
        truth = it["truth_m"]
        preds = {
            "hold": np.zeros_like(a),
            "dr": a,
            "turn": a + b,
            "learned": model_for(it).predict(a, b),
        }
        for name, pred in preds.items():
            rows[name].append(np.hypot(*(pred - truth).T))
        rows["tau"].append(it["tau"])
        rows["t"].append(np.full(len(it["tau"]), it["t0"]))
    result = {k: np.concatenate(v) if v else np.array([]) for k, v in rows.items()}
    result["coef"] = models[None].coef if None in models else np.array([np.nan, np.nan])
    result["updates"] = np.array(sum(m.n for m in models.values()))
    return result
