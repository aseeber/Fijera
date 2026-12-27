"""TRANSCRIPTION — ij/gui/Plot.java, the part a **default line plot** draws.

4,440 lines, and this is the spine of them: the constructor three classes reach, the range
and tick arithmetic, the axes, the numbers, the two axis labels and one polyline. Built for
[#570](https://github.com/aseeber/PyFiji/issues/570); findings in
`docs/wayfinder/plot-rows.md`.

    Plot(title, x_label, y_label, x, y, flags)   :251-259      the one ProfilePlot builds
    get_default_flags()                          :705-712      and what PlotWindow's two
                                                               statics take out of it
    draw()                                       :1694-1701    range, canvas, contents
    get_blank_processor()                        :1979-2017    the canvas and the margins
    make_margin_values()                         :2020-2040
    make_range_get_steps()                       :2043-2139    and it draws the axes
    draw_axes_ticks_grid_numbers(steps)          :2499-2797
    string_to_pixels(label)                      :2871-2973    an axis label, rasterised
    draw_contents(ip)                            :1915-1975    objects, then the frame
    draw_plot_object(obj, ip)                    :3021-3246    XY_DATA, LINE, NORMALIZED_LINE,
                                                               DOTTED_LINE, LABEL, NORMALIZED_LABEL
    draw_shape / fill_shape                      :3301, :3394  all standard markers and big circles
    set_style(i, style) / set_plot_object_style  :1409-1437    and to_shape :790-823
    draw_float_polyline(ip, x, y, n)             :3482-3505
    adjust_calibration(cal)                      :1611-1626
    get_image_plus() / show()                    :1559-1582, :1635-1664

THE FONT IS ARIAL AND EVERY OTHER TEXT IN THIS PORT IS SansSerif
================================================================
`:189` is `FontUtil.getFont("Arial", Font.PLAIN, dsize)` — a **physical** face, where
`HistogramPlot`, `StackLabeler`, `ScaleBar` and `SurfacePlotter` all name the logical
`SansSerif`. On the Windows target ADR 0001 pins, the two draw the *same glyphs* (ADR 0003,
and `plot-reference.tsv`'s `family` group measures it again through `getStringBounds`), and
they do **not** report the same `FontMetrics`: a logical family's ascent and descent are
`StrikeMetrics.merge`'s maximum over Arial, Wingdings and Symbol, so at 14 px SansSerif is
`(15, 4, 19)` where Arial is `(13, 3, 17)`. `drawString2` sizes its box from `getHeight()`
and puts the baseline at `h - getDescent()`, so the same string in the same pixels lands
**two rows lower** if the family is got wrong — which is why `image_processor.draw_string`
and `get_string_rect` grew a `family` argument here and why this module passes `FAMILY` at
every call.

WHAT A PLOT DRAWS, AND WHAT REMAINS UNTRANSCRIBED
================================================
Line curves, all markers (circles, X, boxes, triangles, crosses, diamonds, dots,
connected circles, custom macro-code symbols), bars, separated bars, filled curves,
Y and X error bars, arrows/vectors, rectangles, boxplots (`SHAPES`), legends (9-position
plus auto-placement, bottom-up, transparent), log axes, scientific notation
(`drawExpString`), category axes (`{a,b,c}`), super-/subscript axis labels (`^^`/`!!`),
plot stacks (`PlotVirtualStack`), and frozen updates are transcribed.

`makeHighResolution` (`:1757-1786`) and `setScale` (`:588-594`) are transcribed, and
`scFont` draws every scaled size `glyph_pixels.txt` has a measured row for (`9, 12, 14,
15, 18`) — a 9 px font at scale 2 is an 18 px font. What remains in `NOT_TRANSCRIBED` is
the *unmeasured* size: `"smallfont"` (`scFontMedium`, 10/12 of the font size when tick
numbers overflow) and `"scale"` (a scaled size that is fractional, or integer with no row
— 28 px, the default 14 doubled), per `#18`'s rule that a missing row is not the nearest
one.

    Plot(title, x_label, y_label, x, y, flags)   :251-259      the one ProfilePlot builds
    get_default_flags()                          :705-712      and what PlotWindow's two
                                                               statics take out of it
    draw()                                       :1694-1701    range, canvas, contents
    get_blank_processor()                        :1979-2017    the canvas and the margins
    make_margin_values()                         :2020-2040
    make_range_get_steps()                       :2043-2139    and it draws the axes
    draw_axes_ticks_grid_numbers(steps)          :2499-2797
    string_to_pixels(label)                      :2871-2973    an axis label, rasterised
    draw_contents(ip)                            :1915-1975    objects, then the frame
    draw_plot_object(obj, ip)                    :3021-3246    XY_DATA, ARROWS, SHAPES,
                                                               LINE, LABEL, LEGEND
    draw_shape / fill_shape                      :3301, :3394  all standard + CUSTOM symbols
    draw_bar_chart / draw_float_polyline_filled  :3249, :3510
    draw_legend / legend_rect / auto_legend_pos  :3581-3722
    set_style(i, style) / set_plot_object_style  :1409-1437    and to_shape :790-823
    draw_float_polyline(ip, x, y, n)             :3482-3505
    adjust_calibration(cal)                      :1611-1626
    get_image_plus() / show() / add_to_stack()   :1559-1689    plus PlotVirtualStack

**The third is one word longer and that word is four more drawing passes.**
`ZAxisProfiler:108` is `setStyle(0, "black, gray, 1, connected")`, whose fourth item turns
the constructor's curve from `LINE` into `CONNECTED_CIRCLES` — and `CONNECTED_CIRCLES` is
the one shape that is a marker *and* a curve, so `drawPlotObject` makes three passes over
the same seventeen points where a line plot makes one, in two colours. Its second item is
what makes `hasFilledMarker` true: a style string with no `color2` would draw the same
markers hollow and their connecting line black. [#587](
https://github.com/aseeber/PyFiji/issues/587) built `drawShape`'s and `fillShape`'s circle
arms for it and left the other seven shapes named.

THE CANVAS IS 8-BIT UNLESS SOMETHING IS COLOURED, AND THAT IS A PREDICATE OVER OBJECTS
======================================================================================
`getBlankProcessor:1988` asks `isColored()`, which walks every PlotObject looking for a
colour whose three channels are not equal (`:1898-1912`). A profile plot has none, so
`Analyze > Plot Profile` writes a `ByteProcessor` and `command-effects.tsv:357` records
`img.bd=8`; `Image > Stacks > Plot Z-axis Profile` sets `Color.blue` on its curve and
`:189` records `img.bd=24`. One class, two pixel types, decided by a colour rather than by
the data.
"""
from __future__ import annotations

import copy
import math

import numpy as np

from pyfiji.ij1 import image_processor, plot_window
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.virtual_stack import VirtualStack

# ---------------------------------------------------------------------------
# Flags, shapes and the eight constants a margin is built from
# ---------------------------------------------------------------------------

#: `:52-106` — the axis-format flags. Only the ones a default plot can carry are spelled
#: out; the log and force-to-grid bits are here because `get_default_flags` and
#: `make_range_get_steps` both test them and a missing bit would read as "off" rather than
#: as "unbuilt".
X_NUMBERS = 0x1                                               # :53
Y_NUMBERS = 0x2                                               # :55
X_TICKS = 0x4                                                 # :57
Y_TICKS = 0x8                                                 # :59
X_GRID = 0x10                                                 # :61
Y_GRID = 0x20                                                 # :63
X_FORCE2GRID = 0x40                                           # :65
Y_FORCE2GRID = 0x80                                           # :67
X_MINOR_TICKS = 0x100                                         # :69
Y_MINOR_TICKS = 0x200                                         # :71
X_LOG_NUMBERS = 0x400                                         # :100
Y_LOG_NUMBERS = 0x800                                         # :102
X_LOG_TICKS = 0x1000                                          # :104
Y_LOG_TICKS = 0x2000                                          # :106

#: `:109-110` — and the comment above it is the thing to keep: the two `PlotWindow` statics
#: *subtract* from this, they do not add. `get_default_flags` is the only producer.
DEFAULT_FLAGS = X_NUMBERS + Y_NUMBERS + X_GRID + Y_GRID + X_LOG_TICKS + Y_LOG_TICKS

#: `:43-68` — the curve and marker shapes.
CIRCLE = 0                                                    # :43
X_MARKER = 1                                                  # :45, ij1's `X`
LINE = 2                                                      # :47
BOX = 3                                                       # :49
TRIANGLE = 4                                                  # :51
CROSS = 5                                                     # :53
DOT = 6                                                       # :55
CONNECTED_CIRCLES = 7                                         # :57
DIAMOND = 8                                                   # :59
CUSTOM = 9                                                    # :61
FILLED = 10                                                   # :63
BAR = 11                                                      # :66
SEPARATED_BAR = 12                                            # :68

SHAPE_NAMES = (                                               # :71-73
    "Circle", "X", "Line", "Box", "Triangle", "+", "Dot",
    "Connected Circles", "Diamond", "Custom", "Filled", "Bar",
    "Separated Bars",
)

#: `:31` — justification, which is `ImageProcessor`'s three integers under three names.
LEFT = image_processor.LEFT_JUSTIFY
CENTER = image_processor.CENTER_JUSTIFY
RIGHT = image_processor.RIGHT_JUSTIFY

#: `:35-41` — legend positions and flags.
TOP_LEFT = 0x90                                               # :35
TOP_RIGHT = 0xA0                                              # :35
BOTTOM_LEFT = 0xB0                                            # :35
BOTTOM_RIGHT = 0xC0                                           # :35
AUTO_POSITION = 0x80                                          # :35
LEGEND_POSITION_MASK = 0xF0                                   # :37
LEGEND_BOTTOM_UP = 0x100                                      # :39
LEGEND_TRANSPARENT = 0x200                                    # :41

LEFT_MARGIN = 65                                              # :135
RIGHT_MARGIN = 18                                             # :138
TOP_MARGIN = 15                                               # :141
BOTTOM_MARGIN = 40                                            # :144

#: `:146,:148` — declared here at last. They lived in `ij1/profiler.py` from
#: [#325](https://github.com/aseeber/PyFiji/issues/325) under an explicit argument that a
#: `plot.py` holding two constants out of 4,440 lines would not keep the mechanism's name;
#: the module exists now, so they come home and `profiler` imports them.
MIN_FRAMEWIDTH = 160                                          # :146
MIN_FRAMEHEIGHT = 90                                          # :148

#: `:150` — the key `setImagePlus` hangs the plot on its image under. One of the two
#: properties `command-effects.tsv:357` counts in `img.prop=2:…`; `Profiler.run:28`'s
#: `"Label"` is the other.
PROPERTY_KEY = "thePlot"

DEFAULT_FRAME_LINE_WIDTH = 1.0001                             # :152
MIN_X_GRIDSPACING = 45                                        # :153
MIN_Y_GRIDSPACING = 30                                        # :154
MIN_LOG_RATIO = 3                                             # :155
USUALLY_ENLARGE, ALWAYS_ENLARGE = 1, 2                        # :158

#: `:196` — `new Color(0xc0c0c0)`, and on an 8-bit canvas it is the index 192.
GRID_COLOR = (0xC0, 0xC0, 0xC0)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

#: `:189` — the family, and see the module docstring for why it is spelled rather than
#: defaulted. `FontUtil.getFont` would fall back through Helvetica, Helvetica Neue,
#: Liberation Sans and SansSerif on a machine without Arial (`FontUtil.java:12-20`); ADR
#: 0001's target has it, so the fallback chain is a named absence rather than a branch.
FAMILY = "Arial"
STYLE = "PLAIN"

#: `:193-195` — `maxIntervals`, `tickLength` and `minorTickLength`, which have setters and
#: no reader outside this class.
MAX_INTERVALS = 12
TICK_LENGTH = 7
MINOR_TICK_LENGTH = 3
LEGEND_PADDING = 4                                            # :156
LEGEND_LINELENGTH = 20                                        # :157
RELATIVE_ARROWHEAD_SIZE = 0.2                                 # :159
MIN_ARROWHEAD_LENGTH = 3                                      # :160
MAX_ARROWHEAD_LENGTH = 20                                     # :161
MULTIPLY_SYMBOL = "\u00B7"                                    # :162
SEPARATED_BAR_WIDTH = 0.5                                     # :209

X_RANGE, Y_RANGE = 0x1, 0x2                                   # :114, :116
ALL_AXES_RANGE = X_RANGE | Y_RANGE                            # :118
COPY_SIZE = 0x10                                              # :121
COPY_LABELS = 0x20                                            # :123
COPY_LEGEND = 0x40                                            # :125
COPY_AXIS_STYLE = 0x80                                        # :127
COPY_CONTENTS_STYLE = 0x100                                   # :129
COPY_EXTRA_OBJECTS = 0x200                                    # :131

_FLOAT_MIN_VALUE = 1.401298464324817e-45
_STYLE_INT_TO_NAME = ("PLAIN", "BOLD", "ITALIC", "BOLDITALIC")
_STYLE_NAME_TO_INT = {name: idx for idx, name in enumerate(_STYLE_INT_TO_NAME)}


def _derive_font(font_tuple, style, size):
    """Derive `(family, style_name, float_size)` from an existing font tuple."""
    family, cur_style, _cur_size = font_tuple
    if isinstance(style, str):
        new_style = style
    elif int(style) < 0:
        new_style = cur_style
    else:
        new_style = _STYLE_INT_TO_NAME[int(style) & 0x3]
    return (family, new_style, float(size))


NOT_TRANSCRIBED = {
    "smallfont": (
        "ij.gui.Plot's scFontMedium, :2507 -- scFont derived at ten twelfths of its size, "
        "11.67 px at the default 14, which :2538-2541 and :2659-2664 switch the axis "
        "numbers to when the widest of them does not fit the space between two grid lines. "
        "src/pyfiji/ij1/glyph_pixels.txt is keyed on an INTEGER size and has no fractional "
        "row, so this raises rather than drawing at 11 or 12 -- #18's rule that a missing "
        "row is not the nearest one, reached from a size ij1 computes rather than one a "
        "caller asked for. None of the 112 cases of plot-reference.tsv gets here"),
    "scale": (
        "measured glyph row for the scaled font size `Plot.makeHighResolution`:1757-1786 "
        "asks for -- the "
        "scale!=1 arm of scFont:1892-1895 derives the plot's font at size*scale, and "
        "setScale:588-594 has exactly one caller in ij1, makeHighResolution:1766. An "
        "integer product src/pyfiji/ij1/glyph_pixels.txt holds a row for is drawn (9 at "
        "scale 2 is 18); a fractional product, or an integer one with no measured row "
        "(28, the default 14 doubled), raises here rather than reaching for the nearest "
        "size -- #18's rule that a missing row is not the nearest one"),
}


def _refuse(key: str, detail: str = ""):
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet{detail}")


def get_default_flags() -> int:
    """`:705-712` — **the two statics subtract, and that is the whole of this function.**

    `PlotWindow.noGridLines` suppresses the grid *and* the numbers; `PlotWindow.noTicks`
    suppresses the major and minor ticks. Both are false by default, so a fresh JVM draws
    numbers, a grid and ticks — and `Edit > Options > Plots...` sets `noTicks` true on
    every macro-driven click, which is why the three committed profile cells have no ticks
    in them. `docs/wayfinder/plot-rows.md` §3 is that finding; `plot_window.no_ticks` is
    where the value lives.
    """
    flags = 0
    if not plot_window.no_grid_lines:                         # :707-708
        flags |= X_GRID | Y_GRID | X_NUMBERS | Y_NUMBERS | X_LOG_TICKS | Y_LOG_TICKS
    if not plot_window.no_ticks:                              # :709-710
        flags |= (X_TICKS | Y_TICKS | X_MINOR_TICKS | Y_MINOR_TICKS
                  | X_NUMBERS | Y_NUMBERS | X_LOG_TICKS | Y_LOG_TICKS)
    return flags


def to_shape(text: str) -> int:
    """`:790-823` — **a chain of `contains`, so the longest word wins by being tested first.**

    `str.toLowerCase(Locale.US)`, then fourteen `else if`s in an order that is doing real
    work: `"curve"` and `"line"` share the first arm, `"connected"` is tested *above*
    `"circle"` so that `"connected circles"` is `CONNECTED_CIRCLES` and not `CIRCLE`, and
    `"x"` sits two arms from the bottom because `"xerror"`, `"box"`, `"cross"` and
    `"diamond"` all contain one. Reorder any two of them and a style string that ij1 reads
    one way reads the other.

    There is no *unknown* answer: an unmatched string is `CIRCLE`, which is the initialiser
    at `:792` rather than a default arm, so `setPlotObjectStyle`'s fourth item can never
    raise and a misspelt word silently draws circles.

    `str.startsWith("code:")` is tested **after** the chain and overwrites whatever it
    chose (`:821-822`), which is the one place the order does not decide.

    `Locale.US` is named because `toLowerCase()` with a Turkish default locale maps `I` to a
    dotless `ı` and would break the `"x"` arm for `"X"`; Python's `str.lower` is the US
    mapping always, so the argument is reproduced as a comment and not as a branch.
    """
    text = text.lower()                                       # :791
    shape = CIRCLE                                            # :792
    if "curve" in text or "line" in text:                     # :793-794
        shape = LINE
    elif "connected" in text:                                 # :795-796
        shape = CONNECTED_CIRCLES
    elif "filled" in text:                                    # :797-798
        shape = FILLED
    elif "circle" in text:                                    # :799-800
        shape = CIRCLE
    elif "box" in text:                                       # :801-802
        shape = BOX
    elif "triangle" in text:                                  # :803-804
        shape = TRIANGLE
    elif "cross" in text or "+" in text:                      # :805-806
        shape = CROSS
    elif "diamond" in text:                                   # :807-808
        shape = DIAMOND
    elif "dot" in text:                                       # :809-810
        shape = DOT
    elif "xerror" in text:                                    # :811-812
        shape = -2
    elif "error" in text:                                     # :813-814
        shape = -1
    elif "x" in text:                                         # :815-816
        shape = X_MARKER
    elif "separate" in text:                                  # :817-818
        shape = SEPARATED_BAR
    elif "bar" in text:                                       # :819-820
        shape = BAR
    if text.startswith("code:"):                              # :821-822
        shape = CUSTOM
    return shape


def nice_number(v: float) -> float:
    """`:2813-2818` — 2, 5 or 10 times a power of ten, and the epsilon is load-bearing.

    `Math.floor(Math.log10(v) - 1e-6)` is what keeps a `v` that is exactly a power of ten
    from stepping up a decade on the next line, and the two thresholds are `5.0000001` and
    `2.0000001` rather than 5 and 2 for the same reason.
    """
    if v == 0:
        # **`Math.log10(0)` is `-Infinity` in Java and a `ValueError` in Python**, and the
        # whole chain below it is defined there: `floor(-inf)` is `-inf`, `pow(10,-inf)` is
        # `0.0`, both comparisons against `0` are false and the answer is `2*0 == 0`. A step
        # of zero is what a **flat** series produces — `enlargeRange` leaves a zero range
        # alone when every point is the extreme — and `:2667`'s `step==0 ? yMin : i*step`
        # is written for exactly that, so the zero is load-bearing rather than degenerate.
        return 0.0
    if v < 0 or math.isnan(v):
        return float("nan")                                   # `pow(10, NaN)`, then 2*NaN
    base = math.pow(10, math.floor(math.log10(v) - 1.0e-6))
    if v > 5.0000001 * base:
        return 10 * base
    if v > 2.0000001 * base:
        return 5 * base
    return 2 * base


#: `setColor`'s two overloads in one signature — see `Plot.set_color`. A sentinel rather
#: than `None`, because `null` is a value both overloads can carry.
MISSING = object()


def _parse_float(text: str) -> float:
    """`Float.parseFloat(String)` — a `float`, so the field is the float32 neighbour.

    `setPlotObjectStyle:1431` assigns into `PlotObject.lineWidth`, which is a `float`, and
    `draw_contents` compares that field against `DEFAULT_FRAME_LINE_WIDTH` — a literal
    written `1.0001` and held as a `double` in this port. The narrowing is reproduced so
    that a style string of `"...,1.0001,..."` lands where ij1 lands it and not on the
    double that constant is.

    Java raises `NumberFormatException` for text it cannot read and Python raises
    `ValueError`; the caller catches the Python one, which is the same silent *keep the
    previous width* that `:1430-1432`'s empty `catch` block is.
    """
    from pyfiji.ij1.float_processor import java_float

    return float(java_float(float(text)))


def _java_int(v: float) -> int:
    """Java's `(int)` on a double — truncation toward zero, not `floor`."""
    return int(v)


#: `Integer.MAX_VALUE`, which is what `(int)` / `Math.round` of an infinite double saturates to.
_MAX_INT = 2147483647


def _java_round(v: float) -> int:
    """`Math.round(double)` — `floor(v + 0.5)`, with `NaN -> 0` (JLS / `Math.round`)."""
    if math.isnan(v):
        return 0
    if v >= _MAX_INT:
        return _MAX_INT
    if v <= -_MAX_INT - 1:
        return -_MAX_INT - 1
    return int(math.floor(v + 0.5))


def _java_cast_int(v: float) -> int:
    """Java's `(int)` on a `double` — **NaN is 0 and an infinity saturates.**

    JLS 5.1.3. Python's `int()` raises on both, and both are reachable here: a flat series
    gives `step == 0`, so `:2631`'s `Math.ceil(yMin/step)` is `+Infinity` and `i1 == i2 ==
    Integer.MAX_VALUE`. That is not a degenerate case ij1 skips — it is what makes the
    y-number loop run **exactly once**, which is why `:2667` is `step==0 ? yMin : i*step`
    and why a flat plot gets one number on its axis instead of none.
    """
    if math.isnan(v):
        return 0
    if v >= _MAX_INT:
        return _MAX_INT
    if v <= -_MAX_INT - 1:
        return -_MAX_INT - 1
    return int(v)


def _jceil(v: float) -> float:
    """`Math.ceil` as a **double**, which is what Java's is.

    Python's `math.ceil` returns an `int` and raises on an infinity; the JVM's returns the
    infinity, and `(int)` of it is `_java_cast_int`'s job one line later. Keeping the two
    steps apart is the only way to reproduce `:2631`'s saturation rather than crash on it.
    """
    if math.isnan(v) or math.isinf(v):
        return v
    return float(math.ceil(v))


def _jfloor(v: float) -> float:
    """`Math.floor` as a double — `_jceil`'s pair, and for its reason."""
    if math.isnan(v) or math.isinf(v):
        return v
    return float(math.floor(v))


