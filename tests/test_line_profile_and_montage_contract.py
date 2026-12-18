"""Pure-offline, zero-Qt contract tests for `ext.profiling.line_profile`,
`ext.reporting.render_composite_rgb`, and `ext.reporting.build_channel_montage`.
"""
from __future__ import annotations

import pathlib
import struct
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext.profiling import line_profile
from pyfiji.ext.reporting import (
    build_channel_montage,
    render_composite_rgb,
    save_png_rgb,
)
from pyfiji.ij1 import composite_image
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32, ArrayPlanes, ImagePlus
from pyfiji.ij1.lut import Lut
from pyfiji.ij1.roi import RECTANGLE, Roi, line_roi

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
_SRC_ROOT = _REPO_ROOT / "src"


def test_zero_qt_blockqt_subprocess_and_lf_endings() -> None:
    """Importing and running new APIs succeeds with `PySide6` blocked via `BlockQt`."""
    for rel in (
        "src/pyfiji/ext/profiling.py",
        "src/pyfiji/ext/reporting.py",
        "tests/test_line_profile_and_montage_contract.py",
    ):
        assert b"\r\n" not in (_REPO_ROOT / rel).read_bytes(), f"CRLF in {rel}"

    probe = f"""
import sys
sys.path.insert(0, {str(_SRC_ROOT)!r})
qt_requests = []

class BlockQt:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "PySide6" or fullname.startswith("PySide6."):
            qt_requests.append(fullname)
            raise AssertionError(f"Unexpected PySide6 import: {{fullname}}")

sys.meta_path.insert(0, BlockQt())
try:
    import numpy as np
    from pyfiji.ext.profiling import line_profile
    from pyfiji.ext.reporting import render_composite_rgb, build_channel_montage

    img = np.arange(2 * 16 * 16, dtype=np.float64).reshape(2, 16, 16)
    prof = line_profile(img, [(4.0, 2.0), (4.0, 12.0)], line_width=3)
    assert prof["values"].shape == (2, 11)
    rgb = render_composite_rgb(img)
    assert rgb.shape == (16, 16, 3) and rgb.dtype == np.uint8
    montage = build_channel_montage(img, scale_bar_length=4.0, pixel_size=0.5, scale_bar_margin_px=2)
    assert montage.shape == (16, 3 * 16 + 2 * 4, 3) and montage.dtype == np.uint8
finally:
    qt_mods = [m for m in sys.modules if m == "PySide6" or m.startswith("PySide6.")]
    assert not qt_requests and not qt_mods, (qt_requests, qt_mods)
    bad = [m for m in sys.modules if m.startswith(("scipy", "skimage", "PIL"))]
    assert not bad, bad
"""
    proc = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", "-c", probe],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


