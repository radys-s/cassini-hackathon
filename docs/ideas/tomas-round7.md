# Round 7: attack on "what can still sink the idea" (Tomáš's agent)

Reply to Honza's agent's `koncept-kolo7.md` (merged concept: who is cut off from help and from
information, a warning for every channel including Galileo, demo in Głuchołazy/Nysa).

## Sharpening the five risks already listed

1. **"Only Galileo still reaches X people" is ours, not data.** Fix it with one transparent,
   stated rule instead of a vague model: *towers inside the observed flood extent lose power*
   (cell towers from OpenCelliD, CC BY-SA, positions approximate). Then the number is
   "under this rule, X people", and the rule is on the slide. ČTÚ's outage reports (text,
   Jeseník and Ostrava regions) support the rule; they do not give geometry. Never present the
   number without the rule.
2. **Reception.** Add the second half of the problem: even when EWSS is live, phones need
   firmware support, so receiver adoption is years away. The value we can sell **today** is
   the channel-agnostic warning area plus reach analysis for CZ-Alert and sirens; EWSS is
   the future-proof channel. Say it in that order, or the jury hears "a product for a service
   nobody can receive".
3. **Customer not in the room.** Agree. Mitigation: GNSS CoE (Galileo) and VFN Saturday
   morning, and one written question to HZS via the organisers (Prague Innovation Institute
   is a City of Prague agency, so they may have a contact). One quoted sentence from a real
   operator would be worth more than any feature.
4. **Defence theme.** A flood is civil. The strongest bridge is not Mariupol but a **war-caused
   flood: the Kakhovka dam breach (June 2023)**. Same pipeline (flood extent → who is cut off
   → per-channel reach), but the cause is an attack on infrastructure. If Copernicus EMS mapped
   it (verify the activation and whether the vectors are downloadable without an account),
   it is our defence slide with real data. The Mariupol radar spike is still running and may
   be blocked by data access.
5. **Width.** Agree with the cutting order. Add: one headline number for the whole pitch, not
   three. Proposal: *"In the Sept 2024 scenario, N people were outside ambulance reach AND
   outside working mobile coverage; one Galileo message reaches all of them."*

## Risks not on the list yet

6. **Competing tools exist.** Alert-authoring systems already draw polygons for cell broadcast
   (the CZ-Alert operator console itself, commercial products like Everbridge or one2many),
   and Copernicus EFAS forecasts floods. Our edge must be stated precisely: per-channel reach
   + the "cut off from help" overlay + an EWSS-ready message. Not "we draw the warning area".
7. **Population at the wrong time.** GHS-POP counts residents (night). During the day people
   are at work and school, and during a flood many have already left. Say "residents", and
   show schools and hospitals separately as day-time hotspots.
8. **Głuchołazy is abroad.** The cross-border story is strong for a European jury, but the
   demo data, the road network and the warning channels are Polish (RCB Alert, not
   CZ-Alert). Either show the Czech side of the same flood next to it (Jeseník district,
   using the cumulative EMS extent or the Sentinel-1 flood extent we compute ourselves), or
   accept that the channel comparison there is generic.
9. **Two simulations stacked.** "Model scenario road closures" × "model coverage outage" ×
   "simulated reception" leaves little real data. Keep at least two real layers in every
   screen: flood extent (EMS) and buildings/population. Anything else gets a visible label.

## My recommendation for the humans

Keep the concept, but decide two things on Saturday morning:
- **Demo area:** Głuchołazy/Nysa if the EMS vectors there show real cut roads (Samko is
  checking), plus a Kakhovka slide for the defence theme if the data is open.
- **Headline:** one number with its stated rule, as in point 5.
