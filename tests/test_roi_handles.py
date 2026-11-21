"""Tests for `ij1/roi.py` handle hit-testing, move, and resize geometry (Brief B9-2).

Oracle: ImageJ 1.54p source (`Roi.java:255-291, 943-991, 1560-1585`,
`OvalRoi.java:70-102, 377-401`, `Line.java:161-235, 350-364, 585-599`,
`PolygonRoi.java:609-644, 692-745, 1219-1234`).
"""
from __future__ import annotations

import math

import pytest

from pyfiji.ij1 import image_canvas, roi, shape_roi


# ---------------------------------------------------------------------------
# handle_positions
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("mag", [0.5, 1.0, 4.0])
@pytest.mark.parametrize("src", [(0, 0), (10, 5)])
def test_handle_positions_rectangle(mag, src):
    src_x, src_y = src
    r = roi.Roi(x=20, y=30, width=40, height=20, type=roi.RECTANGLE)
    pts = roi.handle_positions(r, src_x, src_y, mag)
    assert len(pts) == 8

    sx1 = image_canvas.screen_x(src_x, 20, mag)
    sy1 = image_canvas.screen_x(src_y, 30, mag)
    sx3 = image_canvas.screen_x(src_x, 60, mag)
    sy3 = image_canvas.screen_x(src_y, 50, mag)
    sx2 = sx1 + int((sx3 - sx1) / 2)
    sy2 = sy1 + int((sy3 - sy1) / 2)
    assert pts == [
        (sx1, sy1),  # 0 NW
        (sx2, sy1),  # 1 N
        (sx3, sy1),  # 2 NE
        (sx3, sy2),  # 3 E
        (sx3, sy3),  # 4 SE
        (sx2, sy3),  # 5 S
        (sx1, sy3),  # 6 SW
        (sx1, sy2),  # 7 W
    ]


@pytest.mark.parametrize("mag", [0.5, 1.0, 4.0])
@pytest.mark.parametrize("src", [(0, 0), (8, 12)])
def test_handle_positions_oval(mag, src):
    src_x, src_y = src
    r = roi.Roi(x=20, y=30, width=100, height=60, type=roi.OVAL)
    pts = roi.handle_positions(r, src_x, src_y, mag)
    assert len(pts) == 8

    sx1 = image_canvas.screen_x(src_x, 20, mag)
    sy1 = image_canvas.screen_x(src_y, 30, mag)
    sx3 = image_canvas.screen_x(src_x, 120, mag)
    sy3 = image_canvas.screen_x(src_y, 90, mag)
    sx2 = sx1 + int((sx3 - sx1) / 2)
    sy2 = sy1 + int((sy3 - sy1) / 2)
    sw2 = int(0.14645 * (sx3 - sx1))
    sh2 = int(0.14645 * (sy3 - sy1))
    assert pts == [
        (sx1 + sw2, sy1 + sh2),  # 0 NW
        (sx2, sy1),              # 1 N
        (sx3 - sw2, sy1 + sh2),  # 2 NE
        (sx3, sy2),              # 3 E
        (sx3 - sw2, sy3 - sh2),  # 4 SE
        (sx2, sy3),              # 5 S
        (sx1 + sw2, sy3 - sh2),  # 6 SW
        (sx1, sy2),              # 7 W
    ]


@pytest.mark.parametrize("mag", [0.5, 1.0, 4.0])
@pytest.mark.parametrize("src", [(0, 0), (5, 10)])
def test_handle_positions_line(mag, src):
    src_x, src_y = src
    r = roi.Roi(
        x=10, y=20, width=41, height=21, type=roi.LINE,
        bounds=(50.0, 40.0, 10.0, 20.0),  # reversed direction
    )
    pts = roi.handle_positions(r, src_x, src_y, mag)
    assert len(pts) == 3

    sx1 = image_canvas.screen_x(src_x, 50.0, mag)
    sy1 = image_canvas.screen_x(src_y, 40.0, mag)
    sx2 = image_canvas.screen_x(src_x, 10.0, mag)
    sy2 = image_canvas.screen_x(src_y, 20.0, mag)
    sx3 = sx1 + int((sx2 - sx1) / 2)
    sy3 = sy1 + int((sy2 - sy1) / 2)
    assert pts == [(sx1, sy1), (sx2, sy2), (sx3, sy3)]


