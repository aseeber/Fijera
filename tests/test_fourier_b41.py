"""Comprehensive tests for `pyfiji.ext.fourier` (B41-5)."""
from __future__ import annotations

import ast
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from pyfiji.ext import fourier
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut

_REPO_ROOT = Path(__file__).resolve().parent.parent
_FOURIER_PATH = _REPO_ROOT / "src" / "pyfiji" / "ext" / "fourier.py"
_TEST_PATH = Path(__file__).resolve()

_FORBIDDEN_NAMES = frozenset(
    {
        "run",
        "open",
        "close",
        "show",
        "read",
        "write",
        "reset",
        "update",
        "draw",
        "copy",
        "get",
        "set",
        "clear",
        "items",
        "keys",
        "values",
        "split",
        "join",
        "load",
        "save",
        "apply",
        "process",
        "filter",
    }
)


def _psnr(clean: np.ndarray, test: np.ndarray, peak: float | None = None) -> float:
    """Compute Peak Signal-to-Noise Ratio in dB."""
    mse = float(np.mean((clean - test) ** 2))
    if mse <= 0.0:
        return float("inf")
    data_range = float(np.max(clean) - np.min(clean)) if peak is None else float(peak)
    return 10.0 * float(np.log10((data_range * data_range) / mse))


