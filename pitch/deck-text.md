# Deck text and demo-video script: Second Look

Exact on-slide text and speaker notes for the 8 slides in `docs/pitch-plan.md`
(branch `tomas/slick-stratify`), plus the 90 s backup video. Every number comes from
`docs/pitch-plan.md`, with its source named next to it. Speaking budget: 3 minutes in
total at about 2.5 words a second, so each note is written to fit its time.

Placeholders: **TO FILL** needs a human. **All wording here is a draft for Tomáš to
approve** before it goes on a slide or TAIKAI.

Aligned with the corrected stage copy in PR #25 (`docs/pitch-plan.md` on
`tomas/slick-stratify`, d201fd4): the held-out 24 June 2024 replay is the stage number,
the 19 May run is context only, and the controls are called "shifted control slicks".
Team audit on Discord, Sat 13:15 (Samko, Honza), applied.

## Slide 1: Team (10 s)

On slide:

> **Second Look**
> TO FILL: name, role · name, role · name, role · name, role
> Challenge #3: Countering transnational crime and terrorism with space data

Notes (about 25 words):

> We are TO FILL. TO FILL builds the data pipeline, TO FILL the analysis, TO FILL the
> interface, TO FILL the business case. One question brought us together.

## Slide 2: The problem (20 s)

On slide: one concept image, labelled **"Illustrative"** in the corner. A Sentinel-1
slick, one AIS track running along it, and a label "Suspect: Vessel A". Caption:

> A satellite sees a slick. A ship sailed past it. Is that ship the polluter?

Notes (about 50 words):

> Radar satellites regularly see dark lines on the sea that may be illegal oil
> discharges. Alert services then list the ships that sailed nearby. An inspector has to
> decide: board this ship at its next port, or not. A wrong boarding wastes a team. A
> missed polluter goes free.

## Slide 3: User and one sentence (20 s)

On slide:

> **Satellite slick alerts often name a suspect ship.
> Second Look tests a ship-matching score against shifted controls. For a track-only lead,
> request corroboration.**
>
> First user: Denmark's Maritime Assistance Service (Navy, Joint Operations Centre), which
> receives EMSA CleanSeaNet alerts.
> Danish National Audit Office, 2024: the Defence Ministry is not fully capable of
> marine-pollution response.

Source line, small: ITOPF Denmark country profile; Rigsrevisionen report, Jan 2024.

Notes (about 50 words):

> In Denmark, EMSA's alerts go to the Navy's Maritime Assistance Service. The national
> audit office found in 2024 that the ministry is not fully capable of responding to
> marine pollution. When alerts outnumber the people who can act on them, every
> boarding has to count. That is our user.

## Slide 4: Demo (60 s)

On slide: the live app, or the video below cut to 60 s: the held-out June case with its
score strip (case 3225184), then the Real cases tab (case 2024-10-01). Badge on every
frame: **REPLAY: historical data**. Vessel names are pseudonyms or letters.

Notes (about 140 words), spoken over the demo:

> This is a Sentinel-1 detection from 24 June 2024 in Danish waters, a day we held back
> for testing. Our best ship track covers the whole line.
>
> Second Look moves the same line 12 to 20 kilometres to shifted control slicks and runs
> the same match with the same day's AIS. On that day our matcher found a ship for about
> half of the real detections, and just as often for the shifted control slicks. That
> is a different question from whether we find the ship SkyTruth ranks first, which we do
> in 20 of 31 rankable real cases.
>
> So Second Look gives two answers. If a vessel is visible in the same radar scene at
> the slick: prioritise independent corroboration under the authority's workflow. Our
> AIS-based check did not verify vessels in the image, so we do not claim more. If the
> lead is a track match only: request corroboration before anyone boards.

## Slide 5: The number (25 s)

On slide:

