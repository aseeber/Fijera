"""Comprehensive tests for `pyfiji.ext.optics` and Item 10 `tracking.py` upgrades."""
from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from pyfiji.ext import deconvolution, optics, registration, tracking
from pyfiji.ext.smlm import Emitter
from pyfiji.ij1 import composite_image, roi as roi_mod
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut


def _gaussian_2d_field(
    shape: tuple[int, int],
    centers: list[tuple[float, float, float, float, float]],
    bg: float = 10.0,
) -> np.ndarray:
    """Render `(y, x, amp, sy, sx)` 2D Gaussian beads."""
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float64)
    img = np.full(shape, bg, dtype=np.float64)
    for cy, cx, amp, sy, sx in centers:
        img += amp * np.exp(-0.5 * (((yy - cy) / sy) ** 2 + ((xx - cx) / sx) ** 2))
    return img


def _gaussian_3d_field(
    shape: tuple[int, int, int],
    centers: list[tuple[float, float, float, float, float, float, float]],
    bg: float = 5.0,
    tilt_dx_per_dz: float = 0.0,
) -> np.ndarray:
    """Render `(z, y, x, amp, sz, sy, sx)` 3D Gaussian beads with optional axial X tilt."""
    zz, yy, xx = np.mgrid[0 : shape[0], 0 : shape[1], 0 : shape[2]].astype(np.float64)
    vol = np.full(shape, bg, dtype=np.float64)
    for cz, cy, cx, amp, sz, sy, sx in centers:
        cx_z = cx + tilt_dx_per_dz * (zz - cz)
        vol += amp * np.exp(
            -0.5 * (((zz - cz) / sz) ** 2 + ((yy - cy) / sy) ** 2 + ((xx - cx_z) / sx) ** 2)
        )
    return vol


