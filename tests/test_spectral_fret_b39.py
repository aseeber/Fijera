"""Comprehensive tests for `pyfiji.ext.spectral` (B39-2)."""
from __future__ import annotations

import math
import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import spectral
from pyfiji.ext.spectral import (
    DecayFitResult,
    FrapFitResult,
    compute_fret_efficiency,
    compute_fret_ratio,
    correct_bleedthrough,
    estimate_mixing_matrix,
    fit_exponential_decay,
    fit_frap_recovery,
    unmix_spectral,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut


def test_display_free_import_and_execution_no_pyside6_or_scipy():
    """Importing and running pyfiji.ext.spectral must not import PySide6 or scipy."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "import numpy as np; "
        "from pyfiji.ext import spectral; "
        "m = spectral.estimate_mixing_matrix([[1.0, 0.2, 0.0], [0.1, 0.9, 0.2], [0.0, 0.2, 1.0]]); "
        "img = np.ones((3, 4, 4), dtype=np.float64); "
        "unmixed, rms = spectral.unmix_spectral(img, m, method='nnls'); "
        "assert unmixed.shape == (3, 4, 4) and rms < 1e-6; "
        "t = np.linspace(0.0, 20.0, 41); "
        "frap = spectral.fit_frap_recovery(t, 20.0 + 60.0 * (1.0 - np.exp(-t / 4.0)), pre_bleach=100.0); "
        "assert frap.r_squared > 0.9999; "
        "qt = [mod for mod in sys.modules if mod.startswith('PySide6') or mod.startswith('scipy')]; "
        "assert not qt, f'Unexpected GUI/SciPy imports: {qt}'"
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


def test_estimate_mixing_matrix_1d_stacks_and_imageplus():
    """estimate_mixing_matrix supports 1D spectra, 2D/3D stacks, ImagePlus, L1/L2, and background."""
    s1 = np.array([10.0, 4.0, 1.0])
    s2 = np.array([2.0, 12.0, 3.0])
    s3 = np.array([0.0, 3.0, 9.0])

    m_l1 = estimate_mixing_matrix([s1, s2, s3], norm="l1")
    assert m_l1.shape == (3, 3)
    assert m_l1.dtype == np.float64
    assert np.allclose(np.sum(m_l1, axis=0), 1.0, atol=1e-12)
    assert np.allclose(m_l1[:, 0], s1 / 15.0)
    assert np.allclose(m_l1[:, 1], s2 / 17.0)
    assert np.allclose(m_l1[:, 2], s3 / 12.0)

    m_l2 = estimate_mixing_matrix([s1, s2, s3], norm="l2")
    assert np.allclose(np.linalg.norm(m_l2, axis=0), 1.0, atol=1e-12)

    # Single-fluorophore 2D/3D spatial stacks (C, Y, X) and (C, Z, Y, X) with background
    bg = np.array([5.0, 8.0, 3.0])
    yy, xx = np.mgrid[0:12, 0:12].astype(np.float64)
    profile2d = 10.0 + 90.0 * np.exp(-((yy - 6.0) ** 2 + (xx - 6.0) ** 2) / 12.0)
    ref1_stack = (s1 / 15.0)[:, None, None] * profile2d[None, :, :] + bg[:, None, None]
    ref2_3d = np.repeat(
        ((s2 / 17.0)[:, None, None] * profile2d[None, :, :] + bg[:, None, None])[:, None, :, :],
        3,
        axis=1,
    )
    # Third reference as multi-channel ImagePlus (T=1, Z=1, C=3, H=12, W=12)
    ref3_5d = np.moveaxis(
        (s3 / 12.0)[:, None, None] * profile2d[None, :, :] + bg[:, None, None],
        0,
        0,
    )[None, None, :, :, :].astype(np.float32)
    imp_ref3 = ImagePlus("ref3", ArrayPlanes(ref3_5d), image_type=GRAY32)

    m_from_stacks = estimate_mixing_matrix(
        [ref1_stack, ref2_3d, imp_ref3], norm="l1", background=bg
    )
    assert np.allclose(m_from_stacks, m_l1, atol=1e-5)

    with pytest.raises(ValueError, match="at least one"):
        estimate_mixing_matrix([])
    with pytest.raises(ValueError, match="channels"):
        estimate_mixing_matrix([[1.0, 2.0], [1.0, 2.0, 3.0]])
    with pytest.raises(ValueError, match="norm"):
        estimate_mixing_matrix([s1], norm="linf")
    with pytest.raises(ValueError, match="zero"):
        estimate_mixing_matrix([[0.0, 0.0, 0.0]])


def test_unmix_spectral_3channel_ols_and_nnls_gradients():
    """Exact 3-channel synthetic unmixing verifies OLS & NNLS non-negativity and gradient accuracy."""
    # Realistic 3-fluorophore (CFP, GFP, YFP-like) overlapping spectra across 3 channels
    m_true = estimate_mixing_matrix(
        [
            [0.80, 0.18, 0.02],
            [0.12, 0.72, 0.16],
            [0.02, 0.24, 0.74],
        ],
        norm="l1",
    )

    h, w = 24, 32
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    # Ground-truth spatial abundance gradients with regions of zero abundance
    gt_a = np.where(xx < 20, 400.0 * (xx / 19.0), 0.0)
    gt_b = np.where(yy >= 6, 350.0 * ((yy - 6.0) / (h - 7.0)), 0.0)
    gt_c = 300.0 * np.exp(-((yy - 12.0) ** 2 + (xx - 24.0) ** 2) / (2.0 * 4.5 ** 2))
    gt_c[:4, :10] = 0.0
    gt = np.stack((gt_a, gt_b, gt_c), axis=0)  # (3, H, W)

    # Noiseless forward mix
    bg = np.array([15.0, 22.0, 9.0])
    mixed_clean = np.einsum("ck,kyx->cyx", m_true, gt) + bg[:, None, None]

    u_ols_clean, rms_ols_clean = unmix_spectral(
        mixed_clean, m_true, method="ols", background=bg
    )
    u_nnls_clean, rms_nnls_clean = unmix_spectral(
        mixed_clean, m_true, method="nnls", background=bg, n_iter=250
    )
    assert u_ols_clean.shape == (3, h, w)
    assert u_nnls_clean.shape == (3, h, w)
    assert rms_ols_clean < 1e-10
    assert rms_nnls_clean < 1e-9
    assert np.allclose(u_ols_clean, gt, atol=1e-8)
    assert np.allclose(u_nnls_clean, gt, atol=1e-7)
    assert float(np.min(u_nnls_clean)) >= 0.0

    # Noisy mix: zero-abundance regions cause OLS/pinv to dip negative, while NNLS stays >= 0
    rng = np.random.default_rng(2026)
    noisy = mixed_clean + rng.normal(0.0, 6.0, size=mixed_clean.shape)
    u_ols_noisy, _ = unmix_spectral(noisy, m_true, method="pinv", background=bg)
    u_nnls_noisy, rms_nnls_noisy = unmix_spectral(
        noisy, m_true, method="nnls", background=bg, n_iter=300
    )

    assert float(np.min(u_ols_noisy)) < -5.0  # OLS produces negative artifacts under noise
    assert float(np.min(u_nnls_noisy)) >= 0.0  # NNLS strictly enforces non-negativity
    assert math.isfinite(rms_nnls_noisy) and rms_nnls_noisy < 12.0
    # Verify NNLS KKT optimality conditions: grad >= 0 and x * grad == 0
    y_sub_flat = (noisy - bg[:, None, None]).reshape(3, -1)
    x_nnls_flat = u_nnls_noisy.reshape(3, -1)
    kkt_grad = m_true.T @ (m_true @ x_nnls_flat - y_sub_flat)
    assert float(np.min(kkt_grad)) >= -1e-7
    assert float(np.max(np.abs(x_nnls_flat * kkt_grad))) <= 1e-6
    for k in range(3):
        corr = float(np.corrcoef(u_nnls_noisy[k].ravel(), gt[k].ravel())[0, 1])
        assert corr > 0.99
        rmse = float(np.sqrt(np.mean((u_nnls_noisy[k] - gt[k]) ** 2)))
        assert rmse < 12.0

    # 4D (C, Z, Y, X) array unmixing
    mixed_4d = np.stack([mixed_clean, 0.5 * mixed_clean], axis=1)  # (C, Z=2, Y, X)
    u_4d, rms_4d = unmix_spectral(mixed_4d, m_true, method="nnls", background=bg[:, None, None, None] * np.array([1.0, 0.5])[None, :, None, None])
    assert u_4d.shape == (3, 2, h, w)
    assert rms_4d < 1e-8
    assert np.allclose(u_4d[:, 0], gt, atol=1e-6)
    assert np.allclose(u_4d[:, 1], 0.5 * gt, atol=1e-6)


@pytest.mark.parametrize("n_iter", [99, 100, 200])
@pytest.mark.parametrize("overlap", [0.0, 0.5])
def test_nnls_retains_weak_fluorophore_at_high_dynamic_range(n_iter: int, overlap: float) -> None:
    mixing = np.eye(3)
    mixing[0, 1] = overlap
    # The first two measurements can be fitted exactly. The negative third
    # measurement forces a zero abundance and leaves a unit residual.
    y = np.array([1e9 + overlap, 1.0, -1.0])
    unmixed, rms = unmix_spectral(y[:, None, None], mixing, n_iter=n_iter)
    assert isinstance(unmixed, np.ndarray)
    x = unmixed[:, 0, 0]
    # Only the iterative fit with overlapping spectra needs a rounding tolerance.
    atol = 1e-7 if n_iter == 99 and overlap else 0.0
    np.testing.assert_allclose(x, [1e9, 1.0, 0.0], rtol=0, atol=atol)
    assert rms == pytest.approx(math.sqrt(1 / 3), abs=1e-12)

    # KKT requires zero gradient on active components and a nonnegative
    # gradient on the inactive third component.
    gradient = mixing.T @ (mixing @ x - y)
    assert np.all(x >= 0.0)
    np.testing.assert_allclose(gradient, [0.0, 0.0, 1.0], rtol=0, atol=atol)


def test_nnls_nearly_parallel_active_spectra_satisfy_kkt() -> None:
    mixing = np.eye(3)
    mixing[0, 1] = 1.0
    mixing[1, 1] = 1e-4
    y = np.array([1e9 + 1, 1e-4, -1.0])
    unmixed, _ = unmix_spectral(y[:, None, None], mixing)
    x = unmixed[:, 0, 0]
    np.testing.assert_array_equal(x, [1e9, 1.0, 0.0])
    np.testing.assert_array_equal(mixing.T @ (mixing @ x - y), [0.0, 0.0, 1.0])


def test_nnls_keeps_weak_signal_beside_large_unavoidable_residual() -> None:
    # The negative observation cannot be fitted. Its squared residual is
    # large enough to hide the improvement from fitting the unit signal.
    y = np.array([-1e9, 1.0, -1.0])[:, None, None]
    unmixed, _ = unmix_spectral(y, np.eye(3))
    assert isinstance(unmixed, np.ndarray)
    np.testing.assert_array_equal(unmixed[:, 0, 0], [0.0, 1.0, 0.0])


def test_unmix_spectral_imageplus_calibration_and_hyperstack():
    """unmix_spectral on multi-channel ImagePlus preserves spatial calibration and supports K != C."""
    # 4 spectral channels -> 3 fluorophores
    m = estimate_mixing_matrix(
        [
            [0.70, 0.25, 0.05, 0.00],
            [0.05, 0.55, 0.35, 0.05],
            [0.00, 0.10, 0.45, 0.45],
        ],
        norm="l1",
    )
    assert m.shape == (4, 3)

    nT, nZ, nC, h, w = 2, 3, 4, 16, 20
    rng = np.random.default_rng(7)
    gt_5d = rng.uniform(20.0, 200.0, size=(nT, nZ, 3, h, w))
    # Mix into (nT, nZ, 4, h, w) float32 hyperstack
    mixed_5d = np.einsum("ck,tzkhw->tzchw", m, gt_5d).astype(np.float32)

    cal = Calibration()
    cal.pixel_width = 0.11
    cal.pixel_height = 0.11
    cal.pixel_depth = 0.35
    cal.frame_interval = 2.5
    cal.set_unit("um")
    cal.set_z_unit("um")
    cal.set_time_unit("sec")

    luts = [Lut(np.tile(np.arange(256, dtype=np.uint8)[:, None], (1, 3))) for _ in range(nC)]
    imp = ImagePlus(
        "spectral_hs",
        ArrayPlanes(mixed_5d),
        image_type=GRAY32,
        luts=luts,
        calibration=cal,
        composite=True,
    )
    imp.set_prop("Detector", "GaAsP")
    imp.set_property("Info", "LambdaMode=4ch")

    out_imp, rms = unmix_spectral(imp, m, method="nnls", n_iter=300)
    assert isinstance(out_imp, ImagePlus)
    assert out_imp.planes.shape == (nT, nZ, 3, h, w)
    assert out_imp.image_type == GRAY32
    assert out_imp.composite is True
    assert out_imp.calibration.pixel_width == pytest.approx(0.11)
    assert out_imp.calibration.pixel_height == pytest.approx(0.11)
    assert out_imp.calibration.pixel_depth == pytest.approx(0.35)
    assert out_imp.calibration.frame_interval == pytest.approx(2.5)
    assert out_imp.calibration.unit == "µm"
    assert out_imp.calibration.z_unit == "µm"
    assert out_imp.calibration.time_unit == "sec"
    assert out_imp.get_prop("Detector") == "GaAsP"
    assert out_imp.get_property("Info") == "LambdaMode=4ch"
    assert rms < 1e-3
    assert np.allclose(out_imp.planes.array, gt_5d, atol=1e-2)

    # Also test 3-channel (C, Y, X) stored as (1, 1, 3, H, W) ImagePlus
    m3 = m[:3, :3]
    imp3_arr = np.einsum("ck,kyx->cyx", m3, gt_5d[0, 0]).astype(np.float32)[None, None, :, :, :]
    imp3 = ImagePlus("spectral_2d", ArrayPlanes(imp3_arr), image_type=GRAY32, calibration=cal)
    out3, rms3 = unmix_spectral(imp3, m3, method="ols")
    assert isinstance(out3, ImagePlus)
    assert out3.planes.shape == (1, 1, 3, h, w)
    assert out3.calibration.pixel_width == pytest.approx(0.11)
    assert rms3 < 1e-4
    assert np.allclose(out3.planes.array[0, 0], gt_5d[0, 0], atol=1e-3)


def test_correct_bleedthrough_and_fret_ratio():
    """correct_bleedthrough and compute_fret_ratio recover exact sensitized emission and ratio stats."""
    donor = np.array([[100.0, 200.0], [10.0, 400.0]])
    acceptor = np.array([[80.0, 160.0], [10.0, 320.0]])
    alpha = 0.25
    beta = 0.15
    true_fc = np.array([[50.0, 120.0], [0.0, 280.0]])
    fret_raw = true_fc + alpha * donor + beta * acceptor

    fc = correct_bleedthrough(donor, acceptor, fret_raw, donor_bt=alpha, acceptor_bt=beta)
    assert fc.dtype == np.float64
    assert np.allclose(fc, true_fc, atol=1e-12)

    # Verify single-channel uint16 ImagePlus inputs do not underflow
    imp_d = ImagePlus("d", ArrayPlanes(donor.astype(np.uint16)), image_type=GRAY16)
    imp_a = ImagePlus("a", ArrayPlanes(acceptor.astype(np.uint16)), image_type=GRAY16)
    imp_f = ImagePlus("f", ArrayPlanes(np.zeros((2, 2), dtype=np.uint16)), image_type=GRAY16)
    fc_neg = correct_bleedthrough(imp_d, imp_a, imp_f, donor_bt=0.5, acceptor_bt=0.5)
    assert np.allclose(fc_neg, -0.5 * donor - 0.5 * acceptor)

    # compute_fret_ratio with background subtraction & mask
    bg_d = 20.0
    bg_a = 10.0
    d_img = np.array(
        [
            [20.0, 120.0, 220.0],
            [20.0, 70.0, 420.0],
        ]
    )
    # True (A - bg_a) / (D - bg_d) on masked pixels: [1.0, 2.0, 3.0, 4.0]
    a_img = np.array(
        [
            [50.0, 110.0, 410.0],
            [50.0, 160.0, 1610.0],
        ]
    )
    mask = np.array([[True, True, True], [False, True, True]])
    # Note: pixel (0, 0) has d_sub = 0 <= epsilon -> masked out even though mask[0, 0] is True!
    ratio_map, stats = compute_fret_ratio(
        d_img, a_img, mask=mask, background_donor=bg_d, background_acceptor=bg_a, epsilon=1e-6
    )
    assert math.isnan(ratio_map[0, 0])
    assert math.isnan(ratio_map[1, 0])
    vals = np.array([1.0, 2.0, 3.0, 4.0])
    assert np.allclose(ratio_map[np.isfinite(ratio_map)], vals)
    assert stats["n_pixels"] == 4
    assert stats["mean"] == pytest.approx(float(np.mean(vals)))
    assert stats["median"] == pytest.approx(float(np.median(vals)))
    assert stats["std"] == pytest.approx(float(np.std(vals)))
    assert stats["p10"] == pytest.approx(float(np.percentile(vals, 10.0)))
    assert stats["p90"] == pytest.approx(float(np.percentile(vals, 90.0)))

    # Empty valid set returns NaN stats and n_pixels=0
    empty_mask = np.zeros_like(d_img, dtype=bool)
    r_empty, s_empty = compute_fret_ratio(d_img, a_img, mask=empty_mask)
    assert np.all(np.isnan(r_empty))
    assert s_empty["n_pixels"] == 0
    assert math.isnan(s_empty["mean"])


def test_compute_fret_efficiency_both_modes():
    """compute_fret_efficiency recovers E=0.35 (photobleaching) and E=0.25 (sensitized emission)."""
    # 1. Acceptor photobleaching: E = 1 - I_pre / I_post = 0.35
    donor_post = np.full((16, 16), 200.0, dtype=np.float64)
    donor_post[:4, :] = 0.0  # background region <= epsilon
    donor_pre = 0.65 * donor_post  # 1 - 0.65 = 0.35
    mask = np.ones((16, 16), dtype=bool)
    mask[:, :4] = False

    e_ap, stats_ap = compute_fret_efficiency(
        donor_pre, donor_post, mode="acceptor_photobleaching", mask=mask
    )
    assert e_ap.shape == (16, 16)
    assert np.all(np.isnan(e_ap[:4, :]))
    assert np.all(np.isnan(e_ap[:, :4]))
    valid_ap = e_ap[4:, 4:]
    assert np.allclose(valid_ap, 0.35, atol=1e-12)
    assert stats_ap["n_pixels"] == 12 * 12
    assert stats_ap["mean"] == pytest.approx(0.35, abs=1e-12)
    assert stats_ap["median"] == pytest.approx(0.35, abs=1e-12)
    assert stats_ap["std"] == pytest.approx(0.0, abs=1e-12)
    assert stats_ap["p10"] == pytest.approx(0.35, abs=1e-12)
    assert stats_ap["p90"] == pytest.approx(0.35, abs=1e-12)

    # 2. Sensitized emission: E = Fc / (Fc + G * I_donor) = 0.25
    g_factor = 1.5
    donor = np.full((10, 10), 100.0, dtype=np.float64)
    # For E = 0.25: Fc / (Fc + 1.5 * 100) = 0.25 => Fc = 50.0
    fc = np.full((10, 10), 50.0, dtype=np.float64)
    imp_fc = ImagePlus("fc", ArrayPlanes(fc.astype(np.float32)), image_type=GRAY32)
    imp_d = ImagePlus("d", ArrayPlanes(donor.astype(np.float32)), image_type=GRAY32)

    e_se, stats_se = compute_fret_efficiency(
        imp_fc, imp_d, mode="sensitized_emission", g_factor=g_factor
    )
    assert np.allclose(e_se, 0.25, atol=1e-6)
    assert stats_se["n_pixels"] == 100
    assert stats_se["mean"] == pytest.approx(0.25, abs=1e-6)

    with pytest.raises(ValueError, match="mode"):
        compute_fret_efficiency(donor_pre, donor_post, mode="invalid_mode")
    with pytest.raises(ValueError, match="g_factor"):
        compute_fret_efficiency(fc, donor, mode="sensitized_emission", g_factor=0.0)


def test_fit_frap_recovery_accuracy_and_noise():
    """fit_frap_recovery recovers tau, half_time, and mobile_fraction within 2% and R^2 > 0.999."""
    true_i0 = 20.0
    true_amp = 64.0
    true_tau = 8.5
    true_pre = 100.0
    # mobile_fraction = 64 / (100 - 20) = 0.80
    expected_mf = true_amp / (true_pre - true_i0)
    expected_half = true_tau * math.log(2.0)

    times = np.linspace(0.0, 60.0, 121)
    clean_y = true_i0 + true_amp * (1.0 - np.exp(-times / true_tau))

    res_clean = fit_frap_recovery(times, clean_y, pre_bleach=true_pre)
    assert isinstance(res_clean, FrapFitResult)
    assert res_clean.r_squared > 0.999999
    assert res_clean.tau == pytest.approx(true_tau, rel=1e-6)
    assert res_clean.half_time == pytest.approx(expected_half, rel=1e-6)
    assert res_clean.i0 == pytest.approx(true_i0, abs=1e-6)
    assert res_clean.amplitude == pytest.approx(true_amp, abs=1e-6)
    assert res_clean.mobile_fraction == pytest.approx(expected_mf, rel=1e-6)
    assert res_clean.immobile_fraction == pytest.approx(1.0 - expected_mf, rel=1e-6)
    assert np.allclose(res_clean.fitted, clean_y, atol=1e-6)

    # With Gaussian noise and no pre_bleach provided (fallback A / (I0 + A))
    rng = np.random.default_rng(42)
    noisy_y = clean_y + rng.normal(0.0, 0.35, size=times.shape)
    res_noisy = fit_frap_recovery(times, noisy_y, pre_bleach=true_pre)
    assert res_noisy.r_squared > 0.999
    assert res_noisy.tau == pytest.approx(true_tau, rel=0.02)
    assert res_noisy.half_time == pytest.approx(expected_half, rel=0.02)
    assert res_noisy.mobile_fraction == pytest.approx(expected_mf, rel=0.02)
    assert res_noisy.immobile_fraction == pytest.approx(1.0 - res_noisy.mobile_fraction, abs=1e-12)

    res_no_pb = fit_frap_recovery(times, clean_y)
    assert res_no_pb.mobile_fraction == pytest.approx(true_amp / (true_i0 + true_amp), rel=1e-6)

    # Negative timestamps are shifted cleanly to start at 0
    shifted_times = times - 5.0
    res_shifted = fit_frap_recovery(shifted_times, clean_y, pre_bleach=true_pre)
    assert res_shifted.tau == pytest.approx(true_tau, rel=1e-6)
    assert res_shifted.r_squared > 0.999999


def test_fit_exponential_decay_mono_and_biexponential():
    """fit_exponential_decay accurately recovers mono- and bi-exponential lifetimes via VarPro."""
    times = np.linspace(0.0, 30.0, 151)

    # Mono-exponential decay
    c1, a1_true, tau1_true = 12.0, 150.0, 4.2
    y_mono = c1 + a1_true * np.exp(-times / tau1_true)
    res1 = fit_exponential_decay(times, y_mono, components=1)
    assert isinstance(res1, DecayFitResult)
    assert res1.components == 1
    assert len(res1.taus) == 1 and len(res1.amplitudes) == 1
    assert res1.taus[0] == pytest.approx(tau1_true, rel=1e-6)
    assert res1.amplitudes[0] == pytest.approx(a1_true, rel=1e-6)
    assert res1.offset == pytest.approx(c1, abs=1e-6)
    assert res1.tau_weighted == pytest.approx(tau1_true, rel=1e-6)
    assert res1.r_squared > 0.999999
    assert np.allclose(res1.fitted, y_mono, atol=1e-6)

    # Bi-exponential decay (tau1 < tau2) with noise
    c2 = 8.0
    a_fast, tau_fast = 120.0, 1.3
    a_slow, tau_slow = 80.0, 7.5
    y_bi_clean = c2 + a_fast * np.exp(-times / tau_fast) + a_slow * np.exp(-times / tau_slow)

    res2_clean = fit_exponential_decay(times, y_bi_clean, components=2)
    assert res2_clean.components == 2
    assert len(res2_clean.taus) == 2 and len(res2_clean.amplitudes) == 2
    assert res2_clean.taus[0] <= res2_clean.taus[1]
    assert res2_clean.taus[0] == pytest.approx(tau_fast, rel=1e-5)
    assert res2_clean.taus[1] == pytest.approx(tau_slow, rel=1e-5)
    assert res2_clean.amplitudes[0] == pytest.approx(a_fast, rel=1e-4)
    assert res2_clean.amplitudes[1] == pytest.approx(a_slow, rel=1e-4)
    assert res2_clean.offset == pytest.approx(c2, abs=1e-4)
    expected_tw = (a_fast * tau_fast + a_slow * tau_slow) / (a_fast + a_slow)
    assert res2_clean.tau_weighted == pytest.approx(expected_tw, rel=1e-5)
    assert res2_clean.r_squared > 0.999999

    rng = np.random.default_rng(99)
    y_bi_noisy = y_bi_clean + rng.normal(0.0, 0.35, size=times.shape)
    res2_noisy = fit_exponential_decay(times, y_bi_noisy, components=2)
    assert res2_noisy.taus[0] <= res2_noisy.taus[1]
    assert res2_noisy.r_squared > 0.999
    assert res2_noisy.taus[0] == pytest.approx(tau_fast, rel=0.05)
    assert res2_noisy.taus[1] == pytest.approx(tau_slow, rel=0.05)
    assert res2_noisy.tau_weighted == pytest.approx(expected_tw, rel=0.03)

    with pytest.raises(ValueError, match="components"):
        fit_exponential_decay(times, y_mono, components=3)
    with pytest.raises(ValueError, match="at least"):
        fit_exponential_decay([0.0, 1.0], [1.0, 0.5], components=1)
    assert spectral.__all__ is not None


def test_fit_param_stderr_matches_monte_carlo() -> None:
    """Gauss-Newton `param_stderr` matches 200-trial MC scatter within +/-30%."""
    # --- Mono-exponential decay: y = offset + A * exp(-t / tau) -------------
    t_decay = np.linspace(0.0, 10.0, 40)
    amp_true, tau_true, offset_true = 100.0, 2.5, 5.0
    clean_decay = offset_true + amp_true * np.exp(-t_decay / tau_true)

    for sigma in (1.0, 4.0):
        rng = np.random.default_rng(424242)
        taus: list[float] = []
        amps: list[float] = []
        se_tau: list[float] = []
        se_amp: list[float] = []
        for _ in range(200):
            noisy = clean_decay + rng.normal(0.0, sigma, size=t_decay.shape)
            res = fit_exponential_decay(t_decay, noisy, components=1)
            assert res.param_stderr is not None and res.covariance is not None
            assert res.covariance.shape == (3, 3)
            taus.append(res.taus[0])
            amps.append(res.amplitudes[0])
            se_tau.append(res.param_stderr["tau"])
            se_amp.append(res.param_stderr["amp_1"])
            # components == 1 aliases mirror the indexed keys exactly.
            assert res.param_stderr["tau"] == res.param_stderr["tau_1"]
            assert res.param_stderr["amplitude"] == res.param_stderr["amp_1"]
            assert math.isfinite(res.param_stderr["offset"])
            assert math.isfinite(res.param_stderr["tau_weighted"])
        assert float(np.mean(se_tau)) == pytest.approx(float(np.std(taus)), rel=0.30)
        assert float(np.mean(se_amp)) == pytest.approx(float(np.std(amps)), rel=0.30)

    # --- FRAP recovery: y = i0 + A * (1 - exp(-t / tau)) --------------------
    t_frap = np.linspace(0.0, 20.0, 40)
    i0_true, a_true, ftau_true, pre_bleach = 20.0, 60.0, 4.0, 100.0
    clean_frap = i0_true + a_true * (1.0 - np.exp(-t_frap / ftau_true))

    for sigma in (1.0, 3.0):
        rng = np.random.default_rng(99991)
        ftaus: list[float] = []
        mobiles: list[float] = []
        se_ftau: list[float] = []
        se_mobile: list[float] = []
        for _ in range(200):
            noisy = clean_frap + rng.normal(0.0, sigma, size=t_frap.shape)
            res_f = fit_frap_recovery(t_frap, noisy, pre_bleach=pre_bleach)
            assert res_f.param_stderr is not None and res_f.covariance is not None
            assert res_f.covariance.shape == (3, 3)
            ftaus.append(res_f.tau)
            mobiles.append(res_f.mobile_fraction)
            se_ftau.append(res_f.param_stderr["tau"])
            se_mobile.append(res_f.param_stderr["mobile_fraction"])
            # half_time = ln(2) * tau, and immobile = 1 - mobile.
            assert res_f.param_stderr["half_time"] == pytest.approx(
                math.log(2.0) * res_f.param_stderr["tau"], rel=1e-12
            )
            assert (
                res_f.param_stderr["immobile_fraction"]
                == res_f.param_stderr["mobile_fraction"]
            )
        assert float(np.mean(se_ftau)) == pytest.approx(float(np.std(ftaus)), rel=0.30)
        assert float(np.mean(se_mobile)) == pytest.approx(
            float(np.std(mobiles)), rel=0.30
        )


def test_fit_param_stderr_degenerate_inputs() -> None:
    """Ill-conditioned or saturated fits fall back to inf errors without raising."""
    # N == p for a mono-exponential decay (3 parameters, 3 points).
    res = fit_exponential_decay([0.0, 1.0, 2.0], [3.0, 2.0, 1.5], components=1)
    assert res.covariance is None
    assert res.param_stderr is not None
    assert all(math.isinf(v) for v in res.param_stderr.values())
    assert set(res.param_stderr) == {
        "offset",
        "tau_weighted",
        "amp_1",
        "tau_1",
        "amplitude",
        "tau",
    }

    # N == p for FRAP (3 parameters, 3 points).
    res_f = fit_frap_recovery([0.0, 1.0, 2.0], [1.0, 2.0, 2.5])
    assert res_f.covariance is None
    assert res_f.param_stderr is not None
    assert set(res_f.param_stderr) == {
        "i0",
        "amplitude",
        "tau",
        "half_time",
        "mobile_fraction",
        "immobile_fraction",
    }
    assert all(math.isinf(v) for v in res_f.param_stderr.values())

    # A perfectly flat trace keeps the fit finite and never raises.
    flat_t = np.linspace(0.0, 5.0, 12)
    res_flat = fit_frap_recovery(flat_t, np.full(flat_t.shape, 7.0))
    assert res_flat.param_stderr is not None
    assert all(v >= 0.0 for v in res_flat.param_stderr.values())

    # Bi-exponential stderr keys cover both components.
    t_bi = np.linspace(0.0, 12.0, 60)
    y_bi = 2.0 + 80.0 * np.exp(-t_bi / 0.7) + 40.0 * np.exp(-t_bi / 5.0)
    res_bi = fit_exponential_decay(t_bi, y_bi, components=2)
    assert res_bi.param_stderr is not None
    assert set(res_bi.param_stderr) == {
        "offset",
        "tau_weighted",
        "amp_1",
        "tau_1",
        "amp_2",
        "tau_2",
    }
    if res_bi.covariance is not None:
        assert res_bi.covariance.shape == (5, 5)


def test_nnls_active_set_resolves_huge_irreducible_residual_tie() -> None:
    """Exact residual-difference comparison beats SSE ties with huge negative channel."""
    from pyfiji.ext.spectral import _solve_nnls_fista

    m = np.array([[0.36, 0.35, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    y = np.array([[1.0], [0.0], [-1e9]], dtype=np.float64)
    x = _solve_nnls_fista(m, y, n_iter=200)
    assert x.shape == (3, 1)
    assert x[0, 0] == pytest.approx(1.0 / 0.36, rel=1e-12)
    assert x[1, 0] == 0.0
    assert x[2, 0] == 0.0
