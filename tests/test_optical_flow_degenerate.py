"""Pure-offline, zero-Qt degenerate-input suite for `pyfiji.ext.optical_flow`.

Pins the Wave 103 fixes (O1 PIV constant-frame warnings, O4 tiny-sigma overflow, O5 non-finite
`cval` on integer/bool images) and the validation / boundary contracts of the public API.
Run with `-W error::RuntimeWarning`: every test here must stay warning-free.
"""
from __future__ import annotations

import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext.optical_flow import (
    flow_kinematics,
    optical_flow_hs,
    optical_flow_lk,
    optical_flow_pyramid,
    piv_flow,
    register_elastic_stack,
    warp_flow_2d,
)
from pyfiji.ij1.image_plus import ImagePlus

_RNG = np.random.default_rng(104)
TEX = _RNG.random((10, 10))
TEX2 = _RNG.random((10, 10))
NAN = float("nan")
INF = float("inf")

FLOW_FUNCS = [optical_flow_lk, optical_flow_hs, optical_flow_pyramid]


@pytest.fixture(autouse=True)
def _no_runtime_warnings():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        yield


def _imp(arr):
    return ImagePlus.from_array("t", np.asarray(arr))


# ---------------------------------------------------------------- frame validation
@pytest.mark.parametrize("fn", FLOW_FUNCS)
@pytest.mark.parametrize(
    "f0,f1",
    [
        (np.zeros(5), np.zeros(5)),
        (np.zeros((2, 3, 3)), np.zeros((2, 3, 3))),
        (np.zeros((0, 4)), np.zeros((0, 4))),
        (np.zeros((4, 0)), np.zeros((4, 0))),
        (np.zeros((4, 4)), np.zeros((4, 5))),
    ],
)
def test_flow_bad_frames(fn, f0, f1):
    with pytest.raises(ValueError):
        fn(f0, f1)


def test_flow_multi_plane_imageplus_rejected():
    stack = _imp(np.zeros((2, 4, 4), dtype=np.uint8))
    with pytest.raises(ValueError, match="single-plane"):
        optical_flow_lk(stack, stack)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"window_radius": 0},
        {"window_radius": True},
        {"sigma": -1.0},
        {"sigma": NAN},
        {"sigma": INF},
        {"tau": -1.0},
        {"tau": NAN},
    ],
)
def test_lk_bad_params(kwargs):
    with pytest.raises(ValueError):
        optical_flow_lk(TEX, TEX2, **kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"alpha": 0.0},
        {"alpha": -1.0},
        {"alpha": NAN},
        {"n_iter": 0},
        {"n_iter": True},
        {"tol": -1.0},
        {"tol": INF},
        {"sigma": -0.5},
    ],
)
def test_hs_bad_params(kwargs):
    with pytest.raises(ValueError):
        optical_flow_hs(TEX, TEX2, **kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"method": "xx"},
        {"levels": 0},
        {"levels": True},
        {"window_radius": 0},
        {"alpha": 0.0},
        {"n_iter": 0},
        {"warp_iters": 0},
        {"warp_iters": True},
        {"sigma": NAN},
    ],
)
def test_pyramid_bad_params(kwargs):
    with pytest.raises(ValueError):
        optical_flow_pyramid(TEX, TEX2, **kwargs)


# ---------------------------------------------------------------- boundary / trivial
@pytest.mark.parametrize("fn", FLOW_FUNCS)
@pytest.mark.parametrize("shape", [(1, 1), (1, 7), (7, 1)])
def test_flow_tiny_shapes_finite(fn, shape):
    flow = fn(_RNG.random(shape), _RNG.random(shape))
    assert flow.shape == (2, *shape)
    assert np.isfinite(flow).all()


@pytest.mark.parametrize("fn", FLOW_FUNCS)
def test_flow_constant_frames_zero(fn):
    c = np.full((8, 8), 3.0)
    assert not fn(c, c).any()
    assert not fn(c, c + 1.0).any()


def test_flow_accepts_imageplus():
    imp = _imp(np.round(TEX * 200).astype(np.uint8))
    flow = optical_flow_lk(imp, imp)
    assert flow.shape == (2, 10, 10)
    assert not flow.any()


# ---------------------------------------------------------------- O4 tiny sigma
@pytest.mark.parametrize("fn", [optical_flow_lk, optical_flow_hs])
def test_o4_tiny_sigma_no_overflow(fn):
    flow = fn(TEX, TEX2, sigma=1e-300)
    assert flow.shape == (2, 10, 10)
    assert np.isfinite(flow).all()


# ---------------------------------------------------------------- Inf / NaN frames
@pytest.mark.parametrize("bad", [NAN, INF])
@pytest.mark.parametrize("fn", [optical_flow_lk, optical_flow_hs])
def test_nonfinite_frames_zero_warnings(fn, bad):
    f1 = TEX2.copy()
    f1[3, 3] = bad
    flow = fn(TEX, f1)
    assert flow.shape == (2, 10, 10)


