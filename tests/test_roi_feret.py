"""Unit tests for Roi.get_feret_values() and Roi.get_ferets_diameter() (IJ1 1.54p)."""
import math

import numpy as np
import pytest

from pyfiji.ij1 import roi as roi_mod
from pyfiji.ij1 import shape_roi
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.roi import (
    ANGLE,
    COMPOSITE,
    FERET_ARRAY_POINTOFFSET,
    FERET_ARRAYSIZE,
    FREELINE,
    FREEROI,
    LINE,
    OVAL,
    POINT,
    POLYGON,
    POLYLINE,
    RECTANGLE,
    TRACED_ROI,
    Roi,
)


def _make_imp(pw: float = 1.0, ph: float = 1.0, x_origin: float = 0.0, y_origin: float = 0.0):
    cal = Calibration(
        pixel_width=pw,
        pixel_height=ph,
        x_origin=x_origin,
        y_origin=y_origin,
        unit="um",
    )
    return ImagePlus("test", np.zeros((100, 100), dtype=np.uint8), calibration=cal)


def test_constants():
    assert FERET_ARRAYSIZE == 16
    assert FERET_ARRAY_POINTOFFSET == 8
    assert roi_mod.FERET_ARRAYSIZE == 16
    assert roi_mod.FERET_ARRAY_POINTOFFSET == 8


class TestRectangleFeret:
    def test_square_all_16_elements(self):
        r = Roi(x=5, y=10, width=20, height=20, type=RECTANGLE)
        vals = r.get_feret_values()
        assert vals is not None
        assert len(vals) == FERET_ARRAYSIZE
        assert vals[0] == pytest.approx(20.0 * math.sqrt(2.0))
        # Hull starts at (5,10) -> (5,30) -> (25,30) -> (25,10); first max pair is (5,10)-(25,30)
        assert vals[1] == pytest.approx(135.0)
        assert vals[2] == pytest.approx(20.0)
        assert vals[3] == pytest.approx(5.0)
        assert vals[4] == pytest.approx(10.0)
        assert vals[5:8] == [0.0, 0.0, 0.0]
        assert vals[8:12] == pytest.approx([5.0, 10.0, 25.0, 30.0])
        # First min-width edge is (25,10)->(5,10) with farthest point (5,30) projected to (5,10)
        assert vals[12:16] == pytest.approx([5.0, 30.0, 5.0, 10.0])
        assert r.get_ferets_diameter() == pytest.approx(vals[0])

    def test_non_square_rectangle(self):
        r = Roi(x=10, y=20, width=30, height=40, type=RECTANGLE)
        vals = r.get_feret_values()
        assert vals is not None
        expected_angle = 180.0 - math.degrees(math.atan2(40.0, 30.0))
        assert vals[0] == pytest.approx(50.0)
        assert vals[1] == pytest.approx(expected_angle)
        assert vals[2] == pytest.approx(30.0)
        assert vals[3] == pytest.approx(10.0)
        assert vals[4] == pytest.approx(20.0)
        assert vals[5:8] == [0.0, 0.0, 0.0]
        assert vals[8:12] == pytest.approx([10.0, 20.0, 40.0, 60.0])
        # Vertical edge (10,20)->(10,60) gives caliper width 30; farthest vertex (40,60) -> (10,60)
        assert vals[12:16] == pytest.approx([40.0, 60.0, 10.0, 60.0])
        assert r.get_ferets_diameter() == pytest.approx(50.0)

    def test_calibrated_anisotropic_and_nonzero_origin(self):
        # 30x40 pixels with pw=2.0, ph=0.5 -> physical 60 x 20
        imp = _make_imp(pw=2.0, ph=0.5, x_origin=100.0, y_origin=200.0)
        r = Roi(x=10, y=20, width=30, height=40, type=RECTANGLE)
        vals = r.get_feret_values(imp=imp)
        assert vals is not None
        expected_feret = math.hypot(60.0, 20.0)
        expected_angle = 180.0 - math.degrees(math.atan2(20.0, 60.0))
        assert vals[0] == pytest.approx(expected_feret)
        assert vals[1] == pytest.approx(expected_angle)
        assert vals[2] == pytest.approx(20.0)
        # Roi.java:417 writes unscaled pixel coords xf1, yf1 (no pw/ph, no xOrigin/yOrigin)
        assert vals[3] == pytest.approx(10.0)
        assert vals[4] == pytest.approx(20.0)
        assert vals[8:12] == pytest.approx([10.0, 20.0, 40.0, 60.0])
        # Horizontal edge (40,20)->(10,20) gives min physical width 20 (height 40 * ph 0.5)
        assert vals[12:16] == pytest.approx([10.0, 60.0, 10.0, 20.0])
        assert r.get_ferets_diameter(imp=imp) == pytest.approx(expected_feret)
        # Passing Calibration directly yields identical result
        assert r.get_feret_values(imp=imp.calibration) == pytest.approx(vals)