@pytest.mark.parametrize("roi_type", [roi.POLYGON, roi.POLYLINE, roi.ANGLE])
@pytest.mark.parametrize("mag", [0.5, 1.0, 4.0])
def test_handle_positions_polygon_family(roi_type, mag):
    r = roi.polygon_roi_from_points([10, 40, 25], [15, 20, 55], roi_type)
    pts = roi.handle_positions(r, 4, 6, mag)
    assert pts == [
        (image_canvas.screen_x(4, 10, mag), image_canvas.screen_x(6, 15, mag)),
        (image_canvas.screen_x(4, 40, mag), image_canvas.screen_x(6, 20, mag)),
        (image_canvas.screen_x(4, 25, mag), image_canvas.screen_x(6, 55, mag)),
    ]


@pytest.mark.parametrize("roi_type", [roi.POINT, roi.FREEROI, roi.TRACED_ROI, roi.FREELINE])
def test_handle_positions_empty_for_non_handle_types(roi_type):
    r = roi.polygon_roi_from_points([10, 20, 15], [10, 15, 25], roi_type)
    assert roi.handle_positions(r, 0, 0, 1.0) == []


def test_handle_positions_empty_for_composite_and_floating_paste():
    p = shape_roi.Path()
    p.append_polygon([10.0, 30.0, 30.0, 10.0], [10.0, 10.0, 30.0, 30.0], 4)
    comp = shape_roi.new(p)
    assert roi.handle_positions(comp, 0, 0, 1.0) == []

    pasting = roi.Roi(10, 10, 20, 20, type=roi.RECTANGLE)
    pasting.clipboard = object()
    assert roi.handle_positions(pasting, 0, 0, 1.0) == []


# ---------------------------------------------------------------------------
# is_handle
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("mag", [0.5, 1.0, 4.0])
@pytest.mark.parametrize("roi_type", [roi.RECTANGLE, roi.OVAL])
def test_is_handle_rect_and_oval_all_eight_handles(mag, roi_type):
    r = roi.Roi(x=20, y=30, width=100, height=80, type=roi_type)
    src_x, src_y = 5, 10
    pts = roi.handle_positions(r, src_x, src_y, mag)
    for idx, (hx, hy) in enumerate(pts):
        assert roi.is_handle(r, hx, hy, src_x, src_y, mag) == idx
        assert roi.is_handle(r, hx + 5, hy - 5, src_x, src_y, mag) == idx
    # Centre of large ROI misses every handle
    cx = image_canvas.screen_x(src_x, 70, mag)
    cy = image_canvas.screen_x(src_y, 70, mag)
    assert roi.is_handle(r, cx, cy, src_x, src_y, mag) == -1
    # Just outside tolerance of NW handle (6 px away on both axes)
    nw_x, nw_y = pts[0]
    assert roi.is_handle(r, nw_x - 6, nw_y - 6, src_x, src_y, mag) == -1


def test_is_handle_line_endpoints_midpoint_and_stroke_width():
    r = roi.Roi(x=10, y=20, width=101, height=41, type=roi.LINE,
                bounds=(10.0, 20.0, 110.0, 60.0))
    pts = roi.handle_positions(r, 0, 0, 1.0)
    assert pts == [(10, 20), (110, 60), (60, 40)]

    assert roi.is_handle(r, 10, 20, 0, 0, 1.0) == 0
    assert roi.is_handle(r, 15, 25, 0, 0, 1.0) == 0
    assert roi.is_handle(r, 16, 20, 0, 0, 1.0) == -1

    assert roi.is_handle(r, 110, 60, 0, 0, 1.0) == 1
    assert roi.is_handle(r, 105, 55, 0, 0, 1.0) == 1

    # Midpoint has +1 extra margin per Line.java:593-597
    assert roi.is_handle(r, 60, 40, 0, 0, 1.0) == 2
    assert roi.is_handle(r, 66, 46, 0, 0, 1.0) == 2
    assert roi.is_handle(r, 67, 40, 0, 0, 1.0) == -1

    # Wide line grows tolerance by int(log(stroke_width)) (Line.java:587)
    wide = roi.Roi(x=10, y=20, width=101, height=41, type=roi.LINE,
                   bounds=(10.0, 20.0, 110.0, 60.0), stroke_width=10.0)
    assert int(math.log(10.0)) == 2  # size = 12, half_size = 6
    assert roi.is_handle(wide, 16, 20, 0, 0, 1.0) == 0
    assert roi.is_handle(wide, 17, 20, 0, 0, 1.0) == -1


