# Deck text: Second Look

On-slide text and speaker notes, rewritten on Sunday 29 Nov to the structure Samuel set on
Discord (09:00 to 09:31): start with the coast guard's problem, show the demo, introduce
the team, then talk about clients with the demo still on screen. It replaces the 8-slide
text built around the Danish replay of 24 June 2024; that version is in git history
(`ae5613e`).

**All wording is a draft for the humans to approve.** Every number comes from the map view
on `main` (`app/atlas.html`, built by `scripts/build_desk.py`) and is listed with its source
at the end. Speaking budget: 3 minutes at about 2.5 words a second. **TO FILL** needs a
human.

**Challenge:** a blend of #3 (Countering transnational crime and terrorism with space
data) and #2 (Space-enabled crisis response and civil resilience), as Samuel set on
Discord. The 3D intro page (`app/pitch/index.html`, built by `scripts/pitch3d/build_pitch.py`)
carries steps 1 and the idea, team and clients cards; the live map is the demo.

## 1. The problem: a coast guard officer's morning (30 s)

On slide: one radar image with a dark line on the sea, and the caption

> A satellite saw a slick last night. Dozens of ships sailed past.
> Which one do you call into port?

Notes (about 70 words):

> Radar satellites see dark lines on the sea every day. Some are oily water a ship pumped
> out at sea instead of paying to dispose of it in port. Last week alone, the open service
> SkyTruth Cerulean flagged over eight thousand possible slicks worldwide. A coast guard
> duty officer gets the alert, and a list of ships that were nearby. Inspect the wrong
> ship and a team is wasted. Inspect nobody and the discharge costs the polluter nothing.

## 1b. Why it matters: fines and damage (15 s, card "Why it matters" in the 3D intro, shown before the radar step)

On slide: three boxes.

- **Fines.** EUR 800,000 and EUR 1.5 million: what the criminal court in Brest, France, imposed
  for single discharges at sea (reported by Figaro Nautisme, 2012 and 2013). A US court ordered a
  cruise line to pay USD 40 million (US Department of Justice press release).
- **Damage.** HELCOM: small amounts of oil on the surface are enough to put severe pressure on
  waterbird populations; oiled plumage costs a bird its buoyancy and warmth.
- **Scale.** 8,270 possible slicks flagged worldwide in one week (22 to 28 Nov 2026, SkyTruth
  Cerulean automatic detections, not reviewed; not all are oil).

Notes: a fine deters only if an authority can say which ship to inspect. The DOJ page did not
load when we checked it on 29 Nov; the figure is in its title and in press reports. A human
should confirm before it is said on stage.

## 2. Demo: the live map (80 s)

On screen: the map view (`app/atlas-offline/atlas.html` through `scripts/serve_atlas.py`).
Ships are shown as letters, never by name. Steps:

| Time | On screen | Say |
|---|---|---|
| 0–10 s | Globe with last week's detections as dots | "Every dot is a detection from last week. Pink ones are long, thin and confident: the shape a moving ship leaves." |
| 10–30 s | Open case 3163202 (35.5 km slick, Norway). Ship list, ship card | "Here is one from Norway. We rank every ship that passed in the twelve hours before the image by how well its track fits the line." |
| 30–45 s | Switch **Drift**, play the time slider | "First, physics. Oil does not stay where it was dropped. We carry each track forward with the ocean current and the wind until the image time." |
| 45–55 s | Ship card: type and length | "Second, the ship itself. A twelve-metre sailing boat does not leave a thirty-kilometre slick, so small private boats are weighed down." |
| 55–70 s | Chance check box: 0 of 103 | "Third, a reality check. We copy the slick to a hundred places nearby and rank the same ships again. Here no copy finds a ship that fits as well. This lead is worth a call." |
| 70–80 s | Open case 3514980: 23 of 112 | "This case also has a leading ship, a tanker, with a lower fit. But here 23 of 112 shifted copies found a match at least as strong, so traffic alone often looks like this. A weaker lead: I would ask for more evidence first." |

Our three contributions, in one line for the slide under the demo:

> **1. Drift from physics models** (current and wind) · **2. Ship type in the fit** ·
> **3. A chance check with shifted copies of the slick**

Honest wording if asked how much each adds: on the 25 reviewed cases where SkyTruth's
candidate is in our AIS, drift and ship type move 2 cases (21 first instead of 20; 23 in
the first three either way). They make a ranking easier to defend. We do not claim they
make it more accurate.

## 3. The number and the EU data (25 s)

On slide:

> **72** slicks that SkyTruth's analysts reviewed · **31** could be ranked from open AIS
> Our blind ranking puts SkyTruth's top candidate **first in 20**, in the first three in **23**.
> Chance check on 38 slicks with a fitting ship: **19** no copy fits as well ·
> **8** under 10 % · **11** at 10 % or more: the weak leads we tell the officer about.
>
> **EU space data:** Copernicus Sentinel-1 radar (the slicks) · Copernicus Sentinel-2
> (ships in port) · Copernicus Marine currents · ERA5 and ECMWF wind via Open-Meteo

