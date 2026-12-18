"""Pure-offline, zero-Qt degenerate-input contract tests for ``ext.profiling`` / ``ext.spectral``.

Every input is a tiny inline NumPy array. Current behavior is pinned, including where a
degenerate input is accepted and yields NaN/zero rather than raising.
"""

from __future__ import annotations

import math
import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext.profiling import (
    OrientationField,
    azimuthal_profile,
    build_kymograph,
    directionality_histogram,
    radial_profile,
    structure_tensor_orientation,
)
from pyfiji.ext.spectral import (
    compute_fret_efficiency,
    compute_fret_ratio,
    fit_exponential_decay,
    fit_frap_recovery,
    unmix_spectral,
)

# ---------------------------------------------------------------------------
# profiling.build_kymograph
# ---------------------------------------------------------------------------


def _stack(t: int = 3, h: int = 8, w: int = 8) -> np.ndarray:
    return np.arange(t * h * w, dtype=np.float64).reshape(t, h, w)


def test_kymograph_empty_stack_rejected():
    with pytest.raises(ValueError, match="cannot be empty"):
        build_kymograph(np.zeros((0, 4, 4)), [(0, 0), (0, 3)])


def test_kymograph_1x1_frames_have_zero_arc_length():
    with pytest.raises(ValueError, match="positive total arc length"):
        build_kymograph(np.ones((2, 1, 1)), [(0, 0), (0, 0)])


def test_kymograph_coincident_endpoints_rejected():
    with pytest.raises(ValueError, match="positive total arc length"):
        build_kymograph(_stack(), [(2.0, 3.0), (2.0, 3.0)])


def test_kymograph_single_point_rejected():
    with pytest.raises(ValueError, match="N >= 2"):
        build_kymograph(_stack(), [(2.0, 3.0)])


def test_kymograph_nan_vertex_rejected():
    with pytest.raises(ValueError, match="must all be finite"):
        build_kymograph(_stack(), [(0.0, 0.0), (float("nan"), 3.0)])


def test_kymograph_inf_vertex_rejected():
    with pytest.raises(ValueError, match="must all be finite"):
        build_kymograph(_stack(), [(0.0, 0.0), (0.0, float("inf"))])


def test_kymograph_constant_stack_gives_constant_kymograph():
    k = build_kymograph(np.full((3, 6, 6), 7.0), [(1, 0), (1, 5)])
    assert k.dtype == np.float32
    assert k.shape == (3, 6)
    assert np.all(k == np.float32(7.0))


def test_kymograph_nan_pixel_contaminates_bilinear_neighbours_only():
    stack = np.ones((2, 4, 4))
    stack[0, 1, 2] = np.nan
    k = build_kymograph(stack, [(1, 0), (1, 3)])
    assert k.shape == (2, 4)
    # Zero-weight bilinear neighbours still multiply NaN, so samples 1 and 2 are both NaN.
    assert np.isnan(k[0]).tolist() == [False, True, True, False]
    assert np.all(k[1] == 1.0)


def test_kymograph_inf_pixel_survives_on_pixel_and_nans_its_neighbour():
    stack = np.ones((1, 4, 4))
    stack[0, 1, 1] = np.inf
    k = build_kymograph(stack, [(1, 0), (1, 3)])
    # Exactly on the inf pixel it survives; the zero-weight neighbour gives 0 * inf = NaN.
    assert np.isnan(k[0, 0])
    assert np.isposinf(k[0, 1])
    assert k[0, 2:].tolist() == [1.0, 1.0]


def test_kymograph_out_of_bounds_line_clamps_to_edge():
    stack = _stack(1, 4, 4)
    k = build_kymograph(stack, [(-10.0, 0.0), (-10.0, 3.0)])
    assert np.array_equal(k[0], stack[0, 0, :].astype(np.float32))


# ---------------------------------------------------------------------------
# profiling.radial_profile / azimuthal_profile
# ---------------------------------------------------------------------------


def test_radial_profile_empty_rejected():
    with pytest.raises(ValueError, match="cannot be empty"):
        radial_profile(np.zeros((0, 5)))


def test_radial_profile_1x1_single_bin():
    r = radial_profile(np.array([[5.0]]))
    assert r.counts.tolist() == [1]
    assert r.profile.tolist() == [5.0]
    assert r.std.tolist() == [0.0]
    assert r.radii.tolist() == [0.5]


