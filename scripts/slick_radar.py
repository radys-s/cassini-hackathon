"""Ships the radar saw near a slick that no AIS report accounts for.

    uv run scripts/slick_radar.py            # every slick the map view shows
    uv run scripts/slick_radar.py 4239127    # one detection
    uv run scripts/slick_radar.py --rematch  # redo only the AIS comparison of stored results

A slick with no fitting AIS track still came from somewhere. This looks in the same
Sentinel-1 image the slick was found in: a ship is a bright point on dark water. For a
box around the slick it

1. marks bright objects: pixels at least 12 dB above the surrounding water (1 km median),
   two or more connected pixels, farther than 1.5 km from land (Natural Earth 10 m) and
   not on or within about 200 m of a large bright area (islands the coastline misses);
2. drops fixed structures: an object that is also bright within 150 m in another
   Sentinel-1 pass of the same place (platforms, wind turbines, rocks awash);
3. compares the rest with AIS: every vessel whose last report is at most 10 minutes
   old, carried forward to the image time at its last speed and heading. Each vessel
   explains one object, the nearest within 1 km. An object with no vessel within 1 km is
   "object without an AIS report"; one within reach of a vessel already matched to a
   nearer object is "shared" and is not counted as unreported.

These are proximity matches of radar objects, tuned by eye on these scenes. They are not
a vessel detection rate and say nothing about ships the radar did not see.

That is a lead for a closer look, never a finding. Small boats and fishing vessels under
15 m have no AIS duty, the open AIS feeds have gaps, a moving ship is displaced in a radar
image by up to a few hundred metres, and skerries missing from the coastline or radar
ghosts of strong targets produce false objects. A ship that left the area before the
image is not in it at all, so this helps only when the source is still nearby.

Output: data/slicks/radar-<id>.json. No vessel identity is written.
Imagery: Copernicus Sentinel-1 RTC via Microsoft Planetary Computer.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
from scipy import ndimage

from cassini import drift, drift_data, drift_obs

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "slicks"
MARGIN_DEG = (0.2, 0.1)  # box around the slick, lon and lat
RES_DEG = 0.0002  # about 22 m north-south
BRIGHT_DB = 12.0
BACKGROUND_PX = 45  # about 1 km
MAX_PIXELS = 600  # larger bright patches are land or rain cells, not ships
LAND_KM = 1.5
FIXED_M = 150.0
AIS_WINDOW_S = 600.0
AIS_MATCH_M = 1000.0
LEAD_FIT = 1.0


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bright_objects(db: np.ndarray, bbox: tuple) -> list[dict]:
    """Centres of compact bright patches in a VV image (dB, row 0 = north)."""
    valid = np.isfinite(db)
    if valid.mean() < 0.2:
        return []
    filled = np.where(valid, db, np.nanmedian(db))
    # background from a coarse grid, so a ship does not lift its own surroundings much
    step = 5
    coarse = ndimage.median_filter(filled[::step, ::step], size=BACKGROUND_PX // step)
    background = np.kron(coarse, np.ones((step, step)))[: db.shape[0], : db.shape[1]]
    if background.shape != db.shape:
        background = np.pad(
            background,
            ((0, db.shape[0] - background.shape[0]), (0, db.shape[1] - background.shape[1])),
            mode="edge",
        )
    # Large bright areas (islands missing from the coastline, rain cells): their rim stands
    # out against the local background and would break into ship-sized pieces.
    wide, _ = ndimage.label(valid & (filled - np.nanmedian(db) >= BRIGHT_DB))
    sizes = np.bincount(wide.ravel())
    big = np.isin(wide, np.flatnonzero(sizes > MAX_PIXELS)) & (wide > 0)
    near_big = ndimage.binary_dilation(big, iterations=10)
    mask = valid & (filled - background >= BRIGHT_DB) & ~near_big
    labels, _ = ndimage.label(mask)
    out = []
    for i, where in enumerate(ndimage.find_objects(labels), start=1):
        patch = labels[where] == i
        size = int(patch.sum())
        if size < 2 or size > MAX_PIXELS:
            continue
        rows, cols = np.nonzero(patch)
        row = where[0].start + rows.mean()
        col = where[1].start + cols.mean()
        out.append(
            {
                "lon": round(bbox[0] + (col + 0.5) * RES_DEG, 5),
                "lat": round(bbox[3] - (row + 0.5) * RES_DEG, 5),
                "pixels": size,
                "above_water_db": round(float((filled - background)[where][patch].max()), 1),
            }
        )
    return out


def off_land(objects: list[dict], is_land) -> list[dict]:
    """Keep objects with no land within LAND_KM (centre and eight points around it)."""
    kept = []
    for o in objects:
        dlat = LAND_KM / 111.2
        dlon = dlat / np.cos(np.radians(o["lat"]))
        lats = np.array([o["lat"] + a * dlat for a in (-1, 0, 1) for _ in range(3)])
        lons = np.array([o["lon"] + b * dlon for _ in range(3) for b in (-1, 0, 1)])
        if not is_land(lats, lons).any():
            kept.append(o)
    return kept


def near_any(o: dict, others: list[dict], metres: float) -> bool:
    if not others:
        return False
    lat = np.array([p["lat"] for p in others])
    lon = np.array([p["lon"] for p in others])
    return bool((drift.distance_m(o["lat"], o["lon"], lat, lon) <= metres).any())


def reported_positions(tracks: dict, t_image: float) -> list[dict]:
    """Where each vessel was at the image time, for vessels whose last report is at most
    AIS_WINDOW_S old. The AIS of a case ends at the image, so the position is carried
    forward from the last report at the speed and heading of the last two reports (when
    those are at most 20 minutes apart); otherwise the last report is used as it is."""
    out = []
    for track in tracks.values():
        before = np.flatnonzero(track["t"] <= t_image + 1.0)
        if before.size == 0:
            continue
        i = int(before[-1])
        age = float(t_image - track["t"][i])
        if age > AIS_WINDOW_S:
            continue
        lat, lon = float(track["lat"][i]), float(track["lon"][i])
        if i > 0 and 1.0 <= track["t"][i] - track["t"][i - 1] <= 1200.0:
            share = age / float(track["t"][i] - track["t"][i - 1])
            lat += share * float(track["lat"][i] - track["lat"][i - 1])
            lon += share * float(track["lon"][i] - track["lon"][i - 1])
        out.append({"lat": lat, "lon": lon, "age_s": round(age)})
    return out


def match(objects: list[dict], reported: list[dict]) -> None:
    """Give each object an AIS status, one vessel per object.

    Pairs within AIS_MATCH_M are taken nearest first; a vessel explains one object only.
    "ais": matched to its own vessel. "shared": within reach of a reporting vessel that
    is already matched to a nearer object (two hulls alongside, or a ghost of a strong
    target), so it cannot be called unreported. "none": no reporting vessel in reach.
    """
    pairs = []
    for i, o in enumerate(objects):
        o["ais"] = "none"
        for j, v in enumerate(reported):
            gap = float(drift.distance_m(o["lat"], o["lon"], v["lat"], v["lon"]))
            if gap <= AIS_MATCH_M:
                pairs.append((gap, i, j))
    taken_objects, taken_vessels = set(), set()
    for gap, i, j in sorted(pairs):
        if i in taken_objects or j in taken_vessels:
            continue
        taken_objects.add(i)
        taken_vessels.add(j)
        objects[i]["ais"] = "ais"
        objects[i]["ais_gap_m"] = round(gap)
        objects[i]["ais_age_s"] = reported[j]["age_s"]
    for _gap, i, _j in pairs:
        if i not in taken_objects:
            objects[i]["ais"] = "shared"


def scenes(bbox: tuple, t_image: datetime):
    """(the pass the slick was seen in, another pass of the same place) from the catalogue."""
    import planetary_computer
    from pystac_client import Client

    client = Client.open(drift_obs.PC_STAC, modifier=planetary_computer.sign_inplace)
    centre = [(bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2]
    point = {"type": "Point", "coordinates": centre}
    span = f"{t_image - timedelta(days=40):%Y-%m-%dT%H:%M:%SZ}/{t_image + timedelta(days=40):%Y-%m-%dT%H:%M:%SZ}"
    items = list(
        client.search(collections=["sentinel-1-rtc"], intersects=point, datetime=span).items()
    )

    def gap(item) -> float:
        when = datetime.fromisoformat(item.properties["datetime"])
        return abs((when - t_image).total_seconds())

    items.sort(key=gap)
    same = [i for i in items if gap(i) <= 120]
    other = [i for i in items if gap(i) > 6 * 3600]
    return (same[0] if same else None), (other[0] if other else None)


def look(result: dict, ais_rows: list, case) -> dict | None:
    lines = result["scene"]["lines"]
    pts = np.array([q for line in lines for q in line], dtype=float)
    bbox = (
        round(float(pts[:, 0].min()) - MARGIN_DEG[0], 4),
        round(float(pts[:, 1].min()) - MARGIN_DEG[1], 4),
        round(float(pts[:, 0].max()) + MARGIN_DEG[0], 4),
        round(float(pts[:, 1].max()) + MARGIN_DEG[1], 4),
    )
    t_image = datetime.fromisoformat(result["image_utc"]).replace(tzinfo=UTC)
    image, other = scenes(bbox, t_image)
    if image is None:
        return None
    is_land = drift_data.land_mask(bbox, ROOT / "data" / "ne_10m_land.geojson")
    db, meta = drift_obs.fetch_s1_vv_db(image.id, bbox, RES_DEG)
    objects = off_land(bright_objects(db, bbox), is_land)
    fixed_from = None
    if other is not None and objects:
        db2, meta2 = drift_obs.fetch_s1_vv_db(other.id, bbox, RES_DEG)
        earlier = bright_objects(db2, bbox)
        fixed_from = meta2["datetime"]
        for o in objects:
            o["fixed"] = near_any(o, earlier, FIXED_M)
    tracks = case.to_tracks(ais_rows)
    reported = reported_positions(tracks, t_image.timestamp())
    for o in objects:
        o.setdefault("fixed", False)
        gap = drift.distance_m(o["lat"], o["lon"], pts[:, 1], pts[:, 0])
        o["km_to_slick"] = round(float(gap.min()) / 1000, 1)
    match(objects, reported)
    moving = [o for o in objects if not o["fixed"]]
    return {
        "case": result["case"],
        "image": {k: meta[k] for k in ("item", "datetime", "source", "licence")},
        "fixed_checked_against": fixed_from,
        "bbox": list(bbox),
        "vessels_reporting": len(reported),
        "objects": sorted(objects, key=lambda o: o["km_to_slick"]),
        "without_ais": sum(o["ais"] == "none" for o in moving),
        "with_ais": sum(o["ais"] == "ais" for o in moving),
        "shared": sum(o["ais"] == "shared" for o in moving),
        "fixed": sum(o["fixed"] for o in objects),
    }


def displayed() -> list[Path]:
    files = list(OUT.glob("case-*-nodrift.json"))
    manifest = OUT / "fresh-list.json"
    if manifest.exists():
        scan = json.loads(manifest.read_text(encoding="utf-8"))
        ids = scan["ids"] if isinstance(scan, dict) else scan
        files += [OUT / f"fresh-{i}-nodrift.json" for i in ids]
    pilot = OUT / "dk-list.json"  # detections in Danish waters (slick_case.py --dk)
    if pilot.exists():
        ids = json.loads(pilot.read_text(encoding="utf-8"))["ids"]
        files += [OUT / f"dk-{i}-nodrift.json" for i in ids]
    return [f for f in files if f.exists()]


def rematch(case) -> None:
    """Redo the AIS comparison of stored results (no imagery is fetched)."""
    for path in sorted(OUT.glob("radar-*.json")):
        row = json.loads(path.read_text(encoding="utf-8"))
        ais = OUT / f"case-{row['case']}-ais.json"
        if not ais.exists():
            continue
        t_image = datetime.fromisoformat(row["image"]["datetime"]).timestamp()
        tracks = case.to_tracks(json.loads(ais.read_text(encoding="utf-8")))
        reported = reported_positions(tracks, t_image)
        match(row["objects"], reported)
        moving = [o for o in row["objects"] if not o["fixed"]]
        row["vessels_reporting"] = len(reported)
        for key in ("none", "ais", "shared"):
            name = {"none": "without_ais", "ais": "with_ais", "shared": "shared"}[key]
            row[name] = sum(o["ais"] == key for o in moving)
        path.write_text(json.dumps(row), encoding="utf-8")
        print(row["case"], "without AIS", row["without_ais"], "with AIS", row["with_ais"],
              "shared", row["shared"], flush=True)  # fmt: skip


def main() -> None:
    case = _load("slick_case")
    if "--rematch" in sys.argv:
        rematch(case)
        return
    only = {a for a in sys.argv[1:] if a.isdigit()}
    for path in sorted(displayed()):
        result = json.loads(path.read_text(encoding="utf-8"))
        case_id = result["case"]
        target = OUT / f"radar-{case_id}.json"
        ais = OUT / f"case-{case_id}-ais.json"
        if (only and str(case_id) not in only) or (target.exists() and not only):
            continue
        fresh = path.name.startswith("fresh")
        tops = result.get("likelihood_top") or []
        shown = "scene" in result and (not fresh or (tops and tops[0]["score"] >= LEAD_FIT))
        if not shown or not ais.exists():
            continue
        try:
            row = look(result, json.loads(ais.read_text(encoding="utf-8")), case)
        except Exception as error:  # noqa: BLE001 - one bad scene must not stop the run
            print(f"{case_id}: failed ({type(error).__name__}: {error})", flush=True)
            continue
        if row is None:
            print(f"{case_id}: no Sentinel-1 RTC scene at the image time", flush=True)
            continue
        target.write_text(json.dumps(row), encoding="utf-8")
        print(case_id, row["image"]["datetime"][:16], "objects without AIS", row["without_ais"],
              "with AIS", row["with_ais"], "fixed", row["fixed"],
              "vessels reporting", row["vessels_reporting"], flush=True)  # fmt: skip


if __name__ == "__main__":
    main()
