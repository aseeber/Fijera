"""Pure-offline, zero-Qt degenerate-input suite for `pyfiji.ext.registration`.

Pins the Wave 103 fixes (R1 non-finite inputs, R2 constant-array shift, R4 non-finite
`fill_value` on integer/bool, R5 exact-integer shift over an `inf` pixel) and the validation /
boundary contracts of `estimate_shift`, `apply_shift` and `register_stack`.
Run with `-W error::RuntimeWarning`: every test here must stay warning-free.
"""
from __future__ import annotations

import math
import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext.registration import apply_shift, estimate_shift, register_stack
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus

_RNG = np.random.default_rng(104)
TEX = _RNG.random((16, 16))
NAN = float("nan")
INF = float("inf")
BORDER_MODES = ("constant", "nearest", "edge", "reflect", "mirror", "wrap")


@pytest.fixture(autouse=True)
def _no_runtime_warnings():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        yield


def _hyper(arr5):
    return ImagePlus("t", ArrayPlanes(np.asarray(arr5)))


def _stack(frames, dtype=np.float32):
    return _hyper(np.asarray(frames, dtype=dtype)[:, None, None])  # (T, 1, 1, H, W)


# ---------------------------------------------------------------- estimate_shift validation
@pytest.mark.parametrize("shape", [(), (5,), (2, 2, 2, 2)])
def test_estimate_bad_ndim(shape):
    with pytest.raises(ValueError, match="2-D or 3-D"):
        estimate_shift(np.zeros(shape), np.zeros(shape))


def test_estimate_shape_mismatch():
    with pytest.raises(ValueError, match="does not match"):
        estimate_shift(np.zeros((4, 4)), np.zeros((4, 5)))


@pytest.mark.parametrize("factor", [0, -3])
def test_estimate_bad_upsample(factor):
    with pytest.raises(ValueError, match="upsample_factor"):
        estimate_shift(TEX, TEX, upsample_factor=factor)


# ---------------------------------------------------------------- estimate_shift boundaries
@pytest.mark.parametrize("shape", [(0, 4), (4, 0), (0, 0), (0, 3, 3), (3, 0, 3)])
def test_estimate_empty_returns_zero_tuple(shape):
    out = estimate_shift(np.zeros(shape), np.zeros(shape))
    assert out == tuple(0.0 for _ in shape)


@pytest.mark.parametrize("shape", [(1, 1), (1, 1, 1), (1, 6), (6, 1)])
def test_estimate_tiny_shapes_zero(shape):
    arr = _RNG.random(shape)
    assert estimate_shift(arr, arr, upsample_factor=1) == tuple(0.0 for _ in shape)
    out = estimate_shift(arr, arr)
    assert len(out) == len(shape)
    assert all(math.isfinite(v) for v in out)


@pytest.mark.parametrize("shape", [(1, 1), (1, 1, 1)])
def test_estimate_all_size_one_default_upsample_zero(shape):
    arr = _RNG.random(shape)
    assert estimate_shift(arr, arr) == tuple(0.0 for _ in shape)


def test_estimate_recovers_integer_and_subpixel_shift():
    moved = np.roll(TEX, (2, -3), axis=(0, 1))
    assert estimate_shift(TEX, moved, upsample_factor=1) == (-2.0, 3.0)
    dy, dx = estimate_shift(TEX, moved)
    assert dy == pytest.approx(-2.0, abs=0.15)
    assert dx == pytest.approx(3.0, abs=0.15)
    big = estimate_shift(TEX, moved, upsample_factor=40)
    assert big[0] == pytest.approx(-2.0, abs=0.1)


def test_estimate_3d_returns_three_components():
    vol = _RNG.random((6, 6, 6))
    out = estimate_shift(vol, np.roll(vol, 1, axis=0), upsample_factor=1)
    assert out == (-1.0, 0.0, 0.0)


# ---------------------------------------------------------------- R1 non-finite
@pytest.mark.parametrize("bad", [NAN, INF, -INF])
@pytest.mark.parametrize("shape", [(8, 8), (4, 4, 4)])
@pytest.mark.parametrize("which", ["reference", "moving"])
def test_r1_single_nonfinite_raises(bad, shape, which):
    a = _RNG.random(shape)
    b = a.copy()
    (a if which == "reference" else b).flat[3] = bad
    with pytest.raises(ValueError, match="finite"):
        estimate_shift(a, b)


