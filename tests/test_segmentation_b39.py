"""Comprehensive tests for `pyfiji.ext.segmentation` (B39-5)."""
from __future__ import annotations

import math
import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import denoise
from pyfiji.ext.segmentation import (
    _squared_distance_tiles,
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
from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus
from pyfiji.ij1.results_table import ResultsTable


def _make_disk_image(
    shape: tuple[int, int],
    centers_radii_amps: list[tuple[float, float, float, float]],
    *,
    bg: float = 0.0,
) -> np.ndarray:
    """Create a smooth synthetic 2D fluorescence image with Gaussian-edged disks."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.full(shape, bg, dtype=np.float64)
    for cy, cx, r, amp in centers_radii_amps:
        d2 = (yy - cy) ** 2 + (xx - cx) ** 2
        # Flat bright core with steep 1-pixel smooth transition at radius r
        disk = 1.0 / (1.0 + np.exp((np.sqrt(d2) - r) * 2.5))
        img = np.maximum(img, bg + amp * disk)
    return img


def test_display_free_import_and_execution_no_pyside6():
    """Importing and running pyfiji.ext.segmentation must never import PySide6."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "import numpy as np; "
        "from pyfiji.ext import segmentation; "
        "img = np.zeros((32, 32), dtype=np.float32); "
        "img[10:22, 10:22] = 200.0; "
        "nuc = segmentation.segment_nuclei(img, min_distance=4, min_area=5); "
        "cell, cyto = segmentation.segment_cytoplasm(nuc, max_radius=3.0); "
        "rows = segmentation.measure_nuc_cyto_ratio(img, nuc, cyto); "
        "rt = segmentation.nuc_cyto_to_results_table(rows); "
        "feat = segmentation.glcm_features(img); "
        "assert nuc.max() == 1 and rt.get_counter() == 1 and feat['contrast'] >= 0.0; "
        "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_segment_nuclei_dumbbell_and_triple_cluster_and_filtering():
    """Touching dumbbell and triple-cluster nuclei separate into exact object counts."""
    # 1. Touching dumbbell: two radius-10 nuclei separated by 14 px (overlap = 6 px)
    dumbbell = _make_disk_image(
        (64, 80),
        [
            (32.0, 28.0, 10.0, 200.0),
            (32.0, 42.0, 10.0, 200.0),
        ],
        bg=10.0,
    )
    lbl_db = segment_nuclei(dumbbell, min_distance=6, sigma=1.0, min_area=20)
    assert lbl_db.dtype == np.int32
    assert lbl_db.shape == dumbbell.shape
    assert np.array_equal(np.unique(lbl_db), np.array([0, 1, 2], dtype=np.int32))
    # Centers belong to distinct labels and split near x=35 bisector
    assert lbl_db[32, 28] > 0
    assert lbl_db[32, 42] > 0
    assert lbl_db[32, 28] != lbl_db[32, 42]

    # 2. Triple-cluster of touching nuclei in a triangle (with central notch)
    triple = _make_disk_image(
        (80, 80),
        [
            (25.0, 40.0, 12.0, 220.0),
            (45.0, 28.0, 12.0, 220.0),
            (45.0, 52.0, 12.0, 220.0),
        ],
        bg=5.0,
    )
    lbl_tr = segment_nuclei(triple, min_distance=6, sigma=1.0, min_area=20)
    assert np.array_equal(np.unique(lbl_tr), np.array([0, 1, 2, 3], dtype=np.int32))
    c_labels = {int(lbl_tr[25, 40]), int(lbl_tr[45, 28]), int(lbl_tr[45, 52])}
    assert c_labels == {1, 2, 3}

    # Deterministic across repeated calls
    assert np.array_equal(lbl_tr, segment_nuclei(triple, min_distance=6, sigma=1.0, min_area=20))

    # 3. Area filtering removes small noise speck and giant blob
    mixed = _make_disk_image(
        (80, 100),
        [
            (15.0, 15.0, 2.0, 200.0),   # tiny speck (~13 px)
            (40.0, 40.0, 7.0, 200.0),   # valid nucleus (~154 px)
            (45.0, 75.0, 16.0, 200.0),  # large artifact (~804 px)
        ],
        bg=0.0,
    )
    lbl_filt = segment_nuclei(mixed, min_distance=5, sigma=0.5, min_area=40, max_area=300)
    assert np.array_equal(np.unique(lbl_filt), np.array([0, 1], dtype=np.int32))
    assert lbl_filt[40, 40] == 1
    assert lbl_filt[15, 15] == 0
    assert lbl_filt[45, 75] == 0

    # 4. Constant / empty input returns zeros
    const = np.full((32, 32), 42.0, dtype=np.float32)
    lbl_const = segment_nuclei(const)
    assert lbl_const.dtype == np.int32
    assert np.all(lbl_const == 0)


@pytest.mark.parametrize("smooth", [0.0, 1.0])
def test_variance_focus_retains_sharper_plane_at_large_scale(smooth):
    checker = (np.indices((9, 9)).sum(axis=0) % 2).astype(np.float64)
    stack = np.stack((0.5 * checker, checker))
    with np.errstate(over="raise", invalid="raise"):
        variance = denoise._compute_focus_map(1e154 * checker, "variance", 5)
    np.testing.assert_allclose(variance / 1e308, denoise._compute_focus_map(checker, "variance", 5))
    for scale in (1.0, 1e154):
        fused, heights = denoise.extended_depth_of_field(
            stack * scale, method="variance", smooth_height_sigma=smooth
        )
        np.testing.assert_array_equal(heights, 1.0)
        np.testing.assert_array_equal(fused, stack[1] * scale)


def test_expand_labels_bounded_radius_voronoi_invariance_and_mask():
    """expand_labels enforces exact Euclidean radius and Voronoi bisector invariance."""
    labels = np.zeros((41, 41), dtype=np.int32)
    p1 = (15, 12)
    p2 = (25, 28)
    labels[p1] = 1
    labels[p2] = 2

    # Zero distance preserves input exactly
    assert np.array_equal(expand_labels(labels, distance=0.0), labels)

    radius = 12.0
    expanded = expand_labels(labels, distance=radius)
    assert expanded.dtype == np.int32
    assert expanded[p1] == 1
    assert expanded[p2] == 2

    # Verify exact Euclidean Voronoi against brute-force geometry at every pixel
    yy, xx = np.mgrid[0:41, 0:41]
    d1_sq = (yy - p1[0]) ** 2 + (xx - p1[1]) ** 2
    d2_sq = (yy - p2[0]) ** 2 + (xx - p2[1]) ** 2
    min_d_sq = np.minimum(d1_sq, d2_sq)

    inside_radius = min_d_sq <= radius ** 2
    assert np.all(expanded[~inside_radius] == 0)
    assert np.all(expanded[inside_radius] > 0)

    strict_1 = inside_radius & (d1_sq < d2_sq)
    strict_2 = inside_radius & (d2_sq < d1_sq)
    assert np.all(expanded[strict_1] == 1)
    assert np.all(expanded[strict_2] == 2)

    # Masked expansion cannot cross background barrier
    bar_labels = np.zeros((25, 25), dtype=np.int32)
    bar_labels[12, 6] = 1
    bar_labels[12, 18] = 2
    mask = np.zeros((25, 25), dtype=bool)
    mask[8:17, 3:10] = True   # left island containing label 1
    mask[8:17, 15:22] = True  # right island containing label 2 (disconnected)
    masked_exp = expand_labels(bar_labels, distance=20.0, mask=mask)
    assert np.all(masked_exp[~mask] == 0)
    assert np.all(masked_exp[8:17, 3:10] == 1)
    assert np.all(masked_exp[8:17, 15:22] == 2)


def test_segment_cytoplasm_translocation_measurement_and_results_table():
    """Cytoplasm partitioning and N/C measurement separate nuclear vs cytoplasmic translocation."""
    shape = (80, 120)
    _yy, _xx = np.mgrid[0:80, 0:120]

    # Two cells: Cell 1 centered at (40, 30), Cell 2 centered at (40, 90)
    nuc_img = _make_disk_image(
        shape,
        [
            (40.0, 30.0, 6.0, 200.0),
            (40.0, 90.0, 6.0, 200.0),
        ],
        bg=0.0,
    )
    nuclei_labels = segment_nuclei(nuc_img, min_distance=10, sigma=1.0, min_area=20)
    assert np.array_equal(np.unique(nuclei_labels), np.array([0, 1, 2], dtype=np.int32))
    l1 = int(nuclei_labels[40, 30])
    l2 = int(nuclei_labels[40, 90])
    assert {l1, l2} == {1, 2}

    # Cytoplasmic marker image defines cell bodies of radius 16 around centers
    cyto_marker = _make_disk_image(
        shape,
        [
            (40.0, 30.0, 16.0, 120.0),
            (40.0, 90.0, 16.0, 120.0),
        ],
        bg=5.0,
    )

    cell_vor, cyto_vor = segment_cytoplasm(
        nuclei_labels, cyto_marker, max_radius=20.0, method="voronoi"
    )
    assert cell_vor.dtype == np.int32
    assert cyto_vor.dtype == np.int32
    # Cytoplasm strictly excludes nuclei and cell == nuclei | cyto
    assert np.all(cyto_vor[nuclei_labels > 0] == 0)
    assert np.array_equal(cell_vor, np.where(nuclei_labels > 0, nuclei_labels, cyto_vor))

    # Translocation signal image with constant background=10.0:
    #   Cell 1 (nuclear-enriched): nuc ~ 180, cyto ~ 20 -> N/C > 3
    #   Cell 2 (cytoplasmic-enriched): nuc ~ 20, cyto ~ 150 -> N/C < 0.4
    signal = np.full(shape, 10.0, dtype=np.float64)
    signal[nuclei_labels == l1] += 180.0
    signal[cyto_vor == l1] += 20.0
    signal[nuclei_labels == l2] += 20.0
    signal[cyto_vor == l2] += 150.0

    rows = measure_nuc_cyto_ratio(signal, nuclei_labels, cyto_vor, background=10.0)
    assert len(rows) == 2
    by_lbl = {int(r["label"]): r for r in rows}

    r1 = by_lbl[l1]
    r2 = by_lbl[l2]
    assert r1["nuc_mean"] == pytest.approx(180.0, abs=1e-6)
    assert r1["cyto_mean"] == pytest.approx(20.0, abs=1e-6)
    assert r1["nuc_cyto_ratio"] == pytest.approx(9.0, rel=1e-6)
    assert r1["nuc_cyto_ratio"] > 3.0
    assert r1["nuc_intden"] == pytest.approx(r1["nuc_area"] * r1["nuc_mean"])
    assert r1["cyto_intden"] == pytest.approx(r1["cyto_area"] * r1["cyto_mean"])

    assert r2["nuc_mean"] == pytest.approx(20.0, abs=1e-6)
    assert r2["cyto_mean"] == pytest.approx(150.0, abs=1e-6)
    assert r2["nuc_cyto_ratio"] == pytest.approx(20.0 / 150.0, rel=1e-6)
    assert r2["nuc_cyto_ratio"] < 0.4

    # Export to ImageJ ResultsTable
    rt = nuc_cyto_to_results_table(rows)
    assert isinstance(rt, ResultsTable)
    assert rt.get_counter() == 2
    assert rt.get_value("nuc_cyto_ratio", 0) == pytest.approx(by_lbl[1]["nuc_cyto_ratio"])
    assert rt.get_value("nuc_cyto_ratio", 1) == pytest.approx(by_lbl[2]["nuc_cyto_ratio"])

    # Watershed mode with asymmetric touching cells respects intensity boundary
    touch_nuc = np.zeros((40, 60), dtype=np.int32)
    touch_nuc[18:22, 12:16] = 1
    touch_nuc[18:22, 44:48] = 2
    touch_cyto = np.zeros((40, 60), dtype=np.float64)
    touch_cyto[8:32, 6:36] = 200.0   # wide Cell 1 (extends to x=36)
    touch_cyto[8:32, 36:54] = 80.0   # narrower Cell 2 (x >= 36), lower intensity
    cell_ws, cyto_ws = segment_cytoplasm(
        touch_nuc, touch_cyto, max_radius=30.0, threshold=20.0, method="watershed"
    )
    assert np.all(cyto_ws[touch_nuc > 0] == 0)
    # Interior of Cell 1 up to x=34 should stay label 1, and Cell 2 (x >= 38) label 2
    assert np.all(cell_ws[15:25, 10:34] == 1)
    assert np.all(cell_ws[15:25, 38:52] == 2)


def test_glcm_features_constant_checkerboard_and_directional_stripes():
    """glcm_features cleanly distinguishes constant, checkerboard, and directional textures."""
    # Constant image
    const = np.full((32, 32), 50.0, dtype=np.float64)
    f_const = glcm_features(const, levels=32)
    assert f_const["contrast"] == pytest.approx(0.0)
    assert f_const["dissimilarity"] == pytest.approx(0.0)
    assert f_const["homogeneity"] == pytest.approx(1.0)
    assert f_const["asm"] == pytest.approx(1.0)
    assert f_const["energy"] == pytest.approx(1.0)
    assert f_const["correlation"] == pytest.approx(1.0)
    assert f_const["entropy"] == pytest.approx(0.0)

    # Checkerboard image (alternating 0 and 255)
    yy, xx = np.mgrid[0:32, 0:32]
    checker = (((yy + xx) % 2) * 255).astype(np.uint8)
    f_check = glcm_features(checker, distances=(1,), angles=(0.0, 45.0, 90.0, 135.0), levels=32)
    f_check_hv = glcm_features(checker, distances=(1,), angles=(0.0, 90.0), levels=32)
    assert f_check_hv["contrast"] == pytest.approx(31.0 ** 2)
    assert f_check_hv["correlation"] == pytest.approx(-1.0)
    assert f_check["contrast"] > 400.0
    assert f_check["homogeneity"] < 0.6
    assert f_check["entropy"] > 0.5

    # Horizontal stripes: constant along 0 deg, maximal contrast along 90 deg
    h_stripes = ((yy % 2) * 255).astype(np.uint8)
    f_h0 = glcm_features(h_stripes, distances=(1,), angles=(0.0,), levels=32)
    f_h90 = glcm_features(h_stripes, distances=(1,), angles=(90.0,), levels=32)
    assert f_h0["contrast"] == pytest.approx(0.0)
    assert f_h0["homogeneity"] == pytest.approx(1.0)
    assert f_h0["correlation"] == pytest.approx(1.0)
    assert f_h90["contrast"] == pytest.approx(31.0 ** 2)
    assert f_h90["homogeneity"] < 0.01
    assert f_h90["correlation"] == pytest.approx(-1.0)

    # Vertical stripes flip the directional response
    v_stripes = ((xx % 2) * 255).astype(np.uint8)
    f_v0 = glcm_features(v_stripes, distances=(1,), angles=(0.0,), levels=32)
    f_v90 = glcm_features(v_stripes, distances=(1,), angles=(90.0,), levels=32)
    assert f_v90["contrast"] == pytest.approx(0.0)
    assert f_v0["contrast"] == pytest.approx(31.0 ** 2)

    # Masked region selects constant corner inside noisy/striped image
    corner_mask = np.zeros((32, 32), dtype=bool)
    corner_mask[:8, :8] = True
    mixed = h_stripes.copy()
    mixed[:8, :8] = 128
    f_masked = glcm_features(mixed, mask=corner_mask, levels=32)
    assert f_masked["contrast"] == pytest.approx(0.0)
    assert f_masked["homogeneity"] == pytest.approx(1.0)


def test_spatial_point_pattern_ripley_k_and_clark_evans():
    """Ripley's K/L and Clark-Evans index rank clustered < CSR < uniform lattice."""
    bounds = (0.0, 100.0, 0.0, 100.0)
    rng = np.random.default_rng(12345)

    # Nearest neighbor analytical check
    tri = np.array([[0.0, 0.0], [3.0, 4.0], [0.0, 10.0]])
    nn = nearest_neighbor_distances(tri)
    assert nn == pytest.approx(np.array([5.0, 5.0, math.sqrt(3.0**2 + 6.0**2)]))
    assert nearest_neighbor_distances(np.empty((0, 2))).size == 0
    assert np.isinf(nearest_neighbor_distances(np.array([[1.0, 2.0]]))[0])

    # 1. Clustered pattern: 5 tight clusters of 20 points each (100 points total)
    centers = np.array([[25.0, 25.0], [25.0, 75.0], [50.0, 50.0], [75.0, 25.0], [75.0, 75.0]])
    clustered = np.vstack([c + rng.normal(0.0, 1.2, size=(20, 2)) for c in centers])
    clustered = np.clip(clustered, 0.5, 99.5)

    # 2. Poisson CSR: 100 uniform random points
    csr = rng.uniform(0.0, 100.0, size=(100, 2))

    # 3. Uniform 10x10 lattice (spacing = 10.0, 100 points)
    gy, gx = np.meshgrid(np.linspace(5.0, 95.0, 10), np.linspace(5.0, 95.0, 10))
    uniform = np.column_stack([gy.ravel(), gx.ravel()])

    r_clustered = clark_evans_index(clustered, bounds=bounds)
    r_csr = clark_evans_index(csr, bounds=bounds)
    r_uniform = clark_evans_index(uniform, bounds=bounds)

    assert r_clustered < 0.7
    assert 0.8 < r_csr < 1.2
    assert r_uniform > 1.5
    assert r_clustered < r_csr < r_uniform

    radii = np.array([2.0, 4.0, 6.0, 8.0])
    _k_clust, l_clust = ripley_k(clustered, radii, bounds=bounds)
    _k_csr, l_csr = ripley_k(csr, radii, bounds=bounds)
    k_unif, l_unif = ripley_k(uniform, radii, bounds=bounds)

    # At r = 4.0, 6.0, 8.0 (< lattice spacing 10):
    #   clustered has L(r) - r > 0
    #   CSR has L(r) - r near 0 (|L - r| small)
    #   uniform lattice has K(r) = 0 -> L(r) - r = -r < 0
    assert np.all(l_clust > 0.0)
    assert np.all(k_unif == 0.0)
    assert np.allclose(l_unif, -radii)
    assert abs(float(l_csr[-1])) < 3.0
    assert l_clust[2] > l_csr[2] > l_unif[2]


def test_imageplus_inputs_supported_everywhere():
    """All image-taking APIs accept ImagePlus instances seamlessly."""
    nuc_arr = _make_disk_image(
        (64, 64),
        [(24.0, 24.0, 7.0, 200.0), (40.0, 40.0, 7.0, 200.0)],
        bg=0.0,
    ).astype(np.float32)
    cyto_arr = _make_disk_image(
        (64, 64),
        [(24.0, 24.0, 13.0, 100.0), (40.0, 40.0, 13.0, 100.0)],
        bg=0.0,
    ).astype(np.float32)
    sig_arr = (nuc_arr * 1.5 + cyto_arr * 0.3).astype(np.float32)

    nuc_imp = ImagePlus("nuclei", ArrayPlanes(nuc_arr))
    cyto_imp = ImagePlus("cyto", ArrayPlanes(cyto_arr))
    sig_imp = ImagePlus("signal", ArrayPlanes(sig_arr))

    nuc_lbl = segment_nuclei(nuc_imp, min_distance=6, min_area=20)
    assert np.array_equal(np.unique(nuc_lbl), np.array([0, 1, 2], dtype=np.int32))

    nuc_lbl_imp = ImagePlus("labels", ArrayPlanes(nuc_lbl.astype(np.float32)))
    exp = expand_labels(nuc_lbl_imp, distance=4.0)
    assert np.array_equal(exp, expand_labels(nuc_lbl, distance=4.0))

    _cell_lbl, cyto_lbl = segment_cytoplasm(nuc_lbl_imp, cyto_imp, max_radius=12.0)
    rows = measure_nuc_cyto_ratio(sig_imp, nuc_lbl, cyto_lbl)
    assert len(rows) == 2
    assert all(r["nuc_cyto_ratio"] > 1.0 for r in rows)

    glcm_arr = glcm_features(sig_arr, levels=16)
    glcm_imp = glcm_features(sig_imp, levels=16)
    assert glcm_arr == pytest.approx(glcm_imp)


def test_edge_cases_and_validation_errors():
    """Verify edge cases, multi-distance/asymmetric GLCM, table appending, and ValueErrors."""
    # Bent triple cluster (obtuse angle) also yields exact count 3
    bent = _make_disk_image(
        (80, 80),
        [
            (30.0, 22.0, 10.0, 220.0),
            (30.0, 38.0, 10.0, 220.0),
            (44.0, 44.0, 10.0, 220.0),
        ],
        bg=5.0,
    )
    lbl_bent = segment_nuclei(bent, min_distance=6, sigma=1.0, min_area=20)
    assert np.array_equal(np.unique(lbl_bent), np.array([0, 1, 2, 3], dtype=np.int32))

    # Explicit threshold + appending to existing ResultsTable + zero-cytoplasm cell
    nuc = np.zeros((16, 16), dtype=np.int32)
    nuc[4:8, 4:8] = 1
    cyto = np.zeros((16, 16), dtype=np.int32)  # no cytoplasm pixels
    sig = np.full((16, 16), 50.0, dtype=np.float64)
    rows_empty_cyto = measure_nuc_cyto_ratio(sig, nuc, cyto)
    assert len(rows_empty_cyto) == 1
    assert math.isnan(rows_empty_cyto[0]["nuc_cyto_ratio"])

    rt = ResultsTable()
    nuc_cyto_to_results_table(rows_empty_cyto, rt=rt)
    nuc_cyto_to_results_table(rows_empty_cyto, rt=rt)
    assert rt.get_counter() == 2

    # Multi-distance and asymmetric GLCM + empty mask
    yy, xx = np.mgrid[0:16, 0:16]
    grad_img = (yy + xx).astype(np.float64)
    f_multi = glcm_features(grad_img, distances=(1, 2), angles=(0.0, 90.0), levels=16, symmetric=False)
    assert all(math.isfinite(v) for v in f_multi.values())
    f_zero_mask = glcm_features(grad_img, mask=np.zeros((16, 16), dtype=bool))
    assert f_zero_mask["contrast"] == 0.0 and f_zero_mask["homogeneity"] == 1.0

    # Validation checks
    with pytest.raises(ValueError):
        segment_nuclei(np.zeros((2, 2, 2)))
    with pytest.raises(ValueError):
        expand_labels(nuc, distance=-1.0)
    with pytest.raises(ValueError):
        segment_cytoplasm(nuc, method="unknown")
    with pytest.raises(ValueError):
        nearest_neighbor_distances(np.zeros((3, 3)))
    with pytest.raises(ValueError):
        ripley_k(np.zeros((3, 2)), [1.0], bounds=(10.0, 5.0, 0.0, 10.0))
    assert math.isnan(clark_evans_index(np.array([[1.0, 1.0]]), bounds=(0.0, 10.0, 0.0, 10.0)))


# ---------------------------------------------------------------------------
# Bounded-memory spatial statistics
# ---------------------------------------------------------------------------


def _ref_d2(pts: np.ndarray) -> np.ndarray:
    """Dense reference squared distances by direct differences, self-pairs set to inf."""
    dy = pts[:, None, 0] - pts[None, :, 0]
    dx = pts[:, None, 1] - pts[None, :, 1]
    d2 = dy * dy + dx * dx
    np.fill_diagonal(d2, np.inf)
    return d2


def _ref_nn(pts: np.ndarray) -> np.ndarray:
    if len(pts) == 0:
        return np.empty(0)
    if len(pts) == 1:
        return np.array([np.inf])
    return np.sqrt(_ref_d2(pts).min(axis=1))


def _ref_ripley(pts, radii, bounds):
    y0, y1, x0, x1 = bounds
    keep = (pts[:, 0] >= y0) & (pts[:, 0] <= y1) & (pts[:, 1] >= x0) & (pts[:, 1] <= x1)
    p = pts[keep]
    n = len(p)
    r_arr = np.asarray(radii, dtype=np.float64)
    if n < 2:
        return np.zeros(len(r_arr))
    area = (y1 - y0) * (x1 - x0)
    edge = np.minimum.reduce([p[:, 0] - y0, y1 - p[:, 0], p[:, 1] - x0, x1 - p[:, 1]])
    d2 = _ref_d2(p)
    out = []
    for r in r_arr.tolist():
        if r == 0.0:
            out.append(0.0)
            continue
        focal = edge >= r
        n_inner = int(focal.sum())
        if n_inner == 0:
            out.append(math.nan)
            continue
        out.append(area * float(np.count_nonzero(d2[focal] <= r * r)) / ((n - 1) * n_inner))
    return np.array(out)


_BND = (0.0, 100.0, 0.0, 100.0)


@pytest.mark.parametrize("n", [0, 1, 2, 3, 513, 2048, 2049])
def test_tiled_nearest_neighbor_matches_direct_reference(n):
    rng = np.random.default_rng(n + 1)
    pts = rng.uniform(0.0, 100.0, size=(n, 2))
    got = nearest_neighbor_distances(pts)
    np.testing.assert_array_equal(got, _ref_nn(pts))


def test_tiled_nearest_neighbor_duplicates_report_exact_zero():
    big = np.array([[1.0e8 + 0.1, 1.0e8 + 0.3]] * 3 + [[5.0, 5.0], [5.0, 5.0]])
    got = nearest_neighbor_distances(big)
    assert got.tolist() == [0.0] * 5
    # Duplicates straddling a tile boundary (rows 0 and 600 of a 700-point set).
    pts = np.random.default_rng(3).uniform(0.0, 100.0, size=(700, 2))
    pts[600] = pts[0]
    got = nearest_neighbor_distances(pts)
    assert got[0] == 0.0 and got[600] == 0.0
    np.testing.assert_array_equal(got, _ref_nn(pts))


@pytest.mark.parametrize("n", [2, 3, 300, 2048, 2049])
def test_tiled_ripley_k_matches_direct_reference(n):
    rng = np.random.default_rng(100 + n)
    pts = rng.uniform(-10.0, 110.0, size=(n, 2))  # some points fall outside the window
    radii = [0.0, 25.0, 5.0, 60.0, 12.5]  # unsorted; r=0 and a NaN radius (60 > half window)
    k, l_minus_r = ripley_k(pts, radii, bounds=_BND)
    expected = _ref_ripley(pts, radii, _BND)
    np.testing.assert_array_equal(k, expected)
    assert k[0] == 0.0 and math.isnan(k[3])
    assert math.isnan(l_minus_r[3])


def test_tiled_ripley_k_degenerate_and_duplicates():
    outside = np.array([[500.0, 5.0], [10.0, 10.0]])
    for pts in (np.empty((0, 2)), np.array([[10.0, 10.0]]), outside):
        k, lr = ripley_k(pts, [0.0, 3.0], bounds=_BND)
        assert k.tolist() == [0.0, 0.0]
        np.testing.assert_array_equal(lr, -np.array([0.0, 3.0]))
    # Two coincident points count each other at every r > 0: K = area * 2 / (1 * 2).
    k, _ = ripley_k(np.array([[50.0, 50.0]] * 2), [0.0, 1.0, 5.0], bounds=_BND)
    assert k.tolist() == [0.0, 1.0e4, 1.0e4]
    k_e, l_e = ripley_k(np.ones((3, 2)), [], bounds=_BND)
    assert k_e.size == 0 and l_e.size == 0


def test_tiled_ripley_k_per_radius_focal_gating():
    """Border points are focal only for small radii; counts must not leak across radii."""
    pts = np.array(
        [[2.0, 50.0], [3.0, 50.0], [50.0, 50.0], [51.0, 50.0], [52.0, 50.0], [98.0, 50.0]]
    )
    radii = [10.0, 1.5, 4.0]
    k, _ = ripley_k(pts, radii, bounds=_BND)
    np.testing.assert_array_equal(k, _ref_ripley(pts, radii, _BND))
    # r=10: focal = the three centre points; pairs = 2 + 2 + 2 = 6 -> 1e4 * 6 / (5 * 3)
    assert k[0] == pytest.approx(1.0e4 * 6.0 / 15.0, rel=0, abs=1e-9)


@pytest.mark.parametrize("n", [1, 2, 50, 300, 1000, 4000])
def test_spatial_grid_matches_all_pairs_tiles(n):
    pts = np.random.default_rng(n).uniform(0.0, 100.0, (n, 2))
    radii = np.array([5.0, 2.0, 0.125, 2.0])
    best = np.full(n, np.inf)
    edges = np.minimum(pts, 100.0 - pts).min(axis=1)
    counts = np.zeros(len(radii), dtype=np.int64)
    for start, stop, _, d2 in _squared_distance_tiles(pts, np.arange(n)):
        best[start:stop] = np.minimum(best[start:stop], d2.min(axis=1))
        for j, r in enumerate(radii):
            counts[j] += np.count_nonzero(d2[edges[start:stop] >= r] <= r * r)
    np.testing.assert_array_equal(nearest_neighbor_distances(pts), np.sqrt(best))
    inner = np.count_nonzero(edges[:, None] >= radii, axis=0)
    expected = 10000.0 * counts / ((n - 1) * inner) if n > 1 else np.zeros(len(radii))
    k, lr = ripley_k(pts, radii, bounds=_BND)
    np.testing.assert_array_equal(k, expected)
    np.testing.assert_array_equal(lr, np.sqrt(expected / np.pi) - radii)


@pytest.mark.parametrize("kind", ["cluster", "duplicates", "horizontal", "vertical", "nonfinite"])
def test_spatial_grid_degenerate_clouds(kind):
    pts = np.random.default_rng(12).normal(50.0, 0.001, (701, 2))
    if kind == "cluster":
        pts[-1] = [98.0, 99.0]
    elif kind == "duplicates":
        pts[::3] = pts[1]
    elif kind == "nonfinite":
        pts[2, 0] = np.nan
        pts[3, 1] = np.inf
    else:
        pts[:, int(kind == "vertical")] = 50.0
    with np.errstate(invalid="ignore"):
        np.testing.assert_array_equal(nearest_neighbor_distances(pts), _ref_nn(pts))
    radii = [0.0, 0.0001, 0.002, 60.0]
    k, _ = ripley_k(pts, radii, bounds=_BND)
    np.testing.assert_array_equal(k, _ref_ripley(pts, radii, _BND))


@pytest.mark.parametrize("outlier", [False, True])
def test_spatial_grid_prunes_distant_pairs(monkeypatch, outlier):
    """Count evaluated pairs (including padding) without a timing threshold."""
    from pyfiji.ext import segmentation

    n = 2000
    pts = np.random.default_rng(42).uniform(49.99, 50.01, (n, 2))
    if outlier:
        pts[-1] = [99.0, 99.0]
    evaluated = 0
    original = segmentation._spatial_distance_tiles

    def counted(*args):
        nonlocal evaluated
        for rows, d2 in original(*args):
            evaluated += d2.size
            yield rows, d2

    monkeypatch.setattr(segmentation, "_spatial_distance_tiles", counted)
    nearest_neighbor_distances(pts)
    assert 0 < evaluated < n * n // 4
    evaluated = 0
    ripley_k(pts, [0.0005], bounds=_BND)
    assert 0 < evaluated < n * n // 4


@pytest.mark.parametrize("one_cell", [False, True])
def test_bounded_memory_tracemalloc_at_n8000(one_cell):
    import tracemalloc

    rng = np.random.default_rng(8000)
    pts = rng.uniform(0.0, 100.0, size=(8000, 2))
    if one_cell:
        pts = 49.0 + pts / 100.0
    limit = 16 * 1024 * 1024

    tracemalloc.start()
    try:
        nn = nearest_neighbor_distances(pts)
        _cur, peak_nn = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        k, _ = ripley_k(pts, [2.0, 5.0, 10.0, 20.0], bounds=_BND)
        _cur, peak_k = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak_nn < limit, peak_nn
    assert peak_k < limit, peak_k
    assert nn.shape == (8000,) and np.all(nn > 0.0)
    if one_cell:
        np.testing.assert_array_equal(k, np.full(4, 10000.0))
    else:
        assert np.all(np.isfinite(k)) and np.all(np.diff(k) > 0.0)


def test_spatial_grid_underflow_errstate_safe():
    s = 2.0 ** 500
    pts = np.array([[0.0, 0.0]] * 255 + [[2.0 ** -537, 0.5], [s, s]], dtype=np.float64)
    with np.errstate(under="raise"):
        nn = nearest_neighbor_distances(pts)
        k, lr = ripley_k(pts, [s / 32.0], bounds=(-s, 2.0 * s, -s, 2.0 * s))
    assert np.all(np.isfinite(nn))
    assert np.all(np.isfinite(k)) and np.all(np.isfinite(lr))
