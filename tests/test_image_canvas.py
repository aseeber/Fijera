"""The coordinate maths, which has no visual output to eyeball and so has to be
asserted. Every case here is one the transcription could plausibly have got wrong
and would not look obviously broken."""
import math

from pyfiji.ij1 import image_canvas as ic


def test_zoom_ladder_is_23_exact_rungs():
    assert len(ic.ZOOM_LEVELS) == 23
    assert ic.ZOOM_LEVELS[0] == 1 / 72
    assert ic.ZOOM_LEVELS[-1] == 32
    assert 1.0 in ic.ZOOM_LEVELS
    assert ic.ZOOM_LEVELS == sorted(ic.ZOOM_LEVELS)


def test_zoom_steps_land_on_rungs_and_clamp():
    assert ic.higher_zoom(1.0) == 1.5
    assert ic.lower_zoom(1.0) == 0.75
    assert ic.higher_zoom(32) == 32          # clamped, not extrapolated
    assert ic.lower_zoom(1 / 72) == 1 / 72


def test_off_screen_x_truncates_toward_zero_not_floor():
    """The distinction only bites off the left/top edge while zoomed in, which
    is exactly where it is easy to miss."""
    assert ic.off_screen_x(0, -1, 2.0) == 0
    assert math.floor(-1 / 2.0) == -1        # what // or math.floor would give
    # Positives agree, so a test that only used positives would pass either way.
    assert ic.off_screen_x(0, 5, 2.0) == 2


def test_off_screen_x2_is_floor_plus_half_not_bankers_rounding():
    assert ic.off_screen_x2(0, 1, 2.0) == 1
    assert round(1 / 2.0) == 0               # Python rounds .5 to even
    assert ic.off_screen_x2(0, 5, 2.0) == 3
    assert round(5 / 2.0) == 2               # and again, differently


def test_adjust_source_rect_adds_the_pixel_that_closes_the_seam():
    """100 px of canvas at 3x needs 34 source pixels, not 33: 33*3 == 99 leaves
    a 1 px strip down the right edge unpainted."""
    x, y, w, h = ic.adjust_source_rect(3.0, 500, 500, 100, 100, 1000, 1000)
    assert (w, h) == (34, 34)
    assert w * 3.0 >= 100
    assert int(math.floor(100 / 3.0 + 0.5)) == 33      # the uncorrected value


def test_adjust_source_rect_clamps_inside_the_image():
    x, y, w, h = ic.adjust_source_rect(0.5, 0, 0, 100, 100, 120, 120)
    assert (x, y) == (0, 0)
    assert w <= 120 and h <= 120


def test_screen_x_inverts_off_screen_x_at_integer_mags():
    for mag in (1.0, 2.0, 4.0):
        for ox in (0, 7, 63):
            assert ic.off_screen_x(0, ic.screen_x(0, ox, mag), mag) == ox
