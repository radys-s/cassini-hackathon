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

This measures sensitivity to the weather cell-selection rule. Give each
forcing configuration a separate cache and retain the request and returned
location for each grid cell.

## Coastal-priority comparison

Repeated the paired simulation for 96 hours on the Natural Earth shoreline
fallback. The grid is 104 locations from 44.3–45.7°N and 35.7–38.1°E at
0.2° spacing, fetched in two equal row-major batches with the same fields
and units above. Each batch returned 120 hourly steps for 15–19 December
2024, and the timestamps matched across all three feeds. Both runs used
seed 0, a 24-hour release, the model's default windage range and each
named site’s 6 km match radius. Rankings use the share of modeled particles
stranding within a site's radius.

| Named site | Land-selected wind | Sea-selected wind |
|---|---:|---:|
| Veselovka | 27.10% | 18.75% |
| Volna | 13.90% | 11.15% |
| Blagoveshchenskaya | 1.20% | 8.60% |
| Vityazevo, Anapa, Cape Takil and Tuzla Island | 0% each | 0% each |

The top three ranks were stable in this pair of runs, but the
Blagoveshchenskaya share grew by 7.40 percentage points. Every particle
stranded somewhere in both runs. The reported oiling near Anapa is a
counterexample to interpreting a zero as evidence of safety. The branch's
Natural Earth fallback and the choice of this coarse forcing grid limit
the shoreline experiment. Shares describe simulated particles and cannot
be treated as a chance of real-world coastal exposure.
[Natural Earth coastline fallback](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_10m_land.geojson)
[NOAA incident reports](https://incidentnews.noaa.gov/incident/10889)

Downloaded the same branch's ESA WorldCover 2021 shoreline method on the
smaller test domain. The cached water mask had 2,800 × 4,800 cells. The
published WorldCover 10 m classes were resampled by mode to 0.0005°
(roughly 50 m), and the model classified the release point as water.
On this Windows host, GDAL streaming failed certificate validation.
Using a Python HTTPS range reader with the Windows trust store and passing
its opener to Rasterio preserved TLS verification and completed the fetch.
[ESA WorldCover source](https://planetarycomputer.microsoft.com/dataset/esa-worldcover)

Kept the forcing, release, sample size and seed fixed and repeated the run
using the 50 m mask. Evaluated both 3 km and 6 km site matches on the same
particle outputs. The numbers in parentheses are simulated particle shares.

| Coastline | Match radius | Land-selected wind, top three | Sea-selected wind, top three |
|---|---:|---|---|
| Natural Earth | 6 km | Veselovka (27.10%), Volna (13.90%), Blagoveshchenskaya (1.20%) | Veselovka (18.75%), Volna (11.15%), Blagoveshchenskaya (8.60%) |
| WorldCover | 6 km | Blagoveshchenskaya (30.65%), Volna (12.45%), Veselovka (11.65%) | Blagoveshchenskaya (38.45%), Volna (10.50%), Veselovka (8.15%) |
| WorldCover | 3 km | Volna (4.80%), Blagoveshchenskaya (3.90%), Veselovka (2.65%) | Blagoveshchenskaya (11.05%), Volna (3.70%), Veselovka (2.25%) |

At 6 km, changing the shoreline moved Blagoveshchenskaya from third to
first for both wind settings. At 3 km with WorldCover, changing the wind
cell selection also changed the top site. This is a stress test with
coarser forcing than the team's main replay. Within this test the same
three sites remained candidates, and their ordering varied. Anapa had
zero matches in every tested configuration despite NOAA's reported
oiling near it. Show the leading group and observed reports alongside
the sensitivities. Avoid treating the leading site as a robust decision
until the main replay reproduces the comparison on its full grid.

## Updated eight-variant branch

The later team revision `27a02f2` passed 27 targeted tests. On the same
independently verified coarse forcing grid and WorldCover mask, reran
its eight windage and refloat variants for 96 hours, with 2,000 particles
per variant and sea-selected wind. At least ten distinct particles had
to strand within the site's radius to count as an arrival. Compared
the default oil current-error term (0.09 m/s per component) against
zero added current error. Both used the same published variant seeds.

| Site | 3 km with error | 3 km without error | 6 km with error | 6 km without error |
|---|---:|---:|---:|---:|
| Volna, Veselovka, Blagoveshchenskaya | 8/8 each | 8/8 each | 8/8 each | 8/8 each |
| Vityazevo | 8/8 | 4/8 | 8/8 | 5/8 |
| Anapa | 8/8 | 2/8 | 8/8 | 3/8 |
| Tuzla Island | 4/8 | 0/8 | 4/8 | 0/8 |
| Cape Takil | 0/8 | 0/8 | 0/8 | 0/8 |

Use the three sites with stable support as the leading inspection group
in this diagnostic. Keep Anapa in view as a reported impact and flag that
its model support depends on including the transferred error term.
The branch's running error varies by particle and grows over time because
the velocity offset is held constant. The scenario frequencies do not
calibrate exposure probabilities. Adding the error term also changes
which numbers downstream processes draw from the seed, so this measures
scenario-level sensitivity and gives no particle-by-particle attribution.

In the local NOAA extract, 61 start-and-target pairs across five days
gave a 24-hour median persistence error of 7.47 km and a linear error of
10.16 km. Twelve drifter IDs appear in both date partitions before
restricting by drogue status. Describe the team's reported calibration
coverage as a held-out date check in one Iberian sample. Transfer to a
different sea and to oil, people or rafts remains unverified.
[NOAA hourly drifter dataset](https://erddap.aoml.noaa.gov/gdp/erddap/tabledap/drifter_hourly_qc.html)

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
