"""Tests for `pyfiji.ext.optical_flow` (Batch 40, Brief B40-1)."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext.optical_flow import (
    FlowKinematics,
    PIVResult,
    flow_kinematics,
    optical_flow_hs,
    optical_flow_lk,
    optical_flow_pyramid,
    piv_flow,
    register_elastic_stack,
    warp_flow_2d,
)
from pyfiji.ij1 import color_processor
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


def _make_textured_field(h: int, w: int, seed: int = 17) -> np.ndarray:
    """Create a smooth, multi-frequency textured scene suitable for dense flow estimation."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    img = (
        100.0
        + 40.0 * np.sin(0.18 * yy + 0.11 * xx) * np.cos(0.13 * yy - 0.19 * xx)
        + 25.0 * np.cos(0.31 * yy - 0.07 * xx)
    )
    for _ in range(30):
        cy = rng.uniform(6.0, h - 6.0)
        cx = rng.uniform(6.0, w - 6.0)
        sig = rng.uniform(2.2, 4.5)
        amp = rng.uniform(45.0, 120.0)
        img += amp * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * sig * sig))
    return img


def _shifted_textured_pair(
    h: int,
    w: int,
    dy: float,
    dx: float,
    *,
    seed: int = 17,
) -> tuple[np.ndarray, np.ndarray]:
    """Synthesize exact analytical `(frame0, frame1)` with forward motion `(dy, dx)`."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    rng = np.random.default_rng(seed)
    blobs = [
        (
            rng.uniform(10.0, h - 10.0),
            rng.uniform(10.0, w - 10.0),
            rng.uniform(2.5, 4.5),
            rng.uniform(50.0, 120.0),
        )
        for _ in range(28)
    ]

    def _eval(y_coords: np.ndarray, x_coords: np.ndarray) -> np.ndarray:
        val = (
            120.0
            + 38.0 * np.sin(0.17 * y_coords + 0.13 * x_coords)
            + 32.0 * np.cos(0.14 * y_coords - 0.21 * x_coords)
        )
        for cy, cx, sig, amp in blobs:
            val = val + amp * np.exp(
                -((y_coords - cy) ** 2 + (x_coords - cx) ** 2) / (2.0 * sig * sig)
            )
        return val

    frame0 = _eval(yy, xx)
    frame1 = _eval(yy - dy, xx - dx)
    return frame0, frame1


def test_display_free_import_no_pyside6():
    """Fresh subprocess with `sys.modules['PySide6'] = None` imports and runs cleanly."""
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import numpy as np; "
        "from pyfiji.ext import optical_flow; "
        "a = np.outer(np.sin(np.linspace(0, 6, 32)), np.cos(np.linspace(0, 6, 32))); "
        "f = optical_flow.optical_flow_lk(a, a); "
        "assert f.shape == (2, 32, 32); "
        "assert sys.modules.get('PySide6') is None"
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


def test_lf_only_line_endings_on_write_set():
    """Both module and test files use LF-only line endings with zero CRLF bytes."""
    root = Path(__file__).resolve().parent.parent
    mod_path = root / "src" / "pyfiji" / "ext" / "optical_flow.py"
    test_path = Path(__file__).resolve()
    assert b"\r\n" not in mod_path.read_bytes()
    assert b"\r\n" not in test_path.read_bytes()


def test_optical_flow_lk_subpixel_translation_and_tau_mask():
    """Single-scale LK recovers subpixel shifts and zeroes ill-conditioned flat areas."""
    f0, f1 = _shifted_textured_pair(64, 64, dy=0.65, dx=-0.85, seed=21)
    flow = optical_flow_lk(f0, f1, window_radius=4, sigma=1.0, tau=1e-4)
    assert flow.shape == (2, 64, 64)
    assert flow.dtype == np.float64

    interior = (slice(8, 56), slice(8, 56))
    med_vy = float(np.median(flow[0][interior]))
    med_vx = float(np.median(flow[1][interior]))
    assert med_vy == pytest.approx(0.65, abs=0.06)
    assert med_vx == pytest.approx(-0.85, abs=0.06)

    # Flat region produces zero flow below tau
    flat = np.full((32, 32), 42.0, dtype=np.float64)
    flat_flow = optical_flow_lk(flat, flat, tau=1e-4)
    np.testing.assert_array_equal(flat_flow, 0.0)

    # High tau suppresses weak gradients while keeping strong structure
    weak0 = 0.001 * f0
    weak1 = 0.001 * f1
    suppressed = optical_flow_lk(weak0, weak1, tau=1.0)
    np.testing.assert_array_equal(suppressed, 0.0)


def test_optical_flow_lk_accepts_rgb_imageplus():
    """Single-plane grayscale and COLOR_RGB ImagePlus inputs work seamlessly."""
    f0, f1 = _shifted_textured_pair(48, 48, dy=-0.5, dx=0.7, seed=31)
    rgb0 = np.stack(
        [
            np.clip(f0, 0, 255).astype(np.uint8),
            np.clip(0.8 * f0, 0, 255).astype(np.uint8),
            np.clip(0.5 * f0, 0, 255).astype(np.uint8),
        ],
        axis=-1,
    )
    rgb1 = np.stack(
        [
            np.clip(f1, 0, 255).astype(np.uint8),
            np.clip(0.8 * f1, 0, 255).astype(np.uint8),
            np.clip(0.5 * f1, 0, 255).astype(np.uint8),
        ],
        axis=-1,
    )
    imp0 = ImagePlus("f0", ArrayPlanes(color_processor.pack_rgb(rgb0)), image_type=COLOR_RGB)
    imp1 = ImagePlus("f1", ArrayPlanes(color_processor.pack_rgb(rgb1)), image_type=COLOR_RGB)
    flow = optical_flow_lk(imp0, imp1, window_radius=4, sigma=1.0)
    assert flow.shape == (2, 48, 48)
    assert float(np.median(flow[0, 8:40, 8:40])) == pytest.approx(-0.5, abs=0.08)
    assert float(np.median(flow[1, 8:40, 8:40])) == pytest.approx(0.7, abs=0.08)


def test_optical_flow_hs_subpixel_smoothness_and_convergence():
    """Horn-Schunck recovers smooth subpixel shifts, obeys alpha smoothness, and stops early."""
    f0, f1 = _shifted_textured_pair(64, 64, dy=0.55, dx=0.75, seed=41)
    flow_low_alpha = optical_flow_hs(f0, f1, alpha=0.2, n_iter=150, tol=1e-5, sigma=1.0)
    flow_high_alpha = optical_flow_hs(f0, f1, alpha=20.0, n_iter=150, tol=1e-5, sigma=1.0)

    assert flow_low_alpha.shape == (2, 64, 64)
    assert flow_low_alpha.dtype == np.float64

    med_vy = float(np.median(flow_low_alpha[0, 8:56, 8:56]))
    med_vx = float(np.median(flow_low_alpha[1, 8:56, 8:56]))
    assert med_vy == pytest.approx(0.55, abs=0.08)
    assert med_vx == pytest.approx(0.75, abs=0.08)

    # Higher alpha yields strictly smoother flow (smaller spatial gradient energy)
    gy_lo, gx_lo = np.gradient(flow_low_alpha[1, 6:58, 6:58])
    gy_hi, gx_hi = np.gradient(flow_high_alpha[1, 6:58, 6:58])
    assert float(np.mean(gy_hi ** 2 + gx_hi ** 2)) < float(np.mean(gy_lo ** 2 + gx_lo ** 2))

    # Identical frames converge immediately via early stopping
    zero_flow = optical_flow_hs(f0, f0, alpha=1.0, n_iter=200, tol=1e-4)
    np.testing.assert_allclose(zero_flow, 0.0, atol=1e-12)


@pytest.mark.parametrize("method", ["lk", "hs"])
def test_optical_flow_pyramid_large_shift_and_odd_dims(method: str):
    """Coarse-to-fine pyramid recovers multi-pixel shifts (5-7 px) on odd and even shapes."""
    true_dy, true_dx = 5.4, -6.3
    f0, f1 = _shifted_textured_pair(97, 103, dy=true_dy, dx=true_dx, seed=55)

    flow = optical_flow_pyramid(
        f0,
        f1,
        method=method,
        levels=4,
        window_radius=4,
        alpha=0.5,
        n_iter=80,
        warp_iters=3,
        sigma=1.0,
    )
    assert flow.shape == (2, 97, 103)
    assert flow.dtype == np.float64

    interior = (slice(14, 83), slice(14, 89))
    assert float(np.median(flow[0][interior])) == pytest.approx(true_dy, abs=0.2)
    assert float(np.median(flow[1][interior])) == pytest.approx(true_dx, abs=0.2)

    aligned = warp_flow_2d(f1, flow, order=1, mode="edge")
    err_before = float(np.mean(np.abs(f1[interior] - f0[interior])))
    err_after = float(np.mean(np.abs(aligned[interior] - f0[interior])))
    assert err_after < 0.05 * err_before

    synth_moving = warp_flow_2d(f0, -flow, order=1, mode="edge")
    err_synth = float(np.mean(np.abs(synth_moving[interior] - f1[interior])))
    assert err_synth < 0.05 * err_before


def test_optical_flow_pyramid_nonrigid_sinusoidal_and_radial_warps():
    """Pyramid LK & HS recover smooth non-rigid sinusoidal and radial deformations."""
    h, w = 96, 96
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    ref = _make_textured_field(h, w, seed=77)

    # Sinusoidal non-rigid displacement field (pull-back inverse: moving = warp(ref, -flow))
    true_vy = 2.5 * np.sin(2.0 * np.pi * yy / h) * np.cos(2.0 * np.pi * xx / w)
    true_vx = 2.8 * np.cos(2.0 * np.pi * yy / h) * np.sin(2.0 * np.pi * xx / w)
    true_flow = np.stack((true_vy, true_vx), axis=0)
    moving_sin = warp_flow_2d(ref, -true_flow, order=1, mode="edge")

    est_lk = optical_flow_pyramid(ref, moving_sin, method="lk", levels=3, warp_iters=3)
    interior = (slice(12, 84), slice(12, 84))
    assert float(np.mean(np.hypot(est_lk[0][interior] - true_vy[interior], est_lk[1][interior] - true_vx[interior]))) < 0.35
    aligned_sin = warp_flow_2d(moving_sin, est_lk, order=1, mode="edge")
    assert float(np.mean(np.abs(aligned_sin[interior] - ref[interior]))) < 0.15 * float(
        np.mean(np.abs(moving_sin[interior] - ref[interior]))
    )

    # Smooth radial expansion warp
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    ry = (yy - cy) / 48.0
    rx = (xx - cx) / 48.0
    radial_envelope = np.exp(-0.8 * (ry * ry + rx * rx))
    rad_vy = 3.2 * ry * radial_envelope
    rad_vx = 3.2 * rx * radial_envelope
    radial_flow = np.stack((rad_vy, rad_vx), axis=0)
    moving_rad = warp_flow_2d(ref, -radial_flow, order=1, mode="edge")

    est_hs = optical_flow_pyramid(
        ref, moving_rad, method="hs", levels=3, alpha=0.5, n_iter=80, warp_iters=3
    )
    assert float(np.mean(np.hypot(est_hs[0][interior] - rad_vy[interior], est_hs[1][interior] - rad_vx[interior]))) < 0.35
    aligned_rad = warp_flow_2d(moving_rad, est_hs, order=1, mode="edge")
    assert float(np.mean(np.abs(aligned_rad[interior] - ref[interior]))) < 0.18 * float(
        np.mean(np.abs(moving_rad[interior] - ref[interior]))
    )


def test_piv_flow_subpixel_and_integer_modes():
    """PIV estimates gridded NCC shifts, subpixel parabolic peak, and dense_flow."""
    true_dy, true_dx = 3.35, -2.65
    f0, f1 = _shifted_textured_pair(80, 80, dy=true_dy, dx=true_dx, seed=91)

    res_sub = piv_flow(f0, f1, block_size=16, overlap=8, search_radius=6, upsample=True)
    assert isinstance(res_sub, PIVResult)
    assert res_sub.grid_y.shape == res_sub.vy.shape == res_sub.vx.shape == res_sub.correlation.shape
    assert res_sub.grid_x.shape == res_sub.vy.shape
    assert res_sub.dense_flow.shape == (2, 80, 80)
    assert res_sub.dense_flow.dtype == np.float64
    assert float(np.median(res_sub.correlation)) > 0.7

    # Interrogation windows away from borders recover subpixel displacement
    assert float(np.median(res_sub.vy[1:-1, 1:-1])) == pytest.approx(true_dy, abs=0.25)
    assert float(np.median(res_sub.vx[1:-1, 1:-1])) == pytest.approx(true_dx, abs=0.25)
    assert float(np.median(res_sub.dense_flow[0, 16:64, 16:64])) == pytest.approx(true_dy, abs=0.25)
    assert float(np.median(res_sub.dense_flow[1, 16:64, 16:64])) == pytest.approx(true_dx, abs=0.25)

    # Integer-only mode (upsample=False) rounds to integer shifts (3, -3)
    res_int = piv_flow(f0, f1, block_size=16, overlap=8, search_radius=6, upsample=False)
    assert float(np.median(res_int.vy[1:-1, 1:-1])) == pytest.approx(3.0, abs=0.1)
    assert float(np.median(res_int.vx[1:-1, 1:-1])) == pytest.approx(-3.0, abs=0.1)

    # Zero-variance flat frames return zero vectors and zero correlation
    flat = np.ones((32, 32), dtype=np.float64) * 5.0
    res_flat = piv_flow(flat, flat, block_size=16, overlap=8)
    np.testing.assert_array_equal(res_flat.vy, 0.0)
    np.testing.assert_array_equal(res_flat.vx, 0.0)
    np.testing.assert_array_equal(res_flat.correlation, 0.0)


def test_warp_flow_2d_modes_layouts_dtypes_and_imageplus_metadata():
    """warp_flow_2d supports (2,H,W)/(H,W,2), order=0/1, border modes, dtypes, and ImagePlus."""
    img = np.arange(20, dtype=np.uint16).reshape(4, 5) * 10
    flow_chw = np.zeros((2, 4, 5), dtype=np.float64)
    flow_chw[0] = -1.0  # sample from y - 1
    flow_chw[1] = -2.0  # sample from x - 2
    flow_hwc = np.moveaxis(flow_chw, 0, -1)

    w_edge = warp_flow_2d(img, flow_chw, order=1, mode="edge")
    w_near = warp_flow_2d(img, flow_hwc, order=0, mode="nearest")
    assert w_edge.dtype == np.uint16
    assert w_near.dtype == np.uint16
    np.testing.assert_array_equal(w_edge, w_near)
    assert int(w_edge[0, 0]) == int(img[0, 0])
    assert int(w_edge[2, 3]) == int(img[1, 1])

    w_const = warp_flow_2d(img.astype(np.float32), flow_chw, order=1, mode="constant", cval=-9.5)
    assert w_const.dtype == np.float32
    assert float(w_const[0, 0]) == pytest.approx(-9.5)
    assert float(w_const[2, 3]) == pytest.approx(float(img[1, 1]))

    w_refl = warp_flow_2d(img, flow_chw, order=0, mode="reflect")
    assert int(w_refl[0, 0]) == int(img[1, 2])

    # Calibrated ImagePlus metadata preservation
    cal = Calibration()
    cal.pixel_width = 0.325
    cal.pixel_height = 0.325
    cal.set_unit("um")
    ramp = np.arange(256, dtype=np.uint8)
    imp = ImagePlus(
        "cell",
        ArrayPlanes(img),
        image_type=GRAY16,
        calibration=cal,
        luts=[Lut(np.stack([ramp, ramp, ramp], axis=1), min=0.0, max=200.0)],
    )
    imp.set_prop("Tag", "b40")
    warped_imp = warp_flow_2d(imp, flow_chw, order=1, mode="edge")
    assert isinstance(warped_imp, ImagePlus)
    assert warped_imp.image_type == GRAY16
    assert warped_imp.calibration is not None
    assert warped_imp.calibration is not imp.calibration
    assert warped_imp.calibration.pixel_width == pytest.approx(0.325)
    assert warped_imp.calibration.get_unit() == "\u00b5m"
    assert warped_imp.get_prop("Tag") == "b40"
    np.testing.assert_array_equal(warped_imp.planes.plane(0, 0, 0), w_edge)


def test_flow_kinematics_analytical_invariants():
    """Verify divergence, curl, shear, normal strain, and strain_rate against exact identities."""
    h, w = 48, 48
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    py, px = 0.5, 0.25
    dt = 2.0
    y_phys = yy * py
    x_phys = xx * px

    # 1. Pure uniform expansion: u_y = k * y, u_x = k * x (in physical units per dt)
    k = 1.4
    flow_exp = np.stack((k * y_phys * (dt / py), k * x_phys * (dt / px)), axis=0)
    kin_exp = flow_kinematics(flow_exp, pixel_size=(py, px), dt=dt)
    assert isinstance(kin_exp, FlowKinematics)
    np.testing.assert_allclose(kin_exp.divergence, 2.0 * k, atol=1e-10)
    np.testing.assert_allclose(kin_exp.curl, 0.0, atol=1e-10)
    np.testing.assert_allclose(kin_exp.normal_strain, 0.0, atol=1e-10)
    np.testing.assert_allclose(kin_exp.shear_strain, 0.0, atol=1e-10)
    np.testing.assert_allclose(kin_exp.strain_rate, np.sqrt(2.0) * k, atol=1e-10)

    # 2. Rigid body rotation: v_y = omega * x, v_x = -omega * y -> div == 0, strain_rate == 0
    omega = 0.9
    flow_rot = np.stack((omega * x_phys * (dt / py), -omega * y_phys * (dt / px)), axis=0)
    kin_rot = flow_kinematics(flow_rot, pixel_size=(py, px), dt=dt)
    np.testing.assert_allclose(kin_rot.divergence, 0.0, atol=1e-10)
    np.testing.assert_allclose(kin_rot.curl, 2.0 * omega, atol=1e-10)
    np.testing.assert_allclose(kin_rot.shear_strain, 0.0, atol=1e-10)
    np.testing.assert_allclose(kin_rot.normal_strain, 0.0, atol=1e-10)
    np.testing.assert_allclose(kin_rot.strain_rate, 0.0, atol=1e-10)

    # 3. Pure shear: v_y = gamma * x, v_x = gamma * y -> div == 0, curl == 0, shear_strain == 2*gamma
    gamma = 0.75
    flow_shr = np.stack((gamma * x_phys * (dt / py), gamma * y_phys * (dt / px)), axis=0)
    kin_shr = flow_kinematics(flow_shr, pixel_size=(py, px), dt=dt)
    np.testing.assert_allclose(kin_shr.divergence, 0.0, atol=1e-10)
    np.testing.assert_allclose(kin_shr.curl, 0.0, atol=1e-10)
    np.testing.assert_allclose(kin_shr.normal_strain, 0.0, atol=1e-10)
    np.testing.assert_allclose(kin_shr.shear_strain, 2.0 * gamma, atol=1e-10)
    np.testing.assert_allclose(kin_shr.strain_rate, np.sqrt(2.0) * gamma, atol=1e-10)

    # 4. Speed summary statistics on constant flow
    const_flow = np.stack((np.full((10, 12), 3.0), np.full((10, 12), 4.0)), axis=0)
    kin_const = flow_kinematics(const_flow, pixel_size=2.0, dt=1.0)
    assert kin_const.mean_speed == pytest.approx(10.0)
    assert kin_const.max_speed == pytest.approx(10.0)


def test_register_elastic_stack_ndarray_and_calibrated_imageplus():
    """register_elastic_stack aligns multi-frame stacks in reference and sequential modes."""
    h, w = 80, 80
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    base = _make_textured_field(h, w, seed=101)

    # Create 4-frame drifting + non-rigidly deforming stack
    flows_true = []
    frames = []
    for t in range(4):
        amp = float(t)
        fy = 1.1 * amp + 1.2 * amp * np.sin(2.0 * np.pi * yy / h)
        fx = -1.3 * amp + 1.0 * amp * np.cos(2.0 * np.pi * xx / w)
        f = np.stack((fy, fx), axis=0)
        flows_true.append(f)
        frames.append(warp_flow_2d(base, -f, order=1, mode="edge"))

    stack = np.stack(frames, axis=0).astype(np.float32)

    aligned_ref, est_ref = register_elastic_stack(
        stack, reference_index=0, method="lk", levels=3, mode="reference"
    )
    assert isinstance(aligned_ref, np.ndarray)
    assert aligned_ref.shape == stack.shape
    assert aligned_ref.dtype == np.float32
    assert est_ref.shape == (4, 2, h, w)
    np.testing.assert_array_equal(est_ref[0], 0.0)
    np.testing.assert_array_equal(aligned_ref[0], stack[0])

    interior = (slice(14, 66), slice(14, 66))
    for t in range(1, 4):
        raw_err = float(np.mean(np.abs(stack[t][interior] - stack[0][interior])))
        reg_err = float(np.mean(np.abs(aligned_ref[t][interior] - stack[0][interior])))
        assert reg_err < 0.15 * raw_err

    # Sequential mode with non-zero reference_index
    aligned_seq, est_seq = register_elastic_stack(
        stack, reference_index=1, method="hs", levels=3, alpha=0.6, mode="sequential"
    )
    assert aligned_seq.shape == stack.shape
    assert est_seq.shape == (4, 2, h, w)
    np.testing.assert_array_equal(est_seq[1], 0.0)
    for t in (0, 2, 3):
        raw_err = float(np.mean(np.abs(stack[t][interior] - stack[1][interior])))
        reg_err = float(np.mean(np.abs(aligned_seq[t][interior] - stack[1][interior])))
        assert reg_err < 0.2 * raw_err

    # Calibrated ImagePlus stack preservation
    u16_stack = np.clip(np.rint(np.stack(frames, axis=0) * 100.0), 0, 65535).astype(np.uint16)
    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.frame_interval = 0.25
    cal.set_unit("um")
    imp_stack = ImagePlus("drift", ArrayPlanes(u16_stack), image_type=GRAY16, calibration=cal)
    imp_stack.slice_labels = [f"t{i}" for i in range(4)]

    aligned_imp, imp_flows = register_elastic_stack(
        imp_stack, reference_index=0, method="lk", levels=3, mode="reference"
    )
    assert isinstance(aligned_imp, ImagePlus)
    assert aligned_imp.image_type == GRAY16
    assert aligned_imp.planes.shape == imp_stack.planes.shape
    assert imp_flows.shape == (4, 2, h, w)
    assert aligned_imp.calibration is not None
    assert aligned_imp.calibration is not imp_stack.calibration
    assert aligned_imp.calibration.pixel_width == pytest.approx(0.5)
    assert aligned_imp.calibration.frame_interval == pytest.approx(0.25)
    assert aligned_imp.slice_labels == ["t0", "t1", "t2", "t3"]

    ref_plane = aligned_imp.planes.plane(0, 0, 0).astype(np.float64)
    for t in range(1, 4):
        raw_p = imp_stack.planes.plane(0, t, 0).astype(np.float64)
        reg_p = aligned_imp.planes.plane(0, t, 0).astype(np.float64)
        assert float(np.mean(np.abs(reg_p[interior] - ref_plane[interior]))) < 0.15 * float(
            np.mean(np.abs(raw_p[interior] - ref_plane[interior]))
        )


def test_validation_errors():
    """Invalid parameters, shapes, dtypes, and non-finite inputs raise ValueError."""
    a = np.zeros((16, 16), dtype=np.float64)
    b = np.zeros((16, 17), dtype=np.float64)
    multi_imp = ImagePlus("stack", ArrayPlanes(np.zeros((2, 16, 16), dtype=np.uint8)))

    with pytest.raises(ValueError):
        optical_flow_lk(a, b)
    with pytest.raises(ValueError):
        optical_flow_lk(multi_imp, multi_imp)
    with pytest.raises(ValueError):
        optical_flow_lk(a, a, window_radius=0)
    with pytest.raises(ValueError):
        optical_flow_lk(a, a, sigma=-0.5)
    with pytest.raises(ValueError):
        optical_flow_lk(a, a, tau=-1.0)

    with pytest.raises(ValueError):
        optical_flow_hs(a, a, alpha=0.0)
    with pytest.raises(ValueError):
        optical_flow_hs(a, a, n_iter=0)
    with pytest.raises(ValueError):
        optical_flow_hs(a, a, tol=-1e-4)

    with pytest.raises(ValueError):
        optical_flow_pyramid(a, a, method="bad")
    with pytest.raises(ValueError):
        optical_flow_pyramid(a, a, levels=0)
    with pytest.raises(ValueError):
        optical_flow_pyramid(a, a, warp_iters=0)

    with pytest.raises(ValueError):
        piv_flow(a, a, block_size=1)
    with pytest.raises(ValueError):
        piv_flow(a, a, block_size=8, overlap=8)
    with pytest.raises(ValueError):
        piv_flow(a, a, block_size=32, overlap=8)
    with pytest.raises(ValueError):
        piv_flow(a, a, search_radius=-1)

    good_flow = np.zeros((2, 16, 16), dtype=np.float64)
    bad_flow = np.zeros((2, 16, 16), dtype=np.float64)
    bad_flow[0, 0, 0] = np.nan
    with pytest.raises(ValueError):
        warp_flow_2d(a, good_flow, order=2)
    with pytest.raises(ValueError):
        warp_flow_2d(a, good_flow, mode="invalid")
    with pytest.raises(ValueError):
        warp_flow_2d(a, bad_flow)
    with pytest.raises(ValueError):
        warp_flow_2d(a, np.zeros((3, 16, 16)))

    with pytest.raises(ValueError):
        flow_kinematics(good_flow, pixel_size=0.0)
    with pytest.raises(ValueError):
        flow_kinematics(good_flow, pixel_size=(1.0, 2.0, 3.0))
    with pytest.raises(ValueError):
        flow_kinematics(good_flow, dt=0.0)
    with pytest.raises(ValueError):
        flow_kinematics(bad_flow)

    stack = np.zeros((3, 16, 16), dtype=np.float64)
    with pytest.raises(ValueError):
        register_elastic_stack(stack, reference_index=3)
    with pytest.raises(ValueError):
        register_elastic_stack(stack, reference_index=-1)
    with pytest.raises(ValueError):
        register_elastic_stack(stack, method="bad")
    with pytest.raises(ValueError):
        register_elastic_stack(stack, mode="bad")
    with pytest.raises(ValueError):
        register_elastic_stack(a)
