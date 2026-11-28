"""From an oil slick seen by radar to the ships worth asking about.

A ship that discharges oily water while under way leaves a line on the sea. By the time a
satellite passes, the line has drifted. So for every ship that was in the area we take its
AIS track, carry each track point with the drift model to the time of the image, and
measure how much of the observed slick lies on that drifted line.

The result is a ranked list of leads for an inspector. It is not proof: ships follow the
same lanes, AIS can be switched off or absent, and a dark radar streak is not always oil.

Slick detections: SkyTruth Cerulean (public API, Sentinel-1 based). AIS: Danish Maritime
Authority historical data (public). Licences in docs/data-sources.md.
"""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from cassini import drift

CERULEAN = "https://api.cerulean.skytruth.org/collections/public.slick_plus/items"
BBox = tuple[float, float, float, float]


def pseudonym(mmsi: str) -> str:
    """Stable short label for a vessel that does not reveal its identity."""
    return "V-" + hashlib.sha256(mmsi.encode()).hexdigest()[:6].upper()


def _clock(text: str, cache: dict[str, float]) -> float:
    """'19/05/2024 05:41:39' -> epoch seconds (UTC); the date part is parsed once."""
    day = text[:10]
    if day not in cache:
        cache[day] = datetime.strptime(day, "%d/%m/%Y").replace(tzinfo=UTC).timestamp()
    return cache[day] + int(text[11:13]) * 3600 + int(text[14:16]) * 60 + int(text[17:19])


def _csv_member(archive: zipfile.ZipFile) -> zipfile.ZipInfo:
    members = [m for m in archive.infolist() if not m.is_dir()]
    chosen = next((m for m in members if m.filename.lower().endswith(".csv")), None)
    if chosen is None:
        chosen = next((m for m in members if m.filename.lower().endswith((".txt", ".tsv"))), None)
    if chosen is None and members:
        chosen = members[0]
    if chosen is None:
        raise ValueError("archive contains no data member")
    return chosen


def read_ais(
    zip_path: Path, bbox: BBox, t_start: float, t_end: float, min_gap_s: float = 60.0
) -> dict[str, dict]:
    """Tracks of Class A/B vessels inside `bbox` between two times, from one daily file of
    the Danish AIS archive. Positions are thinned to one per `min_gap_s`.

    Returns {mmsi: {"t", "lat", "lon", "sog" arrays, "ship_type", "length_m"}}.
    """
    tracks: dict[str, dict] = {}
    days: dict[str, float] = {}
    with zipfile.ZipFile(zip_path) as archive, archive.open(_csv_member(archive)) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace"))
        next(reader)
        for row in reader:
            if len(row) < 17 or not row[1].startswith("Class"):
                continue
            t = _clock(row[0], days)
            if t > t_end:
                break  # the file is in time order
            if t < t_start:
                continue
            try:
                lat, lon = float(row[3]), float(row[4])
            except ValueError:
                continue
            if not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
                continue
            track = tracks.setdefault(
                row[2],
                {"t": [], "lat": [], "lon": [], "sog": [], "ship_type": "", "length_m": None},
            )
            if row[13] and row[13] != "Undefined":
                track["ship_type"] = row[13]
            if row[16]:
                track["length_m"] = float(row[16])
            if track["t"] and t - track["t"][-1] < min_gap_s:
                continue
            track["t"].append(t)
            track["lat"].append(lat)
            track["lon"].append(lon)
            track["sog"].append(float(row[7]) if row[7] else np.nan)
    for track in tracks.values():
        for key in ("t", "lat", "lon", "sog"):
            track[key] = np.array(track[key], dtype=float)
    return tracks


def densify(track: dict, max_gap_m: float = 300.0, max_gap_s: float = 900.0) -> dict:
    """Interpolate between AIS fixes so the track has a point at least every `max_gap_m`.
    Gaps longer than `max_gap_s` are not bridged: we do not invent where a ship was."""
    t, lat, lon = track["t"], track["lat"], track["lon"]
    out_t, out_lat, out_lon = [t[:1]], [lat[:1]], [lon[:1]]
    for i in range(1, len(t)):
        if t[i] - t[i - 1] <= max_gap_s:
            gap = float(drift.distance_m(lat[i - 1], lon[i - 1], lat[i], lon[i]))
            pieces = max(1, int(np.ceil(gap / max_gap_m)))
            frac = np.arange(1, pieces + 1) / pieces
            out_t.append(t[i - 1] + frac * (t[i] - t[i - 1]))
            out_lat.append(lat[i - 1] + frac * (lat[i] - lat[i - 1]))
            out_lon.append(lon[i - 1] + frac * (lon[i] - lon[i - 1]))
        else:
            out_t.append(t[i : i + 1])
            out_lat.append(lat[i : i + 1])
            out_lon.append(lon[i : i + 1])
    return {
        **track,
        "t": np.concatenate(out_t),
        "lat": np.concatenate(out_lat),
        "lon": np.concatenate(out_lon),
    }


