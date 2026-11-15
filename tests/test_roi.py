"""Tests for `Roi.get_length`, `Roi.get_float_convex_hull`, and `Roi.get_convex_hull`."""
import math

import numpy as np
import pytest

from pyfiji.ij1 import calibration, roi as roi_module, wand
from pyfiji.ij1.roi import (
    ANGLE,
    FREELINE,
    FREEROI,
    LINE,
    OVAL,
    POLYGON,
    POLYLINE,
    RECTANGLE,
    TRACED_ROI,
    Roi,
)


def _cal(pw: float, ph: float):
    cal = calibration.Calibration()
    cal.pixel_width = pw
    cal.pixel_height = ph
    return cal


def _poly(xs, ys, kind=POLYGON):
    x0, y0 = min(xs), min(ys)
    w = max(xs) - x0
    h = max(ys) - y0
    return Roi(int(x0), int(y0), int(w), int(h), type=kind, xs=list(xs), ys=list(ys))


def _traced_l_roi():
    arr = np.zeros((24, 24), dtype=np.uint8)
    arr[4:10, 4:7] = 255
    arr[7:10, 7:11] = 255
    w = wand.Wand(arr)
    w.auto_outline(4, 4, 255, 255)
    xs = w.xpoints[:w.npoints]
    ys = w.ypoints[:w.npoints]
    return Roi(
        min(xs),
        min(ys),
        max(xs) - min(xs),
        max(ys) - min(ys),
        type=TRACED_ROI,
        xs=xs,
        ys=ys,
    )


def test_get_length_rectangle_and_rounded_rectangle():
    rect = Roi(2, 3, 10, 5, type=RECTANGLE)
    assert rect.get_length() == 30.0
    assert rect.get_length(_cal(0.5, 0.25)) == 12.5

    rrect = Roi(2, 3, 10, 5, type=RECTANGLE, corner_diameter=4)
    assert rrect.get_length() == pytest.approx(26.566370614359172, rel=1e-12)
    assert rrect.get_length(_cal(0.5, 0.25)) == pytest.approx(11.344210548835644, rel=1e-12)


def test_get_length_line_and_oval():
    line = Roi(1, 2, 4, 4, type=LINE, bounds=(1.0, 2.0, 5.0, 6.0))
    assert line.get_length() == pytest.approx(5.656854249492381, rel=1e-12)
    assert line.get_length(_cal(0.5, 0.25)) == pytest.approx(math.hypot(2.0, 1.0), rel=1e-12)

    oval = Roi(4, 5, 11, 7, type=OVAL)
    assert oval.get_length() == pytest.approx(28.624483798598604, rel=1e-12)
    assert oval.get_length(_cal(0.5, 0.25)) == pytest.approx(12.163155321694298, rel=1e-12)


def test_get_length_polygon_traced_freeroi_polyline_freeline_angle():
    cal = _cal(0.5, 0.25)

    poly4 = _poly([2, 10, 12, 5], [2, 2, 7, 9], POLYGON)
    assert poly4.get_length() == pytest.approx(28.28104780227893, rel=1e-12)
    assert poly4.get_length(cal) == pytest.approx(11.44120107961417, rel=1e-12)

    # Orthogonal integer POLYGON triggers isTraced() corner adjustment
    sq = _poly([0, 10, 10, 0], [0, 0, 10, 10], POLYGON)
    assert sq.get_length() == pytest.approx(37.65685424949238, rel=1e-12)

    collinear = _poly([0, 5, 10, 10, 0], [0, 0, 0, 10, 10], POLYGON)
    assert collinear.get_length() == pytest.approx(37.071067811865476, rel=1e-12)

    nonconvex = _poly([0, 10, 5, 10, 0], [0, 0, 5, 10, 10], POLYGON)
    assert nonconvex.get_length() == pytest.approx(44.14213562373095, rel=1e-12)

    poly_float = Roi(
        2, 2, 11, 8, type=POLYGON,
        xs=[2.5, 10.25, 12.75, 5.5], ys=[2.25, 2.5, 7.25, 9.75], sub_pixel=True,
    )
    assert poly_float.get_length() == pytest.approx(28.868436883822124, rel=1e-7)

    traced_l = _traced_l_roi()
    assert len(traced_l.xs) == 6
    assert traced_l.get_length() == pytest.approx(22.48528137423857, rel=1e-12)
    assert traced_l.get_length(cal) == pytest.approx(8.854101966249685, rel=1e-12)

    # Edge cases on TRACED_ROI
    short_traced = _poly([0, 1, 1], [0, 0, 1], TRACED_ROI)
    assert short_traced.get_length() == 0.0
    float_traced = _poly([0.5, 2.5, 2.5, 0.5], [0.5, 0.5, 2.5, 2.5], TRACED_ROI)
    assert math.isnan(float_traced.get_length())

    freeroi = _poly([2, 4, 6, 8, 10], [2, 5, 3, 8, 4], FREEROI)
    assert freeroi.get_length() == pytest.approx(17.741994713890033, rel=1e-12)
    assert freeroi.get_length(cal) == pytest.approx(8.237498037592403, rel=1e-12)

    polyline = _poly([2, 10, 12, 5], [2, 2, 7, 9], POLYLINE)
    assert polyline.get_length() == pytest.approx(20.665274696415022, rel=1e-12)

    freeline = _poly([2, 4, 6, 8, 10], [2, 5, 3, 8, 4], FREELINE)
    assert freeline.get_length() == pytest.approx(9.495783462654712, rel=1e-12)
    assert freeline.get_length(cal) == pytest.approx(4.206369163443128, rel=1e-12)

    # Horizontal FREELINE (height == 0) bypasses 3-point smoothing in IJ1
    freeline_horiz = _poly([2, 4, 6, 8, 10], [5, 5, 5, 5, 5], FREELINE)
    assert freeline_horiz.get_length() == 8.0

    angle = _poly([2, 10, 12], [2, 2, 7], ANGLE)
    assert angle.get_length() == pytest.approx(13.385164807134505, rel=1e-12)


