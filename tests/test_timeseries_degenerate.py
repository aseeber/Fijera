"""Pure-offline, zero-Qt degenerate-input contract for ``pyfiji.ext.timeseries``."""

from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import timeseries as ts

BLEACH_METHODS = ("simple_ratio", "exponential", "histogram_match")
TRACE_FUNCS = {
    "compute_dff": ts.compute_dff,
    "detect_transients": ts.detect_transients,
    "deconvolve": ts.deconvolve_calcium_ar1,
    "correlate": ts.correlate_traces,
}


# ---------------------------------------------------------------------------
# Trace-level non-finite / empty rejection (shared validator)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(TRACE_FUNCS))
@pytest.mark.parametrize(
    "bad",
    [
        [1.0, float("nan"), 3.0, 4.0],
        [float("nan")] * 4,
        [1.0, float("inf"), 3.0, 4.0],
        [1.0, 2.0, float("-inf"), 4.0],
    ],
    ids=["single-nan", "all-nan", "inf", "neg-inf"],
)
def test_nonfinite_traces_rejected(name, bad):
    with pytest.raises(ValueError, match="NaN or infinite"):
        TRACE_FUNCS[name](np.array(bad))


@pytest.mark.parametrize("name", sorted(TRACE_FUNCS))
def test_nonfinite_2d_traces_rejected(name):
    arr = np.ones((3, 6))
    arr[2, 4] = np.nan
    with pytest.raises(ValueError, match="NaN or infinite"):
        TRACE_FUNCS[name](arr)


@pytest.mark.parametrize("name", sorted(TRACE_FUNCS))
@pytest.mark.parametrize("shape", [(0,), (0, 5), (3, 0)])
def test_empty_traces_rejected(name, shape):
    with pytest.raises(ValueError, match="at least 1 ROI"):
        TRACE_FUNCS[name](np.zeros(shape))


@pytest.mark.parametrize("name", sorted(TRACE_FUNCS))
def test_3d_traces_rejected(name):
    with pytest.raises(ValueError, match="1D or 2D"):
        TRACE_FUNCS[name](np.zeros((2, 3, 4)))


@pytest.mark.parametrize("name", ["detect_transients", "correlate"])
def test_single_sample_rejected_where_two_frames_needed(name):
    with pytest.raises(ValueError, match="at least 1 ROI and 2 frames"):
        TRACE_FUNCS[name](np.array([1.0]))


def test_ragged_trace_sequence_rejected():
    with pytest.raises(ValueError):
        ts.compute_dff([[1.0, 2.0, 3.0], [1.0, 2.0]])


# ---------------------------------------------------------------------------
# compute_dff
# ---------------------------------------------------------------------------


def test_dff_single_sample_is_zero_with_f0_equal_to_sample():
    out = ts.compute_dff(np.array([5.0]))
    assert out["f0"].shape == (1,)
    assert out["f0"][0] == 5.0
    assert out["dff"].shape == (1,)
    assert out["dff"][0] == 0.0


def test_dff_constant_trace_has_zero_dff_and_zscore():
    out = ts.compute_dff(np.full(12, 7.0), window=5, return_zscore=True)
    np.testing.assert_array_equal(out["f0"], np.full(12, 7.0))
    np.testing.assert_array_equal(out["dff"], np.zeros(12))
    np.testing.assert_array_equal(out["zscore"], np.zeros(12))


def test_dff_zero_baseline_is_guarded_by_eps():
    trace = np.array([0.0, 0.0, 0.0, 2.0, 0.0, 0.0])
    out = ts.compute_dff(trace, method="rolling_min", window=3, eps=1e-3)
    assert np.all(np.isfinite(out["dff"]))
    np.testing.assert_array_equal(out["f0"], np.zeros(6))
    # F0 == 0 -> denominator clamps to +eps: dff = F / eps
    assert out["dff"][3] == pytest.approx(2.0 / 1e-3)
    assert out["dff"][0] == 0.0


def test_dff_negative_zero_baseline_uses_positive_eps_branch():
    # f0 >= 0.0 is True for -0.0, so the denominator is +eps, not -eps.
    out = ts.compute_dff(np.array([-0.0, 1.0, 1.0]), method="prestimulus", baseline_frames=1, eps=0.5)
    assert out["dff"][1] == pytest.approx(2.0)


