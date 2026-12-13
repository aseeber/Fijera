"""Macro 48 dispatch against the ImageJ 1.54p measurements in Wave 5.3 threshold.json."""

import numpy as np
import pytest

from pyfiji.bench_core import _synth_blobs, _u16
from pyfiji.ext import auto_threshold
from pyfiji.ij1 import auto_thresholder, executer
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus


@pytest.fixture
def nuclei():
    # benchmarks.macro_corpus._setup_48, before the lossless TIFF round trip.
    blobs = _synth_blobs(seed=4800, n=18, size=128, noise=5.0)
    return _u16(blobs, scale=120.0, offset=400.0)


@pytest.fixture(autouse=True)
def _command(monkeypatch):
    monkeypatch.setattr(IJ, "logs", [])
    auto_threshold.install()


@pytest.mark.parametrize(
    "method,index,lower",
    [
        ("Default", 74, 9400),
        ("Otsu", 76, 9640),
        ("Moments", 89, 11200),
        ("Yen", 48, 6280),
        ("Triangle", 14, 2200),
        ("MinError", 0, 520),
        ("Intermodes", 126, 15640),  # Successful byte control for the native failure.
    ],
)
def test_spec_48_byte_dispatch(nuclei, method, index, lower):
    imp = ImagePlus("nuclei16", nuclei.copy())
    assert imp.display_range() == (400, 31000)
    hist = auto_threshold.compute_histogram(imp)
    assert len(hist) == 256
    assert auto_thresholder.get_threshold(method, hist) == index

    executer.run_with_options("Auto Threshold", f"method={method} white set_threshold", imp)
    assert (imp.min_threshold, imp.max_threshold) == (lower, 65535)
    np.testing.assert_array_equal(imp.plane(), nuclei)


def test_native_moments_wraps_integer_products_before_weighting(nuclei):
    # threshold.json core.native, with occupied bins 400..31000.
    hist = np.bincount(nuclei.ravel(), minlength=65536).tolist()
    assert auto_thresholder.get_threshold("Moments", hist) == 400


def test_intermodes_normalizes_failure_before_adding_crop_offset():
    # Three occupied bins bypass bilevel but cannot fit two interior peaks.
    occupied = [1, 2, 1]
    assert auto_thresholder.intermodes(occupied) == -1
    assert auto_thresholder.get_threshold("Intermodes", occupied) == 0
    hist = [0] * 65536
    hist[400:403] = occupied
    assert auto_thresholder.get_threshold("Intermodes", hist) == 400


def test_white_lower_bound_uses_display_range_instead_of_pixel_extrema():
    imp = ImagePlus("two levels", np.array([[1100, 1403]], dtype=np.uint16))
    imp.set_display_range(1000, 3550)
    # Bilevel returns 39 for bins 10 and 40. White starts at bin 40.
    executer.run_with_options("Auto Threshold", "method=Otsu white set_threshold", imp)
    assert (imp.min_threshold, imp.max_threshold) == (1000 + 40 * 10, 65535)


@pytest.mark.parametrize("method", ["MinError", "MinError(I)"])
@pytest.mark.parametrize("flag", ["set_threshold", "setthreshold"])
def test_min_error_macro_spellings_select_one_method_and_preserve_pixels(nuclei, method, flag):
    imp = ImagePlus("nuclei16", nuclei.copy())
    executer.run_with_options("Auto Threshold", f"method={method} white show {flag}", imp)
    assert [line for line in IJ.logs if " threshold:" in line] == ["MinError threshold: 0"]
    assert (imp.min_threshold, imp.max_threshold) == (520, 65535)
    np.testing.assert_array_equal(imp.plane(), nuclei)


def test_setthreshold_inside_a_value_does_not_enable_checkbox(nuclei):
    imp = ImagePlus("nuclei16", nuclei.copy())
    options = "method=Otsu white title=[a setthreshold example]"
    executer.run_with_options("Auto Threshold", options, imp)
    assert set(np.unique(imp.plane())) == {0, 255}
