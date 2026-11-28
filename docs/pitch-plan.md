# Pitch plan: Slick Check (working name)

The single source for the deck, the demo, the 2-page summary and TAIKAI. Product decided
by Tomáš on Sat 28 Nov (STATUS.md). Every number links to the run that produced it.
Lines marked TO FILL need a human; nothing there may be invented.

## One sentence

**Satellite slick alerts often come with a suspect ship. Slick Check tells the inspector
which alerts are worth an inspection, and whether the suspect is better than a guess.**

- User: the officer who decides whether to inspect a ship at its next port after an
  illegal-discharge alert (national pollution authority, port state control).
  Illegal ship-source discharge is an EU offence (Directive 2005/35/EC).
- We do not detect slicks. We sit after the detectors (EMSA CleanSeaNet, SkyTruth
  Cerulean) and before the boarding decision, on the attribution step only.
- What is new: a false-match rate measured against a null, the same matching run on
  shifted copies of the slick where no ship laid it. Existing services give a
  confidence class or score; Cerulean says its own association is not proof.

## The one number on stage

On 19 May 2024 in Danish waters, a drifted AIS track "explains" at least 80 % of
**12 of 37** Sentinel-1 slick detections. The same test "explains" **43 % of 188**
control slicks shifted 12-20 km away (per slick: 33 % vs 41 %, 36 slicks with controls).
Source: `docs/slick-leads.md`, `scripts/slick_survey.py`.

Wording: "A tool without this control would name a ship for a third of these slicks, and
the same match appears at 43 % of fake slicks, so that name carries no information."
Never say "innocent ship": there are no ground-truth labels, and some slicks may not be oil.

Pre-registered test of where a match does mean something: `docs/slick-stratify.md`.
Result: see that file. It decides demo step 3 below.

## 3-minute demo script

1. **(30 s) The alert.** A slick from 19 May 2024 with its top-ranked ship, the way an
   alert arrives today. Label on screen: REPLAY, historical data.
2. **(60 s) The check.** Same slick in Slick Check: candidate ships, and next to them the
   rate at which shifted fake slicks get the same match. Verdict: "can't tell, don't
   board on this alone". Line: "Boarding on this would have been a guess."
3. **(45 s) When it works.** If the pre-registered test passed on both days: a slick from
   the passing group, labelled "worth inspecting", with its numbers. If not: the Kerch
   drift card, where the measured error bar tells the inspector where and when to look
   (all 8 variants put oil ashore Veselovka-Anapa on 16-17 Dec 2024, reports 17-18 Dec).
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
