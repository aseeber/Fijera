"""Batch 36-4 tests: ImageRoi, Roi.draw_roi / draw_pixels / start_paste, RoiManager popup items."""

from __future__ import annotations

import ast
import inspect
import math
from pathlib import Path
import types

import numpy as np
import pytest

from pyfiji.ij1 import (
    color_processor,
    image_canvas,
    image_plus,
    image_processor,
    image_roi,
    macro,
    overlay as overlay_module,
    overlay_labels,
    prefs,
    recorder,
    roi as roi_module,
    roi_decoder,
    roi_manager,
    text_roi,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ij1.image_plus import ImagePlus, UPDATED
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.raster_painter import RasterPainter


class RecordingPainter:
    """Minimal Painter implementation recording all calls for geometry assertions."""

    def __init__(self):
        self.calls = []

    def set_antialias(self, on):
        self.calls.append(("set_antialias", on))

    def set_text_antialias(self, on):
        self.calls.append(("set_text_antialias", on))

    def set_font(self, pixel_size, bold=False):
        self.calls.append(("set_font", pixel_size, bold))

    def set_stroke_width(self, width):
        self.calls.append(("set_stroke_width", width))

    def set_color(self, rgb):
        self.calls.append(("set_color", rgb))

    def fill_rect(self, x, y, w, h):
        self.calls.append(("fill_rect", x, y, w, h))

    def draw_line(self, x1, y1, x2, y2):
        self.calls.append(("draw_line", x1, y1, x2, y2))

    def draw_rect(self, x, y, w, h):
        self.calls.append(("draw_rect", x, y, w, h))

    def draw_oval(self, x, y, w, h):
        self.calls.append(("draw_oval", x, y, w, h))

    def fill_oval(self, x, y, w, h):
        self.calls.append(("fill_oval", x, y, w, h))

    def draw_polyline(self, pts):
        self.calls.append(("draw_polyline", tuple(pts)))

    def draw_polygon(self, pts):
        self.calls.append(("draw_polygon", tuple(pts)))

    def fill_polygon(self, pts):
        self.calls.append(("fill_polygon", tuple(pts)))

    def fill_path(self, pts):
        self.calls.append(("fill_path", tuple(pts)))

    def draw_string(self, s, x, y):
        self.calls.append(("draw_string", s, x, y))

    def draw_image(self, *args, **kwargs):
        self.calls.append(("draw_image", args, kwargs))


class _DummyWindow:
    """Minimal ImageWindow surrogate so imp.get_window() is non-None."""

    def __init__(self, imp):
        self.imp = imp
        self.ic = imp.get_canvas()

    def get_canvas(self):
        return self.ic


def _rgb_plane(w: int, h: int, fill=(0, 0, 0)):
    arr = np.zeros((h, w), dtype=np.uint32)
    packed = (0xFF << 24) | ((fill[0] & 0xFF) << 16) | ((fill[1] & 0xFF) << 8) | (fill[2] & 0xFF)
    arr[:] = packed
    return Plane(arr, image_plus.COLOR_RGB)


def _gray8_plane(w: int, h: int, fill=0):
    arr = np.full((h, w), fill, dtype=np.uint8)
    return Plane(arr, image_plus.GRAY8)


@pytest.fixture(autouse=True)
def _clean_ij_state():
    macro.set_options(None)
    IJ.set_macro_running(False)
    recorder.recording = False
    yield
    macro.set_options(None)
    IJ.set_macro_running(False)
    recorder.recording = False
    WindowManager.reset()
    roi_manager.reset_statics()


# ---------------------------------------------------------------------------
# 1. ImageRoi: zero NotTranscribed, new_from_image/get_processor,
#    set_zero_transparent, and draw (opacity, angle, zero_transparent, flatten)
# ---------------------------------------------------------------------------


def test_imageroi_has_no_not_transcribed_left():
    src = Path(image_roi.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    raises = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Raise)
        and isinstance(node.exc, ast.Call)
        and getattr(node.exc.func, "id", None) == "NotTranscribed"
    ]
    assert raises == []


