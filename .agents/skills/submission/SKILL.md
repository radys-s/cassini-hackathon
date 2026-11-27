---
name: submission
description: Prepare the CASSINI hackathon submission - pitch deck, max-2-page project summary, demo video, TAIKAI project page, and the final pre-deadline checklist (Sun 29 Nov 15:00). Use for anything about the pitch, slides, summary, jury, scoring, demo script or submitting.
---

# submission

Background: `docs/hackathon.md` (rules, scoring, required fields) and `docs/pitch.md`
(deck skeleton, summary headings, Q&A).

## Scoring to aim at (0–5 each)
1. Relevance of the prototype **and the business idea** to the challenge
2. Innovativeness and **value for users and customers**
3. **Quality of the team**

Every slide and summary paragraph should serve at least one of these.

## Files
- `pitch/summary.md`: the 2-page summary (export to PDF; check it is ≤ 2 pages).
- `pitch/deck.*`: the slides (any tool; keep the source or a PDF export here).
- `pitch/demo-script.md`: the exact click path for the live demo, with a 60–90 s
  version for the video.

## Writing rules
- Plain, concrete English. Names of datasets, dates and resolutions, not "satellite data".
- Every number has a source (our measurement, or a cited dataset). Mark mocked parts as
  mocked.
- Say what was built this weekend (fresh code rule) and which public tools were used.

## TAIKAI page fields (all required unless marked)
Summary (max 2 pages) · team coordinator · all members with roles · video or screen
capture link (if available) · link to the theme and challenge # · use of space data,
services and signals · APIs, SDKs, frameworks, libraries · unique hardware (if any) ·
GitHub link (optional; the repo must be public for that). The page must be **marked as
completed** before 15:00.

Library list to start from: FlyPix AI (platform + `flypix` SDK), Copernicus Data Space
Ecosystem STAC, Element84 Earth Search, Maxar Open Data, pystac-client, shapely,
requests, python-dotenv. Add what we added later (`uv tree --depth 1`).

## Final checklist (Sunday)
- [ ] 12:00 feature freeze; `main` demo works from a clean start
- [ ] demo video recorded, uploaded unlisted, link tested in a private window
- [ ] summary PDF ≤ 2 pages, deck exported to PDF
- [ ] `docs/data-sources.md` complete → copied into the TAIKAI fields
- [ ] all members on TAIKAI for Prague, project tagged with location, country, challenge
- [ ] 13:30 TAIKAI page complete and **marked as completed**; screenshot it
- [ ] pitch rehearsed twice with a timer; Q&A answers from `docs/pitch.md`
- [ ] laptop charged, demo offline fallback (video file on disk), HDMI/USB-C adapter
