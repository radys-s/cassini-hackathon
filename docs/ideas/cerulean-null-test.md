# Does a published attribution method beat chance? (pre-registered)

Written and committed **before** any run, Sat 28 Nov, by the analysis thread, at Tomáš's
request to check the plan "100+ controls per slick for a per-alert rate" and improve it.

## Why this test, and not 100 controls of our own matcher

Every result so far audits **our own** 12-hour track-along-slick score. Nobody uses that
score, and a juror will say so: "you showed your matcher is bad, so what?" Adding 100
controls per slick only makes that same answer ("a guess") more precise. It cannot change
it: on both days the shifted controls of our matcher matched 43-50 % of the time.

SkyTruth publishes its ship-attribution method as open source (`SkyTruth/cerulean-cloud`,
Apache-2.0, `cerulean_cloud/cloud_function_asa/utils/scoring.py` and `constants.py`,
read 28 Nov 2026), and its public API lists the ranked candidate ships per slick
(`public.source_plus`). That lets us put **a method people actually use** through the same
fake-slick test. It also uses a short window (3 h before the image to 1 h after) where our
own matcher found only 2 % of controls matching at a 2 h look-back, so it has a real chance
to pass. Both outcomes are useful:

- **Pass**: the alert's top suspect beats chance. Second Look can then stamp an alert
  "suspect beats chance by X points", a positive action for the inspector.
- **Fail**: a published, operational method cannot tell a real slick from a fake one at
  the attribution step. That is a much stronger audit than one of our own score.

## Method (our re-implementation of the published scoring)

Same 70 slicks as the survey (19 May 2024: 37, 24 June 2024: 33, at least 3 km), same AIS
cache (Danish Maritime Authority), same shifted controls (12 and 20 km in four directions,
kept by `slick_survey.usable_control`).

- Track window: `t_image - 3 h` to `t_image + 1 h`. Positions resampled per minute by
  **linear** interpolation between fixes at most 30 min apart (Cerulean uses cubic Bezier
  curves; declared deviation).
- Prefilter: a vessel is a candidate if its track up to `t_image` passes within **9 km**
  of the slick line (`SPREAD_RATE` 3000 m/h × `MAX_SLICK_DRIFT_TIME` 3 h).
- For each centerline component take its two endpoints. Cerulean's code knows which is
  head and which is tail; we do not, so we score **both orientations and keep the
  higher** (declared deviation; it favours a match, so it biases toward a pass).
- Scores, from `scoring.py`, with the nearest per-minute track point to the head and to
  the tail, and `delta` = hours from that point to `t_image`:
  - Proximity: tail `P_t = exp(-(d_t / max(3000·delta_t, 500))^5)` if `delta_t > 0`,
    else 0; head the same with `delta_h > 0`, else `exp(-(d_0 / 500)^5)` with `d_0` the
    distance at `t_image`; proximity `= sqrt(P_t·P_h)`.
  - Parity: `exp(-(ln(L_line / L_track))^2 · 5.77)`, `L_track` = track length between the
    tail and head times; 0 if that length is 0.
  - Temporal: `exp(-((t_image - t_head) / ref)^2)`, `ref` 600 s if the head point is after
    the image, else 10,000 s.
  - Per vessel: temporal = max over components; proximity and parity = length-weighted
    mean over the longest components making up 80 % of the line; total =
    `(1·T + 2·P + 1·Par) / 4`.
- Slick score `S` = the highest total over candidate vessels (0 if none).
- **Confident suspect**: `S >= 0.897`, i.e. Cerulean's collated score `>= 0`
  (`VESSEL_MEAN` 0.896764674670854). Fixed now, before any run.

## Gate 1: is the re-implementation Cerulean?

On real slicks where the API lists at least one `VESSEL` candidate, our top vessel's MMSI
must equal the API's rank-1 MMSI in **at least 50 %** of slicks, pooled over both days.
If it fails, every result below is called "a Cerulean-like score", never "Cerulean".
The API candidates come from SkyTruth's own AIS feed and code version (`git_tag` 1.2.0 on
the slicks checked), so disagreement can come from data as well as from method.

## Gate 2: does the suspect beat chance?

Per slick with at least one control: paired gap = `1[S_real >= 0.897]` minus the share of
its controls with `S >= 0.897`.

Pass only if **all** hold:

1. On **each** day: at least 8 slicks with controls, and a mean paired gap of at least
   **15 percentage points**.
2. Pooled over both days: one-sided permutation p < 0.05, swapping real and control
   labels within each slick, 10,000 times. Reported next to a version that permutes whole
   image scenes, because slicks on one scene share ships.

Reported but not used for the verdict: the mean paired difference of the continuous `S`,
and the same table at `S >= 0.75`.

## What each outcome means

- Gate 2 passes (and Gate 1 passes): the pitch says "the published method's top suspect
  beats chance by X points on two days, one blind for this test". Demo shows an alert
  stamped "beats chance".
- Gate 2 passes, Gate 1 fails: "a Cerulean-like score beats chance"; a hypothesis about
  Cerulean, not a claim.
- Gate 2 fails: "the published method's top suspect is as confident on fake slicks as on
  real ones"; the audit headline, now about a real method. Nothing else is tried after.

## Limits to repeat with any result

- Machine detections, no oil or source labels; controls are not known negatives.
- Our re-implementation: linear instead of Bezier interpolation, unknown head/tail, the
  `main` branch constants and not necessarily version 1.2.0, Danish AIS instead of
  SkyTruth's feed.
- Two days, one region, few image scenes. 19 May was used for earlier tests of other
  scores; for this score both days are unseen.

## Results (Sat 28 Nov ~13:40, run once, standalone script)

Script: a standalone re-implementation run on the cached files in `/tmp/cassini-stratify`
(not yet in the repo); outputs `data/slicks/cerulean-null-<date>.json` there.

| | 19 May 2024 | 24 June 2024 |
|---|---:|---:|
| Slicks / with controls | 37 / 36 | 33 / 32 |
| Real slicks with a confident suspect (`S >= 0.897`) | 3 | 2 |
| Controls with a confident suspect | 15 / 188 (8 %) | 23 / 194 (12 %) |
| Mean paired gap | +1.2 pp | −5.5 pp |
| Mean `S`, real vs controls | 0.602 vs 0.591 | 0.614 vs 0.652 |

- **Gate 1 fails: this is not Cerulean.** On the 39 real slicks where the API lists a
  vessel candidate, our top vessel equals the API's top-ranked vessel in **8 (21 %)**,
  against the 50 % required. (Interpretation fixed before the run: compare with the
  highest-ranked `VESSEL` entry, since rank 1 is sometimes a `DARK` detection.) The API
  lists no vessel at all for 31 of the 70 slicks. Possible causes: SkyTruth's own AIS
  feed, the code version, Bezier interpolation, the unknown head/tail.
- **Gate 2 fails.** The paired gap is +1.2 and −5.5 points (15 required on each day);
  pooled −2.0 points, within-slick permutation p = 0.71.
- **What may be said:** "a re-implementation of SkyTruth's published scoring, run on
  Danish AIS, is as confident on fake slicks as on real ones." **Not**: "Cerulean does
  not beat chance." The API's own candidates cannot be put through fake slicks.
- As pre-registered, nothing else is tried after this result.