@pytest.mark.parametrize("bad", [NAN, INF])
def test_nonfinite_frames_piv_zero_warnings(bad):
    f1 = TEX2.copy()
    f1[3, 3] = bad
    res = piv_flow(TEX, f1, block_size=4, overlap=2)
    assert res.dense_flow.shape == (2, 10, 10)
    f0 = TEX.copy()
    f0[3, 3] = bad
    piv_flow(f0, TEX2, block_size=4, overlap=2)


# ---------------------------------------------------------------- PIV
@pytest.mark.parametrize(
    "kwargs",
    [
        {"block_size": 1},
        {"block_size": True},
        {"block_size": 4, "overlap": 4},
        {"block_size": 4, "overlap": -1},
        {"block_size": 4, "overlap": True},
        {"block_size": 4, "overlap": 2, "search_radius": -1},
        {"block_size": 4, "overlap": 2, "search_radius": True},
        {"block_size": 12, "overlap": 2},
    ],
)
def test_piv_bad_params(kwargs):
    with pytest.raises(ValueError):
        piv_flow(TEX, TEX2, **kwargs)


def test_piv_bad_frames():
    with pytest.raises(ValueError):
        piv_flow(np.zeros((4, 4, 4)), np.zeros((4, 4, 4)), block_size=4, overlap=0)
    with pytest.raises(ValueError):
        piv_flow(np.zeros((8, 8)), np.zeros((8, 9)), block_size=4, overlap=0)


@pytest.mark.parametrize("const", [0.0, 5.0])
def test_o1_piv_textured_vs_constant_frame1(const):
    res = piv_flow(TEX, np.full_like(TEX, const), block_size=4, overlap=2)
    for arr in (res.vy, res.vx, res.correlation, res.dense_flow):
        assert np.isfinite(arr).all()
    # No correlation anywhere: the vector is the argmax-at-origin sentinel `-search_radius`
    # (rad = block_size // 2 = 2), never NaN/Inf, and the correlation map is exactly zero.
    assert not res.correlation.any()
    assert (res.vy == -2.0).all() and (res.vx == -2.0).all()
    assert (res.dense_flow == -2.0).all()


def test_piv_constant_frame0_zero_and_rad_zero():
    res = piv_flow(np.zeros((8, 8)), TEX[:8, :8], block_size=4, overlap=0)
    assert not res.dense_flow.any()
    res0 = piv_flow(TEX, TEX, block_size=4, overlap=2, search_radius=0, upsample=False)
    assert not res0.vy.any() and not res0.vx.any()


def test_piv_recovers_integer_shift():
    big = _RNG.random((16, 16))
    moved = np.roll(big, 1, axis=1)
    res = piv_flow(big, moved, block_size=8, overlap=4, upsample=False)
    assert res.vx.shape == res.vy.shape == res.correlation.shape == res.grid_y.shape
    assert np.median(res.vx) == 1.0
    assert np.median(res.vy) == 0.0


# ---------------------------------------------------------------- warp_flow_2d
@pytest.mark.parametrize("kwargs", [{"order": 2}, {"order": True}, {"mode": "wrap"}])
def test_warp_bad_scalars(kwargs):
    with pytest.raises(ValueError):
        warp_flow_2d(TEX, np.zeros((2, 10, 10)), **kwargs)


def test_warp_bad_images_and_flows():
    with pytest.raises(ValueError):
        warp_flow_2d(np.zeros(5), np.zeros((2, 1, 5)))
    with pytest.raises(ValueError):
        warp_flow_2d(np.zeros((2, 2, 2, 2)), np.zeros((2, 2, 2)))
    with pytest.raises(ValueError):
        warp_flow_2d(np.zeros((0, 3)), np.zeros((2, 0, 3)))
    with pytest.raises(ValueError):
        warp_flow_2d(TEX, np.zeros((10, 10)))
    with pytest.raises(ValueError):
        warp_flow_2d(TEX, np.zeros((2, 9, 10)))


@pytest.mark.parametrize("bad", [NAN, INF, -INF])
def test_warp_nonfinite_flow(bad):
    flow = np.zeros((2, 10, 10))
    flow[1, 2, 2] = bad
    with pytest.raises(ValueError, match="non-finite"):
        warp_flow_2d(TEX, flow)


@pytest.mark.parametrize(
    "dtype", [np.uint8, np.uint16, np.int16, np.int32, np.bool_, np.float32, np.float64]
)
@pytest.mark.parametrize("layout", ["chw", "hwc"])
def test_warp_identity_exact_copy(dtype, layout):
    img = (TEX * 100).astype(dtype)
    flow = np.zeros((2, 10, 10))
    if layout == "hwc":
        flow = np.moveaxis(flow, 0, -1)
    out = warp_flow_2d(img, flow)
    assert out.dtype == img.dtype
    assert np.array_equal(out, img)
    assert out is not img