def test_zero_qt_imports_subprocess():
    """Importing optics/deconvolution/registration/tracking must not import PySide6/Qt."""
    code = (
        "import sys\n"
        "from pyfiji.ext import optics, deconvolution, registration, tracking\n"
        "bad = [m for m in sys.modules if m.startswith(('PySide6', 'shiboken6', 'pyfiji.ui'))]\n"
        "assert not bad, f'Unexpected Qt imports: {bad}'\n"
        "assert hasattr(deconvolution, 'estimate_psf_from_beads')\n"
        "assert hasattr(deconvolution, 'deconvolve_hyperstack')\n"
        "assert hasattr(deconvolution, 'correct_z_attenuation')\n"
        "assert hasattr(registration, 'calibrate_chromatic_shift')\n"
        "assert hasattr(registration, 'apply_chromatic_correction')\n"
        "assert hasattr(registration, 'register_volume_timelapse')\n"
        "print('OK')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert proc.stdout.strip() == "OK"


# ---------------------------------------------------------------------------
# 1. Optical PSF QC from beads
# ---------------------------------------------------------------------------


def test_estimate_psf_from_beads_2d_anisotropic_and_abbe():
    """2D bead PSF QC extracts centered PSF, accurate FWHM X/Y, asymmetry, and Abbe ratio."""
    sx_true = 1.6
    sy_true = 2.4
    beads = [
        (16.3, 18.7, 500.0, sy_true, sx_true),
        (18.6, 48.2, 420.0, sy_true, sx_true),
        (48.1, 20.4, 480.0, sy_true, sx_true),
        (50.4, 52.8, 390.0, sy_true, sx_true),
    ]
    img = _gaussian_2d_field((68, 68), beads, bg=20.0)
    px_um = 0.065

    res = deconvolution.estimate_psf_from_beads(
        img,
        wavelength_nm=520.0,
        na=1.4,
        patch_radius=7,
        pixel_size_um=px_um,
    )
    assert isinstance(res, optics.OpticalQCResult)
    assert res.n_beads == 4
    assert res.psf.shape == (15, 15)
    assert float(np.sum(res.psf)) == pytest.approx(1.0, abs=1e-10)
    assert np.unravel_index(int(np.argmax(res.psf)), res.psf.shape) == (7, 7)
    assert res.unit == "µm"
    assert res.fwhm_z is None
    assert res.abbe_axial_expected is None
    assert res.abbe_ratio_z is None
    assert res.tilt_deg == 0.0

    fwhm_factor = 2.0 * math.sqrt(2.0 * math.log(2.0))
    exp_fx = fwhm_factor * sx_true * px_um
    exp_fy = fwhm_factor * sy_true * px_um
    assert res.fwhm_xy[0] == pytest.approx(exp_fx, rel=0.06)
    assert res.fwhm_xy[1] == pytest.approx(exp_fy, rel=0.06)
    assert res.asymmetry == pytest.approx(sy_true / sx_true, rel=0.06)

    exp_abbe_lat = (520.0 / 1000.0) / (2.0 * 1.4)
    assert res.abbe_lateral_expected == pytest.approx(exp_abbe_lat, rel=1e-12)
    assert res.abbe_ratio_xy == pytest.approx(0.5 * (res.fwhm_xy[0] + res.fwhm_xy[1]) / exp_abbe_lat)


def test_estimate_psf_from_beads_3d_calibrated_and_tilt():
    """3D calibrated ImagePlus bead PSF measures FWHM X/Y/Z, Abbe axial ratio, and tilt."""
    cal = Calibration()
    cal.pixel_width = 0.08
    cal.pixel_height = 0.08
    cal.pixel_depth = 0.2
    cal.set_unit("um")
    cal.set_z_unit("um")

    beads3 = [
        (10.2, 14.4, 15.6, 800.0, 2.0, 1.5, 1.5),
        (11.7, 32.3, 30.2, 750.0, 2.0, 1.5, 1.5),
    ]
    vol_untilted = _gaussian_3d_field((24, 46, 46), beads3, bg=10.0, tilt_dx_per_dz=0.0)
    imp_untilted = ImagePlus("beads3d", ArrayPlanes(vol_untilted.astype(np.float32)), image_type=GRAY32, calibration=cal)

    res0 = optics.estimate_psf_from_beads(imp_untilted, patch_radius=(5, 6, 6))
    assert res0.n_beads == 2
    assert res0.unit == "µm"
    assert res0.fwhm_z is not None
    assert res0.abbe_axial_expected is not None
    assert res0.abbe_ratio_z is not None
    fwhm_factor = 2.0 * math.sqrt(2.0 * math.log(2.0))
    assert res0.fwhm_xy[0] == pytest.approx(fwhm_factor * 1.5 * 0.08, rel=0.08)
    assert res0.fwhm_z == pytest.approx(fwhm_factor * 2.0 * 0.2, rel=0.08)
    assert res0.tilt_deg < 1.0

    # Tilted 3D PSF: dx/dz in physical space = (0.625 * 0.08) / 0.2 = 0.25 -> atan(0.25) ~= 14.04 deg
    vol_tilted = _gaussian_3d_field((24, 46, 46), beads3, bg=10.0, tilt_dx_per_dz=0.625)
    imp_tilted = ImagePlus("beads3d_tilt", ArrayPlanes(vol_tilted.astype(np.float32)), image_type=GRAY32, calibration=cal)
    res_tilt = optics.estimate_psf_from_beads(imp_tilted, patch_radius=(5, 6, 6))
    expected_deg = math.degrees(math.atan((0.625 * 0.08) / 0.2))
    assert res_tilt.tilt_deg == pytest.approx(expected_deg, abs=2.5)


def test_estimate_psf_from_beads_validation():
    """Invalid inputs raise clear ValueError."""
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(np.zeros((20, 20)))
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(np.ones((2, 2)))
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(np.ones((20, 20)), wavelength_nm=-10.0)


# ---------------------------------------------------------------------------
# 2. Chromatic shift calibration & correction
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("model", ["translation", "affine", "quadratic"])
def test_calibrate_and_apply_chromatic_correction_2d_and_emitters(model: str):
    """2D translation/affine/quadratic chromatic shift calibration works on images, ImagePlus, Emitters, Spots."""
    # Grid of 9 well-separated fiducial beads in reference channel
    ref_coords = [
        (14.0, 16.0), (14.0, 42.0), (14.0, 68.0),
        (42.0, 16.0), (42.0, 42.0), (42.0, 68.0),
        (68.0, 16.0), (68.0, 42.0), (68.0, 68.0),
    ]
    ref_img = _gaussian_2d_field(
        (84, 84), [(y, x, 500.0, 1.4, 1.4) for y, x in ref_coords], bg=5.0
    )

    # Apply known distortion from ref -> mov
    def _ref_to_mov(y: float, x: float) -> tuple[float, float]:
        if model == "translation":
            return y + 2.3, x - 1.7
        if model == "affine":
            return 1.02 * y + 0.03 * x + 1.5, -0.02 * y + 0.98 * x - 1.2
        # quadratic with pincushion term
        yn = (y - 42.0) / 40.0
        xn = (x - 42.0) / 40.0
        return y + 1.8 + 0.9 * yn * yn, x - 1.5 + 0.8 * xn * xn

    mov_coords = [_ref_to_mov(y, x) for y, x in ref_coords]
    mov_img = _gaussian_2d_field(
        (84, 84), [(y, x, 500.0, 1.4, 1.4) for y, x in mov_coords], bg=5.0
    )

    tfm = registration.calibrate_chromatic_shift(
        ref_img, mov_img, model=model, max_pair_distance=8.0
    )
    assert tfm["model"] == model
    assert tfm["ndim"] == 2
    assert tfm["n_pairs"] == 9
    assert tfm["rmse"] < 0.15

    # Correct moving image -> correlates tightly with reference image
    corr_arr = registration.apply_chromatic_correction(mov_img, tfm)
    assert corr_arr.shape == mov_img.shape
    corr_coeff = float(np.corrcoef(ref_img.ravel(), corr_arr.ravel())[0, 1])
    assert corr_coeff > 0.995

    # Correct Emitter & Spot sequences
    emitters = [
        Emitter(frame=0, x=mx, y=my, photons=1000.0, background=5.0, sigma_x=1.4, sigma_y=1.4, uncertainty_xy=0.05, snr=20.0)
        for my, mx in mov_coords
    ]
    corr_em = optics.apply_chromatic_correction(emitters, tfm)
    assert len(corr_em) == len(ref_coords)
    for (ry, rx), em in zip(ref_coords, corr_em, strict=True):
        assert math.hypot(em.y - ry, em.x - rx) < 0.15

    spots = [tracking.Spot(id=i, frame=0, y=my, x=mx) for i, (my, mx) in enumerate(mov_coords)]
    corr_sp = optics.apply_chromatic_correction(spots, tfm)
    for (ry, rx), sp in zip(ref_coords, corr_sp, strict=True):
        assert math.hypot(sp.y - ry, sp.x - rx) < 0.15

    # Multi-channel ImagePlus selective channel correction preserves ch0 & calibration
    cal = Calibration()
    cal.pixel_width = 0.1
    cal.pixel_height = 0.1
    cal.set_unit("um")
    cube = np.stack([ref_img, mov_img], axis=0)[None, None, :, :, :].astype(np.float32)
    imp = ImagePlus("chrom", ArrayPlanes(cube), image_type=GRAY32, calibration=cal)
    imp_corr = registration.apply_chromatic_correction(imp, tfm, channels=[1])
    assert imp_corr.calibration.pixel_width == pytest.approx(0.1)
    assert np.allclose(imp_corr.planes.plane(0, 0, 0), ref_img.astype(np.float32))
    assert float(np.corrcoef(ref_img.ravel(), imp_corr.planes.plane(0, 0, 1).ravel())[0, 1]) > 0.995


def test_calibrate_and_apply_chromatic_correction_3d():
    """3D affine chromatic calibration & correction aligns 3D volumes and 3D Spots."""
    ref_pts = [
        (8.0, 12.0, 12.0), (8.0, 12.0, 26.0), (8.0, 26.0, 12.0),
        (16.0, 12.0, 26.0), (16.0, 26.0, 26.0), (16.0, 26.0, 12.0),
    ]
    ref_vol = _gaussian_3d_field(
        (24, 38, 38), [(z, y, x, 600.0, 1.3, 1.3, 1.3) for z, y, x in ref_pts], bg=2.0
    )
    mov_pts = [(z + 1.4, y - 1.2, x + 0.9) for z, y, x in ref_pts]
    mov_vol = _gaussian_3d_field(
        (24, 38, 38), [(z, y, x, 600.0, 1.3, 1.3, 1.3) for z, y, x in mov_pts], bg=2.0
    )
    tfm3 = optics.calibrate_chromatic_shift(ref_vol, mov_vol, model="affine", max_pair_distance=6.0)
    assert tfm3["ndim"] == 3
    assert tfm3["rmse"] < 0.2
    corr_vol = optics.apply_chromatic_correction(mov_vol, tfm3)
    assert float(np.corrcoef(ref_vol.ravel(), corr_vol.ravel())[0, 1]) > 0.99

    spots3 = [tracking.Spot(id=i, frame=0, z=mz, y=my, x=mx) for i, (mz, my, mx) in enumerate(mov_pts)]
    corr_sp3 = optics.apply_chromatic_correction(spots3, tfm3)
    for (rz, ry, rx), sp in zip(ref_pts, corr_sp3, strict=True):
        assert math.sqrt((sp.z - rz) ** 2 + (sp.y - ry) ** 2 + (sp.x - rx) ** 2) < 0.2


# ---------------------------------------------------------------------------
# 3. 3D Volume Timelapse Registration
# ---------------------------------------------------------------------------


def test_register_volume_timelapse_3d_multichannel_and_rgb():
    """register_volume_timelapse recovers 3D (dz, dy, dx) drift across all channels & preserves metadata."""
    n_t, n_z, n_c, h, w = 4, 16, 2, 28, 28
    drifts = [(0.0, 0.0, 0.0), (1.3, -1.6, 1.2), (-0.8, 1.4, -1.1), (0.6, 0.5, 1.5)]
    cube = np.zeros((n_t, n_z, n_c, h, w), dtype=np.uint16)
    for t, (dz, dy, dx) in enumerate(drifts):
        v0 = _gaussian_3d_field((n_z, h, w), [(8.0 + dz, 14.0 + dy, 14.0 + dx, 1200.0, 2.0, 2.2, 2.2)], bg=0.0)
        v1 = _gaussian_3d_field((n_z, h, w), [(7.0 + dz, 11.0 + dy, 17.0 + dx, 1000.0, 2.0, 2.0, 2.0)], bg=0.0)
        cube[t, :, 0] = np.rint(v0).astype(np.uint16)
        cube[t, :, 1] = np.rint(v1).astype(np.uint16)

    cal = Calibration()
    cal.pixel_width = 0.2
    cal.pixel_height = 0.2
    cal.pixel_depth = 0.5
    cal.set_unit("um")
    lut_g = Lut(np.stack([np.zeros(256, np.uint8), np.arange(256, dtype=np.uint8), np.zeros(256, np.uint8)], axis=1), 0.0, 2000.0)
    lut_m = Lut(np.stack([np.arange(256, dtype=np.uint8), np.zeros(256, np.uint8), np.arange(256, dtype=np.uint8)], axis=1), 0.0, 2000.0)
    imp = ImagePlus("vol_tl", ArrayPlanes(cube), image_type=GRAY16, luts=[lut_g, lut_m], calibration=cal, composite=True)
    imp.display_mode = composite_image.COMPOSITE

    for ref_mode in ("first", "previous", "mean"):
        aligned, shifts = registration.register_volume_timelapse(
            imp, reference=ref_mode, channel=2, upsample_factor=10
        )
        assert len(shifts) == n_t
        assert all(len(s) == 3 for s in shifts)
        assert aligned.planes.shape == cube.shape
        assert aligned.calibration.pixel_depth == pytest.approx(0.5)
        assert aligned.calibration.unit == "µm"
        assert np.array_equal(aligned.luts[0].palette, lut_g.palette)
        assert np.array_equal(aligned.luts[1].palette, lut_m.palette)
        if ref_mode in ("first", "previous"):
            assert shifts[0] == (0.0, 0.0, 0.0)
            for t, (dz, dy, dx) in enumerate(drifts):
                assert shifts[t][0] == pytest.approx(-dz, abs=0.2)
                assert shifts[t][1] == pytest.approx(-dy, abs=0.2)
                assert shifts[t][2] == pytest.approx(-dx, abs=0.2)
        # Verify channel 0 is also aligned across T
        ch0_t0 = np.stack([aligned.planes.plane(0, z, 0) for z in range(n_z)], axis=0).astype(np.float64)
        for t in range(1, n_t):
            ch0_t = np.stack([aligned.planes.plane(t, z, 0) for z in range(n_z)], axis=0).astype(np.float64)
            assert float(np.corrcoef(ch0_t0.ravel(), ch0_t.ravel())[0, 1]) > 0.99

    # COLOR_RGB 3D timelapse
    rgb_cube = np.zeros((2, 10, 1, 24, 24), dtype=np.uint32)
    for t, (dz, dy, dx) in enumerate(((0.0, 0.0, 0.0), (1.0, -1.0, 1.0))):
        vol = _gaussian_3d_field((10, 24, 24), [(5.0 + dz, 12.0 + dy, 12.0 + dx, 200.0, 1.5, 2.0, 2.0)], bg=0.0)
        u8 = np.clip(np.rint(vol), 0, 255).astype(np.uint32)
        rgb_cube[t, :, 0] = np.uint32(0xFF000000) | (u8 << 16) | (u8 << 8) | u8
    imp_rgb = ImagePlus("vol_rgb", ArrayPlanes(rgb_cube), image_type=COLOR_RGB)
    aligned_rgb, shifts_rgb = registration.register_volume_timelapse(imp_rgb, upsample_factor=5)
    assert aligned_rgb.image_type == COLOR_RGB
    assert shifts_rgb[1][0] == pytest.approx(-1.0, abs=0.25)
    assert shifts_rgb[1][1] == pytest.approx(1.0, abs=0.25)
    assert shifts_rgb[1][2] == pytest.approx(-1.0, abs=0.25)


# ---------------------------------------------------------------------------
# 4. Hyperstack Deconvolution & Z-Attenuation Correction
# ---------------------------------------------------------------------------


def test_deconvolve_hyperstack_per_channel_psfs_and_methods():
    """deconvolve_hyperstack supports single/sequence/mapping PSFs across (T, C) and preserves metadata."""
    n_t, n_z, n_c, h, w = 2, 10, 2, 32, 32
    psf_c0 = deconvolution.gaussian_psf((5, 7, 7), sigma=(1.0, 1.4, 1.4))
    psf_c1 = deconvolution.gaussian_psf((5, 9, 9), sigma=(1.2, 1.8, 1.8))

    truth0 = _gaussian_3d_field((n_z, h, w), [(5.0, 16.0, 16.0, 800.0, 0.9, 0.9, 0.9)], bg=0.0)
    truth1 = _gaussian_3d_field((n_z, h, w), [(5.0, 12.0, 20.0, 900.0, 0.9, 0.9, 0.9)], bg=0.0)
    blur0 = deconvolution.convolve_fft(truth0, psf_c0, boundary="reflect")
    blur1 = deconvolution.convolve_fft(truth1, psf_c1, boundary="reflect")

    cube = np.zeros((n_t, n_z, n_c, h, w), dtype=np.float32)
    for t in range(n_t):
        cube[t, :, 0] = blur0.astype(np.float32)
        cube[t, :, 1] = blur1.astype(np.float32)

    cal = Calibration()
    cal.pixel_width = 0.1
    cal.set_unit("um")
    imp = ImagePlus("hyper", ArrayPlanes(cube), image_type=GRAY32, calibration=cal)
    imp.set_prop("OME.ChannelNames", "DAPI\nGFP")

    dec_rl = deconvolution.deconvolve_hyperstack(imp, [psf_c0, psf_c1], method="rl", iterations=15)
    dec_w = deconvolution.deconvolve_hyperstack(imp, {0: psf_c0, 1: psf_c1}, method="wiener", balance=0.002)

    for out in (dec_rl, dec_w):
        assert out.planes.shape == cube.shape
        assert out.calibration.pixel_width == pytest.approx(0.1)
        assert out.get_prop("OME.ChannelNames") == "DAPI\nGFP"
        out_c0 = np.stack([out.planes.plane(1, z, 0) for z in range(n_z)], axis=0).astype(np.float64)
        out_c1 = np.stack([out.planes.plane(1, z, 1) for z in range(n_z)], axis=0).astype(np.float64)
        assert float(np.max(out_c0)) > float(np.max(blur0))
        assert float(np.max(out_c1)) > float(np.max(blur1))


def test_correct_z_attenuation_exponential_and_imageplus():
    """correct_z_attenuation restores exponential Z-decay on arrays and calibrated ImagePlus."""
    n_z, h, w = 12, 24, 24
    base_slice = _gaussian_2d_field((h, w), [(12.0, 12.0, 500.0, 2.5, 2.5)], bg=50.0)
    mu = 0.12
    z_idx = np.arange(n_z, dtype=np.float64)
    decay = np.exp(-mu * z_idx)[:, None, None]
    vol = base_slice[None, :, :] * decay

    corr = deconvolution.correct_z_attenuation(vol, method="exponential", reference_slice=0)
    assert corr.shape == vol.shape
    slice_means = np.mean(corr, axis=(1, 2))
    np.testing.assert_allclose(slice_means, np.mean(base_slice), rtol=1e-4)

    # Calibrated ImagePlus (T=2, Z=12, C=1) with uint16 preservation
    cal = Calibration()
    cal.pixel_depth = 0.3
    cal.set_z_unit("um")
    stack5 = np.rint(np.stack([vol, vol], axis=0)[:, :, None, :, :] * 2.0).astype(np.uint16)
    imp = ImagePlus("atten", ArrayPlanes(stack5), image_type=GRAY16, calibration=cal)
    corr_imp = optics.correct_z_attenuation(imp, method="exponential", reference_slice=2)
    assert corr_imp.image_type == GRAY16
    assert corr_imp.calibration.pixel_depth == pytest.approx(0.3)
    # Slice 2 is unchanged (reference_slice=2)
    assert np.array_equal(corr_imp.planes.plane(0, 2, 0), imp.planes.plane(0, 2, 0))
    # Deep slice 11 boosted back to match slice 2 mean
    m_ref = float(np.mean(corr_imp.planes.plane(0, 2, 0)))
    m_deep = float(np.mean(corr_imp.planes.plane(0, 11, 0)))
    assert m_deep == pytest.approx(m_ref, rel=0.03)


# ---------------------------------------------------------------------------
# 5. Tracking Upgrades: Channel, Calibration, MSD Fit, Motion, XML, Lineage, ROIs
# ---------------------------------------------------------------------------


def test_tracking_channel_and_anisotropic_calibration():
    """detect_spots/track_spots enforce 1-based channel and anisotropic calibrated LoG/DoG + physical LAP."""
    # Multi-channel ImagePlus: channel 1 is empty, channel 2 has a 3D spot moving in Z and X
    cal = Calibration()
    cal.pixel_width = 0.2
    cal.pixel_height = 0.2
    cal.pixel_depth = 1.0
    cal.set_unit("um")
    cal.set_z_unit("um")

    n_t, n_z, h, w = 4, 12, 28, 28
    # Spot moves dx = +3 px/frame (= 0.6 um) and dz = +0.5 px/frame (= 0.5 um)
    # Pixel step = sqrt(9 + 0.25) = 3.04 px; physical step = sqrt(0.6^2 + 0.5^2) = 0.781 um
    ch2_vols = [
        _gaussian_3d_field((n_z, h, w), [(4.0 + 0.5 * t, 14.0, 8.0 + 3.0 * t, 300.0, 1.0, 2.0, 2.0)], bg=0.0)
        for t in range(n_t)
    ]
    cube = np.zeros((n_t, n_z, 2, h, w), dtype=np.float32)
    cube[:, :, 1] = np.stack(ch2_vols, axis=0).astype(np.float32)
    imp = ImagePlus("mc3d", ArrayPlanes(cube), image_type=GRAY32, calibration=cal)

    # 1-based channel validation
    with pytest.raises(ValueError, match="1-based"):
        tracking.detect_spots(imp, channel=0)
    with pytest.raises(ValueError, match="1-based"):
        tracking.track_spots(imp, channel=-1)
    with pytest.raises(ValueError):
        tracking.detect_spots(imp, channel=3)

    # Channel 1 has nothing
    assert tracking.detect_spots(imp, channel=1, is_3d=True) == []

    # Channel 2 detects and links in physical units (max_distance=1.2 um < 3.04 px!)
    tracks_phys = tracking.track_spots(
        imp,
        radius=0.5,
        threshold=1.0,
        max_distance=1.2,
        min_track_length=n_t,
        is_3d=True,
        channel=2,
        use_calibration=True,
    )
    assert len(tracks_phys) == 1
    assert len(tracks_phys[0].spots) == n_t
    expected_step_um = math.hypot(3.0 * 0.2, 0.5 * 1.0)
    assert tracks_phys[0].mean_speed == pytest.approx(expected_step_um, rel=0.15)

    # With use_calibration=False, max_distance=1.2 px cannot link 3.04 px steps!
    tracks_uncal = tracking.track_spots(
        imp,
        radius=2.0,
        threshold=1.0,
        max_distance=1.2,
        min_track_length=2,
        is_3d=True,
        channel=2,
        use_calibration=False,
    )
    assert tracks_uncal == []

    # channel=None leaves 2D ndarray untouched and unit calibration preserves exact pixel behavior
    arr2d = _gaussian_2d_field((32, 32), [(15.2, 16.7, 200.0, 1.5, 1.5)], bg=0.0)
    imp_unit = ImagePlus("unit", ArrayPlanes(arr2d.astype(np.float32)))
    sp_arr = tracking.detect_spots(arr2d, radius=2.0, threshold=1.0, channel=None)
    sp_unit = tracking.detect_spots(imp_unit, radius=2.0, threshold=1.0, use_calibration=True)
    assert len(sp_arr) == len(sp_unit) == 1
    assert sp_arr[0].x == pytest.approx(sp_unit[0].x, abs=1e-4)
    assert sp_arr[0].y == pytest.approx(sp_unit[0].y, abs=1e-4)


def test_fit_msd_all_four_models_aicc_and_classify_motion():
    """fit_msd fits Brownian, anomalous, directed, confined models and AICc selects the true model."""
    lags = np.arange(1, 21, dtype=np.float64) * 0.5  # up to 10 s

    # 1. Brownian: MSD = 4 * D * t
    d_true = 0.35
    res_b = tracking.fit_msd(lags, 4.0 * d_true * lags, dim=2)
    assert res_b["best_model"] == "brownian"
    assert res_b["D"] == pytest.approx(d_true, rel=1e-4)
    assert "D" in res_b["param_stderr"]

    # 2. Anomalous subdiffusive: MSD = 4 * D * t^alpha (alpha = 0.55)
    alpha_true = 0.55
    res_a = tracking.fit_msd(lags, 4.0 * 0.25 * (lags ** alpha_true), dim=2)
    assert res_a["best_model"] == "anomalous"
    assert res_a["alpha"] == pytest.approx(alpha_true, abs=0.02)
    assert res_a["D"] == pytest.approx(0.25, rel=0.05)
    assert "alpha" in res_a["param_stderr"]

    # 3. Directed: MSD = 4 * D * t + v^2 * t^2
    v_true = 1.4
    res_d = tracking.fit_msd(lags, 4.0 * 0.1 * lags + (v_true ** 2) * (lags ** 2), dim=2)
    assert res_d["best_model"] == "directed"
    assert res_d["velocity"] == pytest.approx(v_true, rel=0.02)
    assert res_d["D"] == pytest.approx(0.1, rel=0.05)
    assert "velocity" in res_d["param_stderr"]

    # 4. Confined: MSD = R^2 * (1 - exp(-4 * D * t / R^2))
    r_true = 1.8
    d_conf = 0.9
    msd_c = (r_true ** 2) * (1.0 - np.exp(-4.0 * d_conf * lags / (r_true ** 2)))
    res_c = tracking.fit_msd(lags, msd_c, dim=2)
    assert res_c["best_model"] == "confined"
    assert res_c["confinement_radius"] == pytest.approx(r_true, rel=0.05)
    assert "confinement_radius" in res_c["param_stderr"]

    # classify_track_motion on real ballistic and immobile tracks
    directed_spots = [tracking.Spot(id=t, frame=t, y=10.0, x=2.0 + 1.5 * t) for t in range(15)]
    dir_trk = tracking.link_tracks(directed_spots, max_distance=5.0)[0]
    cls_dir = tracking.classify_track_motion(dir_trk, dt=0.5, pixel_size=1.0)
    assert cls_dir["motion_type"] == "directed"
    assert cls_dir["confinement_ratio"] == pytest.approx(1.0)

    immob_spots = [tracking.Spot(id=t, frame=t, y=5.0, x=5.0) for t in range(8)]
    immob_trk = tracking.link_tracks(immob_spots, max_distance=2.0)[0]
    cls_immob = tracking.classify_track_motion(immob_trk)
    assert cls_immob["motion_type"] == "immobile"


def test_trackmate_xml_export_import_roundtrip(tmp_path: Path):
    """export_trackmate_xml -> import_trackmate_xml preserves tracks, spots, and calibration."""
    sp = [
        tracking.Spot(id=1, frame=0, y=10.5, x=5.2, z=1.5, radius=1.8, intensity=90.0, quality=12.0),
        tracking.Spot(id=2, frame=1, y=12.5, x=6.2, z=1.5, radius=1.8, intensity=92.0, quality=13.0),
        tracking.Spot(id=3, frame=2, y=14.5, x=7.2, z=1.5, radius=1.8, intensity=88.0, quality=11.0),
    ]
    tracks = tracking.link_tracks(sp, max_distance=5.0)
    xml_path = tracking.export_trackmate_xml(
        tracks,
        tmp_path / "tm.xml",
        pixel_size=0.25,
        dt=0.5,
        space_units="um",
        time_units="s",
    )

    loaded, meta = tracking.import_trackmate_xml(xml_path)
    assert len(loaded) == 1
    assert meta["pixel_size"] == pytest.approx(0.25)
    assert meta["dt"] == pytest.approx(0.5)
    assert meta["space_units"] == "um"
    assert meta["time_units"] == "s"
    assert len(loaded[0].spots) == 3
    assert loaded[0].duration == 2
    assert loaded[0].spots[0].x == pytest.approx(5.2, abs=1e-4)
    assert loaded[0].spots[2].y == pytest.approx(14.5, abs=1e-4)
    assert loaded[0].spots[1].z == pytest.approx(1.5, abs=1e-4)


def test_link_tracks_jaqaman_split_and_merge_lineage():
    """link_tracks detects mitotic splits and merges when allow_splits / allow_merges are enabled."""
    # Split scenario: mother track 0..2 continues as daughter A 3..4; daughter B starts at 3 near mother(2)
    split_spots = [
        tracking.Spot(id=0, frame=0, y=20.0, x=20.0),
        tracking.Spot(id=1, frame=1, y=20.0, x=20.2),
        tracking.Spot(id=2, frame=2, y=20.0, x=20.4),
        # Daughter A continues mother closely
        tracking.Spot(id=3, frame=3, y=20.0, x=20.5),
        tracking.Spot(id=4, frame=4, y=20.0, x=20.6),
        # Daughter B splits off at frame 3
        tracking.Spot(id=5, frame=3, y=22.5, x=20.4),
        tracking.Spot(id=6, frame=4, y=24.0, x=20.4),
    ]
    tracks_split = tracking.link_tracks(
        split_spots,
        max_distance=3.0,
        allow_splits=True,
        max_split_distance=4.0,
    )
    assert len(tracks_split) == 2
    mother, daughter = tracks_split[0], tracks_split[1]
    assert mother.child_ids == (daughter.id,)
    assert daughter.parent_ids == (mother.id,)
    assert mother.splits == ((mother.id, daughter.id, 3),)

    # Merge scenario: two tracks at frames 0..1 merge at frame 2 into main track 2..3
    merge_spots = [
        tracking.Spot(id=10, frame=0, y=10.0, x=10.0),
        tracking.Spot(id=11, frame=1, y=10.0, x=10.1),
        tracking.Spot(id=12, frame=2, y=10.0, x=10.2),
        tracking.Spot(id=13, frame=3, y=10.0, x=10.3),
        # Merging track ends at frame 1 near main(2)
        tracking.Spot(id=14, frame=0, y=13.5, x=10.0),
        tracking.Spot(id=15, frame=1, y=12.0, x=10.1),
    ]
    tracks_merge = tracking.link_tracks(
        merge_spots,
        max_distance=3.0,
        allow_merges=True,
        max_merge_distance=4.0,
    )
    assert len(tracks_merge) == 2
    target, merging = tracks_merge[0], tracks_merge[1]
    assert merging.child_ids == (target.id,)
    assert target.parent_ids == (merging.id,)
    assert target.merges == ((merging.id, target.id, 2),)


def test_tracks_to_rois_and_render_tracks_rgb():
    """tracks_to_rois builds POLYLINE/POINT ROIs and render_tracks_rgb paints trajectory overlays."""
    sp = [
        tracking.Spot(id=0, frame=0, y=5.0, x=5.0),
        tracking.Spot(id=1, frame=1, y=10.0, x=12.0),
        tracking.Spot(id=2, frame=2, y=15.0, x=20.0),
        tracking.Spot(id=3, frame=0, y=25.0, x=25.0),
    ]
    tracks = tracking.link_tracks(sp, max_distance=10.0, min_track_length=1)
    assert len(tracks) == 2

    for color_mode in ("track", "speed", "duration"):
        rois = tracking.tracks_to_rois(tracks, color_by=color_mode)
        assert len(rois) == 2
        assert rois[0].type == roi_mod.POLYLINE
        assert rois[1].type == roi_mod.POINT
        assert rois[0].stroke_color is not None

    bg_arr = np.zeros((3, 32, 32), dtype=np.uint8)
    rgb_all = tracking.render_tracks_rgb(bg_arr, tracks)
    assert rgb_all.shape == (32, 32, 3)
    assert rgb_all.dtype == np.uint8
    assert int(np.sum(rgb_all)) > 0

    imp = ImagePlus("bg", ArrayPlanes(bg_arr[:, None, None, :, :]))
    rgb_tail = tracking.render_tracks_rgb(imp, tracks, frame_t=2, tail_length=1)
    assert rgb_tail.shape == (32, 32, 3)
    assert rgb_tail.dtype == np.uint8
    # Spot at frame 0 (5, 5) excluded when frame_t=2, tail_length=1
    assert np.array_equal(rgb_tail[5, 5], np.array([0, 0, 0], dtype=np.uint8))
    # Spot at frame 2 (15, 20) painted
    assert int(np.sum(rgb_tail[15, 20])) > 0
