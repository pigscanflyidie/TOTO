"""Checks that do not retune the models or score a new idea on the reserved draws.

Pattern tests describe the archive. Ablation, windows, depth, and walk-forward
blocks are scored only on draws before the reserved test stretch.
"""

from __future__ import annotations

import numpy as np
from scipy.stats import binom, chi2

PAIR_P = 30 / 2352
TRIPLET_P = 120 / 110544
PAIR_COUNT = 49 * 48 // 2
TRIPLET_COUNT = 49 * 48 * 47 // 6


def bh_adjust(p_values: np.ndarray) -> np.ndarray:
    """Benjamini-Hochberg adjusted p-values, in the original order."""
    values = np.asarray(p_values, dtype=float)
    order = np.argsort(values)
    ranked = values[order]
    count = len(values)
    adjusted = ranked * count / np.arange(1, count + 1)
    adjusted = np.minimum.accumulate(adjusted[::-1])[::-1]
    adjusted = np.clip(adjusted, 0, 1)
    result = np.empty(count, dtype=float)
    result[order] = adjusted
    return result


def doubled_tail(counts: np.ndarray, draws: int, probability: float) -> np.ndarray:
    """Two-sided p-values by doubling the smaller tail. Conservative when the tails differ."""
    upper = binom.sf(counts - 1, draws, probability)
    lower = binom.cdf(counts, draws, probability)
    return np.clip(2 * np.minimum(upper, lower), 0, 1)


def fair_presence(generator: np.random.Generator, simulations: int, draws: int) -> np.ndarray:
    noise = generator.random((simulations, draws, 49))
    chosen = np.argpartition(noise, 5, axis=2)[:, :, :6]
    presence = np.zeros((simulations, draws, 49), dtype=np.float32)
    sim_index = np.arange(simulations)[:, None, None]
    draw_index = np.arange(draws)[None, :, None]
    presence[sim_index, draw_index, chosen] = 1
    return presence


def frequency_chi_square(presence: np.ndarray) -> float:
    totals = presence.sum(axis=-2)
    expected = totals.sum(axis=-1, keepdims=True) / 49
    return float(np.sum((totals - expected) ** 2 / expected, axis=-1)) if totals.ndim == 1 else np.sum((totals - expected) ** 2 / expected, axis=-1)


def entropy_bits(presence: np.ndarray) -> float | np.ndarray:
    totals = presence.sum(axis=-2)
    shares = totals / totals.sum(axis=-1, keepdims=True)
    logged = np.log2(np.maximum(shares, 1e-15))
    return -np.sum(shares * logged, axis=-1)


def lag1(series: np.ndarray) -> np.ndarray:
    """Lag-1 correlation. series is (..., time)."""
    centered = series - series.mean(axis=-1, keepdims=True)
    denom = np.sum(centered**2, axis=-1)
    numer = np.sum(centered[..., :-1] * centered[..., 1:], axis=-1)
    return numer / np.maximum(denom, 1e-12)


def max_abs_lag1(presence: np.ndarray) -> float | np.ndarray:
    values = lag1(np.swapaxes(presence, -1, -2))
    return np.max(np.abs(values), axis=-1)


def spectral_peak(presence: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Share of non-DC power in the strongest bin, and that bin's period in draws."""
    centered = presence - presence.mean(axis=-2, keepdims=True)
    spectrum = np.abs(np.fft.rfft(centered, axis=-2)) ** 2
    spectrum[..., 0] = 0
    total = spectrum.sum(axis=-2)
    peak = spectrum.max(axis=-2)
    share = peak / np.maximum(total, 1e-12)
    if presence.ndim == 2:
        number = int(np.argmax(share))
        bin_index = int(np.argmax(spectrum[:, number]))
        period = presence.shape[0] / bin_index if bin_index else 0
        return share, np.array([number + 1, period])
    return share, spectrum.argmax(axis=-2)


def odd_chi_square(presence: np.ndarray, expected: np.ndarray) -> float | np.ndarray:
    odds = (np.arange(1, 50) % 2) == 1
    counts = presence[..., odds].sum(axis=-1)
    if counts.ndim == 1:
        observed = np.bincount(counts.astype(int), minlength=7)[:7].astype(float)
        return float(np.sum((observed - expected) ** 2 / expected))
    observed = np.stack([np.bincount(row.astype(int), minlength=7)[:7] for row in counts]).astype(float)
    return np.sum((observed - expected) ** 2 / expected, axis=-1)


def odd_expected(draws: int) -> np.ndarray:
    from math import comb

    total = comb(49, 6)
    expected = np.zeros(7)
    for odds in range(7):
        evens = 6 - odds
        if evens < 0 or evens > 24 or odds > 25:
            continue
        expected[odds] = draws * comb(25, odds) * comb(24, evens) / total
    return expected


def upper_tail(observed: float, null: np.ndarray) -> float:
    return float((1 + np.sum(null >= observed)) / (1 + len(null)))


def analytic_frequency_p(statistic: float) -> float:
    return float(chi2.sf(statistic, 48))
