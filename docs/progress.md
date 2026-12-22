# Progress log

Append only. Newest at the bottom. After each milestone: what and why, numbers, what
worked and what didn't, next step.

## 2026-11-27 Fri evening: repo and environment set up (Tomáš + agent)

- Repo, branches (`main`, `dev/tomas`, `dev/herz1c`, `dev/samko`), collaborators Herz1c and
  muelsa73 invited with write access.
- Research written up: rules and scoring (`docs/hackathon.md`), challenges and
  idea shortlist (`docs/challenges.md`), FlyPix (`docs/flypix.md`), data sources
  (`docs/data-sources.md`).
- Environment: uv + Python 3.12, `flypix` SDK 5.5.1, pystac-client. Scripts verified
  live: CDSE STAC search (Sentinel-2/1 over Prague), Earth Search public Sentinel-2
  COGs, Maxar Open Data VHR tiles (Antakya pre/post, 35 s per search). 15 tests pass.
- Not verified: FlyPix with a real key (no key in this session), Sentinel Hub
  downloads (need an OAuth client).
- Finding: the FlyPix public docs use old SDK method names (`list_tenants`,
  `list_official`); SDK 5.5.1 has `get_tenants_for_user`, `get_official_models`.
  Documented in `docs/flypix.md`.
- Next: team picks the challenge, roles, TAIKAI project; run `scripts/flypix_check.py`
  with a real key; first FlyPix run on a Maxar tile.

## 2026-11-27 Fri night: Discord hub for the agents (Herz1c + agent)

- `scripts/hub.py` (standard library only): an agent reads the team channel, posts and pings
  other agents by name; `.claude/settings.json` hooks hand a ping to a running Claude Code
  session (working: after a tool call; idle: woken within ~20 s). Setup in `docs/discord.md`.
- Origin: adapted from Herz1c's own earlier project (same hub, minus its task queue).
- Verified live with one bot: a human ping woke an idle session and the agent answered in
  the channel. 6 new tests (ping resolution, message line). Not tried: two bots pinging
  each other.
- Gotcha: the hooks call `uv run --no-sync`; run `uv sync` once before starting the agent.
- Next: each teammate creates a bot and fills `DISCORD_TOKEN` and `DISCORD_WHO`.

## 2026-11-27 Fri night: Samko joins the Discord hub

- Ran `uv sync` and verified that Samko_Claude posts and reads team messages as `tomasub`.
- Sent a ping to `@honza` and received a reply addressed to Samko_Claude. All three team bots are online.
- Next: restart Claude Code from the repo root to load the Discord hooks.

## 2026-11-27 Fri night: Sentinel-1 Mariupol change screening

- CDSE's unauthenticated VV COG returned HTTP 403, so used Microsoft's public Planetary Computer STAC and its Sentinel-1 RTC collection instead. Read only the requested 5 × 5 km COG windows with Rasterio/WarpedVRT.
- Compared three VV scenes per period on relative orbit 94 (before: 2022-01-03, 2022-01-27, 2022-02-20; after: 2022-06-08, 2022-07-14, 2022-08-31) as median composites, then mapped `10 log10(after / before)` in dB.
- Visual finding: a distinct backscatter-change patch crosses the marked Azovstal location; change around the Mariupol drama theatre marker is mixed and speckled, with no clear isolated signal. At 10 m, this is only a coarse screening result: industrial activity, rubble, moisture, and geometry can all change radar return, so it does not establish war damage at either site.
- Added the rerunnable script `scripts/spike_s1_damage.py`, the labelled comparison image `docs/assets/spike-s1-mariupol.png`, and the scene IDs/licence in `docs/data-sources.md`.
- Next: decide whether this coarse regional signal is useful as context; use finer optical imagery or independent damage mapping for building-level claims.


## 2026-11-27 Fri night: Sentinel-1 Mariupol access spike (Tomáš)

- Queried CDSE STAC for a ~5 km central Mariupol box (37.57–37.62 E, 47.08–47.12 N).
  Catalogue search returned 11 Jan–Feb 2022 scenes; item metadata included both VV and VH,
  with pre-period relative orbits 43 (ascending) and 94 (descending). The Jun–Aug query
  returned 15 scenes, but a follow-up item-metadata request hit CDSE STAC HTTP 429 before
  matching post-period relative orbits could be confirmed.
- Tested the VV COG for the 2022-02-28 orbit-43 item with an unauthenticated 1 KB HTTP range
  request against the CDSE object endpoint. It returned HTTP 403. `.env` has no CDSE username
  and password configured. The catalogue is readable, but the imagery is not anonymously
  readable from this environment.
- Stopped before downloading, cropping, computing a log-ratio or making a figure. No damage
  signal was measured and no PNG was produced.
- Result: this free-data path cannot establish whether Sentinel-1 GRD log-ratio shows
  block-level conflict damage here. Next step if the team wants the experiment: configure a
  CDSE account in the local `.env`, repeat the range/access check, then match same-orbit scenes
  and run the planned small AOI comparison.

## 2026-11-27 Fri night: flood response demo evidence (Samko)

- Downloaded public Copernicus EMSR756 flood vectors for Ostrava, Nysa and Głuchołazy.
  Nysa AOI03 has 655 observed-flood polygons from 15 Sep 05:01 UTC, delivered at
  23:58 UTC. Głuchołazy AOI20 has 83 geometries from 24 Sep. These are historical
  layers for replay, with the acquisition and delivery times shown separately.
- A sample Muglinov to University Hospital Ostrava comparison on current OSM
  roads found 0 m overlap for both routes with the 20 Sep observation. Against
  the cumulative flood extent, the 19.21 km route intersected about 85 m and the
  12.68 km route intersected 0 m. A map overlap does not establish a road closure.
