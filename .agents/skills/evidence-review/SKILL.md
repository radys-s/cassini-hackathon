---
name: evidence-review
description: Test a CASSINI idea or demo claim against a baseline, audit what Earth observation evidence supports, and turn substantive Discord findings into reproducible repo handoffs.
---

# Evidence review

1. State the operator decision or physical claim, its place and time window, a baseline,
   and what observation would change the answer. Use the same case to compare alternatives.
2. Record source links, product or scene IDs, acquisition and release times, and valid
   coverage over the question area. A published map's analysis boundary, an image footprint,
   and valid pixels are different coverage checks. Read the `eo-data` skill for acquisition
   and provenance.
3. Test only the observable claim. A flooded polygon can support reported inundation.
   Road passability needs an authoritative report or field verification. If the source is
   stale, outside scope, or missing valid coverage, record insufficient evidence.
4. Put the method, result, limitations, and rerun instructions in one topic note under
   `docs/ideas/`. Label simulated inputs and distinguish team measurements from published
   estimates. Record dataset provenance in `docs/data-sources.md`.
5. Link the note from the PR or progress log. Summarize the finding and its impact on the
   choice. Keep unconfirmed recommendations out of `docs/decisions.md`.
