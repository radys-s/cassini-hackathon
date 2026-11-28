# Deck text and demo-video script: Second Look

Exact on-slide text and speaker notes for the 8 slides in `docs/pitch-plan.md`
(branch `tomas/slick-stratify`), plus the 90 s backup video. Every number comes from
`docs/pitch-plan.md`, with its source named next to it. Speaking budget: 3 minutes in
total at about 2.5 words a second, so each note is written to fit its time.

Placeholders: **TO FILL** needs a human. **[24 JUN RESULT]** is filled from
`docs/slick-stratify.md` once the blind run lands; both variants are written out below.

## Slide 1: Team (10 s)

On slide:

> **Second Look**
> TO FILL: name, role · name, role · name, role · name, role
> Challenge #3: Countering transnational crime and terrorism with space data

Notes (about 25 words):

> We are TO FILL. TO FILL builds the data pipeline, TO FILL the analysis, TO FILL the
> interface, TO FILL the business case. One question brought us together.

## Slide 2: The problem (20 s)

On slide: one image. A Sentinel-1 slick, one AIS track running along it, and a label
"Suspect: Vessel A". Caption:

> A satellite sees a slick. A ship sailed past it. Is that ship the polluter?

Notes (about 50 words):

> Radar satellites regularly see dark lines on the sea that may be illegal oil
> discharges. Alert services then list the ships that sailed nearby. An inspector has to
> decide: board this ship at its next port, or not. A wrong boarding wastes a team. A
> missed polluter goes free.

## Slide 3: User and one sentence (20 s)

On slide:

> **Satellite slick alerts often name a suspect ship.
> Second Look tells the inspector whether that name is better than a guess, before
> anyone boards.**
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

On slide: the live Second Look screen, or the 90 s video below, cut to 60 s. Badge in
the corner on every frame: **REPLAY: historical data, 19 May 2024**.

Notes (about 150 words), spoken over the demo:

> This is a real slick seen by Sentinel-1 on 19 May 2024 in Danish waters, replayed. Here
> is how an alert arrives today: the slick, and the ship whose track runs along it.
>
> Second Look runs the same match again, on fake copies of this slick, shifted 12 to 20
> kilometres to water where no ship laid it. Across that day, the same match appears
> at 43 percent of the fake slicks. So the name you just saw carries no
> information. Boarding on this alone would be a guess.
>
> [24 JUN RESULT, PASS variant, spoken:]
> But not every name is a guess. On a second day, 24 June, tested blind, slicks in quiet
> waters did beat their fakes: [numbers from slick-stratify.md]. Those names are worth an
> inspection.
>
> [24 JUN RESULT, FAIL or NO-VERDICT variant, spoken:]
> We tested in advance, on a second day, whether quiet waters or calm wind make a name
> count. They did not. What would: the ship seen at the head of the slick in the same
> radar image. That is our next step.

## Slide 5: The number (25 s)

On slide:

> **12 of 37** real slicks "explained" by a ship's drifted track
> **43 %** of 188 fake slicks "explained" just as well
>
> Same match, same day, same ships. The name carries no information.
>
> Blind test, 24 June 2024: [24 JUN RESULT]

Source line, small: Sentinel-1 detections via SkyTruth Cerulean; Danish Maritime
Authority AIS; 19 May 2024, 12 h look-back, ≥80 % of the slick explained. Per slick:
33 % vs 41 % (36 slicks). `docs/slick-leads.md`, `docs/slick-stratify.md`.

Variants for the last line:

- PASS: "Blind test, 24 June 2024: low-traffic slicks beat their fakes by [gap] points
  ([n] slicks, p = [p]). Pre-registered before the run."
- FAIL or NO-VERDICT: "Blind test, 24 June 2024: no pre-registered group beat its fakes
  ([n] slicks). Pre-registered before the run."

Notes (about 60 words):

> Here is the number. With a standard track-along-slick match, a ship explains 12 of 37
> real slicks. It explains 43 percent of the fakes too. That is our matching score, not
> any provider's. And we wrote the test down before we ran the second day, so we could
> not bend it. [PASS: It passed.] [FAIL: It did not pass, and we say so.]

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
> **Next:** 100+ fake slicks per real slick, so each alert gets its own rate. Run
> Cerulean's own top candidates through the same check.

Notes (about 50 words):

> Two payers. Authorities who want every boarding to count, and shipowners who want an
> accusation tested before they are detained. TO FILL: what the mentor told us. Next, we
> give every single alert its own fake-slick rate, and we run the existing services'
> candidates through the same check.

## Slide 8: Same method, other leads (10 s)

