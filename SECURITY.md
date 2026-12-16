# Security policy

This is a research / hackathon project maintained by one person. I still take
security seriously and review my own code for it.

## Reporting a vulnerability

Please report privately through this repository's **Security → Report a
vulnerability** tab (GitHub private vulnerability reporting), not a public issue.
I aim to acknowledge within a few days and to fix or explain within 90 days.

## Known trust boundaries

- **Pickle artifacts.** Scripts load `*.pkl` caches and a committed model with
  `pickle`, which executes code on load. Only run the scripts with the model and
  caches shipped in this repository or ones you produced yourself; never with a
  `.pkl` from an untrusted source. Tracked in `docs/security-review-2026-12.md`
  (finding F1).

## Scope

Reports about the code in this repository are in scope. The third-party data
services it queries (Sentinel-2 / Earth Search, Kystverket AIS, Open-Meteo,
Cerulean, Global Fishing Watch) are out of scope — report those to their owners.
