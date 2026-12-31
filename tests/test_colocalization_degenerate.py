"""Pure-offline, zero-Qt degenerate-input contract for `pyfiji.ext.colocalization`.

Every case uses tiny inline NumPy arrays. Behaviors on NaN/Inf input that are
arguably quirks (NaN thresholds, silent 0.0 correlations) are pinned in tests
named `test_characterization_*` so a future fix shows up as a deliberate diff.
"""
from __future__ import annotations

import math
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext.colocalization import (
    colocalize,
    costes_significance,
    costes_threshold,
    cytofluorogram,
    li_icq,
    manders_coefficients,
    pearson_r,
)

pytestmark = pytest.mark.filterwarnings("ignore:invalid value encountered:RuntimeWarning")

RAMP = np.arange(16, dtype=np.float64).reshape(4, 4)
RAMP2 = RAMP * 2.0 + 1.0
EMPTY = np.empty((0, 0), dtype=np.float32)
NO_MASK = np.zeros((4, 4), dtype=bool)


def _with(value: float) -> np.ndarray:
    a = RAMP.copy()
    a[1, 1] = value
    return a


# --------------------------------------------------------------------- empty


def test_empty_arrays_every_metric_returns_documented_neutral_value():
    assert pearson_r(EMPTY, EMPTY) == 0.0
    assert manders_coefficients(EMPTY, EMPTY) == (0.0, 0.0)
    assert li_icq(EMPTY, EMPTY) == 0.0
    assert costes_threshold(EMPTY, EMPTY) == (0.0, 0.0, 1.0, 0.0)
    assert costes_significance(EMPTY, EMPTY) == 0.0


def test_empty_cytofluorogram_uses_unit_range_and_zero_counts():
    hist, e1, e2 = cytofluorogram(EMPTY, EMPTY, bins=2)
    assert hist.dtype == np.int64
    assert hist.tolist() == [[0, 0], [0, 0]]
    assert e1.tolist() == [0.0, 0.5, 1.0]
    assert e2.tolist() == [0.0, 0.5, 1.0]


def test_empty_colocalize_reports_zero_pixels():
    res = colocalize(EMPTY, EMPTY)
    assert res.n_pixels == 0
    assert res.mask_pixels == 0
    assert res.pearson_r == 0.0
    assert res.li_icq == 0.0
    assert (res.manders_m1, res.manders_m2) == (0.0, 0.0)
    assert (res.costes_slope, res.costes_intercept) == (1.0, 0.0)
    assert res.costes_p_value is None


# ------------------------------------------------------- single pixel / flat


def test_single_pixel_channels():
    one = np.ones((1, 1))
    assert pearson_r(one, one) == 0.0
    assert li_icq(one, one) == 0.0
    assert manders_coefficients(one, one) == (1.0, 1.0)
    assert costes_significance(one, one) == 0.0
    t = costes_threshold(np.full((1, 1), 3.0), np.full((1, 1), 7.0))
    assert t == (3.0, 7.0, 1.0, 4.0)


def test_single_pixel_cytofluorogram_puts_one_count_in_last_bin():
    hist, e1, e2 = cytofluorogram(np.ones((1, 1)), np.ones((1, 1)), bins=2)
    assert hist.tolist() == [[0, 0], [0, 1]]
    assert e1.tolist() == [0.5, 1.0, 1.5]
    assert e2.tolist() == [0.5, 1.0, 1.5]


def test_single_pixel_colocalize():
    res = colocalize(np.ones((1, 1)), np.ones((1, 1)))
    assert (res.n_pixels, res.mask_pixels) == (1, 1)
    assert res.pearson_r == 0.0
    assert (res.manders_m1, res.manders_m2) == (1.0, 1.0)
    assert (res.costes_threshold_ch1, res.costes_threshold_ch2) == (1.0, 1.0)


def test_all_zero_channel_against_ramp():
    zeros = np.zeros((4, 4))
    assert pearson_r(zeros, RAMP2) == 0.0
    assert li_icq(zeros, RAMP2) == 0.0
    assert manders_coefficients(zeros, RAMP2) == (0.0, 0.0)
    assert costes_significance(zeros, RAMP2) == 0.0
    assert costes_threshold(zeros, RAMP2) == (0.0, 1.0, 1.0, 1.0)


