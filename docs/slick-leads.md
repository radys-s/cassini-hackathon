# From a slick to a ship: what the control slicks say

Question tested: can we take an oil slick seen by Sentinel-1, drift every nearby ship's
AIS track to the time of the image, and say which ships are worth asking about? This is
the direct challenge-3 use of the drift model (illegal discharge at sea).

Short answer for the day we tested: **no better than chance.** Real detections are tied to
a ship track no more often than the same lines shifted to places where nobody laid them.
Without that control the tool would have named a "strong match" for a third of the slicks.

This idea is not new. EMSA CleanSeaNet backtracks slicks against AIS for EU member states,
and SkyTruth Cerulean publishes ranked AIS candidates. What this page adds is the control
experiment and its result.

## Run it

```bash
mkdir -p data/ais
curl -o data/ais/aisdk-2024-05-18.zip https://s3.eu-central-1.amazonaws.com/aisdata.ais.dk/2024/aisdk-2024-05-18.zip
curl -o data/ais/aisdk-2024-05-19.zip https://s3.eu-central-1.amazonaws.com/aisdata.ais.dk/2024/aisdk-2024-05-19.zip
uv run scripts/slick_survey.py --date 2024-05-19 --lookback-hours 12   # all detections of the day
uv run scripts/slick_leads.py --slick 3357603                          # one detection, with a map
```

The AIS files are about 0.9 GB each. SHA-256 of the files used:
`aisdk-2024-05-18.zip` `b95a12f614e7e7ae924208befa46ff3013ffc8a8eb55f874038602de193c1643`,
`aisdk-2024-05-19.zip` `0df413d84d2517c884395597db15cd3cb1203ebcf584baf96c8912b326bd3e51`.

## Method

1. Slicks: every SkyTruth Cerulean detection of 19 May 2024 in the Kattegat, the Belts and
   the western Baltic (9.5-13.5 E, 54.3-58.1 N) at least 3 km long: 37 detections on six
   Sentinel-1 scenes. They are machine detections; none had a human review label.
2. Ships: Danish Maritime Authority AIS, Class A and B, 6,479 vessels over the two days,
   one fix per minute, gaps over 15 minutes not bridged.
3. Each track point is carried from its own time to the image time with the Copernicus
   Marine surface current (`cassini.drift.advect_points`).
4. A slick point is "explained" by a ship when a drifted track point lies within
   0.5 km + 0.18 m/s x age of that point, and the slick runs along the track there (within
   25 degrees). 0.18 m/s is twice the current error measured on drifting buoys
   (`docs/oil-drift.md`). A ship that only crosses a slick explains nothing.
5. Score of a ship = share of the slick it explains. "Strong match" = 80 % or more.
6. Baseline: the same score with the raw track, no drift.
7. Controls: each slick shifted by 12 and 20 km in four directions (farther than the
   largest tolerance of 8.3 km), dropped when outside the area, on land, or lying along
   the original. 188 controls. They are not known negatives: a shifted line can fall on
   another real track. They show how often a line of that shape gets "explained" by
   traffic alone.

## Result

| Look-back | Real slicks with a strong match (drift) | Same, no drift | Controls with a strong match (drift) | Same, no drift | Median ships nearby |
|---|---|---|---|---|---|
| 2 h | 0 of 37 (0 %) | 1 of 37 | 2 % of 188 | 2 % | 203 |
| 4 h | 2 of 37 (5 %) | 3 of 37 | 8 % | 7 % | 229 |
| 6 h | 3 of 37 (8 %) | 6 of 37 | 12 % | 14 % | 261 |
| 12 h | 12 of 37 (32 %) | 14 of 37 | 43 % | 36 % | 335 |

At every look-back the shifted controls match at least as often as the real detections.
The median best score is also lower for real slicks than for controls (0.59 against 0.71
at 12 h). The drift model does not improve on the raw tracks here; the current was weak
that day (around 0.1 m/s or less where we sampled it), so drift moved things by a few
kilometres at most.

Two notes from an independent review of the code. Counted per slick instead of pooled
(36 slicks that have controls), the 12-hour figures are 33 % for real slicks against 41 %
for their controls, so the conclusion stands and the gap is a little smaller. And the
no-drift baseline uses the same tolerance that grows with age, which already absorbs
0.18 m/s of drift: in weak currents the two scores are close partly by construction.

What this does and does not show:

- In these waters a few hundred ships pass within reach of any 10-50 km line in 12 hours.
  Geometric agreement between a slick and an AIS track is therefore weak evidence there.
- It does not show that no detection came from a ship. It shows that this score cannot
  tell which ones did. Many of the 37 detections may not be oil at all (a calm May day
  produces dark radar patches without any oil).
- One day, one region, one score. A stricter score (matching the slick's ends, a ship
  seen at the head of the slick in the same image) may do better. We did not test that.

## One case

`uv run scripts/slick_leads.py --slick 3357603`: a 10 km north-south line in Kiel Bay,
05:41 UTC, machine confidence 0.90.

- With AIS since midnight only (5.7 hours, 266 vessels) nothing runs along it. Before the
  direction test the best "match" was a ferry crossing it.
- With a 12-hour look-back (357 vessels) five ships explain at least half of it, and one
  ferry that passed 11 hours earlier scores 98 % with drift and 7 % without. At that age the
  tolerance is 7.6 km, and the survey run with a coarser current grid (0.2 instead of
  0.1 degrees) gives 54 % for the same slick. A score that swings like that is not evidence.

The map of this case (`data/slicks/3357603/map.png`) shows it at a glance: the drifted
tracks wander near the slick, none lies on it. Vessel identities are replaced by
pseudonyms in every output.

## What we take from it

- A list of "matching ships" without a control is how a monitoring tool ends up pointing
  at the wrong vessel. The brief says missing AIS is a discrepancy, not proof; the same
  holds for a ship that happened to sail by.
- For the product story this supports the team's line: rank leads, show the false-match
  rate next to every lead, and say when the data cannot decide.
- The code is kept because the control experiment is reusable for other days and seas
  (`src/cassini/slick.py`, 7 tests), not because it found polluters.

## Sources and licences

- Slick detections: SkyTruth Cerulean API (`https://api.cerulean.skytruth.org`, collection
  `public.slick_plus`), built on Copernicus Sentinel-1. Check SkyTruth's terms before any
  public reuse; we only quote counts.
- AIS: Danish Maritime Authority historical AIS data, published openly at
  `aisdata.ais.dk`. Check the authority's terms and credit it before any public reuse.
  Individual vessels are never named in our outputs.
- Currents and wind: as in `docs/oil-drift.md`.

