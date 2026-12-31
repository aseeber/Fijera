"""21 analytical ground-truth and mathematical-invariant validation suites for Layer B.

Validates cleanroom Layer-B bioimaging algorithms (`colocalization`, `tracking`,
`deconvolution`, `smlm`, `morphometry`, `pathology`, `optical_flow`, `fourier`,
`timeseries`, `spectral`, `analysis3d`, `registration`, `segmentation`, `morphology3d`,
`volumes`, `stitching`, `denoise`, `filaments`, `profiling`, `classify`,
`auto_threshold`) against closed-form and brute-force
ground truths and mathematical invariants, plus optional `scipy`/`skimage` cross-checks guarded
with `pytest.importorskip`.
"""
from __future__ import annotations

import contextlib
import math

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import (
    analysis3d,
    auto_threshold,
    classify,
    colocalization,
    deconvolution,
    denoise,
    filaments,
    fourier,
    morphology3d,
    morphometry,
    optical_flow,
    pathology,
    profiling,
    registration,
    segmentation,
    smlm,
    spectral,
    stitching,
    timeseries,
    tracking,
    volumes,
)

# ---------------------------------------------------------------------------
# 1. Colocalization (Pearson, Manders, Li ICQ, Costes)
# ---------------------------------------------------------------------------


class TestColocalizationValidation:
    def test_pearson_exact_identities(self):
        yy, xx = np.mgrid[0:64, 0:64].astype(np.float64)
        ch1 = 20.0 + 15.0 * np.sin(2.0 * np.pi * xx / 16.0) + 10.0 * np.cos(2.0 * np.pi * yy / 16.0)

        # Positive linear transform -> r = +1
        assert colocalization.pearson_r(ch1, 2.5 * ch1 + 7.0) == pytest.approx(1.0, abs=1e-12)
        # Negative linear transform -> r = -1
        assert colocalization.pearson_r(ch1, -3.0 * ch1 + 200.0) == pytest.approx(-1.0, abs=1e-12)
        # Orthogonal sinusoids -> r = 0
        orth_a = np.sin(2.0 * np.pi * xx / 16.0)
        orth_b = np.cos(2.0 * np.pi * xx / 16.0)
        assert colocalization.pearson_r(orth_a, orth_b) == pytest.approx(0.0, abs=1e-12)

    def test_manders_m1_m2_and_thresholded_exact(self):
        # 4x4 grid with exact known overlaps
        ch1 = np.zeros((4, 4), dtype=np.float64)
        ch2 = np.zeros((4, 4), dtype=np.float64)
        # Overlap pixels (2 pixels): ch1=10, ch2=20 -> sum1_ov=20, sum2_ov=40
        ch1[0, 0:2] = 10.0
        ch2[0, 0:2] = 20.0
        # ch1-only pixels (2 pixels): ch1=10 -> total ch1 = 40, M1 = 20/40 = 0.5
        ch1[1, 0:2] = 10.0
        # ch2-only pixels (1 pixel): ch2=60 -> total ch2 = 100, M2 = 40/100 = 0.4
        ch2[2, 0] = 60.0
        # Sub-threshold background pixel: ch1=2, ch2=2
        ch1[3, 3] = 2.0
        ch2[3, 3] = 2.0

        # Add a pixel with ch1=10 (above t1=5) and ch2=3 (below t2=5) and one with ch1=3, ch2=20
        ch1[3, 0] = 3.0
        ch2[3, 0] = 20.0
        # Total ch1 = 20 + 20 + 2 + 3 = 45; total ch2 = 40 + 60 + 2 + 20 = 122
        m1_raw, m2_raw = colocalization.manders_coefficients(ch1, ch2, threshold1=0.0, threshold2=0.0)
        assert m1_raw == pytest.approx(25.0 / 45.0, abs=1e-12)
        assert m2_raw == pytest.approx(62.0 / 122.0, abs=1e-12)

        # Coloc 2 thresholded (joint_threshold=False): ch1 where ch2 > 5 -> 20+3=23; ch2 where ch1 > 5 -> 40
        tm1, tm2 = colocalization.manders_coefficients(ch1, ch2, threshold1=5.0, threshold2=5.0)
        assert tm1 == pytest.approx(23.0 / 45.0, abs=1e-12)
        assert tm2 == pytest.approx(40.0 / 122.0, abs=1e-12)

        # Joint threshold (both ch1 > 5 and ch2 > 5): numerator = 20 / 45, 40 / 122
        jm1, jm2 = colocalization.manders_coefficients(
            ch1, ch2, threshold1=5.0, threshold2=5.0, joint_threshold=True
        )
        assert jm1 == pytest.approx(20.0 / 45.0, abs=1e-12)
        assert jm2 == pytest.approx(40.0 / 122.0, abs=1e-12)

    def test_li_icq_bounds(self):
        rng = np.random.default_rng(101)
        x = rng.uniform(10.0, 200.0, size=(64, 64))
        assert colocalization.li_icq(x, x) == pytest.approx(0.5, abs=1e-12)
        assert colocalization.li_icq(x, 250.0 - x) == pytest.approx(-0.5, abs=1e-12)

        y_indep = rng.uniform(10.0, 200.0, size=(64, 64))
        icq_indep = colocalization.li_icq(x, y_indep)
        assert -0.05 <= icq_indep <= 0.05

    def test_costes_threshold_and_significance(self):
        rng = np.random.default_rng(202)
        h, w = 64, 64
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        ch1 = rng.normal(15.0, 2.0, size=(h, w))
        ch2 = rng.normal(12.0, 2.0, size=(h, w))
        for cy in (14, 32, 50):
            for cx in (14, 32, 50):
                spot = np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 2.5 ** 2))
                ch1 += 180.0 * spot
                ch2 += 140.0 * spot
        ch1 = np.clip(ch1, 0.0, None)
        ch2 = np.clip(ch2, 0.0, None)

        t1, t2, slope, _intercept = colocalization.costes_threshold(ch1, ch2)
        assert t1 > 10.0 and t2 > 8.0 and slope > 0.0

        p_coloc = colocalization.costes_significance(
            ch1, ch2, psf_radius=3, n_randomizations=40, seed=7
        )
        assert p_coloc >= 0.95

        noise1 = rng.uniform(0.0, 100.0, size=(h, w))
        noise2 = rng.uniform(0.0, 100.0, size=(h, w))
        p_noise = colocalization.costes_significance(
            noise1, noise2, psf_radius=3, n_randomizations=40, seed=7
        )
        assert p_noise < 0.95


# ---------------------------------------------------------------------------
# 2. Tracking (constant velocity, blink gap closing, ballistic MSD, subpixel)
# ---------------------------------------------------------------------------


class TestTrackingValidation:
    def test_subpixel_spot_centroid_accuracy(self):
        h, w = 64, 64
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        true_y, true_x = 27.37, 38.64
        img = (5.0 + 250.0 * np.exp(-((yy - true_y) ** 2 + (xx - true_x) ** 2) / (2.0 * 2.0 ** 2))).astype(
            np.float32
        )
        spots = tracking.detect_spots(img, radius=2.0, threshold=15.0, subpixel=True)
        assert len(spots) == 1
        assert abs(spots[0].y - true_y) < 0.1
        assert abs(spots[0].x - true_x) < 0.1

    def test_constant_velocity_gap_closing_and_ballistic_msd(self):
        n_frames, h, w = 10, 96, 96
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        vy, vx = 1.5, 2.0
        speed_true = math.hypot(vy, vx)
        y0, x0 = 18.25, 16.75

        stack = np.full((n_frames, h, w), 5.0, dtype=np.float32)
        for t in range(n_frames):
            if t == 4:
                # 1-frame blink gap
                continue
            cy = y0 + vy * t
            cx = x0 + vx * t
            stack[t] += (240.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * 1.8 ** 2))).astype(
                np.float32
            )

        tracks = tracking.track_spots(
            stack,
            radius=2.0,
            threshold=20.0,
            max_distance=6.0,
            max_gap_frames=1,
            min_track_length=5,
        )
        assert len(tracks) == 1
        tr = tracks[0]
        assert len(tr.spots) == n_frames - 1
        assert abs(tr.mean_speed - speed_true) < 0.15

        # Exact ballistic MSD(lag) = (v * dt * lag)^2 on an analytical noiseless Track
        dt = 0.5
        px = 0.25
        exact_spots = [
            tracking.Spot(id=t, frame=t, y=y0 + vy * t, x=x0 + vx * t, intensity=100.0)
            for t in range(n_frames)
        ]
        exact_track = tracking.link_tracks(exact_spots, max_distance=10.0)[0]
        lags, msd = tracking.compute_msd(exact_track, dt=dt, pixel_size=px)
        expected_msd = ((speed_true * px / dt) * lags) ** 2
        assert np.allclose(msd, expected_msd, rtol=1e-10, atol=1e-12)


# ---------------------------------------------------------------------------
# 3. Deconvolution (RL sharpening/FWHM/flux, TV denoising, high-SNR Wiener)
# ---------------------------------------------------------------------------


class TestDeconvolutionValidation:
    @staticmethod
    def _fwhm_1d(profile: np.ndarray) -> float:
        peak_idx = int(np.argmax(profile))
        half = 0.5 * (float(profile[peak_idx]) + float(np.min(profile)))
        left = peak_idx
        while left > 0 and profile[left] > half:
            left -= 1
        right = peak_idx
        while right < len(profile) - 1 and profile[right] > half:
            right += 1
        return float(right - left)

    def test_rl_sharpening_fwhm_and_flux_conservation(self):
        h, w = 64, 64
        truth = np.full((h, w), 1.0, dtype=np.float64)
        truth[32, 32] = 1000.0
        psf = deconvolution.gaussian_psf((15, 15), sigma=2.2)
        blurred = deconvolution.convolve_fft(truth, psf, boundary="reflect")

        deconv = deconvolution.deconvolve_rl(blurred, psf, iterations=25, boundary="reflect")
        assert float(np.max(deconv)) > 2.5 * float(np.max(blurred))
        assert self._fwhm_1d(deconv[32, :]) < self._fwhm_1d(blurred[32, :])
        # Total flux conserved within 1%
        assert float(np.sum(deconv)) == pytest.approx(float(np.sum(blurred)), rel=0.01)

    def test_rl_tv_noise_suppression_and_wiener_high_snr(self):
        rng = np.random.default_rng(303)
        h, w = 64, 64
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        truth = 20.0 + 180.0 * np.exp(-((yy - 32.0) ** 2 + (xx - 32.0) ** 2) / (2.0 * 4.0 ** 2))
        psf = deconvolution.gaussian_psf((11, 11), sigma=1.5)
        blurred = deconvolution.convolve_fft(truth, psf, boundary="reflect")

        # High-SNR Wiener recovery reduces RMSE vs blurred observation
        wiener = deconvolution.deconvolve_wiener(blurred, psf, balance=1e-4, boundary="reflect")
        rmse_blur = float(np.sqrt(np.mean((blurred - truth) ** 2)))
        rmse_wiener = float(np.sqrt(np.mean((wiener - truth) ** 2)))
        assert rmse_wiener < 0.25 * rmse_blur

        # TV regularization suppresses background noise amplification in RL
        noisy = np.clip(blurred + rng.normal(0.0, 3.0, size=(h, w)), 0.1, None)
        rl_plain = deconvolution.deconvolve_rl(noisy, psf, iterations=20, tv_weight=0.0)
        rl_tv = deconvolution.deconvolve_rl(noisy, psf, iterations=20, tv_weight=0.03)
        bg_mask = ((yy - 32.0) ** 2 + (xx - 32.0) ** 2) > 16.0 ** 2
        assert float(np.std(rl_tv[bg_mask])) < float(np.std(rl_plain[bg_mask]))


# ---------------------------------------------------------------------------
# 4. SMLM (noiseless fit, Mortensen/Thompson CRLB, blinking, RCC drift, FRC)
# ---------------------------------------------------------------------------


class TestSMLMValidation:
    @pytest.mark.parametrize("method", ["lsq", "wlsq", "mle"])
    def test_noiseless_gaussian_localization_precision(self, method: str):
        yy, xx = np.mgrid[0:11, 0:11].astype(np.float64)
        true_x, true_y, true_sig, photons, bg = 5.37, 4.62, 1.35, 2500.0, 12.0
        amp = photons / (2.0 * math.pi * true_sig * true_sig)
        patch = bg + amp * np.exp(-((xx - true_x) ** 2 + (yy - true_y) ** 2) / (2.0 * true_sig ** 2))
        em = smlm.fit_gaussian_emitter_2d(patch, initial_sigma=1.3, method=method)
        assert abs(em.x - true_x) < 0.05
        assert abs(em.y - true_y) < 0.05

    def test_poisson_rmse_vs_mortensen_thompson_crlb(self):
        rng = np.random.default_rng(404)
        yy, xx = np.mgrid[0:11, 0:11].astype(np.float64)
        true_x, true_y, sigma, photons, bg = 5.25, 5.40, 1.3, 1500.0, 15.0
        amp = photons / (2.0 * math.pi * sigma * sigma)
        expected = bg + amp * np.exp(-((xx - true_x) ** 2 + (yy - true_y) ** 2) / (2.0 * sigma * sigma))

        # Mortensen / Thompson 1D localization precision bound (pixel size a = 1)
        s_a2 = sigma * sigma + 1.0 / 12.0
        crlb_1d = math.sqrt(
            (s_a2 / photons) * (16.0 / 9.0 + (8.0 * math.pi * s_a2 * bg) / photons)
        )

        errs_x: list[float] = []
        reported_unc: list[float] = []
        for _ in range(200):
            noisy = rng.poisson(expected).astype(np.float64)
            em = smlm.fit_gaussian_emitter_2d(noisy, initial_sigma=sigma, method="mle")
            errs_x.append(em.x - true_x)
            reported_unc.append(em.uncertainty_xy)

        rmse_x = float(np.sqrt(np.mean(np.square(errs_x))))
        mean_unc = float(np.mean(reported_unc))
        # Empirical RMSE sits in a tight band around the Mortensen MLE CRLB
        assert 0.8 * crlb_1d <= rmse_x <= 1.4 * crlb_1d
        assert 0.85 * crlb_1d <= mean_unc <= 1.25 * crlb_1d

    def test_blink_merging_rcc_drift_and_frc(self):
        # Blink merging across 1 off-frame
        raw_emitters = [
            smlm.Emitter(frame=0, x=10.0, y=20.0, photons=500.0, background=10.0, sigma_x=1.2, sigma_y=1.2, uncertainty_xy=0.05, snr=20.0, chi_squared=1.0),
            smlm.Emitter(frame=2, x=10.1, y=20.05, photons=600.0, background=10.0, sigma_x=1.2, sigma_y=1.2, uncertainty_xy=0.04, snr=22.0, chi_squared=1.0),
            smlm.Emitter(frame=10, x=30.0, y=40.0, photons=700.0, background=10.0, sigma_x=1.2, sigma_y=1.2, uncertainty_xy=0.04, snr=25.0, chi_squared=1.0),
        ]
        merged = smlm.merge_blinking_emitters(raw_emitters, max_distance=0.5, max_off_frames=1)
        assert len(merged) == 2
        assert merged[0].detections == 2
        assert merged[0].photons == pytest.approx(1100.0, abs=1e-9)

        # RCC drift correction on structured multi-point constellation with known linear drift
        rng = np.random.default_rng(405)
        n_frames = 50
        anchors = np.array(
            [[16.0, 16.0], [16.0, 48.0], [48.0, 16.0], [48.0, 48.0], [32.0, 32.0], [24.0, 40.0]],
            dtype=np.float64,
        )
        drift_emitters: list[smlm.Emitter] = []
        true_drift_x = np.linspace(0.0, 2.0, n_frames)
        true_drift_y = np.linspace(0.0, -1.5, n_frames)
        for f in range(n_frames):
            for ay, ax in anchors:
                drift_emitters.append(
                    smlm.Emitter(
                        frame=f,
                        x=float(ax + true_drift_x[f] + rng.normal(0.0, 0.03)),
                        y=float(ay + true_drift_y[f] + rng.normal(0.0, 0.03)),
                        photons=1000.0,
                        background=10.0,
                        sigma_x=1.2,
                        sigma_y=1.2,
                        uncertainty_xy=0.05,
                        snr=25.0,
                        chi_squared=1.0,
                    )
                )

        corrected, est_drift = smlm.correct_smlm_drift(
            drift_emitters, n_bins=5, pixel_size_hist=0.2, max_shift=5.0
        )
        assert est_drift.shape == (n_frames, 2)
        # `est_drift` has columns `(drift_x, drift_y)` anchored at frame 0
        dx_err = est_drift[:, 0] - true_drift_x
        dy_err = est_drift[:, 1] - true_drift_y
        dx_err -= np.mean(dx_err)
        dy_err -= np.mean(dy_err)
        assert float(np.sqrt(np.mean(dx_err ** 2))) < 0.15
        assert float(np.sqrt(np.mean(dy_err ** 2))) < 0.15

        # FRC sanity on corrected localizations
        frc = smlm.fourier_ring_correlation(corrected, pixel_size=0.25, shape=(256, 256), seed=42)
        assert math.isfinite(frc.resolution) and frc.resolution > 0.0
        assert frc.frc_curve[0] > 0.5


# ---------------------------------------------------------------------------
# 5. Morphometry (Euler characteristic, local thickness 2D/3D, fractal dim)
# ---------------------------------------------------------------------------


class TestMorphometryValidation:
    def test_euler_characteristic_analytical_topologies(self):
        # 2D solid disk -> chi = 1
        yy, xx = np.mgrid[0:32, 0:32]
        disk = (yy - 16) ** 2 + (xx - 16) ** 2 <= 8 ** 2
        assert morphometry.euler_characteristic(disk) == 1

        # 2D annulus (1 hole) -> chi = 0
        annulus = disk & (((yy - 16) ** 2 + (xx - 16) ** 2) > 3 ** 2)
        assert morphometry.euler_characteristic(annulus) == 0

        # 3D solid ball -> chi = 1
        zz, yy3, xx3 = np.mgrid[0:24, 0:24, 0:24]
        ball = (zz - 12) ** 2 + (yy3 - 12) ** 2 + (xx3 - 12) ** 2 <= 7 ** 2
        assert morphometry.euler_characteristic(ball) == 1

        # 3D spherical shell (1 enclosed cavity) -> chi = 2 (6-connected solid shell)
        shell = ball & (((zz - 12) ** 2 + (yy3 - 12) ** 2 + (xx3 - 12) ** 2) > 3 ** 2)
        assert morphometry.euler_characteristic(shell, connectivity=6) == 2

        # 3D torus (1 tunnel) -> chi = 0
        R, r_tube = 7.0, 2.5
        rad_xy = np.sqrt((yy3 - 12.0) ** 2 + (xx3 - 12.0) ** 2)
        torus = (rad_xy - R) ** 2 + (zz - 12.0) ** 2 <= r_tube ** 2
        assert morphometry.euler_characteristic(torus, connectivity=6) == 0

        # 3 disjoint 3D balls -> chi = 3
        disjoint = np.zeros((20, 20, 48), dtype=bool)
        z3, y3, x3 = np.mgrid[0:20, 0:20, 0:48]
        for cx in (8, 24, 40):
            disjoint |= (z3 - 10) ** 2 + (y3 - 10) ** 2 + (x3 - cx) ** 2 <= 4 ** 2
        assert morphometry.euler_characteristic(disjoint) == 3

    def test_local_thickness_2d_and_3d_exact_diameters(self):
        # 2D disk of radius R=10 -> interior diameter ≈ 2R = 20
        yy, xx = np.mgrid[0:48, 0:48]
        disk = (yy - 24) ** 2 + (xx - 24) ** 2 <= 10 ** 2
        th_disk = morphometry.local_thickness_2d(disk)
        assert abs(float(th_disk[24, 24]) - 20.0) <= 2.1

        # 2D horizontal strip of width W=9 (odd width so center EDT = 5 -> diam ~10 or 9)
        strip = np.zeros((40, 64), dtype=bool)
        strip[16:25, 8:56] = True  # height = 9 pixels
        th_strip = morphometry.local_thickness_2d(strip)
        interior_mean = float(np.mean(th_strip[16:25, 20:44]))
        assert abs(interior_mean - 9.0) <= 1.2

        # 3D sphere of radius R=6 -> center diameter ≈ 2R = 12
        zz, yy3, xx3 = np.mgrid[0:24, 0:24, 0:24]
        sphere = (zz - 12) ** 2 + (yy3 - 12) ** 2 + (xx3 - 12) ** 2 <= 6 ** 2
        th_sphere = morphometry.local_thickness_3d(sphere)
        assert abs(float(th_sphere[12, 12, 12]) - 12.0) <= 2.1

    def test_fractal_dimension_line_vs_filled_square(self):
        line = np.zeros((128, 128), dtype=bool)
        line[64, 8:120] = True
        fd_line = morphometry.fractal_lacunarity(line, box_sizes=[2, 4, 8, 16, 32])
        assert 0.9 <= fd_line.fractal_dimension <= 1.15

        # Grid-aligned filled square (96x96 = 3*32) has exact box-counting dimension 2.0
        square = np.zeros((128, 128), dtype=bool)
        square[0:96, 0:96] = True
        fd_square = morphometry.fractal_lacunarity(square, box_sizes=[2, 4, 8, 16, 32])
        assert 1.95 <= fd_square.fractal_dimension <= 2.05


