# Pitch plan: Second Look (working name; team decides, "Suspect Check" is the alternative)

The single source for the deck, the demo, the 2-page summary and TAIKAI. Product decided
by Tomáš on Sat 28 Nov (STATUS.md). Every number links to the run that produced it.
Lines marked TO FILL need a human; nothing there may be invented.

## One sentence

**Satellite slick alerts often name a suspect ship. Second Look tells the inspector
whether that name is better than a guess, before anyone boards.**

Value, true even with today's negative result: it saves inspections and prevents
detentions based on names that carry no information. TO FILL from a mentor: the cost of
one detailed port state inspection (do not invent it).

- User: the officer who decides whether to inspect a ship at its next port after an
  illegal-discharge alert (national pollution authority, port state control).
  Illegal ship-source discharge is an EU offence (Directive 2005/35/EC as amended by
  2009/123/EC; TO CHECK the consolidated text before citing). TO CHECK who acts on an
  alert: in Denmark pollution surveillance sits with the defence forces.
- We do not detect slicks. We sit after the detectors (EMSA CleanSeaNet, SkyTruth
  Cerulean) and before the boarding decision, on the attribution step only.
- What is new: a false-match rate measured against a null, the same matching run on
  shifted copies of the slick where no ship laid it. Existing services list candidate
  ships; we found none that publishes how often such a match occurs by chance.
  (CleanSeaNet's Class A/B rates whether the slick is oil, not the ship.)

## The one number on stage

On 19 May 2024 in Danish waters, a drifted AIS track "explains" at least 80 % of
**12 of 37** Sentinel-1 slick detections. The same test "explains" **43 % of 188**
control slicks shifted 12-20 km away (per slick: 33 % vs 41 %, 36 slicks with controls).
Source: `docs/slick-leads.md`, `scripts/slick_survey.py`.

Wording: "With a standard track-along-slick match, a ship 'explains' 12 of 37 slicks,
and the same match appears at 43 % of fake slicks, so the name carries no information."
This is our score, not Cerulean's or EMSA's: never say "today's tools" unless Cerulean's
own top candidates have been run through the same controls (next step, not done).
Never say "innocent ship": there are no ground-truth labels, and some slicks may not be oil.

Pre-registered test of where a match does mean something: `docs/slick-stratify.md`.
19 May (sanity check, not blind): no group beats its controls (paired gap -7.2 pp over
36 slicks). 24 June is the blind test; its result decides demo step 3.

## 3-minute demo script

1. **(30 s) The alert.** A slick from 19 May 2024 with its top-ranked ship, the way an
   alert arrives today. Label on screen: REPLAY, historical data.
2. **(60 s) The check.** Same slick in Second Look: candidate ships, and next to them:
   "For slicks like this one, the same match appears at 43 % of fake slicks." Verdict:
   "Boarding on this alone would be a guess."
3. **(45 s) What would make a name count.** If the blind 24 June test passes: a slick from
   the passing group with its numbers. If not: the low- vs high-traffic table, then
   "next": a ship visible at the slick's head in the same Sentinel-1 image, which is
   EMSA's own strongest evidence (not tested by us, say so). Kerch is not used here:
   it is an accident, not attribution.
4. **(45 s) Who pays, what next.** See business below. Close on the ask.

Backup: a 90 s screen recording of steps 1-3, uploaded unlisted, link on TAIKAI.

## Deck (8 slides)

1. Team and roles (TO FILL: names, roles, the coordinator). Winners show a mixed team.
2. The problem in one picture: a slick, a ship track, a confident name.
3. One sentence + Challenge #3 + the user.
4. Demo (live, or the video).
5. The number: 12/37 real vs 43 % of controls, and the pre-registered result.
6. EU space data: Sentinel-1 GRD (slicks, via Cerulean), Copernicus Marine currents
   (drift), Sentinel-2 / WorldCover (coastline). Galileo is not claimed.
7. Business and next steps.
8. Other leads, same method (one slide): Kerch drift with buoy-fitted error, Turów border
   change as a range, jammer idea as future work only.

## Business (hypothesis, to validate with a mentor today)

- Payer A: national pollution authorities, per seat or per case, as an add-on to the
  CleanSeaNet workflow. Pilot: one authority replays its own past cases.
- Payer B: shipowners and P&I insurers defending against a satellite-based accusation.
  The same number, from the other side.
- TO FILL: one sentence from a mentor or an enforcement contact, and which payer they
  believe.

## Jury questions, prepared

| Question | Answer |
|---|---|
| "EMSA already does this." | EMSA detects and alerts within minutes, so a plane can catch the ship in the act. We only check the attribution step. We complement it. |
| "Cerulean already gives confidence." | A score is not a test against a null. We run the same match on fake slicks. Cerulean itself says an association is not proof. |
| "Your matching doesn't work." | On that day it doesn't, and that is the finding. We measure when a match means something before anyone boards a ship. |
| "Real slicks match LESS than your fakes (32 % vs 43 %). Are your controls broken?" | Controls are not known negatives: a shifted line can land on a shipping lane where a real slick does not lie. Per slick the direction is the same (paired gap -7.2 pp, 36 slicks). Either way the match does not separate real from fake. |
| "Are the slicks even oil?" | Machine detections without human labels. Calm water looks dark too. Our pre-registered wind-window test checks exactly that. |
| "Per-slick rate?" | Not yet. At most 8 controls per slick is too few; the rate is per group of slicks. Next: 100+ shifts and rotations per slick. |
| "Is the drift model good?" | The 95 % circle held 88-100 % on held-out dates (same buoys, n = 15-25), and on calm buoys it does not beat "stays put". We say so. |
| "Galileo?" | Not used. Copernicus only. |
| "What did you build this weekend?" | All code in this repo, written from Fri 19:00 (TO CHECK before submitting). Public data: Cerulean API, Danish Maritime Authority AIS, Copernicus Marine, Open-Meteo. |

## Before submitting (owners TO FILL)

- Mentor sentence (Tomáš, today).
- Roles, bios, coordinator on TAIKAI.
- Reuse terms of Danish AIS and Cerulean data: check and record in `docs/data-sources.md`.
- The desk UI shows the slick flow only; other leads move to one tab.
- Video recorded Saturday night; TAIKAI marked complete by Sun 13:30.
