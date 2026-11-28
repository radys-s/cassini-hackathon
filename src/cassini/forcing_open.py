"""Surface current and 10 m wind from two open US sources, as a second way to get forcing.

`drift_data` reads Copernicus Marine SMOC and ERA5 through Open-Meteo, which has a daily
request quota. This module reads, with no login and no quota we have met:

  current  HYCOM surface current (US Navy global ocean model, 1/12 degree), through the
           HYCOM THREDDS subset service. GOFS 3.1 (GLBy0.08 expt_93.0, 3-hourly, no tides)
           up to 4 Sep 2024, ESPC-D-V02 (hourly, with tides) after.
  wind     NOAA NCEP GFS 10 m wind, 0.5 degree, 3-hourly, through the NOAA CoastWatch
           ERDDAP server.

Both are regridded to one regular grid and hourly steps so the result is a `drift.Forcing`.
The products differ from SMOC and ERA5, so a result must say which forcing it used.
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
from cassini.drift_data import fill_nan_nearest

HYCOM = "https://ncss.hycom.org/thredds/ncss"
GFS = "https://coastwatch.pfeg.noaa.gov/erddap/griddap/NCEP_Global_Best.csv"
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


def read_gfs(text: str) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """times (Unix s), lats and lons (ascending, -180..180), u and v (t, lat, lon) from the
    ERDDAP CSV (two header lines, then time, latitude, longitude, u, v)."""
    rows = [line.split(",") for line in text.strip().splitlines()[2:]]
    stamp = np.array([datetime.fromisoformat(r[0]).timestamp() for r in rows])
    lat = np.array([float(r[1]) for r in rows])
    lon = np.array([float(r[2]) for r in rows])
    lon = np.where(lon > 180, lon - 360, lon)
    times, lats, lons = np.unique(stamp), np.unique(lat), np.unique(lon)
    if len(rows) != len(times) * len(lats) * len(lons):
        raise ValueError("GFS reply is not a full grid")
    shape = (len(times), len(lats), len(lons))
    index = (
        np.searchsorted(times, stamp),
        np.searchsorted(lats, lat),
        np.searchsorted(lons, lon),
    )
    out = []
    for column in (3, 4):
        grid = np.full(shape, np.nan)
        grid[index] = [float(r[column]) if r[column] not in ("", "NaN") else np.nan for r in rows]
        out.append(grid)
    return times, lats, lons, out[0], out[1]


def fetch_gfs(bbox, start: datetime, end: datetime):
    """10 m wind for `bbox`, padded so the half-degree grid gives at least two points."""
    if bbox[0] < 0 < bbox[2]:
        raise ValueError("A box across the zero meridian is not supported")
    lon0, lon1 = (bbox[0] - 0.5) % 360, (bbox[2] + 0.5) % 360
    cut = (
        f"[({_stamp(start)}):1:({_stamp(end)})]"
        f"[({bbox[3] + 0.5:.2f}):1:({bbox[1] - 0.5:.2f})]"  # this dataset runs north to south
        f"[({lon0:.2f}):1:({lon1:.2f})]"
    )
    reply = requests.get(f"{GFS}?ugrd10m{cut},vgrd10m{cut}", timeout=TIMEOUT)
    reply.raise_for_status()
    return read_gfs(reply.text)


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


def fetch_forcing(bbox, day, cache: Path | None = None, step_deg: float = 0.1) -> Forcing:
    """Hourly current and wind for `bbox` = (lon0, lat0, lon1, lat1) from 00:00 UTC of the
    day before `day` (a date) to 00:00 UTC of the day after. Cached as .npz."""
    if cache is not None and cache.exists():
        saved = np.load(cache, allow_pickle=False)
        return Forcing(**{k: saved[k] for k in saved.files if k != "source"}, source=str(saved["source"]))  # fmt: skip
    start = datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(days=1)
    end = start + timedelta(days=2)
    product, c_t, c_lat, c_lon, u, v = fetch_hycom(bbox, start, end)
    w_t, w_lat, w_lon, wu, wv = fetch_gfs(bbox, start, end)
    if len(c_t) < 2 or len(w_t) < 2 or c_t[-1] - c_t[0] < 36 * 3600 or w_t[-1] - w_t[0] < 36 * 3600:
        raise ValueError("Forcing does not cover the period")
    times = np.arange(start.timestamp(), end.timestamp() + 1, 3600.0)
    lons = np.round(np.arange(bbox[0], bbox[2] + 1e-9, step_deg), 4)
    lats = np.round(np.arange(bbox[1], bbox[3] + 1e-9, step_deg), 4)
    forcing = Forcing(
        times=times,
        lats=lats,
        lons=lons,
        u_cur=regrid(c_t, c_lat, c_lon, u, times, lats, lons),
        v_cur=regrid(c_t, c_lat, c_lon, v, times, lats, lons),
        u_wind=regrid(w_t, w_lat, w_lon, wu, times, lats, lons),
        v_wind=regrid(w_t, w_lat, w_lon, wv, times, lats, lons),
        source=f"surface current {product} (US Navy, hycom.org); 10 m wind NOAA NCEP GFS 0.5 deg "
        "(CoastWatch ERDDAP); regridded to hourly",
    )
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            cache,
            times=forcing.times,
            lats=forcing.lats,
            lons=forcing.lons,
            u_cur=forcing.u_cur,
            v_cur=forcing.v_cur,
            u_wind=forcing.u_wind,
            v_wind=forcing.v_wind,
            source=forcing.source,
        )
    return forcing
