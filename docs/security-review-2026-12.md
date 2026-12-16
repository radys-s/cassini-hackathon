# Security review — cassini-hackathon (2026-12-16)

Self-review of my own hackathon code, same format as the one I keep for refrakt.
Scope: the Python package (`src/cassini`), the batch scripts (`scripts/`), and the
static atlas (`app/`). One finding of substance; the rest of the surface is clean,
which I note so the review is honest and not padded.

## Findings

### F1 — Unsafe deserialization of pickle data (CWE-502) · High

`pickle.loads` runs arbitrary code while it deserializes. Six call sites load
pickle bytes straight from disk:

- `scripts/ship_oslo.py:51` — AIS-track cache
- `scripts/ship_oslo.py:108` — **the committed model `data/ml/ship-model.pkl`**
- `scripts/slick_survey.py:80` — cache
- `scripts/port_call.py:151` — cache
- `scripts/port_sweep.py:294`, `:572` — caches

Two risk classes:

1. **Supply chain (the committed model).** Anyone who clones the repo and runs
   `uv run scripts/ship_oslo.py` executes whatever is inside `ship-model.pkl`. If
   that file is ever swapped — a bad PR, a compromised release asset, a tampered
   mirror — it is remote code execution on the runner, not just a bad prediction.
2. **Local cache poisoning.** The `*.pkl` caches are written and re-read from
   `data/`. Any process that can write those paths can plant a payload that the
   next run executes.

**How it got here:** `pickle` was the quick way to freeze a trained scikit-learn
model and memoise slow AIS fetches during a hackathon. It works, and under time
pressure the deserialization-is-code-execution property is easy to forget.

**Fix (recommended, staged so the pipeline keeps running):**

- *Data caches* (`tracks`, `part`) hold plain dicts, lists and NumPy arrays, never
  estimators. Load them through a restricted `pickle.Unpickler` whose `find_class`
  allows only `builtins`, `numpy`, `collections` safe types and rejects everything
  else — or store them as `.npz` / JSON and drop pickle there entirely.
- *The model artifact* legitimately contains a scikit-learn estimator, so a
  restricted unpickler cannot cover it. Treat it as a trusted build artifact:
  pin its SHA-256 next to the loader and refuse to load on mismatch, and export it
  with `skops` (a safe-by-construction sklearn format) when there is time to retrain
  and re-verify end to end.

Both changes need a full pipeline run (Sentinel-2 scenes + GDAL) to verify, so they
are tracked, not applied blind in this review.

## Checked and clean

- No `shell=True`, `os.system`, `eval` or `exec` anywhere in the package or scripts.
- No hardcoded passwords, tokens or API keys; credentials come from the environment.
- Every outbound `requests` call (33 of them) sets an explicit `timeout`.
- The atlas under `app/` is static HTML served offline; no server, no user input sink.

## Disposition

F1 is the one real issue. It is defensive, not exploited in the wild, and the fix is
scheduled rather than rushed because changing model serialization needs an end-to-end
run to prove it still detects ships. Logged here so the record is dated and public.