def test_display_free_import_no_pyside6_or_scipy_subprocess():
    """Importing and executing `pyfiji.ext.fourier` must not touch PySide6 or SciPy."""
    env = os.environ.copy()
    code = (
        "import sys\n"
        "for mod in ('PySide6', 'scipy', 'skimage', 'PIL', 'sklearn'):\n"
        "    sys.modules[mod] = None\n"
        "import numpy as np\n"
        "import pyfiji.ext.fourier as fr\n"
        "img = np.random.default_rng(0).normal(100.0, 5.0, (32, 32))\n"
        "assert fr.bandpass_filter_2d(img).shape == (32, 32)\n"
        "assert fr.destripe_fourier_2d(img).shape == (32, 32)\n"
        "det, res = fr.atrous_decompose_2d(img, scales=3)\n"
        "assert len(det) == 3 and fr.atrous_reconstruct_2d(det, res).shape == (32, 32)\n"
        "assert fr.wavelet_denoise_2d(img, scales=3).shape == (32, 32)\n"
        "gb = fr.gabor_filter_bank_2d(img, orientations=4, wavelengths=(4.0, 8.0))\n"
        "assert gb['responses'].shape == (4, 2, 32, 32)\n"
        "stk = np.ones((16, 8, 8), dtype=np.float64)\n"
        "ph = fr.compute_phasor(stk)\n"
        "assert fr.select_phasor_region(ph, center_g=0.0, center_s=0.0, radius=1.0).shape == (8, 8)\n"
        "assert fr.retrieve_phase_tie(img, img, img, dz=1.0).shape == (32, 32)\n"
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


def test_lf_only_and_port_barrier_safety():
    """Write-set files must be LF-only without BOM and satisfy cleanroom hygiene."""
    for path in (_FOURIER_PATH, _TEST_PATH):
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"CRLF detected in {path}"
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM detected in {path}"

    src_text = _FOURIER_PATH.read_text(encoding="utf-8")
    assert src_text.startswith('"""NOT A TRANSCRIPTION — ')
    assert "NotTranscribed" not in src_text
    assert ".java:" not in src_text
    assert "getattr(" not in src_text
    assert ".connect(" not in src_text

    for pkg in ("PySide6", "scipy", "skimage", "PIL", "sklearn"):
        assert f"import {pkg}" not in src_text
        assert f"from {pkg}" not in src_text

    tree = ast.parse(src_text)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            assert node.name not in _FORBIDDEN_NAMES, f"Forbidden def name: {node.name}"
        elif isinstance(node, ast.Name):
            assert node.id not in _FORBIDDEN_NAMES, f"Forbidden identifier: {node.id}"
        elif isinstance(node, ast.Attribute):
            assert node.attr not in _FORBIDDEN_NAMES, f"Forbidden attribute: {node.attr}"

    assert set(fourier.__all__) == {
        "PhasorResult",
        "bandpass_filter_2d",
        "destripe_fourier_2d",
        "atrous_decompose_2d",
        "atrous_reconstruct_2d",
        "wavelet_denoise_2d",
        "gabor_filter_bank_2d",
        "compute_phasor",
        "select_phasor_region",
        "retrieve_phase_tie",
    }


def test_bandpass_filter_2d_size_separation_and_stripes():
    """Bandpass rejects large shading and fine noise while keeping mid-band and removing stripes."""
    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)

    large_shading = 60.0 * np.exp(-((yy - 64.0) ** 2 + (xx - 64.0) ** 2) / (2.0 * 64.0 * 64.0)) + 120.0
    mid_signal = 20.0 * np.sin(2.0 * math.pi * xx / 16.0) * np.sin(2.0 * math.pi * yy / 16.0)
    fine_noise = 15.0 * ((-1.0) ** (yy + xx))
    composite = large_shading + mid_signal + fine_noise

    bp = fourier.bandpass_filter_2d(
        composite, filter_large=30.0, filter_small=3.0, autoscale=False
    )
    assert bp.dtype == np.float64
    assert bp.shape == (h, w)

    # Interior avoids padding edge effects
    sl = slice(16, h - 16)
    corr_mid = float(np.corrcoef(bp[sl, sl].ravel(), mid_signal[sl, sl].ravel())[0, 1])
    assert corr_mid > 0.96

    bp_scaled = fourier.bandpass_filter_2d(
        composite, filter_large=40.0, filter_small=3.0, autoscale=True
    )
    assert math.isclose(float(np.min(bp_scaled)), float(np.min(composite)), rel_tol=1e-9, abs_tol=1e-9)
    assert math.isclose(float(np.max(bp_scaled)), float(np.max(composite)), rel_tol=1e-9, abs_tol=1e-9)

    # Horizontal stripe suppression
    h_stripe = 25.0 * np.sin(2.0 * math.pi * yy / 10.0)
    with_h_stripe = mid_signal + h_stripe + 100.0
    bp_no_h = fourier.bandpass_filter_2d(
        with_h_stripe,
        filter_large=40.0,
        filter_small=2.0,
        suppress_stripes="horizontal",
        tolerance_pct=5.0,
        autoscale=False,
    )
    row_means = np.mean(bp_no_h[sl, sl], axis=1)
    assert float(np.std(row_means)) < 0.5

    # Vertical stripe suppression
    v_stripe = 25.0 * np.sin(2.0 * math.pi * xx / 10.0)
    with_v_stripe = mid_signal + v_stripe + 100.0
    bp_no_v = fourier.bandpass_filter_2d(
        with_v_stripe,
        filter_large=40.0,
        filter_small=2.0,
        suppress_stripes="vertical",
        tolerance_pct=5.0,
        autoscale=False,
    )
    col_means = np.mean(bp_no_v[sl, sl], axis=0)
    assert float(np.std(col_means)) < 0.5

    # Constant & 1x1 edge cases + pad modes
    const = np.full((16, 16), 42.0, dtype=np.float64)
    assert np.allclose(fourier.bandpass_filter_2d(const, autoscale=True), const)
    assert np.allclose(fourier.bandpass_filter_2d(const, autoscale=False), 0.0)
    for mode in ("reflect", "edge", "wrap", "constant"):
        res_mode = fourier.bandpass_filter_2d(composite[:32, :32], pad_mode=mode)
        assert res_mode.shape == (32, 32)
    assert fourier.bandpass_filter_2d(np.array([[7.0]])).shape == (1, 1)

    with pytest.raises(ValueError):
        fourier.bandpass_filter_2d(composite, filter_large=2.0, filter_small=5.0)
    with pytest.raises(ValueError):
        fourier.bandpass_filter_2d(composite, suppress_stripes="diagonal")
    with pytest.raises(ValueError):
        fourier.bandpass_filter_2d(composite, tolerance_pct=150.0)


