"""Degenerate-input contracts for `pyfiji.ext.analysis3d` and `pyfiji.ext.registration`."""

from __future__ import annotations

import math
import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext import analysis3d, registration
from pyfiji.ij1.image_plus import GRAY32, ArrayPlanes, ImagePlus


def _stack(frames: np.ndarray, image_type: int = GRAY32) -> ImagePlus:
    """Wrap `(n, H, W)` frames as a Z stack."""
    n, h, w = frames.shape
    return ImagePlus("s", ArrayPlanes(frames.reshape(1, n, 1, h, w)), image_type=image_type)


# ---------------------------------------------------------------- analysis3d


def test_empty_volume_everywhere():
    empty = np.zeros((0, 4, 4), dtype=bool)
    lbl, n = analysis3d.label_objects_3d(empty)
    assert lbl.shape == (0, 4, 4) and lbl.dtype == np.int32 and n == 0
    edt = analysis3d.distance_transform_3d(empty)
    assert edt.shape == (0, 4, 4) and edt.dtype == np.float32
    lbl, n = analysis3d.watershed_3d(empty)
    assert lbl.shape == (0, 4, 4) and n == 0
    assert analysis3d.measure_objects_3d(np.zeros((0, 4, 4), dtype=np.int32)) == []


def test_all_zero_volume():
    zero = np.zeros((3, 5, 5), dtype=np.uint8)
    lbl, n = analysis3d.label_objects_3d(zero)
    assert n == 0 and not lbl.any()
    assert not analysis3d.distance_transform_3d(zero).any()
    lbl, n = analysis3d.watershed_3d(zero)
    assert n == 0 and not lbl.any()
    assert analysis3d.measure_objects_3d(lbl) == []


def test_all_foreground_volume_has_infinite_edt_and_one_object():
    full = np.ones((3, 4, 4), dtype=bool)
    edt = analysis3d.distance_transform_3d(full)
    assert edt.dtype == np.float32 and np.all(np.isposinf(edt))
    lbl, n = analysis3d.watershed_3d(full)
    assert n == 1 and np.all(lbl == 1)
    lbl, n = analysis3d.label_objects_3d(full, connectivity=6)
    assert n == 1 and np.all(lbl == 1)


def test_single_voxel_object():
    vol = np.zeros((5, 5, 5), dtype=bool)
    vol[2, 2, 2] = True
    lbl, n = analysis3d.label_objects_3d(vol)
    assert n == 1 and lbl[2, 2, 2] == 1 and int((lbl > 0).sum()) == 1
    edt = analysis3d.distance_transform_3d(vol, spacing=(2.0, 3.0, 4.0))
    assert edt[2, 2, 2] == pytest.approx(2.0)
    assert int((edt > 0).sum()) == 1
    (row,) = analysis3d.measure_objects_3d(lbl, spacing=(2.0, 3.0, 4.0), unit="um")
    assert row["voxel_count"] == 1
    assert row["volume"] == pytest.approx(24.0)
    # 2*(sy*sx) + 2*(sz*sx) + 2*(sz*sy) = 2*(12 + 8 + 6)
    assert row["surface_area"] == pytest.approx(52.0)
    assert row["bbox"] == (2, 2, 2, 3, 3, 3)
    assert row["unit"] == "um"
    assert (row["centroid_z"], row["centroid_y"], row["centroid_x"]) == (2.0, 2.0, 2.0)


def test_single_z_slice_volume_matches_2d():
    vol = np.zeros((1, 6, 6), dtype=bool)
    vol[0, 1:4, 1:4] = True
    lbl, n = analysis3d.label_objects_3d(vol, connectivity=6)
    assert lbl.shape == (1, 6, 6) and n == 1
    edt = analysis3d.distance_transform_3d(vol)
    assert edt.shape == (1, 6, 6)
    assert np.array_equal(edt[0], analysis3d.distance_transform_3d(vol[0]))
    assert edt[0, 2, 2] == pytest.approx(2.0)
    (row,) = analysis3d.measure_objects_3d(lbl)
    assert row["voxel_count"] == 9
    assert row["bbox"] == (0, 1, 1, 1, 4, 4)