def test_radial_profile_constant_image_has_zero_std():
    r = radial_profile(np.full((9, 9), 3.0))
    assert int(r.counts.sum()) == 81
    assert np.allclose(r.profile, 3.0)
    assert np.all(r.std == 0.0)


def test_radial_profile_nan_poisons_only_its_bin():
    img = np.ones((5, 5))
    img[2, 2] = np.nan  # the center pixel, radius 0 -> bin 0
    r = radial_profile(img)
    assert np.isnan(r.profile[0])
    assert np.all(r.profile[1:] == 1.0)


def test_radial_profile_rejects_nonfinite_center_and_bad_params():
    img = np.ones((4, 4))
    with pytest.raises(ValueError, match="center coordinates must be finite"):
        radial_profile(img, center=(float("nan"), 1.0))
    with pytest.raises(ValueError, match="bin_width"):
        radial_profile(img, bin_width=0.0)
    with pytest.raises(ValueError, match="max_radius"):
        radial_profile(img, max_radius=float("inf"))


def test_radial_profile_center_far_outside_leaves_zero_filled_bins():
    r = radial_profile(np.ones((3, 3)), center=(100.0, 100.0), max_radius=2.0)
    assert r.counts.tolist() == [0, 0]
    assert r.profile.tolist() == [0.0, 0.0]


def test_azimuthal_profile_1x1_default_range_is_empty_and_rejected():
    # Default r_max is the max radius (0 for a 1x1 image), which is not > r_min.
    with pytest.raises(ValueError, match="must be > r_min"):
        azimuthal_profile(np.array([[4.0]]), n_bins=4)


def test_azimuthal_profile_1x1_explicit_range_returns_zero_profile():
    angles, vals = azimuthal_profile(np.array([[4.0]]), n_bins=4, r_max=1.0)
    assert angles.tolist() == [45.0, 135.0, 225.0, 315.0]
    assert vals.tolist() == [4.0, 0.0, 0.0, 0.0]


def test_azimuthal_profile_constant_image_is_constant_where_populated():
    _, vals = azimuthal_profile(np.full((9, 9), 2.0), n_bins=4)
    assert np.all(vals == 2.0)


def test_azimuthal_profile_empty_and_bad_range_rejected():
    with pytest.raises(ValueError, match="cannot be empty"):
        azimuthal_profile(np.zeros((3, 0)))
    with pytest.raises(ValueError, match="must be > r_min"):
        azimuthal_profile(np.ones((5, 5)), r_min=3.0, r_max=3.0)
    with pytest.raises(ValueError, match="n_bins"):
        azimuthal_profile(np.ones((5, 5)), n_bins=0)


def test_azimuthal_profile_nan_poisons_its_bin():
    img = np.ones((5, 5))
    img[2, 4] = np.nan  # due +x of center -> theta 0 -> bin 0
    _, vals = azimuthal_profile(img, n_bins=4)
    assert np.isnan(vals[0])
    assert np.all(vals[1:] == 1.0)


# ---------------------------------------------------------------------------
# profiling.structure_tensor_orientation / directionality_histogram
# ---------------------------------------------------------------------------


def test_structure_tensor_empty_rejected():
    with pytest.raises(ValueError, match="cannot be empty"):
        structure_tensor_orientation(np.zeros((0, 4)))


def test_structure_tensor_1x1_is_zero_field():
    f = structure_tensor_orientation(np.array([[9.0]]))
    assert f.orientation.shape == (1, 1)
    assert f.orientation[0, 0] == 0.0
    assert f.coherency[0, 0] == 0.0
    assert f.energy[0, 0] == 0.0
    assert f.elevation is None


def test_structure_tensor_constant_2d_and_3d_are_zero_fields():
    f2 = structure_tensor_orientation(np.full((6, 6), 4.0))
    assert not f2.energy.any() and not f2.coherency.any() and not f2.orientation.any()
    f3 = structure_tensor_orientation(np.full((3, 4, 5), 4.0))
    assert f3.elevation is not None and f3.elevation.shape == (3, 4, 5)
    assert not f3.energy.any() and not f3.elevation.any()


def test_structure_tensor_zero_gradient_axis_gives_horizontal_zero_orientation():
    # Intensity varies only along y -> horizontal fibers -> orientation 0, coherency ~1.
    img = np.tile(np.arange(12, dtype=np.float64)[:, None], (1, 12))
    f = structure_tensor_orientation(img)
    assert np.all(f.energy > 0.0)
    assert np.allclose(f.orientation[3:-3, 3:-3], 0.0, atol=1e-9)
    assert np.allclose(f.coherency[3:-3, 3:-3], 1.0, atol=1e-9)


