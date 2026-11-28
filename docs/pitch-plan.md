# Pitch plan: Second Look (working name; team decides, "Suspect Check" is the alternative)

The single source for the deck, the demo, the 2-page summary and TAIKAI. Product decided
by Tomáš on Sat 28 Nov (STATUS.md). Every number links to the run that produced it.
Lines marked TO FILL need a human; nothing there may be invented.

## One sentence

**Satellite slick alerts often name a suspect ship. Second Look tells the inspector
whether that name is better than a guess, before anyone boards.**

Value, true even with today's negative result: it saves inspections and aircraft
sorties, and prevents detentions based on names that carry no information. No official
cost of an inspection exists that we found; Paris MoU lists give detention durations in
days. Only if needed, as an industry estimate: a detained ship loses roughly a day's
charter, about USD 10-18k at low-end rates (Survitec paper via Maritime Executive).
Better: ask the mentor.

- User: the officer who decides whether to inspect a ship at its next port after an
  illegal-discharge alert (national pollution authority, port state control).
  Citable wording: "Illegal discharge of polluting substances from ships is an
  infringement under EU law (Directive 2005/35/EC, as amended by Directive (EU)
  2024/3101), with criminal penalties under Directive (EU) 2024/1203." (Check article
  wording by hand on EUR-Lex before quoting an article.)
- First realistic user: Denmark. EMSA sends CleanSeaNet alerts to the Navy Command's
  Maritime Assistance Service (Joint Operations Centre); the air force flies surveillance
  (ITOPF country profile). Pain: the Danish National Audit Office (Jan 2024) found the
  Defence Ministry not fully capable of marine pollution response. Press headline only
  (Ingeniøren, Apr 2025): "oil alarms in Danish waters are never investigated". Alerts
  exceed response capacity, so a check on which names deserve action has a buyer.
  Czechia is landlocked: no Czech user; say so if asked.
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
19 May (sanity check) and the blind 24 June: no group beats its controls. Blind day: 16 of
33 real slicks vs 50 % of 194 controls (paired gap -0.5 pp, p = 0.54). Over both days a
ship "explains" 28 of 70 real slicks, about as often as fake ones (43 % and 50 %).
Stage line for day two: "On a second, blind day, half of the real slicks got a
'matching' ship, and so did half of the fake ones."

## 3-minute demo script

1. **(30 s) The alert.** A slick from 19 May 2024 with its top-ranked ship, the way an
   alert arrives today. Label on screen: REPLAY, historical data.
2. **(60 s) The check.** Same slick in Second Look: candidate ships, and next to them:
   "For slicks like this one, the same match appears at 43 % of fake slicks." Verdict:
   "Boarding on this alone would be a guess."
3. **(45 s) What would make a name count.** The blind 24 June test failed, so: the
   pre-registered test in one line (we looked for slicks where names mean more; on a blind
   day there were none), then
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
| "What did you build this weekend?" | Git: first commit Fri 20:08 CET, every file in scripts/ and src/cassini/ added after 19:00. Each author confirms in one line (TO FILL). Public data: Cerulean API, Danish Maritime Authority AIS, Copernicus Marine, Open-Meteo. |
| "Can you show this data?" | Danish AIS: "Contains AIS data from the Danish Maritime Authority, used under the conditions for the use of Danish public data." Vessels shown as pseudonyms. Cerulean: no licence found; credit "Slick detections: SkyTruth Cerulean (built on Copernicus Sentinel-1)", show derived results, do not republish raw geometries. |

## Before submitting (owners TO FILL)

- Mentor sentence (Tomáš, today).
- Roles, bios, coordinator on TAIKAI.
- Cerulean licence: email SkyTruth before the repo goes public.
- The desk UI shows the slick flow only; other leads move to one tab.
- Video recorded Saturday night; TAIKAI marked complete by Sun 13:30.
