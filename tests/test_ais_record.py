import gzip
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "ais_record", Path(__file__).resolve().parent.parent / "scripts" / "ais_record.py"
)
rec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rec)


def feature(mmsi, t_ms, lon=25.0, lat=60.0):
    return {
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": {
            "mmsi": mmsi,
            "sog": 10.0,
            "cog": 90.0,
            "heading": 91,
            "navStat": 0,
            "timestampExternal": t_ms,
        },
    }


def test_new_rows_skips_unchanged_positions():
    seen = {}
    first = rec.new_rows({"features": [feature(1, 1000), feature(2, 2000)]}, seen)
    again = rec.new_rows({"features": [feature(1, 1000), feature(2, 3000)]}, seen)
    assert [r["mmsi"] for r in first] == [1, 2]
    assert [(r["mmsi"], r["t"]) for r in again] == [(2, 3.0)]
    assert first[0]["lat"] == 60.0 and first[0]["lon"] == 25.0


def test_write_appends_gzip_lines(tmp_path):
    rows = rec.new_rows({"features": [feature(7, 5000)]}, {})
    path = rec.write(rows, tmp_path)
    rec.write(rows, tmp_path)
    with gzip.open(path, "rt") as fh:
        lines = fh.read().splitlines()
    assert len(lines) == 2 and json.loads(lines[0])["mmsi"] == 7
