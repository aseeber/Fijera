"""Tests for `pyfiji.ext.stitching` (Batch 39, Brief B39-3)."""
from __future__ import annotations

import math
import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext.stitching import (
    StitchResult,
    blend_tiles,
    estimate_rigid_transform,
    estimate_tile_offset,
    optimize_tile_positions,
    register_rigid_stack,
    stitch_grid,
    warp_affine_2d,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_wm():
    WindowManager.reset()
    try:
        yield
    finally:
        WindowManager.reset()


def _make_textured_scene(h: int, w: int, seed: int = 7) -> np.ndarray:
    """Create a synthetic textured microscopy field with Gaussian cells and band-limited speckle."""
    rng = np.random.default_rng(seed)
    y = np.arange(h, dtype=np.float64)
    x = np.arange(w, dtype=np.float64)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    img = np.full((h, w), 80.0, dtype=np.float64)
    n_blobs = max(25, (h * w) // 650)
    for _ in range(n_blobs):
        cy = rng.uniform(8.0, h - 8.0)
        cx = rng.uniform(8.0, w - 8.0)
        sig = rng.uniform(1.8, 4.8)
        amp = rng.uniform(70.0, 220.0)
        # Separable outer product: exp(-(a + b)) == exp(-a) * exp(-b), so this equals
        # the 2D exp over the full grid while touching only h + w exponentials.
        inv_2s2 = 1.0 / (2.0 * sig * sig)
        ey = np.exp(-((y - cy) ** 2) * inv_2s2)
        ex = np.exp(-((x - cx) ** 2) * inv_2s2)
        img += (amp * ey)[:, None] * ex[None, :]
    # Add smooth anisotropic fiber-like ridges and band-limited speckle for strong phase lock
    img += 25.0 * np.sin(0.19 * yy + 0.13 * xx) * np.cos(0.11 * yy - 0.23 * xx)
    noise_f = np.fft.fft2(rng.normal(0.0, 1.0, (h, w)))
    fy, fx = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")
    lp = np.exp(-(fy * fy + fx * fx) / (2.0 * 0.14 * 0.14))
    img += 18.0 * np.real(np.fft.ifft2(noise_f * lp))
    return img


def _crop_subpixel(scene: np.ndarray, y0: float, x0: float, h: int, w: int) -> np.ndarray:
    """Sample a `(h, w)` tile whose top-left sits at continuous `(y0, x0)` inside `scene`."""
    mat = np.array([[1.0, 0.0, -float(y0)], [0.0, 1.0, -float(x0)]], dtype=np.float64)
    return warp_affine_2d(scene, mat, output_shape=(h, w), order=1, cval=0.0)


def _rigid_mat(angle_deg: float, dy: float, dx: float, h: int, w: int) -> np.ndarray:
    """Build forward `(y, x)` rigid matrix rotating around image center then shifting `(dy, dx)`."""
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    th = math.radians(angle_deg)
    c, s = math.cos(th), math.sin(th)
    ty = cy + dy - (c * cy - s * cx)
    tx = cx + dx - (s * cy + c * cx)
    return np.array([[c, -s, ty], [s, c, tx]], dtype=np.float64)


def test_make_textured_scene_matches_2d_gaussian_formula():
    """The separable blob outer product in `_make_textured_scene` equals the naive 2D `np.exp` formula."""
    h, w, seed = 32, 40, 7
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    ref = np.full((h, w), 80.0, dtype=np.float64)
    for _ in range(max(25, (h * w) // 650)):
        cy = rng.uniform(8.0, h - 8.0)
        cx = rng.uniform(8.0, w - 8.0)
        sig = rng.uniform(1.8, 4.8)
        amp = rng.uniform(70.0, 220.0)
        ref += amp * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * sig * sig))
    ref += 25.0 * np.sin(0.19 * yy + 0.13 * xx) * np.cos(0.11 * yy - 0.23 * xx)
    noise_f = np.fft.fft2(rng.normal(0.0, 1.0, (h, w)))
    fy, fx = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")
    lp = np.exp(-(fy * fy + fx * fx) / (2.0 * 0.14 * 0.14))
    ref += 18.0 * np.real(np.fft.ifft2(noise_f * lp))
    np.testing.assert_allclose(_make_textured_scene(h, w, seed=seed), ref, rtol=1e-15, atol=1e-12)


def test_display_free_import_no_pyside6():
    """Importing `pyfiji.ext.stitching` in a clean subprocess must not import `PySide6`."""
    code = (
        "import sys; "
        "import pyfiji.ext.stitching; "
        "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_estimate_tile_offset_subpixel_and_edge_cases():
    """estimate_tile_offset recovers sub-pixel horizontal/vertical shifts and handles flat/disjoint tiles."""
    scene = _make_textured_scene(320, 320, seed=11)
    tile_h, tile_w = 128, 128
    overlap = 0.2
    tile_a = _crop_subpixel(scene, 40.0, 40.0, tile_h, tile_w)

    # Horizontal neighbor with subpixel jitter
    exp_dx = tile_w * (1.0 - overlap)
    true_dy_h, true_dx_h = 3.35, exp_dx - 3.65
    tile_b_h = _crop_subpixel(scene, 40.0 + true_dy_h, 40.0 + true_dx_h, tile_h, tile_w)
    dy_h, dx_h, conf_h = estimate_tile_offset(
        tile_a, tile_b_h, expected_shift=(0.0, exp_dx), overlap_fraction=overlap, upsample_factor=4
    )
    assert dy_h == pytest.approx(true_dy_h, abs=0.35)
    assert dx_h == pytest.approx(true_dx_h, abs=0.35)
    assert conf_h > 0.9

    # Vertical neighbor with subpixel jitter
    exp_dy = tile_h * (1.0 - overlap)
    true_dy_v, true_dx_v = exp_dy + 2.7, -3.8
    tile_b_v = _crop_subpixel(scene, 40.0 + true_dy_v, 40.0 + true_dx_v, tile_h, tile_w)
    dy_v, dx_v, conf_v = estimate_tile_offset(
        tile_a, tile_b_v, expected_shift=(exp_dy, 0.0), overlap_fraction=overlap, upsample_factor=4
    )
    assert dy_v == pytest.approx(true_dy_v, abs=0.35)
    assert dx_v == pytest.approx(true_dx_v, abs=0.35)
    assert conf_v > 0.9

    # Flat constant tiles -> zero confidence
    flat = np.full((64, 64), 42.0)
    _, _, conf_flat = estimate_tile_offset(
        flat, flat, expected_shift=(0.0, 50.0), overlap_fraction=0.2
    )
    assert conf_flat == 0.0

    # Disjoint expected shift -> zero confidence
    _, _, conf_far = estimate_tile_offset(
        tile_a, tile_b_h, expected_shift=(0.0, 500.0), overlap_fraction=0.2
    )
    assert conf_far == 0.0


def test_optimize_tile_positions_loop_closure_and_weighting():
    """optimize_tile_positions anchors (0, 0), reconciles loop closures, and respects weights."""
    # Exact consistent 2x2 loop
    consistent = {
        ((0, 0), (0, 1)): (1.5, 100.0, 1.0),
        ((0, 0), (1, 0)): (98.0, -2.0, 1.0),
        ((0, 1), (1, 1)): (97.5, -1.5, 1.0),
        ((1, 0), (1, 1)): (1.0, 100.5, 1.0),
    }
    placements, rms = optimize_tile_positions((2, 2), consistent, anchor=(0, 0))
    assert placements[(0, 0)].y == 0.0 and placements[(0, 0)].x == 0.0
    assert placements[(0, 1)].y == pytest.approx(1.5, abs=1e-9)
    assert placements[(0, 1)].x == pytest.approx(100.0, abs=1e-9)
    assert placements[(1, 1)].y == pytest.approx(99.0, abs=1e-9)
    assert placements[(1, 1)].x == pytest.approx(98.5, abs=1e-9)
    assert rms == pytest.approx(0.0, abs=1e-9)

    # Inconsistent loop with high-confidence vs low-confidence edge
    weighted = {
        ((0, 0), (0, 1)): (0.0, 100.0, 1.0),
        ((0, 0), (1, 0)): (100.0, 0.0, 1.0),
        ((0, 1), (1, 1)): (100.0, 0.0, 1.0),
        ((1, 0), (1, 1)): (0.0, 110.0, 0.01),  # noisy low-confidence edge
    }
    p_w, rms_w = optimize_tile_positions((2, 2), weighted, anchor=(0, 0))
    # High-confidence edges should keep (1, 1) very close to (100.0, 100.0)
    assert p_w[(1, 1)].x == pytest.approx(100.0, abs=0.25)
    assert rms_w > 0.0


@pytest.mark.parametrize(
    ("grid_shape", "overlap", "seed"),
    [
        ((2, 2), 0.18, 21),
        ((2, 3), 0.15, 35),
    ],
)
def test_stitch_grid_recover_jitter_and_loop_closure(
    grid_shape: tuple[int, int], overlap: float, seed: int
):
    """2x2 and 2x3 overlapping textured grids with +-4 px jitter are recovered to < 0.5 px."""
    n_rows, n_cols = grid_shape
    tile_h, tile_w = 128, 128
    scene = _make_textured_scene(480, 560, seed=seed)

    rng = np.random.default_rng(seed + 100)
    nom_dy = tile_h * (1.0 - overlap)
    nom_dx = tile_w * (1.0 - overlap)

    base_y, base_x = 30.0, 30.0
    true_pos: dict[tuple[int, int], tuple[float, float]] = {}
    grid: list[list[np.ndarray]] = []
    for r in range(n_rows):
        row_tiles: list[np.ndarray] = []
        for c in range(n_cols):
            if r == 0 and c == 0:
                jy, jx = 0.0, 0.0
            else:
                jy = float(rng.uniform(-4.0, 4.0))
                jx = float(rng.uniform(-4.0, 4.0))
            ty = r * nom_dy + jy
            tx = c * nom_dx + jx
            true_pos[(r, c)] = (ty, tx)
            tile = _crop_subpixel(scene, base_y + ty, base_x + tx, tile_h, tile_w)
            tile = tile + rng.normal(0.0, 1.5, size=tile.shape)
            row_tiles.append(tile.astype(np.float32))
        grid.append(row_tiles)

    res = stitch_grid(
        grid, overlap=overlap, compute_overlap=True, blend="linear", upsample_factor=4
    )
    assert isinstance(res, StitchResult)
    assert isinstance(res.image, np.ndarray)
    assert res.image.dtype == np.float32
    assert res.rms_residual < 0.5

    for rc, (ty, tx) in true_pos.items():
        pl = res.placements[rc]
        err = math.hypot(pl.y - ty, pl.x - tx)
        assert err < 0.5, f"Tile {rc} placement error {err:.3f} px >= 0.5 px"

    # Compare stitched canvas (over covered pixels) against ground-truth scene region
    min_y = min(p.y for p in res.placements.values())
    min_x = min(p.x for p in res.placements.values())
    ch, cw = res.image.shape
    gt = _crop_subpixel(scene, base_y + min_y, base_x + min_x, ch, cw)
    cov_mask = np.zeros((ch, cw), dtype=bool)
    for pl in res.placements.values():
        y0 = max(0, int(math.ceil(pl.y - min_y)) + 1)
        y1 = min(ch, int(math.floor(pl.y - min_y + tile_h - 1)))
        x0 = max(0, int(math.ceil(pl.x - min_x)) + 1)
        x1 = min(cw, int(math.floor(pl.x - min_x + tile_w - 1)))
        cov_mask[y0:y1, x0:x1] = True
    corr = float(np.corrcoef(res.image[cov_mask].astype(np.float64), gt[cov_mask])[0, 1])
    assert corr > 0.998

    # compute_overlap=False places tiles at nominal spacing
    nom_res = stitch_grid(grid, overlap=overlap, compute_overlap=False, blend="overwrite")
    assert nom_res.rms_residual == 0.0
    assert nom_res.placements[(1, 1)].y == pytest.approx(nom_dy)
    assert nom_res.placements[(1, 1)].x == pytest.approx(nom_dx)


def test_stitch_grid_imageplus_preserves_calibration_and_rgb():
    """stitch_grid on ImagePlus tiles returns ImagePlus preserving calibration, LUTs, and RGB."""
    scene = _make_textured_scene(300, 300, seed=44)
    cal = Calibration()
    cal.pixel_width = 0.325
    cal.pixel_height = 0.325
    cal.set_unit("um")
    lut_g = Lut(
        np.stack(
            [np.zeros(256, np.uint8), np.arange(256, dtype=np.uint8), np.zeros(256, np.uint8)],
            axis=1,
        ),
        min=0.0,
        max=500.0,
    )

    grid_imp: list[list[ImagePlus]] = []
    nom = 96.0 * 0.8
    jitters = {
        (0, 0): (0.0, 0.0),
        (0, 1): (2.2, -3.1),
        (1, 0): (-2.5, 1.8),
        (1, 1): (1.5, -2.2),
    }
    for r in range(2):
        row = []
        for c in range(2):
            jy, jx = jitters[(r, c)]
            arr = np.clip(
                np.rint(_crop_subpixel(scene, 20.0 + r * nom + jy, 20.0 + c * nom + jx, 96, 96)),
                0,
                65535,
            ).astype(np.uint16)
            imp = ImagePlus(f"tile_{r}_{c}", ArrayPlanes(arr), image_type=GRAY16, luts=[lut_g], calibration=cal)
            imp.set_prop("StitchSource", "B39")
            row.append(imp)
        grid_imp.append(row)

    res = stitch_grid(grid_imp, overlap=0.2, compute_overlap=True, blend="cosine")
    assert isinstance(res.image, ImagePlus)
    assert res.image.image_type == GRAY16
    assert res.image.calibration is not None
    assert res.image.calibration.pixel_width == pytest.approx(0.325)
    assert res.image.calibration.unit == "µm"
    assert res.image.get_prop("StitchSource") == "B39"
    assert np.array_equal(res.image.luts[0].palette, lut_g.palette)
    for rc, (jy, jx) in jitters.items():
        r, c = rc
        pl = res.placements[rc]
        assert pl.y == pytest.approx(r * nom + jy, abs=0.5)
        assert pl.x == pytest.approx(c * nom + jx, abs=0.5)

    # Also verify COLOR_RGB ImagePlus grid
    from pyfiji.ij1 import color_processor

    rgb_grid: list[list[ImagePlus]] = []
    for r in range(2):
        row_rgb = []
        for c in range(2):
            jy, jx = jitters[(r, c)]
            ch0 = np.clip(
                np.rint(_crop_subpixel(scene, 20.0 + r * nom + jy, 20.0 + c * nom + jx, 96, 96) * 0.5),
                0,
                255,
            ).astype(np.uint8)
            rgb = np.stack([ch0, ch0 // 2, np.roll(ch0, 2, axis=0)], axis=-1)
            packed = color_processor.pack_rgb(rgb)
            row_rgb.append(ImagePlus(f"rgb_{r}_{c}", ArrayPlanes(packed), image_type=COLOR_RGB, calibration=cal))
        rgb_grid.append(row_rgb)

    rgb_res = stitch_grid(rgb_grid, overlap=0.2, compute_overlap=True, blend="linear")
    assert isinstance(rgb_res.image, ImagePlus)
    assert rgb_res.image.image_type == COLOR_RGB
    assert rgb_res.image.calibration.pixel_width == pytest.approx(0.325)


def test_blend_tiles_modes_layouts_and_subpixel():
    """blend_tiles supports linear, cosine, max, overwrite across 2D, HWC, and CHW layouts."""
    t0 = np.full((32, 40), 200.0, dtype=np.float32)
    t1 = np.full((32, 40), 100.0, dtype=np.float32)
    pos = [(0.0, 0.0), (0.0, 20.0)]  # 20 px overlap: cols 20..39

    out_lin = blend_tiles([t0, t1], pos, blend="linear")
    out_cos = blend_tiles([t0, t1], pos, blend="cosine")
    out_max = blend_tiles([t0, t1], pos, blend="max")
    out_ovw = blend_tiles([t0, t1], pos, blend="overwrite")

    assert out_lin.shape == (32, 60) and out_lin.dtype == np.float32
    assert np.allclose(out_lin[:, :20], 200.0)
    assert np.allclose(out_lin[:, 40:], 100.0)
    # Overlap region monotonically transitions from ~200 down to ~100
    mid_row_lin = out_lin[16, 20:40]
    assert np.all(np.diff(mid_row_lin) <= 1e-4)
    assert mid_row_lin[0] > 175.0 and mid_row_lin[-1] < 125.0

    # Cosine (Hann) blend also smoothly transitions and differs in profile from linear
    mid_row_cos = out_cos[16, 20:40]
    assert np.all(np.diff(mid_row_cos) <= 1e-4)
    assert not np.allclose(mid_row_lin, mid_row_cos, atol=1e-2)

    # Max and overwrite modes
    assert np.allclose(out_max[:, 20:40], 200.0)
    assert np.allclose(out_ovw[:, :20], 200.0)
    assert np.allclose(out_ovw[:, 20:60], 100.0)

    # (H, W, C) uint8 layout & subpixel fractional shift
    hwc0 = np.full((24, 24, 3), 120, dtype=np.uint8)
    hwc1 = np.full((24, 24, 3), 60, dtype=np.uint8)
    out_hwc = blend_tiles([hwc0, hwc1], [(0.0, 0.0), (0.5, 12.5)], blend="linear")
    assert out_hwc.dtype == np.uint8 and out_hwc.shape[2] == 3
    assert out_hwc[12, 4, 0] == 120
    assert out_hwc[12, 30, 0] == 60

    # (C, H, W) uint16 layout
    chw0 = np.full((2, 24, 24), 1000, dtype=np.uint16)
    chw1 = np.full((2, 24, 24), 500, dtype=np.uint16)
    out_chw = blend_tiles([chw0, chw1], [(0.0, 0.0), (0.0, 12.0)], blend="cosine")
    assert out_chw.dtype == np.uint16 and out_chw.shape == (2, 24, 36)
    assert out_chw[0, 12, 4] == 1000
    assert out_chw[1, 12, 30] == 500


def test_warp_affine_2d_round_trip_and_orders():
    """warp_affine_2d round-trips known shift + rotation and preserves dtype for order=0 and 1."""
    src = _make_textured_scene(96, 96, seed=55).astype(np.float32)
    mat_fwd = _rigid_mat(14.2, -3.5, 4.8, 96, 96)
    mat_3x3 = np.vstack([mat_fwd, [0.0, 0.0, 1.0]])
    mat_inv = np.linalg.inv(mat_3x3)

    warped = warp_affine_2d(src, mat_fwd, order=1, cval=0.0)
    assert warped.shape == src.shape and warped.dtype == np.float32

    recovered = warp_affine_2d(warped, mat_inv[:2, :], order=1, cval=0.0)
    # Check central crop unaffected by boundary clipping
    c_src = src[16:-16, 16:-16]
    c_rec = recovered[16:-16, 16:-16]
    corr = float(np.corrcoef(c_src.ravel(), c_rec.ravel())[0, 1])
    assert corr > 0.995

    # Exact integer shift with order=0 preserves uint16 values identically inside bounds
    u16 = np.clip(np.rint(src), 0, 65535).astype(np.uint16)
    shift_mat = np.array([[1.0, 0.0, 3.0], [0.0, 1.0, -4.0]], dtype=np.float64)
    shifted = warp_affine_2d(u16, shift_mat, order=0, cval=0.0)
    assert shifted.dtype == np.uint16
    assert np.array_equal(shifted[3:, :-4], u16[:-3, 4:])
    assert np.all(shifted[:3, :] == 0) and np.all(shifted[:, -4:] == 0)


def test_estimate_rigid_transform_known_rotation_and_shift():
    """estimate_rigid_transform recovers 11.4 deg rotation + (dy=-4.5, dx=6.2) within < 0.5 deg / < 0.6 px."""
    h, w = 128, 128
    moving = _make_textured_scene(h, w, seed=77)
    true_angle, true_dy, true_dx = 11.4, -4.5, 6.2
    m_true = _rigid_mat(true_angle, true_dy, true_dx, h, w)
    # Use background fill close to mean to simulate a real microscopy FOV
    reference = warp_affine_2d(moving, m_true, order=1, cval=80.0)

    ang, dy, dx, mat_est = estimate_rigid_transform(
        reference, moving, angle_range=(-30.0, 30.0), angle_step=1.0, refine=True
    )
    assert ang == pytest.approx(true_angle, abs=0.5)
    assert dy == pytest.approx(true_dy, abs=0.6)
    assert dx == pytest.approx(true_dx, abs=0.6)
    assert mat_est.shape == (2, 3)

    aligned = warp_affine_2d(moving, mat_est, order=1, cval=80.0)
    interior_ref = reference[16:-16, 16:-16]
    interior_aln = aligned[16:-16, 16:-16]
    corr = float(np.corrcoef(interior_ref.ravel(), interior_aln.ravel())[0, 1])
    assert corr > 0.99

    # Also verify negative angle and coarse-only mode (refine=False)
    m_neg = _rigid_mat(-16.0, 5.0, -3.0, h, w)
    ref_neg = warp_affine_2d(moving, m_neg, order=1, cval=80.0)
    ang_n, dy_n, dx_n, _ = estimate_rigid_transform(
        ref_neg, moving, angle_range=(-25.0, 25.0), angle_step=1.0, refine=False
    )
    assert ang_n == pytest.approx(-16.0, abs=1.0)
    assert dy_n == pytest.approx(5.0, abs=0.8)
    assert dx_n == pytest.approx(-3.0, abs=0.8)


def test_register_rigid_stack_reduces_mse_and_preserves_calibration():
    """register_rigid_stack dramatically reduces inter-frame MSE on a drifting ImagePlus stack."""
    h, w = 112, 112
    base = _make_textured_scene(h, w, seed=99)
    drifts = [
        (0.0, 0.0, 0.0),
        (7.3, -3.2, 4.1),
        (-9.6, 4.4, -3.5),
        (11.4, -4.5, 5.2),
    ]
    frames = []
    for ang, dy, dx in drifts:
        # Generate frame_t by warping base with the inverse of the aligning transform
        m_align = _rigid_mat(ang, dy, dx, h, w)
        m_inv = np.linalg.inv(np.vstack([m_align, [0.0, 0.0, 1.0]]))[:2, :]
        warped = warp_affine_2d(base, m_inv, order=1, cval=80.0)
        frames.append(np.clip(np.rint(warped), 0, 65535).astype(np.uint16))

    cube = np.stack(frames, axis=0)  # (T=4, Y, X) -> ArrayPlanes promotes to (1, 4, 1, H, W)
    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.frame_interval = 3.0
    cal.set_unit("um")
    lut = Lut(
        np.stack([np.arange(256, dtype=np.uint8)] * 3, axis=1),
        min=0.0,
        max=400.0,
    )
    imp = ImagePlus("rigid_drift", ArrayPlanes(cube), image_type=GRAY16, luts=[lut], calibration=cal)
    imp.set_prop("Microscope", "Widefield")

    aligned_imp, transforms = register_rigid_stack(
        imp, reference_index=0, angle_range=(-20.0, 20.0), angle_step=1.0
    )
    assert isinstance(aligned_imp, ImagePlus)
    assert aligned_imp.image_type == GRAY16
    assert aligned_imp.planes.shape == imp.planes.shape
    assert aligned_imp.calibration.pixel_width == pytest.approx(0.5)
    assert aligned_imp.calibration.frame_interval == pytest.approx(3.0)
    assert aligned_imp.calibration.unit == "µm"
    assert aligned_imp.get_prop("Microscope") == "Widefield"
    assert np.array_equal(aligned_imp.luts[0].palette, lut.palette)
    assert len(transforms) == 4
    assert transforms[0] == (0.0, 0.0, 0.0)

    # Compare interior MSE before vs after registration
    ref_in = frames[0][20:-20, 20:-20].astype(np.float64)
    raw_mse = float(
        np.mean([np.mean((frames[t][20:-20, 20:-20].astype(np.float64) - ref_in) ** 2) for t in range(1, 4)])
    )
    aln_frames = [aligned_imp.planes.plane(0, z, 0) for z in range(4)]
    aln_mse = float(
        np.mean([np.mean((aln_frames[t][20:-20, 20:-20].astype(np.float64) - ref_in) ** 2) for t in range(1, 4)])
    )
    assert aln_mse < raw_mse * 0.05

    for t, (ang, dy, dx) in enumerate(drifts):
        est_ang, est_dy, est_dx = transforms[t]
        assert est_ang == pytest.approx(ang, abs=0.5)
        assert est_dy == pytest.approx(dy, abs=0.6)
        assert est_dx == pytest.approx(dx, abs=0.6)

    # Also test plain (T, Y, X) NumPy stack with non-zero reference_index
    aln_np, np_xforms = register_rigid_stack(
        cube.astype(np.float32), reference_index=1, angle_range=(-25.0, 25.0), angle_step=1.0
    )
    assert isinstance(aln_np, np.ndarray)
    assert aln_np.dtype == np.float32 and aln_np.shape == cube.shape
    assert np_xforms[1] == (0.0, 0.0, 0.0)
