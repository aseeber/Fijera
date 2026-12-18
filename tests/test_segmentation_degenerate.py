"""Pure-offline, zero-Qt degenerate-input tests for ``pyfiji.ext.segmentation``."""

from __future__ import annotations

import math
import subprocess
import sys
import warnings

import numpy as np
import pytest

from pyfiji.ext.segmentation import (
    clark_evans_index,
    expand_labels,
    glcm_features,
    measure_nuc_cyto_ratio,
    nearest_neighbor_distances,
    nuc_cyto_to_results_table,
    ripley_k,
    segment_cytoplasm,
    segment_nuclei,
)

_GLCM_DEFAULT = {
    "contrast": 0.0,
    "dissimilarity": 0.0,
    "homogeneity": 1.0,
    "asm": 1.0,
    "energy": 1.0,
    "correlation": 1.0,
    "entropy": 0.0,
}


@pytest.fixture(autouse=True)
def _no_runtime_warnings():
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        yield


def _blobs() -> np.ndarray:
    img = np.zeros((16, 16), dtype=np.float64)
    img[2:7, 2:7] = 10.0
    img[9:14, 9:14] = 10.0
    return img


# --------------------------------------------------------------------------- segment_nuclei


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_distance": -1},
        {"min_distance": float("nan")},
        {"sigma": -0.5},
        {"sigma": float("inf")},
        {"min_area": -1},
        {"min_area": 10, "max_area": 5},
    ],
)
def test_segment_nuclei_validation(kwargs):
    with pytest.raises(ValueError):
        segment_nuclei(_blobs(), **kwargs)


def test_segment_nuclei_non_2d_raises():
    with pytest.raises(ValueError):
        segment_nuclei(np.zeros(5))


@pytest.mark.parametrize("shape", [(0, 5), (5, 0), (0, 0)])
def test_segment_nuclei_empty(shape):
    out = segment_nuclei(np.zeros(shape))
    assert out.shape == shape
    assert out.dtype == np.int32


@pytest.mark.parametrize(
    "img",
    [
        np.zeros((1, 1)),
        np.full((6, 6), 7.0),
        np.full((6, 6), np.nan),
    ],
)
def test_segment_nuclei_trivial_images_all_zero(img):
    out = segment_nuclei(img, sigma=0.0)
    assert out.shape == img.shape
    assert not out.any()


def test_segment_nuclei_two_blobs():
    out = segment_nuclei(_blobs(), sigma=0.0, min_distance=2, min_area=4)
    assert set(np.unique(out).tolist()) == {0, 1, 2}


def test_segment_nuclei_area_filters():
    out = segment_nuclei(_blobs(), sigma=0.0, min_distance=2, min_area=1000)
    assert not out.any()
    out = segment_nuclei(_blobs(), sigma=0.0, min_distance=2, min_area=1, max_area=3)
    assert not out.any()


def test_segment_nuclei_all_foreground_area_gate():
    img = np.full((4, 4), 5.0)
    assert segment_nuclei(img, sigma=0.0, threshold=1.0, min_area=1).tolist() == [[1] * 4] * 4
    assert not segment_nuclei(img, sigma=0.0, threshold=1.0, min_area=100).any()
    assert not segment_nuclei(img, sigma=0.0, threshold=1.0, min_area=1, max_area=3).any()


# --------------------------------------------------------------------------- expand_labels


@pytest.mark.parametrize("dist", [-1.0, float("nan")])
def test_expand_labels_bad_distance(dist):
    with pytest.raises(ValueError):
        expand_labels(np.ones((3, 3), dtype=np.int32), distance=dist)


def test_expand_labels_shape_and_mask_errors():
    with pytest.raises(ValueError):
        expand_labels(np.zeros(4, dtype=np.int32))
    with pytest.raises(ValueError):
        expand_labels(np.ones((3, 3), dtype=np.int32), mask=np.ones((2, 2)))
    with pytest.raises(ValueError):
        expand_labels(-np.ones((3, 3), dtype=np.int32))


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_expand_labels_nonfinite_float_labels_no_cast_warning(bad):
    lbl = np.zeros((3, 3), dtype=np.float64)
    lbl[1, 1] = bad
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="finite"):
            expand_labels(lbl)


def test_expand_labels_empty_and_no_labels():
    assert expand_labels(np.zeros((0, 5), dtype=np.int32)).shape == (0, 5)
    assert expand_labels(np.zeros((5, 0), dtype=np.int32)).shape == (5, 0)
    assert not expand_labels(np.zeros((4, 4), dtype=np.int32)).any()


