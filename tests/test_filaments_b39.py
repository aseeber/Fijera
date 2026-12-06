"""Comprehensive tests for `pyfiji.ext.filaments` (B39-4)."""
from __future__ import annotations

import math
import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import filaments
from pyfiji.ext.filaments import (
    SkeletonBranch,
    SkeletonGraph,
    analyze_skeleton,
    frangi_vesselness,
    hessian_eigenvalues_2d,
    hessian_eigenvalues_3d,
    skeleton_to_results_table,
    skeletonize_2d,
    trace_filament,
    tubeness_filter,
)
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.results_table import ResultsTable


def test_display_free_import_and_execution_no_pyside6():
    """Importing and running pyfiji.ext.filaments must never import PySide6, scipy, or skimage."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "import numpy as np; "
        "from pyfiji.ext import filaments; "
        "img = np.zeros((24, 24), dtype=np.float64); "
        "img[12, 3:21] = 100.0; "
        "v = filaments.frangi_vesselness(img, sigmas=(1.0, 1.5)); "
        "t = filaments.tubeness_filter(img, sigma=1.5); "
        "sk = filaments.skeletonize_2d(img > 50.0); "
        "g = filaments.analyze_skeleton(sk); "
        "rt = filaments.skeleton_to_results_table(g); "
        "p, c = filaments.trace_filament(img, (12, 3), (12, 20)); "
        "assert v.shape == (24, 24) and t.shape == (24, 24) and g.n_branches == 1 and rt.size() == 1 and len(p) >= 10; "
        "bad = [m for m in sys.modules if m.startswith(('PySide6', 'scipy', 'skimage'))]; "
        "assert not bad, f'Unexpected forbidden imports: {bad}'"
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


def test_hessian_eigenvalues_2d_exact_quadratic_and_ridge():
    """2D Hessian eigenvalues match closed-form quadratic Hessians and detect bright ridges."""
    const = np.full((24, 24), 42.5, dtype=np.float64)
    l1_c, l2_c = hessian_eigenvalues_2d(const, sigma=1.5)
    assert l1_c.shape == const.shape
    assert np.allclose(l1_c, 0.0, atol=1e-12)
    assert np.allclose(l2_c, 0.0, atol=1e-12)

    # Quadratic surface f(y, x) = 0.5 * (a*y^2 + 2*b*y*x + c*x^2)
    sigma = 1.6
    a, b, c = 2.0, -1.25, 5.0
    yy, xx = np.mgrid[:41, :41].astype(np.float64)
    yc, xc = yy - 20.0, xx - 20.0
    quad = 0.5 * (a * yc * yc + 2.0 * b * yc * xc + c * xc * xc)

    l1, l2 = hessian_eigenvalues_2d(quad, sigma=sigma)
    assert np.all(np.abs(l1) <= np.abs(l2) + 1e-12)

    expected_h = (sigma * sigma) * np.array([[a, b], [b, c]], dtype=np.float64)
    eigs = np.linalg.eigvalsh(expected_h)
    eigs_sorted = eigs[np.argsort(np.abs(eigs))]
    # Interior away from boundary padding matches analytical eigenvalues
    assert float(l1[20, 20]) == pytest.approx(float(eigs_sorted[0]), rel=1e-4, abs=1e-6)
    assert float(l2[20, 20]) == pytest.approx(float(eigs_sorted[1]), rel=1e-4, abs=1e-6)

    # Bright Gaussian ridge along Y at x=20: l1 ~ 0, l2 < 0
    ridge = np.exp(-((xx - 20.0) ** 2) / (2.0 * 1.5 ** 2))
    rl1, rl2 = hessian_eigenvalues_2d(ridge, sigma=1.5)
    assert abs(float(rl1[20, 20])) < 1e-6
    assert float(rl2[20, 20]) < -0.1

    with pytest.raises(ValueError):
        hessian_eigenvalues_2d(np.zeros((8,)), sigma=1.5)
    with pytest.raises(ValueError):
        hessian_eigenvalues_2d(const, sigma=0.0)


def test_hessian_eigenvalues_3d_exact_and_eigensolver():
    """3D symmetric eigensolver and 3D Hessian eigenvalues match np.linalg.eigvalsh."""
    rng = np.random.default_rng(123)
    n_mat = 200
    mats = rng.normal(size=(n_mat, 3, 3))
    sym = 0.5 * (mats + np.swapaxes(mats, 1, 2))
    # Include diagonal and repeated-eigenvalue edge cases
    sym[0] = np.diag([3.0, -1.0, 2.0])
    sym[1] = np.diag([4.0, 4.0, 4.0])
    sym[2] = np.diag([-5.0, 0.0, 5.0])

    e1, e2, e3 = filaments._eigvals_3x3_sym(
        sym[:, 0, 0],
        sym[:, 1, 1],
        sym[:, 2, 2],
        sym[:, 0, 1],
        sym[:, 0, 2],
        sym[:, 1, 2],
    )
    computed = np.stack([e1, e2, e3], axis=1)
    assert np.all(np.abs(e1) <= np.abs(e2) + 1e-12)
    assert np.all(np.abs(e2) <= np.abs(e3) + 1e-12)

    ref = np.linalg.eigvalsh(sym)
    for idx in range(n_mat):
        r_sorted = ref[idx, np.argsort(np.abs(ref[idx]))]
        assert np.allclose(np.sort(computed[idx]), np.sort(r_sorted), atol=1e-10)

    # 3D quadratic volume
    sigma = 1.4
    zz, yy, xx = np.mgrid[:25, :25, :25].astype(np.float64)
    zc, yc, xc = zz - 12.0, yy - 12.0, xx - 12.0
    h_true = np.array(
        [[1.5, 0.4, -0.3], [0.4, -2.5, 0.7], [-0.3, 0.7, 3.2]],
        dtype=np.float64,
    )
    quad3 = 0.5 * (
        h_true[0, 0] * zc * zc
        + h_true[1, 1] * yc * yc
        + h_true[2, 2] * xc * xc
        + 2.0 * h_true[0, 1] * zc * yc
        + 2.0 * h_true[0, 2] * zc * xc
        + 2.0 * h_true[1, 2] * yc * xc
    )
    l1, l2, l3 = hessian_eigenvalues_3d(quad3, sigma=sigma)
    assert np.all(np.abs(l1) <= np.abs(l2) + 1e-12)
    assert np.all(np.abs(l2) <= np.abs(l3) + 1e-12)

    eigs3 = np.linalg.eigvalsh((sigma * sigma) * h_true)
    eigs3 = eigs3[np.argsort(np.abs(eigs3))]
    assert float(l1[12, 12, 12]) == pytest.approx(float(eigs3[0]), rel=1e-3, abs=1e-4)
    assert float(l2[12, 12, 12]) == pytest.approx(float(eigs3[1]), rel=1e-3, abs=1e-4)
    assert float(l3[12, 12, 12]) == pytest.approx(float(eigs3[2]), rel=1e-3, abs=1e-4)

    # 3D bright tube along Z: l1 ~ 0, l2 < 0, l3 < 0
    tube = np.exp(-((yy - 12.0) ** 2 + (xx - 12.0) ** 2) / (2.0 * 1.5 ** 2))
    tl1, tl2, tl3 = hessian_eigenvalues_3d(tube, sigma=1.5)
    assert abs(float(tl1[12, 12, 12])) < 1e-5
    assert float(tl2[12, 12, 12]) < -0.1
    assert float(tl3[12, 12, 12]) < -0.1

    with pytest.raises(ValueError):
        hessian_eigenvalues_3d(np.zeros((8, 8)), sigma=1.5)


def test_frangi_vesselness_2d_3d_selectivity_and_black_ridges():
    """Frangi enhances 2D/3D filaments over blobs, sheets, and background with scale selectivity."""
    yy, xx = np.mgrid[:64, :64].astype(np.float64)
    # Bright filament along y=20, x in [8..56] + bright circular blob at (46, 32)
    img = np.zeros((64, 64), dtype=np.float64)
    filament = np.exp(-((yy - 20.0) ** 2) / (2.0 * 1.5 ** 2))
    filament[:, :8] = 0.0
    filament[:, 56:] = 0.0
    blob = np.exp(-((yy - 46.0) ** 2 + (xx - 32.0) ** 2) / (2.0 * 1.5 ** 2))
    img = np.maximum(filament, blob)

    v = frangi_vesselness(img, sigmas=(1.0, 1.5, 2.5))
    assert v.shape == img.shape
    fil_val = float(v[20, 32])
    blob_val = float(v[46, 32])
    bg_val = float(v[5, 5])
    assert fil_val > 0.5
    assert fil_val > 5.0 * blob_val
    assert bg_val < 1e-4

    # Dark ridges (black_ridges=True) on inverted image matches bright-ridge response
    inv_img = 1.0 - img
    v_dark = frangi_vesselness(inv_img, sigmas=(1.0, 1.5, 2.5), black_ridges=True)
    assert np.allclose(v_dark, v, atol=1e-10)

    # Scale selectivity: thin vs thick filament
    thin = np.exp(-((yy - 16.0) ** 2) / (2.0 * 0.9 ** 2))
    thick = np.exp(-((yy - 48.0) ** 2) / (2.0 * 3.5 ** 2))
    dual = np.maximum(thin, thick)
    v_small = frangi_vesselness(dual, sigmas=(1.0,), gamma=0.1)
    v_large = frangi_vesselness(dual, sigmas=(3.5,), gamma=0.1)
    assert float(v_small[16, 32]) > float(v_small[48, 32])
    assert float(v_large[48, 32]) > float(v_large[16, 32])

    # 3D Frangi: bright tube along Z >> background, >> planar sheet, >> spherical blob
    zz3, yy3, xx3 = np.mgrid[:29, :29, :29].astype(np.float64)
    # Place tube, sheet, and sphere in separate volumes of equal amplitude
    tube3 = np.exp(-((yy3 - 14.0) ** 2 + (xx3 - 14.0) ** 2) / (2.0 * 1.5 ** 2))
    sheet3 = np.exp(-((xx3 - 14.0) ** 2) / (2.0 * 1.5 ** 2))
    sphere3 = np.exp(
        -((zz3 - 14.0) ** 2 + (yy3 - 14.0) ** 2 + (xx3 - 14.0) ** 2) / (2.0 * 1.5 ** 2)
    )
    vt = frangi_vesselness(tube3, sigmas=(1.5,), gamma=0.2)
    vs = frangi_vesselness(sheet3, sigmas=(1.5,), gamma=0.2)
    vb = frangi_vesselness(sphere3, sigmas=(1.5,), gamma=0.2)
    assert float(vt[14, 14, 14]) > 0.5
    assert float(vt[14, 14, 14]) > 100.0 * float(vs[14, 14, 14])
    assert float(vt[14, 14, 14]) > 5.0 * float(vb[14, 14, 14])
    assert float(vt[14, 2, 2]) < 1e-4


def test_tubeness_filter_2d_and_3d():
    """tubeness_filter enhances bright filaments over blobs/sheets in 2D and 3D."""
    yy, xx = np.mgrid[:48, :48].astype(np.float64)
    ridge = np.exp(-((yy - 16.0) ** 2) / (2.0 * 1.5 ** 2))
    blob = np.exp(-((yy - 36.0) ** 2 + (xx - 24.0) ** 2) / (2.0 * 1.5 ** 2))
    img = np.maximum(ridge, blob)

    t2 = tubeness_filter(img, sigma=1.5)
    assert t2.shape == img.shape
    assert float(t2[16, 24]) > 0.2
    assert float(t2[36, 24]) < 0.02 * float(t2[16, 24])
    assert float(t2[2, 2]) < 1e-4

    # 3D Tubeness matches sqrt(|l2 * l3|) where l2 < 0 and l3 < 0
    zz3, yy3, xx3 = np.mgrid[:25, :25, :25].astype(np.float64)
    tube3 = np.exp(-((yy3 - 12.0) ** 2 + (xx3 - 12.0) ** 2) / (2.0 * 1.5 ** 2))
    sheet3 = np.exp(-((xx3 - 12.0) ** 2) / (2.0 * 1.5 ** 2))

    t3_tube = tubeness_filter(tube3, sigma=1.5)
    t3_sheet = tubeness_filter(sheet3, sigma=1.5)
    _, l2, l3 = hessian_eigenvalues_3d(tube3, sigma=1.5)
    expected_center = math.sqrt(abs(float(l2[12, 12, 12] * l3[12, 12, 12])))
    assert float(t3_tube[12, 12, 12]) == pytest.approx(expected_center, rel=1e-12)
    assert float(t3_tube[12, 12, 12]) > 0.2
    assert float(t3_sheet[12, 12, 12]) < 1e-6
    assert float(t3_tube[12, 2, 2]) < 1e-4


def test_skeletonize_2d_bars_y_h_and_ring():
    """Zhang-Suen skeletonize_2d produces 1-pixel-thin 8-connected skeletons preserving topology."""
    assert not np.any(skeletonize_2d(np.zeros((16, 16), dtype=bool)))

    # 1. Thick horizontal bar
    bar = np.zeros((17, 31), dtype=bool)
    bar[6:11, 3:28] = True
    sk_bar = skeletonize_2d(bar)
    assert sk_bar.dtype == bool
    g_bar = analyze_skeleton(sk_bar)
    assert g_bar.n_trees == 1
    assert g_bar.n_branches == 1
    assert g_bar.n_endpoints == 2
    assert g_bar.n_junctions == 0
    assert g_bar.branches[0].tortuosity == pytest.approx(1.0)
    assert np.unique(np.where(sk_bar)[0]).tolist() == [8]

    # 2. Thick Y-junction
    yimg = np.zeros((31, 31), dtype=bool)
    yimg[15:29, 14:17] = True
    for i in range(12):
        yimg[15 - i - 1 : 15 - i + 1, 15 - i - 1 : 15 - i + 1] = True
        yimg[15 - i - 1 : 15 - i + 1, 15 + i : 15 + i + 2] = True
    sk_y = skeletonize_2d(yimg)
    g_y = analyze_skeleton(sk_y)
    assert g_y.n_trees == 1
    assert g_y.n_endpoints == 3
    assert g_y.n_junctions == 1
    assert g_y.n_branches == 3

    # 3. Thick H-network
    himg = np.zeros((31, 31), dtype=bool)
    himg[4:27, 6:9] = True
    himg[4:27, 22:25] = True
    himg[14:17, 6:25] = True
    sk_h = skeletonize_2d(himg)
    g_h = analyze_skeleton(sk_h)
    assert g_h.n_trees == 1
    assert g_h.n_endpoints == 4
    assert g_h.n_junctions == 2
    assert g_h.n_branches == 5

    # 4. Thick closed ring (pure loop)
    yy, xx = np.mgrid[:31, :31]
    r = np.hypot(yy - 15.0, xx - 15.0)
    ring = (r >= 6.5) & (r <= 10.5)
    sk_ring = skeletonize_2d(ring)
    g_ring = analyze_skeleton(sk_ring)
    assert g_ring.n_trees == 1
    assert g_ring.n_endpoints == 0
    assert g_ring.n_junctions == 0
    assert g_ring.n_branches == 1
    assert g_ring.branches[0].is_loop is True
    assert g_ring.branches[0].euclidean_length == 0.0
    assert g_ring.branches[0].geodesic_length > 40.0


def test_analyze_skeleton_geometry_tortuosity_and_results_table():
    """analyze_skeleton measures lengths, tortuosity, multi-trees, and populates ResultsTable."""
    # Empty skeleton
    g_empty = analyze_skeleton(np.zeros((12, 12), dtype=bool))
    assert isinstance(g_empty, SkeletonGraph)
    assert g_empty.n_branches == 0
    assert g_empty.n_trees == 0
    assert g_empty.total_length == 0.0
    assert skeleton_to_results_table(g_empty).size() == 0

    # Combine 3 trees in one image:
    #   Tree 1: straight horizontal segment of 10 steps (11 pixels) at y=3, x=2..12
    #   Tree 2: diagonal segment of 5 steps at (10+k, 2+k) for k=0..5
    #   Tree 3: semicircular arc centered at (25, 25), radius 10, upper half
    sk = np.zeros((42, 42), dtype=bool)
    sk[3, 2:13] = True
    for k in range(6):
        sk[10 + k, 2 + k] = True

    # Draw 1-pixel 8-connected semicircle from (25, 15) to (25, 35)
    prev_pt: tuple[int, int] | None = None
    for theta in np.linspace(math.pi, 0.0, 200):
        py = int(round(25.0 - 10.0 * math.sin(theta)))
        px = int(round(25.0 + 10.0 * math.cos(theta)))
        sk[py, px] = True
        if prev_pt is not None and abs(py - prev_pt[0]) > 1:
            sk[(py + prev_pt[0]) // 2, px] = True
        prev_pt = (py, px)
    sk_semi = skeletonize_2d(sk)

    px_size = 0.5
    graph = analyze_skeleton(sk_semi, pixel_size=px_size)
    assert graph.n_trees == 3
    assert graph.n_branches == 3
    assert graph.n_endpoints == 6
    assert graph.n_junctions == 0
    assert graph.total_length == pytest.approx(sum(b.geodesic_length for b in graph.branches))

    # Identify straight, diagonal, and curved branches
    straight_b = [b for b in graph.branches if b.start[0] == 3][0]
    diag_b = [b for b in graph.branches if b.start[0] == 10][0]
    semi_b = [b for b in graph.branches if b.start[0] >= 20][0]

    assert isinstance(straight_b, SkeletonBranch)
    assert straight_b.geodesic_length == pytest.approx(10.0 * px_size)
    assert straight_b.euclidean_length == pytest.approx(10.0 * px_size)
    assert straight_b.tortuosity == pytest.approx(1.0)

    assert diag_b.geodesic_length == pytest.approx(5.0 * math.sqrt(2.0) * px_size)
    assert diag_b.euclidean_length == pytest.approx(5.0 * math.sqrt(2.0) * px_size)
    assert diag_b.tortuosity == pytest.approx(1.0)

    assert semi_b.tortuosity > 1.3

    # Export to ResultsTable (both fresh and appending)
    rt = skeleton_to_results_table(graph)
    assert isinstance(rt, ResultsTable)
    assert rt.size() == 3
    assert rt.get_value("geodesic_length", 0) == pytest.approx(graph.branches[0].geodesic_length)
    assert rt.get_value("tortuosity", 2) == pytest.approx(graph.branches[2].tortuosity)
    assert rt.get_value("is_loop", 0) == 0.0

    rt2 = skeleton_to_results_table(graph, rt=rt)
    assert rt2 is rt
    assert rt.size() == 6


def test_trace_filament_semicircular_neurite():
    """trace_filament follows a bright semicircular neurite rather than cutting the dark chord."""
    h, w = 64, 64
    yy, xx = np.mgrid[:h, :w].astype(np.float64)
    cy, cx, radius = 40.0, 32.0, 20.0

    # Upper semicircular neurite from (40, 12) to (40, 52)
    r = np.hypot(yy - cy, xx - cx)
    arc_dist = np.abs(r - radius)
    img = np.where(yy <= cy + 0.5, 200.0 * np.exp(-(arc_dist ** 2) / (2.0 * 1.4 ** 2)), 0.0)
    # Add faint background noise while leaving the straight chord y=40 dark
    rng = np.random.default_rng(17)
    img = img + rng.uniform(0.0, 3.0, size=(h, w))

    start = (40, 12)
    end = (40, 52)
    path, total_cost = trace_filament(img, start, end, ridge_sigma=1.5, cost_power=2.0)

    assert path.ndim == 2 and path.shape[1] == 2
    assert np.issubdtype(path.dtype, np.integer)
    assert tuple(path[0].tolist()) == start
    assert tuple(path[-1].tolist()) == end
    assert total_cost > 0.0

    # Every step must be 8-connected
    diffs = np.abs(np.diff(path, axis=0))
    assert np.all(np.maximum(diffs[:, 0], diffs[:, 1]) == 1)

    # Path must track the upper semicircle (y reaches near cy - radius = 20) instead of chord y=40
    assert int(np.min(path[:, 0])) <= 22
    path_radii = np.hypot(path[:, 0] - cy, path[:, 1] - cx)
    assert float(np.mean(np.abs(path_radii - radius))) < 1.5
    assert float(np.mean(img[path[:, 0], path[:, 1]])) > 120.0

    # Degenerate start == end and bounds checks
    same_p, same_c = trace_filament(img, start, start)
    assert same_p.shape == (1, 2)
    assert same_c == 0.0
    with pytest.raises(ValueError):
        trace_filament(img, (-1, 0), end)
    with pytest.raises(ValueError):
        trace_filament(img, start, (h, w))


def test_image_plus_roundtrip_and_calibration_preservation():
    """frangi_vesselness, tubeness_filter, and trace_filament work on 2D/3D/RGB ImagePlus."""
    cal = Calibration()
    cal.pixel_width = 0.1
    cal.pixel_height = 0.1
    cal.pixel_depth = 0.25
    cal.set_unit("um")
    cal.set_z_unit("um")

    yy, xx = np.mgrid[:36, :36].astype(np.float64)
    fil2 = (500.0 * np.exp(-((yy - 18.0) ** 2) / (2.0 * 1.5 ** 2))).astype(np.uint16)

    imp2 = ImagePlus("fil2d", ArrayPlanes(fil2), image_type=GRAY16, calibration=cal)
    imp2.set_prop("Scope", "Confocal")
    imp2.set_property("Info", "Actin")

    f_imp = frangi_vesselness(imp2, sigmas=(1.5,))
    t_imp = tubeness_filter(imp2, sigma=1.5)
    for out_imp in (f_imp, t_imp):
        assert isinstance(out_imp, ImagePlus)
        assert out_imp.image_type == GRAY32
        assert out_imp.planes.shape == (1, 1, 1, 36, 36)
        assert out_imp.calibration.pixel_width == pytest.approx(0.1)
        assert out_imp.calibration.pixel_depth == pytest.approx(0.25)
        assert out_imp.calibration.unit == "µm"
        assert out_imp.calibration.z_unit == "µm"
        assert out_imp.get_prop("Scope") == "Confocal"
        assert out_imp.get_property("Info") == "Actin"
        out_plane = out_imp.planes.plane(0, 0, 0)
        assert float(out_plane[18, 18]) > 10.0 * float(out_plane[2, 2])

    # trace_filament on 2D ImagePlus
    traced, _ = trace_filament(imp2, (18, 3), (18, 32), ridge_sigma=1.5)
    assert tuple(traced[0].tolist()) == (18, 3)
    assert tuple(traced[-1].tolist()) == (18, 32)
    assert np.all(np.abs(traced[:, 0] - 18) <= 1)

    # 3D Z-stack ImagePlus
    zz3, yy3, xx3 = np.mgrid[:15, :25, :25].astype(np.float64)
    tube3 = (1000.0 * np.exp(-((yy3 - 12.0) ** 2 + (xx3 - 12.0) ** 2) / (2.0 * 1.4 ** 2))).astype(
        np.uint16
    )
    imp3 = ImagePlus("tube3d", ArrayPlanes(tube3), image_type=GRAY16, calibration=cal)
    f3 = frangi_vesselness(imp3, sigmas=(1.4,))
    t3 = tubeness_filter(imp3, sigma=1.4)
    for out3 in (f3, t3):
        assert isinstance(out3, ImagePlus)
        assert out3.image_type == GRAY32
        assert out3.planes.shape == (1, 15, 1, 25, 25)
        assert out3.calibration.pixel_depth == pytest.approx(0.25)
        assert out3.calibration.unit == "µm"
        vol = out3.planes.array[0, :, 0]
        assert float(vol[7, 12, 12]) > 10.0 * float(vol[7, 2, 2])

    # COLOR_RGB 2D ImagePlus
    rgb = np.zeros((32, 32, 3), dtype=np.uint8)
    rgb[:, :, 1] = np.clip(np.rint(220.0 * np.exp(-((yy[:32, :32] - 16.0) ** 2) / (2.0 * 1.4 ** 2))), 0, 255).astype(np.uint8)
    imp_rgb = api.from_numpy(rgb, title="rgb_fil", rgb=True, calibration=cal)
    f_rgb = frangi_vesselness(imp_rgb, sigmas=(1.4,))
    assert isinstance(f_rgb, ImagePlus)
    assert f_rgb.image_type == GRAY32
    assert f_rgb.calibration.unit == "µm"
    assert float(f_rgb.planes.plane(0, 0, 0)[16, 16]) > 0.5
