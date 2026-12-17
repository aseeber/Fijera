"""Degenerate-input, anisotropic and NaN-intensity contracts of 3D morphology."""
from __future__ import annotations

import math
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext.morphology3d import (
    analyze_morphology_3d,
    sphericity_3d,
    surface_area_3d,
)


def _cube(n: int = 2) -> np.ndarray:
    lab = np.zeros((4, 4, 4), dtype=np.int32)
    lab[1 : 1 + n, 1 : 1 + n, 1 : 1 + n] = 1
    return lab


def test_anisotropic_voxel_size_scales_volume():
    (m,) = analyze_morphology_3d(_cube(), voxel_size=(2.0, 3.0, 5.0))
    assert m.voxel_count == 8
    assert m.volume == pytest.approx(8 * 2.0 * 3.0 * 5.0)


def test_two_element_voxel_size_for_2d():
    lab = np.zeros((4, 4), dtype=np.int32)
    lab[1:3, 1:3] = 1
    (m,) = analyze_morphology_3d(lab, voxel_size=(3.0, 5.0))
    assert m.volume == pytest.approx(4 * 3.0 * 5.0)


@pytest.mark.parametrize(
    "bad",
    [
        (0.0, 1.0, 1.0),
        (1.0, -1.0, 1.0),
        (1.0, 1.0, math.nan),
        (math.inf, 1.0, 1.0),
        (1.0, 1.0),
        (1.0,),
        (1.0, 1.0, 1.0, 1.0),
    ],
)
def test_bad_voxel_size_raises(bad):
    with pytest.raises(ValueError):
        analyze_morphology_3d(_cube(), voxel_size=bad)


def test_bad_voxel_size_raises_for_surface_area():
    with pytest.raises(ValueError):
        surface_area_3d(_cube() > 0, voxel_size=(1.0, 0.0, 1.0))


def test_sphericity_zero_inputs_and_clamp():
    assert sphericity_3d(0, 5.0) == 0.0
    assert sphericity_3d(5.0, 0) == 0.0
    assert sphericity_3d(0, 0) == 0.0
    # A volume with an impossibly small surface would exceed 1; it is clamped.
    assert sphericity_3d(1000.0, 1.0) == 1.0
    for m in analyze_morphology_3d(_cube()):
        assert 0.0 <= m.sphericity <= 1.0
        assert 0.0 <= m.compactness <= 1.0


@pytest.mark.parametrize("shape", [(0, 4, 4), (4, 0, 4), (4, 4, 0)])
def test_zero_extent_volume_returns_empty(shape):
    assert analyze_morphology_3d(np.zeros(shape, dtype=np.int32)) == []


def test_all_zero_labels_returns_empty():
    assert analyze_morphology_3d(np.zeros((3, 4, 4), dtype=np.int32)) == []


def test_single_voxel_object():
    lab = np.zeros((3, 3, 3), dtype=np.int32)
    lab[1, 1, 1] = 1
    (m,) = analyze_morphology_3d(lab)
    assert m.voxel_count == 1
    assert m.volume == 1.0
    assert m.surface_area == pytest.approx(6.0)
    expected = math.pi ** (1 / 3) * 6.0 ** (2 / 3) / 6.0
    assert m.sphericity == pytest.approx(expected)
    assert m.bbox_zyx == (1, 1, 1, 2, 2, 2)


def test_single_z_slice_volume():
    lab = np.zeros((1, 4, 4), dtype=np.int32)
    lab[0, 1:3, 1:3] = 1
    (m,) = analyze_morphology_3d(lab)
    assert m.voxel_count == 4
    assert m.surface_area == pytest.approx(2 * 4 + 4 * 2)
    assert m.bbox_zyx == (0, 1, 1, 1, 3, 3)


def test_non_consecutive_labels():
    lab = np.zeros((3, 4, 4), dtype=np.int32)
    lab[0, 0, 0] = 2
    lab[2, 3, 3:4] = 7
    res = analyze_morphology_3d(lab)
    assert [m.label for m in res] == [2, 7]
    assert all(m.volume == 1.0 and math.isfinite(m.sphericity) for m in res)


def test_nan_intensity_gives_nan_mean():
    lab = _cube()
    inten = np.ones(lab.shape, dtype=np.float32)
    inten[1, 1, 1] = np.nan
    (m,) = analyze_morphology_3d(lab, inten)
    assert math.isnan(m.mean_intensity)


def test_intensity_shape_mismatch_raises():
    with pytest.raises(ValueError):
        analyze_morphology_3d(_cube(), np.zeros((4, 4, 3)))


def test_float_labels_raise():
    with pytest.raises(ValueError):
        analyze_morphology_3d(_cube().astype(np.float32))


def test_no_qt_imported():
    # Fresh interpreter: the test session itself may have loaded Qt elsewhere.
    code = (
        "import sys, pyfiji.ext.morphology3d, numpy; "
        "sys.exit(1 if 'PySide6' in sys.modules else 0)"
    )
    assert subprocess.run([sys.executable, "-c", code], check=False).returncode == 0