On slide:

> Same rule for every satellite lead: show how often it appears by chance.
> - Oil drift, Kerch Strait 2024: error circle fitted on real buoys
> - Land change, Turów border 2021-2024: area as a range, not one number

Notes (about 25 words):

> The rule works beyond ships. Every satellite lead should say how often it appears by
> chance. Second Look: a second look before anyone acts.

## Demo video, 90 s (backup, unlisted)

Recorded from the real Second Look screen. Badge on every frame: **REPLAY: historical
data, 19 May 2024**.

| Time | On screen | Caption | Voice-over |
|---|---|---|---|
| 0-10 s | Map of Danish waters, Sentinel-1 slick outlined | Sentinel-1 slick, 19 May 2024, Danish waters | "A slick seen by Sentinel-1 radar on 19 May 2024." |
| 10-25 s | Ship tracks drift to the image time; one track lies along the slick, label "Vessel A" | Ships' AIS tracks, drifted with Copernicus Marine currents | "We drift every nearby ship's track with the sea current to the moment of the image. One lies along the slick." |
| 25-35 s | Card: "Suspect: Vessel A, explains ≥80 % of the slick" | A track-along-slick match names a suspect | "This is how a match names a suspect." |
| 35-55 s | Shifted fake slicks appear 12-20 km away; several light up as matched | Same match on fake slicks where no ship laid oil | "Now the same match on fake copies of the slick, where no ship laid oil." |
| 55-65 s | Rate panel: "Fake slicks matched that day: 43 % (188)" | That day: 43 % of fake slicks match | "That day, 43 percent of the fakes match too." |
| 65-75 s | Verdict banner: "Boarding on this alone would be a guess" | Verdict | "So boarding on this alone would be a guess." |
| 75-90 s | PASS: a low-traffic slick from 24 Jun with its numbers, banner "Worth an inspection". FAIL / NO-VERDICT: the pre-registered table with "no group passed" and the line "Next: the ship seen at the slick's head in the same image" | PASS: "Blind test, 24 June: [gap] points above the fakes". FAIL: "Blind test, 24 June: no group passed" | PASS: "On a second day, tested blind, quiet-water names did beat their fakes." FAIL: "On a second day we tested in advance what would make a name count. Nothing did yet. Next: the ship in the same image." |

End card (2 s, inside the 90 s): "Second Look · Copernicus Sentinel-1, Copernicus Marine,
Danish Maritime Authority AIS · slick detections: SkyTruth Cerulean".

## Self-attack (one pass)

Checked against `docs/pitch-plan.md` and `docs/ideas/claim-audit.md`. Wording choices
and the fixes from the check:

1. Slide 2 said alert services "list the ships that sailed nearby". True for
   CleanSeaNet and Cerulean per the pitch plan; kept, no claim about their scores.
2. Slide 4 says "the ship whose track runs along it", never "the ship that did it": we
   have no ground truth.
3. Slide 5 "same ships": the fakes use the same day's AIS, so the same fleet; kept.
4. The Ingeniøren headline is left off slide 3: we could not read the article body, and
   a press headline on a slide invites "source?". It stays a Q&A answer, marked as a
   headline.
5. Slide 6 leaves out Sentinel-2 / WorldCover (in the pitch plan): the coastline is used
   by the Kerch drift, not by the slick check. AIS is marked as not space data.
6. Slide 7 says "per case", not the pitch plan's "per seat or per case": a per-seat price
   for an authority is a guess with nothing behind it.
7. Slide 8 leaves out the jammer idea from the pitch plan: never run, and it costs seconds.
8. The PASS variant says "quiet waters" because H1 is low traffic. If H2 (wind window)
   is the one that passes, change it to "slicks seen in a 3-10 m/s wind".

9. Fixed in the check: the demo said "for slicks like this one, 43 %", which implies a
   subgroup. The 43 % is over all 188 controls of the day, so it now says "across that
   day". Slide 2's "every day" became "regularly" (no count behind it). Copernicus Marine
   moves where oil from a passing ship drifts, not "the wake". The video no longer calls
   our score "how an alert names a suspect today".

Open risks a juror can still press:

- The demo shows one slick, but its 43 % is the day's rate, not that slick's own. A
  juror may ask "and this slick?" Answer: 8 controls per slick is too few; slide 7's next
  step fixes it.
- Denmark's MAS is a user we read about, not one we spoke to. Slide 7's TO FILL is the
  only place a real user can appear. Without it, the business score rests on two
  hypotheses.
- Timings add up to 180 s with no slack. If the demo runs long, cut slide 8 first.