def test_get_convex_hull_matches_ij1_oracle():
    assert Roi(2, 3, 10, 5, type=RECTANGLE).get_convex_hull() == ([2, 2, 12, 12], [3, 8, 8, 3])
    assert Roi(1, 2, 4, 4, type=LINE, bounds=(1.0, 2.0, 5.0, 6.0)).get_convex_hull() == (
        [1, 5], [2, 6]
    )

    poly4 = _poly([2, 10, 12, 5], [2, 2, 7, 9], POLYGON)
    assert poly4.get_convex_hull() == ([2, 5, 12, 10], [2, 9, 7, 2])
    assert _poly([2, 10, 12, 5], [2, 2, 7, 9], POLYLINE).get_convex_hull() == (
        [2, 5, 12, 10], [2, 9, 7, 2]
    )
    assert _poly([2, 4, 6, 8, 10], [2, 5, 3, 8, 4], FREEROI).get_convex_hull() == (
        [2, 4, 8, 10], [2, 5, 8, 4]
    )
    assert _poly([2, 10, 12], [2, 2, 7], ANGLE).get_convex_hull() == ([2, 12, 10], [2, 7, 2])

    # Non-convex and collinear vertices drop interior/collinear points
    assert _poly([0, 10, 5, 10, 0], [0, 0, 5, 10, 10], POLYGON).get_convex_hull() == (
        [0, 0, 10, 10], [0, 10, 10, 0]
    )
    assert _poly([0, 5, 10, 10, 0], [0, 0, 0, 10, 10], POLYGON).get_convex_hull() == (
        [0, 0, 10, 10], [0, 10, 10, 0]
    )

    # Subpixel float hull and integer rounding
    poly_float = Roi(
        2, 2, 11, 8, type=POLYGON,
        xs=[2.5, 10.25, 12.75, 5.5], ys=[2.25, 2.5, 7.25, 9.75], sub_pixel=True,
    )
    assert poly_float.get_float_convex_hull() == ([2.5, 5.5, 12.75, 10.25], [2.25, 9.75, 7.25, 2.5])
    assert poly_float.get_convex_hull() == ([3, 6, 13, 10], [2, 10, 7, 3])

    # Traced L-shape
    assert _traced_l_roi().get_convex_hull() == ([4, 4, 11, 11, 7], [4, 10, 10, 7, 4])

    # Oval convex hull (24-point flattened Ellipse2D, matching IJ1 OvalRoi)
    oval_ch = Roi(4, 5, 11, 7, type=OVAL).get_convex_hull()
    assert oval_ch == (
        [10, 7, 6, 5, 4, 4, 4, 4, 4, 5, 6, 7, 10, 12, 13, 14, 15, 15, 15, 15, 15, 14, 13, 12],
        [5, 5, 6, 7, 7, 8, 9, 9, 10, 10, 11, 12, 12, 12, 11, 10, 10, 9, 9, 8, 7, 7, 6, 5],
    )

    # Duplicate and single-point hulls terminate cleanly
    assert _poly([3, 3, 7, 7], [2, 2, 2, 6], POLYGON).get_convex_hull() == ([3, 7, 7], [2, 6, 2])
    assert roi_module.Roi(4, 7, 0, 0, type=POLYGON, xs=[4], ys=[7]).get_convex_hull() == ([4], [7])
