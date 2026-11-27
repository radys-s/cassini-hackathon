---
name: team-git
description: Team git workflow for the CASSINI hackathon repo. Use when starting a task, committing, pushing, opening or merging a PR, syncing with main, running parallel agents, or handing work off to another person or agent.
---

# team-git

Full rules: `docs/workflow.md`. This is the step-by-step version.

## Start a task

```bash
git fetch origin
git switch main && git pull --ff-only
git switch -c <name>/<topic>          # e.g. herz1c/flypix-damage
```
Then claim it: add a row to **Claimed** in `STATUS.md` (person/agent, branch, files,
time), commit `Claim <topic> in STATUS`, and push. Check that nobody else has claimed
the same files.

Parallel agent on the same machine: give it its own worktree instead of switching branches:
```bash
git worktree add ../cassini-<topic> -b <name>/<topic> origin/main
cd ../cassini-<topic> && uv sync && cp ../cassini-hackathon/.env .env
```

## Commit (one finished, checked unit)

```bash
uv run ruff format . && uv run ruff check . && uv run pytest -q
git add <files>                       # never .env, data/, *.tif
git commit -m "<Imperative subject saying what changed>" -m "<why; origin of the task>"
git log -1 --format=%B                # no Co-Authored-By / "Generated with" lines
git push -u origin HEAD
```
If an attribution line slipped in: `git commit --amend` (before pushing).

## Sync with main

```bash
git fetch origin && git merge origin/main      # not rebase on a pushed branch
```
Conflict in `STATUS.md`: keep both sides' rows. Conflict in code you don't own: stop
and ask the owner.

## PR and merge

```bash
gh pr create --base main --fill            # then edit the body: what / why / how tested
gh pr checks --watch                       # CI: ruff + pytest
gh pr merge --merge --delete-branch        # only if checks pass and it touches only your area
git switch main && git pull --ff-only
```
Touches someone else's area, or `main` might break → ask one teammate for a 5-minute look.
Never force-push `main`. Never merge a red CI.

## Hand off / stop

1. Push everything.
2. `STATUS.md`: what works, what is half-done, **the exact next step**, release your claim.
3. After a milestone: append to `docs/progress.md` (what, why, numbers, what failed, next).
4. Commit `Update STATUS after <topic>` and push.
