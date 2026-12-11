"""Comprehensive tests for `pyfiji.ext.smlm` (Batch 40 Brief B40-2)."""
from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from pyfiji.ext.smlm import (
    Emitter,
    FRCResult,
    correct_smlm_drift,
    emitters_to_results_table,
    fit_gaussian_emitter_2d,
    fourier_ring_correlation,
    localize_emitters,
    merge_blinking_emitters,
    render_superres,
)
from pyfiji.ij1.image_plus import COLOR_RGB, ArrayPlanes, ImagePlus
from pyfiji.ij1.results_table import ResultsTable


def _render_psf_2d(
    shape: tuple[int, int],
    emitters: list[tuple[float, float, float, float, float]],
    background: float = 0.0,
) -> np.ndarray:
    """Render `(x0, y0, photons, sx, sy)` 2D Gaussian PSFs onto `shape`."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.full(shape, float(background), dtype=np.float64)
    for x0, y0, photons, sx, sy in emitters:
        amp = float(photons) / (2.0 * math.pi * float(sx) * float(sy))
        img += amp * np.exp(
            -0.5 * (((xx - x0) / sx) ** 2 + ((yy - y0) / sy) ** 2)
        )
    return img


def test_display_free_import_without_pyside6():
    """`pyfiji.ext.smlm` must import and execute cleanly with `PySide6` blocked."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import numpy as np; "
        "import pyfiji.ext.smlm as s; "
        "assert not any(m.startswith('PySide6') and sys.modules[m] is not None for m in sys.modules); "
        "yy, xx = np.mgrid[0:9, 0:9]; "
        "p = 10.0 + (1500.0 / (2 * np.pi * 1.3 * 1.3)) * np.exp(-0.5 * (((xx - 4.25)**2 + (yy - 3.75)**2) / 1.69)); "
        "em = s.fit_gaussian_emitter_2d(p); "
        "assert abs(em.x - 4.25) < 0.05 and abs(em.y - 3.75) < 0.05"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_lf_only_line_endings():
    """Both write-set files must use LF-only line endings (zero CRLF bytes)."""
    root = Path(__file__).resolve().parent.parent
    for rel in ("src/pyfiji/ext/smlm.py", "tests/test_smlm_b40.py"):
        raw = (root / rel).read_bytes()
        assert b"\r\n" not in raw, f"CRLF found in {rel}"


@pytest.mark.parametrize("method", ["lsq", "wlsq", "mle", "radial_symmetry"])
def test_fit_gaussian_emitter_2d_subpixel_accuracy(method: str):
    """All four PSF fitting methods achieve < 0.05 px accuracy with gain/offset ADU conversion."""
    true_x, true_y = 4.37, 3.64
    true_photons = 2500.0
    true_bg = 15.0
    true_sigma = 1.35
    gain = 2.5
    offset = 100.0

    phot_patch = _render_psf_2d(
        (9, 9), [(true_x, true_y, true_photons, true_sigma, true_sigma)], background=true_bg
    )
    adu_patch = phot_patch * gain + offset

    em = fit_gaussian_emitter_2d(
        adu_patch,
        initial_sigma=1.3,
        method=method,
        pixel_size=0.1,
        gain=gain,
        offset=offset,
        frame=3,
    )
    assert isinstance(em, Emitter)
    assert em.frame == 3
    assert em.detections == 1
    assert 0.0 <= em.x < 9.0
    assert 0.0 <= em.y < 9.0
    err = math.hypot(em.x - true_x, em.y - true_y)
    assert err < 0.05, f"method={method} error {err:.5f} >= 0.05"
    assert em.photons == pytest.approx(true_photons, rel=0.08)
    assert em.background == pytest.approx(true_bg, abs=2.0)
    assert em.sigma_x == pytest.approx(true_sigma, abs=0.15)
    assert em.sigma_y == pytest.approx(true_sigma, abs=0.15)
    assert em.snr > 5.0
    assert em.uncertainty_xy > 0.0