def test_all_zero_both_channels_colocalize():
    z = np.zeros((4, 4))
    res = colocalize(z, z, costes_randomizations=3)
    assert res.pearson_r == 0.0
    assert res.li_icq == 0.0
    assert (res.manders_m1, res.manders_m2, res.manders_tM1, res.manders_tM2) == (0.0,) * 4
    assert (res.costes_threshold_ch1, res.costes_threshold_ch2) == (0.0, 0.0)
    assert res.costes_p_value == 0.0
    assert res.costes_n_randomizations == 3


def test_constant_nonzero_channel_against_ramp():
    const = np.full((4, 4), 5.0)
    assert pearson_r(const, RAMP2) == 0.0
    assert li_icq(const, RAMP2) == 0.0
    assert manders_coefficients(const, RAMP2) == (1.0, 1.0)
    assert costes_significance(const, RAMP2) == 0.0
    assert costes_threshold(const, RAMP2) == (5.0, 1.0, 1.0, -4.0)


def test_constant_channel_colocalize_joint_gating_split():
    const = np.full((4, 4), 5.0)
    res = colocalize(const, RAMP2)
    # ch1 == threshold1 never exceeds it, so tM1 counts only pixels with ch2 > t2 = 1.
    assert res.manders_tM1 == pytest.approx(15.0 / 16.0, abs=1e-15)
    assert res.manders_tM2 == 0.0
    assert res.pearson_r == 0.0


@pytest.mark.parametrize("joint", [False, True])
def test_thresholded_manders_keeps_gates_in_original_units_when_sums_overflow(joint):
    # Both positive totals (200 and 256) exceed float64 range after scaling.
    x = RAMP + 5
    expected = manders_coefficients(x, RAMP2, 12, 19, joint_threshold=joint)
    with np.errstate(over="raise", invalid="raise"):
        actual = manders_coefficients(
            x * 1e306, RAMP2 * 1e306, 12 * 1e306, 19 * 1e306, joint_threshold=joint
        )
    assert actual == pytest.approx(expected, abs=1e-15)


@pytest.mark.parametrize("scale", [1.0, 1e-300, 1e306])
def test_costes_excludes_zero_background_even_when_the_intercept_overflows(scale):
    x = np.array([[0.0, 10.0, 11.0, 12.0]]) * scale
    y = np.array([[0.0, 1.0, 0.0, 41.0]]) * scale
    with np.errstate(over="raise", invalid="raise"):
        result = colocalize(x, y)
    assert result.costes_slope == pytest.approx(27.336581)
    assert result.costes_threshold_ch1 == math.nextafter(x[0, 1], -math.inf)
    assert result.costes_threshold_ch2 / scale == pytest.approx(-13.336581)
    assert result.manders_tM1 == 1.0
    assert result.manders_tM2 == 1.0


@pytest.mark.parametrize("scale", [1.0, 1e-300, 1e306])
@pytest.mark.parametrize("x,y,expected", [
    ([9, 10, 11], [10, 30, 50], (21 / 30, 80 / 90)),
    ([10, 11, 12], [1, 21, 41], (23 / 33, 62 / 63)),
])
def test_costes_gates_stay_finite_even_when_the_intercept_overflows(scale, x, y, expected):
    a, b = np.array([x]) * scale, np.array([y]) * scale
    with np.errstate(over="raise", invalid="raise"):
        t1, t2, slope, intercept = costes_threshold(a, b)
        assert math.isfinite(t1) and math.isfinite(t2)
        assert slope == 20.0
        assert pearson_r(a, b) == 1.0
        assert a[0, 0] <= t1 < a[0, 1]
        assert b[0, 0] <= t2 < b[0, 1]
        assert manders_coefficients(a, b, t1, t2, joint_threshold=True) == expected
        if x[0] == 9 and scale == 1e306:
            assert intercept == pytest.approx(-1.7e308, rel=1e-14)


# ------------------------------------------------------------------ NaN / Inf


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_characterization_nonfinite_pixel_zeroes_pearson_and_costes_p_with_bounded_icq(bad):
    a = _with(bad)
    assert pearson_r(a, RAMP2) == 0.0
    assert costes_significance(a, RAMP2, n_randomizations=3) == 0.0
    icq = li_icq(a, RAMP2)
    assert math.isfinite(icq)
    assert -0.5 <= icq <= 0.5