def test_expand_labels_distance_zero_is_copy():
    lbl = np.zeros((5, 5), dtype=np.int32)
    lbl[2, 2] = 3
    out = expand_labels(lbl, distance=0)
    assert np.array_equal(out, lbl)
    assert out is not lbl
    out[0, 0] = 9
    assert lbl[0, 0] == 0


def test_expand_labels_infinite_distance_fills_everything():
    lbl = np.zeros((5, 5), dtype=np.int32)
    lbl[0, 0] = 1
    lbl[4, 4] = 2
    out = expand_labels(lbl, distance=float("inf"))
    assert (out > 0).all()
    assert out[0, 1] == 1
    assert out[4, 3] == 2


def test_expand_labels_finite_distance_and_float_labels():
    lbl = np.zeros((5, 5), dtype=np.float64)
    lbl[2, 2] = 1.0
    out = expand_labels(lbl, distance=1.0)
    assert out[2, 1] == 1
    assert out[0, 0] == 0


def test_expand_labels_masked_paths():
    lbl = np.zeros((5, 5), dtype=np.int32)
    lbl[2, 2] = 1
    full = expand_labels(lbl, distance=1.0, mask=np.ones((5, 5)))
    assert full[2, 1] == 1
    closed = expand_labels(lbl, distance=3.0, mask=np.zeros((5, 5)))
    assert np.array_equal(closed, lbl)
    mask = np.zeros((5, 5), dtype=bool)
    mask[2, :] = True
    mask[2, 2] = False
    part = expand_labels(lbl, distance=float("inf"), mask=mask)
    assert part[2, 0] == 1 and part[1, 2] == 0
    assert expand_labels(lbl, distance=1.5, mask=mask)[2, 3] == 1


# --------------------------------------------------------------------------- segment_cytoplasm


def test_segment_cytoplasm_validation():
    nuc = np.ones((3, 3), dtype=np.int32)
    with pytest.raises(ValueError):
        segment_cytoplasm(nuc, max_radius=-1.0)
    with pytest.raises(ValueError):
        segment_cytoplasm(nuc, max_radius=float("nan"))
    with pytest.raises(ValueError):
        segment_cytoplasm(nuc, method="bogus")
    with pytest.raises(ValueError):
        segment_cytoplasm(nuc, np.zeros((2, 2)))


def test_segment_cytoplasm_empty_and_no_nuclei():
    cell, cyto = segment_cytoplasm(np.zeros((0, 5), dtype=np.int32))
    assert cell.shape == cyto.shape == (0, 5)
    cell, cyto = segment_cytoplasm(np.zeros((4, 4), dtype=np.int32))
    assert not cell.any() and not cyto.any()


def test_segment_cytoplasm_watershed_without_cyto_image_is_voronoi():
    nuc = np.zeros((7, 7), dtype=np.int32)
    nuc[1, 1] = 1
    nuc[5, 5] = 2
    cell_w, cyto_w = segment_cytoplasm(nuc, None, max_radius=10.0, method="watershed")
    cell_v, cyto_v = segment_cytoplasm(nuc, None, max_radius=10.0, method="voronoi")
    assert np.array_equal(cell_w, cell_v)
    assert np.array_equal(cyto_w, cyto_v)
    assert (cyto_w[nuc > 0] == 0).all()
    assert (cell_w > 0).all()


def test_segment_cytoplasm_watershed_with_cyto_image():
    nuc = np.zeros((7, 7), dtype=np.int32)
    nuc[3, 1] = 1
    nuc[3, 5] = 2
    cyto = np.full((7, 7), 5.0)
    cyto[0, 0] = 0.0
    cell, cyto_lbl = segment_cytoplasm(
        nuc, cyto, max_radius=10.0, threshold=1.0, method="watershed"
    )
    assert cell[3, 1] == 1 and cell[3, 5] == 2
    assert cell[0, 0] == 0
    assert (cyto_lbl[nuc > 0] == 0).all()
    # radius 0 and empty-domain shortcuts return the nuclei themselves
    cell0, _ = segment_cytoplasm(nuc, cyto, max_radius=0.0, threshold=1.0, method="watershed")
    assert np.array_equal(cell0, nuc)
    cell1, _ = segment_cytoplasm(nuc, cyto, threshold=100.0, method="watershed")
    assert np.array_equal(cell1, nuc)
    # voronoi with a cyto mask
    cell2, _ = segment_cytoplasm(nuc, cyto, threshold=1.0, method="voronoi")
    assert cell2[0, 0] == 0 and cell2[3, 3] > 0


