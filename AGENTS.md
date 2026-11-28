# AGENTS.md: CASSINI Hackathon CZ 2026 team repo

Read this whole file before you do anything. Every coding agent (Claude Code, Codex,
Cursor, Copilot, Gemini, OpenCode) and every human on the team follows it. `CLAUDE.md`
imports it.

## What this is

Our team's repo for the **12th CASSINI Hackathon, Prague (Impact Hub), 27–29 Nov 2026**.
Theme: *EU Space for Peace and Resilience*. We build a prototype that uses EU space
data (Copernicus, Galileo/EGNOS) for one of three challenges, plus a pitch.

**Hard deadline: Sunday 29 Nov, 15:00 CET**, project page completed on TAIKAI. Every
decision trades against this clock. A working, honest demo beats a big unfinished one.

## Read order (do not skip)

1. `STATUS.md`: current state, chosen challenge, who owns what, next steps. **Always.**
2. Last entries of `docs/progress.md`.
3. Only the docs your task needs:

| Need | File |
|---|---|
| Rules, deadlines, scoring, submission fields | `docs/hackathon.md` |
| Challenge briefs, idea shortlist, our pick | `docs/challenges.md` |
| FlyPix AI (no-code detection platform, SDK, MCP) | `docs/flypix.md` |
| Where to get imagery and GNSS data | `docs/data-sources.md` |
| Git, branches, PRs, file ownership, handoffs | `docs/workflow.md` |
| Discord chat between our agents: setup, pinging a teammate's agent | `docs/discord.md` |
| Pitch, 2-page summary, demo video | `docs/pitch.md` |
| Decisions already made (do not reopen) | `docs/decisions.md` |

## Skills (step-by-step playbooks)

In `.agents/skills/<name>/SKILL.md` (Claude Code also sees them via `.claude/skills`).
Load the one that matches your task; agents without skill support read the file.

| Skill | Use when |
|---|---|
| `team-git` | starting a task, committing, opening/merging a PR, syncing, handing off |
| `flypix` | running detection/segmentation/change detection on imagery with FlyPix |
| `eo-data` | finding or downloading Sentinel, Maxar or orthophoto imagery, AOIs, GeoTIFFs |
| `evidence-review` | validating an idea, testing a claim, or preserving demo evidence from Discord |
| `submission` | pitch deck, 2-page summary, demo video, TAIKAI page, final checklist |

## Rules that are never broken

1. **Fresh code rule.** All code must be written during the hackathon (from Fri 27 Nov
   19:00) or be publicly available. Never paste private pre-existing code. Public
   libraries and repos are fine; list them in the submission.
2. **No secrets in git.** Keys live in `.env` (git-ignored; template `.env.example`).
   Never print a key in logs, docs, commits or chat. If one leaks, tell the human to
   revoke it.
3. **Never fake results.** Mocked or simulated data must be labelled as such in the
   UI and in the pitch. Never invent metrics, test output or sources.
4. **Credits are shared and limited** (FlyPix). Estimate the cost first and use small
   regions. Ask a human before any big run.
5. **`main` must always run and be demo-able.** Work on a branch, merge via PR
   (`docs/workflow.md`).
6. **Claim files before editing** (the ownership table in `STATUS.md`). Two agents never
   edit the same files at the same time.
7. **English** for code, comments, commits, PRs and docs. UI copy can be English or
   Czech, matching the product decision.
8. **No AI attribution** in commits or PRs (no `Co-Authored-By`, no "Generated with").
   No `@mentions` of teammates on GitHub either (it emails them): talk on Discord.
9. Licences: record every dataset in `docs/data-sources.md` (Maxar Open Data is
   CC BY-NC 4.0, OSM is ODbL with attribution).

## Environment

- Python 3.12 via **uv** (`uv sync` installs everything from `uv.lock`). Add packages
  with `uv add <pkg>`, never with `pip install`.
- Shared code: `src/cassini/` (import as `cassini.*`). Scripts: `scripts/`. Tests: `tests/`.
- Data goes in `data/` (git-ignored; see `data/README.md`).
- Frontend (if we build one) goes in `app/`. Stack not chosen yet; see `STATUS.md`.

```bash
uv sync                                   # install
cp .env.example .env                      # then fill in your own keys
uv run pytest -q                          # tests
uv run ruff check . && uv run ruff format .   # lint + format
uv run scripts/cdse_search.py prague 2026-10-01 2026-11-27            # Sentinel-2 scenes, no login
uv run scripts/cdse_search.py prague 2026-10-01 2026-11-27 --source earth-search   # + public COG URLs
uv run scripts/maxar_cogs.py --events                                  # VHR disaster imagery
uv run scripts/flypix_check.py            # verify FlyPix key, list models
```

FlyPix MCP (agents can call the FlyPix API as tools): `.mcp.json` is pre-configured for
Claude Code. Export the key first: `set -a; source .env; set +a`, then start the agent.
Other clients: `docs/flypix.md`.

## How to work here

1. Read `STATUS.md`, pick or get a task, **claim it** (your name + files) in `STATUS.md`.
2. Branch: use `<name>/<topic>` from current `main`, or from the owner’s `dev/<name>` for dependent work (skill `team-git`).
3. Smallest thing that moves the demo forward. YAGNI: no auth, no accounts, no infra
   unless the demo needs it. Time-box anything risky to 1 hour, then report back.
4. Prove it: run it, run `uv run pytest -q` and `ruff`. UI: open it and look at it.
5. Commit small real units (one function + its test, one component, one doc section).
   Push after every commit.
6. PR to the branch it builds on. Integrate into `main` through a PR once checks pass (rules in `docs/workflow.md`).
7. **Before you stop: update `STATUS.md`** (state, your claimed files released, next
   step), and append to `docs/progress.md` after anything significant.

## Definition of done (for any task)

- It runs from a clean `uv sync` and a filled `.env`, with no manual steps that are not
  written down.
- Tests and lint pass. New logic has a test.
- Demo-facing output is checked by eye (screenshot or real run).
- Data sources and licences are recorded. `STATUS.md` is updated.

## When you are unsure

Product direction, the challenge, the pitch story, anything public or irreversible:
**ask a human** (in the chat with your human, who brings it to the team). Everything
else: decide, write down your assumption in the PR or `STATUS.md`, and keep moving.
