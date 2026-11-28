"""Particle drift at the sea surface: where does floating oil (or a person, a raft) go?

One core for two uses from the challenge-3 brief: oil-spill impact prediction and
search-and-rescue drift. A cloud of particles is moved by the surface current plus a
fraction of the 10 m wind, with a random walk for unresolved turbulence. Every particle
gets its own wind-drift factor, so the spread of the cloud is the stated uncertainty of
the forecast, not decoration.

Pure numpy; no network. Forcing fields come from `cassini.drift_data`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

EARTH_RADIUS_M = 6_371_000.0
AFLOAT, BEACHED, OUT_OF_DOMAIN, NOT_RELEASED = 0, 1, 2, 3

LandTest = Callable[[np.ndarray, np.ndarray], np.ndarray]
"""(lat, lon) arrays -> boolean array, True where the point is on land."""


@dataclass(frozen=True)
class Forcing:
    """Hourly surface current and 10 m wind on a regular lat/lon grid.

    Velocities are in m/s, eastward (u) and northward (v), i.e. the direction the water
    or air moves TOWARDS. Arrays have shape (time, lat, lon). `source` names the
    provider so results can carry provenance.
    """

    times: np.ndarray  # seconds since the Unix epoch, ascending
    lats: np.ndarray  # ascending
    lons: np.ndarray  # ascending
    u_cur: np.ndarray
    v_cur: np.ndarray
    u_wind: np.ndarray
    v_wind: np.ndarray
    source: str = "unknown"

    def covers(self, lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
        return (
            (lat >= self.lats[0])
            & (lat <= self.lats[-1])
            & (lon >= self.lons[0])
            & (lon <= self.lons[-1])
        )

    def sample(self, t: float, lat: np.ndarray, lon: np.ndarray) -> tuple[np.ndarray, ...]:
        """Linear in time, bilinear in space. Outside the grid the edge value is used."""
        ti = np.clip(np.searchsorted(self.times, t, side="right") - 1, 0, len(self.times) - 2)
        wt = np.clip((t - self.times[ti]) / (self.times[ti + 1] - self.times[ti]), 0.0, 1.0)

        fy = np.clip(np.interp(lat, self.lats, np.arange(len(self.lats))), 0, len(self.lats) - 1)
        fx = np.clip(np.interp(lon, self.lons, np.arange(len(self.lons))), 0, len(self.lons) - 1)
        y0 = np.minimum(fy.astype(int), len(self.lats) - 2)
        x0 = np.minimum(fx.astype(int), len(self.lons) - 2)
        wy, wx = fy - y0, fx - x0

        def at(field_: np.ndarray) -> np.ndarray:
            def bilinear(f: np.ndarray) -> np.ndarray:
                return (
                    f[y0, x0] * (1 - wy) * (1 - wx)
                    + f[y0, x0 + 1] * (1 - wy) * wx
                    + f[y0 + 1, x0] * wy * (1 - wx)
                    + f[y0 + 1, x0 + 1] * wy * wx
                )

            return bilinear(field_[ti]) * (1 - wt) + bilinear(field_[ti + 1]) * wt

        return at(self.u_cur), at(self.v_cur), at(self.u_wind), at(self.v_wind)


@dataclass(frozen=True)
class DriftParams:
    """What is drifting and how uncertain we are about it.

    `windage_min/max`: each particle draws its own wind-drift factor (fraction of the
    10 m wind speed) uniformly from this range. `deflection_deg`: drift direction is
    rotated to the right of the wind in the northern hemisphere. `diffusion_m2s`:
    horizontal eddy diffusivity for the random walk. `refloat_half_life_h`: None means a
    stranded particle stays ashore for good (the OpenDrift default); a number lets
    stranded particles wash off again at that half-life, as NOAA GNOME does (about an
    hour for exposed rock, about a day for sand). They move on only when wind and
    current carry them seaward. `current_error_ms`: the current field itself is wrong by
    an unknown amount, so each particle carries its own constant velocity offset drawn
    from a normal distribution with this standard deviation per component. This is what
    makes the cloud as wide as real forecast errors; the random walk alone is far too
    narrow (see scripts/drift_benchmark.py for the value measured on drifting buoys).
    """

    name: str
    windage_min: float
    windage_max: float
    deflection_deg: float = 0.0
    diffusion_m2s: float = 10.0
    refloat_half_life_h: float | None = None
    current_error_ms: float = 0.0


# Error of the current field, measured with scripts/drift_benchmark.py on undrogued NOAA
# drifters west of Iberia (September 2022): fitted on two start days, and on three held-out
# days 88-100 % of the real positions fell inside the 95 % circle. Using the same number
# in another sea is an assumption.
MEASURED_CURRENT_ERROR_MS = 0.09

# Open-Meteo's surface current (Copernicus Marine SMOC) already contains tides and the
# wave-induced Stokes drift, so only the direct wind drag on the slick is added here.
# The usual "3 % of the wind" rule includes Stokes drift; 1-3.5 % brackets both readings.
OIL = DriftParams(
    "floating oil",
    windage_min=0.01,
    windage_max=0.035,
    diffusion_m2s=10.0,
    current_error_ms=MEASURED_CURRENT_ERROR_MS,
)
# Leeway classes after Allen & Plourde (1999), rounded; offsets ignored. Indicative only.
PERSON_IN_WATER = DriftParams(
    "person in water", 0.005, 0.02, current_error_ms=MEASURED_CURRENT_ERROR_MS
)
LIFE_RAFT = DriftParams("life raft", 0.02, 0.045, current_error_ms=MEASURED_CURRENT_ERROR_MS)


@dataclass
class DriftResult:
    """Particle positions at every output step, with provenance."""

    times: np.ndarray  # (steps,) seconds since epoch
    lat: np.ndarray  # (steps, particles)
    lon: np.ndarray
    status: np.ndarray  # (particles,) AFLOAT / BEACHED / OUT_OF_DOMAIN at the end
    beached_at: np.ndarray  # (particles,) epoch seconds of the first stranding, NaN if none
    params: DriftParams
    forcing_source: str
    kind: str = "predicted"  # never "observed": this is a model output
    notes: list[str] = field(default_factory=list)
    # Every stranding event (a particle can strand more than once if it refloats).
    strand_t: np.ndarray = field(default_factory=lambda: np.empty(0))
    strand_lat: np.ndarray = field(default_factory=lambda: np.empty(0))
    strand_lon: np.ndarray = field(default_factory=lambda: np.empty(0))
    strand_particle: np.ndarray = field(default_factory=lambda: np.empty(0, dtype=int))
    # (steps, particles) AFLOAT / BEACHED / OUT_OF_DOMAIN / NOT_RELEASED at each output step.
    state: np.ndarray = field(default_factory=lambda: np.empty((0, 0), dtype=np.uint8))

    def fraction(self, status: int) -> float:
        return float(np.mean(self.status == status))


def metres_to_degrees(dx: np.ndarray, dy: np.ndarray, lat: np.ndarray) -> tuple:
    dlat = np.degrees(dy / EARTH_RADIUS_M)
    cos_lat = np.cos(np.radians(lat))
    cos_lat = np.where(np.abs(cos_lat) < 1e-12, 1e-12, cos_lat)
    dlon = np.degrees(dx / (EARTH_RADIUS_M * cos_lat))
    return dlat, dlon


def simulate(
    forcing: Forcing,
    lat0: float,
    lon0: float,
    t0: float,
    hours: float,
    params: DriftParams = OIL,
    n: int = 2000,
    dt_s: float = 600.0,
    release_radius_m: float = 500.0,
    release_hours: float = 0.0,
    is_land: LandTest | None = None,
    output_every_s: float = 3600.0,
    seed: int = 0,
    backward: bool = False,
) -> DriftResult:
    """Release `n` particles around (lat0, lon0) at `t0` and drift them for `hours`.

    `release_hours` > 0 spreads the release over that time (a leaking wreck).
    A particle that moves onto land stops at its last position at sea (beached); with
    `params.refloat_half_life_h` set it can wash off again later.
    A particle that leaves the forcing grid is frozen and marked OUT_OF_DOMAIN.

    `backward=True` runs time in reverse from `t0`: where could something seen at
    (lat0, lon0) have come from? The random walk makes the answer a cloud, as it should:
    mixing cannot be undone. Use it without a staged release.
    """
    if backward and release_hours > 0:
        raise ValueError("a backward run starts from one observation time")
    sign = -1.0 if backward else 1.0
    rng = np.random.default_rng(seed)
    r = release_radius_m * np.sqrt(rng.uniform(0, 1, n))
    ang = rng.uniform(0, 2 * np.pi, n)
    dlat, dlon = metres_to_degrees(r * np.cos(ang), r * np.sin(ang), np.full(n, lat0))
    lat, lon = lat0 + dlat, lon0 + dlon

    windage = rng.uniform(params.windage_min, params.windage_max, n)
    theta = np.radians(-params.deflection_deg)  # clockwise = to the right of the wind
    cos_t, sin_t = np.cos(theta), np.sin(theta)
    release_t = t0 + rng.uniform(0, release_hours * 3600.0, n) if release_hours > 0 else None
    step_sigma = np.sqrt(2.0 * params.diffusion_m2s * dt_s)
    err_u = rng.normal(0, params.current_error_ms, n) if params.current_error_ms > 0 else 0.0
    err_v = rng.normal(0, params.current_error_ms, n) if params.current_error_ms > 0 else 0.0

    status = np.full(n, AFLOAT)
    beached_at = np.full(n, np.nan)
    steps = round(hours * 3600.0 / dt_s)
    keep = max(1, round(output_every_s / dt_s))
    out_t, out_lat, out_lon = [t0], [lat.copy()], [lon.copy()]
    ev_t, ev_lat, ev_lon, ev_idx = [], [], [], []

    def snapshot(now: float) -> np.ndarray:
        state = status.astype(np.uint8)
        if release_t is not None:
            state[release_t > now] = NOT_RELEASED
        return state

    out_state = [snapshot(t0)]
    refloat_p = 0.0
    if params.refloat_half_life_h:
        refloat_p = 1.0 - 0.5 ** (dt_s / (params.refloat_half_life_h * 3600.0))

    for i in range(steps):
        t = t0 + sign * i * dt_s
        if refloat_p > 0:
            ashore = np.flatnonzero(status == BEACHED)
            status[ashore[rng.uniform(0, 1, ashore.size) < refloat_p]] = AFLOAT
        active = status == AFLOAT
        if release_t is not None:
            active &= release_t <= t
        if active.any():
            uc, vc, uw, vw = forcing.sample(t, lat[active], lon[active])
            w = windage[active]
            if params.current_error_ms > 0:
                uc = uc + err_u[active]
                vc = vc + err_v[active]
            dx = sign * (uc + w * (uw * cos_t - vw * sin_t)) * dt_s
            dy = sign * (vc + w * (uw * sin_t + vw * cos_t)) * dt_s
            dx += rng.normal(0, step_sigma, dx.shape)
            dy += rng.normal(0, step_sigma, dy.shape)
            dlat, dlon = metres_to_degrees(dx, dy, lat[active])
            new_lat, new_lon = lat[active] + dlat, lon[active] + dlon

            idx = np.flatnonzero(active)
            left = ~forcing.covers(new_lat, new_lon)
            hit = np.zeros(len(idx), dtype=bool)
            if is_land is not None:
                hit = is_land(new_lat, new_lon) & ~left
            move = ~hit & ~left
            lat[idx[move]], lon[idx[move]] = new_lat[move], new_lon[move]
            status[idx[hit]] = BEACHED
            first = idx[hit][np.isnan(beached_at[idx[hit]])]
            beached_at[first] = t + sign * dt_s
            ev_t.append(np.full(hit.sum(), t + sign * dt_s))
            ev_lat.append(lat[idx[hit]].copy())
            ev_lon.append(lon[idx[hit]].copy())
            ev_idx.append(idx[hit])
            status[idx[left]] = OUT_OF_DOMAIN
        if (i + 1) % keep == 0 or i == steps - 1:
            out_t.append(t + sign * dt_s)
            out_lat.append(lat.copy())
            out_lon.append(lon.copy())
            out_state.append(snapshot(t + sign * dt_s))

    return DriftResult(
        times=np.array(out_t),
        lat=np.array(out_lat),
        lon=np.array(out_lon),
        status=status,
        beached_at=beached_at,
        params=params,
        forcing_source=forcing.source,
        strand_t=np.concatenate(ev_t) if ev_t else np.empty(0),
        strand_lat=np.concatenate(ev_lat) if ev_lat else np.empty(0),
        strand_lon=np.concatenate(ev_lon) if ev_lon else np.empty(0),
        strand_particle=np.concatenate(ev_idx) if ev_idx else np.empty(0, dtype=int),
        state=np.array(out_state),
    )


def advect_points(
    forcing: Forcing,
    lat: np.ndarray,
    lon: np.ndarray,
    t_start: np.ndarray,
    t_end: float,
    windage: float = 0.0,
    dt_s: float = 300.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Carry each point from its own start time to the common `t_end`, with no random
    part: where would something dropped at (lat, lon, t_start) be at `t_end`?

    Used to turn a ship's track into the line a continuous discharge from that ship
    would have drawn on the water by the time a satellite passed.
    """
    lat = np.array(lat, dtype=float)
    lon = np.array(lon, dtype=float)
    t_start = np.asarray(t_start, dtype=float)
    t = float(t_start.min())
    while t < t_end:
        step = min(dt_s, t_end - t)
        # A point that starts inside this step only moves for the part after its start.
        active_s = np.clip(t + step - np.maximum(t_start, t), 0.0, step)
        moving = active_s > 0
        if moving.any():
            uc, vc, uw, vw = forcing.sample(t, lat[moving], lon[moving])
            dx = (uc + windage * uw) * active_s[moving]
            dy = (vc + windage * vw) * active_s[moving]
            dlat, dlon = metres_to_degrees(dx, dy, lat[moving])
            lat[moving] += dlat
            lon[moving] += dlon
        t += step
    return lat, lon