def test_characterization_single_nan_pixel_manders_and_icq():
    a = _with(math.nan)
    m1, m2 = manders_coefficients(a, RAMP2)
    assert m1 == 1.0
    assert m2 == 0.953125  # NaN pixel drops out of ch2 numerator (244 / 256 = 0.953125)
    assert li_icq(a, RAMP2) == -0.5


def test_characterization_inf_pixel_manders_and_icq():
    a = _with(math.inf)
    assert manders_coefficients(a, RAMP2) == (1.0, 0.99609375)
    assert li_icq(a, RAMP2) == -0.0625


def test_characterization_neg_inf_pixel_manders_and_icq():
    a = _with(-math.inf)
    assert manders_coefficients(a, RAMP2) == (1.0, 0.953125)
    assert li_icq(a, RAMP2) == 0.0


def test_characterization_costes_threshold_leaks_nan_slope_and_intercept():
    t1, t2, slope, intercept = costes_threshold(_with(math.nan), RAMP2)
    assert math.isnan(t1)
    assert t2 == 31.0
    assert math.isnan(slope)
    assert math.isnan(intercept)


def test_characterization_costes_threshold_inf_pixel():
    t1, t2, slope, intercept = costes_threshold(_with(math.inf), RAMP2)
    assert t1 == math.inf
    assert t2 == 31.0
    assert math.isnan(slope) and math.isnan(intercept)


def test_characterization_costes_threshold_neg_inf_pixel():
    t1, t2, slope, intercept = costes_threshold(_with(-math.inf), RAMP2)
    assert t1 == 15.0
    assert t2 == 31.0
    assert math.isnan(slope) and math.isnan(intercept)


def test_all_nan_channel():
    nan = np.full((4, 4), math.nan)
    assert pearson_r(nan, RAMP2) == 0.0
    assert manders_coefficients(nan, RAMP2) == (0.0, 0.0)
    assert li_icq(nan, RAMP2) == -0.5
    assert costes_significance(nan, RAMP2, n_randomizations=2) == 0.0
    t1, t2, slope, intercept = costes_threshold(nan, RAMP2)
    assert math.isnan(t1) and math.isnan(slope) and math.isnan(intercept)
    assert t2 == 31.0


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_cytofluorogram_rejects_nonfinite_autodetected_range(bad):
    with pytest.raises(ValueError, match="not finite"):
        cytofluorogram(_with(bad), RAMP2, bins=4)


def test_cytofluorogram_all_nan_rejected():
    with pytest.raises(ValueError, match="not finite"):
        cytofluorogram(np.full((4, 4), math.nan), RAMP2, bins=4)


def test_colocalize_nonfinite_pixel_stays_finite_where_documented():
    res = colocalize(_with(math.nan), RAMP2, costes_randomizations=3)
    assert res.pearson_r == 0.0
    assert res.pearson_above_threshold == 0.0
    assert (res.manders_m1, res.manders_m2) == (1.0, 0.953125)
    assert (res.manders_tM1, res.manders_tM2) == (0.0, 0.0)
    assert res.li_icq == -0.5
    assert math.isnan(res.costes_threshold_ch1)
    assert res.costes_threshold_ch2 == 31.0
    assert math.isnan(res.costes_slope)
    assert res.costes_p_value == 0.0
    assert res.n_pixels == 16


# ------------------------------------------------------- shape / mask errors


def test_mismatched_channel_shapes_raise_value_error_everywhere():
    small = np.ones((3, 3))
    funcs = (
        pearson_r,
        manders_coefficients,
        li_icq,
        costes_threshold,
        costes_significance,
        cytofluorogram,
        colocalize,
    )
    for fn in funcs:
        with pytest.raises(ValueError, match=r"ch1 shape \(4, 4\) does not match ch2 shape \(3, 3\)"):
            fn(RAMP, small)


def test_mismatched_mask_shape_raises_value_error():
    bad = np.ones((3, 3), dtype=bool)
    for fn in (pearson_r, manders_coefficients, li_icq, costes_threshold, costes_significance):
        with pytest.raises(ValueError, match=r"mask shape \(3, 3\) does not match image shape \(4, 4\)"):
            fn(RAMP, RAMP2, mask=bad)
    with pytest.raises(ValueError, match=r"mask shape \(3, 3\)"):
        cytofluorogram(RAMP, RAMP2, bins=2, mask=bad)
    with pytest.raises(ValueError, match=r"mask shape \(3, 3\)"):
        colocalize(RAMP, RAMP2, mask=bad)