@pytest.mark.parametrize("mode", ["edge", "nearest", "constant", "reflect"])
@pytest.mark.parametrize("order", [0, 1])
def test_warp_modes_orders_1x1_and_shift(mode, order):
    one = np.array([[7.0]])
    assert warp_flow_2d(one, np.full((2, 1, 1), 3.0), mode=mode, order=order, cval=0.0).shape == (1, 1)
    img = np.arange(12, dtype=np.float64).reshape(3, 4)
    flow = np.zeros((2, 3, 4))
    flow[1] = 1.0
    out = warp_flow_2d(img, flow, mode=mode, order=order)
    assert np.array_equal(out[:, :3], img[:, 1:])


def test_warp_constant_fill_and_color_channels():
    img = np.ones((3, 3))
    flow = np.zeros((2, 3, 3))
    flow[1] = 5.0
    assert not warp_flow_2d(img, flow, mode="constant", cval=0.0).any()
    rgb = np.ones((3, 3, 3), dtype=np.uint8)
    assert warp_flow_2d(rgb, np.zeros((2, 3, 3)), mode="constant").shape == (3, 3, 3)


@pytest.mark.parametrize("bad", [NAN, INF, -INF])
@pytest.mark.parametrize("dtype", [np.uint8, np.int16, np.bool_])
def test_o5_nonfinite_cval_rejected_for_int_and_bool(dtype, bad):
    img = np.ones((3, 3), dtype=dtype)
    flow = np.zeros((2, 3, 3))
    with pytest.raises(ValueError, match="cval"):
        warp_flow_2d(img, flow, mode="constant", cval=bad)
    if dtype is np.uint8:  # ImagePlus only represents uint8/uint16/float32/RGB
        with pytest.raises(ValueError, match="cval"):
            warp_flow_2d(_imp(img), flow, mode="constant", cval=bad)


@pytest.mark.parametrize("dtype", [np.float32, np.float64])
def test_o5_float_allows_nonfinite_cval(dtype):
    img = np.ones((3, 3), dtype=dtype)
    flow = np.zeros((2, 3, 3))
    flow[1] = 10.0
    for bad in (NAN, INF):
        out = warp_flow_2d(img, flow, mode="constant", cval=bad)
        assert out.dtype == dtype
        assert not np.isfinite(out).any()
        if dtype is np.float32:  # ImagePlus has no float64 representation
            out_imp = warp_flow_2d(_imp(img), flow, mode="constant", cval=bad)
            assert isinstance(out_imp, ImagePlus)
            assert not np.isfinite(out_imp.planes.plane(0, 0, 0)).any()


def test_o5_nonfinite_cval_ignored_outside_constant_mode():
    img = np.ones((3, 3), dtype=np.uint8)
    out = warp_flow_2d(img, np.zeros((2, 3, 3)), mode="edge", cval=NAN)
    assert np.array_equal(out, img)


def test_warp_imageplus_identity_preserves_data():
    arr = np.round(TEX * 200).astype(np.uint8)
    out = warp_flow_2d(_imp(arr), np.zeros((2, 10, 10)))
    assert isinstance(out, ImagePlus)
    assert np.array_equal(out.planes.plane(0, 0, 0), arr)


# ---------------------------------------------------------------- flow_kinematics
@pytest.mark.parametrize("bad", [NAN, INF])
def test_kinematics_nonfinite(bad):
    flow = np.zeros((2, 3, 3))
    flow[0, 1, 1] = bad
    with pytest.raises(ValueError, match="non-finite"):
        flow_kinematics(flow)


@pytest.mark.parametrize(
    "flow",
    [np.zeros((3, 3)), np.zeros((3, 4, 5)), np.zeros((2, 0, 3)), np.zeros((0, 3, 2))],
)
def test_kinematics_bad_flow(flow):
    with pytest.raises(ValueError):
        flow_kinematics(flow)


@pytest.mark.parametrize(
    "ps", [0.0, -1.0, NAN, INF, True, "1", (1.0,), (1.0, 2.0, 3.0), (1.0, 0.0), (NAN, 1.0), None, []]
)
def test_kinematics_bad_pixel_size(ps):
    with pytest.raises(ValueError):
        flow_kinematics(np.zeros((2, 3, 3)), pixel_size=ps)


@pytest.mark.parametrize("dt", [0.0, -1.0, NAN, INF])
def test_kinematics_bad_dt(dt):
    with pytest.raises(ValueError):
        flow_kinematics(np.zeros((2, 3, 3)), dt=dt)


