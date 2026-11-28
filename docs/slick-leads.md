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
