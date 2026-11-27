# Challenges, ideas and our pick

> **Status: challenge NOT chosen yet.** When the team decides, record it in
> `docs/decisions.md` and `STATUS.md`, then trim this file to the chosen idea plus one
> fallback.

Official briefs and rules: `docs/hackathon.md`. Scoring = Relevance (incl. business
idea) + Innovativeness (value for users) + Team quality, 0–5 each.

## Official example scenarios (Participant Playbook, "only examples")

**#1 Cybersecurity for space-based strategic enablers**
- Detect and locate spoofing/jamming of Galileo signals in real time
- Monitor Copernicus-based EO data systems for anomalies or tampering
- Early-warning dashboards for signal interference or data corruption
- Use Copernicus imagery to assess cyber-induced physical damage
- A space-based contingency drill and a cyber recovery and response plan
- EU space in action: Galileo signal integrity, secure GNSS timing, spoofing detection;
  Copernicus imagery verification, anomaly detection, cyber-damage mapping

**#2 Space-enabled crisis response and civil resilience** (Prague partner: VFN Praha)
- Map conflict damage and population displacement with Copernicus EO
- Galileo routing and navigation in disrupted transport networks
- Apps that direct civilians to water, shelter and aid points
- EO tools to plan the reconstruction of hospitals, schools and housing
- Track environmental risks (damaged pipelines, nuclear sites) in conflict zones
- EU space in action: high-resolution imagery for damage and displacement; Galileo
  navigation in GNSS-degraded environments

**#3 Countering transnational crime and terrorism with space data**
- Detect suspicious activity at borders with EO change detection
- Track smuggling routes and patterns over time
- Monitor illegal infrastructure (hidden landing strips, depots)
- GNSS-based tracking tools for cargo, vehicles or personnel
- Fuse space data with open-source intelligence for law enforcement
- EU space in action: persistent Copernicus monitoring; Galileo movement tracking and
  cross-border coordination

## How to choose (score each idea 1–5)

1. **Demo in 40 hours with data we can get tonight.** No demo means no prize.
2. **Uses EU space data visibly** (Copernicus and/or Galileo), not just a map.
3. **A real user and a payer** we can name (and ideally a mentor who confirms the pain).
4. **Fits our tools**: FlyPix needs imagery at 0.1–0.5 m for objects (see `docs/flypix.md`).
5. **Fits our team's skills** (fill in roles in `STATUS.md`).

## Shortlist

### A. Damage-aware routing for responders and hospitals (challenge 2), recommended
After a strike or disaster: **detect damaged buildings and blocked roads** from
before/after VHR imagery with FlyPix (official building detector + change detection),
**score road segments as passable or blocked**, and **route ambulances and aid
convoys** to hospitals and aid points. Galileo gives the positions of the vehicles and
the users (Galileo-capable phones; OSNMA authentication as the "trusted" story).
- Data: Maxar Open Data pre/post COGs (Türkiye earthquake 2023, Myanmar 2025, as a
  stand-in for conflict damage), **Copernicus EMS Rapid Mapping** damage gradings as
  ground truth, Sentinel-1/2 for wide-area screening, OSM roads, hospital locations.
- Wow moment: the before/after slider, red buildings appear, and the route bends
  around the blocked street. Add one number: "our detector matched X % of the EMS
  damage points".
- User/payer: civil protection (HZS ČR), hospital crisis management (**VFN**), NGOs
  (Red Cross, People in Need), NATO CIMIC. Ask Petr Kostelka (VFN) what they actually
  lack.
- Risks: VHR for real conflict zones is rarely open, so use disaster imagery and say so;
  the Galileo part must be more than "phone GPS" (OSNMA, or a route-sharing app).
- Fit: FlyPix high, data high, demo high.

### B. Hospital resilience twin for Prague (challenge 2, strong local story)
Map the dependencies of VFN and other Prague hospitals: access roads, flood exposure
(Sentinel-1 flood extent from the September 2024 floods, plus flood zones), helipads,
alternative routes, and the shelters around them. Run "what if bridge X is closed"
scenarios.
- Data: Sentinel-1/2 (CDSE), ČÚZK orthophoto (WMTS, works in FlyPix), OSM, open
  data from IPR Praha.
- Pro: perfect fit with the local partner; a Czech jury will relate to it. Con: less
  "conflict"; FlyPix is optional here.

### C. Border change radar (challenge 3)
Sentinel-2 time series over a border strip flags **new tracks, clearings and
structures** (cheap and wide), then VHR with FlyPix confirms **vehicles, tents and
airstrips** (expensive and narrow), feeding an analyst triage queue with a confidence
score.
- Pro: closest to the "change detection" example; a clear B2G customer (Frontex,
  border police). Con: open VHR for real borders is hard to get, and Sentinel-2's 10 m
  only shows big changes. Risk of a fake-looking demo.

### D. GNSS interference watch (challenge 1, hardware path)
Raspberry Pi + a Galileo/OSNMA-capable receiver (RPishop is a sponsor) plus Android raw
GNSS measurements give a **jamming/spoofing map** with alerts for hospitals, drones and
power-grid timing. Copernicus: verify suspected spoofed positions against imagery.
- Pro: deep Galileo use (OSNMA is a flagship EU feature); mentor Tomáš Duša (GNSS
  Centre of Excellence). Con: needs hardware tonight; no FlyPix; hard to show live
  spoofing indoors.

## Recommendation

**A**, with B's VFN angle as the user story ("Prague hospital needs to know which
routes still work"). It uses all our assets (FlyPix + Copernicus + Galileo), has a
visual demo, and the challenge-2 partner is on site. Fallback if VHR is a problem: B.
This is a recommendation; **the team decides** (it is a product decision).