def test_dff_2d_shape_preserved_and_rows_independent():
    arr = np.vstack([np.full(8, 2.0), np.full(8, 4.0)])
    out = ts.compute_dff(arr, window=3)
    assert out["dff"].shape == (2, 8)
    np.testing.assert_array_equal(out["f0"], arr)
    np.testing.assert_array_equal(out["dff"], np.zeros((2, 8)))


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"window": 0}, "window must be >= 1"),
        ({"window": -3}, "window must be >= 1"),
        ({"window": 2.5}, "window must be an integer"),
        ({"percentile": -0.1}, "percentile must be in"),
        ({"percentile": 100.5}, "percentile must be in"),
        ({"percentile": float("nan")}, "percentile must be finite"),
        ({"smooth_f0_window": -1}, "smooth_f0_window must be >= 0"),
        ({"eps": 0.0}, "eps must be > 0"),
        ({"eps": -1e-9}, "eps must be > 0"),
        ({"method": "median"}, "Unsupported dF/F0 method"),
        ({"return_zscore": 1}, "return_zscore must be a bool"),
        ({"method": "prestimulus"}, "baseline_frames must be provided"),
        ({"method": "prestimulus", "baseline_frames": 0}, "must be in \\[1, 6\\]"),
        ({"method": "prestimulus", "baseline_frames": 7}, "must be in \\[1, 6\\]"),
        ({"method": "prestimulus", "baseline_frames": [6]}, "out of range"),
        ({"method": "prestimulus", "baseline_frames": []}, "non-empty 1D"),
        ({"method": "prestimulus", "baseline_frames": slice(3, 3)}, "selected zero frames"),
        (
            {"method": "prestimulus", "baseline_frames": np.zeros(5, dtype=bool)},
            "mask must have shape \\(6,\\)",
        ),
    ],
)
def test_dff_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        ts.compute_dff(np.arange(1.0, 7.0), **kwargs)


def test_dff_bool_window_is_rejected():
    with pytest.raises(ValueError, match="window"):
        ts.compute_dff(np.arange(1.0, 7.0), window=True)


def test_dff_window_longer_than_trace_still_returns_full_length():
    out = ts.compute_dff(np.array([3.0, 1.0, 2.0]), method="rolling_min", window=31)
    assert out["f0"].shape == (3,)
    assert np.all(out["f0"] <= 3.0)
    assert np.all(out["f0"] >= 1.0)


# ---------------------------------------------------------------------------
# detect_transients
# ---------------------------------------------------------------------------


def test_transients_constant_trace_has_no_events():
    res = ts.detect_transients(np.full(16, 3.0))
    assert res.events == []
    assert res.event_count.tolist() == [0]
    assert res.mean_frequency_hz.tolist() == [0.0]
    assert np.isnan(res.mean_amplitude[0])
    assert np.isnan(res.mean_fwhm_s[0])
    assert np.isnan(res.mean_half_decay_s[0])
    assert np.isnan(res.mean_auc[0])


def test_transients_two_samples_minimum_is_accepted():
    res = ts.detect_transients(np.array([0.0, 0.0]))
    assert res.event_count.tolist() == [0]
    assert res.frame_rate_hz == 1.0


def test_transients_obvious_single_spike_is_found_in_2d_rows():
    row = np.zeros(32)
    row[10:14] = [5.0, 10.0, 6.0, 2.0]
    res = ts.detect_transients(np.vstack([row, np.zeros(32)]), frame_rate_hz=2.0)
    assert res.event_count.tolist() == [1, 0]
    assert [e.roi_index for e in res.events] == [0]
    assert res.events[0].peak_frame == 11
    assert res.events[0].peak_value == 10.0
    assert res.frame_rate_hz == 2.0
    assert res.mean_frequency_hz[0] == pytest.approx(1 / (32 / 2.0))
    assert res.mean_frequency_hz[1] == 0.0


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"onset_sigma": 0.0}, "onset_sigma must be > 0"),
        ({"onset_sigma": -1.0}, "onset_sigma must be > 0"),
        ({"offset_sigma": -0.5}, "offset_sigma must be >= 0"),
        ({"onset_sigma": 1.0, "offset_sigma": 2.0}, "cannot exceed onset_sigma"),
        ({"min_duration": 0}, "min_duration must be >= 1"),
        ({"min_separation": -1}, "min_separation must be >= 0"),
        ({"frame_rate_hz": 0.0}, "frame_rate_hz must be > 0"),
        ({"frame_rate_hz": -5.0}, "frame_rate_hz must be > 0"),
        ({"min_duration": 1.5}, "min_duration must be an integer"),
    ],
)
def test_transients_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        ts.detect_transients(np.zeros(8), **kwargs)


