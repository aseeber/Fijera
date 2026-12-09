"""Comprehensive tests for `pyfiji.ext.morphometry` (B41-3)."""
from __future__ import annotations

import math
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import morphometry
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ArrayPlanes, ImagePlus


def _make_calibrated_imp(
    arr: np.ndarray,
    *,
    dx: float = 1.0,
    dy: float = 1.0,
    dz: float = 1.0,
    title: str = "CalMask",
) -> ImagePlus:
    """Wrap a 2D or 3D numeric/bool array into a calibrated `ImagePlus`."""
    u8 = (arr > 0).astype(np.uint8) * 255 if arr.dtype == bool else arr.astype(np.uint8)
    if u8.ndim == 2:
        planes = ArrayPlanes(u8[np.newaxis, np.newaxis, np.newaxis, :, :])
    else:
        planes = ArrayPlanes(u8[np.newaxis, :, np.newaxis, :, :])
    imp = ImagePlus(title, planes, image_type=GRAY8)
    cal = Calibration(pixel_width=dx, pixel_height=dy, pixel_depth=dz)
    imp.set_calibration(cal)
    return imp


def test_lf_only_and_no_bom_on_b41_files():
    """Both module and test file must be LF-only with zero UTF-8 BOM."""
    root = pathlib.Path(__file__).resolve().parents[1]
    for rel in ("src/pyfiji/ext/morphometry.py", "tests/test_morphometry_b41.py"):
        raw = (root / rel).read_bytes()
        assert b"\r" not in raw, f"CR found in {rel}"
        assert not raw.startswith(b"\xef\xbb\xbf"), f"UTF-8 BOM found in {rel}"


