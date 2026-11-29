"""Surface current from an open US source, as a second way to get forcing.

`drift_data` reads Copernicus Marine SMOC and ERA5 through Open-Meteo, whose marine and
archive hosts have a daily request quota. This module reads the current from HYCOM (US Navy
global ocean model, 1/12 degree) through the HYCOM THREDDS subset service, with no login:
GOFS 3.1 (GLBy0.08 expt_93.0, 3-hourly, no tides) up to 4 Sep 2024, ESPC-D-V02 (hourly,
with tides) after. The wind still comes from Open-Meteo, in one request per case, and is
left out when that host refuses.

HYCOM is a different model from SMOC. On the three slicks where we have both, the two
currents differ by about 0.2 m/s (root mean square); their daily means agree where the flow
is strong (Norwegian coastal current, correlation 0.9) and not where it is weak (open North
Sea). A result must say which forcing it used.

NOAA GFS wind through the CoastWatch / PacIOOS ERDDAP dataset NCEP_Global_Best was tried
and dropped: its values at 61 N matched platform observations only when read at 61 S, and
not consistently across years.
"""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import requests
from scipy.interpolate import RegularGridInterpolator
from scipy.io import netcdf_file

from cassini.drift import Forcing
from cassini.drift_data import direction_to_uv, fill_nan_nearest

HYCOM = "https://ncss.hycom.org/thredds/ncss"
GOFS_END = datetime(2024, 9, 4, tzinfo=UTC)
HYCOM_EPOCH = datetime(2000, 1, 1, tzinfo=UTC).timestamp()
TIMEOUT = 180


def hycom_datasets(start: datetime, end: datetime) -> tuple[str, list[tuple[str, str]]]:
    """Product name and the (dataset path, variable) pairs that hold u and v for a period."""
    if end < GOFS_END:
        path = "GLBy0.08/expt_93.0/uv3z"
        return "HYCOM GOFS 3.1 (GLBy0.08 expt_93.0)", [(path, "water_u"), (path, "water_v")]
    if start.year != end.year:
        raise ValueError("A period across New Year needs two yearly HYCOM files")
    year = start.year
    return "HYCOM ESPC-D-V02", [
        (f"ESPC-D-V02/u3z/{year}", "water_u"),
        (f"ESPC-D-V02/v3z/{year}", "water_v"),
    ]