def distance_m(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Great-circle distance (haversine); inputs broadcast."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = (
        np.sin((p2 - p1) / 2) ** 2
        + np.cos(p1) * np.cos(p2) * np.sin(np.radians(np.asarray(lon2) - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(a))


def arrivals(
    result: DriftResult,
    places: dict[str, tuple[float, float]],
    radius_m: float,
    onset_share: float = 0.005,
) -> dict:
    """For each named coastal place: share of particles that stranded within `radius_m`
    at any time, and when (epoch seconds, None if never).

    `first` is the very first particle, an extreme that moves with the particle count.
    `onset` is when `onset_share` of all particles have stranded there: use this one to
    say "oil arrives". `median` is the middle of the arrivals.
    """
    n = result.status.size
    if n == 0:
        return {
            name: {"share": 0.0, "first": None, "onset": None, "median": None} for name in places
        }
    out = {}
    for name, (plat, plon) in places.items():
        near = distance_m(result.strand_lat, result.strand_lon, plat, plon) <= radius_m
        first: dict[int, float] = {}
        for p, t in zip(result.strand_particle[near], result.strand_t[near], strict=True):
            first.setdefault(int(p), float(t))  # events are in time order
        t = np.sort(np.array(list(first.values())))
        need = max(1, int(np.ceil(onset_share * n)))
        out[name] = {
            "share": t.size / n,
            "first": float(t.min()) if t.size else None,
            "onset": float(t[need - 1]) if t.size >= need else None,
            "median": float(np.median(t)) if t.size else None,
        }
    return out


def search_area(result: DriftResult, step: int, quantile: float = 0.95) -> dict:
    """Centre and radius of the circle holding `quantile` of the still-floating particles
    at output step `step`. The simplest honest search area for a rescue coordinator."""
    floating = result.state[step] == AFLOAT
    lat, lon = result.lat[step][floating], result.lon[step][floating]
    if lat.size == 0:
        return {"lat": None, "lon": None, "radius_m": None, "particles": 0}
    clat, clon = float(lat.mean()), float(lon.mean())
    radius = float(np.quantile(distance_m(lat, lon, clat, clon), quantile))
    return {"lat": clat, "lon": clon, "radius_m": radius, "particles": int(lat.size)}
