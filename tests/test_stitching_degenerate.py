"""Pure-offline, zero-Qt degenerate-input suite for `pyfiji.ext.stitching`."""
from __future__ import annotations

import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext.stitching import (
    StitchResult,
    TilePlacement,
    blend_tiles,
    estimate_rigid_transform,
    estimate_tile_offset,
    optimize_tile_positions,
    register_rigid_stack,
    stitch_grid,
    warp_affine_2d,
)

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")

IDENTITY = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])


def _tex(h: int, w: int, seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).random((h, w))


# ---------------------------------------------------------------- dataclasses


def test_dataclasses_defaults() -> None:
    tp = TilePlacement(row=1, col=2, y=3.0, x=4.0)
    assert tp.confidence == 1.0
    res = StitchResult(image=None, placements={(1, 2): tp}, rms_residual=0.0)
    assert res.placements[(1, 2)] is tp


# ---------------------------------------------------- estimate_tile_offset


def test_offset_bad_expected_shift_length() -> None:
    t = _tex(8, 8)
    with pytest.raises(ValueError):
        estimate_tile_offset(t, t, expected_shift=(1.0, 2.0, 3.0))  # type: ignore[arg-type]


@pytest.mark.parametrize("uf", [0, -3])
def test_offset_bad_upsample(uf: int) -> None:
    t = _tex(8, 8)
    with pytest.raises(ValueError):
        estimate_tile_offset(t, t, expected_shift=(0.0, 0.0), upsample_factor=uf)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -float("inf")])
def test_offset_nonfinite_expected_shift(bad: float) -> None:
    t = _tex(8, 8)
    with pytest.raises(ValueError):
        estimate_tile_offset(t, t, expected_shift=(bad, 0.0))
    with pytest.raises(ValueError):
        estimate_tile_offset(t, t, expected_shift=(0.0, bad))


def test_offset_constant_empty_and_out_of_range() -> None:
    t = _tex(16, 16)
    const = np.full((16, 16), 5.0)
    assert estimate_tile_offset(const, t, expected_shift=(1.5, 2.5)) == (1.5, 2.5, 0.0)
    assert estimate_tile_offset(t, const, expected_shift=(1.5, 2.5)) == (1.5, 2.5, 0.0)
    empty = np.empty((0, 5))
    assert estimate_tile_offset(empty, t, expected_shift=(1.0, 2.0)) == (1.0, 2.0, 0.0)
    assert estimate_tile_offset(t, np.empty((5, 0)), expected_shift=(1.0, 2.0)) == (1.0, 2.0, 0.0)
    assert estimate_tile_offset(t, t, expected_shift=(1000.0, 1000.0)) == (1000.0, 1000.0, 0.0)
    assert estimate_tile_offset(t, t, expected_shift=(-1000.0, 0.0)) == (-1000.0, 0.0, 0.0)


@pytest.mark.parametrize("bad", [np.inf, -np.inf, np.nan])
def test_offset_nonfinite_pixels(bad: float) -> None:
    t = _tex(16, 16)
    u = t.copy()
    u[3, 3] = bad
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert estimate_tile_offset(t, u, expected_shift=(0.5, -0.5)) == (0.5, -0.5, 0.0)
        assert estimate_tile_offset(u, t, expected_shift=(0.5, -0.5)) == (0.5, -0.5, 0.0)


def test_offset_tiny_tiles_do_not_crash() -> None:
    a = np.array([[0.0, 1.0], [2.0, 3.0]])
    dy, dx, conf = estimate_tile_offset(a, a, expected_shift=(0.0, 0.0))
    assert np.isfinite([dy, dx, conf]).all()
    assert 0.0 <= conf <= 1.0


def test_offset_recovers_integer_shift() -> None:
    big = _tex(32, 48, seed=3)
    a = big[:, :32]
    b = big[:, 16:48]
    dy, dx, conf = estimate_tile_offset(a, b, expected_shift=(0.0, 16.0))
    assert abs(dy) < 0.5 and abs(dx - 16.0) < 0.5
    assert conf > 0.5