def _stamp(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def read_hycom(raw: bytes, name: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """times (Unix s), lats, lons (-180..180, ascending) and the surface field (t, lat, lon)."""
    with netcdf_file(io.BytesIO(raw), mmap=False, maskandscale=True) as nc:
        times = HYCOM_EPOCH + np.array(nc.variables["time"][:], dtype=float) * 3600
        lats = np.array(nc.variables["lat"][:], dtype=float)
        lons = np.array(nc.variables["lon"][:], dtype=float)
        field = np.ma.filled(np.ma.array(nc.variables[name][:], dtype=float), np.nan)[:, 0]
    lons = np.where(lons > 180, lons - 360, lons)
    order = np.argsort(lons)
    return times, lats, lons[order], field[:, :, order]


def fetch_hycom(bbox, start: datetime, end: datetime):
    """Surface current for `bbox` = (lon0, lat0, lon1, lat1). Returns product, times, lats,
    lons, u, v."""
    if bbox[0] < 0 < bbox[2]:
        raise ValueError("A box across the zero meridian is not supported")
    product, parts = hycom_datasets(start, end)
    west, east = bbox[0] % 360, bbox[2] % 360
    fields = {}
    for path, name in parts:
        if name in fields:
            continue
        wanted = [n for p, n in parts if p == path]
        params = [("var", n) for n in wanted] + [
            ("north", f"{bbox[3]:.3f}"),
            ("south", f"{bbox[1]:.3f}"),
            ("west", f"{west:.3f}"),
            ("east", f"{east:.3f}"),
            ("time_start", _stamp(start)),
            ("time_end", _stamp(end)),
            ("vertCoord", "0"),
            ("accept", "netcdf"),
        ]
        reply = requests.get(f"{HYCOM}/{path}", params=params, timeout=TIMEOUT)
        reply.raise_for_status()
        if len(reply.content) < 200:
            raise ValueError(f"HYCOM returned no data for {path}")
        for n in wanted:
            fields[n] = read_hycom(reply.content, n)
    times, lats, lons, u = fields["water_u"]
    times_v, _, _, v = fields["water_v"]
    if u.shape != v.shape or not np.array_equal(times, times_v):
        raise ValueError("HYCOM u and v do not share a grid")
    return product, times, lats, lons, u, v


def fetch_wind(bbox, start: datetime, end: datetime, url: str, step_deg: float = 0.25):
    """Hourly 10 m wind over sea cells from an Open-Meteo host, one request and no retry
    (a host over its daily quota answers 429 at once). Returns times, lats, lons, u, v."""
    lons = np.round(np.arange(bbox[0], bbox[2] + step_deg, step_deg), 4)
    lats = np.round(np.arange(bbox[1], bbox[3] + step_deg, step_deg), 4)
    pts = [(la, lo) for la in lats for lo in lons]
    reply = requests.get(
        url,
        params={
            "latitude": ",".join(str(q[0]) for q in pts),
            "longitude": ",".join(str(q[1]) for q in pts),
            "start_date": start.date().isoformat(),
            "end_date": end.date().isoformat(),
            "timezone": "UTC",
            "hourly": "wind_speed_10m,wind_direction_10m",
            "wind_speed_unit": "ms",
            "cell_selection": "sea",
        },
        timeout=TIMEOUT,
    )
    reply.raise_for_status()
    data = reply.json()
    data = data if isinstance(data, list) else [data]
    stamps = data[0]["hourly"]["time"]
    if len(data) != len(pts) or any(r["hourly"]["time"] != stamps for r in data):
        raise ValueError("Wind reply does not match the requested grid")
    times = np.array([datetime.fromisoformat(x).replace(tzinfo=UTC).timestamp() for x in stamps])

    def grid(key: str) -> np.ndarray:
        cols = [np.array(r["hourly"][key], dtype=float) for r in data]
        return np.stack(cols, axis=1).reshape(len(times), len(lats), len(lons))

    u, v = direction_to_uv(grid("wind_speed_10m"), grid("wind_direction_10m"), comes_from=True)
    return times, lats, lons, u, v


def regrid(src_t, src_lat, src_lon, field, times, lats, lons) -> np.ndarray:
    """Linear in time and space from one regular grid to another. Land cells (NaN) take the
    nearest sea value first; points outside the source take its edge value."""
    solid = fill_nan_nearest(field)
    pick = RegularGridInterpolator((src_t, src_lat, src_lon), solid)
    t, la, lo = np.meshgrid(
        np.clip(times, src_t[0], src_t[-1]),
        np.clip(lats, src_lat[0], src_lat[-1]),
        np.clip(lons, src_lon[0], src_lon[-1]),
        indexing="ij",
    )
    return pick(np.stack([t, la, lo], axis=-1))


def fetch_forcing(
    bbox, day, cache: Path | None = None, wind_url: str | None = None, step_deg: float = 0.1
) -> Forcing:
    """Hourly current and wind for `bbox` = (lon0, lat0, lon1, lat1) from 00:00 UTC of the
    day before `day` (a date) to 00:00 UTC of the day after.

    The current is cached in `cache` (.npz), the wind next to it. If the wind cannot be
    fetched the Forcing has zero wind and its `source` says "no wind": use it for the
    current only.
    """
    start = datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(days=1)
    end = start + timedelta(days=2)
    times = np.arange(start.timestamp(), end.timestamp() + 1, 3600.0)
    lons = np.round(np.arange(bbox[0], bbox[2] + 1e-9, step_deg), 4)
    lats = np.round(np.arange(bbox[1], bbox[3] + 1e-9, step_deg), 4)
    keys = ("times", "lats", "lons", "u", "v")

    def stored(path: Path | None, fetch, minimum_s: float) -> tuple:
        if path is not None and path.exists():
            saved = np.load(path, allow_pickle=False)
            return tuple(saved[k] for k in keys), str(saved["name"])
        name, *grid = fetch()
        if len(grid[0]) < 2 or grid[0][-1] - grid[0][0] < minimum_s:
            raise ValueError("Forcing does not cover the period")
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(path, name=name, **dict(zip(keys, grid, strict=True)))
        return tuple(grid), name

    (c_t, c_lat, c_lon, u, v), product = stored(
        cache, lambda: fetch_hycom(bbox, start, end), 36 * 3600
    )
    u_cur = regrid(c_t, c_lat, c_lon, u, times, lats, lons)
    v_cur = regrid(c_t, c_lat, c_lon, v, times, lats, lons)
    u_wind, v_wind, wind = np.zeros_like(u_cur), np.zeros_like(u_cur), "no wind"
    if wind_url is not None:
        wind_cache = cache.with_name(cache.stem + "-wind.npz") if cache is not None else None
        label = "10 m wind via Open-Meteo (sea grid cells)"
        try:
            (w_t, w_lat, w_lon, wu, wv), wind = stored(
                wind_cache, lambda: (label, *fetch_wind(bbox, start, end, wind_url)), 40 * 3600
            )
            u_wind = regrid(w_t, w_lat, w_lon, wu, times, lats, lons)
            v_wind = regrid(w_t, w_lat, w_lon, wv, times, lats, lons)
        except (requests.RequestException, ValueError, KeyError):
            pass
    return Forcing(
        times=times,
        lats=lats,
        lons=lons,
        u_cur=u_cur,
        v_cur=v_cur,
        u_wind=u_wind,
        v_wind=v_wind,
        source=f"surface current {product} (US Navy, hycom.org), regridded to hourly; {wind}",
    )
