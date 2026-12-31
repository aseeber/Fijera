"""Pure-offline, zero-Qt degenerate-input & analytical suite for ``pyfiji.ext.optics``."""
from __future__ import annotations

import math
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import deconvolution, optics
from pyfiji.ext.smlm import Emitter
from pyfiji.ext.tracking import Spot
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32, ArrayPlanes, ImagePlus

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


def _gauss_2d(shape, cy, cx, amp=500.0, sy=1.5, sx=1.5, bg=10.0):
    yy, xx = np.mgrid[0 : shape[0], 0 : shape[1]].astype(np.float64)
    return bg + amp * np.exp(-0.5 * (((yy - cy) / sy) ** 2 + ((xx - cx) / sx) ** 2))


# ---------------------------------------------------------------- zero-Qt
def test_zero_qt_subprocess():
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext import optics\n"
        "vol = np.ones((3, 4, 4), dtype=np.float32)\n"
        "out = optics.correct_z_attenuation(vol, method='mean')\n"
        "assert out.shape == (3, 4, 4)\n"
        "bad = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.') "
        "or m == 'shiboken6' or m.startswith('shiboken6.') "
        "or m == 'pyfiji.ui' or m.startswith('pyfiji.ui.')]\n"
        "assert not bad, bad\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# -------------------------------------------------- estimate_psf_from_beads
@pytest.mark.parametrize("bad", [0.0, -1.0, True, False, float("nan"), float("inf")])
def test_estimate_psf_rejects_invalid_positive_params(bad):
    img = _gauss_2d((24, 24), 12.0, 12.0)
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(img, wavelength_nm=bad)
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(img, na=bad)
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(img, ri=bad)
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(img, pixel_size_um=bad)
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(img, z_step_um=bad)


@pytest.mark.parametrize("bad", [-1.0, True, False, float("nan"), float("inf")])
def test_estimate_psf_rejects_invalid_nonneg_params(bad):
    img = _gauss_2d((24, 24), 12.0, 12.0)
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(img, bead_diameter_um=bad)
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(img, threshold=bad)


@pytest.mark.parametrize(
    "bad_arr",
    [
        np.zeros((0, 0)),
        np.zeros((2, 2)),
        np.zeros((2, 6, 6)),
        np.zeros(8),
        np.zeros((1, 2, 4, 4)),
        np.full((12, 12), 5.0),
        np.where(np.eye(12, dtype=bool), np.nan, 10.0),
        np.where(np.eye(12, dtype=bool), np.inf, 10.0),
    ],
    ids=["0x0", "2x2", "2x6x6", "1d", "4d", "constant", "nan", "inf"],
)
def test_estimate_psf_bad_arrays_raise(bad_arr):
    with pytest.raises(ValueError):
        optics.estimate_psf_from_beads(bad_arr)


def test_estimate_psf_bad_patch_radius_and_single_edge_bead():
    img = _gauss_2d((20, 20), 2.0, 2.0)
    for bad_pr in (0, -1, True, (3,), (3, 3, 3)):
        with pytest.raises(ValueError):
            optics.estimate_psf_from_beads(img, patch_radius=bad_pr)

    # Single bead near border still succeeds via edge padding
    res = optics.estimate_psf_from_beads(img, patch_radius=5)
    assert res.n_beads == 1
    assert float(np.sum(res.psf)) == pytest.approx(1.0, abs=1e-10)


def test_analytical_psf_fwhm_and_abbe():
    sx, sy = 1.5, 2.0
    px = 0.1
    img = _gauss_2d((40, 40), 20.0, 20.0, amp=1000.0, sy=sy, sx=sx, bg=0.0)
    res = optics.estimate_psf_from_beads(
        img, wavelength_nm=500.0, na=1.25, patch_radius=8, pixel_size_um=px
    )
    k_fwhm = 2.0 * math.sqrt(2.0 * math.log(2.0))
    assert res.fwhm_xy[0] == pytest.approx(k_fwhm * sx * px, rel=0.05)
    assert res.fwhm_xy[1] == pytest.approx(k_fwhm * sy * px, rel=0.05)
    assert res.abbe_lateral_expected == pytest.approx(0.5 / (2.0 * 1.25), rel=1e-12)
    assert res.asymmetry == pytest.approx(sy / sx, rel=0.05)


