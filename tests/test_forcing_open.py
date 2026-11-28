from datetime import UTC, datetime

import numpy as np
import pytest

from cassini import forcing_open as fo


def test_hycom_dataset_follows_the_date():
    old = fo.hycom_datasets(datetime(2023, 11, 3, tzinfo=UTC), datetime(2023, 11, 5, tzinfo=UTC))
    assert old[1] == [
        ("GLBy0.08/expt_93.0/uv3z", "water_u"),
        ("GLBy0.08/expt_93.0/uv3z", "water_v"),
    ]
    new = fo.hycom_datasets(datetime(2025, 6, 9, tzinfo=UTC), datetime(2025, 6, 11, tzinfo=UTC))
    assert new[1] == [("ESPC-D-V02/u3z/2025", "water_u"), ("ESPC-D-V02/v3z/2025", "water_v")]
    with pytest.raises(ValueError):
        fo.hycom_datasets(datetime(2025, 12, 31, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC))


def test_read_gfs_sorts_a_north_to_south_reply_and_wraps_longitude():
    lines = [
        "time,latitude,longitude,ugrd10m,vgrd10m",
        "UTC,degrees_north,degrees_east,m s-1,m s-1",
    ]
    for stamp in ("2023-11-04T00:00:00Z", "2023-11-04T03:00:00Z"):
        for lat in (33.0, 32.5):
            for lon in (241.0, 241.5):
                lines.append(f"{stamp},{lat},{lon},{lat},{lon}")
    times, lats, lons, u, v = fo.read_gfs("\n".join(lines))
    assert times[1] - times[0] == 3 * 3600
    assert lats.tolist() == [32.5, 33.0]
    assert lons.tolist() == [-119.0, -118.5]
    assert u[0, :, 0].tolist() == [32.5, 33.0]  # u was set to the latitude
    assert v[1, 0, :].tolist() == [241.0, 241.5]  # v to the 0-360 longitude


def test_read_gfs_rejects_a_reply_with_missing_rows():
    text = "a\nb\n2023-11-04T00:00:00Z,33.0,241.0,1,1\n2023-11-04T00:00:00Z,32.5,241.5,1,1"
    with pytest.raises(ValueError):
        fo.read_gfs(text)


def test_regrid_is_linear_and_fills_land_from_the_nearest_sea_cell():
    t = np.array([0.0, 3600.0])
    lat = np.array([60.0, 61.0])
    lon = np.array([4.0, 5.0, 6.0])
    field = np.empty((2, 2, 3))
    field[0] = [[0.0, 1.0, 2.0], [0.0, 1.0, np.nan]]
    field[1] = field[0] + 10
    out = fo.regrid(
        t, lat, lon, field, np.array([1800.0]), np.array([60.0, 61.0]), np.array([4.5, 6.0, 9.0])
    )
    assert out.shape == (1, 2, 3)
    assert out[0, 0].tolist() == pytest.approx([5.5, 7.0, 7.0])  # half-way in time; edge beyond
    assert out[0, 1, 1] == pytest.approx(7.0)  # the land cell took the sea value south of it