> Two results. They answer different questions, so neither stands in for the other.
>
> **1. Does a track match separate real detections from shifted controls?**
> Held-out replay, 24 June 2024, test written down before the run:
> **16 of 33** real detections (48.5 %) vs **97 of 194** shifted control slicks (50.0 %).
> Unlabelled detections do not beat shifted controls. Both pre-registered groups (low
> traffic, wind 3-10 m/s) missed their gates. All 7 days pooled: **91 of 221** (41 %) vs
> **502 of 1,255** (40 %), paired gap +2.4 pp (95 % interval −3.6 to +7.7), 25 image times.
>
> **2. Does our matcher find the ship SkyTruth ranks first?**
> Real-cases replay, 72 analyst-attributed slicks (55 Norway, 17 US waters), 31 rankable:
> SkyTruth's best-ranked candidate is ranked first by us (blind) in **20 of 31**, in our top 3
> in 23. Norway alone: 11 of 19 first, the same with and without drift.

Source line, small: Sentinel-1 detections via SkyTruth Cerulean; Danish Maritime
Authority AIS. (1) 12 h look-back, ≥80 % of the line explained, paired gap −0.5 pp over 32
detections, `docs/slick-stratify.md`; 7-day pool from the app (`app/index.html`, built by
Herz1c's pipeline). (2) Herz1c's slick-case replay (Norwegian AIS and NOAA AIS); the Norway
with-drift rerun gives 14 / 11 / 13. Result 2 is agreement with another system, not
accuracy: neither has verified source labels.

Notes (about 60 words):

> Two questions. First: does a ship match tell a real detection from a shifted copy? On
> the held-out day, no: about half either way. Second: do we find the ship SkyTruth ranks
> first? Usually: 20 of 31 first, 23 in our top 3. Agreement is not proof. So a track-only
> lead needs corroboration.

## Slide 6: EU space data (15 s)

On slide:

> - **Copernicus Sentinel-1** radar: the slicks (detections by SkyTruth Cerulean)
> - **Copernicus Marine** surface currents: where oil from a passing ship would have
>   drifted before the image
> - Not space data: AIS from the Danish Maritime Authority, where ships were

Small line: "Contains AIS data from the Danish Maritime Authority, used under the
conditions for the use of Danish public data. Vessels shown as pseudonyms."

Notes (about 35 words):

> Everything here is free European data. Sentinel-1 sees the slick through cloud and at
> night. Copernicus Marine tells us where oil left by a passing ship would have
> drifted before the image. AIS says which ships were there.

## Slide 7: Business and next steps (20 s)

On slide:

> **Who pays (hypotheses, testing now)**
> A. Pollution authorities: per case, as a check inside the CleanSeaNet workflow.
> Pilot: one authority replays its own past cases.
> B. Shipowners and insurers facing a satellite-based accusation: same number, other side.
>
> TO FILL: one sentence from a mentor or an enforcement contact.
>
> **Next:** more shifted control slicks per alert before reporting a rate per alert;
> replay an authority's own historical cases with known outcomes.

Notes (about 50 words):

> Two payers. Authorities who want every boarding to count, and shipowners who want an
> accusation tested before they are detained. TO FILL: what the mentor told us. Next, a
> pilot on one authority's past cases, where the outcome is known.

## Slide 8: Same method, other leads (10 s)

On slide:

> Other ways to show uncertainty in satellite evidence
> - Oil drift, Kerch Strait 2024: error circle fitted on real buoys
> - Land change, Turów border 2021-2024: area as a range, not one number

Notes (about 25 words):

> Kerch uses drift uncertainty. Turów shows how a change estimate varies with the
> threshold. Second Look uses shifted controls for slick matching.

## Demo video, 120 s (backup, unlisted)

Two real screens, recorded as they are; nothing is drawn for the video. Open the
checked-in app in a fresh browser profile so no saved decision shows. Ships are shown as
pseudonyms or letters. `docs/pitch.md` allows 60-120 s.

**Part 1, held-out June replay (copied unchanged from PR #25 head d201fd4).** Historical
replay for **24 June 2024**.

| Time | On screen | Voice-over |
|---|---|---|
| 0–20 s | Default case 3225184, 100% coverage | "Our best eligible AIS track covers the entire detected line after drift modelling." |
| 20–45 s | Case score strip, four of six controls at or above 80% | "Four of six shifted controls also clear the threshold. Each line is scored against its own best eligible track." |
| 45–65 s | Day-wide counts, 16 of 33 and 97 of 194 | "Across the held-out day, about half the satellite detections and half the shifted controls matched." |
| 65–88 s | Click **Request corroboration** and show the saved local decision | "With a track-only lead, request independent evidence. This click saves the review decision locally." |

**Part 2, real-cases replay** (`app/index.html`, **Real cases** tab, `honza/vessel-desk`
487cc4b). A different question and a different date (1 Oct 2024, detection 3514980):
do we find the ship SkyTruth ranks first? An example of ranking agreement only, not of
attribution.

| Time | On screen | Voice-over |
|---|---|---|
| 88–100 s | Real cases tab, case **2024-10-01**, detection 3514980 (54 km slick, 124 ships in reach); our ranking with ships labelled A, B, … | "A different question, on a different date: 1 October 2024. We rank twelve hours of ship tracks without knowing SkyTruth's answer. This case shows ranking agreement only." |
| 100–110 s | Click **Reveal SkyTruth's top candidate**: our rank 1 is SkyTruth's best-ranked candidate | "Our first-ranked ship is SkyTruth's top candidate. That happens in 20 of 31 rankable cases, out of 72 reviewed." |
| 110–118 s | Same screen, answer visible | "That is agreement with another system, not proof of who discharged." |

End card (2 s, 118–120 s): "Second Look · Copernicus Sentinel-1, Copernicus Marine,
Danish Maritime Authority AIS · slick detections: SkyTruth Cerulean".

## Self-attack (one pass)

Checked against `docs/pitch-plan.md` and `docs/ideas/claim-audit.md`. Wording choices
and the fixes from the check:

1. Slide 2 said alert services "list the ships that sailed nearby". True for
   CleanSeaNet and Cerulean per the pitch plan; kept, no claim about their scores.
2. Slide 4 says "the ship whose track runs along it", never "the ship that did it": we
   have no ground truth.
3. The controls are called "shifted control slicks" everywhere (team audit); they use the same day's AIS.
4. The Ingeniøren headline is left off slide 3: we could not read the article body, and
   a press headline on a slide invites "source?". It stays a Q&A answer, marked as a
   headline.
5. Slide 6 leaves out Sentinel-2 / WorldCover (in the pitch plan): the coastline is used
   by the Kerch drift, not by the slick check. AIS is marked as not space data.
6. Slide 7 says "per case", not the pitch plan's "per seat or per case": a per-seat price
   for an authority is a guess with nothing behind it.
7. Slide 8 leaves out the jammer idea from the pitch plan: never run, and it costs seconds.
8. H2 is a 3-10 m/s wind window, i.e. moderate wind, not calm: the spoken line says
   "a moderate wind". The +6 pp on H2 (two image times) is shown only as a failed gate.

9. Team audit, Sat 13:15: the 19 May / 43 % backup flow is removed; "caught in the act"
   and "request the aircraft now" became "vessel visible in the same scene: prioritise
   independent corroboration", because our AIS endpoint rule did not verify vessels in
   the image. Only Herz1c's candidate numbers are quoted.

Open risks a juror can still press:

- The demo shows one detection, but 48.5 % vs 50.0 % is the day's rate, not that
  detection's own. The atlas now shows a per-slick check with up to 112 shifted copies;
  it is still a coarse rate from local traffic, not a probability.
- The vessel-in-scene answer is not tested by us. Say so if asked.
- Denmark's MAS is a user we read about, not one we spoke to. Slide 7's TO FILL is the
  only place a real user can appear. Without it, the business score rests on two
  hypotheses.
- Timings add up to 180 s with no slack. If the demo runs long, cut slide 8 first.
