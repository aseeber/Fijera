"""Pure-offline, zero-Qt degenerate-input contract tests for ``pyfiji.ext.fourier``.

Every input is a tiny inline NumPy array (<= 16x16). Covers empty / 1x1 / constant /
non-finite / wrong-rank images and invalid scalar parameters.
"""

from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import fourier

BAD_IMAGES = {
    "empty": np.zeros((0, 0)),
    "zero_rows": np.zeros((0, 4)),
    "1d": np.ones(8),
    "3d": np.ones((4, 4, 3)),
    "nan": np.where(np.eye(4) > 0, np.nan, 1.0),
    "inf": np.where(np.eye(4) > 0, np.inf, 1.0),
}

IMAGE_FUNCS = {
    "bandpass": fourier.bandpass_filter_2d,
    "destripe": fourier.destripe_fourier_2d,
    "atrous": fourier.atrous_decompose_2d,
    "wavelet": fourier.wavelet_denoise_2d,
    "gabor": lambda im: fourier.gabor_filter_bank_2d(im, orientations=2, wavelengths=(4.0,)),
}


@pytest.mark.parametrize("bad", list(BAD_IMAGES))
@pytest.mark.parametrize("fn", list(IMAGE_FUNCS))
def test_bad_images_rejected_with_value_error(fn, bad):
    with pytest.raises(ValueError, match=r"image .*(2-D|empty|non-finite)"):
        IMAGE_FUNCS[fn](BAD_IMAGES[bad])


def test_error_message_names_the_defect():
    with pytest.raises(ValueError, match=r"2-D array; got shape \(8,\)"):
        fourier.bandpass_filter_2d(np.ones(8))
    with pytest.raises(ValueError, match=r"empty; got shape \(0, 4\)"):
        fourier.bandpass_filter_2d(np.zeros((0, 4)))
    with pytest.raises(ValueError, match="non-finite"):
        fourier.bandpass_filter_2d(BAD_IMAGES["nan"])


@pytest.mark.parametrize("fn", ["bandpass", "destripe", "wavelet"])
@pytest.mark.parametrize("shape", [(1, 1), (1, 5), (5, 1)])
def test_tiny_images_keep_shape_and_stay_finite(fn, shape):
    img = np.arange(float(np.prod(shape))).reshape(shape)
    out = IMAGE_FUNCS[fn](img)
    assert out.shape == shape
    assert out.dtype == np.float64
    assert np.all(np.isfinite(out))


@pytest.mark.parametrize("shape", [(1, 1), (1, 6), (6, 1), (5, 7)])
def test_atrous_reconstructs_tiny_images_exactly(shape):
    img = np.arange(float(np.prod(shape))).reshape(shape) ** 1.5
    details, residual = fourier.atrous_decompose_2d(img, scales=3)
    assert len(details) == 3
    assert all(d.shape == shape for d in details)
    assert residual.shape == shape
    np.testing.assert_allclose(fourier.atrous_reconstruct_2d(details, residual), img, atol=1e-9)


@pytest.mark.parametrize("value", [0.0, 7.5])
def test_atrous_constant_image_has_zero_details(value):
    img = np.full((8, 8), value)
    details, residual = fourier.atrous_decompose_2d(img, scales=3)
    for d in details:
        np.testing.assert_allclose(d, 0.0, atol=1e-12)
    np.testing.assert_allclose(residual, value, atol=1e-12)


@pytest.mark.parametrize("mode", ["soft", "hard", "bayes"])
def test_wavelet_denoise_constant_and_zero_images_unchanged(mode):
    for value in (0.0, 3.0):
        img = np.full((8, 8), value)
        out = fourier.wavelet_denoise_2d(img, scales=2, mode=mode)
        np.testing.assert_allclose(out, img, atol=1e-12)


def test_bandpass_zero_image_stays_zero():
    out = fourier.bandpass_filter_2d(np.zeros((8, 8)), filter_large=6.0, filter_small=1.0)
    assert out.shape == (8, 8)
    np.testing.assert_array_equal(out, 0.0)


def test_bandpass_constant_image_is_flat_and_finite():
    out = fourier.bandpass_filter_2d(np.full((8, 8), 5.0), filter_large=6.0, filter_small=1.0)
    assert np.all(np.isfinite(out))
    assert np.ptp(out) < 1e-9


def test_destripe_zero_image_stays_zero():
    out = fourier.destripe_fourier_2d(np.zeros((8, 8)))
    np.testing.assert_array_equal(out, 0.0)


