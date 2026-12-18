"""Degenerate-input contracts of `pyfiji.ext.auto_threshold`: constant, tiny, empty, NaN/Inf."""
from __future__ import annotations

import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import auto_threshold
from pyfiji.ij1 import auto_thresholder
from pyfiji.ij1.image_plus import ImagePlus


@pytest.mark.parametrize(
    "dtype, value, bin_",
    [(np.uint8, 7, 7), (np.uint16, 300, 0), (np.float32, 1.5, 0)],
)
def test_constant_image_collapses_to_one_bin(dtype, value, bin_):
    imp = ImagePlus("flat", np.full((4, 4), value, dtype))
    plane = auto_threshold._plane_uint8(imp)
    assert plane.dtype == np.uint8
    assert np.unique(plane).tolist() == [bin_]
    hist = auto_threshold.compute_histogram(imp)
    assert len(hist) == 256
    assert hist[bin_] == 16
    assert sum(hist) == 16


def test_single_pixel_image():
    imp = ImagePlus("one", np.full((1, 1), 9, np.uint8))
    hist = auto_threshold.compute_histogram(imp)
    assert sum(hist) == 1
    assert hist[9] == 1


def test_empty_image_gives_all_zero_histogram():
    imp = ImagePlus("none", np.zeros((0, 0), np.uint8))
    assert auto_threshold.compute_histogram(imp) == [0] * 256


@pytest.mark.parametrize("ignore_black, ignore_white", [(True, False), (False, True)])
def test_ignore_flags_zero_end_bins_on_constant_extremes(ignore_black, ignore_white):
    value = 0 if ignore_black else 255
    imp = ImagePlus("ext", np.full((2, 2), value, np.uint8))
    hist = auto_threshold.compute_histogram(
        imp, ignore_black=ignore_black, ignore_white=ignore_white)
    assert hist == [0] * 256


def test_nan_float_image_maps_nan_to_zero_bin():
    arr = np.array([[np.nan, 1], [2, 3]], np.float32)
    imp = ImagePlus("nan", arr)
    plane = auto_threshold._plane_uint8(imp)
    assert plane.tolist() == [[0, 0], [128, 255]]
    assert sum(auto_threshold.compute_histogram(imp)) == 4


def test_inf_float_image_stays_in_range():
    arr = np.array([[np.inf, -np.inf], [2, 3]], np.float32)
    imp = ImagePlus("inf", arr)
    plane = auto_threshold._plane_uint8(imp)
    assert plane.tolist() == [[0, 0], [0, 0]]
    assert sum(auto_threshold.compute_histogram(imp)) == 4


def test_all_nan_image():
    imp = ImagePlus("allnan", np.full((3, 3), np.nan, np.float32))
    assert auto_threshold._plane_uint8(imp).tolist() == [[0] * 3] * 3
    hist = auto_threshold.compute_histogram(imp)
    assert hist[0] == 9
    assert sum(hist) == 9


def test_every_method_on_single_bin_histogram_returns_that_neighbourhood():
    hist = [0] * 256
    hist[10] = 16
    got = {m: auto_thresholder.get_threshold(m, hist) for m in auto_thresholder.METHODS}
    assert set(got.values()) == {9}


def test_empty_histogram_thresholds_are_pinned_per_method():
    hist = [0] * 256
    got = {m: auto_thresholder.get_threshold(m, hist) for m in auto_thresholder.METHODS}
    assert got["Default"] == 128
    assert got["IJ_IsoData"] == 128
    assert got["Triangle"] == 2
    assert got["Otsu"] == -2147483648
    assert got["Huang"] == 0
    assert got["Yen"] == 0


def test_unknown_method_raises_value_error():
    with pytest.raises(ValueError, match="Invalid method"):
        auto_thresholder.get_threshold("Nope", [0] * 256)


def test_short_histogram_is_accepted():
    assert auto_thresholder.get_threshold("Otsu", [1, 2, 3]) == 1


def test_threshold_bounds_clamp_and_polarity():
    assert auto_threshold._threshold_bounds(-5, True) == (1.0, 255.0)
    assert auto_threshold._threshold_bounds(-5, False) == (0.0, 0.0)
    assert auto_threshold._threshold_bounds(0, True) == (1.0, 255.0)
    assert auto_threshold._threshold_bounds(255, True) == (255.0, 255.0)
    assert auto_threshold._threshold_bounds(255, False) == (0.0, 255.0)
    assert auto_threshold._threshold_bounds(300, True) == (255.0, 255.0)
    assert auto_threshold._threshold_bounds(300, False) == (0.0, 255.0)


def test_wrong_ndim_and_dtype_are_rejected():
    with pytest.raises(ValueError, match="1 dimensions"):
        ImagePlus("1d", np.zeros(4, np.uint8))
    with pytest.raises(ValueError, match="no ij1 image type"):
        ImagePlus("i32", np.zeros((2, 2), np.int32))


def test_import_does_not_load_pyside6():
    code = (
        "import sys; import pyfiji.ext.auto_threshold; "
        "sys.exit(1 if any(m == 'PySide6' or m.startswith('PySide6.') "
        "for m in sys.modules) else 0)"
    )
    res = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=30
    )
    assert res.returncode == 0, res.stderr