# ----------------------------------------- chromatic calibration & correction
def test_chromatic_calibration_and_correction_degenerate():
    flat = np.full((24, 24), 5.0)
    bead = _gauss_2d((24, 24), 12.0, 12.0)

    with pytest.raises(ValueError, match="model"):
        optics.calibrate_chromatic_shift(bead, bead, model="cubic")
    for bad in (0.0, -1.0, True, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            optics.calibrate_chromatic_shift(bead, bead, max_pair_distance=bad)
    for bad in (-1.0, True, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            optics.calibrate_chromatic_shift(bead, bead, threshold=bad)
    with pytest.raises(ValueError, match="does not match"):
        optics.calibrate_chromatic_shift(bead, np.zeros((20, 20)))
    with pytest.raises(ValueError, match="finite"):
        bad_b = bead.copy()
        bad_b[0, 0] = np.nan
        optics.calibrate_chromatic_shift(bead, bad_b)
    with pytest.raises(ValueError, match="No fiducial"):
        optics.calibrate_chromatic_shift(flat, bead)
    # 1 bead is insufficient for affine (needs >= 3)
    with pytest.raises(ValueError, match="need at least 3"):
        optics.calibrate_chromatic_shift(bead, bead, model="affine")

    # apply_chromatic_correction degenerate & fallback without inv_coeffs
    tfm = optics.calibrate_chromatic_shift(bead, _gauss_2d((24, 24), 13.0, 11.0), model="translation")
    assert tfm["shift"][0] == pytest.approx(-1.0, abs=0.1)
    assert tfm["shift"][1] == pytest.approx(1.0, abs=0.1)
    assert optics.apply_chromatic_correction([], tfm) == []

    with pytest.raises(ValueError):
        optics.apply_chromatic_correction(bead, {})
    with pytest.raises(ValueError):
        optics.apply_chromatic_correction(bead, {"model": "bogus", "coeffs": [[0, 0]]})
    with pytest.raises(ValueError):
        optics.apply_chromatic_correction(bead, {"model": "translation", "ndim": 4, "coeffs": [[0]]})
    with pytest.raises(TypeError):
        optics.apply_chromatic_correction([object()], tfm)

    imp2d = ImagePlus("i2", ArrayPlanes(bead.astype(np.float32)), image_type=GRAY32)
    with pytest.raises(IndexError):
        optics.apply_chromatic_correction(imp2d, tfm, channels=[2])
    tfm3_dummy = {"model": "translation", "ndim": 3, "coeffs": [[0.0, 0.0, 0.0]]}
    with pytest.raises(ValueError, match="n_slices >= 2"):
        optics.apply_chromatic_correction(imp2d, tfm3_dummy)
    with pytest.raises(ValueError, match="Expected 3D"):
        optics.apply_chromatic_correction(bead, tfm3_dummy)

    # Fallback path when inv_coeffs is omitted (affine)
    aff_tfm = {
        "model": "affine",
        "ndim": 2,
        "coeffs": [[1.0, -1.0], [1.0, 0.0], [0.0, 1.0]],
    }
    warped = optics.apply_chromatic_correction(bead, aff_tfm)
    assert warped.shape == bead.shape and np.all(np.isfinite(warped))

    # Emitter & Spot 3D projection when given 2D Emitter in 3D transform
    sp2 = [Spot(id=0, frame=0, y=5.0, x=6.0)]
    em2 = [Emitter(frame=0, x=6.0, y=5.0, photons=100.0, background=1.0, sigma_x=1.0, sigma_y=1.0, uncertainty_xy=0.1, snr=10.0)]
    assert optics.apply_chromatic_correction(sp2, tfm3_dummy)[0].y == pytest.approx(5.0)
    assert optics.apply_chromatic_correction(em2, tfm3_dummy)[0].x == pytest.approx(6.0)


# ------------------------------------ register_volume_timelapse & deconvolve
def test_register_volume_timelapse_and_deconvolve_degenerate():
    with pytest.raises(TypeError, match="ImagePlus"):
        optics.register_volume_timelapse(np.zeros((2, 4, 8, 8)))

    vol = np.zeros((1, 4, 1, 8, 8), dtype=np.float32)
    imp1 = ImagePlus("single_t", ArrayPlanes(vol), image_type=GRAY32)

    with pytest.raises(ValueError, match="reference"):
        optics.register_volume_timelapse(imp1, reference="last")
    for bad_up in (0, -2):
        with pytest.raises(ValueError, match="upsample_factor"):
            optics.register_volume_timelapse(imp1, upsample_factor=bad_up)
    for bad_ch in (0, 2):
        with pytest.raises(ValueError, match="channel"):
            optics.register_volume_timelapse(imp1, channel=bad_ch)

    out1, shifts1 = optics.register_volume_timelapse(imp1)
    assert shifts1 == [(0.0, 0.0, 0.0)]
    assert out1.planes.shape == vol.shape

    # Multi-frame all-zero volume -> zero shifts, no warnings
    imp_zero = ImagePlus("z3", ArrayPlanes(np.zeros((3, 4, 1, 8, 8), dtype=np.float32)), image_type=GRAY32)
    _, shifts_z = optics.register_volume_timelapse(imp_zero, reference="mean")
    assert shifts_z == [(0.0, 0.0, 0.0)] * 3

    # deconvolve_hyperstack validation + constant 1x1x1x4x4 volume
    psf2 = deconvolution.gaussian_psf((3, 3), sigma=0.8)
    with pytest.raises(TypeError, match="ImagePlus"):
        optics.deconvolve_hyperstack(np.zeros((4, 4)), psf2)
    with pytest.raises(ValueError, match="method"):
        optics.deconvolve_hyperstack(imp1, psf2, method="tikhonov")
    with pytest.raises(ValueError, match="Expected 1 PSFs"):
        optics.deconvolve_hyperstack(imp1, [psf2, psf2])
    with pytest.raises(ValueError, match="PSF mapping"):
        optics.deconvolve_hyperstack(imp1, {5: psf2})
    with pytest.raises(TypeError):
        optics.deconvolve_hyperstack(imp1, "not_a_psf")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="2D or 3D"):
        optics.deconvolve_hyperstack(imp1, np.ones(3))

    dec = optics.deconvolve_hyperstack(imp1, psf2, method="wiener", balance=0.05)
    assert dec.planes.shape == vol.shape and not np.asarray(dec.planes.array).any()


# ------------------------------------------------------ correct_z_attenuation
@pytest.mark.parametrize(
    ("dtype", "pixels"),
    [
        (np.uint8, [15, 5]),
        (np.uint16, [15, 5]),
        (np.int8, [-15, 35, 127, -107]),
        (np.int16, [-15, 35]),
    ],
)
def test_z_attenuation_rounds_integer_planes_after_float64_gain(dtype, pixels):
    volume = np.array([[[21] * len(pixels)], [pixels]], dtype=dtype)
    # Every second plane has mean 10. At gain 2.1, ±15 rounds to ±32.
    expected = volume.copy()
    limits = np.iinfo(dtype)
    scaled = np.rint(volume[1].astype(np.float64) * (21 / 10))
    expected[1] = np.clip(scaled, limits.min, limits.max).astype(dtype)

    corrected = optics.correct_z_attenuation(volume, method="mean")
    assert isinstance(corrected, np.ndarray)
    assert corrected.dtype == volume.dtype
    np.testing.assert_array_equal(corrected, expected)


def test_z_attenuation_rounds_packed_rgb_channels_after_float64_gain():
    # Neutral RGB pixels have the same levels as the unsigned grayscale fixture.
    planes = np.array([[[0xFF151515, 0xFF151515]], [[0xFF0F0F0F, 0xFF050505]]], dtype=np.uint32)
    image = ImagePlus("rgb", ArrayPlanes(planes[None, :, None]), image_type=COLOR_RGB)
    corrected = optics.correct_z_attenuation(image, method="mean")
    assert isinstance(corrected, ImagePlus)
    np.testing.assert_array_equal(corrected.planes.plane(0, 1, 0), [[0xFF202020, 0xFF0A0A0A]])


def test_correct_z_attenuation_degenerate_and_analytical():
    vol = np.zeros((3, 4, 4), dtype=np.float32)
    with pytest.raises(ValueError, match="method"):
        optics.correct_z_attenuation(vol, method="quadratic")
    with pytest.raises(ValueError, match="Expected 3D"):
        optics.correct_z_attenuation(np.zeros((4, 4)))
    with pytest.raises(ValueError, match="Expected 3D"):
        optics.correct_z_attenuation(np.zeros((1, 2, 1, 1, 4, 4)))
    for bad_ref in (-1, 3):
        with pytest.raises(IndexError):
            optics.correct_z_attenuation(vol, reference_slice=bad_ref)

    # All-zero volume & single-slice Z=1
    assert not optics.correct_z_attenuation(vol, method="exponential").any()
    assert not optics.correct_z_attenuation(vol, method="linear").any()
    z1 = np.full((1, 4, 4), 7.0, dtype=np.float32)
    np.testing.assert_array_equal(optics.correct_z_attenuation(z1, method="exponential"), z1)

    # Volume with an all-NaN slice emits no RuntimeWarning
    nan_vol = np.ones((3, 4, 4), dtype=np.float64)
    nan_vol[1] = np.nan
    for meth in ("exponential", "linear", "mean", "median"):
        out_nan = optics.correct_z_attenuation(nan_vol, method=meth, reference_slice=0)
        assert out_nan.shape == (3, 4, 4)

    # Analytical exponential restoration on 4D (T, Z, H, W)
    mu = 0.2
    z = np.arange(8, dtype=np.float64)[:, None, None]
    v4 = np.stack([100.0 * np.exp(-mu * z) * np.ones((1, 4, 4)), 50.0 * np.exp(-mu * z) * np.ones((1, 4, 4))], axis=0)
    restored = optics.correct_z_attenuation(v4, method="exponential", reference_slice=0)
    np.testing.assert_allclose(restored[0], 100.0, rtol=1e-6)
    np.testing.assert_allclose(restored[1], 50.0, rtol=1e-6)
