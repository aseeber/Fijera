"""Degenerate-input contracts for `pyfiji.ext.pathology` (offline, zero Qt)."""

from __future__ import annotations

import math
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import pathology

BLACK_OD = -math.log10(1.0 / 256.0)


def _solid(value: float, shape=(4, 4, 3)) -> np.ndarray:
    return np.full(shape, value, dtype=np.float64)


def test_od_white_is_exactly_zero_and_black_is_log256():
    # pathology.py:629-632 -- (v + eps) / (white + eps), eps = 1
    assert np.all(pathology.rgb_to_optical_density(_solid(255.0)) == 0.0)
    od = pathology.rgb_to_optical_density(_solid(0.0))
    assert od.shape == (4, 4, 3)
    np.testing.assert_allclose(od, BLACK_OD, rtol=0, atol=1e-12)


def test_od_single_pixel_and_negative_clamp():
    od = pathology.rgb_to_optical_density(np.array([[[0.0, 255.0, -50.0]]]))
    assert od.shape == (1, 1, 3)
    np.testing.assert_allclose(od[0, 0], [BLACK_OD, 0.0, BLACK_OD], atol=1e-12)


def test_od_eps_zero_black_is_finite_via_floor():
    od = pathology.rgb_to_optical_density(_solid(0.0), eps=0.0)
    assert np.all(np.isfinite(od))
    assert np.all(od > BLACK_OD)


def test_od_empty_array_refused():
    with pytest.raises(ValueError, match="H, W > 0"):
        pathology.rgb_to_optical_density(np.zeros((0, 0, 3)))


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_od_nonfinite_refused(bad):
    arr = _solid(10.0)
    arr[1, 2, 0] = bad
    with pytest.raises(ValueError, match="finite"):
        pathology.rgb_to_optical_density(arr)


@pytest.mark.parametrize("shape", [(4, 4, 2), (4, 4, 4), (4, 4), (4,)])
def test_od_wrong_shape_refused(shape):
    with pytest.raises(ValueError, match="shape"):
        pathology.rgb_to_optical_density(np.zeros(shape))


def test_od_bad_parameters_refused():
    for wl in (0.0, -1.0, float("nan"), float("inf"), True, "255"):
        with pytest.raises(ValueError):
            pathology.rgb_to_optical_density(_solid(1.0), white_level=wl)
    for eps in (-1.0, float("nan"), True):
        with pytest.raises(ValueError):
            pathology.rgb_to_optical_density(_solid(1.0), eps=eps)


def test_od_to_rgb_nonfinite_and_empty_refused():
    for bad in (np.nan, np.inf):
        od = np.zeros((2, 2, 3))
        od[0, 0, 1] = bad
        with pytest.raises(ValueError, match="finite"):
            pathology.optical_density_to_rgb(od)
    with pytest.raises(ValueError, match="H, W > 0"):
        pathology.optical_density_to_rgb(np.zeros((0, 3, 3)))
    with pytest.raises(ValueError, match="shape"):
        pathology.optical_density_to_rgb(np.zeros((2, 2, 4)))


def test_od_roundtrip_extremes():
    for v in (0, 255):
        rgb = np.full((3, 3, 3), v, dtype=np.uint8)
        od = pathology.rgb_to_optical_density(rgb)
        back = pathology.optical_density_to_rgb(od)
        # v=0 -> (1/256)*255 rounds to 1 (eps = 1 offset); v=255 is exact
        assert np.all(back == (1 if v == 0 else 255))
    with pytest.raises(ValueError, match="Unsupported"):
        pathology.optical_density_to_rgb(np.zeros((1, 1, 3)), dtype="complex64")


def test_unmix_white_gives_zero_concentrations():
    res = pathology.unmix_stains(_solid(255.0))
    assert res.concentrations.shape == (3, 4, 4)
    assert np.all(res.concentrations == 0.0)
    assert res.residual_rms == 0.0
    res_nn = pathology.unmix_stains(_solid(255.0), nonneg=True)
    assert np.all(res_nn.concentrations == 0.0)


def test_unmix_black_is_finite_and_nonneg_variant_nonnegative():
    res = pathology.unmix_stains(_solid(0.0))
    assert np.all(np.isfinite(res.concentrations))
    assert np.isfinite(res.residual_rms)
    res_nn = pathology.unmix_stains(_solid(0.0), nonneg=True)
    assert np.all(res_nn.concentrations >= 0.0)
    assert np.all(np.isfinite(res_nn.concentrations))


def test_unmix_single_pixel_and_refusals():
    res = pathology.unmix_stains(np.array([[[10.0, 20.0, 30.0]]]))
    assert res.concentrations.shape == (3, 1, 1)
    with pytest.raises(ValueError):
        pathology.unmix_stains(np.zeros((0, 0, 3)))
    with pytest.raises(ValueError):
        pathology.unmix_stains(_solid(1.0) * np.nan)
    with pytest.raises(ValueError):
        pathology.unmix_stains(np.zeros((4, 4, 4)))


def test_macenko_white_has_no_stained_pixels():
    with pytest.raises(ValueError, match="Insufficient stained pixels"):
        pathology.estimate_stain_vectors_macenko(_solid(255.0))