def test_imageroi_new_from_image_and_get_processor_else_arm():
    p_gray = _gray8_plane(4, 3, fill=200)
    imp = ImagePlus("src", p_gray.pixels)
    ir = image_roi.new_from_image(2, 1, imp)
    assert image_roi.is_image_roi(ir)
    assert ir.x == 2 and ir.y == 1 and ir.width == 4 and ir.height == 3
    got = image_roi.get_processor(ir)
    assert got is not None
    assert got.image_type == image_plus.COLOR_RGB
    assert (int(got.pixels[0, 0]) & 0xFF) == 200

    # Else arm with image array on Roi.image, and bare zeroed COLOR_RGB fallback
    from_arr = Roi(0, 0, 3, 2, subtype=roi_decoder.SUBTYPE_IMAGE,
                   image=np.full((2, 3), 77, dtype=np.uint8))
    arr_cp = image_roi.get_processor(from_arr)
    assert arr_cp is not None
    assert arr_cp.image_type == image_plus.COLOR_RGB
    assert (int(arr_cp.pixels[0, 0]) & 0xFF) == 77

    bare = Roi(0, 0, 2, 2, subtype=roi_decoder.SUBTYPE_IMAGE)
    bare_cp = image_roi.get_processor(bare)
    assert bare_cp is not None and bare_cp.image_type == image_plus.COLOR_RGB
    assert bare_cp.width == 2 and bare_cp.height == 2


def test_imageroi_set_zero_transparent_and_conversion():
    # Grayscale source converts to COLOR_RGB and marks <=1 luminance pixels alpha=0
    arr = np.array([[0, 1, 2], [255, 0, 128]], dtype=np.uint8)
    ir = image_roi.new(0, 0, Plane(arr, image_plus.GRAY8))
    image_roi.set_zero_transparent(ir, True)
    assert image_roi.get_zero_transparent(ir) is True
    cp = image_roi.get_processor(ir)
    assert cp.image_type == image_plus.COLOR_RGB
    assert (int(cp.pixels[0, 0]) >> 24) & 0xFF == 0
    assert (int(cp.pixels[0, 1]) >> 24) & 0xFF == 0
    assert (int(cp.pixels[0, 2]) >> 24) & 0xFF == 0xFF
    assert (int(cp.pixels[1, 0]) >> 24) & 0xFF == 0xFF

    # Toggling False clears the flag cleanly
    image_roi.set_zero_transparent(ir, False)
    assert image_roi.get_zero_transparent(ir) is False