def test_is_handle_polygon_and_point():
    poly = roi.polygon_roi_from_points([10, 80, 40], [10, 20, 90], roi.POLYGON)
    for idx, (hx, hy) in enumerate(roi.handle_positions(poly, 0, 0, 1.0)):
        assert roi.is_handle(poly, hx, hy, 0, 0, 1.0) == idx
        assert roi.is_handle(poly, hx + 6, hy - 6, 0, 0, 1.0) == idx
    assert roi.is_handle(poly, 10 - 7, 10, 0, 0, 1.0) == -1
    assert roi.is_handle(poly, 45, 45, 0, 0, 1.0) == -1

    pt = roi.polygon_roi_from_points([25], [35], roi.POINT)
    assert roi.is_handle(pt, 25, 35, 0, 0, 1.0) == -1


# ---------------------------------------------------------------------------
# move_roi
# ---------------------------------------------------------------------------


def test_move_roi_rectangle_pure_and_contains():
    r = roi.Roi(
        x=10, y=20, width=30, height=25, type=roi.RECTANGLE,
        stroke_color=(255, 0, 0), fill_color=None, stroke_width=2.0,
        name="box-1", channel=1, slice=2, frame=3,
    )
    assert r.contains(15, 25)
    assert not r.contains(55, 55)

    moved = roi.move_roi(r, 40, 30)
    # Original is unchanged (pure function)
    assert (r.x, r.y, r.width, r.height) == (10, 20, 30, 25)
    # Moved coordinates and contains
    assert (moved.x, moved.y, moved.width, moved.height) == (50, 50, 30, 25)
    assert not moved.contains(15, 25)
    assert moved.contains(55, 55)
    assert moved.contains(50, 50)
    assert not moved.contains(80, 50)  # half-open right edge
    # Non-geometric attributes preserved
    assert moved.type == roi.RECTANGLE
    assert moved.state == r.state
    assert moved.stroke_color == (255, 0, 0)
    assert moved.fill_color is None
    assert moved.stroke_width == 2.0
    assert moved.name == "box-1"
    assert (moved.channel, moved.slice, moved.frame) == (1, 2, 3)


def test_move_roi_subpixel_rect_and_oval():
    r = roi.of_doubles(10.25, 20.5, 15.0, 12.0)
    moved = roi.move_roi(r, -3.5, 4.25)
    assert moved.bounds == (pytest.approx(6.75), pytest.approx(24.75), 15.0, 12.0)
    assert moved.x == 10 + int(round(-3.5))
    assert moved.y == 20 + int(round(4.25))
    assert moved.sub_pixel is True

    oval = roi.Roi(x=12, y=18, width=24, height=16, type=roi.OVAL, name="ov")
    ov2 = roi.move_roi(oval, -5, 7)
    assert (ov2.x, ov2.y, ov2.width, ov2.height) == (7, 25, 24, 16)
    assert ov2.type == roi.OVAL and ov2.name == "ov"
    assert ov2.contains(10, 30)
    assert not ov2.contains(31, 30)


