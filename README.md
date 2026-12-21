<img src="assets/icon.svg" width="64" height="64" alt="">

# Second Look

**Which ship left the slick?** Second Look ranks the ships that passed an oil slick seen by
the Copernicus Sentinel-1 radar, and tells the officer how much that ranking is worth.

Built in 44 hours at the **12th CASSINI Hackathon, Prague, 27–29 Nov 2026**
(*EU Space for Peace and Resilience*), Challenge 3: countering transnational crime with
space data.

**Live demo:** https://radys-s.github.io/cassini-hackathon/app/atlas.html (map view) · [method page](https://radys-s.github.io/cassini-hackathon/app/index.html)

## The problem

Getting rid of oily waste in port costs money and time, so some ships pump it out at sea
(illegal under MARPOL and EU Directive 2005/35/EC). Sentinel-1 sees the slick through cloud
and darkness, but takes one picture as it passes. By then dozens of ships have sailed by.
In one week (22–28 Nov 2026) SkyTruth Cerulean flagged 8,270 possible slicks worldwide. An
authority can inspect only a few ships, and has to choose which one.

## What it does

For each slick, every ship that passed in the 12 hours before the image is ranked
(shown as a letter, never by name). Three parts are ours:

1. **Drift from physics.** Each ship's AIS track is carried to the image time by modelled
   ocean current and wind, because oil does not stay where it was dropped.
2. **Ship type in the fit.** Sailing boats, pleasure craft and ships under 15 m count as
   unlikely sources (type as declared on AIS).
3. **A chance check.** The slick is copied to about a hundred places of open water 8–20 km
   away and the same ships are ranked again. If copies often find a ship that fits as well,
   local traffic alone explains the fit and the lead is weak.

The output is a **lead, not a verdict**: a reason to look at a ship at its next port.

## Results, honestly

| Question | Result |
|---|---|
| Slicks reviewed by SkyTruth's analysts | 72 (55 Norwegian waters, 17 US waters) |
| Could be ranked from open AIS | 31 |
| Our blind ranking puts SkyTruth's top candidate first | 20 of 31; in the first three in 23 |
| Chance check, 38 slicks with a fitting ship | 19 no copy fits as well · 8 under 10 % · 11 at 10 % or more |

Agreement with SkyTruth's candidate is **not accuracy**: nobody has verified who discharged,
or that every slick is oil. The scoring rule was frozen before the replay. An earlier test
on unreviewed Danish detections showed a track match alone does not separate real
detections from shifted copies (41 % vs 40 %), which is why every lead carries its own
chance check. Measuring accuracy needs an authority's past cases with known outcomes.

More: [`pitch/summary.md`](pitch/summary.md) (2-page summary) and
[`docs/second-look-cs.md`](docs/second-look-cs.md) (technical overview, Czech).

## Run it

```bash
# needs git and uv (https://docs.astral.sh/uv/)
git clone https://github.com/radys-s/cassini-hackathon && cd cassini-hackathon
uv sync
uv run scripts/serve_atlas.py      # the map, fully offline, on 127.0.0.1
uv run pytest -q                   # tests
```

`app/atlas.html` is the map view, `app/index.html` the method page. Opening the offline atlas straight from
disk leaves the map black (browsers block local images on `file://`), so use
`serve_atlas.py`. Rebuilding all data from the open sources: [`docs/pipeline.md`](docs/pipeline.md).
No keys are needed for the demo; `.env.example` lists the optional ones.

## Repository

| Path | What |
|---|---|
| `app/` | the map view (`index.html`, `atlas.html`) and the offline package |
| `src/cassini/` | shared Python: slick geometry, drift and forcing data, SAR, Sentinel search |
| `scripts/` | data pipeline and tools (`build_all.py` runs everything) |
| `tests/` | pytest suite |
| `pitch/` | deck text, summary, screenshots |
| `docs/` | method notes, data sources, experiments, progress log |
| `AGENTS.md`, `STATUS.md`, `.agents/` | how the team and its AI coding agents worked during the event |

## Data and credits

- **Copernicus Sentinel-1** radar (slick detections via SkyTruth Cerulean, and our own look
  for ship-like objects), **Sentinel-2**, **Copernicus Marine** currents, **ERA5** and ECMWF
  wind (via Open-Meteo), HYCOM currents.
- Slick detections: **SkyTruth Cerulean**, CC BY-SA 4.0.
- Open AIS: Kystverket (Norway), NOAA MarineCadastre (US), Danish Maritime Authority
  (contains AIS data from the Danish Maritime Authority, used under the conditions for the
  use of Danish public data).
- Map: MapLibre GL JS; basemap and other sources with their licences in
  [`docs/data-sources.md`](docs/data-sources.md).
- Typeface: **Manrope** by Mikhail Sharanda, SIL Open Font License 1.1 (bundled in `app/fonts/`).

## Team

Jan Herza (researcher, data analyst) · Filip Findorak (software, AI) · Samuel Sandor
(project lead, strategy) · repo by `radys-s`.

## Licence

Code: [PolyForm Noncommercial 1.0.0](LICENSE.md). Free for personal use, research,
education, and non-profit and public bodies. **Commercial use needs written permission**
from the authors: open an issue on this repository to ask.

Data and imagery keep their own licences (see above and `docs/data-sources.md`); some,
such as Maxar Open Data (CC BY-NC 4.0), are non-commercial too.
