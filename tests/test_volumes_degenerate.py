"""Degenerate-input, single-slice and NaN/Inf contracts of `pyfiji.ext.volumes`."""
from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import volumes


def test_import_does_not_load_pyside6():
    code = (
        "import sys; import pyfiji.ext.volumes; "
        "sys.exit(1 if 'PySide6' in sys.modules else 0)"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30, check=False
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


EMPTY = np.zeros((0, 4, 4), dtype=np.float32)


def test_empty_volume_rejected_everywhere():
    with pytest.raises(ValueError, match="must all be > 0"):
        volumes.resample_volume_3d(EMPTY, scale_factors=(1, 1, 1))
    with pytest.raises(ValueError, match="must all be > 0"):
        volumes.extract_ortho_slices(EMPTY)
    with pytest.raises(ValueError, match="must all be > 0"):
        volumes.project_volume_3d(EMPTY)
    with pytest.raises(ValueError, match="must all be > 0"):
        volumes.make_isotropic_3d(EMPTY)
    with pytest.raises(ValueError):
        volumes.depth_coded_projection(EMPTY)
    with pytest.raises(ValueError):
        volumes.reslice_oblique_3d(EMPTY, origin=(0, 0, 0), normal=(0, 0, 1))


@pytest.mark.parametrize("ndim_shape", [(4,), (4, 4), (2, 2, 2, 2)])
def test_wrong_ndim_rejected(ndim_shape):
    arr = np.zeros(ndim_shape, dtype=np.float32)
    with pytest.raises(ValueError, match="3-D"):
        volumes.resample_volume_3d(arr, scale_factors=(1, 1, 1))
    with pytest.raises(ValueError, match="3-D"):
        volumes.extract_ortho_slices(arr)
    with pytest.raises(ValueError, match="3-D"):
        volumes.project_volume_3d(arr)


def test_invalid_mode_axis_order_arguments():
    vol = np.zeros((2, 2, 2), dtype=np.float32)
    with pytest.raises(ValueError, match="mode must be one of"):
        volumes.resample_volume_3d(vol, scale_factors=(1, 1, 1), mode="bogus")
    with pytest.raises(ValueError, match="order must be 0 or 1"):
        volumes.resample_volume_3d(vol, scale_factors=(1, 1, 1), order=2)
    with pytest.raises(ValueError, match="axis must be one of"):
        volumes.project_volume_3d(vol, axis="w")
    with pytest.raises(ValueError, match="mode must be one of"):
        volumes.project_volume_3d(vol, mode="median")
    with pytest.raises(ValueError, match="colormap must be one of"):
        volumes.depth_coded_projection(vol, colormap="nope")
    with pytest.raises(ValueError, match="exactly one"):
        volumes.resample_volume_3d(vol)
    with pytest.raises(ValueError, match="exactly one"):
        volumes.resample_volume_3d(vol, scale_factors=(1, 1, 1), output_shape=(1, 1, 1))


def test_one_by_one_by_one_volume():
    vol = np.full((1, 1, 1), 7.0, dtype=np.float32)
    out = volumes.resample_volume_3d(vol, output_shape=(3, 3, 3), mode="edge")
    assert out.shape == (3, 3, 3)
    assert np.all(out == 7.0)
    ortho = volumes.extract_ortho_slices(vol)
    assert ortho.xy.shape == (1, 1) and ortho.xz.shape == (1, 1) and ortho.yz.shape == (1, 1)
    assert (ortho.z_index, ortho.y_index, ortho.x_index) == (0, 0, 0)
    assert float(ortho.xy[0, 0]) == 7.0
    with pytest.raises(IndexError):
        volumes.extract_ortho_slices(vol, position=(0, 0, 1))


def test_single_slice_volume():
    vol = np.arange(16, dtype=np.float32).reshape(1, 4, 4)
    ortho = volumes.extract_ortho_slices(vol)
    assert ortho.z_index == 0 and ortho.y_index == 2 and ortho.x_index == 2
    assert np.array_equal(ortho.xy, vol[0])
    assert ortho.xz.shape == (1, 4)
    assert np.array_equal(ortho.xz[0], vol[0, 2, :])
    assert ortho.yz.shape == (4, 1)
    assert np.array_equal(ortho.yz[:, 0], vol[0, :, 2])
    same = volumes.resample_volume_3d(vol, scale_factors=(1, 1, 1))
    assert same.shape == (1, 4, 4)
    assert np.allclose(same, vol)
    proj = volumes.project_volume_3d(vol, axis="z", mode="max")
    assert proj.shape == (4, 4)
    assert np.allclose(proj, vol[0])


def test_constant_volume_stays_constant():
    vol = np.full((4, 4, 4), 5.0, dtype=np.float32)
    for order in (0, 1):
        out = volumes.resample_volume_3d(vol, output_shape=(8, 3, 5), order=order, mode="edge")
        assert out.shape == (8, 3, 5)
        assert np.allclose(out, 5.0)
    proj = volumes.project_volume_3d(vol, angle_deg=0.0, axis="y", mode="max")
    assert (proj > 0).any()
    assert np.allclose(proj[proj > 0], 5.0)
    plane = volumes.reslice_oblique_3d(
        vol, origin=(1.5, 1.5, 1.5), normal=(0, 0, 1), output_shape=(2, 2)
    )
    assert plane.shape == (2, 2)
    assert np.allclose(plane, 5.0)


def test_nan_propagates_through_resample_but_stays_local():
    vol = np.ones((4, 4, 4), dtype=np.float32)
    vol[1, 1, 1] = np.nan
    same = volumes.resample_volume_3d(vol, scale_factors=(1, 1, 1), order=1)
    assert same.shape == (4, 4, 4)
    assert np.isnan(same[1, 1, 1])
    assert np.isfinite(same[3, 3, 3]) and same[3, 3, 3] == 1.0
    near = volumes.resample_volume_3d(vol, output_shape=(4, 4, 4), order=0)
    assert np.isnan(near[1, 1, 1])


def test_inf_values_in_resample_and_ortho():
    vol = np.zeros((3, 3, 3), dtype=np.float32)
    vol[1, 1, 1] = np.inf
    vol[0, 0, 0] = -np.inf
    near = volumes.resample_volume_3d(vol, output_shape=(3, 3, 3), order=0)
    assert near[1, 1, 1] == np.inf
    assert near[0, 0, 0] == -np.inf
    ortho = volumes.extract_ortho_slices(vol)
    assert ortho.xy[1, 1] == np.inf
    assert ortho.xz[1, 1] == np.inf
    assert ortho.yz[1, 1] == np.inf


def test_nan_inf_in_projection_and_oblique_do_not_crash():
    vol = np.ones((4, 4, 4), dtype=np.float32)
    vol[2, 2, 2] = np.nan
    vol[0, 1, 1] = np.inf
    for mode in ("max", "mean", "sum"):
        out = volumes.project_volume_3d(vol, axis="z", mode=mode)
        assert out.shape == (4, 4)
        assert int(np.isnan(out).sum()) == 1
        assert int(np.isinf(out).sum()) == 1
    plane = volumes.reslice_oblique_3d(
        vol, origin=(2, 2, 2), normal=(1, 0, 0), output_shape=(3, 3), order=0
    )
    assert plane.shape == (3, 3)
    assert np.isnan(plane[1, 1])
    mask = np.ones((3, 3), dtype=bool)
    mask[1, 1] = False
    assert np.allclose(plane[mask], 1.0)


def test_nonfinite_oblique_and_scalar_arguments_rejected():
    vol = np.ones((2, 2, 2), dtype=np.float32)
    with pytest.raises(ValueError):
        volumes.reslice_oblique_3d(vol, origin=(0, 0, np.nan), normal=(0, 0, 1))
    with pytest.raises(ValueError):
        volumes.reslice_oblique_3d(vol, origin=(0, 0, 0), normal=(0, 0, 0))
    with pytest.raises(ValueError):
        volumes.reslice_oblique_3d(vol, origin=(0, 0, 0), normal=(0, 0, np.inf))
    with pytest.raises(ValueError, match="output_shape"):
        volumes.reslice_oblique_3d(vol, origin=(0, 0, 0), normal=(0, 0, 1), output_shape=(0, 4))
    with pytest.raises(ValueError, match="output_shape"):
        volumes.reslice_oblique_3d(vol, origin=(0, 0, 0), normal=(0, 0, 1), output_shape=(4,))
    with pytest.raises(ValueError):
        volumes.project_volume_3d(vol, angle_deg=float("nan"))
    with pytest.raises(ValueError):
        volumes.resample_volume_3d(vol, scale_factors=(1, 1, 1), cval=float("inf"))
