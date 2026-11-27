"""Search Sentinel scenes on CDSE (no login needed).

uv run scripts/cdse_search.py prague 2026-09-01 2026-11-27
uv run scripts/cdse_search.py 14.3,50.0,14.6,50.15 2024-09-10 2024-09-25 --collection sentinel-1-grd --no-cloud
"""

import argparse
import json

from cassini.cdse import search
from cassini.geo import AOIS, parse_bbox

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
parser.add_argument("bbox", help=f"west,south,east,north or one of {list(AOIS)}")
parser.add_argument("start", help="YYYY-MM-DD")
parser.add_argument("end", help="YYYY-MM-DD")
parser.add_argument("--collection", default="sentinel-2-l2a", help="e.g. sentinel-1-grd")
parser.add_argument("--max-cloud", type=float, default=30)
parser.add_argument("--no-cloud", action="store_true", help="skip the cloud filter (SAR)")
parser.add_argument("--limit", type=int, default=20)
parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
args = parser.parse_args()

rows = search(
    parse_bbox(args.bbox),
    args.start,
    args.end,
    collection=args.collection,
    max_cloud=None if args.no_cloud else args.max_cloud,
    limit=args.limit,
)
if args.json:
    print(json.dumps(rows, indent=2))
else:
    for r in rows:
        cloud = "-" if r["cloud"] is None else f"{r['cloud']:.0f}%"
        print(f"{r['datetime'][:16]}  cloud {cloud:>4}  {r['id']}")
    print(f"{len(rows)} scene(s). Open them in https://browser.dataspace.copernicus.eu")
