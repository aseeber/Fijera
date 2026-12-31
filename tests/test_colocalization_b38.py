"""Comprehensive tests for `pyfiji.ext.colocalization` (B38-1)."""
from __future__ import annotations

import math
import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import colocalization
from pyfiji.ext.colocalization import (
    ColocResult,
    coloc_to_results_table,
    colocalize,
    costes_significance,
    costes_threshold,
    cytofluorogram,
    li_icq,
    manders_coefficients,
    pearson_r,
)
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import Roi


def test_display_free_import_and_execution_no_pyside6():
    """Importing and running pyfiji.ext.colocalization must never import PySide6."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "import numpy as np; "
        "from pyfiji.ext import colocalization; "
        "a = np.arange(16, dtype=np.float32).reshape(4, 4); "
        "res = colocalization.colocalize(a, a * 2.0 + 1.0); "
        "rt = colocalization.coloc_to_results_table(res, label='probe'); "
        "assert rt.size() == 1; "
        "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_identical_and_anticorrelated_and_degenerate_inputs():
    """Identical, anti-correlated, unsigned integer, and constant inputs behave accurately."""
    rng = np.random.default_rng(7)
    base = rng.uniform(10.0, 200.0, size=(32, 32))

    # Identical images -> r = 1, M1 = M2 = 1, ICQ = 0.5
    assert pearson_r(base, base) == pytest.approx(1.0, abs=1e-12)
    m1, m2 = manders_coefficients(base, base)
    assert m1 == pytest.approx(1.0)
    assert m2 == pytest.approx(1.0)
    assert li_icq(base, base) == pytest.approx(0.5)

    # Anti-correlated images (uint8 to also verify no unsigned subtraction underflow)
    u1 = rng.integers(0, 256, size=(32, 32), dtype=np.uint8)
    u2 = (255 - u1).astype(np.uint8)
    assert pearson_r(u1, u2) == pytest.approx(-1.0, abs=1e-12)
    assert li_icq(u1, u2) == pytest.approx(-0.5)

    # Constant / zero-variance / tiny masks -> clean 0.0 without NaN
    const = np.full((16, 16), 42.0)
    assert pearson_r(const, base[:16, :16]) == 0.0
    assert pearson_r(const, const) == 0.0
    assert li_icq(const, const) == 0.0
    assert manders_coefficients(np.zeros((8, 8)), np.ones((8, 8))) == (0.0, 0.0)

    single_mask = np.zeros((16, 16), dtype=bool)
    single_mask[0, 0] = True
    assert pearson_r(base[:16, :16], base[:16, :16], mask=single_mask) == 0.0
    empty_mask = np.zeros((16, 16), dtype=bool)
    assert pearson_r(base[:16, :16], base[:16, :16], mask=empty_mask) == 0.0
    assert li_icq(base[:16, :16], base[:16, :16], mask=empty_mask) == 0.0
    assert manders_coefficients(base[:16, :16], base[:16, :16], mask=empty_mask) == (0.0, 0.0)

    t1, t2, slope, intercept = costes_threshold(const, const)
    assert all(math.isfinite(v) for v in (t1, t2, slope, intercept))


def test_disjoint_and_analytical_partial_manders_both_modes():
    """Disjoint masks give M1=M2=0; analytical partial Manders matches Coloc 2 and joint modes."""
    # Disjoint positive supports
    ch1 = np.zeros((8, 8), dtype=np.float64)
    ch2 = np.zeros((8, 8), dtype=np.float64)
    ch1[:4, :] = 100.0
    ch2[4:, :] = 80.0
    m1_disj, m2_disj = manders_coefficients(ch1, ch2)
    assert m1_disj == 0.0
    assert m2_disj == 0.0

    # Analytical partial overlap + thresholded Manders (Coloc 2 vs joint_threshold)
    # 4 pixels:
    #   px0: (10, 0)   -> ch1 only
    #   px1: (30, 50)  -> ch1 > 20, ch2 > 20 (colocalized above both thresholds)
    #   px2: (15, 40)  -> ch1 <= 20, ch2 > 20 (distinguishes Coloc 2 vs joint_threshold!)
    #   px3: (45, 10)  -> ch1 > 20, ch2 <= 20
    # Total ch1 = 10 + 30 + 15 + 45 = 100
    # Total ch2 = 0 + 50 + 40 + 10 = 100
    a1 = np.array([[10.0, 30.0], [15.0, 45.0]])
    a2 = np.array([[0.0, 50.0], [40.0, 10.0]])

    # Unthresholded:
    #   M1: ch2 > 0 at px1(30), px2(15), px3(45) -> (30+15+45)/100 = 0.90
    #   M2: ch1 > 0 at all 4 pixels -> (50+40+10)/100 = 1.00
    u_m1, u_m2 = manders_coefficients(a1, a2)
    assert u_m1 == pytest.approx(0.90)
    assert u_m2 == pytest.approx(1.00)

    # Standard Coloc 2 thresholded (joint_threshold=False, t1=20, t2=20):
    #   tM1: ch2 > 20 at px1(30), px2(15) -> 45 / 100 = 0.45
    #   tM2: ch1 > 20 at px1(50), px3(10) -> 60 / 100 = 0.60
    c_tm1, c_tm2 = manders_coefficients(a1, a2, threshold1=20.0, threshold2=20.0, joint_threshold=False)
    assert c_tm1 == pytest.approx(0.45)
    assert c_tm2 == pytest.approx(0.60)

    # Joint-thresholded (joint_threshold=True, t1=20, t2=20):
    #   tM1: ch1 > 20 and ch2 > 20 at px1(30) -> 30 / 100 = 0.30
    #   tM2: ch1 > 20 and ch2 > 20 at px1(50) -> 50 / 100 = 0.50
    j_tm1, j_tm2 = manders_coefficients(a1, a2, threshold1=20.0, threshold2=20.0, joint_threshold=True)
    assert j_tm1 == pytest.approx(0.30)
    assert j_tm2 == pytest.approx(0.50)

    # Mask scoping restricts totals and numerators to mask
    mask = np.array([[True, True], [False, False]])
    mm1, mm2 = manders_coefficients(a1, a2, mask=mask)
    assert mm1 == pytest.approx(30.0 / 40.0)
    assert mm2 == pytest.approx(50.0 / 50.0)


def _make_puncta_pair_2d(
    shape: tuple[int, int] = (96, 96),
    seed: int = 123,
    correlated: bool = True,
) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    h, w = shape
    ch1 = rng.uniform(0.0, 10.0, size=shape)
    ch2 = rng.uniform(0.0, 10.0, size=shape)
    yy, xx = np.mgrid[:h, :w].astype(np.float64)
    if correlated:
        centers1 = [(20, 20), (24, 70), (50, 48), (74, 24), (72, 74)]
        centers2 = centers1
    else:
        centers1 = [(20, 20), (20, 48), (20, 76)]
        centers2 = [(76, 20), (76, 48), (76, 76)]
    for cy, cx in centers1:
        ch1 += 200.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 3.0 ** 2))
    for cy, cx in centers2:
        ch2 += 1.5 * 200.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 3.0 ** 2))
    return ch1, ch2


def test_icq_exact_integer_mean_on_large_and_wide_images() -> None:
    image = np.full((1024, 1024), 32767, dtype=np.uint16)
    image.flat[:2] = [0, 65535]
    # The mean exceeds the repeated value by exactly 1 / image.size.
    assert li_icq(image, image) == 0.5
    wide = np.array([0, 2**63, 2**64 - 1], dtype=np.uint64)
    assert li_icq(wide, wide) == 0.5


@pytest.mark.parametrize("scale", [1e-200, 0.1, 1e200, 8e307])
def test_float_colocalization_scale_invariance(scale: float) -> None:
    x = scale * np.arange(3.0)
    with np.errstate(over="raise", under="raise", invalid="raise"):
        assert li_icq(x, x) == pytest.approx(1 / 6)
        assert li_icq(x, x[::-1]) == -0.5
        assert pearson_r(x, x) == pytest.approx(1.0)
        assert pearson_r(x, x[::-1]) == pytest.approx(-1.0)
    assert li_icq(np.full(7, 0.1), np.arange(7)) == 0.0


def test_costes_uses_forward_predicate_at_rounded_boundary() -> None:
    x = np.array([[4, 4, 8, 8]])
    y = np.array([[3, 5, 7, 5]])
    t, u, slope, intercept = costes_threshold(x, y)
    assert u == slope * t + intercept
    assert pearson_r(x, y, (x <= t) | (y <= u)) <= 0
    higher = math.nextafter(t, math.inf)
    assert pearson_r(x, y, (x <= higher) | (y <= slope * higher + intercept)) > 0


@pytest.mark.parametrize("start", [-3, 1])
def test_costes_locates_edge_of_wide_rounding_plateau(start: int) -> None:
    x = start + np.arange(4.0)
    y = 1e16 + 2 * x
    t, u, slope, intercept = costes_threshold(x, y)
    assert u == slope * t + intercept
    assert np.count_nonzero((x <= t) | (y <= u)) == 1
    higher = math.nextafter(t, math.inf)
    assert pearson_r(x, y, (x <= higher) | (y <= slope * higher + intercept)) > 0


def test_costes_finds_highest_nonmonotone_crossing() -> None:
    x = np.array([1, 5] + [6, 10] * 7 + [10])
    y = np.array([1, 5] + [10, 6] * 7 + [10])
    t, u, _, _ = costes_threshold(x, y)
    assert t == u == math.nextafter(10.0, -math.inf)
    assert pearson_r(x, y, (x <= t) | (y <= u)) < 0


@pytest.mark.parametrize("offset", [0, 10_000_000])
def test_costes_threshold_stops_at_constant_low_subset(offset: int) -> None:
    x = np.array([2] * 49 + [49, 57]).reshape(3, 17) + offset
    y = np.array([1] * 16 + [3] * 16 + [2] * 17 + [53, 53]).reshape(3, 17) + offset

    result = colocalize(x, y)

    # Exactly 49 pixels have constant x below the first bright pixel.
    assert result.costes_threshold_ch1 == math.nextafter(49.0 + offset, -math.inf)
    assert result.manders_tM1 == pytest.approx((106 + 2 * offset) / (204 + 51 * offset), abs=1e-9)


def test_costes_preserves_real_variation_below_a_bright_outlier() -> None:
    # The outlier makes the global squared deviations so large that the
    # first two pixels' variance can be lost when subtracting the mean term.
    x = np.array([[1e9, 1e9 + 1, 1e9 + 2, 2e9]])
    t1, t2, _, _ = costes_threshold(x, x)
    # Including a second pixel already gives r = 1.
    assert t1 == t2 == math.nextafter(1e9 + 1, -math.inf)


def test_costes_tiny_prefix_uses_one_public_validation(monkeypatch) -> None:
    x = np.append(np.arange(1024) * 1e-200, 1.0)
    calls = 0

    def validate(*args, **kwargs):
        nonlocal calls
        calls += 1
        return pearson_r(*args, **kwargs)

    monkeypatch.setattr(colocalization, "pearson_r", validate)
    t, u, _, _ = costes_threshold(x, x)
    assert t == u == math.nextafter(1e-200, -math.inf)
    assert calls == 1


def test_costes_accepts_zero_covariance_with_nonconstant_channels() -> None:
    # All four low pairs of 1 and 3 occur exactly once. Their covariance
    # is zero, and admitting the bright pair makes it positive.
    x = np.array([[1, 1, 3, 3, 1000, 2000]])
    y = np.array([[1, 3, 1, 3, 2000, 1000]])
    t1, t2, _, _ = costes_threshold(x, y)
    assert t1 == t2 == math.nextafter(1000.0, -math.inf)


def _tiled_costes_channels(dtype) -> tuple[np.ndarray, np.ndarray]:
    a = np.array([[5, 7, 10], [12, 15, 4], [13, 1, 5]], dtype=dtype)
    b = np.array([[2, 10, 11], [5, 8, 1], [11, 7, 8]], dtype=dtype)
    return np.tile(a, (2, 2)), np.tile(b, (2, 2))


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.float32, np.float64])
@pytest.mark.parametrize("masked", [False, True])
@pytest.mark.parametrize("seed", [0, 42])
def test_costes_identical_blocks_always_tie(dtype, masked: bool, seed: int) -> None:
    a, b = _tiled_costes_channels(dtype)
    mask = np.ones_like(a, dtype=bool) if masked else None
    result = api.colocalize(a, b, mask=mask, costes_randomizations=200, seed=seed)
    assert result.costes_p_value == 0.0


def _repeated_x_blocks() -> tuple[np.ndarray, np.ndarray]:
    tile = np.array([[5, 7, 10], [12, 15, 4], [13, 1, 5]], dtype=np.uint8)
    x = np.tile(tile, (3, 3))
    y = np.random.default_rng(0).integers(0, 16, size=x.shape, dtype=np.uint8)
    return x, y


@pytest.mark.parametrize("scale", [1, 1e-300, 1e150, 1e306])
@pytest.mark.parametrize("reverse", [False, True])
def test_costes_repeated_blocks_in_one_channel_always_tie(scale, reverse) -> None:
    # Permuting distinct Y blocks only reorders the products (full dot = 5078).
    x, y = _repeated_x_blocks()
    if reverse:
        x, y = y, x
    full = np.ones_like(x, dtype=bool)
    partial = full.copy()
    partial[3:6, 3:6] = False
    for mask in (None, full, partial):
        result = api.colocalize(x * scale, y * scale, mask=mask, costes_randomizations=200, seed=42)
        assert result.costes_p_value == 0.0


@pytest.mark.parametrize("scale", [1.0, 1e-300, 1e306, 3.7e305, 1e-50, 1e50])
def test_costes_keeps_both_pixels_at_a_shared_threshold_event(scale):
    x = np.array([[2.0, 8.0, 9.0, 10.0, 20.0]]) * scale
    y = np.array([[12.0, 6.0, 14.0, 13.0, 24.0]]) * scale
    result = api.colocalize(x, y)

    # (9, 14) enters through X and (10, 13) through Y at the same point on y = x + 4.
    assert x[0, 1] <= result.costes_threshold_ch1 < x[0, 2]
    assert y[0, 0] <= result.costes_threshold_ch2 < y[0, 3]
    assert result.manders_tM1 == 39 / 49
    assert result.manders_tM2 == 51 / 69


def test_costes_step_below_x_event_cannot_round_back_onto_y_event():
    x = np.array([2, 8, 9, 10, 20])
    y = np.array([16, 10, 18, 17, 28])
    t1, t2, slope, intercept = costes_threshold(x, y)
    assert t1 == math.nextafter(9.0, -math.inf)
    assert slope * t1 + intercept == 17.0
    assert t2 == math.nextafter(17.0, -math.inf)


@pytest.mark.parametrize("scale", [1.0, 1e-300, 1e306])
def test_costes_identical_channels_keep_the_middle_pixel_at_every_scale(scale):
    x = np.array([[14.0, 15.0, 16.0]]) * scale
    result = colocalize(x, x)
    cutoff = math.nextafter(x[0, 1], -math.inf)
    assert result.costes_threshold_ch1 == result.costes_threshold_ch2 == cutoff
    assert (result.manders_tM1, result.manders_tM2) == pytest.approx((31 / 45, 31 / 45))


@pytest.mark.parametrize("scale", [1.0, 1e-300, 1e306])
@pytest.mark.parametrize("x,y,intercept,tm1,tm2", [
    ([9, 10, 11], [10, 30, 50], -170, 21 / 30, 80 / 90),
    ([10, 11, 12], [1, 21, 41], -199, 23 / 33, 62 / 63),
])
def test_steep_costes_line_keeps_thresholded_manders_at_every_scale(scale, x, y, intercept, tm1, tm2):
    with np.errstate(over="raise", invalid="raise"):
        result = colocalize(np.array([x]) * scale, np.array([y]) * scale)
    assert result.pearson_r == 1.0
    assert result.costes_slope == 20.0
    assert (result.manders_tM1, result.manders_tM2) == (tm1, tm2)
    assert result.costes_threshold_ch1 / scale == pytest.approx(x[1], rel=1e-14)
    assert result.costes_threshold_ch2 / scale == pytest.approx(y[1], rel=1e-14)
    if intercept == -199 and scale == 1e306:
        assert result.costes_intercept == -math.inf
    else:
        assert math.isfinite(result.costes_intercept)
        assert result.costes_intercept / scale == pytest.approx(intercept, rel=1e-14)


def test_costes_regression_and_manders_survive_large_finite_sums() -> None:
    x, y = _repeated_x_blocks()
    ref = api.colocalize(x.astype(float), y.astype(float))
    with np.errstate(over="raise", invalid="raise"):
        big = api.colocalize(x * 1e306, y * 1e306)
    assert math.isfinite(big.costes_slope) and math.isfinite(big.costes_intercept)
    assert big.costes_slope == pytest.approx(ref.costes_slope, rel=1e-12)
    assert big.costes_intercept / 1e306 == pytest.approx(ref.costes_intercept, rel=1e-12)
    assert big.manders_m1 == pytest.approx(ref.manders_m1, abs=1e-15)
    assert big.manders_m2 == pytest.approx(ref.manders_m2, abs=1e-15)


@pytest.mark.parametrize("masked", [False, True])
def test_costes_resolves_small_real_block_differences_at_every_scale(masked: bool) -> None:
    # Of the two possible shuffles, only a swap lowers the dot product, by 1e-9.
    x = np.array([[0.0, 1.0, 0.0, 1.0 + 1e-9]])
    y = np.array([[0.0, 1.0, 0.0, 2.0]])
    mask = np.ones_like(x, dtype=bool) if masked else None
    rng = np.random.default_rng(42)
    swaps = sum(rng.permutation(2)[0] == 1 for _ in range(200))
    assert 0 < swaps < 200
    for scale in (1.0, 1e-200, 1e-300, 1e150, 1e306):
        result = api.colocalize(
            x * scale, y * scale, mask=mask, psf_radius=(1, 2), costes_randomizations=200, seed=42
        )
        # The two signal pixels still define the line when only its reported
        # intercept overflows. The thresholds must remain usable.
        assert result.costes_slope == pytest.approx(1e9)
        if scale == 1e306:
            assert result.costes_intercept == -math.inf
        else:
            assert math.isfinite(result.costes_intercept)
        assert math.isfinite(result.costes_threshold_ch1)
        assert math.isfinite(result.costes_threshold_ch2)
        assert result.costes_p_value == swaps / 200


@pytest.mark.parametrize("masked", [False, True])
def test_costes_identical_blocks_shuffle_remainder_independently(masked: bool) -> None:
    a, b = _tiled_costes_channels(np.float64)
    a = np.vstack((a, [1, 2, 3, 4, 5, 6]))
    b = np.vstack((b, np.full(6, 7.0)))
    mask = np.ones_like(a, dtype=bool) if masked else None
    tied = api.colocalize(a, b, mask=mask, costes_randomizations=200, seed=7)
    assert tied.costes_p_value == 0.0

    # Only the last row can change, and its ordering can improve or worsen.
    b[-1] = [1, 5, 3, 6, 2, 4]
    varied = api.colocalize(a, b, mask=mask, costes_randomizations=200, seed=7)
    assert varied.costes_p_value is not None and 0.0 < varied.costes_p_value < 1.0


@pytest.mark.parametrize("masked", [False, True])
def test_costes_significance_is_scale_and_offset_invariant(masked: bool) -> None:
    # Each 3x3 block holds one digit. Since permutation preserves both means
    # and variances, we can rank the correlations exactly with integer arithmetic.
    weights = 10 ** np.arange(9)
    digits = np.array([1, 2, 3, 4, 9, 6, 7, 8, 5])
    observed = weights @ digits
    rng = np.random.default_rng(42)
    below = sum(weights @ rng.permutation(digits) < observed for _ in range(200))
    assert 0 < below < 200

    block = np.ones((3, 3))
    a = np.kron(weights.reshape(3, 3), block)
    b = np.kron(digits.reshape(3, 3), block)
    mask = np.ones_like(a, dtype=bool) if masked else None
    for scale, offset in [(1.0, 0.0), (1e-200, 0.0), (1e150, 0.0), (1.0, 1e9)]:
        result = api.colocalize(
            offset + scale * a, offset + scale * b, mask=mask, costes_randomizations=200, seed=42
        )
        assert result.costes_p_value == below / 200


def test_costes_threshold_and_significance_2d():
    """Costes threshold cleanly separates correlated puncta from noise; p >= 0.95 vs random."""
    ch1, ch2 = _make_puncta_pair_2d(shape=(96, 96), seed=11, correlated=True)
    t1, t2, slope, intercept = costes_threshold(ch1, ch2)

    assert slope == pytest.approx(1.5, abs=0.05)
    assert t2 == pytest.approx(slope * t1 + intercept, abs=1e-9)
    # Thresholds sit around the [0, 10] noise floor and cleanly below puncta peaks (~200 / ~300)
    assert 5.0 <= t1 <= 25.0
    assert 7.0 <= t2 <= 38.0

    below_mask = (ch1 <= t1) | (ch2 <= t2)
    above_mask = (ch1 > t1) & (ch2 > t2)
    assert pearson_r(ch1, ch2, mask=below_mask) <= 1e-6
    assert pearson_r(ch1, ch2, mask=above_mask) > 0.99

    p_corr = costes_significance(ch1, ch2, psf_radius=3, n_randomizations=50, seed=42)
    p_corr_repeat = costes_significance(ch1, ch2, psf_radius=3, n_randomizations=50, seed=42)
    assert p_corr == p_corr_repeat
    assert p_corr >= 0.95

    # Uncorrelated random noise has low Costes significance
    rng = np.random.default_rng(99)
    rand1 = rng.normal(50.0, 10.0, size=(64, 64))
    rand2 = rng.normal(50.0, 10.0, size=(64, 64))
    p_rand = costes_significance(rand1, rand2, psf_radius=3, n_randomizations=50, seed=42)
    assert 0.0 <= p_rand < 0.95

    # Disjoint non-colocalized puncta do not pass Costes significance
    d1, d2 = _make_puncta_pair_2d(shape=(96, 96), seed=11, correlated=False)
    p_disj = costes_significance(d1, d2, psf_radius=3, n_randomizations=50, seed=42)
    assert p_disj < 0.5


def test_3d_zstack_colocalization_and_significance():
    """3D Z-stacks work seamlessly through colocalize and 3D PSF block shuffling."""
    rng = np.random.default_rng(2026)
    shape = (8, 36, 36)
    ch1 = rng.uniform(0.0, 8.0, size=shape)
    ch2 = rng.uniform(0.0, 8.0, size=shape)
    zz, yy, xx = np.mgrid[:8, :36, :36].astype(np.float64)
    for cz, cy, cx in [(2, 10, 10), (4, 18, 22), (5, 26, 12)]:
        blob = 180.0 * np.exp(-((zz - cz) ** 2 + (yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 2.2 ** 2))
        ch1 += blob
        ch2 += 1.25 * blob

    res = colocalize(ch1, ch2, costes_randomizations=40, psf_radius=3, seed=5)
    assert isinstance(res, ColocResult)
    assert res.n_pixels == int(np.prod(shape))
    assert res.mask_pixels == res.n_pixels
    assert res.pearson_r > 0.95
    assert res.pearson_above_threshold > 0.98
    assert res.manders_tM1 > 0.7
    assert res.manders_tM2 > 0.7
    assert res.li_icq > 0.35
    assert res.costes_slope == pytest.approx(1.25, abs=0.05)
    assert res.costes_n_randomizations == 40
    assert res.costes_p_value is not None and res.costes_p_value >= 0.95


def test_imageplus_and_roi_and_mask_colocalize():
    """colocalize handles ImagePlus (2D and 3D) and scopes cleanly via ImageJ Roi and mask."""
    rng = np.random.default_rng(77)
    h, w = 64, 64
    arr1 = rng.uniform(10.0, 100.0, size=(h, w)).astype(np.float32)
    # Outside ROI: anti-correlated; inside ROI [16:48, 16:48]: strongly correlated
    arr2 = (110.0 - arr1).astype(np.float32)
    arr2[16:48, 16:48] = 2.0 * arr1[16:48, 16:48] + 5.0

    imp1 = api.from_numpy(arr1, title="ch1")
    imp2 = api.from_numpy(arr2, title="ch2")
    roi = Roi(16, 16, 32, 32)

    res_roi = colocalize(imp1, imp2, roi=roi, costes_randomizations=30, psf_radius=3, seed=1)
    assert res_roi.n_pixels == h * w
    assert res_roi.mask_pixels == 32 * 32
    assert res_roi.pearson_r == pytest.approx(1.0, abs=1e-5)
    assert res_roi.costes_slope == pytest.approx(2.0, abs=1e-4)
    assert res_roi.costes_intercept == pytest.approx(5.0, abs=1e-2)
    assert res_roi.costes_p_value is not None and res_roi.costes_p_value >= 0.95

    # Intersect ROI with an additional sub-mask
    sub_mask = np.zeros((h, w), dtype=bool)
    sub_mask[20:40, 20:40] = True
    res_both = colocalize(
        imp1,
        imp2,
        mask=sub_mask,
        roi=roi,
        threshold1=50.0,
        threshold2=105.0,
    )
    assert res_both.mask_pixels == 20 * 20
    assert res_both.costes_p_value is None
    assert res_both.costes_n_randomizations == 0

    # 3D ImagePlus stack + 2D Roi broadcasts across Z slices
    z3_1 = np.repeat(arr1[np.newaxis, :, :], 4, axis=0)
    z3_2 = np.repeat(arr2[np.newaxis, :, :], 4, axis=0)
    imp3_1 = api.from_numpy(z3_1, title="z1")
    imp3_2 = api.from_numpy(z3_2, title="z2")
    res_3d_roi = colocalize(imp3_1, imp3_2, roi=roi)
    assert res_3d_roi.n_pixels == 4 * h * w
    assert res_3d_roi.mask_pixels == 4 * 32 * 32
    assert res_3d_roi.pearson_r == pytest.approx(1.0, abs=1e-5)


def test_cytofluorogram_invariants():
    """cytofluorogram preserves pixel count sum invariant and supports bins/masks/empty."""
    rng = np.random.default_rng(19)
    a = rng.integers(0, 256, size=(40, 50), dtype=np.uint8)
    b = rng.integers(0, 256, size=(40, 50), dtype=np.uint8)

    hist, e1, e2 = cytofluorogram(a, b, bins=64)
    assert hist.shape == (64, 64)
    assert e1.shape == (65,)
    assert e2.shape == (65,)
    assert int(hist.sum()) == a.size

    mask = np.zeros_like(a, dtype=bool)
    mask[5:25, 10:40] = True
    hist_m, em1, em2 = cytofluorogram(a, b, bins=(16, 32), mask=mask)
    assert hist_m.shape == (16, 32)
    assert em1.shape == (17,)
    assert em2.shape == (33,)
    assert int(hist_m.sum()) == int(np.count_nonzero(mask))

    empty = np.zeros_like(a, dtype=bool)
    hist_e, _, _ = cytofluorogram(a, b, bins=8, mask=empty)
    assert hist_e.shape == (8, 8)
    assert int(hist_e.sum()) == 0


def test_coloc_to_results_table_round_trip():
    """coloc_to_results_table writes all ColocResult metrics and appends cleanly."""
    ch1, ch2 = _make_puncta_pair_2d(shape=(48, 48), seed=3, correlated=True)
    res_no_p = colocalize(ch1, ch2)
    res_with_p = colocalize(ch1, ch2, costes_randomizations=20, seed=3)

    rt = coloc_to_results_table(res_no_p, label="no_perm")
    assert isinstance(rt, ResultsTable)
    assert rt.size() == 1
    assert rt.get_label(0) == "no_perm"
    assert math.isnan(rt.get_value("costes_p_value", 0))
    assert rt.get_value("pearson_r", 0) == pytest.approx(res_no_p.pearson_r)

    rt2 = coloc_to_results_table(res_with_p, rt=rt, label="with_perm")
    assert rt2 is rt
    assert rt.size() == 2
    assert rt.get_label(1) == "with_perm"
    assert rt.get_value("costes_p_value", 1) == pytest.approx(res_with_p.costes_p_value)
    assert rt.get_value("costes_n_randomizations", 1) == pytest.approx(20.0)

    rows = api.results_to_dicts(rt)
    assert len(rows) == 2
    assert rows[0]["Label"] == "no_perm"
    assert rows[1]["Label"] == "with_perm"
    assert rows[1]["manders_tM1"] == pytest.approx(res_with_p.manders_tM1)


def test_validation_errors():
    """Invalid shapes, bins, PSF radii, randomizations, or ROI types raise clear errors."""
    a = np.ones((8, 8))
    b = np.ones((8, 9))
    with pytest.raises(ValueError, match="shape"):
        pearson_r(a, b)
    with pytest.raises(ValueError, match="shape"):
        colocalize(a, b)
    with pytest.raises(ValueError, match="shape"):
        pearson_r(a, a, mask=np.ones((4, 4), dtype=bool))
    with pytest.raises(ValueError, match="2-D"):
        colocalize(np.ones((2, 2, 2, 2)), np.ones((2, 2, 2, 2)))
    with pytest.raises(ValueError, match="n_randomizations"):
        costes_significance(a, a, n_randomizations=0)
    with pytest.raises(ValueError, match="costes_randomizations"):
        colocalize(a, a, costes_randomizations=-1)
    with pytest.raises(ValueError, match="psf_radius"):
        costes_significance(a, a, psf_radius=0)
    with pytest.raises(ValueError, match="bins"):
        cytofluorogram(a, a, bins=0)
    with pytest.raises(TypeError, match="Roi"):
        colocalize(a, a, roi="not_a_roi")  # type: ignore[arg-type]
    assert colocalization.__all__ is not None


def test_costes_threshold_large_offset_exact_zero_covariance():
    """Large additive offset B=1e9 must not turn exact zero background covariance positive."""
    b = 1e9
    ch1 = np.array([0, 0, 0, 0, 0, 0, 1, 1, 1, 100, 150], dtype=np.float64) + b
    ch2 = np.array([0, 0, 0, 0, 1, 1, 0, 0, 1, 100, 150], dtype=np.float64) + b
    t1, t2, slope, _ = costes_threshold(ch1, ch2)
    assert slope == pytest.approx(1.0, rel=1e-9)
    assert b + 1.0 <= t1 <= b + 100.0
    assert b + 1.0 <= t2 <= b + 100.0
    assert li_icq(np.array([0.0, 0.1, 0.2]), np.array([0.0, 0.1, 0.2])) == pytest.approx(1.0 / 6.0)


def test_costes_threshold_float32_nep50_and_extreme_scales():
    """Float32 NEP-50 comparisons and 1e-200/1e200 scales preserve Costes r <= 0 contract."""
    x32 = np.array([[4, 4, 8, 8]], dtype=np.float32)
    y32 = np.array([[3, 5, 7, 5]], dtype=np.float32)
    t1, t2, _, _ = costes_threshold(x32, y32)
    assert pearson_r(x32, y32, mask=(x32 <= t1) | (y32 <= t2)) <= 0.0
    assert pearson_r(x32, y32, mask=(x32.astype(np.float64) <= t1) | (y32.astype(np.float64) <= t2)) <= 0.0

    res = colocalize(x32, y32)
    assert (
        pearson_r(
            x32,
            y32,
            mask=(x32 <= res.costes_threshold_ch1) | (y32 <= res.costes_threshold_ch2),
        )
        <= 0.0
    )

    with np.errstate(all="raise"):
        for dt in (np.float32, np.float16):
            v = np.arange(3, dtype=dt)
            tv1, tv2, _, _ = costes_threshold(v, v)
            assert pearson_r(v, v, mask=(v <= tv1) | (v <= tv2)) <= 0.0

    for scale in (1e-200, 1e200):
        arr = scale * np.arange(3.0, dtype=np.float64)
        t1s, t2s, slope, _ = costes_threshold(arr, arr)
        assert slope == pytest.approx(1.0, rel=1e-12)
        assert pearson_r(arr, arr, mask=(arr <= t1s) | (arr <= t2s)) <= 0.0