def axis_deg(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Direction of a line at each of its points, as an axis in 0..180 degrees (a line has
    no forward or backward). Central differences along the point order."""
    if lat.size < 2:
        return np.zeros(lat.size)
    dy = np.gradient(lat)
    dx = np.gradient(lon) * np.cos(np.radians(lat))
    return np.degrees(np.arctan2(dx, dy)) % 180.0


def line_points(lines: list[list[list[float]]], spacing_m: float = 250.0) -> tuple:
    """Evenly spaced points along slick centre lines given as [[lon, lat], ...].

    Returns (lat, lon, axis): the direction of the slick at each point is worked out
    inside each line, never across the gap between two separate lines.
    """
    lats, lons, axes = [], [], []
    for line in lines:
        start = len(lats)
        for (lon0, lat0), (lon1, lat1) in itertools.pairwise(line):
            length = float(drift.distance_m(lat0, lon0, lat1, lon1))
            pieces = max(1, int(np.ceil(length / spacing_m)))
            frac = np.arange(pieces) / pieces
            lats.append(lat0 + frac * (lat1 - lat0))
            lons.append(lon0 + frac * (lon1 - lon0))
        lats.append(np.array([line[-1][1]]))
        lons.append(np.array([line[-1][0]]))
        axes.append(axis_deg(np.concatenate(lats[start:]), np.concatenate(lons[start:])))
    return np.concatenate(lats), np.concatenate(lons), np.concatenate(axes)


def score(
    slick_lat: np.ndarray,
    slick_lon: np.ndarray,
    line_lat: np.ndarray,
    line_lon: np.ndarray,
    age_s: np.ndarray,
    base_m: float = 500.0,
    speed_error_ms: float = 2 * drift.MEASURED_CURRENT_ERROR_MS,
    max_angle_deg: float = 25.0,
    slick_axis: np.ndarray | None = None,
) -> dict:
    """How much of the slick lies on a drifted ship track?

    A slick point is "explained" when a track point lies within its tolerance: `base_m`
    (slick width, AIS and image geolocation) plus `speed_error_ms` times the age of that
    track point (the drift forecast gets worse with time; two standard deviations of the
    measured current error by default), and the slick runs along the track there, within
    `max_angle_deg`. Without the direction test every ship that merely crosses a slick
    would "explain" a good part of it.

    Returns coverage (0..1), the mean distance of the explained points, and the age range
    of the track points that explain the slick (how long before the image the ship passed).
    """
    nothing = {
        "coverage": 0.0,
        "mean_distance_m": None,
        "oldest_age_s": None,
        "youngest_age_s": None,
    }
    if line_lat.size == 0:
        return nothing
    dist = drift.distance_m(
        slick_lat[:, None], slick_lon[:, None], line_lat[None, :], line_lon[None, :]
    )
    # A track point later than the image cannot have laid the slick; without the clip a
    # negative age would give a negative tolerance and a false match at any distance.
    tolerance = base_m + speed_error_ms * np.clip(age_s, 0.0, None)
    dist = np.where(age_s[None, :] >= 0, dist, np.inf)
    ratio = dist / tolerance[None, :]
    if slick_axis is None:
        slick_axis = axis_deg(slick_lat, slick_lon)
    turn = np.abs(slick_axis[:, None] - axis_deg(line_lat, line_lon)[None, :])
    turn = np.minimum(turn, 180.0 - turn)
    ratio = np.where(turn <= max_angle_deg, ratio, np.inf)
    best = np.argmin(ratio, axis=1)
    rows = np.arange(slick_lat.size)
    explained = ratio[rows, best] <= 1.0
    if not explained.any():
        return nothing
    ages = age_s[best[explained]]
    return {
        "coverage": float(explained.mean()),
        "mean_distance_m": float(dist[rows, best][explained].mean()),
        "oldest_age_s": float(ages.max()),
        "youngest_age_s": float(ages.min()),
    }


def drift_tracks(
    tracks: dict[str, dict],
    forcing: drift.Forcing,
    t_image: float,
    windage: float = 0.0,
    min_fixes: int = 5,
) -> list[dict]:
    """Densify every track and carry it to the image time. Done once per image, so many
    slicks (or shifted control slicks) can then be scored cheaply."""
    prepared = []
    for mmsi, track in tracks.items():
        if track["t"].size < min_fixes:
            continue
        dense = densify(track)
        lat, lon = drift.advect_points(
            forcing, dense["lat"], dense["lon"], dense["t"], t_image, windage
        )
        prepared.append(
            {
                "mmsi": mmsi,
                "ship_type": track.get("ship_type") or "unknown",
                "length_m": track.get("length_m"),
                "fixes": int(track["t"].size),
                "age_s": t_image - dense["t"],
                "drifted_lat": lat,
                "drifted_lon": lon,
                "track_lat": dense["lat"],
                "track_lon": dense["lon"],
            }
        )
    return prepared


def rank_prepared(
    prepared: list[dict],
    slick_lat: np.ndarray,
    slick_lon: np.ndarray,
    t_image: float,
    slick_axis: np.ndarray | None = None,
) -> list[dict]:
    """Score drifted tracks against one slick and sort, best first.

    Every vessel gets two scores: with drift, and with the raw track (no drift), so the
    contribution of the drift model is visible and not assumed.
    """
    leads = []
    for v in prepared:
        with_drift = score(
            slick_lat,
            slick_lon,
            v["drifted_lat"],
            v["drifted_lon"],
            v["age_s"],
            slick_axis=slick_axis,
        )
        raw = score(
            slick_lat, slick_lon, v["track_lat"], v["track_lon"], v["age_s"], slick_axis=slick_axis
        )
        hit = with_drift["coverage"] > 0
        leads.append(
            {
                **v,
                "vessel": pseudonym(v["mmsi"]),
                "coverage": with_drift["coverage"],
                "coverage_without_drift": raw["coverage"],
                "mean_distance_m": with_drift["mean_distance_m"],
                "passed_from": t_image - with_drift["oldest_age_s"] if hit else None,
                "passed_to": t_image - with_drift["youngest_age_s"] if hit else None,
            }
        )
    return sorted(leads, key=lambda v: (-v["coverage"], v["mean_distance_m"] or 9e9))


def rank_vessels(
    tracks: dict[str, dict],
    slick_lat: np.ndarray,
    slick_lon: np.ndarray,
    forcing: drift.Forcing,
    t_image: float,
    windage: float = 0.0,
    min_fixes: int = 5,
    slick_axis: np.ndarray | None = None,
) -> list[dict]:
    """Score every vessel and sort by how much of the slick its drifted track explains."""
    prepared = drift_tracks(tracks, forcing, t_image, windage, min_fixes)
    return rank_prepared(prepared, slick_lat, slick_lon, t_image, slick_axis)


def likelihood(
    slick_lat: np.ndarray,
    slick_lon: np.ndarray,
    line_lat: np.ndarray,
    line_lon: np.ndarray,
    age_s: np.ndarray,
    background_per_m2: float,
    base_m: float = 300.0,
    speed_error_ms: float = drift.MEASURED_CURRENT_ERROR_MS,
    max_angle_deg: float = 25.0,
    slick_axis: np.ndarray | None = None,
) -> float:
    """A likelihood-inspired ranking score: the mean over slick points of
    log(1 + ship density / background density). Not a calibrated likelihood ratio.

    Unlike `score`, a match is not yes/no inside a tolerance. Each drifted track point
    spreads its probability over a Gaussian whose width grows with the age of the pass
    (`base_m` and `speed_error_ms` per component, one standard deviation of the measured
    current error). An old pass is spread thin over many square kilometres, so it explains
    a slick point weakly even when it is "within tolerance"; a recent pass close to the
    line explains it strongly. The track's density is divided by its length, so a ship is
    not favoured for having sailed more. Points where the slick does not run along the
    track (`max_angle_deg`) contribute nothing.
    """
    keep = age_s >= 0
    if int(keep.sum()) < 2:
        return 0.0
    line_lat, line_lon, age_s = line_lat[keep], line_lon[keep], age_s[keep]
    step = drift.distance_m(line_lat[:-1], line_lon[:-1], line_lat[1:], line_lon[1:])
    step = np.minimum(np.append(step, step[-1] if step.size else 0.0), 2000.0)  # no bridging
    length = float(step.sum())
    if length <= 0:
        return 0.0
    dist = drift.distance_m(
        slick_lat[:, None], slick_lon[:, None], line_lat[None, :], line_lon[None, :]
    )
    var = base_m**2 + (speed_error_ms * age_s) ** 2
    density = np.exp(-(dist**2) / (2 * var[None, :])) / (2 * np.pi * var[None, :])
    if slick_axis is None:
        slick_axis = axis_deg(slick_lat, slick_lon)
    turn = np.abs(slick_axis[:, None] - axis_deg(line_lat, line_lon)[None, :])
    turn = np.minimum(turn, 180.0 - turn)
    density = np.where(turn <= max_angle_deg, density, 0.0)
    per_point = (density * step[None, :]).sum(axis=1) / length  # 1 / m2
    return float(np.mean(np.log1p(per_point / background_per_m2)))
