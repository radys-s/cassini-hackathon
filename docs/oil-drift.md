# Sea drift: where does it go, and how sure are we?

Directions B (oil spill impact) and C (search drift) of the challenge-3 brief share one
core: a cloud of particles moved by the sea-surface current and the wind. This page says
what was built, how to run it, what the checks against reality showed (including the one
the model failed), and what must not be claimed.

Status: working historical replay with an interactive map, merged to `main`.

![Replay map](assets/drift-kerch-replay.jpg)

## Run it

```bash
uv sync
uv run scripts/drift_replay.py --case kerch2024 --ensemble --hours 192   # 8 model variants
uv run scripts/drift_observed.py --case kerch2024                        # radar scene + check
uv run scripts/drift_map.py --case kerch2024                             # data/drift/kerch2024/demo.html
uv run scripts/drift_benchmark.py                                        # test on real buoys
```

No account or key is needed. The first run downloads about 120 MB into `data/drift/` and
takes a few minutes; later runs use the cache. Open `demo.html` in a browser (the base map
needs internet).

## How the model works

- 2,000 particles are released at the wreck position over 24 hours.
- Every 10 minutes each particle moves with the surface current, plus a fraction of the
  10 m wind (its own "wind drag", drawn once per particle), plus a random walk.
- Each particle also carries its own constant error of the current (0.09 m/s per
  component). This number is measured, see "Check 2".