@pytest.mark.parametrize("method", ["lsq", "wlsq", "mle", "radial_symmetry"])
def test_fit_gaussian_emitter_2d_poisson_noisy_subpixel(method: str):
    """Under Poisson photon shot noise at realistic SMLM SNR, all fitters localize < 0.05 px."""
    rng = np.random.default_rng(42)
    true_x, true_y = 5.28, 4.71
    phot_clean = _render_psf_2d((11, 11), [(true_x, true_y, 4000.0, 1.3, 1.3)], background=10.0)
    phot_noisy = rng.poisson(phot_clean).astype(np.float64)

    em = fit_gaussian_emitter_2d(phot_noisy, initial_sigma=1.3, method=method)
    err = math.hypot(em.x - true_x, em.y - true_y)
    assert err < 0.05, f"Noisy method={method} error {err:.5f} >= 0.05"
    if method != "radial_symmetry":
        assert 0.2 < em.chi_squared < 3.0


def test_crlb_uncertainty_scales_inversely_with_sqrt_n():
    """CRLB `uncertainty_xy` scales as 1 / sqrt(N) at zero background and tracks pixel_size."""
    sig = 1.3
    p_low = _render_psf_2d((9, 9), [(4.2, 4.3, 1000.0, sig, sig)], background=0.0)
    p_high = _render_psf_2d((9, 9), [(4.2, 4.3, 4000.0, sig, sig)], background=0.0)
    p_very_high = _render_psf_2d((9, 9), [(4.2, 4.3, 16000.0, sig, sig)], background=0.0)

    em_1k = fit_gaussian_emitter_2d(p_low, method="mle", pixel_size=1.0)
    em_4k = fit_gaussian_emitter_2d(p_high, method="mle", pixel_size=1.0)
    em_16k = fit_gaussian_emitter_2d(p_very_high, method="mle", pixel_size=1.0)

    assert em_1k.uncertainty_xy / em_4k.uncertainty_xy == pytest.approx(2.0, rel=1e-3)
    assert em_1k.uncertainty_xy / em_16k.uncertainty_xy == pytest.approx(4.0, rel=1e-3)

    em_scaled = fit_gaussian_emitter_2d(p_low, method="mle", pixel_size=0.108)
    assert em_scaled.uncertainty_xy == pytest.approx(0.108 * em_1k.uncertainty_xy, rel=1e-6)


def test_crlb_mle_uses_mortensen_16_over_9_vs_thompson_lsq():
    """`method="mle"` uses Mortensen (2010) `16/9`; `"lsq"` keeps Thompson (2002)."""
    sig = 1.3
    patch = _render_psf_2d((11, 11), [(5.3, 5.4, 20000.0, sig, sig)], background=0.0)

    em_mle = fit_gaussian_emitter_2d(patch, initial_sigma=sig, method="mle")
    em_lsq = fit_gaussian_emitter_2d(patch, initial_sigma=sig, method="lsq")

    assert em_mle.uncertainty_xy > em_lsq.uncertainty_xy

    sa2 = (0.5 * (em_mle.sigma_x + em_mle.sigma_y)) ** 2 + 1.0 / 12.0
    ratio = math.sqrt(((16.0 / 9.0) * sa2) / (sa2 + 1.0 / 12.0))
    assert em_mle.uncertainty_xy / em_lsq.uncertainty_xy == pytest.approx(ratio, rel=1e-6)


def test_degenerate_flat_patch_returns_infinite_uncertainty():
    """A flat patch leaves the 6-parameter fit unidentifiable: uncertainty is infinite."""
    em = fit_gaussian_emitter_2d(np.full((9, 9), 15.0, dtype=np.float64))
    assert math.isinf(em.uncertainty_xy)