@pytest.mark.parametrize("shape", [(6, 6), (3, 3, 3)])
def test_r1_all_nan_raises(shape):
    nan = np.full(shape, NAN)
    with pytest.raises(ValueError, match="finite"):
        estimate_shift(nan, nan)
    with pytest.raises(ValueError, match="finite"):
        estimate_shift(np.full(shape, INF), np.full(shape, INF))


def test_r1_register_stack_nan_frame_fails_fast():
    frames = [TEX, TEX.copy(), TEX.copy()]
    frames[1][2, 2] = NAN
    for ref in ("first", "previous", "mean"):
        with pytest.raises(ValueError, match="finite"):
            register_stack(_stack(frames), reference=ref)


# ---------------------------------------------------------------- R2 constant arrays
@pytest.mark.parametrize(
    "const",
    [np.full((16, 16), 0.1), np.full((16, 16), 1.0 / 3.0), np.zeros((16, 16))],
    ids=["0.1", "third", "zeros"],
)
def test_r2_constant_arrays_exact_zero(const):
    assert estimate_shift(const, const) == (0.0, 0.0)
    assert estimate_shift(const, TEX) == (0.0, 0.0)
    assert estimate_shift(TEX, const) == (0.0, 0.0)


def test_r2_constant_3d_exact_zero():
    c = np.full((4, 4, 4), 1.0 / 3.0)
    assert estimate_shift(c, c) == (0.0, 0.0, 0.0)


def test_r2_tiny_amplitude_real_shift_still_estimated():
    scale = 1e-15
    moved = np.roll(TEX, (1, 2), axis=(0, 1))
    expect = estimate_shift(TEX, moved)
    got = estimate_shift(TEX * scale, moved * scale)
    assert got == pytest.approx(expect, abs=1e-9)
    assert got[0] == pytest.approx(-1.0, abs=0.15)
    assert got[1] == pytest.approx(-2.0, abs=0.15)


# ---------------------------------------------------------------- apply_shift validation
def test_apply_bad_ndim_length_mode_and_shift():
    with pytest.raises(ValueError, match="2-D or 3-D"):
        apply_shift(np.zeros(5), (1.0,))
    with pytest.raises(ValueError, match="2-D or 3-D"):
        apply_shift(np.zeros((2, 2, 2, 2)), (0.0,) * 4)
    with pytest.raises(ValueError, match="shift length"):
        apply_shift(np.zeros((3, 3)), (1.0,))
    with pytest.raises(ValueError, match="shift length"):
        apply_shift(np.zeros((3, 3)), (1.0, 1.0, 1.0))
    with pytest.raises(ValueError, match="border_mode"):
        apply_shift(np.zeros((3, 3)), (1.0, 0.0), border_mode="bogus")


@pytest.mark.parametrize("bad", [NAN, INF, -INF])
def test_apply_nonfinite_shift(bad):
    with pytest.raises(ValueError, match="finite"):
        apply_shift(np.zeros((3, 3)), (bad, 0.0))
    with pytest.raises(ValueError, match="finite"):
        apply_shift(np.zeros((3, 3)), (0.0, bad))


# ---------------------------------------------------------------- apply_shift boundaries
@pytest.mark.parametrize("shape", [(0, 4), (4, 0), (0, 0)])
@pytest.mark.parametrize("shift", [(0.0, 0.0), (1.0, 1.0), (0.5, -0.5)])
@pytest.mark.parametrize("mode", BORDER_MODES)
def test_apply_empty_arrays(shape, shift, mode):
    arr = np.zeros(shape)
    out = apply_shift(arr, shift, border_mode=mode)
    assert out.shape == shape


@pytest.mark.parametrize("mode", BORDER_MODES)
@pytest.mark.parametrize("shape", [(1, 1), (1, 1, 1)])
def test_apply_1x1(mode, shape):
    arr = np.full(shape, 9.0)
    out = apply_shift(arr, (0.5,) * len(shape), border_mode=mode)
    assert out.shape == shape
    assert np.isfinite(out).all()
    if mode != "constant":
        assert (out == 9.0).all()