def test_move_roi_line():
    r = roi.Roi(x=10, y=20, width=31, height=41, type=roi.LINE,
                bounds=(10.0, 20.0, 40.0, 60.0), stroke_width=3.0)
    moved = roi.move_roi(r, -5, 12.5)
    assert (r.x, r.y) == (10, 20)
    assert r.bounds == (10.0, 20.0, 40.0, 60.0)

    assert moved.x == 5
    assert moved.y == 32  # 20 + int(round(12.5))
    assert moved.bounds == (5.0, 32.5, 35.0, 72.5)
    assert moved.get_raw_length() == pytest.approx(r.get_raw_length())
    assert moved.stroke_width == 3.0


def test_move_roi_polygon_int_float_and_spline():
    # Integer polygon preserves int vertices
    poly = roi.polygon_roi_from_points([10, 30, 20], [15, 25, 45], roi.POLYGON)
    moved = roi.move_roi(poly, 5, -10)
    assert moved.xs == (15, 35, 25)
    assert moved.ys == (5, 15, 35)
    assert all(isinstance(v, int) for v in moved.xs + moved.ys)
    assert (moved.x, moved.y, moved.width, moved.height) == (15, 5, 20, 30)
    assert moved.contains(20, 10)
    assert not moved.contains(10, 15)

    # Sub-pixel polygon preserves float vertices and bounds
    fpoly = roi.polygon_roi_from_points([10.5, 30.5, 20.5], [15.25, 25.25, 45.25], roi.POLYGON)
    fmoved = roi.move_roi(fpoly, 2.5, -1.25)
    assert fmoved.xs == (pytest.approx(13.0), pytest.approx(33.0), pytest.approx(23.0))
    assert fmoved.ys == (pytest.approx(14.0), pytest.approx(24.0), pytest.approx(44.0))
    assert all(isinstance(v, float) for v in fmoved.xs + fmoved.ys)
    assert fmoved.bounds == (pytest.approx(13.0), pytest.approx(14.0), pytest.approx(20.0), pytest.approx(30.0))

    # Spline-fitted polygon shifts x_spline and y_spline too
    sp = roi.polygon_roi_from_points([10, 40, 25], [10, 15, 45], roi.POLYGON)
    sp.fit_spline(20)
    assert sp.x_spline is not None and sp.y_spline is not None
    sp_moved = roi.move_roi(sp, 7, -3)
    assert sp_moved.x_spline == pytest.approx([v + 7 for v in sp.x_spline])
    assert sp_moved.y_spline == pytest.approx([v - 3 for v in sp.y_spline])


def test_move_roi_point_and_composite():
    pt = roi.polygon_roi_from_points([15, 25], [30, 40], roi.POINT)
    pt2 = roi.move_roi(pt, -5, 10)
    assert (pt2.x, pt2.y, pt2.width, pt2.height) == (10, 40, 11, 11)
    assert pt2.xs == (10, 20) and pt2.ys == (40, 50)

    p = shape_roi.Path()
    p.append_polygon([10.0, 30.0, 30.0, 10.0], [20.0, 20.0, 40.0, 40.0], 4)
    comp = shape_roi.new(p)
    comp2 = roi.move_roi(comp, 15, -5)
    assert (comp2.x, comp2.y) == (comp.x + 15, comp.y - 5)
    # ShapeRoi path is relative to (x, y)
    assert comp2.shape is comp.shape


# ---------------------------------------------------------------------------
# resize_roi_by_handle
# ---------------------------------------------------------------------------


def test_resize_rectangle_all_eight_handles():
    r = roi.Roi(x=20, y=30, width=40, height=50, type=roi.RECTANGLE, name="rect")

    assert roi.resize_roi_by_handle(r, 0, 10, 15).bounds_rect() == (10, 15, 50, 65)  # NW
    assert roi.resize_roi_by_handle(r, 1, 99, 10).bounds_rect() == (20, 10, 40, 70)  # N
    assert roi.resize_roi_by_handle(r, 2, 80, 20).bounds_rect() == (20, 20, 60, 60)  # NE
    assert roi.resize_roi_by_handle(r, 3, 75, 99).bounds_rect() == (20, 30, 55, 50)  # E
    assert roi.resize_roi_by_handle(r, 4, 90, 95).bounds_rect() == (20, 30, 70, 65)  # SE
    assert roi.resize_roi_by_handle(r, 5, 99, 60).bounds_rect() == (20, 30, 40, 30)  # S
    assert roi.resize_roi_by_handle(r, 6, 5, 100).bounds_rect() == (5, 30, 55, 70)   # SW
    assert roi.resize_roi_by_handle(r, 7, 30, 99).bounds_rect() == (30, 30, 30, 50)  # W
    # Pure & attributes preserved
    assert r.bounds_rect() == (20, 30, 40, 50)
    assert roi.resize_roi_by_handle(r, 4, 90, 95).name == "rect"