def test_all_false_mask_yields_neutral_results():
    assert pearson_r(RAMP, RAMP2, mask=NO_MASK) == 0.0
    assert manders_coefficients(RAMP, RAMP2, mask=NO_MASK) == (0.0, 0.0)
    assert li_icq(RAMP, RAMP2, mask=NO_MASK) == 0.0
    assert costes_threshold(RAMP, RAMP2, mask=NO_MASK) == (0.0, 0.0, 1.0, 0.0)
    assert costes_significance(RAMP, RAMP2, mask=NO_MASK) == 0.0
    hist, e1, _ = cytofluorogram(RAMP, RAMP2, bins=2, mask=NO_MASK)
    assert hist.sum() == 0
    assert e1.tolist() == [0.0, 0.5, 1.0]
    res = colocalize(RAMP, RAMP2, mask=NO_MASK)
    assert res.mask_pixels == 0
    assert res.n_pixels == 16
    assert res.pearson_r == 0.0
    assert res.costes_p_value is None


def test_single_true_mask_pixel_is_degenerate_but_counted():
    m = np.zeros((4, 4), dtype=bool)
    m[2, 2] = True
    assert pearson_r(RAMP, RAMP2, mask=m) == 0.0
    assert li_icq(RAMP, RAMP2, mask=m) == 0.0
    assert costes_threshold(RAMP, RAMP2, mask=m) == (10.0, 21.0, 1.0, 11.0)
    assert colocalize(RAMP, RAMP2, mask=m).mask_pixels == 1


def test_stack_accepts_2d_mask_broadcast_over_z():
    stack = np.ones((2, 4, 4))
    assert colocalize(stack, stack, mask=np.ones((4, 4), dtype=bool)).mask_pixels == 32


# ----------------------------------------------------- argument validation


def test_colocalize_rejects_wrong_ndim():
    with pytest.raises(ValueError, match=r"ch1 must be a 2-D \(H, W\) or 3-D"):
        colocalize(np.ones(4), np.ones(4))


def test_colocalize_rejects_non_roi_and_negative_randomizations():
    with pytest.raises(TypeError, match="roi must be an ImageJ Roi or None; got str"):
        colocalize(RAMP, RAMP2, roi="x")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="costes_randomizations must be >= 0; got -1"):
        colocalize(RAMP, RAMP2, costes_randomizations=-1)


def test_costes_significance_argument_validation():
    with pytest.raises(ValueError, match="n_randomizations must be >= 1; got 0"):
        costes_significance(RAMP, RAMP2, n_randomizations=0)
    with pytest.raises(ValueError, match="psf_radius entries must be >= 1"):
        costes_significance(RAMP, RAMP2, psf_radius=0)
    with pytest.raises(ValueError, match="psf_radius length 3 does not match image ndim 2"):
        costes_significance(RAMP, RAMP2, psf_radius=[1, 2, 3])
    four_d = np.ones((2, 2, 2, 2))
    with pytest.raises(ValueError, match="Expected 2-D or 3-D arrays"):
        costes_significance(four_d, four_d)


@pytest.mark.parametrize("bins", [0, -3, (0, 2), (2, 0), (1, 2, 3), 2.5])
def test_cytofluorogram_rejects_bad_bins(bins):
    with pytest.raises(ValueError, match="bins"):
        cytofluorogram(RAMP, RAMP2, bins=bins)


def test_characterization_cytofluorogram_str_bins_leak_int_conversion_error():
    # A 2-char str passes the Sequence/len==2 gate, then int('a') fails with a bare ValueError.
    with pytest.raises(ValueError, match="invalid literal for int"):
        cytofluorogram(RAMP, RAMP2, bins="ab")  # type: ignore[arg-type]


# ----------------------------------------------------- Qt-free subprocess


def test_subprocess_import_and_run_never_loads_pyside6():
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext import colocalization as c\n"
        "e = np.empty((0, 0), dtype=np.float32)\n"
        "n = np.full((4, 4), np.nan)\n"
        "r = c.colocalize(e, e)\n"
        "assert r.n_pixels == 0\n"
        "assert c.pearson_r(n, n) == 0.0\n"
        "assert c.manders_coefficients(np.ones((1, 1)), np.ones((1, 1))) == (1.0, 1.0)\n"
        "assert 'PySide6' not in sys.modules\n"
        "assert not [m for m in sys.modules if m.startswith('PySide6')]\n"
        "print('ok')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert proc.stdout.strip() == "ok"
