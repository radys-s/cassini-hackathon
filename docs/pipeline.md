# Demo and data rebuild

For a rehearsal, open the checked-in `app/index.html`. For the packaged map run
`uv run scripts/serve_atlas.py`: it serves `app/atlas-offline/` on 127.0.0.1 and opens it.
Opened straight from disk, the browser blocks the atlas's own pictures and the map stays
black (the page then shows an orange warning). The current package inlines MapLibre and includes local imagery.
Finer zoom tiles are optional local build assets. Verify a cold offline launch on the
demo machine before rehearsal.

## One command

From the repository root:

```bash
uv sync
uv run scripts/build_all.py --list
uv run scripts/build_all.py
```

`build_all.py` runs every script that produces a file under `data/` read by
`scripts/build_desk.py`, in dependency order, then rebuilds the pages. It is
idempotent: steps whose outputs already exist are skipped unless `--force` is given.
A step is skipped, with the reason, when its script, an input file or a required
environment variable is missing. `--strict` turns any skip into a failure, which is
useful in CI.

Useful flags:

- `--list` show every step and whether it is ready to run, without running anything.
- `--dry-run` print the commands, run nothing.
- `--only NAME` run steps whose name contains `NAME` (repeatable).
- `--skip NAME` skip steps whose name contains `NAME` (repeatable).
- `--force` rerun even when outputs exist.
- `--keep-going` continue after a failure instead of stopping.
- `--timeout SECONDS` per-step timeout (default 3600).

`--only` selects by name and does **not** add dependencies, so run the full command
once before trusting a partial rebuild.

## What it does not do

- It does not download the raw AIS archives, the GFW study archive or the private MMSI
  list. Those are listed below under "Raw inputs".
- It does not build the ship-detector dataset (`scripts/ship_chips.py`,
  `scripts/ship_model.py`, `scripts/ship_oslo.py`), which needs the Danish AIS archives
  and takes about an hour. See `docs/ship-detector.md` on the branch that carries it.
- It does not run FlyPix. FlyPix credentials are not needed for this pipeline.
- It does not change Honza's frontend. `build_desk.py` and `atlas_offline.py` are the
  only writers of `app/`; their inputs are the data files.

## Raw inputs (fetch once, outside git)

Danish AIS archives (14 days: 2024-03-19/20, 05-18/19, 07-29/30, 08-05/06,
09-15/16, 10-14/15, 06-23/24). Each is a few hundred MB.

```bash
mkdir -p data/ais
for d in 2024-03-19 2024-03-20 2024-05-18 2024-05-19 2024-06-23 2024-06-24 \
         2024-07-29 2024-07-30 2024-08-05 2024-08-06 2024-09-15 2024-09-16 \
         2024-10-14 2024-10-15; do
  curl -o "data/ais/aisdk-${d}.zip" \
    "https://s3.eu-central-1.amazonaws.com/aisdata.ais.dk/2024/aisdk-${d}.zip"
done
```

GFW study archive (Galápagos boundary review). Save both files into `data/gfw-study/`:

```bash
mkdir -p data/gfw-study
# raster_5th_degree.feather and galapagos_mpa_boundaries.csv.zip
# from https://doi.org/10.6084/m9.figshare.24309475.v4
```

Private MMSI list for the adjudicated fishing cases (git-ignored, hand-built):

```json
{"A": {"mmsi": "..."}, "B": {"mmsi": "..."}}
```

Save as `data/gfw/cases-private.json`. The output `data/gfw/cases.json` is pseudonymous.

Environment variables (`.env`, see `.env.example`): only `GFW_API_TOKEN` is needed
for the GFW stages. No Copernicus, CDSE or FlyPix key is needed for this pipeline.

## Steps and caches

Stages run in this order. Output names are the files `build_desk.py` looks for.

