# Lead desk: leads, not verdicts

> DRAFT of the 2-page project summary, written by an agent on Saturday night under the
> storyline proposed in `docs/ideas/storyline-leads-not-verdicts.md`. The team has not
> accepted that storyline yet. Lines marked **TO FILL** need a human: they are about people,
> money or commitments that must not be invented. The product name is a placeholder.

**Challenge 3: Countering transnational crime and terrorism with space data.**

## Problem and users

Border, customs, coastal and environmental-crime units are offered more satellite
detections than they can check: changes along a border, dark patches on radar, vessels in
a protected zone. A detection without a stated error rate is either ignored or acted on
wrongly, and an analyst's hour is the scarce resource. We measured how wrong the obvious
shortcut is: on one day in Danish waters, a ship track "explains" 12 of 37 radar slick
detections, and it "explains" 43 % of the same slicks moved 12-20 km to places where no
ship laid them.

Users: analysts who decide where to send an inspection team, a patrol boat or a request for
a second image. **TO FILL: one named unit or mentor we spoke to, and what they said.**

## Solution and how it works

A review queue in which every satellite-derived lead carries three things: its source
(sensor, scene, time, resolution, licence), its error (a range, not one number) and how
often a lead like it appears by chance. The analyst marks each lead corroborated,
unresolved or discarded. Facts are labelled observed, predicted or reported and are never
mixed.

![Lead desk](../docs/assets/lead-desk.jpg)

The prototype holds 11 leads of five kinds, all historical replays on public data:

- **Coast at risk.** Where spilled oil goes ashore and when. Kerch Strait, December 2024:
  all 8 model variants put oil on the coast from Veselovka to Anapa on 16-17 December;
  first sightings were reported on 17-18 December.
- **Slick on radar.** An 8.3 km dark streak next to the wreck on Sentinel-1 heads 87°; the
  drift model, without seeing the image, gives 85° to 102°.
- **Slick source.** Ships whose drifted AIS track lies along a slick, shown with the
  false-match rate above. In that test the answer is "the data cannot say".
- **Land change.** Turów mine edge on the Czech-Polish-German border, 2021 to 2024:
  the top change patch is 14.5 ha, between 10.6 and 20.0 ha depending on the threshold.
- **Zone boundary.** Of 108 positive radar cells overlapping a conservation zone, 80
  straddle the boundary and cannot be placed on either side.

## Link to the theme and the challenge

The challenge asks for space data against cross-border crime: change detection, routes,
fusion with other sources. Illegal discharge at sea, unlawful activity in protected waters
and unreported changes along a border are investigated by people who need defensible
priorities. The desk does not accuse anyone. It ranks what deserves a human look and says
how sure it is, which is what makes satellite leads usable in an investigation.

## Use of space data, information, services and signals

| What | Product | Detail |
|---|---|---|
| Land change | Copernicus Sentinel-2 L2A | 10 m; scenes `S2B_33UVS_20210724` and `S2B_33UVS_20240721` |
| Radar streak | Copernicus Sentinel-1 GRD (RTC) | 10 m; scene of 18 Dec 2024 03:41 UTC, relative orbit 94 |
| Slick detections | Sentinel-1 based detections (SkyTruth Cerulean) | 37 detections, 19 May 2024 |
| Drift | Copernicus Marine surface current (SMOC) | hourly, about 8 km |
| Coastline | ESA WorldCover 2021 (from Sentinel-1 and -2) | 10 m, used at 50 m |
| Zone review | Archived Sentinel-1 vessel detection grid | 0.2° cells |

Galileo: not used in the prototype. The intended use is geotagged confirmation by an
inspector in the field; we do not claim more than that.

## Innovation and value for users and customers

Detection services exist (EMSA CleanSeaNet, SkyTruth Cerulean, Global Fishing Watch). In
what we could see of them, a lead does not come with a measured rate of chance matches
(**TO CHECK** before saying this on stage). Our contribution is the control experiment and
the habit it enforces:

- shifted control slicks show when a ship match is no better than chance;
- the width of the drift forecast is fitted on two days of real drifting buoys and checked
  on three other days: the real buoy is inside the 95 % circle in 88-100 % of cases
  (0-22 % before the fix);
- limits are printed where the user decides. Example: on open-ocean buoys our drift model
  does not beat "it stays where it is", and the desk says so.

Value: fewer wasted inspections and no lead that cannot be defended later.

## Business model and next steps

**TO FILL by the business lead.** Working hypothesis, not validated with any customer: a
service for agencies that already receive detections and need auditable triage, priced per
analyst seat or per case. First step after the hackathon: one pilot conversation with a
coastal or environmental inspectorate, on their own historical cases.

Next technical steps: a live feed instead of replays (Copernicus Marine forecast, new
Sentinel passes), the chance rate for land-change leads (needs a labelled set), one more
sea region to test the drift error outside the Atlantic.

## Team and roles

**TO FILL: names, roles, coordinator.** The rules require at least one business and one
technical member.

## APIs, SDKs, frameworks, libraries

Python 3.12 with uv; numpy, rasterio, shapely, pystac-client, planetary-computer, requests,
matplotlib; Leaflet 1.9.4 for the map. APIs, all without an account: Element84 Earth Search
STAC, Microsoft Planetary Computer STAC, Open-Meteo Marine and Archive, SkyTruth Cerulean,
NOAA AOML ERDDAP. All code behind the results above was written during the hackathon, from
Friday night on (**TO CHECK** by the team: when the repo scaffolding was written). FlyPix was
not used for these results.

## Data sources and licences

Copernicus Sentinel-1 and Sentinel-2 (free, full and open); Copernicus Marine via Open-Meteo
(CC BY 4.0); ECMWF reanalysis via Open-Meteo (CC BY 4.0); ESA WorldCover 2021 (CC BY 4.0);
NOAA Global Drifter Program (public domain); Danish Maritime Authority AIS (open, terms to be
checked before public reuse); SkyTruth Cerulean (terms to be checked; only counts quoted);
OpenStreetMap base map (ODbL). Full list with links: `docs/data-sources.md`.

## What is real and what is mocked

Nothing is mocked. Everything is a historical replay on public data, and every number above
comes from a script in the repository. Not built: live data, user accounts, and the chance
rate for land-change leads.
