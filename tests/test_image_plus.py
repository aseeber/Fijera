"""The window title's magnification suffix."""
from pyfiji.ij1.image_plus import title_bar


def test_no_suffix_at_100_percent():
    assert title_bar("cam0_green.tif", 1.0) == "cam0_green.tif"


def test_integral_percentages_get_no_decimal():
    assert title_bar("a.tif", 0.5) == "a.tif (50%)"
    assert title_bar("a.tif", 2.0) == "a.tif (200%)"
    assert title_bar("a.tif", 32) == "a.tif (3200%)"


def test_fractional_percentages_below_100_get_one_decimal():
    assert title_bar("a.tif", 1 / 3) == "a.tif (33.3%)"
    assert title_bar("a.tif", 1 / 72) == "a.tif (1.4%)"


def test_above_100_never_gets_a_decimal_even_when_fractional():
    """`digits = 0 if percent > 100 or integral` — the >100 clause wins, so 150%
    prints bare even though 1.5 is not an integer."""
    assert title_bar("a.tif", 1.5) == "a.tif (150%)"
