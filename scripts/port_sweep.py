"""Port sweep: every vessel in a client's region, checked against a Sentinel-2 pass.

    uv run scripts/port_sweep.py            # Aarhus, where the rules were set
    uv run scripts/port_sweep.py oslo       # held-out second port, same rules

Two directions, for each clear pass over the region:

A. Every vessel that AIS places in the region at the pass time: does the image show an
   object at the reported position (within 50 m plus half its length, on reference water)?
   "supported" if so, otherwise "cannot tell". The same test is repeated at the same
   positions on passes when no vessel reports there, to show how often it fires anyway. There is no "contradicted" verdict: small boats are
   below the 10 m pixel, and cloud or a stale fix can explain a miss.
B. Every object on open water in the image: does an AIS vessel account for it? Objects
   with none are counted as "object without an AIS report". That is a lead for a closer
   look, never a finding: boats without an AIS duty, buoys, wakes and cloud edges all
   produce them. Bright pixels that line up over more than 500 m (a wake, a streak of
   glint) are counted as one "streak", not as objects.

Image test: the near-infrared band (B08, 10 m), where water is dark and hulls are bright.
Water in the reference is where the lowest near-infrared value over all passes is dark, so
a ship does not mask its own berth; open water is the reference water at least 100 m from
anything else. Vessels are written as pseudonyms with a length and type only.

Aarhus needs data/slicks/ais-<day>.npz (scripts/slick_survey.py); Oslo fetches the open
Norwegian AIS itself. Imagery comes from the public Earth Search catalogue. Writes
data/portcall/sweep.json (Aarhus) or sweep-<region>.json with the annotated pictures and
an inspection queue: open-water objects without an AIS report, largest first.
"""

from __future__ import annotations

import base64
import io
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import rasterio
import requests
from PIL import Image, ImageDraw
from rasterio.warp import transform
from rasterio.windows import from_bounds

from cassini import slick
from cassini.secure_cache import load_tracks, save_tracks

ROOT = Path(__file__).resolve().parent.parent
STAC = "https://earth-search.aws.element84.com/v1/search"
REGIONS = {
    # The rules below were set while looking at the four Aarhus passes.
    "aarhus": {
        "name": "Aarhus harbour and roads, Denmark",
        "role": "development",
        "bbox": (10.20, 56.10, 10.36, 56.20),  # west, south, east, north
        "scenes": {
            "2024-05-18": None,  # None: the day's lowest-cloud scene over the box
            "2024-07-30": None,
            "2024-08-06": None,
            "2024-10-15": None,
        },
        "ais": "danish",
        "ais_source": "Danish Maritime Authority historical AIS",
    },
    # Held-out: region and passes fixed by rule before any image was read (the four
    # lowest-cloud Sentinel-2 scenes of April to October 2024 on distinct dates, among
    # scenes whose data cover the whole box; a first pick of tile 32VPM covered 6 % of it
    # and was void).
    "oslo": {
        "name": "Inner Oslofjord, Norway",
        "role": "held-out",
        "bbox": (10.55, 59.80, 10.80, 59.92),
        "scenes": {
            "2024-05-21": "S2B_32VNM_20240521_0_L2A",
            "2024-08-12": "S2B_32VNM_20240812_0_L2A",
            "2024-09-13": "S2A_32VNM_20240913_0_L2A",
            "2024-10-28": "S2B_32VNM_20241028_0_L2A",
        },
        "ais": "norwegian",
        "ais_source": "Norwegian Coastal Administration open AIS (Kystdatahuset)",
    },
}
KYST = "https://kystdatahuset.kystverket.no/ws/api/ais/"
PIXEL_M = 10.0
WATER_NIR = 300.0  # reference: darkest near-infrared over the passes below this is water
OBJECT_SIGMAS = 6.0  # an object pixel is this many robust sigmas above the pass's water level
OBJECT_MIN_STEP = 150.0  # and at least this far above it
MIN_PIXELS = 2  # blobs smaller than this are not counted as objects
SHORE_BUFFER_PX = 10  # open water starts 100 m from anything that is not water
LINK_PX = 8  # bright pixels up to about 160 m apart belong to one group
STREAK_M = 500.0  # a group longer than this is a wake or a streak, not a vessel
SUPPORT_PIXELS = 3  # object pixels needed near a reported position
POSITION_SLACK_M = 50.0  # a vessel's object may lie this far plus half its length away
MAX_FIX_GAP_S = 900.0  # an AIS position needs a fix this close to the pass
MATCH_BASE_M = 100.0  # an object is explained by a vessel within this plus its length