# ---------------------------------------------------------------------------
# 6. Pathology (Beer-Lambert, Ruifrok-Johnston, Macenko, H-score)
# ---------------------------------------------------------------------------


class TestPathologyValidation:
    def test_beer_lambert_roundtrip_and_ruifrok_unmixing(self):
        rng = np.random.default_rng(606)
        rgb = rng.integers(15, 245, size=(32, 32, 3), dtype=np.uint8)
        od = pathology.rgb_to_optical_density(rgb, white_level=255.0)
        rgb_back = pathology.optical_density_to_rgb(od, white_level=255.0)
        assert float(np.max(np.abs(rgb_back.astype(np.float64) - rgb.astype(np.float64)))) <= 1.0

        # Canonical Ruifrok-Johnston H&E exact concentration recovery
        v_h = np.array([0.644211, 0.716556, 0.266844], dtype=np.float64)
        v_h /= np.linalg.norm(v_h)
        v_e = np.array([0.092789, 0.954111, 0.283111], dtype=np.float64)
        v_e /= np.linalg.norm(v_e)
        c_h_true = np.full((32, 32), 0.7, dtype=np.float64)
        c_e_true = np.full((32, 32), 0.4, dtype=np.float64)
        od_syn = c_h_true[:, :, None] * v_h + c_e_true[:, :, None] * v_e
        rgb_syn = pathology.optical_density_to_rgb(od_syn, white_level=255.0)

        res = pathology.unmix_stains(rgb_syn, stain="H&E", nonneg=True)
        assert float(np.mean(res.concentrations[0])) == pytest.approx(0.7, abs=0.03)
        assert float(np.mean(res.concentrations[1])) == pytest.approx(0.4, abs=0.03)

    def test_macenko_angular_error_and_exact_hscore(self):
        rng = np.random.default_rng(607)
        h, w = 64, 64
        v1 = np.array([0.650, 0.704, 0.286], dtype=np.float64)
        v1 /= np.linalg.norm(v1)
        v2 = np.array([0.268, 0.570, 0.776], dtype=np.float64)
        v2 /= np.linalg.norm(v2)

        # Span diverse concentration ratios between v1 and v2
        c1 = rng.uniform(0.02, 1.1, size=(h, w))
        c2 = rng.uniform(0.02, 1.1, size=(h, w))
        # Ensure pure-ish corners exist
        c1[:16, :16] = 0.9
        c2[:16, :16] = 0.01
        c1[48:, 48:] = 0.01
        c2[48:, 48:] = 0.9
        od = c1[:, :, None] * v1 + c2[:, :, None] * v2
        rgb = pathology.optical_density_to_rgb(od, white_level=255.0)

        est = pathology.estimate_stain_vectors_macenko(rgb)
        # Match estimated vectors (first two rows) to (v1, v2) in either order
        e0, e1 = est[0] / np.linalg.norm(est[0]), est[1] / np.linalg.norm(est[1])
        ang_direct = max(
            math.degrees(math.acos(np.clip(abs(float(np.dot(e0, v1))), 0.0, 1.0))),
            math.degrees(math.acos(np.clip(abs(float(np.dot(e1, v2))), 0.0, 1.0))),
        )
        ang_swap = max(
            math.degrees(math.acos(np.clip(abs(float(np.dot(e0, v2))), 0.0, 1.0))),
            math.degrees(math.acos(np.clip(abs(float(np.dot(e1, v1))), 0.0, 1.0))),
        )
        assert min(ang_direct, ang_swap) < 5.0

        # Exact analytical H-score: 4 nuclei with grades 0, 1+, 2+, 3+ -> H = 0*25 + 1*25 + 2*25 + 3*25 = 150
        nuclei = np.zeros((h, w), dtype=np.int32)
        c_h = np.full((h, w), 0.1, dtype=np.float64)
        c_d = np.full((h, w), 0.02, dtype=np.float64)
        for idx, (y0, x0, dab_val) in enumerate(
            ((8, 8, 0.05), (8, 36, 0.25), (36, 8, 0.45), (36, 36, 0.85)), start=1
        ):
            nuclei[y0 : y0 + 16, x0 : x0 + 16] = idx
            c_h[y0 : y0 + 16, x0 : x0 + 16] = 0.6
            c_d[y0 : y0 + 16, x0 : x0 + 16] = dab_val
        rgb_hs = pathology.optical_density_to_rgb(
            c_h[:, :, None] * v1 + c_d[:, :, None] * v2, white_level=255.0
        )
        hs = pathology.quantify_stain_hscore(
            rgb_hs, nuclei, stain="H-DAB", thresholds=(0.15, 0.35, 0.60)
        )
        assert 0.0 <= hs.h_score <= 300.0
        assert hs.h_score == pytest.approx(150.0, abs=1e-9)
        assert hs.positive_fraction == pytest.approx(0.75, abs=1e-9)


# ---------------------------------------------------------------------------
# 7. Optical Flow (subpixel shift recovery & analytical flow kinematics)
# ---------------------------------------------------------------------------


class TestOpticalFlowValidation:
    def test_subpixel_uniform_shift_lk_pyramid_and_piv(self):
        h, w = 64, 64
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
        rng = np.random.default_rng(707)
        blobs = [
            (
                float(rng.uniform(6.0, 58.0)),
                float(rng.uniform(6.0, 58.0)),
                float(rng.uniform(2.5, 5.0)),
                float(rng.uniform(40.0, 120.0)),
            )
            for _ in range(36)
        ]

        def _tex(y: np.ndarray, x: np.ndarray) -> np.ndarray:
            out = np.full_like(y, 20.0)
            for cy, cx, sig, amp in blobs:
                out += amp * np.exp(-((y - cy) ** 2 + (x - cx) ** 2) / (2.0 * sig ** 2))
            return out

        dy_true, dx_true = 0.65, -0.85
        f0 = _tex(yy, xx)
        f1 = _tex(yy - dy_true, xx - dx_true)

        lk = optical_flow.optical_flow_lk(f0, f1, window_radius=4, sigma=1.0)
        assert abs(float(np.median(lk[0, 12:-12, 12:-12])) - dy_true) < 0.15
        assert abs(float(np.median(lk[1, 12:-12, 12:-12])) - dx_true) < 0.15

        dy_big, dx_big = 2.35, -1.75
        f1_big = _tex(yy - dy_big, xx - dx_big)
        pyr = optical_flow.optical_flow_pyramid(f0, f1_big, levels=3, window_radius=4, warp_iters=3)
        assert abs(float(np.median(pyr[0, 14:-14, 14:-14])) - dy_big) < 0.15
        assert abs(float(np.median(pyr[1, 14:-14, 14:-14])) - dx_big) < 0.15

        piv = optical_flow.piv_flow(f0, f1_big, block_size=16, overlap=8, search_radius=6, upsample=True)
        assert abs(float(np.median(piv.vy)) - dy_big) < 0.15
        assert abs(float(np.median(piv.vx)) - dx_big) < 0.15

    def test_analytical_flow_kinematics(self):
        h, w = 32, 32
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)

        # 1. Uniform translation -> div = 0, curl = 0
        f_trans = np.stack([np.full((h, w), 2.5), np.full((h, w), -1.2)], axis=0)
        k_trans = optical_flow.flow_kinematics(f_trans)
        assert np.allclose(k_trans.divergence, 0.0, atol=1e-12)
        assert np.allclose(k_trans.curl, 0.0, atol=1e-12)

        # 2. Pure isotropic dilation: vx = c*x, vy = c*y -> div = 2c, curl = 0
        c = 0.35
        f_dil = np.stack([c * yy, c * xx], axis=0)
        k_dil = optical_flow.flow_kinematics(f_dil)
        assert np.allclose(k_dil.divergence[2:-2, 2:-2], 2.0 * c, atol=1e-12)
        assert np.allclose(k_dil.curl[2:-2, 2:-2], 0.0, atol=1e-12)

        # 3. Rigid rotation: vx = -w_rot*y, vy = +w_rot*x -> div = 0, curl = 2*w_rot
        w_rot = 0.4
        f_rot = np.stack([w_rot * xx, -w_rot * yy], axis=0)
        k_rot = optical_flow.flow_kinematics(f_rot)
        assert np.allclose(k_rot.divergence[2:-2, 2:-2], 0.0, atol=1e-12)
        assert np.allclose(k_rot.curl[2:-2, 2:-2], 2.0 * w_rot, atol=1e-12)


# ---------------------------------------------------------------------------
# 8. Fourier (à trous, FLIM phasor universal semicircle, TIE phase, destriping)
# ---------------------------------------------------------------------------


class TestFourierValidation:
    def test_atrous_exact_reconstruction_and_destriping(self):
        rng = np.random.default_rng(808)
        img = rng.normal(100.0, 20.0, size=(64, 64))
        details, residual = fourier.atrous_decompose_2d(img, scales=4)
        recon = fourier.atrous_reconstruct_2d(details, residual)
        assert np.allclose(recon, img, atol=1e-12)

        # Directional horizontal stripe suppression
        yy, xx = np.mgrid[0:96, 0:96].astype(np.float64)
        clean = 50.0 + 90.0 * np.exp(-((yy - 48.0) ** 2 + (xx - 48.0) ** 2) / (2.0 * 14.0 ** 2))
        striped = clean + 30.0 * np.sin(2.0 * np.pi * yy / 6.0)
        destriped = fourier.destripe_fourier_2d(striped, angle_deg=0.0, sigma_perp=3.0, sigma_parallel=0.5)
        err_before = float(np.std(striped - clean))
        err_after = float(np.std(destriped - clean))
        assert err_after < 0.25 * err_before

    def test_phasor_universal_semicircle_and_tie_phase(self):
        # Single-exponential FLIM decays lie on universal semicircle (g - 0.5)^2 + s^2 = 0.25
        n_bins = 512
        freq_mhz = 80.0
        period_ns = 1000.0 / freq_mhz
        t_ns = np.arange(n_bins, dtype=np.float64) * (period_ns / n_bins)
        omega = 2.0 * math.pi * freq_mhz * 1e-3  # rad/ns

        for tau_true in (1.0, 2.5, 5.0):
            # Periodic sum of exponential decay to match exact continuous FLIM repetition
            decay = np.exp(-t_ns / tau_true) / (1.0 - math.exp(-period_ns / tau_true))
            stack = np.broadcast_to(decay[:, None, None], (n_bins, 8, 8)).copy()
            ph = fourier.compute_phasor(stack, harmonic=1, frequency_mhz=freq_mhz)
            g_val = float(np.mean(ph.g))
            s_val = float(np.mean(ph.s))
            g_exact = 1.0 / (1.0 + (omega * tau_true) ** 2)
            s_exact = (omega * tau_true) / (1.0 + (omega * tau_true) ** 2)
            assert abs(g_val - g_exact) < 0.01
            assert abs(s_val - s_exact) < 0.01
            assert abs((g_val - 0.5) ** 2 + s_val ** 2 - 0.25) < 0.01
            assert abs(float(np.mean(ph.tau_phase_ns)) - tau_true) < 0.1

        # Smooth TIE phase recovery from analytical defocus planes
        h, w = 64, 64
        px_um = 0.5
        wavelength_um = 0.55
        dz = 0.5
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float64) * px_um
        y0, x0 = 0.5 * h * px_um, 0.5 * w * px_um
        sigma_um = 6.0
        r2 = (yy - y0) ** 2 + (xx - x0) ** 2
        phi_true = 1.2 * np.exp(-r2 / (2.0 * sigma_um ** 2))
        lap_phi = phi_true * ((r2 - 2.0 * sigma_um ** 2) / (sigma_um ** 4))

        i_zero = np.ones((h, w), dtype=np.float64)
        didz = -(wavelength_um / (2.0 * math.pi)) * i_zero * lap_phi
        i_plus = i_zero + dz * didz
        i_minus = i_zero - dz * didz

        phi_rec = fourier.retrieve_phase_tie(
            i_minus, i_zero, i_plus, dz=dz, wavelength_um=wavelength_um, pixel_size_um=px_um, regularization=1e-4
        )
        # Compare zero-mean phase correlation and peak amplitude
        p_t = phi_true - float(np.mean(phi_true))
        p_r = phi_rec - float(np.mean(phi_rec))
        corr = float(np.corrcoef(p_t.ravel(), p_r.ravel())[0, 1])
        assert corr > 0.995
        rel_err = float(np.linalg.norm(p_r - p_t) / np.linalg.norm(p_t))
        assert rel_err < 0.08


# ---------------------------------------------------------------------------
# 9. Timeseries (bleach recovery, dF/F0, AR(1) spikes, lagged correlation)
# ---------------------------------------------------------------------------


class TestTimeseriesValidation:
    def test_photobleaching_dff_ar1_and_lag_recovery(self):
        # 1. Exponential photobleaching recovery (< 2% drift)
        n_t = 50
        t = np.arange(n_t, dtype=np.float64)
        decay = 300.0 * np.exp(-t / 25.0) + 40.0
        stack = np.broadcast_to(decay[:, None, None], (n_t, 16, 16)).astype(np.float64).copy()
        res = timeseries.correct_bleaching(stack, method="exponential")
        means_after = res.frame_means_after
        drift_pct = 100.0 * float(np.max(np.abs(means_after - means_after[0]))) / float(means_after[0])
        assert drift_pct < 2.0

        # 2. Exact prestimulus compute_dff
        trace = np.full(40, 100.0, dtype=np.float64)
        trace[20:25] = 150.0
        dff_pre = timeseries.compute_dff(trace, method="prestimulus", baseline_frames=10)
        assert np.allclose(dff_pre["f0"], 100.0, atol=1e-12)
        assert np.allclose(dff_pre["dff"][20:25], 0.5, atol=1e-12)
        assert np.allclose(dff_pre["dff"][:20], 0.0, atol=1e-12)

        # 3. AR(1) calcium spike recovery
        n_frames = 100
        gamma = 0.85
        true_spikes = np.zeros(n_frames, dtype=np.float64)
        true_spikes[[15, 50, 80]] = [2.0, 1.5, 2.5]
        cal = np.zeros(n_frames, dtype=np.float64)
        for k in range(n_frames):
            cal[k] = (gamma * cal[k - 1] if k > 0 else 0.0) + true_spikes[k]
        denoised, s_hat = timeseries.deconvolve_calcium_ar1(cal, gamma=gamma, lam=0.01, max_iter=300)
        assert np.allclose(denoised, cal, atol=0.05)
        top3 = sorted(np.argsort(s_hat)[-3:].tolist())
        assert top3 == [15, 50, 80]

        # 4. Lagged cross-correlation exact lag recovery
        rng = np.random.default_rng(909)
        base = rng.normal(0.0, 1.0, size=120)
        lag_true = 4
        shifted = np.roll(base, lag_true)
        shifted[:lag_true] = 0.0
        corr_res = timeseries.correlate_traces(np.vstack([base, shifted]), max_lag=8)
        assert int(corr_res["lag_matrix"][0, 1]) == lag_true
        assert int(corr_res["lag_matrix"][1, 0]) == -lag_true
        assert float(corr_res["peak_correlation"][0, 1]) > 0.95


# ---------------------------------------------------------------------------
# 10. Spectral (NNLS unmixing, FRAP tau/MF, exact FRET efficiency)
# ---------------------------------------------------------------------------


class TestSpectralValidation:
    def test_nnls_unmixing_frap_and_fret(self):
        # 1. Exact NNLS spectral unmixing
        mixing = np.array(
            [
                [0.80, 0.15, 0.05],
                [0.10, 0.75, 0.15],
                [0.05, 0.20, 0.75],
            ],
            dtype=np.float64,
        )  # (C=3, K=3)
        true_conc = np.zeros((3, 16, 16), dtype=np.float64)
        true_conc[0, :8, :] = 120.0
        true_conc[1, 8:, :8] = 90.0
        true_conc[2, :, 8:] = 60.0
        observed = np.tensordot(mixing, true_conc, axes=([1], [0]))

        unmixed, rms = spectral.unmix_spectral(observed, mixing, method="nnls", n_iter=300)
        assert rms < 1e-4
        assert np.allclose(unmixed, true_conc, atol=1e-2)

        # 2. Single-exponential FRAP tau & mobile fraction (< 1% error)
        times = np.linspace(0.0, 40.0, 81)
        pre_bleach = 100.0
        i0 = 20.0
        mf_true = 0.75
        amp_true = mf_true * (pre_bleach - i0)  # 60.0
        tau_true = 6.5
        intensities = i0 + amp_true * (1.0 - np.exp(-times / tau_true))

        frap = spectral.fit_frap_recovery(times, intensities, pre_bleach=pre_bleach)
        assert abs(frap.tau - tau_true) / tau_true < 0.01
        assert abs(frap.mobile_fraction - mf_true) / mf_true < 0.01
        assert frap.r_squared > 0.9999

        # 3. Exact FRET efficiency E = 1 - I_pre / I_post
        i_pre = np.full((16, 16), 70.0, dtype=np.float64)
        i_post = np.full((16, 16), 100.0, dtype=np.float64)
        e_map, stats = spectral.compute_fret_efficiency(
            i_pre, i_post, mode="acceptor_photobleaching"
        )
        assert np.allclose(e_map, 0.30, atol=1e-12)
        assert stats["mean"] == pytest.approx(0.30, abs=1e-12)


# ---------------------------------------------------------------------------
# 11. 3D analysis (anisotropic distances, calibrated objects, watershed)
# ---------------------------------------------------------------------------


class TestAnalysis3DAnalytical:
    def test_anisotropic_distances_to_nearest_background_voxel(self):
        spacing = (2.5, 1.25, 0.5)
        mask = np.ones((5, 7, 9), dtype=bool)
        # Sparse background forces oblique distances across multiple slices.
        background = np.array([(0, 1, 7), (2, 5, 2), (4, 0, 3), (4, 6, 8)])
        mask[tuple(background.T)] = False
        coords = np.indices(mask.shape).transpose(1, 2, 3, 0)
        offsets = (coords[..., None, :] - background) * spacing
        expected = np.linalg.norm(offsets, axis=-1).min(axis=-1)

        distances = analysis3d.distance_transform_3d(mask, spacing=spacing)
        np.testing.assert_allclose(distances, expected, rtol=1e-7, atol=0)

    def test_cuboid_and_l_shaped_prism(self):
        expected = np.zeros((8, 9, 12), dtype=np.int32)
        expected[1:3, 1:4, 2:6] = 1
        expected[4:7, 5:8, 8] = 2
        expected[4:7, 7, 9:11] = 2

        labels, count = analysis3d.label_objects_3d(expected > 0)
        assert count == 2
        np.testing.assert_array_equal(labels, expected)

        # Each voxel occupies 0.75 µm³. Each L has five sites with y and x sums 32 and 43.
        rows = analysis3d.measure_objects_3d(labels, spacing=(2.0, 0.75, 0.5), unit="um")
        assert [row["label"] for row in rows] == [1, 2]
        for row, voxels, centroid, bbox in (
            (rows[0], 2 * 3 * 4, (1.5, 2, 3.5), (1, 1, 2, 3, 4, 6)),
            (rows[1], 3 * 5, (5, 32 / 5, 43 / 5), (4, 5, 8, 7, 8, 11)),
        ):
            assert row["voxel_count"] == voxels
            assert row["volume"] == voxels * 0.75
            assert row["unit"] == "um"
            assert (row["centroid_z"], row["centroid_y"], row["centroid_x"]) == centroid
            assert row["bbox"] == bbox

    @pytest.mark.parametrize("radius", [5.0, 5.5])
    def test_watershed_splits_touching_spheres_at_bisector(self, radius):
        z, y, x = np.mgrid[:15, :15, :25]
        radial_sq = (z - 7) ** 2 + (y - 7) ** 2
        left = radial_sq + (x - 7) ** 2 <= radius**2
        right = radial_sq + (x - 17) ** 2 <= radius**2
        mask = left | right

        labels, count = analysis3d.watershed_3d(mask, min_distance=3.0)
        assert count == 2
        left_id, right_id = labels[7, 7, 7], labels[7, 7, 17]
        assert {left_id, right_id} == {1, 2}
        assert np.all(labels[~mask] == 0)
        assert np.all(labels[mask & (x < 12)] == left_id)
        assert np.all(labels[mask & (x > 12)] == right_id)
        # The contact point or disk at x=12 belongs to the basins, with no zero ridge.
        assert np.all(np.isin(labels[mask & (x == 12)], [left_id, right_id]))


# ---------------------------------------------------------------------------
# 12. Registration (Fourier translations, interpolation, physical displacement)
# ---------------------------------------------------------------------------