def test_imageroi_draw_src_over_opacity_zero_transparent_rotation_and_flatten():
    # Build a 4x4 ImageRoi with (0,0) = (0,0,0) and (2,2) = (200, 100, 40)
    src_cp = _rgb_plane(4, 4, fill=(0, 0, 0))
    src_cp.pixels[1, 1] = (0xFF << 24) | (200 << 16) | (100 << 8) | 40
    ir = image_roi.new(2, 3, src_cp)
    image_roi.set_zero_transparent(ir, True)
    image_roi.set_opacity(ir, 0.5)

    # RecordingPainter records draw_image calls
    rec = RecordingPainter()
    image_roi.draw(ir, rec, 2, 3, 4, 4, 1.0)
    assert any(op == "draw_image" for op, *_ in rec.calls)

    # RasterPainter composites onto an RGB destination using SRC_OVER + zero_transparent
    bg_packed = (0xFF << 24) | (20 << 16) | (40 << 8) | 60
    canvas_buf = np.full((10, 10), bg_packed, dtype=np.uint32)
    rp = RasterPainter(10, 10, canvas_buf)
    image_roi.draw(ir, rp, 2, 3, 4, 4, 1.0)
    # Pixel at (x=2, y=3) corresponds to src(0,0) which had luminance 0 -> untouched!
    px00 = int(canvas_buf[3, 2])
    assert ((px00 >> 16) & 0xFF, (px00 >> 8) & 0xFF, px00 & 0xFF) == (20, 40, 60)
    # Pixel at (x=3, y=4) corresponds to src(1,1)=(200,100,40) at opacity 0.5 over (20,40,60):
    # ~ 0.5*200 + 0.5*20 = 110, 0.5*100 + 0.5*40 = 70, 0.5*40 + 0.5*60 = 50
    px11 = int(canvas_buf[4, 3])
    r, g, b = (px11 >> 16) & 0xFF, (px11 >> 8) & 0xFF, px11 & 0xFF
    assert abs(r - 110) <= 2 and abs(g - 70) <= 2 and abs(b - 50) <= 2

    # Non-zero rotation angle + scaling arm runs cleanly without raising
    image_roi.set_angle(ir, 45.0)
    canvas_rot = np.full((16, 16), 0xFFFFFFFF, dtype=np.uint32)
    rp_rot = RasterPainter(16, 16, canvas_rot)
    image_roi.draw(ir, rp_rot, 4, 4, 8, 8, 2.0)
    assert np.any((canvas_rot & 0x00FFFFFF) != 0x00FFFFFF)

    # Flatten on an Overlay containing an ImageRoi works end-to-end
    base = ImagePlus("bg", _rgb_plane(12, 12, fill=(10, 20, 30)).pixels)
    ov = overlay_module.Overlay()
    ir2 = image_roi.new(1, 1, _rgb_plane(3, 3, fill=(250, 10, 10)))
    image_roi.set_opacity(ir2, 0.5)
    ov.add(ir2)
    base.set_overlay(ov)
    flat = base.flatten()
    assert flat.width == 12 and flat.height == 12
    px = int(flat.plane()[2, 2])
    rr = (px >> 16) & 0xFF
    assert 120 <= rr <= 140


# ---------------------------------------------------------------------------
# 2. Roi: preservations, start_paste, draw_roi across types, draw_pixels across types
# ---------------------------------------------------------------------------


def test_roi_preservations_get_group_color_text_guard_and_single_class():
    # Only one public Roi class in roi.py
    src = Path(roi_module.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef) and not n.name.startswith("_")]
    assert classes == ["Roi"]

    # Only get_group_color keeps NotTranscribed in roi.py
    refusing = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for sub in ast.walk(node):
                if (
                    isinstance(sub, ast.Raise)
                    and isinstance(sub.exc, ast.Call)
                    and getattr(sub.exc.func, "id", None) == "NotTranscribed"
                ):
                    refusing.add(node.name)
    # W1 (batch 2026-12-09) built `get_group_color`, so `roi.py` now holds no raise at all.
    assert refusing == set()

    roi_module._glasbey_lut = None
    try:
        assert roi_module.get_group_color(3) == roi_module.ROI_COLOR
    finally:
        roi_module._glasbey_lut = None

    # #18 font-atlas guard on unmeasured TextRoi size / mag is still enforced in draw_roi & draw_pixels
    tr_bad = Roi(1, 1, 10, 10, subtype=roi_decoder.SUBTYPE_TEXT, text="Hi", text_font=("SansSerif", 0, 99))
    with pytest.raises(NotTranscribed):
        roi_module.draw_roi(RasterPainter(20, 20), 1, 1, 10, 10, 1.0, show_handles=True, roi=tr_bad)
    with pytest.raises(NotTranscribed):
        roi_module.draw_roi(RecordingPainter(), 1, 1, 10, 10, 2.0, show_handles=True, roi=tr_bad)
    with pytest.raises(NotTranscribed):
        roi_module.draw_pixels(_gray8_plane(20, 20), tr_bad, 255)


