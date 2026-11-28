# AIS nowcast: minute estimates between 20-minute reports

**Origin.** Team idea from the bus (Tomáš, 28 Nov): when AIS only arrives every ~20
minutes, estimate each ship's position every minute in between, snap back to the real
report when it arrives, and let a learning model get more accurate the longer it runs.

**Question we tested.** Does a model that learns online from each arriving report predict
the in-between positions better than plain dead reckoning, and does it improve with run
time?

**Short answer.** Minute estimates work and come with a measured error radius. Learning
did not beat dead reckoning, and the gap did not close over 8 hours. The useful product
piece is the error radius, not the learning.

## Method

- Ground truth: the Danish AIS archive, which has fixes every few seconds. Class A ships
  under way (reported speed at least 2 kn), first 8 hours of the day.
- We keep only the first fix in each 20-minute slot as the "received" reports. Every
  minute between two reports we predict the position and score it against the withheld
  dense fixes. Intervals where a report is missing are dropped, not bridged.
- Predictors (`src/cassini/nowcast.py`), each using only reports already received:
  `hold` (ship stays put), `dr` (straight line at reported speed and course), `turn`
  (constant turn rate from the last two courses), `learned` (`c1 * dr + c2 * (turn - dr)`,
  coefficients fitted online by recursive least squares; each arriving report is the
  label for the interval that just ended).
- The learned model only ever sees reports, never the withheld truth. That is the honest
  setup: in the real system the dense truth does not exist.
- This is online supervised learning. Reinforcement learning does not fit: there is no
  action to choose and no reward, only a prediction and its error.

```bash
uv run scripts/ais_nowcast.py data/ais/aisdk-2024-05-18.zip --hours 8 [--huber 50] [--per-vessel]
```

## Results

18 May 2024 (built and tuned on this day): 2,663 ships read, 12,351 intervals, 233,336
minute targets. 24 June 2024 (run once, after the method was fixed): 10,525 intervals.

Dead reckoning error by minutes since the last report (18 May; 24 June in brackets):

| Minutes since report | Median | 90th percentile | `hold` median |
|---|---|---|---|
| 1 | 5 m (5) | 24 m (22) | 320 m |
| 5 | 27 m (27) | 272 m (244) | 1.6 km |
| 10 | 75 m (71) | 876 m (837) | 3.2 km |
| 14 | 132 m (122) | 1.5 km (1.5) | 4.4 km |
| 19 | 222 m (206) | 2.5 km (2.4) | 6.0 km |

All minute targets, median / 90th percentile:

| Predictor | 18 May | 24 June |
|---|---|---|
| `dr` | 66 m / 1,019 m | 64 m / 927 m |
| `turn` | 93 m / 1,234 m | 89 m / 1,143 m |
| `learned`, plain least squares | 282 m / 1,335 m | not run |
| `learned`, robust (Huber 50 m) | 68 m / 1,014 m | 65 m / 925 m |
| `learned`, robust, one model per ship | 68 m / 1,013 m | not run |

Learned median divided by `dr` median, hour 1 to 8 of the run (18 May, robust global):
1.01, 1.03, 1.01, 1.02, 1.02, 1.01, 1.02, 1.02. No downward trend. Per ship: 1.01 to 1.04.
On 24 June: 1.00 to 1.02.

## What worked, what did not

- **Worked:** the minute estimate itself. Within 5 minutes of a report half the ships are
  within 27 m; at 19 minutes half are within about 220 m. The 90th percentile grows much
  faster (2.5 km at 19 min): those are ships that turn or change speed, and no predictor
  here catches them.
- **Did not work:** learning. Plain least squares made things 2 to 7 times worse and got
  worse with time: a few wild fixes and sharp turns dragged one shared coefficient to
  0.88, shrinking every ship's speed. The robust version learns `c1 = 0.997`, i.e. "trust
  the reported speed", and ends up 1 to 3 % behind dead reckoning. A per-ship model is no
  better. Reported speed and course are already close to the best linear guess, so a
  2-parameter correction has nothing to learn.
- **Not more data.** The minute points are estimates. They must be drawn and used with
  their error radius, never counted as observations.
- `turn` loses to `dr`: course is noisy at 20-minute spacing, so the turn-rate estimate
  adds more error than it removes. Course jumps over 90 degrees between two reports are
  treated as "no turn estimate".
- Data hygiene: AIS speed 102.3 kn and course 360 mean "not available" and are dropped.

## How it helps the product

The slick-to-ship audit needs each candidate ship's position at the radar pass time,
often between AIS reports. The table above is the uncertainty to put around that
position: a ship last seen 14 minutes before the pass is placed with a ~130 m median and
~1.5 km 90th-percentile radius. That is a measured number we can show, instead of
treating an interpolated point as exact.

## Limits

- Danish waters only, dense coastal traffic, two days. Open-ocean ships turn less, so
  errors there are probably smaller, but that is untested.
- The 20-minute cadence is simulated by thinning terrestrial AIS. Real satellite AIS gaps
  are irregular.
- 18 May was used while building; the robust-update scale (50 m), the 2 kn cut and the
  90-degree course-jump rule were chosen on it. 24 June is the check.

## What could still make learning pay off (not done)

A model that knows *where* ships turn: shipping lanes and port approaches learned from
past tracks. That targets the 90th-percentile tail, where dead reckoning fails. It needs
a training set of past days and a held-out day, roughly half a day of work.