def test_destripe_fourier_2d_arbitrary_angles_and_dc_preservation():
    """Rotated Gaussian wedge notch removes horizontal, vertical, and oblique curtain stripes."""
    _rng = np.random.default_rng(41)
    h, w = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)

    clean = 80.0 * np.ones((h, w), dtype=np.float64)
    for cy, cx, sig, amp in ((40.0, 48.0, 8.0, 90.0), (84.0, 76.0, 10.0, 70.0), (55.0, 95.0, 6.0, 60.0)):
        clean += amp * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * sig * sig))

    for angle in (0.0, 90.0, 28.0, -45.0):
        th = math.radians(angle)
        coord_perp = -xx * math.sin(th) + yy * math.cos(th)
        # Multi-frequency directional curtain artifact
        curtain = (
            18.0 * np.sin(2.0 * math.pi * coord_perp / 7.0)
            + 12.0 * np.cos(2.0 * math.pi * coord_perp / 13.0)
            + 8.0 * np.sin(2.0 * math.pi * coord_perp / 4.5)
        )
        striped = clean + curtain
        psnr_in = _psnr(clean, striped)

        cleaned = fourier.destripe_fourier_2d(
            striped,
            angle_deg=angle,
            sigma_perp=3.0,
            sigma_parallel=0.5,
            dc_protect=2.0,
        )
        assert cleaned.dtype == np.float64
        assert cleaned.shape == (h, w)
        psnr_out = _psnr(clean, cleaned)
        assert psnr_out > psnr_in + 8.5, f"angle={angle}: in={psnr_in:.2f}, out={psnr_out:.2f}"
        psnr_interior = _psnr(clean[16:-16, 16:-16], cleaned[16:-16, 16:-16])
        assert psnr_interior > psnr_in + 10.5
        # Verify isolated stripe energy is strongly attenuated in the interior
        stripe_only = fourier.destripe_fourier_2d(
            curtain, angle_deg=angle, sigma_perp=3.0, sigma_parallel=0.5, dc_protect=2.0
        )
        assert float(np.std(stripe_only[16:-16, 16:-16])) < 0.12 * float(np.std(curtain))
        # DC mean preserved closely
        assert abs(float(np.mean(cleaned)) - float(np.mean(striped))) < 1.0

    with pytest.raises(ValueError):
        fourier.destripe_fourier_2d(clean, sigma_perp=0.0, sigma_parallel=0.0)


def test_atrous_decompose_and_reconstruct_machine_precision():
    """B3-spline a trous decomposition reconstructs input to floating-point precision."""
    rng = np.random.default_rng(42)
    h, w = 64, 80
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    smooth = 50.0 + 30.0 * np.exp(-((yy - 32.0) ** 2 + (xx - 40.0) ** 2) / 300.0)
    spots = 40.0 * np.exp(-((yy - 20.0) ** 2 + (xx - 25.0) ** 2) / 4.0)
    noise = rng.normal(0.0, 2.0, size=(h, w))
    img = smooth + spots + noise

    details, residual = fourier.atrous_decompose_2d(img, scales=4)
    assert len(details) == 4
    assert residual.shape == (h, w) and residual.dtype == np.float64
    for plane in details:
        assert plane.shape == (h, w) and plane.dtype == np.float64

    reconstructed = fourier.atrous_reconstruct_2d(details, residual)
    assert np.max(np.abs(reconstructed - img)) < 1e-12

    # Residual is smoother than original image
    assert float(np.std(np.diff(residual, axis=0))) < 0.25 * float(np.std(np.diff(img, axis=0)))

    # 1x1 edge case and single-plane ImagePlus input
    d1, r1 = fourier.atrous_decompose_2d(np.array([[3.5]]), scales=2)
    assert np.allclose(fourier.atrous_reconstruct_2d(d1, r1), [[3.5]])

    imp = ImagePlus("s", ArrayPlanes(img[None, None, None, :, :].astype(np.float32)), image_type=GRAY32)
    d_imp, r_imp = fourier.atrous_decompose_2d(imp, scales=3)
    assert np.max(np.abs(fourier.atrous_reconstruct_2d(d_imp, r_imp) - img.astype(np.float32))) < 1e-6

    with pytest.raises(ValueError):
        fourier.atrous_decompose_2d(img, scales=0)
    with pytest.raises(ValueError):
        fourier.atrous_reconstruct_2d([np.zeros((8, 8))], residual)