def test_roi_start_paste_with_window_updates_clip_rect_and_repaints():
    imp = ImagePlus("paste_target", _gray8_plane(32, 32).pixels)
    ic = image_canvas.ImageCanvas(imp)
    imp.canvas = ic
    imp.win = _DummyWindow(imp)

    repaints = []
    imp.repaint_listener = lambda img: repaints.append(img)

    clip = ImagePlus("clip", _gray8_plane(8, 6, fill=99).pixels)
    pasted = Roi(4, 5, 8, 6)
    pasted.set_stroke_width(2.0)
    pasted.start_paste(clip, imp)

    assert pasted.clipboard is clip
    assert pasted.paste_snapshot is not None
    assert pasted.get_paste_mode() == roi_module.get_current_paste_mode()
    # Clip rect populated with positive margins from update_clip_rect
    assert pasted.clip_width > 8 and pasted.clip_height > 6
    assert pasted.clip_x < 4 and pasted.clip_y < 5
    # Windowed imp.draw() triggered repaint_listener
    assert imp in repaints


def test_roi_draw_roi_all_types_and_subtypes():
    from pyfiji.ij1 import shape_roi

    rois = [
        ("rect", Roi(2, 2, 10, 8)),
        ("round_rect", Roi(2, 2, 10, 8, corner_diameter=4)),
        ("oval", Roi(2, 2, 10, 8, type=roi_module.OVAL)),
        ("line", Roi(1, 2, 8, 6, type=roi_module.LINE, bounds=(1.0, 2.0, 9.0, 8.0))),
        ("polygon", Roi(2, 2, 8, 8, type=roi_module.POLYGON, xs=(2, 10, 6), ys=(2, 2, 10))),
        ("freeroi", Roi(2, 2, 8, 8, type=roi_module.FREEROI, xs=(2, 10, 6), ys=(2, 2, 10))),
        ("traced", Roi(2, 2, 8, 8, type=roi_module.TRACED_ROI, xs=(2, 10, 6), ys=(2, 2, 10))),
        ("polyline", Roi(2, 2, 8, 8, type=roi_module.POLYLINE, xs=(2, 6, 10), ys=(2, 8, 4))),
        ("freeline", Roi(2, 2, 8, 8, type=roi_module.FREELINE, xs=(2, 6, 10), ys=(2, 8, 4))),
        ("angle", Roi(2, 2, 8, 8, type=roi_module.ANGLE, xs=(2, 6, 10), ys=(2, 8, 2))),
        ("point", Roi(4, 5, 1, 1, type=roi_module.POINT, xs=(4, 7), ys=(5, 9), point_type=0, point_size=2)),
        ("arrow", Roi(2, 2, 10, 8, type=roi_module.LINE, subtype=roi_decoder.SUBTYPE_ARROW,
                      bounds=(2.0, 2.0, 12.0, 10.0), arrow_style=0, head_size=8.0)),
        ("ellipse", roi_module.make_ellipse_roi(4.0, 8.0, 14.0, 8.0, 0.5)),
        ("rotated_rect", roi_module.make_rotated_rect_roi(4.0, 8.0, 14.0, 8.0, 4.0)),
        ("text_door", Roi(2, 2, 20, 14, subtype=roi_decoder.SUBTYPE_TEXT,
                          text="A", text_font=("SansSerif", 0, 12))),
        ("image_roi", image_roi.new(1, 1, _rgb_plane(3, 3, fill=(100, 150, 200)))),
        ("composite", shape_roi.or_(Roi(2, 2, 8, 8), Roi(6, 4, 8, 8))),
    ]

    for name, r in rois:
        mag_with_handles = 1.0 if r.subtype == roi_decoder.SUBTYPE_TEXT else 2.0
        rec = RecordingPainter()
        roi_module.draw_roi(rec, 10, 10, max(1, r.width) * 2, max(1, r.height) * 2,
                            mag_with_handles, show_handles=True, roi=r)
        assert len(rec.calls) > 0, f"{name} produced no draw calls (show_handles=True)"

        rec_no_h = RecordingPainter()
        roi_module.draw_roi(rec_no_h, 10, 10, max(1, r.width), max(1, r.height), 1.0, show_handles=False, roi=r)
        assert len(rec_no_h.calls) > 0, f"{name} produced no draw calls (show_handles=False)"


