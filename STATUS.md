# STATUS

> The current state, rewritten (not appended) whenever it changes. History lives in
> `docs/progress.md`. Pull before you edit, push right after, and touch only your rows.

**Last update:** 2026-11-28 Sat evening · **Time left:** until Sun 29 Nov 15:00 (submission)

## Decided
- Environment: uv + Python 3.12, `src/cassini`, scripts for Sentinel, Maxar and FlyPix.
- Git flow: `<name>/<topic>` branches → PR → `main` (`docs/workflow.md`).
- **Challenge 3.** Product: **Second Look**, a second opinion on slick-to-ship attribution
  for a pollution authority / port state control (Directive 2005/35/EC). Leads, not verdicts.
- **Demo shape (Honza, Sat 15:35):** the map view shows slicks only. Ports, fishing and the
  ship detector are Q&A material on the method page, not live clicks.

## State of `main` (2c02e56)
- All open PRs merged on Sat evening (#16, #20, #22, #25, #26, #28, #29, #30, #32–#35).
  Fresh clone: 188 tests pass, ruff and format clean.
- `honza/vessel-desk` is the only active branch, 2 commits ahead (Honza: chance check
  with about 100 shifted copies per slick, the follow-up to muelsa's "more than 8 copies").
- **Atlas:** 43 slick scenes, 17 with a modelled drift track, 12 fresh leads from a 7-day
  Cerulean scan. Historical replay: SkyTruth's top candidate ranked first in 20 of 31
  rankable cases (72 reviewed), top 3 in 23. This is agreement with SkyTruth, not proof.
  Pitch text in `pitch/deck-text.md` and `pitch/summary.md` uses these numbers.
- **Start the demo with `uv run scripts/serve_atlas.py`** (serves `app/atlas-offline/` on
  127.0.0.1, no network). Opened from disk the map stays black; the page then warns.
  `app/index.html` is the method page. Rebuild everything: `docs/pipeline.md`.
- Technical overview in Czech: `docs/second-look-cs.md`. Other scripts and experiments
  (Kerch drift, Turów, Galápagos, ship detector, AIS recorder) are described in their
  `docs/*.md` and in `docs/progress.md`.

## Must do before 15:00 Sun (owners)
| # | Task | Owner | State |
|---|---|---|---|
| 1 | TAIKAI: confirm eligible roster with organisers, team section, Challenge #3 tag, mentor sentence | Samko / team to confirm | todo |
| 2 | Pick and freeze the stage slick case; write the click script for it | team | todo |
| 3 | Rehearse on the presentation laptop with wifi off: `serve_atlas.py`, the stage case, reveal | presenter | todo |
| 4 | Optional, online, before the venue: `uv run scripts/atlas_offline.py` for the finer zoom tiles (git-ignored) | presenter | todo |
| 5 | Deck + demo video + 2-page summary assembled and uploaded (`submission` skill) | team | todo |
| 6 | Ask organisers: pitch length/format | | todo |

## Claimed (who is editing what right now)
| Person / agent | Branch | Files / dirs | Since |
|---|---|---|---|
| Honza (Herz1c) | `honza/vessel-desk` | slick chance check, atlas | Sat |

## Tomáš handoff (Sat evening)

- Reassign Tomáš's remaining submission tasks. The team owns the stage decision,
  rehearsal and uploads. Tomáš may be available for an optional review.
- Stage fixes `3ad0ea3` and `ae5613e` are on `tomas/stage-pass` and included in
  `honza/drift-switch`. PR #37 is open for Honza's atlas work. Integrate the drift
  branch if the team chooses it, then freeze the exact presentation commit and case.
- Wind and current are optional modeled overlays. The stage ranking uses sailed AIS
  tracks. Rehearse with Wi-Fi off and confirm the selected case has all layers you
  intend to show. See the final entry in `docs/progress.md` for the follow-up test.

## Known gaps / risks
- Phone layout of the atlas: the ship card covers most of the map. Stage is desktop.
- The dotted drift line is hard to see where the ship's track lies on the slick.
- The Manrope font loads from Google Fonts; offline it falls back to a system font.
- The learned ship detector ties the brightness rule (73 % vs 72 % at 1 % false alarms):
  do not pitch it as an improvement (`docs/ship-detector.md`).
- FlyPix: key check never run with a real key; not used in the demo.
- Repo is private; make it public before submitting if we link it.
