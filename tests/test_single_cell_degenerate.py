"""Pure-offline, zero-Qt degenerate-input & analytical suite for ``pyfiji.ext.single_cell``."""
from __future__ import annotations

import math
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import single_cell
from pyfiji.ij1.image_plus import ImagePlus

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


# ---------------------------------------------------------------- zero-Qt
def test_zero_qt_subprocess():
    code = (
        "import sys\n"
        "import numpy as np\n"
        "from pyfiji.ext import single_cell\n"
        "lbl = np.array([[0, 1], [1, 0]], dtype=np.int32)\n"
        "assert single_cell.relate_objects(lbl, lbl)['child_to_parent'] == {1: 1}\n"
        "assert len(single_cell.measure_objects(np.ones((2, 2)), lbl)) == 1\n"
        "bad = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.') "
        "or m == 'shiboken6' or m.startswith('shiboken6.') "
        "or m == 'pyfiji.ui' or m.startswith('pyfiji.ui.')]\n"
        "assert not bad, bad\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# --------------------------------------------------------------- validation
@pytest.mark.parametrize("bad", [-0.1, 1.1, True, False, float("nan"), float("inf")])
def test_relate_objects_bad_min_overlap(bad):
    lbl = np.ones((2, 2), dtype=np.int32)
    with pytest.raises(ValueError):
        single_cell.relate_objects(lbl, lbl, min_overlap=bad)


@pytest.mark.parametrize("bad_lbl", [np.zeros(4, dtype=np.int32), np.zeros((2, 2, 2, 2), dtype=np.int32)])
def test_bad_label_ndim_rejected(bad_lbl):
    with pytest.raises(ValueError, match="2-D or 3-D"):
        single_cell.relate_objects(bad_lbl, bad_lbl)
    with pytest.raises(ValueError, match="2-D or 3-D"):
        single_cell.assign_spots_to_cells([], bad_lbl)
    with pytest.raises(ValueError, match="2-D or 3-D"):
        single_cell.object_colocalize(bad_lbl, bad_lbl)
    with pytest.raises(ValueError, match="2-D or 3-D"):
        single_cell.measure_objects(bad_lbl, bad_lbl)


@pytest.mark.parametrize(
    "bad_lbl",
    [
        np.array([[-1, 0], [0, 1]], dtype=np.int32),
        np.array([[np.nan, 0.0], [0.0, 1.0]], dtype=np.float64),
        np.array([[np.inf, 0.0], [0.0, 1.0]], dtype=np.float64),
    ],
)
def test_negative_or_nonfinite_labels_rejected(bad_lbl):
    with pytest.raises(ValueError):
        single_cell.relate_objects(bad_lbl, bad_lbl)
    with pytest.raises(ValueError):
        single_cell.measure_objects(np.ones((2, 2)), bad_lbl)


def test_assign_spots_validation():
    cells = np.ones((4, 4), dtype=np.int32)
    for bad_d in (-1.0, True, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            single_cell.assign_spots_to_cells([(1.0, 1.0)], cells, max_distance=bad_d)
    with pytest.raises(ValueError):
        single_cell.assign_spots_to_cells("12", cells)
    with pytest.raises(ValueError):
        single_cell.assign_spots_to_cells(np.array([[np.nan, 1.0]]), cells)
    with pytest.raises(ValueError):
        single_cell.assign_spots_to_cells([(float("inf"), 1.0)], cells)
    with pytest.raises(ValueError):
        single_cell.assign_spots_to_cells(np.ones((2, 4)), cells)
    with pytest.raises(TypeError):
        single_cell.assign_spots_to_cells([object()], cells)
    with pytest.raises(ValueError, match="does not match"):
        single_cell.assign_spots_to_cells([], cells, nuclei_labels=np.ones((3, 3), dtype=np.int32))


def test_colocalize_and_object_colocalize_validation():
    lbl = np.ones((3, 3), dtype=np.int32)
    img = np.ones((3, 3), dtype=np.float64)
    for bad in (True, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            single_cell.colocalize_by_label(img, img, lbl, threshold1=bad)
        with pytest.raises(ValueError):
            single_cell.colocalize_by_label(img, img, lbl, threshold2=bad)
    with pytest.raises(ValueError, match="does not match"):
        single_cell.colocalize_by_label(np.ones((2, 2)), img, lbl)

    for bad_d in (-1.0, True, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            single_cell.object_colocalize(lbl, lbl, max_distance=bad_d)
    for bad_p in (-1, True, 1.5):
        with pytest.raises(ValueError):
            single_cell.object_colocalize(lbl, lbl, n_permutations=bad_p)
    for bad_b in ((0.0, 3.0), (3.0, 0.0, 0.0, 3.0), (0.0, float("nan"), 0.0, 3.0)):
        with pytest.raises(ValueError):
            single_cell.object_colocalize(lbl, lbl, bounds=bad_b)


def test_ripley_k_cross_validation():
    pts = np.array([[5.0, 5.0]])
    b = (0.0, 10.0, 0.0, 10.0)
    for bad_r in ([-1.0], [float("nan")], [float("inf")], np.zeros((2, 2))):
        with pytest.raises(ValueError):
            single_cell.ripley_k_cross(pts, pts, bad_r, bounds=b)
    for bad_b in ((10.0, 0.0, 0.0, 10.0), (0.0, 0.0, 0.0, 10.0), (0.0, 10.0)):
        with pytest.raises(ValueError):
            single_cell.ripley_k_cross(pts, pts, [1.0], bounds=bad_b)
    with pytest.raises(ValueError):
        single_cell.ripley_k_cross(np.zeros((2, 3)), pts, [1.0], bounds=b)


def test_measure_objects_validation():
    lbl = np.ones((4, 4), dtype=np.int32)
    img = np.ones((4, 4), dtype=np.float64)
    with pytest.raises(ValueError, match="Cannot specify both"):
        single_cell.measure_objects(img, lbl, as_dataframe=True, as_anndata=True)
    with pytest.raises(ValueError, match="background_method"):
        single_cell.measure_objects(img, lbl, background_method="bogus")
    for bad in (-1, True, 1.5):
        with pytest.raises(ValueError):
            single_cell.measure_objects(img, lbl, radial_shells=bad)
    for bad in (0.0, -1.0, True, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            single_cell.measure_objects(img, lbl, background_radius=bad)
    with pytest.raises(ValueError):
        single_cell.measure_objects(img, lbl, channels=[])
    with pytest.raises(IndexError):
        single_cell.measure_objects(img, lbl, channels=[1])
    with pytest.raises(ValueError):
        single_cell.measure_objects(img, lbl, spacing=(1.0, 1.0, 1.0))
    with pytest.raises(ValueError):
        single_cell.measure_objects(img, lbl, spacing=(0.0, 1.0))


# -------------------------------------------- empty, 1x1, constant, nonfinite
@pytest.mark.parametrize("shape", [(0, 0), (0, 4), (4, 0), (0, 3, 4)])
def test_empty_arrays_across_all_functions(shape):
    lbl = np.zeros(shape, dtype=np.int32)
    img = np.zeros(shape, dtype=np.float64)

    rel = single_cell.relate_objects(lbl, lbl)
    assert rel["child_to_parent"] == {} and rel["rows"] == []
    assert single_cell.assign_spots_to_cells([], lbl) == []
    assert single_cell.colocalize_by_label(img, img, lbl) == []
    oc = single_cell.object_colocalize(lbl, lbl, n_permutations=5)
    assert oc["n_objects_a"] == 0 and oc["n_objects_b"] == 0 and oc["p_value"] == 1.0
    assert single_cell.measure_objects(img, lbl) == []


def test_all_zero_and_1x1_objects():
    z2 = np.zeros((4, 4), dtype=np.int32)
    img2 = np.ones((4, 4), dtype=np.float64)
    assert single_cell.assign_spots_to_cells([(1.0, 1.0)], z2, max_distance=5.0)[0]["compartment"] == "extracellular"
    assert single_cell.colocalize_by_label(img2, img2, z2) == []
    assert single_cell.measure_objects(img2, z2) == []

    # 1x1 single-pixel 2D object
    one2 = np.array([[3]], dtype=np.int32)
    v2 = np.array([[42.0]], dtype=np.float64)
    rel = single_cell.relate_objects(one2, one2)
    assert rel["child_to_parent"] == {3: 3}
    col = single_cell.colocalize_by_label(v2, v2, one2)
    assert len(col) == 1 and col[0]["n_pixels"] == 1 and col[0]["pearson_r"] == 0.0 and col[0]["li_icq"] == 0.0
    oc = single_cell.object_colocalize(one2, one2)
    assert oc["mean_iou"] == pytest.approx(1.0) and oc["mean_dice"] == pytest.approx(1.0)
    rows2 = single_cell.measure_objects(v2, one2, radial_shells=2, background_method="percentile")
    assert len(rows2) == 1 and rows2[0]["area_px"] == 1 and math.isfinite(rows2[0]["circularity"])

    # 1x1x1 single-voxel 3D object
    one3 = np.array([[[2]]], dtype=np.int32)
    v3 = np.array([[[9.0]]], dtype=np.float64)
    rows3 = single_cell.measure_objects(v3, one3, radial_shells=2)
    assert len(rows3) == 1 and rows3[0]["voxel_count"] == 1 and rows3[0]["surface_area"] == pytest.approx(6.0)


@pytest.mark.parametrize(
    ("c1_val", "c2_val"),
    [
        (float("nan"), 1.0),
        (float("inf"), 2.0),
        (float("-inf"), 2.0),
        (1e300, 1e300),
        (1e-308, 1e-308),
    ],
)
def test_nonfinite_subnormal_huge_intensities_no_warnings(c1_val, c2_val):
    lbl = np.array([[1, 1], [1, 2]], dtype=np.int32)
    ch1 = np.array([[c1_val, 2.0], [4.0, c1_val]], dtype=np.float64)
    ch2 = np.array([[c2_val, 3.0], [5.0, c2_val]], dtype=np.float64)

    rows = single_cell.colocalize_by_label(ch1, ch2, lbl)
    assert len(rows) == 2

    m_rows = single_cell.measure_objects(
        np.stack([ch1, ch2], axis=0),
        lbl,
        radial_shells=2,
        background_method="percentile",
    )
    assert len(m_rows) == 2
    assert (
        math.isnan(m_rows[1]["ch0_mean"])
        if math.isnan(c1_val) or math.isinf(c1_val)
        else (math.isfinite(m_rows[1]["ch0_mean"]) and math.isfinite(m_rows[1]["ch0_std"]))
    )


def test_ripley_k_cross_border_and_empty_radii():
    pts_a = np.array([[0.5, 0.5], [50.0, 50.0]])
    pts_b = np.array([[53.0, 54.0], [50.0, 51.0]])
    bounds = (0.0, 100.0, 0.0, 100.0)

    k_e, l_e = single_cell.ripley_k_cross(pts_a, pts_b, [], bounds=bounds)
    assert k_e.size == 0 and l_e.size == 0

    # r=0 -> K=0; r=60 -> n_inner=0 -> NaN without RuntimeWarning
    k, l_r = single_cell.ripley_k_cross(pts_a, pts_b, [0.0, 6.0, 60.0], bounds=bounds)
    assert k[0] == 0.0 and l_r[0] == 0.0
    assert math.isnan(k[2]) and math.isnan(l_r[2])
    # Analytical check at r=6.0: only (50,50) is >=6 from borders (n_inner=1), area=10000, both B pts within 6 -> count=2
    assert k[1] == pytest.approx(10000.0 * 2.0 / (1.0 * 2.0))
    assert l_r[1] == pytest.approx(math.sqrt(10000.0 / math.pi) - 6.0)


# ------------------------------------------------------ analytical invariants
@pytest.mark.parametrize("level", [0.1, 1e8 + 0.1])
def test_per_label_constant_channel_has_zero_pearson_and_icq(level: float) -> None:
    labels = np.ones((1, 3), dtype=int)
    constant = np.full((1, 3), level)
    ramp = np.array([[0.0, 1.0, 2.0]])
    for x, y in ((constant, constant), (constant, ramp), (ramp, constant)):
        row = single_cell.colocalize_by_label(x, y, labels)[0]
        assert row["pearson_r"] == 0.0
        assert row["li_icq"] == 0.0


@pytest.mark.parametrize("scale", [1e-150, 1e-120, 1e-90, 1.0, 1e90, 1e120, 1e150])
def test_per_label_pearson_and_icq_are_scale_invariant(scale: float) -> None:
    ramp = scale * np.array([[0.0, 1.0, 2.0]])
    row = single_cell.colocalize_by_label(ramp, ramp, np.ones_like(ramp, dtype=int))[0]
    assert row["pearson_r"] == pytest.approx(1.0)
    assert row["li_icq"] == pytest.approx(2 / 3 - 0.5)


@pytest.mark.parametrize("scale", [1e90, 1e150])
def test_per_label_correlations_with_mixed_scales(scale: float) -> None:
    labels = np.array([[1, 1, 1], [2, 2, 2], [3, 3, 3]])
    ramp = np.array([0.0, 1.0, 2.0])
    x = np.stack([ramp / scale, ramp * scale, np.full(3, 0.1)])
    y = np.stack([ramp / scale, ramp * scale, ramp])

    rows = single_cell.colocalize_by_label(x, y, labels)
    assert [row["pearson_r"] for row in rows] == pytest.approx([1.0, 1.0, 0.0])
    assert rows[2]["li_icq"] == 0.0


def test_analytical_colocalization_and_3d_cuboid_and_neighbors():
    lbl = np.zeros((10, 10), dtype=np.int32)
    lbl[1:5, 1:5] = 1
    lbl[1:5, 5:9] = 2  # touches object 1 along 4-pixel vertical seam

    x = np.arange(100, dtype=np.float64).reshape(10, 10) + 1.0
    y_pos = 2.5 * x + 7.0
    y_neg = 500.0 - 2.0 * x

    rows_pos = single_cell.colocalize_by_label(x, y_pos, lbl)
    assert rows_pos[0]["pearson_r"] == pytest.approx(1.0, abs=1e-12)
    assert rows_pos[0]["manders_m1"] == pytest.approx(1.0, abs=1e-12)
    assert rows_pos[0]["manders_m2"] == pytest.approx(1.0, abs=1e-12)
    assert rows_pos[0]["li_icq"] == pytest.approx(0.5, abs=1e-12)

    rows_neg = single_cell.colocalize_by_label(x, y_neg, lbl)
    assert rows_neg[0]["pearson_r"] == pytest.approx(-1.0, abs=1e-12)
    assert rows_neg[0]["li_icq"] == pytest.approx(-0.5, abs=1e-12)

    m = single_cell.measure_objects(x, lbl, measure_neighbors=True)
    assert m[0]["neighbors"] == [2] and m[1]["neighbors"] == [1]
    assert m[0]["touching_boundary_px"] == 4 and m[1]["touching_boundary_px"] == 4

    # 3D cuboid 2 x 3 x 4 with spacing (1, 1, 1): volume=24, surface_area=2*(6+8+12)=52
    lbl3 = np.zeros((6, 6, 6), dtype=np.int32)
    lbl3[1:3, 1:4, 1:5] = 1
    imp3 = ImagePlus.from_array("v3", np.ones((6, 6, 6), dtype=np.float32))
    r3 = single_cell.measure_objects(imp3, lbl3)
    assert r3[0]["volume"] == pytest.approx(24.0)
    assert r3[0]["surface_area"] == pytest.approx(52.0)


def test_per_label_icq_zero_deviation_midpoint_not_counted_positive() -> None:
    """Identical [0, 0.1, 0.2] ramps have analytical ICQ = 1/6, not 0.5."""
    ramp = np.array([[0.0, 0.1, 0.2]], dtype=np.float64)
    labels = np.ones((1, 3), dtype=np.int32)
    row = single_cell.colocalize_by_label(ramp, ramp, labels)[0]
    assert row["pearson_r"] == pytest.approx(1.0, abs=1e-12)
    assert row["li_icq"] == pytest.approx(1.0 / 6.0, abs=1e-12)
    # Offset by 1e9 must preserve exact ICQ too.
    row_off = single_cell.colocalize_by_label(ramp + 1e9, ramp + 1e9, labels)[0]
    assert row_off["li_icq"] == pytest.approx(1.0 / 6.0, abs=1e-12)