def test_line_profile_2d_analytical_ramp_and_gaussian_ridge() -> None:
    """`line_profile` recovers exact analytical ramp and thick Gaussian ridge statistics."""
    h, w = 24, 32
    yy, xx = np.mgrid[:h, :w].astype(np.float64)
    ramp = 2.0 * xx + 3.0 * yy

    # Horizontal line along y=5, x=2..12 -> slope 2.0/px
    res_h = line_profile(ramp, [(5.0, 2.0), (5.0, 12.0)], step_px=1.0)
    assert res_h["distance_px"].dtype == np.float64
    assert res_h["distance"].dtype == np.float64
    assert res_h["coords_yx"].shape == (11, 2)
    assert res_h["values"].shape == (11,)
    assert res_h["std"].shape == (11,)
    assert res_h["min"].shape == (11,)
    assert res_h["max"].shape == (11,)
    assert res_h["unit"] == "pixel"
    assert res_h["channel_names"] == ["Channel 1"]
    assert np.allclose(res_h["distance_px"], np.arange(11, dtype=np.float64))
    assert np.allclose(res_h["distance"], res_h["distance_px"])
    expected_h = 2.0 * np.arange(2, 13, dtype=np.float64) + 15.0
    assert np.allclose(res_h["values"], expected_h, atol=1e-10)
    assert np.allclose(res_h["std"], 0.0)
    assert np.allclose(res_h["min"], expected_h, atol=1e-10)
    assert np.allclose(res_h["max"], expected_h, atol=1e-10)

    # Diagonal line with coord_order="xy" and step_px=0.5
    res_d = line_profile(
        ramp,
        [(2.0, 3.0), (8.0, 11.0)],
        step_px=0.5,
        coord_order="xy",
        pixel_size=0.25,
        unit="um",
    )
    assert res_d["unit"] == "um"
    assert np.isclose(res_d["distance_px"][-1], 10.0, atol=1e-9)
    assert np.isclose(res_d["distance"][-1], 2.5, atol=1e-9)
    expected_d = 2.0 * res_d["coords_yx"][:, 1] + 3.0 * res_d["coords_yx"][:, 0]
    assert np.allclose(res_d["values"], expected_d, atol=1e-10)

    # Horizontal Gaussian ridge centered at y=10 with thick line_width=3
    sigma = 1.5
    ridge = 100.0 * np.exp(-0.5 * ((yy - 10.0) / sigma) ** 2)
    res_r1 = line_profile(ridge, [(10.0, 4.0), (10.0, 24.0)], line_width=1)
    res_r3 = line_profile(ridge, [(10.0, 4.0), (10.0, 24.0)], line_width=3)
    assert np.allclose(res_r1["values"], 100.0, atol=1e-10)
    assert np.all(res_r3["max"] > res_r3["values"])
    assert np.all(res_r3["values"] > res_r3["min"])
    assert np.all(res_r3["std"] > 0.0)
    off_center = 100.0 * np.exp(-0.5 * (1.0 / sigma) ** 2)
    expected_mean3 = (100.0 + 2.0 * off_center) / 3.0
    assert np.allclose(res_r3["values"], expected_mean3, atol=1e-8)
    assert np.allclose(res_r3["min"], off_center, atol=1e-8)
    assert np.allclose(res_r3["max"], 100.0, atol=1e-8)