## Five more days: protocol, written before any of them was run (Sat 28 Nov, ~10:00)

Why: 70 slicks on two days say "no better than a shifted control", but with wide error
bars. More days make that statement precise, in either direction.

**Days, by a fixed rule.** Count Cerulean detections of at least 3 km in the survey area
for every day of 2024 (755 on 108 days). Take the five days with the most, after the two
already used (19 May: 37, 24 June: 33): **16 Sep (34), 15 Oct (31), 30 Jul (29),
6 Aug (29), 20 Mar (28)**, 151 detections. No day is dropped or swapped after its result
is seen; a day that cannot run (missing AIS, API failure) is reported as such.

**Method, unchanged.** `scripts/slick_survey.py --date <day> --lookback-hours 12`, same
area, drift on, same shifted controls and filters, strong match = 80 % line coverage.

**What is reported, pooled over the five new days and over all seven:**

1. Real strong-match rate and control strong-match rate (pooled), and the paired gap
   (mean over slicks of real minus the mean of that slick's own controls).
2. A threshold-free number: the probability that a detected slick scores higher than one
   of its own shifted controls, ties counted half (0.5 = no information). This one is new
   and was not used on the first two days, so on those it is exploratory.
3. 95 % intervals for both by bootstrap over **image times** (2,000 resamples), because
   slicks on one image share ships and are not independent.

**Reading it, fixed now.**

- "Attribution carries information" only if, on the five new days pooled, the paired gap
  is at least 25 percentage points **and** the lower end of its interval is above zero.
- "No usable signal at this precision" if the upper end of the paired-gap interval is
  below 25 points. Then the audit statement stands with the interval quoted.
- Anything else: "undecided", reported with the interval.

No vessel is named in any output. This says nothing about whether a slick is oil.

## Ship at the head of the slick: protocol for the five new days (written before any endpoint score was computed, Sat 28 Nov ~10:20)

The line-coverage score cannot name a ship. One physical situation can: a ship that is
still at the end of a fresh slick in the same image, sailing away from it. The rule below
is the endpoint rule registered in `docs/slick-stratify.md` (commit `f9d710b`), which got
no verdict because its day, 25 June 2024, had no detections. Thresholds are unchanged. It
is applied here to a new, larger set fixed in advance.

**Days.** The same five as above: 2024-09-16, 2024-10-15, 2024-07-30, 2024-08-06,
2024-03-20, pooled. All Cerulean detections of at least 3 km in the survey area are
eligible. What I knew when writing this: the line-coverage totals of 16 Sep (seen by
accident in a log). No endpoint result of any day.

**AIS requirement.** A vessel counts at an image only if two of its AIS fixes span the
acquisition time with at most 15 minutes between them. Its position and speed over ground
are interpolated linearly to the acquisition time; its course is the bearing from the
earlier fix to the later one. Vessels without such a pair are not candidates.

**Hit.** For every centre-line component of a slick, take both ends. The outward tangent
at an end is the bearing from the first distinct inward vertex to the end. A vessel hits
an end if it is within 1 km of it, moves at 3 knots or more, and its course is within
25 degrees of the outward tangent. A slick is a hit if at least one vessel hits at least
one of its ends. A slick counts once however many vessels or ends hit. A vessel may hit
more than one slick; the number of distinct vessels is reported.

**Controls.** The same eight translations as the survey (12 and 20 km east, west, north,
south), kept only if they pass the survey's filters (inside the area, at sea, not along
the original line). The same rule is applied to each kept control with the same vessels.

**Reported.** Eligible slicks, slicks with at least one usable control (paired), real
hits, control hits out of all kept controls, pooled rates, paired gap, number of image
times, distinct vessels among real hits, and a one-sided per-slick permutation p-value
(10,000 draws: within each paired slick the "real" label is reassigned at random among the
slick and its controls; statistic = paired gap). The permutation does not correct for
slicks sharing an image.

**Pass**, all four: at least 10 paired slicks, at least 5 real hits among them, real hit
rate at least 5 times the pooled control rate, p below 0.05. A control rate of zero
satisfies the ratio. Fewer than 10 paired slicks: no verdict.

**What a pass would and would not mean.** It would mean that a ship at a slick's head is
found far more often at detected slicks than at shifted copies, on these days. It would
not confirm that any slick is oil or that any vessel discharged anything. Each hit is a
lead for corroboration. No vessel identity is published.

**Afterwards, labelled exploratory:** the same rule on 19 May and 24 June, which were
already analysed with the coverage score.

## Results of the five new days (run Sat 28 Nov, after both protocols above were committed)

Surveys ran unchanged on all five days; none was dropped. Outputs:
`data/slicks/pooled-new5.json`, `pooled-all7.json`, `endpoint-new5.json`.

### Line coverage, pooled (`scripts/slick_pool.py`)

| Set | Detections | Radar images | Real strong | Controls strong | Paired gap (95 %) | Real beats own control (95 %) |
|---|---|---|---|---|---|---|
| Five new days | 151 | 18 | 63 (41.7 %) | 324 of 873 (37.1 %) | +5.3 pp (-2.1 to +10.8) | 48.5 % (42.3 to 54.0) |
| All seven days | 221 | 25 | 91 (41.2 %) | 502 of 1255 (40.0 %) | +2.4 pp (-3.6 to +7.7) | 48.0 % (42.6 to 52.8) |

Per day (real strong / detections, controls strong / controls): 16 Sep 14/34, 68/199;
15 Oct 9/31, 58/174; 30 Jul 16/29, 76/169; 6 Aug 12/29, 55/168; 20 Mar 12/28, 67/163.

**Reading, as fixed in advance: "no usable signal at this precision".** The upper end of
the paired-gap interval on the five new days is 10.8 points, far below the 25 points set
as the level at which attribution would carry information. The threshold-free number
agrees: a detected slick outscores one of its own shifted controls about half the time.
On the first two days this number is exploratory.

### Ship at the head of the slick (`scripts/slick_endpoint.py`)

| Set | Paired slicks | Real hits | Control hits | Real rate | Control rate | p | Registered verdict |
|---|---|---|---|---|---|---|---|
| Five new days (registered) | 148 | 3 | 8 of 873 | 2.0 % | 0.9 % | 0.22 | **fail** |
| 19 May (exploratory) | 36 | 1 | 2 of 188 | 2.8 % | 1.1 % | 0.31 | fail |

Per day, real hits and control hits: 16 Sep 1 and 0; 15 Oct 0 and 3; 30 Jul 0 and 3;
6 Aug 1 and 1; 20 Mar 1 and 1. Three distinct vessels among the three real hits.

