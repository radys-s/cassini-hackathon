# Second Look

**Challenge 3 · Countering transnational crime and terrorism with space data**, with
**Challenge 2 · Space-enabled crisis response and civil resilience**

## The decision

A Sentinel-1 radar image can show a dark streak on the sea that may be oily water pumped
out by a ship. Alert services list the ships that sailed nearby. A coast guard or pollution
authority then has to choose which ship, if any, to inspect at its next port. Second Look
ranks the ships that passed a slick and tells the officer how much that ranking is worth.

Coast guards and pollution authorities are the first users we have in mind, with port
state control and shipowners facing a satellite-based accusation next. These are
hypotheses from desk research and a mentor session; we have spoken to no authority yet.

## The prototype

A map of the world with last week's 8,270 automatic slick detections by SkyTruth Cerulean
(22 to 28 Nov 2026), and 45 slicks where open ship data let us rank ships. For each slick
it shows every ship that passed in the 12 hours before the image, as a letter, never by
name. Our three contributions:

1. **Drift from physics models.** Each ship's track is carried to the image time by the
   modelled ocean current and wind, because oil does not stay where it was dropped.
2. **Ship type in the fit.** Sailing boats, pleasure craft and ships under 15 m are
   weighed down as unlikely sources. The type is what the ship declares on AIS.
3. **A chance check.** The slick is copied to about a hundred places of open water 8 to
   20 km away and the same ships are ranked again. If copies often find a ship that fits
   as well, local traffic alone explains the fit and the lead is weak.

## Results

| Question | Result |
|---|---|
| Slicks reviewed by SkyTruth's analysts | 72 (55 Norwegian waters, 17 US waters) |
| Could be ranked from open AIS | 31 (37 had no open AIS, 4 no ship in reach) |
| Our blind ranking puts SkyTruth's top candidate first | 20 of 31; in the first three in 23 |
| With drift and ship type in the score, 25 cases with that candidate in our AIS | 21 first, 23 in the first three (20 and 23 without) |
| Chance check, 38 slicks with a fitting ship | 19: no copy fits as well · 8: under 10 % of copies · 11: 10 % or more |
| Recent Norwegian detections scanned (21 to 28 Nov 2026) | 120, of which 13 have a ship whose track fits |

What these numbers are not. Agreement with SkyTruth's candidate is not accuracy: nobody
has verified who discharged, or that every slick is oil. The score that gives 20 of 31 was
frozen before the results. The version with drift and ship type had its rule fixed before
its run but is measured on the same cases, so it is not an independent test; it moves two
cases. A fresh lead is unreviewed and is a reason to look, not a finding.

An earlier experiment on Danish detections without analyst review (7 days, 221 detections,
1,255 shifted controls) found that a track match alone did not separate detections from
shifted copies: 41 % against 40 %. That result is why every lead on the map carries its
own chance check.

## EU space data and other sources

- **Copernicus Sentinel-1** radar: the slick detections (through SkyTruth Cerulean) and
  our own look for ship-like objects at the slick.
- **Copernicus Sentinel-2**: the ports prototype (ships at their reported position).
- **Copernicus Marine** surface currents for 3 cases; the HYCOM model (US Navy) for the
  other 42, because we had no Copernicus Marine account in time.
- **Wind:** ERA5 (Copernicus Climate Change Service) and the ECMWF forecast, read
  through Open-Meteo.
- Not space data: open AIS from Norway (Kystverket), the US (NOAA MarineCadastre) and
  Denmark (Danish Maritime Authority); ship types from the same sources; voyages from the
  Norwegian port register.
- Python 3.12 with uv, NumPy, SciPy, Shapely, requests; MapLibre GL JS for the map. All
  code was written during the hackathon.

Slick detections are credited to SkyTruth Cerulean (CC BY-SA 4.0, built on Copernicus
Sentinel-1). Contains AIS data from the Danish Maritime Authority, used under the
conditions for the use of Danish public data. Full list: `docs/data-sources.md`.

## What comes next

The check works on open data today and grows with data. An authority that brings its own
AIS gets the same ranking for its own waters. Aerial or drone surveillance can confirm a
lead. Two more uses already run as prototypes on the map, marked as next steps: ships in
port that do not report (needs sharper imagery than the free 10 m) and fishing in closed
areas (needs fisheries monitoring data). A pilot would replay an authority's past cases
with known outcomes; that is the only way to measure accuracy.

## Team

- **Jan Herza**: AI agentic engineer, data analyst
- **Filip Findorak**: software developer
- **Samuel Sandor**: geospatial data, project management, marketing

Coordinator: TO FILL before submission.
