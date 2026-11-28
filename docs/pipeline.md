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

## Demo machine rehearsal

1. Clone the vessel-desk branch into a fresh folder and record the revision used
   for rehearsal. The smoke check below used `f33d878`.

   ```bash
   git clone --single-branch --branch honza/vessel-desk https://github.com/radys-s/cassini-hackathon.git cassini-demo
   cd cassini-demo
   git rev-parse --short HEAD
   uv sync
   ```

2. With network access, open `app/atlas.html` in Chromium or Edge. In **Ports**,
   select Oslo, choose a pass and select one review item. In **Slicks**, open one
   case and reveal the comparison candidate. In **Fishing**, open a case and
   check the distinction between the feed result and the official evidence.
3. Optional, while still online: `uv run scripts/atlas_offline.py` generates the
   finer local tiles. Run it before travelling or disconnecting. Keep the whole
   `app/atlas-offline/` directory together when copying it to the demo machine.
4. Disable networking and open `app/atlas-offline/atlas.html` with a fresh
   browser profile. Repeat the three module checks. If WebGL is unavailable, use
   the checked-in `app/index.html` for the method and replay screens.

At `f33d878` the checked-in online and packaged pages both initialized a map
canvas and opened the first case in all three modules in fresh Chromium profiles.
The packaged smoke check blocked external browser requests and used no regenerated
zoom tiles. This verifies the click paths and runtime on the test machine.

The packaged atlas rebuilt successfully from the clean `f33d878` checkout (72 MB)
and passed the same blocked-network smoke. Repeating the checked-in online and
packaged checks at `6fd2802` passed all three modules after the WebP change.
The rebuilt package check applies to `f33d878`. Rehearse the exact revision
selected for the stage on the actual demo machine.