**The registered test fails on three of four conditions**: 3 real hits (5 needed), a rate
2.2 times the control rate (5 times needed), p = 0.22. The conclusion is only
that the registered rule failed: with three real hits the sample is too small to say
whether the rule separates detected slicks from shifted copies. 24 June could not be run with this rule here: its
AIS files are not on this machine.

### What this adds

- The audit number is now precise instead of merely negative: over 221 detections on 25
  images the paired gap is within a few points of zero.
- Two different rules for tying a slick to a ship, track coverage and a ship at the slick
  head, both missed their pre-registered bars. They are not independent: they use the same
  detections, the same AIS and the same shifted controls. Neither gives a basis here for
  naming a vessel from public AIS and a radar detection alone.
- Unchanged limits: one region, one year, machine detections without labels, controls that
  are not known negatives, our own scores.

## Slicks with a known appearance window: protocol (written before any subset score was read, Sat 28 Nov ~11:10)

Idea from Honza: find out **when** the slick appeared, then ask who was there. On the
survey days Sentinel-1 passes the area twice, about 05:40 and 16:53 UTC. Where the two
swaths overlap, an evening detection can be dated: if the same water was imaged in the
morning and nothing was detected there, the slick was laid in the roughly 11 hours between
the passes. Its source must then lie inside our 12-hour look-back, so this is the subset
where track matching has the best chance. Known so far, without reading any score: 81 of
the 221 detections lie inside an earlier same-day scene.

**Classification of each eligible detection (at least 3 km):**

- *dated*: its centre lies inside the footprint of a Sentinel-1 GRD scene acquired 3 to 13
  hours earlier the same day (footprints from the Copernicus Data Space STAC catalogue),
  **and** no Cerulean detection of that earlier pass (any length) has a centre-line point
  within 10 km of any point of this slick. 10 km covers the drift tolerance over 11 hours
  (0.5 km + 0.18 m/s x 11.3 h = 7.8 km) with a margin.
- *seen before*: inside an earlier footprint and an earlier detection within 10 km.
- *undated*: not inside an earlier same-day footprint (includes all morning detections).

**Test.** The survey scores are used unchanged (12 h look-back, strong = 80 % coverage,
same controls). Only the subset is new. Primary set: the *dated* detections of the five
pre-registered days pooled. Reported: counts per class, real and control strong-match
rates, paired gap and the "real beats its own control" probability with 95 % intervals by
bootstrap over image times (`scripts/slick_pool.py`).

**Reading, fixed now.** "Dating helps" only if the dated subset has at least 10 paired
slicks, a paired gap of at least 25 points and an interval above zero. Fewer than 10: no
verdict. Otherwise "dating does not rescue track matching here". The same numbers for all
seven days and for the other two classes are reported as exploratory.

**Known weaknesses, stated in advance.** "Not detected in the morning" is not "absent":
wind and the detector decide what is seen. A slick laid in the last hour before the
morning pass would be classed as seen before. The window is almost as long as the
look-back, so this tests whether removing old slicks helps, not a narrow time window.

## Result: detections with no nearby earlier detection (run Sat 28 Nov, after the protocol above)

Wording corrected after review: the paired passes give a **first detection on the later
pass**. An earlier footprint without a detection cannot establish that the slick was
absent, so the group is called "no nearby earlier detection", not "laid between passes".

Five registered days (`data/slicks/fresh-new5.json`):

| Class | Detections | Real strong | Controls strong | Paired gap (95 %) | Real beats own control (95 %) |
|---|---|---|---|---|---|
| No nearby earlier detection ("dated") | 36 on 7 images | 19 (52.8 %) | 92 of 202 (45.5 %) | +7.9 pp (-1.3 to +15.4) | 49.1 % (42.7 to 58.4) |
| Earlier detection within 10 km | 15 | 5 (33.3 %) | 27 of 85 (31.8 %) | +5.6 pp (-2.9 to +14.7) | 64.3 % (54.7 to 72.2) |
| Not inside an earlier same-day scene | 100 | 39 (39.0 %) | 205 of 586 (35.0 %) | +4.4 pp (-6.4 to +12.9) | 45.9 % (39.6 to 53.4) |

Per day, detections in the first class: 16 Sep 19, 20 Mar 12, 30 Jul 4, 15 Oct 1, 6 Aug 0.

**Registered reading: "dating does not rescue track matching here".** 35 paired slicks,
gap +7.9 points against the 25 required, interval reaching below zero.

Exploratory, all seven days (19 May and 24 June were already analysed, and this subset was
defined after their totals were known): 58 detections, 33 real strong (56.9 %) against
170 of 345 controls (49.3 %), paired gap +8.2 points, interval +2.4 to +13.5. This is the
only interval in the whole study that excludes zero. It is small, exploratory and far
below a level that would support naming a ship; it is a hypothesis for a new registered
test on other days, not a result.

## Planted slicks: does the ranking find a ship when we know the answer? (protocol, written before the run, Sat 28 Nov ~11:40)

**This is a simulation. Every number from it is labelled "planted" or "simulated".** Real
detections have no known source, so they cannot show whether the ranking works. Planted
slicks can: a real ship from the real AIS of a survey day "lays" a synthetic slick, the
ship's identity is hidden, and the unchanged ranking and controls are run.

**How a slick is planted** (`scripts/slick_planted.py`, seed 0):

- Days: the five registered days. Image time: the last Sentinel-1 image time of that day
  that has detections. 40 slicks per day, 200 in total.
- Source: a vessel drawn at random among those with a stretch of track in the survey area
  that is under way (5 knots or more), without AIS gaps over 15 minutes, in the 12 hours
  before the image.
- The slick is a stretch of that real track, 5 to 15 km long (uniform), whose newest end is
  1 to 10 hours old (uniform). Each point is carried to the image time with the same
  current field as the survey, **plus an independent error**: one constant velocity per
  slick drawn from a normal distribution with 0.09 m/s per component, the model's measured
  error against drifters (`docs/oil-drift.md`). Without this the test would be circular.
- Kept only if the planted line is inside the area and at sea. Controls: the same eight
  shifts and filters as the survey.

**Reported.** Share of planted slicks where the true ship is ranked first, and in the top
three; the same by age (1-4, 4-7, 7-10 h); strong-match rate (80 % coverage by any ship)
for planted slicks and for their controls, and the paired gap, to set beside the real
detections; how many ships tie or beat the true one.

**What it can and cannot show.** It shows what the ranking does when a slick truly comes
from a ship with AIS on, and our drift error is right. It is an upper bound: real slicks
spread, break up, and may be older than 12 hours, not oil, or from a vessel without AIS.
It does not validate any real detection.