def test_destripe_constant_image_is_flat():
    out = fourier.destripe_fourier_2d(np.full((8, 8), 4.0))
    assert np.all(np.isfinite(out))
    assert np.ptp(out) < 1e-9


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"filter_large": 0.0}, "filter_large must be finite and > 0"),
        ({"filter_large": -3.0}, "filter_large must be finite and > 0"),
        ({"filter_large": float("nan")}, "filter_large must be finite and > 0"),
        ({"filter_large": float("inf")}, "filter_large must be finite and > 0"),
        ({"filter_large": True}, "filter_large must be a positive number"),
        ({"filter_small": -1.0}, "filter_small must be finite and >= 0"),
        ({"filter_small": float("nan")}, "filter_small must be finite and >= 0"),
        ({"filter_large": 3.0, "filter_small": 3.0}, "strictly greater"),
        ({"filter_large": 2.0, "filter_small": 5.0}, "strictly greater"),
        ({"suppress_stripes": "diagonal"}, "suppress_stripes must be one of"),
        ({"tolerance_pct": 101.0}, r"tolerance_pct must be in \[0, 100\]"),
        ({"tolerance_pct": -1.0}, "tolerance_pct must be finite and >= 0"),
        ({"pad_mode": "mirror"}, "pad_mode must be one of"),
    ],
)
def test_bandpass_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        fourier.bandpass_filter_2d(np.ones((8, 8)), **kwargs)


def test_non_numeric_scalar_leaks_native_exception():
    # Pinned current behaviour (possible bug): None / non-numeric strings are not wrapped
    # in the validator's ValueError and surface as float()'s own exception.
    with pytest.raises(TypeError, match="NoneType"):
        fourier.bandpass_filter_2d(np.ones((8, 8)), filter_large=None)
    with pytest.raises(ValueError, match="could not convert string to float"):
        fourier.bandpass_filter_2d(np.ones((8, 8)), filter_large="x")


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"angle_deg": float("nan")}, "angle_deg must be finite"),
        ({"angle_deg": float("inf")}, "angle_deg must be finite"),
        ({"sigma_perp": -1.0}, "sigma_perp must be finite and >= 0"),
        ({"sigma_parallel": float("nan")}, "sigma_parallel must be finite and >= 0"),
        ({"sigma_perp": 0.0, "sigma_parallel": 0.0}, "At least one of sigma_perp"),
        ({"dc_protect": -0.5}, "dc_protect must be finite and >= 0"),
        ({"pad_mode": "bogus"}, "pad_mode must be one of"),
    ],
)
def test_destripe_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        fourier.destripe_fourier_2d(np.ones((8, 8)), **kwargs)


@pytest.mark.parametrize("scales", [0, -1, 1.5, "2", True])
def test_atrous_invalid_scales(scales):
    with pytest.raises(ValueError, match="scales must be"):
        fourier.atrous_decompose_2d(np.ones((8, 8)), scales=scales)


def test_atrous_reconstruct_shape_mismatch():
    with pytest.raises(ValueError, match=r"details\[0\] shape \(4, 4\) does not match"):
        fourier.atrous_reconstruct_2d([np.ones((4, 4))], np.ones((8, 8)))


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"scales": 0}, "scales must be"),
        ({"k_sigma": -1.0}, "k_sigma must be finite and >= 0"),
        ({"k_sigma": float("inf")}, "k_sigma must be finite and >= 0"),
        ({"mode": "median"}, "mode must be one of"),
        ({"scales": 2, "preserve_scales": [3]}, "exceeds scales=2"),
        ({"scales": 2, "preserve_scales": [0]}, "preserve_scales entry must be"),
    ],
)
def test_wavelet_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        fourier.wavelet_denoise_2d(np.ones((8, 8)), **kwargs)


def test_wavelet_k_sigma_zero_is_identity():
    rng = np.random.default_rng(0)
    img = rng.normal(size=(8, 8))
    out = fourier.wavelet_denoise_2d(img, scales=3, k_sigma=0.0)
    np.testing.assert_allclose(out, img, atol=1e-9)


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"orientations": 0}, "orientations must be"),
        ({"wavelengths": []}, "wavelengths must be non-empty"),
        ({"wavelengths": [4.0, 0.0]}, "wavelength must be finite and > 0"),
        ({"wavelengths": [-2.0]}, "wavelength must be finite and > 0"),
        ({"wavelengths": [float("nan")]}, "wavelength must be finite and > 0"),
        ({"aspect_ratio": 0.0}, "aspect_ratio must be finite and > 0"),
        ({"bandwidth": 0.0}, "bandwidth must be finite and > 0"),
        ({"bandwidth": -1.0}, "bandwidth must be finite and > 0"),
    ],
)
def test_gabor_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        fourier.gabor_filter_bank_2d(np.ones((8, 8)), **kwargs)


