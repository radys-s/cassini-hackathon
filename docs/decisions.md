# Decisions

Append-only log. One entry per decision that would be expensive to reopen. Agents:
do not reopen these unless a human asks.

Format: `YYYY-MM-DD HH:MM · decision · why · who`

- 2026-11-27 20:30 · Python 3.12 + uv for all data/EO code, shared package `src/cassini` · reproducible env for every teammate and agent; geo libraries have wheels for 3.12 · Tomáš (setup)
- 2026-11-27 20:30 · Short task branches `<name>/<topic>` → PR → `main`; personal branches `dev/tomas`, `dev/herz1c`, `dev/samko` optional (not `tomas`: it would block `tomas/<topic>`) · parallel agents without conflicts; `main` always demo-able · Tomáš (setup)
- _pending:_ challenge and idea (see `docs/challenges.md`)
- _pending:_ frontend stack (if any): e.g. a static MapLibre page vs Streamlit
- _pending:_ team roles and the team coordinator for TAIKAI
