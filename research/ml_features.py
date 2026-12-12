"""Past-only features for one TOTO draw.

Every value used to score draw t is counted from draws before t. The draw being
scored is not an input.
"""

from __future__ import annotations

import numpy as np

WINDOWS = (5, 10, 30, 50, 100)
FEATURE_NAMES = (
    "number",
    "rate_5",
    "rate_10",
    "rate_30",
    "rate_50",
    "rate_100",
    "rate_all",
    "gap",
)
WARMUP = 100


def presence_matrix(numbers: np.ndarray) -> np.ndarray:
    presence = np.zeros((len(numbers), 49), dtype=np.float64)
    for index, row in enumerate(numbers):
        presence[index, row - 1] = 1.0
    return presence


def build_feature_cube(numbers: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return X with one row-block per scoreable moment, including the next draw.

    X[t] predicts the draw at index t, for t = 0..len(numbers). The last block
    is the draw that has not happened yet. y[t] is the observed six for t < len.
    """
    count = len(numbers)
    presence = presence_matrix(numbers)
    cumulative = np.vstack([np.zeros(49), np.cumsum(presence, axis=0)])
    last_seen = np.full(49, -1, dtype=np.int32)
    gap = np.zeros((count + 1, 49), dtype=np.float64)
    for index in range(count + 1):
        unseen = last_seen < 0
        gap[index] = np.where(unseen, index + 1, index - last_seen).astype(np.float64)
        if index < count:
            last_seen[presence[index] > 0] = index
    features = np.zeros((count + 1, 49, len(FEATURE_NAMES)), dtype=np.float64)
    numbers_scale = (np.arange(1, 50, dtype=np.float64) / 49.0)
    for index in range(count + 1):
        seen = max(index, 1)
        column = 0
        features[index, :, column] = numbers_scale
        column += 1
        for window in WINDOWS:
            start = max(0, index - window)
            hits = cumulative[index] - cumulative[start]
            width = index - start
            features[index, :, column] = hits / width if width else 0.0
            column += 1
        features[index, :, column] = cumulative[index] / seen
        column += 1
        features[index, :, column] = np.minimum(gap[index] / 50.0, 4.0)
    return features, presence