def test_gabor_output_contract_on_tiny_and_constant_images():
    out = fourier.gabor_filter_bank_2d(
        np.full((6, 5), 2.0), orientations=3, wavelengths=(3.0, 5.0)
    )
    assert out["responses"].shape == (3, 2, 6, 5)
    assert out["responses"].dtype == np.complex128
    assert out["energy"].shape == (6, 5)
    assert out["max_orientation_rad"].shape == (6, 5)
    np.testing.assert_allclose(out["orientations_rad"], [0.0, np.pi / 3, 2 * np.pi / 3])
    np.testing.assert_array_equal(out["wavelengths"], [3.0, 5.0])
    # Zero-mean kernels give a (near) zero response on a constant image.
    assert float(out["energy"].max()) < 1e-9


def test_gabor_1x1_image_is_finite():
    out = fourier.gabor_filter_bank_2d(np.array([[3.0]]), orientations=2, wavelengths=(4.0,))
    assert out["responses"].shape == (2, 1, 1, 1)
    assert np.all(np.isfinite(out["energy"]))


# --- compute_phasor ---------------------------------------------------------------


def test_phasor_rejects_degenerate_stacks():
    with pytest.raises(ValueError, match="at least 2 dimensions and be non-empty"):
        fourier.compute_phasor(np.zeros((0, 0)))
    with pytest.raises(ValueError, match="at least 2 dimensions"):
        fourier.compute_phasor(np.ones(8))
    with pytest.raises(ValueError, match=r"axis length must be >= 2; got 1"):
        fourier.compute_phasor(np.ones((1, 4, 4)))
    with pytest.raises(ValueError, match="non-finite"):
        fourier.compute_phasor(np.array([[1.0, np.nan], [1.0, 1.0]]))
    with pytest.raises(ValueError, match="non-finite"):
        fourier.compute_phasor(np.array([[1.0, np.inf], [1.0, 1.0]]))
    with pytest.raises(ValueError, match="background contains non-finite"):
        fourier.compute_phasor(np.ones((4, 2, 2)), background=np.nan)


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"harmonic": 0}, "harmonic must be"),
        ({"frequency_mhz": 0.0}, "frequency_mhz must be finite and > 0"),
        ({"frequency_mhz": float("inf")}, "frequency_mhz must be finite and > 0"),
        ({"calibration_phase_rad": float("nan")}, "calibration_phase_rad must be finite"),
        ({"calibration_mod": 0.0}, "calibration_mod must be finite and > 0"),
        ({"min_intensity": -1.0}, "min_intensity must be finite and >= 0"),
        ({"axis": 3}, "out of bounds"),
        ({"axis": -4}, "out of bounds"),
        ({"axis": 1.0}, "axis must be an integer"),
        ({"axis": True}, "axis must be an integer"),
    ],
)
def test_phasor_invalid_parameters(kwargs, match):
    with pytest.raises(ValueError, match=match):
        fourier.compute_phasor(np.ones((4, 2, 2)), **kwargs)


def test_phasor_zero_stack_is_all_nan_with_zero_intensity():
    res = fourier.compute_phasor(np.zeros((4, 2, 3)))
    assert res.g.shape == (2, 3)
    assert np.all(np.isnan(res.g)) and np.all(np.isnan(res.s))
    assert np.all(np.isnan(res.modulation)) and np.all(np.isnan(res.phase_rad))
    assert np.all(np.isnan(res.var_g)) and np.all(np.isnan(res.var_s))
    assert np.all(np.isnan(res.tau_phase_ns)) and np.all(np.isnan(res.tau_mod_ns))
    np.testing.assert_array_equal(res.intensity, 0.0)


def test_phasor_constant_decay_sits_at_origin():
    res = fourier.compute_phasor(np.full((8, 2, 2), 3.0))
    np.testing.assert_allclose(res.g, 0.0, atol=1e-12)
    np.testing.assert_allclose(res.s, 0.0, atol=1e-12)
    np.testing.assert_allclose(res.intensity, 24.0)
    # Pinned current behaviour: round-off modulation (~1e-17) is not treated as zero, so the
    # modulation lifetime is a huge finite number instead of NaN.
    assert np.all(np.isfinite(res.tau_mod_ns))
    assert np.all(res.tau_mod_ns > 1e12)


def test_phasor_min_intensity_masks_dim_pixels():
    stack = np.zeros((4, 1, 2))
    stack[:, 0, 0] = [4.0, 1.0, 0.0, 1.0]  # intensity 6
    stack[:, 0, 1] = [1.0, 0.0, 0.0, 0.0]  # intensity 1
    res = fourier.compute_phasor(stack, min_intensity=2.0)
    assert np.isfinite(res.g[0, 0])
    assert np.isnan(res.g[0, 1])
    # intensity itself is reported unmasked.
    np.testing.assert_array_equal(res.intensity, [[6.0, 1.0]])