def test_localize_emitters_ndarray_2d_3d_and_calibrated_imageplus():
    """`localize_emitters` handles 2D/3D arrays, uncalibrated & calibrated ImagePlus, and RGB."""
    rng = np.random.default_rng(7)
    specs_f0 = [(10.31, 12.74, 2200.0, 1.3, 1.3), (24.82, 18.19, 1800.0, 1.3, 1.3)]
    specs_f1 = [(11.15, 13.40, 2400.0, 1.3, 1.3)]
    specs_f2 = [(20.63, 25.27, 2100.0, 1.3, 1.3)]

    f0 = _render_psf_2d((36, 36), specs_f0, background=12.0) + rng.normal(0.0, 1.2, (36, 36))
    f1 = _render_psf_2d((36, 36), specs_f1, background=12.0) + rng.normal(0.0, 1.2, (36, 36))
    f2 = _render_psf_2d((36, 36), specs_f2, background=12.0) + rng.normal(0.0, 1.2, (36, 36))

    # 2D ndarray
    ems_2d = localize_emitters(f0, sigma_psf=1.3, method="lsq")
    assert len(ems_2d) == 2
    for tx, ty, *_ in specs_f0:
        nearest = min(ems_2d, key=lambda e: math.hypot(e.x - tx, e.y - ty))
        assert math.hypot(nearest.x - tx, nearest.y - ty) < 0.05
        assert nearest.frame == 0

    # 3D (T, H, W) ndarray
    stack = np.stack([f0, f1, f2], axis=0)
    ems_3d = localize_emitters(stack, sigma_psf=1.3, method="wlsq")
    assert len(ems_3d) == 4
    assert [e.frame for e in ems_3d] == [0, 0, 1, 2]

    # Calibrated ImagePlus auto-reads pixel_width when pixel_size is None
    imp_uncal = ImagePlus("uncal", ArrayPlanes(stack[:, None, None, :, :].astype(np.float32)))
    ems_uncal = localize_emitters(imp_uncal, sigma_psf=1.3, method="lsq")
    assert len(ems_uncal) == 4

    imp_cal = ImagePlus("cal", ArrayPlanes(stack[:, None, None, :, :].astype(np.float32)))
    imp_cal.calibration.pixel_width = 0.1
    imp_cal.calibration.pixel_height = 0.1
    imp_cal.calibration.set_unit("um")
    ems_cal = localize_emitters(imp_cal, sigma_psf=1.3, method="lsq")
    assert len(ems_cal) == 4
    for eu, ec in zip(ems_uncal, ems_cal, strict=False):
        assert ec.x == pytest.approx(eu.x, abs=1e-5)
        assert ec.y == pytest.approx(eu.y, abs=1e-5)
        assert ec.uncertainty_xy == pytest.approx(0.1 * eu.uncertainty_xy, rel=1e-4)

    # COLOR_RGB ImagePlus
    gray = np.clip(f0, 0, 255).astype(np.uint8)
    packed = (
        (np.uint32(0xFF) << 24)
        | (gray.astype(np.uint32) << 16)
        | (gray.astype(np.uint32) << 8)
        | gray.astype(np.uint32)
    )
    imp_rgb = ImagePlus("rgb", ArrayPlanes(packed), image_type=COLOR_RGB)
    ems_rgb = localize_emitters(imp_rgb, sigma_psf=1.3)
    assert len(ems_rgb) == 2


def test_merge_blinking_emitters_with_dark_gap_frames():
    """Blinking detections within `max_distance` and `max_off_frames` merge cleanly."""
    e0 = Emitter(0, 10.0, 20.0, 1000.0, 10.0, 1.3, 1.3, 0.04, 20.0, 1.0, 1)
    # Dark in frame 1 (dt = 2 <= 1 + 1), returns in frame 2 with 3000 photons
    e2 = Emitter(2, 10.4, 20.4, 3000.0, 10.0, 1.3, 1.3, 0.04, 20.0, 1.0, 1)
    # Gap of 2 off frames (dt = 3 > 2): should NOT merge with e0/e2
    e5 = Emitter(5, 10.2, 20.2, 1500.0, 10.0, 1.3, 1.3, 0.03, 25.0, 1.0, 1)
    # Simultaneous distinct emitter in frame 0 nearby (dt = 0): must stay separate
    e0_other = Emitter(0, 10.85, 20.0, 800.0, 10.0, 1.3, 1.3, 0.05, 15.0, 1.0, 1)
    # Far emitter in frame 1 (> max_distance): stays separate
    e1_far = Emitter(1, 15.0, 25.0, 900.0, 10.0, 1.3, 1.3, 0.04, 18.0, 1.0, 1)

    merged = merge_blinking_emitters(
        [e0, e2, e5, e0_other, e1_far], max_distance=1.0, max_off_frames=1
    )
    assert len(merged) == 4

    blink = next(e for e in merged if e.detections == 2)
    assert blink.frame == 0
    assert blink.photons == pytest.approx(4000.0)
    # Photon-weighted centroid: (1000*10.0 + 3000*10.4)/4000 = 10.3
    assert blink.x == pytest.approx(10.3, abs=1e-6)
    assert blink.y == pytest.approx(20.3, abs=1e-6)
    # Combined CRLB of two 0.04 uncertainties = 0.04 / sqrt(2)
    assert blink.uncertainty_xy == pytest.approx(0.04 / math.sqrt(2.0), rel=1e-6)

    assert merge_blinking_emitters([]) == []


