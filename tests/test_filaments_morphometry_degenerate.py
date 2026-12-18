"""Pure-offline, zero-Qt degenerate-input contracts for ``ext.filaments`` and ``ext.morphometry``.

Every input is a tiny inline NumPy array (<= 16x16 / <= 8x8x8).  Behaviour that looks odd but is
current (e.g. Frangi responding to a constant image) is pinned in a clearly named test.
"""

from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import filaments, morphometry

pytestmark = pytest.mark.filterwarnings("ignore:invalid value encountered:RuntimeWarning")

NAN4 = np.full((4, 4), np.nan)
INF4 = np.full((4, 4), np.inf)


def _single_pixel(shape=(5, 5)):
    a = np.zeros(shape, dtype=bool)
    a[tuple(s // 2 for s in shape)] = True
    return a


# --------------------------------------------------------------------------- filaments: empty


@pytest.mark.parametrize(
    "call",
    [
        lambda a: filaments.hessian_eigenvalues_2d(a, sigma=1.0),
        lambda a: filaments.frangi_vesselness(a, sigmas=1.0),
        lambda a: filaments.tubeness_filter(a, sigma=1.0),
    ],
)
def test_filter_functions_reject_empty_with_value_error(call):
    with pytest.raises(ValueError, match=r"cannot be empty; got shape \(0, 0\)"):
        call(np.zeros((0, 0)))


def test_skeleton_functions_reject_empty_with_value_error():
    with pytest.raises(ValueError, match=r"Input cannot be empty; got shape \(0, 0\)"):
        filaments.skeletonize_2d(np.zeros((0, 0), dtype=bool))
    with pytest.raises(ValueError, match=r"Input cannot be empty; got shape \(0, 0\)"):
        filaments.analyze_skeleton(np.zeros((0, 0), dtype=bool))


def test_3d_filters_reject_empty_volume():
    with pytest.raises(ValueError, match=r"Volume cannot be empty; got shape \(0, 0, 0\)"):
        filaments.hessian_eigenvalues_3d(np.zeros((0, 0, 0)), sigma=1.0)
    with pytest.raises(ValueError, match=r"Volume cannot be empty; got shape \(0, 0, 0\)"):
        filaments.frangi_vesselness(np.zeros((0, 0, 0)), sigmas=1.0)


# --------------------------------------------------------------------------- filaments: 1x1


def test_hessian_1x1_returns_two_1x1_maps_near_zero():
    l1, l2 = filaments.hessian_eigenvalues_2d(np.ones((1, 1)), sigma=1.0)
    assert l1.shape == (1, 1)
    assert l2.shape == (1, 1)
    assert abs(float(l1[0, 0])) < 1e-12
    assert abs(float(l2[0, 0])) < 1e-12


def test_tubeness_1x1_is_numerically_zero():
    out = filaments.tubeness_filter(np.ones((1, 1)), sigma=1.0)
    assert out.shape == (1, 1)
    assert abs(float(out[0, 0])) < 1e-12


def test_skeletonize_1x1_foreground_survives():
    out = filaments.skeletonize_2d(np.ones((1, 1)))
    assert out.dtype == np.bool_
    assert out.shape == (1, 1)
    assert bool(out[0, 0]) is True


def test_analyze_skeleton_1x1_is_single_tree_without_branches():
    g = filaments.analyze_skeleton(np.ones((1, 1)))
    assert (g.n_branches, g.n_endpoints, g.n_junctions, g.n_trees) == (0, 0, 0, 1)
    assert g.total_length == 0.0
    assert g.branches == [] and g.endpoints == [] and g.junctions == []


# --------------------------------------------------------------------------- filaments: zero


def test_hessian_all_zero_is_exactly_zero():
    l1, l2 = filaments.hessian_eigenvalues_2d(np.zeros((4, 4)), sigma=1.0)
    assert l1.shape == l2.shape == (4, 4)
    assert not l1.any() and not l2.any()


@pytest.mark.parametrize("fn", [filaments.frangi_vesselness, filaments.tubeness_filter])
def test_vesselness_all_zero_is_exactly_zero_float64(fn):
    kw = {"sigmas": 1.0} if fn is filaments.frangi_vesselness else {"sigma": 1.0}
    out = fn(np.zeros((4, 4)), **kw)
    assert out.dtype == np.float64
    assert out.shape == (4, 4)
    assert not out.any()


def test_frangi_all_zero_volume_is_exactly_zero():
    out = filaments.frangi_vesselness(np.zeros((4, 4, 4)), sigmas=1.0)
    assert out.shape == (4, 4, 4)
    assert not out.any()


def test_skeleton_all_zero_stays_empty_copy():
    mask = np.zeros((4, 4), dtype=bool)
    out = filaments.skeletonize_2d(mask)
    assert out.shape == (4, 4)
    assert not out.any()
    assert out is not mask


def test_analyze_skeleton_all_zero_is_empty_graph():
    g = filaments.analyze_skeleton(np.zeros((4, 4)))
    assert (g.n_branches, g.n_endpoints, g.n_junctions, g.n_trees) == (0, 0, 0, 0)
    assert g.total_length == 0.0


# --------------------------------------------------------------------------- filaments: foreground


def test_skeletonize_all_foreground_collapses_to_single_pixel():
    out = filaments.skeletonize_2d(np.ones((4, 4), dtype=bool))
    assert int(out.sum()) == 1
    assert bool(out[1, 1]) is True


def test_skeletonize_single_pixel_is_fixed_point():
    sp = _single_pixel()
    assert np.array_equal(filaments.skeletonize_2d(sp), sp)


def test_skeletonize_horizontal_line_is_fixed_point_and_analyzes_to_one_branch():
    line = np.zeros((4, 4), dtype=bool)
    line[1, :] = True
    sk = filaments.skeletonize_2d(line)
    assert int(sk.sum()) == 4
    g = filaments.analyze_skeleton(sk)
    assert (g.n_branches, g.n_endpoints, g.n_junctions, g.n_trees) == (1, 2, 0, 1)
    assert g.endpoints == [(1, 0), (1, 3)]
    assert g.total_length == 3.0
    assert filaments.analyze_skeleton(sk, pixel_size=2.0).total_length == 6.0


def test_analyze_skeleton_single_pixel_has_no_endpoints_or_length():
    g = filaments.analyze_skeleton(_single_pixel())
    assert (g.n_branches, g.n_endpoints, g.n_junctions, g.n_trees) == (0, 0, 0, 1)
    assert g.total_length == 0.0
    assert g.endpoints == []


def test_analyze_skeleton_dense_block_pins_one_junction_cluster_no_branches():
    """Pins current behaviour: a fully filled 4x4 is not a skeleton; it reads as 1 junction."""
    g = filaments.analyze_skeleton(np.ones((4, 4), dtype=bool))
    assert (g.n_branches, g.n_endpoints, g.n_junctions, g.n_trees) == (0, 0, 1, 1)
    assert g.total_length == 0.0


# --------------------------------------------------------------------------- filaments: constant


def test_hessian_constant_image_is_numerically_zero():
    l1, l2 = filaments.hessian_eigenvalues_2d(np.full((4, 4), 5.0), sigma=1.0)
    assert float(np.max(np.abs(l1))) < 1e-10
    assert float(np.max(np.abs(l2))) < 1e-10


def test_tubeness_constant_image_is_numerically_zero():
    out = filaments.tubeness_filter(np.full((4, 4), 5.0), sigma=1.0)
    assert float(np.max(np.abs(out))) < 1e-10


def test_frangi_constant_image_responds_everywhere_pinned_quirk():
    """Pins current behaviour: flat input gives a uniform non-zero Frangi response (~0.8647)."""
    out = filaments.frangi_vesselness(np.full((4, 4), 5.0), sigmas=1.0)
    assert out.shape == (4, 4)
    assert np.allclose(out, 1.0 - np.exp(-2.0), atol=1e-6)


# --------------------------------------------------------------------------- filaments: NaN / Inf


def test_hessian_nan_input_propagates_nan_everywhere():
    l1, l2 = filaments.hessian_eigenvalues_2d(NAN4, sigma=1.0)
    assert np.isnan(l1).all() and np.isnan(l2).all()


@pytest.mark.parametrize("arr", [NAN4, INF4], ids=["nan", "inf"])
def test_frangi_and_tubeness_nonfinite_input_yield_all_zero(arr):
    assert not filaments.frangi_vesselness(arr, sigmas=1.0).any()
    assert not filaments.tubeness_filter(arr, sigma=1.0).any()


@pytest.mark.parametrize("arr", [NAN4, INF4], ids=["nan", "inf"])
def test_hessian_nonfinite_input_never_returns_finite_values(arr):
    l1, l2 = filaments.hessian_eigenvalues_2d(arr, sigma=1.0)
    assert l1.shape == l2.shape == (4, 4)
    assert not np.isfinite(l1).any() and not np.isfinite(l2).any()


def test_frangi_nan_volume_yields_all_zero():
    out = filaments.frangi_vesselness(np.full((4, 4, 4), np.nan), sigmas=1.0)
    assert out.shape == (4, 4, 4)
    assert not out.any()


@pytest.mark.parametrize("arr", [NAN4, INF4], ids=["nan", "inf"])
def test_skeleton_treats_nonfinite_as_foreground(arr):
    """NaN and Inf are both ``!= 0`` so they binarize to foreground."""
    out = filaments.skeletonize_2d(arr)
    assert int(out.sum()) == 1
    g = filaments.analyze_skeleton(arr)
    assert (g.n_branches, g.n_endpoints, g.n_junctions, g.n_trees) == (0, 0, 1, 1)


# --------------------------------------------------------------------------- filaments: invalid


@pytest.mark.parametrize("bad", [0, -1.0, float("nan"), float("inf")])
def test_invalid_sigma_raises_value_error(bad):
    with pytest.raises(ValueError, match="sigma must be finite and > 0"):
        filaments.hessian_eigenvalues_2d(np.ones((4, 4)), sigma=bad)
    with pytest.raises(ValueError, match="sigmas must be finite and > 0"):
        filaments.frangi_vesselness(np.ones((4, 4)), sigmas=bad)
    with pytest.raises(ValueError, match="sigma must be finite and > 0"):
        filaments.tubeness_filter(np.ones((4, 4)), sigma=bad)


def test_frangi_rejects_empty_sigma_sequence():
    with pytest.raises(ValueError, match="sigmas must be non-empty"):
        filaments.frangi_vesselness(np.ones((4, 4)), sigmas=[])


def test_wrong_ndim_raises_value_error_with_shape():
    with pytest.raises(ValueError, match=r"Expected 2-D or 3-D image/volume; got shape \(4,\)"):
        filaments.frangi_vesselness(np.ones(4))
    with pytest.raises(ValueError, match=r"got shape \(2, 2, 2, 2\)"):
        filaments.frangi_vesselness(np.ones((2, 2, 2, 2)))
    with pytest.raises(ValueError, match=r"Expected 2-D image; got shape \(2, 2, 2\)"):
        filaments.hessian_eigenvalues_2d(np.ones((2, 2, 2)))
    with pytest.raises(ValueError, match=r"Expected 2-D array; got shape \(2, 2, 2\)"):
        filaments.skeletonize_2d(np.ones((2, 2, 2)))


def test_analyze_skeleton_rejects_nonpositive_pixel_size():
    with pytest.raises(ValueError, match="pixel_size must be finite and > 0"):
        filaments.analyze_skeleton(np.ones((2, 2)), pixel_size=0)


def test_trace_filament_on_zero_image_returns_straight_diagonal_path():
    path, cost = filaments.trace_filament(np.zeros((4, 4)), (0, 0), (3, 3))
    assert path.tolist() == [[0, 0], [1, 1], [2, 2], [3, 3]]
    assert np.isfinite(cost) and cost > 0.0


# --------------------------------------------------------------------------- morphometry: euler


@pytest.mark.parametrize(
    ("arr", "expected"),
    [
        (np.zeros((0, 0), dtype=bool), 0),
        (np.ones((1, 1), dtype=bool), 1),
        (np.zeros((4, 4), dtype=bool), 0),
        (np.ones((4, 4), dtype=bool), 1),
        (_single_pixel(), 1),
        (np.full((4, 4), np.nan), 0),
        (np.zeros((0, 0, 0), dtype=bool), 0),
        (np.zeros((4, 4, 4), dtype=bool), 0),
        (np.ones((4, 4, 4), dtype=bool), 1),
        (_single_pixel((5, 5, 5)), 1),
        (np.full((4, 4, 4), np.nan), 0),
    ],
    ids=[
        "empty2d", "1x1", "zero2d", "ones2d", "single2d", "nan2d",
        "empty3d", "zero3d", "ones3d", "single3d", "nan3d",
    ],
)
def test_euler_characteristic_degenerate_values(arr, expected):
    assert morphometry.euler_characteristic(arr) == expected


def test_euler_characteristic_rejects_1d():
    with pytest.raises(ValueError, match=r"Expected 2D or 3D array; got shape \(4,\)"):
        morphometry.euler_characteristic(np.ones(4))


def test_euler_characteristic_ring_has_one_hole():
    ring = np.ones((3, 3), dtype=bool)
    ring[1, 1] = False
    assert morphometry.euler_characteristic(ring) == 0


# --------------------------------------------------------------------------- morphometry: thickness


def test_local_thickness_2d_empty_returns_empty_float_map():
    out = morphometry.local_thickness_2d(np.zeros((0, 0), dtype=bool))
    assert out.shape == (0, 0)
    assert out.dtype == np.float64


def test_local_thickness_2d_zero_and_nan_are_all_zero():
    for arr in (np.zeros((4, 4), dtype=bool), NAN4):
        out = morphometry.local_thickness_2d(arr)
        assert out.shape == (4, 4)
        assert not out.any()


def test_local_thickness_2d_all_foreground_is_infinite_pinned_quirk():
    """Pins current behaviour: no background means every foreground pixel reads +inf."""
    for arr in (np.ones((1, 1), dtype=bool), np.ones((4, 4), dtype=bool)):
        out = morphometry.local_thickness_2d(arr)
        assert out.shape == arr.shape
        assert np.isposinf(out).all()


def test_local_thickness_2d_single_pixel_has_diameter_two_at_pixel_only():
    out = morphometry.local_thickness_2d(_single_pixel())
    assert out[2, 2] == 2.0
    assert float(out.sum()) == 2.0


def test_local_thickness_3d_degenerate_values():
    empty = morphometry.local_thickness_3d(np.zeros((0, 0, 0), dtype=bool))
    assert empty.shape == (0, 0, 0)
    for arr in (np.zeros((4, 4, 4), dtype=bool), np.full((4, 4, 4), np.nan)):
        out = morphometry.local_thickness_3d(arr)
        assert out.shape == (4, 4, 4)
        assert not out.any()
    full = morphometry.local_thickness_3d(np.ones((4, 4, 4), dtype=bool))
    assert np.isposinf(full).all()
    single = morphometry.local_thickness_3d(_single_pixel((5, 5, 5)))
    assert single[2, 2, 2] == 2.0
    assert float(single.sum()) == 2.0


def test_local_thickness_rejects_wrong_ndim():
    with pytest.raises(ValueError, match=r"Expected 3D array; got shape \(4, 4\)"):
        morphometry.local_thickness_3d(np.ones((4, 4)))
    with pytest.raises(ValueError, match=r"Expected 2D array; got shape \(4, 4, 4\)"):
        morphometry.local_thickness_2d(np.ones((4, 4, 4)))


# --------------------------------------------------------------------------- morphometry: sholl


@pytest.mark.parametrize(
    ("arr", "origin"),
    [
        (np.zeros((0, 0), dtype=bool), (0.0, 0.0)),
        (np.ones((1, 1), dtype=bool), (0.0, 0.0)),
        (np.zeros((4, 4), dtype=bool), (1.5, 1.5)),
        (_single_pixel(), (2.0, 2.0)),
        (np.full((4, 4), np.nan), (1.5, 1.5)),
        (_single_pixel((5, 5, 5)), (2.0, 2.0, 2.0)),
        (np.ones((3, 3, 3), dtype=bool), (1.0, 1.0, 1.0)),
    ],
    ids=["empty", "1x1", "zero", "single2d", "nan", "single3d", "ones3d"],
)
def test_sholl_degenerate_inputs_give_empty_profile_and_zero_scalars(arr, origin):
    r = morphometry.sholl_analysis(arr)
    assert r.radii.shape == (0,)
    assert r.intersections.shape == (0,)
    assert r.area_normalized.shape == (0,)
    assert r.origin == origin
    assert (r.critical_radius, r.max_intersections, r.mean_intersections) == (0.0, 0, 0.0)
    assert (r.enclosing_radius, r.ramification_index) == (0.0, 0.0)
    assert (r.sholl_decay, r.regression_r2) == (0.0, 0.0)


def test_sholl_all_foreground_4x4_has_single_shell_with_four_crossings():
    r = morphometry.sholl_analysis(np.ones((4, 4), dtype=bool))
    assert r.radii.tolist() == [2.0]
    assert r.intersections.tolist() == [4]
    assert r.max_intersections == 4
    assert r.critical_radius == 2.0
    assert r.origin == (1.5, 1.5)
    assert r.area_normalized.tolist() == pytest.approx([4.0 / (np.pi * 4.0)])


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"r_step": 0}, "r_step must be > 0.0"),
        ({"r_step": -1}, "r_step must be > 0.0"),
        ({"r_step": float("nan")}, "r_step must be finite"),
        ({"origin": (1,)}, "origin must have 2 coordinates; got 1"),
        ({"soma_radius": -1}, "soma_radius must be >= 0.0"),
    ],
)
def test_sholl_invalid_parameters_raise_value_error(kwargs, message):
    with pytest.raises(ValueError, match=message):
        morphometry.sholl_analysis(_single_pixel(), **kwargs)


