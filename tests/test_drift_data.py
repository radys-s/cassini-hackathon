import json

import numpy as np

from cassini import drift_data


def test_current_direction_is_where_the_water_goes():
    u, v = drift_data.direction_to_uv(np.array([1.0]), np.array([90.0]), comes_from=False)
    assert np.allclose([u[0], v[0]], [1.0, 0.0], atol=1e-9)  # flowing east


def test_wind_direction_is_where_the_air_comes_from():
    u, v = drift_data.direction_to_uv(np.array([10.0]), np.array([270.0]), comes_from=True)
    assert np.allclose([u[0], v[0]], [10.0, 0.0], atol=1e-9)  # westerly wind blows east
    u, v = drift_data.direction_to_uv(np.array([10.0]), np.array([0.0]), comes_from=True)
    assert np.allclose([u[0], v[0]], [0.0, -10.0], atol=1e-9)  # northerly wind blows south


def test_fill_nan_nearest_copies_the_closest_sea_cell():
    f = np.array([[[1.0, np.nan, np.nan], [2.0, 3.0, np.nan]]])
    out = drift_data.fill_nan_nearest(f)
    assert not np.isnan(out).any()
    assert out[0, 0, 1] in (1.0, 3.0)
    assert out[0, 1, 2] == 3.0
    assert np.isnan(f[0, 0, 1])  # input untouched


def _resp(key_values: dict) -> dict:
    return {"hourly": {"time": ["2024-12-15T00:00", "2024-12-15T01:00"], **key_values}}


def test_build_forcing_orders_points_row_major_and_converts_units():
    lats, lons = np.array([44.0, 45.0]), np.array([36.0, 37.0])
    marine = [
        _resp({"ocean_current_velocity": [3.6 * (i + 1)] * 2, "ocean_current_direction": [90] * 2})
        for i in range(4)
    ]
    wind = [_resp({"wind_speed_10m": [5.0] * 2, "wind_direction_10m": [180] * 2})] * 4
    f = drift_data.build_forcing(marine, wind, lats, lons)
    assert f.u_cur.shape == (2, 2, 2)
    assert np.allclose(f.u_cur[0], [[1.0, 2.0], [3.0, 4.0]])  # km/h -> m/s, eastward
    assert np.allclose(f.v_wind, 5.0)  # southerly wind blows north
    assert f.times[1] - f.times[0] == 3600
    assert "Copernicus Marine" in f.source


def test_build_forcing_fills_land_cells_reported_as_null():
    lats, lons = np.array([44.0, 45.0]), np.array([36.0, 37.0])
    good = _resp({"ocean_current_velocity": [3.6, 3.6], "ocean_current_direction": [0, 0]})
    bad = _resp({"ocean_current_velocity": [None, None], "ocean_current_direction": [None, None]})
    wind = [_resp({"wind_speed_10m": [1.0] * 2, "wind_direction_10m": [0] * 2})] * 4
    f = drift_data.build_forcing([good, bad, good, good], wind, lats, lons)
    assert np.allclose(f.v_cur, 1.0)


def test_land_mask_reads_polygons_inside_the_bbox(tmp_path):
    square = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [
                        [[37.0, 44.0], [38.0, 44.0], [38.0, 45.0], [37.0, 45.0], [37.0, 44.0]]
                    ],
                },
            }
        ],
    }
    path = tmp_path / "land.geojson"
    path.write_text(json.dumps(square), encoding="utf-8")
    is_land = drift_data.land_mask((36.0, 43.0, 39.0, 46.0), path)
    got = is_land(np.array([44.5, 44.5, 45.5]), np.array([37.5, 36.5, 37.5]))
    assert got.tolist() == [True, False, False]


def test_raster_land_test_reads_the_right_cell_and_treats_outside_as_sea():
    water = np.array([[True, False], [True, True]])  # north-east cell is land
    is_land = drift_data.raster_land_test(water, (36.0, 45.0, 37.0, 46.0))
    lat = np.array([45.75, 45.75, 45.25, 47.0])
    lon = np.array([36.25, 36.75, 36.75, 36.75])
    assert is_land(lat, lon).tolist() == [False, True, False, False]


def test_fetch_forcing_refetches_legacy_cache_and_changed_request(tmp_path, monkeypatch):
    cache = tmp_path / "forcing.json"
    cache.write_text('{"marine": [], "wind": []}')
    calls = []

    def get(url, params):
        calls.append((url, params.copy()))
        hours = [f"{params['start_date']}T{hour:02}:00" for hour in range(24)]
        return [{"hourly": {"time": hours, **{k: [1.0] * 24 for k in params["hourly"].split(",")}}}]

    monkeypatch.setattr(drift_data, "_get", get)
    box = (36, 44, 36, 44)
    first = drift_data.fetch_forcing(box, "2024-01-01", "2024-01-01", cache=cache)
    drift_data.fetch_forcing(box, "2024-01-01", "2024-01-01", cache=cache)
    assert len(calls) == 2
    moved = drift_data.fetch_forcing((37, 44, 37, 44), "2024-01-01", "2024-01-01", cache=cache)
    assert moved.lons.tolist() == [37.0]
    later = drift_data.fetch_forcing((37, 44, 37, 44), "2025-01-01", "2025-01-01", cache=cache)
    assert later.times[0] > first.times[0]
    assert len(calls) == 6
    saved = json.loads(cache.read_text())
    saved["wind"][0]["hourly"]["time"][0] = "2024-01-01T00:00"
    cache.write_text(json.dumps(saved))
    drift_data.fetch_forcing((37, 44, 37, 44), "2025-01-01", "2025-01-01", cache=cache)
    assert len(calls) == 8


def test_fetch_forcing_uses_the_requested_wind_source(tmp_path, monkeypatch):
    calls = []

    def get(url, params):
        calls.append(url)
        hours = [f"{params['start_date']}T{hour:02}:00" for hour in range(24)]
        return [{"hourly": {"time": hours, **{k: [1.0] * 24 for k in params["hourly"].split(",")}}}]

    monkeypatch.setattr(drift_data, "_get", get)
    cache = tmp_path / "forcing.json"
    box = (36, 44, 36, 44)
    drift_data.fetch_forcing(box, "2024-01-01", "2024-01-01", cache=cache)
    recent = drift_data.RECENT_WIND_URL
    drift_data.fetch_forcing(box, "2024-01-01", "2024-01-01", cache=cache, wind_url=recent)
    assert calls == [drift_data.MARINE_URL, drift_data.ARCHIVE_URL, drift_data.MARINE_URL, recent]