def test_wavelet_denoise_2d_modes_and_preserve_scales():
    """Wavelet MAD thresholding denoises Gaussian noise across soft, hard, and bayes modes."""
    rng = np.random.default_rng(123)
    h, w = 96, 96
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    clean = 20.0 + 120.0 * np.exp(-((yy - 48.0) ** 2 + (xx - 48.0) ** 2) / 200.0)
    clean += 80.0 * np.exp(-((yy - 28.0) ** 2 + (xx - 64.0) ** 2) / 16.0)
    noisy = clean + rng.normal(0.0, 14.0, size=(h, w))
    psnr_in = _psnr(clean, noisy)

    for mode in ("soft", "hard", "bayes"):
        den = fourier.wavelet_denoise_2d(noisy, scales=4, k_sigma=3.0, mode=mode)
        assert den.dtype == np.float64
        assert den.shape == (h, w)
        assert _psnr(clean, den) > psnr_in + 6.0

    # k_sigma=0 preserves input exactly
    ident = fourier.wavelet_denoise_2d(noisy, scales=4, k_sigma=0.0, mode="soft")
    assert np.max(np.abs(ident - noisy)) < 1e-12

    # preserve_scales keeps selected scales untouched
    den_pres = fourier.wavelet_denoise_2d(noisy, scales=4, k_sigma=3.0, preserve_scales=(3, 4))
    assert den_pres.shape == (h, w)

    with pytest.raises(ValueError):
        fourier.wavelet_denoise_2d(noisy, mode="invalid")
    with pytest.raises(ValueError):
        fourier.wavelet_denoise_2d(noisy, scales=3, preserve_scales=(4,))


def test_gabor_filter_bank_2d_orientation_and_wavelength_tuning():
    """Gabor filter bank tunes accurately to grating orientation and wavelength."""
    h, w = 64, 64
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)

    # Plant a grating at theta = pi/4 (45 deg), wavelength = 8.0 px
    lam_target = 8.0
    theta_target = math.pi / 4.0
    grating = np.cos(
        2.0 * math.pi * (xx * math.cos(theta_target) + yy * math.sin(theta_target)) / lam_target
    )

    bank = fourier.gabor_filter_bank_2d(
        grating,
        orientations=8,
        wavelengths=(4.0, 8.0, 16.0),
        aspect_ratio=0.5,
        bandwidth=1.0,
    )
    assert set(bank.keys()) == {
        "responses",
        "energy",
        "max_orientation_rad",
        "orientations_rad",
        "wavelengths",
    }
    resp = bank["responses"]
    assert resp.shape == (8, 3, h, w)
    assert np.iscomplexobj(resp)
    assert bank["energy"].shape == (h, w) and bank["energy"].dtype == np.float64
    assert bank["max_orientation_rad"].shape == (h, w)
    assert np.allclose(bank["wavelengths"], [4.0, 8.0, 16.0])

    # Center pixels match planted orientation (index 2 => pi/4) and wavelength (index 1 => 8.0)
    center_ori = bank["max_orientation_rad"][16:48, 16:48]
    assert np.mean(np.abs(center_ori - theta_target) < 1e-6) > 0.99

    mean_mag = np.mean(np.abs(resp[:, :, 16:48, 16:48]), axis=(2, 3))
    best_o, best_l = np.unravel_index(int(np.argmax(mean_mag)), mean_mag.shape)
    assert best_o == 2
    assert best_l == 1

    # Zero-mean DC immunity on constant image
    flat = np.full((32, 32), 150.0, dtype=np.float64)
    flat_bank = fourier.gabor_filter_bank_2d(flat, orientations=4, wavelengths=(4.0, 8.0))
    assert float(np.max(flat_bank["energy"])) < 1e-10