def test_roi_draw_pixels_all_subtypes_and_rounded_rect():
    from pyfiji.ij1 import shape_roi

    # Rounded rect
    p = _gray8_plane(20, 20)
    r_round = Roi(2, 2, 12, 12, corner_diameter=6)
    p = roi_module.draw_pixels(p, r_round, 200)
    assert np.any(p.pixels == 200)
    # Corner (2,2) clipped by rounding
    assert int(p.pixels[2, 2]) == 0

    # Arrow (filled + double-headed + zero-length)
    for style in (0, 2):  # FILLED, OPEN
        p_arr = _gray8_plane(24, 24)
        ar = Roi(3, 4, 15, 10, type=roi_module.LINE, subtype=roi_decoder.SUBTYPE_ARROW,
                 bounds=(3.0, 4.0, 18.0, 14.0),
                 arrow_style=style, head_size=8.0, double_headed=True)
        p_arr = roi_module.draw_pixels(p_arr, ar, 180)
        assert np.any(p_arr.pixels == 180)
    # Zero-length arrow does not crash
    p_zero = _gray8_plane(16, 16)
    ar0 = Roi(5, 5, 1, 1, type=roi_module.LINE, subtype=roi_decoder.SUBTYPE_ARROW,
              bounds=(5.0, 5.0, 5.0, 5.0))
    roi_module.draw_pixels(p_zero, ar0, 150)

    # EllipseRoi & RotatedRectRoi
    el = roi_module.make_ellipse_roi(4.0, 8.0, 14.0, 8.0, 0.5)
    p_el = roi_module.draw_pixels(_gray8_plane(20, 20), el, 170)
    assert np.any(p_el.pixels == 170)

    rr = roi_module.make_rotated_rect_roi(4.0, 8.0, 14.0, 8.0, 4.0)
    p_rr = roi_module.draw_pixels(_gray8_plane(20, 20), rr, 160)
    assert np.any(p_rr.pixels == 160)

    # PointRoi (draws points directly)
    pt = Roi(5, 6, 1, 1, type=roi_module.POINT, xs=(5, 9), ys=(6, 11))
    p_pt = roi_module.draw_pixels(_gray8_plane(16, 16), pt, 210)
    assert int(p_pt.pixels[6, 5]) == 210 and int(p_pt.pixels[11, 9]) == 210

    # ShapeRoi (COMPOSITE)
    sr = shape_roi.xor_(Roi(2, 2, 6, 6), Roi(4, 4, 6, 6))
    p_sr = roi_module.draw_pixels(_gray8_plane(16, 16), sr, 190)
    assert np.any(p_sr.pixels == 190)

    # ImageRoi (no-op drawPixels matches ij1 no-op override returning cleanly)
    ir = image_roi.new(1, 1, _rgb_plane(3, 3, fill=(255, 0, 0)))
    p_ir = roi_module.draw_pixels(_rgb_plane(8, 8, fill=(0, 0, 0)), ir, 1)
    assert p_ir is not None

    # TextRoi (measured font size 12, ASCII)
    tr = Roi(2, 2, 24, 16, subtype=roi_decoder.SUBTYPE_TEXT,
             text="Ab", text_font=("SansSerif", "PLAIN", 12))
    p_tr = roi_module.draw_pixels(_gray8_plane(32, 24), tr, 255)
    assert np.any(p_tr.pixels > 0)


# ---------------------------------------------------------------------------
# 3. RoiManager: all 24 POPUP_ITEMS wired, zero NotTranscribed / _popup_refusal
# ---------------------------------------------------------------------------


def test_roimanager_has_no_not_transcribed_or_popup_refusal():
    src = Path(roi_manager.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    raises = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Raise)
        and isinstance(node.exc, ast.Call)
        and getattr(node.exc.func, "id", None) == "NotTranscribed"
    ]
    assert raises == []
    assert not hasattr(roi_manager.RoiManager, "_popup_refusal")
    assert len(roi_manager.POPUP_ITEMS) == 24


