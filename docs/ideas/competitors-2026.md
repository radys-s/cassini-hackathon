# Other teams this weekend, and what they tell us

Read Sat 28 Nov ~14:00 from the public TAIKAI project list of this hackathon (147
projects, all locations; filter "finalists" as opened by Tomáš). Read-only. Projects are
still drafts, so this is a snapshot.

## Our local rival in challenge 3: SpaceFlow (Czech Republic, 6 members)

> "Satellites spot illegal dumps and unauthorised buildings, so inspectors don't have to
> search."

Sentinel-2 and Sentinel-1 change detection, put in context with open land-use and
protected-area data. A change with no legitimate explanation becomes an alert, ranked by
risk; inspectors get "a short list of places worth visiting" and a field app. VHR from
Copernicus Contributing Missions to confirm, Galileo for field positioning.

This is the same shape as our earlier Turów/BorderLens idea, pitched with a positive
action. Against it, a pitch whose headline is "the match is no better than a guess" loses
on "value for users" unless it also gives the inspector something to do.

Other Czech-tagged teams have empty pages so far: Beyond Space (C3, 6 members), Pipeline
Overwatch ("monitor illicit infrastructures" for pipeline companies), Kordon (VFN hospital
challenge), CTUR, D.A.M.S, Decyde, ReadyMap, Cyber4fun (C1).

## Strongest challenge-3 pages elsewhere

| Team | Line | What it does well |
|---|---|---|
| DriftWatch (LT) | "Smugglers get GPS coordinates when the cargo lands. Police get a guess. DriftWatch gives police the head start." | Concrete crime with numbers (635 balloon cargoes intercepted in 2025; 42 balloons on 27-28 Jan 2026). "It does not detect balloons; radar already does that." A drift model used for a positive action: where crews should go. |
| KAIKU (FI) | "Predicting threats to the Baltic Sea, from space" | Opens with a real incident (Eagle S anchor drag, Christmas 2024). |
| Maris (BG) | AIS vs radar mismatch, AIS gaps, loitering near cables, explainable risk score | Exactly the "dark vessel" pitch; no measured error rate. |
| DanubeGuard (RO?) | Early-warning map for border police on the Danube | Simple, one user, "where to look first". |
| VeriSpace | Tamper-proof evidence engine (OSNMA + Sentinel diffs) | Long, detailed page (12k characters). |

Pattern across the best pages: a real incident in the first lines, one user, a "we do
not detect, we tell crews where to go" layer, and a positive action. None of them shows a
measured false-match rate. That is still ours alone, and it is our answer to Maris-type
risk scores.

## What we need, reverse-engineered

1. **A positive action, not only "a guess".** Our data supports a two-lane rule:
   - **Caught in the act**: a ship within 1 km of the slick head in the same image, moving
     along it. This is EMSA's own strongest evidence. In our data it is rare (3 of 70
     slicks) and points the right way on both days, but it is not proven. Action:
     inspect at next port, request the aircraft now.
   - **Track match only**: as likely on fake slicks (both days, blind test). Action: do
     not board on this alone; ask for an aircraft or the next satellite pass.
   This makes Second Look a router for inspection hours, like SpaceFlow's short list.
2. **A real incident on slide 2.** One documented illegal discharge in the Baltic or North
   Sea that was detected by satellite and led to (or failed to lead to) a fine. TO FIND,
   sourced; never invented.
3. **The measured false-match rate as the differentiator** against Maris-type risk scores
   and SpaceFlow-type alerts: "every alert says how often it would appear by chance".
4. **TAIKAI challenge tag.** Our card shows "Draft" and **no challenge category**. Set
   Challenge #3 before submitting (TAIKAI field, human or the main thread).