def test_nan_mask_counts_as_foreground():
    vol = np.zeros((2, 3, 3), dtype=np.float32)
    vol[0, 1, 1] = np.nan
    vol[1, 1, 1] = np.inf
    lbl, n = analysis3d.label_objects_3d(vol, connectivity=6)
    assert n == 1 and lbl[0, 1, 1] == 1 and lbl[1, 1, 1] == 1


def test_measure_nan_and_inf_intensity_propagate():
    lbl = np.zeros((2, 3, 3), dtype=np.int32)
    lbl[0, 1, 1] = 1
    lbl[1, 1, 1] = 1
    inten = np.zeros(lbl.shape, dtype=np.float64)
    inten[0, 1, 1] = np.nan
    (row,) = analysis3d.measure_objects_3d(lbl, intensity=inten)
    assert math.isnan(row["mean"]) and math.isnan(row["integrated_density"])
    assert row["voxel_count"] == 2
    inten[0, 1, 1] = np.inf
    (row,) = analysis3d.measure_objects_3d(lbl, intensity=inten)
    assert math.isinf(row["max"]) and math.isinf(row["integrated_density"])
    assert row["min"] == 0.0


def test_measure_zero_intensity_uses_geometric_weighted_centroid():
    lbl = np.zeros((1, 3, 3), dtype=np.int32)
    lbl[0, 0, 0] = 2
    lbl[0, 2, 2] = 2
    (row,) = analysis3d.measure_objects_3d(lbl, intensity=np.zeros(lbl.shape))
    assert row["label"] == 2
    assert row["mean"] == 0.0 and row["std"] == 0.0
    assert row["weighted_centroid_y"] == row["centroid_y"] == 1.0
    assert row["weighted_centroid_x"] == row["centroid_x"] == 1.0


@pytest.mark.parametrize("spacing", [(0.0, 1.0, 1.0), (1.0, -1.0, 1.0), (1.0, 1.0, math.nan), (1.0, math.inf, 1.0)])
def test_invalid_spacing_rejected(spacing):
    vol = np.ones((2, 3, 3), dtype=bool)
    lbl = vol.astype(np.int32)
    with pytest.raises(ValueError, match="spacing"):
        analysis3d.distance_transform_3d(vol, spacing=spacing)
    with pytest.raises(ValueError, match="spacing"):
        analysis3d.watershed_3d(vol, spacing=spacing)
    with pytest.raises(ValueError, match="spacing"):
        analysis3d.measure_objects_3d(lbl, spacing=spacing)


def test_spacing_length_rules():
    vol3 = np.ones((2, 3, 3), dtype=bool)
    with pytest.raises(ValueError, match="spacing must have 3 elements"):
        analysis3d.distance_transform_3d(vol3, spacing=(1.0, 1.0))
    with pytest.raises(ValueError, match="spacing must have 3 elements"):
        analysis3d.distance_transform_3d(vol3, spacing=(1.0,))
    # Two-element spacing is accepted for 2-D input.
    edt = analysis3d.distance_transform_3d(np.pad(np.ones((1, 1), bool), 1), spacing=(2.0, 3.0))
    assert edt.shape == (3, 3) and edt[1, 1] == pytest.approx(2.0)


@pytest.mark.parametrize("origin", [(1,), (1, 2), (1, 2, 3, 4), (0, math.inf, 0), (0, 0, math.nan)])
def test_invalid_3d_origin_rejected(origin):
    with pytest.raises(ValueError, match="origin"):
        analysis3d.measure_objects_3d(np.ones((2, 2, 2), dtype=np.int32), origin=origin)


def test_2d_origin_applies_to_both_physical_centroids():
    labels = np.eye(2, dtype=np.uint8)
    (row,) = analysis3d.measure_objects_3d(
        labels, np.diag([1, 3]), spacing=(2, 4), origin=(-1, 2)
    )
    assert (row["centroid_phys_z"], row["centroid_phys_y"], row["centroid_phys_x"]) == (0, 3, -6)
    assert row["weighted_centroid_phys_z"] == 0
    assert row["weighted_centroid_phys_y"] == 3.5
    assert row["weighted_centroid_phys_x"] == -5


