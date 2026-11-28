"""Uncertainty-aware spatial change triage for historical EO scenes."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime
from math import isfinite

import numpy as np


@dataclass(frozen=True)
class ChangeCandidate:
    """A connected region that merits analyst review."""

    id: int
    pixel_count: int
    pixel_bounds: tuple[int, int, int, int]
    area_m2: float
    mean_change: float
    max_change: float
    before_timestamp: str
    after_timestamp: str
    source: str
    spatial_resolution_m: float
    status: str = "unverified"


def _components(mask: np.ndarray) -> list[np.ndarray]:
    """Return 8-connected pixel coordinates for each true region."""
    seen = np.zeros(mask.shape, dtype=bool)
    regions: list[np.ndarray] = []
    for row, col in zip(*np.nonzero(mask), strict=True):
        if seen[row, col]:
            continue
        queue = deque([(int(row), int(col))])
        seen[row, col] = True
        cells: list[tuple[int, int]] = []
        while queue:
            r, c = queue.popleft()
            cells.append((r, c))
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    nr, nc = r + dr, c + dc
                    if (
                        0 <= nr < mask.shape[0]
                        and 0 <= nc < mask.shape[1]
                        and mask[nr, nc]
                        and not seen[nr, nc]
                    ):
                        seen[nr, nc] = True
                        queue.append((nr, nc))
        regions.append(np.asarray(cells, dtype=np.int32))
    return regions


def rank_changes(
    before: np.ndarray,
    after: np.ndarray,
    *,
    before_timestamp: datetime | str,
    after_timestamp: datetime | str,
    source: str,
    spatial_resolution_m: float,
    threshold: float,
    min_pixels: int = 4,
) -> list[dict]:
    """Rank coherent changes between aligned single-band scenes.

    The output describes leads for analyst review, not criminal acts or confirmed
    infrastructure.
    """
    if before.shape != after.shape or before.ndim != 2:
        raise ValueError("before and after must be aligned two-dimensional arrays")
    if (
        not isfinite(spatial_resolution_m)
        or spatial_resolution_m <= 0
        or not isfinite(threshold)
        or threshold <= 0
        or min_pixels < 1
    ):
        raise ValueError(
            "resolution and threshold must be finite and positive, min_pixels positive"
        )
    valid = np.isfinite(before) & np.isfinite(after)
    change = np.abs(after.astype(float) - before.astype(float))
    mask = valid & (change >= threshold)
    candidates: list[ChangeCandidate] = []
    for region in _components(mask):
        if len(region) < min_pixels:
            continue
        values = change[region[:, 0], region[:, 1]]
        candidates.append(
            ChangeCandidate(
                id=0,
                pixel_count=len(region),
                pixel_bounds=(
                    int(np.min(region[:, 1])),
                    int(np.min(region[:, 0])),
                    int(np.max(region[:, 1]) + 1),
                    int(np.max(region[:, 0]) + 1),
                ),
                area_m2=float(len(region) * spatial_resolution_m**2),
                mean_change=float(np.mean(values)),
                max_change=float(np.max(values)),
                before_timestamp=str(before_timestamp),
                after_timestamp=str(after_timestamp),
                source=source,
                spatial_resolution_m=spatial_resolution_m,
            )
        )
    candidates.sort(key=lambda item: (item.pixel_count, item.mean_change), reverse=True)
    return [asdict(item) | {"id": index} for index, item in enumerate(candidates, start=1)]
