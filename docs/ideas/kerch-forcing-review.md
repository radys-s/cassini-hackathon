# Kerch replay reproducibility review

Independently checked the team's `honza/oil-drift` branch at `c70b25f`. All
25 targeted drift, forcing and Sentinel-1 interpretation tests passed. The
public current and wind APIs each returned 48 non-null hourly samples for
15–16 December 2024 at the requested release location. The tested data path
uses Open-Meteo's Copernicus Marine SMOC feed and its historical wind archive.
The separately catalogued 2.5 km Black Sea product is a potential upgrade.
[Marine API and current provenance](https://open-meteo.com/en/docs/marine-weather-api)
[Historical weather API schema](https://github.com/open-meteo/openapi/blob/main/historical-weather.yml)
[Black Sea currents product](https://data.marine.copernicus.eu/product/BLKSEA_ANALYSISFORECAST_PHY_007_001/services)

## Wind grid choice

At the NOAA approximate release position, 45.0842°N, 36.5713°E, the wind
archive's land-selection and default responses snapped to 45.09666°N,
36.391914°E. Sea and nearest selection both snapped to 45.09666°N, 36.531883°E.
At 06:00 UTC on 15 December 2024, the two selected cells gave 11.18 and
14.30 m/s respectively, with both winds from 195°. The marine endpoint chose
45.125°N, 36.54167°E and reported current speed in km/h.
[Historical incident position](https://incidentnews.noaa.gov/incident/10889)

To isolate the effect, queried both wind selections and the same marine data
on the cross-product of five latitudes from 44.7 to 45.5°N and ten
longitudes from 36.1 to 37.9°E in 0.2° steps. Requests covered 15–17 December
with UTC timestamps. Wind fields were `wind_speed_10m,wind_direction_10m`,
using `wind_speed_unit=ms`, and marine fields were
`ocean_current_velocity,ocean_current_direction`. The current and wind
timestamps matched for both configurations across all 50 locations.

Using the branch's `build_forcing` and `simulate`, ran 2,000 particles
released over 24 hours from the approximate wreck position, beginning at
06:00 UTC on 15 December. Used identical default oil parameters and seed 0,
with no shoreline interaction to isolate trajectory sensitivity. All 2,000
paired particles remained in the grid at both checkpoints.

| Hours after release start | Median paired separation | 90th percentile |
|---|---:|---:|
| 24 | 1.42 km | 2.57 km |
| 48 | 4.86 km | 7.31 km |

This measures sensitivity to the weather cell-selection rule. The next
decision-relevant check is whether the preferred coastal inspection segments
change when the same two wind rules run with the replay's 50 m coastal
mask and complete domain. Give each forcing configuration a separate cache
and retain the request and returned location for each grid cell.

## Demo claims

- The browser replay uses Leaflet from a CDN and an external base map. Verify
  venue connectivity and keep the committed screenshot for offline use.
- The radar comparison seeds its model from the western end of the candidate
  streak. The bearing comparison is conditioned on that location and release
  window. It checks directional consistency. Retain the selected window,
  scene time and the caveat that radar darkness has other possible causes.
- The observed-report timestamps provide upper bounds on when a site was
  first affected. Keep the prediction time and report time visible separately.
- The public Open-Meteo service was used for prototype evaluation. A paid
  deployment needs a separately licensed API route or an appropriately
  attributed source-data pipeline.
  [Service terms and commercial endpoint](https://open-meteo.com/en/pricing)