def test_structure_tensor_bad_sigma_rejected():
    with pytest.raises(ValueError, match="sigma"):
        structure_tensor_orientation(np.eye(4), sigma=0.0)
    with pytest.raises(ValueError, match="gradient_sigma"):
        structure_tensor_orientation(np.eye(4), gradient_sigma=float("nan"))


def test_structure_tensor_nan_input_yields_nan_energy_not_exception():
    img = np.eye(6)
    img[3, 3] = np.nan
    f = structure_tensor_orientation(img)
    assert f.energy.shape == (6, 6)
    assert np.isnan(f.energy[3, 3])
    assert np.all(np.isnan(f.energy))


def test_structure_tensor_inf_input_yields_nonfinite_energy():
    img = np.eye(6)
    img[3, 3] = np.inf
    f = structure_tensor_orientation(img)
    assert f.energy.shape == (6, 6)
    assert not np.isfinite(f.energy[3, 3])
    assert np.all(~np.isfinite(f.energy))


def test_directionality_constant_image_is_all_zero():
    d = directionality_histogram(np.full((8, 8), 1.0), n_bins=6)
    assert d.histogram.tolist() == [0.0] * 6
    assert d.dominant_angle_deg == 0.0
    assert d.dispersion_deg == 0.0
    assert d.order_parameter == 0.0
    assert d.angles_deg.tolist() == [-75.0, -45.0, -15.0, 15.0, 45.0, 75.0]


def test_directionality_empty_inputs_rejected():
    with pytest.raises(ValueError, match="cannot be empty"):
        directionality_histogram(np.zeros((0, 3)))
    empty = OrientationField(np.zeros(0), np.zeros(0), np.zeros(0))
    with pytest.raises(ValueError, match="non-empty"):
        directionality_histogram(empty)


def test_directionality_shape_mismatch_rejected():
    bad = OrientationField(np.zeros((2, 2)), np.zeros((2, 3)), np.zeros((2, 2)))
    with pytest.raises(ValueError, match="match in shape"):
        directionality_histogram(bad)


def test_directionality_nonfinite_field_entries_get_zero_weight():
    ori = np.array([0.0, np.nan, 0.0])
    coh = np.array([1.0, 1.0, np.inf])
    eng = np.array([2.0, 1.0, 1.0])
    d = directionality_histogram(OrientationField(ori, coh, eng), n_bins=2)
    # Weights are zeroed for the non-finite entries, so the histogram is right...
    assert d.histogram.tolist() == [0.0, 1.0]
    # ...but 0 * NaN leaks into the circular moments (current behavior, likely a bug).
    assert math.isnan(d.order_parameter)
    assert math.isnan(d.dominant_angle_deg)
    assert math.isnan(d.dispersion_deg)


def test_directionality_all_nan_field_is_zero_result():
    nan = np.full(4, np.nan)
    d = directionality_histogram(OrientationField(nan, np.ones(4), np.ones(4)), n_bins=3)
    assert d.histogram.tolist() == [0.0, 0.0, 0.0]
    assert d.order_parameter == 0.0


def test_nonfinite_profiling_paths_emit_no_runtime_warnings():
    inf_stack = np.ones((1, 4, 4))
    inf_stack[0, 1, 1] = np.inf
    nan_stack = np.ones((2, 4, 4))
    nan_stack[0, 1, 2] = np.nan
    inf_img = np.eye(6)
    inf_img[3, 3] = np.inf
    nan_img = np.eye(6)
    nan_img[3, 3] = np.nan
    all_inf = np.full((6, 6), np.inf)
    field = OrientationField(
        np.array([0.0, np.nan, np.inf, 0.0]),
        np.array([1.0, 1.0, 1.0, np.inf]),
        np.array([2.0, 1.0, 1.0, 1.0]),
    )
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        build_kymograph(inf_stack, [(1, 0), (1, 3)])
        build_kymograph(nan_stack, [(1, 0), (1, 3)])
        structure_tensor_orientation(inf_img)
        structure_tensor_orientation(nan_img)
        structure_tensor_orientation(all_inf)
        directionality_histogram(inf_img, n_bins=6)
        directionality_histogram(all_inf, n_bins=6)
        directionality_histogram(field, n_bins=2)
    runtime = [str(w.message) for w in caught if issubclass(w.category, RuntimeWarning)]
    assert runtime == []


