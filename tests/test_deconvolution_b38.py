"""Comprehensive tests for `pyfiji.ext.deconvolution` (B38-3)."""
from __future__ import annotations

import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import deconvolution
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut


def _fwhm_1d(profile: np.ndarray) -> float:
    """Measure full width at half maximum along a 1D non-negative profile with linear subpixel crossing."""
    peak_idx = int(np.argmax(profile))
    half = 0.5 * float(profile[peak_idx])
    left = float(peak_idx)
    for i in range(peak_idx, 0, -1):
        if profile[i - 1] <= half <= profile[i]:
            denom = float(profile[i] - profile[i - 1])
            frac = (half - float(profile[i - 1])) / denom if denom > 0.0 else 0.0
            left = float(i - 1) + frac
            break
    right = float(peak_idx)
    for i in range(peak_idx, len(profile) - 1):
        if profile[i] >= half >= profile[i + 1]:
            denom = float(profile[i] - profile[i + 1])
            frac = (float(profile[i]) - half) / denom if denom > 0.0 else 0.0
            right = float(i) + frac
            break
    return right - left


def test_display_free_import_no_pyside6_subprocess():
    """Importing `pyfiji.ext.deconvolution` in a fresh process must not import PySide6."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "import pyfiji.ext.deconvolution as d; "
        "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'; "
        "assert hasattr(d, 'deconvolve_rl')"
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


def test_gaussian_psf_2d_and_3d_properties():
    """gaussian_psf returns float64, sum=1, symmetric, center-peaked, and supports anisotropic sigma."""
    psf2 = deconvolution.gaussian_psf((21, 21), sigma=2.0)
    assert psf2.dtype == np.float64
    assert psf2.shape == (21, 21)
    assert np.sum(psf2) == pytest.approx(1.0, abs=1e-12)
    assert np.allclose(psf2, psf2[::-1, ::-1], atol=1e-15)
    assert np.allclose(psf2, psf2.T, atol=1e-15)
    assert np.unravel_index(int(np.argmax(psf2)), psf2.shape) == (10, 10)

    # Even shape remains symmetric and center-peaked
    psf_even = deconvolution.gaussian_psf((16, 16), sigma=1.8)
    assert np.sum(psf_even) == pytest.approx(1.0, abs=1e-12)
    assert np.allclose(psf_even, psf_even[::-1, ::-1], atol=1e-15)
    assert psf_even[8, 8] == pytest.approx(float(np.max(psf_even)))

    # Anisotropic 3D PSF
    psf3 = deconvolution.gaussian_psf((15, 21, 21), sigma=(1.2, 2.5, 3.5))
    assert psf3.dtype == np.float64
    assert psf3.shape == (15, 21, 21)
    assert np.sum(psf3) == pytest.approx(1.0, abs=1e-12)
    assert np.allclose(psf3, psf3[::-1, ::-1, ::-1], atol=1e-15)
    assert np.unravel_index(int(np.argmax(psf3)), psf3.shape) == (7, 10, 10)
    # Wider sigma along X than Y than Z
    assert _fwhm_1d(psf3[7, 10, :]) > _fwhm_1d(psf3[7, :, 10]) > _fwhm_1d(psf3[:, 10, 10])

    with pytest.raises(ValueError):
        deconvolution.gaussian_psf((15,), sigma=1.0)
    with pytest.raises(ValueError):
        deconvolution.gaussian_psf((15, 15), sigma=(1.0, 1.0, 1.0))
    with pytest.raises(ValueError):
        deconvolution.gaussian_psf((15, 15), sigma=-1.0)


def test_airy_psf_2d_ring_radius_and_3d_defocus():
    """airy_psf matches 0.61 * lambda / NA first dark ring and produces symmetric 3D defocus."""
    # Fine lateral sampling (5 nm/px) to locate first dark ring precisely
    for wavelength_nm, na in ((520.0, 1.4), (640.0, 1.2)):
        pixel_size_nm = 5.0
        psf = deconvolution.airy_psf(
            (161, 161),
            wavelength_nm=wavelength_nm,
            na=na,
            pixel_size_nm=pixel_size_nm,
        )
        assert psf.dtype == np.float64
        assert np.sum(psf) == pytest.approx(1.0, abs=1e-12)
        assert np.allclose(psf, psf[::-1, ::-1], atol=1e-15)
        assert np.allclose(psf, psf.T, atol=1e-15)
        assert np.unravel_index(int(np.argmax(psf)), psf.shape) == (80, 80)

        # Radial slice along +x from center (80, 80)
        radial = psf[80, 80:]
        # First local minimum is the first dark ring
        min_idx = 1 + int(np.argmin(radial[1:80]))
        measured_r1_nm = min_idx * pixel_size_nm
        expected_r1_nm = 0.61 * wavelength_nm / na
        assert measured_r1_nm == pytest.approx(expected_r1_nm, abs=pixel_size_nm)
        assert radial[min_idx] < 1e-4 * radial[0]

    # 3D axially defocused PSF
    psf3 = deconvolution.airy_psf(
        (15, 31, 31),
        wavelength_nm=520.0,
        na=1.4,
        pixel_size_nm=65.0,
        z_step_nm=150.0,
        ri=1.515,
    )
    assert psf3.dtype == np.float64
    assert np.sum(psf3) == pytest.approx(1.0, abs=1e-12)
    assert np.all(psf3 >= 0.0)
    assert np.allclose(psf3, psf3[::-1, :, :], atol=1e-14)
    assert np.allclose(psf3, psf3[:, ::-1, ::-1], atol=1e-14)
    assert np.unravel_index(int(np.argmax(psf3)), psf3.shape) == (7, 15, 15)
    # In-focus central slice matches 2D Airy PSF up to normalization
    psf2_mid = deconvolution.airy_psf((31, 31), wavelength_nm=520.0, na=1.4, pixel_size_nm=65.0)
    assert np.allclose(psf3[7] / np.sum(psf3[7]), psf2_mid, atol=1e-12)
    # Defocused plane has lower peak intensity than focal plane
    assert float(np.max(psf3[0])) < float(np.max(psf3[7]))


def test_convolve_fft_2d_and_3d_boundaries():
    """convolve_fft preserves constants, places impulse accurately, and handles boundaries."""
    psf2 = deconvolution.gaussian_psf((11, 11), sigma=1.6)
    const2 = np.full((32, 32), 7.5, dtype=np.float64)
    for b in ("reflect", "edge", "wrap"):
        out = deconvolution.convolve_fft(const2, psf2, boundary=b)
        assert out.shape == const2.shape
        assert np.allclose(out, 7.5, atol=1e-10)

    impulse = np.zeros((33, 33), dtype=np.float64)
    impulse[16, 16] = 1.0
    conv_imp = deconvolution.convolve_fft(impulse, psf2, boundary="reflect")
    assert np.unravel_index(int(np.argmax(conv_imp)), conv_imp.shape) == (16, 16)
    assert np.allclose(conv_imp[11:22, 11:22], psf2, atol=1e-12)

    # 3D impulse & constant
    psf3 = deconvolution.gaussian_psf((7, 9, 9), sigma=(1.0, 1.4, 1.4))
    imp3 = np.zeros((15, 21, 21), dtype=np.float64)
    imp3[7, 10, 10] = 100.0
    conv3 = deconvolution.convolve_fft(imp3, psf3, boundary="edge")
    assert np.sum(conv3) == pytest.approx(100.0, rel=1e-6)
    assert np.allclose(conv3[4:11, 6:15, 6:15], 100.0 * psf3, atol=1e-10)


def test_deconvolve_rl_2d_sharpening_flux_doublet_and_regularization():
    """2D RL deconvolution reduces MSE/FWHM, preserves flux, resolves doublets, and dampens noise."""
    yy, xx = np.mgrid[0:64, 0:64].astype(np.float64)
    psf = deconvolution.gaussian_psf((15, 15), sigma=2.2)

    # Single small bead + close doublet
    bead = 500.0 * np.exp(-((yy - 18.0) ** 2 + (xx - 20.0) ** 2) / (2.0 * 1.0 ** 2))
    doublet = (
        500.0 * np.exp(-((yy - 44.0) ** 2 + (xx - 30.0) ** 2) / (2.0 * 1.0 ** 2))
        + 500.0 * np.exp(-((yy - 44.0) ** 2 + (xx - 36.0) ** 2) / (2.0 * 1.0 ** 2))
    )
    truth = bead + doublet
    blurred = deconvolution.convolve_fft(truth, psf, boundary="reflect")

    deconv = deconvolution.deconvolve_rl(blurred, psf, iterations=25, boundary="reflect")
    assert np.all(deconv >= 0.0)

    mse_blur = float(np.mean((blurred - truth) ** 2))
    mse_deconv = float(np.mean((deconv - truth) ** 2))
    assert mse_deconv < 0.25 * mse_blur

    # Total flux preserved on interior objects
    assert float(np.sum(deconv)) == pytest.approx(float(np.sum(blurred)), rel=1e-3)

    # FWHM of isolated bead shrinks
    fwhm_blur = _fwhm_1d(blurred[18, 10:31])
    fwhm_deconv = _fwhm_1d(deconv[18, 10:31])
    assert fwhm_deconv < 0.7 * fwhm_blur

    # Valley between doublet peaks (x=30 and x=36, valley at x=33) deepens
    blur_line = blurred[44, 26:41]
    dec_line = deconv[44, 26:41]
    blur_valley_ratio = float(blur_line[7]) / float(max(blur_line[4], blur_line[10]))
    dec_valley_ratio = float(dec_line[7]) / float(max(dec_line[4], dec_line[10]))
    assert dec_valley_ratio < 0.5 * blur_valley_ratio

    # TV regularization & damping suppress noise amplification in noisy images
    rng = np.random.default_rng(42)
    noisy = np.maximum(blurred + rng.normal(0.0, 6.0, size=blurred.shape), 0.0)
    rl_unreg = deconvolution.deconvolve_rl(noisy, psf, iterations=35)
    rl_tv = deconvolution.deconvolve_rl(noisy, psf, iterations=35, tv_weight=0.05)
    rl_damp = deconvolution.deconvolve_rl(noisy, psf, iterations=35, damping=18.0)

    # Background patch far from objects
    bg_slice = (slice(0, 10), slice(45, 64))
    assert float(np.std(rl_tv[bg_slice])) < float(np.std(rl_unreg[bg_slice]))
    assert float(np.std(rl_damp[bg_slice])) < float(np.std(rl_unreg[bg_slice]))


def test_deconvolve_rl_and_wiener_3d_sharpening():
    """3D RL and Wiener deconvolution sharpen 3D beads and close Z/X doublets cleanly."""
    zz, yy, xx = np.mgrid[0:24, 0:32, 0:32].astype(np.float64)
    psf3 = deconvolution.gaussian_psf((9, 11, 11), sigma=(1.4, 1.8, 1.8))

    p1 = 400.0 * np.exp(-((zz - 12.0) ** 2 + (yy - 16.0) ** 2 + (xx - 13.0) ** 2) / (2.0 * 0.8 ** 2))
    p2 = 400.0 * np.exp(-((zz - 12.0) ** 2 + (yy - 16.0) ** 2 + (xx - 18.0) ** 2) / (2.0 * 0.8 ** 2))
    truth = p1 + p2
    blurred = deconvolution.convolve_fft(truth, psf3, boundary="reflect")

    mse_blur = float(np.mean((blurred - truth) ** 2))

    rl3 = deconvolution.deconvolve_rl(blurred, psf3, iterations=20, boundary="reflect")
    assert rl3.shape == truth.shape
    assert float(np.mean((rl3 - truth) ** 2)) < 0.3 * mse_blur
    assert float(np.sum(rl3)) == pytest.approx(float(np.sum(blurred)), rel=1e-2)
    assert _fwhm_1d(rl3[:, 16, 13]) < _fwhm_1d(blurred[:, 16, 13])

    wiener3 = deconvolution.deconvolve_wiener(blurred, psf3, balance=0.0002, boundary="reflect")
    assert wiener3.shape == truth.shape
    assert float(np.mean((wiener3 - truth) ** 2)) < 0.4 * mse_blur
    assert _fwhm_1d(wiener3[:, 16, 13]) < _fwhm_1d(blurred[:, 16, 13])

    # 2D Wiener sharpening & boundary modes
    psf2 = deconvolution.gaussian_psf((13, 13), sigma=2.0)
    truth2 = truth[12]
    blurred2 = deconvolution.convolve_fft(truth2, psf2, boundary="reflect")
    for b in ("reflect", "edge", "wrap"):
        w2 = deconvolution.deconvolve_wiener(blurred2, psf2, balance=0.0001, boundary=b)
        assert float(np.mean((w2 - truth2) ** 2)) < 0.4 * float(np.mean((blurred2 - truth2) ** 2))
        assert _fwhm_1d(w2[16, 8:20]) < _fwhm_1d(blurred2[16, 8:20])


def test_estimate_shading_and_shading_correction_vignetted_stack():
    """estimate_shading + shading_correction reduces spatial CV while preserving global mean."""
    h, w = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    yn = (yy - 31.5) / 32.0
    xn = (xx - 31.5) / 32.0
    true_vig = 1.25 - 0.55 * (xn ** 2 + yn ** 2) + 0.1 * xn - 0.08 * yn
    true_vig /= float(np.mean(true_vig))

    dark_true = 50.0
    rng = np.random.default_rng(7)
    n_frames = 12
    stack = np.empty((n_frames, h, w), dtype=np.float64)
    for i in range(n_frames):
        base = np.full((h, w), 1000.0, dtype=np.float64)
        # Add sparse moving bright cell in each frame to test robustness
        cy, cx = rng.uniform(10, 54), rng.uniform(10, 54)
        base += 600.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 3.0 ** 2))
        stack[i] = base * true_vig + dark_true + rng.normal(0.0, 4.0, size=(h, w))

    # Polynomial Vandermonde mode
    ff_poly, df_poly = deconvolution.estimate_shading(
        stack, poly_order=2, darkfield=dark_true
    )
    assert ff_poly.shape == (h, w)
    assert float(np.mean(ff_poly)) == pytest.approx(1.0, abs=1e-12)
    assert np.allclose(df_poly, dark_true)
    assert np.corrcoef(ff_poly.ravel(), true_vig.ravel())[0, 1] > 0.99

    # Test correction on pure flat vignetted stack for CV check
    flat_stack = 1000.0 * true_vig[None, :, :] + dark_true + rng.normal(0.0, 4.0, size=(6, h, w))
    cv_before = float(np.std(flat_stack - dark_true) / np.mean(flat_stack - dark_true))
    corrected = deconvolution.shading_correction(
        flat_stack, flatfield=ff_poly, darkfield=df_poly, preserve_mean=True
    )
    cv_after = float(np.std(corrected) / np.mean(corrected))
    assert cv_after < 0.15 * cv_before
    assert float(np.mean(corrected)) == pytest.approx(float(np.mean(flat_stack - dark_true)), rel=1e-6)

    # Zero-darkfield direct shading_correction preserves global mean & drops CV
    vignetted_zero_df = 800.0 * true_vig[None, :, :] + rng.normal(0.0, 3.0, size=(6, h, w))
    cv0_before = float(np.std(vignetted_zero_df) / np.mean(vignetted_zero_df))
    corr0 = deconvolution.shading_correction(vignetted_zero_df, poly_order=2, preserve_mean=True)
    cv0_after = float(np.std(corr0) / np.mean(corr0))
    assert cv0_after < 0.1 * cv0_before
    assert float(np.mean(corr0)) == pytest.approx(float(np.mean(vignetted_zero_df)), rel=1e-6)

    # Multi-frame percentile smoothing mode rejects bright spots
    ff_pct, _ = deconvolution.estimate_shading(stack, darkfield=dark_true, percentile=20)
    assert float(np.mean(ff_pct)) == pytest.approx(1.0, abs=1e-12)
    assert np.corrcoef(ff_pct.ravel(), true_vig.ravel())[0, 1] > 0.96


def test_image_plus_2d_3d_and_rgb_calibration_preservation():
    """ImagePlus wrappers preserve calibration, units, LUTs, and properties across 2D, 3D, and RGB."""
    cal = Calibration()
    cal.pixel_width = 0.065
    cal.pixel_height = 0.065
    cal.pixel_depth = 0.2
    cal.frame_interval = 1.5
    cal.set_unit("um")
    cal.set_z_unit("um")
    cal.set_time_unit("sec")

    lut_g = Lut(
        np.stack([np.zeros(256, np.uint8), np.arange(256, dtype=np.uint8), np.zeros(256, np.uint8)], axis=1),
        min=0.0,
        max=5000.0,
    )

    # 2D ImagePlus with 2D PSF
    yy, xx = np.mgrid[0:48, 0:48].astype(np.float64)
    psf2 = deconvolution.gaussian_psf((11, 11), sigma=1.8)
    truth2 = 3000.0 * np.exp(-((yy - 24.0) ** 2 + (xx - 24.0) ** 2) / (2.0 * 1.0 ** 2))
    blurred2 = deconvolution.convolve_fft(truth2, psf2).astype(np.float32)

    imp2 = ImagePlus("bead2d", ArrayPlanes(blurred2), image_type=GRAY32, luts=[lut_g], calibration=cal)
    imp2.set_prop("Microscope", "SpinningDisk")
    imp2.set_property("Info", "Channel=GFP")

    rl2_imp = deconvolution.deconvolve_rl(imp2, psf2, iterations=20)
    w2_imp = deconvolution.deconvolve_wiener(imp2, psf2, balance=0.005)
    for out_imp in (rl2_imp, w2_imp):
        assert isinstance(out_imp, ImagePlus)
        assert out_imp.image_type == GRAY32
        assert out_imp.planes.shape == imp2.planes.shape
        assert out_imp.calibration.pixel_width == pytest.approx(0.065)
        assert out_imp.calibration.pixel_depth == pytest.approx(0.2)
        assert out_imp.calibration.unit == "µm"
        assert out_imp.calibration.z_unit == "µm"
        assert out_imp.calibration.time_unit == "sec"
        assert out_imp.get_prop("Microscope") == "SpinningDisk"
        assert out_imp.get_property("Info") == "Channel=GFP"
        assert np.array_equal(out_imp.luts[0].palette, lut_g.palette)
        assert float(np.max(out_imp.planes.plane(0, 0, 0))) > float(np.max(blurred2))

    # 3D Z-stack ImagePlus (GRAY16) with 3D PSF + shading correction
    zz, yy3, xx3 = np.mgrid[0:16, 0:32, 0:32].astype(np.float64)
    psf3 = deconvolution.gaussian_psf((7, 9, 9), sigma=(1.2, 1.5, 1.5))
    truth3 = 8000.0 * np.exp(-((zz - 8.0) ** 2 + (yy3 - 16.0) ** 2 + (xx3 - 16.0) ** 2) / (2.0 * 0.9 ** 2))
    blurred3 = np.rint(deconvolution.convolve_fft(truth3, psf3)).astype(np.uint16)

    imp3 = ImagePlus("bead3d", ArrayPlanes(blurred3), image_type=GRAY16, calibration=cal)
    rl3_imp = deconvolution.deconvolve_rl(imp3, psf3, iterations=15)
    assert rl3_imp.image_type == GRAY16
    assert rl3_imp.planes.shape == (1, 16, 1, 32, 32)
    assert rl3_imp.calibration.pixel_depth == pytest.approx(0.2)
    assert rl3_imp.calibration.unit == "µm"
    assert float(np.max(rl3_imp.planes.array)) > float(np.max(blurred3))

    # Shading correction on ImagePlus Z-stack
    yn3 = (yy3[0] - 15.5) / 16.0
    xn3 = (xx3[0] - 15.5) / 16.0
    vig = 1.2 - 0.5 * (xn3 ** 2 + yn3 ** 2)
    vig /= float(np.mean(vig))
    vignetted_stack = np.rint(2000.0 * np.broadcast_to(vig, (16, 32, 32))).astype(np.uint16)
    imp_vig = ImagePlus("vig3d", ArrayPlanes(vignetted_stack), image_type=GRAY16, calibration=cal)
    corr_imp = deconvolution.shading_correction(imp_vig, poly_order=2)
    assert corr_imp.image_type == GRAY16
    assert corr_imp.calibration.pixel_width == pytest.approx(0.065)
    assert corr_imp.calibration.unit == "µm"
    corr_arr = corr_imp.planes.array.astype(np.float64)
    assert float(np.std(corr_arr) / np.mean(corr_arr)) < 0.01
    assert float(np.mean(corr_arr)) == pytest.approx(2000.0, abs=2.0)

    # COLOR_RGB support
    rgb_arr = np.zeros((32, 32, 3), dtype=np.uint8)
    rgb_arr[..., 0] = np.clip(np.rint(120.0 * vig), 0, 255).astype(np.uint8)
    rgb_arr[..., 1] = np.clip(np.rint(100.0 * vig), 0, 255).astype(np.uint8)
    imp_rgb = api.from_numpy(rgb_arr, title="rgb_vig", rgb=True, calibration=cal)
    corr_rgb = deconvolution.shading_correction(imp_rgb, poly_order=2)
    assert corr_rgb.image_type == COLOR_RGB
    assert corr_rgb.calibration.unit == "µm"
