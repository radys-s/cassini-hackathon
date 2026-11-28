# Two tests that could turn the null into a lead (pre-registered)

Written **before** either run, Sat 28 Nov ~11:30 CET, by the analysis thread. Origin:
the blind 24 June result (`docs/slick-stratify.md` on `tomas/slick-stratify`) killed the
12 h backtrack score: 16 of 33 real slicks against 50.0 % of 194 shifted controls. The
pitch then became an audit of our own matcher, which has no per-alert number and no user.
These two tests ask whether a different question has signal. **If both fail, the audit
framing stands and nothing here is claimed.** No third test is added after seeing results.

Why these two:

- At a 2 h look-back the current matcher finds **0 of 37** slicks, and the 12 h tolerance
  is 0.5 km + 0.18 m/s × age ≈ 8.3 km. The score mostly measures traffic density.
- CleanSeaNet alerts reach a coastal state in 20–30 min, so the operational question is
  "is a ship at the slick now", not "which ship passed 12 h ago".
- A deliberate discharge is usually accompanied by AIS being switched off. If that is
  true in this data, the dark gap is the signal the track matcher cannot see.

Both tests use the same detections, AIS files and control shifts as
`scripts/slick_survey.py`, so no new download is needed. Days: discovery 2024-05-19,
held-out 2024-06-24. 19 May is not blind (published before the protocol); only 24 June is
a holdout, and it has 3 image times, so the effective sample is small. Say so with any
result.

## Test 1: dark gap (AIS silence next to the slick)

Hypothesis: slicks from deliberate discharges have a vessel that stopped transmitting
near the slick more often than shifted controls do.

Definitions, fixed:

- Window: `t_image - 12 h` to `t_image + 2 h`, clipped to the loaded AIS files.
- A **dark gap** is two consecutive fixes of one vessel more than **30 min** apart, with
  both fixes inside the survey area shrunk by 0.2°, and the fix before the gap within
  **10 km** of any point of the slick line.
- A slick is **positive** if it has at least one dark gap.
- Denominator: vessels with at least 5 fixes within 10 km of the line in the window.
  Report both the share of positive slicks and dark gaps per 100 such vessels; the
  per-vessel rate is primary because it controls for traffic density.
- Controls: the same computation on each shifted line kept by
  `slick_survey.usable_control`, using the control geometry.
- Exploratory, not evidence: 5 km radius, and gaps longer than 2 h.

Pass (both days, same direction):

1. 19 May: at least 10 slicks with controls, paired gap (real minus mean of its controls)
   at least **25 percentage points**, real rate at least **twice** the control rate.
2. 24 June: paired gap at least **15 points**, at least 8 slicks.

## Test 2: same-pass endpoint (a ship at the slick head now)

Hypothesis: a ship within 1 km of the slick head at image time, moving outward along the
line, is a strong lead; this is the 20–30 min operational case, not the 12 h backtrack.

Definitions, fixed (same as the 25 June endpoint protocol):

- Endpoints of each centerline component; outward tangent from the first inward vertex.
- A **hit**: interpolated AIS position at `t_image` within **1 km** of an endpoint, speed
  at least **3 kn**, course within **25°** of the outward tangent. Interpolate only
  between two fixes at most 15 min apart that span `t_image`; otherwise no hit.
- A slick is **positive** if it has at least one hit. Same on controls.
- Exploratory: 3 km radius and 45°.

Pass (both days): at least 10 paired slicks, at least 5 real hits, real rate at least
**5 times** the pooled control rate, one-sided per-slick permutation p < 0.05.

## What each outcome means

- **Either test passes both days**: the product becomes a two-branch rule — "act now"
  when the signal is present, "request corroboration" otherwise. That is a positive
  action, and it is the only version of Second Look that can be sold to an inspector.
- **Passes 19 May, fails 24 June**: a hypothesis, not a product. Report as failed.
- **Both fail**: the honest headline stays "we could not show a track match beats
  chance", and the submission is an audit. Do not add a rescue split.

## Limits to repeat with any result

- Detections are machine output without oil or source labels. Some are look-alikes.
- Shifted controls are not known negatives and sit in different traffic.
- 24 June has 3 image times; slicks on one image share ships. The permutation assumes
  exchangeability that the scene structure violates.
- AIS gaps also come from coverage holes and Class B behaviour; the per-vessel rate and
  the control comparison are the only defence, and they are partial.
- One region, two days, our own score.

## Run

```bash
cd /tmp/cassini-stratify            # cached AIS, Cerulean and forcing already there
uv run scripts/slick_survey.py --date 2024-05-19 --lookback-hours 12   # if not cached
uv run scripts/slick_survey.py --date 2024-06-24 --lookback-hours 12
# then the new features, one row per slick and per control, written to
# data/slicks/second-look-tests-<date>.json, and a summary printed as in slick_stratify.py
```

Implement the features in `scripts/slick_survey.py` next to `best()`, from the `near`
tracks before drift (a gap is an AIS fact, not a drifted one). Commit this file first, in
the same branch as the run, so the timestamp precedes the result.
