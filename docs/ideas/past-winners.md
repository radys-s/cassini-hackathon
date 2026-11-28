# What past CASSINI winners had in common

Research from Sat 28 Nov morning, so the team can see what juries have rewarded. No edition
publishes its jury reasoning. The patterns below are inferred from who won, not from stated
criteria. Our written criteria are in `docs/hackathon.md` (relevance with business idea,
innovativeness as value for users, team; 0-5 each).

## Winners

| Edition | Place | Team | What it did | EU space input |
|---|---|---|---|---|
| 8th, Nov 2024, **Defence and Security** (closest to ours) | 1 | SpaceGuardian (SI) | Subscription SaaS that plans satellite collision-avoidance manoeuvres | orbital data |
| | 2 | SignalVoid (NL) | Drone navigation without GNSS, from satellite imagery on low-compute hardware | imagery |
| | 3 | SignalHawk (UA) | Detects and counters GNSS spoofing from signal anomalies | GNSS |
| | 3/4 | NumantIA (ES) | Ranks intervention points in a disaster from satellite data | Copernicus |
| | Czech local winner | Terralink | Project not described in official sources. A TAIKAI entry "TerraLink" (mesh networking under GNSS interference) may be it; unverified | |
| 10th, Nov 2025, Consumer | 1 | Avalanche Detectors (BG) | Avalanche probability per location from Sentinel-1/2 snow plus live weather | Sentinel-1, -2 |
| | 2 | TrailRadar (FI) | Live athlete tracking with an AR spectator view | Galileo, Copernicus |
| | 3 | GlideBuddy (IT) | Paragliding safety with AR glasses | weather, terrain |
| 11th, Apr 2026, Water | 1 | Viadrus (PL) | Finds water-main leaks from Sentinel imagery before they surface; "a prioritisation layer" for the utility | Sentinel |
| | 2 | Blue Pixel (ES) | Early warning of algae blooms from Sentinel-2 turbidity and chlorophyll | Sentinel-2 |
| | 3 | BasinPulse (AT) | "Basin Health Score" as independent evidence that water protection works | satellite data |
| 5th, Mar 2023, Security and Defence | 1 | Hiris Guider (CY) | On-demand risk assessment for emergency planning | Copernicus |

Format seen in the finals: each local winner pitches for 3 minutes, then Q&A. Prizes are
€5k / €3k / €1k plus mentoring.

## Patterns

1. **One user, one sentence, one action.** "Find leaks before they surface." "Fly without
   GNSS." No winner was a platform of several unrelated cases.
2. **A real user in the room beats everything.** Viadrus built its tool with mentors from
   MPWiK, the Wrocław water utility. MPWiK said it had never used satellite data and is
   discussing becoming the test customer. That is the strongest "business" evidence any
   winner showed.
3. **"Prioritisation layer" wins.** Viadrus, NumantIA and BasinPulse all rank or score
   something for a decision maker. That is the same shape as our lead desk. The difference:
   their output is a positive action ("check this pipe"), not "the data can't tell".
4. **In the security edition, GNSS resilience took 2 of the top 3.** Juries there clearly
   like Galileo and GNSS threats. We picked challenge 3, so this is a warning, not a pivot:
   our Galileo story is weak and we should not fake it.
5. **Sentinel-1/2 + one other data source + a probability or score** is the most common
   technical recipe (Avalanche Detectors, Blue Pixel, Viadrus).
6. **Mixed teams are named.** Viadrus is described as data engineering, ML, geovisualisation,
   frontend, hydrology and business analysis. Show our roles on the first slide.

## What this means for us

- Frame the product as a prioritisation layer with a positive action: **"which slick
  alerts are worth an inspection, and which ship to check first"**. Keep "can't tell" as
  the honest outcome on some leads, not as the headline.
- Get one enforcement or maritime mentor at the venue to look at the demo today. A
  sentence from them is the Viadrus/MPWiK equivalent.
- One number on stage, like Avalanche Detectors' probability: the false-match rate, with
  its range.
- No Galileo claim beyond what we use.

## Sources

- [EUSPA: 8th CASSINI Hackathon winners](https://www.euspa.europa.eu/newsroom-events/news/8-cassini-hackathon-winners)
- [Commission: Nov 2024 key outcomes, local winners](https://defence-industry-space.ec.europa.eu/cassini-hackathon-november-2024-key-outcomes-and-takeaways-2024-12-10_en)
- [EUSPA: 10th CASSINI Hackathon winners](https://www.euspa.europa.eu/newsroom-events/news/meet-10th-cassini-hackathon-winners)
- [EUSPA: Space for Water winners](https://www.euspa.europa.eu/newsroom-events/news/space-water-turning-tide-satellite-tech)
- [Invest in Wrocław: Viadrus and MPWiK](https://invest-in-wroclaw.pl/satellites-ai-breakthrough-wroclaw-viadrus-ai-cassini)
- [Cyprus Mail: Hiris Guider, 5th edition](https://cyprus-mail.com/2023/04/14/cypriot-team-wins-first-place-in-european-space-technology-competition)
- [Commission: 5th edition key outcomes](https://defence-industry-space.ec.europa.eu/key-outcomes-cassini-hackathons-weekend-dedicated-space-security-and-defence-2023-03-29_en)
- [TAIKAI: TerraLink entry (unverified as the Czech winner)](https://taikai.network/cassinihackathons/hackathons/euspace-defence-security/projects/cm2x6k9ry03wiao9atme66g9k/idea)
