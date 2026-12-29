"""Comprehensive tests for `pyfiji.ext.morphology3d` (B39-1)."""
from __future__ import annotations

import math
import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import analysis3d, morphology3d
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import grayscale
from pyfiji.ij1.results_table import ResultsTable


def test_display_free_import_no_pyside6_subprocess():
    """Importing `pyfiji.ext.morphology3d` in a fresh process must not import PySide6."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "import pyfiji.ext.morphology3d as m3d; "
        "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'; "
        "assert hasattr(m3d, 'analyze_morphology_3d')"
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


def test_structuring_elements_shapes_counts_and_symmetries():
    """ball, ellipsoid, cube, and cross structuring elements have exact shapes, counts, and symmetries."""
    b0 = morphology3d.ball_selem(0)
    assert b0.dtype == bool
    assert b0.shape == (1, 1, 1)
    assert bool(b0[0, 0, 0]) is True

    b1 = morphology3d.ball_selem(1)
    assert b1.dtype == bool
    assert b1.shape == (3, 3, 3)
    assert int(np.sum(b1)) == 7
    assert np.array_equal(b1, morphology3d.cross_selem(6))

    b2 = morphology3d.ball_selem(2)
    assert b2.shape == (5, 5, 5)
    assert np.array_equal(b2, b2[::-1, :, :])
    assert np.array_equal(b2, b2[:, ::-1, :])
    assert np.array_equal(b2, b2[:, :, ::-1])
    assert np.array_equal(b2, np.transpose(b2, (2, 1, 0)))
    assert bool(b2[2, 2, 2]) is True
    assert bool(b2[0, 0, 0]) is False

    el = morphology3d.ellipsoid_selem(1, 2, 3)
    assert el.dtype == bool
    assert el.shape == (3, 5, 7)
    assert np.array_equal(el, el[::-1, ::-1, ::-1])
    assert bool(el[1, 2, 3]) is True
    assert bool(el[0, 2, 3]) is True
    assert bool(el[1, 0, 3]) is True
    assert bool(el[1, 2, 0]) is True
    assert bool(el[0, 0, 0]) is False
    assert np.array_equal(morphology3d.ellipsoid_selem(2, 2, 2), morphology3d.ball_selem(2))
    assert morphology3d.ellipsoid_selem(0, 1, 2).shape == (1, 3, 5)

    cb = morphology3d.cube_selem(3)
    assert cb.dtype == bool
    assert cb.shape == (3, 3, 3)
    assert int(np.sum(cb)) == 27
    assert np.all(cb)

    c6 = morphology3d.cross_selem(6)
    c18 = morphology3d.cross_selem(18)
    c26 = morphology3d.cross_selem(26)
    assert c6.shape == c18.shape == c26.shape == (3, 3, 3)
    assert int(np.sum(c6)) == 7
    assert int(np.sum(c18)) == 19
    assert int(np.sum(c26)) == 27

    with pytest.raises(ValueError):
        morphology3d.ball_selem(-1)
    with pytest.raises(ValueError):
        morphology3d.ball_selem(True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        morphology3d.cube_selem(0)
    with pytest.raises(ValueError):
        morphology3d.cross_selem(12)


def test_binary_morphology_3d_and_2d():
    """Binary erode, dilate, opening, closing, tophat, blackhat, and gradient work in 3D and 2D."""
    vol = np.zeros((11, 11, 11), dtype=bool)
    vol[3:8, 3:8, 3:8] = True
    # Add an isolated single-voxel noise speck and a single-voxel interior pit
    vol[1, 1, 1] = True
    vol[5, 5, 5] = False

    er = morphology3d.erode_3d(vol, radius=1)
    assert er.dtype == bool and er.shape == vol.shape
    assert not bool(er[1, 1, 1])
    assert not bool(er[5, 5, 5])

    di = morphology3d.dilate_3d(vol, radius=1)
    assert di.dtype == bool and di.shape == vol.shape
    assert bool(di[5, 5, 5])  # interior pit filled by dilation
    assert bool(di[0, 1, 1])  # isolated speck dilated along 6-neighbors

    op = morphology3d.opening_3d(vol, radius=1)
    assert op.dtype == bool
    assert not bool(op[1, 1, 1])  # isolated speck removed by opening
    assert np.all(op <= vol)  # anti-extensive

    cl = morphology3d.closing_3d(vol, radius=1)
    assert cl.dtype == bool
    assert bool(cl[5, 5, 5])  # 1-voxel interior pit closed
    assert np.all(cl >= vol)  # extensive

    th = morphology3d.tophat_3d(vol, radius=1)
    assert th.dtype == bool
    assert bool(th[1, 1, 1])  # white top-hat captures the isolated speck
    assert np.array_equal(th, vol & ~op)

    bh = morphology3d.blackhat_3d(vol, radius=1)
    assert bh.dtype == bool
    assert bool(bh[5, 5, 5])  # black top-hat captures the interior pit
    assert np.array_equal(bh, cl & ~vol)

    grad = morphology3d.morphological_gradient_3d(vol, radius=1)
    assert grad.dtype == bool
    assert np.array_equal(grad, di & ~er)

    # Zero iterations returns an exact copy
    assert np.array_equal(morphology3d.erode_3d(vol, iterations=0), vol)
    assert np.array_equal(morphology3d.dilate_3d(vol, iterations=0), vol)

    # 2D support
    m2d = np.zeros((9, 9), dtype=bool)
    m2d[3:6, 3:6] = True
    er2 = morphology3d.erode_3d(m2d, radius=1)
    assert er2.shape == (9, 9) and er2.dtype == bool
    assert int(np.sum(er2)) == 1 and bool(er2[4, 4])

    with pytest.raises(ValueError):
        morphology3d.erode_3d(vol, selem=np.zeros((3, 3, 3), dtype=bool))


def test_grayscale_morphology_3d_properties_and_iterations():
    """Grayscale 3D morphology satisfies ordering, top-hat/black-hat peak extraction, and constant invariance."""
    rng = np.random.default_rng(7)
    base = np.full((12, 12, 12), 40, dtype=np.uint8)
    base[4:8, 4:8, 4:8] = 120
    # Add a small bright peak and a small dark pit
    vol = base.copy()
    vol[2, 9, 2] = 230
    vol[5, 5, 5] = 10

    se = morphology3d.cube_selem(3)
    er = morphology3d.erode_3d(vol, selem=se)
    di = morphology3d.dilate_3d(vol, selem=se)
    op = morphology3d.opening_3d(vol, selem=se)
    cl = morphology3d.closing_3d(vol, selem=se)
    th = morphology3d.tophat_3d(vol, selem=se)
    bh = morphology3d.blackhat_3d(vol, selem=se)
    gr = morphology3d.morphological_gradient_3d(vol, selem=se)

    assert er.dtype == np.uint8 and di.dtype == np.uint8
    assert np.all(er <= vol) and np.all(vol <= di)
    assert np.all(op <= vol) and np.all(vol <= cl)
    assert int(th[2, 9, 2]) == 230 - 40
    assert int(bh[5, 5, 5]) == 120 - 10
    assert np.array_equal(gr, di - er)

    # Multi-iteration dilation matches nested single-iteration dilations
    di2 = morphology3d.dilate_3d(vol, selem=morphology3d.cross_selem(6), iterations=2)
    di1_1 = morphology3d.dilate_3d(
        morphology3d.dilate_3d(vol, selem=morphology3d.cross_selem(6)),
        selem=morphology3d.cross_selem(6),
    )
    assert np.array_equal(di2, di1_1)

    # Constant float volume yields zero top-hat, black-hat, and gradient
    const = np.full((6, 7, 8), 3.25, dtype=np.float64)
    assert np.allclose(morphology3d.tophat_3d(const), 0.0)
    assert np.allclose(morphology3d.blackhat_3d(const), 0.0)
    assert np.allclose(morphology3d.morphological_gradient_3d(const), 0.0)

    # Random float grayscale ordering check
    fvol = rng.uniform(0.0, 10.0, size=(8, 9, 10))
    assert np.all(morphology3d.erode_3d(fvol) <= fvol + 1e-12)
    assert np.all(morphology3d.dilate_3d(fvol) >= fvol - 1e-12)


def test_fill_holes_3d_disjoint_hollow_shells_and_2d():
    """fill_holes_3d fills interior voids inside disjoint hollow shells without merging them."""
    vol = np.zeros((15, 15, 25), dtype=bool)
    # Shell 1: hollow 7x7x7 cube at z=4..10, y=4..10, x=2..8 with 3x3x3 interior void
    vol[4:11, 4:11, 2:9] = True
    vol[6:9, 6:9, 4:7] = False
    # Shell 2: disjoint hollow 7x7x7 cube at z=4..10, y=4..10, x=15..21 with 3x3x3 interior void
    vol[4:11, 4:11, 15:22] = True
    vol[6:9, 6:9, 17:20] = False

    filled = morphology3d.fill_holes_3d(vol, connectivity=6)
    assert filled.dtype == bool and filled.shape == vol.shape
    # Both interior voids filled
    assert np.all(filled[6:9, 6:9, 4:7])
    assert np.all(filled[6:9, 6:9, 17:20])
    # Gap between shells stays False (shells remain disjoint!)
    assert not np.any(filled[:, :, 9:15])
    _, n_comp = analysis3d.label_objects_3d(filled, connectivity=6)
    assert n_comp == 2

    # Open cavity touching the volume border is NOT an enclosed hole
    open_cup = np.zeros((7, 7, 7), dtype=bool)
    open_cup[0:5, 1:6, 1:6] = True
    open_cup[0:4, 2:5, 2:5] = False
    filled_cup = morphology3d.fill_holes_3d(open_cup, connectivity=6)
    assert np.array_equal(filled_cup, open_cup)

    # 2D hollow ring
    ring2d = np.zeros((9, 9), dtype=bool)
    ring2d[2:7, 2:7] = True
    ring2d[3:6, 3:6] = False
    filled2d = morphology3d.fill_holes_3d(ring2d, connectivity=6)
    assert filled2d.shape == (9, 9) and np.all(filled2d[2:7, 2:7])
    assert not np.any(filled2d[0, :])


def test_clear_border_3d_masks_and_labels():
    """clear_border_3d removes border-touching components and respects buffer_size."""
    # Binary 3D mask: one border component, one near-border component (at x=2), one deep interior
    mask = np.zeros((12, 12, 14), dtype=bool)
    mask[0:3, 1:4, 1:4] = True      # touches z=0 border
    mask[4:7, 4:7, 2:4] = True      # distance 2 from x=0 border
    mask[5:8, 5:8, 8:11] = True     # interior

    c0 = morphology3d.clear_border_3d(mask, buffer_size=0)
    assert c0.dtype == bool and c0.shape == mask.shape
    assert not np.any(c0[0:3, 1:4, 1:4])
    assert np.all(c0[4:7, 4:7, 2:4])
    assert np.all(c0[5:8, 5:8, 8:11])

    c2 = morphology3d.clear_border_3d(mask, buffer_size=2)
    assert not np.any(c2[4:7, 4:7, 2:4])
    assert np.all(c2[5:8, 5:8, 8:11])

    # Integer labels directly cleared by ID
    labels = np.zeros((10, 10, 10), dtype=np.int32)
    labels[1:4, 0:3, 1:4] = 10   # touches y=0 border
    labels[4:7, 4:7, 4:7] = 20   # interior
    labels[4:7, 4:7, 9:10] = 30  # touches x=9 border

    cleared_lbl = morphology3d.clear_border_3d(labels)
    assert cleared_lbl.dtype == np.int32
    assert set(np.unique(cleared_lbl).tolist()) == {0, 20}
    assert np.all(cleared_lbl[4:7, 4:7, 4:7] == 20)

    # 2D binary mask
    m2d = np.zeros((8, 8), dtype=bool)
    m2d[0:2, 3:5] = True
    m2d[3:5, 3:5] = True
    c2d = morphology3d.clear_border_3d(m2d)
    assert c2d.shape == (8, 8) and not np.any(c2d[0:2, 3:5]) and np.all(c2d[3:5, 3:5])


def test_gaussian_filter_3d_sum_conservation_and_smoothing():
    """gaussian_filter_3d conserves total mass across interior and border signals and smooths anisotropically."""
    rng = np.random.default_rng(11)
    vol = rng.uniform(0.0, 100.0, size=(12, 14, 16))
    smoothed = morphology3d.gaussian_filter_3d(vol, sigma=(1.0, 1.5, 2.0))
    assert smoothed.dtype == np.float64
    assert smoothed.shape == vol.shape
    assert float(np.sum(smoothed)) == pytest.approx(float(np.sum(vol)), rel=1e-12)
    assert float(np.std(smoothed)) < float(np.std(vol))

    # Impulse response sums to 1.0 and spreads symmetrically
    imp = np.zeros((15, 15, 15), dtype=np.float64)
    imp[7, 7, 7] = 100.0
    g_imp = morphology3d.gaussian_filter_3d(imp, sigma=1.5)
    assert float(np.sum(g_imp)) == pytest.approx(100.0, rel=1e-12)
    assert np.allclose(g_imp, g_imp[::-1, ::-1, ::-1], atol=1e-13)
    assert float(g_imp[7, 7, 7]) == float(np.max(g_imp))

    # sigma=0 acts as identity
    assert np.allclose(morphology3d.gaussian_filter_3d(vol, sigma=0.0), vol)

    # 2D support
    img2d = rng.uniform(0.0, 50.0, size=(10, 12))
    sm2d = morphology3d.gaussian_filter_3d(img2d, sigma=(1.2, 0.8))
    assert sm2d.shape == (10, 12)
    assert float(np.sum(sm2d)) == pytest.approx(float(np.sum(img2d)), rel=1e-12)


def test_median_filter_3d_outlier_removal():
    """median_filter_3d removes isolated salt/pepper outliers while preserving flat regions and dtypes."""
    clean = np.full((11, 11, 11), 50, dtype=np.uint16)
    clean[3:8, 3:8, 3:8] = 180
    noisy = clean.copy()
    # Add isolated impulse outliers inside flat background and flat foreground
    noisy[1, 1, 1] = 5000
    noisy[1, 8, 8] = 0
    noisy[5, 5, 5] = 60000

    med = morphology3d.median_filter_3d(noisy, size=3)
    assert med.dtype == np.uint16
    assert med.shape == noisy.shape
    assert int(med[1, 1, 1]) == 50
    assert int(med[1, 8, 8]) == 50
    assert int(med[5, 5, 5]) == 180

    # 2D outlier removal
    clean2d = np.full((9, 9), 100, dtype=np.uint8)
    noisy2d = clean2d.copy()
    noisy2d[4, 4] = 255
    med2d = morphology3d.median_filter_3d(noisy2d, size=3)
    assert med2d.shape == (9, 9) and med2d.dtype == np.uint8
    assert np.array_equal(med2d, clean2d)

    # Even window size (size=2) preserves dtype
    med_even = morphology3d.median_filter_3d(clean, size=2)
    assert med_even.dtype == np.uint16 and med_even.shape == clean.shape


def test_gradient_magnitude_3d_exact_analytical_ramp():
    """gradient_magnitude_3d recovers the exact calibrated slope on linear 3D and 2D ramps."""
    vz, vy, vx = 2.0, 0.5, 1.25
    a, b, c = 6.0, -3.0, 5.0
    zz, yy, xx = np.mgrid[0:8, 0:9, 0:10].astype(np.float64)
    ramp = a * zz + b * yy + c * xx + 42.0

    expected = math.sqrt((a / vz) ** 2 + (b / vy) ** 2 + (c / vx) ** 2)
    gmag = morphology3d.gradient_magnitude_3d(ramp, voxel_size=(vz, vy, vx))
    assert gmag.dtype == np.float64
    assert gmag.shape == ramp.shape
    np.testing.assert_allclose(gmag, expected, rtol=1e-12, atol=1e-12)

    # 2D ramp
    yy2, xx2 = np.mgrid[0:7, 0:8].astype(np.float64)
    ramp2d = 4.0 * yy2 - 3.0 * xx2
    gmag2d = morphology3d.gradient_magnitude_3d(ramp2d, voxel_size=(2.0, 0.5))
    expected2d = math.sqrt((4.0 / 2.0) ** 2 + (-3.0 / 0.5) ** 2)
    np.testing.assert_allclose(gmag2d, expected2d, rtol=1e-12, atol=1e-12)


def test_surface_area_3d_and_sphericity_3d_sphere_vs_elongated_box():
    """surface_area_3d and sphericity_3d calibrate areas and rank sphere above elongated box."""
    # Single anisotropic voxel: 2 * (vy*vx + vz*vx + vz*vy)
    one = np.zeros((3, 3, 3), dtype=bool)
    one[1, 1, 1] = True
    vz, vy, vx = 2.0, 0.5, 1.5
    sa_one = morphology3d.surface_area_3d(one, voxel_size=(vz, vy, vx))
    assert isinstance(sa_one, float)
    assert sa_one == pytest.approx(2.0 * (vy * vx + vz * vx + vz * vy))

    # Multi-label integer volume returns {label: area}
    lbls = np.zeros((6, 6, 8), dtype=np.int32)
    lbls[1:3, 1:3, 1:3] = 2  # 2x2x2 cube
    lbls[3:5, 3:5, 5:7] = 5  # 2x2x2 cube
    sa_dict = morphology3d.surface_area_3d(lbls, voxel_size=(1.0, 1.0, 1.0))
    assert isinstance(sa_dict, dict)
    assert sa_dict == {2: 24.0, 5: 24.0}

    # Sphere vs elongated box sphericity ordering
    sphere = morphology3d.ball_selem(8)
    sphere_vol = float(np.sum(sphere))
    sphere_sa = morphology3d.surface_area_3d(sphere)
    assert isinstance(sphere_sa, float)
    sphere_sph = morphology3d.sphericity_3d(sphere_vol, sphere_sa)

    box = np.ones((3, 3, 24), dtype=bool)
    box_vol = float(np.sum(box))
    box_sa = morphology3d.surface_area_3d(box)
    assert isinstance(box_sa, float)
    assert box_sa == pytest.approx(2.0 * (3 * 3 + 3 * 24 + 3 * 24))
    box_sph = morphology3d.sphericity_3d(box_vol, box_sa)

    assert 0.0 < box_sph < sphere_sph <= 1.0

    # Clamping and degenerate inputs
    assert morphology3d.sphericity_3d(100.0, 1.0) == 1.0
    assert morphology3d.sphericity_3d(0.0, 10.0) == 0.0
    assert morphology3d.sphericity_3d(10.0, 0.0) == 0.0


def test_analyze_morphology_3d_and_results_table():
    """analyze_morphology_3d computes shape/intensity metrics and exports cleanly to ResultsTable."""
    labels = np.zeros((10, 10, 20), dtype=np.int32)
    # Object 1: 2x3x4 box at z=1..3, y=2..5, x=1..5
    labels[1:3, 2:5, 1:5] = 1
    # Object 2: 3x3x3 cube at z=5..8, y=5..8, x=10..13
    labels[5:8, 5:8, 10:13] = 2

    intensity = np.zeros_like(labels, dtype=np.float64)
    intensity[labels == 1] = 25.0
    intensity[labels == 2] = 100.0
    intensity[6, 6, 11] = 154.0

    vz, vy, vx = 2.0, 1.0, 0.5
    meas = morphology3d.analyze_morphology_3d(
        labels, intensity=intensity, voxel_size=(vz, vy, vx)
    )
    assert len(meas) == 2
    m1, m2 = meas
    assert isinstance(m1, morphology3d.Morphology3DMeasurement)
    assert m1.label == 1
    assert m1.voxel_count == 24
    assert m1.volume == pytest.approx(24.0 * vz * vy * vx)
    # Physical box is (2*2) x (3*1) x (4*0.5) = 4 x 3 x 2 -> SA = 2*(12 + 8 + 6) = 52
    assert m1.surface_area == pytest.approx(52.0)
    assert m1.sphericity == pytest.approx(morphology3d.sphericity_3d(m1.volume, m1.surface_area))
    assert m1.equivalent_diameter == pytest.approx(((6.0 * m1.volume) / math.pi) ** (1.0 / 3.0))
    assert m1.compactness == pytest.approx(m1.sphericity ** 3, rel=1e-12)
    assert m1.mean_intensity == pytest.approx(25.0)
    assert m1.integrated_density == pytest.approx(24.0 * 25.0)
    assert m1.bbox_zyx == (1, 2, 1, 3, 5, 5)

    assert m2.label == 2
    assert m2.voxel_count == 27
    assert m2.integrated_density == pytest.approx(26.0 * 100.0 + 154.0)
    assert m2.mean_intensity == pytest.approx((26.0 * 100.0 + 154.0) / 27.0)
    assert m2.bbox_zyx == (5, 5, 10, 8, 8, 13)

    # Without intensity -> None in dataclass, NaN in ResultsTable
    meas_no_int = morphology3d.analyze_morphology_3d(labels, voxel_size=(vz, vy, vx))
    assert meas_no_int[0].mean_intensity is None
    assert meas_no_int[0].integrated_density is None

    rt = morphology3d.morphology_3d_to_results_table(meas)
    assert isinstance(rt, ResultsTable)
    assert rt.size() == 2
    rows = api.results_to_dicts(rt)
    assert rows[0]["label"] == 1.0
    assert rows[0]["voxel_count"] == 24.0
    assert rows[0]["surface_area"] == pytest.approx(52.0)
    assert rows[1]["bbox_x1"] == 13.0

    # Appending to an existing ResultsTable
    rt2 = morphology3d.morphology_3d_to_results_table(meas_no_int, rt=rt)
    assert rt2 is rt
    assert rt2.size() == 4
    rows2 = api.results_to_dicts(rt2)
    assert math.isnan(float(rows2[2]["mean_intensity"]))


def _make_calibrated_zstack(
    arr_3d: np.ndarray,
    *,
    image_type: int,
    title: str = "stack3d",
) -> ImagePlus:
    """Create a Z-stack `ImagePlus` with non-default calibration, LUT, and props."""
    planes = ArrayPlanes(arr_3d[np.newaxis, :, np.newaxis, :, :])
    imp = ImagePlus(title, planes, image_type=image_type)
    cal = Calibration(
        pixel_width=0.325,
        pixel_height=0.325,
        pixel_depth=0.9,
        value_unit="Photons",
    )
    cal.set_unit("um")
    imp.set_calibration(cal)
    imp.luts = [grayscale()]
    imp.luts[0].min = 5.0
    imp.luts[0].max = 200.0
    imp.set_prop("batch", "b39-1")
    imp.set_property("Info", "3d-morphology-test")
    imp.slice_labels = [f"z={i}" for i in range(arr_3d.shape[0])]
    return imp


def test_imageplus_zstack_calibration_and_metadata_preservation():
    """All ImagePlus-accepting functions preserve calibration, LUTs, slice labels, and props."""
    vol = np.zeros((8, 12, 12), dtype=np.uint16)
    vol[2:6, 3:9, 3:9] = 100
    vol[4, 5, 5] = 0
    imp = _make_calibrated_zstack(vol, image_type=GRAY16, title="sample16")

    for fn_out in (
        morphology3d.erode_3d(imp, radius=1),
        morphology3d.dilate_3d(imp, radius=1),
        morphology3d.opening_3d(imp, radius=1),
        morphology3d.closing_3d(imp, radius=1),
        morphology3d.tophat_3d(imp, radius=1),
        morphology3d.blackhat_3d(imp, radius=1),
        morphology3d.morphological_gradient_3d(imp, radius=1),
        morphology3d.fill_holes_3d(imp),
        morphology3d.gaussian_filter_3d(imp, sigma=(0.8, 1.0, 1.0)),
        morphology3d.median_filter_3d(imp, size=3),
    ):
        assert isinstance(fn_out, ImagePlus)
        assert fn_out.image_type == GRAY16
        assert fn_out.planes.shape == imp.planes.shape
        assert fn_out.calibration is not None
        assert fn_out.calibration.pixel_width == pytest.approx(0.325)
        assert fn_out.calibration.pixel_height == pytest.approx(0.325)
        assert fn_out.calibration.pixel_depth == pytest.approx(0.9)
        assert fn_out.calibration.unit == "\u00b5m"
        assert fn_out.calibration.value_unit == "Photons"
        assert fn_out.get_prop("batch") == "b39-1"
        assert fn_out.get_property("Info") == "3d-morphology-test"
        assert fn_out.slice_labels == [f"z={i}" for i in range(8)]
        assert fn_out.luts[0].min == pytest.approx(5.0)
        assert fn_out.luts[0].max == pytest.approx(200.0)

    # gradient_magnitude_3d returns GRAY32 float32 ImagePlus preserving calibration
    g_imp = morphology3d.gradient_magnitude_3d(imp, voxel_size=(0.9, 0.325, 0.325))
    assert isinstance(g_imp, ImagePlus)
    assert g_imp.image_type == GRAY32
    assert g_imp.planes.dtype == np.float32
    assert g_imp.calibration is not None
    assert g_imp.calibration.pixel_depth == pytest.approx(0.9)
    assert g_imp.get_prop("batch") == "b39-1"

    # clear_border_3d, surface_area_3d, analyze_morphology_3d on ImagePlus labels
    lbl_vol = np.zeros((8, 10, 10), dtype=np.uint8)
    lbl_vol[0:2, 1:3, 1:3] = 1
    lbl_vol[3:6, 4:7, 4:7] = 2
    lbl_imp = _make_calibrated_zstack(lbl_vol, image_type=GRAY8, title="labels8")
    cleared_imp = morphology3d.clear_border_3d(lbl_imp)
    assert isinstance(cleared_imp, ImagePlus)
    assert cleared_imp.calibration is not None
    assert cleared_imp.calibration.pixel_width == pytest.approx(0.325)
    sa_imp = morphology3d.surface_area_3d(cleared_imp)
    # Calibrated 3x3x3 cube with (vz=0.9, vy=0.325, vx=0.325):
    # 18*(0.325*0.325) + 18*(0.9*0.325) + 18*(0.9*0.325) = 12.43125
    assert sa_imp == {2: pytest.approx(18.0 * (0.325 * 0.325 + 2.0 * 0.9 * 0.325))}
    assert morphology3d.surface_area_3d(cleared_imp, voxel_size=(1.0, 1.0, 1.0)) == {
        2: pytest.approx(54.0)
    }
    int_imp = _make_calibrated_zstack(
        np.full((8, 10, 10), 10, dtype=np.uint16), image_type=GRAY16, title="int16"
    )
    meas_imp = morphology3d.analyze_morphology_3d(cleared_imp, intensity=int_imp)
    assert len(meas_imp) == 1
    assert meas_imp[0].label == 2
    assert meas_imp[0].voxel_count == 27
    assert meas_imp[0].mean_intensity == pytest.approx(10.0)
    assert meas_imp[0].integrated_density == pytest.approx(270.0)

    # COLOR_RGB ImagePlus support in morphology & spatial filters
    rgb_u32 = np.full((4, 6, 6), 0xFF102030, dtype=np.uint32)
    rgb_u32[1:3, 2:4, 2:4] = 0xFF405060
    rgb_imp = _make_calibrated_zstack(rgb_u32, image_type=COLOR_RGB, title="rgb3d")
    rgb_dil = morphology3d.dilate_3d(rgb_imp, radius=1)
    assert isinstance(rgb_dil, ImagePlus)
    assert rgb_dil.image_type == COLOR_RGB
    assert rgb_dil.calibration is not None
    assert rgb_dil.calibration.pixel_depth == pytest.approx(0.9)