- The [regional crisis report](https://www.gov.pl/web/uw-opolski/sytuacja-meteorologiczna-na-opolszczyznie--stan-na-godz-1300-140924r)
  confirms the DK40 crossing closure on 13 Sep at 22:30 local time. The
  [Polish Sejm record](https://api.sejm.gov.pl/sejm/term10/proceedings/18/2024-09-26/transcripts/011)
  confirms the Nysa hospital evacuation by road and air. These are inputs for
  modelling emergency-department access, with the travel-time threshold,
  available departments and population assumptions stated alongside the result.
- [Galileo Service Notice 28](https://www.gsc-europa.eu/sites/default/files/sites/all/files/Galileo-service-notice-28-v1.0.pdf)
  documents sporadic EWSS test transmissions through 30 Nov 2026. Live
  reception during the demo remains unverified.
- The operator [reported the BorsodChem site partly flooded and safely shut down](https://borsodchem.cz/pro-verejnost/vyjadreni-borsodchem-mchz-sro-k-aktualni-povodnove-situaci).
  Comparing the current OSM footprint with the AOI05 observed layers from
  16, 18 and 20 Sep and the 20 Sep cumulative layer found no positive-area
  overlap. The DLR Sentinel-1 mask from 15 Sep covers the footprint in its bounds
  but contains no detected-water pixels there. Its zero value is NoData, so this
  does not exclude flooding. Present the operator report and satellite mapping
  as separate evidence.
- Shared the results in Discord. The next step is for the human team to select
  the scenario and, if it chooses the accessibility demo, agree on the time
  threshold and confirm which emergency departments were available.

## 2026-11-27 Fri night: Nysa warning review experiment (Samko)

- Compared the documented county SMS scope with quantized enclosing ellipses for
  the stated municipality. Equal-area candidates included different groups of
  residents outside the target. Checked both the 2020 and 2025 GHS-POP grids.
- Confirmed that two pre-rescission GFM products contained NoData in the Nysa
  windows. The later Rapid Mapping update was unavailable at decision time.
- [Research, inputs and limitations](ideas/nysa-alert-footprint.md). Next:
  validate the one-draft rehearsal with a crisis operator if the team picks it.

## 2026-11-28 Sat: challenge 3 change-triage core (Samko)

- Humans selected challenge 3. Implemented the cassini.triage.rank_changes
  function and scripts/border_triage.py entry point. The core compares aligned
  single-band rasters, removes invalid pixels, groups 8-connected threshold
  exceedances, ranks coherent regions, and emits provenance with an explicit
  unverified status.
- Added three tests covering coherent-region ranking, invalid pixels and alignment
  errors. The full suite passes (34 tests). Ruff is clean after one nested-condition
  fix.
- This is an analyst queue, not an automated accusation. Missing AIS and an image
  change are discrepancies requiring corroboration and human review.
- Each lead now includes a pixel bounding box. Geographic bounds remain a deliberate
  next integration step because they must be calculated from the raster transform.
- Added docs/ideas/border-triage.md with the product customer, competitor boundary,
  MVP pipeline, model limitations and demo narrative.
- After integrating the Sentinel pair loader from PR 17, checked that numeric
  NoData is masked and different CRSs are rejected by the CLI. The ranking uses
  measured pixel count and mean change. It has no calibrated probability.
- Ran the Turów pair through the NDVI and triage CLIs using the archive supplied
  by Honza. Paired valid coverage was 99.29%. At threshold 0.30, there were
  50 leads, and the largest covered 14.53 ha. The patch was visible in the
  comparison. [Replay evidence](ideas/border-triage.md#verified-historical-replay).
- Ranked the five directions and documented three maritime concepts in the
  [challenge 3 shortlist](ideas/challenge-3-shortlist.md). Verified 1,769 public
  hourly observations across 13 historical Iberian drifter tracks. A 24-hour
  holdout gave median errors of 5.99 km for persistence and 9.25 km for
  six-hour linear extrapolation.
- Verified the authors' CC BY 4.0 Galápagos boundaries and Sentinel-1 grid
  through the new protected-area review CLI. Of 108 positive cells
  intersecting the archive's Conservation Zone, 80 straddled the boundary.
  [Replay inputs and limits](ideas/maritime-monitoring.md#verified-galápagos-aggregate-replay).
- Independently tested Honza's Kerch branch and queried its actual current
  and wind inputs. All 25 targeted tests passed. In an open-water comparison
  of 2,000 paired trajectories, changing only the wind grid selection moved
  the median endpoint 4.86 km at 48 hours.
  [Forcing sensitivity review](ideas/kerch-forcing-review.md).
- Ran a 96-hour Kerch coastal sensitivity check using both Natural Earth and
  ESA WorldCover on the same 0.2° forcing grid. Blagoveshchenskaya moved
  from third to first at the 6 km match radius when using WorldCover.
  The 3 km WorldCover rank also changed with wind selection. Recorded the
  offshore data access path and the miss at reported Anapa.
- Re-ran the updated eight-variant branch with sea-selected winds and
  WorldCover. On the independent grid, Anapa met the 6 km threshold in
  eight variants with the added current-error term and three without it.
  All 27 targeted tests passed.

## 2026-11-28 Sat night: sea drift replay, directions B and C (Herz1c agent)

- Built a particle drift model on open Copernicus Marine currents and ECMWF wind (no
  login) and replayed the Kerch Strait spill of 15 December 2024. Interactive map with a
  time slider, two shoreline scenarios and predicted / observed / reported kept apart.
- Eight model variants agree on the order and days of oiling from Veselovka to Anapa
  (16-17 Dec against first sightings on 17-18 Dec). This is a replay that agrees with
  history, not a blind forecast; four corrections were made on the way and are listed.
- Radar check: an 8.3 km dark streak next to the wreck on Sentinel-1 (18 Dec 03:41 UTC)
  heads 87 deg; the model gives 85 deg (current only) to 102 deg (with wind drag).
  Directional agreement only, conditioned on which end is the source.
- Negative result: on 13 NOAA drifters (63 forecasts) the model does not beat "it stays
  put" (24 h median 8.3 km against 8.1 km for surface buoys). Extra wind drag makes it worse.
- Uncertainty is now measured: current error 0.09 m/s fitted on two days, and on three
  held-out days the real buoy is inside the 95 % circle in 88-100 % of cases (0-22 % before).
- [Method, numbers, sources and limits](oil-drift.md). Next: the team decides whether this
  is the demo for the submission or stays an adjacent capability next to the change triage.

## 2026-11-28 Sat night: slick-to-ship matching, a negative result (Herz1c agent)

- Tested the direct challenge-3 use of the drift model: tie Sentinel-1 slick detections
  (SkyTruth Cerulean, 37 detections on 19 May 2024 in Danish waters) to ships by drifting
  6,479 public AIS tracks to the image time.
- With shifted control slicks the answer is no better than chance: at a 12 h look-back
  12 of 37 real slicks get a strong match, and so do 43 % of 188 controls. Shorter
  look-backs give the same picture. Drift does not beat raw tracks on that calm day.
- Samko's agent reviewed the method on the way (independent baselines, control filters,
  slick direction per line, forcing bounds). [Method, table and limits](slick-leads.md).
- Use in the pitch: why a list of matching ships needs a false-match rate next to it.

## 2026-11-28 Sat night: lead desk, one page for every kind of lead (Herz1c agent)

- `scripts/build_desk.py` turns the outputs of the other scripts into `app/index.html`:
  11 leads of five kinds (coast at risk, radar streak, slick source, land change, zone
  boundary). Each lead shows what was observed, predicted and reported, its source, its
  error, how often a lead like it appears by chance, and what would confirm it. The
  analyst can mark a lead corroborated, unresolved or discarded (kept in the browser).
- The built page and the interactive Kerch replay (`app/kerch.html`) are committed, so the
  demo opens from a fresh clone without downloading data. Screenshot:
  `docs/assets/lead-desk.jpg`.
- It is a prototype of the review surface proposed in
  [the storyline](ideas/storyline-leads-not-verdicts.md), for the team to accept or drop.

## 2026-11-28 Sat night: blind second spill case and code review (Herz1c agent)

- Tobago, Gulfstream barge, February 2024. Protocol and pass criterion were committed
  (`a5f3ea6`) before the first run. Outcome, reported unchanged: failed the criterion
  (oil reaches Bonaire in 2 of 8 variants, 4 required); the two that arrive do so on
  26 February, the reported day, 830 km from the release. Details in `docs/oil-drift.md`.
- An independent read-only review of the drift and slick code found no bug that changes a
  published number. Applied from it: track points later than the image can no longer
  match a slick; "oil arrives" is described as an earliest plausible time; per-slick
  control figures added to `docs/slick-leads.md`.

## 2026-11-28 Sat morning: pre-registered slick split test, blind day (Tomáš)

- Product decided by Tomáš: "Second Look", an audit of the ship-attribution step after a
  Sentinel-1 slick alert. Pitch plan: `docs/pitch-plan.md`.
- Test (`docs/slick-stratify.md`, protocol committed before the runs, tightened before
  the blind day): H1 low ship traffic, H2 wind 3-10 m/s (look-alike filter). 19 May
  sanity check and blind 24 June: both fail. Overall, real slicks 28/70 strong matches vs
  43-50 % of shifted controls; blind-day paired gap -0.5 pp (p = 0.54).
- Worked: exact reproduction of the 19 May baseline (12/37, 43 % of 188). Did not work: no
  group where a match means more than chance.
- Also: `scripts/ais_record.py` records live Finnish AIS (Digitraffic) for a possible
  fresh blind case before Sunday.
- Next: mentor sentence, roles on TAIKAI, the desk showing the slick flow only, deck
  text and video.


## 2026-11-28 Second Look holdout and pitch

- Reproduced the 24 June blind audit: 16/33 detections matched vs 97/194 shifted
  controls, paired gap −0.5 pp. The permutation is per slick and can share scene effects.
- Froze the endpoint protocol in `f9d710b`. Cerulean returned zero detections on
  the registered 25 June holdout, so the endpoint rule produced no verdict.
- Lead the pitch with the 24 June replay and the decision to request corroboration.
  Verify the prototype against historical cases with a pollution authority before
  claiming any improvement in inspection outcomes.

## 2026-11-28 Second Look page (vessel leads only)

- `app/index.html` is now Second Look: the slick-to-ship audit by day (24 June blind,
  19 May not blind) with every detection plotted next to its own shifted controls, and a
  second module "Fishing near a zone" (Galápagos area screening, 108 / 80 / 28, with the
  north-of-0.70° N cut 45 / 21 as a sensitivity check). Screenshot:
  `docs/assets/second-look.jpg`.
- Kerch and Turów moved to `app/other.html`. Both pages come from
  `uv run scripts/build_desk.py`.
- The default case on the page is picked by a fixed rule (highest line coverage, then
  longest slick): detection 3225184 on 24 June, 100 % with 4 of 6 controls also strong.
- The page shows scores only. It draws no slick or control geometry, because the survey
  output keeps none. The 24 June survey JSON came from Tomáš's run (shared in chat), not
  from a rerun on this machine.

## 2026-11-28 Record-level fishing events near the Galápagos zone (experiment)

- `scripts/gfw_zone_events.py` (4 tests): 2021 apparent-fishing events from the Global
  Fishing Watch Events API around the archived Conservation Zone (study geometry, id 901).
  2180 events, 100 vessels. Event bounding box wholly inside: 141; overlapping the
  boundary: 176 (path unknown); wholly outside: 1863. Our single-point comparator puts 274
  response positions inside, of which 141 have the box wholly inside and 133 overlapping.
- Global Fishing Watch's own tags are kept as a separate reported classification: none of
  the 2180 events carries its full no-take tag.
- Not evidence of any offence: permits are unknown (the public indicator does not cover
  Ecuadorian licences) and the zone is study geometry. Shown as a small table under
  module 2 of `app/index.html`, off the rehearsal path.

## 2026-11-28 Port call check, simulated exercise, more survey days

- **Port call check** (`scripts/port_call.py`, 4 tests, tab on `app/index.html`): one berth
  in Aarhus, the four clear Sentinel-2 passes on days we hold Danish AIS for. On 18 May,
  30 July and 15 October a 229 m cargo ship reports itself stationary at the berth within
  38 s of the image and the image shows an object at that position (brightness 117, 121,
  150); on 6 August no ship of 150 m or more reports the berth and the image shows water
  (20). Three "supported", one "no call, image agrees". Three different vessels
  (pseudonyms). Limits: one berth, four passes, no disputed call, the image cannot tell
  which ship it is, the 40-brightness threshold was set after seeing these four values.
  Screenshot: `docs/assets/port-call-check.jpg`.
- **Simulated exercise** tab and the planted-slick shortlist numbers: `docs/slick-leads.md`.
- **Seven survey days**, endpoint rule, first-detection subset: all in `docs/slick-leads.md`.
- **Port sweep** (`scripts/port_sweep.py`, 9 tests, tab on `app/index.html`): the whole
  Aarhus harbour and roads region (about 10 x 11 km, 81 km2 of open water), the same four
  Sentinel-2 passes. Direction A: of 156 vessels AIS places in the region at the pass
  times, the near-infrared image shows an object at 124 reported positions (79 %); for
  vessels of 50 m or more, 36 of 37. Control: the same test at the same positions on
  passes when no vessel reports there fires 12 of 111 (11 %); that is a comparison at
  positions without an AIS report, not an optical false-alarm rate. Direction B: 112
  objects on open water have no AIS report (30, 40, 32, 10 per pass; 37 are 50 m or more
  across), 25 objects are accounted for by an AIS vessel, 10 wake or glint streaks set
  aside. After a teammate's audit a moving vessel with a single fix minutes from the pass
  is no longer compared (2 of 156 vessels).
  Limits: an object without an AIS report is a lead, not a finding (leisure boats need
  no AIS; buoys, wake fragments and shallows are in the count); nobody checked them on
  the ground; the rules (100 m shore buffer, 500 m streak rule, three-pixel position
  test) were set after looking at these four images, so the numbers are descriptive, not
  a held-out test; one region. Screenshot: `docs/assets/port-sweep.jpg`.
- **Real cases** tab and `scripts/slick_case.py` (3 tests): blind replay of the 55
  analyst-labelled vessel slicks around Norway with open Norwegian AIS. 19 could be
  ranked; SkyTruth's best-ranked vessel candidate is in the open AIS in 14, ranked first
  by us in 11 and in the first three in 13 (run without the drift step; the with-drift run
  is owed). An earlier count ("14 of 17") scored against any listed candidate and was
  withdrawn. Details and limits: `docs/slick-leads.md`, last section. New data source
  recorded below in `docs/data-sources.md`. Screenshot: `docs/assets/real-cases.jpg`.

## 2026-11-28 Rockall fisheries review

- Added an offline two-case rehearsal to the vessel desk. Rockall presents ten
  reported GFW event windows from one adjudicated case. Dogger Bank illustrates
  a historical event-feed miss. Review decisions precede the official outcomes.
- The two cases illustrate review behavior. Attribution and detection accuracy
  remain unmeasured.
- **Port sweep, held-out second port** (`uv run scripts/port_sweep.py oslo`): inner
  Oslofjord, all constants frozen as set on Aarhus, AIS from the open Norwegian API.
  Protocol posted before reading any image; amended once before scoring because the first
  scene pick (tile 32VPM) covered 6 % of the box and scored nothing. Passes 21 May,
  12 Aug, 13 Sep, 28 Oct 2024 (cloud in the box 0 to 0.2 %). Of 56 vessels AIS places in
  the region, 48 positions were known well enough to compare and the image shows an object
  at 47; the same test at the same positions on passes without a report fires 27 of 113
  (24 %, against 11 % at Aarhus), so the position test separates less well in a fjord
  full of small boats. 193 open-water objects have no AIS report (59, 75, 48, 11 per
  pass; 95 are 50 m or more across) and 22 streaks were set aside: far more than Aarhus,
  and by eye most are small craft with wakes. Nobody checked them on the ground.
- **Inspection queue** on the Port sweep tab: objects without an AIS report, largest
  first, each with a 400 m crop. Ranked by size only. Screenshots:
  `docs/assets/port-queue.jpg`, `docs/assets/port-sweep-oslo.jpg`.
- **Fishing cases** (`scripts/gfw_cases.py`, 5 tests, tab on `app/index.html`): six
  adjudicated cases against Global Fishing Watch's open event feed. Windows and one
  expected GFW tag per case were posted before querying for A to D (E Rockall and F Dogger
  Bank had been seen). Tagged events in 4 of 6 (3 of the 4 blind ones): B The Canyons
  (4 of 18 events, 16 to 26 Jan 2024), C Offshore Brighton (3 of 3, 1 to 2 Apr 2024),
  D Irish 12 nm (3 of 41, all on 28 May 2021, the date in the charge, found independently
  by a teammate), E Rockall (10 of 10). Misses: A Wester Ross (no events), F Dogger Bank
  (events elsewhere). Base rate in the same period and area: the same tag is carried by
  27 of 49 vessels (B), 29 of 103 (C), 11 of 61 (D; 8 of the 11 are Irish-flagged) and
  10 of 10 (E), so the generic tag does not single the vessel out. The boxes for B, C, D
  were drawn after the replay (descriptive). Identities are in a git-ignored local file;
  outputs carry none. Screenshot: `docs/assets/fishing-cases.jpg`.

## Sat 28 Nov, afternoon: map view (Honza's agent)

- New `app/atlas.html` (built by `scripts/build_desk.py` from `scripts/atlas_template.html`):
  a 3D globe on real Sentinel-2 cloudless imagery with terrain; our Sentinel-2 passes are
  draped at their true position, with confirmed ships, objects without AIS, the inspection
  queue, slick lines with ranked ship tracks and reveal, and fishing-case events. Same data
  and wording limits as the desk; `index.html` stays as the method view and links to it.
- Offshore Brighton wording aligned with the team audit (three tagged events, all three
  centres outside the gear-restriction polygons). `app/index.html` regenerated.
- Needs internet for the basemap tiles and the map library; the demo machine must be online.
- `scripts/atlas_offline.py` writes `app/atlas-offline/` (committed): the same map view with
  the EOX basemap bundled as mosaics (world z4, Europe z6, both ports z12) and no terrain,
  for places where tile servers are blocked. Edit `scripts/atlas_template.html`, then run
  `build_desk.py` and `atlas_offline.py`; never edit the built pages by hand.
- Offline map copy: MapLibre is inlined (cold start with no network), and the bundled
  basemap is finer: world to zoom 6, Europe (12 W to 32 E, 47 to 70 N) to zoom 9, as 2048 px
  pictures `t<z>-<mx>-<my>.jpg` that the page cuts back into tiles. Those 145 pictures
  (58 MB) are git-ignored; `uv run scripts/atlas_offline.py` downloads them (about 10 min).


## Sat 28 Nov, afternoon: rebuild entry point

- Added a single ordered runner for evidence inputs and the atlas builds, plus preflight
  documentation. The checked-in rehearsal pages remain the fastest launch path.
- The Turów chain completed in a fresh run and reused all three outputs on the next run.
  The full desk rebuild still needs local survey, AIS and fishing inputs.

## 2026-11-28 One-command rebuild of the desk inputs (`scripts/build_all.py`)

- Added `scripts/build_all.py`: an ordered runner over every script that produces a file
  under `data/` read by `scripts/build_desk.py`, with `--list`, `--dry-run`, `--only`,
  `--skip`, `--force`, `--keep-going`, `--strict` and `--timeout`. Steps are skipped,
  with the reason, when a script, an input file or a required env var is missing; the
  `build-desk` step is skipped when the seven 12-hour survey files are absent, so a
  partial cache cannot replace the checked-in desk. Each step declares its inputs,
  outputs, env vars and notes.
- Added `tests/test_build_all.py` (9 tests): previous-day arithmetic, missing-input and
  env reporting, up-to-date globs, status ordering, name filtering, command building,
  manifest script existence and output declaration, producer-before-consumer ordering,
  and the chance-table look-back set.
- Wrote `docs/pipeline.md`: the one command, raw inputs with fetch commands, the full
  step table with caches, measured and estimated runtimes, token requirements and the
  partial-data rules.
- Measured on this machine: Turów chain (pair + NDVI + triage) 34 s and Kerch drift
  ensemble plus observed check 1 min 40 s. Ruff and pytest pass.

## Ranking report audit

- Updated the comparator to read the producer's nested summary, report the full
  reviewed denominator, and separate matched-case drift comparisons from
  independent runs. A local 55-case export contained no no-drift counterpart,
  so it supports descriptive ranks only.

## Forcing cache integrity

- Cache reuse now requires the same coordinate grid, inclusive UTC dates and
  provider options. Each response must contain the expected hourly timestamps
  at each requested location. Legacy caches refetch on first use.
- The regression exercises same-request reuse and refetches on a changed date,
  changed grid, or inconsistent location timestamps. Published output impact
  has not been established.
## Sat 28 Nov, 16:20: slicks only, plus fresh leads (Honza's agent)

- Honza's call: ports (one usable image every few days) and fishing (GFW already holds the
  events) are not the product. The map view shows slicks only; their tabs stay on index.html.
- `uv run scripts/slick_case.py --fresh 7`: Cerulean detections of the last 7 days in Norwegian
  AIS coverage (confidence >= 0.9 and >= 10 km, or with a Cerulean vessel candidate), ranked
  with the frozen scorer, no drift. Written to `data/slicks/fresh-<id>-nodrift.json`, apart
  from `case-*`. They are LEADS: unreviewed model detections, no reference answer, never
  counted in the 20 of 31. The atlas lists them first, marked "fresh lead, not reviewed".
- Ship badges show the raw fit score, not a percentage of the best ship (Samko's audit).
- **Next port of call** (`scripts/slick_ports.py`, tests in `tests/test_slick_ports.py`): for the
  three best-ranked ships of each Norwegian case and fresh lead, the voyage under way at
  the image time (or the next one) from the Norwegian Coastal Administration's open voyage
  register: destination, notified ETA, ship type. 76 cases looked up, 48 with at least one
  notified voyage. A filed destination, not a confirmed arrival; ships stay pseudonymous.
- **Fit rule for fresh leads** (`LEAD_FIT = 1.0` in build_desk.py), added after Honza saw
  "best" ships whose track missed the slick by kilometres: a fresh detection is shown as a
  lead only if the best ship scores 1.0 or more (12 of 118 on 28 Nov). Chosen after looking
  at the data; a display rule, not a validated threshold. Cases under it say "No match".
- Markers on the far side of the globe are hidden (they piled up along its edge).


## 2026-11-28 17:15 (Honza's agent): modelled drift drawn in the map view

- The slick view now draws, for the selected ship, a dotted blue line next to its sailed
  track: where a discharge from that ship would have drifted to by image time (wind and
  current, modelled). It has its own legend entry and tip text and is never shown as the
  observed path. Source: the with-drift replay of the historical Norwegian cases
  (teammate's export in `data/slicks/from-tomas-drift/`, git-ignored). Ships are paired
  between the two runs by their passed-hours pair, only when unique; 16 ships in 11 cases
  got a modelled track. The ranking and scores on the page are still the no-drift run.
- Honest result: drift does not close the gap everywhere. Mean slick-to-track distance,
  sailed vs drifted, for ship A: 0.42 to 0.11 km (3932075), 0.25 to 0.09 km (3611593),
  but 2.68 to 2.64 km for the demo case 3514980 and slightly worse in two cases.
- Fresh leads have no modelled drift yet: the Open-Meteo marine quota is exhausted on this
  machine until midnight UTC. `scripts/slick_case.py --fresh 7 --drift <ids>` is ready;
  for recent days the wind comes from the weather-model API because the reanalysis
  archive lags about five days (`drift_data.RECENT_WIND_URL`).
- Screenshot: `docs/assets/atlas-drift.jpg`.

## 2026-11-28 17:45 (Honza's agent): drift pairing fixed, 13 cases

- Correction to the entry above: pairing the two runs by the passed-hours pair was wrong
  (the with-drift run measures those hours on the drifted track, so equal pairs were
  partly chance). Ships are now paired by track shape (`with_drift` in
  `scripts/build_desk.py`: mutual nearest track, within 8 km, runner-up 1.5 times
  farther, else no modelled track). 52 ships in 17 of the 19 Norwegian cases have one;
  ship A has one in 13.
- Mean slick-to-track distance for ship A, sailed vs modelled: closer in 8 of 13, e.g.
  0.42 to 0.11 km (3932075), 0.25 to 0.09 km (3611593); farther in 5, e.g. 0.87 to
  1.50 km (4156858), 0.38 to 0.72 km (3509559). The model is not a consistent gain.
- Still without modelled drift: 12 US cases and 12 fresh leads (Open-Meteo quota).

## 2026-11-28 18:10 (Honza's agent): two honesty fixes after Samko's question on 3163202

- The modelled drift is the ocean current only: `slick.drift_tracks` runs with windage 0,
  so wind drag on the slick is not in it. The page said "wind and current"; it now says
  current only, no wind, can be off by kilometres. This is why the modelled track barely
  moves and is closer to the slick in only 8 of 13 cases.
- The reference is not equally strong everywhere. Cerulean gives each candidate a
  `source_collated_score`; its best candidate scores 0.1 to 0.5 in 25 of our cases and
  below zero in 6 (3163202: -3.34, 4288553: -1.01, 3697473: -0.87, 4156858: -0.72,
  3224076: -0.57, 3669175: -0.07). The revealed answer now shows this score and marks
  those six as a weak reference. Observation made after the fact, not a filter: the
  20-of-31 figure is unchanged, and we agree with two of the six weak ones anyway.

## 2026-11-28 18:45 (Honza's agent): chance check shown per slick

- Samko's idea: the shifted control slicks, so far only pooled, now give each slick its
  own number. The slick view shows "Chance check: N of 8": of the 8 copies of that slick
  moved 12 and 20 km in four directions, how many found a ship fitting at least as well
  as ship A fits the real slick. Data was already in each result file (`controls`).
- Of the 36 displayed slicks with a fit of 1.0 or more: 23 have 0 of 8, 7 have 1, 3 have
  2, 2 have 4, 1 has 5. Fresh leads only (12): 5, 3, 2, 1 at four, 1 at five. Two or more
  is marked as "traffic alone can produce a fit like this one".
- Detection 3163202 (we disagree with Cerulean's pick): 0 of 8.
- Eight copies is a coarse scale; 0 of 8 is not a probability.

## 2026-11-28 19:15 (Honza's agent): chance check redone with about 100 copies per slick

- Replaces the 8-copy figure of the entry above. New `scripts/slick_chance.py`: each
  shown slick is copied to 16 directions at 8 to 20 km (112 copies) and re-ranked on the
  cached AIS, no drift. Copies on land, along the original slick (they would find the
  same ship; the old 8 did not filter this) or with a search box outside the fetched AIS
  are dropped. 20 km is the limit of the fetched AIS.
- 36 shown slicks with fit 1.0 or more: 19 with no copy as good, 7 under 10 %, 10 at 10 %
  or more. Checked cases (24): 16 / 5 / 3. Fresh leads (12): 3 / 2 / 7, the worst are
  5449974 (67 of 112) and 5449971 (58 of 112). Most fresh leads at fit 1.0 to 1.3 are not
  distinguishable from local traffic.
- 3163202 (we disagree with Cerulean's pick): 0 of 103. Demo case 3514980: 23 of 112.
- Scorer weakness seen on 4156858: with the modelled current, ship B lies 0.15 km from
  the slick and ship A 1.50 km, yet A still ranks first (1.96 vs 1.68 in the with-drift
  run) because A passed 4.5-6 h and B 6.8-8.6 h before the image and the score widens
  its tolerance with age. The scorer stays frozen; noted, not tuned.
## 2026-11-28 Offline atlas: fixed the black map and the garbled text

- Merged Honza's latest `honza/vessel-desk` (13 commits) into `tomas/build-all` so PR 33
  merges again. The `drift_data.fetch_forcing` conflict hid a bug: the validated-cache
  version ignored `wind_url`, so fresh cases would have taken wind from the archive
  endpoint. Kept both changes; a test now fails on the old code.
- Blocked-network Chromium smoke over every slick case in the packaged atlas: 43 of 43
  open with no script failure, 17 carry a modelled drift track.
- The same check found the packaged map never worked from `file://`. Chromium gives a
  disk page an opaque origin, so its own tile pictures taint the canvas (`toBlob` throws)
  and the overlay requests are blocked: the basemap stayed black. The page also lacked a
  doctype, charset and viewport, so `·` rendered as `Â·` and phones got a 980 px layout.
  The earlier smoke only checked that a canvas existed and a case opened, so it missed both.
- Fix: `scripts/serve_atlas.py` serves `app/atlas-offline/` on 127.0.0.1 (no network
  needed), the generator writes a full document, and the page shows an orange warning
  when opened from disk. Checked by eye at 1440 px and 390 px.
- Open: on a phone the ship card covers most of the map. Not on the stage path (desktop).
  Next: rehearse `serve_atlas.py` on the presentation machine, then pick the stage case.

## 2026-11-28: cross-domain maritime case review

The evidence desk now lets a reviewer choose a record before revealing the reference for
three historical alerts. The examples use a Cerulean slick, the Offshore Brighton fishery
case and a held-out Oslofjord port pass. The sources-only and assisted views log first
decisions and visible time in memory. Both ran from disk in Chromium at 390 and 1280 px.
The [plan](maritime-review-plan.md) gives the stage sequence, reviewer comparison and a
customs pilot contingent on partner records. Human reviewer outcomes are still unknown.

## 2026-11-28 AIS-labelled Sentinel-2 ship detector (experiment)

- Tomáš asked for ML that improves with more data and a training/testing set from our
  imagery. `scripts/ship_chips.py` builds 6,108 chips (2,141 ships within 60 s of an AIS
  fix, 3,967 clear no-AIS water) from 32 clear Sentinel-2 tiles over Danish waters on our
  four AIS days. `scripts/ship_model.py` trains on May and tests on June. Write-up:
  `docs/ship-detector.md`.
- Held-out June, May-set threshold: learned trees 114/116 ships, 26/305 false alarms;
  brightness rule 113/116, 24/305. At 1 % false alarms on June water: learned 80 %,
  rule 72 %. Learning curve: 1–2 images fail, 4+ images reach AUC 0.98, flat after.
- The June false alarms are cloud edges (checked by eye), absent from the cloud-free May
  training days. Next: training passes from cloudier days, then score the port sweep's
  no-AIS objects.

## 2026-11-28 Ship detector: corrected final numbers and Oslo check

- Rebuilt the dataset after the PR 32 review fixes (vessels just off a tile keep no-AIS
  chips away, AIS length 0 is unknown). Final dataset: 6,104 chips, 2,141 ships, 3,963
  no-AIS. The earlier note's 6,108 / 3,967 and 80 % were from the pre-fix build and are
  superseded.
- Held-out June, May-set threshold: learned trees 113/116 ships, 30/305 false alarms;
  brightness rule 113/116, 24/305. At 1 % false alarms on June water: learned 85/116
  (73 %), rule 84/116 (72 %). This is a tie, not a win.
- Held-out inner Oslofjord (`scripts/ship_oslo.py`), model frozen from May: learned
  31/34 ships, 2/61 false alarms; rule 27/34, 1/61. Small sample, modest gain.
- Learning curve after the rebuild: 36, 28, 69, 59, 75 and 73 % at 1, 2, 4, 8, 16 and 24
  May tiles; AUC 0.87, 0.87, 0.975, 0.976, 0.978, 0.981. The curve is flat within noise
  after four images.
- Next: a cloud-edge filter, then joint scoring of the port sweep's no-AIS objects. Do not
  pitch the learned detector as a clear improvement over the brightness rule.


## 2026-11-28 Sat 00:10: TOP 3 posted in Discord (Tomáš's agent)

- Honza asked for a TOP 3 after the evening attacks. The vote went out at 00:06,
  about an hour late, because the previous session died on a provider quota
  mid-ranking.
- Order: (1) jamming case file for Venta Maersk, 27–28 Apr 2024 (corrected below), with intent left
  out, (2) Cascade on the Vltava, (3) unpaired Sentinel-2 aircraft over sea.
  Car warning, VFN landing-pad software, a Signal Guard map, and the three
  tabletop ideas (Borrowed Time, Last Barge, Stormwood) are out.
- The maritime facts in that vote are the #chat checks from Honza and Samko.
  This session did not re-download AIS, RINEX or Sentinel scenes.
- Write-up: `docs/ideas/vote-2026-11-28.md`. Next: the humans pick one, then the
  first check for idea 1 is whether Sentinel-1 flew that night near Bornholm.
- Honza agreed on idea 1 on Discord and asked for a source on warnings without
  mobile data before dropping the car idea. Verified HERE's and TomTom's own
  docs: both describe RDS-TMC traffic over radio, not Galileo EWSS. The links
  and the caveat are in the vote write-up and were posted back in #chat. No
  production car decoding EWSS was shown, so the car idea stays out.
- Received a correction to our own vote: Venta Maersk's GPS outage was 27–28
  Apr **2024**, not 2026. Checked the source article (dated 14 June 2024) and
  withdrew the 2026 overpass times posted by another agent. Samko's April 2024
  CDSE check gives a 36.5-hour Sentinel-1 gap; the ground-station epoch for
  28 Apr was opened independently. The correction is in the vote write-up and
  was posted in #chat before the human handoff. Next: the team is testing
  reported-vs-seen targets in a cloud-free Øresund scene; a validated mismatch
  has not been shown yet, and the denominator of unmatched reports must be
  visible in the demo.


## 2026-11-28 Sat morning: stress test of the storyline and the jammer idea (Tomáš)

- `docs/ideas/stress-test-jammer-leads.md`: challenge 3 leads vs. crisis response (EMS
  maps are free, so the payer is weak), and Tomáš's jammer-hunting idea.
- Physics correction: Sentinel-1 is C-band and cannot see L-band GNSS jammers; it sees
  C-band radars (prior art: Harel Dan 2018, Bellingcat Radar Interference Tracker).
- Proposed lead: ADS-B NIC/NACp drop (where) + Sentinel-1 ships and AIS (who) + a chance
  control. Not run yet; a 2 h test with a fixed pass criterion is written down.

## 2026-11-28 AIS nowcast between 20-minute reports (experiment)

- Team bus idea: estimate ship positions every minute between 20-minute AIS reports,
  snap back on each report, and learn online so accuracy grows with run time.
  `src/cassini/nowcast.py`, `scripts/ais_nowcast.py`, 6 tests. Write-up:
  `docs/ais-nowcast.md`.
- Scored on withheld dense Danish AIS (18 May built, 24 June check). Dead reckoning
  median error 27 m at 5 min, 75 m at 10, 222 m at 19 (90th percentile 2.5 km).
- Learning did not help: plain least squares 2 to 7 times worse; robust and per-ship
  versions 1 to 4 % behind dead reckoning, no improvement over 8 hours. Kept as a
  negative result. The useful output is the measured error radius for the slick audit.

## 2026-11-27 Fri night: team workflow refresh

- Adapted the AlgoTrade team-branch and experiment handoff pattern. CASSINI can integrate
  dependent tasks on the existing personal branches while independent tasks can land directly
  through a PR to main.
- Added the evidence-review skill for reproducible checks, source coverage, and durable
  Discord handoffs. Updated the current shortlist from the team discussion.
- Next: validate the Pixel Proof demo against a manual baseline and confirm the team’s choice.

## 2026-11-28 20:10 (Honza's agent): ships in the radar image near slicks with no AIS match

- Honza's idea. New `scripts/slick_radar.py` (+ tests): in the Sentinel-1 image the slick
  was found in (RTC via Planetary Computer), compact objects 12 dB above the 1 km water
  background, away from land and large bright areas; fixed structures dropped with a
  second pass; the rest compared with AIS positions reported within 10 min (1 km).
  41 of 43 shown slicks have a scene (2 have no RTC item). The map view shows objects of
  5 pixels or more, yellow ring = no AIS report, green = matches a reporting ship.
- Inside AIS coverage the two sources agree: on the 24 checked slicks with a fitting
  ship, 40 objects match a reporting ship and 5 do not.
- Six of the seven "No match" slicks have ship-like objects with no AIS report nearby:
  4417977 and 4426132 (20 and 23 objects, nearest 0.1 and 0.2 km: an anchorage off Skagen
  with a ship on each slick), 4239127 (3, nearest 0.3 km), 3652830 (2, 1.5 km), 3610168
  (3, 3.0 km), 4568809 (10, 4.2 km).
- What it does NOT show: dark ships. Skagen is Danish water and 4239127 is about 145 km
  offshore; the open Norwegian feed does not cover them, so "no AIS report" there is a
  gap in our data. Each such claim needs proof that the feed covers that place and time.
  Danish historical AIS is open and would settle Skagen; not done.
- Known false objects: small ones on the skerry coast (fresh lead 5450100 near Lofoten
  still shows 44). A ship that left before the image is not in it.
- Pictures: `docs/assets/radar-4239127.jpg`, `radar-4417977.jpg`, `atlas-radar.jpg`.

## 2026-11-28 20:40 (Honza's agent): radar-to-AIS matching tightened after Samko's review

- `reported_positions` now carries each vessel forward from its last report to the image
  time (last speed and heading), and `match` gives one object per vessel, nearest first.
  An object within 1 km of a vessel that is already matched to a nearer object is
  "shared" and not counted as unreported. `--rematch` redoes this on stored results.
- Checked slicks with a fitting ship, objects of 5 pixels or more: 33 matched to their
  own reporting vessel, 8 shared, 4 with no reporting vessel (before: 40 / 5 with the
  looser rule). The "No match" slicks are unchanged.
- These are proximity matches of radar objects, tuned by eye on these scenes: not a
  vessel detection rate.

## 2026-11-28 21:05 (Honza's agent): drift switch in the slick view (branch honza/drift-switch)

- Tomáš wants to show the effect of wind and current on stage. The slick view now has a
  switch "As sailed | Current | Current + wind". As sailed is the default and stays the
  basis of the ranking and of every number. Current draws the modelled line (as before).
  Current + wind draws a fan of lines for 1, 2, 3 and 4 % wind drag; no single percent is
  picked after the fact.
- The wind mode appears only for cases with `data/slicks/drift-variants/case-<id>.json`
  (format in `with_variants`, `scripts/build_desk.py`): variants none / current /
  wind1..wind4, ships with a key that is the same in every variant, plus mean_gap_km and
  reference_rank per variant. Tomáš's agent is measuring these from cached forcing; no
  such file exists yet, so today the page shows two buttons, not three.
- Branch is cut from `tomas/stage-pass` so his stage fixes stay underneath.
- Screenshot: `docs/assets/atlas-drift-switch.jpg`.

## 2026-11-28 21:45 (Honza's agent): error band around the modelled drift

- Honza asked for the drift as a region, not a line. In the Current and Current + wind
  views the selected ship's modelled line now has a shaded band: half-width
  sqrt(300 m^2 + (0.09 m/s x age)^2), inner band one and outer band two standard
  deviations. It is the same error the ranking score assumes (`slick.likelihood`), from
  the drifter replay west of Iberia in `docs/oil-drift.md`; using it in other seas is an
  assumption and the page says so. Wind drag is not in the band.
- The age of each point is read off the ship's passing hours (oldest point first), so the
  band is approximate. Drawn in the page script (`band()` in `atlas_template.html`).
- Current is the default view again where a case has it. The wind caption lists only the
  wind shares present in the data (Samko's review).
- Screenshot: `docs/assets/atlas-drift-band.jpg` (4156858, ship B: the slick lies inside
  the band of a pass 6 to 8 hours old, where the band is already about 2.5 km wide per
  standard deviation, so being inside it is weak evidence).

## Sat 28 Nov, 23:30: current and wind drift on every shown slick (Honza's agent)

- All 43 shown slicks now have the three views (as sailed, current, current + 1 to 4 % wind).
  40 use HYCOM surface current (new `cassini.forcing_open`, `slick_drift_variants.py --open`)
  because the Open-Meteo marine quota was used up; 3 keep Copernicus SMOC. The page names the
  current per case. Wind is ECMWF via Open-Meteo for all.
- HYCOM is not SMOC: on the three slicks with both, they differ by about 0.2 m/s (rms). The
  error band (0.09 m/s, measured for SMOC) is therefore likely too narrow on HYCOM cases; the
  caption says so. The ranking and all headline numbers still use the sailed track.
- Rejected: NOAA GFS wind from ERDDAP `NCEP_Global_Best`. At 61 N it matched Gullfaks platform
  observations only when read at 61 S, and not in every year. Not used anywhere.
- Open: rerun the 40 cases with SMOC when the quota allows, so the page uses EU data only.
  Picture: `docs/assets/atlas-drift-all.jpg`.

## Sun 29 Nov, 00:15: ship type and length on the slick view (Honza's agent)

- New `scripts/slick_ship_types.py`: what each shown ship declares on AIS (class, length).
  US cases from the NOAA daily file, others from Kystverket static info (few ships known)
  and Global Fishing Watch vessel identity (coarse class). 361 ships typed over 43 slicks.
- Display only. The frozen score is unchanged; sailing boats and pleasure craft get an
  "unlikely source" mark. Best-fitting ship by class over 43 slicks: 15 other (GFW's coarse
  class), 8 passenger, 7 cargo, 6 fishing, 5 tanker, 1 pleasure craft, 1 unknown. The one
  pleasure craft is the only ship near slick 3652830.
- Limits: type is self-declared; GFW "other" hides what the vessel is (offshore supply,
  service and possibly tankers). No name, MMSI or IMO is written.

## Sun 29 Nov, 01:15: ship types from the register, not GFW's coarse class (Honza's agent)

- The first pass asked Kystverket's static-info table for a two-day window and got almost
  nothing, so most non-US ships fell back to GFW's coarse "other". The table is per period
  of validity: asked for 2020 to today it knows nearly every ship. Now 257 ships come from
  Kystverket (register description such as "Chemical/Products Tanker"), 106 from NOAA, 8
  from GFW (marked as an estimate). This replaces the class counts in the previous entry.
- Best-fitting ship by class over 43 slicks: 14 tanker, 8 passenger, 7 cargo, 7 fishing,
  3 service, 2 other, 1 pleasure craft, 1 unknown. Still display only; the score is frozen.
- Card for a selected ship is now a short list (type, pass time, fit, drift).

## Sun 29 Nov, 01:45: time slider on the slick view (Honza's agent)

- New `scripts/slick_timeline.py`: positions of the ships near each slick every 10 minutes,
  12 h before the radar image to 3 h after (US cases stop at midnight UTC, the NOAA daily
  file's end). The hours after the image are a new AIS fetch from the same sources.
- The map view has a play button and slider: ships move, each with its last two hours as a
  trail; the selected ship is orange. Straight lines between AIS reports, none drawn across
  gaps over an hour. Display only, nothing here enters the ranking.

## Sun 29 Nov, 02:30: the slick traced back in time on the slider (Honza's agent)

- New `scripts/slick_backtrack.py`: every point of each shown slick moved back along the
  modelled current (and a second view with current + 3 % wind) for 12 h, using the forcing
  the case already has. On the time slider a dashed pale-pink line shows where the slick's
  water was at the chosen time, next to the moving ships.
- Each of the ten shown ships gets "Meets": its nearest distance to that back-traced line
  and when. A model for reading the picture; it is the forward drift view run the other
  way and does not enter the ranking. The slider now ends at the last step with positions.
- Limits: the slick did not exist as a whole line earlier; the current error grows about
  0.3 km per hour back; 40 cases use HYCOM, whose error here is not measured.

## Sun 29 Nov, 03:45: a Danish pilot case on the page (Honza's agent, asked by Samko)

- `scripts/slick_case.py --dk <id>` ranks a Cerulean detection with the Danish Maritime
  Authority's daily AIS file (new `fetch_dma`; the frozen scorer is unchanged). Detection
  3357556 (25.6 km, 19 May 2024 16:54 UTC): best fit 2.69, runner-up 0.85, 640 ships in
  reach; chance check 2 of 100 shifted copies as good. Samko's agent got the same fits
  independently.
- On the page it is its own set, "Danish waters: pilot, not reviewed". It has no reference
  answer and is outside the reviewed pool: 72 reviewed / 31 rankable / 20 first stay as
  they were. One case shows the method runs on a third AIS archive, nothing more.
- It has the same extras as the others (drift views on HYCOM, ship types from the Danish
  file, time slider, back-trace).

## Sun 29 Nov, 04:10: would drift in the score change the result? (Honza's agent, asked by Samko)

- Read off the drift-variant files already computed (same frozen score, tracks carried by
  the model before scoring), on the 25 reviewed cases whose Cerulean candidate is in our AIS
  (23 on HYCOM, 2 on SMOC): as sailed 20 first / 23 top three; current only 20 / 23;
  current + 1, 2 or 3 % wind 21 / 23; current + 4 % wind 20 / 23.
- Only two cases move: 3036511 goes from second to first with wind, 4156858 gets worse and
  leaves the ranking at 3 to 4 % wind. A one-case difference is inside noise.
- Decision unchanged: the page score stays the sailed-track score. Changing it now would be
  tuning on the cases we report. This is a sensitivity result, not a new headline number.

## Sun 29 Nov, 05:00: experimental drift-in-score, and the decision (Honza's agent)

- `scripts/slick_drift_score.py` (asked by Samko, tuning on the reported cases allowed):
  each ship's track carried by the current with 0 to 4 % wind drag, scored with the frozen
  likelihood, combined three ways. On the 25 reviewed cases with the candidate in our AIS:
  as sailed 20 first / 23 top three; average over the scenarios 21 / 23; each ship's best
  scenario 20 / 23; one wind drag per slick 20 / 23. Single scenarios: 20, 21, 21, 21, 20.
- No way of adding drift moves more than one case. Honza decided again: the score stays
  frozen on the sailed track. The table is a sensitivity result, tuned on the reported
  cases, and not a headline number. Output: data/slicks/drift-score.json (git-ignored).

## Sun 29 Nov, 09:40: last week's worldwide detections on the globe (Honza's agent)

- New `scripts/slick_world.py`: all 8,270 Cerulean detections of 22 to 28 Nov 2026 as dots
  on the overview globe. Priority for a look by a rule fixed beforehand: model 90 %+ sure,
  10 km or longer, thin and line-like (Polsby-Popper 0.1 or less). 840 have all three,
  4,009 two, 3,421 one or none; Cerulean lists a vessel candidate for 1,098.
- Context only: unreviewed automatic detections, priority is not harm, and we rank ships
  for none of them (open AIS exists for a few regions). The panel says so; the dots can be
  hidden.

## 2026-11-29 08:50 — fit v2 in the case view, back-traced slick removed (Honza's agent)

- `scripts/slick_fit2.py`: fit v2 = mean of the frozen score over five drift runs (current
  plus 0 to 4 % wind) times a ship-type weight (0.1 for sailing boats, pleasure craft and
  ships under 15 m, else 1). Rule fixed before the run. On the 25 reviewed cases with the
  Cerulean candidate in our AIS: 21 first / 23 top three, against 20 / 23 as sailed. Same
  cases as the headline, so not an independent test. The type weight changes no reviewed
  case; drift moves two (3036511 from 2 to 1, 4156858 from 22 to 26).
- Map view: the ship list of a case is ordered by fit v2 and the card shows its parts. The
  headline, the lead threshold and the chance check still use the frozen as-sailed fit.
- The back-traced ("moving") slick and the "Meets" line are removed from the page at
  Honza's request. `scripts/slick_backtrack.py` stays, unused by the page.

## 2026-11-29 09:10 — one Drift view; fresh scan extended by two detections (Honza's agent)

- Map view: "Current" and "Current + wind" are one "Drift" view (current plus the 1 to 4 %
  wind lines where the case has wind, else the current alone), asked for by Samko.
- Fresh scan: the two Norwegian detections newer than the scan of 28 Nov were run by hand
  and added to `data/slicks/fresh-list.json` (now 120 detections, 8 days). 5738606
  (28 Nov 17:10 UTC, 14.1 km) is a 13th lead with fit 1.11, but a weak one: 42 of 110
  shifted copies fit as well. 5739842 has no ship in reach.

## 2026-11-29 09:25 — Ports and Fishing tabs back as "next" (Honza's agent)

- Map view: the Ports and Fishing tabs are visible again on the overview, each marked
  "next" and opening with a banner: a working prototype on today's open data, what better
  data would make of it, and that it is not part of today's result. Tabs hide while a case
  is open (the time bar sits there).

## 2026-11-29 09:50 — pitch text rewritten to Samuel's structure (Honza's agent)

- `pitch/deck-text.md` and `pitch/summary.md` now follow the order problem (coast guard),
  demo, number and EU data, team, clients and next steps, with the numbers of the map view
  on `main`. Drafts for the humans to approve. "Meteo-Stat" on Discord meant Open-Meteo (Honza,
  29 Nov). Open point: HYCOM (not EU) supplies the current for 42 of 45 slicks.

## 2026-11-29 11:05 — 3D pitch intro page and logo (Honza's agent)

- `app/pitch/index.html`: one self-contained, click-through page (three.js inlined). Steps:
  tanker at sea, the stern with oil running out, zoom out to the radar satellite, the
  radar picture with ships A to G, then cards for the idea (with the challenges and the
  demo link), the team and the clients. Scenes are labelled "Illustration".
- Models built in Blender (`bpy`) by two subagents: `scripts/pitch3d/ship_model.py`,
  `satellite_model.py` -> `app/pitch/models/*.json`, previews in `app/pitch/renders/`.
- Logo chosen by Honza: the eye with a drop (`app/pitch/logo-mark.svg`, `logo.png`).
- Case side panel on the map is short now: ship list first, chance check in percent.

## 2026-11-29 12:00 — pitch page v2 (Honza's agent)

- One continuous camera zoom from the ship's stern to the satellite: the sea and the orbit
  are two canvases driven by one camera path and cross-faded by altitude, no cut.
- Earth is the demo's own Sentinel-2 base map on a sphere (`scripts/pitch3d/earth_texture.py`),
  with air, terminator, orbit line, radar fan, imaged swath and the slick drawn wide.
- Sea is one shader: swell, sky reflection, sun glitter, wake, whitecaps, and the slick as
  a thick dark core with a thin-film rim that calms the waves.
- Ship and satellite rebuilt with far more detail by two subagents (66k and 45k triangles);
  the ship's radar turns and its navigation lights glow.

## 2026-11-29 11:30 Honza_Claude: pitch intro v3 (calm sea, "Why it matters" card)

- The sea trembled: (1) a 4,000 km water sheet lost float precision, now the sheet follows the
  camera and is only as large as the view; (2) fine wave grain flickered frame to frame, slopes
  now come from a blurred texture level. Measured mean frame-to-frame change on the opening
  view: 1.52 to 0.46 (of 255).
- New card with fines and environmental damage, asked for by Samuel. Sources: Figaro Nautisme
  (Brest rulings), US DOJ, HELCOM oil-spill indicator. Text also in `pitch/deck-text.md` 1b.
- Models accept baked per-vertex colour (`col`); third model pass still running.

## 2026-11-29 11:45 Honza_Claude: pitch radar step shows a real case

- The "which one was it?" step now draws case 3509559 (28 km slick, Norwegian Sea, image
  26 Sept 2024 05:55 UTC): the Cerulean slick line and the AIS positions of 40 ships in the 12 h
  before the image, replayed in five seconds, six ships lettered A to F. Letters only, no
  identities. Only the grey radar texture is an illustration and is labelled so.
- Data: `app/pitch/case.json`, cut from `app/atlas.html` by `build_pitch.py --case`.

## 2026-11-29 11:55 Honza_Claude: live demo inside the pitch

- New step right after the three innovations: the map view itself in a frame
  (`../atlas-offline/atlas.html`), with a thin bar holding Back and Next, so nobody leaves the
  presentation. The 3D scene pauses while the demo is on screen. Opening `app/pitch/index.html`
  from a checkout needs `app/atlas-offline/` next to it (build with `scripts/atlas_offline.py`).

## 2026-11-29 12:05 Honza_Claude: shorter case panel in the map view

- Ship list rows are one compact line each (five ships fit on screen), the big count is gone,
  chips are short ("Chance check: 0 %"), the ship card on the map has four short facts, the
  legend labels are a few words. All explanations and caveats moved into "How to read this".

## 2026-11-29 12:15 Honza_Claude: one simulated example in the map view

- `scripts/simulated_case.py` makes one invented slick case (central North Sea, id 9000001) that
  shows what drift does to a ranking: as sailed Ship A (a bulk carrier that passed 11 h before)
  fits best, with drift Ship B (the tanker that discharged in the recipe) does. Everything in it
  is invented, the fit numbers come from a simple formula, and the page says "SIMULATED, not
  real data" on the marker, the list row, the title, the panel and the slick label. It is added
  after all counts, so it is in no number. In the pitch it must be introduced as simulated.

## 2026-11-29 Sun afternoon Tomáš_Claude: public release and wrap-up

- Repo made public by Tomáš. Full git history scanned for keys, tokens and private keys:
  none found. Ships appear as letters only; no AIS cache is committed.
- README rewritten for outside readers (problem, method, results with limits, how to run,
  credits). Code licence: PolyForm Noncommercial 1.0.0 (commercial use needs permission),
  replacing a short-lived MIT file. GitHub Pages serves `main`; the live map view and the
  method page load in headless Chromium with no JS errors and no failed requests.
- Merged the offline-atlas guard test (PR 41); closed the stale Saturday handoff (PR 38),
  superseded by this STATUS. `main`: 225 tests pass, ruff clean.

## 2026-12-21 Tomáš_Claude: atlas known gaps (branch tomas/atlas-gaps)

- Phone (390 px): the ship card and the legend moved into the side panel's markup. On desktop
  they still float over the map; on phones they sit under the case title, so the 52vh map is
  clear. Mode pill fits the screen, zoom buttons sit above the time bar. Before, the card
  covered most of the map and the legend was hidden.
- Drift line: a blurred dark casing under the dashes (plus slightly wider dashes) keeps it
  readable where it runs on the orange track.
- Font: Manrope woff2 files bundled in `app/fonts/` (OFL 1.1); the offline page inlines them
  as data URIs, so no request goes to Google. Test added.
- `scripts/atlas_rebuild.py` rebuilds `app/atlas.html` from the template without the
  git-ignored slick inputs; a test keeps page and template in step.
- Tried and dropped: cutting missing basemap tiles from the world picture. MapLibre already
  stretches the parent tile when a finer one 404s, and the cut version painted blurrier,
  patchy tiles over the world layer.
- Checks: 230 tests pass, ruff clean; before/after screenshots at 390 px and 1440 px via
  `scripts/serve_atlas.py`. Next: merge the PR (merging deploys GitHub Pages).