def test_roimanager_all_24_popup_items_dispatch_cleanly(monkeypatch):
    rm = roi_manager.RoiManager()
    rm.rois = [Roi(2, 2, 6, 6, name="r1"), Roi(4, 4, 6, 6, name="r2")]
    imp = ImagePlus("rm_target", _gray8_plane(20, 20).pixels)
    WindowManager.set_temp_current_image(imp)

    called = []

    def _spy(name, ret=None):
        def _fn(*args, **kwargs):
            called.append(name)
            return ret
        return _fn

    for method_name in (
        "open", "save", "draw_or_fill", "and_", "combine", "xor", "split",
        "add_particles", "multi_measure", "multi_plot", "multi_crop", "sort",
        "specify", "remove_positions", "labels", "list_rois", "interpolate_rois",
        "scale", "rotate", "translate", "help", "options",
    ):
        monkeypatch.setattr(rm, method_name, _spy(method_name))

    ij_calls = []
    monkeypatch.setattr(IJ, "run", lambda cmd, opt=None: ij_calls.append((cmd, opt)))

    for item in roi_manager.POPUP_ITEMS:
        rm.action_performed(item)

    assert ("ROI Manager Action", None) in ij_calls
    expected = {
        "open", "save", "draw_or_fill", "and_", "combine", "xor", "split",
        "add_particles", "multi_measure", "multi_plot", "multi_crop", "sort",
        "specify", "remove_positions", "labels", "list_rois", "interpolate_rois",
        "scale", "rotate", "translate", "help", "options",
    }
    assert expected.issubset(set(called))
    assert called.count("draw_or_fill") == 2


def test_roimanager_new_popup_methods_behavior(monkeypatch):
    from pyfiji.ij1.generic_dialog import GenericDialog

    rm = roi_manager.RoiManager()
    imp = ImagePlus("rm_ops", _gray8_plane(40, 40).pixels)
    WindowManager.set_temp_current_image(imp)
    rm.add_roi(Roi(10, 10, 10, 8, name="box"))

    # scale (direct & via dialog)
    rm.scale(2.0, 1.5, centered=False)
    assert rm.rois[0].width == 20 and rm.rois[0].height == 12

    # rotate (direct)
    rm.rotate(90.0)
    assert rm.rois[0].type in (roi_module.POLYGON, roi_module.RECTANGLE, roi_module.FREEROI)

    # translate (direct & dialog)
    x0, y0 = rm.rois[0].x, rm.rois[0].y
    rm.translate(3.0, -2.0)
    assert rm.rois[0].x == x0 + 3 and rm.rois[0].y == y0 - 2

    # Macro-driven options popup sets prefs & restore_centered
    IJ.set_macro_running(True)
    macro.set_options("restore use")
    recorder.recording = True
    rm.action_performed("Options...")
    assert prefs.show_all_slice_only is False
    assert roi_manager.restore_centered is True
    assert prefs.use_names_as_labels is True
    macro.set_options(None)
    IJ.set_macro_running(False)
    recorder.recording = False

    # Help & Add Particles & Specify & Labels delegate to expected IJ entry points
    macro_files = []
    ij_runs = []
    monkeypatch.setattr(IJ, "run_macro_file", lambda name, arg=None: macro_files.append((name, arg)) or "")
    monkeypatch.setattr(IJ, "run", lambda cmd, opt=None: ij_runs.append((cmd, opt)))

    rm.add_particles()
    assert macro_files == [("ij.jar:AddParticles", None)]

    rm.help()
    assert ij_runs[-1][0] == "URL..." and "analyze.html#manager" in ij_runs[-1][1]

    added_count_before = rm.get_count()
    imp.roi = Roi(1, 1, 5, 5)
    rm.specify()
    assert ("Specify...", None) in ij_runs
    assert rm.get_count() == added_count_before + 1

    rm.labels()
    assert ("Labels...", None) in ij_runs
    assert rm.labels_state is True

    # Dialog cancel path in scale / rotate / translate via GenericDialog hook
    orig_show = GenericDialog.show_dialog
    monkeypatch.setattr(GenericDialog, "show_dialog", lambda self: setattr(self, "was_canceled", True))
    rm.scale()
    rm.rotate()
    rm.translate()
    monkeypatch.setattr(GenericDialog, "show_dialog", orig_show)
