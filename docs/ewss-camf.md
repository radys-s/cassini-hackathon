# Galileo EWSS: Common Alert Message Format (CAMF) cheat sheet

Source: *EWSS Common Alert Message Format Specification*, **Issue 1.2, March 2026** (the version
in force), © European Union / Japan Cabinet Office,
https://www.gsc-europa.eu/sites/default/files/sites/all/files/EWSS-CAMF_in_force.pdf
(reuse allowed with source credited). Issue 1.1 (Dec 2025) is archived; 1.2 lists only "minor
updates for simplification, clarification, and improved technical precision", and every field
size below is the same in both. Read the PDF before coding; this is a summary.

## Layout: 122 bits = 105 mandatory + 17 optional

| Block | Bits | Fields (section in the spec) |
|---|---|---|
| Message identification | 16 | message type 2 (alert / update / cancel / test), country 9 (512 entries), provider 5 |
| Hazard | 9 | category and type 7 (A4), severity 2 (A5) |
| Hazard chronology | 17 | onset week 1 (A6) + time of week 14 at 1-minute resolution (A7), duration 2 (A8) |
| Guidance to react | 14 | library selection (A9), library version 3 (A10), instruction 10 (A11) = one of 32 from list A (shelter, prepare, evacuate, ...) + one of 32 from list B (monitor, assess, avoid, ...) |
| Target area (main ellipse) | 49 | centre latitude 16 (A12) and longitude 17 (A13) on a Mercator grid (~306 m cells at the equator), semi-major axis 5 (A14), semi-minor axis 5 (A15), azimuth 6 (A16) |
| Optional additional parameters | 17 | one of: B1 improved resolution of the main ellipse, B2 position of the hazard centre, B3 **secondary ellipse** (shift, homothetic factor, bearing, its own guidance), B4 quantitative hazard details |

## Ellipse quantisation (what an optimiser must respect)

- Semi-axes: 5 bits each, **logarithmic** scale from **0.216 km to 2500 km** (32 values, each
  step ~1.35× the previous). Minimum follows from the grid cell (216.2 m).
- Azimuth: 6 bits, **64 angles, 2.8125° apart** (180/64), range −90° to +90° (an ellipse is
  symmetric), counted from east towards north.
- Centre: latitude 16 bits (`-90 + i*180/(2^16-1)`), longitude **17 bits**
  (`-180 + i*360/(2^17-1)`). Careful: the v1.2 text says "coded on 16 bits" for the longitude,
  but its formula, code range and the 49-bit block total all need 17. Trust the formula.
- So the search space per ellipse is small: centre grid × 32 × 32 × 64. An exhaustive or greedy
  search is fine; no clever optimiser needed.
- A second area with different guidance fits in the optional 17 bits (B3), relative to the main one.

## Czech context (Samko's agent, sources: HZS ČR)

- **CZ-Alert**, the Czech public warning system, is built on **Cell Broadcast + CAP**, with
  availability stated from **late 2026** (https://hzscr.gov.cz/system-varovani-obyvatelstva-cz-alert).
  Sirens (JSVV) stay. So the honest pitch is "one warning area, prepared for every channel",
  with EWSS as the channel that still works when mobile networks are down.

## Not covered by the spec (ask GNSS Centre of Excellence / EUSPA)

- Operational status of the service and who may originate a message (national authorities via
  an EWSS centre). We build an authoring tool, not a transmitter.
- Which receivers or phones can decode EWSS today. Assume none for the demo: show delivery as
  simulated and say so.
