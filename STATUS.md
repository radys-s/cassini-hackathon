# STATUS

> The current state, rewritten (not appended) whenever it changes. History lives in
> `docs/progress.md`.

**Last update:** 2026-11-29 Sun afternoon · **The hackathon is over.** The submission
deadline (Sun 29 Nov 15:00) has passed; results are pending.

## Final state
- **Product:** Second Look, Challenge 3. It ranks the ships that passed a Sentinel-1 oil
  slick and checks how often traffic alone would fit as well. Leads, not verdicts.
- **Repo is public**, code under PolyForm Noncommercial 1.0.0 (`LICENSE.md`); data keeps its
  own licences (`docs/data-sources.md`). The README is written for outside readers.
- **Live demo (GitHub Pages, from `main`):**
  https://radys-s.github.io/cassini-hackathon/app/atlas.html (map view) and `app/index.html`
  (method page). Offline: `uv run scripts/serve_atlas.py`.
- **Pitch:** `app/pitch/index.html` (3D intro, real case 3509559, embedded map view);
  text in `pitch/deck-text.md`, `pitch/summary.md`, `pitch/taikai-description.md`.
- **Headline numbers:** 72 SkyTruth-reviewed slicks, 31 rankable from open AIS; blind ranking
  puts SkyTruth's top candidate first in 20 of 31, top three in 23. Agreement, not accuracy.
- **Checks on `main`:** 225 tests pass, ruff clean.

## If work continues
- Measuring accuracy needs an authority's past cases with known outcomes (a pilot).
- Drift in the score was tested on the 25 reviewed cases with the candidate in our AIS:
  current + 1–3 % wind gives 21 first instead of 20, inside noise, so the page keeps the
  sailed-track score (`docs/progress.md`, Sun 29 Nov 04:10 and 05:00). A real test needs
  cases outside the ones we report.
- Atlas gaps fixed on branch `tomas/atlas-gaps` (PR open, not merged, so not live yet):
  phone layout at 390 px (ship card and legend under the map), drift line readable over the
  track, Manrope bundled so the font works offline. Template edits now reach the page with
  `uv run scripts/atlas_rebuild.py` (no data/ inputs needed).
- Known gaps: the learned ship detector ties the brightness rule, so it is not an
  improvement. The offline atlas's finer basemap tiles (`atlas-img/t*.jpg`) are git-ignored,
  so a fresh clone shows the stretched world picture when zoomed in (no black map). Two dark
  notches near the North Pole on the desktop globe.

## Claimed
Nobody.
