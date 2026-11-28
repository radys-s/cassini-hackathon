"""Labelled Sentinel-2 ship chips from AIS, for training and testing a ship detector.

A chip is a 16 x 16 pixel (160 m) cut of the 10 m bands blue, green, red and near-infrared.

- "ship" chips are centred on a vessel whose AIS fix lies within `POS_GAP_S` of the image
  time; the fix is moved to the image time by dead reckoning (`cassini.nowcast`, median
  error ~5 m at 1 minute, half a pixel; see docs/ais-nowcast.md on tomas/ais-nowcast).
- "no AIS" chips are open water at least `CLEAR_M` from every position AIS reports at the
  image time (any class, fix up to 10 minutes old). They are not guaranteed empty: boats
  without an AIS duty can be in them. That is label noise we state, not hide.
- Vessels with fixes 1 to 10 minutes old are used only to keep "no AIS" chips away.

A chip is kept only on clear open water: the outer ring of its scene-classification (SCL)
pixels must be at least 90 % water and free of cloud and shadow. The centre is not
checked, because the scene classifier often calls a bright hull "cloud" or "land".
"""

from __future__ import annotations

import io
import zipfile
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

CHIP = 16
KNOT_MS = 0.514444
POS_GAP_S = 60.0
NEAR_GAP_S = 600.0
CLEAR_M = 1000.0
SCL_WATER = 6
SCL_BAD = (3, 8, 9, 10)  # cloud shadow, cloud medium/high probability, thin cirrus


def _clock(text: str, days: dict) -> float:
    day = text[:10]
    if day not in days:
        days[day] = datetime.strptime(day, "%d/%m/%Y").replace(tzinfo=UTC).timestamp()
    return days[day] + int(text[11:13]) * 3600 + int(text[14:16]) * 60 + int(text[17:19])


def _num(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        return np.nan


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


def read_ais_window(zip_path: Path, t0: float, t1: float) -> dict[str, dict]:
    """All Class A and B fixes between t0 and t1 from one daily Danish AIS file."""
    tracks: dict[str, dict[str, list]] = {}
    info: dict[str, dict] = {}
    days: dict = {}
    with zipfile.ZipFile(zip_path) as archive, archive.open(_csv_member(archive)) as raw:
        text = io.TextIOWrapper(raw, encoding="utf-8", errors="replace")
        next(text)
        for line in text:
            if len(line) < 20 or line[0] == "#":
                continue
            t = _clock(line, days)
            if t < t0:
                continue
            if t > t1 + 600:
                break  # the file is in time order; the margin tolerates a stray late row
            if t > t1:
                continue
            row = line.rstrip("\n").split(",")
            if len(row) < 17 or not row[1].startswith("Class"):
                continue
            lat, lon = _num(row[3]), _num(row[4])
            if not (-90 < lat < 90 and -180 < lon < 180):
                continue
            sog, cog = _num(row[7]), _num(row[8])
            tr = tracks.setdefault(row[2], {"t": [], "lat": [], "lon": [], "sog": [], "cog": []})
            for key, val in zip(("t", "lat", "lon", "sog", "cog"), (t, lat, lon, sog, cog)):
                tr[key].append(val)
            meta = info.setdefault(row[2], {"class": row[1][-1], "length_m": np.nan, "type": ""})
            if row[16]:
                length = _num(row[16])
                meta["length_m"] = length if length > 0 else np.nan  # AIS sends 0 for unknown
            if row[13] and row[13] != "Undefined":
                meta["type"] = row[13]
    return {
        mmsi: {**{k: np.asarray(v, dtype=float) for k, v in tr.items()}, **info[mmsi]}
        for mmsi, tr in tracks.items()
    }


def position_at(track: dict, t: float) -> tuple[float, float, float] | None:
    """(lat, lon, fix gap s) at time t from the nearest fix, moved by dead reckoning when
    speed and course are valid. None if the nearest fix is more than NEAR_GAP_S away."""
    times = track["t"]
    if times.size == 0:
        return None
    k = int(np.argmin(np.abs(times - t)))
    gap = float(t - times[k])
    if abs(gap) > NEAR_GAP_S:
        return None
    lat, lon = float(track["lat"][k]), float(track["lon"][k])
    sog, cog = track["sog"][k], track["cog"][k]
    if np.isfinite(sog) and 0 <= sog < 102.3 and np.isfinite(cog) and 0 <= cog < 360:
        v = sog * KNOT_MS
        east, north = v * gap * np.sin(np.radians(cog)), v * gap * np.cos(np.radians(cog))
        lat += np.degrees(north / 6_371_000.0)
        lon += np.degrees(east / (6_371_000.0 * np.cos(np.radians(lat))))
    return lat, lon, abs(gap)


def ring_ok(scl10: np.ndarray, row: int, col: int, size: int = CHIP) -> bool:
    """Clear open water around a chip whose top-left is (row, col) on a 10 m SCL grid."""
    r0, c0 = row - 2, col - 2
    r1, c1 = row + size + 2, col + size + 2
    if r0 < 0 or c0 < 0 or r1 > scl10.shape[0] or c1 > scl10.shape[1]:
        return False
    box = scl10[r0:r1, c0:c1]
    ring = np.concatenate(
        [box[:4].ravel(), box[-4:].ravel(), box[4:-4, :4].ravel(), box[4:-4, -4:].ravel()]
    )
    if np.isin(ring, SCL_BAD).any():
        return False
    return bool(np.mean(ring == SCL_WATER) >= 0.9)


def negative_spots(
    scl10: np.ndarray,
    occupied_rc: np.ndarray,
    n: int,
    rng: np.random.Generator,
    clear_px: float = CLEAR_M / 10.0,
    tries: int = 50,
) -> list[tuple[int, int]]:
    """Up to n chip top-left corners on clear water, at least clear_px from every
    occupied (row, col) centre."""
    out: list[tuple[int, int]] = []
    h, w = scl10.shape
    occ = np.asarray(occupied_rc, dtype=float).reshape(-1, 2)
    for _ in range(n * tries):
        if len(out) >= n:
            break
        r = int(rng.integers(2, h - CHIP - 2))
        c = int(rng.integers(2, w - CHIP - 2))
        centre = np.array([r + CHIP / 2, c + CHIP / 2])
        if len(occ) and np.min(np.hypot(*(occ - centre).T)) < clear_px:
            continue
        if not ring_ok(scl10, r, c):
            continue
        out.append((r, c))
        occ = np.vstack([occ, centre])  # chips do not overlap each other either
    return out


def peak_contrast(chip: np.ndarray) -> float:
    """Baseline score: brightest near-infrared pixel in the central 6 x 6 minus the chip's
    median near-infrared. Band order: blue, green, red, nir."""
    nir = chip[3].astype(float)
    m = CHIP // 2
    return float(nir[m - 3 : m + 3, m - 3 : m + 3].max() - np.median(nir))


def features(chips: np.ndarray) -> np.ndarray:
    """Per-chip features for the learned model: each band minus its chip median (so the
    sea state and the sun drop out), flattened, plus simple contrast statistics."""
    x = chips.astype(np.float32)
    med = np.median(x, axis=(2, 3), keepdims=True)
    rel = x - med
    m = CHIP // 2
    centre = rel[:, :, m - 3 : m + 3, m - 3 : m + 3]
    stats = np.concatenate(
        [
            centre.max(axis=(2, 3)),
            centre.mean(axis=(2, 3)),
            rel.std(axis=(2, 3)),
            med[:, :, 0, 0],
        ],
        axis=1,
    )
    return np.concatenate([rel.reshape(len(x), -1), stats], axis=1)