def test_correct_smlm_drift_linear_and_curved():
    """RCC recovers synthetic linear and curved drift across frames."""
    rng = np.random.default_rng(123)
    # Anchor fiducial/structure points across 50 frames
    n_frames = 50
    base_pts = [
        (8.0 + 0.5 * k, 8.0 + 0.3 * k) for k in range(25)
    ] + [
        (30.0 - 0.3 * k, 12.0 + 0.6 * k) for k in range(25)
    ] + [
        (18.0 + 0.4 * k, 32.0 - 0.2 * k) for k in range(25)
    ]

    # Case 1: Linear drift
    vx, vy = 0.06, -0.04
    linear_ems: list[Emitter] = []
    for f in range(n_frames):
        dx_true = vx * f
        dy_true = vy * f
        for bx, by in base_pts:
            jx = float(rng.normal(0.0, 0.03))
            jy = float(rng.normal(0.0, 0.03))
            linear_ems.append(
                Emitter(f, bx + dx_true + jx, by + dy_true + jy, 1500.0, 10.0, 1.3, 1.3, 0.03, 20.0)
            )

    corr_lin, drift_lin = correct_smlm_drift(
        linear_ems, n_bins=5, pixel_size_hist=0.2, max_shift=8.0
    )
    assert drift_lin.shape == (n_frames, 2)
    assert len(corr_lin) == len(linear_ems)
    true_lin = np.column_stack([vx * np.arange(n_frames), vy * np.arange(n_frames)])
    max_err_lin = float(np.max(np.hypot(drift_lin[:, 0] - true_lin[:, 0], drift_lin[:, 1] - true_lin[:, 1])))
    assert max_err_lin < 0.25, f"Linear drift max error {max_err_lin:.4f} >= 0.25"

    # Case 2: Curved (sinusoidal + quadratic) drift
    curved_ems: list[Emitter] = []
    frames_arr = np.arange(n_frames, dtype=np.float64)
    true_cx = 1.8 * np.sin(0.5 * math.pi * frames_arr / (n_frames - 1))
    true_cy = -1.4 * (frames_arr / (n_frames - 1)) ** 2
    for f in range(n_frames):
        for bx, by in base_pts:
            jx = float(rng.normal(0.0, 0.03))
            jy = float(rng.normal(0.0, 0.03))
            curved_ems.append(
                Emitter(f, bx + true_cx[f] + jx, by + true_cy[f] + jy, 1500.0, 10.0, 1.3, 1.3, 0.03, 20.0)
            )

    _corr_curv, drift_curv = correct_smlm_drift(
        curved_ems, n_bins=6, pixel_size_hist=0.2, max_shift=8.0
    )
    assert drift_curv.shape == (n_frames, 2)
    rms_err_curv = float(
        np.sqrt(np.mean((drift_curv[:, 0] - true_cx) ** 2 + (drift_curv[:, 1] - true_cy) ** 2))
    )
    assert rms_err_curv < 0.20, f"Curved drift RMS error {rms_err_curv:.4f} >= 0.20"

    # Single-frame edge case
    single_corr, single_drift = correct_smlm_drift(linear_ems[:10])
    assert len(single_corr) == 10
    assert single_drift.shape == (1, 2)
    assert np.allclose(single_drift, 0.0)


