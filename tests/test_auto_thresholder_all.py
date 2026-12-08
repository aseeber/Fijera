"""All seventeen `ij/process/AutoThresholder.java` algorithms against headless `jjs` (`ij-1.54p.jar`).

The reference table `ORACLE_TABLE` below was measured directly from ImageJ 1.54p's
`ij.process.AutoThresholder.getThreshold(Method, int[])` running under Fiji's bundled headless
JVM (`jjs -J-Djava.awt.headless=true -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar`) across fifteen
deterministic histograms covering bimodal (symmetric and asymmetric), unimodal (right- and
left-skewed), uniform flat, ascending and descending ramps, sparse 3-bin, sparse endpoint-heavy,
power-law heavy-tailed, trimodal, narrow-band bimodal, 2-bin bilevel, 1-bin constant, and
65,536-bin 16-bit cropped distributions (15 × 17 = 255 verified cells).
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from pyfiji.ij1 import auto_thresholder
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus


@pytest.fixture(autouse=True)
def _restore_threshold_method():
    from pyfiji.ij1 import threshold_adjuster

    saved_method = threshold_adjuster.method
    try:
        yield
    finally:
        threshold_adjuster.method = saved_method


def make_histograms() -> dict[str, list[int]]:
    """Build the fifteen deterministic reference histograms (8-bit and 16-bit)."""
    h: dict[str, list[int]] = {}

    # 1. Bimodal symmetric
    h["bimodal_symmetric"] = [
        int(round(1000 * math.exp(-0.5 * ((i - 60) / 15.0) ** 2)
                  + 1000 * math.exp(-0.5 * ((i - 190) / 15.0) ** 2)))
        for i in range(256)
    ]

    # 2. Bimodal asymmetric
    h["bimodal_asymmetric"] = [
        int(round(2000 * math.exp(-0.5 * ((i - 40) / 10.0) ** 2)
                  + 300 * math.exp(-0.5 * ((i - 180) / 20.0) ** 2)))
        for i in range(256)
    ]

    # 3. Unimodal skewed right (fluorescence-like)
    h["unimodal_skewed_right"] = [
        int(round(3000 * math.exp(-0.5 * ((i - 25) / 8.0) ** 2)
                  + 200 * math.exp(-(max(0, i - 25)) / 50.0)))
        for i in range(256)
    ]

    # 4. Unimodal skewed left (triggers Triangle inverted branch)
    h["unimodal_skewed_left"] = list(reversed(h["unimodal_skewed_right"]))

    # 5. Uniform flat
    h["uniform_flat"] = [100] * 256

    # 6. Ascending ramp
    h["ramp_ascending"] = [i + 1 for i in range(256)]

    # 7. Descending ramp
    h["ramp_descending"] = [256 - i for i in range(256)]

    # 8. Sparse three bins
    s3 = [0] * 256
    s3[20] = 500
    s3[120] = 100
    s3[220] = 300
    h["sparse_three_bins"] = s3

    # 9. Sparse with endpoints 0 and 255
    se = [0] * 256
    se[0] = 5000
    se[50] = 200
    se[150] = 400
    se[255] = 3000
    h["sparse_endpoints"] = se

    # 10. Heavy-tailed power law
    h["heavy_tailed"] = [int(10000 / ((i + 1) ** 1.5)) for i in range(256)]

    # 11. Trimodal (3 peaks -> Intermodes/Minimum smooth from 3 to 2 modes)
    h["trimodal"] = [
        int(round(800 * math.exp(-0.5 * ((i - 40) / 10.0) ** 2)
                  + 500 * math.exp(-0.5 * ((i - 128) / 12.0) ** 2)
                  + 900 * math.exp(-0.5 * ((i - 210) / 10.0) ** 2)))
        for i in range(256)
    ]

    # 12. Narrow band bimodal
    nb = [0] * 256
    for i in range(100, 116):
        nb[i] = int(round(400 * math.exp(-0.5 * ((i - 103) / 1.5) ** 2)
                          + 350 * math.exp(-0.5 * ((i - 112) / 1.5) ** 2)))
    h["narrow_band"] = nb

    # 13. Bilevel two bins
    b2 = [0] * 256
    b2[40] = 100
    b2[200] = 50
    h["bilevel_two_bins"] = b2

    # 14. Single nonzero bin (77)
    b1 = [0] * 256
    b1[77] = 500
    h["single_bin_77"] = b1

    # 15. 16-bit cropped bimodal (65536 bins, occupied 1150..1400)
    h16 = [0] * 65536
    for i in range(1150, 1401):
        h16[i] = int(round(1200 * math.exp(-0.5 * ((i - 1200) / 12.0) ** 2)
                           + 700 * math.exp(-0.5 * ((i - 1340) / 15.0) ** 2)))
    h["crop_16bit_bimodal"] = h16

    return h


HISTOGRAMS = make_histograms()

#: Exact `AutoThresholder.getThreshold(Method, int[])` outputs from ImageJ 1.54p (`ij-1.54p.jar`)
#: via headless `jjs`.
ORACLE_TABLE: dict[str, dict[str, int]] = {
    "bimodal_symmetric": {
        "Default": 125, "Huang": 118, "Intermodes": 125, "IsoData": 125, "IJ_IsoData": 125,
        "Li": 113, "MaxEntropy": 118, "Mean": 125, "MinError": 121, "Minimum": 112,
        "Moments": 132, "Otsu": 118, "Percentile": 118, "RenyiEntropy": 118, "Shanbhag": 118,
        "Triangle": 100, "Yen": 118,
    },
    "bimodal_asymmetric": {
        "Default": 110, "Huang": 80, "Intermodes": 110, "IsoData": 110, "IJ_IsoData": 110,
        "Li": 93, "MaxEntropy": 61, "Mean": 72, "MinError": 87, "Minimum": 82,
        "Moments": 133, "Otsu": 110, "Percentile": 43, "RenyiEntropy": 60, "Shanbhag": 169,
        "Triangle": 70, "Yen": 59,
    },
    "unimodal_skewed_right": {
        "Default": 70, "Huang": 55, "Intermodes": 0, "IsoData": 70, "IJ_IsoData": 70,
        "Li": 54, "MaxEntropy": 95, "Mean": 30, "MinError": 38, "Minimum": 0,
        "Moments": 69, "Otsu": 70, "Percentile": 25, "RenyiEntropy": 90, "Shanbhag": 212,
        "Triangle": 50, "Yen": 90,
    },
    "unimodal_skewed_left": {
        "Default": 183, "Huang": 199, "Intermodes": 0, "IsoData": 183, "IJ_IsoData": 183,
        "Li": 176, "MaxEntropy": 159, "Mean": 224, "MinError": 216, "Minimum": 0,
        "Moments": 186, "Otsu": 184, "Percentile": 229, "RenyiEntropy": 163, "Shanbhag": 42,
        "Triangle": 205, "Yen": 164,
    },
    "uniform_flat": {
        "Default": 127, "Huang": 128, "Intermodes": 0, "IsoData": 127, "IJ_IsoData": 127,
        "Li": 103, "MaxEntropy": 127, "Mean": 127, "MinError": 127, "Minimum": 0,
        "Moments": 128, "Otsu": 127, "Percentile": 127, "RenyiEntropy": 127, "Shanbhag": 127,
        "Triangle": 1, "Yen": 127,
    },
    "ramp_ascending": {
        "Default": 156, "Huang": 175, "Intermodes": 0, "IsoData": 156, "IJ_IsoData": 156,
        "Li": 144, "MaxEntropy": 130, "Mean": 170, "MinError": 246, "Minimum": 0,
        "Moments": 154, "Otsu": 157, "Percentile": 180, "RenyiEntropy": 130, "Shanbhag": 150,
        "Triangle": 254, "Yen": 132,
    },
    "ramp_descending": {
        "Default": 97, "Huang": 79, "Intermodes": 0, "IsoData": 96, "IJ_IsoData": 97,
        "Li": 75, "MaxEntropy": 124, "Mean": 85, "MinError": 8, "Minimum": 0,
        "Moments": 101, "Otsu": 97, "Percentile": 74, "RenyiEntropy": 123, "Shanbhag": 104,
        "Triangle": 1, "Yen": 122,
    },
    "sparse_three_bins": {
        "Default": 108, "Huang": 20, "Intermodes": 124, "IsoData": 108, "IJ_IsoData": 108,
        "Li": 77, "MaxEntropy": 20, "Mean": 97, "MinError": 97, "Minimum": 148,
        "Moments": 120, "Otsu": 20, "Percentile": 20, "RenyiEntropy": 20, "Shanbhag": 120,
        "Triangle": 22, "Yen": 20,
    },
    "sparse_endpoints": {
        "Default": 100, "Huang": 50, "Intermodes": 100, "IsoData": 122, "IJ_IsoData": 100,
        "Li": 50, "MaxEntropy": 0, "Mean": 97, "MinError": 56, "Minimum": 1,
        "Moments": 150, "Otsu": 50, "Percentile": 0, "RenyiEntropy": 20, "Shanbhag": 50,
        "Triangle": 2, "Yen": 0,
    },
    "heavy_tailed": {
        "Default": 69, "Huang": 14, "Intermodes": 0, "IsoData": 66, "IJ_IsoData": 69,
        "Li": 21, "MaxEntropy": 82, "Mean": 10, "MinError": 1, "Minimum": 0,
        "Moments": 72, "Otsu": 66, "Percentile": 1, "RenyiEntropy": 82, "Shanbhag": 249,
        "Triangle": 11, "Yen": 82,
    },
    "trimodal": {
        "Default": 111, "Huang": 111, "Intermodes": 125, "IsoData": 111, "IJ_IsoData": 111,
        "Li": 92, "MaxEntropy": 127, "Mean": 129, "MinError": 185, "Minimum": 94,
        "Moments": 127, "Otsu": 112, "Percentile": 130, "RenyiEntropy": 126, "Shanbhag": 127,
        "Triangle": 180, "Yen": 127,
    },
    "narrow_band": {
        "Default": 107, "Huang": 107, "Intermodes": 107, "IsoData": 107, "IJ_IsoData": 107,
        "Li": 107, "MaxEntropy": 106, "Mean": 107, "MinError": 107, "Minimum": 108,
        "Moments": 107, "Otsu": 107, "Percentile": 105, "RenyiEntropy": 105, "Shanbhag": 107,
        "Triangle": 108, "Yen": 105,
    },
    "bilevel_two_bins": {
        "Default": 199, "Huang": 199, "Intermodes": 199, "IsoData": 199, "IJ_IsoData": 199,
        "Li": 199, "MaxEntropy": 199, "Mean": 199, "MinError": 199, "Minimum": 199,
        "Moments": 199, "Otsu": 199, "Percentile": 199, "RenyiEntropy": 199, "Shanbhag": 199,
        "Triangle": 199, "Yen": 199,
    },
    "single_bin_77": {
        "Default": 76, "Huang": 76, "Intermodes": 76, "IsoData": 76, "IJ_IsoData": 76,
        "Li": 76, "MaxEntropy": 76, "Mean": 76, "MinError": 76, "Minimum": 76,
        "Moments": 76, "Otsu": 76, "Percentile": 76, "RenyiEntropy": 76, "Shanbhag": 76,
        "Triangle": 76, "Yen": 76,
    },
    "crop_16bit_bimodal": {
        "Default": 1270, "Huang": 1247, "Intermodes": 1270, "IsoData": 1270, "IJ_IsoData": 1270,
        "Li": 1254, "MaxEntropy": 1224, "Mean": 1259, "MinError": 1262, "Minimum": 1244,
        "Moments": 1300, "Otsu": 1247, "Percentile": 1213, "RenyiEntropy": 1227,
        "Shanbhag": 1316, "Triangle": 1234, "Yen": 1219,
    },
}


def test_built_methods_covers_all_seventeen():
    """All 17 `AutoThresholder.Method` names are built and present in `BUILT_METHODS`."""
    methods = auto_thresholder.get_methods()
    assert len(methods) == 17
    assert auto_thresholder.BUILT_METHODS == methods


@pytest.mark.parametrize("hist_name", list(ORACLE_TABLE.keys()))
@pytest.mark.parametrize("method", list(auto_thresholder.METHODS))
def test_every_method_matches_ij1_jjs_oracle(hist_name: str, method: str):
    """Every `(histogram, method)` pair matches ImageJ 1.54p's `AutoThresholder.getThreshold`."""
    hist = list(HISTOGRAMS[hist_name])
    expected = ORACLE_TABLE[hist_name][method]
    assert auto_thresholder.get_threshold(method, hist) == expected


