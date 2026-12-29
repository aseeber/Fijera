"""Wave 4B tests: Retrospective BaSiC illumination correction & 3D astigmatic SMLM."""
from __future__ import annotations

import math

import numpy as np
import pytest

from fijera import api
from pyfiji.ext.deconvolution import BaSiCResult, correct_shading_basic
from pyfiji.ext.smlm import (
    AstigmatismCalibration,
    calibrate_astigmatism,
    emitters_to_results_table,
    localize_emitters_3d,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import GRAY16, GRAY32, ImagePlus

# ---------------------------------------------------------------------------
# 1. Retrospective BaSiC illumination correction (Peng et al. 2017)
# ---------------------------------------------------------------------------


def _synthetic_vignetted_stack(
    *,
    n_frames: int = 24,
    h: int = 64,
    w: int = 64,
    add_darkfield: bool = False,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    yy, xx = np.meshgrid(np.linspace(-1.0, 1.0, h), np.linspace(-1.0, 1.0, w), indexing="ij")
    flat_true = 1.0 - 0.30 * (xx * xx + yy * yy) + 0.12 * xx - 0.08 * yy
    flat_true /= float(np.mean(flat_true))

    if add_darkfield:
        dark_true = 25.0 + 10.0 * (0.5 + 0.5 * yy)
    else:
        dark_true = np.zeros((h, w), dtype=np.float64)

    stack = np.empty((n_frames, h, w), dtype=np.float64)
    for i in range(n_frames):
        # Varying per-frame background level (needed to separate darkfield from flatfield)
        base = 80.0 + (120.0 * i / max(n_frames - 1, 1) if add_darkfield else rng.uniform(-10.0, 10.0))
        sample = np.full((h, w), base, dtype=np.float64)
        # Add sparse bright moving cells/beads that shift across tiles
        for _ in range(4):
            cy = rng.uniform(4.0, h - 5.0)
            cx = rng.uniform(4.0, w - 5.0)
            rad2 = rng.uniform(9.0, 25.0)
            amp = rng.uniform(120.0, 260.0)
            gy, gx = np.ogrid[:h, :w]
            sample += amp * np.exp(-((gy - cy) ** 2 + (gx - cx) ** 2) / rad2)
        stack[i] = sample * flat_true + dark_true + rng.normal(0.0, 1.0, size=(h, w))
    return stack, flat_true, dark_true


def test_basic_recovers_flatfield_with_moving_foreground_cells():
    stack, flat_true, _ = _synthetic_vignetted_stack(n_frames=24, h=64, w=64, add_darkfield=False)
    res = api.correct_shading_basic(stack, working_size=32, max_reweight_iter=10)
    assert isinstance(res, BaSiCResult)
    assert res.flatfield.shape == (64, 64)
    assert res.darkfield.shape == (64, 64)
    assert np.allclose(res.darkfield, 0.0)
    assert math.isclose(float(np.mean(res.flatfield)), 1.0, rel_tol=1e-5)

    rel_rmse = float(np.sqrt(np.mean((res.flatfield - flat_true) ** 2)))
    corr = float(np.corrcoef(res.flatfield.ravel(), flat_true.ravel())[0, 1])
    assert corr > 0.985
    assert rel_rmse < 0.05

    # Corrected background uniformity across center vs corners improves dramatically
    raw_ratio = float(np.median(stack[:, 28:36, 28:36]) / np.median(stack[:, :8, :8]))
    corr_ratio = float(
        np.median(res.corrected[:, 28:36, 28:36]) / np.median(res.corrected[:, :8, :8])
    )
    assert abs(corr_ratio - 1.0) < 0.25 * abs(raw_ratio - 1.0)


def test_basic_recovers_flatfield_and_darkfield():
    stack, flat_true, dark_true = _synthetic_vignetted_stack(
        n_frames=30, h=48, w=48, add_darkfield=True, seed=7
    )
    res = correct_shading_basic(
        stack,
        estimate_darkfield=True,
        working_size=32,
        max_reweight_iter=12,
    )
    flat_corr = float(np.corrcoef(res.flatfield.ravel(), flat_true.ravel())[0, 1])
    assert flat_corr > 0.97
    assert float(np.mean(res.darkfield)) > 10.0
    dark_mae = float(np.mean(np.abs(res.darkfield - dark_true)))
    assert dark_mae < 12.0


def test_basic_image_plus_2d_degenerate_and_validation():
    stack, _, _ = _synthetic_vignetted_stack(n_frames=8, h=32, w=32, seed=11)
    imp = ImagePlus("tiles", stack[None, :, None, :, :].astype(np.float32), image_type=GRAY32)
    imp.calibration = Calibration(pixel_width=0.325, pixel_height=0.325, unit="um")
    res = api.correct_shading_basic(imp, working_size=16)
    assert isinstance(res.corrected, ImagePlus)
    assert res.corrected.calibration.pixel_width == pytest.approx(0.325)
    assert res.corrected.planes.shape == imp.planes.shape

    # 2D single image & constant zero stack
    res_2d = correct_shading_basic(stack[0], working_size=16)
    assert isinstance(res_2d.corrected, np.ndarray) and res_2d.corrected.shape == (32, 32)
    res_zero = correct_shading_basic(np.zeros((4, 16, 16), dtype=np.float64), working_size=16)
    assert np.allclose(res_zero.flatfield, 1.0) and np.allclose(res_zero.corrected, 0.0)

    # Validation guards
    with pytest.raises(ValueError, match="working_size"):
        correct_shading_basic(stack, working_size=2)
    with pytest.raises(ValueError, match="max_reweight_iter"):
        correct_shading_basic(stack, max_reweight_iter=0)
    with pytest.raises(ValueError, match="empty"):
        correct_shading_basic(np.zeros((0, 16, 16), dtype=np.float64))


# ---------------------------------------------------------------------------
# 2. 3D Astigmatic SMLM calibration & localization (Huang et al. 2008)
# ---------------------------------------------------------------------------


def _astig_sigma(z: float, sigma0: float, c: float, d: float, a: float = 0.0, b: float = 0.0) -> float:
    u = (z - c) / d
    return sigma0 * math.sqrt(1.0 + u * u + a * u**3 + b * u**4)


def _render_astig_spot(
    img: np.ndarray,
    x0: float,
    y0: float,
    z: float,
    photons: float,
    x_p: tuple[float, float, float, float, float],
    y_p: tuple[float, float, float, float, float],
) -> None:
    h, w = img.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    sx = _astig_sigma(z, *x_p)
    sy = _astig_sigma(z, *y_p)
    img += (photons / (2.0 * math.pi * sx * sy)) * np.exp(
        -0.5 * (((xx - x0) / sx) ** 2 + ((yy - y0) / sy) ** 2)
    )


def test_calibrate_astigmatism_and_localize_emitters_3d():
    x_true = (1.15, -180.0, 320.0, 0.05, 0.02)
    y_true = (1.18, +180.0, 310.0, -0.04, 0.03)
    z_positions = np.linspace(-400.0, 400.0, 21)

    # Synthesize 3 isolated beads across 21 z-planes
    bead_centers = [(14.2, 13.7), (34.8, 15.3), (24.4, 35.1)]
    rng = np.random.default_rng(123)
    bead_stack = np.full((len(z_positions), 48, 48), 15.0, dtype=np.float64)
    for zi, zv in enumerate(z_positions):
        for bx, by in bead_centers:
            _render_astig_spot(bead_stack[zi], bx, by, float(zv), 8000.0, x_true, y_true)
    bead_stack = np.maximum(bead_stack + rng.normal(0.0, 0.5, size=bead_stack.shape), 0.0)

    cal = api.calibrate_astigmatism(
        bead_stack, z_positions, sigma_psf=1.3, fit_radius=5, z_unit="nm"
    )
    assert isinstance(cal, AstigmatismCalibration)
    assert cal.n_beads == 3
    assert cal.n_planes == 21
    assert cal.rmse_x < 0.05
    assert cal.rmse_y < 0.05
    assert abs(cal.x_params[1] - (-180.0)) < 20.0
    assert abs(cal.y_params[1] - (+180.0)) < 20.0

    # Localize 5 emitters at distinct axial depths across [-300, +300] nm
    test_emitters = [
        (12.3, 12.7, -300.0),
        (36.6, 13.4, -120.0),
        (24.1, 24.8, 0.0),
        (13.5, 36.2, +140.0),
        (35.2, 35.9, +290.0),
    ]
    frame = np.full((48, 48), 12.0, dtype=np.float64)
    for ex, ey, ez in test_emitters:
        _render_astig_spot(frame, ex, ey, ez, 4500.0, x_true, y_true)
    frame = np.maximum(frame + rng.normal(0.0, 0.5, size=frame.shape), 0.0)

    found = api.localize_emitters_3d(
        frame, cal, sigma_psf=1.3, fit_radius=5, pixel_size=100.0
    )
    assert len(found) == len(test_emitters)

    for tx, ty, tz in test_emitters:
        match = min(found, key=lambda em: math.hypot(em.x - tx, em.y - ty))
        assert abs(match.x - tx) < 0.15
        assert abs(match.y - ty) < 0.15
        assert abs(match.z - tz) < 20.0
        assert match.uncertainty_z is not None and 0.0 < match.uncertainty_z < 50.0

    # ResultsTable export includes z & uncertainty_z for 3D emitters
    rt = emitters_to_results_table(found)
    assert rt.size() == len(test_emitters)
    assert "z" in rt.get_headings()
    assert "uncertainty_z" in rt.get_headings()

    # ImagePlus input + max_z_residual filtering
    imp = ImagePlus("smlm3d", frame[None, None, None, :, :].astype(np.uint16), image_type=GRAY16)
    imp.calibration = Calibration(pixel_width=100.0, pixel_height=100.0, unit="nm")
    found_imp = localize_emitters_3d(imp, cal, sigma_psf=1.3, fit_radius=5, max_z_residual=0.3)
    assert len(found_imp) == len(test_emitters)


def test_astigmatism_validation_errors():
    dummy = np.zeros((5, 24, 24), dtype=np.float64)
    with pytest.raises(ValueError, match="length 5"):
        calibrate_astigmatism(dummy, [0.0, 1.0, 2.0])
    with pytest.raises(ValueError, match="At least 5"):
        calibrate_astigmatism(np.zeros((3, 24, 24)), [0.0, 1.0, 2.0])
    with pytest.raises(ValueError, match="positive axial range"):
        calibrate_astigmatism(dummy, [10.0] * 5)
    with pytest.raises(ValueError, match="No calibration beads"):
        calibrate_astigmatism(dummy, np.linspace(-200.0, 200.0, 5))
    with pytest.raises(ValueError, match="AstigmatismCalibration"):
        localize_emitters_3d(np.zeros((24, 24)), "bad_cal")  # type: ignore[arg-type]


def test_basic_darkfield_flag_stays_stable_without_frame_baseline_ramp():
    """`estimate_darkfield=True` must not blow up on constant-exposure, outlier, or small stacks."""
    rng = np.random.default_rng(19)
    h, w = 48, 48
    yy, xx = np.mgrid[:h, :w]
    flat_true = 1.0 - 0.35 * (((yy - h / 2) / (h / 2)) ** 2 + ((xx - w / 2) / (w / 2)) ** 2)
    flat_true /= float(np.mean(flat_true))
    dark_true = 12.0 + 4.0 * (yy / h)

    # Constant-exposure varying foreground scenes
    scenes = []
    for _ in range(15):
        s = np.full((h, w), 100.0)
        for _ in range(6):
            cy, cx = rng.integers(4, h - 4), rng.integers(4, w - 4)
            s += 220.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / 14.0)
        scenes.append(flat_true * s + dark_true + rng.normal(0.0, 2.0, (h, w)))
    res_var = correct_shading_basic(np.stack(scenes), estimate_darkfield=True, working_size=32)
    assert float(np.corrcoef(res_var.flatfield.ravel(), flat_true.ravel())[0, 1]) > 0.95
    assert 0.3 < float(res_var.flatfield.min()) and float(res_var.flatfield.max()) < 2.0

    # Heavy salt-and-pepper outliers
    sp_frames = []
    for _ in range(8):
        img = flat_true * (100.0 + rng.normal(0.0, 2.0, (h, w))) + dark_true
        img[rng.random((h, w)) < 0.03] = 1000.0
        img[rng.random((h, w)) < 0.03] = 0.0
        sp_frames.append(img)
    res_sp = correct_shading_basic(np.stack(sp_frames), estimate_darkfield=True, working_size=32)
    assert float(np.corrcoef(res_sp.flatfield.ravel(), flat_true.ravel())[0, 1]) > 0.95
    assert res_sp.converged

    # Very few frames (n=3)
    small = np.stack([flat_true * (100.0 + rng.normal(0.0, 2.0, (h, w))) + dark_true for _ in range(3)])
    res_sm = correct_shading_basic(small, estimate_darkfield=True, working_size=32)
    assert float(np.corrcoef(res_sm.flatfield.ravel(), flat_true.ravel())[0, 1]) > 0.95

    # Non-finite input must raise ValueError instead of silently returning identity
    bad = small.copy()
    bad[0, 5, 5] = float("nan")
    with pytest.raises(ValueError, match="finite"):
        correct_shading_basic(bad)


def test_smlm_merge_and_drift_correction_preserve_3d_z_and_uncertainty_z():
    """`merge_blinking_emitters` and `correct_smlm_drift` must not drop `z` / `uncertainty_z`."""
    from pyfiji.ext.smlm import Emitter, correct_smlm_drift, merge_blinking_emitters

    em_a = Emitter(
        frame=0, x=10.0, y=20.0, photons=1000.0, background=10.0,
        sigma_x=1.2, sigma_y=1.4, uncertainty_xy=0.05, snr=20.0,
        chi_squared=1.0, detections=1, z=150.0, uncertainty_z=20.0,
    )
    em_b = Emitter(
        frame=1, x=10.1, y=20.0, photons=3000.0, background=10.0,
        sigma_x=1.2, sigma_y=1.4, uncertainty_xy=0.04, snr=30.0,
        chi_squared=1.0, detections=1, z=250.0, uncertainty_z=10.0,
    )
    em_solo = Emitter(
        frame=0, x=40.0, y=40.0, photons=1500.0, background=10.0,
        sigma_x=1.3, sigma_y=1.3, uncertainty_xy=0.05, snr=25.0,
        chi_squared=1.0, detections=1, z=-180.0, uncertainty_z=15.0,
    )

    merged = merge_blinking_emitters([em_a, em_b, em_solo], max_distance=1.0, max_off_frames=1)
    assert len(merged) == 2
    m_pair = min(merged, key=lambda e: abs(e.x - 10.0))
    m_solo = min(merged, key=lambda e: abs(e.x - 40.0))
    # Photon-weighted mean: (1000*150 + 3000*250) / 4000 = 225.0
    assert m_pair.z == pytest.approx(225.0)
    # Inverse-variance combination: 1 / sqrt(1/20^2 + 1/10^2)
    expected_uz = 1.0 / math.sqrt(1.0 / 400.0 + 1.0 / 100.0)
    assert m_pair.uncertainty_z == pytest.approx(expected_uz)
    assert m_solo.z == pytest.approx(-180.0)
    assert m_solo.uncertainty_z == pytest.approx(15.0)

    # Single-frame early return path of correct_smlm_drift
    dc_single, _ = correct_smlm_drift([em_a, em_solo], n_bins=2)
    assert [e.z for e in dc_single] == [pytest.approx(150.0), pytest.approx(-180.0)]
    assert [e.uncertainty_z for e in dc_single] == [pytest.approx(20.0), pytest.approx(15.0)]

    # Multi-frame drift correction path
    multi = [
        Emitter(
            frame=f, x=15.0 + 0.1 * f, y=15.0, photons=2000.0, background=10.0,
            sigma_x=1.2, sigma_y=1.2, uncertainty_xy=0.05, snr=20.0,
            chi_squared=1.0, detections=1, z=-120.0 + 30.0 * f, uncertainty_z=12.5,
        )
        for f in range(6)
    ]
    dc_multi, _ = correct_smlm_drift(multi, n_bins=3, pixel_size_hist=0.5, max_shift=2.0)
    assert [e.z for e in dc_multi] == [pytest.approx(-120.0 + 30.0 * f) for f in range(6)]
    assert all(e.uncertainty_z == pytest.approx(12.5) for e in dc_multi)
