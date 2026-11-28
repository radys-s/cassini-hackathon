# Deck text and demo-video script: Second Look

Exact on-slide text and speaker notes for the 8 slides in `docs/pitch-plan.md`
(branch `tomas/slick-stratify`), plus the 90 s backup video. Every number comes from
`docs/pitch-plan.md`, with its source named next to it. Speaking budget: 3 minutes in
total at about 2.5 words a second, so each note is written to fit its time.

Placeholders: **TO FILL** needs a human. The blind 24 June 2024 result failed both
pre-registered hypotheses (`docs/slick-stratify.md` on `tomas/slick-stratify`, 4c82c40), so
the FAIL text is used throughout.

## Slide 1: Team (10 s)

On slide:

> **Second Look**
> TO FILL: name, role · name, role · name, role · name, role
> Challenge #3: Countering transnational crime and terrorism with space data

Notes (about 25 words):

> We are TO FILL. TO FILL builds the data pipeline, TO FILL the analysis, TO FILL the
> interface, TO FILL the business case. One question brought us together.

## Slide 2: The problem (20 s)

On slide: a Sentinel-1 detection and the question “What evidence would justify follow-up?”

> A dark streak in radar imagery may be oil. A ship track can suggest a source.
> A pollution analyst must decide what evidence to request before escalating the lead.

## Slide 3: User and one sentence (20 s)

On slide:

> **A satellite slick alert can include candidate vessels.
> Second Look tests a ship-matching score against shifted controls. For a track-only lead,
> request corroboration.**
>
> Prospective pilot user: Denmark's Maritime Assistance Service (Navy, Joint Operations Centre), which
> receives EMSA CleanSeaNet alerts.
> Danish National Audit Office, 2024: the Defence Ministry is not fully capable of
> marine-pollution response.

Source line, small: ITOPF Denmark country profile; Rigsrevisionen report, Jan 2024.

Notes (about 50 words):

> In Denmark, EMSA's alerts go to the Navy's Maritime Assistance Service. The national
> audit office found in 2024 that the ministry is not fully capable of responding to
> marine pollution. This is response-capacity context. We propose testing the tool
> with the Maritime Assistance Service.

## Slide 4: Demo (60 s)

On slide: the live Second Look screen or the backup video, cut to 60 s.
Badge: **REPLAY: historical data, 24 June 2024**.

> Here is a Sentinel-1 slick detection in Danish waters and the score of our best eligible AIS track.
> The strip compares it with scores computed on shifted lines using the same day's AIS.
> Across the held-out day, the score found strong matches for 16 of 33 detections
> and 97 of 194 shifted controls. For a track-only lead, request corroboration.

## Slide 5: The number (25 s)

On slide:

> Blind test, 24 June 2024 (written down before the run):
> **16 of 33** detections (48.5 %) matched vs **97 of 194** shifted controls (50.0 %)
> Low traffic: 43 % vs 49 % (14 slicks) · Wind 3–10 m/s: 56 % vs 50 % (18 slicks, gate +25 pp)
>
> Earlier sanity check, 19 May 2024: **12 of 37** (32 %) vs **43 %** of 188 shifted controls
>
> Same scorer and same day’s AIS. The matcher did not separate detections from these controls.

Source line, small: Sentinel-1 detections via SkyTruth Cerulean; Danish Maritime
Authority AIS; 12 h look-back, ≥80 % of the slick explained. Paired gap: −0.5 pp (24 Jun,
32 slicks); −7.2 pp (19 May, 36 slicks). `docs/slick-leads.md`, `docs/slick-stratify.md`.

Notes (about 60 words):

> Here is the number. On a blind test day, 24 June, our track-along-slick score matched
> about half of the detections and half of the shifted controls. Neither low traffic nor moderate
> wind passed the gate we set beforehand. The detections have no verified oil or source
> labels. These rates describe our score.

## Slide 6: EU space data (15 s)

On slide:

> - **Copernicus Sentinel-1** radar: the slicks (detections by SkyTruth Cerulean)
> - **Copernicus Marine** surface currents: where oil from a passing ship would have
>   drifted before the image
> - Not space data: AIS from the Danish Maritime Authority, where ships were

Small line: "Contains AIS data from the Danish Maritime Authority, used under the
conditions for the use of Danish public data. Vessels shown as pseudonyms."

Notes (about 35 words):

> Sentinel-1 radar provides observations through cloud and at night. SkyTruth Cerulean
> supplies detections, Copernicus Marine supplies currents, Open-Meteo supplies weather
> forcing, and the Danish Maritime Authority archive supplies AIS tracks.

## Slide 7: Business and next steps (20 s)

On slide:

> **Proposed pilot:** A national pollution authority replays historical cases and checks
> whether the analysis changes which leads analysts escalate or send for corroboration.
> Purchasing interest and inspection savings are unmeasured.
>
> Compare our candidates with published Cerulean candidates where available. Measuring
> attribution accuracy requires verified source labels. Testing Cerulean against shifted
> controls requires access to rerun its matcher.

## Slide 8: Same method, other leads (10 s)

On slide:

> Other ways to show uncertainty in satellite evidence
> - Oil drift, Kerch Strait 2024: error circle fitted on real buoys
> - Land change, Turów border 2021-2024: area as a range, not one number

Notes (about 25 words):

> Kerch uses drift uncertainty. Turów shows how a change estimate varies with the
> threshold. Second Look uses shifted controls for slick matching.

## Demo video, 90 s (backup, unlisted)

Open the checked-in app in a fresh browser profile so the case starts without a saved
decision. Use the historical replay for **24 June 2024**.

| Time | On screen | Voice-over |
|---|---|---|
| 0–20 s | Default case 3225184, 100% coverage | “Our best eligible AIS track covers the entire detected line after drift modelling.” |
| 20–45 s | Case score strip, four of six controls at or above 80% | “Four of six shifted controls also clear the threshold. Each line is scored against its own best eligible track.” |
| 45–65 s | Day-wide counts, 16 of 33 and 97 of 194 | “Across the held-out day, about half the satellite detections and half the shifted controls matched.” |
| 65–88 s | Click **Request corroboration** and show the saved local decision | “With a track-only lead, request independent evidence. This click saves the review decision locally.” |

End card (2 s, inside the 90 s): "Second Look · Copernicus Sentinel-1, Copernicus Marine,
Danish Maritime Authority AIS · slick detections: SkyTruth Cerulean".