def test_get_threshold_string_overload_strips_space_suffix():
    """`AutoThresholder.getThreshold(String, int[])` (`:90-97`) strips `" dark"` etc."""
    hist = list(HISTOGRAMS["bimodal_symmetric"])
    for m in auto_thresholder.METHODS:
        assert (
            auto_thresholder.get_threshold(f"{m} dark", hist)
            == ORACLE_TABLE["bimodal_symmetric"][m]
        )


def test_get_threshold_rejects_null_and_unknown_methods():
    """`:44-45` throws on a null histogram; `:95` throws on an unknown method name."""
    with pytest.raises(ValueError, match="Histogram is null"):
        auto_thresholder.get_threshold("Default", None)
    with pytest.raises(ValueError, match="Invalid method"):
        auto_thresholder.get_threshold("NotAMethod", [10] * 256)
    with pytest.raises(ValueError, match="Invalid method"):
        auto_thresholder.get_threshold("NotAMethod dark", [10] * 256)


def test_triangle_restores_in_place_reversed_histogram():
    """`Triangle` (`:1267-1284`, `:1313-1324`) reverses `data` in place when the right tail
    is longer than the left and reverses it back before returning."""
    right_skewed = list(HISTOGRAMS["unimodal_skewed_right"])
    snapshot = list(right_skewed)
    t_right = auto_thresholder.triangle(right_skewed)
    assert t_right == 50
    assert right_skewed == snapshot

    left_skewed = list(HISTOGRAMS["unimodal_skewed_left"])
    snapshot_left = list(left_skewed)
    t_left = auto_thresholder.triangle(left_skewed)
    assert t_left == 205
    assert left_skewed == snapshot_left


