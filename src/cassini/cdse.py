"""Sentinel scene search. Catalogue search needs no account.

Two STAC catalogues with the same Copernicus Sentinel data:
- "cdse": the official Copernicus Data Space Ecosystem (downloads need a CDSE account)
- "earth-search": Element84 on AWS, Sentinel-2 L2A as **public COGs**; the `visual`
  (true colour) URL can be pasted straight into FlyPix > Import External Imagery > Public COG
"""

from pystac_client import Client

STAC_URLS = {
    "cdse": "https://stac.dataspace.copernicus.eu/v1",
    "earth-search": "https://earth-search.aws.element84.com/v1",
}


def search(
    bbox: tuple[float, float, float, float],
    start: str,
    end: str,
    collection: str = "sentinel-2-l2a",
    max_cloud: float | None = 30,
    limit: int = 20,
    source: str = "cdse",
) -> list[dict]:
    """Scenes over bbox between start and end (YYYY-MM-DD).

    With a cloud filter: least cloudy first. Without (SAR): newest first.
    Sorting happens on the server, so `limit` keeps the best scenes, not the first ones found.
    """
    if max_cloud is None:
        query, sortby = None, [{"field": "properties.datetime", "direction": "desc"}]
    else:
        query = {"eo:cloud_cover": {"lte": max_cloud}}
        sortby = [{"field": "properties.eo:cloud_cover", "direction": "asc"}]
    search = Client.open(STAC_URLS[source]).search(
        collections=[collection],
        bbox=bbox,
        datetime=f"{start}/{end}",
        query=query,
        sortby=sortby,
        max_items=limit,
    )
    return [
        {
            "id": item.id,
            "datetime": item.properties.get("datetime"),
            "cloud": item.properties.get("eo:cloud_cover"),
            "assets": sorted(item.assets),
            "visual": item.assets["visual"].href if "visual" in item.assets else None,
        }
        for item in search.items()
    ]