def test_directionality_bad_params_rejected():
    with pytest.raises(ValueError, match="n_bins"):
        directionality_histogram(np.eye(4), n_bins=0)
    with pytest.raises(ValueError, match="sigma"):
        directionality_histogram(np.eye(4), sigma=-1.0)


# ---------------------------------------------------------------------------
# spectral.unmix_spectral
# ---------------------------------------------------------------------------


def test_unmix_identity_matrix_roundtrips_with_zero_residual():
    stack = np.array([[[1.0, 2.0]], [[3.0, 4.0]]])  # (C=2, 1, 2)
    out, rms = unmix_spectral(stack, np.eye(2), method="ols")
    assert np.allclose(out, stack)
    assert rms == pytest.approx(0.0, abs=1e-12)


def test_unmix_all_zero_stack_gives_zero_output_and_zero_rms():
    for method in ("nnls", "ols"):
        out, rms = unmix_spectral(np.zeros((2, 3, 3)), np.eye(2), method=method)
        assert out.shape == (2, 3, 3)
        assert not out.any()
        assert rms == 0.0


def test_unmix_rank_deficient_matrix_pinv_gives_minimum_norm_solution():
    m = np.array([[1.0, 1.0], [1.0, 1.0]])  # rank 1
    stack = np.full((2, 1, 1), 2.0)
    out, rms = unmix_spectral(stack, m, method="pinv")
    assert np.allclose(out[:, 0, 0], [1.0, 1.0])
    assert rms == pytest.approx(0.0, abs=1e-12)


def test_unmix_rank_deficient_matrix_inconsistent_data_leaves_residual():
    m = np.array([[1.0, 1.0], [1.0, 1.0]])
    stack = np.array([[[0.0]], [[2.0]]])  # channels disagree; no exact solution
    out, rms = unmix_spectral(stack, m, method="ols")
    assert np.allclose(out[:, 0, 0], [0.5, 0.5])
    assert rms == pytest.approx(1.0)


def test_unmix_zero_matrix_nnls_returns_zeros_with_data_rms():
    out, rms = unmix_spectral(np.full((2, 1, 1), 3.0), np.zeros((2, 2)), method="nnls")
    assert not out.any()
    assert rms == pytest.approx(3.0)


def test_unmix_nonfinite_inputs_rejected():
    ok = np.ones((2, 2, 2))
    with pytest.raises(ValueError, match="mixing_matrix contains non-finite"):
        unmix_spectral(ok, np.array([[1.0, np.nan], [0.0, 1.0]]))
    bad = ok.copy()
    bad[0, 0, 0] = np.nan
    with pytest.raises(ValueError, match="stack contains non-finite"):
        unmix_spectral(bad, np.eye(2))
    bad[0, 0, 0] = np.inf
    with pytest.raises(ValueError, match="stack contains non-finite"):
        unmix_spectral(bad, np.eye(2))
    with pytest.raises(ValueError, match="background contains non-finite"):
        unmix_spectral(ok, np.eye(2), background=np.inf)


def test_unmix_shape_and_argument_rejections():
    with pytest.raises(ValueError, match="2D"):
        unmix_spectral(np.ones((2, 2, 2)), np.ones(2))
    with pytest.raises(ValueError, match="channels, expected 2"):
        unmix_spectral(np.ones((3, 2, 2)), np.eye(2))
    with pytest.raises(ValueError, match="Expected 3D"):
        unmix_spectral(np.ones((2, 2)), np.eye(2))
    with pytest.raises(ValueError, match="stack cannot be empty"):
        unmix_spectral(np.zeros((2, 0, 3)), np.eye(2))
    with pytest.raises(ValueError, match="method must be"):
        unmix_spectral(np.ones((2, 2, 2)), np.eye(2), method="bogus")
    with pytest.raises(ValueError, match="n_iter"):
        unmix_spectral(np.ones((2, 2, 2)), np.eye(2), n_iter=0)


# ---------------------------------------------------------------------------
# spectral.compute_fret_ratio / compute_fret_efficiency
# ---------------------------------------------------------------------------


