# Pitch plan: Second Look (working name; team decides, "Suspect Check" is the alternative)

The single source for the deck, the demo, the 2-page summary and TAIKAI. Product decided
by Tomáš on Sat 28 Nov (STATUS.md). Every number links to the run that produced it.
Lines marked TO FILL need a human; nothing there may be invented.

## One sentence

**Second Look tests how often our ship-track matcher finds an equally strong lead
on a nearby shifted copy of a satellite slick. A pollution inspector can use the
result to decide when to request corroboration.**

Potential value: focus follow-up inspections and aircraft sorties on evidence that
warrants escalation. Test that value in an authority's historical cases.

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
  shifted copies of the slick without source labels. Existing services list candidate
  ships; we found none that publishes how often such a match occurs by chance.
  (CleanSeaNet's Class A/B rates whether the slick is oil, not the ship.)

## The one number on stage

On the held-out **24 June 2024** replay, our matcher linked a ship track to at least
80% of the line for **16 of 33 real Sentinel-1 detections (48.5%)** and **97 of 194
shifted controls (50.0%)**. Paired gap: −0.5 percentage points across 32 detections
with controls. Per-slick permutation p=0.54 is exploratory because detections can
share scenes and shifted lines may sample different traffic. Both pre-registered
groups missed their gates. The 19 May discovery run is supporting context.

Stage line: “On a day held back for testing, our track matcher found a ship for
about half of the satellite detections. It found one just as often after we moved
the lines. Request corroboration for a track-only lead.”

The rates describe our matcher. Independent evidence is needed to verify oil and
attribute its source. Exported Cerulean vessel candidates allow comparison on
the real detections. Evaluating them against the same controls requires access
to rerun their matcher on shifted inputs.

## 3-minute demo script

1. **(30 s) Show the alert.** Replay one 24 June detection and its top track from
   our matcher. Label the case as historical and anonymize the vessel.
2. **(60 s) Move the line.** Run the same match on a nearby shifted control. Then
   reveal the aggregate held-out rates and show “Request corroboration.”
3. **(45 s) Show the next decision.** Ask for independent evidence, such as a
   contemporaneous image that visibly connects a vessel to the slick or a field
   inspection. The proposed AIS endpoint test had no eligible detections on the
   registered 25 June date and produced no verdict.
4. **(45 s) Propose a pilot.** Replay one authority's historical cases and measure
   the impact on escalation decisions.

Backup: a 90 s screen recording of steps 1-3, uploaded unlisted, link on TAIKAI.

## Deck (8 slides)

1. Team and roles (TO FILL: names, roles, the coordinator). Winners show a mixed team.
2. The problem in one picture: a slick, a ship track, a confident name.
3. One sentence + Challenge #3 + the user.
4. Demo (live, or the video).
5. The held-out result: 16/33 real vs 97/194 shifted. Both pre-registered groups missed their gates.
6. EU space data: Sentinel-1 GRD (slicks, via Cerulean), Copernicus Marine currents
   (drift), Sentinel-2 / WorldCover (coastline). Galileo is not claimed.
7. Business and next steps.
8. Close with the inspector’s next decision and the historical-case pilot.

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
| "Your matching doesn't work." | On the held-out day our matcher separated the detections from controls poorly. Request corroboration for track-only leads. |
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