- A particle that reaches land stops. In the "wash off" variants it can leave again
  with a half-life of 1, 6 or 24 hours, the way NOAA's GNOME model treats shorelines
  ([GNOME technical documentation](https://repository.library.noaa.gov/view/noaa/2620/noaa_2620_DS1.pdf)).
- "Oil arrives at a place" means 0.5 % of all particles are ashore within 6 km of it.
  With the current error switched on, those first particles are the ones whose error
  happens to point at that beach, so this is an earliest plausible arrival, not the
  middle of the forecast.

Code: `src/cassini/drift.py` (model), `src/cassini/drift_data.py` (inputs),
`src/cassini/drift_obs.py` (radar). 27 tests cover the drift modules.

### Inputs

| Input | Source | Resolution | Licence |
|---|---|---|---|
| Surface current | Copernicus Marine SMOC (circulation + tides + wave drift) through the [Open-Meteo Marine API](https://open-meteo.com/en/docs/marine-weather-api) | hourly, about 8 km, values rounded to 0.1 km/h by the API | CC BY 4.0 |
| Wind at 10 m | ECMWF reanalysis through the [Open-Meteo Archive API](https://open-meteo.com/en/docs/historical-weather-api), sea grid cells | hourly | CC BY 4.0 |
| Coastline | [ESA WorldCover 2021](https://esa-worldcover.org/) (made from Sentinel-1 and Sentinel-2) via Microsoft Planetary Computer | 10 m, used at about 50 m | CC BY 4.0 |
| Radar image | Copernicus Sentinel-1 RTC via Microsoft Planetary Computer | 10 m, used at about 50 m | Copernicus open licence |
| Buoy tracks | [NOAA Global Drifter Program](https://erddap.aoml.noaa.gov/gdp/erddap/tabledap/drifter_hourly_qc.html), hourly | position fixes | public domain |

## Case: Kerch Strait, 15 December 2024

Two tankers broke up in a storm south of the Kerch Strait. Release point and time used:
45.0842 N, 36.5713 E ("approximate", [NOAA IncidentNews 10889](https://incidentnews.noaa.gov/incident/10889)),
from 06:00 UTC, the time used by the published MEDSLIK runs
([EGU25-6129](https://meetingorganizer.copernicus.org/EGU25/EGU25-6129.html)). The second
tanker grounded 18-80 m from the shore and is left out: at 8 km current resolution a
release there strands at once.

Eight model variants: two wind-drag ranges (0-1 % and 1-3.5 % of the wind) times four
shoreline behaviours (oil stays; washes off with a half-life of 1, 6, 24 h). 192 hours.

| Place | Variants reaching it | Model: oil arrives (UTC) **predicted** | First sighting **reported** |
|---|---|---|---|
| Volna | 8 / 8 | 15 Dec 13:20 to 14:10 | 17 Dec |
| Veselovka | 8 / 8 | 16 Dec 12:10 to 15:50 | 17 Dec, morning |
| Blagoveshchenskaya | 8 / 8 | 16 Dec 14:20 to 21:30 | 17 Dec, morning |
| Vityazevo | 8 / 8 | 16 Dec 17:50 to 17 Dec 06:30 | 17 Dec |
| Anapa | 8 / 8 | 16 Dec 21:50 to 17 Dec 08:40 | 17 to 18 Dec |
| Tuzla Island | 8 / 8 | 15 Dec 20:50 to 21 Dec 00:50 | 10 Jan 2025 |
| Cape Takil (Crimea) | 3 / 8 | 22 Dec 02:20 to 18:30 | after 20 Dec |

Reported dates: Krasnodar regional authorities as quoted by Meduza on 17 December 2024,
and the [CEOBS review](https://ceobs.org/?p=11683).

How to read this:

- A report is a first sighting. The oil arrived at or before it, often at night or in a
  storm with nobody on the beach. So "model earlier than report" is expected, and the
  size of the gap cannot be checked. Volna (two days early) and Tuzla (weeks early, in an
  occupied area with few reports) cannot be judged either way.
- What can be said: the order of the coastal segments from north-west to south-east and
  the days match the reports in every variant, and the late arrival in Crimea appears
  only in some variants.
- "8 / 8 variants" is a robustness check. It is not a probability: the variants are not
  equally likely and nothing is calibrated on oil.
- The published MEDSLIK runs for this case give first beach contact at about +51 to
  +57 hours for named segments
  ([Copernicus report](https://www.copernicus.eu/sites/default/files/2025-04/The%20Black%20Sea%20Kerch%20Straits%20maritime%20accident%20oil%20spill%20simulations%20in%20December%202024.pdf)).
  Ours start earlier (about +30 hours at Veselovka, +40 to +51 hours at Anapa). The cause is not
  established; candidates are the coarser current (8 km against 2.5 km), no oil
  weathering, and the assumed 24 h release.

## Check 1: the radar image (directional agreement)

Sentinel-1A passed on 18 December 2024 at 03:41 UTC, item
`S1A_IW_GRDH_1SDV_20241218T034044_20241218T034109_057041_070294_rtc`. This is the
acquisition behind the slick map of
[International Charter activation 937](https://disasterscharter.org/). About 2.6 km south
of the NOAA wreck position the image shows a thin dark streak, 8.3 km long, heading
87° (east).

![Radar check](assets/drift-kerch-radar-check.jpg)

The model was then run for a steady leak from the western end of the streak during the
six hours before the overpass, without using the image:

| Model run | Plume heading | Difference from the streak |
|---|---|---|
| Current only | 85° | 2° |
| Current + 1-3.5 % wind drag | 102° | 15° |
| Current + 3 % wind drag | 102° | 15° |

Limits of this check, all of which matter:

- The streak was traced inside a window picked by eye. Its contrast is 1.4 dB in a rough
  sea. A dark radar streak is a candidate slick, not confirmed oil.
- The comparison assumes the leak is at the western end. With the source at the other end
  the model would be wrong by about 180°. The assumption is physical (oil trails
  downstream of a wreck) but it is still an assumption.
- It tests direction over a few hours, nothing else.

## Check 2: real drifting buoys (the model does not beat "it stays put")

13 NOAA drifters west of Iberia, 1-7 September 2022, 63 forecasts started daily at
06:00 UTC, nothing fitted. Median distance between forecast and real position, km:

| Buoys | After | n | Stays put | Keeps last 6 h velocity | Model, current only | Model, + 1 % wind |
|---|---|---|---|---|---|---|
| Surface (no drogue) | 6 h | 43 | 2.6 | 4.3 | 3.0 | 3.9 |
| Surface (no drogue) | 12 h | 41 | 4.5 | 6.5 | 4.5 | 6.8 |
| Surface (no drogue) | 24 h | 41 | 8.1 | 11.2 | 8.3 | 13.6 |
| Surface (no drogue) | 48 h | 32 | 16.2 | 23.3 | 17.4 | 25.8 |
| With drogue (15 m deep) | 24 h | 20 | 5.9 | 6.8 | 11.2 | 18.3 |

Honest reading:

- In this open-ocean week with weak currents the model is no better than assuming the
  buoy does not move. For drogued buoys it is worse, as expected: they follow water at
  15 m, the model moves things at the surface.
- Adding wind drag on top of the SMOC current makes it worse. The radar check points the
  same way. SMOC already contains wave drift, so the usual "3 % of the wind" rule
  double-counts. This is why the ensemble includes a 0-1 % range.
- This says nothing about a storm in a strait, where wind and current are strong and
  "stays put" is clearly wrong. We have no buoy data there.

### The uncertainty is measured, not decorative

With only the random walk, the real buoy was inside the model's 95 % circle in 0 to 22 %
of cases: the stated uncertainty was far too narrow. Fix: one number, the error of the
current field, fitted on the first two start days (18 surface-buoy forecasts): 0.09 m/s
per component. Checked on the three start days not used for fitting. These are held-out
dates, not held-out buoys: the same 13 buoys appear on both sides of the split.

| After | n | Inside the 95 % circle, random walk only | Inside, with current error | Circle radius |
|---|---|---|---|---|
| 6 h | 25 | 20 % | 88 % | 5 km |
| 12 h | 23 | 22 % | 91 % | 10 km |
| 24 h | 23 | 9 % | 100 % | 20 km |
| 48 h | 15 | 0 % | 100 % | 40 km |

The circle is slightly too wide after a day. The sample is small (one week, one region).
Using 0.09 m/s in the Black Sea is an assumption.

## Check 3: a second spill, run blind

The Kerch replay was adjusted while its outcome was visible. To see what the model is worth
without that, a second case was fixed in writing before it was run.

**Protocol, committed before the first run of this case:**

- Model, parameters, the 8 variants and the arrival rule are those of the Kerch case at
  commit `a0b4d7a`. Nothing may be changed after seeing the result. If the code has to be
  touched to make the case run at all (domain size, grid step), that is listed below.
- Case: tank barge Gulfstream, capsized and lodged on a reef 150-200 m south of Cove,
  south-west Tobago, first reported on 7 February 2024
  ([CEDRE](https://cedre.fr/en/resources/incident-information-sheets/gulfstream),
  [ITOPF](https://www.itopf.org/in-action/case-studies/gulfstream-trinidad-and-tobago-2024/),
  [Noonsite quoting TEMA](https://www.noonsite.com/news/tobago-catastrophic-oil-spill/)).
  The wreck leaked for weeks. Oil reached the east coast of Bonaire, about 830 km to the
  west, as stated by the Bonaire government on Monday 26 February 2024
  ([AP](https://www.news4jax.com/news/world/2024/02/28/oil-spill-from-capsized-barge-near-tobago-has-reached-beaches-hundreds-of-miles-away-officials-say/)).
- Inputs fixed in advance: release 1 km south of the Cove shore (11.123 N, 60.790 W) so the
  release disc is at sea; start 7 February 12:00 UTC (the hour is not known); continuous
  release for 480 h; currents and wind on a 0.25 degree grid (the domain is 1,000 km wide);
  coastline at about 220 m; run length 528 h (to 29 February 12:00 UTC).
- Question: does oil arrive on the east coast of Bonaire (Sorobon, Lagun), and when?
- Counted as agreement: at least 4 of 8 variants arrive, and the earliest and latest
  arrival times bracket a window that includes or lies within 3 days of 26 February.
  Counted as failure: fewer than 4 variants arrive, or all arrivals are more than 3 days
  from 26 February. Either outcome is reported here unchanged.

**Outcome: the case failed the criterion as written.** Oil arrives at Lagun in 2 of 8
variants (4 were required) and at Sorobon in 1 of 8. The two variants that reach Lagun do
so on 26 February between 11:10 and 14:40 UTC, the reported day; the one that reaches
Sorobon does so on 29 February.

| Place | Variants arriving | Model: oil arrives (UTC) **predicted** | **Reported** |
|---|---|---|---|
| Lagun (Bonaire) | 2 / 8 | 26 Feb 11:10 to 14:40 | 26 Feb |
| Sorobon (Bonaire) | 1 / 8 | 29 Feb 00:30 | 26 Feb |

Changes needed to run the case at all, none of them made after seeing a result: a grid
step and a coastline resolution per case (the domain is 15 times wider than Kerch).

Looked at afterwards, and therefore not part of the test:

- In every variant some particles strand within 6 km of Lagun, but in six variants they
  are fewer than 0.5 % of all particles (0.15-0.45 %). Most of the oil strands on the way
  or is still at sea after 22 days.
- With a 30 km radius around the middle of Bonaire, 7 of 8 variants pass the 0.5 % rule,
  with arrivals between 23 and 27 February.
- The 0.5 % rule was set for a one-day release 60 km from the coast. For a three-week leak
  830 km away it is strict. We do not get to change it after the fact; a rule based on
  particles per kilometre of coast would be the thing to pre-register next time.

![Tobago blind case, 26 February 12:00 UTC](assets/drift-tobago-blind.jpg)

Map: `uv run scripts/drift_map.py --case tobago2024`, then open
`data/drift/tobago2024/demo.html`.

What this second case supports: the model carries the oil 830 km in the right direction
and reaches Bonaire in the right week in every variant, on the reported day in the two that
count. What it does not support: a claim that the 8-variant vote is a dependable arrival
forecast at this range.

## What changed during the night, and why

The first replay missed Anapa and beached everything within hours. Four changes followed.
Each has a reason that does not depend on the Kerch reports, but the reports were visible
while the work was done, so this is a replay that agrees with history, not a blind
forecast.

1. Coastline: Natural Earth was 3-5 km off on the Taman coast (seen on the map). Replaced
   by ESA WorldCover at 50 m.
2. Wind: Open-Meteo returned a land grid cell near the coast (11.2 m/s against 14.3 m/s
   over the sea at the release time; found by Samko's agent). Now sea cells.
3. Uncertainty: measured on buoys (Check 2) instead of a random walk only.
4. Arrival: 0.5 % of the particles instead of the single first particle, which depends on
   how many particles are used.

## What this is not

- Not a forecast service. It replays history with reanalysis data. A live version would
  use the Copernicus Marine forecast and a weather forecast, which the same code can read
  but which was not tested.
- No oil chemistry: no evaporation, sinking, emulsification or clean-up. Heavy fuel oil
  partly sank in this accident; the model cannot show that.
- Not validated for people or rafts. The presets `PERSON_IN_WATER` and `LIFE_RAFT` use
  rounded leeway ranges and are for illustration. Operational search uses SAROPS or
  OpenDrift Leeway with object-specific coefficients.
- A backward run (`simulate(..., backward=True)`) gives the area a slick may have come
  from. Crossing that with ship tracks would give leads for an investigator, not proof
  of who discharged oil. EMSA CleanSeaNet already does this operationally for EU
  member states.

## Fit to challenge 3

An accidental spill is not a crime, so this is an adjacent capability, as the team
shortlist says (`docs/ideas/challenge-3-shortlist.md`). The link to the challenge is
illegal discharge and unsafe tanker operations: the same replay tells a coastal authority
which segments to inspect first, and the backward run narrows where and when a slick
entered the water. The differentiator we can defend is small and concrete: open inputs,
reproducible runs, and an uncertainty that was checked against real tracks.