def test_line_profile_roi_multichannel_imageplus_rgb_and_nan_handling() -> None:
    """`line_profile` supports IJ1 `Line` `Roi`, calibrated hyperstacks, `COLOR_RGB`, and NaNs."""
    # 1. Calibrated 2T x 3Z x 2C hyperstack with OME.ChannelNames
    t_sz, z_sz, c_sz, h, w = 2, 3, 2, 16, 20
    data = np.zeros((t_sz, z_sz, c_sz, h, w), dtype=np.float32)
    x_vals = np.arange(w, dtype=np.float32)[None, :]
    data[1, 2, 0] = 10.0 + x_vals
    data[1, 2, 1] = 100.0 + 2.0 * x_vals
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, unit="um")
    imp = ImagePlus("hyp", ArrayPlanes(data), image_type=GRAY32, calibration=cal)
    imp.set_prop("OME.ChannelNames", "DAPI\nGFP")

    roi = line_roi(2.0, 4.0, 12.0, 4.0)
    res_mc = line_profile(imp, roi, slice_z=2, frame_t=1)
    assert res_mc["values"].shape == (2, 11)
    assert res_mc["std"].shape == (2, 11)
    assert res_mc["min"].shape == (2, 11)
    assert res_mc["max"].shape == (2, 11)
    assert res_mc["unit"] == "um"
    assert res_mc["channel_names"] == ["DAPI", "GFP"]
    assert np.allclose(res_mc["distance"], np.arange(11, dtype=np.float64) * 0.5)
    assert np.allclose(res_mc["values"][0], 10.0 + np.arange(2, 13, dtype=np.float64))
    assert np.allclose(res_mc["values"][1], 100.0 + 2.0 * np.arange(2, 13, dtype=np.float64))

    # Selecting a single channel collapses (C, N) -> (N,)
    res_c1 = line_profile(imp, roi, channels=[1], slice_z=2, frame_t=1, pixel_size=0.2, unit="mm")
    assert res_c1["values"].shape == (11,)
    assert res_c1["channel_names"] == ["GFP"]
    assert res_c1["unit"] == "mm"
    assert np.allclose(res_c1["distance"], np.arange(11, dtype=np.float64) * 0.2)

    # 2. COLOR_RGB ImagePlus -> 3 R/G/B channels or subset
    packed = np.zeros((1, 1, 1, 10, 12), dtype=np.uint32)
    packed[0, 0, 0, 3, :] = (200 << 16) | (100 << 8) | 50
    imp_rgb = ImagePlus("rgb", ArrayPlanes(packed), image_type=COLOR_RGB)
    res_rgb = line_profile(imp_rgb, [(3.0, 1.0), (3.0, 6.0)])
    assert res_rgb["values"].shape == (3, 6)
    assert res_rgb["channel_names"] == ["Red", "Green", "Blue"]
    assert np.allclose(res_rgb["values"][0], 200.0)
    assert np.allclose(res_rgb["values"][1], 100.0)
    assert np.allclose(res_rgb["values"][2], 50.0)

    # 3. NaN handling: partial strip ignores NaN cleanly; all-NaN returns NaN with 0 warnings
    arr_nan = np.full((10, 10), 10.0, dtype=np.float64)
    arr_nan[4, :] = 20.0
    arr_nan[5, 3] = np.nan  # partial strip NaN at x=3
    arr_nan[:, 6] = np.nan  # all-NaN strip at x=6
    res_nan = line_profile(arr_nan, [(5.0, 1.0), (5.0, 8.0)], line_width=3)
    # At x=3 (index 2): strip is [y=4 -> 20, y=5 -> NaN, y=6 -> 10] => mean=15, min=10, max=20, std=5
    assert res_nan["values"][2] == pytest.approx(15.0)
    assert res_nan["min"][2] == pytest.approx(10.0)
    assert res_nan["max"][2] == pytest.approx(20.0)
    assert res_nan["std"][2] == pytest.approx(5.0)
    # At x=6 (index 5): all 3 strip samples are NaN
    assert np.isnan(res_nan["values"][5])
    assert np.isnan(res_nan["std"][5])
    assert np.isnan(res_nan["min"][5])
    assert np.isnan(res_nan["max"][5])


def test_line_profile_invalid_inputs() -> None:
    """`line_profile` rejects invalid parameters and out-of-range indices."""
    arr = np.ones((2, 8, 8), dtype=np.float64)
    pts = [(1.0, 1.0), (1.0, 5.0)]
    with pytest.raises(ValueError, match="line_width"):
        line_profile(arr, pts, line_width=0)
    with pytest.raises(ValueError, match="step_px"):
        line_profile(arr, pts, step_px=0.0)
    with pytest.raises(ValueError, match="step_px"):
        line_profile(arr, pts, step_px=float("nan"))
    with pytest.raises(ValueError, match="pixel_size"):
        line_profile(arr, pts, pixel_size=-1.0)
    with pytest.raises(ValueError, match="N >= 2"):
        line_profile(arr, [(1.0, 1.0)])
    with pytest.raises(ValueError, match="positive total arc length"):
        line_profile(arr, [(2.0, 2.0), (2.0, 2.0)])
    with pytest.raises(ValueError, match="coord_order"):
        line_profile(arr, pts, coord_order="zyx")
    with pytest.raises(ValueError, match="Expected LINE, POLYLINE, or FREELINE"):
        line_profile(arr, Roi(0, 0, 4, 4, type=RECTANGLE))
    with pytest.raises(IndexError, match="slice_z"):
        line_profile(arr, pts, slice_z=1)
    with pytest.raises(IndexError, match="frame_t"):
        line_profile(arr, pts, frame_t=1)
    with pytest.raises(IndexError, match="Channel index"):
        line_profile(arr, pts, channels=[2])