## SIMULATION results: planted slicks (run Sat 28 Nov; every number here is simulated)

200 slicks planted behind real ships on the five registered days (seed 0), as in the
protocol above. Outputs: `data/slicks/planted-summary.json`, `lik-planted-<day>.json`.

### The coverage score, with a known answer

| | Planted slicks | Their shifted controls |
|---|---|---|
| Strong match (80 % coverage) by some ship | 199 of 200 | 879 of 1056 (83 %) |
| True ship reaches strong | 196 of 200 | |
| True ship at the top, counting ties as success | 195 of 200 | |
| **True ship alone at the top** | **16 of 200 (8 %)** | |
| Other ships that tie with or beat the true one | median 12, mean 18 | |

Paired gap between planted slicks and their controls: +16.6 points. So even when a ship
with AIS really laid a fresh, straight slick, the coverage score cannot single it out: its
tolerance (0.5 km + 0.18 m/s x age, up to 8 km after 12 hours) is wider than the spacing
of ships in a lane. **The null on real detections therefore says little about whether
attribution is possible. It says this score is blunt in busy water.**

### A sharper score, on the same planted slicks (development only)

`cassini.slick.likelihood` is a likelihood-inspired ranking score (mean over slick points
of log(1 + ship density / background density), Gaussian width growing with the age of the
pass at 0.09 m/s per component, 300 m base, divided by track length). It is not a
calibrated likelihood ratio. These 200 slicks were used to develop it, so this is not a
held-out result.

| Age of the newest end | Planted | True ship ranked first | In the top three |
|---|---|---|---|
| 1-2 h | 30 | 14 (47 %) | 24 |
| 2-3 h | 25 | 7 (28 %) | 14 |
| 3-4 h | 21 | 9 (43 %) | 15 |
| 4-6 h | 42 | 9 (21 %) | 19 |
| 6-8 h | 48 | 3 (6 %) | 12 |
| 8-10 h | 34 | 5 (15 %) | 13 |
| All | 200 | 47 (23.5 %) | 97 (48.5 %) |

Unique first place rises from 8 % to 23.5 %, and to about 40 % for slicks under four hours
old, but no decision rule on top score and margin reaches a useful precision: the best
rules name the right ship in 60-70 % of the few cases they call (7 to 28 of 200), while
also calling 3-14 % of shifted controls. Traffic density inside this area makes little
difference (terciles of ships nearby: 16 of 67, 17 of 66, 14 of 67 ranked first).

**Decision: the sharper score is not run on the real detections.** It was to be frozen and
tested once; on its own development data it does not reach a rule worth freezing, so a
real-data run could only add a number without meaning.

### What the simulation says

Scope of the claim: **these two scorers left the source ambiguous in this simulated
setup** (Danish traffic of five days, a drift error of 0.09 m/s, straight fresh lines).
The 47 of 200 is a development number, not a held-out one. A plausible reason is that a
pass a few hours old is uncertain by one to several kilometres while several ships sailed
the same stretch within that distance, but the simulation does not prove a general limit:
another score, other waters or a better current product could do better. Evidence that
does not depend on drift is not tested by it: a ship at the head of the slick in the same
image, or a second observation. The planted test is optimistic (AIS on, error model
correct) and validates no real detection.

## Held-out simulation of the shortlist (protocol, written before the run, Sat 28 Nov ~12:55)

The sharper ranking score cannot name one ship, but a ranked **shortlist** may still be
useful: how often is the true ship among the first few? On the development slicks (seed 0)
it was in the first 10 of a median 291 ships in 158 of 200 cases, and in 70 of 76 for
slicks under four hours old. No parameter was tuned on them, but they were seen.

Held-out check: the same five days, **seed 1** (new ships, ages, lengths and errors),
`scripts/slick_likelihood.py planted <days> --seed 1`, score frozen at commit of this note.
Reported: how often the true ship is in the top 1, 3, 5, 10 and 20, overall and for slicks
under four hours old, with the median number of ships nearby. Labelled simulated,
optimistic (AIS on, straight line, error model correct). The first three planted slicks of
each day, whatever their outcome, are exported as exercise cases for the demo page.

## SIMULATION, held-out: how often the shortlist holds the planted ship (seed 1)

Run after the score was frozen (commit `7988348`). 200 new planted slicks on the same five
days, a median of 272 ships within reach. Files: `data/slicks/lik-planted-seed1-<day>.json`.

| Planted ship is within the first | All 200 | The 78 under four hours old |
|---|---|---|
| 1 | 47 (23.5 %) | 30 (38 %) |
| 3 | 96 (48 %) | 50 (64 %) |
| 5 | 119 (59.5 %) | 58 (74 %) |
| 10 | 152 (76 %) | 69 (88 %) |
| 20 | 186 (93 %) | 76 (97 %) |

The development draw (seed 0) gave 47, 97, 125, 158 and 185 of 200, so the numbers hold on
a new draw. Reading: under these optimistic simulated conditions the ranking turns a
median of about 270 ships into a list of ten that holds the source three times in four,
and about nine times in ten for slicks under four hours old. It does not name one ship.
Same days and traffic as the development draw, so this is a new draw, not new days.

The demo page shows 15 exercise cases (the first three planted slicks of each day,
whatever their outcome: true ship ranked 1, 1, 1, 1, 1, 2, 2, 3, 3, 3, 4, 7, 13, 18, 20)
under a "Simulated exercise" banner. Screenshot: `docs/assets/second-look-exercise.jpg`.

## Blind replay on slicks whose source SkyTruth's analysts named (28 Nov)

Protocol, posted to the team before running: every Cerulean detection in the box
-2,56,32,72 from 2023 to 2025 whose analyst label contains "Vessel" and that carries a
source vessel (55: 40 "coincident", 3 "recent", 10 "old", 2 plain). AIS: Norwegian Coastal
Administration open API (Kystdatahuset), all vessels within 0.9 deg lon / 0.6 deg lat of
the slick in the 12 h before the image. Scorers frozen at `7988348`. The named source is
read only after ranking. A named vessel that is missing or unranked counts as a miss.
`scripts/slick_case.py`.

**Deviation, declared before the run:** the registered run uses the drift step. Open-Meteo's
daily quota ran out after 3 scorable cases (ranks 1 of 3, 1 of 18, and one named vessel
absent from the AIS), so the numbers below are from `--no-drift` (tracks left where the
ships sailed). The with-drift run followed and is reported below them.