def test_segment_cytoplasm_watershed_inf_pixels_no_warning():
    nuc = np.zeros((6, 6), dtype=np.int32)
    nuc[3, 3] = 1
    cyto = np.full((6, 6), 4.0)
    cyto[0, 0] = np.inf
    cyto[5, 5] = np.inf
    cyto[1, 2] = 0.0
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        cell, _ = segment_cytoplasm(nuc, cyto, threshold=1.0, method="watershed")
    assert cell[3, 3] == 1


def test_segment_cytoplasm_nonfinite_float_labels_no_warning():
    lbl = np.zeros((3, 3), dtype=np.float64)
    lbl[0, 0] = np.nan
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="finite"):
            segment_cytoplasm(lbl)


# --------------------------------------------------------------------------- measure_nuc_cyto_ratio


def test_measure_validation():
    sig = np.ones((3, 3))
    lbl = np.zeros((3, 3), dtype=np.int32)
    with pytest.raises(ValueError):
        measure_nuc_cyto_ratio(sig, np.zeros((2, 2), dtype=np.int32), lbl)
    with pytest.raises(ValueError):
        measure_nuc_cyto_ratio(sig, lbl, np.zeros((2, 2), dtype=np.int32))
    with pytest.raises(ValueError):
        measure_nuc_cyto_ratio(sig, lbl, lbl, background=float("nan"))
    bad = np.zeros((3, 3))
    bad[0, 0] = np.inf
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="finite"):
            measure_nuc_cyto_ratio(sig, bad, lbl)


def test_measure_empty_and_no_labels():
    z = np.zeros((0, 4), dtype=np.int32)
    assert measure_nuc_cyto_ratio(np.zeros((0, 4)), z, z) == []
    lbl = np.zeros((3, 3), dtype=np.int32)
    assert measure_nuc_cyto_ratio(np.ones((3, 3)), lbl, lbl) == []


def test_measure_ratio_special_cases():
    sig = np.array([[4.0, 4.0, 0.0, 0.0, -2.0, -2.0, 1.0, 0.0, 5.0]])
    nuc = np.array([[1, 1, 0, 0, 2, 2, 3, 0, 0]], dtype=np.int32)
    cyt = np.array([[0, 0, 1, 1, 0, 0, 0, 2, 4]], dtype=np.int32)
    rows = {int(r["label"]): r for r in measure_nuc_cyto_ratio(sig, nuc, cyt)}
    assert rows[1]["cyto_mean"] == 0.0
    assert rows[1]["nuc_cyto_ratio"] == math.inf  # cyto_mean == 0, nuc_mean > 0
    assert rows[2]["nuc_cyto_ratio"] == -math.inf  # cyto_mean == 0, nuc_mean < 0
    assert rows[3]["cyto_area"] == 0.0 and math.isnan(rows[3]["nuc_cyto_ratio"])
    assert rows[4]["nuc_area"] == 0.0 and math.isnan(rows[4]["nuc_cyto_ratio"])


def test_measure_zero_over_zero_and_normal_ratio():
    sig = np.array([[0.0, 0.0, 6.0, 3.0]])
    nuc = np.array([[1, 0, 2, 0]], dtype=np.int32)
    cyt = np.array([[0, 1, 0, 2]], dtype=np.int32)
    rows = {int(r["label"]): r for r in measure_nuc_cyto_ratio(sig, nuc, cyt)}
    assert rows[1]["nuc_cyto_ratio"] == 0.0
    assert rows[2]["nuc_cyto_ratio"] == 2.0
    assert rows[2]["nuc_intden"] == 6.0
    # background subtraction
    rows_bg = measure_nuc_cyto_ratio(sig, nuc, cyt, background=1.0)
    assert {int(r["label"]): r for r in rows_bg}[2]["nuc_mean"] == 5.0


# --------------------------------------------------------------------------- nuc_cyto_to_results_table


def test_results_table_empty_and_rows():
    rt = nuc_cyto_to_results_table([])
    assert rt.size() == 0
    assert rt.title == "Results"
    rows = [{"label": 1.0, "x": None}, {"label": 2.0, "x": 3.0}]
    rt2 = nuc_cyto_to_results_table(rows)
    assert rt2.size() == 2
    assert math.isnan(rt2.get_value("x", 0))
    assert rt2.get_value("label", 1) == 2.0
    rt3 = nuc_cyto_to_results_table([{"label": 5.0}], rt2)
    assert rt3 is rt2 and rt2.size() == 3