def position(track: dict, t_pass: float) -> tuple[float, float, float, float, bool] | None:
    """Latitude, longitude, speed (knots), fix gap (s) and whether fixes lie on both sides,
    for a vessel at the pass time:
    interpolated when fixes within 15 minutes lie on both sides, else the nearest fix
    within 15 minutes, else None."""
    t = track["t"]
    if t.size == 0:
        return None
    i = int(np.searchsorted(t, t_pass))
    before = i - 1 if i > 0 and t_pass - t[i - 1] <= MAX_FIX_GAP_S else None
    after = i if i < t.size and t[i] - t_pass <= MAX_FIX_GAP_S else None
    if before is not None and after is not None:
        w = 0.0 if t[after] == t[before] else (t_pass - t[before]) / (t[after] - t[before])
        lat = track["lat"][before] + w * (track["lat"][after] - track["lat"][before])
        lon = track["lon"][before] + w * (track["lon"][after] - track["lon"][before])
        gap = min(t_pass - t[before], t[after] - t_pass)
        near = before if w < 0.5 else after
        return float(lat), float(lon), float(track["sog"][near]), float(gap), True
    k = before if before is not None else after
    if k is None:
        return None
    return (
        float(track["lat"][k]),
        float(track["lon"][k]),
        float(track["sog"][k]),
        float(abs(t[k] - t_pass)),
        False,
    )


def known_position(speed_kn: float, gap_s: float, bracketed: bool) -> bool:
    """Whether a reported position can be compared with the image: interpolated between
    fixes on both sides, or from one fix after which the vessel can have moved at most
    50 m (speed times gap). A moving vessel with one fix minutes away is not compared."""
    if bracketed:
        return True
    if np.isnan(speed_kn):
        return gap_s <= 30.0
    return speed_kn * 0.5144 * gap_s <= POSITION_SLACK_M


def vessels_in(tracks: dict, t_pass: float, bbox: tuple) -> list[dict]:
    """Every vessel AIS places inside the box at the pass time, without its identity."""
    west, south, east, north = bbox
    found = []
    for mmsi, track in tracks.items():
        at = position(track, t_pass)
        if at is None or not (south <= at[0] <= north and west <= at[1] <= east):
            continue
        found.append(
            {
                "vessel": slick.pseudonym(mmsi),
                "lat": at[0],
                "lon": at[1],
                "speed_kn": None if np.isnan(at[2]) else round(at[2], 1),
                "fix_gap_s": round(at[3]),
                "position_known": known_position(at[2], at[3], at[4]),
                "length_m": float(track["length_m"]) if track["length_m"] else None,
                "type": track["ship_type"] or "unknown",
            }
        )
    return found


def erode(mask: np.ndarray, steps: int) -> np.ndarray:
    """Shrink a boolean mask by `steps` pixels (8-neighbourhood); the frame counts as off."""
    out = mask.copy()
    for _ in range(steps):
        padded = np.pad(out, 1, constant_values=False)
        rows, cols = out.shape
        out = np.logical_and.reduce(
            [padded[r : r + rows, c : c + cols] for r in range(3) for c in range(3)]
        )
    return out


def dilate(mask: np.ndarray, steps: int) -> np.ndarray:
    """Grow a boolean mask by `steps` pixels (8-neighbourhood)."""
    return ~erode(~np.pad(mask, steps, constant_values=False), steps)[steps:-steps, steps:-steps]


def groups(mask: np.ndarray, link: int) -> list[np.ndarray]:
    """Set pixels grouped so that pixels up to about 2 x `link` apart share a group."""
    joined = dilate(mask, link)
    return [g[mask[g[:, 0], g[:, 1]]] for g in blobs(joined)]