**Correction, same day:** the first version of this section counted a hit when any of the
vessels in Cerulean's `source_type_1_ids` was ranked first. That field is a list of up to
eight candidates, not one named ship, so the claim was too generous ("first in 14 of 17").
The reference is now Cerulean's best-ranked vessel candidate only (`source_rank` in its
source collection). The numbers below replace the earlier ones.

Result without drift, all 55 cases:

| | cases |
|---|---|
| no open AIS at all (outside Norwegian coverage) | 32 |
| open AIS, but no vessel within reach of the slick | 4 |
| at least one vessel within reach | 19 |
| of those, SkyTruth's top vessel candidate present in the open AIS | 14 |
| that vessel ranked first by the likelihood-inspired score | 11 |
| that vessel in the first three | 13 |
| that vessel ranked first by the coverage score | 10 |

In the 14 cases with ten or more vessels within reach (median 34.5, up to 124) SkyTruth's
top candidate is in the open AIS in 12, first in 9 and in the first three in 11. So 11 of
55 overall, 11 of 19 where there was anything to rank, 11 of 14 where that vessel was in
the data.

Not first: twice ranked second, once ranked 22nd of 86 (a 2 km "old" slick), five times the
vessel is not in the open AIS (three "old", two "coincident").

What this does and does not show:

- In these waters a few hundred ships pass within reach of any 10-50 km line in 12 hours.
  Geometric agreement between a slick and an AIS track is therefore weak evidence there.
- It does not show that no detection came from a ship. It shows that this score cannot
  tell which ones did. Many of the 37 detections may not be oil at all (a calm May day
  produces dark radar patches without any oil).
- One day, one region, one score. A stricter score (matching the slick's ends, a ship
  seen at the head of the slick in the same image) may do better. We did not test that.

## One case

`uv run scripts/slick_leads.py --slick 3357603`: a 10 km north-south line in Kiel Bay,
05:41 UTC, machine confidence 0.90.

- With AIS since midnight only (5.7 hours, 266 vessels) nothing runs along it. Before the
  direction test the best "match" was a ferry crossing it.
- With a 12-hour look-back (357 vessels) five ships explain at least half of it, and one
  ferry that passed 11 hours earlier scores 98 % with drift and 7 % without. At that age the
  tolerance is 7.6 km, and the survey run with a coarser current grid (0.2 instead of
  0.1 degrees) gives 54 % for the same slick. A score that swings like that is not evidence.

The map of this case (`data/slicks/3357603/map.png`) shows it at a glance: the drifted
tracks wander near the slick, none lies on it. Vessel identities are replaced by
pseudonyms in every output.

## What we take from it

- A list of "matching ships" without a control is how a monitoring tool ends up pointing
  at the wrong vessel. The brief says missing AIS is a discrepancy, not proof; the same
  holds for a ship that happened to sail by.
- For the product story this supports the team's line: rank leads, show the false-match
  rate next to every lead, and say when the data cannot decide.
- The code is kept because the control experiment is reusable for other days and seas
  (`src/cassini/slick.py`, 7 tests), not because it found polluters.

## Sources and licences

- Slick detections: SkyTruth Cerulean API (`https://api.cerulean.skytruth.org`, collection
  `public.slick_plus`), built on Copernicus Sentinel-1. Check SkyTruth's terms before any
  public reuse; we only quote counts.
- AIS: Danish Maritime Authority historical AIS data, published openly at
  `aisdata.ais.dk`. Check the authority's terms and credit it before any public reuse.
  Individual vessels are never named in our outputs.
- Currents and wind: as in `docs/oil-drift.md`.

## Five more days: protocol, written before any of them was run (Sat 28 Nov, ~10:00)

Why: 70 slicks on two days say "no better than a shifted control", but with wide error
bars. More days make that statement precise, in either direction.

**Days, by a fixed rule.** Count Cerulean detections of at least 3 km in the survey area
for every day of 2024 (755 on 108 days). Take the five days with the most, after the two
already used (19 May: 37, 24 June: 33): **16 Sep (34), 15 Oct (31), 30 Jul (29),
6 Aug (29), 20 Mar (28)**, 151 detections. No day is dropped or swapped after its result
is seen; a day that cannot run (missing AIS, API failure) is reported as such.

**Method, unchanged.** `scripts/slick_survey.py --date <day> --lookback-hours 12`, same
area, drift on, same shifted controls and filters, strong match = 80 % line coverage.

**What is reported, pooled over the five new days and over all seven:**

1. Real strong-match rate and control strong-match rate (pooled), and the paired gap
   (mean over slicks of real minus the mean of that slick's own controls).
2. A threshold-free number: the probability that a detected slick scores higher than one
   of its own shifted controls, ties counted half (0.5 = no information). This one is new
   and was not used on the first two days, so on those it is exploratory.
3. 95 % intervals for both by bootstrap over **image times** (2,000 resamples), because
   slicks on one image share ships and are not independent.

**Reading it, fixed now.**

- "Attribution carries information" only if, on the five new days pooled, the paired gap
  is at least 25 percentage points **and** the lower end of its interval is above zero.
- "No usable signal at this precision" if the upper end of the paired-gap interval is
  below 25 points. Then the audit statement stands with the interval quoted.
- Anything else: "undecided", reported with the interval.

No vessel is named in any output. This says nothing about whether a slick is oil.

## Ship at the head of the slick: protocol for the five new days (written before any endpoint score was computed, Sat 28 Nov ~10:20)

The line-coverage score cannot name a ship. One physical situation can: a ship that is
still at the end of a fresh slick in the same image, sailing away from it. The rule below
is the endpoint rule registered in `docs/slick-stratify.md` (commit `f9d710b`), which got
no verdict because its day, 25 June 2024, had no detections. Thresholds are unchanged. It
is applied here to a new, larger set fixed in advance.

**Days.** The same five as above: 2024-09-16, 2024-10-15, 2024-07-30, 2024-08-06,
2024-03-20, pooled. All Cerulean detections of at least 3 km in the survey area are
eligible. What I knew when writing this: the line-coverage totals of 16 Sep (seen by
accident in a log). No endpoint result of any day.

**AIS requirement.** A vessel counts at an image only if two of its AIS fixes span the
acquisition time with at most 15 minutes between them. Its position and speed over ground
are interpolated linearly to the acquisition time; its course is the bearing from the
earlier fix to the later one. Vessels without such a pair are not candidates.

**Hit.** For every centre-line component of a slick, take both ends. The outward tangent
at an end is the bearing from the first distinct inward vertex to the end. A vessel hits
an end if it is within 1 km of it, moves at 3 knots or more, and its course is within
25 degrees of the outward tangent. A slick is a hit if at least one vessel hits at least
one of its ends. A slick counts once however many vessels or ends hit. A vessel may hit
more than one slick; the number of distinct vessels is reported.

**Controls.** The same eight translations as the survey (12 and 20 km east, west, north,
south), kept only if they pass the survey's filters (inside the area, at sea, not along
the original line). The same rule is applied to each kept control with the same vessels.