# ---------------------------------------------------------------------------
# deconvolve_calcium_ar1
# ---------------------------------------------------------------------------


def test_deconvolve_single_sample_returns_matching_shapes():
    den, spk = ts.deconvolve_calcium_ar1(np.array([2.0]), gamma=0.9, lam=0.0)
    assert den.shape == (1,)
    assert spk.shape == (1,)
    assert spk[0] >= 0.0


def test_deconvolve_zero_trace_gives_zero_spikes():
    den, spk = ts.deconvolve_calcium_ar1(np.zeros(10), gamma=0.8)
    np.testing.assert_array_equal(spk, np.zeros(10))
    np.testing.assert_allclose(den, np.zeros(10), atol=1e-12)


def test_deconvolve_gamma_zero_is_soft_threshold():
    y = np.array([0.0, 0.05, 0.5, 1.0, -1.0])
    den, spk = ts.deconvolve_calcium_ar1(y, gamma=0.0, lam=0.1)
    np.testing.assert_allclose(spk, [0.0, 0.0, 0.4, 0.9, 0.0])
    np.testing.assert_array_equal(den, spk)
    _, spk_signed = ts.deconvolve_calcium_ar1(y, gamma=0.0, lam=0.1, nonneg=False)
    np.testing.assert_allclose(spk_signed, [0.0, 0.0, 0.4, 0.9, -0.9])


def test_deconvolve_constant_trace_spikes_nonnegative_and_finite():
    den, spk = ts.deconvolve_calcium_ar1(np.full(16, 4.0), gamma=0.5, lam=0.0)
    assert np.all(np.isfinite(den))
    assert np.all(spk >= 0.0)
    assert spk[0] > 0.0


def test_deconvolve_tau_one_equals_explicit_gamma():
    y = np.array([0.0, 1.0, 0.6, 0.35, 0.2, 0.1, 0.0, 0.0])
    a = ts.deconvolve_calcium_ar1(y, decay_tau_frames=1.0, lam=0.01)
    b = ts.deconvolve_calcium_ar1(y, gamma=float(np.exp(-1.0)), lam=0.01)
    np.testing.assert_allclose(a[0], b[0])
    np.testing.assert_allclose(a[1], b[1])


def test_deconvolve_2d_shapes_preserved():
    den, spk = ts.deconvolve_calcium_ar1(np.ones((3, 9)), gamma=0.7)
    assert den.shape == (3, 9)
    assert spk.shape == (3, 9)


def test_deconvolve_default_gamma_estimation_handles_constant_and_single_sample():
    den, spk = ts.deconvolve_calcium_ar1(np.full(10, 2.0))
    assert den.shape == spk.shape == (10,)
    assert np.all(np.isfinite(den))
    den1, spk1 = ts.deconvolve_calcium_ar1(np.array([2.0]))
    assert den1.shape == spk1.shape == (1,)
    assert np.all(np.isfinite(den1))


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"gamma": 1.0}, "gamma must be in \\[0, 1\\)"),
        ({"gamma": 1.5}, "gamma must be in \\[0, 1\\)"),
        ({"gamma": -0.1}, "gamma must be >= 0"),
        ({"gamma": float("nan")}, "gamma must be finite"),
        ({"decay_tau_frames": 0.0}, "decay_tau_frames must be > 0"),
        ({"decay_tau_frames": -2.0}, "decay_tau_frames must be > 0"),
        ({"decay_tau_frames": float("inf")}, "decay_tau_frames must be finite"),
        ({"gamma": 0.5, "decay_tau_frames": 2.0}, "at most one of"),
        ({"lam": -0.1}, "lam must be >= 0"),
        ({"max_iter": 0}, "max_iter must be >= 1"),
        ({"nonneg": 0}, "nonneg must be a bool"),
    ],
)
def test_deconvolve_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        ts.deconvolve_calcium_ar1(np.ones(6), **kwargs)


# ---------------------------------------------------------------------------
# correlate_traces
# ---------------------------------------------------------------------------


def test_correlate_constant_traces_have_zero_correlation_not_nan():
    out = ts.correlate_traces(np.vstack([np.full(8, 1.0), np.arange(8.0)]))
    # Constant row 0 has zero norm: its whole row/column is 0 (diagonal included).
    np.testing.assert_array_equal(out["correlation"], np.array([[0.0, 0.0], [0.0, 1.0]]))