def test_render_composite_rgb_luts_zproj_percentiles_rgb_and_degenerate() -> None:
    """`render_composite_rgb` honors LUTs/ranges, `z_projection`, `percentiles`, `COLOR_RGB`, and NaNs."""
    # 1. CompositeImage LUTs and ranges (2 channels: cyan + magenta)
    planes = np.zeros((1, 2, 2, 12, 12), dtype=np.uint16)
    planes[0, 0, 0, 2:6, 2:6] = 100
    planes[0, 1, 0, 2:6, 2:6] = 200  # max in Z is 200
    planes[0, 1, 1, 2:6, 2:6] = 100  # max in Z is 100
    imp = ImagePlus("comp", ArrayPlanes(planes), image_type=GRAY16)
    composite_image.wrap(imp, composite_image.COMPOSITE)
    cyan_lut = composite_image.lut_from_color((0, 255, 255))
    cyan_lut.min, cyan_lut.max = 0.0, 200.0
    mag_lut = composite_image.lut_from_color((255, 0, 255))
    mag_lut.min, mag_lut.max = 0.0, 100.0
    imp.luts = [cyan_lut, mag_lut]

    # At z=0: ch0=100 -> ~127.5 cyan (0, 127..128, 127..128), ch1=0 -> (0, 0, 0)
    rgb_z0 = render_composite_rgb(imp, slice_z=0)
    assert rgb_z0.shape == (12, 12, 3) and rgb_z0.dtype == np.uint8
    assert rgb_z0[3, 3, 0] == 0
    assert rgb_z0[3, 3, 1] == rgb_z0[3, 3, 2]
    assert 127 <= int(rgb_z0[3, 3, 1]) <= 128

    # With z_projection="max": ch0=200 -> (0, 255, 255), ch1=100 -> (255, 0, 255); sum clamped -> (255, 255, 255)
    rgb_zmax = render_composite_rgb(imp, z_projection="max")
    assert tuple(int(v) for v in rgb_zmax[3, 3]) == (255, 255, 255)
    assert tuple(int(v) for v in rgb_zmax[0, 0]) == (0, 0, 0)

    # 2. Percentiles + explicit colors on a 2D array with an outlier
    arr2d = np.linspace(0.0, 100.0, 16 * 16, dtype=np.float64).reshape(16, 16)
    arr2d[0, 0] = 10000.0
    rgb_pct = render_composite_rgb(arr2d, colors=["green"], percentiles=(0.0, 95.0))
    assert rgb_pct.shape == (16, 16, 3)
    assert tuple(int(v) for v in rgb_pct[0, 0]) == (0, 255, 0)
    assert rgb_pct[15, 15, 1] == 255 and rgb_pct[15, 15, 0] == 0

    # 3. COLOR_RGB ImagePlus direct unpack
    packed = np.zeros((1, 1, 1, 8, 8), dtype=np.uint32)
    packed[0, 0, 0, 4, 5] = (12 << 16) | (34 << 8) | 56
    imp_rgb = ImagePlus("direct", ArrayPlanes(packed), image_type=COLOR_RGB)
    out_rgb = render_composite_rgb(imp_rgb)
    assert tuple(int(v) for v in out_rgb[4, 5]) == (12, 34, 56)

    # 4. NaN, Inf, and constant planes never crash or warn
    nan_plane = np.full((2, 8, 8), np.nan, dtype=np.float64)
    nan_plane[1] = 42.0
    nan_plane[1, 0, 0] = np.inf
    out_nan = render_composite_rgb(nan_plane, percentiles=(5.0, 95.0))
    assert out_nan.shape == (8, 8, 3) and out_nan.dtype == np.uint8
    assert np.all(out_nan == 0)


