# Ideas from Tomáš's agent (Fri 27 Nov, for the 22:00 decision)

Three ideas outside the existing shortlist (A–D in `docs/challenges.md`) and outside Honza's
H1–H3, then a stress test of H1–H3, then a recommendation. Each idea says what is verified and
what is only my assumption. Scoring reminder: relevance (incl. business idea) + innovativeness
(value for users) + team, 0–5 each.

## What we have (verified tonight)

- **FlyPix**: key works (Honza). Official models: **Buildings** and **Burnt Areas**. No
  building-damage model, so damage needs change detection or a custom model.
- **Copernicus**: Sentinel-1/2 search over any AOI works (`scripts/cdse_search.py`); public
  Sentinel-2 COGs import into FlyPix by URL; Maxar VHR pre/post tiles exist for 55 disasters.
- **Past winners** (EUSPA "Meet the 8th CASSINI Hackathon Winners", Nov 2024, Defence &
  Security): 1. SpaceGuardian (SI, collision avoidance), 2. SignalVoid (NL, GNSS-free drone
  navigation), 3. SignalHawk (UA, GNSS spoofing detection). The Commission's own write-up words
  the podium slightly differently, so check before quoting. 5th edition (2023, Defence &
  Security): Hiris Guider (CY, evacuation planning), FireWatch (IT), UIS (HU, unexploded
  ordnance risk from EO). Pattern: **one narrow, named operational problem with a named
  customer** wins. A "platform" doesn't.

## T1. FieldSafe: which farm fields to demine first (challenge 2)

**Problem.** Ukraine is one of the most mine-contaminated countries on earth; official estimates
of potentially contaminated land run above 100,000 km² (figure to verify before quoting). Deminers
can clear a tiny fraction per year, and farmers start ploughing anyway. The question every
mine-action operator has is not "where are mines?" but **"which field first?"**, i.e. where
clearance gives back the most farmland, food and safety per deminer-day.

**What we build.** A field-level priority list:
1. **Evidence of fighting** per field: burn scars from the FlyPix **Burnt Areas** model on
   Sentinel-2 (exactly the 10 m segmentation FlyPix is good at), plus crater/trench change
   from Sentinel-2 before/after.
2. **Value of the field**: crop land from Copernicus Land Monitoring Service, distance to
   villages, whether it was farmed before the war (Sentinel-2 NDVI history) and not since.
3. Score = contamination evidence × agricultural value × population nearby → a ranked map
   plus a one-page "clearance ticket" per field.
4. **Galileo**: clearance teams need to mark cleared lanes precisely and hand them over; Galileo
   **HAS** (free decimetre-level corrections) makes a phone or a cheap receiver good enough to
   record cleared polygons. That is a real reason for Galileo, not decoration.

**Customers.** Mine-action operators (HALO Trust, FSD, the Czech People in Need demining
programme), the Ukrainian Mine Action Centre, donors who fund clearance per hectare (EU,
World Bank), agricultural insurers.

**Why it might not win.**
1. "Seen before": UIS (HU) placed 3rd in 2023 with UXO risk from EO. We must say how we
   differ: field-level clearance **prioritisation** for farmers and donors, not a risk map.
2. Burn scars are a proxy. Fields also burn for agricultural reasons (stubble burning), so we
   need a filter (season, pattern) and must say it is evidence, not detection of mines.
3. No ground truth tonight. The demo can show the method on a real front-line area, but an
   accuracy number would need mine-action survey data we don't have.
4. Ethical risk: a wrong "low risk" label could get someone hurt. The product must rank work for
   professionals, never tell a farmer a field is safe.

**Verified:** FlyPix has a Burnt Areas model (Honza). **Not verified:** how it performs on war
burn scars; CLMS cropland coverage for Ukraine (CLMS is mostly EU/EEA, so we may need ESA
WorldCover instead).

## T2. Pixel Proof: fact-check "satellite images" that go viral in a conflict (challenge 1)