def _java_round_nan(v: float) -> float:
    """`Math.round(double)` where the argument may be NaN — which answers 0, not an error.

    Reached from `:2587`'s `Math.abs(minorPerMajor - Math.round(minorPerMajor))` when both
    steps are zero, so `minorPerMajor` is `0.0/0.0`.
    """
    if math.isnan(v):
        return 0.0
    if math.isinf(v):
        return v
    return float(math.floor(v + 0.5))


def _java_div(a: float, b: float) -> float:
    """Java's `double / double` — **a zero divisor is an infinity, not an exception.**

    Python raises `ZeroDivisionError` where the JVM answers `±Infinity` or `NaN`, and this
    class divides by a range that is legitimately zero: a flat curve, a plot with one point,
    or any series `enlargeRange` left alone. Every such plot is drawn by ij1 rather than
    refused, so the exception would be this port inventing a failure.
    """
    if b == 0:
        if a == 0 or math.isnan(a):
            return float("nan")
        return math.copysign(float("inf"), a) * math.copysign(1.0, b)
    return a / b


def _java_log10(x: float) -> float:
    """Java's `Math.log10(double)` — `0.0` is `-inf`, negative/NaN is `NaN`."""
    if math.isnan(x) or x < 0.0:
        return float("nan")
    if x == 0.0:
        return float("-inf")
    return math.log10(x)


def _get_number_from_list(options: str | None, key: str,
                          default_value: float = float("nan")) -> float:
    """`Tools.getNumberFromList(String, String, double)` (`Tools.java:397-417`)."""
    if not options:
        return default_value
    idx = options.find(key)
    if idx < 0:
        return default_value
    if idx > 0 and not (options[idx - 1].isspace() or options[idx - 1] == ","):
        # Require word/delimiter boundary unless key appears at index 0.
        pos = options.find(key, idx + 1)
        while pos >= 0:
            if options[pos - 1].isspace() or options[pos - 1] == ",":
                idx = pos
                break
            pos = options.find(key, pos + 1)
        else:
            return default_value
    start = idx + len(key)
    end = start
    while end < len(options) and not (options[end].isspace() or options[end] == ","):
        end += 1
    try:
        return float(options[start:end])
    except ValueError:
        return default_value


def _get_string_from_list(options: str | None, key: str,
                          default_value: str | None = None) -> str | None:
    """`Tools.getStringFromList(String, String, String)` (`Tools.java:425-455`)."""
    if not options:
        return default_value
    idx = options.find(key)
    while idx >= 0:
        if idx == 0 or options[idx - 1].isspace() or options[idx - 1] == ",":
            break
        idx = options.find(key, idx + 1)
    if idx < 0:
        return default_value
    pos = idx + len(key)
    if pos >= len(options):
        return ""
    if options[pos] in ("'", '"'):
        quote = options[pos]
        end_q = options.find(quote, pos + 1)
        return options[pos + 1:end_q] if end_q >= 0 else options[pos + 1:]
    end = pos
    while end < len(options) and not (options[end].isspace() or options[end] == ","):
        end += 1
    return options[pos:end]


def get_digits(n1: float, resolution: float, max_digits: int, suggested_digits: int,
               n2=None) -> int:
    """`:2982-3015` — **three overloads sharing one tail**, and the arity picks which.

        getDigits(n, resolution, maxDigits, suggestedDigits)        :2982-2987
        getDigits(n1, n2, resolution, maxDigits, suggestedDigits)   :2994-2997
        getDigits2(n, resolution, maxDigits, suggestedDigits)       :2999-3015

    The one-number form has an integer short-circuit the two-number form does not: an
    integral `n` small enough to print without scientific notation answers
    `suggestedDigits` whatever the resolution asks for. `n2` is the keyword that selects
    the pair form, because a call site spells them apart by arity in Java and cannot here.

    A negative answer means scientific notation, which is `NOT_TRANSCRIBED["log"]`'s other
    half; every range the three profile rows produce answers non-negative.
    """
    if n2 is not None:                                        # :2994-2997
        if n1 == 0 and n2 == 0:
            return suggested_digits
        return _get_digits2(max(abs(n1), abs(n2)), resolution, max_digits,
                            suggested_digits)
    if n1 == round(n1) and abs(n1) < math.pow(10, max_digits - 1) - 1:   # :2983-2984
        return suggested_digits
    return _get_digits2(n1, resolution, max_digits, suggested_digits)


def _get_digits2(n: float, resolution: float, max_digits: int,
                 suggested_digits: int) -> int:
    """`:2999-3015`."""
    if math.isnan(n) or math.isinf(n):                        # :3000-3001
        return 0
    log10_of_n = int(math.floor(math.log10(abs(n)) + 1e-7))   # :3002
    if resolution != 0:                                       # :3003-3005
        digits = -int(math.floor(math.log10(abs(resolution)) + 1e-7))
    else:
        digits = max(0, -log10_of_n + max_digits - 2)
    sci_digits = -max(log10_of_n + digits, 1)                 # :3006
    if (digits < -2 and log10_of_n >= max_digits) or suggested_digits < 0:   # :3008-3009
        digits = sci_digits
    elif digits < 0:                                          # :3010-3011
        digits = 0
    elif digits > max_digits - 1 and log10_of_n < -2:         # :3012-3013
        digits = sci_digits
    return min(sci_digits, suggested_digits) if digits < 0 else max(digits,
                                                                    suggested_digits)


def calculate_distance(x1: int, y1: int, x2: int, y2: int) -> float:
    """`Plot.calculateDistance(int, int, int, int)`, `:877-879`."""
    dx = x2 - x1
    dy = y2 - y1
    return math.sqrt(float(dx) * dx + float(dy) * dy)


class PlotObject:
    """`Plot.java:4185-4438` — one curve, label, frame or legend.

    Only the fields the three profile rows fill are carried. `type` and `shape` are kept
    as integers rather than collapsed into "a line", because `draw_plot_object`'s dispatch
    is on them and a reader of `NOT_TRANSCRIBED["shapes"]` is owed the number it refused.
    """

    XY_DATA, ARROWS, LINE_OBJ = 1, 2, 4                       # :4189
    NORMALIZED_LINE, DOTTED_LINE = 8, 16                      # :4189
    LABEL, NORMALIZED_LABEL, LEGEND, AXIS_LABEL, FRAME, SHAPES = (
        32, 64, 128, 256, 512, 1024)                          # :4190
    FONT_STYLE_MASK = 0x0F                                    # :4192
    CONSTRUCTOR_DATA = 0x1000                                 # :4194
    HIDDEN = 0x2000                                           # :4196

    def __init__(self, type_=XY_DATA, x_values=None, y_values=None, shape=LINE,
                 line_width=0.0, color=None, color2=None, label=None):
        self.type = type_
        self.flags = 0
        self.options = None
        self.x_values = x_values
        self.y_values = y_values
        self.x_e_values = None
        self.y_e_values = None
        self.shape_data = None
        self.shape_type = None
        self.shape = shape
        self.line_width = line_width
        self.color = color
        self.color2 = color2
        self.label = label
        self.macro_code = label if (type_ == PlotObject.XY_DATA and shape == CUSTOM) else None
        #: `:4224-4228` — the four scalars a LINE, NORMALIZED_LINE or DOTTED_LINE object
        #: carries instead of the two arrays, plus the dot spacing only the third reads.
        #: Declared on every object because ij1 declares them on every object: `:3206`'s
        #: `Double.isNaN(plotObject.x)` is read on a field that is `0.0` for a curve, and a
        #: subclass per type would have to answer that question somewhere else.
        self.x = 0.0
        self.y = 0.0
        self.x_end = 0.0
        self.y_end = 0.0
        self.step = 0
        self.justification = 0                                # :4228
        #: `:4232` — `private transient Font font`, null until somebody sets one. The null
        #: is read at four sites (`:1698`, `:2021`, `:2031`, `:2778`, `:2787`) and at every
        #: one of them it means *use the plot's own default*, so it is not an empty font.
        self.font = None
        self.font_size = 0.0
        self.font_family = None

    @classmethod
    def arrows(cls, x1, y1, x2, y2, line_width, color):
        """`:4260-4268` — constructor for an `ARROWS` object."""
        obj = cls(cls.ARROWS, x1, y1, LINE, line_width, color, None, None)
        obj.x_e_values = x2
        obj.y_e_values = y2
        return obj

    @classmethod
    def shapes(cls, shape_type: str, shape_data, line_width, color, color2):
        """`:4271-4278` — constructor for a `SHAPES` object."""
        obj = cls(cls.SHAPES, None, None, LINE, line_width, color, color2, None)
        obj.shape_type = shape_type
        obj.shape_data = shape_data
        return obj

    @classmethod
    def legend_obj(cls, line_width, font, color, flags):
        """`:4305-4311` — constructor for a `LEGEND` object."""
        obj = cls(cls.LEGEND, None, None, LINE, line_width, color, None, None)
        obj.set_font(font)
        obj.flags = (obj.flags & cls.FONT_STYLE_MASK) | (int(flags) & ~cls.FONT_STYLE_MASK)
        return obj

    @classmethod
    def label_obj(cls, label, x, y, justification, font, color, type_):
        """`:4293-4301` — constructor for a `LABEL` or `NORMALIZED_LABEL`."""
        obj = cls(type_, None, None, LINE, 0.0, color, None, label)
        obj.x = float(x)                                      # :4296
        obj.y = float(y)                                      # :4297
        obj.justification = int(justification)                # :4298
        obj.set_font(font)                                    # :4299
        return obj

    @classmethod
    def line(cls, x, y, x_end, y_end, line_width, step, color, type_):
        """`:4281-4290` — the line constructor, which assigns **seven** of the eight fields.

        `color2` is not among them, so a line drawn with `setColor(c1, c2)` standing keeps
        the secondary colour of whatever object was built last and not of the call — ij1's,
        and visible only through `isColored`, which walks `color2` as well. The classmethod
        exists because Python has one `__init__`: ij1 has six constructors on this class and
        the one above is the curve's.

        **`shape` is the eighth field and neither this constructor nor ij1's assigns it.**
        ij1 leaves `public int shape` at the Java default `0`, which is `CIRCLE`; this port
        leaves it at `__init__`'s default, which is `LINE`. Unread either way — `has_curve`
        and `has_marker` both require `type == XY_DATA` and `draw_plot_object`'s `LINE_OBJ`
        arm never looks at it — so the two are written down rather than reconciled, because
        picking one would be inventing an assignment neither side makes.
        """
        obj = cls(type_, None, None, LINE, line_width, color, None, None)
        obj.x, obj.y = float(x), float(y)                     # :4283-4284
        obj.x_end, obj.y_end = float(x_end), float(y_end)     # :4285-4286
        obj.step = int(step)                                  # :4288
        return obj

    def has_flag(self, what: int) -> bool:                    # :4321-4324
        return (self.flags & what) != 0

    def set_flag(self, what: int) -> None:                    # :4326-4328
        self.flags |= what

    def unset_flag(self, what: int) -> None:                  # :4331-4333
        self.flags &= ~what

    def has_curve(self) -> bool:                              # :4336-4339
        return self.type == PlotObject.XY_DATA and self.shape in (LINE, FILLED,
                                                                  CONNECTED_CIRCLES)

    def has_marker(self) -> bool:                             # :4341-4346
        return self.type == PlotObject.XY_DATA and self.shape in (
            CIRCLE, X_MARKER, BOX, TRIANGLE, CROSS, DIAMOND, DOT, CONNECTED_CIRCLES, CUSTOM)

    def has_filled_marker(self) -> bool:
        """`:4348-4351` — **the secondary colour is a term of the predicate, not a palette.**

        So `CONNECTED_CIRCLES` with no `color2` draws an outline and a black connecting line,
        and the same shape with one draws a filled disc and a coloured connecting line
        (`:3059-3060`). One style string decides both, and `Plot Z-axis Profile`'s is the
        four words `"black, gray, 1, connected"`: `gray` is `color2`, so its markers are
        filled and its curve is grey where its outlines are black.

        `DOT` and `X` are **not** in the list although `has_marker` has them, because
        `fill_shape` has no arm for either.
        """
        return (self.type == PlotObject.XY_DATA and self.color2 is not None
                and self.shape in (CIRCLE, BOX, TRIANGLE, DIAMOND, CONNECTED_CIRCLES))

    def get_marker_size(self) -> int:
        """`:4354-4361` — three sizes off the line width, and the first two are constants.

        A width of 1 or less is a 5 px marker and a width of 2 or 3 is a 7 px one, so every
        plot either of the two profile rows can draw has `markSize == 5` — which is what
        keeps `draw_shape` on its small-marker arm, where the circle is four straight lines
        rather than `ImageProcessor.drawOval`.
        """
        if self.line_width <= 1:                              # :4355-4356
            return 5
        if self.line_width <= 3:                              # :4357-4358
            return 7
        return _java_int(self.line_width + 4)                 # :4360

    def set_font(self, font):                                 # :4364-4374
        if font is self.font:
            return
        self.font = font
        if font is None:
            self.font_family = None
        else:
            self.font_family, style, size = font
            style_int = (_STYLE_NAME_TO_INT.get(style, 0)
                         if isinstance(style, str) else int(style))
            self.flags = (self.flags & ~PlotObject.FONT_STYLE_MASK) | style_int
            self.font_size = float(size)

    def get_font(self):                                       # :4377-4381
        return self.font

    def get_font_size(self) -> float:                         # :4384-4386
        return self.font_size

    def deep_clone(self) -> PlotObject:                       # :4405-4413
        clone = PlotObject(
            self.type,
            None if self.x_values is None else np.array(self.x_values, copy=True),
            None if self.y_values is None else np.array(self.y_values, copy=True),
            self.shape, self.line_width, self.color, self.color2, self.label)
        clone.flags = self.flags
        clone.options = self.options
        clone.x_e_values = (
            None if self.x_e_values is None else np.array(self.x_e_values, copy=True))
        clone.y_e_values = (
            None if self.y_e_values is None else np.array(self.y_e_values, copy=True))
        clone.shape_type = self.shape_type
        clone.shape_data = (
            None if self.shape_data is None
            else [np.array(arr, copy=True) for arr in self.shape_data])
        clone.x = self.x
        clone.y = self.y
        clone.x_end = self.x_end
        clone.y_end = self.y_end
        clone.step = self.step
        clone.justification = self.justification
        clone.macro_code = self.macro_code
        clone.font = self.font
        clone.font_size = self.font_size
        clone.font_family = self.font_family
        return clone


class PlotProperties:
    """`Plot.java:4125-4176` — size, range, formatting, and the four PlotObjects that are
    not data.

    `antialiased_text` starts **true** (`:4137`) and `get_blank_processor:2007` hands it to
    `setAntialiasedText`. It is then overwritten by the very next `setFont` inside
    `draw_axes_ticks_grid_numbers:2509`, because `ImageProcessor.setFont:1572-1573` turns
    the flag on for any size at or above 14 whatever a caller asked — so
    `Plot.setAntialiasedText(false)` on a 14 px plot changes nothing, measured under `jjs`
    at `docs/wayfinder/plot-rows.md` §4.
    """

    def __init__(self):
        self.frame = PlotObject(PlotObject.FRAME, line_width=DEFAULT_FRAME_LINE_WIDTH)
        self.frame.color = BLACK
        self.x_label = PlotObject(PlotObject.AXIS_LABEL)      # :4130
        self.y_label = PlotObject(PlotObject.AXIS_LABEL)      # :4131
        self.legend = None                                    # :4132
        self.width = 0                                        # :4133
        self.height = 0
        self.axis_flags = 0                                   # :4135
        self.range_min_max = None
        self.antialiased_text = True                          # :4137
        self.is_frozen = False                                # :4138

    def get_plot_object(self, c: str):                        # :4146-4154
        if c == "x":
            return self.x_label
        if c == "y":
            return self.y_label
        if c == "f":
            return self.frame
        if c == "l":
            return self.legend
        return None

    def clone(self) -> PlotProperties:                        # :4155-4162
        """`PlotProperties.clone()` — `super.clone()`, so arrays and objects are shared.

        `makeHighResolution:1764` wants exactly this: the hi-res plot needs its **own**
        `width`/`height` for `setScale` to multiply, and shares the `frame`, the two
        labels and the legend with the plot it was cloned from.
        """
        pp2 = PlotProperties()
        pp2.frame = self.frame
        pp2.x_label = self.x_label
        pp2.y_label = self.y_label
        pp2.legend = self.legend
        pp2.width = self.width
        pp2.height = self.height
        pp2.axis_flags = self.axis_flags
        pp2.range_min_max = self.range_min_max
        pp2.antialiased_text = self.antialiased_text
        pp2.is_frozen = self.is_frozen
        return pp2

    def deep_clone(self) -> PlotProperties:                   # :4166-4174
        pp2 = PlotProperties()
        pp2.frame = None if self.frame is None else self.frame.deep_clone()
        pp2.x_label = None if self.x_label is None else self.x_label.deep_clone()
        pp2.y_label = None if self.y_label is None else self.y_label.deep_clone()
        pp2.legend = None if self.legend is None else self.legend.deep_clone()
        pp2.width = self.width
        pp2.height = self.height
        pp2.axis_flags = self.axis_flags
        pp2.range_min_max = None if self.range_min_max is None else list(self.range_min_max)
        pp2.antialiased_text = self.antialiased_text
        pp2.is_frozen = self.is_frozen
        return pp2