| Stage | Script | Main inputs | Outputs | Time |
|---|---|---|---|---|
| Survey (7 days x 1 look-back, plus 5 look-backs on 19 May) | `slick_survey.py` | `data/ais/aisdk-<day>.zip` and the previous day's archive; downloads Sentinel-2 scenes and Open-Meteo forcing | `data/slicks/survey-<date>-<h>h.json`, `data/slicks/ais-<date>.pkl` | 1-3 min per day, mostly AIS parsing; first run fetches forcing and caches it |
| Slick lead (one worked case) | `slick_leads.py --slick 3357603` | the 18/19 May AIS archives | `data/slicks/3357603/leads.json`, `map.png` | ~1 min |
| Pool | `slick_pool.py ... --tag all7` | the seven 12 h surveys | `data/slicks/pooled-all7.json` | seconds |
| Endpoint | `slick_endpoint.py ... --tag new5` | the five follow-up 12 h surveys | `data/slicks/endpoint-new5.json` | seconds |
| Likelihood exercise (simulated) | `slick_likelihood.py planted ...` | the five follow-up 12 h surveys | `data/slicks/lik-planted-seed1-<day>.json` | seconds |
| Real cases, no drift | `slick_case.py --no-drift` | network (Norwegian and NOAA AIS) | `data/slicks/case-*-nodrift.json`, `cases-summary-nodrift.json` | 1-2 min |
| Real cases, US, no drift | `slick_case.py --us --no-drift` | network (NOAA AIS) | `data/slicks/case-*-us-nodrift.json`, `cases-summary-us-nodrift.json` | 1-2 min |
| Port call card | `port_call.py` | `data/slicks/ais-<day>.pkl` for four days | `data/portcall/card.json` | ~1 min |
| Port sweep, Aarhus | `port_sweep.py` | the same four AIS caches; downloads Sentinel-2 scenes | `data/portcall/sweep.json`, overlays | 2-4 min |
| Port sweep, Oslo | `port_sweep.py oslo` | network (Norwegian AIS, Sentinel-2) | `data/portcall/sweep-oslo.json`, overlays | 2-4 min |
| GFW cases | `gfw_cases.py` | `data/gfw/cases-private.json`, `GFW_API_TOKEN` | `data/gfw/cases.json` | ~1 min |
| GFW zone events (2021) | `gfw_zone_events.py --year 2021` | `data/gfw-study/galapagos_mpa_boundaries.csv.zip`, `GFW_API_TOKEN` | `data/gfw/zone-events-2021.json` | 1-2 min |
| Turów pair | `s2_pair.py ... --name turow` | network (Sentinel-2 COGs, no login) | `data/pairs/turow/{before,after}.tif`, `meta.json` | ~30 s (measured) |
| Turów NDVI | `s2_ndvi.py data/pairs/turow` | the pair above | `data/pairs/turow/{before,after}_ndvi.tif` | seconds |
| Turów triage | `border_triage.py ...` | the NDVI rasters | `data/pairs/turow/leads.json` | seconds |
| Kerch drift ensemble | `drift_replay.py --case kerch2024 --ensemble --hours 192` | Open-Meteo forcing (cached) | `data/drift/kerch2024/ensemble.json` | ~1 min 40 s (measured) |
| Kerch observed | `drift_observed.py --case kerch2024` | Sentinel-1 scene download | `data/drift/kerch2024/observed.json` | ~1 min |
| Kerch map | `drift_map.py --case kerch2024` | `ensemble.json` | `data/drift/kerch2024/demo.html` | seconds |
| Drifter benchmark | `drift_benchmark.py` | Open-Meteo and NOAA drifters | `data/drift/drifters/benchmark.json` | 1-2 min |
| Galápagos figure | `mpa_grid_review.py data/gfw-study --figure ...` | `raster_5th_degree.feather`, pyarrow | `docs/assets/galapagos-boundary-review.png` | seconds |
| Pages | `build_desk.py` | the survey files above | `app/index.html`, `app/other.html`, `app/kerch.html`, `app/atlas.html` | seconds |
| Offline atlas | `atlas_offline.py` | `app/atlas.html`; fetches basemap tiles | `app/atlas-offline/atlas.html` | 1-3 min |

Times marked "measured" were timed on this machine during development; the rest are
estimates from the code's work and have not been timed on a clean machine. The
ship-detector scripts are the only ones with longer measured times (40 min to build
chips, 15 min to train).

Caches (kept between runs, git-ignored):

- `data/slicks/ais-<day>.pkl`: parsed Danish AIS for that day, written by `slick_survey.py`.
- `data/portcall/ais-oslo-<day>.pkl`: Norwegian AIS for the Oslo sweep.
- `data/drift/kerch2024/` and `data/drift/drifters/forcing_*.json`: Open-Meteo forcing.
- `data/ais/*.zip`: the raw archives.
- `.env`: credentials.

## Partial data

`build_desk.py` skips a module when its input is missing and says so; it never aborts
the whole page. The one exception is the slick audit: if no `survey-*-12h.json` exists,
`app/index.html` is left untouched, because a partial survey cache must not replace
the checked-in desk with fewer replay days. `build_all.py` mirrors this: the
`build-desk` step is skipped when the survey files are missing, and `--strict` turns
that skip into a failure.

## Demo machine rehearsal

1. Clone the vessel-desk branch into a fresh folder and record the revision used
   for rehearsal. The smoke check below used `f33d878`.

   ```bash
   git clone --single-branch --branch honza/vessel-desk https://github.com/radys-s/cassini-hackathon.git cassini-demo
   cd cassini-demo
   git rev-parse --short HEAD
   uv sync
   ```

2. With network access, open `app/atlas.html` in Chromium or Edge. In **Ports**,
   select Oslo, choose a pass and select one review item. In **Slicks**, open one
   case and reveal the comparison candidate. In **Fishing**, open a case and
   check the distinction between the feed result and the official evidence.
3. Optional, while still online: `uv run scripts/atlas_offline.py` generates the
   finer local tiles. Run it before travelling or disconnecting. Keep the whole
   `app/atlas-offline/` directory together when copying it to the demo machine.
4. Disable networking, run `uv run scripts/serve_atlas.py` and use the address it
   opens (`http://127.0.0.1:8000/atlas.html`), ideally in a fresh browser profile. Repeat the three module checks. If WebGL is unavailable, use
   the checked-in `app/index.html` for the method and replay screens.

At `f33d878` the checked-in online and packaged pages both initialized a map
canvas and opened the first case in all three modules in fresh Chromium profiles.
The packaged smoke check blocked external browser requests and used no regenerated
zoom tiles. This verifies the click paths and runtime on the test machine.

The packaged atlas rebuilt successfully from the clean `f33d878` checkout (72 MB)
and passed the same blocked-network smoke. Repeating the checked-in online and
packaged checks at `6fd2802` passed all three modules after the WebP change.
The rebuilt package check applies to `f33d878`. Rehearse the exact revision
selected for the stage on the actual demo machine.

With `--keep-going`, a failed stage still allows later diagnostics to run. App
generation and offline packaging are skipped after any earlier failure. In
strict mode a missing prerequisite also blocks packaging.

At `ce00c41` plus the merge of `4b1bfb9`, a blocked-network Chromium check opened all
43 slick cases (17 with a modelled drift track) with no script failure. It also found
that `file://` never worked: Chromium taints the tile canvas and blocks the image
requests, so the basemap stayed black, and the missing charset garbled `·` into `Â·`.
Both are fixed; the git-ignored zoom tiles still return 404 until step 3 is run.
