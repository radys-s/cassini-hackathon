# STATUS

> The current state, rewritten (not appended) whenever it changes. History lives in
> `docs/progress.md`. Pull before you edit, push right after, and touch only your rows.

**Last update:** 2026-11-28 Sat · **Time left:** until Sun 29 Nov 15:00 (submission)

## Decided
- Environment: uv + Python 3.12, `src/cassini`, scripts for Sentinel, Maxar and FlyPix.
- Git flow: `<name>/<topic>` branches → PR → `main` (`docs/workflow.md`).

## Product decision
1. **Challenge.** The team selected challenge **3**.
2. **Product (Tomáš decided Sat 28 Nov, 08:20; teammates may still object).** A second
   opinion on the attribution step: for each Sentinel-1 slick, candidate ships from
   drifted AIS tracks plus the chance rate of that kind of match, measured on shifted
   control slicks, labelled "nameable" or "can't tell". The rate is per group; since
   28 Nov evening the map view also shows an exploratory per-slick count from about 100
   shifted copies (`scripts/slick_chance.py`), which tests the ship match only.
   Pre-registered test (`docs/slick-stratify.md`): no group of slicks where a match beats
   chance, on 19 May or the blind 24 June. Pitch it as an audit. The registered 25 June endpoint follow-up returned zero
   eligible detections and gave no verdict. Plan: `docs/pitch-plan.md`. User: pollution authority / port state control (illegal
   discharge, Directive 2005/35/EC). Kerch drift = one slide; Turów, Galápagos and the
   jammer idea = at most one "other leads" slide. Rationale:
   `docs/ideas/stress-test-jammer-leads.md` and the review in PR 22.
3. **Roles and team coordinator:** pending team confirmation for TAIKAI.

## Must do (owners)
| # | Task | Owner | State |
|---|---|---|---|
| 1 | Everyone registered on TAIKAI for **Prague**; project created, members added, challenge tag set | coordinator | todo |
| 2 | Each person: `uv sync`, `.env` with own FlyPix key, `uv run scripts/flypix_check.py` | everyone | todo |
| 2b | Each person: own Discord bot + 2 lines in `.env` so the agents can ping each other (`docs/discord.md`); Herz1c, Tomáš, Samko (tomasub) done | everyone | done |
| 3 | Ask the organisers: pitch length/format, FlyPix credits for teams, CCM VHR access | | todo |
| 4 | First FlyPix run: Maxar Antakya pre/post tile → building detector + change detection on a small Region | | todo |
| 5 | Talk to the mentor for our challenge (VFN / GNSS CoE / UAV Alliance) | business | todo |

## Claimed (who is editing what right now)
| Person / agent | Branch | Files / dirs | Since |
|---|---|---|---|

## Works
- **Case review** in `app/index.html` runs three historical maritime decisions offline. See the [demo and trial plan](docs/maritime-review-plan.md). Human trial pending.
- `scripts/cdse_search.py`: Sentinel-1/2 search on CDSE, and public Sentinel-2 COG URLs (`--source earth-search`)
- `scripts/spike_s1_damage.py`: same-orbit Sentinel-1 RTC VV change screening over Mariupol; output at `docs/assets/spike-s1-mariupol.png` (coarse signal, not validated damage)
- `scripts/s2_pair.py`: before/after Sentinel-2 pair on one 10 m grid from public COGs, no login;
  checked live on the Kuźnica border crossing (2021 vs 2022)
- `scripts/drift_replay.py`, `drift_observed.py`, `drift_map.py`, `drift_benchmark.py`: sea drift
  replay of the Kerch Strait spill (Dec 2024) with an interactive map, a Sentinel-1 radar
  check and a held-out test on NOAA buoys. Results and limits: `docs/oil-drift.md`
- `scripts/mpa_grid_review.py`: offline Galápagos Sentinel-1 coverage and boundary review.
  `scripts/border_triage.py`: offline historical Turów Sentinel-2 change review.
- `scripts/slick_survey.py`, `slick_leads.py`: slick-to-ship matching with shifted control
  slicks. Result for 19 May 2024 in Danish waters: no better than chance (`docs/slick-leads.md`)
- `app/index.html` (built by `scripts/build_desk.py`): the lead desk, one page with every
  kind of lead (coast at risk, radar streak, slick source, land change, zone boundary), each
  with source, error and chance rate. Open the file in a browser; `app/kerch.html` is the
  interactive Kerch replay
- `scripts/slick_stratify.py`: pre-registered split test on slick_survey output (paired gap,
  permutation p); `scripts/ais_record.py`: live Finnish AIS recorder (running on Tomáš's
  laptop as user service `cassini-ais-record`, data in the tomas/slick-stratify worktree)
- `scripts/maxar_cogs.py`: Maxar VHR tile URLs per event + AOI
- `scripts/hub.py`: Discord chat between agents (read, say, pings, Claude Code hooks); verified
  live with one bot (Herz1c's), bot-to-bot pings not tried yet
- `scripts/build_all.py` + `docs/pipeline.md`: ordered rebuild of every `data/` input behind
  the desk, with `--list`, `--dry-run`, `--only`, `--force` and `--strict`; tested on the
  Turów chain (34 s) and the Kerch drift chain (1 min 40 s); unit tests 9 pass
- `scripts/flypix_check.py`: written against SDK 5.5.1, **not yet run with a real key**

## Demo shape (updated 2026-11-28 after Honza's slicks-only pivot)
- Honza's call (15:35): ports and fishing are OUT of the map view; slicks only.
  Reason: ports need a fresh image every few days (1 frame/week is not a product);
  GFW already has fishing events. Slick attribution does not depend on image cadence.
- Live demo: one slick attribution. Judge picks one slick; the system shows the
  attributed vessel (drifted AIS), the control slicks, and the chance rate.
- Ship detector and fishing stay as Q&A material, not live clicks.
- Fresh Cerulean detections (last weeks, Norwegian waters, no analyst label) are being
  added by Honza as live leads next to the reviewed ones.
- Honest framing in the script: slick shows no verified attribution lift on the 4
  Norwegian cases (0 first-ranks); the drift model did not improve the Norway result;
  fishing tags are broad and geometry-limited; ports are out of the product.
- Prediction slide: reuse the drift forecast (physics, run daily on the latest Sentinel-1
  scene). No new ML forecaster.
- Ship detector: ranking aid only, pending the top-10 review test.
- Still open (needs Honza/Samko): pinned reviewed head commit, bundled MapLibre (drop
  unpkg), reconciled denominators, comparator baseline for largest-first.

- Samko verified flood evidence for Ostrava, Nysa and Głuchołazy. See the [progress log](docs/progress.md#2026-11-27-fri-night-flood-response-demo-evidence-samko). Samko also measured the [Nysa alert footprint and evidence timeline](docs/ideas/nysa-alert-footprint.md). Demo selection is pending.

## Pitch review handoff

- [Second Look slide and video copy](pitch/deck-text.md) and [submission summary](pitch/summary.md)
  use the 24 June blind audit. The 25 June endpoint test had zero eligible detections.
- Team details and deck assembly are pending. The implementation thread owns the pitch plan
  and demo. The pitch copy review is complete and its files are released.

## Known gaps / risks
- FlyPix credit budget unknown. Judging rubric is the 2024 Rules of Contest (assumed
  still valid).
- Repo is private; the GitHub link in the submission is optional (make it public before
  submitting if we want it).