def test_render_superres_histogram_and_gaussian():
    """`render_superres` produces `float32` outputs in both `histogram` and `gaussian` modes."""
    ems = [
        Emitter(0, 2.05, 3.05, 1000.0, 5.0, 1.3, 1.3, 0.15, 20.0),
        Emitter(1, 2.05, 3.05, 1000.0, 5.0, 1.3, 1.3, 0.15, 20.0),
        Emitter(2, 5.50, 6.20, 1500.0, 5.0, 1.3, 1.3, 0.10, 25.0),
    ]

    hist = render_superres(ems, shape=(80, 80), pixel_size=0.1, mode="histogram")
    assert hist.dtype == np.float32
    assert hist.shape == (80, 80)
    assert float(np.sum(hist)) == pytest.approx(3.0)
    assert float(hist[30, 20]) == pytest.approx(2.0)
    assert float(hist[62, 55]) == pytest.approx(1.0)

    gauss = render_superres(ems, shape=(80, 80), pixel_size=0.1, mode="gaussian", fixed_sigma=0.2)
    assert gauss.dtype == np.float32
    assert gauss.shape == (80, 80)
    assert float(np.sum(gauss)) == pytest.approx(3.0, rel=1e-2)
    # Peak near (20.5, 30.5) should exceed peak near (55.0, 62.0) due to 2 vs 1 emitters
    assert float(gauss[30, 20]) > float(gauss[62, 55])

    # Auto-shape gaussian rendering preserves interior normalization without edge boost
    gauss_auto_shape = render_superres(ems, pixel_size=0.1, mode="gaussian", fixed_sigma=0.2)
    assert gauss_auto_shape.dtype == np.float32
    assert gauss_auto_shape.ndim == 2
    assert float(gauss_auto_shape[30, 20]) > float(gauss_auto_shape[62, 55])

    # Auto uncertainty mode
    gauss_auto = render_superres(ems, shape=(80, 80), pixel_size=0.1, mode="gaussian")
    assert gauss_auto.dtype == np.float32
    assert float(np.sum(gauss_auto)) == pytest.approx(3.0, rel=1e-2)


def test_fourier_ring_correlation_fine_vs_coarse_and_arrays():
    """FRC reports sharper (smaller) resolution for fine structure than coarse structure."""
    rng = np.random.default_rng(99)
    n_pts = 3000

    # Fine structure: narrow filament with tiny 0.06 px localization spread
    fine_ems: list[Emitter] = []
    for i in range(n_pts):
        t = rng.uniform(2.0, 18.0)
        line_offset = 0.0 if i % 2 == 0 else 0.5
        x = t + float(rng.normal(0.0, 0.05))
        y = 10.0 + line_offset + float(rng.normal(0.0, 0.05))
        fine_ems.append(Emitter(i % 20, x, y, 2000.0, 10.0, 1.3, 1.3, 0.05, 25.0))

    # Coarse structure: broad blurred band with 0.6 px spread
    coarse_ems: list[Emitter] = []
    for i in range(n_pts):
        t = rng.uniform(2.0, 18.0)
        x = t + float(rng.normal(0.0, 0.6))
        y = 10.0 + float(rng.normal(0.0, 0.6))
        coarse_ems.append(Emitter(i % 20, x, y, 500.0, 10.0, 1.3, 1.3, 0.3, 8.0))

    frc_fine = fourier_ring_correlation(fine_ems, pixel_size=0.1, shape=(200, 200), seed=0)
    frc_coarse = fourier_ring_correlation(coarse_ems, pixel_size=0.1, shape=(200, 200), seed=0)

    assert isinstance(frc_fine, FRCResult)
    assert frc_fine.threshold == pytest.approx(1.0 / 7.0)
    assert frc_fine.nyquist_resolution == pytest.approx(0.2)
    assert frc_fine.frequencies.shape == frc_fine.frc_curve.shape == frc_fine.smoothed_frc.shape
    assert np.all(np.diff(frc_fine.frequencies) > 0.0)
    assert frc_fine.resolution >= frc_fine.nyquist_resolution
    assert frc_coarse.resolution > frc_fine.resolution

    # Direct 2D half-image array input (identical -> Nyquist-limited)
    img_a = render_superres(fine_ems[:1500], shape=(128, 128), pixel_size=0.1, mode="gaussian")
    frc_ident = fourier_ring_correlation(img_a, img_a, pixel_size=0.1, threshold=0.5)
    assert frc_ident.threshold == pytest.approx(0.5)
    assert frc_ident.resolution == pytest.approx(0.2)