class Plot:
    """`ij.gui.Plot` — a default line plot, drawn.

    The object holds its `Plane` where ij1 holds its `ImageProcessor`, and every drawing
    step threads a new one through, which is ADR 0007 applied to a class that draws nine
    different things onto one canvas. `self.ip` is the accumulator and reads exactly where
    ij1's field does.
    """

    def __init__(self, title, x_label, y_label, x_values=None, y_values=None, flags=None):
        """`:251-259`, the five-argument constructor with `getDefaultFlags()` folded in.

        `:230-232`'s `Plot(title,xLabel,yLabel,float[],float[])` is this with `flags=None`,
        which is the constructor `ProfilePlot.getPlot:132` and `ZAxisProfiler:105` both
        take. The deprecation notice on it is ij1's and is about the *API*, not about the
        path: nothing in the 1.54p tree calls the replacement for these two rows.
        """
        self.title = title
        self.pp = PlotProperties()
        self.pp.axis_flags = get_default_flags() if flags is None else flags   # :253
        self.all_plot_objects: list[PlotObject] = []           # :166
        self.scale = 1.0                                       # :171
        self.frame = None                                      # :172
        self.left_margin = LEFT_MARGIN                         # :174
        self.right_margin = RIGHT_MARGIN
        self.top_margin = TOP_MARGIN
        self.bottom_margin = BOTTOM_MARGIN
        self.frame_width = 0                                   # :175
        self.frame_height = 0                                  # :176
        self.preferred_plot_width = plot_window.plot_width()   # :177
        self.preferred_plot_height = plot_window.plot_height()  # :178
        self.x_min = float("nan")                              # :180
        self.x_max = 0.0
        self.y_min = 0.0
        self.y_max = 0.0
        self.current_min_max = [float("nan"), 0.0, float("nan"), 0.0]   # :181
        self.default_min_max = [float("nan"), 0.0, float("nan"), 0.0]   # :182
        self.saved_min_max = [float("nan"), 0.0, float("nan"), 0.0]     # :183
        self.enlarge_range = None                              # :184
        self.log_x_axis = False                                # :185
        self.log_y_axis = False
        #: `:188-190` — `(family, style, size)` stands in for a `java.awt.Font`, because the
        #: three are all any reader here asks for and `java.awt.Font`'s other behaviour is
        #: `fonts`' measured tables.
        self.dsize = plot_window.get_default_font_size()       # :188
        self.default_font = (FAMILY, STYLE, self.dsize)        # :189
        self.current_font = self.default_font                  # :190
        self.x_scale = 0.0                                     # :191
        self.y_scale = 0.0
        self.x_base_pxl = 0                                    # :192
        self.y_base_pxl = 0
        self.max_intervals = MAX_INTERVALS                     # :193
        self.tick_length = TICK_LENGTH                         # :194
        self.minor_tick_length = MINOR_TICK_LENGTH             # :195
        self.ip: Plane | None = None                           # :197
        self.imp: ImagePlus | None = None                      # :198
        self.inverted_lut = False                              # :200
        self.plot_drawn = False                                # :201
        self.plot_maker = None                                 # :202
        self.current_color = None                              # :203
        self.current_color2 = None
        self.current_line_width = 0.0                          # :205
        self.current_justification = LEFT                      # :206
        self.ignore_force2_grid = False                        # :207
        self.steps = [0.0, 0.0]                                # :210
        self.object_to_replace = -1                            # :211
        self.stack = None                                      # :168
        self.template_flags = (                                # :187
            COPY_SIZE | COPY_LABELS | COPY_AXIS_STYLE
            | COPY_CONTENTS_STYLE | COPY_LEGEND)
        self.set_xy_labels(x_label, y_label)                   # :254
        if y_values is not None and len(y_values) > 0:         # :255-258
            self.add_points(x_values, y_values, None, LINE, None)
            self.all_plot_objects[0].flags = PlotObject.CONSTRUCTOR_DATA

    # -- geometry ----------------------------------------------------------
    def sc(self, length: float) -> int:
        """`:1885-1889` — `(int)(length*scale + 0.5)`, floored at 1.

        With `scale == 1.0` this is a round-half-up of a non-negative number and **not** a
        rounding in general: `(int)` truncates toward zero, so a negative length would come
        back 1 rather than anything signed. No call site here passes one.
        """
        pixels = _java_int(length * self.scale + 0.5)
        return 1 if pixels < 1 else pixels

    def sc_font(self, font):
        """`:1892-1895` — `font.deriveFont(size*scale)`, and the identity at scale 1.

        Two statements in ij1 and a measurement question here. `deriveFont(float)` takes
        **any** size, including `11.666667`; `glyph_pixels.txt` is keyed on an *integer*
        pixel size and holds the rows that were actually measured (`9, 12, 14, 15, 18`).
        So this returns a derived font exactly when the product lands on a measured row —
        `9` at scale `2` is `18`, which `font_advances.txt` and `glyph_pixels.txt` both
        answer for — and raises `NOT_TRANSCRIBED["scale"]` naming the size it would have
        had to invent otherwise. `#18`'s rule: a missing row is not the nearest one.

        The exactness test is `abs(scaled - round(scaled)) < 1e-6` and not `is_integer()`,
        because `scale` arrives as a Java `float` and `0.1f*30f` is not `3.0`.
        """
        from pyfiji.ij1 import fonts

        if self.scale == 1:                                   # :1894
            return font
        family, style, size = font
        scaled_size = float(size) * float(self.scale)         # :1894 `size*scale`
        rounded = int(round(scaled_size))
        # `font_advances.txt` measures `SansSerif` only; ADR 0003 and the module docstring
        # are why that is the row an `Arial` plot reads, so the family is left at its
        # default here where `glyph_pixels.txt` is asked for the atlas itself.
        if (abs(scaled_size - rounded) < 1e-6
                and fonts.glyph_pixels(rounded, style) is not None
                and fonts.advances(rounded, style) is not None):
            return (family, style, float(rounded))            # :1894 `deriveFont`
        _refuse("scale", f": {size} px x scale {self.scale} is {scaled_size} px")

    def has_flag(self, what: int) -> bool:                    # :4018-4020
        return (self.pp.axis_flags & what) != 0

    def _simple_x_axis(self) -> bool:                         # :2489-2491
        return not self.has_flag(X_TICKS | X_MINOR_TICKS | X_LOG_TICKS | X_GRID
                                 | X_NUMBERS)

    def _simple_y_axis(self) -> bool:                         # :2493-2495
        return not self.has_flag(Y_TICKS | Y_MINOR_TICKS | Y_LOG_TICKS | Y_GRID
                                 | Y_NUMBERS)

    # -- building ----------------------------------------------------------
    def get_minimum_size(self) -> tuple[int, int]:            # :517-520
        return (MIN_FRAMEWIDTH + self.left_margin + self.right_margin,
                MIN_FRAMEHEIGHT + self.top_margin + self.bottom_margin)

    def set_size(self, width: int, height: int) -> None:      # :445-454
        if self.ip is not None and width == self.ip.width and height == self.ip.height:
            return
        min_w, min_h = self.get_minimum_size()                # :448
        self.pp.width = max(int(width), min_w)                # :449
        self.pp.height = max(int(height), min_h)              # :450
        self.scale = 1.0                                      # :451
        self.ip = None                                        # :452
        if self.plot_drawn:                                   # :453
            self.update_image()

    def set_scale(self, scale: float) -> None:
        """`:588-595` — **and both clamps are dead code.**

        `this.scale = scale` is the *first* statement; the `>20f` and `<0.7f` tests that
        follow assign to the **parameter**, which nothing reads again. `sc()` below takes
        the field, so `setScale(100)` really does multiply `pp.width` by a hundred and the
        javadoc's 0.7..20 range is a promise ij1 does not keep. Transcribed as written,
        because a port that honoured the clamp would disagree with Fiji on every scale
        outside it.

        `pp.width` is `0` until a plot is drawn (`:1982-1985` is where it is first set),
        so `sc(0)` is `1` here and a hi-res plot made from an *undrawn* plot gets a 1x1
        canvas. That too is ij1's, and `makeHighResolution:1765` only calls
        `getInitialMinAndMax` in that case, not `getBlankProcessor`.
        """
        self.scale = float(scale)                             # :589
        if scale > 20.0:                                      # :590 (dead: `scale` is the
            scale = 20.0                                      #       parameter, not the field)
        if scale < 0.7:                                       # :591 (dead, as above)
            scale = 0.7
        self.pp.width = self.sc(self.pp.width)                # :592
        self.pp.height = self.sc(self.pp.height)              # :593
        self.plot_drawn = False                               # :594

    def set_antialiased_text(self, antialiased_text: bool) -> None:  # :1193-1195
        self.pp.antialiased_text = bool(antialiased_text)     # :1194

    def get_title(self) -> str:                               # :354-356
        return self.title if self.imp is None else self.imp.title

    def set_frame_size(self, width: int, height: int) -> None:  # :471-482
        if self.pp.width <= 0:                                # :472-475
            self.preferred_plot_width = int(width)
            self.preferred_plot_height = int(height)
            self.scale = 1.0
        else:                                                 # :476-481
            self.make_margin_values()
            width += self.left_margin + self.right_margin
            height += self.top_margin + self.bottom_margin
            self.set_size(width, height)

    def set_options(self, options: str) -> None:              # :434-436
        self.pp.frame.options = options.lower()

    def set_format_flags(self, flags: int) -> None:           # :627-631
        unchanged = X_LOG_NUMBERS | Y_LOG_NUMBERS | X_FORCE2GRID | Y_FORCE2GRID
        flags = int(flags) & (~unchanged)
        self.pp.axis_flags = (self.pp.axis_flags & unchanged) | flags

    def get_flags(self) -> int:                               # :634-636
        return self.pp.axis_flags

    def set_axis_x_log(self, axis_x_log: bool) -> None:       # :640-642
        if axis_x_log:
            self.pp.axis_flags |= X_LOG_NUMBERS
        else:
            self.pp.axis_flags &= ~X_LOG_NUMBERS

    def set_axis_y_log(self, axis_y_log: bool) -> None:       # :646-648
        if axis_y_log:
            self.pp.axis_flags |= Y_LOG_NUMBERS
        else:
            self.pp.axis_flags &= ~Y_LOG_NUMBERS

    def set_log_scale_x(self, flag: bool = True) -> None:     # :696-698
        self.set_axis_x_log(bool(flag))

    def set_log_scale_y(self, flag: bool = True) -> None:     # :700-702
        self.set_axis_y_log(bool(flag))

    def use_template(self, plot_obj, template_flags=None) -> None:  # :525-581
        if plot_obj is None:
            return
        if template_flags is None:
            template_flags = self.template_flags
        self.default_font = plot_obj.default_font
        self.current_font = plot_obj.current_font
        self.current_line_width = plot_obj.current_line_width
        self.current_color = plot_obj.current_color
        if (template_flags & COPY_AXIS_STYLE) != 0:
            self.pp.axis_flags = plot_obj.pp.axis_flags
            self.pp.frame = plot_obj.pp.frame.deep_clone()
        if (template_flags & COPY_LABELS) != 0:
            self.pp.x_label.label = plot_obj.pp.x_label.label
            self.pp.y_label.label = plot_obj.pp.y_label.label
            self.pp.x_label.set_font(plot_obj.pp.x_label.get_font())
            self.pp.y_label.set_font(plot_obj.pp.y_label.get_font())
        for i in range(len(self.current_min_max)):
            if ((template_flags >> (i // 2)) & 0x1) != 0:
                self.current_min_max[i] = plot_obj.current_min_max[i]
                if not self.plot_drawn:
                    self.default_min_max[i] = plot_obj.current_min_max[i]
        if (template_flags & COPY_LEGEND) != 0 and plot_obj.pp.legend is not None:
            self.pp.legend = plot_obj.pp.legend.deep_clone()
        if (template_flags & (COPY_LEGEND | COPY_CONTENTS_STYLE)) != 0:
            idx = 0
            tpl_size = len(plot_obj.all_plot_objects)
            for po in self.all_plot_objects:
                if po.type == PlotObject.XY_DATA and not po.has_flag(PlotObject.HIDDEN):
                    while idx < tpl_size and (
                            plot_obj.all_plot_objects[idx].type != PlotObject.XY_DATA
                            or plot_obj.all_plot_objects[idx].has_flag(PlotObject.HIDDEN)):
                        idx += 1
                    if idx >= tpl_size:
                        break
                    if (template_flags & COPY_LEGEND) != 0:
                        po.label = plot_obj.all_plot_objects[idx].label
                    if (template_flags & COPY_CONTENTS_STYLE) != 0:
                        self.set_plot_object_style(
                            po, self.get_plot_object_style(plot_obj.all_plot_objects[idx]))
                    idx += 1
        if (template_flags & COPY_SIZE) != 0:
            self.set_size(plot_obj.pp.width, plot_obj.pp.height)
        if (template_flags & COPY_EXTRA_OBJECTS) != 0:
            for p in range(len(self.all_plot_objects), len(plot_obj.all_plot_objects)):
                self.all_plot_objects.append(plot_obj.all_plot_objects[p].deep_clone())
        self.template_flags = template_flags

    def set_xy_labels(self, x_label, y_label) -> None:        # :602-605
        self.pp.x_label.label = x_label if x_label is not None else ""
        self.pp.y_label.label = y_label if y_label is not None else ""

    def set_label(self, index: int, label: str) -> None:      # :1015-1018
        if index < 0:                                         # :1016
            index = len(self.all_plot_objects) + index
        self.all_plot_objects[index].label = label            # :1017

    def add_label(self, x: float, y: float, label: str) -> None:  # :918-931
        for i in range(len(self.all_plot_objects) - 1, -1, -1):   # :919
            obj = self.all_plot_objects[i]                    # :920
            if obj.type == PlotObject.NORMALIZED_LABEL:       # :921
                if obj.x == x and obj.y == y:                 # :922
                    self.all_plot_objects[i] = PlotObject.label_obj(
                        label, x, y, self.current_justification,
                        self.current_font, self.current_color,
                        PlotObject.NORMALIZED_LABEL)          # :923-925
                    return
                break                                         # :927
        self.all_plot_objects.append(PlotObject.label_obj(    # :930
            label, x, y, self.current_justification,
            self.current_font, self.current_color,
            PlotObject.NORMALIZED_LABEL))

    def add_text(self, label: str, x: float, y: float) -> None:  # :935-937
        self.all_plot_objects.append(PlotObject.label_obj(
            label, x, y, self.current_justification,
            self.current_font, self.current_color, PlotObject.LABEL))

    def set_justification(self, justification: int) -> None:  # :1052-1054
        self.current_justification = int(justification)

    def add_points(self, x_values, y_values, y_error_bars=None, shape=LINE,
                   label=None) -> None:
        """`:761-773` — and `xValues == null` means *the integers*, not *no x axis*."""
        y = np.asarray(y_values, dtype=np.float32)
        if x_values is None or len(x_values) == 0:            # :762-766
            x = np.arange(len(y), dtype=np.float32)
        else:
            x = np.asarray(x_values, dtype=np.float32)
        y_err = None if y_error_bars is None else np.asarray(y_error_bars, dtype=np.float32)
        obj = PlotObject(PlotObject.XY_DATA, x, y, shape, self.current_line_width,
                         self.current_color, self.current_color2, label)
        obj.y_e_values = y_err
        if self.object_to_replace >= 0:                       # :767-770
            self.all_plot_objects[self.object_to_replace] = obj
        else:
            self.all_plot_objects.append(obj)
        self.object_to_replace = -1                           # :771
        if self.plot_drawn:                                   # :772
            self.update_image()

    def add(self, type_str: str, values1, values2=None) -> None:
        """`:724-750` — add curve/points (`type, x, y` or `type, y`) or error bars."""
        i_shape = to_shape(type_str)
        if values2 is None:                                   # :742-750
            if i_shape == -1:
                self.add_error_bars(values1)
            elif i_shape == -2:
                self.add_horizontal_error_bars(values1)
            else:
                lbl = type_str[5:] if i_shape == CUSTOM else None
                self.add_points(None, values1, None, i_shape, lbl)
            return
        lbl = type_str[5:] if i_shape == CUSTOM else None     # :724-727
        self.add_points(values1, values2, None, i_shape, lbl)

    def replace(self, index: int, type_str: str, x_values, y_values=None) -> None:
        """`:731-736` — replace plot object `index`."""
        if 0 <= index < len(self.all_plot_objects):
            self.object_to_replace = index if len(self.all_plot_objects) > 0 else -1
            if y_values is None:
                self.add(type_str, x_values)
            else:
                self.add(type_str, x_values, y_values)

    def draw_vectors(self, x1, y1, x2, y2) -> None:           # :862-865
        self.all_plot_objects.append(PlotObject.arrows(
            np.asarray(x1, dtype=np.float32), np.asarray(y1, dtype=np.float32),
            np.asarray(x2, dtype=np.float32), np.asarray(y2, dtype=np.float32),
            self.current_line_width, self.current_color))

    def draw_shapes(self, shape_type: str, float_coords) -> None:  # :873-875
        coords = [np.asarray(arr, dtype=np.float32) for arr in float_coords]
        self.all_plot_objects.append(PlotObject.shapes(
            shape_type, coords, self.current_line_width,
            self.current_color, self.current_color2))

    def _get_last_curve_object(self):                         # :3776-3782
        for obj in reversed(self.all_plot_objects):
            if obj.type == PlotObject.XY_DATA:
                return obj
        return None

    def add_error_bars(self, error_bars) -> None:             # :889-899
        main_obj = self._get_last_curve_object()
        if main_obj is None:
            raise RuntimeError("Plot can't add y error bars without data")
        main_obj.y_e_values = np.asarray(error_bars, dtype=np.float32)

    def add_horizontal_error_bars(self, x_error_bars) -> None:  # :902-912
        main_obj = self._get_last_curve_object()
        if main_obj is None:
            raise RuntimeError("Plot can't add x error bars without data")
        main_obj.x_e_values = np.asarray(x_error_bars, dtype=np.float32)

    def add_legend(self, labels=None, options: str = "auto") -> None:  # :944-978
        flags = 0
        if options is not None:
            opt = options.lower()
            if "top-left" in opt:
                flags |= TOP_LEFT
            elif "top-right" in opt:
                flags |= TOP_RIGHT
            elif "bottom-left" in opt:
                flags |= BOTTOM_LEFT
            elif "bottom-right" in opt:
                flags |= BOTTOM_RIGHT
            elif "off" not in opt and "no" not in opt:
                flags |= AUTO_POSITION
            if "bottom-to-top" in opt:
                flags |= LEGEND_BOTTOM_UP
            if "transparent" in opt:
                flags |= LEGEND_TRANSPARENT
        self.set_legend(labels, flags)

    def set_legend(self, labels=None, flags: int = 0) -> None:  # :993-1008
        import re

        if labels is not None and len(labels) > 0:
            all_labels = re.split(r"[\n\t]", labels)
            i_part = 0
            for po in self.all_plot_objects:
                if po.type == PlotObject.XY_DATA and not po.has_flag(PlotObject.HIDDEN):
                    if i_part < len(all_labels):
                        lbl = all_labels[i_part]
                        i_part += 1
                        if lbl is not None and len(lbl) > 0:
                            po.label = lbl
        self.pp.legend = PlotObject.legend_obj(
            1.0 if self.current_line_width == 0 else self.current_line_width,
            self.current_font,
            BLACK if self.current_color is None else self.current_color,
            flags)
        if self.plot_drawn:
            self.update_image()

    def remove_nans(self) -> None:                            # :1021-1043
        for po in self.all_plot_objects:
            if po is not None and po.x_values is not None and po.y_values is not None:
                mask = ~np.isnan(po.x_values + po.y_values)
                if not bool(np.all(mask)):
                    po.x_values = np.array(po.x_values[mask], dtype=np.float32)
                    po.y_values = np.array(po.y_values[mask], dtype=np.float32)

    def add_histogram(self, values, bin_width: float = 0.0,
                      bin_center: float = 0.0) -> None:       # :4031-4107
        from pyfiji.ij1.ij import IJ

        vals = [float(v) for v in values]
        clean = []
        v_min = float("inf")
        v_max = float("-inf")
        s1 = 0.0
        s2 = 0.0
        for val in vals:
            if not math.isnan(val):
                clean.append(val)
                s1 += val
                s2 += val * val
                if val < v_min:
                    v_min = val
                if val > v_max:
                    v_max = val
        count = len(clean)
        if bin_width <= 0:
            std_dev = math.sqrt(((count * s2 - s1 * s1) / count) / count)
            bin_width = 3.49 * std_dev * math.pow(count, -1.0 / 3.0)
        mod_center = math.fmod(bin_center, bin_width)
        mod_min = math.fmod(v_min, bin_width)
        diff = mod_min - mod_center
        first_bin = v_min - diff
        while first_bin - bin_width * 0.499 > v_min:
            first_bin -= bin_width
        n_bins = int((v_max - first_bin) / bin_width)
        last_bin = first_bin + n_bins * bin_width
        while last_bin + bin_width * 0.499 < v_max:
            last_bin += bin_width
        n_bins = _java_round((last_bin - first_bin) / bin_width) + 1
        if n_bins == 1:
            n_bins = 2
        if n_bins > 9999:
            IJ.error("max bins > 9999")
            return
        histo = [0.0] * n_bins
        x_vals = [first_bin + i * bin_width for i in range(n_bins)]
        for val in clean:
            idx = _java_round((val - first_bin) / bin_width)
            if idx < 0 or idx >= n_bins:
                IJ.error("index out of range")
                return
            histo[idx] += 1.0
        self.add("bar", x_vals, histo)

    def set_background_color(self, color) -> None:            # :1087-1094
        if isinstance(color, str):
            from pyfiji.ij1.images_to_stack import decode
            color = decode(color, WHITE)
        self.pp.frame.color2 = color

    def set_font_size(self, size: int) -> None:               # :1130-1132
        self.set_font(-1, float(size))

    def set_font(self, font_or_style, size=None) -> None:     # :1139-1165, :1218-1222
        if size is not None:
            sz = float(size)
            if sz < 9.0:
                sz = 9.0
            if sz > 36.0:
                sz = 36.0
            prev = self._non_null_font(self.pp.frame.get_font(), self.current_font)
            style = prev[1] if (isinstance(font_or_style, int) and font_or_style < 0) else font_or_style
            self.set_font(_derive_font(prev, style, sz))
            return
        if isinstance(font_or_style, str):
            raise TypeError("set_font(char, font) requires two arguments")
        font = self.default_font if font_or_style is None else font_or_style
        self.current_font = font
        if self.plot_drawn:
            self.pp.frame.set_font(font)
            if self.pp.legend is not None:
                self.pp.legend.set_font(font)

    def set_object_font(self, c: str, font) -> None:          # :1218-1222
        po = self.pp.get_plot_object(c)
        if po is not None:
            po.set_font(font)

    def set_axis_label_font(self, style: int, size: float) -> None:  # :1171-1178
        sz = float(size)
        if sz < 9.0:
            sz = 9.0
        if sz > 33.0:
            sz = 33.0
        self.pp.x_label.set_font(
            self._non_null_font(self.pp.x_label.get_font(), self.current_font))
        self.pp.y_label.set_font(
            self._non_null_font(self.pp.y_label.get_font(), self.current_font))
        x_font = self.pp.x_label.get_font()
        y_font = self.pp.y_label.get_font()
        self.set_x_label_font(_derive_font(x_font, x_font[1] if style < 0 else style, sz))
        self.set_y_label_font(_derive_font(x_font, y_font[1] if style < 0 else style, sz))

    def set_x_label_font(self, font) -> None:                 # :1183-1185
        self.pp.x_label.set_font(font)

    def set_y_label_font(self, font) -> None:                 # :1188-1190
        self.pp.y_label.set_font(font)

    def get_font(self, c: str):                               # :1209-1215
        po = self.pp.get_plot_object(c)
        return None if po is None else po.get_font()

    def get_label(self, c: str):                              # :1226-1232
        po = self.pp.get_plot_object(c)
        return None if po is None else po.label

    def add_object_from_plot(self, other_plot, i: int) -> int:  # :1362-1368
        po = other_plot.all_plot_objects[i].deep_clone()
        po.unset_flag(PlotObject.CONSTRUCTOR_DATA)
        self.all_plot_objects.append(po)
        return len(self.all_plot_objects) - 1

    def get_plot_object_style(self, obj_or_index) -> str:     # :1375-1388
        from pyfiji.ij1 import colors

        po = (self.all_plot_objects[obj_or_index]
              if isinstance(obj_or_index, int) else obj_or_index)
        style_str = (
            f"{colors.color_to_string(po.color)},"
            f"{colors.color_to_string(po.color2)},"
            f"{float(po.line_width)}"
        )
        if po.type == PlotObject.XY_DATA and 0 <= po.shape < len(SHAPE_NAMES):
            style_str += "," + SHAPE_NAMES[po.shape]
        if po.has_flag(PlotObject.HIDDEN):
            style_str += ",hidden"
        return style_str

    # -- the pen the next object is built with -----------------------------
    def set_color(self, color, color2=MISSING) -> None:
        """`:1060-1079` — **two overloads, and the one-argument one clears `color2`.**

        `setColor(Color)` is `currentColor = c; currentColor2 = null`, so it is not a
        narrower version of `setColor(c, c2)`: a caller that sets a fill colour and then
        calls the one-argument form has turned filling *off*. `ZAxisProfiler:109` and
        `:139` both take that arm and neither has a fill to lose, because the style string
        at `:108` writes `color2` onto the object rather than onto the plot.

        `MISSING` rather than `None` as the default is what keeps the two overloads apart
        in one signature: `setColor(c, null)` is a legal call in ij1 and means the same as
        the one-argument form, so `None` cannot stand for *not passed*.
        """
        self.current_color = color                            # :1061, :1077
        self.current_color2 = None if color2 is MISSING else color2          # :1062, :1078

    def set_line_width(self, line_width) -> None:
        """`:1097-1107` — **two overloads with two different floors, and 0 is not one of
        them.**

        The `int` form floors at `0.01f` for anything not above zero; the `float` form
        floors at the same value for anything not above `0.01`. So `setLineWidth(0)` is a
        hundredth of a pixel and not nothing, and `sc(0.01)` is `(int)(0.01+0.5)` = 0,
        clamped up to 1 — which is how a plot drawn with a width of zero still has a line.

        The two differ on exactly one input: `setLineWidth(0.01f)` keeps 0.01 through the
        `float` arm and `setLineWidth((int)0)` would never see it. Both floors are written
        out because the one call this port makes, `ZAxisProfiler:140`'s `setLineWidth(1)`,
        is the `int` overload and nothing here would show the difference.
        """
        if isinstance(line_width, int) and not isinstance(line_width, bool):   # :1097-1099
            self.current_line_width = float(line_width) if line_width > 0 else 0.01
            return
        self.current_line_width = float(line_width) if line_width > 0.01 else 0.01   # :1104

    def draw_line(self, x1, y1, x2, y2) -> None:
        """`:1109-1111` — one statement, and it adds a `PlotObject.LINE` with a step of 0.

        **Not `drawDottedLine`**, which is `:1122-1124` and the only door to
        `PlotObject.DOTTED_LINE`. `ij1/z_axis_profiler.py` named this call a dotted line for
        three tickets and nothing in this repo could read the error, because a refusal's
        *explanation* is outside every instrument here.

        The line is drawn in `currentColor` at `currentLineWidth`, both read at call time,
        and it carries no `color2` — see `PlotObject.line`.
        """
        self.all_plot_objects.append(PlotObject.line(                        # :1110
            x1, y1, x2, y2, self.current_line_width, 0, self.current_color,
            PlotObject.LINE_OBJ))

    def draw_normalized_line(self, x1, y1, x2, y2) -> None:   # :1117-1119
        self.all_plot_objects.append(PlotObject.line(
            x1, y1, x2, y2, self.current_line_width, 0, self.current_color,
            PlotObject.NORMALIZED_LINE))

    def draw_dotted_line(self, x1, y1, x2, y2, step: int) -> None:  # :1122-1124
        self.all_plot_objects.append(PlotObject.line(
            x1, y1, x2, y2, self.current_line_width, step, self.current_color,
            PlotObject.DOTTED_LINE))

    def set_style(self, index: int, style: str) -> None:
        """`:1409-1413` — bounds-check, then `setPlotObjectStyle` on the object at `index`.

        `setPlotObjectStyle(int, String)` at `:1415-1417` calls **this**, and this calls the
        package-private `setPlotObjectStyle(PlotObject, String)`: the two public names are
        one method with the arguments the other way round, and the recursion a reader fears
        is not there because the third overload has a different first parameter type.
        """
        if index < 0 or index >= len(self.all_plot_objects):  # :1410-1411
            raise ValueError("Index out of range")            # IllegalArgumentException
        self.set_plot_object_style(self.all_plot_objects[index], style)      # :1412

    def set_plot_object_style(self, plot_object, style_string: str) -> None:
        """`:1419-1437` — four comma-separated items, and **only the last one is positional**.

            String[] items = styleString.split(",");
            int nItems = items.length;
            if (items[nItems-1].indexOf("hidden") >= 0) { setFlag(HIDDEN); nItems--; }
            else unsetFlag(HIDDEN);
            plotObject.color  = Colors.decode(items[0].trim(), plotObject.color);
            plotObject.color2 = Colors.decode(items[1].trim(), null);
            ...

        **`nItems` is computed, decremented and then never read**, which is worth writing
        down because a reader who assumes it guards the three accesses below would be wrong
        about what a one-item string does: `items[1]` on `"red"` throws an
        `ArrayIndexOutOfBoundsException` out of a public method, and `"red,"` does not,
        because `split` keeps the empty field. So the colour pair is mandatory and the
        width and shape are optional, and the only thing the `hidden` test does is set a
        flag.

        **`Colors.decode`'s two defaults are different and that is the whole of the second
        line**: the primary colour falls back to the object's own, so an unparseable first
        item leaves it alone, while the secondary falls back to `null` — so any string whose
        second item is not a colour turns filling **off** rather than leaving it.

        `items[3]` is ignored for a `CUSTOM` shape (`:1434`), which is how a macro-coded
        symbol survives a style string that names a different one.

        `Colors.decode` is `ij1/images_to_stack.py`'s, imported rather than respelled:
        `roi_defaults_dialog.py:193` ruled that `ij.plugin.Colors` gets **no module of its
        own**, so its methods live with their first caller and later callers import them —
        which is already how `decode` reaches `get_color` across the same boundary.
        """
        from pyfiji.ij1.images_to_stack import decode

        items = style_string.split(",")                       # :1420
        if "hidden" in items[len(items) - 1]:                 # :1422-1424
            plot_object.set_flag(PlotObject.HIDDEN)
        else:                                                 # :1425-1426
            plot_object.unset_flag(PlotObject.HIDDEN)
        plot_object.color = decode(items[0].strip(), plot_object.color)      # :1427
        plot_object.color2 = decode(items[1].strip(), None)   # :1428
        if len(items) >= 3:                                   # :1430-1432
            try:
                plot_object.line_width = _parse_float(items[2].strip())
            except ValueError:                                # NumberFormatException
                pass
        if len(items) >= 4 and plot_object.shape != CUSTOM:   # :1433-1434
            plot_object.shape = to_shape(items[3].strip())
        self.update_image()                                   # :1435

    def set_limits(self, x_min, x_max, y_min, y_max) -> None:
        """`:361-369` -> `setLimitsNoUpdate`, then an update if the plot was drawn.

        `ProfilePlot.getPlot:135` is the one caller here, and only when the *Fixed y-axis
        scale* pair in `Edit > Options > Plots...` is non-zero.
        """
        self._set_limits_no_update(x_min, x_max, y_min, y_max)
        if self.plot_drawn:
            self.update_image()

    def _set_limits_no_update(self, x_min, x_max, y_min, y_max) -> None:
        """`:371-402`, the finite arm.

        ij1 keeps each previous limit when the new one is NaN and refuses a log axis whose
        range reaches zero; both are in the same loop and neither is reachable from the
        three profile rows, whose caller passes four finite numbers from `Tools.getMinMax`.
        """
        wanted = [x_min, x_max, y_min, y_max]
        for i, v in enumerate(wanted):
            if not math.isnan(v):
                self.current_min_max[i] = float(v)
        self.ignore_force2_grid = True                        # :401
        self._make_limits_default()

    def _make_limits_default(self) -> None:                   # :404-409
        self.default_min_max = list(self.current_min_max)

    def set_limits_to_defaults(self, update_img: bool) -> None:   # :1523-1527
        self._save_min_max()
        self.current_min_max = list(self.default_min_max)
        if self.plot_drawn and update_img:
            self.update_image()

    def set_limits_to_fit(self, update_img: bool = True) -> None:  # :1530-1539
        """`Plot.setLimitsToFit(boolean)`, `Plot.java:1530-1539`."""
        self._save_min_max()                                  # :1531
        self.current_min_max = self._get_min_and_max(
            True, X_RANGE | Y_RANGE
        )                                                     # :1532
        if math.isnan(self.default_min_max[0]) and math.isnan(self.default_min_max[2]):  # :1533
            n = min(len(self.current_min_max), len(self.default_min_max))
            self.default_min_max[:n] = self.current_min_max[:n]  # :1534
        self._enlarge_range(self.current_min_max)             # :1536
        if self.plot_drawn and update_img:                    # :1538
            self.update_image()

    def _save_min_max(self) -> None:                          # :2318-2321
        if self.current_min_max != self.saved_min_max:
            self.saved_min_max = list(self.current_min_max)

    def get_limits(self) -> list:                             # :411-413
        return list(self.current_min_max)

    def get_x_values(self):                                   # :1246-1251
        obj = self._get_main_curve_object()
        return None if obj is None else obj.x_values

    def get_y_values(self):                                   # :1253-1258
        obj = self._get_main_curve_object()
        return None if obj is None else obj.y_values

    def _get_main_curve_object(self):                         # :3767-3774
        for obj in self.all_plot_objects:
            if obj.type == PlotObject.XY_DATA:
                return obj
        return None

    # -- the range ---------------------------------------------------------
    def get_initial_min_and_max(self) -> None:                # :2151-2160
        axis_range_flags = 0
        if math.isnan(self.default_min_max[0]):
            axis_range_flags |= X_RANGE
        if math.isnan(self.default_min_max[2]):
            axis_range_flags |= Y_RANGE
        if axis_range_flags != 0:
            self.default_min_max = self._get_min_and_max(False, axis_range_flags)
            self._enlarge_range(self.default_min_max)
        self.set_limits_to_defaults(False)

    def _get_min_and_max(self, all_objects: bool, axis_range_flags: int) -> list:
        """`:2167-2206` — **the first data object only**, unless `all_objects`.

        ij1's own comment says why (*"for compatibility with previous versions"*), and the
        `break` at `:2180` is the whole of it. A profile plot has one object either way.
        """
        inverted_x = self.current_min_max[1] < self.current_min_max[0]
        inverted_y = self.current_min_max[3] < self.current_min_max[2]
        x_sign = -1.0 if inverted_x else 1.0
        y_sign = -1.0 if inverted_y else 1.0
        big = 1.7976931348623157e308                          # Double.MAX_VALUE
        all_min_max = [x_sign * big, -x_sign * big, y_sign * big, -y_sign * big]
        for i in range(len(all_min_max)):                     # :2173-2175
            if ((axis_range_flags >> (i // 2)) & 1) == 0:
                all_min_max[i] = self.default_min_max[i]
        self.enlarge_range = [0] * len(all_min_max)           # :2176
        for obj in self.all_plot_objects:                     # :2177-2182
            if obj.type in (PlotObject.XY_DATA, PlotObject.ARROWS) \
                    and not obj.has_flag(PlotObject.HIDDEN):
                self._get_min_and_max_of(all_min_max, self.enlarge_range, obj,
                                         axis_range_flags)
                if not all_objects:
                    break
        if (axis_range_flags & X_RANGE) != 0:                 # :2183-2189
            x_cats = self.labels_in_braces("x")
            if x_cats is not None:
                all_min_max[0] = min(all_min_max[0], -0.5)
                all_min_max[1] = min(all_min_max[1], len(x_cats) + 0.5)
        if (axis_range_flags & Y_RANGE) != 0:                 # :2190-2196
            y_cats = self.labels_in_braces("y")
            if y_cats is not None:
                all_min_max[2] = min(all_min_max[2], -0.5)
                all_min_max[3] = min(all_min_max[3], len(y_cats) + 0.5)
        if all_min_max[0] == big and all_min_max[1] == -big:  # :2197-2200
            all_min_max[0] = self.default_min_max[0]
            all_min_max[1] = self.default_min_max[1]
        if all_min_max[2] == big and all_min_max[3] == -big:  # :2201-2204
            all_min_max[2] = self.default_min_max[2]
            all_min_max[3] = self.default_min_max[3]
        return all_min_max

    def _get_min_and_max_of(self, all_min_max, enlarge_range, obj,
                            axis_range_flags) -> None:
        """`:2227-2263`, `XY_DATA` and `ARROWS` arms."""
        inverted_x = self.current_min_max[1] < self.current_min_max[0]
        inverted_y = self.current_min_max[3] < self.current_min_max[2]
        if obj.type == PlotObject.XY_DATA:
            if (axis_range_flags & X_RANGE) != 0:             # :2231-2241
                suggested = 0
                if obj.shape not in (LINE, FILLED) or obj.y_e_values is not None:
                    suggested = ALWAYS_ENLARGE
                self._min_max_axis(all_min_max, enlarge_range, suggested, 0, obj.x_values,
                                   obj.x_e_values, inverted_x)
                if obj.shape in (BAR, SEPARATED_BAR) and len(obj.x_values) > 1:
                    n = len(obj.x_values)
                    all_min_max[0] -= 0.5 * abs(float(obj.x_values[1]) - float(obj.x_values[0]))
                    all_min_max[1] += 0.5 * abs(float(obj.x_values[n - 1]) - float(obj.x_values[n - 2]))
            if (axis_range_flags & Y_RANGE) != 0:             # :2242-2252
                suggested = 0
                if obj.shape == DOT or obj.x_e_values is not None:
                    suggested = ALWAYS_ENLARGE
                elif obj.shape not in (LINE, FILLED):
                    suggested = USUALLY_ENLARGE
                self._min_max_axis(all_min_max, enlarge_range, suggested, 2, obj.y_values,
                                   obj.y_e_values, inverted_y)
                if (obj.shape in (BAR, SEPARATED_BAR)
                        and all_min_max[2] > 0
                        and all_min_max[3] / all_min_max[2] >= 2
                        and not self.log_y_axis):
                    all_min_max[2] = 0.0
        elif obj.type == PlotObject.ARROWS:                   # :2253-2262
            if (axis_range_flags & X_RANGE) != 0:
                self._min_max_axis(all_min_max, enlarge_range, ALWAYS_ENLARGE, 0,
                                   obj.x_values, None, inverted_x)
                self._min_max_axis(all_min_max, enlarge_range, ALWAYS_ENLARGE, 0,
                                   obj.x_e_values, None, inverted_x)
            if (axis_range_flags & Y_RANGE) != 0:
                self._min_max_axis(all_min_max, enlarge_range, ALWAYS_ENLARGE, 2,
                                   obj.y_values, None, inverted_y)
                self._min_max_axis(all_min_max, enlarge_range, ALWAYS_ENLARGE, 2,
                                   obj.y_e_values, None, inverted_y)

    @staticmethod
    def _min_max_axis(all_min_max, enlarge_range, suggested_enlarge, axis_index, data,
                      error_bars, inverted_axis) -> None:
        """`:2271-2315` — **the min and the max come with an instruction about the border.**

        `enlargeRange` is not a second range: it records, per limit, whether the frame
        should be pushed off the data so a marker is not hidden under the axis. For a plain
        line the suggestion is 0 and the *interior* test at `:2287` is what upgrades it —
        a point that is neither the first nor the last and sits at the extreme gets
        `USUALLY_ENLARGE`, so a profile whose maximum is in the middle gets 1.5 % of head
        room and one whose maximum is its last sample does not. That single branch is the
        difference between `command-effects.tsv:357`'s y range of 159.5..200.1 and a range
        ending at 199.5.
        """
        n_min_equal = n_max_equal = 0
        min_index = axis_index + 1 if inverted_axis else axis_index
        max_index = axis_index if inverted_axis else axis_index + 1
        for i in range(len(data)):
            v1 = float(data[i])
            v2 = float(data[i])
            if error_bars is not None and i < len(error_bars):
                v1 -= float(error_bars[i])
                v2 += float(error_bars[i])
            if v1 < all_min_max[min_index] and not math.isinf(v1):     # :2283-2288
                all_min_max[min_index] = v1
                n_min_equal = 1
                enlarge_range[min_index] = suggested_enlarge
                if suggested_enlarge == 0 and ((0 < i < len(data) - 1) or v2 != v1):
                    enlarge_range[min_index] = USUALLY_ENLARGE
            elif v1 == all_min_max[min_index]:                # :2289-2290
                n_min_equal += 1
            if v2 > all_min_max[max_index] and not math.isinf(v1):     # :2291-2296
                all_min_max[max_index] = v2
                n_max_equal = 1
                enlarge_range[max_index] = suggested_enlarge
                if suggested_enlarge == 0 and ((0 < i < len(data) - 1) or v2 != v1):
                    enlarge_range[max_index] = USUALLY_ENLARGE
            elif v2 == all_min_max[max_index]:                # :2297-2298
                n_max_equal += 1
        if enlarge_range[min_index] == 0 and n_min_equal > 2 \
                and n_min_equal * 10 > len(data):             # :2301-2302
            enlarge_range[min_index] = USUALLY_ENLARGE
        if enlarge_range[max_index] == 0 and n_max_equal > 2 \
                and n_max_equal * 10 > len(data):             # :2303-2304
            enlarge_range[max_index] = USUALLY_ENLARGE
        if n_min_equal == len(data):                          # :2306-2307
            enlarge_range[min_index] = ALWAYS_ENLARGE
        if n_max_equal == len(data):                          # :2308-2309
            enlarge_range[max_index] = ALWAYS_ENLARGE
        if n_min_equal > 0 and enlarge_range[min_index] < suggested_enlarge:   # :2311-2312
            enlarge_range[min_index] = suggested_enlarge
        if n_max_equal > 0 and enlarge_range[max_index] < suggested_enlarge:   # :2313-2314
            enlarge_range[max_index] = suggested_enlarge

    def _enlarge_range(self, min_max) -> None:
        """`:2326-2350` — 1.5 % of the range, and `USUALLY` will not cross zero.

        `(tmpMin*minMax[a] <= 0) ? 0 : tmpMin` is the no-crossing test written as a sign
        product, so a limit that would change sign snaps to zero instead — which is what
        keeps a bar chart's baseline at 0 and a count axis off negative numbers.
        """
        if self.enlarge_range is None:
            return
        for a in range(0, min(len(min_max), len(self.enlarge_range)), 2):
            log_axis = self.log_x_axis if a == 0 else self.log_y_axis
            if log_axis:                                      # :2330-2333
                min_max[a] = _java_log10(min_max[a])
                min_max[a + 1] = _java_log10(min_max[a + 1])
            rng = min_max[a + 1] - min_max[a]
            tmp_min = min_max[a] - 0.015 * rng
            if self.enlarge_range[a] == USUALLY_ENLARGE and not log_axis:  # :2336-2337
                min_max[a] = 0 if tmp_min * min_max[a] <= 0 else tmp_min
            elif self.enlarge_range[a] == ALWAYS_ENLARGE:     # :2338-2339
                min_max[a] = tmp_min
            tmp_max = min_max[a + 1] + 0.015 * rng
            if self.enlarge_range[a + 1] == USUALLY_ENLARGE and not log_axis:  # :2341-2342
                min_max[a + 1] = 0 if tmp_max * min_max[a + 1] <= 0 else tmp_max
            elif self.enlarge_range[a + 1] == ALWAYS_ENLARGE:  # :2343-2344
                min_max[a + 1] = tmp_max
            if log_axis:                                      # :2345-2348
                min_max[a] = math.pow(10, min_max[a])
                min_max[a + 1] = math.pow(10, min_max[a + 1])

    def make_range_get_steps(self) -> list:
        """`:2043-2139` — **and its last statement draws the axes.**

        The name says it computes two numbers; `:2137` is `drawAxesTicksGridNumbers(steps)`,
        so every caller of this also draws. `draw_contents` is the only one here and ij1's
        only one outside `redrawGrid`, which is why the axes are not a separate step.
        """
        self.steps = [0.0, 0.0]
        self.log_x_axis = self.has_flag(X_LOG_NUMBERS)        # :2045
        self.log_y_axis = self.has_flag(Y_LOG_NUMBERS)        # :2046
        for i in range(0, len(self.current_min_max), 2):      # :2048
            log_axis = self.has_flag(X_LOG_NUMBERS if i == 0 else Y_LOG_NUMBERS)
            rng = self.current_min_max[i + 1] - self.current_min_max[i]      # :2051
            mid = 0.5 * (self.current_min_max[i + 1] + self.current_min_max[i])
            relative_range = abs(rng / mid) if mid != 0 else float("inf")
            if rng != 0 and relative_range < 1e-4:            # :2054-2057
                self.current_min_max[i + 1] = mid + 0.5 * rng * 1e-4 / relative_range
                self.current_min_max[i] = mid - 0.5 * rng * 1e-4 / relative_range
            if log_axis:                                      # :2059-2069
                range_ratio = _java_div(self.current_min_max[i + 1], self.current_min_max[i])
                if (not (range_ratio > MIN_LOG_RATIO or _java_div(1.0, range_ratio) > MIN_LOG_RATIO)
                        or not (self.current_min_max[i] > 10.0 * _FLOAT_MIN_VALUE)
                        or not (self.current_min_max[i + 1] > 10.0 * _FLOAT_MIN_VALUE)):
                    log_axis = False
            if log_axis:
                self.current_min_max[i] = _java_log10(self.current_min_max[i])
                self.current_min_max[i + 1] = _java_log10(self.current_min_max[i + 1])
            if (i == 0 and not self._simple_x_axis()) \
                    or (i == 2 and not self._simple_y_axis()):            # :2071
                min_gridspacing = MIN_X_GRIDSPACING if i == 0 else MIN_Y_GRIDSPACING
                frame_size = self.frame_width if i == 0 else self.frame_height
                step = _get_number_from_list(
                    self.pp.frame.options, "xinterval=" if i == 0 else "yinterval=")
                if not math.isnan(step):                      # :2075-2080
                    n_steps = _java_cast_int(
                        _jfloor(_java_div(self.current_min_max[i + 1], step) + 1e-10)
                        - _jceil(_java_div(self.current_min_max[i], step) - 1e-10))
                    if n_steps < 1:
                        step = float("nan")
                    frame_font = self.pp.frame.get_font()
                    font_sz = float(frame_font[2]) if frame_font is not None else float(self.dsize)
                    if ((i == 0 and n_steps * self.sc(min_gridspacing) * 0.5 > frame_size)
                            or (i != 0 and n_steps * self.sc(font_sz) > frame_size)):
                        step = float("nan")
                if math.isnan(step):                          # :2081-2085
                    step = abs((self.current_min_max[i + 1] - self.current_min_max[i])
                               * max(1.0 / self.max_intervals,
                                     np.float32(self.sc(min_gridspacing)) / frame_size
                                     + (0.02 if self.max_intervals > 12 else 0.06)))
                    step = nice_number(step)
                if log_axis and step < 1.0:                   # :2086-2087
                    step = 1.0
                self.steps[i // 2] = step                     # :2088
                if self.has_flag(X_FORCE2GRID if i == 0 else Y_FORCE2GRID) \
                        and not self.ignore_force2_grid:      # :2090
                    i1 = _java_cast_int(_jfloor(_java_div(min(
                        self.current_min_max[i],
                        self.current_min_max[i + 1]), step) + 1e-10))
                    i2 = _java_cast_int(_jceil(_java_div(max(
                        self.current_min_max[i],
                        self.current_min_max[i + 1]), step) - 1e-10))
                    if self.current_min_max[i + 1] > self.current_min_max[i]:
                        self.current_min_max[i] = i1 * step
                        self.current_min_max[i + 1] = i2 * step
                    else:
                        self.current_min_max[i] = i2 * step
                        self.current_min_max[i + 1] = i1 * step
            if i == 0:                                        # :2109-2112
                self.x_min = self.current_min_max[i]
                self.x_max = self.current_min_max[i + 1]
                self.log_x_axis = log_axis
            else:                                             # :2113-2117
                self.y_min = self.current_min_max[i]
                self.y_max = self.current_min_max[i + 1]
                self.log_y_axis = log_axis
            if log_axis:                                      # :2118-2121
                self.current_min_max[i] = math.pow(10, self.current_min_max[i])
                self.current_min_max[i + 1] = math.pow(10, self.current_min_max[i + 1])
        self.ignore_force2_grid = False                       # :2124
        self.x_base_pxl = self.left_margin                    # :2127
        self.y_base_pxl = self.top_margin + self.frame_height  # :2128
        # **`340/0.0` is `Infinity` in Java and a `ZeroDivisionError` here**, and the very
        # next line is written for that case: `!(xMax-xMin != 0.0)` is true for a zero range
        # *and* for a NaN one, so ij1 computes the infinity first and then shifts the origin
        # by ten pixels so the flat curve is visible inside the frame. `_java_div` keeps the
        # order, because a guard that returned before the division would also skip the shift.
        self.x_scale = _java_div(self.frame_width, self.x_max - self.x_min)   # :2129
        if not (self.x_max - self.x_min != 0.0):              # :2130-2131
            self.x_base_pxl += self.sc(10)
        self.y_scale = _java_div(self.frame_height, self.y_max - self.y_min)  # :2132
        if not (self.y_max - self.y_min != 0.0):              # :2133-2134
            self.y_base_pxl -= self.sc(10)
        self.draw_axes_ticks_grid_numbers(self.steps)         # :2137
        return self.steps

    def redraw_grid(self) -> None:                            # :2141-2147
        if self.ip is not None:
            self.draw_axes_ticks_grid_numbers(self.steps)

    # -- scaling -----------------------------------------------------------
    def scale_x_to_pxl(self, x: float) -> float:              # :1815-1824
        if self.x_min == self.x_max:
            if x == self.x_min:
                return float(self.x_base_pxl)
            return float("inf") if x > self.x_min else float("-inf")
        if self.log_x_axis:
            return self.x_base_pxl + (_java_log10(x) - self.x_min) * self.x_scale
        return self.x_base_pxl + (x - self.x_min) * self.x_scale

    def scale_y_to_pxl(self, y: float) -> float:              # :1828-1837
        if self.y_min == self.y_max:
            # `:1830` tests `y == xMin` where every other line in the pair tests `yMin`.
            # Transcribed as written.
            if y == self.x_min:
                return float(self.y_base_pxl)
            return float("inf") if y > self.y_min else float("-inf")
        if self.log_y_axis:
            return self.y_base_pxl - (_java_log10(y) - self.y_min) * self.y_scale
        return self.y_base_pxl - (y - self.y_min) * self.y_scale

    def scale_x_with_overflow(self, x: float) -> int:         # :1868-1873
        if not self.log_x_axis or x > 0:
            return self.scale_x(x)
        return -1000000 if self.x_scale > 0 else 1000000

    def scale_y_with_overflow(self, y: float) -> int:         # :1877-1882
        if not self.log_y_axis or y > 0:
            return self.scale_y(y)
        return 1000000 if self.y_scale > 0 else -1000000

    @staticmethod
    def _pxl_to_int(v: float) -> int:
        """`:1857-1864` — `Math.round` inside a window, saturating outside it.

        The limits are `±Integer.MAX_VALUE/2` so that the *difference* of two converted
        points still fits an int, which is `moveTo`'s requirement and not this method's.
        """
        max_int = 2147483647
        if math.isnan(v):
            return -max_int
        if -max_int / 2 < v < max_int / 2:
            return _java_round(v)
        return max_int // 2 if v > 0 else -(max_int // 2)

    def scale_x(self, x: float) -> int:                       # :1840-1843
        return self._pxl_to_int(self.scale_x_to_pxl(x))

    def scale_y(self, y: float) -> int:                       # :1846-1849
        return self._pxl_to_int(self.scale_y_to_pxl(y))

    # -- the canvas --------------------------------------------------------
    def is_colored(self) -> bool:
        """`:1898-1912` — **any colour whose channels are not all equal**, over every
        object including the frame and the labels.

        So a plot is grayscale by default and becomes 24-bit the moment a caller sets a
        real colour anywhere, which is `Plot Z-axis Profile`'s `img.bd=24` and this row's
        `img.bd=8` out of one predicate.
        """
        def colored(c):
            return c is not None and not (c[0] == c[1] == c[2])
        for obj in self.all_plot_objects:                     # :1899-1901
            if colored(obj.color) or colored(obj.color2):
                return True
        for obj in (self.pp.frame, self.pp.x_label, self.pp.x_label,
                    self.pp.legend):                          # :4142, and the typo is ij1's
            if obj is not None and (colored(obj.color) or colored(obj.color2)):
                return True
        return False

    def make_margin_values(self) -> None:
        """`:2020-2040` — **the margins follow the number font's size, and 14 px is why a
        default plot is 696x405.**

        `marginScale = 0.1 + 0.9*size/12`, clamped to 0.7..2, is 1.15 at the default 14, so
        the four constants become 75, 21, 17 and 48 and a 600x340 frame becomes a 696x405
        image. One size down and the image is 689x398: the committed cell's dimensions pin
        `PlotWindow.fontsize` as tightly as its digest pins the pixels.
        """
        font = self._non_null_font(self.pp.frame.get_font(), self.current_font)
        margin_scale = 0.1 + 0.9 * float(font[2]) / 12.0      # :2022
        margin_scale = max(0.7, min(2.0, margin_scale))       # :2023-2024
        add_h_space = _java_cast_int(
            _get_number_from_list(self.pp.frame.options, "addhspace="))
        add_v_space = _java_cast_int(
            _get_number_from_list(self.pp.frame.options, "addvspace="))
        self.left_margin = self.sc(LEFT_MARGIN * margin_scale + add_h_space)      # :2027
        self.right_margin = self.sc(RIGHT_MARGIN * margin_scale + add_h_space)    # :2028
        self.top_margin = self.sc(TOP_MARGIN * margin_scale + add_v_space)        # :2029
        self.bottom_margin = self.sc(BOTTOM_MARGIN * margin_scale + 2 + add_v_space)  # :2030
        x_label_font = self.pp.x_label.get_font() if self.pp.x_label else None
        if x_label_font is not None:                          # :2031-2039
            extra_height = 1.5 * (float(x_label_font[2]) - float(font[2]))
            if extra_height > 0:
                self.bottom_margin += self.sc(extra_height)
                self.left_margin += self.sc(extra_height)

    def _non_null_font(self, font1, font2):                   # :2353-2361
        if font1 is not None:
            return font1
        if font2 is not None:
            return font2
        return self.default_font

    def get_blank_processor(self) -> Plane:
        """`:1979-2017` — the canvas, cleared, with the frame rectangle set.

        `invertedLut` is `Prefs.useInvertingLut && !isBatchMode() && IJ.getInstance()!=null`
        (`:1994`). The third conjunct is the one that matters here: a plot drawn with no
        ImageJ instance is never inverted whatever the preference says, so the flag is false
        for every plot this port draws and the inverted arm is named rather than branched on
        a preference that cannot reach it.
        """
        self.make_margin_values()                             # :1980
        if self.pp.width <= 0 or self.pp.height <= 0:         # :1982-1985
            self.pp.width = (self.sc(self.preferred_plot_width)
                             + self.left_margin + self.right_margin)
            self.pp.height = (self.sc(self.preferred_plot_height)
                              + self.top_margin + self.bottom_margin)
        self.frame_width = self.pp.width - (self.left_margin + self.right_margin)  # :1986
        self.frame_height = self.pp.height - (self.top_margin + self.bottom_margin)  # :1987
        colored = self.is_colored()                           # :1988
        if (self.ip is None or self.pp.width != self.ip.width
                or self.pp.height != self.ip.height
                or colored != (self.ip.image_type == COLOR_RGB)):          # :1989
            if colored:                                       # :1990-1991
                self.ip = Plane(np.zeros((self.pp.height, self.pp.width), np.uint32),
                                COLOR_RGB)
            else:                                             # :1993-1995
                self.ip = Plane(np.zeros((self.pp.height, self.pp.width), np.uint8),
                                GRAY8)
            if self.imp is not None and self.stack is None:   # :1997-1998
                # `set_processor(title, arr, type)` here against ij1's
                # `setProcessor(ImageProcessor)`; `None` is `:774`'s *keep the title*.
                self.imp.set_processor(None, self.ip.pixels, self.ip.image_type)
        if self.ip.image_type == COLOR_RGB:                   # :2000-2001
            # ~~`0xFF000000 | 0xFFFFFF`~~ — **the literal, with no alpha byte**, and the
            # correction is [#587](https://github.com/aseeber/PyFiji/issues/587)'s. ij1
            # writes `Arrays.fill((int[])(ip.getPixels()), 0xffffff)` straight into the
            # array: it does **not** go through `setColor(Color.white)`, which would be
            # `Color.white.getRGB()` and carry `0xff` in the top byte the way every
            # *drawn* pixel below does. So a plot's background is transparent white and its
            # frame is opaque black, in the same array, and `command-effects.tsv:189`'s
            # `img.px` is a digest of all four bytes.
            #
            # Unobservable until this landing: `isColored()` is false for every plot
            # `Analyze ▸ Plot Profile` and `Plot XY Profile` draw, so the RGB arm had never
            # written a pixel any committed cell could read.
            fill = np.uint32(0xFFFFFF)
        else:                                                 # :2002-2003
            fill = np.uint8(0x00 if self.inverted_lut else 0xFF)
        self.ip = self.ip.like(np.full_like(self.ip.pixels, fill))
        # `:2005-2007` set the font, the line width and the antialiasing flag on the
        # processor; a `Plane` carries none of the three and every drawing call below takes
        # them as arguments instead (ADR 0007).
        self.frame = (self.left_margin, self.top_margin,
                      self.frame_width + 1, self.frame_height + 1)         # :2008
        if self.pp.frame.color2 is not None:                  # :2009-2014
            self.ip = image_processor.fill(
                self.ip, image_processor.set_roi(self.ip, self.frame),
                image_processor.color_value(self.ip, self.pp.frame.color2))
        return self.ip

    # -- drawing -----------------------------------------------------------
    def draw(self) -> None:
        """`:1694-1701` — once, and `plot_drawn` is the latch."""
        if self.plot_drawn:
            return
        self.get_initial_min_and_max()                        # :1697
        self.pp.frame.set_font(self._non_null_font(self.pp.frame.get_font(),
                                                   self.current_font))      # :1698
        self.get_blank_processor()                            # :1699
        self.draw_contents()                                  # :1700

    def update(self) -> None:                                 # :1728-1730
        """`Plot.update()`, `Plot.java:1728-1730` — redraw if drawn and not frozen."""
        self.update_image()                                   # :1729

    def update_image(self) -> None:
        """`:1734-1743` — a redraw, which is the *same* two calls `draw` makes.

        The only difference between the two is `plot_drawn`: `draw_contents:1957`'s
        frame-line-width block is skipped the second time round, and it is idempotent, so a
        plot drawn twice is a plot drawn once. Measured under `jjs` —
        `Plot.getImagePlus()` calls this on an already-drawn plot and the digest does not
        move.
        """
        if not self.plot_drawn or self.pp.is_frozen:          # :1735
            return
        self.get_blank_processor()                            # :1736
        self.draw_contents()                                  # :1737
        if self.imp is None or self.stack is not None:        # :1738
            return
        self.adjust_calibration(self.imp.calibration)         # :1739
        if self.ip is not self.imp.processor():               # :1741-1742
            self.imp.set_processor(None, self.ip.pixels, self.ip.image_type)

    def draw_contents(self) -> None:
        """`:1915-1975` — objects in the order they were added, the constructor's last, then
        the frame.

        **The constructor's curve is drawn after everything else** (`:1943-1951`), which is
        what keeps a line on top of a legend box or a bar chart added later. A profile plot
        has only that object, so the loop above it runs zero times and the order is
        invisible here — stated rather than dropped, because the loop is what decides which
        colour and line width the frame inherits at `:1957-1961`.
        """
        self.make_range_get_steps()                           # :1916
        line_width = 1.0                                      # :1919
        color = BLACK                                         # :1920
        font = self.default_font                              # :1921
        for obj in self.all_plot_objects:                     # :1924-1941
            if obj.has_flag(PlotObject.CONSTRUCTOR_DATA):
                continue
            if obj.line_width > 0:
                line_width = obj.line_width
            else:
                obj.line_width = line_width
            if obj.color is not None:
                color = obj.color
            else:
                obj.color = color
            if obj.get_font() is not None:
                font = obj.get_font()
            else:
                obj.set_font(font)
            self.draw_plot_object(obj)
        if self.all_plot_objects \
                and self.all_plot_objects[0].has_flag(PlotObject.CONSTRUCTOR_DATA):
            main = self.all_plot_objects[0]                   # :1944-1951
            if main.line_width == 0:
                main.line_width = 1.0 if self.current_line_width == 0 \
                    else self.current_line_width
            line_width = main.line_width
            if main.color is None:
                main.color = BLACK if self.current_color is None else self.current_color
            self.draw_plot_object(main)
        elif self.current_line_width > 0:                     # :1952-1954
            line_width = self.current_line_width
        if not self.plot_drawn \
                and self.pp.frame.line_width == DEFAULT_FRAME_LINE_WIDTH:   # :1957-1961
            self.pp.frame.line_width = line_width
            if self.pp.frame.line_width == 0:
                self.pp.frame.line_width = 1
            if self.pp.frame.line_width > 3:
                self.pp.frame.line_width = 3
        width = self.sc(self.pp.frame.line_width)             # :1962
        value = image_processor.color_value(self.ip, self.pp.frame.color)    # :1963
        x2 = self.frame[0] + self.frame[2] - 1                # :1964
        y2 = self.frame[1] + self.frame[3] - 1                # :1965
        # `:1966-1970`'s own comment: *"Can't use ip.drawRect because it is inconsistent for
        # different lineWidths"*, so the frame is a five-point polyline and `draw_rect` is
        # the function **not** to reach for here.
        self.ip = image_processor.draw_polyline(
            self.ip,
            [self.frame[0], x2, x2, self.frame[0], self.frame[0]],
            [self.frame[1], self.frame[1], y2, y2, self.frame[1]],
            value, width)
        if self.pp.legend is not None:                        # :1971-1972
            self.draw_plot_object(self.pp.legend)
        self.plot_drawn = True                                # :1974

    def draw_plot_object(self, obj) -> None:
        """`:3021-3246` — `XY_DATA`, `LINE`, `NORMALIZED_LINE`, `DOTTED_LINE`, `LABEL` and
        `NORMALIZED_LABEL`.

        `ip.setClipRect(frame)` at `:3029` and `setClipRect(null)` at `:3076` bracket the
        whole arm, so a point outside the current range is clipped away rather than drawn
        over the axis numbers. `image_processor.draw_line`'s `clip` argument is that
        rectangle, and `draw_dot`'s / `draw_oval`'s is the same one.

        **The fill, the curve and the outlines are three passes in one order**, `:3047`,
        `:3058` and `:3064`, and the order is why a filled marker does not cover its own
        connecting line: the discs go down first, the polyline over them, the outlines last.
        Each pass re-reads the colour, so `CONNECTED_CIRCLES` draws its fill and its line in
        `color2` and its outlines in `color` — one object, two colours, three passes.
        """
        if obj.has_flag(PlotObject.HIDDEN):                   # :3023
            return
        if obj.type == PlotObject.LINE_OBJ:                   # :3206-3211
            # `:3207` — and it is the **x** that is tested, not both ends. A line with a
            # NaN start is not drawn and still counts as a PlotObject, which is the whole
            # of what `ZAxisProfiler:135-136` is for.
            if math.isnan(obj.x) or math.isnan(obj.y):        # :3207
                return
            value = image_processor.color_value(self.ip, obj.color)
            self.ip = image_processor.draw_line(              # :3209
                self.ip, self.scale_x(obj.x), self.scale_y(obj.y),
                self.scale_x(obj.x_end), self.scale_y(obj.y_end),
                value, self.sc(obj.line_width), self.frame)
            return
        if obj.type == PlotObject.NORMALIZED_LINE:            # :3212-3220
            value = image_processor.color_value(self.ip, obj.color)
            ix1 = self.left_margin + _java_int(obj.x * self.frame_width)
            iy1 = self.top_margin + _java_int(obj.y * self.frame_height)
            ix2 = self.left_margin + _java_int(obj.x_end * self.frame_width)
            iy2 = self.top_margin + _java_int(obj.y_end * self.frame_height)
            self.ip = image_processor.draw_line(
                self.ip, ix1, iy1, ix2, iy2, value, self.sc(obj.line_width), self.frame)
            return
        if obj.type == PlotObject.DOTTED_LINE:                # :3221-3232
            value = image_processor.color_value(self.ip, obj.color)
            width = self.sc(obj.line_width)
            ix1 = self.scale_x(obj.x)
            iy1 = self.scale_y(obj.y)
            ix2 = self.scale_x(obj.x_end)
            iy2 = self.scale_y(obj.y_end)
            # `:3227` passes `(ix1, ix2, iy1, iy2)` to `calculateDistance(x1, y1, x2, y2)`.
            length = calculate_distance(ix1, ix2, iy1, iy2) + 0.1
            n = _java_cast_int(_java_div(length, obj.step))
            for i in range(n + 1):
                dx = int(_java_round_nan(_java_div((ix2 - ix1) * i, n)))
                dy = int(_java_round_nan(_java_div((iy2 - iy1) * i, n)))
                self.ip = image_processor.draw_dot(
                    self.ip, ix1 + dx, iy1 + dy, value, width, self.frame)
            return
        if obj.type in (PlotObject.LABEL, PlotObject.NORMALIZED_LABEL):  # :3233-3241
            font = (self.sc_font(obj.get_font()) if obj.get_font() is not None
                    else self.sc_font(self.pp.frame.get_font() or self.current_font))
            family, style, size = font
            if obj.type == PlotObject.LABEL:                  # :3238-3239
                xt = self.scale_x(obj.x)
                yt = self.scale_y(obj.y)
            else:
                xt = self.left_margin + _java_int(obj.x * self.frame_width)
                yt = self.top_margin + _java_int(obj.y * self.frame_height)
            self.ip, _cy = image_processor.draw_string(       # :3240
                self.ip, obj.label or "", xt, yt, int(size), style, True,
                obj.color, obj.justification, family)
            return
        if obj.type == PlotObject.LEGEND:                     # :3242-3244
            self.draw_legend(obj)
            return
        if obj.type == PlotObject.ARROWS:                     # :3078-3098
            value = image_processor.color_value(self.ip, obj.color)
            width = self.sc(obj.line_width)
            n_arr = min(len(obj.x_values), len(obj.y_values),
                        len(obj.x_e_values), len(obj.y_e_values))
            for i in range(n_arr):
                xt1 = self.scale_x(float(obj.x_values[i]))
                yt1 = self.scale_y(float(obj.y_values[i]))
                xt2 = self.scale_x(float(obj.x_e_values[i]))
                yt2 = self.scale_y(float(obj.y_e_values[i]))
                dist = calculate_distance(xt1, yt1, xt2, yt2)
                if xt1 == xt2 and yt1 == yt2:
                    self.ip = image_processor.draw_dot(
                        self.ip, xt1, yt1, value, width, self.frame)
                elif dist < self.sc(1.5 * MIN_ARROWHEAD_LENGTH):
                    self.ip = image_processor.draw_line(
                        self.ip, xt1, yt1, xt2, yt2, value, width, self.frame)
                else:
                    head = _java_int(dist * RELATIVE_ARROWHEAD_SIZE + 0.5)
                    head = min(head, self.sc(MAX_ARROWHEAD_LENGTH))
                    head = max(head, self.sc(MIN_ARROWHEAD_LENGTH))
                    self.draw_arrow(xt1, yt1, xt2, yt2, head, value, width)
            return
        if obj.type == PlotObject.SHAPES:                     # :3100-3205
            sh_type = (obj.shape_type or "").lower()
            value = image_processor.color_value(self.ip, obj.color)
            width = self.sc(obj.line_width)
            if "rectangles" in sh_type:
                for corners in (obj.shape_data or []):
                    x1 = self.scale_x(float(corners[0]))
                    y1 = self.scale_y(float(corners[1]))
                    x2 = self.scale_x(float(corners[2]))
                    y2 = self.scale_y(float(corners[3]))
                    left, right = min(x1, x2), max(x1, x2)
                    top, bottom = min(y1, y2), max(y1, y2)
                    c_box = _rect_intersection(self.frame, (left, top, right - left, bottom - top))
                    if obj.color2 is not None and c_box[2] > 0 and c_box[3] > 0:
                        self.ip = image_processor.fill_rect(
                            self.ip, c_box[0], c_box[1], c_box[2], c_box[3],
                            image_processor.color_value(self.ip, obj.color2))
                    self.ip = image_processor.draw_rect(
                        self.ip, c_box[0], c_box[1], c_box[2], c_box[3], value, width)
                return
            if sh_type == "redraw_grid":
                self.redraw_grid()
                return
            if "boxes" in sh_type:
                i_box_width = 20
                for part in sh_type.split():
                    if "=" in part:
                        k, v = part.split("=", 1)
                        if k == "width":
                            i_box_width = int(v)
                horizontal = "boxesx" in sh_type
                half_w = _java_round(self.sc(i_box_width // 2))
                for coords in (obj.shape_data or []):
                    if not horizontal:
                        x = self.scale_x(float(coords[0]))
                        y1 = self.scale_y(float(coords[1]))
                        y2 = self.scale_y(float(coords[2]))
                        y3 = self.scale_y(float(coords[3]))
                        y4 = self.scale_y(float(coords[4]))
                        y5 = self.scale_y(float(coords[5]))
                        c_box = _rect_intersection(
                            self.frame, (x - half_w, y4, half_w * 2, y2 - y4))
                        if y1 != y2 or y4 != y5:
                            self.ip = image_processor.draw_line(
                                self.ip, x, y1, x, y5, value, width, self.frame)
                        if obj.color2 is not None and c_box[2] > 0 and c_box[3] > 0:
                            self.ip = image_processor.fill_rect(
                                self.ip, c_box[0], c_box[1], c_box[2], c_box[3],
                                image_processor.color_value(self.ip, obj.color2))
                        self.ip = image_processor.draw_rect(
                            self.ip, c_box[0], c_box[1], c_box[2], c_box[3], value, width)
                        self.ip = image_processor.draw_line(
                            self.ip, x - half_w, y3, x + half_w - 1, y3, value, width,
                            self.frame)
                    else:
                        y = self.scale_y(float(coords[0]))
                        x1 = self.scale_x(float(coords[1]))
                        x2 = self.scale_x(float(coords[2]))
                        x3 = self.scale_x(float(coords[3]))
                        x4 = self.scale_x(float(coords[4]))
                        x5 = self.scale_x(float(coords[5]))
                        if x1 != x2 or x4 != x5:
                            self.ip = image_processor.draw_line(
                                self.ip, x1, y, x5, y, value, width, self.frame)
                        c_box = _rect_intersection(
                            self.frame, (x2, y - half_w, x4 - x2, half_w * 2))
                        if obj.color2 is not None and c_box[2] > 0 and c_box[3] > 0:
                            self.ip = image_processor.fill_rect(
                                self.ip, c_box[0], c_box[1], c_box[2], c_box[3],
                                image_processor.color_value(self.ip, obj.color2))
                        self.ip = image_processor.draw_rect(
                            self.ip, c_box[0], c_box[1], c_box[2], c_box[3], value, width)
                        self.ip = image_processor.draw_line(
                            self.ip, x3, y - half_w, x3, y + half_w - 1, value, width,
                            self.frame)
                return
            return
        if obj.type != PlotObject.XY_DATA:
            return
        value = image_processor.color_value(self.ip, obj.color)             # :3024
        width = self.sc(obj.line_width)                       # :3025
        n_points = min(len(obj.x_values), len(obj.y_values))  # :3030
        if obj.shape in (BAR, SEPARATED_BAR):                 # :3032-3033
            self.draw_bar_chart(obj)
        if obj.shape == FILLED:                               # :3035-3038
            fill_val = image_processor.color_value(
                self.ip, obj.color2 if obj.color2 is not None else obj.color)
            self.draw_float_polyline_filled(obj.x_values, obj.y_values, n_points, fill_val)
        if obj.y_e_values is not None:                        # :3042-3043
            self.draw_vertical_error_bars(
                obj.x_values, obj.y_values, obj.y_e_values, value, width)
        if obj.x_e_values is not None:                        # :3044-3045
            self.draw_horizontal_error_bars(
                obj.x_values, obj.y_values, obj.x_e_values, value, width)
        if obj.has_filled_marker():                           # :3047-3057
            mark_size = obj.get_marker_size()                 # :3048
            fill = image_processor.color_value(self.ip, obj.color2)         # :3049
            for i in range(n_points):                         # :3051-3054
                if self._plottable(obj, i):
                    self.fill_shape(obj.shape, self.scale_x(float(obj.x_values[i])),
                                    self.scale_y(float(obj.y_values[i])), mark_size, fill)
        if obj.has_curve():                                   # :3058-3063
            # `:3059-3060` — the connecting line of a `CONNECTED_CIRCLES` object is drawn in
            # `color2`, **falling back to black and not to `color`**. So a style string that
            # names no second colour draws black lines between markers of whatever colour
            # the first item set.
            curve = value
            if obj.shape == CONNECTED_CIRCLES:                # :3059-3060
                curve = image_processor.color_value(
                    self.ip, BLACK if obj.color2 is None else obj.color2)
            self.draw_float_polyline(obj.x_values, obj.y_values, n_points, curve, width)
        if obj.has_marker():                                  # :3064-3075
            mark_size = obj.get_marker_size()                 # :3065
            # `:3068` is `Math.min(xValues.length, yValues.length)` **recomputed**, which is
            # `nPoints` again; transcribed as the same expression rather than reused,
            # because the two would part company if anything between them replaced an array.
            for i in range(min(len(obj.x_values), len(obj.y_values))):      # :3068-3072
                if self._plottable(obj, i):
                    self.draw_shape(obj, self.scale_x(float(obj.x_values[i])),
                                    self.scale_y(float(obj.y_values[i])),
                                    obj.shape, mark_size, i, value, width)

    def _plottable(self, obj, i: int) -> bool:
        """`:3052-3053` and `:3068-3069` — finite coordinates, positive on log axes."""
        x = float(obj.x_values[i])
        y = float(obj.y_values[i])
        if self.log_x_axis and not x > 0:
            return False
        if self.log_y_axis and not y > 0:
            return False
        return not (math.isnan(x) or math.isnan(y))

    def draw_shape(self, obj, x: int, y: int, shape: int, size: int, point_index: int,
                   value, line_width: int) -> None:
        """`:3301-3390` — the marker outline (`X`, `BOX`, `TRIANGLE`, `CROSS`, `DIAMOND`,
        `DOT`, and `CIRCLE`/`CONNECTED_CIRCLES` at both small and `drawOval` sizes).

        ij1 reads the pen width off the processor and clamps it to 3 for the duration
        (`:3311-3314`), then restores it (`:3389`); `value` and `line_width` are those two
        pieces of processor state passed in, because this port has no processor to read them
        off (ADR 0007).
        """
        if shape == DIAMOND:                                  # :3305-3306
            size = _java_int(size * 1.21)
        xbase = x - self.sc(size // 2)                        # :3307
        ybase = y - self.sc(size // 2)                        # :3308
        xend = x + self.sc(size // 2)                         # :3309
        yend = y + self.sc(size // 2)                         # :3310
        if line_width > 3:                                    # :3311-3314
            line_width = 3
        if shape == CUSTOM:                                   # :3345-3376
            if obj.macro_code is None or self.frame is None:
                return
            if (x < self.frame[0] or y < self.frame[1]
                    or x >= self.frame[0] + self.frame[2]
                    or y >= self.frame[1] + self.frame[3]):
                return
            drawing_legend = point_index < 0
            x_val = 0.0 if drawing_legend else float(obj.x_values[point_index])
            y_val = 0.0 if drawing_legend else float(obj.y_values[point_index])
            code = (
                f"x={x};y={y};setColor('{_c2hex(obj.color)}');s={self.sc(1)};"
                f"i={0 if drawing_legend else point_index};"
                f"xval={x_val};yval={y_val};{obj.macro_code}"
            )
            if not drawing_legend or "d2s" not in code:
                from pyfiji.ij1 import macro_runner
                from pyfiji.ij1.window_manager import WindowManager

                imp = ImagePlus("", self.ip.pixels[None, None, None, :, :],
                                self.ip.image_type)
                WindowManager.set_temp_current_image(imp)
                try:
                    rtn = macro_runner.Macro_Runner().run_macro(code, "")
                finally:
                    WindowManager.set_temp_current_image(None)
                self.ip = imp.processor()
                if rtn == "[aborted]":
                    obj.macro_code = None
            return
        if shape == DOT:                                      # :3342-3344
            self.ip = image_processor.draw_dot(self.ip, x, y, value, line_width, self.frame)
            return
        s1 = self.sc(1)
        segments_by_shape = {
            X_MARKER: ((xbase, ybase, xend, yend),            # :3317-3320
                       (xend, ybase, xbase, yend)),
            BOX: ((xbase, ybase, xend, ybase),                # :3321-3326
                  (xend, ybase, xend, yend),
                  (xend, yend, xbase, yend),
                  (xbase, yend, xbase, ybase)),
            TRIANGLE: ((x, ybase - s1, xend + s1, yend),      # :3327-3331
                       (x, ybase - s1, xbase - s1, yend),
                       (xend + s1, yend, xbase - s1, yend)),
            CROSS: ((xbase, y, xend, y),                      # :3332-3335
                    (x, ybase, x, yend)),
            DIAMOND: ((xbase, y, x, ybase),                   # :3336-3341
                      (x, ybase, xend, y),
                      (xend, y, x, yend),
                      (x, yend, xbase, y)),
        }
        segments = segments_by_shape.get(shape)
        if segments is not None:
            for x1, y1, x2, y2 in segments:
                self.ip = image_processor.draw_line(
                    self.ip, x1, y1, x2, y2, value, line_width, self.frame)
            return
        # `default:` — CIRCLE, CONNECTED_CIRCLES: 5x5 approximation or drawOval (`:3377-3387`).
        if self.sc(size) < 5.01:                              # :3378-3383
            for x1, y1, x2, y2 in ((x - 1, y - 2, x + 1, y - 2),
                                   (x - 1, y + 2, x + 1, y + 2),
                                   (x + 2, y + 1, x + 2, y - 1),
                                   (x - 2, y + 1, x - 2, y - 1)):
                self.ip = image_processor.draw_line(self.ip, x1, y1, x2, y2, value,
                                                    line_width, self.frame)
        else:                                                 # :3383-3386
            r = self.sc(0.5 * size - 0.5)
            self.ip = image_processor.draw_oval(
                self.ip, x - r, y - r, 2 * r, 2 * r, value, line_width, clip=self.frame)

    def fill_shape(self, shape: int, x0: int, y0: int, size: int, value) -> None:
        """`:3394-3433` — fill `BOX`, `TRIANGLE`, `DIAMOND`, `CIRCLE` and `CONNECTED_CIRCLES`."""
        if shape == DIAMOND:                                  # :3395
            size = _java_int(size * 1.21)
        r = self.sc(size // 2) - 1                            # :3396
        if shape == BOX:                                      # :3398-3402
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    self.ip = image_processor.draw_dot(
                        self.ip, x0 + dx, y0 + dy, value, 1, self.frame)
        elif shape == TRIANGLE:                               # :3403-3413
            ybase = y0 - r - self.sc(1)
            yend = y0 + r
            half_width = float(self.sc(size // 2) + self.sc(1) - 1)
            hw_step = half_width / (yend - ybase + 1)
            for y in range(yend, ybase - 1, -1):
                dx = _java_round(half_width)
                for x in range(x0 - dx, x0 + dx + 1):
                    self.ip = image_processor.draw_dot(
                        self.ip, x, y, value, 1, self.frame)
                half_width -= hw_step
        elif shape == DIAMOND:                                # :3414-3424
            ybase = y0 - r - self.sc(1)
            yend = y0 + r
            half_width = float(self.sc(size // 2) + self.sc(1) - 1)
            hw_step = half_width / (yend - ybase + 1)
            for y in range(yend, ybase - 1, -1):
                dx = _java_round(half_width - (hw_step + 1) * abs(y - y0))
                for x in range(x0 - dx, x0 + dx + 1):
                    self.ip = image_processor.draw_dot(
                        self.ip, x, y, value, 1, self.frame)
        elif shape in (CIRCLE, CONNECTED_CIRCLES):            # :3425-3431
            rsquare = (r + 1) * (r + 1)
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    if dx * dx + dy * dy <= rsquare:
                        self.ip = image_processor.draw_dot(
                            self.ip, x0 + dx, y0 + dy, value, 1, self.frame)

    def draw_float_polyline(self, x, y, n, value, line_width) -> None:
        """`:3482-3505` — **a segment per pair, not one polyline**, and the NaN bookkeeping
        is three flags deep.

        Each segment is its own `drawLine`, so a line crossing the frame's edge is clipped
        per segment; and `isNaN0`/`isNaN1`/`isNaN2` carry two points of history so that a
        lone finite sample between two NaNs is drawn as a one-pixel dot (`:3500-3501`)
        rather than dropped. A profile has no NaNs and the dot arm is unreached; the flags
        are transcribed because dropping them would turn a three-state walk into a
        two-state one that agrees on this row's data and on nothing harder.
        """
        if x is None or len(x) == 0:                          # :3483
            return
        is_nan1 = True                                        # :3486
        x2 = self.scale_x(float(x[0]))                        # :3487
        y2 = self.scale_y(float(y[0]))
        is_nan2 = math.isnan(float(x[0])) or math.isnan(float(y[0]))        # :3489
        x1 = y1 = 0
        for i in range(1, n):                                 # :3490-3502
            x1, y1 = x2, y2
            is_nan0 = is_nan1
            is_nan1 = is_nan2
            x2 = self.scale_x(float(x[i]))
            y2 = self.scale_y(float(y[i]))
            is_nan2 = math.isnan(float(x[i])) or math.isnan(float(y[i]))
            if not is_nan1 and not is_nan2:
                self.ip = image_processor.draw_line(self.ip, x1, y1, x2, y2, value,
                                                    line_width, self.frame)
            elif is_nan0 and not is_nan1 and is_nan2:
                self.ip = image_processor.draw_line(self.ip, x1, y1, x1, y1, value,
                                                    line_width, self.frame)
        if is_nan1 and not is_nan2:                           # :3503-3504
            self.ip = image_processor.draw_line(self.ip, x2, y2, x2, y2, value,
                                                line_width, self.frame)

    # -- the axes ----------------------------------------------------------
    def _font_metrics(self, size):
        """`ip.getFontMetrics()` after `ip.setFont(scFont)` — `(ascent, descent, …, height)`
        for **Arial**, which is the module docstring's whole subject."""
        from pyfiji.ij1 import fonts
        return fonts.java_font_metrics(int(size), FAMILY)

    def _string_width(self, s, size) -> int:
        return image_processor.get_string_width(self.ip, s, int(size), STYLE, True)

    def _draw_string(self, s, x, y, size, justification=LEFT, color=BLACK) -> None:
        """`ip.drawString` after a `setJustification`, with the flag passed rather than asked.

        **`antialiased=True` at every size, including 9 and 12**, and it is `setFont`'s own
        asymmetry that makes that right: `ImageProcessor.java:1572-1573` sets the flag true
        for a size of 14 and up and **has no `else`**, so it can only ever turn antialiasing
        on. `get_blank_processor:2007`'s `setAntialiasedText(pp.antialiasedText)` has already
        turned it on — the canvas is a `ByteProcessor` whose range is 0..255, which is the one
        shape `:1592` accepts — so a 9 px plot is antialiased where a 9 px `StackLabeler` is
        not. `image_processor.antialiased_text`'s `size >= 14` models a caller that only set a
        font; this class is not one, which is why the flag is an argument here.
        """
        self.ip, _cy = image_processor.draw_string(
            self.ip, s, int(x), int(y), int(size), STYLE, True, color, justification,
            FAMILY)

    def draw_axes_ticks_grid_numbers(self, steps) -> None:
        """`:2499-2797` — grid lines, ticks, categories, numbers, exponents, and axis labels."""
        if self.ip is None:                                   # :2501-2502
            return
        x_cats = self.labels_in_braces("x")                   # :2503
        y_cats = self.labels_in_braces("y")                   # :2504
        multiply_symbol = self.get_multiply_symbol()          # :2505
        frame_font = self.pp.frame.get_font() or self.current_font or self.default_font
        sc_font = self.sc_font(frame_font)                    # :2506
        sc_font_size = sc_font[2]
        sc_font_small = (sc_font[0], sc_font[1], float(sc_font_size) * 9.0 / 12.0)  # :2508
        ascent, _descent, _leading, height = self._font_metrics(sc_font_size)  # :2510-2511
        font_ascent = ascent
        base_size = sc_font_size

        # ---  A l o n g   X   A x i s  ---  :2513-2617
        y_of_x_axis_numbers = (self.top_margin + self.frame_height + height * 5 // 4
                               + self.sc(2))                  # :2514
        if self.has_flag(X_NUMBERS | ((X_TICKS | X_MINOR_TICKS) if self.log_x_axis
                                      else X_LOG_TICKS) + X_GRID):  # :2515
            major_ticks = (self.has_flag(X_LOG_TICKS) if self.log_x_axis
                           else self.has_flag(X_TICKS))       # :2517
            minor_ticks = self.has_flag(X_MINOR_TICKS) and (x_cats is None)  # :2518-2519
            step = steps[0]                                   # :2520
            i1 = _java_cast_int(_jceil(
                _java_div(min(self.x_min, self.x_max), step) - 1e-10))        # :2521
            i2 = _java_cast_int(_jfloor(
                _java_div(max(self.x_min, self.x_max), step) + 1e-10))        # :2522
            suggested_digits = _java_cast_int(
                _get_number_from_list(self.pp.frame.options, "xdecimals="))   # :2523
            digits = get_digits(self.x_min, step, 7, suggested_digits,
                                n2=self.x_max)                # :2524
            y1 = self.top_margin                              # :2525
            y2 = self.top_margin + self.frame_height          # :2526
            if self.x_min == self.x_max:                      # :2527-2532
                if self.has_flag(X_NUMBERS):
                    s = _d2s(self.x_min, get_digits(
                        self.x_min, 0.001 * self.x_min, 5, suggested_digits))
                    self._draw_string(s, self.x_base_pxl - self._string_width(
                        s, base_size) // 2, y_of_x_axis_numbers, base_size)
            else:
                if self.has_flag(X_NUMBERS):                  # :2534-2542
                    w1 = self._string_width(
                        _d2s(self.current_min_max[0], -1 if self.log_x_axis else digits),
                        base_size)
                    w2 = self._string_width(
                        _d2s(self.current_min_max[1], -1 if self.log_x_axis else digits),
                        base_size)
                    if max(w1, w2) > abs(step * self.x_scale) - self.sc(8):
                        _refuse("smallfont")
                for i in range(0, (i2 - i1) + 1):             # :2544-2582
                    v = (i + i1) * step
                    x = _java_round((v - self.x_min) * self.x_scale) + self.left_margin
                    if x_cats is not None:                    # :2548-2562
                        index = _java_cast_int(v)
                        remainder = abs(v - _java_round(v))
                        if 0 <= index < len(x_cats) and remainder < 1e-9:
                            s = x_cats[index]
                            w = max((self._string_width(p, base_size)
                                     for p in s.split("\n")), default=0)
                            self._draw_string(s, x - w // 2, y_of_x_axis_numbers,
                                              base_size)
                        continue
                    if self.has_flag(X_GRID):                 # :2564-2568
                        self.ip = image_processor.draw_line(
                            self.ip, x, y1, x, y2,
                            image_processor.color_value(self.ip, GRID_COLOR))
                    if major_ticks:                           # :2569-2572
                        black = image_processor.color_value(self.ip, BLACK)
                        self.ip = image_processor.draw_line(
                            self.ip, x, y1, x, y1 + self.sc(self.tick_length), black)
                        self.ip = image_processor.draw_line(
                            self.ip, x, y2, x, y2 - self.sc(self.tick_length), black)
                    if self.has_flag(X_NUMBERS):              # :2573-2581
                        if self.log_x_axis or digits < 0:
                            self.draw_exp_string(
                                math.pow(10, v) if self.log_x_axis else v,
                                -1 if self.log_x_axis else -digits,
                                x, y_of_x_axis_numbers - font_ascent // 2,
                                CENTER, font_ascent, sc_font, sc_font_small,
                                multiply_symbol)
                        else:
                            s = _d2s(v, digits)
                            self._draw_string(s, x - self._string_width(s, base_size) // 2,
                                              y_of_x_axis_numbers, base_size)
                have_minor_log_numbers = (i2 - i1) < 2        # :2583
                if minor_ticks and (not self.log_x_axis or step > 1.1):  # :2584-2597
                    mstep = nice_number(step * 0.19)
                    minor_per_major = _java_div(step, mstep)
                    if abs(minor_per_major - _java_round_nan(minor_per_major)) > 1e-10:
                        mstep = step / 4
                    if self.log_x_axis and mstep < 1:
                        mstep = 1.0
                    j1 = _java_cast_int(_jceil(
                        _java_div(min(self.x_min, self.x_max), mstep) - 1e-10))
                    j2 = _java_cast_int(_jfloor(
                        _java_div(max(self.x_min, self.x_max), mstep) + 1e-10))
                    black = image_processor.color_value(self.ip, BLACK)
                    for i in range(j1, j2 + 1):
                        v = i * mstep
                        x = _java_round((v - self.x_min) * self.x_scale) + self.left_margin
                        self.ip = image_processor.draw_line(
                            self.ip, x, y1, x, y1 + self.sc(self.minor_tick_length), black)
                        self.ip = image_processor.draw_line(
                            self.ip, x, y2, x, y2 - self.sc(self.minor_tick_length), black)
                elif self.log_x_axis and major_ticks \
                        and abs(self.x_scale) > self.sc(MIN_X_GRIDSPACING):  # :2598-2615
                    char0_w = self._string_width("0", sc_font_size)
                    minor_limit = (_java_cast_int(
                        0.12 * abs(self.x_scale) / max(1, char0_w + self.sc(2)))
                        if have_minor_log_numbers else 0)
                    li1 = _java_cast_int(_jfloor(min(self.x_min, self.x_max) - 1e-10))
                    li2 = _java_cast_int(_jceil(max(self.x_min, self.x_max) + 1e-10))
                    black = image_processor.color_value(self.ip, BLACK)
                    for li in range(li1, li2 + 1):
                        for m in range(2, 10):
                            v = li + math.log10(m)
                            if min(self.x_min, self.x_max) < v < max(self.x_min, self.x_max):
                                x = _java_round((v - self.x_min) * self.x_scale) + self.left_margin
                                self.ip = image_processor.draw_line(
                                    self.ip, x, y1, x, y1 + self.sc(self.minor_tick_length), black)
                                self.ip = image_processor.draw_line(
                                    self.ip, x, y2, x, y2 - self.sc(self.minor_tick_length), black)
                                if m <= minor_limit:
                                    self.draw_exp_string(
                                        math.pow(10, v), 0, x,
                                        y_of_x_axis_numbers - font_ascent // 2,
                                        CENTER, font_ascent, sc_font, sc_font_small,
                                        multiply_symbol)

        # ---  A l o n g   Y   A x i s  ---  :2618-2744
        max_num_width = 0                                     # :2620
        x_number_right = (self.left_margin - self.sc(2)
                          - self._string_width("0", sc_font_size) // 2)      # :2621
        rect = image_processor.get_string_rect(self.ip, "0169", int(sc_font_size), STYLE,
                                               True, FAMILY)                 # :2622
        y_number_offset = -rect[1] - rect[3] // 2             # :2623
        if self.has_flag(Y_NUMBERS | ((Y_TICKS | Y_MINOR_TICKS) if self.log_y_axis
                                      else Y_LOG_TICKS) + Y_GRID):  # :2624
            major_ticks = (self.has_flag(Y_LOG_TICKS) if self.log_y_axis
                           else self.has_flag(Y_TICKS))       # :2627
            minor_ticks = (self.has_flag(Y_LOG_TICKS) if self.log_y_axis
                           else self.has_flag(Y_MINOR_TICKS))  # :2628
            minor_ticks = minor_ticks and (y_cats is None)    # :2629
            step = steps[1]                                   # :2630
            i1 = _java_cast_int(_jceil(
                _java_div(min(self.y_min, self.y_max), step) - 1e-10))        # :2631
            i2 = _java_cast_int(_jfloor(
                _java_div(max(self.y_min, self.y_max), step) + 1e-10))        # :2632
            suggested_digits = _java_cast_int(
                _get_number_from_list(self.pp.frame.options, "ydecimals="))   # :2633
            digits = get_digits(self.y_min, step, 5, suggested_digits,
                                n2=self.y_max)                # :2634
            x1 = self.left_margin                             # :2635
            x2 = self.left_margin + self.frame_width          # :2636
            if self.y_min == self.y_max:                      # :2637-2643
                if self.has_flag(Y_NUMBERS):
                    s = _d2s(self.y_min, get_digits(
                        self.y_min, 0.001 * self.y_min, 5, suggested_digits))
                    max_num_width = self._string_width(s, base_size)
                    self._draw_string(s, x_number_right,
                                      self.y_base_pxl + font_ascent // 2 + self.sc(1),
                                      base_size, RIGHT)
            else:
                digits_for_width = -1 if self.log_y_axis else digits          # :2645
                if digits_for_width < 0:                      # :2646-2649
                    digits_for_width -= 1
                    x_number_right += self.sc(1) + self._string_width("0", base_size) // 4
                str1 = _d2s(self.current_min_max[2], digits_for_width)       # :2650
                str2 = _d2s(self.current_min_max[3], digits_for_width)
                if digits_for_width < 0:
                    str1 = str1.replace("E", multiply_symbol, 1)
                    str2 = str2.replace("E", multiply_symbol, 1)
                w_max = max(self._string_width(str1, base_size),
                            self._string_width(str2, base_size))             # :2656-2658
                if self.has_flag(Y_NUMBERS):                  # :2659-2664
                    room = x_number_right - self.sc(4) - (
                        height if len(self.pp.y_label.label) > 0 else 0)
                    if w_max > room:
                        _refuse("smallfont")
                black = image_processor.color_value(self.ip, BLACK)
                grid = image_processor.color_value(self.ip, GRID_COLOR)
                for i in range(i1, i2 + 1):                   # :2666-2706
                    v = self.y_min if step == 0 else i * step
                    y = (self.top_margin + self.frame_height
                         - _java_round((v - self.y_min) * self.y_scale))
                    if y_cats is not None:                    # :2670-2683
                        index = _java_cast_int(v)
                        remainder = abs(v - _java_round(v))
                        if 0 <= index < len(y_cats) and remainder < 1e-9:
                            s = y_cats[index]
                            multi_off = -s.count("\n") * (rect[3] // 2)
                            self._draw_string(
                                s, x_number_right, y + y_number_offset + multi_off,
                                base_size, RIGHT)
                        continue
                    if self.has_flag(Y_GRID):                 # :2685-2689
                        self.ip = image_processor.draw_line(self.ip, x1, y, x2, y, grid)
                    if major_ticks:                           # :2690-2693
                        self.ip = image_processor.draw_line(
                            self.ip, x1, y, x1 + self.sc(self.tick_length), y, black)
                        self.ip = image_processor.draw_line(
                            self.ip, x2, y, x2 - self.sc(self.tick_length), y, black)
                    if self.has_flag(Y_NUMBERS):              # :2694-2705
                        if self.log_y_axis or digits < 0:
                            w = self.draw_exp_string(
                                math.pow(10, v) if self.log_y_axis else v,
                                -1 if self.log_y_axis else -digits,
                                x_number_right, y, RIGHT, font_ascent, sc_font,
                                sc_font_small, multiply_symbol)
                        else:
                            s = _d2s(v, digits)
                            w = self._string_width(s, base_size)
                            self._draw_string(s, x_number_right, y + y_number_offset,
                                              base_size, RIGHT)
                        max_num_width = max(max_num_width, w)
                have_minor_log_numbers = (i2 - i1) < 2        # :2707
                if minor_ticks and (not self.log_y_axis or step > 1.1):  # :2708-2722
                    mstep = nice_number(step * 0.19)
                    minor_per_major = _java_div(step, mstep)
                    if abs(minor_per_major - _java_round_nan(minor_per_major)) > 1e-10:
                        mstep = step / 4
                    if self.log_y_axis and mstep < 1:
                        mstep = 1.0
                    j1 = _java_cast_int(_jceil(
                        _java_div(min(self.y_min, self.y_max), mstep) - 1e-10))
                    j2 = _java_cast_int(_jfloor(
                        _java_div(max(self.y_min, self.y_max), mstep) + 1e-10))
                    for i in range(j1, j2 + 1):
                        v = i * mstep
                        y = (self.top_margin + self.frame_height
                             - _java_round((v - self.y_min) * self.y_scale))
                        self.ip = image_processor.draw_line(
                            self.ip, x1, y, x1 + self.sc(self.minor_tick_length), y, black)
                        self.ip = image_processor.draw_line(
                            self.ip, x2, y, x2 - self.sc(self.minor_tick_length), y, black)
                if self.log_y_axis and major_ticks \
                        and abs(self.y_scale) > self.sc(MIN_X_GRIDSPACING):  # :2723-2742
                    minor_limit = (_java_cast_int(0.4 * abs(self.y_scale) / max(1, height))
                                   if have_minor_log_numbers else 0)
                    li1 = _java_cast_int(_jfloor(min(self.y_min, self.y_max) - 1e-10))
                    li2 = _java_cast_int(_jceil(max(self.y_min, self.y_max) + 1e-10))
                    for li in range(li1, li2 + 1):
                        for m in range(2, 10):
                            v = li + math.log10(m)
                            if min(self.y_min, self.y_max) < v < max(self.y_min, self.y_max):
                                y = (self.top_margin + self.frame_height
                                     - _java_round((v - self.y_min) * self.y_scale))
                                self.ip = image_processor.draw_line(
                                    self.ip, x1, y, x1 + self.sc(self.minor_tick_length), y, black)
                                self.ip = image_processor.draw_line(
                                    self.ip, x2, y, x2 - self.sc(self.minor_tick_length), y, black)
                                if m <= minor_limit:
                                    w = self.draw_exp_string(
                                        math.pow(10, v), 0, x_number_right, y, RIGHT,
                                        font_ascent, sc_font, sc_font_small,
                                        multiply_symbol)
                                    max_num_width = max(max_num_width, w)

        # --- min & max for a plot with no axis format flags --- :2745-2775
        x_label_to_draw = self.pp.x_label.label               # :2748
        y_label_to_draw = self.pp.y_label.label               # :2749
        if self._simple_y_axis():                             # :2750-2765
            digits = get_digits(self.y_min, 0.001 * (self.y_max - self.y_min), 6, 0,
                                n2=self.y_max)
            s = _d2s(self.y_max, digits)
            if self._string_width(s, sc_font_size) + self.sc(4) > self.left_margin:
                self._draw_string(s, self.sc(4), self.top_margin - self.sc(4),
                                  sc_font_size)
            else:
                self._draw_string(s, self.left_margin - self._string_width(
                    s, sc_font_size) - self.sc(4), self.top_margin + 10, sc_font_size)
            s = _d2s(self.y_min, digits)
            if self._string_width(s, sc_font_size) + 4 > self.left_margin:
                self._draw_string(s, self.sc(4), self.top_margin + self.frame[3],
                                  sc_font_size)
            else:
                self._draw_string(s, self.left_margin - self._string_width(
                    s, sc_font_size) - self.sc(4), self.top_margin + self.frame[3],
                    sc_font_size)
        y = y_of_x_axis_numbers                               # :2766
        if self._simple_x_axis():                             # :2767-2773
            digits = get_digits(self.x_min, 0.001 * (self.x_max - self.x_min), 7, 0,
                                n2=self.x_max)
            self._draw_string(_d2s(self.x_min, digits), self.left_margin, y, sc_font_size)
            s = _d2s(self.x_max, digits)
            self._draw_string(s, self.left_margin + self.frame[2]
                              - self._string_width(s, sc_font_size) + 6, y, sc_font_size)
            y -= height
        else:                                                 # :2774-2775
            y += self.sc(1)

        # --- the two axis labels --- :2776-2796
        if x_cats is None:                                    # :2777
            x_label_font = self.pp.x_label.get_font()         # :2778
            label_size = sc_font_size if x_label_font is None else self.sc_font(
                x_label_font)[2]
            x_label = self.string_to_pixels(x_label_to_draw, label_size)     # :2779
            if x_label is not None:                           # :2780-2784
                xpos = self.left_margin + (self.frame[2] - x_label.width) // 2
                ypos = y + int(sc_font_size) // 3
                self.ip = image_processor.insert(self.ip, x_label, xpos, ypos)
        if y_cats is None:                                    # :2786
            y_label_font = self.pp.y_label.get_font()         # :2787
            label_size = sc_font_size if y_label_font is None else self.sc_font(
                y_label_font)[2]
            y_label = self.string_to_pixels(y_label_to_draw, label_size)     # :2788
            if y_label is not None:                           # :2789-2795
                y_label = image_processor.rotate_left(y_label)
                x_right_of_y_label = x_number_right - max_num_width - self.sc(2)
                xpos = x_right_of_y_label - y_label.width - self.sc(2)
                ypos = self.top_margin + (self.frame[3] - y_label.height) // 2
                self.ip = image_processor.insert(self.ip, y_label, xpos, ypos)

    def labels_in_braces(self, label_code: str):              # :2801-2810
        s = self.get_label(label_code)
        if s is not None and s.startswith("{") and s.endswith("}"):
            return s[1:-1].split(",")
        return None

    def get_multiply_symbol(self) -> str:                     # :2860-2865
        msym = _get_string_from_list(self.pp.frame.options, "msymbol=")
        if msym is None:
            msym = _get_string_from_list(self.pp.frame.options, "multiplysymbol=")
        return msym if msym is not None else MULTIPLY_SYMBOL

    def draw_exp_string(self, value: float, digits: int, x: int, y: int,
                        justification: int, font_ascent: int, base_font,
                        small_font, multiply_symbol: str) -> int:  # :2825-2857
        base = "10"
        exponent = None
        s = _d2s(value, -1 if digits <= 0 else -digits)
        try:
            if float(s) == 0.0:
                s = "0"
        except ValueError:
            pass
        e_pos = s.find("E")
        if e_pos < 0:
            base = s
        else:
            if digits >= 0:
                base = s[:e_pos]
                if digits == 0:
                    try:
                        base = str(_java_round(float(base)))
                    except ValueError:
                        pass
                base += multiply_symbol + "10"
            exponent = s[e_pos + 1:]
        base_size = base_font[2]
        width = self._string_width(base, base_size)
        if exponent is not None:
            small_size = small_font[2]
            if small_size != int(small_size):
                raise NotTranscribed(
                    f"PyFiji has no fractional font size {small_size} in glyph_pixels.txt (#18)")
            w_exp = self._string_width(exponent, int(small_size))
            width += w_exp
            if justification == CENTER:
                x += width // 2
            self._draw_string(exponent, x, y + font_ascent * 3 // 10,
                              int(small_size), RIGHT)
            x -= w_exp
        self._draw_string(base, x, y + font_ascent * 7 // 10, base_size, RIGHT)
        return width

    def draw_bar_chart(self, obj) -> None:                    # :3249-3298
        n = min(len(obj.x_values), len(obj.y_values))
        x_cats = self.labels_in_braces("x")
        separated = obj.shape == SEPARATED_BAR or x_cats is not None
        half_bar_w = max(1, self.frame_width // 2 - 2) if n <= 1 else 0
        if separated and n > 1:
            half_bar_w = max(1, _java_round(abs(
                0.5 * (float(obj.x_values[n - 1]) - float(obj.x_values[0])) / (n - 1)
                * self.x_scale * SEPARATED_BAR_WIDTH)))
        y0 = self.scale_y_with_overflow(0)
        y_zero_in_frame = (not self.log_y_axis
                           and self.frame[1] < self.y_base_pxl < self.frame[1] + self.frame[3])
        prev_y = y0
        fg_val = image_processor.color_value(self.ip, obj.color)
        fill_val = image_processor.color_value(self.ip, obj.color2) if obj.color2 is not None else None
        width = self.sc(obj.line_width)
        for i in range(n):
            if half_bar_w == 0:
                left = self.scale_x(
                    0.5 * (float(obj.x_values[i - 1]) + float(obj.x_values[i])) if i > 0
                    else 1.5 * float(obj.x_values[i]) - 0.5 * float(obj.x_values[i + 1]))
                right = self.scale_x(
                    0.5 * (float(obj.x_values[i]) + float(obj.x_values[i + 1])) if i < n - 1
                    else 1.5 * float(obj.x_values[i]) - 0.5 * float(obj.x_values[i - 1]))
            else:
                x = self.scale_x(float(obj.x_values[i]))
                left = x - half_bar_w
                right = x + half_bar_w
            left = max(self.frame[0], min(self.frame[0] + self.frame[2], left))
            right = max(self.frame[0], min(self.frame[0] + self.frame[2], right))
            y = self.scale_y_with_overflow(float(obj.y_values[i]))
            if fill_val is not None:
                for x2 in range(min(left, right), max(left, right) + 1):
                    self.ip = image_processor.draw_line(
                        self.ip, x2, y0, x2, y, fill_val, 1, self.frame)
            if separated:
                self.ip = image_processor.draw_line(self.ip, left, y0, left, y, fg_val, width, self.frame)
                self.ip = image_processor.draw_line(self.ip, left, y, right, y, fg_val, width, self.frame)
                self.ip = image_processor.draw_line(self.ip, right, y, right, y0, fg_val, width, self.frame)
                if y_zero_in_frame:
                    self.ip = image_processor.draw_line(self.ip, left, y0, right, y0, fg_val, width, self.frame)
            else:
                self.ip = image_processor.draw_line(self.ip, left, prev_y, left, y, fg_val, width, self.frame)
                self.ip = image_processor.draw_line(self.ip, left, y, right, y, fg_val, width, self.frame)
                if i == n - 1:
                    self.ip = image_processor.draw_line(self.ip, right, y, right, y0, fg_val, width, self.frame)
                prev_y = y

    def draw_float_polyline_filled(self, x_f, y_f, length: int, fill_val) -> None:  # :3510-3549
        if x_f is None or length <= 1:
            return
        y0 = self.scale_y_with_overflow(0)
        x2 = self.scale_x(float(x_f[0]))
        y2 = self.scale_y(float(y_f[0]))
        is_nan2 = (math.isnan(float(x_f[0])) or math.isnan(float(y_f[0]))
                   or (self.log_x_axis and float(x_f[0]) <= 0)
                   or (self.log_y_axis and float(y_f[0]) <= 0))
        for i in range(1, length):
            is_nan1 = is_nan2
            xi_val = float(x_f[i])
            yi_val = float(y_f[i])
            is_nan2 = (math.isnan(xi_val) or math.isnan(yi_val)
                       or (self.log_x_axis and xi_val <= 0)
                       or (self.log_y_axis and yi_val <= 0))
            x1, y1 = x2, y2
            x2 = self.scale_x(xi_val)
            y2 = self.scale_y(yi_val)
            if is_nan1 or is_nan2:
                continue
            left, right = x1, x2
            if left < self.frame[0] and right < self.frame[0]:
                continue
            if left >= self.frame[0] + self.frame[2] and right >= self.frame[0] + self.frame[2]:
                continue
            left = max(self.frame[0], min(self.frame[0] + self.frame[2] - 1, left))
            right = max(self.frame[0], min(self.frame[0] + self.frame[2] - 1, right))
            if left != right:
                for xi in range(min(left, right), max(left, right) + 1):
                    yi = _java_round(y1 + (y2 - y1) * (xi - x1) / (x2 - x1))
                    self.ip = image_processor.draw_line(
                        self.ip, xi, y0, xi, yi, fill_val, 1, self.frame)
            else:
                self.ip = image_processor.draw_line(
                    self.ip, left, y0, left, y2, fill_val, 1, self.frame)

    def draw_vertical_error_bars(self, x, y, e, value, width: int) -> None:  # :3455-3465
        n_points = min(len(x), len(y), len(e))
        for i in range(n_points):
            xv, yv, ev = float(x[i]), float(y[i]), float(e[i])
            if math.isnan(xv) or math.isnan(yv) or (self.log_x_axis and not (xv > 0)):
                continue
            x0 = self.scale_x(xv)
            y_plus = self.scale_y_with_overflow(yv + ev)
            y_minus = self.scale_y_with_overflow(yv - ev)
            self.ip = image_processor.draw_line(
                self.ip, x0, y_minus, x0, y_plus, value, width, self.frame)

    def draw_horizontal_error_bars(self, x, y, e, value, width: int) -> None:  # :3467-3479
        n_points = min(len(x), len(y), len(e))
        for i in range(n_points):
            xv, yv, ev = float(x[i]), float(y[i]), float(e[i])
            if math.isnan(xv) or math.isnan(yv) or (self.log_x_axis and not (yv > 0)):
                continue
            y0 = self.scale_y(yv)
            x_plus = self.scale_x_with_overflow(xv + ev)
            x_minus = self.scale_x_with_overflow(xv - ev)
            self.ip = image_processor.draw_line(
                self.ip, x_minus, y0, x_plus, y0, value, width, self.frame)

    def draw_arrow(self, x1: int, y1: int, x2: int, y2: int, size: float,
                   value=None, width: int = 1) -> None:        # :3438-3453
        if value is None:
            value = image_processor.color_value(self.ip, self.current_color)
        dx = float(x2 - x1)
        dy = float(y2 - y1)
        ra = math.sqrt(dx * dx + dy * dy)
        if ra == 0:
            return
        dx /= ra
        dy /= ra
        x3 = _java_round(x2 - dx * size)
        y3 = _java_round(y2 - dy * size)
        r = 0.3 * size
        x4 = _java_round(x3 + dy * r)
        y4 = _java_round(y3 - dx * r)
        x5 = _java_round(x3 - dy * r)
        y5 = _java_round(y3 + dx * r)
        self.ip = image_processor.draw_line(self.ip, x1, y1, x2, y2, value, width, self.frame)
        self.ip = image_processor.draw_line(self.ip, x4, y4, x2, y2, value, width, self.frame)
        self.ip = image_processor.draw_line(self.ip, x2, y2, x5, y5, value, width, self.frame)

    def get_indexed_plot_objects(self):                       # :3552-3578
        with_index = False
        labels = []
        for po in self.all_plot_objects:
            lbl = ""
            if po.type == PlotObject.XY_DATA and not po.has_flag(PlotObject.HIDDEN) and po.label is not None:
                idx = po.label.find("__")
                if 0 <= idx <= 2:
                    lbl = po.label
                    with_index = True
            labels.append(lbl)
        if not with_index:
            return None
        ranks = sorted(range(len(labels)), key=lambda i: labels[i])
        return [self.all_plot_objects[r] for r in ranks if labels[r] != ""]

    def legend_rect(self, position_code: int, width: int, height: int,
                    frame_thickness: int) -> tuple[int, int, int, int]:  # :3685-3699
        left_pos = position_code in (TOP_LEFT, BOTTOM_LEFT)
        top_pos = position_code in (TOP_LEFT, TOP_RIGHT)
        x0 = (self.left_margin + self.sc(2 * LEGEND_PADDING) + frame_thickness // 2
              if left_pos
              else self.left_margin + self.frame_width - width - self.sc(2 * LEGEND_PADDING) - frame_thickness // 2)
        y0 = (self.top_margin + self.sc(LEGEND_PADDING) + frame_thickness // 2
              if top_pos
              else self.top_margin + self.frame_height - height - self.sc(LEGEND_PADDING) + frame_thickness // 2)
        if self.has_flag(Y_TICKS):
            x0 += (1 if left_pos else -1) * self.sc(self.tick_length - LEGEND_PADDING)
        if self.has_flag(X_TICKS):
            y0 += (1 if top_pos else -1) * self.sc(self.tick_length - LEGEND_PADDING // 2)
        return (x0, y0, width, height)

    def auto_legend_position(self, width: int, height: int,
                             frame_thickness: int) -> int:    # :3702-3722
        is_rgb = self.ip.image_type == COLOR_RGB
        bg = 0xFFFFFF if is_rgb else (0 if self.inverted_lut else 0xFF)
        grid = (((GRID_COLOR[0] << 16) | (GRID_COLOR[1] << 8) | GRID_COLOR[2])
                if is_rgb else image_processor.best_index(self.ip, GRID_COLOR))
        best_pos = 0
        min_covered = _MAX_INT
        px = self.ip.pixels
        h_img, w_img = self.ip.height, self.ip.width
        for pos_code in (TOP_LEFT, TOP_RIGHT, BOTTOM_RIGHT, BOTTOM_LEFT):
            rx, ry, rw, rh = self.legend_rect(pos_code, width, height, frame_thickness)
            covered = 0
            for yy in range(ry - frame_thickness // 2, ry + rh + frame_thickness // 2 + 1):
                if 0 <= yy < h_img:
                    for xx in range(rx - frame_thickness // 2, rx + rw + frame_thickness // 2 + 1):
                        if 0 <= xx < w_img:
                            pix = int(px[yy, xx]) & 0xFFFFFF
                            if pix != bg and pix != grid:
                                covered += 1
            if covered < min_covered:
                min_covered = covered
                best_pos = pos_code
        return best_pos

    def draw_legend(self, legend_obj) -> None:                # :3581-3682
        legend_font = self.sc_font(
            legend_obj.get_font() or self.current_font or self.default_font)
        legend_family, legend_style, legend_size = legend_font
        indexed = self.get_indexed_plot_objects()
        used_objs = indexed if indexed is not None else self.all_plot_objects
        n_labels = 0
        max_str_w = 0
        max_line_w = 0.0
        for po in used_objs:
            if po.type == PlotObject.XY_DATA and not po.has_flag(PlotObject.HIDDEN) and po.label is not None:
                n_labels += 1
                lbl = po.label
                if indexed is not None:
                    lbl = lbl[lbl.find("__") + 2:]
                w = image_processor.get_string_width(
                    self.ip, lbl, int(legend_size), legend_style, True)
                if w > max_str_w:
                    max_str_w = w
                if po.line_width > max_line_w:
                    max_line_w = po.line_width
        if n_labels == 0:
            return
        frame_thickness = self.sc(legend_obj.line_width if legend_obj.line_width > 0 else 1)
        fm = self._font_metrics(legend_size)
        line_height = fm[3]
        height = n_labels * line_height + 2 * self.sc(LEGEND_PADDING)
        width = max_str_w + self.sc(3 * LEGEND_PADDING + LEGEND_LINELENGTH + max_line_w)
        pos_code = legend_obj.flags & LEGEND_POSITION_MASK
        if pos_code == AUTO_POSITION:
            pos_code = self.auto_legend_position(width, height, frame_thickness)
        x0, y0, width, height = self.legend_rect(pos_code, width, height, frame_thickness)
        white_val = image_processor.color_value(self.ip, WHITE)
        if not legend_obj.has_flag(LEGEND_TRANSPARENT):
            self.ip = image_processor.fill(
                self.ip, image_processor.set_roi(self.ip, (x0, y0, width, height)), white_val)
        elif self.has_flag(X_GRID | Y_GRID):
            is_rgb = self.ip.image_type == COLOR_RGB
            grid = (((GRID_COLOR[0] << 16) | (GRID_COLOR[1] << 8) | GRID_COLOR[2])
                    if is_rgb else image_processor.best_index(self.ip, GRID_COLOR))
            arr = self.ip.pixels.copy()
            h_img, w_img = self.ip.height, self.ip.width
            for yy in range(max(0, y0), min(h_img, y0 + height)):
                for xx in range(max(0, x0), min(w_img, x0 + width)):
                    if (int(arr[yy, xx]) & 0xFFFFFF) == grid:
                        arr[yy, xx] = white_val
            self.ip = self.ip.like(arr)
        frame_val = image_processor.color_value(
            self.ip, BLACK if legend_obj.color is None else legend_obj.color)
        self.ip = image_processor.draw_rect(
            self.ip, x0 - frame_thickness // 2, y0 - frame_thickness // 2,
            width + frame_thickness, height, frame_val, frame_thickness)
        bottom_up = legend_obj.has_flag(LEGEND_BOTTOM_UP)
        y = y0 + frame_thickness // 2 + self.sc(LEGEND_PADDING) + line_height // 2
        if bottom_up:
            y += (n_labels - 1) * line_height
        x_text = x0 + frame_thickness // 2 + self.sc(
            2.0 * LEGEND_PADDING + LEGEND_LINELENGTH + max_line_w)
        x_marker = x0 + frame_thickness // 2 + self.sc(
            LEGEND_PADDING + 0.5 * (LEGEND_LINELENGTH + max_line_w))
        x_line0 = x0 + frame_thickness // 2 + self.sc(LEGEND_PADDING) + 1
        leg_font_sz = legend_obj.get_font_size() or float(legend_size)
        for po in used_objs:
            if po.type == PlotObject.XY_DATA and not po.has_flag(PlotObject.HIDDEN) and po.label is not None:
                shape = BOX if po.shape == SEPARATED_BAR else po.shape
                y_shift_line = 0
                if shape == FILLED or (shape == BAR and po.color2 is not None):
                    y_shift_line = self.sc(0.1 * leg_font_sz + 0.3 * po.line_width)
                marker_size = po.get_marker_size()
                if po.shape == SEPARATED_BAR and marker_size < 0.6 * leg_font_sz:
                    marker_size = 2 * int(0.3 * leg_font_sz) + 1
                if po.has_filled_marker() or (po.shape == SEPARATED_BAR and po.color2 is not None):
                    fill_c = image_processor.color_value(self.ip, po.color2)
                    self.fill_shape(shape, x_marker, y, marker_size, fill_c)
                elif y_shift_line != 0:
                    fill_c = image_processor.color_value(
                        self.ip, po.color if po.color2 is None else po.color2)
                    self.ip = image_processor.fill_rect(
                        self.ip, x_line0, y - y_shift_line,
                        2 * (x_marker - x_line0) + 1,
                        y_shift_line + int(0.3 * leg_font_sz), fill_c)
                lw = max(1, self.sc(po.line_width))
                if po.has_curve() or po.shape == BAR:
                    c = (BLACK if po.color2 is None else po.color2) if po.shape == CONNECTED_CIRCLES else po.color
                    c_val = image_processor.color_value(self.ip, BLACK if c is None else c)
                    self.ip = image_processor.fill_rect(
                        self.ip, x_line0, y - lw // 2 - y_shift_line,
                        2 * (x_marker - x_line0) + 1, lw, c_val)
                if po.has_marker() or po.shape == SEPARATED_BAR:
                    po_val = image_processor.color_value(
                        self.ip, BLACK if po.color is None else po.color)
                    self.draw_shape(po, x_marker, y, shape, marker_size, -1, po_val, lw)
                lbl = po.label
                if indexed is not None:
                    start = lbl.find("__")
                    if start >= 0:
                        lbl = lbl[start + 2:]
                self.ip, _cy = image_processor.draw_string(
                    self.ip, lbl, x_text, y + line_height // 2,
                    int(legend_size), legend_style, True,
                    BLACK if po.color is None else po.color, LEFT, legend_family)
                y += -line_height if bottom_up else line_height

    def string_to_pixels(self, label, size):
        """`:2871-2973` — rasterise an axis label, including `^^`/`!!` markup."""
        rect = image_processor.get_string_rect(self.ip, label, int(size), STYLE, True,
                                               FAMILY)        # :2873
        ww = rect[2] * 2                                      # :2874
        hh = rect[3] * 3                                      # :2875
        y0 = rect[3] * 2                                      # :2876
        if ww <= 0 or hh <= 0:                                # :2877-2879
            return None
        box = Plane(np.full((hh, ww), np.uint8(255), np.uint8), GRAY8)       # :2880-2883
        do_parse = ("^^" in label or "!!" in label) and (
            "^^^" not in label and "!!!" not in label)        # :2898-2899
        if not do_parse:
            box, _cy = image_processor.draw_string(box, label, 0, y0, int(size), STYLE, True,
                                                   BLACK, LEFT, FAMILY)      # :2901
            crop_rect = (rect[0], rect[1] + y0, rect[2], rect[3])            # :2902-2903
            return image_processor.crop(box, image_processor.set_roi(box, crop_rect))

        ascent, _descent, _leading, height = self._font_metrics(size)        # :2891-2892
        off_sub = ascent // 6                                 # :2893
        off_super = _java_int(-ascent / 2)                    # :2894
        small_size = int(int(size) * 0.7)                     # :2895
        label_str = label
        if label_str.endswith("^^") or label_str.endswith("!!"):             # :2910-2912
            label_str = label_str[:-2]
        if label_str.startswith("^^") or label_str.startswith("!!"):         # :2913-2915
            label_str = " " + label_str
        small_bounds = image_processor.get_string_rect(
            box, label_str, small_size, STYLE, True, FAMILY)  # :2917-2918
        upper_bound = y0 + small_bounds[1] + off_super        # :2920
        lower_bound = y0 + small_bounds[1] + small_bounds[3] + off_sub       # :2921
        tags = []
        for jj in range(len(label_str) - 2):                  # :2928-2935
            pair = label_str[jj:jj + 2]
            if pair == "^^":
                tags.append(jj)
            elif pair == "!!":
                tags.append(-jj)
        tags.append(len(label_str))                           # :2936
        left_index = 0
        x_right = 0
        subscript = label_str.startswith("!!")                 # :2943
        for pp_idx, tag_val in enumerate(tags):               # :2944-2966
            right_index = abs(tag_val)
            part = label_str[left_index:right_index]
            small = (pp_idx % 2) == 1
            draw_sz = small_size if small else int(size)
            if small:
                y2 = y0 + (off_sub if subscript else off_super)
            else:
                y2 = y0
            x_right += 1
            part_width = image_processor.get_string_width(
                box, part, draw_sz, STYLE, True)
            box, _cy = image_processor.draw_string(
                box, part, x_right, y2, draw_sz, STYLE, True, BLACK, LEFT, FAMILY)
            left_index = right_index + 2
            subscript = tag_val < 0
            x_right += part_width
        x_right += height // 4                                # :2967
        if x_right <= 0 or lower_bound <= upper_bound:
            return None
        crop_rect = (0, upper_bound, x_right, lower_bound - upper_bound)     # :2968
        return image_processor.crop(box, image_processor.set_roi(box, crop_rect))

    # -- the image ---------------------------------------------------------
    def get_processor(self) -> Plane:                         # :1552-1555
        self.draw()
        return self.ip

    def get_size(self):
        """`:457-461` — the plot's own size **including** its margins.

        **The method is five lines and not twelve.** `stack_plotter`'s refusal sentence said
        `getSize:457-468` from [#570](https://github.com/aseeber/PyFiji/issues/570) until
        this ticket, and so does [#579](https://github.com/aseeber/PyFiji/issues/579)'s own
        body; `:462-470` is **`setFrameSize`'s javadoc**, which the range ran over. It stood
        because the citation is outside every oracle this tree has: `range_citations`'
        `METHOD` clause wants a *dotted* name immediately beside the span, and `getSize:` is
        bare, so this citation is one of the 7,932 that *"carry no claim any clause can
        read"*. A range with no anchor class beside it is unreadable to the one instrument
        built for ranges — which is the same shape as `claim_audit`'s blind spot for the
        *explanation* half of a sentence it resolves by class name.

            public Dimension getSize() {
                if (ip == null)
                    getBlankProcessor();
                return new Dimension(ip.getWidth(), ip.getHeight());
            }

        **Four statements, and the one that matters is the one it does not make**: this is
        `getBlankProcessor` and not `draw`, so the size is available before any range
        arithmetic has run and before a single object has been drawn. `makeMarginValues`
        reads the number font's size and nothing else (`:2020-2040`), and `pp.width`/
        `pp.height` come off `preferredPlotWidth` plus the four margins, so a plot can
        report 696x405 while its `allPlotObjects` are still unexamined.

        That is what `StackPlotter.run:77-79` is built on: it asks one `ProfilePlot` for a
        `Plot`, takes the size, **throws the plot away**, and opens an `ImageStack` of that
        size before it draws anything into it. A port that answered this by drawing would
        agree on every number and would have drawn the first plot twice.

        It is **not** `get_drawing_frame`, which is the data box inside the margins and is
        96 px narrower and 65 px shorter on the same plot (`:1749-1753` and its docstring).
        `stack_plotter.NOT_TRANSCRIBED_SENTENCE` said exactly that for three tickets while
        the method was absent, and `tests/test_stack_plotter.py` §8 keeps the two apart now
        that both run.
        """
        if self.ip is None:                                   # :458-459
            self.get_blank_processor()
        return (self.ip.width, self.ip.height)                # :460

    def get_drawing_frame(self):
        """`:1749-1753` — **and it is not `self.frame`.**

        The field is the *clip* rectangle, one pixel bigger in each axis (`:2008`'s
        `frameWidth+1`); this returns `frameWidth` and `frameHeight`, which is the box the
        data range maps onto. ij1's own javadoc spells the asymmetry out — the frame line is
        included at the top and left and not at the bottom and right — and a caller that
        divided a range by `frame.width` would be out by one part in six hundred.
        """
        if self.frame is None:                                # :1750-1751
            self.get_blank_processor()
        return (self.frame[0], self.frame[1], self.frame_width, self.frame_height)

    def adjust_calibration(self, cal) -> None:
        """`:1611-1626` — **the plot's own pixel size is the inverse of its data scale.**

        So an `ImagePlus` carrying a plot is a calibrated image whose unit is a single
        space (`:1621`, *"avoid 'pixels' for scaled units"*), and `command-effects.tsv:357`
        reads that calibration back out: `0.025` is 15 data units over a 600 px frame and
        `0.11941176470588234` is 40.6 over 340. Two numbers that pin the whole range
        arithmetic without looking at a single pixel.
        """
        if self.x_min == self.x_max:                          # :1612-1613
            self.x_scale = 1e6
        if self.y_min == self.y_max:                          # :1614-1615
            self.y_scale = 1e6
        cal.x_origin = self.x_base_pxl - self.x_min * self.x_scale           # :1616
        cal.pixel_width = 1.0 / abs(self.x_scale)             # :1617
        cal.y_origin = self.y_base_pxl + self.y_min * self.y_scale           # :1618
        cal.pixel_height = 1.0 / abs(self.y_scale)            # :1619
        cal.set_invert_y(self.y_scale >= 0)                   # :1620
        cal.set_x_unit(" ")                                   # :1621
        if self.x_min == self.x_max:                          # :1622-1623
            self.x_scale = float("inf")
        if self.y_min == self.y_max:                          # :1624-1625
            self.y_scale = float("inf")

    def set_image_plus(self, imp) -> None:                    # :1592-1607
        if imp is not None and imp is self.imp and imp.processor() is self.ip:
            return
        if self.stack is not None:
            return
        if self.imp is not None:
            self.imp.set_property(PROPERTY_KEY, None)
        self.imp = imp
        if imp is not None:
            imp.ignore_global_calibration = True              # :1601
            self.adjust_calibration(imp.calibration)          # :1602
            imp.set_property(PROPERTY_KEY, self)              # :1603
            if self.ip is not None and imp.processor() is not self.ip:
                imp.set_processor(None, self.ip.pixels, self.ip.image_type)

    def set_frozen(self, frozen: bool) -> None:               # :1706-1721
        self.pp.is_frozen = bool(frozen)
        if not self.pp.is_frozen:
            self.update_image()
            if self.imp is not None and self.imp.win is not None:
                self.imp.update_and_draw()

    def is_frozen(self) -> bool:                              # :1723-1725
        return self.pp.is_frozen

    def add_to_stack(self) -> None:                           # :1671-1678
        from pyfiji.ij1.ij import IJ

        if self.stack is None:
            w, h = self.get_size()
            self.stack = PlotVirtualStack(w, h)
        self.draw()
        self.stack.add_plot(self)
        IJ.show_status(f"addToPlotStack: {self.stack.get_size()}")
        self.all_plot_objects.clear()

    def append_to_stack(self) -> None:                        # :1681-1683
        self.add_to_stack()

    def get_stack(self):                                      # :1686-1689
        from pyfiji.ij1.ij import IJ

        IJ.show_status("")
        return self.stack

    def get_image_plus(self) -> ImagePlus:
        """`:1559-1582` — draws if it has not, **redraws if it has**, then wraps.

        The redraw at `:1570` is why `Plot.show()` can be called on a plot somebody already
        asked for a processor from and get the same pixels: `update_image` is
        `get_blank_processor` plus `draw_contents`, and both are idempotent.
        """
        if self.stack is not None:                            # :1560-1568
            if self.imp is not None:
                return self.imp
            self.imp = ImagePlus(self.title, self.stack)
            self.adjust_calibration(self.imp.calibration)
            return self.imp
        if self.plot_drawn:                                   # :1569-1572
            self.update_image()
        else:
            self.draw()
        if self.imp is not None:                              # :1573-1576
            if self.imp.processor() is not self.ip:
                self.imp.set_processor(None, self.ip.pixels, self.ip.image_type)
            return self.imp
        imp = ImagePlus(self.title, self.ip.pixels[None, None, None, :, :],  # :1578
                        self.ip.image_type)
        self.set_image_plus(imp)                              # :1579
        return imp

    def make_high_resolution(self, title, scale, antialiased_text=True,
                             show_it=True) -> ImagePlus:
        """`:1757-1786` — **a shallow clone is the whole mechanism.**

        `(Plot)clone()` shares `allPlotObjects`, `currentMinMax` and the `PlotObject`s
        inside `pp` with the plot it came from; only `ip`, `imp` and `pp` are replaced, so
        the hi-res plot draws *the same data* with its own size, scale and canvas and the
        original keeps its own drawn image. `copy.copy` is `super.clone()`: a new instance
        with the same `__dict__`, references and all.

        The two clones are deliberately different depths. `pp.clone()` (`:1764`) is the
        **shallow** `PlotProperties.clone`, because `setScale` is about to overwrite
        `pp.width`/`pp.height` and must not touch the original's; the fonts and colours
        inside `pp.frame` stay shared and `scFont` scales them at draw time without
        writing them back.

        `defaultMinMax = currentMinMax.clone()` (`:1768`) pins the range the original is
        *currently* showing — a user who zoomed before asking for a high-resolution plot
        gets the zoomed range, not the data's full extent — and `:1765`'s
        `getInitialMinAndMax` is the undrawn case, where there is no current range yet.

        `dispose()` at `:1780` runs **after** `getProcessor`, so the returned `ImagePlus`
        keeps the pixels and the throwaway `Plot` keeps nothing.
        """
        from pyfiji.ij1.window_manager import WindowManager

        hires_plot = copy.copy(self)                          # :1760 shallow clone
        hires_plot.ip = None                                  # :1762
        hires_plot.imp = None                                 # :1763
        hires_plot.pp = self.pp.clone()                       # :1764
        if not self.plot_drawn:                               # :1765
            hires_plot.get_initial_min_and_max()
        hires_plot.set_scale(scale)                           # :1766
        hires_plot.set_antialiased_text(antialiased_text)     # :1767
        hires_plot.default_min_max = list(hires_plot.current_min_max)            # :1768
        hires_ip = hires_plot.get_processor()                 # :1769
        if title is None or len(title) == 0:                  # :1770-1771
            title = self.get_title() + "_HiRes"
        title = WindowManager.make_unique_name(title)         # :1772
        hires_imp = ImagePlus(title, hires_ip.pixels[None, None, None, :, :],
                              hires_ip.image_type)            # :1773
        cal = hires_imp.get_calibration()                     # :1774
        hires_plot.adjust_calibration(cal)                    # :1775
        if show_it:                                           # :1776-1779
            hires_imp.set_ignore_global_calibration(True)
            hires_imp.show()
        hires_plot.dispose()                                  # :1780
        return hires_imp                                      # :1781

    def dispose(self) -> None:
        """`:1787-1793` — drops the `ImagePlus` and the `ImageProcessor`.

        `setProperty(PROPERTY_KEY, null)` is the one that matters: `ImagePlus` holds the
        plot under `"thePlot"` and the plot holds the `ImagePlus`, so clearing the
        property is what breaks the cycle ij1's javadoc names.
        """
        if self.imp is not None:                              # :1789-1790
            self.imp.set_property(PROPERTY_KEY, None)
        self.imp = None                                       # :1791
        self.ip = None                                        # :1792

    def set_plot_maker(self, plot_maker) -> None:             # :3798-3800
        self.plot_maker = plot_maker

    def show(self):
        """`:1635-1664` — **and there is no `HistogramWindow` exemption on this path.**

        `ImageWindow.java:146` lets a `HistogramWindow` built with no ImageJ instance go to
        the batch table instead of on screen; the branch names that one class, so a
        `PlotWindow` always shows. The batch arm here is `:1641-1650` and is the *macro*
        one — `IJ.macroRunning() && IJ.getInstance()==null`, or an explicit batch mode —
        and it is the arm that sets the `XValues` and `YValues` properties the macro
        language reads.
        """
        from pyfiji.ij1 import macro
        from pyfiji.ij1.window_manager import WindowManager

        stack = self.get_stack()                              # :1636
        if stack is not None:                                 # :1637-1640
            self.get_image_plus().show()
            return None
        if macro.is_batch_mode():                             # :1641-1651
            self.imp = self.get_image_plus()
            self.imp.set_plot(self)
            WindowManager.set_temp_current_image(self.imp)
            if self._get_main_curve_object() is not None:     # :1645-1648
                self.imp.set_property("XValues", self.get_x_values())
                self.imp.set_property("YValues", self.get_y_values())
            return None
        if self.imp is not None:                              # :1652-1659
            win = self.imp.win
            if win is not None:
                self.update_image()
                return win
            self.set_image_plus(None)
        return plot_window.open_window(self)                  # :1660

    def __repr__(self) -> str:
        """Concise Python representation."""
        n_curves = sum(1 for po in self.all_plot_objects if po.type == PlotObject.XY_DATA)
        return f"<Plot {self.title!r} objects={len(self.all_plot_objects)} curves={n_curves}>"


class PlotVirtualStack(VirtualStack):
    """`ij.gui.PlotVirtualStack` (`PlotVirtualStack.java:8-84`) — virtual stack of plots."""

    def __init__(self, width: int, height: int):
        super().__init__(int(width), int(height))
        self.plots: list = []
        self.set_bit_depth(8)

    def add_plot(self, plot_obj: Plot) -> None:               # :17-21
        snapshot = {
            "title": plot_obj.title,
            "pp": plot_obj.pp.deep_clone(),
            "objects": [po.deep_clone() for po in plot_obj.all_plot_objects],
            "current_min_max": list(plot_obj.current_min_max),
            "default_min_max": list(plot_obj.default_min_max),
            "saved_min_max": list(plot_obj.saved_min_max),
            "log_x": plot_obj.log_x_axis,
            "log_y": plot_obj.log_y_axis,
            "pref_w": plot_obj.preferred_plot_width,
            "pref_h": plot_obj.preferred_plot_height,
            "default_font": plot_obj.default_font,
            "current_font": plot_obj.current_font,
            "max_intervals": plot_obj.max_intervals,
            "tick_length": plot_obj.tick_length,
            "minor_tick_length": plot_obj.minor_tick_length,
            "template_flags": plot_obj.template_flags,
            "colored": plot_obj.is_colored(),
        }
        self.plots.append(snapshot)
        if snapshot["colored"]:
            self.set_bit_depth(24)

    def get_pixels(self, n: int):                             # :24-30
        ip = self.get_processor(n)
        return None if ip is None else ip.pixels

    def get_processor(self, n: int):                          # :34-51
        if n < 1 or n > len(self.plots):
            return None
        snap = self.plots[n - 1]
        p = Plot(snap["title"], "", "", flags=snap["pp"].axis_flags)
        p.pp = snap["pp"].deep_clone()
        p.all_plot_objects = [po.deep_clone() for po in snap["objects"]]
        p.current_min_max = list(snap["current_min_max"])
        p.default_min_max = list(snap["default_min_max"])
        p.saved_min_max = list(snap["saved_min_max"])
        p.log_x_axis = snap["log_x"]
        p.log_y_axis = snap["log_y"]
        p.preferred_plot_width = snap["pref_w"]
        p.preferred_plot_height = snap["pref_h"]
        p.default_font = snap["default_font"]
        p.current_font = snap["current_font"]
        p.max_intervals = snap["max_intervals"]
        p.tick_length = snap["tick_length"]
        p.minor_tick_length = snap["minor_tick_length"]
        p.template_flags = snap["template_flags"]
        ip = p.get_processor()
        bd = self.get_bit_depth()
        if bd == 24 and ip.image_type != COLOR_RGB:
            ip = image_processor.convert_to_rgb(ip)
        elif bd == 8 and ip.image_type != GRAY8:
            ip = image_processor.convert_to_byte(ip, False)
        return ip

    def get_size(self) -> int:                                # :54-56
        return len(self.plots)

    def size(self) -> int:
        return len(self.plots)

    def get_slice_label(self, n: int):                        # :67-69
        return None

    def set_pixels(self, pixels, n: int) -> None:             # :71-72
        pass

    def delete_slice(self, n: int) -> None:                   # :75-81
        if n < 1 or n > len(self.plots):
            raise ValueError(f"Argument out of range: {n}")
        if not self.plots:
            return
        self.plots.pop(n - 1)


def _c2hex(color) -> str:
    """`Tools.c2hex(Color)` — hex `#rrggbb` string."""
    if color is None:
        return "#000000"
    return f"#{int(color[0]) & 0xFF:02x}{int(color[1]) & 0xFF:02x}{int(color[2]) & 0xFF:02x}"


def _rect_intersection(r1, r2) -> tuple[int, int, int, int]:
    """`java.awt.Rectangle.intersection(Rectangle)`."""
    tx1 = max(r1[0], r2[0])
    ty1 = max(r1[1], r2[1])
    tx2 = min(r1[0] + r1[2], r2[0] + r2[2])
    ty2 = min(r1[1] + r1[3], r2[1] + r2[3])
    return (tx1, ty1, max(0, tx2 - tx1), max(0, ty2 - ty1))


def _d2s(n, decimal_places):
    """`IJ.d2s`, imported at call time.

    `ij1/ij.py` pulls in `prefs` at import and `prefs.load` has to have run first
    (`histogram_plot._deferred`'s reason, the same one), so this module cannot name it at
    the top.
    """
    from pyfiji.ij1.ij import d2s
    return d2s(n, decimal_places)
