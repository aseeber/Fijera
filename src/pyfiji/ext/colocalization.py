"""NOT A TRANSCRIPTION — cleanroom Layer-B 2D/3D fluorescence colocalization suite.

Implemented in 100% pure NumPy and Python stdlib (no SciPy, scikit-image, or PySide6):
  * `ColocResult`: summary dataclass of intensity-correlation, Manders, and Costes metrics.
  * `pearson_r`: zero-variance-safe Pearson correlation coefficient in `[-1.0, 1.0]`.
  * `manders_coefficients`: Manders M1/M2 (unthresholded and thresholded `tM1`/`tM2`,
    supporting both standard Coloc 2 single-channel gating and joint-threshold gating).
  * `li_icq`: Li's Intensity Correlation Quotient in `[-0.5, 0.5]`.
  * `costes_threshold`: orthogonal/Deming (TLS) regression + descending scan along the regression
    line to separate correlated signal from uncorrelated background (`r_below <= 0`).
  * `costes_significance`: Costes spatial PSF-sized block-shuffling significance test in
    2D and 3D using deterministic `np.random.default_rng(seed)`.
  * `cytofluorogram`: 2D joint intensity histogram `(hist2d, ch1_edges, ch2_edges)`.
  * `colocalize`: high-level entry point accepting 2D/3D `np.ndarray` or `ImagePlus` plus
    optional boolean `mask` and/or ImageJ `Roi`.
  * `coloc_to_results_table`: exports `ColocResult` metrics into an ImageJ `ResultsTable`.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

import numpy as np

from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import Roi

__all__ = [
    "ColocResult",
    "coloc_to_results_table",
    "colocalize",
    "costes_significance",
    "costes_threshold",
    "cytofluorogram",
    "li_icq",
    "manders_coefficients",
    "pearson_r",
]


@dataclass
class ColocResult:
    """Summary of colocalization metrics computed by :func:`colocalize`."""

    pearson_r: float
    pearson_above_threshold: float
    manders_m1: float
    manders_m2: float
    manders_tM1: float
    manders_tM2: float
    li_icq: float
    costes_threshold_ch1: float
    costes_threshold_ch2: float
    costes_slope: float
    costes_intercept: float
    costes_p_value: float | None
    costes_n_randomizations: int
    n_pixels: int
    mask_pixels: int


def _extract_masked_vectors(
    ch1: Any,
    ch2: Any,
    mask: Any = None,
    *,
    preserve_dtype: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """Validate matching shapes and extract masked vectors, retaining integers for ICQ."""
    dtype = None if preserve_dtype else np.float64
    arr1 = np.asarray(ch1, dtype=dtype)
    arr2 = np.asarray(ch2, dtype=dtype)
    if arr1.shape != arr2.shape:
        raise ValueError(
            f"ch1 shape {arr1.shape} does not match ch2 shape {arr2.shape}"
        )
    if mask is None:
        return arr1.ravel(), arr2.ravel()
    m = np.asarray(mask, dtype=bool)
    if m.shape != arr1.shape:
        raise ValueError(
            f"mask shape {m.shape} does not match image shape {arr1.shape}"
        )
    return arr1[m], arr2[m]


def _sum_factor(peak: float, size: int) -> float:
    """Leave room for a sum of up to size differences, each bounded by 2 * peak."""
    if peak >= np.finfo(np.float64).max / (2 * size):
        # A power-of-two scale preserves the low bits of large nearby values.
        return math.ldexp(1.0, -size.bit_length() - 1)
    return 1.0


def _intensity_scale(peak: float) -> float:
    """Rescale extreme intensities without rounding normal binary64 values."""
    if not math.isfinite(peak) or peak == 0.0 or 1e-100 <= peak <= 1e100:
        return 1.0
    # Keep both the scale and its reciprocal normal, even at float64 limits.
    _, exponent = math.frexp(peak)
    return math.ldexp(1.0, max(-990, min(exponent, 990)))


def _exact_counts(
    x: np.ndarray, y: np.ndarray, peak: float,
) -> tuple[np.ndarray, np.ndarray, float] | None:
    """Recover a common count unit only if it reproduces every intensity exactly."""
    if not 0.0 < peak < math.inf:
        return None

    limit = 65535
    if peak <= limit and peak.is_integer() and all(np.array_equal(a, np.rint(a)) for a in (x, y)):
        return None  # Already in counts.

    # For up to 16-bit counts, each intensity / peak has a denominator
    # dividing peak_count. Refine it using the least well represented pixel.
    # Each refinement at least doubles the candidate, limiting the passes.
    peak_count = 1
    for channel in (x, y):
        while True:
            with np.errstate(under="ignore"):
                scaled = channel / peak * peak_count
            value = float(channel[np.argmax(np.abs(scaled - np.rint(scaled)))])
            if not math.isfinite(value):
                return None
            ratio = Fraction(value / peak).limit_denominator(limit)
            refined = math.lcm(peak_count, ratio.denominator)
            if refined == peak_count:
                break
            peak_count = refined
            if peak_count > limit:
                return None

    unit = peak / peak_count
    if unit == 1.0:
        return None
    # Dividing the rounded peak can miss the original unit by one ULP.
    for step in (unit, math.nextafter(unit, 0.0), math.nextafter(unit, math.inf)):
        if step * peak_count != peak:
            continue
        with np.errstate(under="ignore", over="ignore"):
            cx = np.rint(x / step)
            cy = np.rint(y / step)
            if np.array_equal(cx * step, x) and np.array_equal(cy * step, y):
                return cx, cy, step
    return None


def _shift_from_min(values: np.ndarray) -> np.ndarray:
    """Remove a channel offset while leaving enough range to sum the differences."""
    low = float(values.min())
    factor = _sum_factor(max(abs(low), abs(float(values.max()))), values.size)
    if factor != 1.0:
        return values * factor - low * factor
    return values - low


@dataclass(frozen=True)
class _PearsonTerms:
    """Normalized deviations and scalar terms shared by all permutations."""

    ux: np.ndarray
    uy: np.ndarray
    correction: float
    denom: float
    zero_tol: float

    def correlation(self, dot: float) -> float:
        sxy = dot - self.correction
        if abs(sxy) <= self.zero_tol:
            return 0.0
        r = sxy / self.denom
        if not math.isfinite(r):
            return 0.0
        return max(-1.0, min(1.0, r))


def _prepare_pearson(x: np.ndarray, y: np.ndarray) -> _PearsonTerms | None:
    """Prepare 1D float64 channels once, returning None for degenerate inputs."""
    n = x.size
    if n < 2:
        return None
    with np.errstate(invalid="ignore", over="ignore"):
        ux = _shift_from_min(x)
        uy = _shift_from_min(y)
        if not np.any(ux != 0.0) or not np.any(uy != 0.0):
            return None
        ux -= float(np.mean(ux))
        uy -= float(np.mean(uy))
        # Unit peak deviations bound every product and preserve tiny signals.
        ux /= np.max(np.abs(ux))
        uy /= np.max(np.abs(uy))
    # Keep the residual sums in their original order even when shuffling blocks.
    sux = float(np.sum(ux))
    suy = float(np.sum(uy))
    inv_n = 1.0 / float(n)
    sxx = float(np.dot(ux, ux)) - sux * sux * inv_n
    syy = float(np.dot(uy, uy)) - suy * suy * inv_n
    if sxx <= 0.0 or syy <= 0.0:
        return None
    denom = math.sqrt(sxx * syy)
    if denom <= 0.0 or not math.isfinite(denom):
        return None
    return _PearsonTerms(ux, uy, sux * suy * inv_n, denom, 32.0 * np.finfo(np.float64).eps * denom)


def _pearson_1d(x: np.ndarray, y: np.ndarray) -> float:
    """Compute Pearson correlation on 1D `float64` vectors, returning `0.0` on degenerate inputs."""
    terms = _prepare_pearson(x, y)
    if terms is None:
        return 0.0
    return terms.correlation(float(np.dot(terms.ux, terms.uy)))


def pearson_r(
    ch1: Any,
    ch2: Any,
    mask: Any = None,
) -> float:
    """Compute Pearson's correlation coefficient between `ch1` and `ch2`.

    Returns `0.0` cleanly when fewer than 2 pixels are selected or when either
    channel has zero variance within `mask`.
    """
    x, y = _extract_masked_vectors(ch1, ch2, mask=mask)
    return _pearson_1d(x, y)


def manders_coefficients(
    ch1: Any,
    ch2: Any,
    threshold1: float = 0.0,
    threshold2: float = 0.0,
    mask: Any = None,
    *,
    joint_threshold: bool = False,
) -> tuple[float, float]:
    """Compute Manders' overlap split coefficients `(M1, M2)` (or `(tM1, tM2)`).

    With `joint_threshold=False` (default, matching Fiji Coloc 2):
      * `M1 = sum(ch1 where ch1 > 0 and ch2 > threshold2) / sum(ch1 where ch1 > 0)`
      * `M2 = sum(ch2 where ch2 > 0 and ch1 > threshold1) / sum(ch2 where ch2 > 0)`

    With `joint_threshold=True` (strict dual-channel gating above both thresholds):
      * `tM1 = sum(ch1 where ch1 > threshold1 and ch2 > threshold2 and ch1 > 0) / sum(ch1 where ch1 > 0)`
      * `tM2 = sum(ch2 where ch1 > threshold1 and ch2 > threshold2 and ch2 > 0) / sum(ch2 where ch2 > 0)`

    When `threshold1 == 0.0` and `threshold2 == 0.0`, both modes produce the same
    unthresholded Manders M1/M2 values. Returns `0.0` for a channel whose positive
    intensity sum within `mask` is `<= 0.0`.
    """
    x, y = _extract_masked_vectors(ch1, ch2, mask=mask)
    if x.size == 0:
        return (0.0, 0.0)

    def fraction(channel: np.ndarray, gate: np.ndarray) -> float:
        positive = channel > 0.0
        signal = channel[positive]
        if not signal.size:
            return 0.0
        peak = float(signal.max())
        scale = _intensity_scale(peak)
        if scale != 1.0:
            signal /= scale
        ratio = float(np.sum(signal[gate[positive]])) / float(np.sum(signal))
        return max(0.0, min(1.0, ratio))

    gate1 = y > float(threshold2)
    gate2 = x > float(threshold1)
    if joint_threshold:
        gate1 = gate2 = gate1 & gate2
    # Gate in the original units. The count spacing cancels from both sums.
    peak = max(float(np.max(np.abs(x))), float(np.max(np.abs(y))))
    counts = _exact_counts(x, y, peak)
    if counts is not None:
        x, y, _ = counts
    return fraction(x, gate1), fraction(y, gate2)


def _integer_deviations(
    values: np.ndarray, groups: tuple[np.ndarray, np.ndarray] | None = None
) -> np.ndarray:
    """Exact N*x - sum(x), optionally per label, with a common offset removed."""
    low = int(values.min())
    span = int(values.max()) - low
    max_count = values.size if groups is None else int(groups[1].max())
    if max_count * span > np.iinfo(np.int64).max:
        shifted = values.astype(object) - low
    elif values.dtype.kind == "u":
        # Subtract before casting when even the smallest value exceeds int64.
        shifted = (values - values.min()).astype(np.int64)
    else:
        shifted = values.astype(np.int64) - low
    if groups is None:
        return values.size * shifted - shifted.sum()
    inv, counts = groups
    totals = np.zeros(counts.size, dtype=shifted.dtype)
    np.add.at(totals, inv, shifted)
    return counts[inv] * shifted - totals[inv]


def _float_icq_signs(shifted: np.ndarray, mean: float | np.ndarray) -> np.ndarray:
    """Ignore only local rounding error at the shifted mean."""
    tol = (4 * np.finfo(np.float64).eps) * np.maximum(shifted, mean)
    delta = shifted - mean
    return (delta > tol).astype(np.int8) - (delta < -tol).astype(np.int8)


def _icq_signs(values: np.ndarray) -> np.ndarray:
    if values.dtype.kind in "biu":
        return np.sign(_integer_deviations(values)).astype(np.int8)
    arr = np.asarray(values, dtype=np.float64)
    if not np.isfinite(arr).all():
        with np.errstate(invalid="ignore"):
            diff = arr - float(np.mean(arr))
            return (diff > 0.0).astype(np.int8) - (diff < 0.0).astype(np.int8)
    shifted = _shift_from_min(arr)
    mean = math.fsum(shifted) / values.size
    return _float_icq_signs(shifted, mean)


def li_icq(
    ch1: Any,
    ch2: Any,
    mask: Any = None,
) -> float:
    """Compute Li's Intensity Correlation Quotient (ICQ) in `[-0.5, 0.5]`.

    Computed as `count((ch1 - mean1) * (ch2 - mean2) > 0) / N - 0.5` over pixels
    in `mask`. Returns `0.0` when `mask` is empty or either channel has zero variance.
    """
    x, y = _extract_masked_vectors(ch1, ch2, mask=mask, preserve_dtype=True)
    if not x.size or x.min() == x.max() or y.min() == y.max():
        return 0.0
    sx = _icq_signs(x)
    sy = _icq_signs(y)
    return np.count_nonzero((sx != 0) & (sx == sy)) / x.size - 0.5


def _tls_regression(x: np.ndarray, y: np.ndarray) -> tuple[float, float, float, float, float]:
    """Compute orthogonal / Deming (lambda=1) linear regression `y = slope * x + intercept`.

    Returns `(slope, intercept, s_xx, s_yy, s_xy)`.
    """
    with np.errstate(invalid="ignore", over="ignore"):
        x_off = float(np.min(x))
        y_off = float(np.min(y))
        x0 = x - x_off
        y0 = y - y_off
        if x0.size <= 4096:
            m_x0 = math.fsum(x0.tolist()) / x0.size
            m_y0 = math.fsum(y0.tolist()) / y0.size
        else:
            m_x0 = float(np.mean(x0))
            m_y0 = float(np.mean(y0))
        mean_x = x_off + m_x0
        mean_y = y_off + m_y0
        dx = x0 - m_x0
        dy = y0 - m_y0

        peak_x = float(np.max(np.abs(dx)))
        peak_y = float(np.max(np.abs(dy)))
    if not (math.isfinite(peak_x) and math.isfinite(peak_y)):
        return (math.nan, math.nan, math.nan, math.nan, math.nan)
    if peak_x <= 0.0 or peak_y <= 0.0:
        return (1.0, mean_y - mean_x, 0.0, 0.0, 0.0)

    # Keep normal-range dot products unscaled so exact symmetry (slope == 1.0) is preserved.
    # For small arrays, exact-rounded math.fsum avoids BLAS SIMD summation-order asymmetry.
    if 1e-100 <= peak_x <= 1e100 and 1e-100 <= peak_y <= 1e100:
        if dx.size <= 4096:
            s_xx = math.fsum((dx * dx).tolist())
            s_yy = math.fsum((dy * dy).tolist())
            s_xy = math.fsum((dx * dy).tolist())
        else:
            s_xx = float(np.dot(dx, dx))
            s_yy = float(np.dot(dy, dy))
            s_xy = float(np.dot(dx, dy))
        if s_xy == 0.0:
            return (0.0, mean_y, s_xx, s_yy, 0.0)
        diff = s_yy - s_xx
        disc = math.hypot(diff, 2.0 * s_xy)
        if diff >= 0.0:
            slope = (diff + disc) / (2.0 * s_xy)
        else:
            slope = (2.0 * s_xy) / (disc - diff)
        return (slope, mean_y - slope * mean_x, s_xx, s_yy, s_xy)

    ux = dx / peak_x
    uy = dy / peak_y
    u_xx = float(np.dot(ux, ux))
    u_yy = float(np.dot(uy, uy))
    u_xy = float(np.dot(ux, uy))
    if u_xy == 0.0:
        return (0.0, mean_y, u_xx, u_yy, 0.0)

    scale = max(peak_x, peak_y)
    rx = peak_x / scale
    ry = peak_y / scale
    if rx > 1e-150 and ry > 1e-150:
        s_xx = (rx * rx) * u_xx
        s_yy = (ry * ry) * u_yy
        s_xy = (rx * ry) * u_xy
        diff = s_yy - s_xx
        disc = math.hypot(diff, 2.0 * s_xy)
        if diff >= 0.0:
            slope = (diff + disc) / (2.0 * s_xy)
        else:
            slope = (2.0 * s_xy) / (disc - diff)
    elif rx <= 1e-150:
        slope = (peak_y / peak_x) * (u_yy / u_xy)
    else:
        slope = (peak_y / peak_x) * (u_xy / u_xx)
    intercept = mean_y - slope * mean_x
    return (slope, intercept, u_xx, u_yy, u_xy)


def _narrow_float_entry(raw: np.ndarray, f64: np.ndarray) -> np.ndarray:
    """First float64 scalar `t` for which `raw <= float(t)` holds under NEP-50."""
    if raw.dtype.kind != "f" or raw.dtype.itemsize >= 8:
        return f64
    dt = raw.dtype.type
    with np.errstate(under="ignore", over="ignore", invalid="ignore"):
        prev = np.nextafter(raw, dt(-np.inf))
        mid = 0.5 * (prev.astype(np.float64) + f64)
        # IEEE-754 round-to-nearest-even flips from prev to raw at the exact midpoint;
        # if the tie rounds down to prev, the first float64 rounding to raw is nextafter(mid, +inf).
        entry = np.where(mid.astype(raw.dtype) < raw, np.nextafter(mid, np.inf), mid)
        return np.where(np.isfinite(prev), entry, f64)


def _costes_events(x: np.ndarray, y: np.ndarray, slope: float, intercept: float) -> np.ndarray:
    """First representable t including each pixel under the forward OR predicate."""
    with np.errstate(over="ignore", under="ignore"):
        key = np.minimum(x, (y - intercept) / slope)
        # Division need not invert the rounded multiply and add. Check both
        # sides of each event and correct the common one-ULP discrepancies.
        prev = np.nextafter(key, -np.inf)
        too_low = (key < x) & (slope * key + intercept < y)
        too_high = slope * prev + intercept >= y
        key[too_low] = np.nextafter(key[too_low], np.inf)
        key[too_high] = prev[too_high]
        prev = np.nextafter(key, -np.inf)
        unresolved = ((key < x) & (slope * key + intercept < y)) | (slope * prev + intercept >= y)
        if np.any(unresolved):
            # A large intercept can create a plateau many ULPs wide. Search
            # the ordered float64 magnitudes for its exact edge (at most 63
            # steps). Only the channel-2 predicate is being inverted here.
            target = y[unresolved]
            positive = target > intercept
            lo = np.zeros(target.size, dtype=np.int64)
            hi = np.full(target.size, np.inf).view(np.int64)
            while np.any(hi - lo > 1):
                mid = lo + (hi - lo) // 2
                magnitude = mid.view(np.float64)
                t = np.where(positive, magnitude, -magnitude)
                included = slope * t + intercept >= target
                increase = positive != included
                lo = np.where(increase, mid, lo)
                hi = np.where(increase, hi, mid)
            edge = np.where(positive, hi.view(np.float64), -lo.view(np.float64))
            key[unresolved] = np.minimum(x[unresolved], edge)
    return key


def _compensated_prefix(values: np.ndarray) -> np.ndarray:
    """Recover the rounding residual of each cumulative addition with TwoSum."""
    sums = np.cumsum(values)
    prev = sums[:-1]
    increment = sums[1:] - prev
    errors = (prev - (sums[1:] - increment)) + (values[1:] - increment)
    sums[1:] += np.cumsum(errors)
    return sums


def _costes_candidates(keys: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Find nonpositive Pearson prefixes just before distinct sorted events."""
    # Prefix lengths 0 and 1 always qualify. For k >= 2 use Welford's
    # covariance updates, shifting the first sample to zero in each channel.
    # This avoids subtracting squared means and keeps constant prefixes exact.
    candidates = np.ones(keys.size, dtype=bool)
    candidates[1:] = keys[1:] != keys[:-1]
    if keys.size > 2:
        counts = np.arange(1, keys.size - 1, dtype=np.float64)

        def increments(values: np.ndarray) -> np.ndarray:
            shifted = values[:-1] - values[0]
            # The largest event can be a bright outlier. Keep the remaining
            # prefix products in range even if every other signal is tiny.
            peak = float(np.max(np.abs(shifted)))
            if 0.0 < peak < 1e-100 or peak > 1e100:
                shifted /= peak
            return shifted[1:] - _compensated_prefix(shifted[:-1]) / counts

        dx = increments(x)
        dy = increments(y)
        weight = counts / (counts + 1.0)
        xx = _compensated_prefix(weight * dx * dx)
        yy = _compensated_prefix(weight * dy * dy)
        xy = _compensated_prefix(weight * dx * dy)
        candidates[2:] &= xy <= 32.0 * np.finfo(np.float64).eps * np.sqrt(xx) * np.sqrt(yy)
    return np.flatnonzero(candidates)[::-1]


