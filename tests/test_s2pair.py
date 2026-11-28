from datetime import UTC, datetime

import numpy as np
import rasterio

from cassini import s2pair


def test_utm_epsg_for_prague_and_the_southern_hemisphere():
    assert s2pair.utm_epsg(14.42, 50.08) == 32633
    assert s2pair.utm_epsg(36.5, 45.0) == 32637
    assert s2pair.utm_epsg(-70.0, -33.0) == 32719


def test_target_grid_covers_the_bbox_and_snaps_to_ten_metres():
    bbox = (14.40, 50.06, 14.46, 50.10)
    transform, width, height = s2pair.target_grid(bbox, 32633)
    assert transform.a == 10 and transform.e == -10
    assert transform.c % 10 == 0 and transform.f % 10 == 0
    west, south, east, north = rasterio.warp.transform_bounds("EPSG:4326", "EPSG:32633", *bbox)
    assert transform.c <= west and transform.f >= north
    assert transform.c + width * 10 >= east
    assert transform.f - height * 10 <= south
    assert 400 < width < 460 and 430 < height < 470  # ~4.3 km x 4.5 km


def _item(scene_id, when, cloud, tile):
    return {
        "id": scene_id,
        "properties": {"datetime": when, "eo:cloud_cover": cloud, "grid:code": tile},
    }


def test_rank_scenes_prefers_time_then_cloud():
    target = datetime(2024, 5, 10, tzinfo=UTC)
    items = [
        _item("far", "2024-05-20T10:00:00Z", 0.0, "MGRS-33UVR"),
        _item("near", "2024-05-11T10:00:00Z", 15.0, "MGRS-33UVR"),
    ]
    assert s2pair.rank_scenes(items, target)[0]["id"] == "near"


def test_rank_scenes_keeps_the_partner_tile_when_asked():
    target = datetime(2024, 5, 10, tzinfo=UTC)
    items = [
        _item("other-tile", "2024-05-10T10:00:00Z", 0.0, "MGRS-33UUR"),
        _item("same-tile", "2024-05-14T10:00:00Z", 5.0, "MGRS-33UVR"),
    ]
    assert s2pair.rank_scenes(items, target, prefer_tile="MGRS-33UVR")[0]["id"] == "same-tile"


def test_scene_meta_marks_imagery_as_observed():
    meta = s2pair.scene_meta(_item("S2A_x", "2024-05-11T10:00:00Z", 3.0, "MGRS-33UVR"))
    assert meta["kind"] == "observed"
    assert meta["id"] == "S2A_x" and meta["tile"] == "MGRS-33UVR"


def test_write_geotiff_round_trips_data_names_and_tags(tmp_path):
    transform, width, height = s2pair.target_grid((14.40, 50.06, 14.41, 50.07), 32633)
    data = np.arange(2 * height * width, dtype=np.uint16).reshape(2, height, width)
    path = tmp_path / "x" / "before.tif"
    s2pair.write_geotiff(path, data, transform, "EPSG:32633", ["red", "nir"], {"id": "S2A_x"})
    with rasterio.open(path) as src:
        assert src.crs.to_epsg() == 32633
        assert src.transform == transform
        assert src.descriptions == ("red", "nir")
        assert src.tags()["id"] == "S2A_x"
        assert np.array_equal(src.read(), data)


def test_read_on_grid_aligns_a_shifted_raster(tmp_path):
    """A raster on another grid comes back on the target grid: same shape and origin."""
    src_transform = rasterio.transform.from_origin(458000, 5550000, 20, 20)
    data = np.full((1, 200, 200), 7, dtype=np.uint16)
    path = tmp_path / "scl.tif"
    s2pair.write_geotiff(path, data, src_transform, "EPSG:32633", ["scl"], {})
    transform, width, height = s2pair.target_grid((14.44, 50.07, 14.45, 50.08), 32633)
    out = s2pair.read_on_grid(str(path), 32633, transform, width, height, nearest=True)
    assert out.shape == (height, width)
    assert (out == 7).all()


def test_masked_band_hides_nodata_and_cloud(tmp_path):
    stack = np.array([[[0, 500], [600, 700]], [[0, 50], [60, 70]]], dtype=np.uint16)
    cloud = np.array([[False, False], [True, False]])
    layer = s2pair.masked_band(stack, ["red", "nir"], "red", cloud)
    assert layer.dtype == np.float32
    assert np.isnan(layer[0, 0]) and np.isnan(layer[1, 0])
    assert layer[0, 1] == 500 and layer[1, 1] == 700

    transform, _, _ = s2pair.target_grid((14.40, 50.06, 14.41, 50.07), 32633)
    path = tmp_path / "before_red.tif"
    s2pair.write_single_band(path, layer, transform, "EPSG:32633", "red", {"id": "S2A_x"})
    with rasterio.open(path) as src:
        assert src.count == 1 and src.dtypes[0] == "float32"
        assert np.isnan(src.nodata)
        assert np.isnan(src.read(1)[0, 0])


def test_native_epsg_reads_both_stac_spellings():
    assert s2pair.native_epsg({"proj:epsg": 32634}) == 32634
    assert s2pair.native_epsg({"proj:code": "EPSG:32634"}) == 32634
    assert s2pair.native_epsg({}) is None
