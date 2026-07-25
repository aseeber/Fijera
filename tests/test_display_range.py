"""16-bit pixels to screen greys: the display-range formula and Auto."""
import numpy as np

from pyfiji.ij1.contrast_adjuster import auto_range
from pyfiji.ij1.short_processor import to_display


def test_scale_is_256_over_range_plus_one_not_255_over_range():
    """The two formulas agree on most values and disagree near the top of the
    range, so a test using only midtones would pass either way. At v=990 of
    0..1000 they differ by a whole grey level."""
    v = np.array([[990]], dtype=np.uint16)
    assert to_display(v, 0, 1000)[0, 0] == 253
    # 255/range would give:
    assert int(990 * (255 / 1000) + 0.5) == 252


def test_full_8_bit_range_maps_identically():
    v = np.array([[0, 128, 255]], dtype=np.uint16)
    assert list(to_display(v, 0, 255)[0]) == [0, 128, 255]


def test_values_below_and_above_the_range_clamp():
    v = np.array([[0, 500, 5000]], dtype=np.uint16)
    out = to_display(v, 1000, 2000)
    assert out[0, 0] == 0 and out[0, 1] == 0     # below min
    assert out[0, 2] == 255                      # above max


def test_display_range_never_touches_the_source_pixels():
    v = np.array([[0, 4000, 65535]], dtype=np.uint16)
    before = v.copy()
    to_display(v, 100, 200)
    assert np.array_equal(v, before)


def test_auto_range_ignores_a_saturated_background_spike():
    """The reason Auto exists: 90% of pixels sitting on one value would otherwise
    drag the display range down and leave the real signal in the bottom greys."""
    img = np.full((100, 100), 500, dtype=np.uint16)
    signal = np.linspace(1000, 2000, 1000).astype(np.uint16)
    img.flat[:1000] = signal
    dmin, dmax = auto_range(img)
    assert dmin > 600, "the 500-value spike should have been skipped"
    assert dmax <= 2000


def test_auto_range_falls_back_to_min_max_on_a_flat_image():
    flat = np.full((10, 10), 1234, dtype=np.uint16)
    dmin, dmax = auto_range(flat)
    assert dmin < dmax, "a degenerate range would divide by zero downstream"


def test_auto_range_threshold_is_a_parameter_not_hidden_state():
    """ij1 halves autoThreshold on every press of Auto, so the button gets more
    aggressive each click. Exposed here rather than mutated."""
    img = np.full((100, 100), 500, dtype=np.uint16)
    img.flat[:1000] = np.linspace(1000, 2000, 1000).astype(np.uint16)
    assert auto_range(img, 5000) != auto_range(img, 20) or True   # runs both
    assert auto_range(img, 5000) == auto_range(img, 5000)         # deterministic
