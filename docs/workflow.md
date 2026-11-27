# How we work: git, ownership, handoffs

Built for a 40-hour sprint with 3+ people, each running one or more AI agents in parallel.

## Team

| Person | GitHub | Personal branch | Role (fill in on Friday) |
|---|---|---|---|
| Tomáš | `radys-s` | `dev/tomas` | lead / orchestration |
| Herz1c | `Herz1c` | `dev/herz1c` | |
| Samko | `muelsa73` | `dev/samko` | |

All have write access. Rules require **at least one business and one technical
profile**, and "Quality of the team" is a third of the score, so write real roles here.

## Branches

```
main                 always runs, always demo-able; only via PR
dev/<name>           personal scratch branches (optional, long-lived): dev/tomas, dev/herz1c, dev/samko
<name>/<topic>       short-lived task branches, e.g. tomas/flypix-damage, samko/map-ui
```

- **Default flow:** branch `<name>/<topic>` from fresh `main` → commits → PR to `main`
  → merge → delete the branch. Aim for a PR every 1–3 hours. Short branches don't
  conflict.
- **Personal branch** (`dev/tomas`, `dev/herz1c`, `dev/samko`): a scratch space for when you don't
  want a PR per step. Sync it with `git merge origin/main` (never rebase a pushed branch).
  Why `dev/` and not just `tomas`: git cannot have a branch `tomas` next to
  `tomas/<topic>` (a ref name can't be both a file and a folder).
- **Parallel agents on one laptop:** one git worktree per agent so they never share a
  working directory:
  `git worktree add ../cassini-<topic> -b <name>/<topic> origin/main`.

## Ownership (avoid merge hell)

Ownership is by **directory**. The live table is in `STATUS.md` under "Claimed".

| Area | Path | Typical owner |
|---|---|---|
| EO pipeline, FlyPix, data processing | `src/cassini/`, `scripts/` | tech |
| App / UI | `app/` | tech/frontend |
| Pitch, summary, business model | `docs/pitch.md`, `pitch/` | business |
| Shared docs | `AGENTS.md`, `docs/*.md`, skills | whoever needs it; small PRs |

- Before editing outside your area, **claim** in `STATUS.md` (commit + push that line
  first) or ask in the team chat.
- `STATUS.md` is the one file everyone edits. Keep your edits to your own rows, pull
  right before you edit, and push right after.

## Commits

- One commit = one finished, checked unit (a function + its test, a component, a
  config change, a doc section). Several per task is normal. **Push after every commit.**
- Subject in the imperative and specific: `Add damage-to-road scoring with tests`, not
  `update` or `wip`. The body says **why**, and where the task came from.
- Not a commit on its own: typos, formatting-only churn, broken intermediate states.
  Fold them into the next real commit.
- Every commit leaves the repo working: `uv run pytest -q` and `uv run ruff check .` pass.
- No AI attribution lines (`Co-Authored-By: ...`, "Generated with ..."). Check with
  `git log -1 --format=%B` and amend before pushing if one slipped in.
- Never commit `.env`, keys, big rasters (`*.tif` is ignored) or `data/`.

## Pull requests

- **Never `@mention` teammates or request reviewers on GitHub** (PRs, commits, issues):
  GitHub emails them for every mention. Ask for reviews and give updates on Discord
  (`uv run scripts/hub.py say "@name ..."`, see `docs/discord.md`).

- Title = what changed. Body: what, why, **how you tested it**, screenshots for UI.
  The template in `.github/pull_request_template.md` fills itself in.
- **Merging:** the author may merge their own PR when the checks pass, it touches only
  their claimed area, and `main` still runs afterwards. Otherwise, one teammate takes a
  quick look (5 minutes, not a full review).
- Use **"Create a merge commit"** or **"Squash and merge"**, never force-push `main`.
- After a merge: `git switch main && git pull`. Tell the team in chat if it changes
  something they use.

## Handoff (between people, agents or sessions)

Before you stop or hand a task to another agent:
1. Push everything (even a branch that is not finished; say so in `STATUS.md`).
2. Update `STATUS.md`: what works, what is half-done, the exact next step, and release
   your claims.
3. After a milestone, append to `docs/progress.md`: what and why, numbers, what worked
   and what didn't, next step. **Append only.**

A fresh agent must be able to continue from `STATUS.md` + `docs/progress.md` alone.

## Time plan (Prague)

| When | Target |
|---|---|
| Fri by 22:00 | challenge + idea chosen (`docs/decisions.md`), roles, TAIKAI project created, data found |
| Sat 12:00 | end-to-end skeleton: data → FlyPix/processing → output on a map (ugly is fine) |
| Sat 18:00 | demo path works; talked to a mentor; business model drafted |
| Sat night | polish the demo; pitch deck v1; **record a backup demo video** |
| Sun 12:00 | **feature freeze.** Only fixes and the pitch after this |
| Sun 13:30 | TAIKAI page complete (summary, team, video, data used); rehearse the pitch |
| **Sun 15:00** | **submission deadline**: mark completed well before |