def _restore_threshold(value: float, event: float, scale: float) -> float:
    """Keep a strict cut below the next event when converting back to image units."""
    # Scaling a predecessor directly can land on the event or skip a float.
    if math.isfinite(event) and value == math.nextafter(event, -math.inf):
        return math.nextafter(event * scale, -math.inf)
    threshold = value * scale
    if threshold / scale > value:
        return math.nextafter(threshold, -math.inf)
    return threshold


def costes_threshold(
    ch1: Any,
    ch2: Any,
    mask: Any = None,
) -> tuple[float, float, float, float]:
    """Estimate automatic Costes (2004) intensity thresholds `(t1, t2, slope, intercept)`.

    Fits orthogonal (Total Least Squares / Deming) regression `ch2 = slope * ch1 + intercept`
    on signal pixels within `mask`, then scans down the regression line to find the
    highest threshold pair for which pixels below threshold
    (`(ch1 <= t1) | (ch2 <= t2)`) have Pearson `r <= 0.0`. Both cuts stay strictly
    below the next event, even if projecting `t1` rounds onto that event in channel 2.

    Handles degenerate, flat, and negatively correlated inputs safely without raising.
    """
    x_raw, y_raw = _extract_masked_vectors(ch1, ch2, mask=mask, preserve_dtype=True)
    x = np.asarray(x_raw, dtype=np.float64)
    y = np.asarray(y_raw, dtype=np.float64)
    n = x.size
    if n == 0:
        return (0.0, 0.0, 1.0, 0.0)

    x_min = float(np.min(x))
    x_max = float(np.max(x))
    y_min = float(np.min(y))
    y_max = float(np.max(y))

    if n < 2 or x_min == x_max or y_min == y_max:
        return (x_min, y_min, 1.0, y_min - x_min)

    # A common scale preserves the orthogonal fit. Keep the intercept and
    # all line evaluations in these units, even if the reported intercept
    # itself is outside float64 range.
    peak = max(abs(x_min), abs(x_max), abs(y_min), abs(y_max))
    counts = _exact_counts(x, y, peak)
    if counts is not None:
        xs, ys, scale = counts
    else:
        scale = _intensity_scale(peak)
        xs, ys = (x, y) if scale == 1.0 else (x / scale, y / scale)

    # Prefer positive-signal pixels when non-negative images contain exact zero background,
    # provided the nonzero subset itself has positive variance in both channels.
    reg_x, reg_y = xs, ys
    if x_min >= 0.0 and y_min >= 0.0:
        nz = (x > 0.0) | (y > 0.0)
        nz_count = int(np.count_nonzero(nz))
        if 2 <= nz_count < n:
            cand_x = xs[nz]
            cand_y = ys[nz]
            if float(np.min(cand_x)) < float(np.max(cand_x)) and float(np.min(cand_y)) < float(np.max(cand_y)):
                reg_x, reg_y = cand_x, cand_y

    def fit(a: np.ndarray, b: np.ndarray) -> tuple[float, float, bool]:
        slope, intercept, _, _, s_xy = _tls_regression(a, b)
        usable = s_xy > 0.0 and 0.0 < slope < math.inf and math.isfinite(intercept)
        return slope, intercept, usable

    overall_r = _pearson_1d(x, y)
    slope, intercept, usable = fit(reg_x, reg_y)
    # Only a failed fit in scaled units warrants including the background.
    if reg_x is not xs and overall_r > 0.0 and not usable:
        slope, intercept, usable = fit(xs, ys)

    # Without a usable positive-slope line, place thresholds at the upper bound.
    if not usable or overall_r <= 0.0:
        return (x_max, y_max, slope, intercept * scale)

    # Membership is monotone, but Pearson's sign can change multiple times.
    # Sort once and evaluate all tied transitions with linear prefix work.
    x_eff = _narrow_float_entry(x_raw, x)
    y_eff = _narrow_float_entry(y_raw, y)
    if scale != 1.0:
        x_eff = xs if x_eff is x else x_eff / scale
        y_eff = ys if y_eff is y else y_eff / scale
    keys = _costes_events(x_eff, y_eff, slope, intercept)
    order = np.argsort(keys, kind="stable")
    keys = keys[order]
    for count in _costes_candidates(keys, xs[order], ys[order]):
        x_event = float(keys[count])
        y_event = slope * x_event + intercept
        t1 = math.nextafter(x_event, -math.inf)
        t2 = slope * t1 + intercept
        # A step below the X event can round back onto the Y event.
        if math.isfinite(y_event) and t2 >= y_event:
            t2 = math.nextafter(y_event, -math.inf)
        if scale != 1.0:
            t1 = _restore_threshold(t1, x_event, scale)
            t2 = _restore_threshold(t2, y_event, scale)
        below_raw = (x_raw <= t1) | (y_raw <= t2)
        if pearson_r(x, y, mask=below_raw) <= 0.0:
            below_f64 = (x <= t1) | (y <= t2)
            if np.array_equal(below_raw, below_f64) or pearson_r(x, y, mask=below_f64) <= 0.0:
                return (t1, t2, slope, intercept * scale)

    raise AssertionError("The empty Costes prefix must have zero correlation")


