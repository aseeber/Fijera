"""Tests for wiring `Overlay.rotate` (`Overlay.java:355-368`) into `Rotator` and `Transformer`."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import colors, image_processor, roi, rotator, shape_roi, transformer
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed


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


def test_rotator_setup_creates_overlay_instance_and_empty_is_noop():
    imp = ImagePlus.from_array("empty.tif", np.zeros((20, 24), np.uint8))
    assert imp.overlay is None

    plugin = rotator.Rotator()
    plugin.setup("", imp)
    assert isinstance(plugin.overlay, Overlay)
    assert plugin.overlay == []

    plugin.run(imp.processor())
    assert imp.overlay is None


def test_rotator_rotates_rectangle_polygon_line_oval_and_shaperoi_overlays(monkeypatch):
    imp = ImagePlus.from_array("ovl.tif", np.zeros((30, 40), np.uint8))

    rect = Roi(10, 10, 8, 6, name="rect", stroke_color=colors.RED, stroke_width=2.0, position=2)
    poly = roi.polygon_roi_from_points([12, 22, 17], [8, 8, 16], roi.POLYGON, sub_pixel=False)
    poly.name = "poly"
    line = Roi(10, 15, 20, 0, type=roi.LINE, bounds=(10.0, 15.0, 30.0, 15.0), name="line")
    oval = Roi(14, 10, 10, 8, type=roi.OVAL, name="oval")
    path = shape_roi.Path()
    path.move_to(12.0, 12.0)
    path.line_to(18.0, 12.0)
    path.line_to(15.0, 18.0)
    path.close_path()
    comp = shape_roi.new(path)
    comp.name = "shape"

    src = _configured_overlay(rect, poly, line, oval, comp)
    imp.overlay = src

    monkeypatch.setattr(rotator, "ANGLE", 90.0)
    plugin = rotator.Rotator()
    plugin.setup("", imp)
    plugin.run(imp.processor())

    out_ovl = imp.overlay
    assert isinstance(out_ovl, Overlay)
    assert out_ovl is not src
    assert out_ovl.size() == 5
    _assert_same_properties(src, out_ovl)

    r_rot, p_rot, l_rot, o_rot, c_rot = out_ovl
    assert r_rot.name == "rect"
    assert r_rot.stroke_color == colors.RED
    assert r_rot.stroke_width == 2.0
    assert r_rot.position == 2
    assert r_rot.type == roi.POLYGON

    assert p_rot.name == "poly" and p_rot.type == roi.POLYGON
    assert l_rot.name == "line" and l_rot.type == roi.LINE
    # Horizontal line (10,15)-(30,15) rotated +90 deg around (20, 15) becomes vertical (20,5)-(20,25)
    x1, y1, x2, y2 = roi.line_ends(l_rot)
    assert (x1, y1, x2, y2) == pytest.approx((20.0, 5.0, 20.0, 25.0), abs=1e-4)

    assert o_rot.name == "oval" and o_rot.type == roi.FREEROI
    assert c_rot.name == "shape" and c_rot.type == roi.COMPOSITE


def test_rotator_arbitrary_angle_skips_grid_and_respects_hide_overlay(monkeypatch):
    imp = ImagePlus.from_array("grid.tif", np.zeros((32, 32), np.uint8))
    rect = Roi(8, 8, 8, 6, name="box")
    grid_path = shape_roi.Path()
    grid_path.move_to(16.0, 0.0)
    grid_path.line_to(16.0, 32.0)
    grid_roi = shape_roi.new(grid_path)
    grid_roi.name = rotator.GRID
    grid_bounds_before = grid_roi.bounds_rect()
    grid_segments_before = shape_roi.get_shape(grid_roi).segments

    src = _configured_overlay(rect, grid_roi)
    imp.overlay = src

    monkeypatch.setattr(rotator, "ANGLE", 37.5)
    plugin = rotator.Rotator()
    plugin.setup("", imp)
    plugin.run(imp.processor())

    out_ovl = imp.overlay
    assert out_ovl is not src
    assert out_ovl.size() == 2
    _assert_same_properties(src, out_ovl)
    assert out_ovl[0].type == roi.POLYGON
    assert out_ovl[0].bounds_rect() != rect.bounds_rect()
    assert out_ovl[1].name == rotator.GRID
    assert out_ovl[1].bounds_rect() == grid_bounds_before
    assert shape_roi.get_shape(out_ovl[1]).segments == grid_segments_before

    # Hidden overlay: Rotator.run skips rotate_overlay (:77)
    imp_hidden = ImagePlus.from_array("hidden.tif", np.zeros((32, 32), np.uint8))
    hidden_rect = Roi(8, 8, 8, 6, name="hidden")
    hidden_ovl = Overlay([hidden_rect])
    imp_hidden.overlay = hidden_ovl
    imp_hidden.set_hide_overlay(True)

    plugin_hidden = rotator.Rotator()
    plugin_hidden.setup("", imp_hidden)
    plugin_hidden.run(imp_hidden.processor())
    assert imp_hidden.overlay is hidden_ovl
    assert imp_hidden.overlay[0].bounds_rect() == (8, 8, 8, 6)


def test_rotator_uses_integer_half_center_on_odd_image_dimensions(monkeypatch):
    # 41 x 31 -> Rotator passes ip.getWidth()/2 == 20, ip.getHeight()/2 == 15
    imp = ImagePlus.from_array("odd.tif", np.zeros((31, 41), np.uint8))
    line = Roi(20, 10, 0, 10, type=roi.LINE, bounds=(20.0, 10.0, 20.0, 20.0))
    imp.overlay = Overlay([line])

    monkeypatch.setattr(rotator, "ANGLE", 90.0)
    plugin = rotator.Rotator()
    plugin.setup("", imp)
    plugin.run(imp.processor())

    x1, y1, x2, y2 = roi.line_ends(imp.overlay[0])
    # Rotating (20,10)-(20,20) by +90 around (20, 15) gives (25,15)-(15,15);
    # about (20.5, 15.5) it would instead land at y=15.0 rather than 15.0/16.0 shifted.
    assert (x1, y1, x2, y2) == pytest.approx((25.0, 15.0, 15.0, 15.0), abs=1e-4)


def test_rotator_keeps_honest_refusal_for_rounded_rectangle_overlay(monkeypatch):
    imp = ImagePlus.from_array("rr.tif", np.zeros((24, 24), np.uint8))
    rounded = Roi(4, 4, 10, 10, corner_diameter=4)
    imp.overlay = Overlay([rounded])

    monkeypatch.setattr(rotator, "ANGLE", 45.0)
    plugin = rotator.Rotator()
    plugin.setup("", imp)
    with pytest.raises(NotTranscribed, match=r"ShapeRoi\.getFloatPolygon"):
        plugin.run(imp.processor())


def test_transformer_rotates_and_translates_line_overlay_right_and_left():
    # Square 20 x 20 (diff1 == diff2 == 0.0): Rotate 90 Right / Left preserves exact line_ends
    imp_sq = ImagePlus.from_array("sq.tif", np.zeros((20, 20), np.uint8))
    line_sq = Roi(4, 6, 12, 0, type=roi.LINE, bounds=(4.0, 6.0, 16.0, 6.0),
                  name="seg", stroke_color=colors.CYAN, stroke_width=1.5, position=1)
    src = _configured_overlay(line_sq)
    imp_sq.overlay = src

    plugin_r = transformer.Transformer()
    plugin_r.setup("right", imp_sq)
    assert plugin_r.run(image_processor.Plane(imp_sq.plane(), GRAY8)) is None
    assert (imp_sq.width, imp_sq.height) == (20, 20)

    right_ovl = imp_sq.overlay
    assert isinstance(right_ovl, Overlay)
    assert right_ovl is not src
    assert right_ovl.size() == 1
    _assert_same_properties(src, right_ovl)
    assert right_ovl[0].name == "seg"
    assert right_ovl[0].stroke_color == colors.CYAN
    assert right_ovl[0].stroke_width == 1.5
    assert right_ovl[0].position == 1
    # Rotate 90 Right on 20x20: (x, y) -> (20 - y, x) => (4, 6)->(14, 4), (16, 6)->(14, 16)
    assert roi.line_ends(right_ovl[0]) == pytest.approx((14.0, 4.0, 14.0, 16.0), abs=1e-4)

    plugin_l = transformer.Transformer()
    plugin_l.setup("left", imp_sq)
    assert plugin_l.run(image_processor.Plane(imp_sq.plane(), GRAY8)) is None
    left_ovl = imp_sq.overlay
    assert isinstance(left_ovl, Overlay)
    _assert_same_properties(right_ovl, left_ovl)
    assert roi.line_ends(left_ovl[0]) == pytest.approx((4.0, 6.0, 16.0, 6.0), abs=1e-4)

    # Non-square 24 x 18: xcenter=12.0, ycenter=9.0, diff1=3.0, diff2=-3.0 (integral shift).
    # Rotate gives (15, 1)-(15, 13) with bounds_rect (15, 1, 1, 13); translate_double(-3, 3)
    # shifts bounds_rect to (12, 4, 1, 13) matching (18 - 6, 4).
    imp_ns = ImagePlus.from_array("nonsq.tif", np.zeros((18, 24), np.uint8))
    imp_ns.overlay = Overlay([Roi(4, 6, 12, 0, type=roi.LINE, bounds=(4.0, 6.0, 16.0, 6.0))])
    plugin_ns = transformer.Transformer()
    plugin_ns.setup("right", imp_ns)
    assert plugin_ns.run(image_processor.Plane(imp_ns.plane(), GRAY8)) is None
    assert (imp_ns.width, imp_ns.height) == (18, 24)
    assert imp_ns.overlay[0].bounds_rect() == (12, 4, 1, 13)


def test_transformer_uses_float_half_center_unlike_rotator():
    # 21 x 21: Transformer uses 21/2.0 == 10.5 (with diff1=diff2=0.0); Rotator uses 21//2 == 10.
    imp_t = ImagePlus.from_array("odd_sq_t.tif", np.zeros((21, 21), np.uint8))
    imp_t.overlay = Overlay([
        Roi(5, 6, 10, 0, type=roi.LINE, bounds=(5.0, 6.0, 15.0, 6.0))
    ])
    plugin_t = transformer.Transformer()
    plugin_t.setup("right", imp_t)
    plugin_t.run(image_processor.Plane(imp_t.plane(), GRAY8))
    # Around (10.5, 10.5): (5,6)->(15,5) and (15,6)->(15,15)
    assert roi.line_ends(imp_t.overlay[0]) == pytest.approx((15.0, 5.0, 15.0, 15.0), abs=1e-4)

    imp_r = ImagePlus.from_array("odd_sq_r.tif", np.zeros((21, 21), np.uint8))
    imp_r.overlay = Overlay([
        Roi(5, 6, 10, 0, type=roi.LINE, bounds=(5.0, 6.0, 15.0, 6.0))
    ])
    old_angle = rotator.ANGLE
    rotator._set_angle(90.0)
    try:
        plugin_r = rotator.Rotator()
        plugin_r.setup("", imp_r)
        plugin_r.run(imp_r.processor())
    finally:
        rotator._set_angle(old_angle)
    # Around (10, 10): (5,6)->(14,5) and (15,6)->(14,15)
    assert roi.line_ends(imp_r.overlay[0]) == pytest.approx((14.0, 5.0, 14.0, 15.0), abs=1e-4)


def test_transformer_subpixel_and_fractional_shift_reach_roi_translate_refusal():
    # Overlay.rotate runs cleanly; Overlay.translate_double downstream meets Roi.translate:295-298
    imp_rect = ImagePlus.from_array("rect_t.tif", np.zeros((20, 20), np.uint8))
    imp_rect.overlay = Overlay([Roi(4, 4, 6, 6)])
    plugin_rect = transformer.Transformer()
    plugin_rect.setup("right", imp_rect)
    with pytest.raises(NotTranscribed, match=r"Roi\.translate:295-298"):
        plugin_rect.run(image_processor.Plane(imp_rect.plane(), GRAY8))

    # 21 x 20 -> diff1 = 0.5, diff2 = -0.5 (fractional shift) on a non-subpixel LINE
    imp_frac = ImagePlus.from_array("frac_t.tif", np.zeros((20, 21), np.uint8))
    imp_frac.overlay = Overlay([
        Roi(4, 6, 10, 0, type=roi.LINE, bounds=(4.0, 6.0, 14.0, 6.0))
    ])
    plugin_frac = transformer.Transformer()
    plugin_frac.setup("right", imp_frac)
    with pytest.raises(NotTranscribed, match=r"Roi\.translate:295-298"):
        plugin_frac.run(image_processor.Plane(imp_frac.plane(), GRAY8))
