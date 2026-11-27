---
name: flypix
description: Run object detection, semantic segmentation or change detection on satellite, aerial or drone imagery with the FlyPix AI platform (app.flypix.ai), via the UI, the Python SDK (flypix 5.5.x) or the FlyPix MCP server. Use for damage mapping, building, vehicle or structure detection, flood or area segmentation, and importing COG/WMTS imagery into FlyPix.
---

# flypix

Background and limits: `docs/flypix.md`. Read its "key limitation" section first:
objects need 0.1–0.5 m imagery; Sentinel-2 (10 m) is for segmentation of large areas only.

## 0. Preconditions
- `.env` has `FLYPIX_API_KEY` (from app.flypix.ai/account/api-keys). Never print it.
- `uv run scripts/flypix_check.py --save` works and wrote `data/flypix_models.json`
  (official models with ids). Pick models from that file, not from memory.

## 1. Get imagery into FlyPix
Fastest, no download: a **public COG URL**.
- VHR objects: `uv run scripts/maxar_cogs.py <event> --bbox w,s,e,n` → copy a
  `...-visual.tif` URL (before and after dates for change detection).
- Sentinel-2: `uv run scripts/cdse_search.py <aoi> <from> <to> --source earth-search`
  → copy a `TCI.tif` URL.
- Czech orthophoto: WMTS (URL in `docs/data-sources.md`).

UI: project → Files → + Add → Import External Imagery → Public COG / WMTS.
SDK (by URL, untested with a real key). Wrap calls in `ok()`: it exits with the API
message when a call returns an `ErrorModel` instead of data:
```python
from cassini.flypix_client import client, ok, tenant_id

with client() as c:
    tid = tenant_id(c)
    project = ok(c.projects.create_project(tenant_id=tid, name="damage-demo"))
    up = ok(
        c.files.upload_from_url(
            tenant_id=tid,
            project_id=project.project_id,
            filename="antakya-post.tif",
            file_url=COG_URL,
        )
    )
    RID = up.raster_id
```
Local GeoTIFF: `c.files.upload_v2(tenant_id=, project_id=, filename=, body=open(p, "rb"))`.
Then poll `c.rasters.get_raster(raster_id=...).status` until `PROCESSED` (not `FAILED`),
waiting 10 s between polls, for at most 15 min.

## 2. Estimate, then run (credits are shared)
```python
est = c.models.estimate_model_application_on_file(model_id=MODEL_ID, raster_id=RID)
print(est)  # tell the human the cost before going on
inf = c.models.apply_model_on_raster(model_id=MODEL_ID, raster_id=RID)
# poll c.models.get_inference_status(inference_id=inf.inference_id).status → FINISHED / FAILED
```
- In the UI, prefer **Regions** over **Full Image** (far cheaper).
- Change detection: `c.models.apply_change_detection(raster_id_a=BEFORE, raster_id_b=AFTER)`.
- Official building detector id (from the SDK quickstart): `01736030-4011-4951-b9b7-1fecf5d00f80`.

## 3. Read results
```python
import base64
from shapely import wkb

for v in c.vectors.get_vectors_for_raster(raster_id=RID):
    f = c.vectors.get_vector_features(vector_id=v.vector_id)
    names = f.classes  # {"<class id>": "name"}
    geoms = [wkb.loads(base64.b64decode(p)) for p in f.data.polygons or []]
    # parallel lists: f.data.ids, f.data.confidences, f.data.class_ids
```
Or export in the UI as GeoJSON with **EPSG:4326**. Save demo outputs to
`data/processed/` and add a row to `docs/data-sources.md`.

## 4. Custom model (only if no official model fits)
UI Training Mode: training regions, label **every** instance inside them, at least
one negative region per class, **~100+ instances per class** (under 30 fails).
Start before Saturday noon; training time is unknown.

## Gotchas
- SDK 5.5.1 names differ from the docs: `get_tenants_for_user` (not `list_tenants`),
  `get_official_models` (not `list_official`). The SDK is generated: inspect with
  `uv run python -c "from flypix import Flypix, models; help(Flypix(security=models.Security(api_key='x')).models)"`.
- Calls return either a model or an `ErrorModel` (`.detail`) or raise
  `FlyPixDefaultError` (401 means a bad key).
- MCP (`.mcp.json`) exposes the API as tools but **not uploads**; use the SDK or UI for those.