def _resolve_block_shape(
    shape: tuple[int, ...],
    psf_radius: int | Sequence[int],
) -> tuple[int, ...]:
    """Normalize `psf_radius` into per-axis block sizes clamped to `shape`."""
    if isinstance(psf_radius, (int, np.integer)):
        raw = (int(psf_radius),) * len(shape)
    else:
        raw = tuple(int(v) for v in psf_radius)
        if len(raw) != len(shape):
            raise ValueError(
                f"psf_radius length {len(raw)} does not match image ndim {len(shape)}"
            )
    for v in raw:
        if v < 1:
            raise ValueError(f"psf_radius entries must be >= 1; got {psf_radius!r}")
    return tuple(min(v, dim) for v, dim in zip(raw, shape, strict=False))


def _shuffle_ch2_blocks_unmasked(
    arr2: np.ndarray,
    block_shape: tuple[int, ...],
    rng: np.random.Generator,
) -> np.ndarray:
    """Shuffle `arr2` in PSF-sized spatial blocks (plus remainder voxels) without a mask."""
    ndim = arr2.ndim
    counts = tuple(dim // b for dim, b in zip(arr2.shape, block_shape, strict=False))
    n_blocks = 1
    for c in counts:
        n_blocks *= c

    # If the block grid has fewer than 2 blocks, shrink block_shape down toward 1 until >= 2 blocks.
    eff_b = list(block_shape)
    while n_blocks < 2 and any(b > 1 for b in eff_b):
        max_axis = max(range(ndim), key=lambda ax: eff_b[ax])
        eff_b[max_axis] = max(1, eff_b[max_axis] // 2)
        counts = tuple(dim // b for dim, b in zip(arr2.shape, eff_b, strict=False))
        n_blocks = 1
        for c in counts:
            n_blocks *= c

    if n_blocks < 2:
        return rng.permutation(arr2.ravel()).reshape(arr2.shape)

    core_slices = tuple(slice(0, c * b) for c, b in zip(counts, eff_b, strict=False))
    out = arr2.copy()

    if ndim == 2:
        ny, nx = counts
        by, bx = eff_b
        blocks = out[core_slices].reshape(ny, by, nx, bx).transpose(0, 2, 1, 3).reshape(n_blocks, by, bx)
        perm = rng.permutation(n_blocks)
        out[core_slices] = blocks[perm].reshape(ny, nx, by, bx).transpose(0, 2, 1, 3).reshape(ny * by, nx * bx)
    else:
        nz, ny, nx = counts
        bz, by, bx = eff_b
        blocks = (
            out[core_slices]
            .reshape(nz, bz, ny, by, nx, bx)
            .transpose(0, 2, 4, 1, 3, 5)
            .reshape(n_blocks, bz, by, bx)
        )
        perm = rng.permutation(n_blocks)
        out[core_slices] = (
            blocks[perm]
            .reshape(nz, ny, nx, bz, by, bx)
            .transpose(0, 3, 1, 4, 2, 5)
            .reshape(nz * bz, ny * by, nx * bx)
        )

    # Shuffle any edge remainder voxels outside the full-block core so all pixels randomize.
    if any(c * b < dim for c, b, dim in zip(counts, eff_b, arr2.shape, strict=False)):
        rem_mask = np.ones(arr2.shape, dtype=bool)
        rem_mask[core_slices] = False
        rem_vals = out[rem_mask]
        if rem_vals.size > 1:
            out[rem_mask] = rng.permutation(rem_vals)

    return out


def _shuffle_ch2_blocks_masked(
    arr2: np.ndarray,
    mask: np.ndarray,
    block_shape: tuple[int, ...],
    rng: np.random.Generator,
) -> np.ndarray:
    """Shuffle `arr2[mask]` in PSF-sized interior blocks while keeping values strictly inside `mask`."""
    ndim = arr2.ndim
    counts = tuple(dim // b for dim, b in zip(arr2.shape, block_shape, strict=False))
    eff_b = list(block_shape)
    if any(c == 0 for c in counts):
        eff_b = [min(b, dim) for b, dim in zip(eff_b, arr2.shape, strict=False)]
        counts = tuple(dim // b for dim, b in zip(arr2.shape, eff_b, strict=False))

    core_slices = tuple(slice(0, c * b) for c, b in zip(counts, eff_b, strict=False))
    full_block_indices: np.ndarray | None = None

    if all(c >= 1 for c in counts):
        if ndim == 2:
            ny, nx = counts
            by, bx = eff_b
            m_blocks = mask[core_slices].reshape(ny, by, nx, bx).transpose(0, 2, 1, 3).reshape(ny * nx, by * bx)
        else:
            nz, ny, nx = counts
            bz, by, bx = eff_b
            m_blocks = (
                mask[core_slices]
                .reshape(nz, bz, ny, by, nx, bx)
                .transpose(0, 2, 4, 1, 3, 5)
                .reshape(nz * ny * nx, bz * by * bx)
            )
        full_flags = np.all(m_blocks, axis=1)
        cand = np.flatnonzero(full_flags)
        if cand.size >= 2:
            full_block_indices = cand

    if full_block_indices is None:
        # Small or thin ROI fallback: shuffle masked values in PSF-sized 1D chunks or pixels.
        vals = arr2[mask]
        n_vals = vals.size
        if n_vals < 2:
            return vals
        chunk = max(1, min(int(np.prod(eff_b)), n_vals // 2))
        n_chunks = n_vals // chunk
        if n_chunks >= 2:
            core_n = n_chunks * chunk
            out_vals = vals.copy()
            blocks_1d = out_vals[:core_n].reshape(n_chunks, chunk)
            out_vals[:core_n] = blocks_1d[rng.permutation(n_chunks)].ravel()
            if core_n < n_vals:
                out_vals[core_n:] = rng.permutation(out_vals[core_n:])
            return out_vals
        return rng.permutation(vals)

    out = arr2.copy()
    n_tot_blocks = int(np.prod(counts))
    perm = rng.permutation(full_block_indices)

    if ndim == 2:
        ny, nx = counts
        by, bx = eff_b
        v_blocks = out[core_slices].reshape(ny, by, nx, bx).transpose(0, 2, 1, 3).reshape(n_tot_blocks, by, bx)
        v_blocks[full_block_indices] = v_blocks[perm]
        out[core_slices] = v_blocks.reshape(ny, nx, by, bx).transpose(0, 2, 1, 3).reshape(ny * by, nx * bx)
        covered = np.zeros(arr2.shape, dtype=bool)
        c_blocks = np.zeros((n_tot_blocks, by, bx), dtype=bool)
        c_blocks[full_block_indices] = True
        covered[core_slices] = c_blocks.reshape(ny, nx, by, bx).transpose(0, 2, 1, 3).reshape(ny * by, nx * bx)
    else:
        nz, ny, nx = counts
        bz, by, bx = eff_b
        v_blocks = (
            out[core_slices]
            .reshape(nz, bz, ny, by, nx, bx)
            .transpose(0, 2, 4, 1, 3, 5)
            .reshape(n_tot_blocks, bz, by, bx)
        )
        v_blocks[full_block_indices] = v_blocks[perm]
        out[core_slices] = (
            v_blocks.reshape(nz, ny, nx, bz, by, bx)
            .transpose(0, 3, 1, 4, 2, 5)
            .reshape(nz * bz, ny * by, nx * bx)
        )
        covered = np.zeros(arr2.shape, dtype=bool)
        c_blocks = np.zeros((n_tot_blocks, bz, by, bx), dtype=bool)
        c_blocks[full_block_indices] = True
        covered[core_slices] = (
            c_blocks.reshape(nz, ny, nx, bz, by, bx)
            .transpose(0, 3, 1, 4, 2, 5)
            .reshape(nz * bz, ny * by, nx * bx)
        )

    rem_mask = mask & (~covered)
    if np.any(rem_mask):
        rem_vals = out[rem_mask]
        if rem_vals.size > 1:
            out[rem_mask] = rng.permutation(rem_vals)

    return out[mask]


def costes_significance(
    ch1: Any,
    ch2: Any,
    psf_radius: int | Sequence[int] = 3,
    n_randomizations: int = 50,
    mask: Any = None,
    seed: int = 0,
) -> float:
    """Test Pearson correlation significance by spatial PSF-block shuffling of `ch2`.

    Supports 2D `(H, W)` and 3D `(Z, H, W)` images. Uses `np.random.default_rng(seed)`
    to shuffle `ch2` in PSF-sized spatial blocks within `mask` (or across the full
    spatial grid when `mask is None`) and returns the Costes P-value: the fraction of
    randomizations with `r_rand < r_obs` in `[0.0, 1.0]`.
    """
    arr1 = np.asarray(ch1, dtype=np.float64)
    arr2 = np.asarray(ch2, dtype=np.float64)
    if arr1.ndim not in (2, 3):
        raise ValueError(f"Expected 2-D or 3-D arrays; got shape {arr1.shape}")
    if arr1.shape != arr2.shape:
        raise ValueError(
            f"ch1 shape {arr1.shape} does not match ch2 shape {arr2.shape}"
        )
    n_rand = int(n_randomizations)
    if n_rand < 1:
        raise ValueError(f"n_randomizations must be >= 1; got {n_randomizations!r}")

    block_shape = _resolve_block_shape(arr1.shape, psf_radius)

    mask_bool: np.ndarray | None = None
    if mask is not None:
        mask_bool = np.asarray(mask, dtype=bool)
        if mask_bool.shape != arr1.shape:
            raise ValueError(
                f"mask shape {mask_bool.shape} does not match image shape {arr1.shape}"
            )
        x_obs = arr1[mask_bool]
        y_obs = arr2[mask_bool]
    else:
        x_obs = arr1.ravel()
        y_obs = arr2.ravel()

    terms = _prepare_pearson(x_obs, y_obs)
    if terms is None:
        return 0.0

    rng = np.random.default_rng(seed)
    below_count = 0
    # Correlations are bounded by one. Allow a few rounding errors in the
    # normalized products and the final division when testing a strict tie.
    tie_tol = 16.0 * math.ulp(1.0)

    if mask_bool is None:
        uy_full = terms.uy.reshape(arr2.shape)
        ndim = arr2.ndim
        counts = tuple(dim // b for dim, b in zip(arr2.shape, block_shape, strict=False))
        n_blocks = 1
        for c in counts:
            n_blocks *= c
        eff_b = list(block_shape)
        while n_blocks < 2 and any(b > 1 for b in eff_b):
            max_axis = max(range(ndim), key=lambda ax: eff_b[ax])
            eff_b[max_axis] = max(1, eff_b[max_axis] // 2)
            counts = tuple(dim // b for dim, b in zip(arr2.shape, eff_b, strict=False))
            n_blocks = 1
            for c in counts:
                n_blocks *= c

        if n_blocks >= 2:
            core_slices = tuple(slice(0, c * b) for c, b in zip(counts, eff_b, strict=False))
            ux_full = terms.ux.reshape(arr1.shape)
            if ndim == 2:
                ny, nx = counts
                by, bx = eff_b
                b_size = by * bx
                bx_blocks = np.ascontiguousarray(
                    ux_full[core_slices].reshape(ny, by, nx, bx).transpose(0, 2, 1, 3).reshape(n_blocks, b_size)
                )
                by_blocks = np.ascontiguousarray(
                    uy_full[core_slices].reshape(ny, by, nx, bx).transpose(0, 2, 1, 3).reshape(n_blocks, b_size)
                )
            else:
                nz, ny, nx = counts
                bz, by, bx = eff_b
                b_size = bz * by * bx
                bx_blocks = np.ascontiguousarray(
                    ux_full[core_slices]
                    .reshape(nz, bz, ny, by, nx, bx)
                    .transpose(0, 2, 4, 1, 3, 5)
                    .reshape(n_blocks, b_size)
                )
                by_blocks = np.ascontiguousarray(
                    uy_full[core_slices]
                    .reshape(nz, bz, ny, by, nx, bx)
                    .transpose(0, 2, 4, 1, 3, 5)
                    .reshape(n_blocks, b_size)
                )
            has_rem = any(c * b < dim for c, b, dim in zip(counts, eff_b, arr2.shape, strict=False))
            if has_rem:
                rem_mask = np.ones(arr2.shape, dtype=bool)
                rem_mask[core_slices] = False
                rem_x = ux_full[rem_mask]
                rem_y = uy_full[rem_mask]
            else:
                rem_x = None
                rem_y = None

            block_dots = np.empty(n_blocks, dtype=np.float64)

            def block_correlation(y_blocks: np.ndarray, y_edge: np.ndarray | None) -> float:
                # Reordering identical block pairings must leave the sum unchanged.
                np.einsum("ij,ij->i", bx_blocks, y_blocks, out=block_dots)
                dot = math.fsum(block_dots)
                if rem_x is not None and y_edge is not None:
                    dot += math.fsum(rem_x * y_edge)
                return terms.correlation(dot)

            r_obs = block_correlation(by_blocks, rem_y)
            tmp_blocks = np.empty_like(by_blocks)
            for _ in range(n_rand):
                perm = rng.permutation(n_blocks)
                np.take(by_blocks, perm, axis=0, out=tmp_blocks)
                edge = rng.permutation(rem_y) if rem_y is not None and rem_y.size > 1 else rem_y
                if block_correlation(tmp_blocks, edge) < r_obs - tie_tol:
                    below_count += 1
            return float(below_count) / float(n_rand)
    else:
        # Restore the spatial grid for shuffling only the selected deviations.
        uy_full = np.zeros_like(arr2)
        uy_full[mask_bool] = terms.uy

    r_obs = terms.correlation(math.fsum(terms.ux * terms.uy))
    for _ in range(n_rand):
        if mask_bool is None:
            y_shuf = _shuffle_ch2_blocks_unmasked(uy_full, block_shape, rng).ravel()
        else:
            y_shuf = _shuffle_ch2_blocks_masked(uy_full, mask_bool, block_shape, rng)
        r_rand = terms.correlation(math.fsum(terms.ux * y_shuf))
        if r_rand < r_obs - tie_tol:
            below_count += 1

    return float(below_count) / float(n_rand)


def cytofluorogram(
    ch1: Any,
    ch2: Any,
    bins: int | tuple[int, int] = 256,
    mask: Any = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute a 2D cytofluorogram intensity histogram `(hist2d, ch1_edges, ch2_edges)`."""
    bins_raw: Any = bins
    if isinstance(bins_raw, (int, np.integer)):
        if int(bins_raw) < 1:
            raise ValueError(f"bins must be >= 1; got {bins!r}")
        bins_arg: int | tuple[int, int] = int(bins_raw)
    elif isinstance(bins_raw, Sequence) and len(bins_raw) == 2:
        b1, b2 = int(bins_raw[0]), int(bins_raw[1])
        if b1 < 1 or b2 < 1:
            raise ValueError(f"bins entries must be >= 1; got {bins!r}")
        bins_arg = (b1, b2)
    else:
        raise ValueError(f"bins must be a positive int or 2-tuple; got {bins!r}")

    x, y = _extract_masked_vectors(ch1, ch2, mask=mask)
    if x.size == 0:
        hist, e1, e2 = np.histogram2d(x, y, bins=bins_arg, range=((0.0, 1.0), (0.0, 1.0)))
    else:
        hist, e1, e2 = np.histogram2d(x, y, bins=bins_arg)
    return hist.astype(np.int64), e1.astype(np.float64), e2.astype(np.float64)


def _to_channel_array(ch: Any, name: str) -> np.ndarray:
    """Convert an `ImagePlus` or array-like channel into a 2D/3D NumPy array."""
    if isinstance(ch, ImagePlus):
        from pyfiji.api import to_numpy

        arr = to_numpy(ch)
    else:
        arr = np.asarray(ch)
    if arr.ndim not in (2, 3):
        raise ValueError(
            f"{name} must be a 2-D (H, W) or 3-D (Z, H, W) grayscale image; got shape {arr.shape}"
        )
    return arr


def _resolve_effective_mask(
    shape: tuple[int, ...],
    mask: Any,
    roi: Roi | None,
) -> tuple[np.ndarray | None, int]:
    """Resolve optional `mask` and/or 2D `Roi` into a boolean mask matching `shape`."""
    total_pixels = int(np.prod(shape))
    eff: np.ndarray | None = None

    if mask is not None:
        m = np.asarray(mask, dtype=bool)
        if m.shape == shape:
            eff = m
        elif len(shape) == 3 and m.shape == shape[1:]:
            eff = np.broadcast_to(m[np.newaxis, :, :], shape)
        else:
            raise ValueError(
                f"mask shape {m.shape} does not match image shape {shape}"
            )

    if roi is not None:
        if not isinstance(roi, Roi):
            raise TypeError(f"roi must be an ImageJ Roi or None; got {type(roi).__name__}")
        from pyfiji.api import roi_to_mask

        roi_2d = roi_to_mask(roi, (shape[-2], shape[-1]))
        roi_nd = (
            np.broadcast_to(roi_2d[np.newaxis, :, :], shape)
            if len(shape) == 3
            else roi_2d
        )
        eff = roi_nd if eff is None else (eff & roi_nd)

    if eff is None:
        return None, total_pixels
    return eff, int(np.count_nonzero(eff))


def colocalize(
    ch1: ImagePlus | np.ndarray,
    ch2: ImagePlus | np.ndarray,
    *,
    mask: Any = None,
    roi: Roi | None = None,
    threshold1: float | None = None,
    threshold2: float | None = None,
    costes_randomizations: int = 0,
    psf_radius: int | Sequence[int] = 3,
    seed: int = 0,
    joint_threshold: bool = False,
) -> ColocResult:
    """Run full Coloc 2 / JACoP-style colocalization analysis on two 2D or 3D channels.

    Accepts `np.ndarray` or `ImagePlus` channels, an optional boolean `mask` and/or
    ImageJ `Roi`, optional explicit thresholds (defaulting to Costes automatic
    thresholds when `None`), and optional Costes spatial block-shuffling significance
    testing (`costes_randomizations > 0`).

    Significance testing
    --------------------
    The default `costes_randomizations=0` **disables** the Costes et al. (2004)
    null-model significance test: no block-shuffled randomizations are generated,
    `ColocResult.costes_p_value` stays `None`, and `coloc_to_results_table` emits
    `NaN` in its `costes_p_value` column. The returned Pearson's `r`
    is then an uncalibrated point estimate with no evidence that it exceeds what random
    spatial arrangement of the same intensity distributions would produce.

    When reporting statistical significance for Pearson's `r`, pass
    `costes_randomizations=200` (the value used in Costes et al., *Biophys. J.* 86(6),
    2004, 3993-4003) so the measured `r` is compared against the distribution of `r`
    from PSF-sized block shuffles of `ch1`; `costes_p_value` is then the fraction of
    randomized correlations below the measured one. Runtime scales linearly with
    `costes_randomizations`, and results are reproducible through `seed`.
    """
    arr1 = _to_channel_array(ch1, "ch1")
    arr2 = _to_channel_array(ch2, "ch2")
    if arr1.shape != arr2.shape:
        raise ValueError(
            f"ch1 shape {arr1.shape} does not match ch2 shape {arr2.shape}"
        )

    n_rand = int(costes_randomizations)
    if n_rand < 0:
        raise ValueError(
            f"costes_randomizations must be >= 0; got {costes_randomizations!r}"
        )

    eff_mask, mask_pixels = _resolve_effective_mask(arr1.shape, mask=mask, roi=roi)
    n_pixels = int(arr1.size)

    f1 = np.asarray(arr1, dtype=np.float64)
    f2 = np.asarray(arr2, dtype=np.float64)

    r_all = pearson_r(f1, f2, mask=eff_mask)
    c_t1, c_t2, c_slope, c_intercept = costes_threshold(arr1, arr2, mask=eff_mask)

    t1 = c_t1 if threshold1 is None else float(threshold1)
    t2 = c_t2 if threshold2 is None else float(threshold2)

    above_mask = (f1 > t1) & (f2 > t2)
    if eff_mask is not None:
        above_mask = above_mask & eff_mask
    r_above = pearson_r(f1, f2, mask=above_mask)

    m1, m2 = manders_coefficients(f1, f2, threshold1=0.0, threshold2=0.0, mask=eff_mask)
    tm1, tm2 = manders_coefficients(
        f1,
        f2,
        threshold1=t1,
        threshold2=t2,
        mask=eff_mask,
        joint_threshold=joint_threshold,
    )
    icq = li_icq(arr1, arr2, mask=eff_mask)

    p_val: float | None = None
    if n_rand > 0:
        p_val = costes_significance(
            f1,
            f2,
            psf_radius=psf_radius,
            n_randomizations=n_rand,
            mask=eff_mask,
            seed=seed,
        )

    return ColocResult(
        pearson_r=r_all,
        pearson_above_threshold=r_above,
        manders_m1=m1,
        manders_m2=m2,
        manders_tM1=tm1,
        manders_tM2=tm2,
        li_icq=icq,
        costes_threshold_ch1=c_t1,
        costes_threshold_ch2=c_t2,
        costes_slope=c_slope,
        costes_intercept=c_intercept,
        costes_p_value=p_val,
        costes_n_randomizations=n_rand,
        n_pixels=n_pixels,
        mask_pixels=mask_pixels,
    )


def coloc_to_results_table(
    result: ColocResult,
    rt: ResultsTable | None = None,
    label: str | None = None,
) -> ResultsTable:
    """Append a :class:`ColocResult` row to an ImageJ `ResultsTable` (creating one if `None`)."""
    table = ResultsTable() if rt is None else rt
    if rt is None:
        table.title = "Results"
    table.increment_counter()
    if label is not None:
        table.add_label(str(label))

    table.add_value("pearson_r", float(result.pearson_r))
    table.add_value("pearson_above_threshold", float(result.pearson_above_threshold))
    table.add_value("manders_m1", float(result.manders_m1))
    table.add_value("manders_m2", float(result.manders_m2))
    table.add_value("manders_tM1", float(result.manders_tM1))
    table.add_value("manders_tM2", float(result.manders_tM2))
    table.add_value("li_icq", float(result.li_icq))
    table.add_value("costes_threshold_ch1", float(result.costes_threshold_ch1))
    table.add_value("costes_threshold_ch2", float(result.costes_threshold_ch2))
    table.add_value("costes_slope", float(result.costes_slope))
    table.add_value("costes_intercept", float(result.costes_intercept))
    table.add_value(
        "costes_p_value",
        math.nan if result.costes_p_value is None else float(result.costes_p_value),
    )
    table.add_value("costes_n_randomizations", float(result.costes_n_randomizations))
    table.add_value("n_pixels", float(result.n_pixels))
    table.add_value("mask_pixels", float(result.mask_pixels))
    return table