class TestRegistrationAnalytical:
    @staticmethod
    def _fourier_pair(dy, dx):
        # Odd dimensions avoid a self-conjugate Nyquist bin for fractional shifts.
        y, x = np.mgrid[:63, :75]
        u, v = 2 * np.pi * y / 63, 2 * np.pi * x / 75
        reference = 3 + np.cos(u) + np.sin(v) + 0.5 * np.cos(3 * u + 2 * v)
        fy = np.fft.fftfreq(63)[:, None]
        fx = np.fft.fftfreq(75)[None, :]
        phase = np.exp(-2j * np.pi * (fy * dy + fx * dx))
        moving = np.fft.ifft2(np.fft.fft2(reference) * phase).real
        return reference, moving

    def test_corrective_shift_and_linear_interpolation(self):
        reference, moving = self._fourier_pair(2.25, -3.5)
        correction = registration.estimate_shift(reference, moving, upsample_factor=40)
        assert correction == pytest.approx((-2.25, 3.5), abs=0.5 / 40)
        reverse = registration.estimate_shift(moving, reference, upsample_factor=40)
        assert reverse == pytest.approx((2.25, -3.5), abs=0.5 / 40)

        aligned = registration.apply_shift(moving, correction)
        # Linear interpolation error per axis is bounded by max |f''| / 8.
        # For these modes the sum is (5.5*(2π/63)² + 3*(2π/75)²)/8 < 0.01.
        np.testing.assert_allclose(aligned[:-3, 4:], reference[:-3, 4:], atol=0.01, rtol=0)
        assert np.all(aligned[-2:, :] == 0)
        assert np.all(aligned[:, :3] == 0)

    def test_stack_calibrated_displacement(self):
        reference, moving = self._fourier_pair(-2.25, 3.5)
        stack = api.from_numpy(np.stack([reference, moving]))
        api.set_calibration(stack, pixel_height=0.4, pixel_width=0.2, unit="um")
        aligned, shifts = registration.register_stack(stack, upsample_factor=40)
        assert shifts[0] == (0.0, 0.0)
        assert shifts[1] == pytest.approx((2.25, -3.5), abs=0.5 / 40)
        cal = aligned.calibration
        assert cal.get_unit() == "µm"
        # Observed drift is the negative of the correction, in (y, x) order.
        dy, dx = shifts[1]
        drift_um = (-dy * cal.pixel_height, -dx * cal.pixel_width)
        assert drift_um == pytest.approx((-0.9, 0.7))
        anchor, corrected = api.to_numpy(aligned)
        np.testing.assert_array_equal(anchor, reference.astype(np.float32))
        np.testing.assert_allclose(corrected[3:, :-4], reference[3:, :-4], atol=0.01, rtol=0)
        assert np.all(corrected[:2, :] == 0)
        assert np.all(corrected[:, -3:] == 0)

    def test_identity_and_constant_inputs(self):
        reference = np.arange(15 * 17, dtype=np.float32).reshape(15, 17)
        flat = np.full_like(reference, 42)
        zero = (0.0, 0.0)
        for a, b in ((reference, reference), (reference, flat), (flat, reference), (flat, flat)):
            assert registration.estimate_shift(a, b) == zero
        np.testing.assert_array_equal(registration.apply_shift(reference, zero), reference)
        frames = np.stack([flat, flat, np.zeros_like(flat)])
        aligned, shifts = registration.register_stack(api.from_numpy(frames))
        assert shifts == [zero, zero, zero]
        np.testing.assert_array_equal(api.to_numpy(aligned), frames)


# ---------------------------------------------------------------------------
# 13. Segmentation (point statistics, GLCM invariants, label expansion)
# ---------------------------------------------------------------------------

_RIPLEY_BOUNDS = (0.0, 100.0, 0.0, 150.0)


