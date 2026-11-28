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

## Result

### Discovery day, 19 May 2024: both hypotheses fail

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
