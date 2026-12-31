"""Comprehensive tests for `pyfiji.ext.analysis3d`, `pyfiji.ext.registration`, and `pyfiji.api` wrappers (B37-6)."""
from __future__ import annotations

import csv
import os
import subprocess
import sys

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ext import analysis3d, optics, registration
from pyfiji.ij1 import analyzer, composite_image
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_session():
    WindowManager.reset()
    analyzer.get_results_table().reset()
    try:
        yield
    finally:
        WindowManager.reset()
        analyzer.get_results_table().reset()


def test_display_free_imports_no_pyside6_subprocess():
    """Importing analysis3d, registration, and api in a fresh process must not import PySide6."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "import pyfiji.ext.analysis3d, pyfiji.ext.registration, pyfiji.api; "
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


def test_label_objects_3d_connectivities_and_u_shape():
    """6, 18, and 26 connectivities distinguish face, edge, and vertex neighbors + U-shapes."""
    # Empty and 2D cases
    empty = np.zeros((4, 5, 6), dtype=bool)
    lbl_empty, n_empty = analysis3d.label_objects_3d(empty)
    assert lbl_empty.dtype == np.int32
    assert lbl_empty.shape == empty.shape
    assert n_empty == 0

    mask2d = np.array(
        [
            [1, 0, 0],
            [0, 1, 0],
            [0, 0, 1],
        ],
        dtype=bool,
    )
    lbl2d_4, n2d_4 = analysis3d.label_objects_3d(mask2d, connectivity=6)
    assert lbl2d_4.shape == (3, 3)
    assert n2d_4 == 3
    _lbl2d_8, n2d_8 = analysis3d.label_objects_3d(mask2d, connectivity=26)
    assert n2d_8 == 1

    # 3D diagonal pair: body-diagonal (0,0,0) and (1,1,1) -> only 26-connected
    diag3d = np.zeros((3, 3, 3), dtype=bool)
    diag3d[0, 0, 0] = True
    diag3d[1, 1, 1] = True
    assert analysis3d.label_objects_3d(diag3d, connectivity=6)[1] == 2
    assert analysis3d.label_objects_3d(diag3d, connectivity=18)[1] == 2
    assert analysis3d.label_objects_3d(diag3d, connectivity=26)[1] == 1

    # 3D edge-adjacent pair: (0,0,0) and (1,1,0) -> 18- and 26-connected, separated under 6
    edge3d = np.zeros((3, 3, 3), dtype=bool)
    edge3d[0, 0, 0] = True
    edge3d[1, 1, 0] = True
    assert analysis3d.label_objects_3d(edge3d, connectivity=6)[1] == 2
    assert analysis3d.label_objects_3d(edge3d, connectivity=18)[1] == 1
    assert analysis3d.label_objects_3d(edge3d, connectivity=26)[1] == 1

    # Non-convex 3D U-shape merged across bottom bridge
    u_mask = np.zeros((5, 5, 5), dtype=bool)
    u_mask[1:4, 1, 1] = True
    u_mask[1:4, 1, 3] = True
    u_mask[3, 1, 1:4] = True
    lbl_u, n_u = analysis3d.label_objects_3d(u_mask, connectivity=6)
    assert n_u == 1
    assert set(np.unique(lbl_u).tolist()) == {0, 1}


def test_distance_transform_3d_exact_anisotropic(monkeypatch):
    """The NumPy passes match exact brute-force Euclidean distance."""
    monkeypatch.setitem(sys.modules, "scipy.ndimage", None)
    rng = np.random.default_rng(42)
    mask = rng.random((9, 10, 11)) > 0.3
    mask[0, :, :] = False
    mask[-1, :, :] = False
    spacing = (2.5, 0.75, 1.25)

    edt = analysis3d.distance_transform_3d(mask, spacing=spacing)
    assert edt.dtype == np.float32
    assert edt.shape == mask.shape

    # Brute-force reference over all background coordinates
    bg_coords = np.argwhere(~mask).astype(np.float64) * np.array(spacing)
    fg_coords = np.argwhere(mask)
    expected = np.zeros(mask.shape, dtype=np.float32)
    for z, y, x in fg_coords:
        pt = np.array([z * spacing[0], y * spacing[1], x * spacing[2]])
        d2 = np.sum((bg_coords - pt) ** 2, axis=1)
        expected[z, y, x] = np.float32(np.sqrt(np.min(d2)))

    np.testing.assert_array_equal(edt, expected)

    # Edge cases: all False -> 0, all True -> inf, 2D anisotropic
    assert np.all(analysis3d.distance_transform_3d(np.zeros((4, 4, 4), dtype=bool)) == 0.0)
    assert np.all(np.isinf(analysis3d.distance_transform_3d(np.ones((3, 3, 3), dtype=bool))))
    assert analysis3d.distance_transform_3d(np.empty((3, 0, 2))).shape == (3, 0, 2)

    m2d = np.ones((7, 9), dtype=bool)
    m2d[0, :] = False
    m2d[:, 0] = False
    edt2d = analysis3d.distance_transform_3d(m2d, spacing=(2.0, 0.5))
    assert edt2d.shape == (7, 9) and edt2d.dtype == np.float32
    assert np.isclose(edt2d[3, 4], 2.0, atol=1e-5)  # min(3*2.0, 4*0.5) = 2.0


@pytest.mark.parametrize("shape", [(2, 193, 3), (513, 2, 1), (1, 256, 5)])
def test_numpy_edt_long_axis_anisotropic(monkeypatch, shape):
    """Exercise both long-axis passes, including ties and lines with no background."""
    ndimage = analysis3d._scipy_ndimage()
    monkeypatch.setitem(sys.modules, "scipy.ndimage", None)
    spacing = (1.125, 0.7, 2.25)
    rng = np.random.default_rng(415)
    for mask in (np.indices(shape).sum(axis=0) % 2 == 0,
                 rng.random(shape) < 0.05, rng.random(shape) > 0.04):
        mask = mask[:, ::-1, :]
        mask.flags.writeable = False
        result = analysis3d.distance_transform_3d(mask, spacing=spacing)
        assert result.shape == shape and result.dtype == np.float32
        background = np.argwhere(~mask)
        expected = np.zeros(shape, dtype=np.float32)
        for point in np.argwhere(mask):
            deltas = (background - point) * spacing
            expected[tuple(point)] = np.sqrt(np.min(np.sum(deltas ** 2, axis=1)))
        np.testing.assert_array_equal(result, expected)
        if ndimage is not None:
            reference = ndimage.distance_transform_edt(mask, sampling=spacing)
            np.testing.assert_array_equal(result, reference.astype(np.float32))


def test_watershed_3d_separates_touching_spheres():
    """Touching 3D spheres are separated cleanly into two labeled objects."""
    zz, yy, xx = np.ogrid[:24, :24, :34]
    s1 = (zz - 12) ** 2 + (yy - 12) ** 2 + (xx - 10) ** 2 <= 6.5 ** 2
    s2 = (zz - 12) ** 2 + (yy - 12) ** 2 + (xx - 20) ** 2 <= 6.5 ** 2
    mask = s1 | s2

    # Connected components merges them into 1 object
    _, n_cc = analysis3d.label_objects_3d(mask, connectivity=6)
    assert n_cc == 1

    # Watershed separates them into 2 objects
    ws_labels, n_ws = analysis3d.watershed_3d(mask, min_distance=3.0, connectivity=6)
    assert ws_labels.dtype == np.int32
    assert n_ws == 2
    assert np.array_equal(ws_labels > 0, mask)

    rows = analysis3d.measure_objects_3d(ws_labels)
    assert len(rows) == 2
    xs = sorted(r["centroid_x"] for r in rows)
    assert xs[0] == pytest.approx(10.0, abs=0.6)
    assert xs[1] == pytest.approx(20.0, abs=0.6)

    # Large min_distance > max(EDT) returns 0 objects
    _, n_none = analysis3d.watershed_3d(mask, min_distance=15.0, connectivity=6)
    assert n_none == 0

    # Nearby peaks within min_distance (while EDT >= min_distance) merge into 1 seed
    zz2, yy2, xx2 = np.ogrid[:24, :24, :30]
    c1 = (zz2 - 12) ** 2 + (yy2 - 12) ** 2 + (xx2 - 10) ** 2 <= 8.5 ** 2
    c2 = (zz2 - 12) ** 2 + (yy2 - 12) ** 2 + (xx2 - 16) ** 2 <= 8.5 ** 2
    _, n_merged = analysis3d.watershed_3d(c1 | c2, min_distance=7.5, connectivity=6)
    assert n_merged == 1


def test_measure_objects_3d_and_results_table():
    """Volume, surface area, bbox, centroids, intensity stats, and ResultsTable export."""
    labels = np.zeros((6, 7, 8), dtype=np.int32)
    # Object 1: single voxel at (1, 2, 3)
    labels[1, 2, 3] = 1
    # Object 2: 2x2x2 cube at z=3..4, y=4..5, x=5..6
    labels[3:5, 4:6, 5:7] = 2

    intensity = np.zeros_like(labels, dtype=np.float32)
    intensity[1, 2, 3] = 50.0
    intensity[3:5, 4:6, 5:7] = 10.0
    intensity[4, 5, 6] = 90.0  # skew weighted centroid toward (4, 5, 6)

    spacing = (2.0, 0.5, 1.0)
    rows = analysis3d.measure_objects_3d(
        labels, intensity=intensity, spacing=spacing, unit="um"
    )
    assert len(rows) == 2

    r1, r2 = rows
    assert r1["label"] == 1
    assert r1["voxel_count"] == 1
    assert r1["volume"] == pytest.approx(2.0 * 0.5 * 1.0)
    assert r1["surface_area"] == pytest.approx(2.0 * (0.5 * 1.0 + 2.0 * 1.0 + 2.0 * 0.5))
    assert r1["centroid_z"] == pytest.approx(1.0)
    assert r1["centroid_y"] == pytest.approx(2.0)
    assert r1["centroid_x"] == pytest.approx(3.0)
    assert r1["bbox"] == (1, 2, 3, 2, 3, 4)
    assert r1["mean"] == pytest.approx(50.0)
    assert r1["std"] == pytest.approx(0.0)
    assert r1["min"] == pytest.approx(50.0)
    assert r1["max"] == pytest.approx(50.0)
    assert r1["integrated_density"] == pytest.approx(50.0)

    assert r2["label"] == 2
    assert r2["voxel_count"] == 8
    assert r2["volume"] == pytest.approx(8.0)
    # 2x2x2 cube has 4 exposed faces on each of the 6 sides -> 4*area_z*2 + 4*area_y*2 + 4*area_x*2
    expected_sa2 = 8.0 * (0.5 * 1.0 + 2.0 * 1.0 + 2.0 * 0.5)
    assert r2["surface_area"] == pytest.approx(expected_sa2)
    assert r2["centroid_z"] == pytest.approx(3.5)
    assert r2["centroid_y"] == pytest.approx(4.5)
    assert r2["centroid_x"] == pytest.approx(5.5)
    assert r2["weighted_centroid_z"] > r2["centroid_z"]
    assert r2["weighted_centroid_y"] > r2["centroid_y"]
    assert r2["weighted_centroid_x"] > r2["centroid_x"]
    assert r2["integrated_density"] == pytest.approx(7 * 10.0 + 90.0)
    assert r2["min"] == pytest.approx(10.0)
    assert r2["max"] == pytest.approx(90.0)

    rt = analysis3d.objects_3d_to_results_table(rows, show=True)
    assert rt.size() == 2
    assert analyzer.get_results_table() is rt
    dicts = api.results_to_dicts(rt)
    assert dicts[0]["voxel_count"] == 1.0
    assert dicts[1]["bbox_x1"] == 7.0
    assert dicts[1]["unit"] == "um"


@pytest.mark.parametrize(
    "dtype,ids",
    [
        (np.uint32, [1, 2, 3, 2**31 - 1, 2**31, 2**31 + 1]),
        (np.int64, [1, 2**32 + 1, 2**63 - 1]),
        (np.uint64, [1, 2**31 + 1, 2**32 + 1, 2**53 - 1, 2**53, 2**53 + 1, 2**64 - 1]),
    ],
)
def test_integer_labels_survive_analysis_and_results_table(dtype, ids, tmp_path):
    labels = np.array([*ids[::-1], 0, 1], dtype=dtype).reshape(1, 1, -1)
    output, rows = api.analyze_objects_3d(labels, is_labels=True, show=True)
    assert output.dtype == labels.dtype
    np.testing.assert_array_equal(output, labels)
    assert rows == analysis3d.measure_objects_3d(labels) == api.measure_objects_3d(labels)
    assert all(type(row["label"]) is int for row in rows)
    assert [row["label"] for row in rows] == ids
    assert [row["voxel_count"] for row in rows] == [2] + [1] * (len(ids) - 1)
    rt = analyzer.get_results_table()
    assert rt.size() == len(ids)
    expected = [str(label) for label in ids]
    assert [rt.get_string_value("label", i) for i in range(rt.size())] == expected
    assert [rt.get_string_value("Label", i) for i in range(rt.size())] == expected
    for i, label in enumerate(ids):
        if label < 2**31:
            assert rt.get_value("label", i) == label
    assert [int(row["label"]) for row in api.results_to_dicts(rt)] == ids

    path = tmp_path / "objects.csv"
    rt.save_as(path)
    with path.open(encoding="ascii", newline="") as stream:
        assert [row["label"] for row in csv.DictReader(stream)] == expected


@pytest.mark.parametrize("dtype", [np.float64, np.bool_, np.complex128, object])
def test_analyze_objects_rejects_non_integer_labels(dtype):
    labels = np.array([[1.1, 1.9]], dtype=dtype)
    with pytest.raises(ValueError, match="integer dtype"):
        api.analyze_objects_3d(labels, is_labels=True)


def _gaussian_blob_2d(h: int, w: int, cy: float, cx: float, sigma: float = 3.0) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    return 1000.0 * np.exp(-((yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * sigma * sigma))


def _gaussian_blob_3d(
    d: int, h: int, w: int, cz: float, cy: float, cx: float, sigma: float = 2.2
) -> np.ndarray:
    zz, yy, xx = np.mgrid[0:d, 0:h, 0:w].astype(np.float64)
    return 1000.0 * np.exp(
        -((zz - cz) ** 2 + (yy - cy) ** 2 + (xx - cx) ** 2) / (2.0 * sigma * sigma)
    )


def test_estimate_shift_and_apply_shift_2d_and_3d_subpixel():
    """Subpixel 2D & 3D shift estimation and dtype-preserving apply_shift alignment."""
    ref2d = _gaussian_blob_2d(48, 48, 22.0, 24.0)
    mov2d = _gaussian_blob_2d(48, 48, 24.3, 20.6)  # shifted (+2.3, -3.4) from ref
    dy, dx = registration.estimate_shift(ref2d, mov2d, upsample_factor=10)
    assert dy == pytest.approx(-2.3, abs=0.12)
    assert dx == pytest.approx(3.4, abs=0.12)

    aligned2d = registration.apply_shift(mov2d.astype(np.float32), (dy, dx))
    assert aligned2d.dtype == np.float32
    assert np.corrcoef(ref2d.ravel(), aligned2d.ravel())[0, 1] > 0.999

    # 3D subpixel shift
    ref3d = _gaussian_blob_3d(20, 24, 24, 10.0, 12.0, 12.0)
    mov3d = _gaussian_blob_3d(20, 24, 24, 11.4, 10.7, 13.2)
    dz, dy3, dx3 = registration.estimate_shift(ref3d, mov3d, upsample_factor=10)
    assert dz == pytest.approx(-1.4, abs=0.15)
    assert dy3 == pytest.approx(1.3, abs=0.15)
    assert dx3 == pytest.approx(-1.2, abs=0.15)

    # Integer dtype preservation & exact integer shift + border modes
    u16 = np.rint(ref2d).astype(np.uint16)
    shifted_u16 = registration.apply_shift(u16, (2.0, -3.0), border_mode="constant", fill_value=0)
    assert shifted_u16.dtype == np.uint16
    assert np.array_equal(shifted_u16[2:, :-3], u16[:-2, 3:])

    for mode in ("nearest", "reflect", "mirror", "wrap"):
        out_m = registration.apply_shift(u16, (1.5, -0.5), border_mode=mode)
        assert out_m.dtype == np.uint16 and out_m.shape == u16.shape

    # Constant array returns zero shift
    const = np.full((16, 16), 42.0)
    assert registration.estimate_shift(const, const) == (0.0, 0.0)


def test_register_stack_multichannel_and_metadata_preservation():
    """register_stack aligns multi-channel hyperstacks identically across channels and preserves metadata."""
    nT, nZ, nC, H, W = 4, 1, 2, 48, 48
    drifts = [(0.0, 0.0), (1.5, -2.0), (3.0, -1.0), (-1.2, 2.5)]
    cube = np.zeros((nT, nZ, nC, H, W), dtype=np.uint16)
    for t, (dy, dx) in enumerate(drifts):
        ch0 = _gaussian_blob_2d(H, W, 24.0 + dy, 24.0 + dx, sigma=3.0)
        ch1 = _gaussian_blob_2d(H, W, 16.0 + dy, 30.0 + dx, sigma=2.5)
        cube[t, 0, 0] = np.rint(ch0).astype(np.uint16)
        cube[t, 0, 1] = np.rint(ch1).astype(np.uint16)

    cal = Calibration()
    cal.pixel_width = 0.25
    cal.pixel_height = 0.25
    cal.pixel_depth = 1.0
    cal.frame_interval = 2.0
    cal.set_unit("um")
    cal.set_time_unit("sec")

    lut_g = Lut(np.stack([np.zeros(256, np.uint8), np.arange(256, dtype=np.uint8), np.zeros(256, np.uint8)], axis=1), min=0.0, max=1000.0)
    lut_m = Lut(np.stack([np.arange(256, dtype=np.uint8), np.zeros(256, np.uint8), np.arange(256, dtype=np.uint8)], axis=1), min=0.0, max=1000.0)

    imp = ImagePlus("drift_hyper", ArrayPlanes(cube), image_type=GRAY16, luts=[lut_g, lut_m], calibration=cal, composite=True)
    imp.display_mode = composite_image.COMPOSITE
    imp.custom_luts = True
    imp.open_as_hyperstack = True
    imp.set_prop("OME.ChannelNames", "GFP\nmCherry")

    for ref_mode in ("first", "previous", "mean"):
        aligned, shifts = registration.register_stack(
            imp, reference=ref_mode, channel=2, upsample_factor=10
        )
        assert len(shifts) == nT
        assert aligned.planes.shape == cube.shape
        assert aligned.image_type == GRAY16
        assert aligned.composite is True
        assert aligned.display_mode == composite_image.COMPOSITE
        assert aligned.custom_luts is True
        assert aligned.open_as_hyperstack is True
        assert aligned.calibration.pixel_width == pytest.approx(0.25)
        assert aligned.calibration.frame_interval == pytest.approx(2.0)
        assert aligned.calibration.unit == "µm"
        assert aligned.get_prop("OME.ChannelNames") == "GFP\nmCherry"
        assert np.array_equal(aligned.luts[0].palette, lut_g.palette)
        assert np.array_equal(aligned.luts[1].palette, lut_m.palette)

        if ref_mode in ("first", "previous"):
            assert shifts[0] == (0.0, 0.0)
            for t, (dy, dx) in enumerate(drifts):
                assert shifts[t][0] == pytest.approx(-dy, abs=0.15)
                assert shifts[t][1] == pytest.approx(-dx, abs=0.15)

        # Channel 0 (not used for estimation) must also be aligned across all frames!
        aligned_arr = api.to_numpy(aligned, hyperstack=True)
        for t in range(1, nT):
            corr_ch0 = np.corrcoef(aligned_arr[0, 0, 0].ravel(), aligned_arr[t, 0, 0].ravel())[0, 1]
            assert corr_ch0 > 0.995


def test_register_stack_rgb_stack():
    """register_stack also supports COLOR_RGB stacks."""
    rgb = np.zeros((3, 32, 32, 3), dtype=np.uint8)
    for t, (dy, dx) in enumerate(((0, 0), (2, -1), (-1, 2))):
        blob = np.clip(_gaussian_blob_2d(32, 32, 16 + dy, 16 + dx, sigma=2.5) * 0.25, 0, 255).astype(np.uint8)
        rgb[t, ..., 0] = blob
        rgb[t, ..., 1] = blob // 2
    imp = api.from_numpy(rgb, title="rgb_drift", rgb=True)
    aligned, shifts = registration.register_stack(imp, reference="first", upsample_factor=5)
    assert aligned.image_type == COLOR_RGB
    assert len(shifts) == 3
    assert shifts[1][0] == pytest.approx(-2.0, abs=0.25)
    assert shifts[1][1] == pytest.approx(1.0, abs=0.25)


def test_public_api_wrappers_end_to_end():
    """pyfiji.api exposes all 6 wrappers and honors ImagePlus calibration."""
    for sym in (
        "label_objects_3d",
        "distance_transform_3d",
        "watershed_3d",
        "analyze_objects_3d",
        "estimate_shift",
        "register_stack",
    ):
        assert sym in api.__all__
        assert callable(getattr(api, sym))

    zz, yy, xx = np.ogrid[:16, :16, :24]
    m1 = (zz - 8) ** 2 + (yy - 8) ** 2 + (xx - 7) ** 2 <= 4.5 ** 2
    m2 = (zz - 8) ** 2 + (yy - 8) ** 2 + (xx - 15) ** 2 <= 4.5 ** 2
    mask = m1 | m2

    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.pixel_depth = 2.0
    cal.set_unit("um")
    imp_mask = api.from_numpy(mask, title="mask3d", calibration=cal)
    imp_int = api.from_numpy(mask.astype(np.float32) * 100.0, title="int3d", calibration=cal)

    labels_cc, n_cc = api.label_objects_3d(imp_mask, connectivity=6)
    assert n_cc == 1 and labels_cc.dtype == np.int32

    edt = api.distance_transform_3d(imp_mask)
    assert edt.dtype == np.float32 and edt.shape == mask.shape

    _ws_labels, n_ws = api.watershed_3d(imp_mask, min_distance=2.0)
    assert n_ws == 2

    labels_out, rows = api.analyze_objects_3d(
        imp_mask, intensity=imp_int, watershed=True, min_distance=2.0, show=True
    )
    assert labels_out.shape == mask.shape
    assert len(rows) == 2
    assert rows[0]["unit"] == "µm"
    assert rows[0]["volume"] == pytest.approx(rows[0]["voxel_count"] * (2.0 * 0.5 * 0.5))
    assert analyzer.get_results_table().size() == 2

    ref = _gaussian_blob_2d(32, 32, 16.0, 16.0)
    mov = _gaussian_blob_2d(32, 32, 17.5, 14.5)
    dy, dx = api.estimate_shift(api.from_numpy(ref), api.from_numpy(mov), upsample_factor=10)
    assert dy == pytest.approx(-1.5, abs=0.15)
    assert dx == pytest.approx(1.5, abs=0.15)

    stack = np.stack([ref, mov], axis=0).astype(np.float32)
    imp_stack = api.from_numpy(stack, title="stack2d")
    aligned_imp, shifts = api.register_stack(imp_stack, reference="first", show=True)
    assert len(shifts) == 2
    assert api.active_image() is aligned_imp


def test_monotone_edt_overflow_keeps_packed_search_linear(monkeypatch):
    n = 2048
    lines = np.full((2, n), np.inf)
    lines[0, [1, n - 2]] = 1.79e308
    lines[1, n // 2] = 0
    d2 = np.full(n, np.inf)
    d2[:2] = [0, 1e306]
    repeat = np.repeat

    def bounded_repeat(indices, counts):
        assert counts.sum() <= 2 * lines.size
        return repeat(indices, counts)

    monkeypatch.setattr(np, "repeat", bounded_repeat)
    with np.errstate(over="raise"):
        result = analysis3d._monotone_edt(lines, d2)
    expected = lines.copy()
    expected[1, [n // 2 - 1, n // 2 + 1]] = 1e306
    np.testing.assert_array_equal(result, expected)


def test_numpy_edt_huge_spacing_preserves_finite_distances(monkeypatch):
    monkeypatch.setattr(analysis3d, "_scipy_ndimage", lambda: None)
    with np.errstate(over="raise", invalid="raise"):
        result = analysis3d.distance_transform_3d(np.array([[1, 1], [0, 0]]), spacing=(1.0, 1e154))
    np.testing.assert_array_equal(result, [[1, 1], [0, 0]])


def test_numpy_edt_bounds_small_volume_batches(monkeypatch):
    monkeypatch.setattr(analysis3d, "_scipy_ndimage", lambda: None)
    transform = analysis3d._binary_1d_sq_edt_last_axis

    def bounded_transform(fg, step, inf_val):
        assert fg.size <= 16384
        return transform(fg, step, inf_val)

    monkeypatch.setattr(analysis3d, "_binary_1d_sq_edt_last_axis", bounded_transform)
    mask = np.ones((16, 64, 64), dtype=bool)
    mask[:, :, ::2] = False
    np.testing.assert_array_equal(analysis3d.distance_transform_3d(mask), mask)


@pytest.mark.parametrize("dtype", [np.int64, np.uint64])
def test_z_attenuation_saturates_at_exact_integer_limits(dtype):
    info = np.iinfo(dtype)
    # Median gain of two saturates the endpoints while preserving interior values.
    volume = np.array([[[4, 4, 4, 4, 4]], [[info.min, 1, 2, 3, info.max]]], dtype=dtype)
    corrected = optics.correct_z_attenuation(volume, method="median")
    np.testing.assert_array_equal(corrected[1, 0], np.array([info.min, 2, 4, 6, info.max], dtype=dtype))


def test_w3_1_verifier_analysis3d_edge_cases(monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "scipy.ndimage", None)

    # 1. Non-canonical boolean views (e.g. uint8 255 or 2 viewed as bool) must label cleanly.
    for val in (2, 255):
        m = np.array([[0, val, 0]], dtype=np.uint8).view(bool)
        labels, n = analysis3d.label_objects_3d(m)
        assert n == 1
        np.testing.assert_array_equal(labels, np.array([[0, 1, 0]], dtype=np.int32))

    # 2. _monotone_edt overflow at midpoint must not discard finite sites.
    lines = np.array([[np.inf, 1.79e308, np.inf, np.inf, np.inf]], dtype=np.float64)
    d2 = 1e306 * np.arange(5.0, dtype=np.float64) ** 2
    out = analysis3d._monotone_edt(lines, d2)
    assert out[0, 1] == 1.79e308

    # 3. _binary_1d_sq_edt_last_axis handles integer step and strict over="raise".
    sq_int = analysis3d._binary_1d_sq_edt_last_axis(np.array([[False, True]]), 1, 1e20)
    np.testing.assert_array_equal(sq_int, np.array([[0.0, 1.0]]))
    with np.errstate(over="raise"):
        edt = analysis3d.distance_transform_3d(
            np.array([[1] * 5, [0] * 5]), spacing=(1.0, 2.1e153)
        )
    np.testing.assert_array_equal(edt, np.array([[1.0] * 5, [0.0] * 5], dtype=np.float32))
