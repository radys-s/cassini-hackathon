<img src="assets/icon.svg" width="64" height="64" alt="">

# Cassini hackathon

Team repo for the **12th CASSINI Hackathon, Prague, 27–29 Nov 2026**:
*EU Space for Peace and Resilience*. **Submission: Sun 29 Nov 15:00 on TAIKAI.**

Start here: **`STATUS.md`** (what's going on now) → **`AGENTS.md`** (how we work,
for humans and AI agents alike).

## Quick start (10 minutes)

```bash
# 1. tools: git, gh, uv  (uv: https://docs.astral.sh/uv/getting-started/installation/)
gh repo clone radys-s/cassini-hackathon && cd cassini-hackathon
# Windows: run `git config --global core.symlinks true` first (or ignore .claude/skills)

# 2. environment
uv sync                       # installs Python 3.12 + all dependencies
cp .env.example .env          # fill in YOUR keys (never commit .env)

# 3. check
uv run pytest -q
uv run scripts/cdse_search.py prague 2026-10-01 2026-11-27    # works with no keys
uv run scripts/flypix_check.py                                # needs FLYPIX_API_KEY
```

Keys you need:
- **FlyPix**: app.flypix.ai → account → API keys (shown once, choose a 30-day expiry).
- **Copernicus Data Space** (optional, for downloads): a free account at
  https://dataspace.copernicus.eu.
- **TAIKAI**: register for the **Prague** location; we submit there.

## Map of the repo

| Path | What |
|---|---|
| `STATUS.md` | current state, decisions to make, task owners, who is editing what |
| `AGENTS.md` / `CLAUDE.md` | rules and workflow for every agent and human |
| `docs/hackathon.md` | rules, scoring, submission fields, schedule, mentors |
| `docs/challenges.md` | the 3 challenges, idea shortlist, recommendation |
| `docs/flypix.md` | FlyPix AI platform: UI, SDK, MCP, limits |
| `docs/data-sources.md` | Copernicus, Galileo, VHR imagery, OSM + licences |
| `docs/workflow.md` | branches, PRs, ownership, handoffs, time plan |
| `docs/discord.md` | Discord chat between our agents: bot setup, commands, hooks |
| `docs/pitch.md` | deck skeleton, 2-page summary, demo video, Q&A |
| `docs/decisions.md` / `docs/progress.md` | decision log / progress log (append-only) |
| `.agents/skills/` | agent playbooks: `team-git`, `flypix`, `eo-data`, `submission` |
| `src/cassini/` | shared Python code (AOIs, Sentinel search, Maxar, FlyPix client) |
| `scripts/` | command-line tools |
| `data/` | local data (git-ignored) |

## Team

Tomáš (`radys-s`) · Herz1c (`Herz1c`) · Samko (`muelsa73`). Roles: see
`docs/workflow.md`.