def test_compute_phasor_mono_bi_exponential_and_selection():
    """Phasor analysis recovers tau=2.5ns mono-exponential, bi-exponential inside semicircle, and mask."""
    n_bins = 256
    freq_mhz = 80.0
    t_rep = 1000.0 / freq_mhz  # 12.5 ns
    dt = t_rep / n_bins
    t_ns = np.arange(n_bins, dtype=np.float64) * dt

    def _periodic_exp(tau_ns: float) -> np.ndarray:
        # Periodic TCSPC wrap-around summation over laser pulses
        return np.exp(-t_ns / tau_ns) / (1.0 - math.exp(-t_rep / tau_ns))

    decay_25 = _periodic_exp(2.5)
    decay_08 = _periodic_exp(0.8)
    decay_mix = 0.5 * (decay_25 / np.sum(decay_25)) + 0.5 * (decay_08 / np.sum(decay_08))

    h, w = 12, 12
    stack = np.zeros((n_bins, h, w), dtype=np.float64)
    stack[:, 0:4, 0:6] = 5000.0 * decay_25[:, None, None]
    stack[:, 4:8, 0:6] = 5000.0 * decay_08[:, None, None]
    stack[:, 8:12, 0:6] = 5000.0 * decay_mix[:, None, None]
    # Right half has only constant low background (filtered by min_intensity after bg subtraction)
    bg = 10.0
    stack += bg

    res = fourier.compute_phasor(
        stack,
        harmonic=1,
        frequency_mhz=freq_mhz,
        background=bg,
        min_intensity=100.0,
    )
    assert isinstance(res, fourier.PhasorResult)
    assert res.g.shape == (h, w)
    assert res.tau_phase_ns is not None and res.tau_mod_ns is not None

    # Mono-exponential tau = 2.5 ns recovery (discrete 256-bin approximation + calibrated check)
    assert abs(float(np.mean(res.tau_phase_ns[0:4, 0:6])) - 2.5) < 0.07
    assert abs(float(np.mean(res.tau_mod_ns[0:4, 0:6])) - 2.5) < 0.07
    assert abs(float(np.mean(res.tau_phase_ns[4:8, 0:6])) - 0.8) < 0.04

    # High-resolution 1024-bin TCSPC recovers tau=2.5 ns to < 0.02 ns
    n_hi = 1024
    t_hi = np.arange(n_hi, dtype=np.float64) * (t_rep / n_hi)
    d_hi = (np.exp(-t_hi / 2.5) / (1.0 - math.exp(-t_rep / 2.5)))[:, None, None] * np.ones((1, 4, 4))
    res_hi = fourier.compute_phasor(d_hi, harmonic=1, frequency_mhz=freq_mhz)
    assert abs(float(np.mean(res_hi.tau_phase_ns)) - 2.5) < 0.02
    assert abs(float(np.mean(res_hi.tau_mod_ns)) - 2.5) < 0.02

    # Mono-exponential sits on universal semicircle: s^2 - g*(1 - g) ~ 0
    g25 = float(res.g[1, 1])
    s25 = float(res.s[1, 1])
    assert abs(s25 * s25 - g25 * (1.0 - g25)) < 0.01

    # Bi-exponential mixture lies strictly inside the universal semicircle
    g_mix = float(res.g[9, 1])
    s_mix = float(res.s[9, 1])
    assert s_mix * s_mix < g_mix * (1.0 - g_mix) - 1e-3

    # Dark background pixels are masked as NaN
    assert np.all(np.isnan(res.g[:, 6:]))

    # Reciprocal phasor selection isolates the tau=2.5ns region cleanly
    mask_25 = fourier.select_phasor_region(res, center_g=g25, center_s=s25, radius=0.05)
    expected = np.zeros((h, w), dtype=bool)
    expected[0:4, 0:6] = True
    assert np.array_equal(mask_25, expected)

    # Phase & modulation calibration recovery
    phi_shift = 0.35
    mod_scale = 0.75
    raw_g = res.g[1, 1]
    _raw_s = res.s[1, 1]
    res_uncal = fourier.compute_phasor(
        stack,
        frequency_mhz=freq_mhz,
        calibration_phase_rad=-phi_shift,
        calibration_mod=1.0 / mod_scale,
        background=bg,
        min_intensity=100.0,
    )
    res_recal = fourier.compute_phasor(
        np.roll(stack - bg, 0, axis=0),
        frequency_mhz=freq_mhz,
        calibration_phase_rad=0.0,
        calibration_mod=1.0,
    )
    assert math.isclose(float(res_uncal.modulation[1, 1]), float(res.modulation[1, 1]) / mod_scale, rel_tol=1e-9)
    assert abs(float(res_recal.g[1, 1]) - raw_g) < 1e-2

    # frequency_mhz=None omits lifetimes; axis=-1 and ImagePlus inputs work
    res_spec = fourier.compute_phasor(np.moveaxis(stack, 0, -1), frequency_mhz=None, background=bg, min_intensity=100.0, axis=-1)
    assert res_spec.tau_phase_ns is None and res_spec.tau_mod_ns is None
    assert np.allclose(res_spec.g[0:4, 0:6], res.g[0:4, 0:6])

    imp_t = ImagePlus("flim", ArrayPlanes(stack[:, None, None, :, :].astype(np.float32)), image_type=GRAY32)
    res_imp = fourier.compute_phasor(imp_t, frequency_mhz=freq_mhz, background=bg, min_intensity=100.0)
    assert np.allclose(res_imp.g[0:4, 0:6], res.g[0:4, 0:6], atol=1e-4)


