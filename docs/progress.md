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