def test_macenko_single_pixel_insufficient():
    with pytest.raises(ValueError, match="Insufficient stained pixels"):
        pathology.estimate_stain_vectors_macenko(np.array([[[0.0, 0.0, 0.0]]]))


def test_macenko_input_refusals():
    with pytest.raises(ValueError):
        pathology.estimate_stain_vectors_macenko(np.zeros((0, 0, 3)))
    with pytest.raises(ValueError):
        pathology.estimate_stain_vectors_macenko(np.zeros((4, 4, 2)))
    bad = _solid(50.0)
    bad[0, 0, 0] = np.inf
    with pytest.raises(ValueError, match="finite"):
        pathology.estimate_stain_vectors_macenko(bad)
    with pytest.raises(ValueError, match="alpha"):
        pathology.estimate_stain_vectors_macenko(_solid(50.0), alpha=50.0)
    with pytest.raises(ValueError):
        pathology.estimate_stain_vectors_macenko(_solid(50.0), od_threshold=-0.1)


def test_macenko_black_observed_behavior():
    vecs = pathology.estimate_stain_vectors_macenko(_solid(0.0))
    assert vecs.shape == (3, 3)
    assert np.all(np.isfinite(vecs))
    assert np.allclose(np.linalg.norm(vecs, axis=1), 1.0, atol=1e-6)


def test_normalize_macenko_white_and_empty_refused():
    with pytest.raises(ValueError, match="Insufficient stained pixels"):
        pathology.normalize_stain_macenko(_solid(255.0))
    with pytest.raises(ValueError):
        pathology.normalize_stain_macenko(np.zeros((0, 0, 3)))


def _hscore(conc_rgb: np.ndarray, labels: np.ndarray):
    return pathology.quantify_stain_hscore(conc_rgb, labels)


def test_hscore_empty_labels_and_white_image():
    labels = np.zeros((4, 4), dtype=np.int32)
    res = _hscore(_solid(0.0), labels)
    assert res.h_score == 0.0
    assert res.positive_fraction == 0.0
    assert res.grade_counts == {"0": 0, "1+": 0, "2+": 0, "3+": 0}
    assert res.cell_grades.shape == (0,)

    labels[:2, :2] = 1
    res = _hscore(_solid(255.0), labels)
    assert res.h_score == 0.0
    assert res.grade_counts == {"0": 1, "1+": 0, "2+": 0, "3+": 0}
    assert res.cell_labels.tolist() == [1]


def test_hscore_all_three_plus_is_300():
    labels = np.zeros((4, 4), dtype=np.int32)
    labels[:2, :2] = 1
    labels[2:, 2:] = 2
    res = pathology.quantify_stain_hscore(
        _solid(0.0), labels, thresholds=(0.0, 0.0, 0.0)
    )
    assert res.h_score == 300.0
    assert res.positive_fraction == 1.0
    assert res.grade_counts == {"0": 0, "1+": 0, "2+": 0, "3+": 2}
    assert res.grade_percentages["3+"] == 100.0


def test_hscore_refusals():
    labels = np.zeros((4, 4), dtype=np.int32)
    labels[0, 0] = 1
    img = _solid(100.0)
    for kw in (
        {"target_stain_index": 3},
        {"target_stain_index": -1},
        {"thresholds": (0.1, 0.2)},
        {"thresholds": (0.3, 0.2, 0.1)},
        {"thresholds": (0.1, float("nan"), 0.3)},
        {"thresholds": (-0.1, 0.2, 0.3)},
    ):
        with pytest.raises(ValueError):
            pathology.quantify_stain_hscore(img, labels, **kw)
    with pytest.raises(ValueError):
        pathology.quantify_stain_hscore(np.zeros((0, 0, 3)), np.zeros((0, 0), np.int32))
    bad = img.copy()
    bad[0, 0, 0] = np.nan
    with pytest.raises(ValueError, match="finite"):
        pathology.quantify_stain_hscore(bad, labels)
    with pytest.raises(ValueError):
        pathology.quantify_stain_hscore(img, np.zeros((3, 3), np.int32))


def test_reconstruct_stain_rgb_degenerate():
    with pytest.raises(ValueError, match="non-empty 2D"):
        pathology.reconstruct_stain_rgb(np.zeros((0, 0)), [0.6, 0.7, 0.3])
    with pytest.raises(ValueError, match="non-empty 2D"):
        pathology.reconstruct_stain_rgb(np.zeros((2, 2, 3)), [0.6, 0.7, 0.3])
    with pytest.raises(ValueError, match="finite"):
        pathology.reconstruct_stain_rgb(np.full((2, 2), np.nan), [0.6, 0.7, 0.3])
    out = pathology.reconstruct_stain_rgb(np.zeros((2, 2)), [0.6, 0.7, 0.3])
    assert out.dtype == np.uint8
    assert np.all(out == 255)


def test_import_does_not_load_pyside6():
    code = (
        "import sys; import pyfiji.ext.pathology; "
        "sys.exit(1 if any(m == 'PySide6' or m.startswith('PySide6.') "
        "for m in sys.modules) else 0)"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