# --------------------------------------------------------------------------- glcm_features


def test_glcm_validation():
    img = np.arange(16.0).reshape(4, 4)
    with pytest.raises(ValueError):
        glcm_features(img, levels=1)
    with pytest.raises(ValueError):
        glcm_features(img, distances=[])
    with pytest.raises(ValueError):
        glcm_features(img, angles=[])
    with pytest.raises(ValueError):
        glcm_features(img, distances=[0])
    with pytest.raises(ValueError):
        glcm_features(img, mask=np.ones((2, 2)))
    with pytest.raises(ValueError):
        glcm_features(np.zeros(4))


@pytest.mark.parametrize("bad", [np.nan, np.inf, -np.inf])
def test_glcm_nonfinite_angles_raise(bad):
    with pytest.raises(ValueError):
        glcm_features(np.arange(16.0).reshape(4, 4), angles=[bad])


def test_glcm_accepts_numpy_array_distances_and_angles():
    img = np.arange(36.0).reshape(6, 6)
    out = glcm_features(img, distances=np.array([1, 2]), angles=np.array([0, 90]))
    ref = glcm_features(img, distances=[1, 2], angles=[0, 90])
    assert set(out) == set(_GLCM_DEFAULT)
    assert out == pytest.approx(ref)


@pytest.mark.parametrize(
    "img",
    [
        np.zeros((0, 5)),
        np.zeros((5, 0)),
        np.full((4, 4), np.nan),
        np.full((4, 4), np.inf),
    ],
)
def test_glcm_defaults_on_degenerate_images(img):
    assert glcm_features(img) == _GLCM_DEFAULT


def test_glcm_all_masked_and_out_of_range_offsets_default():
    img = np.arange(16.0).reshape(4, 4)
    assert glcm_features(img, mask=np.zeros((4, 4))) == _GLCM_DEFAULT
    assert glcm_features(img, distances=[10]) == _GLCM_DEFAULT
    assert glcm_features(np.arange(4.0).reshape(1, 4), angles=[90.0]) == _GLCM_DEFAULT
    # mask with no valid pairs at the chosen offset
    sparse = np.zeros((4, 4), dtype=bool)
    sparse[0, 0] = sparse[3, 3] = True
    assert glcm_features(img, angles=[0.0], mask=sparse) == _GLCM_DEFAULT


def test_glcm_constant_and_symmetry_flag():
    const = glcm_features(np.full((4, 4), 3.0))
    assert const["contrast"] == 0.0 and const["asm"] == 1.0
    img = np.arange(16.0).reshape(4, 4)
    sym = glcm_features(img, angles=[0.0], symmetric=True)
    asym = glcm_features(img, angles=[0.0], symmetric=False)
    assert sym["contrast"] > 0.0 and asym["contrast"] > 0.0
    masked = glcm_features(img, mask=np.ones((4, 4)), angles=[0.0])
    assert masked == pytest.approx(glcm_features(img, angles=[0.0]))


def test_glcm_huge_range_no_warning():
    img = np.array([[-1e300, 1e300, -1e300], [1e300, -1e300, 1e300], [0.0, 1e300, -1e300]])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out = glcm_features(img, levels=4)
    assert all(math.isfinite(v) for v in out.values())


def test_glcm_partial_nonfinite_pixels_ignored():
    img = np.arange(16.0).reshape(4, 4)
    img[0, 0] = np.nan
    img[3, 3] = np.inf
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out = glcm_features(img)
    assert all(math.isfinite(v) for v in out.values())


# --------------------------------------------------------------------------- spatial statistics


@pytest.mark.parametrize("bad", [np.zeros(0), np.zeros(4), np.zeros((3, 3)), np.zeros((2, 2, 2))])
def test_points_bad_shape_raises(bad):
    with pytest.raises(ValueError):
        nearest_neighbor_distances(bad)
    with pytest.raises(ValueError):
        ripley_k(bad, [1.0], bounds=(0, 10, 0, 10))
    with pytest.raises(ValueError):
        clark_evans_index(bad, bounds=(0, 10, 0, 10))


def test_nearest_neighbor_trivial_sizes():
    empty = nearest_neighbor_distances(np.zeros((0, 2)))
    assert empty.shape == (0,) and empty.dtype == np.float64
    one = nearest_neighbor_distances(np.array([[1.0, 2.0]]))
    assert one.tolist() == [math.inf]
    two = nearest_neighbor_distances(np.array([[0.0, 0.0], [3.0, 4.0]]))
    assert two.tolist() == [5.0, 5.0]
    dup = nearest_neighbor_distances(np.array([[1.0, 1.0], [1.0, 1.0]]))
    assert dup.tolist() == [0.0, 0.0]