def test_correlate_identical_and_anticorrelated_rows():
    x = np.array([1.0, 3.0, 2.0, 5.0, 4.0])
    out = ts.correlate_traces(np.vstack([x, x, -x]))["correlation"]
    assert out[0, 1] == pytest.approx(1.0)
    assert out[0, 2] == pytest.approx(-1.0)
    np.testing.assert_allclose(out, out.T)
    assert out[0, 0] == pytest.approx(1.0)


def test_correlate_single_trace_1d_gives_1x1():
    out = ts.correlate_traces(np.array([1.0, 2.0, 4.0, 3.0]))["correlation"]
    assert out.shape == (1, 1)
    assert out[0, 0] == pytest.approx(1.0)


def test_correlate_two_samples_max_lag_one_is_ok_and_constant_lagged_is_zero():
    out = ts.correlate_traces(np.array([[1.0, 2.0], [3.0, 3.0]]), max_lag=1)
    assert out["correlation"].shape == (2, 2)
    assert out["correlation"][0, 1] == 0.0
    assert out["cross_correlation"].shape == (2, 2, 3)
    # Row 1 is constant, so every cross-correlation involving it is exactly 0.
    np.testing.assert_array_equal(out["cross_correlation"][1], np.zeros((2, 3)))
    np.testing.assert_array_equal(out["cross_correlation"][:, 1], np.zeros((2, 3)))


def test_correlate_lag_shifted_copy_reports_lag():
    base = np.zeros(20)
    base[5], base[6] = 1.0, 2.0
    shifted = np.roll(base, 3)
    out = ts.correlate_traces(np.vstack([base, shifted]), max_lag=4)
    assert out["lag_matrix"][0, 1] == 3
    assert out["lag_matrix"][1, 0] == -3
    assert out["peak_correlation"][0, 1] == pytest.approx(1.0)


def test_correlate_mismatched_trace_lengths_rejected():
    with pytest.raises(ValueError):
        ts.correlate_traces([[1.0, 2.0, 3.0], [1.0, 2.0]])


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"max_lag": -1}, "max_lag must be >= 0"),
        ({"max_lag": 6}, "must be < number of frames"),
        ({"max_lag": 7}, "must be < number of frames"),
        ({"max_lag": 1.0}, "max_lag must be an integer"),
        ({"demean": "yes"}, "demean must be a bool"),
    ],
)
def test_correlate_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        ts.correlate_traces(np.arange(6.0), **kwargs)


# ---------------------------------------------------------------------------
# correct_bleaching / deflicker_stack
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("method", BLEACH_METHODS)
def test_bleach_constant_stack_is_unchanged(method):
    stack = np.full((6, 4, 4), 100.0)
    res = ts.correct_bleaching(stack, method=method)
    np.testing.assert_allclose(res.corrected, stack)
    np.testing.assert_allclose(res.scale_factors, np.ones(6))
    assert res.method == method
    assert res.corrected.shape == stack.shape


@pytest.mark.parametrize("method", BLEACH_METHODS)
def test_bleach_all_zero_stack_stays_zero_and_finite(method):
    res = ts.correct_bleaching(np.zeros((5, 3, 3)), method=method)
    np.testing.assert_array_equal(res.corrected, np.zeros((5, 3, 3)))
    assert np.all(np.isfinite(res.scale_factors))


@pytest.mark.parametrize("method", BLEACH_METHODS)
@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_bleach_nonfinite_stack_rejected(method, bad):
    stack = np.ones((4, 3, 3))
    stack[2, 1, 1] = bad
    with pytest.raises(ValueError, match="NaN or infinite"):
        ts.correct_bleaching(stack, method=method)


def test_bleach_all_nan_stack_rejected():
    with pytest.raises(ValueError, match="NaN or infinite"):
        ts.correct_bleaching(np.full((4, 2, 2), np.nan))


@pytest.mark.parametrize("shape", [(0, 4, 4), (1, 4, 4), (1, 1, 1)])
def test_bleach_fewer_than_two_frames_rejected(shape):
    with pytest.raises(ValueError, match=">= 2 frames"):
        ts.correct_bleaching(np.ones(shape))


@pytest.mark.parametrize("shape", [(4, 0, 4), (4, 4, 0)])
def test_bleach_empty_spatial_axis_rejected(shape):
    with pytest.raises(ValueError, match="non-empty spatial shape"):
        ts.correct_bleaching(np.ones(shape))