def test_anisotropic_edt_picks_nearest_physical_background():
    vol = np.zeros((3, 3, 3), dtype=bool)
    vol[:, 1, 1] = True  # a column along z; neighbours in y/x are background
    edt = analysis3d.distance_transform_3d(vol, spacing=(1.0, 5.0, 2.0))
    assert edt[1, 1, 1] == pytest.approx(2.0)  # nearest background is along x at 2.0


@pytest.mark.parametrize("ndim_shape", [(5,), (2, 2, 2, 2)])
def test_wrong_ndim_rejected(ndim_shape):
    arr = np.ones(ndim_shape, dtype=bool)
    with pytest.raises(ValueError, match="2-D or 3-D"):
        analysis3d.label_objects_3d(arr)
    with pytest.raises(ValueError, match="2-D or 3-D"):
        analysis3d.distance_transform_3d(arr)
    with pytest.raises(ValueError, match="2-D or 3-D"):
        analysis3d.watershed_3d(arr)
    with pytest.raises(ValueError, match="2-D or 3-D"):
        analysis3d.measure_objects_3d(arr.astype(np.int32))


def test_measure_rejects_float_labels_and_shape_mismatch():
    with pytest.raises(ValueError, match="integer dtype"):
        analysis3d.measure_objects_3d(np.ones((2, 2, 2), dtype=np.float32))
    with pytest.raises(ValueError, match="does not match"):
        analysis3d.measure_objects_3d(np.ones((2, 2, 2), dtype=np.int32), intensity=np.ones((2, 2, 3)))


def test_invalid_connectivity_and_min_distance():
    vol = np.ones((2, 2, 2), dtype=bool)
    for bad in (0, 4, 8, 27):
        with pytest.raises(ValueError, match="connectivity"):
            analysis3d.label_objects_3d(vol, connectivity=bad)
        with pytest.raises(ValueError, match="connectivity"):
            analysis3d.watershed_3d(vol, connectivity=bad)
    for bad in (-1.0, math.nan, math.inf):
        with pytest.raises(ValueError, match="min_distance"):
            analysis3d.watershed_3d(vol, min_distance=bad)


def test_results_table_empty_rows_and_none_value():
    rt = analysis3d.objects_3d_to_results_table([])
    assert rt.size() == 0
    rt = analysis3d.objects_3d_to_results_table([{"label": 1, "mean": None, "unit": "um"}])
    assert rt.size() == 1
    assert rt.get_value("label", 0) == 1.0
    assert math.isnan(rt.get_value("mean", 0))


# -------------------------------------------------------------- registration


def test_single_frame_stack_registers_to_itself():
    frame = np.zeros((1, 16, 16), dtype=np.float32)
    frame[0, 5:9, 6:10] = 100.0
    out, shifts = registration.register_stack(_stack(frame))
    assert shifts == [(0.0, 0.0)]
    assert np.array_equal(out.planes.plane(0, 0, 0), frame[0])


@pytest.mark.parametrize("reference", ["first", "previous", "mean"])
def test_constant_zero_stack_has_zero_shifts(reference):
    frames = np.zeros((3, 16, 16), dtype=np.float32)
    out, shifts = registration.register_stack(_stack(frames), reference=reference)
    assert shifts == [(0.0, 0.0)] * 3
    assert not np.asarray(out.planes.plane(0, 2, 0)).any()


def test_estimate_shift_constant_and_empty_inputs_are_zero():
    flat = np.full((16, 16), 7.0)
    spot = np.zeros((16, 16))
    spot[8, 8] = 1.0
    assert registration.estimate_shift(flat, spot) == (0.0, 0.0)
    assert registration.estimate_shift(spot, flat) == (0.0, 0.0)
    assert registration.estimate_shift(np.zeros((0, 4)), np.zeros((0, 4))) == (0.0, 0.0)
    assert registration.estimate_shift(np.zeros((2, 0, 4)), np.zeros((2, 0, 4))) == (0.0, 0.0, 0.0)


def test_estimate_shift_with_nan_pixels_raises_value_error():
    ref = np.zeros((16, 16))
    ref[8, 8] = 1.0
    mov = ref.copy()
    mov[0, 0] = np.nan
    with pytest.raises(ValueError, match="finite"):
        registration.estimate_shift(ref, mov)


