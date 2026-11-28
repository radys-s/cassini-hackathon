# Demo and data rebuild

For a rehearsal, open the checked-in `app/index.html`. Use `app/atlas-offline/atlas.html`
for the packaged map. The current package inlines MapLibre and includes local imagery.
Finer zoom tiles are optional local build assets. Verify a cold offline launch on the
demo machine before rehearsal.

For data work, run from the repository root:

```bash
uv sync
uv run scripts/build_all.py --list
uv run scripts/build_all.py --only turow
```

The runner uses the project interpreter, loads local `.env` when present and executes
selected stages in dependency order. `--only` selects by name and does not automatically
add dependencies. `--dry-run` prints runnable commands, `--strict` fails when a selected
stage lacks an input, and `--keep-going` continues after failures while returning a
nonzero status. Existing outputs are reused by presence, so use `--force` after changing
inputs. Review regenerated app files before committing.

Ignored inputs include the local Danish AIS archives and caches, slick surveys, private
fishing-case fixtures and optional study datasets. GFW stages also require
`GFW_API_TOKEN` in the environment or local `.env`. `--list` shows missing paths or
variable names without printing credential values. Keep these inputs outside git.
The atlas packaging step may fetch basemap assets during build.

The full rebuild needs the case inputs listed by the preflight. The Turów chain fetches
the Sentinel-2 pair, computes NDVI and writes the change-review queue.

The desk rebuild preflight requires all seven displayed 12-hour survey files so
a partial survey cache cannot replace the checked-in desk with fewer replay days.
