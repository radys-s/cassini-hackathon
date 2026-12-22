# Data sources

Rule: every dataset in the demo gets a row in **Used in the project** at the bottom
(name, link, licence, what we used it for). The submission must list all APIs, SDKs and
libraries.

## EU space data (the jury wants to see these)

### Copernicus Data Space Ecosystem (CDSE): main source
Free account: https://dataspace.copernicus.eu (each teammate makes their own).

| Tool | Use it for | Auth |
|---|---|---|
| **Copernicus Browser** https://browser.dataspace.copernicus.eu | look at scenes, compare dates, export images. Fastest way to find the demo image | account for download |
| **STAC catalogue** `https://stac.dataspace.copernicus.eu/v1` | scripted search. `uv run scripts/cdse_search.py prague 2026-10-01 2026-11-27` | **none** |
| **Sentinel Hub APIs** (Process, Catalog, Statistical) `https://sh.dataspace.copernicus.eu` | download a cropped, ready GeoTIFF of an AOI (perfect FlyPix input) | OAuth client from the dashboard https://shapps.dataspace.copernicus.eu/dashboard/ |
| **openEO** `https://openeo.dataspace.copernicus.eu` | server-side time series and indices (NDVI, flood masks) from Python | account (OIDC) |
| **JupyterLab** on CDSE | notebooks next to the data, no downloads | account |
| **S3 / OData** | full original products (large) | account / S3 keys |

Verified 2026-11-27: STAC search returns Sentinel-2 L2A and Sentinel-1 GRD (as COGs)
over Prague for Oct–Nov 2026. Collections include `sentinel-1-grd`, `sentinel-2-l2a`,
`sentinel-2-l1c`, `sentinel-3-*`, `sentinel-5p-*`, and **CCM** (`ccm-optical`,
`ccm-sar`: Copernicus Contributing Missions, very high resolution, access restricted;
ask the organisers whether hackathon teams get a quota).

Sentinel cheat sheet:

| Mission | What | Resolution / revisit | Good for |
|---|---|---|---|
| Sentinel-1 | C-band SAR radar, sees through clouds and at night | 10 m / ~6–12 days | floods, ships, damage (coherence change), ground deformation |
| Sentinel-2 | optical, 13 bands | 10 m (RGB, NIR) / ~5 days | change detection, vegetation, burn scars, new tracks and clearings |
| Sentinel-3 | ocean/land colour, temperature | 300 m+ / daily | fires, large-scale |
| Sentinel-5P | atmosphere (NO2, CO, SO2) | ~5 km / daily | industrial activity, fires, explosions |

### Copernicus services (ready-made products)
- **Copernicus Emergency Management Service, Rapid Mapping**
  https://rapidmapping.emergency.copernicus.eu/ : damage grading maps and vectors for
  past activations (earthquakes, floods, conflicts). Great as **ground truth** to
  measure our detector.
- **Copernicus Land Monitoring Service** https://land.copernicus.eu : land cover,
  imperviousness, Urban Atlas.
- APEx algorithm catalogue (ESA) https://apex.esa.int/ : ready EO algorithms that
  run on CDSE.

### Galileo / EGNOS
- Galileo services: Open Service, **OSNMA** (navigation message authentication against
  spoofing), **HAS** (free high-accuracy corrections, ~20 cm), timing. Service status
  and documentation: https://www.gsc-europa.eu/
- Android raw GNSS measurements (Android 7+ phones; GnssLogger app) give the
  constellation per satellite and C/N0 (AGC on newer phones). That is enough to prove Galileo is used and
  to spot jamming.
- EGNOS: SBAS corrections over Europe (aviation, precision agriculture).
- Jamming context: https://gpsjam.org/ (daily map from ADS-B aircraft data).

## High-resolution imagery for FlyPix (objects need 0.1–0.5 m)