def _ripley_points(n_inside, n_outside, seed):
    """Uniform points in `_RIPLEY_BOUNDS` plus decoys strictly outside the window."""
    rng = np.random.default_rng(seed)
    inside = rng.uniform((0.0, 0.0), (100.0, 150.0), size=(n_inside, 2))
    outside = np.concatenate(
        [
            np.column_stack([rng.uniform(100.5, 140.0, n_outside // 2), rng.uniform(0, 150, n_outside // 2)]),
            np.column_stack([rng.uniform(0, 100, n_outside - n_outside // 2), rng.uniform(-30.0, -0.5, n_outside - n_outside // 2)]),
        ]
    )
    pts = np.concatenate([inside, outside])
    return pts[rng.permutation(len(pts))], inside


def _brute_ripley_k(pts, radii, bounds):
    """Independent O(N^2) reduced-sample (border) estimator of Ripley's K."""
    y0, y1, x0, x1 = bounds
    keep = (pts[:, 0] >= y0) & (pts[:, 0] <= y1) & (pts[:, 1] >= x0) & (pts[:, 1] <= x1)
    p = pts[keep]
    n = len(p)
    area = (y1 - y0) * (x1 - x0)
    out = []
    for r in radii:
        if n < 2 or r == 0.0:
            out.append(0.0)
            continue
        border = np.minimum.reduce([p[:, 0] - y0, y1 - p[:, 0], p[:, 1] - x0, x1 - p[:, 1]])
        focal = np.flatnonzero(border >= r)
        if focal.size == 0:
            out.append(math.nan)
            continue
        pairs = 0
        for i in focal:
            d = np.hypot(p[:, 0] - p[i, 0], p[:, 1] - p[i, 1])
            d[i] = np.inf
            pairs += int(np.count_nonzero(d <= r))
        out.append(area * pairs / ((n - 1) * focal.size))
    return np.array(out)


class TestSegmentationAnalytical:
    def test_ripley_k_hand_computed_window_and_edge_cases(self):
        bounds = (0.0, 10.0, 0.0, 10.0)
        pts = np.array([(5.0, 5.0), (5.0, 6.5), (9.5, 9.5), (50.0, 50.0)])
        radii = [0.0, 0.4, 1.6, 6.0]
        k, l_minus_r = segmentation.ripley_k(pts, radii, bounds=bounds)
        # r=1.6: focal = the two central points (edge distance 5, 3.5), each sees the other:
        # K = 100 * 2 / ((3 - 1) * 2) = 50. r=0.4: all 3 focal, no pairs. r=6: nobody is focal.
        assert k[0] == 0.0 and k[1] == 0.0
        assert k[2] == pytest.approx(50.0, abs=1e-12)
        assert math.isnan(k[3]) and math.isnan(l_minus_r[3])
        assert l_minus_r[2] == pytest.approx(math.sqrt(50.0 / math.pi) - 1.6, abs=1e-12)

        # Fewer than two in-window points -> zeros and L - r = -r, even with outside decoys.
        k1, l1 = segmentation.ripley_k(pts[[0, 3]], radii, bounds=bounds)
        np.testing.assert_array_equal(k1, np.zeros(4))
        np.testing.assert_array_equal(l1, -np.asarray(radii))
        empty_k, empty_l = segmentation.ripley_k(pts, [], bounds=bounds)
        assert empty_k.size == 0 and empty_l.size == 0

    def test_ripley_k_inclusive_radius_and_border_to_one_ulp(self):
        # The extra points set the grid origin and lie outside every focal set.
        # Both endpoints of the first pair are exactly r from the border.
        below, above = np.nextafter(2.0, [0.0, np.inf])
        pts = np.array([[0.0, 0.0]] * 300 + [
            [2.0, 10.0], [2.0, 12.0], [below, 20.0], [above, 22.0],
            [40.0, 2.0], [40.0, np.nextafter(4.0, np.inf)], [100.0, 150.0],
        ])
        radii = np.array([above, below, 2.0, 0.0, 60.0])
        expected = _brute_ripley_k(pts, radii, _RIPLEY_BOUNDS)
        k, lr = segmentation.ripley_k(pts, radii, bounds=_RIPLEY_BOUNDS)
        np.testing.assert_array_equal(k, expected)
        np.testing.assert_array_equal(lr, np.sqrt(expected / np.pi) - radii)
        assert k[2] == 15000.0 * 3 / (5 * (len(pts) - 1))

    @pytest.mark.parametrize("n_inside", [256, 257, 300, 2048, 2049, 2300])
    def test_ripley_k_matches_bruteforce_across_the_large_n_switch(self, n_inside):
        pts, _ = _ripley_points(n_inside, 40, seed=n_inside)
        radii = np.array([0.0, 1.0, 2.5, 6.0, 12.0, 49.0, 60.0])
        expected = _brute_ripley_k(pts, radii, _RIPLEY_BOUNDS)
        k, l_minus_r = segmentation.ripley_k(pts, radii, bounds=_RIPLEY_BOUNDS)
        assert k[0] == 0.0
        assert np.isfinite(k[1:6]).all() and math.isnan(k[6])  # 60 > half the 100-high window
        np.testing.assert_allclose(k, expected, rtol=1e-12, atol=0, equal_nan=True)
        finite = np.isfinite(k)
        np.testing.assert_allclose(
            l_minus_r[finite], np.sqrt(k[finite] / np.pi) - radii[finite], rtol=1e-12, atol=1e-12
        )
        # Dropping the outside decoys must not change anything.
        _, inside_only = _ripley_points(n_inside, 40, seed=n_inside)
        k_inside, _ = segmentation.ripley_k(inside_only, radii, bounds=_RIPLEY_BOUNDS)
        np.testing.assert_array_equal(k_inside, k)

    def test_nearest_neighbor_beyond_first_ring_beats_local_candidate(self):
        # Unit cells. The candidate in row 9 is farther than the one in row 12,
        # which lies just outside the first 3x3 neighborhood of the focal point.
        pts = np.random.default_rng(4).uniform(0.0, 20.0, size=(400, 2))
        pts[np.max(np.abs(pts - 10.0), axis=1) < 4.0] = 0.0
        pts[:5] = [[10.99, 10.5], [9.1, 10.5], [12.01, 10.5], [0, 0], [20, 20]]
        got = segmentation.nearest_neighbor_distances(pts)
        assert got[0] == pts[2, 0] - pts[0, 0]

    def test_nearest_neighbor_distances_large_n_matches_bruteforce(self):
        pts, _ = _ripley_points(2300, 0, seed=7)
        expected = np.empty(len(pts))
        for i in range(len(pts)):
            d = np.hypot(pts[:, 0] - pts[i, 0], pts[:, 1] - pts[i, 1])
            d[i] = np.inf
            expected[i] = d.min()
        got = segmentation.nearest_neighbor_distances(pts)
        np.testing.assert_allclose(got, expected, rtol=1e-12, atol=0)
        assert segmentation.nearest_neighbor_distances(np.empty((0, 2))).shape == (0,)
        assert segmentation.nearest_neighbor_distances([[3.0, 4.0]]).tolist() == [math.inf]
        np.testing.assert_array_equal(
            segmentation.nearest_neighbor_distances([[0.0, 0.0], [3.0, 4.0]]), [5.0, 5.0]
        )

    def test_clark_evans_index_donnelly_reference(self):
        pts, inside = _ripley_points(2300, 60, seed=11)
        y0, y1, x0, x1 = _RIPLEY_BOUNDS
        n = len(inside)
        nn = np.array(
            [
                np.delete(np.hypot(inside[:, 0] - p[0], inside[:, 1] - p[1]), i).min()
                for i, p in enumerate(inside)
            ]
        )
        area, perimeter = (y1 - y0) * (x1 - x0), 2 * ((y1 - y0) + (x1 - x0))
        expected_dist = 0.5 * math.sqrt(area / n) + (0.0514 + 0.0412 / math.sqrt(n)) * perimeter / n
        expected = nn.mean() / expected_dist
        got = segmentation.clark_evans_index(pts, bounds=_RIPLEY_BOUNDS)
        assert got == pytest.approx(expected, rel=1e-12)
        # Uniform random (CSR) is near 1; the decoys outside the window are dropped first.
        assert 0.95 < got < 1.05
        assert math.isnan(segmentation.clark_evans_index(pts[:1], bounds=_RIPLEY_BOUNDS))
        assert math.isnan(
            segmentation.clark_evans_index(np.array([[5.0, 5.0], [500.0, 5.0]]), bounds=_RIPLEY_BOUNDS)
        )

    def test_glcm_checkerboard_is_entirely_off_diagonal(self):
        yy, xx = np.mgrid[:16, :16]
        board = ((yy + xx) % 2).astype(np.float64)
        # levels=2: horizontal/vertical neighbours always differ -> p = [[0, .5], [.5, 0]].
        axial = segmentation.glcm_features(board, distances=(1,), angles=(0.0, 90.0), levels=2)
        assert axial["contrast"] == pytest.approx(1.0, abs=1e-12)
        assert axial["dissimilarity"] == pytest.approx(1.0, abs=1e-12)
        assert axial["homogeneity"] == pytest.approx(0.5, abs=1e-12)
        assert axial["asm"] == pytest.approx(0.5, abs=1e-12)
        assert axial["energy"] == pytest.approx(math.sqrt(0.5), abs=1e-12)
        assert axial["entropy"] == pytest.approx(math.log(2.0), abs=1e-12)
        assert axial["correlation"] == pytest.approx(-1.0, abs=1e-12)
        # With 32 levels the two populated bins are 0 and 31: contrast 31^2, dissimilarity 31.
        wide = segmentation.glcm_features(board, distances=(1,), angles=(0.0, 90.0), levels=32)
        assert wide["contrast"] == pytest.approx(31.0**2, abs=1e-9)
        assert wide["dissimilarity"] == pytest.approx(31.0, abs=1e-12)
        assert wide["homogeneity"] == pytest.approx(1.0 / (1.0 + 31.0**2), abs=1e-12)
        # Diagonal neighbours (45/135 deg) and distance 2 share parity -> purely diagonal GLCM.
        for kwargs in ({"distances": (1,), "angles": (45.0, 135.0)}, {"distances": (2,), "angles": (0.0, 90.0)}):
            same = segmentation.glcm_features(board, levels=2, **kwargs)
            assert same["contrast"] == 0.0 and same["dissimilarity"] == 0.0
            assert same["homogeneity"] == pytest.approx(1.0, abs=1e-12)
            assert same["correlation"] == pytest.approx(1.0, abs=1e-12)

    def test_glcm_constant_image_closed_form(self):
        feats = segmentation.glcm_features(np.full((9, 11), 7.0))
        assert feats == {
            "contrast": 0.0,
            "dissimilarity": 0.0,
            "homogeneity": 1.0,
            "asm": 1.0,
            "energy": 1.0,
            "correlation": 1.0,
            "entropy": 0.0,
        }

    @pytest.mark.parametrize(
        ("shape", "seeds"),
        [((11, 21), ((5, 3), (5, 17))), ((21, 11), ((3, 5), (17, 5)))],
    )
    @pytest.mark.parametrize("distance", [4.0, 8.0, math.inf])
    def test_expand_labels_splits_two_seeds_on_the_bisector(self, shape, seeds, distance):
        labels = np.zeros(shape, dtype=np.int32)
        labels[seeds[0]], labels[seeds[1]] = 1, 2
        grid = np.indices(shape).reshape(2, -1).T
        d1 = np.hypot(*(grid - np.array(seeds[0])).T).reshape(shape)
        d2 = np.hypot(*(grid - np.array(seeds[1])).T).reshape(shape)
        axis = int(np.argmax(np.abs(np.subtract(*seeds))))
        mid = (seeds[0][axis] + seeds[1][axis]) // 2
        coord = np.indices(shape)[axis]

        expanded = segmentation.expand_labels(labels, distance=distance)
        assert expanded.dtype == np.int32
        assert expanded[seeds[0]] == 1 and expanded[seeds[1]] == 2
        np.testing.assert_array_equal(d1 == d2, coord == mid)  # the bisector is the tie set
        assert np.all(expanded[coord < mid][d1[coord < mid] <= distance] == 1)
        assert np.all(expanded[coord > mid][d2[coord > mid] <= distance] == 2)
        assert np.all(expanded[coord < mid][d1[coord < mid] > distance] == 0)
        assert np.all(expanded[coord > mid][d2[coord > mid] > distance] == 0)
        tie = (coord == mid) & (np.minimum(d1, d2) <= distance)
        assert np.all(np.isin(expanded[tie], [1, 2]))
        assert np.all(expanded[(coord == mid) & ~tie] == 0)
        # An all-True mask takes the same exact-Voronoi path.
        masked = segmentation.expand_labels(labels, distance=distance, mask=np.ones(shape, bool))
        np.testing.assert_array_equal(masked, expanded)


# ---------------------------------------------------------------------------
# 14. Morphology 3D (structuring elements, gradients, surface area, open/close)
# ---------------------------------------------------------------------------


class TestMorphology3DAnalytical:
    @pytest.mark.parametrize(("radius", "count"), [(0, 1), (1, 7), (2, 33), (3, 123), (4, 257)])
    def test_ball_selem_is_the_exact_lattice_ball(self, radius, count):
        ball = morphology3d.ball_selem(radius)
        side = 2 * radius + 1
        assert ball.shape == (side,) * 3 and ball.dtype == np.dtype(bool)
        assert int(ball.sum()) == count  # Gauss-circle-problem counts of lattice points in a ball
        z, y, x = np.indices(ball.shape) - radius
        np.testing.assert_array_equal(ball, z * z + y * y + x * x <= radius * radius)
        for axis in range(3):  # inversion and axis-flip symmetric
            np.testing.assert_array_equal(ball, np.flip(ball, axis=axis))

    @pytest.mark.parametrize("radii", [(2, 3, 4), (4, 1, 2), (0, 2, 3), (3, 3, 3), (1, 0, 0)])
    def test_ellipsoid_selem_matches_integer_reference(self, radii):
        rz, ry, rx = radii
        ellipsoid = morphology3d.ellipsoid_selem(rz, ry, rx)
        assert ellipsoid.shape == (2 * rz + 1, 2 * ry + 1, 2 * rx + 1)
        z, y, x = np.indices(ellipsoid.shape)
        z, y, x = z - rz, y - ry, x - rx
        # (z/rz)^2 + (y/ry)^2 + (x/rx)^2 <= 1 cleared of denominators; a zero radius
        # collapses its axis to the single central plane.
        rzz, ryy, rxx = (max(r, 1) for r in radii)
        lhs = (z * ryy * rxx) ** 2 + (y * rzz * rxx) ** 2 + (x * rzz * ryy) ** 2
        expected = lhs <= (rzz * ryy * rxx) ** 2
        for axis, r in enumerate(radii):
            if r == 0:
                expected &= np.indices(ellipsoid.shape)[axis] == 0
        np.testing.assert_array_equal(ellipsoid, expected)
        for axis, r in enumerate(radii):  # the semi-axis end points are the extreme voxels
            tip = [rz, ry, rx]
            tip[axis] += r
            assert ellipsoid[tuple(tip)]
        np.testing.assert_array_equal(
            morphology3d.ellipsoid_selem(3, 3, 3), morphology3d.ball_selem(3)
        )

    @pytest.mark.parametrize("voxel_size", [(1.0, 1.0, 1.0), (3.0, 0.5, 1.25), (0.2, 4.0, 2.0)])
    def test_gradient_magnitude_of_linear_field_is_constant(self, voxel_size):
        vz, vy, vx = voxel_size
        a, b, c = 2.0, -3.0, 0.5
        z, y, x = np.indices((7, 9, 11)).astype(np.float64)
        # Physical-coordinate plane f = a*Z + b*Y + c*X sampled at Z = z*vz, ...; central and
        # one-sided differences are both exact for a linear field, borders included.
        field = a * z * vz + b * y * vy + c * x * vx
        got = morphology3d.gradient_magnitude_3d(field, voxel_size=voxel_size)
        np.testing.assert_allclose(got, math.sqrt(a * a + b * b + c * c), rtol=1e-12, atol=0)
        # In index space the same field has gradient (a*vz/vz, ...) scaled by 1/spacing.
        index_field = a * z + b * y + c * x
        indexed = morphology3d.gradient_magnitude_3d(index_field, voxel_size=voxel_size)
        expected = math.sqrt((a / vz) ** 2 + (b / vy) ** 2 + (c / vx) ** 2)
        np.testing.assert_allclose(indexed, expected, rtol=1e-12, atol=0)
        np.testing.assert_array_equal(
            morphology3d.gradient_magnitude_3d(np.full((4, 5, 6), 9.0)), np.zeros((4, 5, 6))
        )

    def test_surface_area_and_sphericity_scale_exactly(self):
        mask = np.zeros((9, 10, 11), dtype=bool)
        mask[2:5, 3:8, 1:7] = True  # 3 x 5 x 6 voxel box
        nz, ny, nx = 3, 5, 6
        voxel = (1.5, 0.75, 2.0)
        vz, vy, vx = voxel
        expected = 2 * (ny * nx * vy * vx + nz * nx * vz * vx + nz * ny * vz * vy)
        area = morphology3d.surface_area_3d(mask, voxel_size=voxel)
        assert area == pytest.approx(expected, rel=1e-14)
        volume = nz * ny * nx * vz * vy * vx
        for k in (0.5, 2.0, 7.0):
            scaled = morphology3d.surface_area_3d(mask, voxel_size=tuple(k * v for v in voxel))
            assert scaled == pytest.approx(k * k * area, rel=1e-12)  # S ~ k^2
            psi = morphology3d.sphericity_3d(volume, area)
            assert morphology3d.sphericity_3d(k**3 * volume, scaled) == pytest.approx(psi, rel=1e-12)

        # Voxel replication by an integer k multiplies every face by k^2 and the volume by k^3.
        cube = np.zeros((6, 6, 6), dtype=bool)
        cube[1:5, 1:5, 1:5] = True
        base = morphology3d.surface_area_3d(cube)
        assert base == 6 * 4 * 4
        for k in (2, 3):
            big = np.kron(cube, np.ones((k, k, k), dtype=bool))
            assert morphology3d.surface_area_3d(big) == k * k * base
        # A cube's Wadell sphericity is (pi / 6)^(1/3), independent of its side length.
        for side in (1, 4, 9):
            assert morphology3d.sphericity_3d(side**3, 6 * side**2) == pytest.approx(
                (math.pi / 6.0) ** (1.0 / 3.0), rel=1e-14
            )
        assert morphology3d.sphericity_3d(0.0, 10.0) == 0.0
        assert morphology3d.sphericity_3d(10.0, 0.0) == 0.0

    def test_surface_area_of_labels_counts_shared_faces_for_each_label(self):
        labels = np.zeros((4, 4, 8), dtype=np.int32)
        labels[1:3, 1:3, 1:3] = 1  # touching 2x2x2 cubes along x
        labels[1:3, 1:3, 3:5] = 2
        labels[0, 0, 7] = 3  # isolated single voxel
        areas = morphology3d.surface_area_3d(labels, voxel_size=(2.0, 1.0, 1.0))
        # 2x2x2 cube with voxel (2, 1, 1): z faces 2*4 * (1*1), y faces 2*4 * (2*1), x faces 2*4 * (2*1).
        cube_area = 8 * 1.0 + 8 * 2.0 + 8 * 2.0
        assert areas == {1: cube_area, 2: cube_area, 3: 2 * (1.0 + 2.0 + 2.0)}
        union = morphology3d.surface_area_3d(labels[..., :6] > 0, voxel_size=(2.0, 1.0, 1.0))
        assert union == 2 * (8 * 1.0 + 8 * 2.0 + 4 * 2.0)  # the shared 2x2 face is interior

    @pytest.mark.parametrize("kind", ["binary", "uint8", "float"])
    @pytest.mark.parametrize("selem_name", ["ball1", "ball2", "ellipsoid"])
    def test_opening_closing_idempotent_and_ordered(self, kind, selem_name):
        rng = np.random.default_rng(2024)
        raw = rng.random((9, 12, 13))
        volume = {
            "binary": raw > 0.55,
            "uint8": (raw * 255).astype(np.uint8),
            "float": raw * 3.0 - 1.0,
        }[kind]
        selem = {
            "ball1": morphology3d.ball_selem(1),
            "ball2": morphology3d.ball_selem(2),
            "ellipsoid": morphology3d.ellipsoid_selem(1, 2, 3),
        }[selem_name]
        opened = morphology3d.opening_3d(volume, selem)
        closed = morphology3d.closing_3d(volume, selem)
        assert opened.dtype == volume.dtype and closed.dtype == volume.dtype
        assert np.all(opened <= volume) and np.all(volume <= closed)  # anti-extensive / extensive
        np.testing.assert_array_equal(morphology3d.opening_3d(opened, selem), opened)
        np.testing.assert_array_equal(morphology3d.closing_3d(closed, selem), closed)
        # Erosion shrinks and dilation grows, so opening <= dilation and closing >= erosion.
        eroded = morphology3d.erode_3d(volume, selem)
        dilated = morphology3d.dilate_3d(volume, selem)
        assert np.all(eroded <= opened) and np.all(closed <= dilated)


# ---------------------------------------------------------------------------
# 15. Volumes (affine resampling, oblique reslice, projections) and external cross-checks
# ---------------------------------------------------------------------------


def _voxel_centre_coords(in_size, out_size):
    """Input-index coordinate of each output voxel centre, as `resample_volume_3d` maps them."""
    return (np.arange(out_size) + 0.5) * (in_size / out_size) - 0.5


class TestVolumesAnalytical:
    @pytest.mark.parametrize("out_shape", [(4, 5, 7), (9, 12, 15), (13, 4, 20)])
    def test_resample_reproduces_a_linear_field_exactly(self, out_shape):
        a, b, c, d = 1.5, -2.0, 0.25, 3.0
        z, y, x = np.indices((9, 12, 15)).astype(np.float64)
        volume = a * z + b * y + c * x + d
        zc, yc, xc = (
            _voxel_centre_coords(n, m) for n, m in zip(volume.shape, out_shape, strict=True)
        )
        # Edge mode clamps coordinates into [0, n - 1]; trilinear is exact for an affine field.
        zc, yc, xc = (
            np.clip(v, 0, n - 1)[sl]
            for v, n, sl in zip(
                (zc, yc, xc),
                volume.shape,
                ((slice(None), None, None), (None, slice(None), None), (None, None, slice(None))),
                strict=True,
            )
        )
        expected = a * zc + b * yc + c * xc + d
        got = volumes.resample_volume_3d(volume, output_shape=out_shape)
        assert got.shape == out_shape and got.dtype == volume.dtype
        np.testing.assert_allclose(got, expected, rtol=1e-12, atol=1e-12)

    def test_resample_identity_and_exact_integer_decimation(self):
        rng = np.random.default_rng(5)
        volume = rng.random((6, 7, 8)).astype(np.float32)
        for kwargs in ({"output_shape": (6, 7, 8)}, {"scale_factors": (1.0, 1.0, 1.0)}):
            same = volumes.resample_volume_3d(volume, **kwargs)
            np.testing.assert_array_equal(same, volume)
            assert same is not volume and same.dtype == volume.dtype
        # Halving an even grid samples at half-integer coordinates: mean of each 2-neighbourhood.
        halved = volumes.resample_volume_3d(volume[:, :6, :8].astype(np.float64), scale_factors=(1, 0.5, 0.5))
        axis_mean = volume[:, :6, :8].astype(np.float64)
        axis_mean = 0.5 * (axis_mean[:, 0::2] + axis_mean[:, 1::2])
        axis_mean = 0.5 * (axis_mean[:, :, 0::2] + axis_mean[:, :, 1::2])
        np.testing.assert_allclose(halved, axis_mean, rtol=1e-12, atol=1e-12)

    @pytest.mark.parametrize(
        "normal", [(1.0, 0.0, 0.0), (0.0, 1.0, 1.0), (1.0, 2.0, -0.5), (-3.0, 1.0, 4.0)]
    )
    @pytest.mark.parametrize("up_hint", [None, (0.3, -1.0, 0.2)])
    def test_reslice_oblique_is_a_rigid_orthonormal_right_handed_frame(self, normal, up_hint):
        n_vox = 41
        zf, yf, xf = np.indices((n_vox,) * 3).astype(np.float64)
        origin, spacing, shape = (20.0, 19.5, 20.5), 0.75, (9, 11)
        planes = [
            volumes.reslice_oblique_3d(
                f, origin=origin, normal=normal, output_shape=shape, spacing=spacing, up_hint=up_hint
            )
            for f in (zf, yf, xf)
        ]
        positions = np.stack(planes, axis=-1)  # (H, W, 3) sampled (z, y, x) of every pixel
        centre = positions[shape[0] // 2, shape[1] // 2]
        np.testing.assert_allclose(centre, origin, atol=1e-12)
        u_row = (positions[1:, :, :] - positions[:-1, :, :]) / spacing
        u_col = (positions[:, 1:, :] - positions[:, :-1, :]) / spacing
        # Each pixel step is the same unit vector: a rigid, shear- and scale-free lattice.
        np.testing.assert_allclose(u_row, np.broadcast_to(u_row[0, 0], u_row.shape), atol=1e-12)
        np.testing.assert_allclose(u_col, np.broadcast_to(u_col[0, 0], u_col.shape), atol=1e-12)
        r, c, n = u_row[0, 0], u_col[0, 0], np.asarray(normal) / np.linalg.norm(normal)
        assert np.linalg.norm(r) == pytest.approx(1.0, abs=1e-12)
        assert np.linalg.norm(c) == pytest.approx(1.0, abs=1e-12)
        assert np.dot(r, c) == pytest.approx(0.0, abs=1e-12)
        assert np.dot(r, n) == pytest.approx(0.0, abs=1e-12)
        assert np.dot(c, n) == pytest.approx(0.0, abs=1e-12)
        np.testing.assert_allclose(np.cross(r, c), n, atol=1e-12)  # n = u_row x u_col
        np.testing.assert_allclose(np.cross(n, r), c, atol=1e-12)  # u_col = n x u_row

    def test_reslice_oblique_of_a_plane_field(self):
        n_vox = 41
        a, b, c = 2.0, -1.0, 0.5
        zf, yf, xf = np.indices((n_vox,) * 3).astype(np.float64)
        volume = a * zf + b * yf + c * xf
        origin = (20.0, 20.0, 20.0)
        along = volumes.reslice_oblique_3d(volume, origin=origin, normal=(a, b, c), output_shape=(7, 9))
        np.testing.assert_allclose(along, a * 20 + b * 20 + c * 20, atol=1e-10)  # level set
        # Normal perpendicular to the gradient: in-plane gradient magnitude equals |grad f|.
        normal = np.cross((a, b, c), (0.0, 0.0, 1.0))
        plane = volumes.reslice_oblique_3d(volume, origin=origin, normal=normal, output_shape=(9, 9))
        gy, gx = np.gradient(plane)
        np.testing.assert_allclose(np.hypot(gy, gx), np.sqrt(a * a + b * b + c * c), atol=1e-10)

    def test_project_volume_closed_form_sum_mean_min_max(self):
        z, y, x = np.indices((5, 4, 6))
        volume = (3 * z + 100 * y + x).astype(np.float64)  # strictly increasing along z
        expected = {
            "max": volume[-1],
            "min": volume[0],
            "sum": 5 * (100 * y[0] + x[0]) + 3 * (0 + 1 + 2 + 3 + 4),
            "mean": (100 * y[0] + x[0]) + 3 * 2.0,
        }
        for mode, want in expected.items():
            for angle in (0.0, 360.0):
                got = volumes.project_volume_3d(volume, angle_deg=angle, mode=mode)
                np.testing.assert_array_equal(got, want)
        std = volumes.project_volume_3d(volume, mode="std")
        np.testing.assert_allclose(std, 3.0 * math.sqrt(2.0), rtol=1e-12)  # population std of 0..4

    @pytest.mark.parametrize("mode", ["max", "min", "sum", "mean"])
    @pytest.mark.parametrize("axis", ["x", "y", "z"])
    def test_project_volume_quarter_turn_matches_axis_reduction(self, axis, mode):
        rng = np.random.default_rng(99)
        volume = rng.integers(1, 200, size=(6, 6, 6)).astype(np.float64)
        reduce = {"max": np.max, "min": np.min, "sum": np.sum, "mean": np.mean}[mode]
        # +90 deg about an axis maps the viewing ray onto a lattice axis of the volume:
        # x -> rays run along y; y -> along x (transposed); z -> along z (flipped, transposed).
        want = {
            "x": reduce(volume, axis=1),
            "y": reduce(volume, axis=2).T,
            "z": reduce(volume, axis=0).T[::-1],
        }[axis]
        got = volumes.project_volume_3d(volume, angle_deg=90.0, axis=axis, mode=mode)
        np.testing.assert_allclose(got, want, rtol=1e-9, atol=1e-9)


# ---------------------------------------------------------------------------
# 16. Stitching (tile offsets, rigid registration, constant/ramp blending)
# ---------------------------------------------------------------------------


def _blob_field(seed, count, lo, hi, sigma_range):
    """Seeded sum of Gaussian blobs, returned as `field(y, x)` over continuous coordinates.

    Sampling the same field on shifted or rotated lattices gives tiles whose true relative
    placement is known exactly, with no resampling error from the test fixture itself.
    """
    rng = np.random.default_rng(seed)
    blobs = []
    for _ in range(count):
        cy, cx = rng.uniform(lo, hi), rng.uniform(lo, hi)
        sigma, amp = rng.uniform(*sigma_range), rng.uniform(0.5, 1.2)
        blobs.append((cy, cx, sigma, amp))

    def field(y, x):
        out = np.zeros(np.broadcast(y, x).shape, dtype=np.float64)
        for cy, cx, sigma, amp in blobs:
            out += amp * np.exp(-((y - cy) ** 2 + (x - cx) ** 2) / (2.0 * sigma**2))
        return out

    return field


def _rigid_forward(angle_deg, dy, dx, size):
    """Forward `(y, x)` rotation about the image centre followed by a `(dy, dx)` shift."""
    c = (size - 1) / 2.0
    cos_t, sin_t = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    return np.array(
        [
            [cos_t, -sin_t, c + dy - (cos_t * c - sin_t * c)],
            [sin_t, cos_t, c + dx - (sin_t * c + cos_t * c)],
        ]
    )


def _moving_for(field, matrix, size):
    """Image `moving` with `warp_affine_2d(moving, matrix) ~= field` on the identity lattice."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
    ys = matrix[0, 0] * yy + matrix[0, 1] * xx + matrix[0, 2]
    xs = matrix[1, 0] * yy + matrix[1, 1] * xx + matrix[1, 2]
    return field(ys, xs)


class TestStitchingValidation:
    @pytest.mark.parametrize("shift", [(0, 60), (5, 58), (-3, 61), (40, 3)])
    def test_estimate_tile_offset_recovers_integer_translations_exactly(self, shift):
        field = _blob_field(5, 60, 0.0, 200.0, (1.4, 2.8))
        yy, xx = np.mgrid[0:128, 0:128].astype(np.float64)
        tile_a = field(yy + 20.0, xx + 20.0)
        tile_b = field(yy + 20.0 + shift[0], xx + 20.0 + shift[1])
        dy, dx, conf = stitching.estimate_tile_offset(tile_a, tile_b, expected_shift=shift)
        assert (dy, dx) == (pytest.approx(shift[0], abs=1e-9), pytest.approx(shift[1], abs=1e-9))
        assert conf == pytest.approx(1.0, abs=1e-9)

    @pytest.mark.parametrize(
        "shift", [(0.3, 60.4), (-0.75, 59.25), (2.5, 61.6), (40.5, 3.25), (0.5, 60.5), (-0.25, 62.75)]
    )
    def test_estimate_tile_offset_recovers_subpixel_translations(self, shift):
        field = _blob_field(5, 60, 0.0, 200.0, (1.4, 2.8))
        yy, xx = np.mgrid[0:128, 0:128].astype(np.float64)
        tile_a = field(yy + 20.0, xx + 20.0)
        tile_b = field(yy + 20.0 + shift[0], xx + 20.0 + shift[1])
        # The seed need not be the rounded truth: the search window absorbs a few pixels.
        expected = (round(shift[0]) + 2, round(shift[1]) - 2)
        dy, dx, conf = stitching.estimate_tile_offset(tile_a, tile_b, expected_shift=expected)
        assert abs(dy - shift[0]) < 0.05 and abs(dx - shift[1]) < 0.05
        assert conf > 0.95

    def test_estimate_tile_offset_of_a_flat_tile_falls_back_to_the_seed(self):
        flat = np.full((64, 64), 3.0)
        assert stitching.estimate_tile_offset(flat, flat, expected_shift=(1.5, 40.0)) == (1.5, 40.0, 0.0)

    def test_warp_affine_identity_and_exact_lattice_motions(self):
        field = _blob_field(5, 40, 20.0, 108.0, (2.5, 5.0))
        yy, xx = np.mgrid[0:128, 0:128].astype(np.float64)
        image = field(yy, xx)
        for matrix in (np.eye(3), np.eye(3)[:2]):
            for order in (0, 1):
                got = stitching.warp_affine_2d(image, matrix, order=order)
                np.testing.assert_allclose(got, image, rtol=0, atol=1e-12)
        # Integer translation (3, -5): out[y + 3, x - 5] == in[y, x]; the exposed border is cval.
        shifted = stitching.warp_affine_2d(image, [[1, 0, 3], [0, 1, -5]], cval=-7.0)
        np.testing.assert_allclose(shifted[3:, :-5], image[:-3, 5:], rtol=0, atol=1e-12)
        assert np.all(shifted[:3] == -7.0) and np.all(shifted[:, -5:] == -7.0)
        # A 90 degree rotation about the centre of a square lattice is np.rot90, bit for bit.
        rotated = stitching.warp_affine_2d(image, _rigid_forward(90.0, 0.0, 0.0, 128))
        np.testing.assert_allclose(rotated, np.rot90(image, 1), rtol=0, atol=1e-12)

    def test_warp_affine_preserves_integer_dtype_with_rounding(self):
        image = (np.arange(64).reshape(8, 8) * 3).astype(np.uint8)
        got = stitching.warp_affine_2d(image, np.eye(3))
        assert got.dtype == np.uint8
        np.testing.assert_array_equal(got, image)
        half = stitching.warp_affine_2d(image, [[1, 0, 0], [0, 1, 0.5]])
        # x_out = x_in + 0.5 -> out[:, x] samples in[:, x - 0.5]: mean of two neighbours, rounded.
        expected = np.rint(0.5 * (image[:, 1:].astype(float) + image[:, :-1].astype(float)))
        np.testing.assert_array_equal(half[:, 1:], expected.astype(np.uint8))

    @pytest.mark.parametrize("truth", [(5.0, 0.0, 0.0), (7.3, 3.0, -2.0), (-4.0, 2.5, 1.5), (12.0, -3.0, 4.0)])
    def test_estimate_rigid_transform_recovers_rotation_and_translation(self, truth):
        size = 128
        field = _blob_field(5, 40, 20.0, 108.0, (2.5, 5.0))
        yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
        reference = field(yy, xx)
        matrix = _rigid_forward(*truth, size)
        moving = _moving_for(field, matrix, size)
        angle, dy, dx, got = stitching.estimate_rigid_transform(
            reference, moving, angle_range=(-15.0, 15.0), angle_step=1.0
        )
        assert angle == pytest.approx(truth[0], abs=0.05)
        assert dy == pytest.approx(truth[1], abs=0.15)
        assert dx == pytest.approx(truth[2], abs=0.15)
        np.testing.assert_allclose(got, matrix, rtol=0, atol=0.1)
        # The linear part is an exact rotation and the matrix aligns moving onto reference.
        np.testing.assert_allclose(got[:, :2] @ got[:, :2].T, np.eye(2), atol=1e-12)
        assert np.linalg.det(got[:, :2]) == pytest.approx(1.0, abs=1e-12)
        aligned = stitching.warp_affine_2d(moving, got)
        inner = (slice(32, 96), slice(32, 96))
        corr = np.corrcoef(aligned[inner].ravel(), reference[inner].ravel())[0, 1]
        assert corr > 0.999

    def test_register_rigid_stack_aligns_frames_to_the_reference(self):
        size = 128
        field = _blob_field(5, 40, 20.0, 108.0, (2.5, 5.0))
        yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
        reference = field(yy, xx)
        moving = _moving_for(field, _rigid_forward(6.0, 2.0, -3.0, size), size)
        stack = np.stack([reference, moving, reference])
        aligned, transforms = stitching.register_rigid_stack(stack, angle_range=(-10.0, 10.0))
        assert aligned.shape == stack.shape and aligned.dtype == stack.dtype
        np.testing.assert_array_equal(aligned[0], reference)  # the reference frame is untouched
        assert transforms[0] == (0.0, 0.0, 0.0)
        assert transforms[1][0] == pytest.approx(6.0, abs=0.05)
        assert transforms[1][1] == pytest.approx(2.0, abs=0.15)
        assert transforms[1][2] == pytest.approx(-3.0, abs=0.15)
        assert transforms[2][0] == pytest.approx(0.0, abs=0.05)  # identical frame -> identity
        inner = (slice(30, 98), slice(30, 98))
        before = np.corrcoef(moving[inner].ravel(), reference[inner].ravel())[0, 1]
        after = np.corrcoef(aligned[1][inner].ravel(), reference[inner].ravel())[0, 1]
        assert before < 0.9 < 0.999 < after

    @pytest.mark.parametrize("blend", ["linear", "cosine", "max", "overwrite"])
    def test_blend_tiles_conserves_a_constant_across_overlaps(self, blend):
        value = 123.456
        tiles = [np.full((16, 16), value) for _ in range(4)]
        positions = [(0, 0), (0, 12), (12, 0), (12, 12)]
        mosaic = stitching.blend_tiles(tiles, positions, blend=blend)
        assert mosaic.shape == (28, 28)
        np.testing.assert_allclose(mosaic, value, rtol=0, atol=1e-12)
        # Fractional placements resample bilinearly but still cannot create or lose intensity.
        shifted = stitching.blend_tiles(tiles, [(0, 0), (0.0, 11.5), (11.25, 0.0), (11.25, 11.5)], blend=blend)
        np.testing.assert_allclose(shifted, value, rtol=0, atol=1e-12)

    def test_blend_tiles_linear_overlap_is_an_exact_ramp(self):
        height, width, step = 64, 16, 8
        mosaic = stitching.blend_tiles(
            [np.zeros((height, width)), np.ones((height, width))], [(0, 0), (0, step)], blend="linear"
        )
        assert mosaic.shape == (height, width + step)
        cols = np.arange(mosaic.shape[1], dtype=np.float64)
        # Pyramid weights are the distance to the nearest edge: inside the overlap tile B's share
        # is (x - 7.5) / 8, an exact linear ramp of eight half-integer steps from 1/16 to 15/16.
        expected = np.where(cols < step, 0.0, np.where(cols >= width, 1.0, (cols - 7.5) / 8.0))
        # Rows near the top/bottom edge are limited by the vertical distance; the middle is pure ramp.
        np.testing.assert_allclose(mosaic[10:54], np.broadcast_to(expected, (44, mosaic.shape[1])), rtol=0, atol=1e-12)
        ramp = mosaic[32, step:width]
        np.testing.assert_allclose(np.diff(ramp), 1.0 / 8.0, rtol=0, atol=1e-12)

    def test_blend_tiles_integer_placement_is_a_lossless_paste_with_max_and_overwrite(self):
        rng = np.random.default_rng(2)
        left = rng.integers(0, 200, size=(10, 10)).astype(np.float64)
        right = rng.integers(0, 200, size=(10, 10)).astype(np.float64)
        overwrite = stitching.blend_tiles([left, right], [(0, 0), (0, 6)], blend="overwrite")
        np.testing.assert_array_equal(overwrite[:, :6], left[:, :6])
        np.testing.assert_array_equal(overwrite[:, 6:], right)
        maximum = stitching.blend_tiles([left, right], [(0, 0), (0, 6)], blend="max")
        np.testing.assert_array_equal(maximum[:, 6:10], np.maximum(left[:, 6:], right[:, :4]))

    def test_stitch_grid_without_registration_places_tiles_on_the_nominal_lattice(self):
        value = 9.0
        grid = [[np.full((16, 16), value) for _ in range(3)] for _ in range(2)]
        result = stitching.stitch_grid(grid, overlap=0.25, compute_overlap=False)
        assert result.rms_residual == 0.0
        for (row, col), placement in result.placements.items():
            assert (placement.y, placement.x) == (row * 12.0, col * 12.0)
        assert result.image.shape == (28, 40)
        np.testing.assert_allclose(result.image, value, rtol=0, atol=1e-12)

    def test_stitch_grid_recovers_jittered_tile_positions_and_the_scene(self):
        field = _blob_field(11, 120, 0.0, 140.0, (1.5, 3.0))
        size = 64
        yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
        truth = {(0, 0): (0, 0), (0, 1): (2, 46), (1, 0): (47, 1), (1, 1): (49, 50)}
        grid = [[field(yy + truth[(r, c)][0], xx + truth[(r, c)][1]) for c in range(2)] for r in range(2)]
        result = stitching.stitch_grid(grid, overlap=0.25, compute_overlap=True)
        for key, (ty, tx) in truth.items():
            placement = result.placements[key]
            assert placement.y == pytest.approx(ty, abs=1e-6)
            assert placement.x == pytest.approx(tx, abs=1e-6)
        assert result.rms_residual < 1e-6
        canvas = result.image
        assert canvas.shape == (49 + size, 50 + size)
        covered = np.zeros(canvas.shape, dtype=bool)
        for oy, ox in truth.values():
            covered[oy : oy + size, ox : ox + size] = True
        cy, cx = np.mgrid[0 : canvas.shape[0], 0 : canvas.shape[1]].astype(np.float64)
        # Every tile samples one scene, so any weighted average of overlapping tiles equals it.
        np.testing.assert_allclose(canvas[covered], field(cy, cx)[covered], rtol=0, atol=1e-9)


# ---------------------------------------------------------------------------
# 17. Denoise (bilateral, Perona-Malik, NLM, Anscombe, extended depth of field)
# ---------------------------------------------------------------------------


def _noisy_step(seed, size=64, low=50.0, high=150.0, sigma=3.0):
    """Two flat plateaus split by a vertical step, with seeded additive Gaussian noise."""
    rng = np.random.default_rng(seed)
    clean = np.full((size, size), low)
    clean[:, size // 2 :] = high
    return clean, clean + rng.normal(0.0, sigma, clean.shape)


def _step_jump(image):
    """Mean intensity jump across the step edge (columns 31|32), two pixels either side."""
    return float(image[:, 32:34].mean() - image[:, 30:32].mean())


_LEFT_PLATEAU = (slice(8, 56), slice(4, 26))
_RIGHT_PLATEAU = (slice(8, 56), slice(38, 60))


class TestDenoiseValidation:
    def test_bilateral_smooths_plateaus_but_keeps_the_step(self):
        _, noisy = _noisy_step(21)
        out = denoise.bilateral_filter_2d(noisy, sigma_spatial=2.0, sigma_range=15.0)
        # The step (100) is 6.7 sigma_range wide, so the range kernel isolates the two sides.
        assert _step_jump(out) > 0.9 * 100.0
        for region in (_LEFT_PLATEAU, _RIGHT_PLATEAU):
            assert noisy[region].std() / out[region].std() > 3.0
        # A plain Gaussian of the same spatial scale blurs the edge: the contrast is the point.
        gaussian = denoise._gaussian_smooth_2d(noisy, 2.0)
        assert _step_jump(gaussian) < 0.9 * 100.0
        # Output is a convex combination of input samples: it cannot leave their range.
        assert out.min() >= noisy.min() - 1e-12 and out.max() <= noisy.max() + 1e-12

    def test_bilateral_preserves_a_constant_field_and_radius_zero(self):
        const = np.full((20, 24), 7.25)
        for kwargs in ({"sigma_range": 3.0}, {"sigma_range": 0.01, "sigma_spatial": 5.0}, {}):
            np.testing.assert_allclose(denoise.bilateral_filter_2d(const, **kwargs), const, rtol=0, atol=1e-12)
        rng = np.random.default_rng(3)
        noisy = rng.normal(10.0, 2.0, (16, 16))
        np.testing.assert_array_equal(denoise.bilateral_filter_2d(noisy, radius=0), noisy)

    @pytest.mark.parametrize(("option", "kept"), [(1, 0.9), (2, 0.8)])  # exponential vs rational g
    def test_perona_malik_maximum_principle_and_edge_preservation(self, option, kept):
        _, noisy = _noisy_step(21)
        out = denoise.anisotropic_diffusion_2d(noisy, n_iter=20, kappa=20.0, gamma=0.2, option=option)
        assert out.min() >= noisy.min() - 1e-12 and out.max() <= noisy.max() + 1e-12
        assert _step_jump(out) > kept * 100.0
        for region in (_LEFT_PLATEAU, _RIGHT_PLATEAU):
            assert noisy[region].std() / out[region].std() > 3.0
        # Zero-flux (replicated) borders make the scheme exactly mass preserving.
        assert out.sum() == pytest.approx(noisy.sum(), rel=1e-12)
        # Linear isotropic diffusion with a comparable budget would flatten the edge.
        flat = denoise._gaussian_smooth_2d(noisy, 2.0)
        assert _step_jump(out) > _step_jump(flat) + 0.1 * 100.0

    def test_perona_malik_constant_field_and_zero_iterations(self):
        const = np.full((18, 18), -4.5)
        for option in (1, 2):
            out = denoise.anisotropic_diffusion_2d(const, n_iter=10, kappa=5.0, option=option)
            np.testing.assert_allclose(out, const, rtol=0, atol=1e-12)
        _, noisy = _noisy_step(4, size=16)
        np.testing.assert_array_equal(denoise.anisotropic_diffusion_2d(noisy, n_iter=0), noisy)

    def test_non_local_means_reduces_noise_and_keeps_the_step(self):
        _, noisy = _noisy_step(21)
        out = denoise.non_local_means_2d(noisy, patch_radius=2, search_radius=5, h=6.0, sigma=3.0)
        for region in (_LEFT_PLATEAU, _RIGHT_PLATEAU):
            assert noisy[region].std() / out[region].std() > 3.0
        assert _step_jump(out) > 0.9 * 100.0
        assert out.min() >= noisy.min() - 1e-12 and out.max() <= noisy.max() + 1e-12

    def test_non_local_means_denoises_a_periodic_texture(self):
        _, xx = np.mgrid[0:64, 0:64].astype(np.float64)
        clean = 100.0 + 40.0 * np.sin(2.0 * np.pi * xx / 16.0)
        noisy = clean + np.random.default_rng(21).normal(0.0, 8.0, clean.shape)
        out = denoise.non_local_means_2d(noisy, patch_radius=2, search_radius=5, h=10.0, sigma=8.0)
        rmse_in = math.sqrt(float(np.mean((noisy - clean) ** 2)))
        rmse_out = math.sqrt(float(np.mean((out - clean) ** 2)))
        assert rmse_out < 0.5 * rmse_in

    def test_non_local_means_constant_field_is_a_fixed_point(self):
        const = np.full((16, 16), 3.5)
        np.testing.assert_allclose(denoise.non_local_means_2d(const, h=1.0), const, rtol=0, atol=1e-12)
        np.testing.assert_array_equal(denoise.non_local_means_2d(const, search_radius=0), const)

    @pytest.mark.parametrize(("method", "ratio"), [("nlm", 0.5), ("bilateral", 0.5), ("gaussian", 0.8)])
    def test_anscombe_denoise_reduces_poisson_noise_without_bias(self, method, ratio):
        lam = np.full((64, 64), 40.0)
        lam[:, 32:] = 120.0
        counts = np.random.default_rng(21).poisson(lam).astype(np.float64)
        out = denoise.anscombe_denoise(counts, method=method)
        rmse_in = math.sqrt(float(np.mean((counts - lam) ** 2)))
        rmse_out = math.sqrt(float(np.mean((out - lam) ** 2)))
        assert rmse_in == pytest.approx(math.sqrt(80.0), rel=0.1)  # Poisson: var = mean = 80
        assert rmse_out < ratio * rmse_in
        # The Makitalo-Foi inverse is asymptotically unbiased: global mean stays near the truth.
        assert abs(float(out.mean()) - float(lam.mean())) < 1.0

    @pytest.mark.parametrize("method", ["laplacian", "sobel", "tenengrad", "variance"])
    def test_extended_depth_of_field_selects_the_known_sharp_slice(self, method):
        rng = np.random.default_rng(21)
        texture = rng.random((80, 48)) * 100.0
        padded = np.pad(texture, 2, mode="reflect")
        blurred = sum(
            padded[dy : dy + 80, dx : dx + 48] for dy in range(5) for dx in range(5)
        ) / 25.0
        n_slices = 5
        stack = np.stack([blurred.copy() for _ in range(n_slices)])
        for k in range(n_slices):  # slice k is in focus only inside band k (16 rows each)
            stack[k, 16 * k : 16 * k + 16] = texture[16 * k : 16 * k + 16]
        fused, height = denoise.extended_depth_of_field(
            stack, method=method, window_size=5, smooth_height_sigma=0.0
        )
        assert fused.shape == (80, 48) and height.shape == (80, 48) and height.dtype == np.float32
        for k in range(n_slices):
            inner = slice(16 * k + 4, 16 * k + 12)  # clear of the band borders and window reach
            assert np.all(height[inner] == k)
            np.testing.assert_array_equal(fused[inner], texture[inner])
        # Reversing the slice order reverses the winning index and leaves the fused image alone.
        fused_rev, height_rev = denoise.extended_depth_of_field(
            stack[::-1], method=method, window_size=5, smooth_height_sigma=0.0
        )
        for k in range(n_slices):
            inner = slice(16 * k + 4, 16 * k + 12)
            assert np.all(height_rev[inner] == n_slices - 1 - k)
            np.testing.assert_array_equal(fused_rev[inner], fused[inner])

    def test_extended_depth_of_field_single_slice_is_identity(self):
        image = np.random.default_rng(1).random((12, 12))
        fused, height = denoise.extended_depth_of_field(image[None])
        np.testing.assert_array_equal(fused, image)
        assert np.all(height == 0.0)


# ---------------------------------------------------------------------------
# 18. Filaments (Hessian eigenvalues, Frangi/tubeness, skeleton loop topology)
# ---------------------------------------------------------------------------


def _quadratic_2d(a, b, c, shape=(96, 96)):
    """`f(y, x) = a y^2 / 2 + b y x + c x^2 / 2`: constant Hessian `[[a, b], [b, c]]`."""
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float64)
    return 0.5 * a * yy**2 + b * yy * xx + 0.5 * c * xx**2


def _by_magnitude(eigenvalues):
    """Sort eigenvalues ascending by absolute value (the `|l1| <= |l2| <= ...` convention)."""
    values = np.asarray(eigenvalues, dtype=np.float64)
    return values[np.argsort(np.abs(values), kind="stable")]


def _diamond_loop(k, pad=3):
    """Closed 1-pixel diagonal diamond with `4k` pixels and `4k` unit diagonal steps."""
    c = k + pad
    mask = np.zeros((2 * c + 1, 2 * c + 1), dtype=bool)
    for i in range(k):
        mask[c - k + i, c + i] = True  # top vertex -> right vertex
        mask[c + i, c + k - i] = True  # right vertex -> bottom vertex
        mask[c + k - i, c - i] = True  # bottom vertex -> left vertex
        mask[c - i, c - k + i] = True  # left vertex -> top vertex
    return mask


def _diamond_ring(inner, outer, c=26):
    """Thick annulus `inner <= |y - c| + |x - c| <= outer` (an L1 ball ring)."""
    yy, xx = np.mgrid[0 : 2 * c + 1, 0 : 2 * c + 1]
    l1 = np.abs(yy - c) + np.abs(xx - c)
    return (l1 >= inner) & (l1 <= outer), l1


class TestFilamentsValidation:
    @pytest.mark.parametrize("sigma", [1.0, 2.0, 3.0])
    @pytest.mark.parametrize(("a", "b", "c"), [(0.8, -0.3, 0.5), (0.6, 0.5, -0.9)])
    def test_hessian_2d_of_a_quadratic_is_sigma_squared_times_its_hessian(self, sigma, a, b, c):
        l1, l2 = filaments.hessian_eigenvalues_2d(_quadratic_2d(a, b, c), sigma=sigma)
        # The 1D kernels are moment-normalised, so every smoothed quadratic keeps its exact
        # second derivatives wherever the reflect padding cannot reach: 5 sigma (the truncation).
        margin = math.ceil(5.0 * sigma)
        inner = (slice(margin, -margin), slice(margin, -margin))
        s2 = sigma * sigma
        np.testing.assert_allclose((l1 + l2)[inner], s2 * (a + c), rtol=0, atol=1e-9)
        np.testing.assert_allclose((l1 * l2)[inner], s2 * s2 * (a * c - b * b), rtol=0, atol=1e-9)
        expected = _by_magnitude(np.linalg.eigvalsh(s2 * np.array([[a, b], [b, c]])))
        np.testing.assert_allclose(l1[inner], expected[0], rtol=0, atol=1e-9)
        np.testing.assert_allclose(l2[inner], expected[1], rtol=0, atol=1e-9)
        assert np.all(np.abs(l1) <= np.abs(l2) + 1e-12)  # ordering holds everywhere, borders too

    def test_hessian_2d_annihilates_constant_and_linear_fields(self):
        yy, xx = np.mgrid[0:64, 0:64].astype(np.float64)
        for image in (np.full((64, 64), 5.0), 3.0 * yy - 2.0 * xx + 7.0):
            l1, l2 = filaments.hessian_eigenvalues_2d(image, sigma=2.0)
            inner = (slice(10, -10), slice(10, -10))
            np.testing.assert_allclose(l1[inner], 0.0, rtol=0, atol=1e-9)
            np.testing.assert_allclose(l2[inner], 0.0, rtol=0, atol=1e-9)

    def test_hessian_3d_of_a_quadratic_matches_the_scaled_matrix_spectrum(self):
        hessian = np.array([[0.9, 0.2, -0.1], [0.2, -0.5, 0.3], [-0.1, 0.3, 0.4]])  # (z, y, x)
        zz, yy, xx = np.mgrid[0:30, 0:32, 0:34].astype(np.float64)
        coords = np.stack([zz, yy, xx])
        volume = 0.5 * np.einsum("iabc,ij,jabc->abc", coords, hessian, coords)
        sigma = 1.2
        l1, l2, l3 = filaments.hessian_eigenvalues_3d(volume, sigma=sigma)
        margin = math.ceil(5.0 * sigma)
        inner = (slice(margin, -margin),) * 3
        expected = _by_magnitude(np.linalg.eigvalsh(sigma * sigma * hessian))
        for got, want in zip((l1, l2, l3), expected, strict=True):
            np.testing.assert_allclose(got[inner], want, rtol=0, atol=1e-9)
        trace = (l1 + l2 + l3)[inner]
        np.testing.assert_allclose(trace, sigma * sigma * np.trace(hessian), rtol=0, atol=1e-9)
        det = (l1 * l2 * l3)[inner]
        np.testing.assert_allclose(det, sigma**6 * np.linalg.det(hessian), rtol=0, atol=1e-9)
        assert np.all(np.abs(l1) <= np.abs(l2) + 1e-12) and np.all(np.abs(l2) <= np.abs(l3) + 1e-12)

    def test_oriented_ridge_response_beats_background_and_blobs_in_2d(self):
        yy, xx = np.mgrid[0:96, 0:96].astype(np.float64)
        ridge = np.exp(-((yy - 48) ** 2) / (2 * 1.5**2))  # bright horizontal line
        blob = np.exp(-((yy - 48) ** 2 + (xx - 48) ** 2) / (2 * 2.0**2))
        tube = filaments.tubeness_filter(ridge, sigma=2.0)
        vessel = filaments.frangi_vesselness(ridge, sigmas=(1.5, 2.0, 2.5))
        for response, floor in ((tube, 0.3), (vessel, 0.8)):
            assert response[48, 30:66].min() > floor  # along the line
            assert response[:30].max() < 1e-6 * floor and response[66:].max() < 1e-6 * floor
            assert response[54, 48] < 1e-6 * floor  # six pixels across the line
        assert filaments.tubeness_filter(blob, sigma=2.0).max() < 0.5 * tube.max()
        assert filaments.frangi_vesselness(blob, sigmas=(2.0,)).max() < 0.5 * vessel.max()
        # The response is orientation covariant: a vertical line gives the transposed answer.
        np.testing.assert_allclose(filaments.tubeness_filter(ridge.T, sigma=2.0), tube.T, rtol=0, atol=1e-12)
        # Dark ridges on a bright field are the negated problem.
        dark = filaments.frangi_vesselness(-ridge, sigmas=(1.5, 2.0, 2.5), black_ridges=True)
        np.testing.assert_allclose(dark, vessel, rtol=0, atol=1e-12)

    def test_oriented_tube_response_beats_background_in_3d(self):
        zz, yy, _ = np.mgrid[0:40, 0:40, 0:40].astype(np.float64)
        tube_volume = np.exp(-((zz - 20) ** 2 + (yy - 20) ** 2) / (2 * 1.5**2))  # tube along x
        tube = filaments.tubeness_filter(tube_volume, sigma=2.0)
        vessel = filaments.frangi_vesselness(tube_volume, sigmas=(2.0,))
        for response, floor in ((tube, 0.2), (vessel, 0.7)):
            assert response[20, 20, 10:30].min() > floor  # along the axis
            assert response[2, 2, 10:30].max() < 1e-6 * floor  # far background
            assert response[5:8, 20, 20].max() < 1e-6 * floor  # off-axis in z

    @pytest.mark.parametrize("k", [3, 6, 12])
    def test_diamond_loop_has_exact_arc_length_and_loop_topology(self, k):
        loop = _diamond_loop(k)
        assert int(loop.sum()) == 4 * k
        graph = filaments.analyze_skeleton(loop)
        assert (graph.n_endpoints, graph.n_junctions, graph.n_branches, graph.n_trees) == (0, 0, 1, 1)
        branch = graph.branches[0]
        assert branch.is_loop and branch.start == branch.end
        assert len(branch.path) == 4 * k + 1  # 4k distinct pixels, start repeated to close
        expected = 4 * k * math.sqrt(2.0)  # 4k unit diagonal steps
        assert branch.geodesic_length == pytest.approx(expected, rel=1e-12)
        assert graph.total_length == pytest.approx(expected, rel=1e-12)
        assert branch.tortuosity == math.inf  # a closed curve has no end-to-end chord
        assert morphometry.euler_characteristic(loop, connectivity=8) == 0  # one component, one hole
        assert filaments.analyze_skeleton(loop, pixel_size=0.5).total_length == pytest.approx(
            0.5 * expected, rel=1e-12
        )

    def test_opening_a_diamond_loop_creates_two_endpoints_and_a_shorter_open_branch(self):
        k = 6
        opened = _diamond_loop(k)
        c = k + 3
        opened[c - k, c] = False  # cut the top vertex
        graph = filaments.analyze_skeleton(opened)
        assert (graph.n_endpoints, graph.n_junctions, graph.n_branches, graph.n_trees) == (2, 0, 1, 1)
        branch = graph.branches[0]
        assert not branch.is_loop
        assert branch.geodesic_length == pytest.approx((4 * k - 2) * math.sqrt(2.0), rel=1e-12)
        assert morphometry.euler_characteristic(opened, connectivity=8) == 1  # no hole left

    @pytest.mark.parametrize(("inner", "outer"), [(10, 16), (8, 20), (14, 18)])
    def test_skeletonized_diamond_annulus_is_a_single_closed_cycle(self, inner, outer):
        ring, l1 = _diamond_ring(inner, outer)
        skeleton = filaments.skeletonize_2d(ring)
        assert skeleton.dtype == bool and not np.any(skeleton & ~ring)  # thinning only removes
        assert 0 < skeleton.sum() < ring.sum() / 3
        # Thin and centred: every skeleton pixel sits inside the annulus, away from both rims.
        assert inner < l1[skeleton].min() and l1[skeleton].max() < outer
        graph = filaments.analyze_skeleton(skeleton)
        assert (graph.n_endpoints, graph.n_junctions, graph.n_trees) == (0, 0, 1)
        assert graph.n_branches == 1 and graph.branches[0].is_loop
        # Topology is invariant under thinning: one component with one hole, chi = 1 - 1 = 0.
        assert morphometry.euler_characteristic(ring, connectivity=8) == 0
        assert morphometry.euler_characteristic(skeleton, connectivity=8) == 0
        # The cycle is far longer than the ring's inner perimeter chord and shorter than its outer.
        assert 4 * inner * math.sqrt(2.0) * 0.5 < graph.total_length < 4 * outer * math.sqrt(2.0) * 1.5
        np.testing.assert_array_equal(filaments.skeletonize_2d(skeleton), skeleton)  # idempotent

    def test_skeletonize_empty_and_solid_blocks(self):
        empty = np.zeros((9, 9), dtype=bool)
        np.testing.assert_array_equal(filaments.skeletonize_2d(empty), empty)
        solid = np.zeros((21, 21), dtype=bool)
        solid[4:17, 4:17] = True
        skeleton = filaments.skeletonize_2d(solid)
        graph = filaments.analyze_skeleton(skeleton)
        assert graph.n_trees == 1 and morphometry.euler_characteristic(skeleton, connectivity=8) == 1


# ---------------------------------------------------------------------------
# Optional external cross-checks for suites 13-15
# ---------------------------------------------------------------------------


def test_scipy_nearest_neighbor_distances_match_ckdtree():
    spatial = pytest.importorskip("scipy.spatial")
    rng = np.random.default_rng(31)
    pts = rng.uniform(0.0, 500.0, size=(1500, 2))
    expected = spatial.cKDTree(pts).query(pts, k=2)[0][:, 1]
    np.testing.assert_allclose(
        segmentation.nearest_neighbor_distances(pts), expected, rtol=1e-12, atol=0
    )


def test_skimage_glcm_features_match_graycomatrix():
    feature = pytest.importorskip("skimage.feature")
    levels = 8
    rng = np.random.default_rng(17)
    image = rng.integers(0, levels, size=(24, 31)).astype(np.uint8)
    image[0, 0], image[0, 1] = 0, levels - 1  # span the full range so quantization is identity
    for distances in ((1,), (1, 2)):
        angles = (0.0, 45.0, 90.0, 135.0)
        ours = segmentation.glcm_features(
            image, distances=distances, angles=angles, levels=levels
        )
        glcm = feature.graycomatrix(
            image,
            distances=list(distances),
            angles=[math.radians(a) for a in angles],
            levels=levels,
            symmetric=True,
            normed=True,
        )
        for ours_key, sk_key in (
            ("contrast", "contrast"),
            ("dissimilarity", "dissimilarity"),
            ("homogeneity", "homogeneity"),
            ("asm", "ASM"),
            ("energy", "energy"),
            ("correlation", "correlation"),
        ):
            expected = float(np.mean(feature.graycoprops(glcm, sk_key)))
            assert ours[ours_key] == pytest.approx(expected, rel=1e-9, abs=1e-12), ours_key


def test_scipy_morphology3d_matches_ndimage_morphology():
    ndimage = pytest.importorskip("scipy.ndimage")
    rng = np.random.default_rng(8)
    selems = [
        morphology3d.ball_selem(2),
        morphology3d.cross_selem(18),
        np.array(rng.random((3, 3, 3)) > 0.4) | np.eye(3, dtype=bool)[None, :, :],  # asymmetric
    ]
    grey = rng.random((10, 11, 12))
    mask = np.zeros((16, 17, 18), dtype=bool)  # interior blobs: scipy's border_value=0 is moot
    mask[4:12, 4:13, 4:14] = rng.random((8, 9, 10)) > 0.3
    for selem in selems:
        # Binary operators on a volume that keeps >= 3 background voxels from every face.
        for ours, theirs in (
            (morphology3d.erode_3d, ndimage.binary_erosion),
            (morphology3d.dilate_3d, ndimage.binary_dilation),
            (morphology3d.opening_3d, ndimage.binary_opening),
            (morphology3d.closing_3d, ndimage.binary_closing),
        ):
            np.testing.assert_array_equal(ours(mask, selem), theirs(mask, structure=selem))
        # Grayscale erosion/dilation with edge replication equal `mode="nearest"` exactly.
        np.testing.assert_array_equal(
            morphology3d.erode_3d(grey, selem), ndimage.grey_erosion(grey, footprint=selem, mode="nearest")
        )
        np.testing.assert_array_equal(
            morphology3d.dilate_3d(grey, selem), ndimage.grey_dilation(grey, footprint=selem, mode="nearest")
        )


def test_skimage_morphology3d_ball_and_binary_opening_match():
    sk_morph = pytest.importorskip("skimage.morphology")
    rng = np.random.default_rng(12)
    for radius in (1, 2, 3):
        np.testing.assert_array_equal(
            morphology3d.ball_selem(radius), np.asarray(sk_morph.ball(radius), dtype=bool)
        )
    mask = np.zeros((15, 16, 17), dtype=bool)
    mask[3:12, 3:13, 3:14] = rng.random((9, 10, 11)) > 0.25
    footprint = morphology3d.ball_selem(1)
    np.testing.assert_array_equal(
        morphology3d.opening_3d(mask, footprint), sk_morph.opening(mask, footprint)
    )
    np.testing.assert_array_equal(
        morphology3d.closing_3d(mask, footprint), sk_morph.closing(mask, footprint)
    )


@pytest.mark.parametrize("mode", ["constant", "edge", "nearest", "wrap", "reflect", "mirror"])
def test_scipy_resample_volume_3d_border_modes_match_map_coordinates(mode):
    ndimage = pytest.importorskip("scipy.ndimage")
    # volumes._map_1d_indices -> scipy boundary mode: edge/nearest share one scipy mode.
    scipy_mode = {
        "constant": "grid-constant",
        "edge": "nearest",
        "nearest": "nearest",
        "wrap": "grid-wrap",
        "reflect": "reflect",
        "mirror": "mirror",
    }[mode]
    rng = np.random.default_rng(3)
    volume = rng.random((5, 6, 7))
    for out_shape in ((11, 4, 9), (13, 15, 3)):  # mixed and fully-up/down sampled axes
        coords = np.meshgrid(
            *(_voxel_centre_coords(n, m) for n, m in zip(volume.shape, out_shape, strict=True)),
            indexing="ij",
        )
        expected = ndimage.map_coordinates(
            volume, coords, order=1, mode=scipy_mode, cval=-2.5, prefilter=False
        )
        got = volumes.resample_volume_3d(volume, output_shape=out_shape, mode=mode, cval=-2.5)
        np.testing.assert_allclose(got, expected, rtol=1e-12, atol=1e-12)


def test_scipy_hessian_2d_matches_gaussian_derivative_filters():
    ndimage = pytest.importorskip("scipy.ndimage")
    rng = np.random.default_rng(17)
    image = ndimage.gaussian_filter(rng.normal(0.0, 1.0, (80, 80)), 3.0)  # smooth field
    sigma = 1.2  # kernel radius ceil(5 sigma) == scipy's int(truncate * sigma + 0.5) at truncate=5
    hyy, hyx, hxx = filaments._hessian_2d_components(image, sigma)
    s2 = sigma * sigma
    inner = (slice(10, -10), slice(10, -10))  # beyond the kernel radius: borders differ by design
    for ours, order in ((hyy, (2, 0)), (hxx, (0, 2)), (hyx, (1, 1))):
        theirs = s2 * ndimage.gaussian_filter(image, sigma, order=order, truncate=5.0)
        scale = float(np.max(np.abs(theirs[inner])))
        assert scale > 1e-4  # the comparison is not vacuous
        np.testing.assert_allclose(ours[inner], theirs[inner], rtol=0, atol=1e-4 * scale)
    # Eigenvalues are those of the assembled symmetric matrix, ordered by magnitude.
    l1, l2 = filaments.hessian_eigenvalues_2d(image, sigma)
    matrices = np.stack(
        [np.stack([hyy[inner], hyx[inner]], axis=-1), np.stack([hyx[inner], hxx[inner]], axis=-1)],
        axis=-2,
    )
    spectrum = np.linalg.eigvalsh(matrices)
    order = np.argsort(np.abs(spectrum), axis=-1, kind="stable")
    spectrum = np.take_along_axis(spectrum, order, axis=-1)
    np.testing.assert_allclose(l1[inner], spectrum[..., 0], rtol=0, atol=1e-10)
    np.testing.assert_allclose(l2[inner], spectrum[..., 1], rtol=0, atol=1e-10)


def test_scipy_diamond_annulus_skeleton_is_one_component_enclosing_one_hole():
    ndimage = pytest.importorskip("scipy.ndimage")
    ring, _ = _diamond_ring(10, 16)
    skeleton = filaments.skeletonize_2d(ring)
    eight = np.ones((3, 3), dtype=bool)
    _, n_components = ndimage.label(skeleton, structure=eight)
    assert n_components == 1
    # Background under 4-connectivity splits into the outside and exactly one enclosed hole.
    _, n_background = ndimage.label(~skeleton)
    assert n_background == 2
    # Filling the hole recovers a solid diamond whose rim is the skeleton loop itself.
    filled = ndimage.binary_fill_holes(skeleton)
    assert filled.sum() > skeleton.sum() and np.all(filled[skeleton])
    _, n_diamond = ndimage.label(_diamond_loop(6), structure=eight)
    assert n_diamond == 1


def test_skimage_diamond_annulus_skeleton_topology_matches():
    sk_measure = pytest.importorskip("skimage.measure")
    sk_morph = pytest.importorskip("skimage.morphology")
    ring, _ = _diamond_ring(10, 16)
    ours = filaments.skeletonize_2d(ring)
    theirs = np.asarray(sk_morph.skeletonize(ring), dtype=bool)
    for skeleton in (ours, theirs):
        assert int(sk_measure.euler_number(skeleton, connectivity=2)) == 0
        assert int(sk_measure.label(skeleton, connectivity=2).max()) == 1
    assert int(sk_measure.euler_number(ring, connectivity=2)) == morphometry.euler_characteristic(
        ring, connectivity=8
    )
    loop = _diamond_loop(6)
    assert int(sk_measure.euler_number(loop, connectivity=2)) == morphometry.euler_characteristic(
        loop, connectivity=8
    )


# ---------------------------------------------------------------------------
# 19. Profiling (radial / azimuthal profiles, structure-tensor orientation)
# ---------------------------------------------------------------------------


def _squared_distance_image(size, centre):
    """Integer image whose value is the squared distance `dy^2 + dx^2` from an integer centre."""
    yy, xx = np.mgrid[0:size, 0:size]
    return ((yy - centre) ** 2 + (xx - centre) ** 2).astype(np.float64)


def _fiber_ramp_2d(angle_deg, size=41):
    """Linear ramp constant along the fiber direction `(cos a, -sin a)` in `(x, y)` (y down)."""
    a = math.radians(angle_deg)
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float64)
    return xx * math.sin(a) + yy * math.cos(a)


def _fiber_plane_wave_3d(axis_waves, size=32, period=8.0):
    """Sum of unit plane waves, one per `(z, y, x)` weight triple: constant along the null axis."""
    z, y, x = np.mgrid[0:size, 0:size, 0:size].astype(np.float64)
    k = 2.0 * math.pi / period
    out = np.zeros((size, size, size), dtype=np.float64)
    for wz, wy, wx in axis_waves:
        out += np.sin(k * (wz * z + wy * y + wx * x))
    return out


_PROFILE_INTERIOR_2D = (slice(10, -10), slice(10, -10))
_PROFILE_INTERIOR_3D = (slice(10, 22), slice(10, 22), slice(10, 22))


class TestProfilingValidation:
    def test_radial_profile_exact_ring_counts_and_statistics(self):
        # 5x5 image, value = d^2 at integer centre (2, 2); max_radius=2 is an exact multiple of
        # bin_width=1, so the rightmost boundary r == 2 stays in the last bin: bins [0,1) and [1,2].
        image = _squared_distance_image(5, 2)
        res = profiling.radial_profile(image, center=(2.0, 2.0), max_radius=2.0, bin_width=1.0)
        np.testing.assert_allclose(res.radii, [0.5, 1.5], atol=0.0)
        np.testing.assert_array_equal(res.counts, [1, 12])
        # Bin 1 holds d^2 = 1 (x4), 2 (x4) and 4 (x4): mean 7/3, E[v^2] = 7 -> std = sqrt(14)/3.
        np.testing.assert_allclose(res.profile, [0.0, 7.0 / 3.0], rtol=0, atol=1e-12)
        np.testing.assert_allclose(res.std, [0.0, math.sqrt(14.0) / 3.0], rtol=0, atol=1e-12)

        for statistic, expected in (
            ("mean", [0.0, 7.0 / 3.0]),
            ("sum", [0.0, 28.0]),
            ("max", [0.0, 4.0]),
            ("median", [0.0, 2.0]),
        ):
            got = profiling.radial_profile(
                image, center=(2.0, 2.0), max_radius=2.0, statistic=statistic
            )
            np.testing.assert_allclose(got.profile, expected, rtol=0, atol=1e-12)
            np.testing.assert_array_equal(got.counts, [1, 12])

    def test_radial_profile_pixel_size_scales_radii_only(self):
        image = _squared_distance_image(5, 2)
        base = profiling.radial_profile(image, center=(2.0, 2.0), max_radius=2.0)
        scaled = profiling.radial_profile(
            image, center=(2.0, 2.0), max_radius=2.0, pixel_size=2.5
        )
        np.testing.assert_allclose(scaled.radii, [1.25, 3.75], atol=1e-12)
        np.testing.assert_array_equal(scaled.counts, base.counts)
        np.testing.assert_array_equal(scaled.profile, base.profile)

    def test_radial_profile_half_pixel_bins_and_empty_bins(self):
        # bin_width = 0.5, max_radius = 2 (exact multiple) -> 4 bins [0,.5) [.5,1) [1,1.5) [1.5,2].
        # r = 0 -> bin 0; r = 1 and sqrt(2) -> bin 2; r = 2 -> bin 4 clipped into the last bin.
        image = _squared_distance_image(5, 2)
        res = profiling.radial_profile(
            image, center=(2.0, 2.0), max_radius=2.0, bin_width=0.5
        )
        np.testing.assert_allclose(res.radii, [0.25, 0.75, 1.25, 1.75], atol=1e-12)
        np.testing.assert_array_equal(res.counts, [1, 0, 8, 4])
        # The empty bin reports 0.0; bin 2 = (4*1 + 4*2)/8, bin 3 = d^2 = 4.
        np.testing.assert_allclose(res.profile, [0.0, 0.0, 1.5, 4.0], rtol=0, atol=1e-12)

    def test_radial_profile_non_multiple_radius_and_default_centre(self):
        image = _squared_distance_image(5, 2)
        res = profiling.radial_profile(image, center=(2.0, 2.0), max_radius=2.5)
        # n_bins = floor(2.5) + 1 = 3: r = 0 | r = 1, sqrt2 (8) | r = 2, sqrt5 (12) ; sqrt8 excluded.
        np.testing.assert_allclose(res.radii, [0.5, 1.5, 2.5], atol=1e-12)
        np.testing.assert_array_equal(res.counts, [1, 8, 12])

        # Default centre of a 4x4 image is (1.5, 1.5): 4 pixels at sqrt(.5), 8 at sqrt(2.5),
        # 4 at sqrt(4.5); the default max radius sqrt(4.5) covers every pixel.
        flat = profiling.radial_profile(np.ones((4, 4)))
        np.testing.assert_array_equal(flat.counts, [4, 8, 4])
        np.testing.assert_allclose(flat.profile, [1.0, 1.0, 1.0], atol=1e-12)
        np.testing.assert_allclose(flat.std, [0.0, 0.0, 0.0], atol=1e-12)

    def test_radial_profile_rejects_invalid_arguments(self):
        image = np.ones((5, 5))
        with pytest.raises(ValueError):
            profiling.radial_profile(image, statistic="mode")
        with pytest.raises(ValueError):
            profiling.radial_profile(image, bin_width=0.0)
        with pytest.raises(ValueError):
            profiling.radial_profile(image, pixel_size=-1.0)
        with pytest.raises(ValueError):
            profiling.radial_profile(image, max_radius=0.0)

    def test_azimuthal_profile_quadrant_sector_means(self):
        # 4x4 image, centre (1.5, 1.5): every pixel is off both axes, so each of the 4 sectors is
        # one quadrant. Sectors run counter-clockwise from +x with screen y down: bin 0 = up-right.
        image = np.zeros((4, 4))
        quadrants = {
            0: (slice(0, 2), slice(2, 4), 10.0),  # up-right
            1: (slice(0, 2), slice(0, 2), 20.0),  # up-left
            2: (slice(2, 4), slice(0, 2), 30.0),  # down-left
            3: (slice(2, 4), slice(2, 4), 40.0),  # down-right
        }
        for rows, cols, base in quadrants.values():
            # inner pixel 100, two middle pixels `base`, outer pixel 1000 (by ring distance).
            image[rows, cols] = base
        image[1, 2] = 100.0
        image[0, 3] = 1000.0  # up-right
        image[1, 1] = 100.0
        image[0, 0] = 1000.0  # up-left
        image[2, 1] = 100.0
        image[3, 0] = 1000.0  # down-left
        image[2, 2] = 100.0
        image[3, 3] = 1000.0  # down-right

        angles, intensities = profiling.azimuthal_profile(image, n_bins=4)
        np.testing.assert_allclose(angles, [45.0, 135.0, 225.0, 315.0], atol=1e-12)
        # (100 + 2 base + 1000) / 4 = 275 + base / 2
        np.testing.assert_allclose(intensities, [280.0, 285.0, 290.0, 295.0], rtol=0, atol=1e-12)

        # Radii in [1, 2] keep only the middle ring r = sqrt(2.5) -> exactly the quadrant base.
        _, ring = profiling.azimuthal_profile(image, n_bins=4, r_min=1.0, r_max=2.0)
        np.testing.assert_allclose(ring, [10.0, 20.0, 30.0, 40.0], rtol=0, atol=1e-12)

        # Radians: sector centres are (k + 1/2) * pi/2.
        angles_rad, _ = profiling.azimuthal_profile(image, n_bins=4, degrees=False)
        np.testing.assert_allclose(
            angles_rad, np.array([0.25, 0.75, 1.25, 1.75]) * math.pi, atol=1e-12
        )

    def test_azimuthal_profile_rejects_invalid_arguments(self):
        image = np.ones((4, 4))
        with pytest.raises(ValueError):
            profiling.azimuthal_profile(image, n_bins=0)
        with pytest.raises(ValueError):
            profiling.azimuthal_profile(image, n_bins=2.5)
        with pytest.raises(ValueError):
            profiling.azimuthal_profile(image, r_min=2.0, r_max=1.0)

    @pytest.mark.parametrize("angle_deg", [30.0, -45.0, 35.0, 0.0])
    def test_structure_tensor_ramp_orientation_is_exact(self, angle_deg):
        # A linear ramp has a constant gradient, so the smoothed tensor is the exact outer
        # product (away from the edge-replicated border): orientation = fiber angle, coherency 1,
        # energy = |grad|^2 = sin^2 + cos^2 = 1.
        res = profiling.structure_tensor_orientation(_fiber_ramp_2d(angle_deg), degrees=True)
        assert res.elevation is None
        inner = _PROFILE_INTERIOR_2D
        np.testing.assert_allclose(res.orientation[inner], angle_deg, rtol=0, atol=1e-9)
        np.testing.assert_allclose(res.coherency[inner], 1.0, rtol=0, atol=1e-9)
        np.testing.assert_allclose(res.energy[inner], 1.0, rtol=0, atol=1e-9)

    def test_structure_tensor_horizontal_and_vertical_fibers(self):
        yy, xx = np.mgrid[0:41, 0:41].astype(np.float64)
        inner = _PROFILE_INTERIOR_2D
        horizontal = profiling.structure_tensor_orientation(
            np.sin(2.0 * np.pi * yy / 8.0), degrees=True
        )
        np.testing.assert_allclose(horizontal.orientation[inner], 0.0, atol=1e-9)
        vertical = profiling.structure_tensor_orientation(
            np.sin(2.0 * np.pi * xx / 8.0), degrees=True
        )
        np.testing.assert_allclose(np.abs(vertical.orientation[inner]), 90.0, atol=1e-9)
        for res in (horizontal, vertical):
            assert np.all(res.coherency[inner] > 1.0 - 1e-9)

        # Radians are the default unit: pi/2 for vertical fibers.
        rad = profiling.structure_tensor_orientation(np.sin(2.0 * np.pi * xx / 8.0))
        np.testing.assert_allclose(np.abs(rad.orientation[inner]), 0.5 * math.pi, atol=1e-9)

    def test_structure_tensor_coherency_bounds_and_constant_image(self):
        rng = np.random.default_rng(5)
        noisy = profiling.structure_tensor_orientation(rng.normal(0.0, 1.0, (32, 32)))
        assert np.all(noisy.coherency >= 0.0) and np.all(noisy.coherency <= 1.0)
        assert np.all(noisy.energy >= 0.0)
        assert float(noisy.coherency.mean()) < 0.5  # isotropic noise is weakly coherent
        assert np.all(np.abs(noisy.orientation) <= 0.5 * math.pi + 1e-12)

        for shape in ((12, 14), (6, 7, 8)):
            flat = profiling.structure_tensor_orientation(np.full(shape, 7.0))
            for field in (flat.orientation, flat.coherency, flat.energy):
                np.testing.assert_array_equal(field, np.zeros(shape))
            if len(shape) == 3:
                np.testing.assert_array_equal(flat.elevation, np.zeros(shape))
            else:
                assert flat.elevation is None

    def test_structure_tensor_3d_fiber_axes(self):
        inner = _PROFILE_INTERIOR_3D
        # Fibers along x (constant in x): sheets varying in y and z -> azimuth 0, elevation 0.
        along_x = profiling.structure_tensor_orientation(
            _fiber_plane_wave_3d([(1, 0, 0), (0, 1, 0)]), degrees=True
        )
        np.testing.assert_allclose(along_x.orientation[inner], 0.0, atol=1e-6)
        np.testing.assert_allclose(along_x.elevation[inner], 0.0, atol=1e-6)
        np.testing.assert_allclose(along_x.coherency[inner], 1.0, atol=1e-6)

        # Fibers along y: in-plane azimuth +-90 degrees, elevation 0.
        along_y = profiling.structure_tensor_orientation(
            _fiber_plane_wave_3d([(1, 0, 0), (0, 0, 1)]), degrees=True
        )
        np.testing.assert_allclose(np.abs(along_y.orientation[inner]), 90.0, atol=1e-6)
        np.testing.assert_allclose(along_y.elevation[inner], 0.0, atol=1e-6)
        np.testing.assert_allclose(along_y.coherency[inner], 1.0, atol=1e-6)

        # Fibers along z: elevation +-90 degrees (azimuth is undefined there).
        along_z = profiling.structure_tensor_orientation(
            _fiber_plane_wave_3d([(0, 1, 0), (0, 0, 1)]), degrees=True
        )
        np.testing.assert_allclose(np.abs(along_z.elevation[inner]), 90.0, atol=1e-6)
        np.testing.assert_allclose(along_z.coherency[inner], 1.0, atol=1e-6)

        # In-plane fibers at +30 deg (direction (cos30, -sin30, 0) in (x, y, z)): the tensor of
        # the sampled waves is only approximately isotropic, so allow one degree.
        c30, s30 = math.cos(math.radians(30.0)), 0.5
        tilted = profiling.structure_tensor_orientation(
            _fiber_plane_wave_3d([(0, c30, s30), (1, 0, 0)]), degrees=True
        )
        np.testing.assert_allclose(tilted.orientation[inner], 30.0, atol=1.0)
        np.testing.assert_allclose(tilted.elevation[inner], 0.0, atol=1e-6)

    def test_directionality_histogram_hand_built_fields(self):
        shape = (2, 2)
        # All fibers at +35 deg: one-hot histogram well inside the [30, 50) bin of 9 bins of 20 deg.
        uniform = profiling.OrientationField(
            orientation=np.full(shape, math.radians(35.0)),
            coherency=np.ones(shape),
            energy=np.ones(shape),
        )
        res = profiling.directionality_histogram(uniform, n_bins=9)
        np.testing.assert_allclose(res.angles_deg, -90.0 + 20.0 * (np.arange(9) + 0.5), atol=1e-12)
        expected = np.zeros(9)
        expected[6] = 1.0
        np.testing.assert_allclose(res.histogram, expected, atol=1e-12)
        assert res.dominant_angle_deg == pytest.approx(35.0, abs=1e-9)
        assert res.order_parameter == pytest.approx(1.0, abs=1e-12)
        assert res.dispersion_deg == pytest.approx(0.0, abs=1e-6)

        # Orthogonal fibers (0 and 90 degrees) of equal weight cancel: order 0, dispersion
        # sqrt(0.5) * 90 degrees about the (default 0) dominant angle.
        crossed = profiling.OrientationField(
            orientation=np.radians([[0.0, 90.0], [0.0, 90.0]]),
            coherency=np.ones(shape),
            energy=np.ones(shape),
        )
        res = profiling.directionality_histogram(crossed, n_bins=6)
        assert res.order_parameter == pytest.approx(0.0, abs=1e-12)
        assert res.dominant_angle_deg == 0.0
        assert res.dispersion_deg == pytest.approx(90.0 / math.sqrt(2.0), abs=1e-9)
        # +90 wraps to -90: 6 bins of 30 degrees put -90 in bin 0 and 0 in bin 3.
        np.testing.assert_allclose(res.histogram, [0.5, 0, 0, 0.5, 0, 0], atol=1e-12)

    def test_directionality_histogram_coherency_weighting(self):
        # Fibers at 0 and 45 deg with coherency 1 and 1/2, unit energy: weights 2/3 and 1/3.
        field = profiling.OrientationField(
            orientation=np.radians([0.0, 45.0]),
            coherency=np.array([1.0, 0.5]),
            energy=np.array([1.0, 1.0]),
        )
        res = profiling.directionality_histogram(field, n_bins=6)
        np.testing.assert_allclose(res.angles_deg, [-75, -45, -15, 15, 45, 75], atol=1e-12)
        np.testing.assert_allclose(
            res.histogram, [0, 0, 0, 2.0 / 3.0, 1.0 / 3.0, 0], rtol=0, atol=1e-12
        )
        # Nematic order: c2 = 2/3 cos(0) + 1/3 cos(90), s2 = 1/3 sin(90).
        assert res.order_parameter == pytest.approx(math.hypot(2.0 / 3.0, 1.0 / 3.0), abs=1e-12)
        assert res.dominant_angle_deg == pytest.approx(
            math.degrees(0.5 * math.atan2(1.0 / 3.0, 2.0 / 3.0)), abs=1e-9
        )
        unweighted = profiling.directionality_histogram(field, n_bins=6, weight_by_coherency=False)
        np.testing.assert_allclose(unweighted.histogram, [0, 0, 0, 0.5, 0.5, 0], atol=1e-12)

    def test_directionality_histogram_from_image_and_empty_weight(self):
        yy, _ = np.mgrid[0:41, 0:41].astype(np.float64)
        res = profiling.directionality_histogram(np.sin(2.0 * np.pi * yy / 8.0), n_bins=90)
        assert float(res.histogram.sum()) == pytest.approx(1.0, abs=1e-12)
        assert res.order_parameter == pytest.approx(1.0, abs=1e-9)
        assert res.dominant_angle_deg == pytest.approx(0.0, abs=1e-6)
        # Horizontal fibers fall on the 0-degree edge between bins 44 and 45.
        assert float(res.histogram[44] + res.histogram[45]) == pytest.approx(1.0, abs=1e-12)

        blank = profiling.directionality_histogram(np.full((9, 9), 3.0), n_bins=12)
        np.testing.assert_array_equal(blank.histogram, np.zeros(12))
        assert (blank.dominant_angle_deg, blank.dispersion_deg, blank.order_parameter) == (0.0, 0.0, 0.0)


def test_scipy_profiling_gaussian_smoothing_and_radial_means_match_ndimage():
    ndimage = pytest.importorskip("scipy.ndimage")
    rng = np.random.default_rng(19)
    image = rng.normal(0.0, 1.0, (40, 40))
    # sigma = 2: ceil(4 sigma) == int(4 sigma + 0.5) == 8, so the kernels coincide; both
    # normalise to unit sum and replicate the edge pixels ("nearest").
    ours = profiling._gaussian_smooth(image, 2.0)
    theirs = ndimage.gaussian_filter(image, 2.0, mode="nearest", truncate=4.0)
    np.testing.assert_allclose(ours, theirs, rtol=0, atol=1e-12)

    # Radial means about an integer centre equal ndimage.mean over floor(distance) labels.
    yy, xx = np.mgrid[0:41, 0:41]
    dist = np.hypot(yy - 20.0, xx - 20.0)
    values = rng.normal(5.0, 2.0, (41, 41))
    res = profiling.radial_profile(values, center=(20.0, 20.0), max_radius=15.0)
    labels = np.floor(dist).astype(int)
    labels[dist > 15.0] = -1
    labels = np.where(labels < 0, 0, np.minimum(labels, 14) + 1)
    expected = ndimage.mean(values, labels=labels, index=np.arange(1, 16))
    np.testing.assert_allclose(res.profile, expected, rtol=0, atol=1e-12)


# ---------------------------------------------------------------------------
# 20. Classify (feature bank, forest evaluation, metrics, JSON round trip)
# ---------------------------------------------------------------------------


def _discrete_gaussian_kernel(sigma):
    """Normalised Gaussian taps `exp(-i^2 / 2 sigma^2)` for `|i| <= ceil(3 sigma)` (classify's)."""
    rad = max(1, int(math.ceil(3.0 * sigma)))
    offsets = np.arange(-rad, rad + 1, dtype=np.float64)
    taps = np.exp(-0.5 * (offsets / sigma) ** 2)
    return offsets, taps / taps.sum()


# Hand-built CART tree, all probabilities dyadic: root splits on feature 1 at 0.5; its right child
# splits on feature 0 at -0.25. Rows with `f <= threshold` go left (inclusive).
_BRANCHED_TREE = {
    "feature": [1, -1, 0, -1, -1],
    "threshold": [0.5, 0.0, -0.25, 0.0, 0.0],
    "left": [1, -1, 3, -1, -1],
    "right": [2, -1, 4, -1, -1],
    "probs": [[0.5, 0.5], [1.0, 0.0], [0.5, 0.5], [0.75, 0.25], [0.0, 1.0]],
}
_LEAF_TREE = {
    "feature": [-1],
    "threshold": [0.0],
    "left": [-1],
    "right": [-1],
    "probs": [[0.25, 0.75]],
}


class TestClassifyValidation:
    def test_reflect_indices_are_mirror_without_edge_repeat(self):
        np.testing.assert_array_equal(classify._reflect_indices(4, 2), [2, 1, 0, 1, 2, 3, 2, 1])
        # Pads longer than the axis keep reflecting back and forth with period 2 (n - 1).
        np.testing.assert_array_equal(
            classify._reflect_indices(3, 5), [1, 0, 1, 2, 1, 0, 1, 2, 1, 0, 1, 2, 1]
        )
        np.testing.assert_array_equal(classify._reflect_indices(1, 2), [0, 0, 0, 0, 0])
        # numpy's "reflect" padding is the same mirror.
        base = np.arange(6)
        np.testing.assert_array_equal(
            base[classify._reflect_indices(6, 3)], np.pad(base, 3, mode="reflect")
        )

    def test_central_and_second_differences_with_reflection(self):
        values = np.array([1.0, 4.0, 9.0, 16.0])
        # Padded with mirror: [4, 1, 4, 9, 16, 9].
        np.testing.assert_array_equal(classify._central_diff_axis(values, 0), [0.0, 4.0, 6.0, 0.0])
        np.testing.assert_array_equal(
            classify._second_diff_axis(values, 0), [6.0, 2.0, 2.0, -14.0]
        )
        # Single-sample axes have no neighbours.
        np.testing.assert_array_equal(classify._central_diff_axis(np.array([5.0]), 0), [0.0])
        np.testing.assert_array_equal(classify._second_diff_axis(np.array([5.0]), 0), [0.0])
        # The axis argument is honoured on a 2D array.
        grid = np.tile(values, (3, 1))
        np.testing.assert_array_equal(
            classify._second_diff_axis(grid, 1), np.tile([6.0, 2.0, 2.0, -14.0], (3, 1))
        )
        np.testing.assert_array_equal(classify._second_diff_axis(grid, 0), np.zeros((3, 4)))

    def test_gaussian_blur_is_normalised_separable_and_sigma_zero_is_identity(self):
        rng = np.random.default_rng(20)
        image = rng.normal(0.0, 1.0, (9, 11))
        same = classify._gaussian_blur_nd(image, 0)
        np.testing.assert_array_equal(same, image)
        assert same is not image  # a copy, never an alias

        # Impulse response far from the borders is the outer product of the normalised taps.
        impulse = np.zeros((21, 21))
        impulse[10, 10] = 1.0
        offsets, taps = _discrete_gaussian_kernel(1.0)
        rad = len(offsets) // 2
        blurred = classify._gaussian_blur_nd(impulse, 1.0)
        np.testing.assert_allclose(
            blurred[10 - rad : 11 + rad, 10 - rad : 11 + rad], np.outer(taps, taps), atol=1e-15
        )
        assert float(blurred.sum()) == pytest.approx(1.0, abs=1e-12)

        # Constants are preserved at the borders too (mirror reflection, unit-sum kernel).
        np.testing.assert_allclose(
            classify._gaussian_blur_nd(np.full((7, 5), 3.5), 2.0), 3.5, rtol=0, atol=1e-12
        )

    def test_sigma_validation_rejects_non_positive_and_malformed(self):
        for bad in ([0.0], [-1.0], [1.0, 0.0], [float("nan")], [float("inf")], [True], ["1"], [], "1"):
            with pytest.raises(ValueError):
                classify._validate_sigmas(bad)
        assert classify._validate_sigmas([1, 2.5, np.float32(4.0)]) == (1.0, 2.5, 4.0)
        with pytest.raises(ValueError):
            classify.extract_pixel_features_2d(np.zeros((8, 8)), sigmas=[0])
        with pytest.raises(ValueError):
            classify.extract_pixel_features_2d(np.zeros((8, 8)), features=["bogus"])

    def test_quadratic_surface_features_are_exact(self):
        # f = a y^2/2 + b y x + c x^2/2. A mirror-boundary Gaussian leaves the interior Hessian
        # untouched and raises the surface by (a + c)/2 * v (v = discrete kernel variance), so
        # the second differences give a, c, the mixed central difference gives b: exactly.
        a, b, c = 2.0, 1.0, -1.0
        surface = _quadratic_2d(a, b, c, shape=(48, 48))
        sigmas = (1.0, 2.0)
        stack, names = classify.extract_pixel_features_2d(
            surface, sigmas=sigmas, features=("gaussian", "laplacian", "hessian")
        )
        assert stack.dtype == np.float32 and stack.shape == (8, 48, 48)
        assert names == (
            "gaussian_s1", "laplacian_s1", "hessian_l1_s1", "hessian_l2_s1",
            "gaussian_s2", "laplacian_s2", "hessian_l1_s2", "hessian_l2_s2",
        )  # fmt: skip
        inner = (slice(10, -10), slice(10, -10))
        half_trace, radius = 0.5 * (a + c), math.hypot(0.5 * (a - c), b)
        for k, sigma in enumerate(sigmas):
            gauss, lap, l1, l2 = stack[4 * k : 4 * k + 4]
            s2 = sigma * sigma
            offsets, taps = _discrete_gaussian_kernel(sigma)
            variance = float(np.sum(taps * offsets**2))
            np.testing.assert_allclose(
                gauss[inner], (surface + 0.5 * (a + c) * variance)[inner], rtol=0, atol=2e-3
            )
            np.testing.assert_allclose(lap[inner], s2 * (a + c), rtol=0, atol=1e-5)
            # Eigenvalues of s^2 [[a, b], [b, c]], ordered l1 >= l2.
            np.testing.assert_allclose(l1[inner], s2 * (half_trace + radius), rtol=0, atol=1e-5)
            np.testing.assert_allclose(l2[inner], s2 * (half_trace - radius), rtol=0, atol=1e-5)
            assert np.all(l1 >= l2)

    def test_linear_ramp_gradient_and_constant_image_features(self):
        yy, xx = np.mgrid[0:40, 0:40].astype(np.float64)
        stack, names = classify.extract_pixel_features_2d(
            3.0 * xx + 4.0 * yy, sigmas=(1.0,), features=("gradient",)
        )
        assert names == ("gradient_s1",)
        np.testing.assert_allclose(stack[0][8:-8, 8:-8], 5.0, rtol=0, atol=1e-4)

        flat, flat_names = classify.extract_pixel_features_2d(np.full((24, 24), 6.0), sigmas=(1.0,))
        assert flat_names[0] == "gaussian_s1"
        for name, plane in zip(flat_names, flat, strict=True):
            expected = 6.0 if name.startswith("gaussian") else 0.0
            np.testing.assert_allclose(plane, expected, rtol=0, atol=1e-6, err_msg=name)

    def test_compute_metrics_with_unequal_and_absent_classes(self):
        # Class 2 never occurs and is never predicted: its F1 and IoU are 0/0 -> 0.0 (counted
        # in the macro average over all three classes).
        y_true = np.array([0, 0, 0, 0, 0, 1, 1, 1])
        y_pred = np.array([0, 0, 0, 0, 1, 1, 1, 0])
        metrics = classify._compute_metrics(
            y_true, y_pred, 3, 0.5, ("fa", "fb"), np.array([1.0, 3.0])
        )
        np.testing.assert_array_equal(metrics.confusion_matrix, [[4, 1, 0], [1, 2, 0], [0, 0, 0]])
        assert metrics.accuracy == pytest.approx(6.0 / 8.0, abs=1e-15)
        # class 0: tp 4, fp 1, fn 1; class 1: tp 2, fp 1, fn 1.
        assert metrics.macro_f1 == pytest.approx((8.0 / 10.0 + 4.0 / 6.0 + 0.0) / 3.0, abs=1e-15)
        assert metrics.mean_iou == pytest.approx((4.0 / 6.0 + 2.0 / 4.0 + 0.0) / 3.0, abs=1e-15)
        assert metrics.oob_accuracy == 0.5
        assert metrics.feature_importances == {"fa": 0.25, "fb": 0.75}

        # A class that is predicted but absent from the truth has tp = 0 -> F1 = IoU = 0.
        metrics = classify._compute_metrics(
            np.array([0, 0, 1, 1]), np.array([0, 2, 1, 1]), 3, None, ("f",), np.zeros(1)
        )
        np.testing.assert_array_equal(metrics.confusion_matrix, [[1, 0, 1], [0, 2, 0], [0, 0, 0]])
        assert metrics.accuracy == 0.75
        assert metrics.macro_f1 == pytest.approx((2.0 / 3.0 + 1.0 + 0.0) / 3.0, abs=1e-15)
        assert metrics.mean_iou == pytest.approx((0.5 + 1.0 + 0.0) / 3.0, abs=1e-15)
        assert metrics.oob_accuracy is None
        assert metrics.feature_importances == {"f": 0.0}  # zero raw importance stays zero

        empty = classify._compute_metrics(
            np.array([], dtype=np.int64), np.array([], dtype=np.int64), 2, None, ("f",), np.zeros(1)
        )
        assert empty.accuracy == 0.0 and empty.macro_f1 == 0.0 and empty.mean_iou == 0.0
        np.testing.assert_array_equal(empty.confusion_matrix, np.zeros((2, 2)))

    def test_evaluate_tree_exact_dyadic_leaves(self):
        # Leaf-only tree: every sample receives the root probabilities.
        rows = np.array([[0.0, 5.0, -3.0], [1.0, -1.0, 2.0]])
        np.testing.assert_array_equal(
            classify._evaluate_tree(_LEAF_TREE, rows), np.tile([0.25, 0.75], (3, 1))
        )
        # Columns are (f0, f1) per sample.
        rows = np.array(
            [
                [9.0, -0.25, 0.0, -1.0, 0.0],  # f0
                [0.5, 0.75, 0.75, 0.25, -7.0],  # f1
            ]
        )
        # f1 <= 0.5 -> leaf 1 (equality goes left); else f0 <= -0.25 -> leaf 3, otherwise leaf 4.
        expected = [[1.0, 0.0], [0.75, 0.25], [0.0, 1.0], [1.0, 0.0], [1.0, 0.0]]
        np.testing.assert_array_equal(classify._evaluate_tree(_BRANCHED_TREE, rows), expected)
        assert classify._evaluate_tree(_BRANCHED_TREE, np.empty((2, 0))).shape == (0, 2)

    def test_evaluate_forest_averages_trees_and_rows_sum_to_one(self):
        rows = np.array([[0.0, -0.25, 3.0], [0.9, 0.9, 0.1]])
        forest = classify._evaluate_forest([_LEAF_TREE, _BRANCHED_TREE], rows)
        assert forest.dtype == np.float32 and forest.shape == (3, 2)
        # Branched tree gives leaf 4 = [0, 1], leaf 3 = [.75, .25], leaf 1 = [1, 0] on the rows.
        expected = 0.5 * (
            np.array([[0.25, 0.75]] * 3) + np.array([[0.0, 1.0], [0.75, 0.25], [1.0, 0.0]])
        )
        np.testing.assert_array_equal(forest, expected.astype(np.float32))
        np.testing.assert_allclose(forest.sum(axis=1), 1.0, atol=1e-6)
        assert classify._evaluate_forest([_LEAF_TREE], np.empty((2, 0))).shape == (0, 2)
        with pytest.raises(ValueError):
            classify._evaluate_forest([], rows)

        # A forest trained from scratch also yields float32 rows summing to 1.
        rng = np.random.default_rng(3)
        x = np.stack([np.linspace(-1.0, 1.0, 40), rng.normal(0.0, 1.0, 40)], axis=1)
        y = (x[:, 0] > 0.0).astype(np.int32)
        trees, metrics = classify._train_random_forest(
            x, y, 2, ("f0", "f1"), n_trees=7, max_depth=4, min_samples_leaf=1, seed=11
        )
        probs = classify._evaluate_forest(trees, np.ascontiguousarray(x.T))
        np.testing.assert_allclose(probs.sum(axis=1), 1.0, atol=1e-6)
        assert int(metrics.confusion_matrix.sum()) == 40
        assert metrics.accuracy == pytest.approx(float(np.trace(metrics.confusion_matrix)) / 40.0)
        assert metrics.accuracy >= 0.9
        assert sum(metrics.feature_importances.values()) == pytest.approx(1.0, abs=1e-12)
        assert metrics.feature_importances["f0"] > metrics.feature_importances["f1"]

    def test_classifier_json_round_trip_is_exact(self):
        # Pixel model built by hand around the dyadic trees and a computed metrics record.
        metrics = classify._compute_metrics(
            np.array([0, 0, 1, 1]), np.array([0, 1, 1, 1]), 2, 0.75, ("f0", "f1"), np.array([1.0, 1.0])
        )
        pixel = classify.PixelClassifierModel(
            trees=[_LEAF_TREE, _BRANCHED_TREE],
            classes=(1, 2),
            class_names=("bg", "fg"),
            feature_names=("f0", "f1"),
            sigmas=(1.0, 2.5),
            features=("gaussian", "hessian"),
            ndim=2,
            metrics=metrics,
            seed=7,
        )
        text = classify.classifier_to_json(pixel)
        loaded = classify.classifier_from_json(text)
        assert isinstance(loaded, classify.PixelClassifierModel)
        assert loaded.trees == pixel.trees
        assert (loaded.classes, loaded.class_names, loaded.feature_names) == (
            pixel.classes, pixel.class_names, pixel.feature_names,
        )  # fmt: skip
        assert (loaded.sigmas, loaded.features, loaded.ndim, loaded.seed) == (
            pixel.sigmas, pixel.features, 2, 7,
        )  # fmt: skip
        assert loaded.metrics.accuracy == metrics.accuracy
        assert loaded.metrics.oob_accuracy == 0.75
        np.testing.assert_array_equal(loaded.metrics.confusion_matrix, metrics.confusion_matrix)
        assert loaded.metrics.feature_importances == metrics.feature_importances
        assert classify.classifier_to_json(loaded) == text  # text-level fixed point

        rng = np.random.default_rng(1)
        rows = rng.normal(0.0, 1.0, (2, 50))
        np.testing.assert_array_equal(
            classify._evaluate_forest(loaded.trees, rows),
            classify._evaluate_forest(pixel.trees, rows),
        )

    def test_object_classifier_prediction_survives_json_round_trip(self, tmp_path):
        rng = np.random.default_rng(8)
        area = np.concatenate([rng.normal(20.0, 2.0, 30), rng.normal(60.0, 2.0, 30)])
        circ = rng.uniform(0.0, 1.0, 60)
        rows = [{"Area": float(a), "Circ": float(c)} for a, c in zip(area, circ, strict=True)]
        labels = ["small"] * 30 + ["large"] * 30
        model = classify.train_object_classifier(rows, labels, n_trees=9, seed=5)
        assert model.classes == ("large", "small")  # sorted class order
        before, before_probs = classify.predict_object_classes(
            model, rows, return_probabilities=True
        )
        assert float(np.mean(before == np.array(labels))) >= 0.95
        np.testing.assert_allclose(before_probs.sum(axis=1), 1.0, atol=1e-6)

        path = tmp_path / "object_model.json"
        text = classify.classifier_to_json(model, path)
        assert path.read_text(encoding="utf-8") == text
        for source in (text, str(path), path):
            loaded = classify.classifier_from_json(source)
            assert isinstance(loaded, classify.ObjectClassifierModel)
            after, after_probs = classify.predict_object_classes(
                loaded, rows, return_probabilities=True
            )
            np.testing.assert_array_equal(after, before)
            np.testing.assert_array_equal(after_probs, before_probs)  # bitwise float32
        with pytest.raises(TypeError):
            classify.classifier_to_json("not a model")
        with pytest.raises(ValueError):
            classify.classifier_from_json('{"version": 1}')


def test_scipy_classify_gaussian_reflection():
    ndimage = pytest.importorskip("scipy.ndimage")
    rng = np.random.default_rng(21)
    image = rng.normal(0.0, 1.0, (17, 13))
    # Integer sigma: ceil(3 sigma) == int(3 sigma + 0.5) == scipy's radius at truncate=3, and
    # scipy's "mirror" mode is the same edge-excluding reflection as `_reflect_indices`.
    for sigma in (1, 2):
        ours = classify._gaussian_blur_nd(image, float(sigma))
        theirs = ndimage.gaussian_filter(image, sigma, mode="mirror", truncate=3.0)
        np.testing.assert_allclose(ours, theirs, rtol=0, atol=1e-12)


# ---------------------------------------------------------------------------
# 21. Auto Threshold (histogram masking, polarity/endpoint rules, method controls)
# ---------------------------------------------------------------------------


def _two_box_image():
    """420 pixels: ten of each grey level in `40..60` and `190..210` (two flat, symmetric modes)."""
    levels = np.concatenate([np.arange(40, 61), np.arange(190, 211)])
    return np.repeat(levels, 10).astype(np.uint8).reshape(20, 21)


def _otsu_between_class_variance(hist):
    """Brute-force `w0 w1 (m0 - m1)^2` for every cut `t = 0..254` (class 0 is `level <= t`)."""
    counts = np.asarray(hist, dtype=np.float64)
    levels = np.arange(256, dtype=np.float64)
    total = counts.sum()
    out = np.zeros(255)
    for t in range(255):
        n0 = counts[: t + 1].sum()
        n1 = total - n0
        if n0 == 0 or n1 == 0:
            continue
        m0 = float((levels[: t + 1] * counts[: t + 1]).sum() / n0)
        m1 = float((levels[t + 1 :] * counts[t + 1 :]).sum() / n1)
        out[t] = (n0 / total) * (n1 / total) * (m0 - m1) ** 2
    return out


@contextlib.contextmanager
def _auto_threshold_session():
    """Context manager saving/restoring `auto_threshold._default_*` and `Auto Threshold` command."""
    from pyfiji.ij1 import executer, macro
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    default_names = [name for name in vars(auto_threshold) if name.startswith("_default_")]
    saved_defaults = {name: getattr(auto_threshold, name) for name in default_names}
    saved_cmd = executer.COMMANDS.get("Auto Threshold")
    saved_derived = executer.DERIVED_FROM.get("Auto Threshold")
    WindowManager.reset()
    IJ.logs.clear()
    macro.reset()
    try:
        yield saved_defaults
    finally:
        for name, value in saved_defaults.items():
            setattr(auto_threshold, name, value)
        WindowManager.reset()
        IJ.logs.clear()
        macro.reset()
        if saved_cmd is None:
            executer.COMMANDS.pop("Auto Threshold", None)
        else:
            executer.COMMANDS["Auto Threshold"] = saved_cmd
        if saved_derived is None:
            executer.DERIVED_FROM.pop("Auto Threshold", None)
        else:
            executer.DERIVED_FROM["Auto Threshold"] = saved_derived


@pytest.fixture
def auto_threshold_state():
    """Run a test against a clean `Auto Threshold` registry/session, restoring it afterwards."""
    with _auto_threshold_session() as saved_defaults:
        yield saved_defaults


def _run_auto_threshold(pixels, options):
    """Install the command, run it on a fresh 8-bit image through the macro seam, return the imp."""
    from pyfiji.ij1 import executer
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.window_manager import WindowManager

    auto_threshold.install()
    imp = ImagePlus("two_box.tif", pixels.copy())
    WindowManager.set_current_image(imp)
    executer.run_with_options("Auto Threshold", options)
    return imp


class TestAutoThresholdValidation:
    @staticmethod
    def _counting_image():
        arr = np.zeros((6, 6), dtype=np.uint8)
        arr[3:5, :] = 128
        arr[5, :] = 255
        arr[5, 0] = 7
        return arr

    def test_compute_histogram_counts_masks_and_roi_bounding_box(self):
        from pyfiji.ij1 import roi as roi_module
        from pyfiji.ij1.image_plus import ImagePlus

        imp = ImagePlus("counting.tif", self._counting_image())
        hist = auto_threshold.compute_histogram(imp)
        assert len(hist) == 256 and sum(hist) == 36
        assert (hist[0], hist[7], hist[128], hist[255]) == (18, 1, 12, 5)
        assert sum(hist) == hist[0] + hist[7] + hist[128] + hist[255]

        black = auto_threshold.compute_histogram(imp, ignore_black=True)
        assert (black[0], black[7], black[128], black[255]) == (0, 1, 12, 5)
        white = auto_threshold.compute_histogram(imp, ignore_white=True)
        assert (white[0], white[7], white[128], white[255]) == (18, 1, 12, 0)
        both = auto_threshold.compute_histogram(imp, ignore_black=True, ignore_white=True)
        assert (both[0], both[255], sum(both)) == (0, 0, 13)

        # Rectangle x=1..3, y=2..4: one row of 0s (3 px) and two rows of 128 (6 px).
        imp.roi = roi_module.Roi(x=1, y=2, width=3, height=3)
        boxed = auto_threshold.compute_histogram(imp)
        assert (boxed[0], boxed[128], sum(boxed)) == (3, 6, 9)
        # The ROI is clipped to the image: x=4..7 of 6 columns leaves columns 4..5.
        imp.roi = roi_module.Roi(x=4, y=4, width=4, height=4)
        clipped = auto_threshold.compute_histogram(imp)
        assert (clipped[128], clipped[255], sum(clipped)) == (2, 2, 4)

    def test_compute_histogram_stack_modes(self):
        from pyfiji.ij1.image_plus import ImagePlus

        first = self._counting_image()
        second = np.full((6, 6), 200, dtype=np.uint8)
        imp = ImagePlus("stack.tif", np.stack([first, second], axis=0))
        assert imp.stack_size() == 2

        single = auto_threshold.compute_histogram(imp)  # current slice (1)
        assert single[200] == 0 and sum(single) == 36
        pooled = auto_threshold.compute_histogram(imp, use_stack_histogram=True)
        assert pooled[200] == 36 and pooled[0] == 18 and pooled[128] == 12 and sum(pooled) == 72
        slice_two = auto_threshold.compute_histogram(imp, slice_index=2)
        assert slice_two[200] == 36 and sum(slice_two) == 36
        # Masking applies after pooling.
        masked = auto_threshold.compute_histogram(
            imp, use_stack_histogram=True, ignore_black=True, ignore_white=True
        )
        assert (masked[0], masked[255], masked[200], sum(masked)) == (0, 0, 36, 49)

    def test_threshold_bounds_follow_object_polarity(self):
        assert auto_threshold._threshold_bounds(60, True) == (61.0, 255.0)
        assert auto_threshold._threshold_bounds(60, False) == (0.0, 60.0)
        assert auto_threshold._threshold_bounds(0, True) == (1.0, 255.0)
        assert auto_threshold._threshold_bounds(0, False) == (0.0, 0.0)
        # Out-of-range thresholds clamp to 0..255.
        assert auto_threshold._threshold_bounds(-5, False) == (0.0, 0.0)
        assert auto_threshold._threshold_bounds(300, False) == (0.0, 255.0)
        assert auto_threshold._threshold_bounds(300, True) == (255.0, 255.0)
        # Endpoint: with t = 255 and white objects the *displayed* range clamps to [255, 255],
        # although no pixel can exceed 255, so the binarised mask is empty.
        assert auto_threshold._threshold_bounds(255, True) == (255.0, 255.0)
        plane = np.array([[0, 254, 255]], dtype=np.uint8)
        np.testing.assert_array_equal(auto_threshold._binarize_plane(plane, 255, True), [[0, 0, 0]])
        np.testing.assert_array_equal(
            auto_threshold._binarize_plane(plane, 255, False), [[255, 255, 255]]
        )

    def test_binarize_plane_equality_and_polarity(self):
        plane = np.array([[0, 59, 60], [61, 200, 255]], dtype=np.uint8)
        bright = auto_threshold._binarize_plane(plane, 60, True)
        dark = auto_threshold._binarize_plane(plane, 60, False)
        assert bright.dtype == np.uint8 and dark.dtype == np.uint8
        # Pixels equal to t are background for white objects (plane > t) but objects otherwise.
        np.testing.assert_array_equal(bright, [[0, 0, 0], [255, 255, 255]])
        np.testing.assert_array_equal(dark, [[255, 255, 255], [0, 0, 0]])
        np.testing.assert_array_equal(bright, 255 - dark)  # exact complements for any t
        # The binarised mask agrees with the reported bounds: lower <= pixel <= upper.
        for white in (True, False):
            lower, upper = auto_threshold._threshold_bounds(60, white)
            expected = np.where((plane >= lower) & (plane <= upper), 255, 0)
            np.testing.assert_array_equal(auto_threshold._binarize_plane(plane, 60, white), expected)

    def test_method_thresholds_on_symmetric_two_box_histogram(self):
        from pyfiji.ij1 import auto_thresholder

        pixels = _two_box_image()
        hist = [int(v) for v in np.bincount(pixels.ravel(), minlength=256)]
        assert sum(hist) == 420 and hist[40] == 10 and hist[210] == 10
        # Otsu: between-class variance is flat on 60..189; the first maximiser is level 60.
        variance = _otsu_between_class_variance(hist)
        plateau = np.flatnonzero(variance == variance.max())
        assert (plateau[0], plateau[-1]) == (60, 189)
        assert auto_thresholder.get_threshold("Otsu", hist) == 60
        # Mean and IsoData: the symmetric modes have means 50 and 200 -> global mean and the
        # IsoData fixed point (50 + 200) / 2 are both 125.
        assert auto_thresholder.get_threshold("Mean", hist) == 125
        assert auto_thresholder.get_threshold("IsoData", hist) == 125
        # Pinned regression controls for the geometric methods on the same histogram.
        assert auto_thresholder.get_threshold("Triangle", hist) == 62
        assert auto_thresholder.get_threshold("Moments", hist) == 190

    @pytest.mark.parametrize(
        ("method", "threshold"),
        [("Otsu", 60), ("Mean", 125), ("IsoData", 125), ("Triangle", 62), ("Moments", 190)],
    )
    def test_run_binarises_with_method_threshold(self, auto_threshold_state, method, threshold):
        pixels = _two_box_image()
        white = _run_auto_threshold(pixels, f"method={method} white")
        np.testing.assert_array_equal(white.plane(), np.where(pixels > threshold, 255, 0))
        assert (white.min_threshold, white.max_threshold) == (float(threshold + 1), 255.0)

        dark = _run_auto_threshold(pixels, f"method={method}")
        np.testing.assert_array_equal(dark.plane(), np.where(pixels <= threshold, 255, 0))
        assert (dark.min_threshold, dark.max_threshold) == (0.0, float(threshold))

    def test_run_set_threshold_keeps_pixels_and_macro_does_not_touch_defaults(
        self, auto_threshold_state
    ):
        pixels = _two_box_image()
        imp = _run_auto_threshold(pixels, "method=Otsu white set_threshold")
        np.testing.assert_array_equal(imp.plane(), pixels)
        assert imp.is_threshold()
        assert (imp.min_threshold, imp.max_threshold) == (61.0, 255.0)
        # Macro invocations never mutate the session-sticky dialog defaults.
        for name, value in auto_threshold_state.items():
            assert getattr(auto_threshold, name) == value, name

    def test_run_ignore_black_changes_the_histogram_the_method_sees(self, auto_threshold_state):
        from pyfiji.ij1 import auto_thresholder

        pixels = _two_box_image()
        pixels[0, :] = 0  # 21 black pixels on top of the two boxes
        hist = [int(v) for v in np.bincount(pixels.ravel(), minlength=256)]
        masked = list(hist)
        masked[0] = 0
        t_all = auto_thresholder.get_threshold("Mean", hist)
        t_masked = auto_thresholder.get_threshold("Mean", masked)
        assert t_all < t_masked  # the 21 black pixels pull the Mean down
        imp = _run_auto_threshold(pixels, "method=Mean white ignore_black")
        np.testing.assert_array_equal(imp.plane(), np.where(pixels > t_masked, 255, 0))

    def test_default_globals_are_restored_between_tests(self, auto_threshold_state):
        assert auto_threshold._default_method == "Default"
        assert auto_threshold._default_white is True
        assert auto_threshold._default_ignore_black is False
        assert auto_threshold._default_use_stack_histogram is False

        with _auto_threshold_session():
            auto_threshold._default_method = "Otsu"
            auto_threshold._default_white = False
            assert auto_threshold._default_method == "Otsu"

        assert auto_threshold._default_method == "Default"
        assert auto_threshold._default_white is True


def test_skimage_auto_threshold_otsu_matches():
    filters = pytest.importorskip("skimage.filters")
    from pyfiji.ij1 import auto_thresholder

    rng = np.random.default_rng(21)
    noisy = np.clip(
        np.concatenate([rng.normal(70.0, 12.0, 4000), rng.normal(170.0, 12.0, 4000)]), 0, 255
    ).astype(np.uint8)
    for pixels in (noisy.reshape(80, 100), _two_box_image()):
        hist = [int(v) for v in np.bincount(pixels.ravel(), minlength=256)]
        ours = auto_thresholder.get_threshold("Otsu", hist)
        theirs = int(filters.threshold_otsu(pixels))
        # Both maximise the between-class variance (ties may resolve to different plateau cuts).
        variance = _otsu_between_class_variance(hist)
        assert variance[ours] == pytest.approx(variance.max(), rel=1e-12)
        assert variance[theirs] == pytest.approx(variance.max(), rel=1e-12)
        # Both treat the threshold as the last level of the lower class.
        assert (pixels > ours).sum() == sum(hist[ours + 1 :])
    # Exact value on an untied noisy histogram.
    hist = [int(v) for v in np.bincount(noisy, minlength=256)]
    variance = _otsu_between_class_variance(hist)
    if np.count_nonzero(variance == variance.max()) == 1:
        assert auto_thresholder.get_threshold("Otsu", hist) == int(filters.threshold_otsu(noisy))


# ---------------------------------------------------------------------------
# Optional external cross-checks (skipped automatically when scipy/skimage absent)
# ---------------------------------------------------------------------------


def test_optional_scipy_cross_checks():
    scipy_stats = pytest.importorskip("scipy.stats")
    scipy_ndimage = pytest.importorskip("scipy.ndimage")

    rng = np.random.default_rng(1234)
    a = rng.normal(50.0, 10.0, size=(32, 32))
    b = 0.6 * a + rng.normal(20.0, 8.0, size=(32, 32))
    r_pyfiji = colocalization.pearson_r(a, b)
    r_scipy = float(scipy_stats.pearsonr(a.ravel(), b.ravel()).statistic)
    assert r_pyfiji == pytest.approx(r_scipy, abs=1e-12)

    zz, yy, xx = np.mgrid[0:12, 0:20, 0:20]
    mask = (zz - 6) ** 2 + (yy - 10) ** 2 + (xx - 10) ** 2 <= 4 ** 2
    edt_pyfiji = analysis3d.distance_transform_3d(mask, spacing=(1.5, 1.0, 0.5))
    edt_scipy = scipy_ndimage.distance_transform_edt(mask, sampling=(1.5, 1.0, 0.5))
    assert np.allclose(edt_pyfiji, edt_scipy, atol=1e-5)


def test_optional_skimage_cross_checks():
    sk_measure = pytest.importorskip("skimage.measure")

    yy, xx = np.mgrid[0:32, 0:32]
    annulus = ((yy - 16) ** 2 + (xx - 16) ** 2 <= 10 ** 2) & (
        ((yy - 16) ** 2 + (xx - 16) ** 2) > 4 ** 2
    )
    assert morphometry.euler_characteristic(annulus, connectivity=4) == int(
        sk_measure.euler_number(annulus, connectivity=1)
    )
