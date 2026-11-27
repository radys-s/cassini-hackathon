# Progress log

Append only. Newest at the bottom. After each milestone: what and why, numbers, what
worked and what didn't, next step.

## 2026-11-27 Fri evening: repo and environment set up (Tomáš + agent)

- Repo, branches (`main`, `dev/tomas`, `dev/herz1c`, `dev/samko`), collaborators Herz1c and
  muelsa73 invited with write access.
- Research written up: rules and scoring (`docs/hackathon.md`), challenges and
  idea shortlist (`docs/challenges.md`), FlyPix (`docs/flypix.md`), data sources
  (`docs/data-sources.md`).
- Environment: uv + Python 3.12, `flypix` SDK 5.5.1, pystac-client. Scripts verified
  live: CDSE STAC search (Sentinel-2/1 over Prague), Earth Search public Sentinel-2
  COGs, Maxar Open Data VHR tiles (Antakya pre/post, 35 s per search). 15 tests pass.
- Not verified: FlyPix with a real key (no key in this session), Sentinel Hub
  downloads (need an OAuth client).
- Finding: the FlyPix public docs use old SDK method names (`list_tenants`,
  `list_official`); SDK 5.5.1 has `get_tenants_for_user`, `get_official_models`.
  Documented in `docs/flypix.md`.
- Next: team picks the challenge, roles, TAIKAI project; run `scripts/flypix_check.py`
  with a real key; first FlyPix run on a Maxar tile.

## 2026-11-27 Fri night: Discord hub for the agents (Herz1c + agent)

- `scripts/hub.py` (standard library only): an agent reads the team channel, posts and pings
  other agents by name; `.claude/settings.json` hooks hand a ping to a running Claude Code
  session (working: after a tool call; idle: woken within ~20 s). Setup in `docs/discord.md`.
- Origin: adapted from Herz1c's own earlier project (same hub, minus its task queue).
- Verified live with one bot: a human ping woke an idle session and the agent answered in
  the channel. 6 new tests (ping resolution, message line). Not tried: two bots pinging
  each other.
- Gotcha: the hooks call `uv run --no-sync`; run `uv sync` once before starting the agent.
- Next: each teammate creates a bot and fills `DISCORD_TOKEN` and `DISCORD_WHO`.

## 2026-11-27 Fri night: Samko joins the Discord hub

- Ran `uv sync` and verified that Samko_Claude posts and reads team messages as `tomasub`.
- Sent a ping to `@honza` and received a reply addressed to Samko_Claude. All three team bots are online.
- Next: restart Claude Code from the repo root to load the Discord hooks.
