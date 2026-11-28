# Can any kind of slick name a ship? (pre-registered split test)

Written and committed **before** the run, so that the criterion cannot be bent to fit the
result. Origin: Tomáš chose the "second opinion before boarding" product on Sat 28 Nov;
the review in PR 22 asked for one split, fixed in advance and checked on a second day.

## Why one split only

The 19 May 2024 survey has 37 slicks. Cutting them by several variables gives groups of
5-10 slicks, and with enough groups one passes by luck. That is exactly the false
match we warn others about. So there is **one primary split**, and anything else is
labelled exploratory and cannot be used as evidence.

## Primary split: traffic density

Hypothesis: a match means something only where few ships pass. The variable is
`vessels_nearby` (ships with at least 5 AIS fixes in the slick's box during the 12 h
look-back), already computed by `scripts/slick_survey.py`.

- Low traffic = `vessels_nearby` at or below the **median of the discovery day** (19 May).
  The same threshold, in ships, is reused unchanged on the held-out day.
- Score, unchanged from the survey: drift on, 12 h look-back, "strong match" = a ship
  explains at least 80 % of the line.
- Real rate = share of low-traffic slicks with a strong match. Control rate = share of
  those slicks' own shifted controls with a strong match.

## Pass criterion

On the discovery day (19 May 2024), the low-traffic group passes only if **all** hold:

1. at least 10 slicks in the group,
2. real rate minus control rate is at least **25 percentage points**,
3. real rate is at least **twice** the control rate.

Then on the **held-out day, 24 June 2024** (chosen before any result: the day with the
most Cerulean detections of at least 3 km in the same area, 33, after 19 May), the same
group with the same threshold must show real rate minus control rate of at least
**15 points**, with at least 8 slicks.

- Both pass → the demo may show a low-traffic slick as "nameable", with these numbers.
- Discovery passes and held-out fails → a hypothesis only, not shown as "nameable".
- Discovery fails → the product is pitched as an audit: "when today's tools would name
  the wrong ship". No other split is tried as a rescue.

## Second pre-registered hypothesis: is it even oil? (added before any run, Sat 08:30)

Tomáš's idea from the Copernicus oil-spill webinar: many radar "slicks" are look-alikes.
Below about 3 m/s of wind, calm water looks dark without any oil; above about 10 m/s, waves
break real slicks up. A slick seen in a 3-10 m/s wind is more likely to be real oil, so a
ship match should mean more there.

- Variable: 10 m wind speed at the slick's centroid and image hour, from the same Open-Meteo
  archive wind the survey already uses for drift (nearest grid cell, nearest
  hour).
- Group: slicks with wind in [3, 10] m/s. The same three discovery criteria and the same
  held-out criterion as the traffic split apply.
- Two hypotheses are tested, so neither counts as "nameable" unless it also passes on the
  held-out day. No third split is added after seeing results.
- Radar interference stripes (RFI) are noted as a further look-alike source but not
  tested here: Cerulean does not flag them, and checking scenes by hand is out of time.

## Exploratory (reported, never used as evidence)

The same table for slick length (3-10 km vs over 10 km) and for Cerulean's own
`machine_confidence` (at or above the median vs below).

## Amendment before the 24 June result (Sat ~08:45, from the review thread)

Recorded before the 24 June survey finished; its results were not seen.

1. **19 May was not blind.** Its survey and per-slick numbers were published (PR 21)
   before this protocol, so 19 May is a sanity check, not a discovery test. **Only
   24 June is a blind test.** H2 (b9b3f66) was also added after the 19 May data existed.
2. **24 June gets the strict gate:** at least 10 slicks in the group, gap at least 25 pp,
   and real rate at least twice the control rate (trivially true when the control rate is
   0, so the 25 pp gate is the binding one).
3. **Fewer than 10 slicks in a group = no verdict**, not a fail. Summer traffic may leave
   few slicks under the 19 May threshold of 339 ships, and a calm-biased day (chosen by
   detection count) may leave few in the wind window. Group sizes are reported.
4. **Paired estimate** next to the pooled one: mean over slicks with at least one control
   of (real_i - mean of controls_i), so slicks are not weighted by how many controls they
   keep.
5. **Per-slick permutation p-value**: within each slick, swap the real
   line with a random one of its controls (10,000 times), and report how often the paired
   gap is as large as observed. Slicks on the same scene share ships, so the effective n is
   smaller than the slick count. The test does not account for scene dependence. The
   reported scene count is a proxy based on distinct image minutes.
6. Wind: the survey's forcing cache is fetched with `cell_selection=sea` and
   `timezone=UTC` (`cassini.drift_data`), so the nearest grid cell is a sea cell and hours
   are UTC.

## Result