# --------------------------------------------------------------------------- morphometry: lacunarity


def test_fractal_lacunarity_rejects_empty_mask():
    with pytest.raises(ValueError, match=r"mask cannot have zero-sized dimensions; got shape \(0, 0\)"):
        morphometry.fractal_lacunarity(np.zeros((0, 0), dtype=bool))


@pytest.mark.parametrize(
    ("arr", "count", "lac"),
    [
        (np.ones((1, 1), dtype=bool), 1, 1.0),
        (np.zeros((4, 4), dtype=bool), 0, 0.0),
        (np.ones((4, 4), dtype=bool), 4, 1.0),
        (_single_pixel(), 1, 4.0),
        (np.full((4, 4), np.nan), 0, 0.0),
        (_single_pixel((5, 5, 5)), 1, 8.0),
        (np.ones((3, 3, 3), dtype=bool), 8, 1.0),
    ],
    ids=["1x1", "zero", "ones", "single2d", "nan", "single3d", "ones3d"],
)
def test_fractal_lacunarity_degenerate_single_scale_values(arr, count, lac):
    r = morphometry.fractal_lacunarity(arr)
    assert r.box_sizes.tolist() == [2]
    assert r.box_counts.tolist() == [count]
    assert r.lacunarity.tolist() == [lac]
    assert r.mean_lacunarity == lac
    assert r.fractal_dimension == 0.0
    assert r.r_squared == 0.0


def test_fractal_lacunarity_invalid_box_parameters_raise():
    ones = np.ones((4, 4), dtype=bool)
    with pytest.raises(ValueError, match="min_box must be >= 1; got 0"):
        morphometry.fractal_lacunarity(ones, min_box=0)
    with pytest.raises(ValueError, match="max_box must be >= 2; got 0"):
        morphometry.fractal_lacunarity(ones, max_box=0)


# --------------------------------------------------------------------------- zero-Qt isolation


def test_modules_import_without_pyside6_in_fresh_interpreter():
    code = (
        "import sys\n"
        "import pyfiji.ext.filaments, pyfiji.ext.morphometry\n"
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