def test_non_converging_methods_log_and_return_minus_one():
    """`Intermodes`, `Minimum`, `IsoData`, and `MinErrorI` emit their `IJ.log` messages on
    non-convergence and return `-1` (which `get_threshold:83-84` maps to `0`)."""
    IJ.logs.clear()
    flat = [100] * 256
    assert auto_thresholder.intermodes(list(flat)) == -1
    assert any("Intermodes Threshold not found" in str(m) for m in IJ.logs)

    IJ.logs.clear()
    assert auto_thresholder.minimum(list(flat)) == -1
    assert any("Minimum Threshold not found" in str(m) for m in IJ.logs)

    IJ.logs.clear()
    only_last = [0] * 256
    only_last[255] = 100
    assert auto_thresholder.iso_data(only_last) == -1
    assert any("IsoData Threshold not found" in str(m) for m in IJ.logs)

    IJ.logs.clear()
    sparse = list(HISTOGRAMS["sparse_three_bins"])
    assert auto_thresholder.min_error_i(sparse) == 97
    assert any("MinError(I): NaN, not converging" in str(m) for m in IJ.logs)


def test_minimum_short_array_and_bimodal_test():
    """`Minimum` returns 0 when `data.length < 2` (`:748-749`); `bimodal_test` checks for
    strictly two local peaks."""
    assert auto_thresholder.minimum([42]) == 0
    assert not auto_thresholder.bimodal_test([1.0, 2.0, 1.0])
    assert auto_thresholder.bimodal_test([1.0, 5.0, 2.0, 6.0, 1.0])
    assert not auto_thresholder.bimodal_test([1.0, 5.0, 2.0, 6.0, 1.0, 7.0, 1.0])


@pytest.mark.parametrize("method", list(auto_thresholder.METHODS))
def test_ij_set_auto_threshold_runs_every_method_on_image_plus(method: str):
    """`IJ.set_auto_threshold(imp, f'{method} dark')` succeeds for all 17 methods."""
    rng = np.random.default_rng(42)
    bg = rng.normal(45, 10, size=(64, 64))
    fg = rng.normal(185, 15, size=(64, 64))
    mask = np.zeros((64, 64), dtype=bool)
    mask[16:48, 16:48] = True
    img = np.clip(np.where(mask, fg, bg), 0, 255).astype(np.uint8)
    imp = ImagePlus("bimodal.tif", img)
    IJ.set_auto_threshold(imp, f"{method} dark")
    assert imp.is_threshold()
    assert 0 < imp.min_threshold <= 255
    assert imp.max_threshold == 255.0