@pytest.mark.parametrize("shape", [(2, 1, 5), (2, 5, 1), (2, 1, 1), (1, 1, 2), (5, 1, 2)])
def test_kinematics_degenerate_axes(shape):
    k = flow_kinematics(np.ones(shape))
    assert np.isfinite(k.speed).all()
    assert np.isfinite(k.divergence).all()
    assert not k.divergence.any() and not k.curl.any() and not k.strain_rate.any()
    assert k.mean_speed == pytest.approx(np.sqrt(2.0))
    assert k.max_speed == pytest.approx(np.sqrt(2.0))


def test_kinematics_ambiguous_252_prefers_leading_axis():
    arr = np.zeros((2, 5, 2))
    arr[0] = 3.0  # leading axis read as (2, H, W): vy=3 everywhere, vx=0
    k = flow_kinematics(arr)
    assert k.speed.shape == (5, 2)
    assert np.allclose(k.speed, 3.0)


def test_kinematics_hwc_layout_and_scaling():
    chw = np.zeros((2, 4, 6))
    chw[1] = np.arange(6)[None, :]  # vx = x
    hwc = np.moveaxis(chw, 0, -1)
    a = flow_kinematics(chw, pixel_size=(2.0, 0.5), dt=4.0)
    b = flow_kinematics(hwc, pixel_size=(2.0, 0.5), dt=4.0)
    assert np.allclose(a.divergence, b.divergence)
    assert np.allclose(a.divergence, 0.5 / 4.0 / 0.5)
    assert a.mean_speed == pytest.approx(float(np.mean(a.speed)))
    scalar = flow_kinematics(chw, pixel_size=np.float64(2.0))
    assert scalar.speed.shape == (4, 6)
    flow_kinematics(chw, pixel_size=[1.0, 2.0])


# ---------------------------------------------------------------- register_elastic_stack
@pytest.mark.parametrize(
    "kwargs",
    [
        {"method": "zz"},
        {"mode": "zz"},
        {"levels": 0},
        {"window_radius": 0},
        {"alpha": 0.0},
        {"alpha": NAN},
        {"reference_index": True},
        {"reference_index": 3},
        {"reference_index": -1},
    ],
)
def test_stack_bad_params(kwargs):
    with pytest.raises(ValueError):
        register_elastic_stack(np.zeros((3, 4, 4)), **kwargs)


@pytest.mark.parametrize("stack", [np.zeros((4, 4)), np.zeros((0, 4, 4)), np.zeros((2, 0, 4))])
def test_stack_bad_arrays(stack):
    with pytest.raises(ValueError):
        register_elastic_stack(stack)


def test_stack_imageplus_reference_range():
    imp = _imp(np.zeros((2, 4, 4), dtype=np.uint8))
    with pytest.raises(ValueError, match="out of range"):
        register_elastic_stack(imp, reference_index=2)
    with pytest.raises(ValueError, match="out of range"):
        register_elastic_stack(imp, reference_index=-1)


@pytest.mark.parametrize("mode", ["reference", "sequential"])
def test_stack_single_frame(mode):
    arr = (TEX[None] * 100).astype(np.uint8)
    out, flows = register_elastic_stack(arr, mode=mode, levels=1)
    assert np.array_equal(out, arr)
    assert flows.shape == (1, 2, 10, 10)
    assert not flows.any()


@pytest.mark.parametrize("mode", ["reference", "sequential"])
def test_stack_identical_frames_zero_flow(mode):
    arr = np.repeat((TEX[None] * 100).astype(np.float32), 3, axis=0)
    out, flows = register_elastic_stack(arr, mode=mode, reference_index=1, levels=1)
    assert out.dtype == arr.dtype
    assert np.allclose(out, arr, atol=1e-4)
    assert np.abs(flows).max() < 1e-6


def test_stack_imageplus_roundtrip():
    arr = np.repeat(np.round(TEX * 200).astype(np.uint8)[None], 2, axis=0)
    out, flows = register_elastic_stack(_imp(arr), levels=1)
    assert isinstance(out, ImagePlus)
    assert flows.shape == (2, 2, 10, 10)
    assert np.array_equal(out.planes.plane(0, 0, 0), arr[0])


# ---------------------------------------------------------------- zero-Qt
def test_zero_qt_subprocess():
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext.optical_flow import optical_flow_lk, piv_flow\n"
        "f = optical_flow_lk(np.zeros((1, 1)), np.zeros((1, 1)))\n"
        "assert f.shape == (2, 1, 1)\n"
        "r = piv_flow(np.zeros((4, 4)), np.zeros((4, 4)), block_size=4, overlap=0)\n"
        "assert not r.dense_flow.any()\n"
        "bad = [m for m in ('PySide6', 'shiboken6', 'pyfiji.ui') if m in sys.modules]\n"
        "assert not bad, bad\n"
        "print('OK')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "OK"