# --------------------------------------------------- optimize_tile_positions


@pytest.mark.parametrize("shape", [(0, 1), (1, 0), (-1, 2)])
def test_optimize_bad_grid_shape(shape: tuple[int, int]) -> None:
    with pytest.raises(ValueError):
        optimize_tile_positions(shape, {})


@pytest.mark.parametrize("anchor", [(2, 0), (0, 2), (-1, 0), (0, -1)])
def test_optimize_bad_anchor(anchor: tuple[int, int]) -> None:
    with pytest.raises(ValueError):
        optimize_tile_positions((2, 2), {}, anchor=anchor)


def test_optimize_bad_edge_key() -> None:
    with pytest.raises(ValueError):
        optimize_tile_positions((1, 2), {((0, 0), (5, 5)): (1.0, 1.0, 1.0)})
    with pytest.raises(ValueError):
        optimize_tile_positions((1, 2), {((9, 9), (0, 1)): (1.0, 1.0, 1.0)})


def test_optimize_empty_offsets_and_single_tile() -> None:
    placements, rms = optimize_tile_positions((2, 2), {})
    assert rms == 0.0
    assert all(p.y == 0.0 and p.x == 0.0 and p.confidence == 1.0 for p in placements.values())
    placements, rms = optimize_tile_positions((1, 1), {((0, 0), (0, 0)): (5.0, 5.0, 1.0)})
    assert placements[(0, 0)].y == 0.0
    assert rms >= 0.0


def test_optimize_chain_and_anchor() -> None:
    placements, rms = optimize_tile_positions(
        (1, 3),
        {((0, 0), (0, 1)): (0.0, 10.0, 1.0), ((0, 1), (0, 2)): (0.0, 10.0, 1.0)},
        anchor=(0, 1),
    )
    assert placements[(0, 1)].x == 0.0
    assert placements[(0, 0)].x == pytest.approx(-10.0)
    assert placements[(0, 2)].x == pytest.approx(10.0)
    assert rms == pytest.approx(0.0, abs=1e-9)


def test_optimize_disconnected_graph_and_zero_confidence() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        placements, rms = optimize_tile_positions((1, 3), {((0, 0), (0, 1)): (0.0, 7.0, 0.0)})
    assert set(placements) == {(0, 0), (0, 1), (0, 2)}
    assert np.isfinite(rms)
    assert placements[(0, 2)].confidence == 1.0
    assert placements[(0, 0)].confidence == 0.0
    placements, _ = optimize_tile_positions((1, 2), {((0, 0), (0, 1)): (0.0, 3.0, -5.0)})
    assert placements[(0, 1)].confidence == 0.0


# -------------------------------------------------------------- blend_tiles


def test_blend_empty_and_bad_blend() -> None:
    with pytest.raises(ValueError):
        blend_tiles([], [])
    with pytest.raises(ValueError):
        blend_tiles({}, {})
    with pytest.raises(ValueError):
        blend_tiles([_tex(4, 4)], [(0, 0)], blend="bogus")


def test_blend_length_mismatch_and_nonfinite_positions() -> None:
    t = _tex(4, 4)
    with pytest.raises(ValueError):
        blend_tiles([t, t], [(0, 0)])
    for bad in (np.nan, np.inf):
        with pytest.raises(ValueError):
            blend_tiles([t], [(bad, 0.0)])
        with pytest.raises(ValueError):
            blend_tiles([t], [TilePlacement(0, 0, 0.0, bad)])


def test_blend_mixed_2d_and_3d_raises_valueerror() -> None:
    a = _tex(6, 6)
    b = np.zeros((6, 6, 3))
    with pytest.raises(ValueError):
        blend_tiles([a, b], [(0, 0), (0, 4)])
    with pytest.raises(ValueError):
        blend_tiles([b, a], [(0, 0), (0, 4)])


