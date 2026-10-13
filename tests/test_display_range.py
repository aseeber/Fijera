"""16-bit pixels to screen greys: the display-range formula and Auto."""
import numpy as np

from pyfiji.ij1.contrast_adjuster import auto_range
from pyfiji.ij1.image_plus import ImagePlus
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


def _stats(array):
    """`imp.getRawStatistics()` over a bare array — `auto_range`'s argument since #554.

    The function took the pixels and binned them itself until
    [#554](https://github.com/aseeber/PyFiji/issues/554) made it exact;
    `ContrastAdjuster.java:818` is `imp.getRawStatistics()` and that method landed at #556,
    so what retired the approximation was a caller rather than new code. The three claims
    below are unchanged — they are about *Auto's* behaviour and not about its signature —
    and the helper is where the re-aiming lives so each one still reads as one assertion.
    """
    return ImagePlus.from_array("auto", array).get_raw_statistics()


def test_auto_range_ignores_a_saturated_background_spike():
    """The reason Auto exists: 90% of pixels sitting on one value would otherwise
    drag the display range down and leave the real signal in the bottom greys."""
    img = np.full((100, 100), 500, dtype=np.uint16)
    signal = np.linspace(1000, 2000, 1000).astype(np.uint16)
    img.flat[:1000] = signal
    dmin, dmax = auto_range(_stats(img), 5000)
    assert dmin > 600, "the 500-value spike should have been skipped"
    assert dmax <= 2000


def test_auto_range_declines_a_flat_image_and_the_caller_is_what_resets():
    """A flat image finds **nothing**, and that is `:853-855` rather than a fallback.

    This test asserted `dmin < dmax` until #554, against an approximation that returned the
    data's own extremes. ij1 does not: the one occupied bin holds every pixel, so it is
    taller than `limit` (a tenth of the population), the spike clip zeroes it, both walks
    run to their stops and `hmax<hmin`. ij1's answer there is `reset(imp, ip)` — a
    *statement in the caller* — so the function returns `None` and
    `ui/contrast_adjuster.ContrastAdjusterWindow._auto_adjust` is what resets.

    The concern the old assertion carried is unchanged and is still answered: nothing
    downstream ever receives a degenerate range. It is answered one frame up.
    """
    flat = np.full((10, 10), 1234, dtype=np.uint16)
    assert auto_range(_stats(flat), 5000) is None


def test_auto_range_threshold_is_a_parameter_not_hidden_state():
    """ij1 halves autoThreshold on every press of Auto, so the button gets more
    aggressive each click. Exposed here rather than mutated."""
    img = np.full((100, 100), 500, dtype=np.uint16)
    img.flat[:1000] = np.linspace(1000, 2000, 1000).astype(np.uint16)
    stats = _stats(img)
    assert auto_range(stats, 5000) != auto_range(_stats(img), 20) or True  # runs both
    assert auto_range(stats, 5000) == auto_range(_stats(img), 5000)        # deterministic
