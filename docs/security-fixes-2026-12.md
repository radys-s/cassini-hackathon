# Unsafe deserialization in caches and the frozen model (December 2026)

## What

Ten `pickle.loads` / `pickle.dumps` call sites in five scripts read and wrote files under
`data/`. Unpickling runs constructors from the file, so a cache that can be replaced by
anything other than the script that wrote it is code execution, not just data.

There is no `joblib.load` and no `torch.load(weights_only=False)` in the repo. The `np.load`
calls are all local NumPy caches; most already passed `allow_pickle=False`, and the four
that relied on the (safe) NumPy default now say so explicitly.

| Call site (before) | File | Where the file comes from | Data |
|---|---|---|---|
| `scripts/slick_survey.py:80` read, `:83` write | `data/slicks/ais-<day>.pkl` | Written locally from the downloaded Danish AIS ZIP in `data/ais/` | Plain tracks: float arrays, strings, numbers, `None` |
| `scripts/port_call.py:151` read | `data/slicks/ais-<day>.pkl` | Same cache, written by `slick_survey.py` | Plain tracks |
| `scripts/port_sweep.py:572` read | `data/slicks/ais-<day>.pkl` | Same cache, written by `slick_survey.py` | Plain tracks |
| `scripts/port_sweep.py:294` read, `:339` write | `data/portcall/ais-<key>-<day>.pkl` | Written locally from the Norwegian Kystdatahuset AIS API | Plain tracks |
| `scripts/ship_oslo.py:51` read, `:87` write | `data/ml/oslo/ais-<scene_id>.pkl` | Written locally from the Norwegian Kystdatahuset AIS API | Plain tracks |
| `scripts/ship_oslo.py:108` read | `data/ml/ship-model.pkl` | Written locally by `scripts/ship_model.py:176` from locally computed chips and thresholds | Fitted scikit-learn estimator + thresholds |
| `scripts/ship_model.py:176` write | `data/ml/ship-model.pkl` | Local training script | Same model object |

None of these files are shipped in git (`data/` is ignored) and none are fetched as a
pickle from the network: the source is always an AIS ZIP/API response or imagery, which is
parsed into plain arrays before the cache is written. The risk is therefore a replaced or
shared cache file inside `data/`, for example a cache copied from another machine or a file
an unrelated process wrote there.

## Impact

Anyone able to write one of those cache files could execute code on the next run of the
script, with that user's permissions and environment (including `.env` keys). No remote
code path does this today; the exposure is local or through a cache file handed to a teammate.

## Fix

- New `src/cassini/secure_cache.py` holds both safe paths.
- AIS track caches are now `.npz` archives written by `save_tracks` and read by
  `load_tracks` with `np.load(..., allow_pickle=False)`. Only arrays, strings, numbers and
  `None` are stored; a format marker rejects anything else. NumPy never reconstructs a
  Python object from the bytes. The old `.pkl` files are simply ignored and regenerated.
- `ship-model.pkl` really is a Python object and still needs pickle. It is written by
  `save_pickle`, which stores a SHA-256 sidecar (`ship-model.pkl.sha256`) next to it.
  `ship_oslo.py` loads it only from the fixed path `MODEL = data/ml/ship-model.pkl` via
  `load_pickle`, which compares the digest of the bytes with the sidecar using
  `hmac.compare_digest` and raises before `pickle.loads` on a missing or mismatched
  checksum. A checksum cannot protect against someone who replaces both files; that
  already requires local write access to the whole directory.
- Callers, `scripts/build_all.py` and `docs/pipeline.md` now use the `.npz` names.
- Bare `np.load` calls in `drift_data.py`, `ship_model.py`, `drift_observed.py` and
  `drift_map.py` now pass `allow_pickle=False` explicitly.

Behaviour is otherwise unchanged; an existing `ship-model.pkl` without a sidecar must be
regenerated with `uv run scripts/ship_model.py`.

## Test

`tests/test_secure_cache.py` checks that tracks round-trip (arrays, NaN, strings, `None`),
that a `.npz` cache carrying a pickled payload is refused without the payload running,
that a valid model plus sidecar round-trips, and that tampering with the model bytes or
deleting the sidecar raises before unpickling.

Run:

```bash
uv run --with pytest pytest tests/test_secure_cache.py -q
# 5 passed in 0.06s
```

Full suite: `uv run --with pytest pytest -q` -> 231 passed.