Small line: "Agreement with another system, not accuracy: nobody has verified who
discharged. Slick detections: SkyTruth Cerulean. Ship positions: open AIS from Norway
(Kystverket), the US (NOAA) and Denmark (DMA)."

Notes (about 55 words):

> On seventy-two reviewed slicks, thirty-one had open ship data. In twenty our first ship
> is the one SkyTruth's analysts list first. That is agreement, not proof. And for half
> of our leads, no shifted copy fits as well. Everything from space is free European
> data: Sentinel radar, Copernicus currents, European wind models.

Data honesty, for Q&A:

- Copernicus Marine currents are used for 3 cases. The other 42 use the HYCOM model of the
  US Navy, because we had no Copernicus Marine account in time. Say "Copernicus Marine and
  HYCOM currents" if asked which model.
- Wind is ERA5 (Copernicus Climate Change Service) for past cases and the ECMWF forecast
  for last week's, both read through Open-Meteo.
- "Meteo-Stat" on Discord meant Open-Meteo. It is the open API we read the wind (and, for
  3 cases, the Copernicus Marine current) through, not a data producer: the data behind it
  are ERA5 from the Copernicus Climate Change Service and the ECMWF forecast. On a slide,
  name the Copernicus and ECMWF data and credit Open-Meteo as the access route.
- AIS is not space data.

## 4. The team (15 s, demo stays on screen)

On slide, over the map:

> **Jan Herza**: AI agentic engineer, data analyst
> **Filip Findorak**: software developer
> **Samuel Sandor**: geospatial data, project management, marketing

Notes (about 30 words):

> We are three. Jan built the analysis with a team of AI agents, Tomáš the software,
> Samuel the geospatial data and the business case. All of it was written this weekend.

## 5. Clients and what comes next (30 s, demo stays on screen)

On screen: back to the overview, click the **Ports** and **Fishing** tabs (both marked
NEXT).

On slide:

> **Who needs this**
> - Coast guards and pollution authorities: which lead deserves an inspection
> - Port state control: who to check at the next port
> - Shipowners and insurers: a satellite accusation tested before a detention
>
> **It works on open data today. It grows with data:** more national AIS feeds, aerial
> and drone surveillance to confirm a lead, sharper imagery for ports, fisheries
> monitoring data for closed areas.

Notes (about 70 words):

> Today we rank ships only where AIS is open: Norway, the United States, Denmark. Every
> authority that brings its own ship data gets the same check for its own waters. Two
> more uses already run as prototypes: ships in port that do not report, and fishing in
> closed areas. Both need better data than what is free. And a lead does not need
> another satellite: a drone over the slick may be the cheaper way to confirm it. TO FILL: one sentence from the
> mentor or a contact.

These clients are hypotheses from desk research and the mentor session. We have spoken to
no authority. Say so if asked.

## Words we do not use

- "illegal", "caught", "the polluter": a ranking is a lead for an inspector, not a finding.
- "ground truth", "accuracy", "better than SkyTruth": the reference is SkyTruth's own top
  candidate, which nobody has verified.
- "real time": the newest detection on the map is from 28 Nov, and US AIS arrives months late.

## Questions a juror can press

- **Is the slick oil?** Not known. Detections are automatic; some are not oil, some come
  from platforms or natural seeps. The 72 reviewed ones were looked at by SkyTruth's analysts.
- **Did you tune on your test cases?** The as-sailed score was frozen before the results.
  Fit v2 (drift and type) had its rule fixed before its run but is evaluated on the same
  cases, so it is not an independent test. The headline uses the frozen score.
- **Why only 31 of 72?** 37 slicks lie where no open AIS reaches, 4 had no ship in reach.
- **How good is the drift?** A model. The current's error is not measured in these waters;
  the map shows an error band taken from a buoy study elsewhere.
- **13 fresh leads?** Of 120 recent Norwegian detections, 13 have a ship whose track fits.
  Nobody has reviewed them; one of them is weak by our own chance check (42 of 110).

## Where each number comes from

| Number | Source |
|---|---|
| 8,270 detections worldwide, 22 to 28 Nov 2026 (840 high priority) | `scripts/slick_world.py`, SkyTruth Cerulean API, read 29 Nov 08:12 UTC |
| 72 reviewed, 31 ranked, 20 first, 23 in the first three | `scripts/slick_case.py`, shown on the map overview |
| 21 first, 23 in the first three of 25 with fit v2 | `scripts/slick_fit2.py`, `data/slicks/fit2/summary.json` |
| Chance check 19 / 8 / 11 of 38; 0 of 103 (case 3163202); 23 of 112 (case 3514980) | `scripts/slick_chance.py`, counted from `app/atlas.html` on `main` (`eec3ff8`) |
| 13 fresh leads of 120 detections in 8 days | `scripts/slick_case.py --fresh`, scan of 28 Nov plus two detections added 29 Nov |
| 45 slicks on the map: 31 reviewed, 13 fresh, 1 Danish pilot | `scripts/build_desk.py` |