def test_phasor_single_impulse_is_unit_modulation_and_frequency_none_skips_lifetimes():
    stack = np.zeros((4, 1, 1))
    stack[0, 0, 0] = 5.0
    res = fourier.compute_phasor(stack, frequency_mhz=None)
    np.testing.assert_allclose(res.g, 1.0)
    np.testing.assert_allclose(res.s, 0.0, atol=1e-12)
    np.testing.assert_allclose(res.modulation, 1.0)
    assert res.tau_phase_ns is None and res.tau_mod_ns is None
    assert res.frequency_mhz is None and res.harmonic == 1


def test_phasor_background_equal_to_signal_masks_pixel():
    res = fourier.compute_phasor(np.full((4, 1, 1), 2.0), background=2.0)
    assert np.isnan(res.g[0, 0])
    assert res.intensity[0, 0] == 0.0


def test_phasor_axis_choice_moves_the_reduced_dimension():
    stack = np.ones((3, 4, 2))
    res = fourier.compute_phasor(stack, axis=1)
    assert res.g.shape == (3, 2)
    np.testing.assert_allclose(res.intensity, 4.0)
    assert fourier.compute_phasor(stack, axis=-2).g.shape == (3, 2)


def test_select_phasor_region_validation_and_nan_pixels_excluded():
    res = fourier.compute_phasor(np.zeros((4, 2, 2)))
    mask = fourier.select_phasor_region(res, center_g=0.0, center_s=0.0, radius=10.0)
    assert mask.dtype == bool and mask.shape == (2, 2)
    assert not mask.any()
    with pytest.raises(ValueError, match="must be a PhasorResult; got ndarray"):
        fourier.select_phasor_region(np.zeros(3), center_g=0.0, center_s=0.0, radius=1.0)
    with pytest.raises(ValueError, match="radius must be finite and >= 0"):
        fourier.select_phasor_region(res, center_g=0.0, center_s=0.0, radius=-1.0)
    with pytest.raises(ValueError, match="center_g must be finite"):
        fourier.select_phasor_region(res, center_g=float("nan"), center_s=0.0, radius=1.0)


# --- retrieve_phase_tie -----------------------------------------------------------


def test_tie_rejects_bad_inputs():
    ok = np.ones((6, 6))
    with pytest.raises(ValueError, match="dz must be finite and > 0"):
        fourier.retrieve_phase_tie(ok, ok, ok, dz=0.0)
    with pytest.raises(ValueError, match="min_intensity must be finite and > 0"):
        fourier.retrieve_phase_tie(ok, ok, ok, dz=1.0, min_intensity=0.0)
    with pytest.raises(ValueError, match="regularization must be finite and >= 0"):
        fourier.retrieve_phase_tie(ok, ok, ok, dz=1.0, regularization=-1.0)
    with pytest.raises(ValueError, match="must share the same shape"):
        fourier.retrieve_phase_tie(ok, ok, np.ones((6, 5)), dz=1.0)
    with pytest.raises(ValueError, match="below_focus contains non-finite"):
        fourier.retrieve_phase_tie(np.full((6, 6), np.nan), ok, ok, dz=1.0)
    with pytest.raises(ValueError, match="in_focus must be a 2-D array"):
        fourier.retrieve_phase_tie(ok, np.ones(6), ok, dz=1.0)
    with pytest.raises(ValueError, match="above_focus cannot be empty"):
        fourier.retrieve_phase_tie(ok, ok, np.zeros((0, 0)), dz=1.0)


def test_tie_identical_planes_give_zero_phase():
    flat = np.full((8, 8), 2.0)
    phi = fourier.retrieve_phase_tie(flat, flat, flat, dz=1.0)
    assert phi.shape == (8, 8)
    np.testing.assert_allclose(phi, 0.0, atol=1e-12)


# --- zero-Qt isolation ------------------------------------------------------------


def test_import_and_use_pulls_no_qt():
    code = (
        "import sys, numpy as np\n"
        "from pyfiji.ext import fourier\n"
        "fourier.bandpass_filter_2d(np.ones((8, 8)), filter_large=6.0, filter_small=1.0)\n"
        "fourier.compute_phasor(np.ones((4, 2, 2)))\n"
        "bad = [m for m in sys.modules if m.split('.')[0] in ('PySide6', 'PyQt5', 'PyQt6', 'shiboken6')]\n"
        "assert 'PySide6' not in sys.modules, bad\n"
        "assert not bad, bad\n"
        "print('OK')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30, check=False
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "OK"
