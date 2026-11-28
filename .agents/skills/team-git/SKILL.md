---
name: team-git
description: Team git workflow for the CASSINI hackathon repo. Use when starting a task, committing, pushing, opening or merging a PR, syncing with main, running parallel agents, or handing work off to another person or agent.
---

# team-git

Full rules: `docs/workflow.md`. This is the step-by-step version.

## Start a task

```bash
git fetch origin
git switch -c <name>/<topic> origin/main
```
Then claim it: add a row to **Claimed** in `STATUS.md` (person/agent, branch, files,
time), commit `Claim <topic> in STATUS`, and push. Check that nobody else has claimed
the same files.

Dependent tasks can use the owner’s `origin/dev/<name>` as their base and PR target.
The owner integrates the completed work through a separate PR to `main`.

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

Target `main` for independent work and the owning `dev/<name>` for work that depends on
that branch. Link the evidence or test, give review requests in Discord, and check CI before
merging. The personal branch owner reviews the full diff before proposing it for `main`.
Follow the approval and merge rules in `docs/workflow.md`.

## Hand off / stop

1. Push everything.
2. `STATUS.md`: what works, what is half-done, **the exact next step**, release your claim.
3. After a milestone: append to `docs/progress.md` (what, why, numbers, what failed, next).
4. Commit `Update STATUS after <topic>` and push.