def test_display_free_import_no_pyside6_or_external_libs_subprocess():
    """Importing `pyfiji.ext.morphometry` in a fresh process must not load PySide6 or SciPy/skimage."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "import pyfiji.ext.morphometry as morph; "
        "bad = [m for m in sys.modules if m.startswith(('PySide6', 'scipy', 'skimage', 'PIL', 'sklearn'))]; "
        "assert not bad, f'Unexpected imports: {bad}'; "
        "assert len(morph.__all__) == 10"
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


def test_local_thickness_2d_slab_disk_overlap_and_min_radius():
    """2D local thickness returns exact diameters for uniform slabs, disks, and overlaps."""
    # Uniform horizontal slab of thickness 10 px -> EDT max = 5.0 -> diameter = 10.0 everywhere
    slab = np.zeros((32, 32), dtype=bool)
    slab[11:21, :] = True
    th_slab = morphometry.local_thickness_2d(slab)
    assert th_slab.shape == slab.shape
    assert np.allclose(th_slab[slab], 10.0)
    assert np.all(th_slab[~slab] == 0.0)

    # Overlapping disk (r_max = 8 -> diam = 16) + thin bridge (thickness 4 -> diam = 4)
    yy, xx = np.ogrid[:48, :64]
    big_disk = (yy - 24) ** 2 + (xx - 16) ** 2 < 8 ** 2
    bridge = np.zeros((48, 64), dtype=bool)
    bridge[22:26, 20:52] = True
    combo = big_disk | bridge
    th_combo = morphometry.local_thickness_2d(combo)
    # Inside the big disk, diameter = 16.0
    assert math.isclose(float(th_combo[24, 16]), 16.0, rel_tol=1e-5)
    # Far along the bridge away from the disk, diameter = 4.0
    assert np.allclose(th_combo[22:26, 36:48], 4.0)

    # min_radius=3.0 drops the thickness-4 (radius 2) bridge while retaining the disk
    th_filt = morphometry.local_thickness_2d(combo, min_radius=3.0)
    assert math.isclose(float(th_filt[24, 16]), 16.0, rel_tol=1e-5)
    assert np.all(th_filt[22:26, 36:48] == 0.0)

    # Empty and all-foreground edge cases
    assert np.all(morphometry.local_thickness_2d(np.zeros((8, 8), dtype=bool)) == 0.0)
    assert np.all(np.isinf(morphometry.local_thickness_2d(np.ones((6, 6), dtype=bool))))


def test_local_thickness_3d_slab_tube_sphere_and_calibrated_imageplus():
    """3D local thickness returns exact diameters for slabs, tubes, spheres, and calibrated ImagePlus."""
    # 3D slab of thickness 8 voxels along Z
    slab3d = np.zeros((24, 16, 16), dtype=bool)
    slab3d[8:16, :, :] = True
    th_slab = morphometry.local_thickness_3d(slab3d)
    assert np.allclose(th_slab[slab3d], 8.0)
    assert np.all(th_slab[~slab3d] == 0.0)

    # 3D cylinder/tube along Z with radius < 5 -> diameter = 10.0
    zz, yy, xx = np.ogrid[:24, :24, :24]
    tube = np.broadcast_to(((yy - 12) ** 2 + (xx - 12) ** 2) < 5 ** 2, (24, 24, 24))
    th_tube = morphometry.local_thickness_3d(tube)
    assert math.isclose(float(th_tube[12, 12, 12]), 10.0, rel_tol=1e-5)
    assert np.allclose(th_tube[tube], 10.0)

    # 3D sphere with radius < 7 -> diameter = 14.0
    zz, yy, xx = np.ogrid[:28, :28, :28]
    sphere = (zz - 14) ** 2 + (yy - 14) ** 2 + (xx - 14) ** 2 < 7 ** 2
    th_sphere = morphometry.local_thickness_3d(sphere)
    assert np.allclose(th_sphere[sphere], 14.0)

    # Anisotropic calibrated ImagePlus: slab of 6 voxels in Z with dz=0.5 -> physical thickness = 3.0
    slab_cal = np.zeros((16, 12, 12), dtype=bool)
    slab_cal[5:11, :, :] = True
    imp3d = _make_calibrated_imp(slab_cal, dx=0.25, dy=0.25, dz=0.5)
    th_cal = morphometry.local_thickness_3d(imp3d)
    assert np.allclose(th_cal[slab_cal], 3.0)

    # 2D calibrated ImagePlus: slab of 6 pixels in Y with dy=0.5 -> physical thickness = 3.0
    slab2d_cal = np.zeros((16, 16), dtype=bool)
    slab2d_cal[5:11, :] = True
    imp2d = _make_calibrated_imp(slab2d_cal, dx=0.2, dy=0.5)
    th2d_cal = morphometry.local_thickness_2d(imp2d)
    assert np.allclose(th2d_cal[slab2d_cal], 3.0)

    # Anisotropic 3D tube along Y: radius in physical units < 4.0 -> diameter = 8.0
    zz_a, _yy_a, xx_a = np.ogrid[:16, :16, :24]
    tube_aniso = np.broadcast_to((((zz_a - 8) * 1.0) ** 2 + ((xx_a - 12) * 0.5) ** 2) < 4.0 ** 2, (16, 16, 24))
    th_aniso = morphometry.local_thickness_3d(tube_aniso, spacing=(1.0, 0.5, 0.5))
    assert math.isclose(float(th_aniso[8, 8, 12]), 8.0, rel_tol=1e-5)
    assert np.allclose(th_aniso[tube_aniso], 8.0)


def test_euler_characteristic_2d_and_3d_canonical_shapes():
    """Euler characteristic matches exact topological invariants in 2D and 3D."""
    # Empty
    assert morphometry.euler_characteristic(np.zeros((16, 16), dtype=bool)) == 0
    assert morphometry.euler_characteristic(np.zeros((12, 12, 12), dtype=bool)) == 0

    # 2D solid disk -> chi = 1
    yy, xx = np.ogrid[:32, :32]
    disk = (yy - 16) ** 2 + (xx - 16) ** 2 <= 10 ** 2
    assert morphometry.euler_characteristic(disk, connectivity=8) == 1
    assert morphometry.euler_characteristic(disk, connectivity=4) == 1

    # 2D 1-hole annulus -> chi = 0
    annulus = disk & (((yy - 16) ** 2 + (xx - 16) ** 2) > 4 ** 2)
    assert morphometry.euler_characteristic(annulus, connectivity=8) == 0
    assert morphometry.euler_characteristic(annulus, connectivity=4) == 0

    # 2D 2-hole shape -> chi = -1
    two_hole = np.zeros((21, 31), dtype=bool)
    two_hole[3:18, 3:28] = True
    two_hole[7:14, 7:13] = False
    two_hole[7:14, 18:24] = False
    assert morphometry.euler_characteristic(two_hole, connectivity=8) == -1
    assert morphometry.euler_characteristic(two_hole, connectivity=4) == -1

    # 2D diagonal 2-pixel pair: 8-conn -> 1, 4-conn -> 2
    diag = np.zeros((4, 4), dtype=bool)
    diag[1, 1] = True
    diag[2, 2] = True
    assert morphometry.euler_characteristic(diag, connectivity=8) == 1
    assert morphometry.euler_characteristic(diag, connectivity=4) == 2

    # 3D solid ball -> chi = 1
    zz, yy, xx = np.ogrid[:24, :24, :24]
    ball = (zz - 12) ** 2 + (yy - 12) ** 2 + (xx - 12) ** 2 <= 8 ** 2
    assert morphometry.euler_characteristic(ball, connectivity=26) == 1
    assert morphometry.euler_characteristic(ball, connectivity=6) == 1

    # 3D hollow shell with 1 internal cavity -> chi = 2
    shell = ball & (((zz - 12) ** 2 + (yy - 12) ** 2 + (xx - 12) ** 2) > 3 ** 2)
    assert morphometry.euler_characteristic(shell, connectivity=26) == 2
    assert morphometry.euler_characteristic(shell, connectivity=6) == 2

    # 3D torus with 1 tunnel -> chi = 0
    r_major, r_minor = 8.0, 2.5
    _rho = np.sqrt((yy - 14) ** 2 + (xx - 14) ** 2)
    torus = np.zeros((28, 28, 28), dtype=bool)
    zz_t, yy_t, xx_t = np.ogrid[:28, :28, :28]
    rho_t = np.sqrt((yy_t - 14) ** 2 + (xx_t - 14) ** 2)
    torus = ((rho_t - r_major) ** 2 + (zz_t - 14) ** 2) <= r_minor ** 2
    assert morphometry.euler_characteristic(torus, connectivity=26) == 0
    assert morphometry.euler_characteristic(torus, connectivity=6) == 0


def test_anisotropy_mil_isotropic_vs_lamellar_and_2d():
    """MIL anisotropy is near 0 for isotropic sphere and high for aligned lamellae."""
    zz, yy, xx = np.ogrid[:48, :48, :48]
    sphere = (zz - 24) ** 2 + (yy - 24) ** 2 + (xx - 24) ** 2 <= 16 ** 2
    iso = morphometry.anisotropy_mil(sphere, n_orientations=26)
    assert iso["mil_values"].shape == (26,)
    assert iso["eigenvalues"].shape == (3,)
    assert iso["eigenvectors"].shape == (3, 3)
    assert iso["degree_of_anisotropy"] < 0.15

    # Aligned lamellar plates stacked along Z (thin in Z, extended across Y and X)
    lamellae = np.zeros((48, 48, 48), dtype=bool)
    for z0 in (4, 14, 24, 34):
        lamellae[z0 : z0 + 4, :, :] = True
    aniso = morphometry.anisotropy_mil(lamellae, n_orientations=26)
    assert aniso["degree_of_anisotropy"] > 0.75
    assert aniso["eigenvalues"][0] < aniso["eigenvalues"][-1]
    # Shortest MIL principal eigenvector should align predominantly with Z-axis
    assert abs(float(aniso["eigenvectors"][0, 0])) > 0.85

    # 2D stripes along X -> anisotropic
    stripes = np.zeros((64, 64), dtype=bool)
    for y0 in (8, 24, 40, 56):
        stripes[y0 : y0 + 4, :] = True
    aniso_2d = morphometry.anisotropy_mil(stripes, n_orientations=18)
    assert aniso_2d["mil_values"].shape == (18,)
    assert aniso_2d["eigenvalues"].shape == (2,)
    assert aniso_2d["degree_of_anisotropy"] > 0.75

    # Calibrated ImagePlus: physical sphere on anisotropic voxel grid (dz=1.0, dy=0.5, dx=0.5)
    zz_s, yy_s, xx_s = np.ogrid[:24, :44, :44]
    phys_sphere = (((zz_s - 12) * 1.0) ** 2 + ((yy_s - 22) * 0.5) ** 2 + ((xx_s - 22) * 0.5) ** 2) <= 8.0 ** 2
    imp_sphere = _make_calibrated_imp(phys_sphere, dx=0.5, dy=0.5, dz=1.0)
    res_phys = morphometry.anisotropy_mil(imp_sphere)
    assert res_phys["degree_of_anisotropy"] < 0.15
    res_uncal = morphometry.anisotropy_mil(phys_sphere, spacing=(1.0, 1.0, 1.0))
    assert res_uncal["degree_of_anisotropy"] > 0.35
    assert res_uncal["degree_of_anisotropy"] > res_phys["degree_of_anisotropy"] + 0.20


def test_trabecular_metrics_synthetic_phantom_and_roi():
    """trabecular_metrics computes consistent BV/TV, BS, Tb.Th, Tb.Sp, Euler, Conn.D, and DA."""
    # Periodic 3D grid lattice of struts (thickness 4 voxels, pitch 12 voxels in 36^3)
    vol = np.zeros((36, 36, 36), dtype=bool)
    for p1 in (4, 16, 28):
        for p2 in (4, 16, 28):
            vol[p1 : p1 + 4, p2 : p2 + 4, :] = True
            vol[p1 : p1 + 4, :, p2 : p2 + 4] = True
            vol[:, p1 : p1 + 4, p2 : p2 + 4] = True

    sp = (0.5, 0.5, 0.5)
    metrics = morphometry.trabecular_metrics(vol, spacing=sp)
    assert isinstance(metrics, morphometry.TrabecularMetrics)
    assert metrics.spacing == sp
    assert 0.1 < metrics.bv_tv < 0.5
    assert math.isclose(metrics.total_volume, (36 ** 3) * (0.5 ** 3))
    assert math.isclose(metrics.bone_volume, int(np.sum(vol)) * (0.5 ** 3))
    assert math.isclose(metrics.bs_bv, metrics.bone_surface / metrics.bone_volume)
    # Strut thickness is 4 voxels * 0.5 = 2.0
    assert 1.8 <= metrics.tb_th_mean <= 2.5
    assert metrics.tb_th_max >= metrics.tb_th_mean
    assert metrics.tb_sp_mean > 0.0
    # Connected 3D lattice has many redundant loops -> negative Euler number -> positive Conn.D
    assert metrics.euler_number < 0
    assert metrics.connectivity > 0.0
    assert math.isclose(metrics.connectivity_density, metrics.connectivity / metrics.total_volume)
    assert 0.0 <= metrics.degree_of_anisotropy <= 1.0

    # ROI mask restricting total volume
    roi = np.zeros_like(vol)
    roi[4:32, 4:32, 4:32] = True
    metrics_roi = morphometry.trabecular_metrics(vol, spacing=sp, roi_mask=roi)
    assert math.isclose(metrics_roi.total_volume, int(np.sum(roi)) * (0.5 ** 3))
    assert math.isclose(metrics_roi.tb_sp_mean, metrics_roi.tb_sp_mean)
    assert metrics_roi.tb_sp_mean > 0.0

    # Calibrated ImagePlus input for trabecular_metrics + empty volume guard
    imp_trab = _make_calibrated_imp(vol, dx=0.5, dy=0.5, dz=0.5)
    metrics_imp = morphometry.trabecular_metrics(imp_trab)
    assert math.isclose(metrics_imp.bv_tv, metrics.bv_tv)
    assert metrics_imp.euler_number == metrics.euler_number

    empty_m = morphometry.trabecular_metrics(np.zeros((8, 8, 8), dtype=bool))
    assert empty_m.bv_tv == 0.0
    assert empty_m.connectivity == 0.0
    assert empty_m.euler_number == 0


def test_sholl_analysis_synthetic_radial_star_and_3d():
    """sholl_analysis counts exact primary and secondary branch crossings and fits decay."""
    # 2D radial star centered at (50, 50): 4 cardinal primary branches to r=16,
    # each forking into 2 diagonal secondary branches from r=16 to r=36.
    img = np.zeros((101, 101), dtype=bool)
    cy, cx = 50, 50
    # 4 primary branches
    img[cy, cx : cx + 17] = True
    img[cy, cx - 16 : cx + 1] = True
    img[cy : cy + 17, cx] = True
    img[cy - 16 : cy + 1, cx] = True
    # 8 secondary diagonal forks starting at distance 16 along each cardinal axis
    for d in range(1, 16):
        # Right fork -> (+d, +d) and (-d, +d) from (cy, cx+16)
        img[cy + d, cx + 16 + d] = True
        img[cy - d, cx + 16 + d] = True
        # Left fork
        img[cy + d, cx - 16 - d] = True
        img[cy - d, cx - 16 - d] = True
        # Down fork
        img[cy + 16 + d, cx + d] = True
        img[cy + 16 + d, cx - d] = True
        # Up fork
        img[cy - 16 - d, cx + d] = True
        img[cy - 16 - d, cx - d] = True

    res = morphometry.sholl_analysis(img, r_min=4.0, r_max=30.0, r_step=2.0)
    assert isinstance(res, morphometry.ShollResult)
    # Auto-origin lands cleanly at center (50, 50)
    assert math.isclose(res.origin[0], 50.0, abs_tol=0.5)
    assert math.isclose(res.origin[1], 50.0, abs_tol=0.5)

    # Inner radii (4..14) cross 4 primary branches
    inner = res.intersections[(res.radii >= 4.0) & (res.radii <= 14.0)]
    assert np.all(inner == 4)
    # Outer radii (20..30) cross 8 secondary branches
    outer = res.intersections[(res.radii >= 20.0) & (res.radii <= 30.0)]
    assert np.all(outer == 8)

    assert res.max_intersections == 8
    assert res.critical_radius >= 18.0
    assert math.isclose(res.ramification_index, 2.0, rel_tol=1e-6)
    assert math.isclose(res.enclosing_radius, 30.0)
    assert res.sholl_decay > 0.0
    assert res.regression_r2 > 0.9

    # Soma disk auto-origin via peak EDT + soma_radius exclusion
    img_soma = img.copy()
    yy, xx = np.ogrid[:101, :101]
    img_soma |= ((yy - cy) ** 2 + (xx - cx) ** 2) <= 4 ** 2
    res_soma = morphometry.sholl_analysis(img_soma, soma_radius=5.0, r_step=2.0, r_max=28.0)
    assert math.isclose(res_soma.origin[0], 50.0, abs_tol=0.5)
    assert math.isclose(res_soma.origin[1], 50.0, abs_tol=0.5)
    assert float(res_soma.radii[0]) > 5.0
    assert res_soma.max_intersections == 8

    # 3D arbor: 6 orthogonal axis rays from (20, 20, 20)
    arbor3d = np.zeros((41, 41, 41), dtype=bool)
    arbor3d[5:36, 20, 20] = True
    arbor3d[20, 5:36, 20] = True
    arbor3d[20, 20, 5:36] = True
    res3d = morphometry.sholl_analysis(arbor3d, origin=(20.0, 20.0, 20.0), r_min=2.0, r_max=12.0, r_step=2.0)
    assert np.all(res3d.intersections == 6)
    assert res3d.max_intersections == 6


def _sierpinski_carpet(level: int) -> np.ndarray:
    """Construct a `(3**level, 3**level)` Sierpinski carpet boolean mask."""
    mat = np.ones((1, 1), dtype=bool)
    for _ in range(level):
        h, w = mat.shape
        zero = np.zeros((h, w), dtype=bool)
        row_top = np.hstack((mat, mat, mat))
        row_mid = np.hstack((mat, zero, mat))
        mat = np.vstack((row_top, row_mid, row_top))
    return mat


def test_fractal_lacunarity_line_box_sierpinski_and_3d():
    """Fractal dimension and gliding-box lacunarity match theoretical values."""
    # 1D horizontal line -> Df ~= 1.0
    line = np.zeros((128, 128), dtype=bool)
    line[64, :] = True
    res_line = morphometry.fractal_lacunarity(line, box_sizes=[2, 4, 8, 16, 32, 64])
    assert isinstance(res_line, morphometry.FractalResult)
    assert math.isclose(res_line.fractal_dimension, 1.0, abs_tol=1e-4)
    assert math.isclose(res_line.r_squared, 1.0, abs_tol=1e-4)

    # Filled 2D box -> Df ~= 2.0, uniform lacunarity == 1.0
    box = np.ones((128, 128), dtype=bool)
    res_box = morphometry.fractal_lacunarity(box, box_sizes=[2, 4, 8, 16, 32, 64])
    assert math.isclose(res_box.fractal_dimension, 2.0, abs_tol=1e-4)
    assert math.isclose(res_box.r_squared, 1.0, abs_tol=1e-4)
    assert np.allclose(res_box.lacunarity, 1.0)
    assert math.isclose(res_box.mean_lacunarity, 1.0)

    # Sierpinski carpet (level 4 -> 81x81) -> theoretical Df = log(8)/log(3) ~= 1.8928
    carpet = _sierpinski_carpet(4)
    res_carpet = morphometry.fractal_lacunarity(carpet, box_sizes=[1, 3, 9, 27])
    expected_df = math.log(8.0) / math.log(3.0)
    assert math.isclose(res_carpet.fractal_dimension, expected_df, abs_tol=1e-4)
    assert res_carpet.r_squared > 0.999
    # Heterogeneous carpet has strictly higher lacunarity than a uniform filled square
    assert res_carpet.mean_lacunarity > 1.05

    # 3D filled cube -> Df ~= 3.0, lacunarity == 1.0
    cube = np.ones((32, 32, 32), dtype=bool)
    res_cube = morphometry.fractal_lacunarity(cube, box_sizes=[2, 4, 8, 16])
    assert math.isclose(res_cube.fractal_dimension, 3.0, abs_tol=1e-4)
    assert np.allclose(res_cube.lacunarity, 1.0)


def test_validation_errors():
    """Invalid arguments raise descriptive ValueError."""
    arr2d = np.ones((8, 8), dtype=bool)
    arr3d = np.ones((8, 8, 8), dtype=bool)

    with pytest.raises(ValueError):
        morphometry.local_thickness_2d(arr3d)
    with pytest.raises(ValueError):
        morphometry.local_thickness_3d(arr2d)
    with pytest.raises(ValueError):
        morphometry.local_thickness_2d(arr2d, min_radius=-1.0)
    with pytest.raises(ValueError):
        morphometry.local_thickness_2d(arr2d, spacing=(1.0, 0.0))
    with pytest.raises(ValueError):
        morphometry.euler_characteristic(arr2d, connectivity=6)
    with pytest.raises(ValueError):
        morphometry.euler_characteristic(arr3d, connectivity=8)
    with pytest.raises(ValueError):
        morphometry.anisotropy_mil(arr3d, n_orientations=3)
    with pytest.raises(ValueError):
        morphometry.trabecular_metrics(arr3d, roi_mask=np.ones((4, 4, 4), dtype=bool))
    with pytest.raises(ValueError):
        morphometry.sholl_analysis(arr2d, r_step=0.0)
    with pytest.raises(ValueError):
        morphometry.fractal_lacunarity(arr2d, box_sizes=[])

    rgb_imp = ImagePlus("RGB", ArrayPlanes(np.zeros((1, 1, 1, 4, 4), dtype=np.uint32)), image_type=COLOR_RGB)
    with pytest.raises(ValueError):
        morphometry.local_thickness_2d(rgb_imp)
