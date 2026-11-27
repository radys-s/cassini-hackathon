import numpy as np

from cassini.sar import compute_change_db


def test_compute_change_db_uses_power_ratio_and_masks_invalid_pixels():
    before = np.array([[1.0, 2.0, 0.0, np.nan]])
    after = np.array([[2.0, 1.0, 3.0, 4.0]])

    result = compute_change_db(before, after)

    np.testing.assert_allclose(result[0, :2], [10 * np.log10(2), 10 * np.log10(0.5)])
    assert np.isnan(result[0, 2:]).all()