def test_resize_rectangle_flipping_and_clamping():
    r = roi.Roi(x=20, y=30, width=40, height=50, type=roi.RECTANGLE)
    # Drag NW (20, 30) past SE (60, 80) to (100, 110) -> flips cleanly
    flipped = roi.resize_roi_by_handle(r, 0, 100, 110)
    assert flipped.bounds_rect() == (60, 80, 40, 30)

    # Drag E past W into negative coordinates
    flipped_neg = roi.resize_roi_by_handle(r, 3, -10, 50)
    assert flipped_neg.bounds_rect() == (-10, 30, 30, 50)

    # Dragging onto opposite edge clamps minimum width/height to 1
    thin = roi.resize_roi_by_handle(r, 3, 20, 50)
    assert thin.bounds_rect() == (20, 30, 1, 50)
    flat = roi.resize_roi_by_handle(r, 5, 40, 30)
    assert flat.bounds_rect() == (20, 30, 40, 1)


def test_resize_oval_handles_and_flipping():
    r = roi.Roi(x=10, y=20, width=100, height=100, type=roi.OVAL)
    w2 = int(0.14645 * 100)  # 14
    h2 = int(0.14645 * 100)  # 14

    # Zero-delta drag on NW handle (10+14, 20+14) keeps oval stationary (OvalRoi.java:85)
    same = roi.resize_roi_by_handle(r, 0, 10 + w2, 20 + h2)
    assert same.bounds_rect() == (10, 20, 100, 100)

    # Shrinking NW by (+10, +10) moves left/top by +10
    shrunk = roi.resize_roi_by_handle(r, 0, 20 + w2, 30 + h2)
    assert shrunk.bounds_rect() == (20, 30, 90, 90)

    # Cardinal handles move edges directly
    assert roi.resize_roi_by_handle(r, 1, 60, 10).bounds_rect() == (10, 10, 100, 110)
    assert roi.resize_roi_by_handle(r, 3, 130, 70).bounds_rect() == (10, 20, 120, 100)
    assert roi.resize_roi_by_handle(r, 5, 60, 140).bounds_rect() == (10, 20, 100, 120)
    assert roi.resize_roi_by_handle(r, 7, 0, 70).bounds_rect() == (0, 20, 110, 100)

    # Dragging NW past SE flips without negative width/height
    flipped = roi.resize_roi_by_handle(r, 0, 150, 160)
    assert flipped.width >= 1 and flipped.height >= 1
    assert flipped.bounds_rect() == (110, 120, 150 - w2 - 110, 160 - h2 - 120)


def test_resize_line_handles():
    r = roi.Roi(x=10, y=20, width=31, height=41, type=roi.LINE,
                bounds=(10.0, 20.0, 40.0, 60.0), stroke_width=2.0)

    # Handle 0 moves start (x1, y1), keeps end (40, 60) fixed
    r0 = roi.resize_roi_by_handle(r, 0, 50.0, 80.0)
    assert r0.bounds == (50.0, 80.0, 40.0, 60.0)
    assert r0.bounds_rect() == (40, 60, 11, 21)
    assert r0.stroke_width == 2.0

    # Handle 1 moves end (x2, y2), keeps start (10, 20) fixed
    r1 = roi.resize_roi_by_handle(r, 1, 5.0, 10.0)
    assert r1.bounds == (10.0, 20.0, 5.0, 10.0)
    assert r1.bounds_rect() == (5, 10, 6, 11)

    # Handle 2 moves midpoint from (25, 40) to (35, 30) -> shifts whole line by (+10, -10)
    r2 = roi.resize_roi_by_handle(r, 2, 35.0, 30.0)
    assert r2.bounds == (20.0, 10.0, 50.0, 50.0)
    assert r2.bounds_rect() == (20, 10, 31, 41)
    assert r2.get_raw_length() == pytest.approx(r.get_raw_length())

    # Original untouched
    assert r.bounds == (10.0, 20.0, 40.0, 60.0)