def test_blend_fill_value_nan_on_uint8() -> None:
    t = np.ones((4, 4), dtype=np.uint8)
    with pytest.raises(ValueError):
        blend_tiles([t], [(0, 0)], fill_value=float("nan"))
    with pytest.raises(ValueError):
        blend_tiles([t], [(0, 0)], fill_value=float("inf"))
    out = blend_tiles([t.astype(np.float64)], [(0, 0)], fill_value=float("nan"))
    assert out.shape == (4, 4)


@pytest.mark.parametrize("mode", ["linear", "cosine", "max", "overwrite"])
def test_blend_modes_trivial(mode: str) -> None:
    t = np.arange(16, dtype=np.uint8).reshape(4, 4)
    out = blend_tiles([t], [(0.0, 0.0)], blend=mode)
    assert out.dtype == np.uint8
    assert np.array_equal(out, t)
    out2 = blend_tiles({(0, 0): t}, {(0, 0): TilePlacement(0, 0, 0.0, 0.0)}, blend=mode)
    assert np.array_equal(out2, t)


def test_blend_fractional_and_inf_pixels_no_warnings() -> None:
    t = np.ones((4, 4))
    t[1, 1] = np.inf
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for mode in ("linear", "cosine", "max", "overwrite"):
            out = blend_tiles([t, t], [(0.0, 0.0), (0.5, 2.5)], blend=mode)
            assert out.ndim == 2


def test_blend_layouts_and_channel_mismatch() -> None:
    hwc = np.zeros((8, 8, 3), dtype=np.uint8)
    out = blend_tiles([hwc, hwc], [(0, 0), (0, 8)])
    assert out.shape == (8, 16, 3)
    chw = np.zeros((3, 8, 8), dtype=np.uint8)
    out = blend_tiles([chw], [(0, 0)])
    assert out.shape == (3, 8, 8)
    with pytest.raises(ValueError):
        blend_tiles([np.zeros((8, 8, 3)), np.zeros((8, 8, 2))], [(0, 0), (0, 8)])


def test_blend_bad_containers() -> None:
    t = _tex(4, 4)
    with pytest.raises(KeyError):
        blend_tiles({(0, 0): t}, {(0, 1): (0, 0)})
    with pytest.raises(TypeError):
        blend_tiles(t, {(0, 0): (0, 0)})
    with pytest.raises(TypeError):
        blend_tiles([[t]], {0: (0, 0)})
    with pytest.raises(ValueError):
        blend_tiles([np.zeros((2, 2, 2, 2))], [(0, 0)])


# -------------------------------------------------------------- stitch_grid


