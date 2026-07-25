"""Window sizing and the info-line strings."""
from pyfiji.ij1 import image_window as iw


def test_2048_square_opens_at_50_percent_on_a_1440p_desktop():
    """The headline consequence of the fitting loop, and the number a reviewer
    will check first: the title bar should read "(50%)", not "(100%)"."""
    assert iw.initial_mag(2048, 2048, 2560, 1440) == 0.5


def test_height_test_is_inclusive_but_width_test_is_not():
    """ImageWindow.java:224 uses `>` on width and `>=` on height. An image
    exactly as tall as the screen therefore still steps down a rung, while one
    exactly as wide does not."""
    assert iw.initial_mag(100, 1440, 2560, 1440) == 0.75      # >= fires
    assert iw.initial_mag(2560, 100, 2560, 1440) == 1.0       # > does not


def test_small_image_opens_at_100_percent():
    assert iw.initial_mag(512, 512, 2560, 1440) == 1.0


def test_image_size_suffixes_are_asymmetric():
    assert iw.image_size_string(512, 512, 1, 1) == "256K"     # bare K
    assert iw.image_size_string(2048, 2048, 1, 2) == "8MB"    # MB, .0 stripped
    assert iw.image_size_string(2048, 2048, 300, 2) == "2.3GB"


def test_subtitle_of_a_plain_16_bit_image():
    assert iw.subtitle(2048, 2048, 16) == "2048x2048 pixels; 16-bit; 8MB"


def test_subtitle_of_a_stack_leads_with_the_slice():
    assert iw.subtitle(512, 512, 8, stack_size=40, slice_no=7).startswith(
        "7/40; 512x512 pixels; 8-bit;")


def test_border_is_suppressed_below_the_minimum_canvas_size():
    assert iw.draws_border(512, 512) is True
    assert iw.draws_border(100, 512) is False        # narrower than MIN_WIDTH
    assert iw.draws_border(512, 20) is False         # shorter than MIN_HEIGHT
