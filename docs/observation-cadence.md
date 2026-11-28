# Oslofjord observation cadence

Catalog audit at 10.67° E, 59.87° N from 1 May through 30 June 2024 UTC.
Query the [Earth Search STAC search endpoint](https://earth-search.aws.element84.com/v1)
using this point and interval. Follow pagination, group acquisition timestamps by
UTC date, and calculate gaps between successive dates. For the optical screen,
filter Sentinel-2 L2A items to `eo:cloud_cover < 30` before grouping. For Sentinel-1
GRD, include every intersecting scene. Combine by taking the union of dates.

| Candidate observations | Dates | Median gap | Longest gap |
|---|---:|---:|---:|
| All Sentinel-2 | 25 | 2.5 days | 3 days |
| Sentinel-2 passing the tile cloud screen | 6 | 5 days | 30 days |
| Sentinel-1 | 15 | 5 days | 5 days |
| Screened optical or radar | 20 | 3 days | 5 days |

The longest gap is internal to the observed dates. Tile-level cloud cover is a
rough filter and cannot tell whether a selected berth is clear. Radar dates show
catalog coverage, with vessel visibility, compatibility with AIS, and local image
quality still to check. A different sensor requires its own detection validation.

For the demo, show an optical gap on a historical timeline, reveal a candidate
radar acquisition inside that gap, and show a local crop only after its quality
has been checked. Treat that observation as a separate look at the same area.
