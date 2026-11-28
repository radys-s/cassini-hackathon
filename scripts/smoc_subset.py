"""Cache original Copernicus Marine SMOC surface currents as a small NPZ."""

import argparse
from datetime import UTC, datetime
from itertools import product
from pathlib import Path

import numpy as np
import requests
from numcodecs import get_codec

from cassini.geo import parse_bbox

DATASET = "cmems_mod_glo_phy_anfc_merged-uv_PT1H-i_202211"
CATALOG = (
    "https://stac.marine.copernicus.eu/metadata/GLOBAL_ANALYSISFORECAST_PHY_001_024/"
    f"{DATASET}/dataset.stac.json"
)


def fetch(session, url):
    response = session.get(url, timeout=(10, 45))
    response.raise_for_status()
    return response


def read_chunk(session, store, name, spec, index):
    key = spec.get("dimension_separator", ".").join(map(str, index))
    data = fetch(session, f"{store}/{name}/{key}").content
    decoded = get_codec(spec["compressor"]).decode(data)
    return np.frombuffer(decoded, dtype=spec["dtype"]).reshape(spec["chunks"])


def window(values, low, high):
    if low > high or low < values.min() or high > values.max():
        raise ValueError("requested window is reversed or outside the dataset")
    selected = np.flatnonzero((values >= low) & (values <= high))
    if not selected.size:
        raise ValueError("requested window contains no native coordinate samples")
    return slice(int(selected[0]), int(selected[-1]) + 1)


def subset_field(session, store, name, spec, slices, keep_missing, unavailable):
    """Copy only intersecting chunks in native time/elevation/latitude/longitude order."""
    shape = tuple(s.stop - s.start for s in slices)
    out = np.full(shape, np.nan, dtype=np.float32)
    sizes = spec["chunks"]
    tile_ranges = [
        range(s.start // n, (s.stop - 1) // n + 1) for s, n in zip(slices, sizes, strict=True)
    ]
    for tile in product(*tile_ranges):
        try:
            block = read_chunk(session, store, name, spec, tile)
        except requests.HTTPError as exc:
            if not keep_missing or exc.response.status_code not in (403, 404):
                raise
            key = spec.get("dimension_separator", ".").join(map(str, tile))
            unavailable.append(f"{name}/{key} (HTTP {exc.response.status_code})")
            continue
        local, target = [], []
        for s, n, k in zip(slices, sizes, tile, strict=True):
            origin = n * k
            start, stop = max(s.start, origin), min(s.stop, origin + n)
            local.append(slice(start - origin, stop - origin))
            target.append(slice(start - s.start, stop - s.start))
        out[tuple(target)] = block[tuple(local)]
    out[out == spec["fill_value"]] = np.nan
    return out[:, 0]


def direct_subset(bbox, start, end, *, keep_missing=False):
    west, south, east, north = bbox
    unavailable = []
    with requests.Session() as session:
        store = fetch(session, CATALOG).json()["assets"]["geoChunked"]["href"]
        metadata = fetch(session, f"{store}/.zmetadata").json()["metadata"]

        def axis(name):
            spec = metadata[f"{name}/.zarray"]
            length, size = spec["shape"][0], spec["chunks"][0]
            blocks = [
                read_chunk(session, store, name, spec, (k,))
                for k in range((length + size - 1) // size)
            ]
            return np.concatenate(blocks)[:length]

        time_attrs = metadata["time/.zattrs"]
        unit, _, reference = time_attrs["units"].partition(" since ")
        if unit != "hours":
            raise ValueError(f"unsupported time axis: {time_attrs['units']}")
        epoch = datetime.fromisoformat(reference).replace(tzinfo=UTC).timestamp()
        time = epoch + axis("time").astype(np.float64) * 3600
        latitude, longitude = axis("latitude"), axis("longitude")
        time_slice = window(time, start.timestamp(), end.timestamp())
        lat_slice = window(latitude, south, north)
        lon_slice = window(longitude, west, east)
        slices = (time_slice, slice(0, 1), lat_slice, lon_slice)
        fields = {
            name: subset_field(
                session, store, name, metadata[f"{name}/.zarray"], slices, keep_missing, unavailable
            )
            for name in ("utotal", "vtotal")
        }
        return {
            "dataset": DATASET,
            "source": CATALOG,
            "store": store,
            "time": time[time_slice],
            "latitude": latitude[lat_slice],
            "longitude": longitude[lon_slice],
            "unavailable_chunks": np.asarray(unavailable, dtype=str),
            **fields,
        }


def utc(text):
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        raise argparse.ArgumentTypeError("timestamp must include a UTC offset or Z")
    return value.astimezone(UTC)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bbox", help="west,south,east,north in WGS84")
    parser.add_argument("start", type=utc)
    parser.add_argument("end", type=utc)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--keep-missing-chunks",
        action="store_true",
        help="store unavailable current chunks as NaN and record their HTTP status",
    )
    args = parser.parse_args()
    subset = direct_subset(
        parse_bbox(args.bbox), args.start, args.end, keep_missing=args.keep_missing_chunks
    )
    valid = np.isfinite(subset["utotal"]) & np.isfinite(subset["vtotal"])
    if not valid.any():
        parser.error("the subset has no valid horizontal current pairs")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.output, **subset)
    print(f"{valid.shape} native time/latitude/longitude cells, {valid.mean():.1%} valid")
    if subset["unavailable_chunks"].size:
        print(f"{subset['unavailable_chunks'].size} unavailable chunks recorded in the cache")


if __name__ == "__main__":
    main()
