# Claim audit: what we know, what we only think

Written Sat 28 Nov morning in a separate review thread at Tomáš's request. It goes through
every agent opinion that shapes the submission: in the repo, on the open branches
(`honza/storyline`, `tomas/jammer-stress-test`, `tomas/idea-vote`) and in the review thread
itself. Each line is sorted as a fact, a measurement with limits, a claim or a wrong
statement. The aim is that nothing goes on stage that a juror can break with one question.

Labels:

- **FACT**: checked against a primary source or reproduced from a script in this repo.
- **MEASURED**: our own number, real, but with limits that must be said with it.
- **CLAIM**: an opinion or hypothesis nobody has checked. Do not state it as fact.
- **WRONG**: false or overstated as written. Fix it before it is used.

## 1. The five corrections that matter most

1. **"An innocent ship" is not something we showed** (from the review thread's own pitch
   line). We do not know any slick's real source, and none of the 37 detections has a human
   label, so some may not even be oil. What we showed: the match appears just as often on
   shifted controls, so **the name it gives carries no information**. Say "would name a ship
   for a third of slicks, and the same match appears at 43 % of shifted control slicks."
   Do not say "innocent". (Superseded on stage by the held-out 24 June numbers in PR #25.)
2. **A chance rate for one slick is too noisy with the controls we have.** Each slick has at
   most 8 shifted controls (36 slicks have any). Example: 2 of 5 controls matching gives a
   95 % Wilson interval of about 12-77 %. That is not a number to show an inspector. The
   "per-slick chance rate" in the proposed product needs about 100 or more controls per
   slick (more shifts, rotations, other hours of the same day) before it can be claimed.
3. **The proposed stratification test can find a false winner.** 37 slicks split by
   length, age and traffic density give groups of about 6-18 slicks. With several groups
   one of them will "beat its controls" by luck. Pre-register **one** split with a physical
   reason (for example slick length over 10 km, where geometry should carry more
   information), write the pass criterion in the repo before the run, and add more days of
   data if there is time (Cerulean + Danish AIS, about 0.9 GB per day).
4. **"Speed does not matter, inspection is at port" is too strong** (review thread). In the
   EU chain, CleanSeaNet alerts arrive within 20-30 minutes so that a surveillance aircraft
   or patrol can verify the slick and catch the polluter while it is still there. Port
   inspection is one step, not the whole workflow. Our place is the attribution step,
   where we can defend that hours do not matter. Do not claim the whole chain is slow.
5. **"Every lead carries a chance rate" is false for our own prototype** (STATUS, storyline,
   first TAIKAI draft). Only slick-to-ship has one. The lead desk itself is honest: its
   land, radar and coast leads say "Not measured" (`scripts/build_desk.py`). The words
   around it must match the desk.

## 2. Product and story

| Claim | Source | Label | What is true / what to do |
|---|---|---|---|
| CleanSeaNet and Cerulean give no confidence per lead | summary draft, first TAIKAI text | WRONG | CleanSeaNet labels Class A (high) / B (low) confidence; Cerulean scores each vessel association and says it is not proof ([methods](https://skytruth.org/cerulean-methods/)). Ours is a rate measured against controls. Already narrowed on TAIKAI. |
| Our contribution is calibration against a null | storyline, review thread | MEASURED | True for slick-to-ship only, on one day, one region. Say so. |
| "Leads, not verdicts" is the product | storyline (PR 22) | CLAIM | It is a principle. A jury wants one user and one decision. Hero workflow: slick attribution. |
| Users: border, customs, coastal and environmental-crime units | storyline, summary | CLAIM | No unit has been asked. Not one conversation is recorded. Needs a mentor quote before the pitch. |
| Second buyer: shipowners and P&I insurers defending against false accusations | review thread | CLAIM | Plausible, unchecked. Ask a mentor; drop it if nobody confirms. |
| Per-seat or per-case pricing | storyline, summary | CLAIM | Already labelled a hypothesis. Keep it labelled. |
| Turów is a challenge-3 (crime) case | storyline, desk | WRONG framing | A licensed mine. It shows the change-review method, not suspicious activity. Present it as "same method", or cut. |
| Kerch fits challenge 3 | storyline | CLAIM, weak | An accidental spill in Russian-controlled waters. `oil-drift.md` itself calls it adjacent. Use it only to show the drift error bar. |
| Illegal ship discharge is an EU offence | review thread | FACT | Directive 2005/35/EC on ship-source pollution (amended since; cite the current consolidated text). |
| Challenge 3 beats crisis response on the buyer question | stress test | CLAIM, well argued | Copernicus EMS rapid mapping is free to the state (fact). "No buyer at all" is too strong: parametric insurers pay (stress test says this). |
| Disaster triage has won CASSINI before (NumantIA) | stress test | FACT | EUSPA winners page, 8th edition. |

## 3. Results

| Claim | Source | Label | What is true / what to do |
|---|---|---|---|
| 12 of 37 real slicks match strongly at 12 h, controls 43 % of 188 | `slick-leads.md` | MEASURED | Reproducible with checksums. Per slick it is 33 % vs 41 % (36 slicks). One day, calm current (≤0.1 m/s), one score. |
| Drift does not beat raw tracks | `slick-leads.md` | MEASURED | Partly by construction: the no-drift baseline uses the same tolerance that grows with age. Do not say "drift is useless", say "not tested in strong currents". |
| All 8 Kerch variants put oil from Veselovka to Anapa on 16-17 Dec | `oil-drift.md`, storyline | MEASURED | Variants are not independent and not probabilities. The model was corrected four times while the outcome was visible. Use "replay that agrees with history", never "predicted". |
| Model earlier than first sightings is expected | `oil-drift.md` | CLAIM, reasonable | True that a sighting comes after arrival. It also means the timing cannot fail, so it is weak evidence. The order of coastal segments is the real check. |
| The model gives 85-102°, the streak heads 87°, "without seeing the image" | storyline | MEASURED, overstated | The leak position (western end of the streak) and the window were taken from the image. Only the direction was not fitted. The 180° ambiguity is real. Say "direction agrees, given the source end". |
| 95 % circle holds the real buoy in 88-100 % of held-out cases | `oil-drift.md`, storyline | MEASURED | Held-out **dates**, not buoys; n = 15-25; one week off Iberia. Using 0.09 m/s in the Black Sea or the Baltic is an assumption. The storyline drops these caveats; put them back. |
| The model does not beat "stays put" on buoys | `oil-drift.md` | MEASURED | Keep it in the pitch Q&A. It is a strength. |
| Tobago blind case failed the criterion (2 of 8, 4 required) | `oil-drift.md` | MEASURED | Pre-registered, reported unchanged. The "right week" reading is after the fact and must be labelled that way. |
| Turów top patch 14.5 ha (10.6-20.0 ha across thresholds) | `border-triage.md` | MEASURED | Two dates, no labels, no chance rate. The input pair came from a teammate's run; re-run it from a clean clone before the demo. |
| 80 of 108 Galápagos cells straddle the boundary | `maritime-monitoring.md` | MEASURED | Fine as a resolution point. Outside the EU; at most one sentence. |
| Kerch ranking flips with the shoreline mask and wind cell | `kerch-forcing-review.md` | MEASURED | Good honesty point. Show the settings with any ranking. |

## 4. Ideas that were dropped or proposed

| Claim | Source | Label | What is true / what to do |
|---|---|---|---|
| Sentinel-1 can detect GNSS jammers | early jammer idea | WRONG | L-band jammers vs a C-band radar (5.405 GHz). The stress test corrected this. |
| No public source names a jamming ship | stress test | CLAIM | An absence claim, searched once. Say "we found none". |
| Jammer hunting is our strongest buyer story | stress test | CLAIM | Not run. AIS coverage outside Danish waters and an S1 pass inside a jamming window are unverified. The Venta Maersk night had no pass (36.5 h gap). Keep it as a "next" slide. |
| A live AIS + slick map is better than replays | Tomáš's idea, main thread | WRONG as a product | CleanSeaNet already alerts within 20-30 min with AIS ([EMSA](https://emsa.europa.eu/tags/download/6453/4322/23.html)). A live demo would fall back to a replay. A cheap live AIS recorder for a fresh blind case is still worth it. |
| Cerulean has near-real-time slicks | main thread | CLAIM | Announced in a March 2026 blog. Not checked as running. |
| Finland Digitraffic AIS needs Apify | main thread | WRONG | Digitraffic has its own open API, no scraper needed. Check terms. |
| Shortlist totals out of 35 | `challenge-3-shortlist.md` | CLAIM | Planning estimates with false precision. Do not quote them. |
| First customer: national border or customs unit | `border-triage.md` | CLAIM | Written as a "product decision" with no contact. |

## 5. Submission text

| Claim | Source | Label | What to do |
|---|---|---|---|
| Nothing is mocked | summary | FACT for the results | Keep. The replay alert in the demo must be labelled REPLAY. |
| All code written during the hackathon | summary | CLAIM, TO CHECK | Check `git log` for the scaffolding dates before submitting (Fri 27 Nov 19:00). |
| Danish AIS and Cerulean may be reused publicly | summary | CLAIM, TO CHECK | Terms not checked. Read both before a public repo or video. Vessels stay pseudonymous. |
| Galileo used | earlier drafts | WRONG if stated | Not used. Say "not used" or leave it out. |

## What this means for the hero case

The hero (slick attribution, "does this ship match beat chance?") survives this audit.
It survives only with three changes: no "innocent ship", many more controls per slick
before any per-slick number, and one pre-registered split instead of a search over groups.
The two open CLAIMs that decide the score are the user and the buyer. Only a conversation
can turn them into facts.

## 6. Post-blind-run audit (Sat morning, main thread `tomas/slick-stratify`)

Checked directly against `/tmp/cassini-stratify`, git history, systemd, and Cerulean JSON:

| Claim / finding | Status | Detail |
|---|---|---|
| Blind 24 June numbers (`16/33 = 48.5 %` vs `50.0 %` of `194`; paired `-0.5 pp`, `p = 0.54`; H1 `-5.7 pp`, H2 `+6.0 pp`, `p = 0.22`) | **MEASURED (exact)** | Reproduced by running `scripts/slick_stratify.py` on cached 19 May + 24 June surveys. |
| "Permutation p-value, clustered by Sentinel-1 scene" (`docs/slick-stratify.md`) | **WRONG (doc vs code)** | `scripts/slick_stratify.py` (`paired()`) swaps real vs control independently per slick and only prints the scene count (`2` or `3`) as a caveat. Fix doc wording. |
| `88 passed` in `pytest -q`, `ruff check .` clean, `cassini-ais-record` active, fresh-code git dates (`2026-11-27 20:08 +0100`) | **FACT** | Verified directly on `/tmp/cassini-stratify` and systemd user unit. |
| `ais_record.py` feeds a fresh blind test | **GAP** | Recorder writes `digitraffic-*.jsonl.gz`, but `cassini.slick` only reads Danish AIS zips (`read_ais()`). |
| Replay Cerulean's own candidate rankings against controls | **LIMITED** | `cerulean-*.json` has `source_type_1_ids` on 20/37 (19 May) and 19/33 (24 June) slicks, so we can cross-check our hits against Cerulean's list, but Cerulean's proprietary matcher cannot be run on shifted fake controls. |
| "Name carries no information" / "saves inspections" / leading with 19 May | **WRONG / STALE** | A null result does not prove zero information (say "could not show it beats chance"); inspection savings are unmeasured (frame as "escalate vs. request corroboration"); lead with blind 24 June. |