@pytest.mark.parametrize("dtype", [np.uint8, np.uint16, np.bool_, np.float32, np.float64])
def test_apply_zero_shift_copy_and_dtype(dtype):
    arr = (TEX[:5, :5] * 100).astype(dtype)
    out = apply_shift(arr, (0.0, -0.0))
    assert out.dtype == arr.dtype
    assert np.array_equal(out, arr)
    assert out is not arr
    out2 = apply_shift(arr, (1.0, 0.0), border_mode="nearest")
    assert out2.dtype == arr.dtype


@pytest.mark.parametrize("mode", BORDER_MODES)
@pytest.mark.parametrize("shape", [(1, 6), (6, 1), (1, 1, 6), (6, 1, 1)])
def test_apply_size_one_axes_all_modes(mode, shape):
    arr = np.arange(float(np.prod(shape))).reshape(shape) + 1.0
    shift = (0.5,) * len(shape)
    out = apply_shift(arr, shift, border_mode=mode)
    assert out.shape == shape
    assert np.isfinite(out).all()


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("constant", [0.0, 1.0, 2.0, 3.0]),
        ("nearest", [1.0, 1.0, 2.0, 3.0]),
        ("edge", [1.0, 1.0, 2.0, 3.0]),
        ("reflect", [1.0, 1.0, 2.0, 3.0]),
        ("mirror", [2.0, 1.0, 2.0, 3.0]),
        ("wrap", [4.0, 1.0, 2.0, 3.0]),
    ],
)
def test_apply_integer_shift_border_values(mode, expected):
    arr = np.array([[1.0, 2.0, 3.0, 4.0]])
    out = apply_shift(arr, (0.0, 1.0), border_mode=mode)
    assert out[0].tolist() == expected


def test_apply_fill_value_and_integer_rounding():
    arr = np.full((3, 3), 10, dtype=np.uint8)
    out = apply_shift(arr, (1.0, 0.0), fill_value=7.0)
    assert out[0].tolist() == [7, 7, 7]
    assert out.dtype == np.uint8
    sat = apply_shift(np.full((3, 3), 255, dtype=np.uint8), (0.5, 0.0), fill_value=1000.0)
    assert sat.dtype == np.uint8
    b = apply_shift(np.ones((3, 3), dtype=np.bool_), (1.0, 0.0))
    assert b.dtype == np.bool_
    assert b[0].tolist() == [False] * 3 and b[1].all()


# ---------------------------------------------------------------- R4 non-finite fill
@pytest.mark.parametrize("bad", [NAN, INF, -INF])
@pytest.mark.parametrize("dtype", [np.uint8, np.int16, np.bool_])
def test_r4_nonfinite_fill_rejected(dtype, bad):
    with pytest.raises(ValueError, match="fill_value"):
        apply_shift(np.ones((3, 3), dtype=dtype), (1.0, 0.0), border_mode="constant", fill_value=bad)


@pytest.mark.parametrize("dtype", [np.uint8, np.bool_])
def test_r4_nonfinite_fill_ignored_for_other_modes(dtype):
    arr = np.ones((3, 3), dtype=dtype)
    out = apply_shift(arr, (1.0, 0.0), border_mode="nearest", fill_value=NAN)
    assert np.array_equal(out, arr)


@pytest.mark.parametrize("bad", [NAN, INF])
def test_r4_float_allows_nonfinite_fill(bad):
    out = apply_shift(np.ones((3, 3), dtype=np.float32), (1.0, 0.0), fill_value=bad)
    assert out.dtype == np.float32
    assert not np.isfinite(out[0]).any()
    assert (out[1:] == 1.0).all()


# ---------------------------------------------------------------- R5 inf pixel, exact shift
@pytest.mark.parametrize("bad", [INF, -INF, NAN])
def test_r5_inf_pixel_exact_integer_shift_no_warning(bad):
    arr = np.ones((4, 4))
    arr[1, 1] = bad
    out = apply_shift(arr, (1.0, 0.0), border_mode="nearest")
    assert out.shape == (4, 4)
    assert out[2, 1] == arr[1, 1] or (np.isnan(bad) and np.isnan(out[2, 1]))
    assert out[2, 0] == 1.0
    assert out[1, 1] == 1.0
    out_c = apply_shift(arr, (1.0, 0.0))
    assert out_c[0].tolist() == [0.0] * 4
    out3 = apply_shift(arr.astype(np.float32), (0.0, 1.0), border_mode="wrap")
    assert out3.dtype == np.float32


