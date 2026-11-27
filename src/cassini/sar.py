"""Small Sentinel-1 SAR analysis helpers."""

import numpy as np


def compute_change_db(before: np.ndarray, after: np.ndarray) -> np.ndarray:
    """Return power-ratio change in dB, leaving invalid or nonpositive pixels masked as NaN."""
    valid = np.isfinite(before) & np.isfinite(after) & (before > 0) & (after > 0)
    change = np.full(before.shape, np.nan, dtype=np.float32)
    change[valid] = 10 * np.log10(after[valid] / before[valid])
    return change