| Source | Resolution | Licence | How |
|---|---|---|---|
| **Maxar Open Data** STAC `https://maxar-opendata.s3.amazonaws.com/events/catalog.json` | ~0.3–0.5 m | **CC BY-NC 4.0** (non-commercial; fine for a hackathon demo, say it in the pitch) | `uv run scripts/maxar_cogs.py --events`, then `uv run scripts/maxar_cogs.py <event> --bbox w,s,e,n` lists tile URLs and dates. 55 disaster events with pre/post COGs, e.g. `Kahramanmaras-turkey-earthquake-23`, `Earthquake-Myanmar-March-2025`, `Floods-Spain-Oct24`. Paste a COG URL into FlyPix > Import External Imagery > Public COG. Verified: Antakya (`--bbox 36.15,36.19,36.18,36.22`) has tiles from 2021-09 and 2022-12 (before) and 2023-02-08/11 (after), ~70 MB each, 0.5–0.8 m |
| **ČÚZK orthophoto (Czechia)** WMTS `https://ags.cuzk.cz/arcgis1/rest/services/ORTOFOTO_WM/MapServer/WMTS/1.0.0/WMTSCapabilities.xml` | 12.5–25 cm | open (ČÚZK, attribution) | FlyPix > Import External Imagery > WMTS. Aerial, not space data, so use it as a complement |
| **Sentinel-2 public COGs** (Element84 Earth Search on AWS) | 10 m | Copernicus open licence | `uv run scripts/cdse_search.py <aoi> <from> <to> --source earth-search` prints `TCI.tif` true-colour URLs (a full tile is ~250 MB). FlyPix Public COG import, segmentation only |
| FlyPix Data Market | 0.3–30 m | paid / request | in app; per the Playbook it also lets you browse Copernicus imagery |
| Drone footage | 1–30 cm | ours | only if someone brings a drone |

## Context data
- **OpenStreetMap**: roads, hospitals, bridges. Czechia extract:
  https://download.geofabrik.de/europe/czech-republic.html, or Overpass API for small
  areas. ODbL licence (attribution).
- IPR Praha open data (Prague geodata), data.gov.cz (Czech national catalogue).
- CASSINI code repository (old projects and notebooks): https://github.com/cassinihackathons
- KINEIS satellite IoT connectivity (offered by CASSINI for live tests).

## Used in the project