def test_fret_ratio_zero_donor_is_nan_and_excluded_from_stats():
    donor = np.array([[0.0, 2.0]])
    acceptor = np.array([[5.0, 4.0]])
    ratio, stats = compute_fret_ratio(donor, acceptor)
    assert np.isnan(ratio[0, 0])
    assert ratio[0, 1] == 2.0
    assert stats["n_pixels"] == 1
    assert stats["mean"] == 2.0


def test_fret_ratio_all_zero_donor_gives_all_nan_stats():
    ratio, stats = compute_fret_ratio(np.zeros((3, 3)), np.ones((3, 3)))
    assert np.isnan(ratio).all()
    assert stats["n_pixels"] == 0
    assert math.isnan(stats["mean"]) and math.isnan(stats["p90"])


def test_fret_ratio_donor_at_background_is_invalid():
    ratio, stats = compute_fret_ratio(
        np.array([[10.0]]), np.array([[3.0]]), background_donor=10.0
    )
    assert np.isnan(ratio[0, 0])
    assert stats["n_pixels"] == 0


def test_fret_ratio_nan_and_inf_pixels_are_masked_out():
    donor = np.array([[np.nan, 2.0, np.inf, 4.0]])
    acceptor = np.array([[1.0, np.inf, 1.0, 8.0]])
    ratio, stats = compute_fret_ratio(donor, acceptor)
    # inf donor survives the finite check only if d_sub is finite: it is not.
    assert np.isnan(ratio[0, :3]).all()
    assert ratio[0, 3] == 2.0
    assert stats["n_pixels"] == 1


def test_fret_ratio_1x1_ok_and_empty_rejected():
    ratio, stats = compute_fret_ratio(np.array([[2.0]]), np.array([[3.0]]))
    assert ratio.shape == (1, 1) and ratio[0, 0] == 1.5
    assert stats["std"] == 0.0 and stats["n_pixels"] == 1
    with pytest.raises(ValueError, match="non-empty array"):
        compute_fret_ratio(np.zeros((0, 3)), np.zeros((0, 3)))


def test_fret_ratio_rejections():
    with pytest.raises(ValueError, match="does not match acceptor shape"):
        compute_fret_ratio(np.ones((2, 2)), np.ones((2, 3)))
    with pytest.raises(ValueError, match="epsilon"):
        compute_fret_ratio(np.ones((2, 2)), np.ones((2, 2)), epsilon=0.0)
    with pytest.raises(ValueError, match="must be finite"):
        compute_fret_ratio(np.ones((2, 2)), np.ones((2, 2)), background_donor=float("nan"))
    with pytest.raises(ValueError, match="mask shape"):
        compute_fret_ratio(np.ones((2, 2)), np.ones((2, 2)), mask=np.ones((3, 3), bool))


def test_fret_efficiency_zero_post_bleach_is_nan_and_sensitized_zero_denominator():
    eff, stats = compute_fret_efficiency(np.array([[1.0]]), np.array([[0.0]]))
    assert np.isnan(eff[0, 0]) and stats["n_pixels"] == 0
    eff, stats = compute_fret_efficiency(
        np.array([[0.0]]), np.array([[0.0]]), mode="sensitized_emission"
    )
    assert np.isnan(eff[0, 0]) and stats["n_pixels"] == 0


def test_fret_efficiency_constant_inputs_and_bad_arguments():
    eff, stats = compute_fret_efficiency(np.full((2, 2), 1.0), np.full((2, 2), 4.0))
    assert np.all(eff == 0.75)
    assert stats["std"] == 0.0
    with pytest.raises(ValueError, match="mode must be"):
        compute_fret_efficiency(np.ones((2, 2)), np.ones((2, 2)), mode="nope")
    with pytest.raises(ValueError, match="g_factor"):
        compute_fret_efficiency(np.ones((2, 2)), np.ones((2, 2)), g_factor=0.0)


# ---------------------------------------------------------------------------
# spectral.fit_frap_recovery / fit_exponential_decay
# ---------------------------------------------------------------------------


def test_frap_fewer_than_three_samples_rejected():
    with pytest.raises(ValueError, match="at least 3"):
        fit_frap_recovery([0.0, 1.0], [1.0, 2.0])
    with pytest.raises(ValueError, match="at least 3"):
        fit_frap_recovery([], [])