class TestOvalFeret:
    def test_circle_all_16_elements(self):
        r = Roi(x=10, y=20, width=30, height=30, type=OVAL)
        vals = r.get_feret_values()
        assert vals is not None
        assert len(vals) == FERET_ARRAYSIZE
        # ph*h == pw*w -> highAspect is False
        assert vals == pytest.approx([
            30.0, 0.0, 30.0, 10.0, 35.0, 0.0, 0.0, 0.0,
            10.0, 35.0, 40.0, 35.0,
            25.0, 50.0, 25.0, 20.0,
        ])
        assert r.get_ferets_diameter() == pytest.approx(30.0)

    def test_wide_ellipse(self):
        r = Roi(x=4, y=6, width=40, height=16, type=OVAL)
        vals = r.get_feret_values()
        assert vals == pytest.approx([
            40.0, 0.0, 16.0, 4.0, 14.0, 0.0, 0.0, 0.0,
            4.0, 14.0, 44.0, 14.0,
            24.0, 22.0, 24.0, 6.0,
        ])

    def test_tall_ellipse(self):
        r = Roi(x=4, y=6, width=16, height=40, type=OVAL)
        vals = r.get_feret_values()
        assert vals == pytest.approx([
            40.0, 90.0, 16.0, 12.0, 46.0, 0.0, 0.0, 0.0,
            12.0, 46.0, 12.0, 6.0,
            4.0, 26.0, 20.0, 26.0,
        ])

    def test_calibrated_oval_flips_aspect(self):
        # Wide in pixels (20x10), tall in physical units (pw=1.0, ph=3.0 -> 20 vs 30)
        imp = _make_imp(pw=1.0, ph=3.0, x_origin=50.0, y_origin=60.0)
        r = Roi(x=4, y=6, width=20, height=10, type=OVAL)
        vals = r.get_feret_values(imp=imp)
        # OvalRoi.java:56-57 scales a[3] by pw and a[4] by ph; ignores xOrigin/yOrigin
        assert vals == pytest.approx([
            30.0, 90.0, 20.0, (4 + 10.0) * 1.0, (6 + 10.0) * 3.0, 0.0, 0.0, 0.0,
            14.0, 16.0, 14.0, 6.0,
            4.0, 11.0, 24.0, 11.0,
        ])
        assert r.get_ferets_diameter(imp=imp) == pytest.approx(30.0)