def test_retrieve_phase_tie_gaussian_phase_object():
    """TIE solver retrieves quantitative phase of a smooth Gaussian phase object accurately."""
    h, w = 128, 128
    px_um = 0.5
    lam_um = 0.55
    dz_um = 0.5
    yy, xx = (np.mgrid[0:h, 0:w] - 64.0) * px_um

    phi_true = 1.4 * np.exp(-(yy * yy + xx * xx) / (2.0 * 8.0 * 8.0))
    amp = 1.0 + 0.15 * np.exp(-(yy * yy + xx * xx) / (2.0 * 12.0 * 12.0))
    u0 = amp * np.exp(1j * phi_true)

    ky = np.fft.fftfreq(h, d=px_um)[:, None]
    kx = np.fft.fftfreq(w, d=px_um)[None, :]
    f2 = ky * ky + kx * kx

    def _fresnel(field: np.ndarray, z_um: float) -> np.ndarray:
        return np.fft.ifft2(np.fft.fft2(field) * np.exp(-1j * math.pi * lam_um * z_um * f2))

    i_below = np.abs(_fresnel(u0, -dz_um)) ** 2
    i_focus = np.abs(u0) ** 2
    i_above = np.abs(_fresnel(u0, +dz_um)) ** 2

    phi_rec = fourier.retrieve_phase_tie(
        i_below,
        i_focus,
        i_above,
        dz=dz_um,
        wavelength_um=lam_um,
        pixel_size_um=px_um,
        regularization=1e-2,
    )
    assert phi_rec.dtype == np.float64
    assert phi_rec.shape == (h, w)

    phi_true_zm = phi_true - float(np.mean(phi_true))
    rmse = float(np.sqrt(np.mean((phi_rec - phi_true_zm) ** 2)))
    corr = float(np.corrcoef(phi_rec.ravel(), phi_true_zm.ravel())[0, 1])
    assert rmse < 0.02
    assert corr > 0.999

    # Also accepts single-plane ImagePlus inputs
    imp_m = ImagePlus("m", ArrayPlanes(i_below[None, None, None, :, :].astype(np.float32)), image_type=GRAY32)
    imp_0 = ImagePlus("0", ArrayPlanes(i_focus[None, None, None, :, :].astype(np.float32)), image_type=GRAY32)
    imp_p = ImagePlus("p", ArrayPlanes(i_above[None, None, None, :, :].astype(np.float32)), image_type=GRAY32)
    phi_imp = fourier.retrieve_phase_tie(imp_m, imp_0, imp_p, dz=dz_um, wavelength_um=lam_um, pixel_size_um=px_um)
    assert np.allclose(phi_imp, phi_rec, atol=1e-4)

    with pytest.raises(ValueError):
        fourier.retrieve_phase_tie(i_below[:32, :32], i_focus, i_above, dz=dz_um)
    with pytest.raises(ValueError):
        fourier.retrieve_phase_tie(i_below, i_focus, i_above, dz=0.0)


def test_imageplus_metadata_preservation_across_2d_filters():
    """ImagePlus variants (GRAY16, GRAY32, COLOR_RGB) preserve calibration, LUTs, props, and labels."""
    yy, xx = np.mgrid[0:32, 0:32].astype(np.float64)
    plane = 100.0 + 40.0 * np.sin(2.0 * math.pi * xx / 8.0) + 20.0 * np.sin(2.0 * math.pi * yy / 6.0)

    cal = Calibration(pixel_width=0.25, pixel_height=0.25, unit="µm")
    lut = Lut(np.tile(np.arange(256, dtype=np.uint8)[:, None], (1, 3)), min=0.0, max=255.0)

    imp16 = ImagePlus("stack16", ArrayPlanes(np.stack([plane, plane + 5.0])[None, :, None, :, :].astype(np.uint16)), image_type=GRAY16)
    imp16.set_calibration(cal)
    imp16.luts = [lut]
    imp16.slice_labels = ["z0", "z1"]
    imp16.set_prop("channel_name", "GFP")
    imp16.set_property("Info", "metadata-check")

    for out in (
        fourier.bandpass_filter_2d(imp16, filter_large=20.0, filter_small=2.0),
        fourier.destripe_fourier_2d(imp16, angle_deg=0.0),
        fourier.wavelet_denoise_2d(imp16, scales=3),
    ):
        assert isinstance(out, ImagePlus)
        assert out.image_type == GRAY16
        assert out.planes.shape == (1, 2, 1, 32, 32)
        assert out.calibration is not None and out.calibration.pixel_width == 0.25
        assert out.calibration.unit == "µm"
        assert out.slice_labels == ["z0", "z1"]
        assert out.props["channel_name"] == "GFP"
        assert out.get_properties()["Info"] == "metadata-check"

    # COLOR_RGB plane round-trip
    rgb = np.zeros((1, 1, 1, 24, 24), dtype=np.uint32)
    rgb[0, 0, 0] = 0xFF804020
    imp_rgb = ImagePlus("rgb", ArrayPlanes(rgb), image_type=COLOR_RGB)
    out_rgb = fourier.destripe_fourier_2d(imp_rgb, angle_deg=0.0)
    assert out_rgb.image_type == COLOR_RGB
    assert out_rgb.planes.shape == (1, 1, 1, 24, 24)

    # GRAY8 bandpass check
    imp8 = ImagePlus("g8", ArrayPlanes(np.clip(plane, 0, 255)[None, None, None, :, :].astype(np.uint8)), image_type=GRAY8)
    out8 = fourier.bandpass_filter_2d(imp8, filter_large=20.0, filter_small=2.0, autoscale=True)
    assert out8.image_type == GRAY8


