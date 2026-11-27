---
name: eo-data
description: Find and get Earth observation and GNSS data for the CASSINI hackathon - Sentinel-1/2 via the Copernicus Data Space Ecosystem (STAC, Browser, Sentinel Hub, openEO), public Sentinel-2 COGs, Maxar Open Data VHR disaster imagery, Czech orthophoto, Copernicus EMS damage maps, OSM. Use when choosing an AOI or dates, searching scenes, downloading or cropping GeoTIFFs, or recording data provenance.
---

# eo-data

Catalogue with links and licences: `docs/data-sources.md`. Record every dataset you use
in its **Used in the project** table.

## Choose the source by the question

| Question | Source | Tool |
|---|---|---|
| Individual objects (buildings, cars, tents, damage) | Maxar Open Data VHR, ČÚZK orthophoto | `scripts/maxar_cogs.py`, WMTS |
| Large-area change (floods, burn scars, clearings, new tracks) | Sentinel-2 L2A | `scripts/cdse_search.py` |
| Through clouds / at night (floods, ships) | Sentinel-1 GRD | `scripts/cdse_search.py --collection sentinel-1-grd --no-cloud` |
| Ground truth for damage | Copernicus EMS Rapid Mapping vectors | download from rapidmapping.emergency.copernicus.eu |
| Roads, hospitals, bridges | OSM (Overpass for small AOIs, Geofabrik for Czechia) | |

## AOIs
Named boxes live in `src/cassini/geo.py` (`AOIS`). Add new ones there (WGS84
west, south, east, north) so every script and agent uses the same area. Keep demo AOIs
small (~1–5 km²) so FlyPix is cheap and fast.

## Recipes

Scene search (no login):
```bash
uv run scripts/cdse_search.py prague 2026-10-01 2026-11-27 --max-cloud 20
uv run scripts/cdse_search.py prague 2026-10-01 2026-11-27 --source earth-search --json  # public COG URLs
```

Maxar pre/post pair:
```bash
uv run scripts/maxar_cogs.py --events
uv run scripts/maxar_cogs.py Kahramanmaras-turkey-earthquake-23 --bbox 36.15,36.19,36.18,36.22
```
(Antakya: before tiles 2021-09-27 and 2022-12-22; after tiles 2023-02-08 and 2023-02-11.)

Cropped GeoTIFF from CDSE (needs `SH_CLIENT_ID`/`SH_CLIENT_SECRET` from the Sentinel Hub
dashboard; **not tested in this repo yet**; verify the output opens before you rely on it):
```python
from pathlib import Path

import requests
from cassini.config import env

tok = requests.post(
    "https://identity.dataspace.copernicus.eu/auth/realms/CDSE/protocol/openid-connect/token",
    data={
        "grant_type": "client_credentials",
        "client_id": env("SH_CLIENT_ID"),
        "client_secret": env("SH_CLIENT_SECRET"),
    },
    timeout=30,
).json()["access_token"]
evalscript = """//VERSION=3
function setup(){return {input:["B02","B03","B04"], output:{bands:3, sampleType:"UINT8"}};}
function evaluatePixel(s){return [2.5*s.B04*255, 2.5*s.B03*255, 2.5*s.B02*255];}"""
body = {
    "input": {
        "bounds": {
            "bbox": [14.40, 50.06, 14.44, 50.09],
            "properties": {"crs": "http://www.opengis.net/def/crs/EPSG/0/4326"},
        },
        "data": [
            {
                "type": "sentinel-2-l2a",
                "dataFilter": {
                    "timeRange": {"from": "2026-11-01T00:00:00Z", "to": "2026-11-27T00:00:00Z"},
                    "maxCloudCoverage": 20,
                },
            }
        ],
    },
    "output": {
        "width": 512,
        "height": 512,
        "responses": [{"identifier": "default", "format": {"type": "image/tiff"}}],
    },
    "evalscript": evalscript,
}
r = requests.post(
    "https://sh.dataspace.copernicus.eu/api/v1/process",
    json=body,
    headers={"Authorization": f"Bearer {tok}"},
    timeout=120,
)
r.raise_for_status()
Path("data/raw").mkdir(parents=True, exist_ok=True)
Path("data/raw/prague_s2.tif").write_bytes(r.content)
```

Server-side time series and indices: openEO at `https://openeo.dataspace.copernicus.eu`
(`uv add openeo`, then `openeo.connect(url).authenticate_oidc()`).

## Rules
- Data files go in `data/raw/` and `data/processed/` (git-ignored). Never commit rasters.
- When a library is needed (`rasterio`, `geopandas`, `openeo`, `osmnx`), add it with
  `uv add`, commit `pyproject.toml` + `uv.lock` together.
- Write the scene id, date, AOI and licence next to every derived product (in
  `docs/data-sources.md`), because the pitch must say exactly what space data was used.