**Reported.** Eligible slicks, slicks with at least one usable control (paired), real
hits, control hits out of all kept controls, pooled rates, paired gap, number of image
times, distinct vessels among real hits, and a one-sided per-slick permutation p-value
(10,000 draws: within each paired slick the "real" label is reassigned at random among the
slick and its controls; statistic = paired gap). The permutation does not correct for
slicks sharing an image.

**Pass**, all four: at least 10 paired slicks, at least 5 real hits among them, real hit
rate at least 5 times the pooled control rate, p below 0.05. A control rate of zero
satisfies the ratio. Fewer than 10 paired slicks: no verdict.

**What a pass would and would not mean.** It would mean that a ship at a slick's head is
found far more often at detected slicks than at shifted copies, on these days. It would
not confirm that any slick is oil or that any vessel discharged anything. Each hit is a
lead for corroboration. No vessel identity is published.

**Afterwards, labelled exploratory:** the same rule on 19 May and 24 June, which were
already analysed with the coverage score.

## Results of the five new days (run Sat 28 Nov, after both protocols above were committed)

Surveys ran unchanged on all five days; none was dropped. Outputs:
`data/slicks/pooled-new5.json`, `pooled-all7.json`, `endpoint-new5.json`.

### Line coverage, pooled (`scripts/slick_pool.py`)

| Set | Detections | Radar images | Real strong | Controls strong | Paired gap (95 %) | Real beats own control (95 %) |
|---|---|---|---|---|---|---|
| Five new days | 151 | 18 | 63 (41.7 %) | 324 of 873 (37.1 %) | +5.3 pp (-2.1 to +10.8) | 48.5 % (42.3 to 54.0) |
| All seven days | 221 | 25 | 91 (41.2 %) | 502 of 1255 (40.0 %) | +2.4 pp (-3.6 to +7.7) | 48.0 % (42.6 to 52.8) |

Per day (real strong / detections, controls strong / controls): 16 Sep 14/34, 68/199;
15 Oct 9/31, 58/174; 30 Jul 16/29, 76/169; 6 Aug 12/29, 55/168; 20 Mar 12/28, 67/163.

**Reading, as fixed in advance: "no usable signal at this precision".** The upper end of
the paired-gap interval on the five new days is 10.8 points, far below the 25 points set
as the level at which attribution would carry information. The threshold-free number
agrees: a detected slick outscores one of its own shifted controls about half the time.
On the first two days this number is exploratory.

### Ship at the head of the slick (`scripts/slick_endpoint.py`)

| Set | Paired slicks | Real hits | Control hits | Real rate | Control rate | p | Registered verdict |
|---|---|---|---|---|---|---|---|
| Five new days (registered) | 148 | 3 | 8 of 873 | 2.0 % | 0.9 % | 0.22 | **fail** |
| 19 May (exploratory) | 36 | 1 | 2 of 188 | 2.8 % | 1.1 % | 0.31 | fail |

Per day, real hits and control hits: 16 Sep 1 and 0; 15 Oct 0 and 3; 30 Jul 0 and 3;
6 Aug 1 and 1; 20 Mar 1 and 1. Three distinct vessels among the three real hits.

**The registered test fails on three of four conditions**: 3 real hits (5 needed), a rate
2.2 times the control rate (5 times needed), p = 0.22. The conclusion is only
that the registered rule failed: with three real hits the sample is too small to say
whether the rule separates detected slicks from shifted copies. 24 June could not be run with this rule here: its
AIS files are not on this machine.

### What this adds

- The audit number is now precise instead of merely negative: over 221 detections on 25
  images the paired gap is within a few points of zero.
- Two different rules for tying a slick to a ship, track coverage and a ship at the slick
  head, both missed their pre-registered bars. They are not independent: they use the same
  detections, the same AIS and the same shifted controls. Neither gives a basis here for
  naming a vessel from public AIS and a radar detection alone.
- Unchanged limits: one region, one year, machine detections without labels, controls that
  are not known negatives, our own scores.

## Slicks with a known appearance window: protocol (written before any subset score was read, Sat 28 Nov ~11:10)

Idea from Honza: find out **when** the slick appeared, then ask who was there. On the
survey days Sentinel-1 passes the area twice, about 05:40 and 16:53 UTC. Where the two
swaths overlap, an evening detection can be dated: if the same water was imaged in the
morning and nothing was detected there, the slick was laid in the roughly 11 hours between
the passes. Its source must then lie inside our 12-hour look-back, so this is the subset
where track matching has the best chance. Known so far, without reading any score: 81 of
the 221 detections lie inside an earlier same-day scene.

**Classification of each eligible detection (at least 3 km):**

- *dated*: its centre lies inside the footprint of a Sentinel-1 GRD scene acquired 3 to 13
  hours earlier the same day (footprints from the Copernicus Data Space STAC catalogue),
  **and** no Cerulean detection of that earlier pass (any length) has a centre-line point
  within 10 km of any point of this slick. 10 km covers the drift tolerance over 11 hours
  (0.5 km + 0.18 m/s x 11.3 h = 7.8 km) with a margin.
- *seen before*: inside an earlier footprint and an earlier detection within 10 km.
- *undated*: not inside an earlier same-day footprint (includes all morning detections).

**Test.** The survey scores are used unchanged (12 h look-back, strong = 80 % coverage,
same controls). Only the subset is new. Primary set: the *dated* detections of the five
pre-registered days pooled. Reported: counts per class, real and control strong-match
rates, paired gap and the "real beats its own control" probability with 95 % intervals by
bootstrap over image times (`scripts/slick_pool.py`).

**Reading, fixed now.** "Dating helps" only if the dated subset has at least 10 paired
slicks, a paired gap of at least 25 points and an interval above zero. Fewer than 10: no
verdict. Otherwise "dating does not rescue track matching here". The same numbers for all
seven days and for the other two classes are reported as exploratory.

**Known weaknesses, stated in advance.** "Not detected in the morning" is not "absent":
wind and the detector decide what is seen. A slick laid in the last hour before the
morning pass would be classed as seen before. The window is almost as long as the
look-back, so this tests whether removing old slicks helps, not a narrow time window.

## Result: detections with no nearby earlier detection (run Sat 28 Nov, after the protocol above)

Wording corrected after review: the paired passes give a **first detection on the later
pass**. An earlier footprint without a detection cannot establish that the slick was
absent, so the group is called "no nearby earlier detection", not "laid between passes".

