"""Tests for `W2-1`: `Plot.makeHighResolution` and the measured scaled-font arms.

Oracle: `ij/gui/Plot.java:354-356, 588-595, 1193-1195, 1757-1793, 1885-1895, 4155-4162`
and `ij/macro/Functions.java:2255-2256, 2666-2678`. Every size below is `sc()`'s own
arithmetic, `(int)(length*scale + 0.5)` floored at 1, applied to the sizes the port's
unscaled plots already draw.
"""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    image_plus,
    macro,
    macro_builtins_fit_plot as fit_plot,
    plot as plot_mod,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.plot import FAMILY, STYLE, Plot
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _isolate_hires_state():
    saved_show_listener = image_plus.show_listener
    image_plus.show_listener = None
    IJ.logs.clear()
    IJ.statuses.clear()
    WindowManager.reset()
    macro.reset()
    fit_plot.reset_statics()
    yield
    image_plus.show_listener = saved_show_listener
    IJ.logs.clear()
    IJ.statuses.clear()
    WindowManager.reset()
    macro.reset()
    fit_plot.reset_statics()


def _plot(title: str = "P", font_size: float | None = None) -> Plot:
    x = np.arange(10, dtype=np.float32)
    y = (x * x).astype(np.float32)
    p = Plot(title, "X", "Y", x, y, 0)
    if font_size is not None:
        p.set_font_size(font_size)
    return p


# ---------------------------------------------------------------------------
# 1. scFont: the identity at scale 1, a measured integer otherwise
# ---------------------------------------------------------------------------

def test_sc_font_is_the_identity_at_scale_one():
    """`Plot.java:1894` — `return scale==1 ? font : ...`, the same object back."""
    p = _plot()
    font = (FAMILY, STYLE, 14.0)
    assert p.scale == 1.0
    assert p.sc_font(font) is font
    assert p.sc(1) == 1 and p.sc(0.4) == 1 and p.sc(600) == 600


def test_sc_font_derives_a_measured_integer_size():
    """`9 px` at scale `2` is the measured `18 px` row, and `sc` doubles with it."""
    p = _plot(font_size=9)
    p.set_scale(2.0)
    assert p.sc_font((FAMILY, STYLE, 9.0)) == (FAMILY, STYLE, 18.0)
    assert p.sc_font((FAMILY, STYLE, 9.0))[2] == 18.0
    # `(int)(length*scale + 0.5)` — `:1886`
    assert p.sc(600) == 1200
    assert p.sc(1) == 2
    assert p.sc(0.2) == 1                       # floored at 1, `:1887`


@pytest.mark.parametrize("size,scale,scaled", [
    (14.0, 2.0, 28.0),      # the default font doubled: an integer with no measured row
    (9.0, 1.5, 13.5),       # fractional, the `#18` case `scFontMedium` also hits
    (12.0, 0.75, 9.0),      # a measured row *below* the original size
])
def test_sc_font_measured_rows_only(size, scale, scaled):
    from pyfiji.ij1 import fonts

    p = _plot()
    p.set_scale(scale)
    measured = fonts.glyph_pixels(int(scaled), STYLE) is not None
    if measured and float(int(scaled)) == scaled:
        assert p.sc_font((FAMILY, STYLE, size)) == (FAMILY, STYLE, scaled)
    else:
        with pytest.raises(NotTranscribed) as exc:
            p.sc_font((FAMILY, STYLE, size))
        assert f"is {scaled} px" in str(exc.value)
        assert "Plot.makeHighResolution" in str(exc.value)


def test_not_transcribed_scale_entry_no_longer_claims_scale_is_always_one():
    text = plot_mod.NOT_TRANSCRIBED["scale"]
    assert "1.0f for every plot" not in text
    assert "scFont is the identity" not in text
    assert "glyph_pixels.txt" in text


# ---------------------------------------------------------------------------
# 2. setScale (`Plot.java:588-595`) — and its two dead clamps
# ---------------------------------------------------------------------------

