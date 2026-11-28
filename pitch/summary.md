# Second Look

**Challenge 3 · Countering transnational crime and terrorism with space data**

## The decision

A Sentinel-1 image can reveal a dark streak consistent with oil on the water. A nearby
ship track can suggest a source. Second Look gives maritime pollution analysts a way to
check how often that ship-matching score also lights up on shifted controls. For a
track-only lead, our prototype recommends requesting corroboration before escalating.

Denmark's Maritime Assistance Service is a prospective user identified through desk
research. We link the prototype to Challenge 3 through investigations into illegal
ship-source discharge. A pilot with a pollution authority would test whether this
check helps analysts prioritize requests for corroboration.

## The prototype and its result

We replay historical Sentinel-1 detections from Danish waters. Our score uses Danish AIS
tracks and estimates where oil from a passing ship would drift before the radar image.
A strong match explains at least 80% of the detected line in a 12-hour look-back. We run
the same score against shifted copies of the detections using the same day's AIS.

| Historical replay | Detections with a strong match | Shifted controls with a strong match |
|---|---:|---:|
| 24 June 2024, blind test | 16 of 33 (48.5%) | 97 of 194 (50.0%) |
| 19 May 2024, sanity check | 12 of 37 (32.4%) | 81 of 188 (43.1%) |
| 7 days pooled (6 blind + 19 May) | 91 of 221 (41%) | 502 of 1,255 (40%) |

On 24 June, the mean per-slick difference was −0.5 percentage points across detections
with usable controls. Neither pre-registered group, low traffic or wind of 3–10 m/s,
passed the gate. Pooled over all 7 days the paired gap is +2.4 points (95 % interval −3.6 to
+7.7, 25 image times): still no separation. A separate ship-at-slick-end test, pooled over
5 days in the app, found 3 real hits in 148 paired detections against 8 in 873 controls
(p = 0.22): it failed its gate.

On 72 slicks that SkyTruth's analysts attributed to a vessel (55 in Norwegian waters, 17 in
US waters), 31 could be ranked from open AIS. Our blind ranking put SkyTruth's best-ranked
candidate first in 20 of 31 and in the first three in 23. That is agreement with another
system, not accuracy: neither has an independently verified source.

These are historical machine detections without verified oil or source labels. Shifted
controls are synthetic comparison lines. The rates describe our track-matching score,
and detections from the same radar image can share ship traffic. Candidate overlap
with Cerulean can be checked where its candidates are available. Testing Cerulean's
matcher against shifted controls requires access to rerun it. Verified source labels
would be needed to measure ship-attribution accuracy.

## Space data and tools

- **Copernicus Sentinel-1** radar detections via SkyTruth Cerulean provide slick outlines
  and image times.
- **Copernicus Marine** surface currents and weather forcing via Open-Meteo support
  the drift calculation. Danish Maritime Authority AIS supplies vessel positions.
- The team implemented the replay, match and control analysis in Python 3.12 using uv,
  NumPy, Shapely and requests. The demo uses historical data and pseudonymous vessels.

Contains AIS data from the Danish Maritime Authority, used under the conditions for
the use of Danish public data. Slick detections are credited to SkyTruth Cerulean
(built on Copernicus Sentinel-1). Cerulean reuse terms still need confirmation before
public redistribution of its detections.

## Pilot and team

A paid pilot with a national pollution authority is a business hypothesis. We would
replay historical cases with analysts and measure whether the check changes which
leads they escalate or send for corroboration. Inspection savings remain unmeasured.

**Team, roles and coordinator:** TO FILL before submission.