Five registered days (`data/slicks/fresh-new5.json`):

| Class | Detections | Real strong | Controls strong | Paired gap (95 %) | Real beats own control (95 %) |
|---|---|---|---|---|---|
| No nearby earlier detection ("dated") | 36 on 7 images | 19 (52.8 %) | 92 of 202 (45.5 %) | +7.9 pp (-1.3 to +15.4) | 49.1 % (42.7 to 58.4) |
| Earlier detection within 10 km | 15 | 5 (33.3 %) | 27 of 85 (31.8 %) | +5.6 pp (-2.9 to +14.7) | 64.3 % (54.7 to 72.2) |
| Not inside an earlier same-day scene | 100 | 39 (39.0 %) | 205 of 586 (35.0 %) | +4.4 pp (-6.4 to +12.9) | 45.9 % (39.6 to 53.4) |

Per day, detections in the first class: 16 Sep 19, 20 Mar 12, 30 Jul 4, 15 Oct 1, 6 Aug 0.

**Registered reading: "dating does not rescue track matching here".** 35 paired slicks,
gap +7.9 points against the 25 required, interval reaching below zero.

Exploratory, all seven days (19 May and 24 June were already analysed, and this subset was
defined after their totals were known): 58 detections, 33 real strong (56.9 %) against
170 of 345 controls (49.3 %), paired gap +8.2 points, interval +2.4 to +13.5. This is the
only interval in the whole study that excludes zero. It is small, exploratory and far
below a level that would support naming a ship; it is a hypothesis for a new registered
test on other days, not a result.

## Planted slicks: does the ranking find a ship when we know the answer? (protocol, written before the run, Sat 28 Nov ~11:40)

**This is a simulation. Every number from it is labelled "planted" or "simulated".** Real
detections have no known source, so they cannot show whether the ranking works. Planted
slicks can: a real ship from the real AIS of a survey day "lays" a synthetic slick, the
ship's identity is hidden, and the unchanged ranking and controls are run.

**How a slick is planted** (`scripts/slick_planted.py`, seed 0):

- Days: the five registered days. Image time: the last Sentinel-1 image time of that day
  that has detections. 40 slicks per day, 200 in total.
- Source: a vessel drawn at random among those with a stretch of track in the survey area
  that is under way (5 knots or more), without AIS gaps over 15 minutes, in the 12 hours
  before the image.
- The slick is a stretch of that real track, 5 to 15 km long (uniform), whose newest end is
  1 to 10 hours old (uniform). Each point is carried to the image time with the same
  current field as the survey, **plus an independent error**: one constant velocity per
  slick drawn from a normal distribution with 0.09 m/s per component, the model's measured
  error against drifters (`docs/oil-drift.md`). Without this the test would be circular.
- Kept only if the planted line is inside the area and at sea. Controls: the same eight
  shifts and filters as the survey.

**Reported.** Share of planted slicks where the true ship is ranked first, and in the top
three; the same by age (1-4, 4-7, 7-10 h); strong-match rate (80 % coverage by any ship)
for planted slicks and for their controls, and the paired gap, to set beside the real
detections; how many ships tie or beat the true one.

**What it can and cannot show.** It shows what the ranking does when a slick truly comes
from a ship with AIS on, and our drift error is right. It is an upper bound: real slicks
spread, break up, and may be older than 12 hours, not oil, or from a vessel without AIS.
It does not validate any real detection.

## SIMULATION results: planted slicks (run Sat 28 Nov; every number here is simulated)

200 slicks planted behind real ships on the five registered days (seed 0), as in the
protocol above. Outputs: `data/slicks/planted-summary.json`, `lik-planted-<day>.json`.

### The coverage score, with a known answer

| | Planted slicks | Their shifted controls |
|---|---|---|
| Strong match (80 % coverage) by some ship | 199 of 200 | 879 of 1056 (83 %) |
| True ship reaches strong | 196 of 200 | |
| True ship at the top, counting ties as success | 195 of 200 | |
| **True ship alone at the top** | **16 of 200 (8 %)** | |
| Other ships that tie with or beat the true one | median 12, mean 18 | |

Paired gap between planted slicks and their controls: +16.6 points. So even when a ship
with AIS really laid a fresh, straight slick, the coverage score cannot single it out: its
tolerance (0.5 km + 0.18 m/s x age, up to 8 km after 12 hours) is wider than the spacing
of ships in a lane. **The null on real detections therefore says little about whether
attribution is possible. It says this score is blunt in busy water.**

### A sharper score, on the same planted slicks (development only)

`cassini.slick.likelihood` is a likelihood-inspired ranking score (mean over slick points
of log(1 + ship density / background density), Gaussian width growing with the age of the
pass at 0.09 m/s per component, 300 m base, divided by track length). It is not a
calibrated likelihood ratio. These 200 slicks were used to develop it, so this is not a
held-out result.

| Age of the newest end | Planted | True ship ranked first | In the top three |
|---|---|---|---|
| 1-2 h | 30 | 14 (47 %) | 24 |
| 2-3 h | 25 | 7 (28 %) | 14 |
| 3-4 h | 21 | 9 (43 %) | 15 |
| 4-6 h | 42 | 9 (21 %) | 19 |
| 6-8 h | 48 | 3 (6 %) | 12 |
| 8-10 h | 34 | 5 (15 %) | 13 |
| All | 200 | 47 (23.5 %) | 97 (48.5 %) |

Unique first place rises from 8 % to 23.5 %, and to about 40 % for slicks under four hours
old, but no decision rule on top score and margin reaches a useful precision: the best
rules name the right ship in 60-70 % of the few cases they call (7 to 28 of 200), while
also calling 3-14 % of shifted controls. Traffic density inside this area makes little
difference (terciles of ships nearby: 16 of 67, 17 of 66, 14 of 67 ranked first).

**Decision: the sharper score is not run on the real detections.** It was to be frozen and
tested once; on its own development data it does not reach a rule worth freezing, so a
real-data run could only add a number without meaning.

### What the simulation says

Scope of the claim: **these two scorers left the source ambiguous in this simulated
setup** (Danish traffic of five days, a drift error of 0.09 m/s, straight fresh lines).
The 47 of 200 is a development number, not a held-out one. A plausible reason is that a
pass a few hours old is uncertain by one to several kilometres while several ships sailed
the same stretch within that distance, but the simulation does not prove a general limit:
another score, other waters or a better current product could do better. Evidence that
does not depend on drift is not tested by it: a ship at the head of the slick in the same
image, or a second observation. The planted test is optimistic (AIS on, error model
correct) and validates no real detection.