def test_emitters_to_results_table():
    """`emitters_to_results_table` populates an ImageJ `ResultsTable` with all fields."""
    ems = [
        Emitter(0, 12.34, 56.78, 2100.0, 11.5, 1.32, 1.29, 0.035, 22.0, 0.98, 1),
        Emitter(3, 21.05, 14.90, 4200.0, 9.0, 1.30, 1.31, 0.021, 35.0, 1.04, 3),
    ]
    rt = emitters_to_results_table(ems)
    assert isinstance(rt, ResultsTable)
    assert rt.counter == 2
    assert rt.get_value("frame", 0) == pytest.approx(0.0)
    assert rt.get_value("x", 0) == pytest.approx(12.34)
    assert rt.get_value("y", 1) == pytest.approx(14.90)
    assert rt.get_value("photons", 1) == pytest.approx(4200.0)
    assert rt.get_value("uncertainty_xy", 0) == pytest.approx(0.035)
    assert rt.get_value("detections", 1) == pytest.approx(3.0)

    rt_empty = emitters_to_results_table([])
    assert rt_empty.counter == 0


def test_validation_errors():
    """Invalid parameters and inputs raise clear `ValueError`s."""
    valid_patch = _render_psf_2d((7, 7), [(3.0, 3.0, 1000.0, 1.3, 1.3)], background=5.0)
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(np.zeros((2, 5)))
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(valid_patch, method="invalid_method")
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(valid_patch, initial_sigma=-1.0)
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(valid_patch, gain=0.0)
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(valid_patch, pixel_size=-0.5)
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(valid_patch, max_iter=0)
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(valid_patch, frame=-1)
    with pytest.raises(ValueError):
        fit_gaussian_emitter_2d(np.full((7, 7), np.nan))

    with pytest.raises(ValueError):
        localize_emitters(np.zeros((2, 3, 4, 5)))
    with pytest.raises(ValueError):
        localize_emitters(valid_patch, fit_radius=0)
    with pytest.raises(ValueError):
        localize_emitters(valid_patch, threshold=-1.0)

    with pytest.raises(ValueError):
        merge_blinking_emitters([], max_distance=-0.5)
    with pytest.raises(ValueError):
        merge_blinking_emitters([], max_off_frames=-1)

    with pytest.raises(ValueError):
        correct_smlm_drift([], n_bins=1)
    with pytest.raises(ValueError):
        correct_smlm_drift([], pixel_size_hist=0.0)
    with pytest.raises(ValueError):
        correct_smlm_drift([], max_shift=-1.0)

    with pytest.raises(ValueError):
        render_superres([], mode="bad_mode")
    with pytest.raises(ValueError):
        render_superres([])
    with pytest.raises(ValueError):
        render_superres([], shape=(0, 10))

    with pytest.raises(ValueError):
        fourier_ring_correlation(np.zeros((16, 16)))
    with pytest.raises(ValueError):
        fourier_ring_correlation(np.zeros((16, 16)), np.zeros((16, 12)))
    with pytest.raises(ValueError):
        fourier_ring_correlation(np.zeros((16, 16)), np.zeros((16, 16)), threshold=1.5)
    with pytest.raises(ValueError):
        fourier_ring_correlation([Emitter(0, 1.0, 1.0, 100.0, 1.0, 1.3, 1.3, 0.1, 10.0)])