def test_nearest_neighbor_inf_coordinates_no_warning():
    pts = np.array([[0.0, 0.0], [np.inf, 0.0], [1.0, 1.0], [-np.inf, np.inf]])
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        out = nearest_neighbor_distances(pts)
    assert out.shape == (4,)
    assert out[0] == pytest.approx(math.sqrt(2.0))
    assert out[2] == pytest.approx(math.sqrt(2.0))


@pytest.mark.parametrize(
    "bounds",
    [(0, 1, 0), (0, 0, 0, 1), (0, 1, 2, 2), (0, float("nan"), 0, 1), (0, float("inf"), 0, 1)],
)
def test_spatial_bad_bounds(bounds):
    pts = np.zeros((3, 2))
    with pytest.raises(ValueError):
        ripley_k(pts, [1.0], bounds=bounds)
    with pytest.raises(ValueError):
        clark_evans_index(pts, bounds=bounds)


def test_ripley_k_bad_radii():
    pts = np.zeros((3, 2))
    with pytest.raises(ValueError):
        ripley_k(pts, np.ones((2, 2)), bounds=(0, 1, 0, 1))
    with pytest.raises(ValueError):
        ripley_k(pts, [-1.0], bounds=(0, 1, 0, 1))
    with pytest.raises(ValueError):
        ripley_k(pts, [float("inf")], bounds=(0, 1, 0, 1))


def test_ripley_k_degenerate_sets():
    b = (0.0, 10.0, 0.0, 10.0)
    k, lr = ripley_k(np.zeros((0, 2)), [], bounds=b)
    assert k.shape == lr.shape == (0,)
    k, lr = ripley_k(np.zeros((5, 2)), [], bounds=b)
    assert k.shape == (0,)
    for pts in (np.zeros((0, 2)), np.array([[5.0, 5.0]]), np.array([[5.0, 5.0], [50.0, 50.0]])):
        k, lr = ripley_k(pts, [1.0, 2.0], bounds=b)
        assert k.tolist() == [0.0, 0.0]
        assert lr.tolist() == [-1.0, -2.0]


def test_ripley_k_zero_radius_and_empty_focal_set():
    pts = np.array([[1.0, 1.0], [2.0, 2.0], [9.0, 9.0]])
    k, lr = ripley_k(pts, [0.0, 6.0], bounds=(0.0, 10.0, 0.0, 10.0))
    assert k[0] == 0.0 and lr[0] == 0.0
    assert math.isnan(k[1]) and math.isnan(lr[1])


def test_ripley_k_values():
    pts = np.array([[4.0, 4.0], [5.0, 5.0], [6.0, 4.0], [5.0, 6.0]])
    k, lr = ripley_k(pts, [0.5, 1.5, 2.0], bounds=(0.0, 10.0, 0.0, 10.0))
    assert k[0] == 0.0
    assert k[1] > 0.0 and np.isfinite(lr).all()
    assert k[2] >= k[1]


def test_clark_evans_cases():
    b = (0.0, 10.0, 0.0, 10.0)
    assert math.isnan(clark_evans_index(np.zeros((0, 2)), bounds=b))
    assert math.isnan(clark_evans_index(np.array([[1.0, 1.0]]), bounds=b))
    assert math.isnan(clark_evans_index(np.array([[1.0, 1.0], [50.0, 50.0]]), bounds=b))
    r = clark_evans_index(np.array([[1.0, 1.0], [1.0, 2.0], [2.0, 1.0]]), bounds=b)
    assert 0.0 < r < 1.0


# --------------------------------------------------------------------------- zero-Qt


def test_segmentation_import_is_zero_qt():
    code = (
        "import sys, numpy as np\n"
        "from pyfiji.ext import segmentation as s\n"
        "assert not s.segment_nuclei(np.zeros((0, 5))).any()\n"
        "assert s.nearest_neighbor_distances(np.zeros((1, 2))).tolist() == [float('inf')]\n"
        "assert s.glcm_features(np.zeros((0, 3)))['entropy'] == 0.0\n"
        "for m in ('PySide6', 'shiboken6', 'pyfiji.ui'):\n"
        "    assert m not in sys.modules, m\n"
        "print('ok')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok"
