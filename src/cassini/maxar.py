"""Maxar Open Data (VHR ~0.3-0.5 m, CC BY-NC 4.0): find public COGs for FlyPix by event and AOI.

Catalogue: event collection -> acquisition collections -> items (one COG tile each).
The `visual` asset is an RGB COG that FlyPix imports via Import External Imagery > Public COG.
"""

import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

import requests

CATALOG = "https://maxar-opendata.s3.amazonaws.com/events/catalog.json"


def _get(url: str) -> dict:
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.json()


def _links(doc: dict, base: str, rel: str) -> list[str]:
    return [urljoin(base, link["href"]) for link in doc.get("links", []) if link["rel"] == rel]


def bbox_intersects(a: tuple[float, ...], b: tuple[float, ...]) -> bool:
    """True when two (west, south, east, north) boxes overlap."""
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def events() -> list[str]:
    """Event ids such as 'Kahramanmaras-turkey-earthquake-23'."""
    return [url.rstrip("/").split("/")[-2] for url in _links(_get(CATALOG), CATALOG, "child")]


def tiles(event: str, bbox: tuple[float, float, float, float] | None = None) -> list[dict]:
    """All COG tiles of an event (optionally only those overlapping bbox), oldest first."""
    collection_url = urljoin(CATALOG, f"{event}/collection.json")
    acquisitions = _links(_get(collection_url), collection_url, "child")

    def items_of(acq_url: str) -> list[tuple[str, dict]]:
        acq = _get(acq_url)
        extents = acq.get("extent", {}).get("spatial", {}).get("bbox", [])
        if bbox and extents and not any(bbox_intersects(tuple(e), bbox) for e in extents):
            return []  # skip fetching every tile of an acquisition far from the AOI
        pairs = []
        for url in _links(acq, acq_url, "item"):
            try:
                pairs.append((url, _get(url)))
            except requests.RequestException as e:  # one bad tile must not sink the search
                print(f"skipped {url}: {e}", file=sys.stderr)
        return pairs

    with ThreadPoolExecutor(max_workers=16) as pool:
        pairs = [pair for batch in pool.map(items_of, acquisitions) for pair in batch]

    rows = []
    for url, item in pairs:
        if "visual" not in item.get("assets", {}):
            continue  # pan/multispectral-only item, no RGB COG for FlyPix
        if bbox and not bbox_intersects(tuple(item["bbox"]), bbox):
            continue
        rows.append(
            {
                "datetime": item["properties"].get("datetime"),
                "gsd": item["properties"].get("gsd"),
                "bbox": item["bbox"],
                "visual": urljoin(url, item["assets"]["visual"]["href"]),
            }
        )
    return sorted(rows, key=lambda r: r["datetime"] or "")
