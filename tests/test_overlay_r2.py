"""Tests for Ruling R2 (#646 / #650): `ij1.overlay.Overlay`, `ImageCanvas` & `ui.canvas` labels."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import colors, image_canvas, macro, overlay as overlay_module, roi
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.raster_painter import RasterPainter


class _RecordingPainter:
    """Minimal `Painter` recording draw calls for headless `ImageCanvas` verification."""

    def __init__(self):
        self.ops: list[tuple] = []

    def set_antialias(self, on: bool) -> None:
        self.ops.append(("set_antialias", on))

    def set_text_antialias(self, on: bool) -> None:
        self.ops.append(("set_text_antialias", on))

    def set_font(self, pixel_size: int, bold: bool = False) -> None:
        self.ops.append(("set_font", pixel_size, bold))

    def set_stroke_width(self, width: float) -> None:
        self.ops.append(("set_stroke_width", width))

    def set_color(self, rgb) -> None:
        self.ops.append(("set_color", tuple(rgb)))

    def fill_rect(self, x: int, y: int, w: int, h: int) -> None:
        self.ops.append(("fill_rect", x, y, w, h))

    def fill_round_rect(self, x: int, y: int, w: int, h: int, aw: int, ah: int) -> None:
        self.ops.append(("fill_round_rect", x, y, w, h, aw, ah))

    def draw_line(self, x1: int, y1: int, x2: int, y2: int) -> None:
        self.ops.append(("draw_line", x1, y1, x2, y2))

    def draw_rect(self, x: int, y: int, w: int, h: int) -> None:
        self.ops.append(("draw_rect", x, y, w, h))

    def draw_oval(self, x: int, y: int, w: int, h: int) -> None:
        self.ops.append(("draw_oval", x, y, w, h))

    def fill_oval(self, x: int, y: int, w: int, h: int) -> None:
        self.ops.append(("fill_oval", x, y, w, h))

    def draw_polyline(self, pts) -> None:
        self.ops.append(("draw_polyline", tuple(pts)))

    def draw_polygon(self, pts) -> None:
        self.ops.append(("draw_polygon", tuple(pts)))

    def fill_polygon(self, pts) -> None:
        self.ops.append(("fill_polygon", tuple(pts)))

    def fill_path(self, pts) -> None:
        self.ops.append(("fill_path", tuple(pts)))

    def draw_string(self, s: str, x: int, y: int) -> None:
        self.ops.append(("draw_string", s, x, y))


def _configured_overlay(*rois) -> Overlay:
    ovl = Overlay(list(rois))
    ovl.draw_labels(True)
    ovl.draw_names(True)
    ovl.draw_backgrounds(True)
    ovl.set_label_color(colors.RED)
    ovl.set_label_font(("SansSerif", "BOLD", 14), True)
    ovl.set_is_calibration_bar(True)
    ovl.selectable(False)
    ovl.set_draggable(False)
    return ovl


def _assert_same_properties(a: Overlay, b: Overlay) -> None:
    assert a.get_draw_labels() == b.get_draw_labels()
    assert a.get_draw_names() == b.get_draw_names()
    assert a.get_draw_backgrounds() == b.get_draw_backgrounds()
    assert a.get_label_color() == b.get_label_color()
    assert a.get_label_font() == b.get_label_font()
    assert a.scalable_labels() == b.scalable_labels()
    assert a.is_calibration_bar() == b.is_calibration_bar()
    assert a.is_selectable() == b.is_selectable()
    assert a.is_draggable() == b.is_draggable()


# ---------------------------------------------------------------------------
# 1. ImagePlus.overlay property and Overlay list compatibility
# ---------------------------------------------------------------------------

def test_image_plus_overlay_property_wraps_list_and_preserves_overlay_identity():
    imp = ImagePlus.from_array("a.tif", np.zeros((16, 16), np.uint8))
    assert imp.overlay is None
    assert imp.get_overlay() is None

    r = Roi(2, 2, 4, 4)
    imp.overlay = [r]
    assert isinstance(imp.overlay, Overlay)
    assert imp.overlay == [r]
    assert imp.get_overlay() is imp.overlay

    custom = _configured_overlay(r)
    imp.overlay = custom
    assert imp.overlay is custom

    imp.set_hide_overlay(True)
    imp.set_overlay(custom)
    assert imp.overlay is custom
    assert imp.get_hide_overlay() is False

    imp.overlay = None
    assert imp.overlay is None


# ---------------------------------------------------------------------------
# 2. Overlay methods and backing fields
# ---------------------------------------------------------------------------

def test_overlay_constructors_and_basic_collection_methods():
    empty = Overlay()
    assert isinstance(empty, list)
    assert empty.size() == 0
    assert empty.get_draw_labels() is False
    assert empty.get_draw_names() is False
    assert empty.get_draw_backgrounds() is False
    assert empty.get_label_color() is None
    assert empty.get_label_font() is None
    assert empty.scalable_labels() is False
    assert empty.is_calibration_bar() is False
    assert empty.is_selectable() is True
    assert empty.is_draggable() is True

    r1 = Roi(1, 1, 5, 5, name="a")
    r2 = Roi(10, 10, 5, 5, name="b")
    r3 = Roi(20, 20, 5, 5, name="a")

    ovl = Overlay(r1)
    assert ovl.size() == 1
    ovl.add(None)
    assert ovl.size() == 1
    ovl.add(r2, "b2")
    assert r2.name == "b2"
    ovl.add_element(r3)
    assert ovl.contains(r3) is True
    assert ovl.get(-1) is None
    assert ovl.get(99) is None
    assert ovl.get(0) is r1
    assert ovl.get("a") is r3           # backwards search
    assert ovl.get("missing") is None
    assert ovl.get_index("a") == 2
    assert ovl.get_index(None) == -1
    assert ovl.to_array([0, 99, -1, 2]) == [r1, r3]

    r4 = Roi(30, 30, 4, 4, name="replaced")
    ovl.set(r4, 1)
    assert ovl.get(1) is r4
    with pytest.raises(ValueError):
        ovl.set(r4, -1)
    with pytest.raises(ValueError):
        ovl.set(r4, 10)

    ovl2 = Overlay(Roi(0, 0, 2, 2))
    assert ovl.add(ovl2) is ovl
    assert ovl.size() == 4

    ovl.remove(-1)                      # guarded no-op
    assert ovl.size() == 4
    ovl.remove("a")                     # removes BOTH "a" entries
    assert [r.name for r in ovl] == ["replaced", None]
    ovl.remove(r4)
    assert ovl.size() == 1
    ovl.clear()
    assert ovl.size() == 0


def test_overlay_index_at_rectangle_and_line():
    rect = Roi(10, 10, 10, 10)
    line = Roi(30, 30, 20, 0, type=roi.LINE, bounds=(30.0, 30.0, 50.0, 30.0))
    ovl = Overlay([rect, line])
    assert ovl.index_at(15, 15) == 0
    assert ovl.index_at(40, 32) == 1    # within Line.getFloatPolygon(10)
    assert ovl.index_at(0, 0) == -1


def test_overlay_bulk_style_and_translate_and_to_string():
    r1 = Roi(2, 3, 6, 6)
    r2 = Roi(10, 12, 4, 4)
    ovl = Overlay([r1, r2])
    ovl.set_stroke_color(colors.BLUE)
    ovl.set_stroke_width(3.0)
    assert r1.stroke_color == colors.BLUE and r2.stroke_width == 3.0
    ovl.set_fill_color(colors.GREEN)
    assert r1.fill_color == colors.GREEN and r1.stroke_color is None

    ovl.translate(2, -1)
    assert r1.bounds_rect() == (4, 2, 6, 6)
    ovl.translate_double(1.0, 2.0)
    assert r1.bounds_rect() == (5, 4, 6, 6)

    ovl.set_label_font_size(16, "scale bold back")
    assert ovl.get_draw_labels() is True
    assert ovl.scalable_labels() is True
    assert ovl.get_draw_backgrounds() is True
    assert ovl.get_label_font() == ("SansSerif", "BOLD", 16)
    ovl.set_label_color(colors.RED)
    assert ovl.to_string() == "Overlay[size=2 scale red]"


def test_overlay_xor_refuses_honestly():
    ovl = Overlay([Roi(0, 0, 5, 5), Roi(3, 3, 5, 5)])
    with pytest.raises(NotTranscribed, match=r"Roi\.xor"):
        ovl.xor([0, 1])


def test_overlay_property_preservation_across_create_duplicate_crop_scale_rotate():
    r1 = Roi(4, 4, 8, 8, name="r1")
    r2 = Roi(20, 20, 6, 6, name="|GRID|")
    src = _configured_overlay(r1, r2)

    created = src.create()
    assert isinstance(created, Overlay) and len(created) == 0
    _assert_same_properties(src, created)

    dup = src.duplicate()
    assert isinstance(dup, Overlay) and len(dup) == 2 and dup[0] is not r1
    _assert_same_properties(src, dup)

    cropped = src.crop((2, 2, 12, 12))
    assert isinstance(cropped, Overlay) and len(cropped) == 1
    assert cropped[0].bounds_rect() == (2, 2, 8, 8)
    _assert_same_properties(src, cropped)

    scaled = src.scale(2.0, 2.0)
    assert isinstance(scaled, Overlay) and len(scaled) == 2
    _assert_same_properties(src, scaled)

    rotated = src.rotate(90.0, 10.0, 10.0)
    assert isinstance(rotated, Overlay) and len(rotated) == 2
    assert rotated[1].name == "|GRID|" and rotated[1].bounds_rect() == r2.bounds_rect()
    _assert_same_properties(src, rotated)

    # Module-level helpers also return Overlay and preserve properties
    for result in (
        overlay_module.duplicate(src),
        overlay_module.crop_rect(src, (2, 2, 12, 12)),
        overlay_module.scale(src, 2.0, 2.0),
        overlay_module.rotate(src, 90.0, 10.0, 10.0),
    ):
        assert isinstance(result, Overlay)
        _assert_same_properties(src, result)


def test_overlay_measure_fill_stack_and_update_table_overlay():
    arr = np.full((16, 16), 10, dtype=np.uint8)
    arr[2:6, 2:6] = 50
    imp = ImagePlus.from_array("m.tif", arr)
    ovl = Overlay([Roi(2, 2, 4, 4, name="1"), Roi(8, 8, 4, 4, name="2"), Roi(12, 2, 2, 2, name="3")])
    imp.overlay = ovl

    rt = ovl.measure(imp)
    assert rt.size() == 3
    assert rt.show_row_numbers() is True
    assert imp.roi is None

    # fill()
    draws = []
    imp.repaint_listener = draws.append
    ovl.fill(imp, foreground=colors.WHITE, background=colors.BLACK)
    plane = imp.plane()
    assert int(plane[0, 0]) == 0
    assert int(plane[3, 3]) == 255
    assert int(plane[9, 9]) == 255
    assert draws == [imp]

    # update_table_overlay()
    Overlay.update_table_overlay(imp, 1, 1, 3)
    assert [r.name for r in imp.overlay] == ["1", "2"]
    Overlay.update_table_overlay(imp, 1, 1, 2)
    assert [r.name for r in imp.overlay] == ["1"]
    # Deleting the final single element (count == 1) clears imp.overlay without a dialog
    Overlay.update_table_overlay(imp, 0, 0, 1)
    assert imp.overlay is None

    # create_stack_overlay()
    stack_ovl = Overlay.create_stack_overlay([Roi(5, 6, 4, 4), Roi(7, 8, 3, 3)])
    assert isinstance(stack_ovl, Overlay) and stack_ovl.size() == 2
    assert stack_ovl[0].bounds_rect() == (0, 0, 4, 4) and stack_ovl[0].position == 1
    assert stack_ovl[1].bounds_rect() == (0, 0, 3, 3) and stack_ovl[1].position == 2


# ---------------------------------------------------------------------------
# 3. ImageCanvas label drawing, init_graphics, label_rects, and flatten
# ---------------------------------------------------------------------------

def test_image_canvas_init_graphics_contrast_rules():
    imp = ImagePlus.from_array("c.tif", np.zeros((32, 32), np.uint8))
    ic = image_canvas.ImageCanvas(imp)
    rec = _RecordingPainter()

    ovl = Overlay()
    ovl.draw_backgrounds(True)
    # Dark text -> white background
    ic.init_graphics(ovl, rec, (0, 0, 0), colors.YELLOW)
    assert ic.label_color == (0, 0, 0) and ic.bg_color == (255, 255, 255)
    # Bright text -> black background
    ic.init_graphics(ovl, rec, (255, 255, 255), colors.YELLOW)
    assert ic.bg_color == (0, 0, 0)
    # Pure green special case (:389) -> brightness=255 -> black background
    ic.init_graphics(ovl, rec, (0, 255, 0), colors.YELLOW)
    assert ic.bg_color == (0, 0, 0)
    # text_color=None -> contrast against defaultColor (:393-402)
    ic.init_graphics(ovl, rec, None, (0, 0, 0))
    assert ic.label_color == (255, 255, 255) and ic.bg_color == (0, 0, 0)
    ic.init_graphics(ovl, rec, None, (255, 255, 255))
    assert ic.label_color == (0, 0, 0) and ic.bg_color == (255, 255, 255)


def test_image_canvas_draws_overlay_labels_and_records_label_rects():
    imp = ImagePlus.from_array("l.tif", np.zeros((80, 80), np.uint8))
    ovl = Overlay([Roi(4, 4, 20, 20, name="alpha"), Roi(30, 10, 45, 45, name="beta")])
    imp.overlay = ovl

    ic = image_canvas.ImageCanvas(imp)

    # drawLabels=False -> no draw_string, label_rects is None
    rec_off = _RecordingPainter()
    ic.paint(rec_off)
    assert ic.label_rects is None
    assert not any(op[0] == "draw_string" for op in rec_off.ops)

    # drawLabels=True (numbers, default null font -> 9 for <=40 and 12 for >40)
    ovl.draw_labels(True)
    ovl.draw_backgrounds(True)
    rec_num = _RecordingPainter()
    ic.paint(rec_num)
    drawn_strings = [op[1] for op in rec_num.ops if op[0] == "draw_string"]
    drawn_fonts = [op[1:] for op in rec_num.ops if op[0] == "set_font"]
    assert drawn_strings == ["1", "2"]
    assert drawn_fonts == [(9, False), (12, False)]
    assert any(op[0] == "fill_round_rect" for op in rec_num.ops)
    assert ic.label_rects is not None and len(ic.label_rects) == 2
    assert all(r is not None and r[2] > 0 and r[3] > 0 for r in ic.label_rects)

    # drawNames=True + scalable font at 2x magnification
    ovl.draw_names(True)
    ovl.set_label_font(("SansSerif", "BOLD", 12), scalable=True)
    ic.set_magnification(2.0)
    rec_names = _RecordingPainter()
    ic.paint(rec_names)
    assert [op[1] for op in rec_names.ops if op[0] == "draw_string"] == ["alpha", "beta"]
    assert [op[1:] for op in rec_names.ops if op[0] == "set_font"] == [(24, True), (24, True)]


def test_flatten_inks_overlay_labels_when_enabled():
    imp = ImagePlus.from_array("flat.tif", np.zeros((48, 48), np.uint8))
    ovl = Overlay([Roi(8, 8, 30, 30)])
    imp.overlay = ovl
    flat_no_labels = imp.flatten()

    ovl.draw_labels(True)
    ovl.set_label_color(colors.RED)
    ovl.set_label_font(("SansSerif", "PLAIN", 12))
    flat_with_labels = imp.flatten()

    assert flat_with_labels.image_type == COLOR_RGB
    assert not np.array_equal(flat_no_labels.plane(), flat_with_labels.plane())
    # Verify red label ink landed inside the ROI interior (away from the yellow border)
    interior = flat_with_labels.plane()[12:34, 12:34]
    red_channel = (interior >> 16) & 0xFF
    assert int(red_channel.max()) > 0


# ---------------------------------------------------------------------------
# 4. Offscreen QImage Canvas._paint_overlay label rendering (no .show())
# ---------------------------------------------------------------------------

def test_ui_canvas_paint_overlay_renders_labels_offscreen(app):
    from PySide6.QtGui import QImage, QPainter                   # noqa: PLC0415

    from pyfiji.ui.canvas import Canvas                          # noqa: PLC0415

    imp = ImagePlus.from_array("qt.tif", np.zeros((64, 64), np.uint8))
    ovl = Overlay([Roi(8, 8, 48, 48, name="Cell1")])
    imp.overlay = ovl

    canvas = Canvas(win=None, imp=imp)
    canvas.fit(64, 64)

    def _render_bytes():
        img = QImage(64, 64, QImage.Format_RGB32)
        img.fill(0)
        qp = QPainter(img)
        try:
            canvas._paint_overlay(qp, imp.overlay)
        finally:
            qp.end()
        ptr = img.bits()
        return np.frombuffer(ptr, dtype=np.uint32, count=64 * 64).reshape(64, 64).copy()

    before = _render_bytes()
    assert canvas.state.label_rects is None

    ovl.draw_labels(True)
    ovl.draw_names(True)
    ovl.draw_backgrounds(True)
    ovl.set_label_color(colors.RED)
    ovl.set_label_font(("SansSerif", "BOLD", 14))
    after = _render_bytes()

    assert canvas.state.label_rects is not None and len(canvas.state.label_rects) == 1
    assert canvas.state.label_rects[0] is not None
    assert not np.array_equal(before, after)
    # Interior of the 48x48 box (12..52) had no ink before and has red label ink now
    diff_interior = after[12:52, 12:52] != before[12:52, 12:52]
    assert int(diff_interior.sum()) > 0
    red_pixels = ((after[12:52, 12:52] >> 16) & 0xFF) > 128
    assert int(red_pixels.sum()) > 0