# ---------------------------------------------------------------- register_stack validation
@pytest.mark.parametrize("bad", [np.zeros((3, 3)), None, "imp", [1, 2]])
def test_stack_requires_imageplus(bad):
    with pytest.raises(TypeError, match="ImagePlus"):
        register_stack(bad)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"reference": "last"},
        {"mode": "affine"},
        {"channel": 0},
        {"channel": 2},
        {"channel": -1},
        {"upsample_factor": 0},
        {"upsample_factor": -2},
    ],
)
def test_stack_bad_params(kwargs):
    imp = _stack([TEX, TEX])
    with pytest.raises(ValueError):
        register_stack(imp, **kwargs)


# ---------------------------------------------------------------- register_stack boundaries
@pytest.mark.parametrize("reference", ["first", "previous", "mean"])
def test_stack_single_frame(reference):
    imp = _stack([TEX])
    out, shifts = register_stack(imp, reference=reference)
    assert shifts == [(0.0, 0.0)]
    assert np.array_equal(out.planes.plane(0, 0, 0), imp.planes.plane(0, 0, 0))
    assert out.title == "Aligned_t"


def test_stack_1x1_frames():
    one = np.full((1, 1), 5.0)
    out, shifts = register_stack(_stack([one, one]))
    assert shifts == [(0.0, 0.0), (0.0, 0.0)]
    assert out.planes.shape == (2, 1, 1, 1, 1)


@pytest.mark.parametrize("reference", ["first", "previous", "mean"])
def test_stack_recovers_shift_and_keeps_dtype(reference):
    base = (TEX * 200).astype(np.uint8)
    moved = np.roll(base, 1, axis=1)
    imp = _stack([base, moved], dtype=np.uint8)
    out, shifts = register_stack(imp, reference=reference, upsample_factor=1)
    assert len(shifts) == 2
    assert out.planes.dtype == np.uint8
    if reference != "mean":
        assert shifts[0] == (0.0, 0.0)
        assert shifts[1] == (0.0, -1.0)


def test_stack_multichannel_same_shift_for_all_channels():
    base = TEX.astype(np.float32)
    moved = np.roll(base, 2, axis=0)
    arr = np.stack([[base, base * 2.0], [moved, moved * 2.0]])  # (T=2, C=2, H, W)
    imp = _hyper(arr[:, None])  # (T, Z=1, C, H, W)
    out, shifts = register_stack(imp, channel=2, upsample_factor=1)
    assert shifts[1] == (-2.0, 0.0)
    got = out.planes
    assert np.allclose(got.plane(1, 0, 1)[2:], got.plane(1, 0, 0)[2:] * 2.0)
    assert out.planes.shape == (2, 1, 2, 16, 16)


def test_stack_rgb_runs_and_keeps_dtype():
    gray = (TEX * 200).astype(np.uint32)
    packed = np.uint32(0xFF000000) | (gray << 16) | (gray << 8) | gray
    moved = np.roll(packed, 1, axis=1)
    arr = np.stack([packed, moved])[:, None, None]
    imp = ImagePlus("rgb", ArrayPlanes(arr), image_type=COLOR_RGB)
    out, shifts = register_stack(imp, upsample_factor=1)
    assert out.planes.dtype == np.uint32
    assert shifts[1] == (0.0, -1.0)
    assert out.planes.plane(1, 0, 0).shape == (16, 16)


# ---------------------------------------------------------------- zero-Qt
def test_zero_qt_subprocess():
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext.registration import apply_shift, estimate_shift\n"
        "assert estimate_shift(np.zeros((0, 4)), np.zeros((0, 4))) == (0.0, 0.0)\n"
        "assert estimate_shift(np.zeros((4, 4)), np.zeros((4, 4))) == (0.0, 0.0)\n"
        "assert apply_shift(np.zeros((1, 1)), (0.5, 0.5)).shape == (1, 1)\n"
        "bad = [m for m in ('PySide6', 'shiboken6', 'pyfiji.ui') if m in sys.modules]\n"
        "assert not bad, bad\n"
        "print('OK')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "OK"
