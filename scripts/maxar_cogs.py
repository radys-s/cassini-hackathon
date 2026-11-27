"""List Maxar Open Data COG tiles (VHR, CC BY-NC 4.0) to paste into FlyPix as Public COG.

uv run scripts/maxar_cogs.py --events                       # list event ids
uv run scripts/maxar_cogs.py Kahramanmaras-turkey-earthquake-23 --bbox 36.15,36.19,36.18,36.22
Pick one tile dated before and one after the event over the same spot for change detection.
"""

import argparse
import json

from cassini.geo import parse_bbox
from cassini.maxar import events, tiles

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
parser.add_argument("event", nargs="?")
parser.add_argument("--events", action="store_true", help="list event ids and exit")
parser.add_argument("--bbox", help="west,south,east,north (WGS84) to keep only overlapping tiles")
parser.add_argument("--json", action="store_true")
args = parser.parse_args()

if args.events or not args.event:
    print("\n".join(events()))
    raise SystemExit
try:
    bbox = parse_bbox(args.bbox) if args.bbox else None
except ValueError as e:
    parser.error(str(e))
rows = tiles(args.event, bbox)
if args.json:
    print(json.dumps(rows, indent=2))
else:
    for r in rows:
        print(f"{(r['datetime'] or '?')[:10]}  gsd {r['gsd']} m  {r['visual']}")
    print(f"{len(rows)} tile(s). Licence CC BY-NC 4.0 (credit: Maxar Open Data Program).")