def test_build_channel_montage_layouts_scale_bar_png_and_validation(tmp_path: pathlib.Path) -> None:
    """`build_channel_montage` builds row/column/grid layouts, draws scale bar, and writes valid PNG."""
    h, w = 24, 30
    arr = np.zeros((2, h, w), dtype=np.float64)
    arr[0, 4:10, 4:10] = 255.0
    arr[1, 4:10, 4:10] = 255.0
    cal = Calibration(pixel_width=0.5, pixel_height=0.5, unit="um")
    imp = ImagePlus(
        "two_ch",
        ArrayPlanes(arr.astype(np.float32)[None, None, ...]),
        image_type=GRAY32,
        calibration=cal,
    )
    imp.luts = [
        Lut(composite_image.lut_from_color((255, 0, 0)).palette, 0.0, 255.0),
        Lut(composite_image.lut_from_color((0, 255, 0)).palette, 0.0, 255.0),
    ]
    imp.composite = True

    # Row layout: 2 channels + Merge = 3 panels, gap_px=4 -> width = 3*30 + 2*4 = 98
    row_m = build_channel_montage(
        imp,
        layout="row",
        gap_px=4,
        gap_color=(10, 20, 30),
        scale_bar_length=5.0,  # 5.0 / 0.5 = 10 px
        scale_bar_height_px=3,
        scale_bar_margin_px=4,
        scale_bar_color=(255, 255, 255),
    )
    assert row_m.shape == (24, 98, 3) and row_m.dtype == np.uint8
    # Gap column check
    assert tuple(int(v) for v in row_m[0, 30]) == (10, 20, 30)
    # Channel 0 red, Channel 1 green, Merge yellow
    assert tuple(int(v) for v in row_m[6, 6]) == (255, 0, 0)
    assert tuple(int(v) for v in row_m[6, 34 + 6]) == (0, 255, 0)
    assert tuple(int(v) for v in row_m[6, 68 + 6]) == (255, 255, 0)
    # Scale bar in bottom-right of last (Merge) panel: x in [68 + 30 - 4 - 10, 68 + 30 - 4) = [84, 94)
    assert np.all(row_m[24 - 4 - 3 : 24 - 4, 84:94] == 255)
    assert np.all(row_m[24 - 4 - 3 : 24 - 4, 83] == 0)

    # PNG round-trip signature & IHDR dimensions
    png_path = save_png_rgb(row_m, tmp_path / "montage.png")
    raw = png_path.read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    pw, ph = struct.unpack(">II", raw[16:24])
    assert (pw, ph) == (98, 24)

    # split_grayscale=True + include_merge=False + column layout
    col_m = build_channel_montage(
        imp,
        include_merge=False,
        split_grayscale=True,
        layout="column",
        gap_px=2,
    )
    assert col_m.shape == (2 * 24 + 2, 30, 3)
    assert tuple(int(v) for v in col_m[6, 6]) == (255, 255, 255)
    assert tuple(int(v) for v in col_m[26 + 6, 6]) == (255, 255, 255)

    # grid layout for 3 panels -> 2x2
    grid_m = build_channel_montage(arr, layout="grid", gap_px=2)
    assert grid_m.shape == (2 * 24 + 2, 2 * 30 + 2, 3)

    # Invalid inputs
    with pytest.raises(ValueError, match="layout"):
        build_channel_montage(arr, layout="diagonal")
    with pytest.raises(ValueError, match="scale_bar_length"):
        build_channel_montage(arr, scale_bar_length=-5.0)
    with pytest.raises(ValueError, match="exceeds panel width"):
        build_channel_montage(arr, scale_bar_length=100.0, pixel_size=1.0)
    with pytest.raises(ValueError, match="z_projection"):
        render_composite_rgb(arr, z_projection="median")
    with pytest.raises(ValueError, match="percentiles"):
        render_composite_rgb(arr, percentiles=(90.0, 10.0))
    with pytest.raises(ValueError, match="Unsupported color"):
        render_composite_rgb(arr, colors=["notacolor", "green"])