def test_set_scale_multiplies_the_plot_size_and_unlatches_plot_drawn():
    p = _plot(font_size=9)
    p.get_processor()
    assert (p.pp.width, p.pp.height) == (664, 385)
    assert p.plot_drawn is True
    p.set_scale(2.0)
    assert p.scale == 2.0
    assert (p.pp.width, p.pp.height) == (1328, 770)     # :592-593
    assert p.plot_drawn is False                        # :594


def test_set_scale_clamps_are_dead_code():
    """`:590-591` assign to the **parameter**; `:589` already set the field."""
    p = _plot(font_size=9)
    p.get_processor()
    p.set_scale(100.0)
    assert p.scale == 100.0                             # not clamped to 20
    assert p.pp.width == 66400                          # sc(664) at scale 100
    q = _plot(font_size=9)
    q.get_processor()
    q.set_scale(0.5)
    assert q.scale == 0.5                               # not clamped to 0.7
    assert q.pp.width == 332


def test_set_scale_on_an_undrawn_plot_gives_a_one_pixel_canvas():
    """`pp.width` is 0 until `:1982-1985`, and `sc(0)` is 1 (`:1887`)."""
    p = _plot()
    assert (p.pp.width, p.pp.height) == (0, 0)
    p.set_scale(2.0)
    assert (p.pp.width, p.pp.height) == (1, 1)


# ---------------------------------------------------------------------------
# 3. PlotProperties.clone (`Plot.java:4155-4162`) is shallow
# ---------------------------------------------------------------------------

def test_plot_properties_clone_is_shallow():
    p = _plot()
    pp2 = p.pp.clone()
    assert pp2 is not p.pp
    assert pp2.frame is p.pp.frame
    assert pp2.x_label is p.pp.x_label
    assert pp2.y_label is p.pp.y_label
    assert pp2.axis_flags == p.pp.axis_flags
    pp2.width = 999
    assert p.pp.width == 0
    # deepClone, by contrast, duplicates the four PlotObjects (`:4166-4174`)
    assert p.pp.deep_clone().frame is not p.pp.frame


# ---------------------------------------------------------------------------
# 4. makeHighResolution (`Plot.java:1757-1786`)
# ---------------------------------------------------------------------------

def test_make_high_resolution_at_scale_one_matches_the_original():
    p = _plot("Profile")
    base = p.get_processor()
    assert (base.width, base.height) == (696, 405)
    imp = p.make_high_resolution(None, 1.0, True, False)
    assert imp.title == "Profile_HiRes"                 # :1770-1771
    assert (imp.processor().width, imp.processor().height) == (696, 405)
    assert np.array_equal(imp.processor().pixels, base.pixels)


def test_make_high_resolution_doubles_every_pixel_dimension():
    p = _plot("Q", font_size=9)
    base = p.get_processor()
    assert (base.width, base.height) == (664, 385)
    imp = p.make_high_resolution("", 2.0, True, False)
    assert imp.title == "Q_HiRes"                       # "" is the null title, `:1770`
    assert (imp.processor().width, imp.processor().height) == (1328, 770)
    # the original is untouched: `pp.clone()` at `:1764` is why
    assert (p.pp.width, p.pp.height) == (664, 385)
    assert p.scale == 1.0
    assert p.ip is base


def test_make_high_resolution_calibrates_the_hires_image():
    """`:1774-1775` — the pixel size is the inverse of the *scaled* data scale."""
    p = _plot("C", font_size=9)
    p.get_processor()
    base_cal_width = 1.0 / abs(p.x_scale)
    imp = p.make_high_resolution("C_hi", 2.0, True, False)
    cal = imp.get_calibration()
    # not *exactly* half: the four margins are each `sc()`-rounded on their own
    # (`:2027-2030`), so the scaled frame is 1201 px where twice 600 would be 1200.
    assert cal.pixel_width == pytest.approx(base_cal_width / 2.0, rel=1e-2)
    assert cal.pixel_width < base_cal_width
    assert cal.get_x_unit() == " "                      # :1621


def test_make_high_resolution_uses_an_explicit_title_and_deduplicates_it():
    """`:1772` — `WindowManager.makeUniqueName`."""
    p = _plot("D", font_size=9)
    p.get_processor()
    first = p.make_high_resolution("Hi", 2.0, True, False)
    WindowManager.add_image(first)
    second = p.make_high_resolution("Hi", 2.0, True, False)
    assert first.title == "Hi"
    assert second.title == "Hi-1"


