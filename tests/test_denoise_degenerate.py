"""Pure-offline, zero-Qt degenerate-input suite for ``pyfiji.ext.denoise``."""
from __future__ import annotations

import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext.denoise import (
    anisotropic_diffusion_2d,
    anscombe_denoise,
    bilateral_filter_2d,
    extended_depth_of_field,
    non_local_means_2d,
)
from pyfiji.ij1.image_plus import GRAY8, GRAY16, ArrayPlanes, ImagePlus

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


def _img(h=8, w=8, seed=0):
    rng = np.random.default_rng(seed)
    base = np.zeros((h, w))
    base[:, w // 2 :] = 100.0
    return base + rng.normal(0.0, 2.0, (h, w)) + 50.0


def _stack(z=3, h=8, w=8, seed=1):
    rng = np.random.default_rng(seed)
    return rng.uniform(10.0, 200.0, (z, h, w))


_FILTERS = {
    "bilateral": lambda a, **k: bilateral_filter_2d(a, sigma_spatial=1.0, **k),
    "aniso": lambda a, **k: anisotropic_diffusion_2d(a, n_iter=2, **k),
    "nlm": lambda a, **k: non_local_means_2d(a, patch_radius=1, search_radius=2, **k),
    "anscombe": lambda a, **k: anscombe_denoise(a, method="gaussian", **k),
}


# ---------------------------------------------------------------- validation
@pytest.mark.parametrize("name", list(_FILTERS))
@pytest.mark.parametrize(
    "bad",
    [np.zeros(4), np.zeros((2, 4, 4)), np.zeros((0, 4)), np.zeros((4, 0))],
    ids=["1d", "3d", "empty_rows", "empty_cols"],
)
def test_bad_shapes_raise(name, bad):
    with pytest.raises(ValueError):
        _FILTERS[name](bad)


@pytest.mark.parametrize("bad", [True, float("nan"), float("inf"), 0.0, -1.0])
def test_bilateral_bad_sigmas(bad):
    with pytest.raises(ValueError):
        bilateral_filter_2d(_img(), sigma_spatial=bad)
    with pytest.raises(ValueError):
        bilateral_filter_2d(_img(), sigma_range=bad)


@pytest.mark.parametrize("bad", [-1, True, 1.5, "2"])
def test_bilateral_bad_radius(bad):
    with pytest.raises(ValueError):
        bilateral_filter_2d(_img(), radius=bad)


@pytest.mark.parametrize(
    "kw",
    [
        {"kappa": 0.0},
        {"kappa": float("nan")},
        {"kappa": True},
        {"gamma": 0.26},
        {"gamma": 0.0},
        {"gamma": float("inf")},
        {"option": 3},
        {"option": 0},
        {"option": True},
        {"n_iter": -1},
        {"n_iter": True},
        {"n_iter": 1.0},
    ],
)
def test_aniso_bad_params(kw):
    with pytest.raises(ValueError):
        anisotropic_diffusion_2d(_img(), **kw)


@pytest.mark.parametrize(
    "kw",
    [
        {"h": 0.0},
        {"h": float("nan")},
        {"h": True},
        {"sigma": -1.0},
        {"sigma": float("inf")},
        {"sigma": True},
        {"patch_radius": -1},
        {"search_radius": -1},
        {"patch_radius": True},
    ],
)
def test_nlm_bad_params(kw):
    with pytest.raises(ValueError):
        non_local_means_2d(_img(), **kw)


@pytest.mark.parametrize(
    "kw",
    [
        {"gain": 0.0},
        {"gain": True},
        {"read_noise": -1.0},
        {"baseline": float("nan")},
        {"baseline": True},
        {"method": "bogus"},
        {"h": 0.0},
        {"sigma_spatial": float("inf")},
    ],
)
def test_anscombe_bad_params(kw):
    with pytest.raises(ValueError):
        anscombe_denoise(_img(), **kw)


@pytest.mark.parametrize(
    "kw",
    [
        {"method": "bogus"},
        {"window_size": 4},
        {"window_size": 0},
        {"window_size": True},
        {"temperature": 0.0},
        {"temperature": float("nan")},
        {"temperature": True},
        {"smooth_height_sigma": -1.0},
        {"smooth_height_sigma": float("inf")},
    ],
)
def test_edof_bad_params(kw):
    with pytest.raises(ValueError):
        extended_depth_of_field(_stack(), **kw)


@pytest.mark.parametrize(
    "bad", [np.zeros((4, 4)), np.zeros(4), np.zeros((0, 4, 4)), np.zeros((2, 0, 4))]
)
def test_edof_bad_stack(bad):
    with pytest.raises(ValueError):
        extended_depth_of_field(bad)


# --------------------------------------------------- boundary & trivial shapes
@pytest.mark.parametrize("name", list(_FILTERS))
@pytest.mark.parametrize("shape", [(1, 1), (1, 7), (7, 1)])
def test_degenerate_shapes_finite(name, shape):
    out = _FILTERS[name](np.full(shape, 5.0) + np.arange(np.prod(shape)).reshape(shape))
    assert out.shape == shape
    assert np.all(np.isfinite(out))


@pytest.mark.parametrize("name", list(_FILTERS))
def test_constant_array_unchanged(name):
    a = np.full((6, 6), 7.0)
    out = _FILTERS[name](a)
    assert out.shape == a.shape
    assert np.all(np.isfinite(out))
    if name != "anscombe":
        np.testing.assert_allclose(out, a, atol=1e-9)


def test_trivial_zero_params_return_copy():
    a = _img()
    out = bilateral_filter_2d(a, radius=0)
    assert np.array_equal(out, a) and out is not a
    out = non_local_means_2d(a, search_radius=0)
    assert np.array_equal(out, a) and out is not a
    out = anisotropic_diffusion_2d(a, n_iter=0)
    assert np.array_equal(out, a) and out is not a


def test_nlm_patch_radius_zero_finite():
    out = non_local_means_2d(_img(), patch_radius=0, search_radius=1, h=5.0)
    assert np.all(np.isfinite(out))


def test_anscombe_negative_pixels_finite_nonnegative():
    a = _img() - 120.0
    for method in ("gaussian", "bilateral", "nlm"):
        out = anscombe_denoise(a, method=method)
        assert np.all(np.isfinite(out))
        assert out.min() >= 0.0


def test_edof_single_plane():
    s = _stack(z=1)
    fused, hmap = extended_depth_of_field(s)
    np.testing.assert_array_equal(fused, s[0])
    assert hmap.dtype == np.float32 and not hmap.any()
    fused, hmap = extended_depth_of_field(s, temperature=0.5)
    np.testing.assert_array_equal(fused, s[0])
    assert not hmap.any()


@pytest.mark.parametrize("method", ["laplacian", "sobel", "tenengrad", "variance"])
@pytest.mark.parametrize("temp", [None, 0.1])
def test_edof_methods(method, temp):
    s = _stack()
    fused, hmap = extended_depth_of_field(
        s, method=method, window_size=3, temperature=temp, smooth_height_sigma=0.0
    )
    assert fused.shape == (8, 8) and hmap.shape == (8, 8)
    assert hmap.dtype == np.float32
    assert np.all(np.isfinite(fused)) and np.all(np.isfinite(hmap))
    assert hmap.min() >= 0.0 and hmap.max() <= 2.0


def test_edof_picks_sharp_plane():
    s = np.full((3, 8, 8), 100.0)
    s[1] = 100.0 + 50.0 * (np.indices((8, 8)).sum(axis=0) % 2)
    fused, hmap = extended_depth_of_field(s, window_size=3, smooth_height_sigma=0.0)
    np.testing.assert_allclose(fused, s[1])
    np.testing.assert_allclose(hmap, 1.0)


# ------------------------------------------------------- Wave 103 bug pins
def _finite(out, ref=None, atol=None):
    assert np.all(np.isfinite(out))
    if ref is not None:
        np.testing.assert_allclose(out, ref, atol=atol)


@pytest.mark.parametrize("tiny", [1e-200, 1e-160])
def test_bilateral_tiny_sigmas(tiny):
    a = _img()
    for kw in ({"sigma_spatial": tiny}, {"sigma_range": tiny}):
        out = bilateral_filter_2d(a, radius=2, **kw)
        _finite(out, a, atol=1e-6)


@pytest.mark.parametrize("tiny", [1e-200, 1e-160])
@pytest.mark.parametrize("option", [1, 2])
def test_aniso_tiny_kappa(tiny, option):
    a = _img()
    out = anisotropic_diffusion_2d(a, n_iter=3, kappa=tiny, option=option)
    assert np.all(np.isfinite(out))
    assert out.min() >= a.min() - 1e-6 and out.max() <= a.max() + 1e-6


@pytest.mark.parametrize("kw", [{"h": 1e-200}, {"h": 1e-160}, {"sigma": 1e-200}])
def test_nlm_tiny_h_sigma(kw):
    a = _img()
    out = non_local_means_2d(a, patch_radius=1, search_radius=2, **kw)
    assert np.all(np.isfinite(out))
    assert out.min() >= a.min() - 1e-6 and out.max() <= a.max() + 1e-6


def test_nlm_high_offset_clamp():
    rng = np.random.default_rng(3)
    a = 1e8 + rng.uniform(0.0, 1e-3, (8, 8))
    out = non_local_means_2d(a, patch_radius=1, search_radius=2, h=1.0, sigma=0.0)
    assert np.all(np.isfinite(out))
    assert out.min() >= 1e8 - 1e-3 and out.max() <= 1e8 + 2e-3


def test_edof_tiny_temperature():
    fused, hmap = extended_depth_of_field(
        _stack(), window_size=3, temperature=1e-300
    )
    assert np.all(np.isfinite(fused)) and np.all(np.isfinite(hmap))
    assert hmap.min() >= 0.0 and hmap.max() <= 2.0


def test_tiny_spatial_sigmas_no_overflow():
    out = anscombe_denoise(_img() + 5.0, method="gaussian", sigma_spatial=1e-300)
    assert np.all(np.isfinite(out))
    out = anscombe_denoise(_img() + 5.0, method="bilateral", sigma_spatial=1e-300)
    assert np.all(np.isfinite(out))
    fused, hmap = extended_depth_of_field(_stack(), smooth_height_sigma=1e-300)
    assert np.all(np.isfinite(fused)) and np.all(np.isfinite(hmap))


@pytest.mark.parametrize("bad", [np.inf, -np.inf, np.nan])
@pytest.mark.parametrize("name", list(_FILTERS))
def test_nonfinite_pixels_no_warning(name, bad):
    a = _img()
    a[3, 3] = bad
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        out = _FILTERS[name](a)
    assert out.shape == a.shape
    # Far-away pixels untouched by the bad one remain finite for local filters.
    if name in ("bilateral", "aniso"):
        assert np.isfinite(out[0, 0])


@pytest.mark.parametrize("bad", [np.inf, np.nan])
@pytest.mark.parametrize("temp", [None, 0.1])
def test_edof_nonfinite_no_warning(bad, temp):
    s = _stack()
    s[1, 4, 4] = bad
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        fused, hmap = extended_depth_of_field(s, window_size=3, temperature=temp)
    assert fused.shape == (8, 8) and hmap.shape == (8, 8)
    assert hmap.dtype == np.float32


# ------------------------------------------------------ ImagePlus dtype
@pytest.mark.parametrize(
    ("dtype", "itype"), [(np.uint8, GRAY8), (np.uint16, GRAY16)]
)
def test_image_plus_dtype_preserved(dtype, itype):
    px = (_img(6, 6) * 2).astype(dtype)
    imp = ImagePlus("t", ArrayPlanes(px[None, None, None]), image_type=itype)
    out = bilateral_filter_2d(imp, sigma_spatial=1.0, radius=1)
    assert isinstance(out, ImagePlus)
    assert out.planes.dtype == dtype
    assert tuple(out.planes.shape) == (1, 1, 1, 6, 6)
    assert out.title == "Bilateral_t"

    stack = np.stack([px, px[::-1]], axis=0)[None, :, None]
    simp = ImagePlus("s", ArrayPlanes(stack), image_type=itype)
    fused, hmap = extended_depth_of_field(simp, window_size=3)
    assert isinstance(fused, ImagePlus)
    assert fused.planes.dtype == dtype
    assert tuple(fused.planes.shape) == (1, 1, 1, 6, 6)
    assert hmap.dtype == np.float32 and hmap.shape == (6, 6)


# ------------------------------------------------------------- zero Qt
def test_zero_qt_subprocess():
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext.denoise import bilateral_filter_2d\n"
        "out = bilateral_filter_2d(np.ones((1, 1)), sigma_spatial=1e-200)\n"
        "assert out.shape == (1, 1)\n"
        "bad = [m for m in ('PySide6', 'shiboken6', 'pyfiji.ui') if m in sys.modules]\n"
        "assert not bad, bad\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert res.returncode == 0, res.stderr
