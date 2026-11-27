"""Search Sentinel scenes on CDSE (no login needed).

uv run scripts/cdse_search.py prague 2026-09-01 2026-11-27
uv run scripts/cdse_search.py 14.3,50.0,14.6,50.15 2024-09-10 2024-09-25 --collection sentinel-1-grd --no-cloud
uv run scripts/cdse_search.py prague 2026-10-01 2026-11-27 --source earth-search   # public COG URLs for FlyPix
"""

import argparse
import json

from cassini.cdse import STAC_URLS, search
from cassini.geo import AOIS, parse_bbox

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
parser.add_argument("bbox", help=f"west,south,east,north or one of {list(AOIS)}")
parser.add_argument("start", help="YYYY-MM-DD")
parser.add_argument("end", help="YYYY-MM-DD")
parser.add_argument("--collection", default="sentinel-2-l2a", help="e.g. sentinel-1-grd")
parser.add_argument("--max-cloud", type=float, default=30)
parser.add_argument("--no-cloud", action="store_true", help="skip the cloud filter")
parser.add_argument("--limit", type=int, default=20)
parser.add_argument("--source", choices=list(STAC_URLS), default="cdse")
parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
args = parser.parse_args()

try:
    bbox = parse_bbox(args.bbox)
except ValueError as e:
    parser.error(str(e))
rows = search(
    bbox,
    args.start,
    args.end,
    collection=args.collection,
    max_cloud=None if args.no_cloud else args.max_cloud,
    limit=args.limit,
    source=args.source,
)
if args.json:
    print(json.dumps(rows, indent=2))
else:
    for r in rows:
        cloud = "-" if r["cloud"] is None else f"{r['cloud']:.0f}%"
        print(f"{(r['datetime'] or '?')[:16]}  cloud {cloud:>4}  {r['id']}")
        if r["visual"] and args.source == "earth-search":
            print(f"    public COG: {r['visual']}")
    hint = " Open them in https://browser.dataspace.copernicus.eu" if args.source == "cdse" else ""
    print(f"{len(rows)} scene(s).{hint}")
