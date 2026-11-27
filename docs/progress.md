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

## 2026-11-27 Fri night: Sentinel-1 Mariupol change screening

- CDSE's unauthenticated VV COG returned HTTP 403, so used Microsoft's public Planetary Computer STAC and its Sentinel-1 RTC collection instead. Read only the requested 5 × 5 km COG windows with Rasterio/WarpedVRT.
- Compared three VV scenes per period on relative orbit 94 (before: 2022-01-03, 2022-01-27, 2022-02-20; after: 2022-06-08, 2022-07-14, 2022-08-31) as median composites, then mapped `10 log10(after / before)` in dB.
- Visual finding: a distinct backscatter-change patch crosses the marked Azovstal location; change around the Mariupol drama theatre marker is mixed and speckled, with no clear isolated signal. At 10 m, this is only a coarse screening result: industrial activity, rubble, moisture, and geometry can all change radar return, so it does not establish war damage at either site.
- Added the rerunnable script `scripts/spike_s1_damage.py`, the labelled comparison image `docs/assets/spike-s1-mariupol.png`, and the scene IDs/licence in `docs/data-sources.md`.
- Next: decide whether this coarse regional signal is useful as context; use finer optical imagery or independent damage mapping for building-level claims.


## 2026-11-27 Fri night: Sentinel-1 Mariupol access spike (Tomáš)

- Queried CDSE STAC for a ~5 km central Mariupol box (37.57–37.62 E, 47.08–47.12 N).
  Catalogue search returned 11 Jan–Feb 2022 scenes; item metadata included both VV and VH,
  with pre-period relative orbits 43 (ascending) and 94 (descending). The Jun–Aug query
  returned 15 scenes, but a follow-up item-metadata request hit CDSE STAC HTTP 429 before
  matching post-period relative orbits could be confirmed.
- Tested the VV COG for the 2022-02-28 orbit-43 item with an unauthenticated 1 KB HTTP range
  request against the CDSE object endpoint. It returned HTTP 403. `.env` has no CDSE username
  and password configured. The catalogue is readable, but the imagery is not anonymously
  readable from this environment.
- Stopped before downloading, cropping, computing a log-ratio or making a figure. No damage
  signal was measured and no PNG was produced.
- Result: this free-data path cannot establish whether Sentinel-1 GRD log-ratio shows
  block-level conflict damage here. Next step if the team wants the experiment: configure a
  CDSE account in the local `.env`, repeat the range/access check, then match same-orbit scenes
  and run the planned small AOI comparison.