class TestPolygonAndFreehandFeret:
    def test_convex_right_triangle(self):
        # Right triangle (0,0), (6,0), (0,8): hypotenuse = 10, altitude = 4.8
        r = Roi(x=0, y=0, width=6, height=8, type=POLYGON, xs=(0, 6, 0), ys=(0, 0, 8))
        vals = r.get_feret_values()
        assert vals is not None
        assert vals[0] == pytest.approx(10.0)
        # Leftmost of (0,8) and (6,0) is (0,8); yf1-yf2 = 8, xf2-xf1 = 6 -> atan2(8, 6)
        assert vals[1] == pytest.approx(math.degrees(math.atan2(8.0, 6.0)))
        assert vals[2] == pytest.approx(4.8)
        assert vals[3] == pytest.approx(0.0)
        assert vals[4] == pytest.approx(8.0)
        assert vals[8:12] == pytest.approx([0.0, 8.0, 6.0, 0.0])
        # MinFeret is vertex (0,0) projected onto hypotenuse (0,8)-(6,0) -> foot at (3.84, 2.88)
        assert vals[12:16] == pytest.approx([0.0, 0.0, 3.84, 2.88])

    def test_non_convex_polygon_uses_convex_hull(self):
        # L-shaped / concave chevron: reflex point (3, 3) lies inside triangle (0,0),(10,0),(0,10)
        convex = Roi(x=0, y=0, width=10, height=10, type=POLYGON, xs=(0, 10, 0), ys=(0, 0, 10))
        concave = Roi(
            x=0, y=0, width=10, height=10, type=POLYGON,
            xs=(0, 10, 3, 0), ys=(0, 0, 3, 10),
        )
        assert concave.get_feret_values() == pytest.approx(convex.get_feret_values())

    def test_freeroi_and_traced_roi(self):
        for roi_type in (FREEROI, TRACED_ROI):
            r = Roi(
                x=0, y=0, width=6, height=8, type=roi_type,
                xs=(0, 6, 2, 0), ys=(0, 0, 2, 8),
            )
            vals = r.get_feret_values()
            assert vals is not None
            assert vals[0] == pytest.approx(10.0)
            assert vals[2] == pytest.approx(4.8)

    def test_calibrated_triangle_min_feret_projection(self):
        # Right triangle (0,0), (3,0), (0,4) with pw=2.0, ph=1.5 -> physical legs 6 and 6
        imp = _make_imp(pw=2.0, ph=1.5)
        r = Roi(x=0, y=0, width=3, height=4, type=POLYGON, xs=(0, 3, 0), ys=(0, 0, 4))
        vals = r.get_feret_values(imp=imp)
        assert vals is not None
        assert vals[0] == pytest.approx(6.0 * math.sqrt(2.0))
        assert vals[1] == pytest.approx(45.0)
        # Altitude of 6-6 right triangle is 3*sqrt(2)
        assert vals[2] == pytest.approx(3.0 * math.sqrt(2.0))
        # Foot of altitude from (0,0) onto hypotenuse in physical space is midpoint (1.5, 2.0) in pixels
        assert vals[12:16] == pytest.approx([0.0, 0.0, 1.5, 2.0])


class TestLineAndPolylineFeret:
    def test_horizontal_line(self):
        r = Roi(x=5, y=10, width=20, height=0, type=LINE, bounds=(5.0, 10.0, 25.0, 10.0))
        vals = r.get_feret_values()
        assert vals is not None
        assert vals[0] == pytest.approx(20.0)
        assert vals[1] == pytest.approx(0.0)
        assert vals[2] == pytest.approx(0.0)
        assert vals[3] == pytest.approx(5.0)
        assert vals[4] == pytest.approx(10.0)
        assert vals[8:12] == pytest.approx([5.0, 10.0, 25.0, 10.0])

    def test_vertical_line(self):
        r = Roi(x=10, y=5, width=0, height=20, type=LINE, bounds=(10.0, 5.0, 10.0, 25.0))
        vals = r.get_feret_values()
        assert vals is not None
        assert vals[0] == pytest.approx(20.0)
        assert vals[1] == pytest.approx(90.0)
        assert vals[2] == pytest.approx(0.0)
        assert vals[3] == pytest.approx(10.0)
        assert vals[4] == pytest.approx(5.0)

    def test_diagonal_down_right_and_reversed(self):
        r1 = Roi(x=0, y=0, width=10, height=10, type=LINE, bounds=(0.0, 0.0, 10.0, 10.0))
        r2 = Roi(x=0, y=0, width=10, height=10, type=LINE, bounds=(10.0, 10.0, 0.0, 0.0))
        for r in (r1, r2):
            vals = r.get_feret_values()
            assert vals is not None
            assert vals[0] == pytest.approx(10.0 * math.sqrt(2.0))
            assert vals[1] == pytest.approx(135.0)
            assert vals[2] == pytest.approx(0.0, abs=1e-12)
            assert vals[3] == pytest.approx(0.0)
            assert vals[4] == pytest.approx(0.0)
            assert vals[8:12] == pytest.approx([0.0, 0.0, 10.0, 10.0])

    def test_diagonal_up_right(self):
        r = Roi(x=0, y=0, width=10, height=10, type=LINE, bounds=(0.0, 10.0, 10.0, 0.0))
        vals = r.get_feret_values()
        assert vals is not None
        assert vals[0] == pytest.approx(10.0 * math.sqrt(2.0))
        assert vals[1] == pytest.approx(45.0)
        assert vals[2] == pytest.approx(0.0, abs=1e-12)
        assert vals[3] == pytest.approx(0.0)
        assert vals[4] == pytest.approx(10.0)

    def test_wide_line_uses_band_polygon(self):
        # Horizontal line length 10, stroke_width 4 -> band of length 11, width 4
        r = Roi(
            x=10, y=10, width=10, height=0, type=LINE,
            bounds=(10.0, 10.0, 20.0, 10.0), stroke_width=4.0,
        )
        vals = r.get_feret_values()
        assert vals is not None
        assert vals[0] == pytest.approx(math.hypot(11.0, 4.0), rel=1e-5)
        assert vals[2] == pytest.approx(4.0, rel=1e-5)

    def test_polyline_freeline_angle(self):
        for roi_type in (POLYLINE, FREELINE, ANGLE):
            r = Roi(x=0, y=0, width=6, height=8, type=roi_type, xs=(0, 0, 6), ys=(8, 0, 0))
            vals = r.get_feret_values()
            assert vals is not None
            assert vals[0] == pytest.approx(10.0)
            assert vals[2] == pytest.approx(4.8)