def extent_m(group: np.ndarray) -> float:
    """Diagonal of a group's bounding box in metres."""
    return float(np.hypot(np.ptp(group[:, 0]), np.ptp(group[:, 1])) * PIXEL_M + PIXEL_M)


def water_level(nir: np.ndarray, open_water: np.ndarray) -> tuple[float, float]:
    """Median and robust sigma of the near-infrared over open water on one pass."""
    values = nir[open_water]
    median = float(np.median(values))
    return median, float(1.4826 * np.median(np.abs(values - median)))


def object_threshold(level: float, sigma: float) -> float:
    return level + max(OBJECT_MIN_STEP, OBJECT_SIGMAS * sigma)


def blobs(mask: np.ndarray) -> list[np.ndarray]:
    """Connected groups of set pixels (8-neighbourhood), each as an array of (row, col)."""
    todo = {(int(r), int(c)) for r, c in np.argwhere(mask)}
    groups = []
    while todo:
        stack = [todo.pop()]
        group = []
        while stack:
            r, c = stack.pop()
            group.append((r, c))
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if (r + dr, c + dc) in todo:
                        todo.remove((r + dr, c + dc))
                        stack.append((r + dr, c + dc))
        groups.append(np.array(sorted(group)))
    return sorted(groups, key=lambda g: (g[0][0], g[0][1]))


def patch_mean(band: np.ndarray, row: int, col: int) -> float:
    """Mean over the 3 x 3 pixels (30 m) around a position."""
    return float(band[max(0, row - 1) : row + 2, max(0, col - 1) : col + 2].mean())