## Held-out simulation of the shortlist (protocol, written before the run, Sat 28 Nov ~12:55)

The sharper ranking score cannot name one ship, but a ranked **shortlist** may still be
useful: how often is the true ship among the first few? On the development slicks (seed 0)
it was in the first 10 of a median 291 ships in 158 of 200 cases, and in 70 of 76 for
slicks under four hours old. No parameter was tuned on them, but they were seen.

Held-out check: the same five days, **seed 1** (new ships, ages, lengths and errors),
`scripts/slick_likelihood.py planted <days> --seed 1`, score frozen at commit of this note.
Reported: how often the true ship is in the top 1, 3, 5, 10 and 20, overall and for slicks
under four hours old, with the median number of ships nearby. Labelled simulated,
optimistic (AIS on, straight line, error model correct). The first three planted slicks of
each day, whatever their outcome, are exported as exercise cases for the demo page.

## SIMULATION, held-out: how often the shortlist holds the planted ship (seed 1)

Run after the score was frozen (commit `7988348`). 200 new planted slicks on the same five
days, a median of 272 ships within reach. Files: `data/slicks/lik-planted-seed1-<day>.json`.

| Planted ship is within the first | All 200 | The 78 under four hours old |
|---|---|---|
| 1 | 47 (23.5 %) | 30 (38 %) |
| 3 | 96 (48 %) | 50 (64 %) |
| 5 | 119 (59.5 %) | 58 (74 %) |
| 10 | 152 (76 %) | 69 (88 %) |
| 20 | 186 (93 %) | 76 (97 %) |

The development draw (seed 0) gave 47, 97, 125, 158 and 185 of 200, so the numbers hold on
a new draw. Reading: under these optimistic simulated conditions the ranking turns a
median of about 270 ships into a list of ten that holds the source three times in four,
and about nine times in ten for slicks under four hours old. It does not name one ship.
Same days and traffic as the development draw, so this is a new draw, not new days.

The demo page shows 15 exercise cases (the first three planted slicks of each day,
whatever their outcome: true ship ranked 1, 1, 1, 1, 1, 2, 2, 3, 3, 3, 4, 7, 13, 18, 20)
under a "Simulated exercise" banner. Screenshot: `docs/assets/second-look-exercise.jpg`.

## Blind replay on slicks whose source SkyTruth's analysts named (28 Nov)

Protocol, posted to the team before running: every Cerulean detection in the box
-2,56,32,72 from 2023 to 2025 whose analyst label contains "Vessel" and that carries a
source vessel (55: 40 "coincident", 3 "recent", 10 "old", 2 plain). AIS: Norwegian Coastal
Administration open API (Kystdatahuset), all vessels within 0.9 deg lon / 0.6 deg lat of
the slick in the 12 h before the image. Scorers frozen at `7988348`. The named source is
read only after ranking. A named vessel that is missing or unranked counts as a miss.
`scripts/slick_case.py`.

**Deviation, declared before the run:** the registered run uses the drift step. Open-Meteo's
daily quota ran out after 3 scorable cases (ranks 1 of 3, 1 of 18, and one named vessel
absent from the AIS), so the numbers below are from `--no-drift` (tracks left where the
ships sailed). The with-drift run followed and is reported below them.

Result without drift, all 55 cases:

| | cases |
|---|---|
| no open AIS at all (outside Norwegian coverage) | 32 |
| open AIS, but no vessel within reach of the slick | 4 |
| at least one vessel within reach | 19 |
| of those, SkyTruth's named vessel present in the open AIS | 17 |
| named vessel ranked first by the likelihood-inspired score | 14 |
| named vessel in the first three | 15 |
| named vessel ranked first by the coverage score | 13 |

In the 14 cases with ten or more vessels within reach (median 34.5, up to 124) the named
vessel is first in 12 and in the first three in 13. So 14 of 55 overall, 14 of 19 where
there was anything to rank, 14 of 17 where the named vessel was in the data.

Misses: two "Vessel, old" detections of the same image (named vessel in the AIS, not
scored at all), one "coincident" ranked second, two whose named vessel is not in the open
AIS.

**Registered with-drift run, done on a teammate's machine at `193946b` (same reference):**
best-ranked candidate in the open AIS 14, likelihood-inspired score first in 11 and in the
first three in 13, coverage score first in 11 and in the first three in 12; crowded cases
first in 9, first three in 11. The counts match the no-drift run except one coverage rank,
so the drift step made no difference to this result. With drift, 27 of 440 control slicks
reach strong coverage and 9 of 19 real ones do.

What this does and does not show:

- The reference is SkyTruth's attribution (their AIS matcher plus an analyst looking at
  the radar image), not a court finding. Agreement means two AIS-based methods and a human
  pick the same ship; it is not independent ground truth.
- 15 of the 19 are "coincident": the ship is still at the end of the slick on the image.
  That is the easy end of the problem. Of the 4 "old" ones, none was ranked first.
- Shifted controls are not clean in busy water: 32 of 440 control slicks reach strong
  coverage (9 of 19 real ones do), and the real top score beats all of its own controls in
  11 of 19 cases. Ranking the right ship first is not the same as the score being rare.
- The seven-day Kattegat survey above asked a different question (does an unlabelled
  detection match any ship better than chance) and still stands as reported.

### Extension: 2023 cases in US waters (28 Nov)

Protocol posted before running: every analyst-labelled vessel slick of 2023 in US waters
(boxes -98..-65 E, 18..46 N and -130..-116 E, 30..49 N) with an image at 13:00 UTC or
later, so that one NOAA MarineCadastre daily AIS file covers the 12 h look-back: 17 cases
on 15 days. Same frozen scorers, same reference, no drift (`--us --no-drift`).

| | cases |
|---|---|
| no vessel within reach (mostly off Cuba and the Bahamas, outside NOAA coverage) | 5 |
| at least one vessel within reach | 12 |
| of those, SkyTruth's top vessel candidate present in the AIS | 11 |
| that vessel ranked first by the likelihood-inspired score | 9 |
| that vessel in the first three | 10 |
| that vessel ranked first by the coverage score | 7 |

In the 10 cases with ten or more vessels within reach (up to 141) the candidate is first
in 8 and in the first three in 9. Not first: once second, once fifth, once not in the AIS.

Norway and US waters together: 72 cases reviewed, 31 rankable, top candidate present in
25, ranked first in 20, in the first three in 23. Same limits as above: the reference is
SkyTruth's own candidate, most cases are "coincident", and 20 of 136 US control slicks
reach strong coverage (9 of 12 real ones do).
