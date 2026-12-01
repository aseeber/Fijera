"""Tests for the remaining ZProjector arms transcribed in Batch 28 (B28-4):

1. RGB stack projection (`doRGBProjection`, `ZProjector.java:232-288`):
   Average, Max, Min, Sum (scaled and ClipWhenSumming), SD, Median, plus overlay.
2. 32-bit float Average projection (`doAverageFloatProjection`, `:655-681`):
   double accumulation, NaN skipping, all-NaN -> NaN, slice range/increment.
3. RGB hyperstack projection (`doHSRGBProjection`, `:523-531`):
   `all_time_frames=False` and `True`, plus RGB hyperstack overlay.
4. Stack and hyperstack Overlay ROI projection (`projectStackRois` `:398-412`,
   `projectRGBHyperStackRois` `:467-487`, `projectHyperStackRois` `:490-521`).
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import textwrap

import numpy as np
import pytest

from pyfiji.ij1 import macro, prefs
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY32, ImagePlus
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ij1.z_projector import (
    AVG_METHOD,
    MAX_METHOD,
    MEDIAN_METHOD,
    MIN_METHOD,
    SD_METHOD,
    SUM_METHOD,
    ZProjector,
)


@pytest.fixture(autouse=True)
def _clean():
    WindowManager.reset()
    prefs.reset()
    prefs.load(None)
    macro.reset()
    yield
    WindowManager.reset()
    prefs.reset()
    macro.reset()


def _pack_rgb(r: np.ndarray, g: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (
        np.uint32(0xFF000000)
        | (r.astype(np.uint32) << 16)
        | (g.astype(np.uint32) << 8)
        | b.astype(np.uint32)
    )


def _unpack_rgb(packed: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    r = ((packed >> 16) & 0xFF).astype(np.uint8)
    g = ((packed >> 8) & 0xFF).astype(np.uint8)
    b = (packed & 0xFF).astype(np.uint8)
    return r, g, b


def _rgb_stack_fixture() -> ImagePlus:
    # 3 slices x 2x2 RGB:
    # pixel (0,0): R=(10,20,30), G=(40,50,60), B=(100,150,200)
    # pixel (0,1): R=(0,255,0), G=(10,10,10), B=(200,200,200)
    # pixel (1,0): R=(50,60,70), G=(0,0,0), B=(10,20,30)
    # pixel (1,1): R=(1,2,3), G=(4,5,6), B=(7,8,9)
    r = np.array([[[10, 0], [50, 1]], [[20, 255], [60, 2]], [[30, 0], [70, 3]]], dtype=np.uint8)
    g = np.array([[[40, 10], [0, 4]], [[50, 10], [0, 5]], [[60, 10], [0, 6]]], dtype=np.uint8)
    b = np.array([[[100, 200], [10, 7]], [[150, 200], [20, 8]], [[200, 200], [30, 9]]], dtype=np.uint8)
    imp = ImagePlus.from_array("rgb.tif", _pack_rgb(r, g, b))
    imp.set_dimensions(1, 3, 1)
    return imp


# ---------------------------------------------------------------------------
# 1. No remaining NotTranscribed arms & no PySide6
# ---------------------------------------------------------------------------

def test_no_not_transcribed_left_in_z_projector_and_no_pyside6():
    src_file = pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1" / "z_projector.py"
    text = src_file.read_text(encoding="utf-8")
    assert "NotTranscribed" not in text

    src_root = pathlib.Path(__file__).resolve().parent.parent / "src"
    code = textwrap.dedent("""
        import sys
        import numpy as np
        from pyfiji.ij1.image_plus import ImagePlus
        from pyfiji.ij1.overlay import Overlay
        from pyfiji.ij1.roi import Roi
        from pyfiji.ij1.z_projector import AVG_METHOD, MAX_METHOD, ZProjector

        assert "PySide6" not in sys.modules

        # RGB stack projection
        rgb = np.full((2, 2, 2), 0xFF0A141E, dtype=np.uint32)
        imp_rgb = ImagePlus.from_array("rgb.tif", rgb)
        imp_rgb.set_dimensions(1, 2, 1)
        zp = ZProjector(imp_rgb)
        zp.set_method(AVG_METHOD)
        zp.do_projection()

        # Float32 average NaN-skipping projection
        f32 = np.array([[[1.0, np.nan]], [[3.0, np.nan]]], dtype=np.float32)
        imp_f = ImagePlus.from_array("f.tif", f32)
        imp_f.set_dimensions(1, 2, 1)
        zp_f = ZProjector(imp_f)
        zp_f.set_method(AVG_METHOD)
        zp_f.do_projection()

        # Overlay projection
        r = Roi(0, 0, 1, 1)
        r.set_position(1)
        imp_f.set_overlay(Overlay([r]))
        zp_ov = ZProjector(imp_f)
        zp_ov.set_method(MAX_METHOD)
        zp_ov.do_projection(handle_overlay=True)

        assert "PySide6" not in sys.modules
    """)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(src_root)
    proc = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr


# ---------------------------------------------------------------------------
# 2. RGB stack projection
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "method, prefix, exp_r, exp_g, exp_b",
    [
        (
            AVG_METHOD,
            "AVG_",
            [[20, 85], [60, 2]],
            [[50, 10], [0, 5]],
            [[150, 200], [20, 8]],
        ),
        (
            MAX_METHOD,
            "MAX_",
            [[30, 255], [70, 3]],
            [[60, 10], [0, 6]],
            [[200, 200], [30, 9]],
        ),
        (
            MIN_METHOD,
            "MIN_",
            [[10, 0], [50, 1]],
            [[40, 10], [0, 4]],
            [[100, 200], [10, 7]],
        ),
        (
            MEDIAN_METHOD,
            "MED_",
            [[20, 0], [60, 2]],
            [[50, 10], [0, 5]],
            [[150, 200], [20, 8]],
        ),
    ],
)
def test_rgb_stack_avg_max_min_median(method, prefix, exp_r, exp_g, exp_b):
    imp = _rgb_stack_fixture()
    zp = ZProjector(imp)
    zp.set_method(method)
    zp.do_projection()
    out = zp.get_projection()
    assert out is not None
    assert out.image_type == COLOR_RGB
    assert out.title == f"{prefix}rgb.tif"
    r, g, b = _unpack_rgb(out.plane())
    assert r.tolist() == exp_r
    assert g.tolist() == exp_g
    assert b.tolist() == exp_b


def test_rgb_stack_sum_unclipped_scales_by_channel_after_reset_min_and_max():
    imp = _rgb_stack_fixture()
    zp = ZProjector(imp)
    zp.set_method(SUM_METHOD)
    zp.do_projection()
    out = zp.get_projection()
    assert out.image_type == COLOR_RGB
    assert out.title == "SUM_rgb.tif"
    r, g, b = _unpack_rgb(out.plane())
    # In ZProjector.java:262-285, without ClipWhenSumming, each channel sum is
    # multiplied by (float)(255.0/max), then r/g/b.resetMinAndMax() sets each
    # channel's own [min, max], and mergeStacks scales each channel's [min, max]
    # to [0, 255]. Here max = 600 (B at (0,1)).
    scale = np.float32(255.0 / 600.0)
    for got, raw in (
        (r, np.array([[60, 255], [180, 6]], dtype=np.float32)),
        (g, np.array([[150, 30], [0, 15]], dtype=np.float32)),
        (b, np.array([[450, 600], [60, 24]], dtype=np.float32)),
    ):
        scaled = raw * scale
        lo, hi = float(scaled.min()), float(scaled.max())
        expected = np.clip((scaled - lo) * (255.0 / (hi - lo)) + 0.5, 0, 255).astype(np.uint8)
        assert got.tolist() == expected.tolist()


def test_rgb_stack_sum_clip_when_summing():
    imp = _rgb_stack_fixture()
    imp.set_prop("ClipWhenSumming", "true")
    zp = ZProjector(imp)
    zp.set_method(SUM_METHOD)
    zp.do_projection()
    out = zp.get_projection()
    r, g, b = _unpack_rgb(out.plane())
    assert r.tolist() == [[60, 255], [180, 6]]
    assert g.tolist() == [[150, 30], [0, 15]]
    assert b.tolist() == [[255, 255], [60, 24]]


def test_rgb_stack_sd_projection():
    imp = _rgb_stack_fixture()
    zp = ZProjector(imp)
    zp.set_method(SD_METHOD)
    zp.do_projection()
    out = zp.get_projection()
    assert out.image_type == COLOR_RGB
    assert out.title == "STD_rgb.tif"
    r, g, b = _unpack_rgb(out.plane())
    # Verify non-uniform R/B channels produce non-zero values and constant G(0,1)=0
    assert g[0, 1] == 0
    assert g[1, 0] == 0
    assert r[0, 1] == 255


# ---------------------------------------------------------------------------
# 3. 32-bit float Average projection (double accumulation + NaN skipping)
# ---------------------------------------------------------------------------

def test_float_average_projection_finite_partial_nan_all_nan_and_double_precision():
    # Pixel (0,0): finite [1.0, 2.0, 3.0] -> 2.0
    # Pixel (0,1): partial NaN [2.0, NaN, 6.0] -> (2+6)/2 = 4.0
    # Pixel (1,0): all NaN [NaN, NaN, NaN] -> NaN
    # Pixel (1,1): precision test [16777216.0, 1.0, 1.0] -> float32 sum would be
    #              16777216.0 -> avg 5592405.5; double sum is 16777218.0 ->
    #              (float)(16777218.0 / 3) == 5592406.0f!
    s0 = np.array([[1.0, 2.0], [np.nan, 16777216.0]], dtype=np.float32)
    s1 = np.array([[2.0, np.nan], [np.nan, 1.0]], dtype=np.float32)
    s2 = np.array([[3.0, 6.0], [np.nan, 1.0]], dtype=np.float32)
    imp = ImagePlus.from_array("f32.tif", np.stack([s0, s1, s2]))
    imp.set_dimensions(1, 3, 1)

    zp = ZProjector(imp)
    zp.set_method(AVG_METHOD)
    out = zp.do_projection()

    assert out.image_type == GRAY32
    assert out.title == "AVG_f32.tif"
    p = out.plane()
    assert p.dtype == np.float32
    assert p[0, 0] == np.float32(2.0)
    assert p[0, 1] == np.float32(4.0)
    assert np.isnan(p[1, 0])
    assert p[1, 1] == np.float32(16777218.0 / 3.0)
    assert out.display_range() == pytest.approx((2.0, float(np.float32(16777218.0 / 3.0))))


def test_float_average_respects_slice_range_and_increment():
    planes = np.array([
        [[10.0, 100.0]],
        [[20.0, np.nan]],
        [[30.0, 300.0]],
        [[40.0, 400.0]],
    ], dtype=np.float32)
    imp = ImagePlus.from_array("f32r.tif", planes)
    imp.set_dimensions(1, 4, 1)
    zp = ZProjector(imp)
    zp.set_method(AVG_METHOD)
    zp.set_start_slice(1)
    zp.set_stop_slice(3)
    zp.increment = 2
    out = zp.do_projection()
    p = out.plane()
    assert p[0, 0] == np.float32(20.0)
    assert p[0, 1] == np.float32(200.0)


# ---------------------------------------------------------------------------
# 4. RGB hyperstack projection (all_time_frames=False and True)
# ---------------------------------------------------------------------------

def _rgb_hyperstack_fixture() -> ImagePlus:
    # nC=1, nZ=2, nT=2 -> 4 slices in (t, z, c) order
    # Frame 1, z=1: (10, 20, 30); z=2: (30, 60, 90) -> avg=(20,40,60), max=(30,60,90)
    # Frame 2, z=1: (100, 0, 20); z=2: (200, 40, 60) -> avg=(150,20,40), max=(200,40,60)
    r = np.array([[[10]], [[30]], [[100]], [[200]]], dtype=np.uint8)
    g = np.array([[[20]], [[60]], [[0]], [[40]]], dtype=np.uint8)
    b = np.array([[[30]], [[90]], [[20]], [[60]]], dtype=np.uint8)
    packed = _pack_rgb(r, g, b).reshape(2, 2, 1, 1, 1)
    imp = ImagePlus.from_array("rgbhs.tif", packed)
    return imp


def test_rgb_hyperstack_projection_current_frame_only():
    imp = _rgb_hyperstack_fixture()
    imp.set_position(1, 1, 2)  # current frame t=2
    zp = ZProjector(imp)
    zp.is_hyperstack = True
    zp.all_time_frames = False
    zp.set_start_slice(1)
    zp.set_stop_slice(2)
    zp.set_method(AVG_METHOD)
    out = zp.do_projection()

    assert out.image_type == COLOR_RGB
    assert (out.n_channels, out.n_slices, out.n_frames) == (1, 1, 1)
    r, g, b = _unpack_rgb(out.plane(1, 1, 1))
    assert (int(r[0, 0]), int(g[0, 0]), int(b[0, 0])) == (150, 20, 40)


def test_rgb_hyperstack_projection_all_time_frames():
    imp = _rgb_hyperstack_fixture()
    zp = ZProjector(imp)
    zp.is_hyperstack = True
    zp.all_time_frames = True
    zp.set_start_slice(1)
    zp.set_stop_slice(2)
    zp.set_method(MAX_METHOD)
    out = zp.do_projection()

    assert out.image_type == COLOR_RGB
    assert (out.n_channels, out.n_slices, out.n_frames) == (1, 1, 2)
    assert out.open_as_hyperstack is True
    r1, g1, b1 = _unpack_rgb(out.plane(1, 1, 1))
    r2, g2, b2 = _unpack_rgb(out.plane(1, 1, 2))
    assert (int(r1[0, 0]), int(g1[0, 0]), int(b1[0, 0])) == (30, 60, 90)
    assert (int(r2[0, 0]), int(g2[0, 0]), int(b2[0, 0])) == (200, 40, 60)


# ---------------------------------------------------------------------------
# 5. Stack & Hyperstack Overlay ROI projection
# ---------------------------------------------------------------------------

def test_stack_overlay_roi_projection_filters_and_clones():
    imp = ImagePlus.from_array("ov.tif", np.zeros((5, 4, 4), dtype=np.uint8))
    imp.set_dimensions(1, 5, 1)

    r_all = Roi(0, 0, 2, 2)
    r_all.set_position(0)
    r_in = Roi(1, 1, 2, 2)
    r_in.set_position(3)
    r_out = Roi(2, 2, 1, 1)
    r_out.set_position(5)
    ov = Overlay([r_all, r_in, r_out])
    ov.draw_labels(True)
    imp.set_overlay(ov)

    zp = ZProjector(imp)
    zp.set_start_slice(2)
    zp.set_stop_slice(4)
    zp.set_method(MAX_METHOD)

    out_no_ov = zp.do_projection(handle_overlay=False)
    assert out_no_ov.get_overlay() is None

    out = zp.do_projection(handle_overlay=True)
    out_ov = out.get_overlay()
    assert out_ov is not None
    assert out_ov.get_draw_labels() is True
    assert len(out_ov) == 2
    assert [r.position for r in out_ov] == [0, 3]
    assert out_ov[0] is not r_all
    assert out_ov[1] is not r_in


def test_rgb_stack_overlay_roi_projection():
    imp = _rgb_stack_fixture()
    r0 = Roi(0, 0, 1, 1)
    r0.set_position(0, 0, 0)
    r_in = Roi(0, 0, 1, 1)
    r_in.set_position(1, 2, 1)
    r_out = Roi(0, 0, 1, 1)
    r_out.set_position(1, 3, 1)
    imp.set_overlay(Overlay([r0, r_in, r_out]))

    zp = ZProjector(imp)
    zp.set_start_slice(1)
    zp.set_stop_slice(2)
    zp.set_method(MAX_METHOD)
    out = zp.do_projection(handle_overlay=True)
    out_ov = out.get_overlay()
    assert out_ov is not None
    assert len(out_ov) == 2
    assert [r.position for r in out_ov] == [0, 1]


def test_hyperstack_overlay_roi_projection_single_and_all_time_frames():
    # nC=2, nZ=3, nT=2
    arr = np.zeros((2, 3, 2, 4, 4), dtype=np.uint8)
    imp = ImagePlus.from_array("hs.tif", arr)
    imp.set_position(1, 1, 2)  # t1 = 2

    r_match = Roi(0, 0, 2, 2)
    r_match.set_position(2, 2, 2)
    r_wrong_t = Roi(1, 0, 2, 2)
    r_wrong_t.set_position(2, 2, 1)
    r_wrong_z = Roi(0, 1, 2, 2)
    r_wrong_z.set_position(1, 3, 2)
    r_c0 = Roi(1, 1, 2, 2)
    r_c0.set_position(0, 3, 1)
    r_z0_t2 = Roi(2, 2, 1, 1)
    r_z0_t2.set_position(1, 0, 2)
    imp.set_overlay(Overlay([r_match, r_wrong_t, r_wrong_z, r_c0, r_z0_t2]))

    # Case A: current time frame only (size == channels, t1 == 2)
    zp = ZProjector(imp)
    zp.is_hyperstack = True
    zp.all_time_frames = False
    zp.set_start_slice(1)
    zp.set_stop_slice(2)
    zp.set_method(MAX_METHOD)
    out_single = zp.do_projection(handle_overlay=True)
    ov_single = out_single.get_overlay()
    assert len(ov_single) == 2
    assert [r.position for r in ov_single] == [2, 0]

    # Case B: all time frames (size == frames * channels)
    zp2 = ZProjector(imp)
    zp2.is_hyperstack = True
    zp2.all_time_frames = True
    zp2.set_start_slice(1)
    zp2.set_stop_slice(2)
    zp2.set_method(MAX_METHOD)
    out_all = zp2.do_projection(handle_overlay=True)
    ov_all = out_all.get_overlay()
    assert len(ov_all) == 3
    assert [(r.c_position(), r.z_position(), r.t_position()) for r in ov_all] == [
        (2, 1, 2),
        (2, 1, 1),
        (1, 0, 2),
    ]


def test_rgb_hyperstack_overlay_roi_projection():
    imp = _rgb_hyperstack_fixture()
    imp.set_position(1, 1, 2)

    r_t1 = Roi(0, 0, 1, 1)
    r_t1.set_position(1, 1, 1)
    r_t2 = Roi(0, 0, 1, 1)
    r_t2.set_position(1, 2, 2)
    r_t0 = Roi(0, 0, 1, 1)
    r_t0.set_position(1, 1, 0)
    imp.set_overlay(Overlay([r_t1, r_t2, r_t0]))

    zp = ZProjector(imp)
    zp.is_hyperstack = True
    zp.all_time_frames = False
    zp.set_start_slice(1)
    zp.set_stop_slice(2)
    zp.set_method(MAX_METHOD)
    out_cur = zp.do_projection(handle_overlay=True)
    assert [r.position for r in out_cur.get_overlay()] == [2, 0]

    zp2 = ZProjector(imp)
    zp2.is_hyperstack = True
    zp2.all_time_frames = True
    zp2.set_start_slice(1)
    zp2.set_stop_slice(2)
    zp2.set_method(MAX_METHOD)
    out_all = zp2.do_projection(handle_overlay=True)
    assert [r.position for r in out_all.get_overlay()] == [1, 2, 0]