def check_vessel(
    row: int,
    col: int,
    length_m: float,
    nir: np.ndarray,
    darkest: np.ndarray,
    water: np.ndarray,
    limit: float,
) -> str:
    """Direction A for one reported position: "supported" when at least three pixels of
    reference water within 50 m plus half the vessel's length are as bright as an object
    and clearly brighter than the same pixels at their darkest pass."""
    reach = int((POSITION_SLACK_M + length_m / 2) // PIXEL_M)
    r0, r1 = max(0, row - reach), min(nir.shape[0], row + reach + 1)
    c0, c1 = max(0, col - reach), min(nir.shape[1], col + reach + 1)
    if r0 >= r1 or c0 >= c1:
        return "cannot tell"
    rr, cc = np.mgrid[r0:r1, c0:c1]
    near = (rr - row) ** 2 + (cc - col) ** 2 <= reach**2
    window = nir[r0:r1, c0:c1]
    bright = (window >= limit) & (window >= darkest[r0:r1, c0:c1] + OBJECT_MIN_STEP)
    hits = int((near & water[r0:r1, c0:c1] & bright).sum())
    return "supported" if hits >= SUPPORT_PIXELS else "cannot tell"


def empty_position_controls(passes: list[dict], masks: dict) -> dict:
    """How often the image test fires where no vessel reports itself: every vessel's
    position is tested again on each other pass on which AIS places no vessel within
    150 m plus the vessel's length of it."""
    tested = fired = 0
    for home in passes:
        for v in home["vessels"]:
            length = v["length_m"] or 0.0
            if not v["position_known"]:
                continue
            for other in passes:
                if other is home:
                    continue
                occupied = any(
                    np.hypot(o["x"] - v["x"], o["y"] - v["y"]) <= 150.0 + length + (o["length_m"] or 0.0)
                    for o in other["vessels"]
                )  # fmt: skip
                if occupied:
                    continue
                tested += 1
                fired += (
                    check_vessel(v["row"], v["col"], length, other["nir"], masks["darkest"],
                                 masks["water"], other["limit"]) == "supported"
                )  # fmt: skip
    return {"tested": tested, "supported": int(fired)}


def explained(blob_m: np.ndarray, vessels_m: list[tuple[float, float, float]]) -> int | None:
    """Index of the nearest vessel that accounts for a blob, or None. `blob_m` holds the
    blob's pixel centres in metres (x, y); each vessel is (x, y, length). A vessel accounts
    for a blob when its position is within 100 m plus its length of any blob pixel."""
    best, best_gap = None, None
    for i, (x, y, length) in enumerate(vessels_m):
        gap = float(np.min(np.hypot(blob_m[:, 0] - x, blob_m[:, 1] - y)))
        if gap <= MATCH_BASE_M + length and (best_gap is None or gap < best_gap):
            best, best_gap = i, gap
    return best


def norwegian_tracks(bbox: tuple, t_pass: float, cache: Path) -> dict:
    """Tracks of every vessel the open Norwegian AIS shows in the box within 15 minutes of
    the pass, with length and type from the same service's static records."""
    if cache.exists():
        return load_tracks(cache)
    when = datetime.fromtimestamp(t_pass, UTC)
    stamp = "%Y%m%d%H%M"
    r = requests.post(
        KYST + "positions/within-bbox-time",
        json={
            "bbox": ",".join(str(v) for v in bbox),
            "start": (when - timedelta(seconds=MAX_FIX_GAP_S)).strftime(stamp),
            "end": (when + timedelta(seconds=MAX_FIX_GAP_S + 60)).strftime(stamp),
            "minSpeed": 0,
        },
        timeout=300,
    )
    r.raise_for_status()
    fixes: dict[str, list] = {}
    for row in r.json()["data"]:  # mmsi, time, lon, lat, cog, sog, ...
        t = datetime.fromisoformat(row[1]).replace(tzinfo=UTC).timestamp()
        speed = np.nan if row[5] is None else float(row[5])
        fixes.setdefault(str(row[0]), []).append((t, row[3], row[2], speed))
    static = {}
    if fixes:
        r = requests.post(
            KYST + "statinfo/for-mmsis-time",
            json={
                "mmsiIds": [int(m) for m in fixes],
                "start": f"{when.year - 1}01010000",
                "end": f"{when.year + 1}01010000",
            },
            timeout=300,
        )
        if r.ok:
            static = {str(row["mmsi"]): row for row in r.json().get("data") or []}
    tracks = {}
    for mmsi, rows in fixes.items():
        t, lat, lon, sog = (np.array(c, dtype=float) for c in zip(*sorted(set(rows)), strict=True))
        info = static.get(mmsi, {})
        tracks[mmsi] = {
            "t": t,
            "lat": lat,
            "lon": lon,
            "sog": sog,
            "length_m": float(info["length"]) if info.get("length") else None,
            "ship_type": info.get("shiptypelevel5") or "unknown",
        }
    cache.parent.mkdir(parents=True, exist_ok=True)
    save_tracks(cache, tracks)
    return tracks


def scene(day: str, bbox: tuple, scene_id: str | None = None) -> dict | None:
    r = requests.post(
        STAC,
        json={
            "collections": ["sentinel-2-l2a"],
            "bbox": list(bbox),
            "datetime": f"{day}T00:00:00Z/{day}T23:59:59Z",
            "limit": 5,
        },
        timeout=60,
    )
    r.raise_for_status()
    features = sorted(r.json()["features"], key=lambda f: f["properties"]["eo:cloud_cover"])
    if scene_id:
        features = [f for f in features if f["id"] == scene_id]
    return features[0] if features else None


def read(item: dict, bbox: tuple) -> dict:
    """Near-infrared and true colour over the box, plus what is needed to place a point."""
    with rasterio.open(item["assets"]["nir"]["href"]) as src:
        xs, ys = transform("EPSG:4326", src.crs, [bbox[0], bbox[2]], [bbox[1], bbox[3]])
        window = (
            from_bounds(xs[0], ys[0], xs[1], ys[1], src.transform).round_offsets().round_lengths()
        )
        nir = src.read(1, window=window).astype(float)
        origin = src.window_transform(window)
        crs = src.crs
    with rasterio.open(item["assets"]["visual"]["href"]) as src:
        rgb = src.read([1, 2, 3], window=window)
    with rasterio.open(item["assets"]["scl"]["href"]) as src:  # 20 m scene classification
        scl = src.read(1, window=from_bounds(xs[0], ys[0], xs[1], ys[1], src.transform))
    rows, cols = nir.shape
    east, south = origin.c + cols * PIXEL_M, origin.f - rows * PIXEL_M
    lons, lats = transform(
        crs, "EPSG:4326", [origin.c, east, east, origin.c], [origin.f, origin.f, south, south]
    )
    return {
        "nir": nir,
        "rgb": rgb,
        "origin": origin,
        "crs": crs,
        # lon, lat of the image's top-left, top-right, bottom-right and bottom-left corners
        "corners": [[round(x, 6), round(y, 6)] for x, y in zip(lons, lats, strict=True)],
        "nodata_percent": round(100 * float((nir == 0).mean()), 1),
        "cloud_percent": round(100 * float(np.isin(scl, (3, 8, 9, 10)).mean()), 1),
    }


def to_pixels(origin, crs, lats: list[float], lons: list[float]) -> list[tuple]:
    """(row, col, x, y) of each position in the window's grid."""
    if not lats:
        return []
    xs, ys = transform("EPSG:4326", crs, lons, lats)
    return [(int((origin.f - y) // PIXEL_M), int((x - origin.c) // PIXEL_M), x, y) for x, y in zip(xs, ys, strict=True)]  # fmt: skip


def thumb(rgb: np.ndarray, row: int, col: int, half: int = 20) -> str:
    """A 400 m true-colour crop around an object, enlarged, as a JPEG data URI."""
    r0, c0 = max(0, row - half), max(0, col - half)
    crop = np.moveaxis(rgb[:, r0 : row + half + 1, c0 : col + half + 1], 0, -1)
    stretched = np.clip(crop.astype(float) * 2.2, 0, 255).astype(np.uint8)
    image = Image.fromarray(stretched).resize((164, 164), Image.NEAREST)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=82)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def queue(passes: list[dict], images: dict, keep: int = 12) -> list[dict]:
    """Inspection queue: open-water objects without an AIS report, largest first."""
    items = [
        {"day": p["day"], "pass_utc": p["pass_utc"], **o}
        for p in passes
        for o in p["objects"]
        if o["vessel"] is None
    ]
    items.sort(key=lambda o: (-o["pixels"], -o["peak_nir"], o["day"]))
    out = []
    for place, o in enumerate(items[:keep], start=1):
        out.append(
            {
                "place": place,
                "day": o["day"],
                "pass_utc": o["pass_utc"],
                "pixels": o["pixels"],
                "extent_m": o["extent_m"],
                "peak_nir": o["peak_nir"],
                "lon": o["lon"],
                "lat": o["lat"],
                "image": thumb(images[o["day"]], o["row"], o["col"]),
            }
        )
    return out


def overlay(rgb: np.ndarray, path: Path) -> None:
    """The region's true colour, unmarked, as a JPEG file to drape on a map."""
    # A gentle tone curve (lift the dark water, keep bright quays from clipping), then twice
    # the size with smooth resampling so 10 m pixels do not show as blocks on the map.
    scaled = np.moveaxis(rgb, 0, -1).astype(float) / 255
    toned = np.clip(1.35 * scaled**0.8, 0, 1)
    toned = np.where(toned > 0.75, 0.75 + (toned - 0.75) * 0.6, toned)
    image = Image.fromarray((toned * 255).astype(np.uint8))
    image = image.resize((image.width * 2, image.height * 2), Image.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, "JPEG", quality=85)


def picture(rgb: np.ndarray, vessels: list[dict], objects: list[dict]) -> str:
    """True colour of the region with every vessel and object marked, as a JPEG data URI."""
    scale = 2 if rgb.shape[2] <= 1000 else 1  # keep the embedded picture under ~1 MB
    stretched = np.clip(np.moveaxis(rgb, 0, -1).astype(float) * 2.2, 0, 255).astype(np.uint8)
    image = Image.fromarray(stretched).resize(
        (rgb.shape[2] * scale, rgb.shape[1] * scale), Image.BILINEAR
    )
    draw = ImageDraw.Draw(image)
    colours = {"supported": (63, 185, 80), "cannot tell": (147, 163, 179)}
    for v in vessels:
        x, y = (v["col"] + 0.5) * scale, (v["row"] + 0.5) * scale
        draw.ellipse([x - 9, y - 9, x + 9, y + 9], outline=colours[v["verdict"]], width=2)
    for o in objects:
        if o["vessel"] is None:
            x, y = (o["col"] + 0.5) * scale, (o["row"] + 0.5) * scale
            draw.rectangle([x - 11, y - 11, x + 11, y + 11], outline=(255, 166, 43), width=2)
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def sweep_pass(day: str, t_pass: float, data: dict, masks: dict, tracks: dict, bbox: tuple) -> dict:
    nir = data["nir"]
    level, sigma = water_level(nir, masks["open"])
    limit = object_threshold(level, sigma)
    vessels = vessels_in(tracks, t_pass, bbox)
    placed = to_pixels(
        data["origin"], data["crs"], [v["lat"] for v in vessels], [v["lon"] for v in vessels]
    )
    for v, (row, col, x, y) in zip(vessels, placed, strict=True):
        v.update(row=row, col=col, x=x, y=y)
        v["verdict"] = "cannot tell"
        if v["position_known"]:
            v["verdict"] = check_vessel(
                row, col, v["length_m"] or 0.0, nir, masks["darkest"], masks["water"], limit
            )
        inside = 0 <= row < nir.shape[0] and 0 <= col < nir.shape[1]
        v["on_reference_water"] = bool(inside and masks["water"][row, col])
    vessels_m = [(v["x"], v["y"], v["length_m"] or 0.0) for v in vessels if v["position_known"]]
    matchable = [v for v in vessels if v["position_known"]]
    objects, streaks, too_small = [], [], 0
    for group in groups((nir >= limit) & masks["open"], LINK_PX):
        if len(group) < MIN_PIXELS:
            too_small += 1
            continue
        if extent_m(group) > STREAK_M:
            streaks.append({"length_m": round(extent_m(group)), "pixels": len(group)})
            continue
        x = data["origin"].c + (group[:, 1] + 0.5) * PIXEL_M
        y = data["origin"].f - (group[:, 0] + 0.5) * PIXEL_M
        match = explained(np.column_stack([x, y]), vessels_m)
        row, col = (round(float(v)) for v in group.mean(axis=0))
        o_lon, o_lat = transform(data["crs"], "EPSG:4326", [float(x.mean())], [float(y.mean())])
        objects.append(
            {
                "row": row,
                "col": col,
                "lon": round(o_lon[0], 5),
                "lat": round(o_lat[0], 5),
                "pixels": len(group),
                "extent_m": round(extent_m(group)),
                "peak_nir": round(float(nir[group[:, 0], group[:, 1]].max())),
                "vessel": matchable[match]["vessel"] if match is not None else None,
            }
        )
    seen = {o["vessel"] for o in objects if o["vessel"]}
    for v in vessels:
        v["has_open_water_object"] = v["vessel"] in seen
    return {
        "day": day,
        "nir": nir,
        "limit": limit,
        "water_level": round(level),
        "object_threshold": round(limit),
        "vessels": vessels,
        "objects": objects,
        "single_pixels_ignored": too_small,
        "streaks": streaks,
    }


def summarise(result: dict) -> dict:
    vessels, objects = result["vessels"], result["objects"]
    big = [v for v in vessels if (v["length_m"] or 0) >= 50]
    return {
        "vessels_reporting": len(vessels),
        "vessels_position_known": sum(v["position_known"] for v in vessels),
        "vessels_supported": sum(v["verdict"] == "supported" for v in vessels),
        "vessels_50m_plus": len(big),
        "vessels_50m_plus_supported": sum(v["verdict"] == "supported" for v in big),
        "objects": len(objects),
        "objects_with_ais": sum(o["vessel"] is not None for o in objects),
        "objects_without_ais": sum(o["vessel"] is None for o in objects),
        "objects_without_ais_50m_plus": sum(
            o["vessel"] is None and o["extent_m"] >= 50 for o in objects
        ),
    }


def main() -> None:
    key = sys.argv[1] if len(sys.argv) > 1 else "aarhus"
    region = REGIONS[key]
    bbox = region["bbox"]
    loaded = {}
    for day, scene_id in region["scenes"].items():
        item = scene(day, bbox, scene_id)
        cache = ROOT / "data" / "slicks" / f"ais-{day}.npz"
        if item is None or (region["ais"] == "danish" and not cache.exists()):
            print(f"{day}: skipped (no scene or no AIS cache)")
            continue
        loaded[day] = (item, read(item, bbox), cache)
    if not loaded:
        raise SystemExit("nothing to sweep: no scenes or no AIS caches")
    darkest = np.min(np.stack([d["nir"] for _, d, _ in loaded.values()]), axis=0)
    water = darkest < WATER_NIR
    masks = {"water": water, "open": erode(water, SHORE_BUFFER_PX), "darkest": darkest}
    passes = []
    for day, (item, data, cache) in loaded.items():
        when = item["properties"]["datetime"]
        t_pass = datetime.fromisoformat(when).timestamp()
        if region["ais"] == "danish":
            tracks = load_tracks(cache)
        else:
            tracks = norwegian_tracks(
                bbox, t_pass, ROOT / "data" / "portcall" / f"ais-{key}-{day}.npz"
            )
        result = sweep_pass(day, t_pass, data, masks, tracks, bbox)
        result.update(
            pass_utc=when[:19],
            scene=item["id"],
            tile_cloud_percent=round(item["properties"]["eo:cloud_cover"], 1),
            box_cloud_percent=data["cloud_percent"],
            box_nodata_percent=data["nodata_percent"],
            summary=summarise(result),
            corners=data["corners"],
            overlay=f"overlay-{key}-{day}.jpg",
            image=picture(data["rgb"], result["vessels"], result["objects"]),
        )
        overlay(data["rgb"], ROOT / "data" / "portcall" / f"overlay-{key}-{day}.jpg")
        passes.append(result)
        print(day, "box cloud", data["cloud_percent"], "nodata", data["nodata_percent"],
              result["water_level"], result["object_threshold"], result["summary"],
              "single px", result["single_pixels_ignored"], "streaks", result["streaks"])  # fmt: skip
    controls = empty_position_controls(passes, masks)
    print("empty-position controls", controls)
    for result in passes:
        del result["nir"], result["limit"]
        for v in result["vessels"]:
            v["lat"], v["lon"] = round(v["lat"], 5), round(v["lon"], 5)
            for field in ("x", "y"):
                del v[field]
    out = ROOT / "data" / "portcall"
    out.mkdir(parents=True, exist_ok=True)
    sweep = {
        "key": key,
        "region": region["name"],
        "role": region["role"],
        "bbox": bbox,
        "queue": queue(passes, {day: data["rgb"] for day, (_, data, _) in loaded.items()}),
        "open_water_km2": round(float(masks["open"].sum()) * PIXEL_M**2 / 1e6, 1),
        "rule": {
            "water_nir": WATER_NIR,
            "object_sigmas": OBJECT_SIGMAS,
            "object_min_step": OBJECT_MIN_STEP,
            "min_pixels": MIN_PIXELS,
            "link_m": 2 * LINK_PX * PIXEL_M,
            "streak_m": STREAK_M,
            "position_slack_m": POSITION_SLACK_M,
            "support_pixels": SUPPORT_PIXELS,
            "shore_buffer_m": SHORE_BUFFER_PX * PIXEL_M,
            "max_fix_gap_s": MAX_FIX_GAP_S,
            "match_base_m": MATCH_BASE_M,
        },
        "sources": {
            "image": "Copernicus Sentinel-2 L2A, near-infrared and true colour, 10 m "
            "(Element84 Earth Search COGs)",
            "ais": region["ais_source"],
        },
        "empty_position_controls": controls,
        "passes": passes,
    }
    name = "sweep.json" if key == "aarhus" else f"sweep-{key}.json"
    (out / name).write_text(json.dumps(sweep), encoding="utf-8")
    print(f"wrote {out / name}: {len(passes)} passes")


if __name__ == "__main__":
    main()