def test_stitch_grid_validation() -> None:
    t = _tex(8, 8)
    with pytest.raises(ValueError):
        stitch_grid([])
    with pytest.raises(ValueError):
        stitch_grid([[]])
    with pytest.raises(ValueError):
        stitch_grid([[t, t], [t]])
    for bad in (-0.1, 1.0, 2.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            stitch_grid([[t]], overlap=bad)


@pytest.mark.parametrize("compute", [True, False])
def test_stitch_grid_one_by_one(compute: bool) -> None:
    t = _tex(8, 8)
    res = stitch_grid([[t]], compute_overlap=compute)
    assert isinstance(res, StitchResult)
    assert res.image.shape == (8, 8)
    assert res.rms_residual == 0.0
    assert set(res.placements) == {(0, 0)}


def test_stitch_grid_constant_tiles_fall_back_to_nominal() -> None:
    c = np.full((10, 10), 7.0)
    res = stitch_grid([[c, c], [c, c]], overlap=0.2, compute_overlap=True)
    assert res.image.shape[0] > 10 and res.image.shape[1] > 10
    assert res.placements[(0, 1)].x == pytest.approx(8.0, abs=1e-6)
    res2 = stitch_grid([[c, c]], overlap=0.0, compute_overlap=False, blend="max")
    assert res2.image.shape == (10, 20)


# ----------------------------------------------------------- warp_affine_2d


@pytest.mark.parametrize("order", [0, 1])
def test_warp_identity(order: int) -> None:
    img = np.arange(20, dtype=np.uint8).reshape(4, 5)
    assert np.array_equal(warp_affine_2d(img, IDENTITY, order=order), img)
    assert np.array_equal(warp_affine_2d(img, np.eye(3), order=order), img)


def test_warp_validation() -> None:
    img = _tex(4, 4)
    with pytest.raises(ValueError):
        warp_affine_2d(np.float64(1.0), IDENTITY)
    with pytest.raises(ValueError):
        warp_affine_2d(np.zeros(4), IDENTITY)
    with pytest.raises(ValueError):
        warp_affine_2d(np.zeros((2, 2, 2, 2)), IDENTITY)
    with pytest.raises(ValueError):
        warp_affine_2d(img, IDENTITY, order=2)
    with pytest.raises(ValueError):
        warp_affine_2d(img, np.zeros((2, 3)))
    with pytest.raises(ValueError):
        warp_affine_2d(img, np.zeros((3, 3)))
    with pytest.raises(ValueError):
        warp_affine_2d(img, np.eye(2))
    with pytest.raises(ValueError):
        warp_affine_2d(img, np.ones((4, 4)))


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_warp_nonfinite_matrix(bad: float) -> None:
    m = IDENTITY.copy()
    m[0, 2] = bad
    with pytest.raises(ValueError):
        warp_affine_2d(_tex(4, 4), m)


def test_warp_cval_nan_on_integer_and_bool() -> None:
    for dt in (np.uint8, np.int16, np.bool_):
        with pytest.raises(ValueError):
            warp_affine_2d(np.ones((3, 3), dtype=dt), IDENTITY, cval=float("nan"))
    with pytest.raises(ValueError):
        warp_affine_2d(np.ones((3, 3), dtype=np.uint8), IDENTITY, cval=float("inf"))
    out = warp_affine_2d(np.ones((3, 3)), [[1, 0, 5], [0, 1, 5]], cval=float("nan"))
    assert np.isnan(out[0, 0])


@pytest.mark.parametrize("order", [0, 1])
@pytest.mark.parametrize("shape", [(0, 5), (5, 0), (0, 0)])
def test_warp_empty_image(order: int, shape: tuple[int, int]) -> None:
    img = np.empty(shape, dtype=np.uint8)
    assert warp_affine_2d(img, IDENTITY, order=order).shape == shape
    out = warp_affine_2d(img, IDENTITY, order=order, output_shape=(4, 4), cval=9)
    assert out.shape == (4, 4)
    assert np.all(out == 9)


def test_warp_output_shape_and_channels() -> None:
    img = np.ones((3, 3, 2), dtype=np.uint8)
    assert warp_affine_2d(img, IDENTITY, output_shape=(5, 6)).shape == (5, 6, 2)
    assert warp_affine_2d(img, IDENTITY, order=0, output_shape=(1, 1)).shape == (1, 1, 2)


def test_warp_extreme_matrix_no_warnings() -> None:
    img = np.ones((4, 4))
    m = np.array([[1e300, 0.0, 0.0], [0.0, 1e300, 0.0]])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        for order in (0, 1):
            warp_affine_2d(img, m, order=order)


def test_warp_bilinear_inf_pixels_no_warnings() -> None:
    img = np.ones((4, 4))
    img[1, 1] = np.inf
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out = warp_affine_2d(img, [[1, 0, 0.5], [0, 1, 0.5]], order=1)
    assert out.shape == (4, 4)


# --------------------------------------------------- estimate_rigid_transform


def _is_identity_result(res: tuple) -> bool:
    ang, dy, dx, mat = res
    return (
        (ang, dy, dx) == (0.0, 0.0, 0.0)
        and mat.shape == (2, 3)
        and bool(np.allclose(mat, IDENTITY))
    )


def test_rigid_validation() -> None:
    a = _tex(8, 8)
    with pytest.raises(ValueError):
        estimate_rigid_transform(a, _tex(8, 9))
    for step in (0.0, -1.0):
        with pytest.raises(ValueError):
            estimate_rigid_transform(a, a, angle_step=step)
    with pytest.raises(ValueError):
        estimate_rigid_transform(a, a, angle_range=(5.0, -5.0))


@pytest.mark.parametrize("n", [2, 3])
def test_rigid_tiny_textured_returns_identity(n: int) -> None:
    ref = _tex(n, n, seed=1)
    mov = _tex(n, n, seed=2)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert _is_identity_result(estimate_rigid_transform(ref, mov))
        assert _is_identity_result(estimate_rigid_transform(ref, mov, refine=False))


@pytest.mark.parametrize("bad", [np.nan, np.inf])
def test_rigid_nonfinite_images(bad: float) -> None:
    ref = _tex(8, 8)
    mov = ref.copy()
    mov[2, 2] = bad
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert _is_identity_result(estimate_rigid_transform(ref, mov))
        assert _is_identity_result(estimate_rigid_transform(mov, ref))


def test_rigid_constant_and_empty() -> None:
    a = _tex(8, 8)
    const = np.full((8, 8), 3.0)
    assert _is_identity_result(estimate_rigid_transform(const, a))
    assert _is_identity_result(estimate_rigid_transform(a, const))
    for shape in ((0, 5), (5, 0)):
        e = np.empty(shape)
        assert _is_identity_result(estimate_rigid_transform(e, e))


def test_rigid_identical_images_small() -> None:
    a = _tex(16, 16, seed=5)
    ang, dy, dx, mat = estimate_rigid_transform(
        a, a, angle_range=(0.0, 0.0), angle_step=1.0, refine=False
    )
    assert ang == 0.0
    assert abs(dy) < 0.5 and abs(dx) < 0.5
    assert mat.shape == (2, 3)


# ------------------------------------------------------ register_rigid_stack


def test_register_stack_validation() -> None:
    with pytest.raises(ValueError):
        register_rigid_stack(np.empty((0, 4, 4)))
    with pytest.raises(ValueError):
        register_rigid_stack(np.zeros((4, 4)))
    with pytest.raises(ValueError):
        register_rigid_stack(np.zeros(4))
    stack = np.zeros((2, 4, 4))
    for idx in (2, 5, -3):
        with pytest.raises(IndexError):
            register_rigid_stack(stack, reference_index=idx)


def test_register_single_frame_and_negative_reference() -> None:
    one = _tex(8, 8)[None]
    out, tr = register_rigid_stack(one)
    assert np.array_equal(out, one)
    assert tr == [(0.0, 0.0, 0.0)]
    stack = np.stack([np.full((6, 6), 2.0), np.full((6, 6), 3.0)])
    out, tr = register_rigid_stack(stack, reference_index=-1, angle_range=(0.0, 0.0))
    assert tr == [(0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]
    assert out.shape == stack.shape


# ------------------------------------------------------------------ zero Qt


def test_zero_qt_subprocess() -> None:
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext import stitching\n"
        "r = stitching.estimate_tile_offset(np.zeros((4, 4)), np.zeros((4, 4)),"
        " expected_shift=(1.0, 2.0))\n"
        "assert r == (1.0, 2.0, 0.0), r\n"
        "assert stitching.estimate_rigid_transform(np.zeros((0, 3)), np.zeros((0, 3)))[0] == 0.0\n"
        "bad = [m for m in ('PySide6', 'shiboken6', 'pyfiji.ui') if m in sys.modules]\n"
        "assert not bad, bad\n"
        "print('OK')\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert "OK" in proc.stdout