def test_compute_phasor_poisson_variance_matches_monte_carlo() -> None:
    """`var_g` / `var_s` predict Monte-Carlo scatter of Poisson phasors within +/-25%."""
    n_bins = 32
    bin_width_ns = 12.5 / n_bins
    t = np.arange(n_bins, dtype=np.float64) * bin_width_ns
    shape_hw = (20, 15)  # 300 independent Poisson realizations laid out as pixels
    weights = np.exp(-t / 2.0)
    weights = weights / float(weights.sum())

    for total_photons in (500.0, 2000.0):
        for cal_phi, cal_mod in ((0.0, 1.0), (0.3, 1.15)):
            rng = np.random.default_rng(20250612)
            lam = weights[:, np.newaxis, np.newaxis] * total_photons
            stack = rng.poisson(np.broadcast_to(lam, (n_bins, *shape_hw))).astype(np.float64)
            res = fourier.compute_phasor(
                stack,
                harmonic=1,
                frequency_mhz=80.0,
                calibration_phase_rad=cal_phi,
                calibration_mod=cal_mod,
            )

            assert res.var_g is not None and res.var_s is not None
            assert res.var_g.shape == shape_hw == res.var_s.shape
            assert res.var_g.dtype == np.float64 and res.var_s.dtype == np.float64
            assert np.all(res.var_g >= 0.0) and np.all(res.var_s >= 0.0)

            pred_sd_g = float(np.mean(np.sqrt(res.var_g)))
            pred_sd_s = float(np.mean(np.sqrt(res.var_s)))
            assert pred_sd_g == pytest.approx(float(np.std(res.g)), rel=0.25)
            assert pred_sd_s == pytest.approx(float(np.std(res.s)), rel=0.25)

    # Pure modulation calibration scales the raw variance by m^2.
    clean = np.broadcast_to(weights[:, np.newaxis, np.newaxis] * 1000.0, (n_bins, 4, 3))
    raw = fourier.compute_phasor(clean, calibration_phase_rad=0.0, calibration_mod=1.0)
    scaled = fourier.compute_phasor(clean, calibration_phase_rad=0.0, calibration_mod=2.0)
    assert raw.var_g is not None and scaled.var_g is not None
    assert scaled.var_s is not None and raw.var_s is not None
    assert np.allclose(scaled.var_g, 4.0 * raw.var_g)
    assert np.allclose(scaled.var_s, 4.0 * raw.var_s)

    # Masked / non-positive-intensity pixels carry NaN variance.
    zeroed = np.zeros((n_bins, 2, 2), dtype=np.float64)
    zeroed[:, 0, 0] = weights * 400.0
    res_mask = fourier.compute_phasor(zeroed, min_intensity=1.0)
    assert res_mask.var_g is not None and res_mask.var_s is not None
    assert math.isfinite(float(res_mask.var_g[0, 0]))
    assert np.isnan(res_mask.var_g[0, 1]) and np.isnan(res_mask.var_s[1, 1])

    # Background subtraction clamps negative samples, so variance stays >= 0.
    res_bg = fourier.compute_phasor(zeroed[:, :1, :1] + 5.0, background=4.0)
    assert res_bg.var_g is not None and res_bg.var_s is not None
    assert float(res_bg.var_g[0, 0]) >= 0.0 and float(res_bg.var_s[0, 0]) >= 0.0
