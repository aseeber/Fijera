"""Line.java:350-364 and Roi.java:499-504 distinguish endpoints from bounds."""

import struct

import pytest

from pyfiji.ij1 import roi_decoder, roi_encoder, roi_rotator
from pyfiji.ij1.roi import LINE, Roi, line_ends, line_roi


@pytest.mark.parametrize(
    ("ends", "box"),
    [
        ((34, 10, 34, 50), (34, 10, 0, 40)),
        ((10, 30, 50, 30), (10, 30, 40, 0)),
        ((20, 30, 2, 3), (2, 3, 18, 27)),
        ((2, 30, 20, 3), (2, 3, 18, 27)),
        ((20.75, 3.25, 2.5, 30.5), (2.5, 3.25, 18.25, 27.25)),
        ((7, 8, 7, 8), (7, 8, 0, 0)),
    ],
)
def test_float_bounds_preserves_directed_endpoints(ends, box):
    line = line_roi(*ends)
    assert line.float_bounds() == box
    assert line_ends(line) == ends


def test_missing_endpoints_use_integer_box_corners():
    line = Roi(5, 9, 12, 6, type=LINE, bounds=None)
    assert line.float_bounds() == (5.0, 9.0, 12.0, 6.0)
    assert line_ends(line) == (5, 9, 17, 15)
    assert line.bounds is None


def test_translate_reversed_line():
    line = line_roi(20, 30, 2, 3)
    line.translate(-1.5, 2.25)
    assert line.float_bounds() == (0.5, 5.25, 18, 27)
    assert line_ends(line) == (18.5, 32.25, 0.5, 5.25)


def test_rotate_line_90_degrees_right_like_spec_73():
    line = roi_rotator.rotate(line_roi(10, 30, 50, 30), 90, 32, 32)
    assert line.float_bounds() == (34, 10, 0, 40)
    assert line_ends(line) == (34, 10, 34, 50)


@pytest.mark.parametrize("x", [20.75, 61020.75])  # RoiEncoder.java:82-83 promotes large ROIs
def test_serialized_line_keeps_endpoint_order_and_fractional_coordinates(x):
    ends = (x, 30.5, x - 18.25, 3.25)
    line = line_roi(*ends)
    box = (x - 18.25, 3.25, 18.25, 27.25)
    assert line.float_bounds() == box
    data = roi_encoder.save_as_byte_array(line)
    assert struct.unpack_from(">4f", data, roi_decoder.X1) == ends
    assert line_ends(line) == ends
    decoded = roi_decoder.decode(data)
    assert line_ends(decoded) == ends
    assert decoded.float_bounds() == box