def test_frap_degenerate_time_axes_rejected():
    with pytest.raises(ValueError, match="positive interval"):
        fit_frap_recovery([1.0, 1.0, 1.0], [1.0, 2.0, 3.0])
    with pytest.raises(ValueError, match="does not match"):
        fit_frap_recovery([0.0, 1.0, 2.0], [1.0, 2.0])
    with pytest.raises(ValueError, match="1D"):
        fit_frap_recovery(np.zeros((3, 1)), np.zeros(3))


def test_frap_nonfinite_inputs_rejected():
    with pytest.raises(ValueError, match="only finite"):
        fit_frap_recovery([0.0, 1.0, 2.0], [1.0, float("nan"), 2.0])
    with pytest.raises(ValueError, match="only finite"):
        fit_frap_recovery([0.0, float("inf"), 2.0], [1.0, 1.5, 2.0])
    with pytest.raises(ValueError, match="pre_bleach"):
        fit_frap_recovery([0.0, 1.0, 2.0], [1.0, 1.5, 2.0], pre_bleach=float("nan"))


def test_frap_all_zero_trace_fits_flat_zero_with_r2_one():
    t = np.arange(8, dtype=np.float64)
    r = fit_frap_recovery(t, np.zeros(8))
    assert np.allclose(r.fitted, 0.0, atol=1e-9)
    assert r.r_squared == 1.0
    assert r.amplitude == pytest.approx(0.0, abs=1e-9)
    assert r.i0 == pytest.approx(0.0, abs=1e-9)


def test_frap_constant_trace_fits_the_constant():
    t = np.arange(8, dtype=np.float64)
    r = fit_frap_recovery(t, np.full(8, 5.0))
    assert np.allclose(r.fitted, 5.0, atol=1e-6)
    assert r.r_squared == pytest.approx(1.0)


def test_frap_exactly_three_samples_has_no_covariance_and_infinite_stderr():
    r = fit_frap_recovery([0.0, 1.0, 2.0], [0.0, 0.6, 0.85])
    assert r.covariance is None
    assert r.param_stderr is not None
    assert all(math.isinf(v) for v in r.param_stderr.values())
    assert r.fitted.shape == (3,)


def test_decay_too_few_samples_rejected_per_component_count():
    with pytest.raises(ValueError, match="at least 3"):
        fit_exponential_decay([0.0, 1.0], [2.0, 1.0])
    with pytest.raises(ValueError, match="at least 4"):
        fit_exponential_decay([0.0, 1.0, 2.0], [3.0, 2.0, 1.0], components=2)
    with pytest.raises(ValueError, match="components must be 1 or 2"):
        fit_exponential_decay([0.0, 1.0, 2.0, 3.0], [4.0, 3.0, 2.0, 1.0], components=3)


def test_decay_nonfinite_and_zero_span_rejected():
    with pytest.raises(ValueError, match="only finite"):
        fit_exponential_decay([0.0, 1.0, 2.0], [1.0, float("inf"), 0.5])
    with pytest.raises(ValueError, match="only finite"):
        fit_exponential_decay([0.0, float("nan"), 2.0], [1.0, 0.7, 0.5])
    with pytest.raises(ValueError, match="positive interval"):
        fit_exponential_decay([2.0, 2.0, 2.0], [1.0, 0.7, 0.5])


def test_decay_all_zero_and_constant_traces_fit_exactly_flat():
    t = np.arange(8, dtype=np.float64)
    z = fit_exponential_decay(t, np.zeros(8))
    assert np.allclose(z.fitted, 0.0, atol=1e-9)
    assert z.r_squared == 1.0
    c = fit_exponential_decay(t, np.full(8, 3.0))
    assert np.allclose(c.fitted, 3.0, atol=1e-6)
    assert c.r_squared == pytest.approx(1.0)


def test_decay_exactly_three_samples_has_no_covariance():
    r = fit_exponential_decay([0.0, 1.0, 2.0], [3.0, 2.0, 1.5])
    assert r.components == 1
    assert r.covariance is None
    assert r.param_stderr is not None
    assert all(math.isinf(v) for v in r.param_stderr.values())


# ---------------------------------------------------------------------------
# Zero-Qt isolation
# ---------------------------------------------------------------------------


def test_importing_both_modules_does_not_load_pyside6():
    code = (
        "import sys\n"
        "import pyfiji.ext.profiling, pyfiji.ext.spectral\n"
        "assert 'PySide6' not in sys.modules, 'PySide6 leaked'\n"
        "print('clean')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "clean"
