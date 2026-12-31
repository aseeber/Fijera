"""Comprehensive tests for `pyfiji.ext.volumes` (B40-4)."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import volumes
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import grayscale


def _make_calibrated_stack(
    arr_3d: np.ndarray,
    *,
    image_type: int,
    pixel_depth: float = 2.0,
    pixel_height: float = 0.5,
    pixel_width: float = 0.5,
    title: str = "vol3d",
) -> ImagePlus:
    """Create a calibrated 3D `ImagePlus` stack with custom LUTs and metadata."""
    planes = ArrayPlanes(arr_3d[np.newaxis, :, np.newaxis, :, :])
    imp = ImagePlus(title, planes, image_type=image_type)
    cal = Calibration(
        pixel_width=pixel_width,
        pixel_height=pixel_height,
        pixel_depth=pixel_depth,
        value_unit="Photons",
    )
    cal.set_unit("um")
    imp.set_calibration(cal)
    imp.luts = [grayscale()]
    imp.luts[0].min = 10.0
    imp.luts[0].max = 240.0
    imp.set_prop("batch", "b40-4")
    imp.set_property("Info", "volumes-test")
    imp.slice_labels = [f"z={i}" for i in range(arr_3d.shape[0])]
    return imp


def test_display_free_import_pyside6_blocked_subprocess():
    """Importing `pyfiji.ext.volumes` succeeds with `sys.modules['PySide6'] = None`."""
    env = os.environ.copy()
    code = (
        "import sys; "
        "sys.modules['PySide6'] = None; "
        "import pyfiji.ext.volumes as vols; "
        "assert hasattr(vols, 'resample_volume_3d'); "
        "assert hasattr(vols, 'reslice_oblique_3d')"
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


def test_lf_only_bytes_on_write_set():
    """Both B40-4 files use LF-only line endings with zero CRLF bytes on disk."""
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    for rel in ("src/pyfiji/ext/volumes.py", "tests/test_volumes_b40.py"):
        raw = (repo_root / rel).read_bytes()
        assert b"\r\n" not in raw, f"CRLF bytes found in {rel}"


@pytest.mark.parametrize("z", [2, [2], slice(2, 3), slice(2, 3, 4)])
def test_slice_hyperstack_single_plane_preserves_voxel_volume(z):
    from pyfiji import api

    imp = _make_calibrated_stack(np.ones((4, 2, 2), dtype=np.uint8), image_type=GRAY8)
    sub = volumes.slice_hyperstack(imp, z=z)
    assert sub.calibration.pixel_depth == 2.0
    _, (row,) = api.analyze_objects_3d(sub, is_labels=True)
    assert row["centroid_phys_z"] == 4.0
    assert row["volume"] == 2.0


def test_slice_hyperstack_single_frame_preserves_frame_interval():
    imp = volumes.numpy_to_image_axes(
        np.ones((4, 2, 2), dtype=np.uint8), axes="TYX", calibration={"frame_interval": 2.5}
    )
    sub = volumes.slice_hyperstack(imp, t=slice(2, 3, 4))
    assert sub.calibration.frame_interval == 2.5


def test_resample_volume_3d_modes_and_calibration():
    """resample_volume_3d supports scale_factors, output_shape, target_spacing, and ImagePlus calibration."""
    # Linear ramp test: trilinear resampling recovers exact interior linear values
    zz, yy, xx = np.mgrid[0:8, 0:10, 0:12].astype(np.float64)
    ramp = 3.0 * zz + 2.0 * yy + 5.0 * xx + 1.0

    up = volumes.resample_volume_3d(ramp, scale_factors=(2.0, 2.0, 2.0), order=1)
    assert up.shape == (16, 20, 24)
    assert up.dtype == np.float64
    oz = (np.arange(16) + 0.5) * 0.5 - 0.5
    oy = (np.arange(20) + 0.5) * 0.5 - 0.5
    ox = (np.arange(24) + 0.5) * 0.5 - 0.5
    expected_interior = (
        3.0 * oz[2:14, None, None]
        + 2.0 * oy[None, 2:18, None]
        + 5.0 * ox[None, None, 2:22]
        + 1.0
    )
    np.testing.assert_allclose(up[2:14, 2:18, 2:22], expected_interior, atol=1e-11)

    # output_shape and nearest-neighbor order=0
    lbl = np.zeros((4, 6, 6), dtype=np.int32)
    lbl[1:3, 2:4, 2:4] = 7
    res_lbl = volumes.resample_volume_3d(lbl, output_shape=(8, 12, 12), order=0)
    assert res_lbl.shape == (8, 12, 12)
    assert res_lbl.dtype == np.int32
    assert set(np.unique(res_lbl).tolist()) == {0, 7}

    # Constant boundary mode
    ones = np.ones((4, 4, 4), dtype=np.float32)
    const_res = volumes.resample_volume_3d(
        ones, scale_factors=(2.0, 1.0, 1.0), order=1, mode="constant", cval=-5.0
    )
    assert const_res.dtype == np.float32
    assert float(const_res[0, 2, 2]) < 1.0  # blended with cval=-5.0 at edge

    # target_spacing on calibrated ImagePlus updates Calibration inversely with scale
    arr16 = np.arange(8 * 10 * 12, dtype=np.uint16).reshape(8, 10, 12)
    imp = _make_calibrated_stack(
        arr16,
        image_type=GRAY16,
        pixel_depth=2.0,
        pixel_height=0.5,
        pixel_width=0.5,
        title="cal_stack",
    )
    imp_sp = volumes.resample_volume_3d(imp, target_spacing=(1.0, 1.0, 1.0), order=1)
    assert isinstance(imp_sp, ImagePlus)
    assert imp_sp.image_type == GRAY16
    assert imp_sp.planes.shape == (1, 16, 1, 5, 6)
    assert imp_sp.calibration.pixel_depth == pytest.approx(1.0)
    assert imp_sp.calibration.pixel_height == pytest.approx(1.0)
    assert imp_sp.calibration.pixel_width == pytest.approx(1.0)
    assert imp_sp.calibration.unit == "\u00b5m"
    assert imp_sp.calibration.value_unit == "Photons"
    assert imp_sp.get_prop("batch") == "b40-4"
    assert imp_sp.get_property("Info") == "volumes-test"
    assert imp_sp.luts[0].min == pytest.approx(10.0)
    assert imp_sp.luts[0].max == pytest.approx(240.0)

    # scale_factors on ImagePlus updates Calibration inversely
    imp_sc = volumes.resample_volume_3d(imp, scale_factors=(4.0, 1.0, 2.0), order=1)
    assert imp_sc.planes.shape == (1, 32, 1, 10, 24)
    assert imp_sc.calibration.pixel_depth == pytest.approx(0.5)
    assert imp_sc.calibration.pixel_height == pytest.approx(0.5)
    assert imp_sc.calibration.pixel_width == pytest.approx(0.25)

    # output_shape on ImagePlus updates Calibration inversely
    imp_os = volumes.resample_volume_3d(imp, output_shape=(16, 20, 24), order=1)
    assert imp_os.planes.shape == (1, 16, 1, 20, 24)
    assert imp_os.calibration.pixel_depth == pytest.approx(1.0)
    assert imp_os.calibration.pixel_height == pytest.approx(0.25)
    assert imp_os.calibration.pixel_width == pytest.approx(0.25)


def test_make_isotropic_3d_ellipsoid_becomes_spherical_and_updates_calibration():
    """Anisotropic ellipsoid becomes spherical after make_isotropic_3d with pw == ph == pd."""
    dz, dy, dx = 2.0, 0.5, 0.5
    nz, ny, nx = 16, 48, 48
    cz, cy, cx = (nz - 1) / 2.0, (ny - 1) / 2.0, (nx - 1) / 2.0
    radius_um = 8.0

    zz, yy, xx = np.mgrid[0:nz, 0:ny, 0:nx].astype(np.float64)
    dist2 = ((zz - cz) * dz) ** 2 + ((yy - cy) * dy) ** 2 + ((xx - cx) * dx) ** 2
    ellipsoid = (dist2 <= radius_um**2).astype(np.uint8) * 200

    # Check raw ellipsoid is compressed along Z in voxel coordinates
    z_coords, y_coords, x_coords = np.nonzero(ellipsoid > 100)
    z_span_raw = int(z_coords.max() - z_coords.min() + 1)
    y_span_raw = int(y_coords.max() - y_coords.min() + 1)
    x_span_raw = int(x_coords.max() - x_coords.min() + 1)
    assert y_span_raw == x_span_raw
    assert z_span_raw * 3 < y_span_raw  # 4x anisotropic in voxel units

    # Raw ndarray -> spherical
    iso_arr = volumes.make_isotropic_3d(ellipsoid, voxel_size=(dz, dy, dx), order=1)
    assert iso_arr.shape == (64, 48, 48)
    iz, iy, ix = np.nonzero(iso_arr > 100)
    z_span_iso = int(iz.max() - iz.min() + 1)
    y_span_iso = int(iy.max() - iy.min() + 1)
    x_span_iso = int(ix.max() - ix.min() + 1)
    assert abs(z_span_iso - y_span_iso) <= 1
    assert abs(y_span_iso - x_span_iso) <= 1

    # Calibrated ImagePlus -> spherical and Calibration updated to (target, target, target)
    imp = _make_calibrated_stack(
        ellipsoid,
        image_type=GRAY8,
        pixel_depth=dz,
        pixel_height=dy,
        pixel_width=dx,
        title="ellipsoid",
    )
    iso_imp = volumes.make_isotropic_3d(imp)
    assert isinstance(iso_imp, ImagePlus)
    assert iso_imp.image_type == GRAY8
    assert iso_imp.planes.shape == (1, 64, 1, 48, 48)
    cal = iso_imp.calibration
    assert cal.pixel_width == pytest.approx(0.5)
    assert cal.pixel_height == pytest.approx(0.5)
    assert cal.pixel_depth == pytest.approx(0.5)
    assert cal.pixel_width == cal.pixel_height == cal.pixel_depth
    assert cal.unit == "\u00b5m"

    # Explicit target_voxel_size
    iso_1um = volumes.make_isotropic_3d(imp, target_voxel_size=1.0)
    assert iso_1um.planes.shape == (1, 32, 1, 24, 24)
    assert iso_1um.calibration.pixel_width == pytest.approx(1.0)
    assert iso_1um.calibration.pixel_height == pytest.approx(1.0)
    assert iso_1um.calibration.pixel_depth == pytest.approx(1.0)


def test_extract_ortho_slices_and_compose_ortho_view():
    """extract_ortho_slices and compose_ortho_view place panels, gaps, and crosshairs accurately."""
    vol = np.zeros((10, 14, 18), dtype=np.uint8)
    for z in range(10):
        vol[z, :, :] = 10 + z * 10
    vol[3, 5, 7] = 220

    # Non-isotropic extraction at explicit position
    ortho = volumes.extract_ortho_slices(vol, position=(3, 5, 7), isotropic=False)
    assert isinstance(ortho, volumes.OrthoSlices)
    assert (ortho.z_index, ortho.y_index, ortho.x_index) == (3, 5, 7)
    assert ortho.xy.shape == (14, 18)
    assert ortho.xz.shape == (10, 18)
    assert ortho.yz.shape == (14, 10)
    assert int(ortho.xy[5, 7]) == 220
    assert int(ortho.xz[3, 7]) == 220
    assert int(ortho.yz[5, 3]) == 220

    # Default center position
    ortho_center = volumes.extract_ortho_slices(vol)
    assert (ortho_center.z_index, ortho_center.y_index, ortho_center.x_index) == (5, 7, 9)

    # Composite view without crosshair
    comp_no_ch = volumes.compose_ortho_view(
        vol,
        position=(3, 5, 7),
        gap=4,
        crosshair=False,
        isotropic=False,
        gap_value=77.0,
    )
    assert comp_no_ch.shape == (14 + 4 + 10, 18 + 4 + 10)
    assert comp_no_ch.dtype == np.uint8
    np.testing.assert_array_equal(comp_no_ch[0:14, 0:18], ortho.xy)
    np.testing.assert_array_equal(comp_no_ch[0:14, 22:32], ortho.yz)
    np.testing.assert_array_equal(comp_no_ch[18:28, 0:18], ortho.xz)
    # Gap strips and bottom-right corner equal gap_value
    assert np.all(comp_no_ch[0:14, 18:22] == 77)
    assert np.all(comp_no_ch[14:18, :] == 77)
    assert np.all(comp_no_ch[18:28, 18:32] == 77)

    # Composite view with crosshair marks lines inside panels without touching gap
    comp_ch = volumes.compose_ortho_view(
        vol,
        position=(3, 5, 7),
        gap=4,
        crosshair=True,
        isotropic=False,
        gap_value=77.0,
    )
    assert np.all(comp_ch[14:18, :] == 77)  # gap untouched
    assert np.all(comp_ch[5, 0:18] == 255)  # XY horizontal crosshair
    assert np.all(comp_ch[0:14, 7] == 255)  # XY vertical crosshair
    assert np.all(comp_ch[5, 22:32] == 255)  # YZ horizontal crosshair
    assert np.all(comp_ch[0:14, 22 + 3] == 255)  # YZ vertical crosshair
    assert np.all(comp_ch[18 + 3, 0:18] == 255)  # XZ horizontal crosshair
    assert np.all(comp_ch[18:28, 7] == 255)  # XZ vertical crosshair

    # Calibrated ImagePlus with isotropic=True rescales Z and preserves ImagePlus type
    imp = _make_calibrated_stack(
        vol, image_type=GRAY8, pixel_depth=2.0, pixel_height=1.0, pixel_width=1.0
    )
    view_imp = volumes.compose_ortho_view(imp, gap=3, crosshair=True, isotropic=True)
    assert isinstance(view_imp, ImagePlus)
    assert view_imp.image_type == GRAY8
    # Z=10 with dz=2.0 -> Z_iso=20
    assert view_imp.planes.shape == (1, 1, 1, 14 + 3 + 20, 18 + 3 + 20)
    assert view_imp.calibration.pixel_width == pytest.approx(1.0)

    # COLOR_RGB ImagePlus support
    rgb_u32 = np.full((6, 8, 10), 0xFF203040, dtype=np.uint32)
    rgb_u32[2, 4, 5] = 0xFFFF0000
    rgb_imp = _make_calibrated_stack(
        rgb_u32, image_type=COLOR_RGB, pixel_depth=1.0, pixel_height=1.0, pixel_width=1.0
    )
    rgb_view = volumes.compose_ortho_view(rgb_imp, gap=2, crosshair=True, isotropic=True)
    assert isinstance(rgb_view, ImagePlus)
    assert rgb_view.image_type == COLOR_RGB
    assert rgb_view.planes.shape == (1, 1, 1, 8 + 2 + 6, 10 + 2 + 6)


def test_project_volume_3d_angles_axes_and_modes():
    """project_volume_3d projects accurately at 0, 45, and 90 degrees across modes and axes."""
    vol = np.zeros((24, 24, 24), dtype=np.float64)
    # Two bright beads aligned along Z at (y=12, x=12): z=5 and z=19
    vol[4:7, 11:14, 11:14] = 100.0
    vol[18:21, 11:14, 11:14] = 200.0

    # At 0 deg around Y: beads overlap at center -> single peak, matches exact Z-max
    p0 = volumes.project_volume_3d(vol, angle_deg=0.0, axis="y", mode="max")
    assert p0.shape == (24, 24)
    np.testing.assert_allclose(p0, np.max(vol, axis=0))
    assert float(p0[12, 12]) == pytest.approx(200.0)
    # Only one central peak row at y=12
    assert int(np.sum(p0[12, :] > 50.0)) == 3

    # At 45 deg around Y: beads separate horizontally into two distinct peaks
    p45 = volumes.project_volume_3d(vol, angle_deg=45.0, axis="y", mode="max")
    assert p45.shape[0] == 24 and p45.shape[1] >= 24
    row_mid = p45[12, :]
    cx45 = p45.shape[1] // 2
    assert float(np.max(row_mid[: cx45 - 2])) > 50.0
    assert float(np.max(row_mid[cx45 + 2 :])) > 50.0
    assert float(row_mid[cx45]) < 10.0

    # At 90 deg around Y: beads reach full ~14-px separation along horizontal axis
    p90 = volumes.project_volume_3d(vol, angle_deg=90.0, axis="y", mode="max")
    assert p90.shape == (24, 24)
    row90 = p90[12, :]
    assert float(np.max(row90[:10])) > 90.0
    assert float(np.max(row90[14:])) > 190.0
    assert float(row90[12]) == pytest.approx(0.0)

    # All projection modes at 0 deg match numpy reductions
    for mode, np_fn in (
        ("max", np.max),
        ("min", np.min),
        ("sum", np.sum),
        ("mean", np.mean),
        ("std", np.std),
    ):
        res = volumes.project_volume_3d(vol, angle_deg=0.0, axis="x", mode=mode)
        np.testing.assert_allclose(res, np_fn(vol, axis=0), rtol=1e-12, atol=1e-12)

    # Rotation around X and Z axes
    px90 = volumes.project_volume_3d(vol, angle_deg=90.0, axis="x", mode="max")
    assert px90.shape == (24, 24)
    assert float(np.max(px90[:10, 12])) > 90.0
    assert float(np.max(px90[14:, 12])) > 190.0

    pz90 = volumes.project_volume_3d(vol, angle_deg=90.0, axis="z", mode="max")
    assert pz90.shape == (24, 24)
    assert float(pz90[11, 11]) > 150.0

    # ImagePlus support (GRAY16 -> GRAY16 for max, GRAY32 for mean)
    u16 = (vol > 0).astype(np.uint16) * 500
    imp = _make_calibrated_stack(
        u16, image_type=GRAY16, pixel_depth=1.0, pixel_height=1.0, pixel_width=1.0
    )
    imp_max = volumes.project_volume_3d(imp, angle_deg=45.0, axis="y", mode="max")
    assert isinstance(imp_max, ImagePlus)
    assert imp_max.image_type == GRAY16

    imp_mean = volumes.project_volume_3d(imp, angle_deg=45.0, axis="y", mode="mean")
    assert isinstance(imp_mean, ImagePlus)
    assert imp_mean.image_type == GRAY32


@pytest.mark.parametrize(
    "cmap",
    ("fire", "viridis", "rainbow", "cyan_magenta", "cool"),
)
def test_depth_coded_projection_colormaps_and_imageplus(cmap: str):
    """depth_coded_projection separates shallow vs deep objects across all colormaps and returns COLOR_RGB."""
    vol = np.zeros((12, 16, 20), dtype=np.uint16)
    # Shallow object at z=0, left side
    vol[0, 4:8, 3:7] = 1000
    # Deep object at z=11, right side
    vol[11, 4:8, 13:17] = 1000

    rgb = volumes.depth_coded_projection(vol, colormap=cmap, mode="max")
    assert rgb.shape == (16, 20, 3)
    assert rgb.dtype == np.uint8

    shallow_px = rgb[5, 4]
    deep_px = rgb[5, 14]
    bg_px = rgb[0, 0]

    assert np.array_equal(bg_px, np.array([0, 0, 0], dtype=np.uint8))
    assert int(np.sum(shallow_px)) > 0
    assert int(np.sum(deep_px)) > 0
    # Distinct RGB signatures for z=0 vs z=11
    color_diff = int(np.sum(np.abs(shallow_px.astype(np.int32) - deep_px.astype(np.int32))))
    assert color_diff > 100

    # ImagePlus -> COLOR_RGB ImagePlus preserving calibration
    imp = _make_calibrated_stack(
        vol, image_type=GRAY16, pixel_depth=2.0, pixel_height=0.5, pixel_width=0.5
    )
    rgb_imp = volumes.depth_coded_projection(imp, colormap=cmap, mode="max")
    assert isinstance(rgb_imp, ImagePlus)
    assert rgb_imp.image_type == COLOR_RGB
    assert rgb_imp.planes.shape == (1, 1, 1, 16, 20)
    assert rgb_imp.calibration.pixel_height == pytest.approx(0.5)
    assert rgb_imp.calibration.pixel_width == pytest.approx(0.5)
    assert rgb_imp.calibration.unit == "\u00b5m"

    # Unpack COLOR_RGB plane and verify it matches ndarray result
    u32_plane = rgb_imp.planes.plane(0, 0, 0)
    unpacked = np.stack(
        [
            ((u32_plane >> 16) & 0xFF).astype(np.uint8),
            ((u32_plane >> 8) & 0xFF).astype(np.uint8),
            (u32_plane & 0xFF).astype(np.uint8),
        ],
        axis=-1,
    )
    np.testing.assert_array_equal(unpacked, rgb)


def test_depth_coded_projection_mean_and_sum_modes():
    """depth_coded_projection supports mean and sum modes cleanly."""
    vol = np.zeros((8, 10, 10), dtype=np.float32)
    vol[1, 2:4, 2:4] = 10.0
    vol[6, 6:8, 6:8] = 10.0

    for mode in ("mean", "sum"):
        rgb = volumes.depth_coded_projection(vol, colormap="viridis", mode=mode)
        assert rgb.shape == (10, 10, 3)
        assert rgb.dtype == np.uint8
        assert not np.array_equal(rgb[2, 2], rgb[6, 6])
        assert np.array_equal(rgb[0, 9], np.array([0, 0, 0], dtype=np.uint8))


def test_reslice_oblique_3d_recovers_tilted_and_cardinal_planes():
    """reslice_oblique_3d recovers both cardinal slices and an arbitrary tilted 3D plane."""
    # 1. Cardinal XY slice through z=7
    vol_grad = np.arange(15 * 20 * 24, dtype=np.float64).reshape(15, 20, 24)
    xy = volumes.reslice_oblique_3d(
        vol_grad,
        origin=(7.0, 9.5, 11.5),
        normal=(1.0, 0.0, 0.0),
        output_shape=(20, 24),
        spacing=1.0,
        order=1,
    )
    assert xy.shape == (20, 24)
    np.testing.assert_allclose(xy, vol_grad[7, :, :], atol=1e-10)

    # 2. Tilted plane embedded in a 3D volume: z - 16 = 0.6 * (y - 16) + 0.3 * (x - 16)
    nz, ny, nx = 33, 33, 33
    zz, yy, xx = np.mgrid[0:nz, 0:ny, 0:nx].astype(np.float64)
    signed_dist = (zz - 16.0) - 0.6 * (yy - 16.0) - 0.3 * (xx - 16.0)
    # Bright sheet along the tilted plane (Gaussian profile of width 2.5 voxels)
    sheet_vol = 200.0 * np.exp(-0.5 * (signed_dist / 2.5) ** 2)

    oblique = volumes.reslice_oblique_3d(
        sheet_vol,
        origin=(16.0, 16.0, 16.0),
        normal=(1.0, -0.6, -0.3),
        output_shape=(17, 17),
        spacing=1.0,
        order=1,
        cval=0.0,
    )
    assert oblique.shape == (17, 17)
    # Every pixel on the recovered tilted plane passes through the peak of the sheet (~200)
    assert float(np.min(oblique)) > 192.0
    assert float(np.max(oblique)) <= 200.0 + 1e-9

    # Shifting origin off-plane along normal drops intensity sharply
    off_plane = volumes.reslice_oblique_3d(
        sheet_vol,
        origin=(25.0, 16.0, 16.0),
        normal=(1.0, -0.6, -0.3),
        output_shape=(17, 17),
        spacing=1.0,
        order=1,
    )
    assert float(np.max(off_plane)) < 10.0

    # Out-of-bounds points take cval
    oob = volumes.reslice_oblique_3d(
        sheet_vol,
        origin=(16.0, 16.0, 16.0),
        normal=(1.0, 0.0, 0.0),
        output_shape=(51, 51),
        spacing=1.0,
        cval=-99.0,
    )
    assert float(oob[0, 0]) == pytest.approx(-99.0)

    # ImagePlus preservation + spacing calibration update
    imp = _make_calibrated_stack(
        sheet_vol.astype(np.float32),
        image_type=GRAY32,
        pixel_depth=1.0,
        pixel_height=0.5,
        pixel_width=0.5,
    )
    obl_imp = volumes.reslice_oblique_3d(
        imp,
        origin=(16.0, 16.0, 16.0),
        normal=(1.0, -0.6, -0.3),
        output_shape=(17, 17),
        spacing=2.0,
        up_hint=(0.0, 1.0, 0.0),
    )
    assert isinstance(obl_imp, ImagePlus)
    assert obl_imp.image_type == GRAY32
    assert obl_imp.planes.shape == (1, 1, 1, 17, 17)
    assert obl_imp.calibration.pixel_height == pytest.approx(1.0)
    assert obl_imp.calibration.pixel_width == pytest.approx(1.0)
    assert obl_imp.get_prop("batch") == "b40-4"


def test_volumes_validation_errors():
    """Invalid parameters and shapes raise informative ValueError or IndexError."""
    vol = np.ones((6, 8, 10), dtype=np.float32)

    # resample_volume_3d validation
    with pytest.raises(ValueError):
        volumes.resample_volume_3d(vol)  # none of the 3 specs
    with pytest.raises(ValueError):
        volumes.resample_volume_3d(
            vol, scale_factors=(1.0, 1.0, 1.0), output_shape=(6, 8, 10)
        )
    with pytest.raises(ValueError):
        volumes.resample_volume_3d(vol, scale_factors=(0.0, 1.0, 1.0))
    with pytest.raises(ValueError):
        volumes.resample_volume_3d(vol, output_shape=(6, 0, 10))
    with pytest.raises(ValueError):
        volumes.resample_volume_3d(vol, scale_factors=(1.0, 1.0, 1.0), order=2)
    with pytest.raises(ValueError):
        volumes.resample_volume_3d(vol, scale_factors=(1.0, 1.0, 1.0), order=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        volumes.resample_volume_3d(vol, scale_factors=(1.0, 1.0, 1.0), mode="invalid")
    with pytest.raises(ValueError):
        volumes.resample_volume_3d(np.ones((4, 4)), scale_factors=(1.0, 1.0, 1.0))

    # make_isotropic_3d validation
    with pytest.raises(ValueError):
        volumes.make_isotropic_3d(vol, voxel_size=(1.0, -1.0, 1.0))
    with pytest.raises(ValueError):
        volumes.make_isotropic_3d(vol, voxel_size=(1.0, 1.0, 1.0), target_voxel_size=0.0)

    # extract_ortho_slices & compose_ortho_view validation
    with pytest.raises(IndexError):
        volumes.extract_ortho_slices(vol, position=(6, 0, 0))
    with pytest.raises(ValueError):
        volumes.compose_ortho_view(vol, gap=-1)

    # project_volume_3d validation
    with pytest.raises(ValueError):
        volumes.project_volume_3d(vol, axis="w")
    with pytest.raises(ValueError):
        volumes.project_volume_3d(vol, mode="median")
    with pytest.raises(ValueError):
        volumes.project_volume_3d(vol, angle_deg=float("nan"))

    # depth_coded_projection validation
    with pytest.raises(ValueError):
        volumes.depth_coded_projection(vol, colormap="plasma")
    with pytest.raises(ValueError):
        volumes.depth_coded_projection(vol, mode="min")

    # reslice_oblique_3d validation
    with pytest.raises(ValueError):
        volumes.reslice_oblique_3d(vol, origin=(3.0, 4.0, 5.0), normal=(0.0, 0.0, 0.0))
    with pytest.raises(ValueError):
        volumes.reslice_oblique_3d(
            vol,
            origin=(3.0, 4.0, 5.0),
            normal=(1.0, 0.0, 0.0),
            up_hint=(2.0, 0.0, 0.0),
        )
    with pytest.raises(ValueError):
        volumes.reslice_oblique_3d(
            vol,
            origin=(3.0, 4.0, 5.0),
            normal=(1.0, 0.0, 0.0),
            output_shape=(0, 8),
        )
    with pytest.raises(ValueError):
        volumes.reslice_oblique_3d(
            vol,
            origin=(3.0, 4.0, 5.0),
            normal=(1.0, 0.0, 0.0),
            spacing=0.0,
        )