@pytest.mark.parametrize("shape", [(8,), (4, 4), (2, 2, 2, 2, 2)])
def test_bleach_wrong_ndim_rejected(shape):
    with pytest.raises(ValueError, match="Expected 3D"):
        ts.correct_bleaching(np.ones(shape))


def test_bleach_simple_ratio_two_frames_flattens_decay():
    stack = np.stack([np.full((2, 2), 100.0), np.full((2, 2), 50.0)])
    res = ts.correct_bleaching(stack, method="simple_ratio")
    assert res.scale_factors.tolist() == [1.0, 2.0]
    np.testing.assert_allclose(res.corrected, np.full((2, 2, 2), 100.0))
    np.testing.assert_allclose(res.frame_means_before, [100.0, 50.0])
    np.testing.assert_allclose(res.frame_means_after, [100.0, 100.0])


def test_bleach_background_equal_to_mean_leaves_scale_one():
    # Net mean is 0 on every frame, so the zero-denominator guard keeps scale 1.
    stack = np.stack([np.full((2, 2), 10.0), np.full((2, 2), 10.0)])
    res = ts.correct_bleaching(stack, method="simple_ratio", background=10.0)
    assert res.scale_factors.tolist() == [1.0, 1.0]
    np.testing.assert_allclose(res.corrected, stack)


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"method": "linear"}, "Unsupported bleach correction method"),
        ({"offset": float("nan")}, "offset must be finite"),
        ({"background": float("inf")}, "background must be finite"),
        ({"offset": True}, "unaccepted bool"),
        ({"clip": "no"}, "clip must be a bool"),
    ],
)
def test_bleach_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        ts.correct_bleaching(np.ones((3, 2, 2)), **kwargs)


def test_bleach_clip_keeps_nonnegative_input_nonnegative():
    stack = np.stack([np.full((2, 2), 100.0), np.full((2, 2), 10.0)])
    res = ts.correct_bleaching(stack, method="simple_ratio", background=50.0, clip=True)
    assert float(np.min(res.corrected)) >= 0.0


def test_deflicker_constant_stack_is_unchanged_both_modes():
    stack = np.full((6, 3, 3), 20.0)
    for mode in ("multiplicative", "additive"):
        out = ts.deflicker_stack(stack, mode=mode, smooth_window=3)
        np.testing.assert_allclose(out, stack)


def test_deflicker_all_zero_stack_stays_zero():
    out = ts.deflicker_stack(np.zeros((4, 2, 2)))
    np.testing.assert_array_equal(out, np.zeros((4, 2, 2)))


def test_deflicker_window_one_is_identity():
    rng = np.random.default_rng(0)
    stack = rng.uniform(1.0, 5.0, size=(6, 3, 3))
    out = ts.deflicker_stack(stack, smooth_window=1)
    np.testing.assert_allclose(out, stack)


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_deflicker_nonfinite_rejected(bad):
    stack = np.ones((4, 2, 2))
    stack[0, 0, 0] = bad
    with pytest.raises(ValueError, match="NaN or infinite"):
        ts.deflicker_stack(stack)


def test_deflicker_single_frame_rejected():
    with pytest.raises(ValueError, match=">= 2 frames"):
        ts.deflicker_stack(np.ones((1, 3, 3)))


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"mode": "scale"}, "Unsupported deflicker mode"),
        ({"smooth_window": 0}, "smooth_window must be >= 1"),
        ({"smooth_window": -2}, "smooth_window must be >= 1"),
        ({"robust": 1}, "robust must be a bool"),
    ],
)
def test_deflicker_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        ts.deflicker_stack(np.ones((4, 2, 2)), **kwargs)


# ---------------------------------------------------------------------------
# Zero-Qt isolation
# ---------------------------------------------------------------------------


def test_timeseries_import_and_degenerate_call_load_no_qt():
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext import timeseries as ts\n"
        "try:\n"
        "    ts.compute_dff(np.array([1.0, float('nan')]))\n"
        "except ValueError:\n"
        "    pass\n"
        "else:\n"
        "    raise SystemExit('NaN accepted')\n"
        "ts.correlate_traces(np.ones((2, 4)))\n"
        "assert 'PySide6' not in sys.modules, 'PySide6 imported'\n"
        "assert not any(m.startswith('PySide6') for m in sys.modules)\n"
        "print('ok')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok"