def test_make_high_resolution_from_an_undrawn_plot_gives_a_one_pixel_image():
    """`:1765-1766` — `getInitialMinAndMax` fixes the range but **not** `pp.width`.

    `pp.width` is still 0 when `setScale` reaches `:592`, and `sc(0)` is 1, so a hi-res
    plot asked for before the plot has ever been drawn is a 1x1 image at *any* scale.
    That is ij1's, and it is why `PlotWindow`'s *High-Resolution Plot...* dialog can only
    be reached from a plot that is already on screen.
    """
    p = _plot("E", font_size=9)
    assert p.plot_drawn is False
    imp = p.make_high_resolution(None, 1.0, True, False)
    assert (imp.processor().width, imp.processor().height) == (1, 1)
    assert p.plot_drawn is False                        # the clone drew, not the original
    assert p.pp.width == 0                              # and `pp.clone()` kept it so


def test_make_high_resolution_refuses_an_unmeasured_scaled_font():
    p = _plot("F")                                      # default 14 px font
    p.get_processor()
    with pytest.raises(NotTranscribed) as exc:
        p.make_high_resolution(None, 2.0, True, False)
    assert "28.0 px" in str(exc.value)
    assert "Plot.makeHighResolution" in str(exc.value)


def test_set_antialiased_text_and_dispose():
    p = _plot("G", font_size=9)
    assert p.pp.antialiased_text is True                # :4137
    p.set_antialiased_text(False)                       # :1193-1195
    assert p.pp.antialiased_text is False
    imp = p.get_image_plus()
    imp.set_property(plot_mod.PROPERTY_KEY, p)
    p.dispose()                                         # :1787-1793
    assert p.imp is None and p.ip is None
    assert imp.get_property(plot_mod.PROPERTY_KEY) is None


def test_get_title_prefers_the_image_window_title():
    """`:354-356` — `imp==null ? title : imp.getTitle()`."""
    p = _plot("H", font_size=9)
    assert p.get_title() == "H"
    imp = p.get_image_plus()
    imp.title = "Renamed"
    assert p.get_title() == "Renamed"


# ---------------------------------------------------------------------------
# 5. The macro arm (`Functions.java:2255-2256, 2666-2678`)
# ---------------------------------------------------------------------------

def _run(code: str) -> Interpreter:
    interp = Interpreter()
    interp.run_with_argument(code, None)
    return interp


_MAKE = ('setBatchMode(true);'
         'x = newArray(0, 1, 2); y = newArray(0, 1, 4);'
         'Plot.create("P", "X", "Y", x, y);'
         'Plot.setFontSize(9);'
         'Plot.show();')


def test_macro_make_high_resolution_runs_and_opens_an_image():
    _run(_MAKE + 'Plot.makeHighResolution("HR", 2.0);')
    assert WindowManager.get_image_titles() == ("HR",)   # `showIt` is true at `:2676`


def test_macro_make_high_resolution_default_title_and_disable_option():
    _run(_MAKE + 'Plot.makeHighResolution("", 2.0);')
    assert WindowManager.get_image_titles() == ("P_HiRes",)
    # the optional third argument is a *string of options*, `Functions.java:2671-2673`
    _run(_MAKE + 'Plot.makeHighResolution("HR2", 2.0, "disable");')
    assert "HR2" in WindowManager.get_image_titles()


def test_macro_make_high_resolution_still_refuses_an_unmeasured_size():
    code = ('setBatchMode(true);'
            'Plot.create("P", "X", "Y");'
            'Plot.makeHighResolution("Hi", 2.0);')
    with pytest.raises(NotTranscribed, match=r"Plot\.makeHighResolution"):
        _run(code)


def test_macro_module_has_no_refusing_defs_left():
    """`W2-1`: `macro_builtins_fit_plot` is down to **0** whole-body refusals."""
    import inspect

    assert not hasattr(fit_plot, "_refuse_plot_member")
    src = inspect.getsource(fit_plot)
    assert "NotTranscribed" not in src.split('"""', 2)[2]
