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
AFLOAT, BEACHED, OUT_OF_DOMAIN = 0, 1, 2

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
    horizontal eddy diffusivity for the random walk.
    """

    name: str
    windage_min: float
    windage_max: float
    deflection_deg: float = 0.0
    diffusion_m2s: float = 10.0


# Open-Meteo's surface current (Copernicus Marine SMOC) already contains tides and the
# wave-induced Stokes drift, so only the direct wind drag on the slick is added here.
# The usual "3 % of the wind" rule includes Stokes drift; 1-3.5 % brackets both readings.
OIL = DriftParams("floating oil", windage_min=0.01, windage_max=0.035, diffusion_m2s=10.0)
# Leeway classes after Allen & Plourde (1999), rounded; offsets ignored. Indicative only.
PERSON_IN_WATER = DriftParams("person in water", 0.005, 0.02, diffusion_m2s=10.0)
LIFE_RAFT = DriftParams("life raft", 0.02, 0.045, diffusion_m2s=10.0)


@dataclass
class DriftResult:
    """Particle positions at every output step, with provenance."""

    times: np.ndarray  # (steps,) seconds since epoch
    lat: np.ndarray  # (steps, particles)
    lon: np.ndarray
    status: np.ndarray  # (particles,) AFLOAT / BEACHED / OUT_OF_DOMAIN at the end
    beached_at: np.ndarray  # (particles,) epoch seconds, NaN if never beached
    params: DriftParams
    forcing_source: str
    kind: str = "predicted"  # never "observed": this is a model output
    notes: list[str] = field(default_factory=list)

    def fraction(self, status: int) -> float:
        return float(np.mean(self.status == status))


def metres_to_degrees(dx: np.ndarray, dy: np.ndarray, lat: np.ndarray) -> tuple:
    dlat = np.degrees(dy / EARTH_RADIUS_M)
    dlon = np.degrees(dx / (EARTH_RADIUS_M * np.cos(np.radians(lat))))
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
) -> DriftResult:
    """Release `n` particles around (lat0, lon0) at `t0` and drift them for `hours`.

    `release_hours` > 0 spreads the release over that time (a leaking wreck).
    A particle that moves onto land stops at its last position at sea (beached).
    A particle that leaves the forcing grid is frozen and marked OUT_OF_DOMAIN.
    """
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

    status = np.full(n, AFLOAT)
    beached_at = np.full(n, np.nan)
    steps = round(hours * 3600.0 / dt_s)
    keep = max(1, round(output_every_s / dt_s))
    out_t, out_lat, out_lon = [t0], [lat.copy()], [lon.copy()]

    for i in range(steps):
        t = t0 + i * dt_s
        active = status == AFLOAT
        if release_t is not None:
            active &= release_t <= t
        if active.any():
            uc, vc, uw, vw = forcing.sample(t, lat[active], lon[active])
            w = windage[active]
            dx = (uc + w * (uw * cos_t - vw * sin_t)) * dt_s
            dy = (vc + w * (uw * sin_t + vw * cos_t)) * dt_s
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
            beached_at[idx[hit]] = t + dt_s
            status[idx[left]] = OUT_OF_DOMAIN
        if (i + 1) % keep == 0 or i == steps - 1:
            out_t.append(t + dt_s)
            out_lat.append(lat.copy())
            out_lon.append(lon.copy())

    return DriftResult(
        times=np.array(out_t),
        lat=np.array(out_lat),
        lon=np.array(out_lon),
        status=status,
        beached_at=beached_at,
        params=params,
        forcing_source=forcing.source,
    )


def distance_m(lat1, lon1, lat2, lon2) -> np.ndarray:
    """Great-circle distance (haversine); inputs broadcast."""
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = (
        np.sin((p2 - p1) / 2) ** 2
        + np.cos(p1) * np.cos(p2) * np.sin(np.radians(np.asarray(lon2) - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(a))


def arrivals(result: DriftResult, places: dict[str, tuple[float, float]], radius_m: float) -> dict:
    """For each named coastal place: share of particles beached within `radius_m` and
    the time of the first and the median arrival (epoch seconds, None if none arrive)."""
    final_lat, final_lon = result.lat[-1], result.lon[-1]
    beached = result.status == BEACHED
    out = {}
    for name, (plat, plon) in places.items():
        near = beached & (distance_m(final_lat, final_lon, plat, plon) <= radius_m)
        t = result.beached_at[near]
        out[name] = {
            "share": float(near.mean()),
            "first": float(t.min()) if t.size else None,
            "median": float(np.median(t)) if t.size else None,
        }
    return out


def search_area(result: DriftResult, step: int, quantile: float = 0.95) -> dict:
    """Centre and radius of the circle holding `quantile` of the still-floating particles
    at output step `step`. The simplest honest search area for a rescue coordinator."""
    floating = np.isnan(result.beached_at) | (result.beached_at > result.times[step])
    lat, lon = result.lat[step][floating], result.lon[step][floating]
    if lat.size == 0:
        return {"lat": None, "lon": None, "radius_m": None, "particles": 0}
    clat, clon = float(lat.mean()), float(lon.mean())
    radius = float(np.quantile(distance_m(lat, lon, clat, clon), quantile))
    return {"lat": clat, "lon": clon, "radius_m": radius, "particles": int(lat.size)}