def test_register_stack_nan_frame_pixels_raise_value_error():
    frames = np.zeros((2, 16, 16), dtype=np.float32)
    frames[:, 8, 8] = 50.0
    frames[1, 3, 3] = np.nan
    frames[1, 4, 4] = np.inf
    with pytest.raises(ValueError, match="finite"):
        registration.register_stack(_stack(frames))


def test_nan_inf_inputs_emit_no_runtime_warning():
    lbl = np.zeros((2, 3, 3), dtype=np.int32)
    lbl[0, 1, 1] = 1
    lbl[1, 1, 1] = 1
    inten = np.zeros(lbl.shape, dtype=np.float64)
    ref = np.zeros((16, 16))
    ref[8, 8] = 1.0
    mov = ref.copy()
    mov[0, 0] = np.nan
    frames = np.zeros((2, 16, 16), dtype=np.float32)
    frames[:, 8, 8] = 50.0
    frames[1, 3, 3] = np.nan
    frames[1, 4, 4] = np.inf
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        inten[0, 1, 1] = np.nan
        analysis3d.measure_objects_3d(lbl, intensity=inten)
        inten[0, 1, 1] = np.inf
        analysis3d.measure_objects_3d(lbl, intensity=inten)
        with pytest.raises(ValueError, match="finite"):
            registration.estimate_shift(ref, mov)
        with pytest.raises(ValueError, match="finite"):
            registration.register_stack(_stack(frames))


def test_estimate_shift_validation():
    a = np.zeros((4, 4))
    with pytest.raises(ValueError, match="2-D or 3-D"):
        registration.estimate_shift(np.zeros(4), np.zeros(4))
    with pytest.raises(ValueError, match="2-D or 3-D"):
        registration.estimate_shift(np.zeros((2, 2, 2, 2)), np.zeros((2, 2, 2, 2)))
    with pytest.raises(ValueError, match="does not match"):
        registration.estimate_shift(a, np.zeros((4, 5)))
    for bad in (0, -3):
        with pytest.raises(ValueError, match="upsample_factor"):
            registration.estimate_shift(a, a, upsample_factor=bad)


def test_register_stack_argument_validation():
    imp = _stack(np.zeros((2, 8, 8), dtype=np.float32))
    with pytest.raises(TypeError, match="ImagePlus"):
        registration.register_stack(np.zeros((2, 8, 8)))
    with pytest.raises(ValueError, match="reference must be one of"):
        registration.register_stack(imp, reference="2")
    with pytest.raises(ValueError, match="Unsupported registration mode"):
        registration.register_stack(imp, mode="rigid")
    with pytest.raises(ValueError, match="upsample_factor"):
        registration.register_stack(imp, upsample_factor=0)
    for bad in (0, 2, -1):
        with pytest.raises(ValueError, match=r"channel must be in 1\.\.1"):
            registration.register_stack(imp, channel=bad)


def test_apply_shift_validation_and_identity():
    arr = np.arange(16, dtype=np.uint8).reshape(4, 4)
    with pytest.raises(ValueError, match="2-D or 3-D"):
        registration.apply_shift(np.zeros(4), (1.0,))
    with pytest.raises(ValueError, match="does not match array ndim"):
        registration.apply_shift(arr, (1.0, 1.0, 1.0))
    with pytest.raises(ValueError, match="border_mode"):
        registration.apply_shift(arr, (1.0, 0.0), border_mode="bogus")
    for bad in (math.nan, math.inf, -math.inf):
        with pytest.raises(ValueError, match="finite"):
            registration.apply_shift(arr, (bad, 0.0))
    same = registration.apply_shift(arr, (0.0, 0.0))
    assert np.array_equal(same, arr) and same is not arr


def test_apply_shift_whole_image_off_frame_is_constant_fill():
    arr = np.full((4, 4), 9, dtype=np.uint8)
    out = registration.apply_shift(arr, (100.0, 0.0), fill_value=3.0)
    assert out.dtype == np.uint8 and np.all(out == 3)


# ------------------------------------------------------------ import hygiene


def test_importing_both_modules_does_not_load_pyside6():
    code = (
        "import sys; "
        "import pyfiji.ext.analysis3d, pyfiji.ext.registration; "
        "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
        "assert not qt, qt"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30, check=False
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
