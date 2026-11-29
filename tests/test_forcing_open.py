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