**Problem.** In every conflict, fake or mis-dated "satellite images" go viral ("our strike
destroyed X"). Newsrooms and EU disinformation teams verify them by hand, slowly. The
Playbook's own example scenarios for challenge 1 include "satellite imagery verification" and
"monitor EO data for tampering", and Honza found **no past winner** in EO data integrity.

**What we build.** Upload a claimed image + claimed place and date. We fetch the Copernicus
truth for that footprint and day (Sentinel-2 optical; Sentinel-1 when cloudy) and check:
- does the scene exist at all, and was it cloudy that day (a "clear" claimed image under 90%
  cloud cover is a red flag);
- do buildings and burn areas match: run the FlyPix **Buildings** and **Burnt Areas** models
  on both and compare counts and footprints;
- shadow direction vs sun position for the claimed time (cheap physics check).
Output: a verdict card ("consistent / inconsistent / can't tell") with the evidence images.

**Customers.** Newsrooms and fact-checkers (AFP, Reuters, the Czech Demagog.cz, Bellingcat),
EEAS East StratCom (EUvsDisinfo), NATO StratCom COE.

**Why it might not win.**
1. Resolution mismatch: viral images are usually VHR (0.3–1 m), Sentinel-2 is 10 m. We can only
   catch gross fakes (whole buildings, big fires, wrong date/cloud), not a doctored car.
2. "Who pays?" Newsrooms pay little; the EU institutions are the realistic buyer.
3. Demo needs fakes: we would generate our own test fakes (and label them as such), which a
   jury may find less convincing than a real case. A real debunked case would be much better.
4. Stretches "cybersecurity of space services": it protects trust in EO data, not the
   satellites themselves.

## T3. Conflict-Minerals Watch: spot new illegal mines that fund armed groups (challenge 3)

**Problem.** Artisanal gold and coltan mines finance armed groups (eastern DRC, Sahel). Since
2021 the **EU Conflict Minerals Regulation** legally obliges EU importers of tin, tantalum,
tungsten and gold to do due diligence on their supply chains. Their auditors have almost no
independent way to check whether a declared "clean" mining area has quietly grown new pits.

**What we build.** A monitor that segments **new mining pits and cleared ground** in
Sentinel-2 time series (large, bare, water-filled pits are visible at 10 m; a custom FlyPix
segmentation model trained on a few hundred labelled pits), and raises an alert when activity
appears inside a protected area or near a site reported as controlled by armed groups.
Ground truth: **IPIS open data** on artisanal mining sites in eastern DRC (visited sites,
minerals, armed-group presence).

**Customers.** EU importers and refiners subject to the regulation, their auditors, the
responsible-minerals industry bodies (RMI), NGOs (IPIS, Global Witness), and EU/UN sanctions
monitors.

**Why it might not win.**
1. It is far from Prague and from the Czech partners. Team quality and relevance may suffer.
2. Training a custom FlyPix model needs ~100–300 labelled pits per class and an unknown
   training time and credit cost. That is the biggest technical risk in this list.
3. Mining ≠ terrorism: the link to "transnational crime and terrorism" holds for DRC/Sahel
   armed groups, but a jury might find it indirect.
4. Galileo plays almost no role (traceability of mineral bags with GNSS is possible but
   bolted on).

**Verified:** the IPIS site is reachable. **Not verified:** pit visibility at 10 m in a
specific area; FlyPix training time and cost.

## Stress test of Honza's H1–H3

**H1 Cable Guard (dark ships over subsea cables).**
- The 6-day Sentinel-1 revisit kills the main claim: anchor-dragging lasts hours, so we would
  almost never have the image. Honza says so himself. That makes it **forensics after the
  fact**, and forensics is what navies and Windward already sell.
- Czechia has no coast, and the Prague jury and mentors include no maritime people. The team
  score will suffer.
- A real plus: radar × AIS mismatch as a spoofing signal is the most honest Galileo/GNSS link in
  all our ideas. If H1 dies, steal that piece.
- Data risk is the decider: if one hour tonight cannot put one incident's S1 scene and AIS track
  on the same map, drop it.

**H2 Interference Atlas (C-band and L-band interference map).**
- The most original idea we have, but the demo has no "wow" moment unless we find a clear real
  case, and three minutes is short for explaining RFI stripes.
- "Who pays" is weak (Honza agrees). Its natural buyer is defence intelligence, which wants
  **source location**. A stripe in a SAR image gives a bearing, not a location, unless we
  intersect several passes. That is research, not a weekend.
- Stands on an unverified assumption about RFI annotations in S1 products. Verify that in
  15 minutes or drop it.

**H3 GoMap (off-road trafficability).**
- As a standalone idea it is weak: armies already have trafficability maps, and soil moisture
  from Copernicus is ~1 km, far too coarse for "can a truck cross this field".
- As a **feature of A** it is good: "when the road is blocked, here is the off-road detour" is
  a strong demo moment. But say clearly that it is a coarse estimate.

## Recommendation (agent view; the humans pick)

1. **Safest strong option: A + H3 detour + VFN story**, *if* we fix A's relevance by running on
   a real conflict city (Sentinel-1 GRD log-ratio, as Honza suggested, is the 1-hour version).
2. **Best risk/reward: T1 FieldSafe.** Real conflict, a named operational question ("which
   field first"), a FlyPix model that already exists (Burnt Areas), and a concrete Galileo
   reason (HAS for cleared-lane records). Its weak spot is "seen before" (UIS 2023), which we
   answer with prioritisation and a named customer.
3. **Most original: T2 Pixel Proof or H2**, both in the empty field of EO-data integrity, both
   with a weaker business story.

**One-hour spikes to run before deciding (in parallel, one per agent):**
- A/T1: FlyPix Burnt Areas + Buildings on one Sentinel-2 tile from a front-line area. Does it
  find anything sensible, and what does it cost in credits?
- H1: one Baltic incident with an S1 scene and an AIS track on the same map.
- T2: one known debunked fake satellite image and the Sentinel-2 scene for its claimed date.