class TestPointAndDegenerateFeret:
    def test_single_point_roi(self):
        r = Roi(x=5, y=7, width=1, height=1, type=POINT, xs=(5,), ys=(7,))
        vals = r.get_feret_values()
        assert vals == pytest.approx([
            0.0, 0.0, 0.0, 5.0, 7.0, 0.0, 0.0, 0.0,
            5.0, 7.0, 5.0, 7.0,
            0.0, 0.0, 0.0, 0.0,
        ])
        assert r.get_ferets_diameter() == 0.0

    def test_multipoint_roi(self):
        r = Roi(x=0, y=0, width=3, height=4, type=POINT, xs=(0, 3, 0), ys=(0, 0, 4))
        vals = r.get_feret_values()
        assert vals is not None
        assert vals[0] == pytest.approx(5.0)
        assert vals[2] == pytest.approx(2.4)

    def test_empty_polygon_and_empty_point_return_none(self):
        for roi_type in (POLYGON, POINT):
            r = Roi(x=0, y=0, width=0, height=0, type=roi_type)
            assert r.get_feret_values() is None
            assert r.get_ferets_diameter() == 0.0

    def test_zero_length_line(self):
        r = Roi(x=5, y=5, width=0, height=0, type=LINE, bounds=(5.0, 5.0, 5.0, 5.0))
        vals = r.get_feret_values()
        assert vals is not None
        assert vals[0] == 0.0
        assert vals[2] == 0.0
        assert vals[3] == 5.0
        assert vals[4] == 5.0


class TestCompositeFeret:
    def test_composite_straight_segments(self):
        # Two disjoint 10x10 squares at (10,20) and (30,50); hull diagonal is (10,20)-(40,60) = 50
        p = shape_roi.Path()
        p.move_to(10.0, 20.0)
        p.line_to(20.0, 20.0)
        p.line_to(20.0, 30.0)
        p.line_to(10.0, 30.0)
        p.close_path()
        p.move_to(30.0, 50.0)
        p.line_to(40.0, 50.0)
        p.line_to(40.0, 60.0)
        p.line_to(30.0, 60.0)
        p.close_path()
        comp = shape_roi.new(p)
        assert comp.type == COMPOSITE
        vals = comp.get_feret_values()
        assert vals is not None
        assert vals[0] == pytest.approx(50.0)
        # Min caliper width is perpendicular to hull edge (20,20)->(40,50): 50 / sqrt(13)
        assert vals[2] == pytest.approx(50.0 / math.sqrt(13.0))

    def test_composite_with_no_shape_returns_none(self):
        comp = Roi(x=0, y=0, width=10, height=10, type=COMPOSITE, shape=None)
        assert comp.get_feret_values() is None
        assert comp.get_ferets_diameter() == 0.0