def test_resize_polygon_polyline_angle_and_spline_invalidation():
    # Integer POLYGON (area: no +1 on width/height)
    poly = roi.polygon_roi_from_points([10, 40, 25], [15, 20, 55], roi.POLYGON)
    p2 = roi.resize_roi_by_handle(poly, 1, 60.4, 5.6)
    assert p2.xs == (10, 60, 25)
    assert p2.ys == (15, 6, 55)
    assert all(isinstance(v, int) for v in p2.xs + p2.ys)
    assert p2.bounds_rect() == (10, 6, 50, 49)
    assert poly.xs == (10, 40, 25)  # pure

    # Spline-fitted POLYGON (fit_spline enables sub_pixel per PolygonRoi.java:949-952)
    sp = roi.polygon_roi_from_points([10, 40, 25], [15, 20, 55], roi.POLYGON)
    sp.fit_spline(20)
    assert sp.x_spline is not None and sp.sub_pixel is True
    sp2 = roi.resize_roi_by_handle(sp, 1, 60.5, 5.5)
    assert sp2.xs == (10.0, 60.5, 25.0)
    assert sp2.ys == (15.0, 5.5, 55.0)
    assert sp2.x_spline is None and sp2.y_spline is None
    assert sp.x_spline is not None  # pure

    # POLYLINE & ANGLE (line convention: +1 on width/height)
    for line_type in (roi.POLYLINE, roi.ANGLE):
        pl = roi.polygon_roi_from_points([10, 30, 50], [20, 10, 40], line_type)
        pl2 = roi.resize_roi_by_handle(pl, 0, 5, 5)
        assert pl2.xs == (5, 30, 50)
        assert pl2.ys == (5, 10, 40)
        assert pl2.bounds_rect() == (5, 5, 46, 36)

    # FREEROI & TRACED_ROI (area: no +1 on width/height)
    for free_type in (roi.FREEROI, roi.TRACED_ROI):
        fr = roi.polygon_roi_from_points([10, 30, 20], [10, 20, 40], free_type)
        fr2 = roi.resize_roi_by_handle(fr, 2, 50, 60)
        assert fr2.xs == (10, 30, 50)
        assert fr2.ys == (10, 20, 60)
        assert fr2.bounds_rect() == (10, 10, 40, 50)

    # Sub-pixel polygon keeps float vertices and updates bounds
    fpoly = roi.polygon_roi_from_points([10.5, 40.5, 25.5], [15.25, 20.25, 55.25], roi.POLYGON)
    fp2 = roi.resize_roi_by_handle(fpoly, 2, 5.25, 60.75)
    assert fp2.xs == (10.5, 40.5, 5.25)
    assert fp2.ys == (15.25, 20.25, 60.75)
    assert fp2.bounds == (pytest.approx(5.25), pytest.approx(15.25),
                          pytest.approx(35.25), pytest.approx(45.5))


def test_resize_out_of_range_handle_and_point_noop():
    r = roi.Roi(x=10, y=20, width=30, height=40, type=roi.RECTANGLE)
    assert roi.resize_roi_by_handle(r, -1, 0, 0) == r
    assert roi.resize_roi_by_handle(r, 8, 0, 0) == r

    line = roi.Roi(x=10, y=20, width=21, height=21, type=roi.LINE,
                   bounds=(10.0, 20.0, 30.0, 40.0))
    assert roi.resize_roi_by_handle(line, 3, 0, 0) == line

    pt = roi.polygon_roi_from_points([15], [25], roi.POINT)
    assert roi.resize_roi_by_handle(pt, 0, 50, 60) == pt