| Dataset | Link | Licence | Used for | Added by |
|---|---|---|---|---|
| Microsoft Planetary Computer Sentinel-1 RTC, VV, relative orbit 94 ([collection](https://planetarycomputer.microsoft.com/dataset/sentinel-1-rtc); STAC item IDs below) | [Planetary Computer STAC](https://planetarycomputer.microsoft.com/api/stac/v1) | CC BY 4.0 (Sentinel-1 RTC) | 5 × 5 km Mariupol AOI centered at 47.102°N, 37.579°E; 3-scene median composites before (2022-01-03 `S1A_IW_GRDH_1SDV_20220103T033956_20220103T034021_041291_04E877_rtc`, 2022-01-27 `S1A_IW_GRDH_1SDV_20220127T033955_20220127T034020_041641_04F422_rtc`, 2022-02-20 `S1A_IW_GRDH_1SDV_20220220T033955_20220220T034020_041991_05004F_rtc`) and after (2022-06-08 `S1A_IW_GRDH_1SDV_20220608T034016_20220608T034041_043566_0533B1_rtc`, 2022-07-14 `S1A_IW_GRDH_1SDV_20220714T034018_20220714T034043_044091_054350_rtc`, 2022-08-31 `S1A_IW_GRDH_1SDV_20220831T034020_20220831T034045_044791_055954_rtc`). Derived VV backscatter change image in `docs/assets/spike-s1-mariupol.png`. | Codex |
| _(add a row when you use something)_ | | | | |
| Copernicus EMSR756 observed and cumulative flood extent | [Activation and product metadata](https://rapidmapping.emergency.copernicus.eu/backend/dashboard-api/public-activations/?code=EMSR756) | [Copernicus EMS terms](https://mapping.emergency.copernicus.eu/terms-and-conditions/) and [product attribution](https://mapping.emergency.copernicus.eu/about/citation-guidelines/) | Historical flood screening: Ostrava AOI05 DEL_MONIT02 (2024-09-20), Nysa AOI03 DEL_PRODUCT (2024-09-15), Głuchołazy AOI20 GRA_PRODUCT (2024-09-24) | Samko |
| OpenStreetMap road network via OSRM | [FOSSGIS routing service](https://routing.openstreetmap.de/about.html) | ODbL for OpenStreetMap data, credit © OpenStreetMap contributors | Current-road sample routes for the historical Ostrava flood comparison | Samko |
| DLR ZKI P02 Sentinel-1 flood mask and Sentinel-2 reference water mask | [ACT166 P02 archive and accompanying terms](https://services.zki.dlr.de/en/activations/items/ACT166/) | See the disclaimer and attribution in the archive | Verified bounds and checked for water-class pixels within the Ostrava site outline for the 2024-09-15 Czech–Polish flood case. | Samko |
| Polish National Register of Boundaries (PRG) | [GUGiK national register](https://www.geoportal.gov.pl/en/data/national-register-of-boundaries/) | Official public geodata, credit GUGiK / PRG | Nysa municipality (1607053) and county (1607) warning-footprint comparison | Samko |
| GHS-POP R2023A 100 m | [European Commission JRC population grid](https://human-settlement.emergency.copernicus.eu/ghs_pop2023.php) | European Union, reuse with source acknowledgment | R4_C20, 2020 and 2025 residential-population sensitivity checks | Samko |
| Copernicus Global Flood Monitoring | [EODC GFM STAC](https://stac.eodc.eu/api/v1/collections/GFM) | [Copernicus terms](https://global-flood.emergency.copernicus.eu/terms-of-service/) | 20 m Sentinel-1 flood and NoData checks for Nysa, 15–18 September 2024 | Samko |

## Sea drift replay (`scripts/drift_*.py`, details in `docs/oil-drift.md`)

- **Surface current:** Copernicus Marine SMOC through the Open-Meteo Marine API
  (`https://marine-api.open-meteo.com/v1/marine`), hourly, about 8 km. No key. CC BY 4.0,
  credit Open-Meteo and "Generated using E.U. Copernicus Marine Service Information".
- **Wind at 10 m:** ECMWF reanalysis through the Open-Meteo Archive API
  (`https://archive-api.open-meteo.com/v1/archive`, `cell_selection=sea`). No key. CC BY 4.0.
- **Second current source, used where the Open-Meteo daily quota ran out**
  (`cassini.forcing_open`, `scripts/slick_drift_variants.py --open`): HYCOM, the US Navy
  global ocean model (GOFS 3.1 GLBy0.08 expt_93.0 to 4 Sep 2024, ESPC-D-V02 after), through
  `https://ncss.hycom.org/thredds/ncss`. No key. US government work, public domain; credit
  the HYCOM Consortium. Not EU data and a different model: on three slicks with both, it
  differs from SMOC by about 0.2 m/s. Each case on the page names the current it used.
  NOAA GFS wind from the ERDDAP dataset `NCEP_Global_Best` was tried and rejected (values
  did not match platform observations).
- **Coastline:** ESA WorldCover 2021 v200 (10 m, from Sentinel-1 and Sentinel-2) via the
  Microsoft Planetary Computer collection `esa-worldcover`. CC BY 4.0, credit
  "© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021)".
- **Radar scene:** Sentinel-1 RTC item
  `S1A_IW_GRDH_1SDV_20241218T034044_20241218T034109_057041_070294_rtc` (2024-12-18 03:41 UTC)
  via the Planetary Computer collection `sentinel-1-rtc`. Copernicus Sentinel data.
- **Buoy tracks:** NOAA Global Drifter Program hourly positions from the AOML ERDDAP
  server (13 buoys, 35-48 N, 15-7 W, 2022-08-31 to 2022-09-07). Public domain, credit NOAA
  AOML Global Drifter Program.
- **Coarse fallback coastline:** Natural Earth 1:10m land (public domain); off by several
  km near Kerch, kept only as `--coast naturalearth`.
- **Base map in the demo:** OpenStreetMap tiles, ODbL, credit © OpenStreetMap contributors.
- **Incident facts:** NOAA IncidentNews 10889 (wreck position), EGU25-6129 (release time),
  Meduza 17 Dec 2024 and CEOBS (first sightings). Quoted, not redistributed.

## Slick-to-ship survey (`scripts/slick_*.py`, details in `docs/slick-leads.md`)

- **Slick detections:** SkyTruth Cerulean API, collection `public.slick_plus`
  (`https://api.cerulean.skytruth.org`), machine detections on Copernicus Sentinel-1.
  No key. No licence found (the API page says "free access"); credit "Slick detections:
  SkyTruth Cerulean (built on Copernicus Sentinel-1)", quote counts and derived results,
  do not republish raw geometries, and email SkyTruth before the repo goes public.
- **AIS:** Danish Maritime Authority historical AIS, daily zip files, e.g.
  `https://s3.eu-central-1.amazonaws.com/aisdata.ais.dk/2024/aisdk-2024-05-19.zip`
  (931,461,281 bytes, SHA-256 `0df413d8...26bd3e51`, full hashes in `docs/slick-leads.md`).
  Vessel identities are pseudonymised in every output. Licence: Danish public data
  (PSI Act no. 596 of 24 Jun 2005), attribution "Contains AIS data from the Danish
  Maritime Authority, used under the conditions for the use of Danish public data."
  (terms page not readable by script; checked via dma.dk/safety-at-sea/navigational-information/ais-data).
- **Live AIS (Finnish waters):** Fintraffic Digitraffic marine API
  `https://meri.digitraffic.fi/api/ais/v1/locations`, no key, CC BY 4.0, recorded by
  `scripts/ais_record.py` from Sat 28 Nov.

## Sentinel-2 before/after pairs (`scripts/s2_pair.py`)

- **What:** Sentinel-2 L2A surface reflectance, bands red (B04), green (B03), blue (B02),
  nir (B08) at 10 m, plus the scene classification (SCL, 20 m) for the cloud mask.
- **Where:** public cloud-optimised GeoTIFFs on AWS, found through the Element84 Earth
  Search STAC catalogue (`https://earth-search.aws.element84.com/v1`, collection
  `sentinel-2-l2a`). No account, no key.
- **Licence:** Copernicus Sentinel data, free, full and open; credit "contains modified
  Copernicus Sentinel data [year]".
- **Reproducibility:** every run writes `meta.json` with the STAC item ids, the asset URLs
  read, acquisition times, tile cloud cover, cloud fraction inside the window, the cloud
  filter used and whether a scene had to be reprojected.
- **Checked on:** Kuźnica crossing, Poland–Belarus, bbox `23.58,53.48,23.72,53.56`:
  `S2B_34UFE_20210608_0_L2A` and `S2B_34UFE_20220812_0_L2A`, same tile, no reprojection.
- **Turów NDVI replay:** same-tile Sentinel-2 L2A scenes `S2B_33UVS_20210724_1_L2A`
  and `S2B_33UVS_20240721_0_L2A`. Red, near infrared and scene classification
  assets were used on a 10 m grid. [Replay evidence](ideas/border-triage.md#verified-historical-replay).

## Worldwide slick detections of one week (`scripts/slick_world.py`)

- SkyTruth Cerulean API, collection `public.slick_plus`, all detections of 22 to 28 Nov 2026
  (8,270; read 29 Nov 2026 08:12 UTC) with bounding box, length, area, model confidence and
  compactness. CC BY-SA 4.0, credit SkyTruth Cerulean; derived from Copernicus Sentinel-1.
  Shown as unreviewed context dots only.

## Danish AIS for the pilot slick case (`scripts/slick_case.py --dk`)

- Danish Maritime Authority historical AIS, one ZIP per UTC day
  (`http://aisdata.ais.dk.s3.eu-central-1.amazonaws.com/2024/aisdk-2024-05-19.zip`, kept in
  the git-ignored `data/ais/`). Free to use with attribution to the Danish Maritime
  Authority. Read by `cassini.slick.read_ais`; raw rows hold vessel identities and stay
  local, the page shows letters only.

## Ship type and length for the slick view (`scripts/slick_ship_types.py`)

- **US cases:** `VesselType` and `Length` columns of the NOAA MarineCadastre daily AIS file
  already used for the positions (public domain).
- **Other cases:** Kystverket Kystdatahuset `ais/statinfo/for-mmsis-time` (NLOD, same as the
  positions), asked for 2020 to today because the table has one row per period of validity;
  it gives the register ship type, the AIS type code and the length. The few ships it does
  not know come from Global Fishing Watch vessel identity (`/v3/vessels/search`, dataset
  `public-global-vessel-identity:latest`; free token, non-commercial terms, attribution
  required), whose class is partly a model estimate and is shown as such.
- Type and length are self-declared by the crew and can be wrong. Only the class and the
  length are written (`data/slicks/ship-types/`, git-ignored); no name, MMSI or IMO.

## Global Fishing Watch Events API (apparent-fishing events)

- Endpoint: `https://gateway.api.globalfishingwatch.org/v3/events`, dataset
  `public-global-fishing-events:latest` (resolved to v5.0 on 2026-11-28).
- Access: free token (`GFW_API_TOKEN` in `.env`), **non-commercial terms**, attribution to
  Global Fishing Watch required. Raw responses hold vessel names and stay in the
  git-ignored `data/gfw/`; outputs use pseudonyms.
- Used by `scripts/gfw_zone_events.py`. Tested on 2026-11-28: record-level events work;
  the 4Wings report for `public-global-sar-presence` answered 404 "temporarily
  unavailable", so radar detections were not obtained from the API.
- Caveats from the provider: region tags of fishing events are computed from track points;
  the public authorisation indicator covers listed high-seas/RFMO registries only
  (https://api-doc.globalfishingwatch.org/our-apis/documentation/docs/v3/general-api-doc/data-caveats).

## Sentinel-2 true colour over Danish ports (port call check)

- Copernicus Sentinel-2 L2A `visual` COGs, 10 m, via Element84 Earth Search
  (`https://earth-search.aws.element84.com/v1`), no login. Scenes used: tile 32VNH on
  2024-05-18, 2024-07-30, 2024-08-06, 2024-10-15. Contains modified Copernicus Sentinel
  data (2024).
- Ship positions: Danish Maritime Authority historical AIS (see above), vessels shown as
  pseudonyms with length and type only.

## Norwegian open AIS (Kystdatahuset)

- **What:** historical AIS positions in Norwegian waters from 2016, Norwegian Coastal
  Administration (Kystverket), open API without login:
  `https://kystdatahuset.kystverket.no/ws/api/ais/positions/within-bbox-time`.
- **Licence:** Norwegian Licence for Open Government Data (NLOD); credit Kystverket.
  Check the terms on kystdatahuset.no before any reuse beyond the hackathon.
- **Used by:** `scripts/slick_case.py`. Vessel identities stay in `data/` (git-ignored).
- **Also used there:** Cerulean's source collection
  (`https://api.cerulean.skytruth.org/collections/public.source_plus/items`) for the rank
  of each candidate vessel; candidates are never written to outputs.

## NOAA MarineCadastre AIS (US waters)

- **What:** daily AIS files for US waters, `https://coast.noaa.gov/htdata/CMSP/AISDataHandler/2023/AIS_2023_MM_DD.zip`
  (about 340 MB each; 2024 and 2025 are not at this address).
- **Licence:** US government open data (NOAA Office for Coastal Management / BOEM); credit
  "MarineCadastre.gov".
- **Used by:** `scripts/slick_case.py --us`. Files stay in `data/ais/noaa/` (git-ignored).

## Basemap of the map view (app/atlas.html)

- **Sentinel-2 cloudless 2020 by EOX** (WMTS tiles, `tiles.maps.eox.at`): CC BY-NC-SA 4.0,
  attribution "Sentinel-2 cloudless by EOX IT Services GmbH (contains modified Copernicus
  Sentinel data 2020)". Non-commercial: fine for the hackathon demo, replace for a product.
- **Terrain tiles** (Mapzen terrarium on AWS open data, `elevation-tiles-prod`): open data,
  attribution "Mapzen / AWS"; sources listed at github.com/tilezen/joerd.
- **MapLibre GL JS 5.3.0** (BSD-3-Clause), loaded from unpkg; font Manrope (OFL) from Google Fonts.
- **Voyage register, Norway** (Kystdatahuset `api/voyage/for-ships/by-mmsi`, SafeSeaNet Norway
  notifications, Norwegian Coastal Administration, NLOD licence): origin, destination, ETD,
  ETA and ship type per notified voyage. Used for the next port of call of ranked ships.

- **Sentinel-1 RTC (radar backscatter, 10 m)** for `scripts/slick_radar.py`: Copernicus Sentinel data via Microsoft Planetary Computer (`sentinel-1-rtc`), free, full and open, attribution required.

## Pitch intro page (`app/pitch/`)

- three.js r128 (`app/pitch/vendor/three.min.js`, MIT licence, from cdnjs), inlined into
  `app/pitch/index.html` by `scripts/pitch3d/build_pitch.py`.
- The tanker and the radar satellite are our own models, built during the hackathon with
  Blender's Python module (`bpy` 4.2, GPL; run from a separate Python 3.11 environment, not
  a project dependency) by `scripts/pitch3d/ship_model.py` and `satellite_model.py`. No
  downloaded models or textures; the satellite is a stylised model in the style of a C-band
  radar satellite, not ESA artwork. The scenes are illustrations and show no data.
- Earth in the orbit scene: `app/pitch/earth.jpg`, reprojected by `scripts/pitch3d/earth_texture.py`
  from the map view's base mosaic, Sentinel-2 cloudless by EOX (contains modified Copernicus
  Sentinel data 2020; CC BY-NC-SA 4.0, credited on the page).
- Logo: `app/pitch/logo-mark.svg` and `logo.png`, drawn by us; other drafts in `app/pitch/logos/`.

## Manrope typeface (atlas)

- Manrope by Mikhail Sharanda, SIL Open Font License 1.1
  (https://github.com/sharanda/manrope). The variable woff2 subsets (latin, latin-ext,
  weights 400 to 700) come from Google Fonts and live in `app/fonts/`, so the atlas keeps
  its type offline; `scripts/atlas_offline.py` inlines them into the offline page.
