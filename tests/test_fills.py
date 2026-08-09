"""`ImageProcessor`'s two fill primitives, and both of them clip rather than refuse.

`fillRect` (`:1323-1327`) and `fillOval` (`:1338-1343`) are the drawing
[`smfret-calls.md`](../docs/wayfinder/smfret-calls.md) counted as *"nothing"* in PyFiji, and
[#132](https://github.com/aseeber/PyFiji/issues/132) is the ticket that needed them: stage 2 of
the smFRET port draws its overlap mask with two `fillRect`s and its neighbourhood mask with one
`fillOval` per spot, and a molecule lives or dies on one pixel of the second.

WHAT THESE TWO METHODS ACTUALLY ARE
===================================
Neither writes a pixel of its own. Both set a ROI and delegate:

    fillRect    setRoi(x,y,w,h); fill(); resetRoi()
    fillOval    new OvalRoi(x,y,w,h).getPolygon() -> fillPolygon -> setRoi(Polygon);
                fill(getMask())

So the whole of `fill_rect` is `set_roi`'s intersection, and the whole of `fill_oval` is
`oval_mask.get_mask` traced by `wand` and refilled by `polygon_filler` — four modules PyFiji
already had, none of which had a caller that composed them.

**The clip is the part worth testing and it is not obvious.** `setRoi(Polygon)` builds the
mask at the *unclipped* box's size and `setRoi(int,int,int,int)` then crops both the rectangle
and the mask to the image (`:866-873`), so an oval hanging off an edge paints the part still on
the image — aligned, not shifted, and not skipped. #132 measured that arm being reached: **6 of
the 804 maxima** on the reference specimen sit within 4 px of an edge, and the two smoothed
planes are byte-identical to the Java plugin's with the crop and could not be without it.
"""
import numpy as np
import pytest

from pyfiji.ij1 import image_plus, image_processor, oval_mask
from pyfiji.ij1.image_processor import Plane


def plane(width=20, height=12, image_type=image_plus.GRAY16):
    return Plane(np.zeros((height, width), dtype=image_plus.DTYPE[image_type]), image_type)


# -- fillRect, `:1323-1327` --------------------------------------------------------------

def test_fill_rect_paints_that_rectangle_and_not_one_pixel_outside_it():
    out = image_processor.fill_rect(plane(), 3, 2, 5, 4, 100)

    assert set(np.unique(out.pixels[2:6, 3:8]).tolist()) == {100}
    painted = np.zeros_like(out.pixels, dtype=bool)
    painted[2:6, 3:8] = True
    assert not out.pixels[~painted].any()


def test_fill_rect_clips_to_the_image_rather_than_refusing_or_wrapping():
    out = image_processor.fill_rect(plane(width=20, height=12), -3, -2, 6, 5, 7)

    # `:856-870` intersects: x goes to 0 and the width to 3, so three columns land.
    assert set(np.unique(out.pixels[0:3, 0:3]).tolist()) == {7}
    assert not out.pixels[3:, :].any() and not out.pixels[:, 3:].any()


def test_a_rectangle_wholly_outside_the_image_paints_nothing():
    out = image_processor.fill_rect(plane(), 40, 40, 5, 5, 9)

    assert not out.pixels.any()


@pytest.mark.parametrize("image_type,value,expected", [
    (image_plus.GRAY8, 300, 255),           # ByteProcessor.java:335-339
    (image_plus.GRAY8, -5, 0),
    (image_plus.GRAY16, 70000, 65535),      # ShortProcessor.java:1010-1014
    (image_plus.GRAY16, -5, 0),
    (image_plus.GRAY16, 100.9, 100),        # `(int)value` truncates; it does not round
])
def test_the_fill_value_is_set_values_own_clamp_and_it_differs_per_type(
        image_type, value, expected):
    out = image_processor.fill_rect(plane(image_type=image_type), 1, 1, 2, 2, value)

    assert out.pixels[1, 1] == expected


def test_a_float_planes_fill_value_is_neither_clamped_nor_truncated():
    """`FloatProcessor.setValue` is `fillColor = (float)value` and nothing else (`:1040-1042`).

    The one type whose fill can be negative, and the reason the clamp is per type rather than
    one shared line.
    """
    out = image_processor.fill_rect(plane(image_type=image_plus.GRAY32), 1, 1, 2, 2, -1.5)

    assert out.pixels[1, 1] == np.float32(-1.5)


# -- fillOval, `:1338-1343` --------------------------------------------------------------

def test_fill_oval_paints_the_oval_mask_and_that_round_trip_is_the_measured_fixed_point():
    """`plugin-mechanisms.md` §1: the wand-and-refill round trip returns `getMask()` itself."""
    out = image_processor.fill_oval(plane(), 4, 2, 9, 9, 3)

    assert np.array_equal(out.pixels[2:11, 4:13] != 0, oval_mask.get_mask(9, 9) != 0)
    assert int((out.pixels != 0).sum()) == int((oval_mask.get_mask(9, 9) != 0).sum())


def test_an_oval_hanging_off_the_edge_keeps_the_part_of_its_mask_still_on_the_image():
    """`:866-873` crops the mask with the rectangle — the arm #132's 6 edge spots reach."""
    out = image_processor.fill_oval(plane(), -3, -2, 9, 9, 3)

    assert np.array_equal(out.pixels[0:7, 0:6] != 0, oval_mask.get_mask(9, 9)[2:, 3:] != 0)
    assert not out.pixels[7:, :].any() and not out.pixels[:, 6:].any()


def test_an_oval_wholly_outside_the_image_paints_nothing():
    out = image_processor.fill_oval(plane(), 40, 40, 9, 9, 3)

    assert not out.pixels.any()


def test_an_oval_more_than_four_times_the_image_returns_before_drawing():
    """`:1339-1340`, a guard on the *drawing* method that `oval_mask.get_mask` does not have."""
    p = plane(width=20, height=12)
    out = image_processor.fill_oval(p, 0, 0, 40, 40, 3)

    assert out is p


def test_a_degenerate_oval_paints_one_pixel_because_every_roi_clamps_its_box_up_to_one():
    """`Roi.java:147-148`, reached through `new OvalRoi(x,y,w,h)` inside `fillOval`.

    `oval_mask.get_mask(0, 0)` is numpy's empty array and says in its own docstring that a
    zero there comes from a direct caller rather than from a selection. This door has a
    selection in it, so the clamp belongs here and the two answers agree.
    """
    out = image_processor.fill_oval(plane(), 3, 4, 0, 0, 9)

    assert out.pixels[4, 3] == 9
    assert int((out.pixels != 0).sum()) == 1


def test_neither_fill_mutates_the_plane_it_was_handed():
    """ADR 0007's `Plane` is frozen, so these return like `multiply` rather than draw."""
    p = plane()
    image_processor.fill_rect(p, 1, 1, 4, 4, 100)
    image_processor.fill_oval(p, 1, 1, 9, 9, 100)

    assert not p.pixels.any()
