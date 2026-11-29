# Second Look: project description for the TAIKAI page

Draft for the humans to approve and paste. Every number is from the map view on `main`.

## Tagline (one line)

Which ship left the slick? Second Look ranks the ships that passed an oil slick seen from
space, and tells the officer how much that ranking is worth.

## Short description (about 60 words)

Radar satellites spot thousands of possible oil slicks at sea every week, but an image
shows the slick, not the ship. Second Look matches each slick against the ships that
sailed past, carries their tracks forward with ocean current and wind, weighs the ship
type, and checks how often traffic alone would fit as well. The result is a lead an
inspector can act on.

## Full description

**The problem.** Getting rid of oily waste in port costs money and time, so some ships
pump it out at sea. Copernicus Sentinel-1 radar sees the slick through cloud and darkness,
but it takes one picture as it passes. By then dozens of ships have sailed by. In the week
of 22 to 28 November 2026 the open service SkyTruth Cerulean flagged 8,270 possible slicks
worldwide. A coast guard officer can inspect only a few ships, and has to choose.

**What we built.** A working map view that takes a slick detection and the open AIS tracks
around it, and ranks the ships that could have left it. Three things are ours:

1. **Drift from physics.** Oil does not stay where it was dropped. Each ship's track is
   carried to the image time by the modelled ocean current and wind.
2. **Ship type in the fit.** A twelve-metre sailing boat does not leave a thirty-kilometre
   slick, so small private boats are weighed down.
3. **A chance check.** The slick is copied to about a hundred nearby places and the same
   ships are ranked again. If traffic alone fits as well, the lead is weak, and we say so.
   This check compares the tracks as sailed; the fit shown for each ship also counts drift
   and ship type. They are two separate scores.

**What it shows today.** 72 radar detections reviewed, 31 of them rankable with open AIS.
In 20 of those 31 our blind ranking puts SkyTruth's own top candidate first, and in 23 in
the first three. On top of that, 13 fresh leads from 120 detections of the last eight
days. Ships are shown by letter only, never by name.

**EU space data.** Copernicus Sentinel-1 radar (slick detections via SkyTruth Cerulean),
Copernicus Marine ocean currents, ERA5 and ECMWF wind, Sentinel-2 cloudless imagery by EOX
as the base map. Ship positions come from open AIS. Where Copernicus Marine currents were
not at hand, including the main demo case, the current comes from HYCOM, the US Navy ocean
model, and the page says so.

**Who it is for.** Coast guards and pollution authorities, who need to know which lead
deserves an inspection at the next port. Port state control, shipowners and insurers, who
need a satellite-based suspicion tested before a ship is detained.

**What it is not.** A ranking is a lead for an inspector, not proof and not an accusation.
Not every dark line on radar is oil. Agreement with SkyTruth's candidate is not a court
finding, and the comparison with drift uses the same cases, so it is not an independent
test. The map contains one simulated example, marked as such. Clients are hypotheses from
desk research and one mentor session.

**Challenges.** #3 Countering transnational crime and terrorism with space data, and
#2 Space-enabled crisis response and civil resilience.

**Team.** Jan Herza (AI agentic engineer, data analyst), Filip Findorak (software
developer), Samuel Sandor (geospatial data, project management, marketing).

## Screenshots (`pitch/screenshots/`, 1920 x 1080)

| File | Shows |
|---|---|
| `globe.png` | The map view: one week of detections worldwide and the ranked cases |
| `case.png` | One real case: the slick, the ships, the best-fitting track with its modelled drift |
| `tanker.png` | Pitch intro: a tanker pumping out at sea (illustration) |
| `orbit.png` | Pitch intro: Sentinel-1 over the slick (illustration) |
| `radar.png` | Pitch intro: the real 28 km case, 40 ships on AIS around it |
| `top.png` | Pitch intro: the opening view (illustration) |