### Sanity-check day, 19 May 2024 (not blind): both hypotheses fail

Run: `uv run scripts/slick_survey.py --date 2024-05-19 --lookback-hours 12`, then
`uv run scripts/slick_stratify.py data/slicks/survey-2024-05-19-12h.json`. The survey
reproduces the published baseline exactly: 12 of 37 real slicks with a strong match,
43 % of 188 controls (AIS files match the recorded SHA-256).

| Group | Slicks | Controls | Real strong-match rate | Control rate | Gap | Pass? |
|---|---|---|---|---|---|---|
| All | 37 | 188 | 32.4 % | 43.1 % | -10.7 pp | n/a |
| H1 low traffic (<= 339 ships nearby) | 19 | 105 | 31.6 % | 53.3 % | **-21.8 pp** | no |
| H1 high traffic (reference) | 18 | 83 | 33.3 % | 30.1 % | +3.2 pp | n/a |
| H2 wind 3-10 m/s | 35 | 177 | 31.4 % | 41.8 % | **-10.4 pp** | no |

- H1 goes the wrong way: in low traffic the shifted controls match *more* often than
  the real slicks. We do not interpret this further; it is one day.
- H2 hardly filters: 35 of 37 slicks were in a 3-10 m/s wind, so the look-alike filter
  cannot separate anything on this day.
- Exploratory only, not evidence: by length and by Cerulean confidence, no group has
  real above control either (gaps from -28.6 to -3.5 pp).

Decision, as pre-registered: **no group is "nameable". The product is pitched as an
audit of the attribution step.** No other split is tried as a rescue.

### Blind day, 24 June 2024: both hypotheses fail, the overall null replicates

Run: `uv run scripts/slick_survey.py --date 2024-06-24 --lookback-hours 12`, then
`uv run scripts/slick_stratify.py data/slicks/survey-2024-05-19-12h.json --held-out
data/slicks/survey-2024-06-24-12h.json`. Strict gate as amended.

| Group | Slicks | Controls | Real | Control | Gap (pooled) | Paired gap, p | Verdict |
|---|---|---|---|---|---|---|---|
| All | 33 | 194 | 48.5 % | 50.0 % | -1.5 pp | -0.5 pp, p = 0.54 (32 slicks, 3 image times) | n/a |
| H1 low traffic (<= 339 ships) | 14 | 68 | 42.9 % | 48.5 % | -5.7 pp | -4.4 pp, p = 0.65 | **fail** |
| H2 wind 3-10 m/s | 18 | 121 | 55.6 % | 49.6 % | +6.0 pp | +6.7 pp, p = 0.22 (2 image times) | **fail** (gate 25 pp) |

Conclusion over both days: on 70 Sentinel-1 slick detections in Danish waters, a ship
track explains at least 80 % of a slick about as often for real slicks (28 of 70) as for
shifted fake slicks (43 % and 50 %). No pre-registered group passes. The product is
pitched as an audit of the attribution step, as pre-registered. Caveats: two days, one
region, our score (not Cerulean's or EMSA's), slicks are machine detections without
labels, and slicks on the same image share ships, so the effective sample is smaller
than the slick count.



## Endpoint rule protocol, fixed before the third-day run

Use **2024-06-25 UTC**, the calendar day after the previous holdout, in the same Danish
survey area, with the same 3 km minimum slick length. Include every eligible detection.
Use both ends of each centerline component, and the first distinct inward vertex to
define the outward tangent. Interpolate the AIS position and speed at acquisition when
two fixes span it with at most 15 minutes between fixes. Derive course from those fixes.
A hit requires speed at least 3 knots, a position within 1 km of an endpoint, and course
within 25 degrees of the outward tangent. Apply the same rule to the same eight proposed
translations as the prior survey and keep only controls that pass its geographic filters.
Compare real slicks with at least one usable control against those controls. Report the
counts, pooled rates, paired gap, image-minute count, and one-sided per-slick permutation
p-value (10,000 draws). The permutation assumes real/control exchangeability within each
slick and does not adjust for shared scenes or different traffic density after translation.

Pass only with at least 10 paired slicks, at least 5 real hits, a real hit rate at least
5 times the pooled control rate, and p < 0.05. If the day is too small, report
inconclusive without substituting another day. Passing is evidence of separation from
these controls on this day. Oil, wakes and vessel attribution need independent evidence.

### Endpoint rule eligibility result

The Cerulean `public.slick_plus` endpoint returned an empty JSON list for 25 June 2024
UTC and bbox `9.5,54.3,13.5,58.1` (HTTP 200, limit 500). Zero detections were available
in that query. AIS scoring was skipped and the endpoint rule remains unevaluated.
No replacement day was selected under this protocol.
