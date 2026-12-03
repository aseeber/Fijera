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

WHAT A DEFAULT PLOT DOES NOT DO, AND IT IS MOST OF THE CLASS
============================================================
Legends, bar charts, filled and custom curves, error bars, arrows, boxplots, log axes,
category axes, scientific notation, high-resolution scaling, freezing, plot stacks and the
`PlotWindow` button row are all named in `NOT_TRANSCRIBED` and raise by name. Two of the
four rows this class gates build a line and nothing else: `ProfilePlot.getPlot:132` is
`new Plot(title, xLabel, yLabel, xValues, yValues)` with no call after it but a conditional
`setLimits`.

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

import math

import numpy as np

from pyfiji.ij1 import image_processor, plot_window
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.shortfall import NotTranscribed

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

#: `:43-68` — the shapes. `LINE` is the only one this module draws; the rest are spelled
#: out so `NOT_TRANSCRIBED["shapes"]`'s refusal is reached by the number ij1 would have
#: dispatched on rather than by a name this port invented.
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

#: `:31` — justification, which is `ImageProcessor`'s three integers under three names.
LEFT = image_processor.LEFT_JUSTIFY
CENTER = image_processor.CENTER_JUSTIFY
RIGHT = image_processor.RIGHT_JUSTIFY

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

X_RANGE, Y_RANGE = 0x1, 0x2                                   # :114, :116


NOT_TRANSCRIBED = {
    "shapes": (
        "ij.gui.Plot's bar, filled and custom curves, error bars, arrows and shapes -- "
        "drawShape:3345-3376's CUSTOM arm, drawBarChart:3249-3298, filled curves at "
        "drawPlotObject:3035-3038, error bars at drawPlotObject:3042-3045, and the "
        "ARROWS and SHAPES object types at :3078-3205"),
    "legend": (
        "ij.gui.Plot's legend -- addLegend:944-1014, drawLegend:3581-3684, legendRect:3685 "
        "and autoLegendPosition:3702, which measure every curve's label and place a box "
        "that can be in any of nine positions. pp.legend is null on every plot the three "
        "profile rows make, so drawContents:1971's guard is false and the arm is unreached "
        "rather than skipped"),
    "log": (
        "ij.gui.Plot's logarithmic axes -- the X_LOG_NUMBERS/Y_LOG_NUMBERS arms of "
        "make_range_get_steps and of draw_axes_ticks_grid_numbers, plus drawExpString:2825 "
        "for the mantissa-and-exponent numbers they and the scientific-notation arm share. "
        "A default plot has neither flag and getDigits returns a non-negative digit count "
        "for every range the three profile rows produce"),
    "categories": (
        "ij.gui.Plot's category axes -- labelsInBraces:2801-2812 and the xCats/yCats arms "
        "of draw_axes_ticks_grid_numbers, where an axis label of the form {a,b,c} replaces "
        "the numbers with text and suppresses the axis label itself. Nothing in the 1.54p "
        "tree writes such a label except a caller of setXYLabels"),
    "superscript": (
        "ij.gui.Plot.stringToPixels' second arm, :2910-2972 -- the ^^ and !! markup that "
        "draws an axis label in two font sizes with a super- or subscript baseline. The "
        "parse is gated at :2898-2899 and no label the three profile rows build contains "
        "either marker"),
    "smallfont": (
        "ij.gui.Plot's scFontMedium, :2507 -- scFont derived at ten twelfths of its size, "
        "11.67 px at the default 14, which :2538-2541 and :2659-2664 switch the axis "
        "numbers to when the widest of them does not fit the space between two grid lines. "
        "src/pyfiji/ij1/glyph_pixels.txt is keyed on an INTEGER size and has no fractional "
        "row, so this raises rather than drawing at 11 or 12 -- #18's rule that a missing "
        "row is not the nearest one, reached from a size ij1 computes rather than one a "
        "caller asked for. None of the 112 cases of plot-reference.tsv gets here"),
    "scale": (
        "ij.gui.Plot's high-resolution scale -- makeHighResolution:1757-1786 and the "
        "scale!=1 arm of scFont:1892-1895, which derives every font at a fractional size. "
        "ADR 0001 pins the GUI scale at 1.0 and Plot.scale is 1.0f for every plot this "
        "port can build, so sc() is a rounding and scFont is the identity"),
    "stack": (
        "ij.gui.PlotVirtualStack, which Plot.addToStack:1671-1678 appends to and "
        "getStack:1686 hands back. Plot.show:1636-1640 takes a different exit when it is "
        "non-null and so does getImagePlus:1560-1568; nothing but addToStack writes it"),
    "frozen": (
        "ij.gui.Plot's frozen state -- setFrozen:1706-1721, which is PlotWindow's More > "
        "Freeze item and makes update_image a no-op. pp.is_frozen is false on every plot "
        "built here and the field is kept so that a reader of update_image's guard sees "
        "the same two terms ij1 has"),
}


def _refuse(key: str):
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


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


def _java_round(v: float) -> int:
    """`Math.round(double)` — `floor(v + 0.5)`, which is not Python's banker's `round`."""
    return int(math.floor(v + 0.5))


#: `Integer.MAX_VALUE`, which is what `(int)` of an infinite double saturates to.
_MAX_INT = 2147483647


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
        self.shape = shape
        self.line_width = line_width
        self.color = color
        self.color2 = color2
        self.label = label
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
            self.font_family, _style, self.font_size = font

    def get_font(self):                                       # :4377-4381
        return self.font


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
        """`:1892-1895` — the identity at scale 1, which ADR 0001 pins it at."""
        if self.scale != 1:
            _refuse("scale")
        return font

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
        if y_error_bars is not None:
            _refuse("shapes")
        obj = PlotObject(PlotObject.XY_DATA, x, y, shape, self.current_line_width,
                         self.current_color, self.current_color2, label)
        if self.object_to_replace >= 0:                       # :767-770
            self.all_plot_objects[self.object_to_replace] = obj
        else:
            self.all_plot_objects.append(obj)
        self.object_to_replace = -1                           # :771
        if self.plot_drawn:                                   # :772
            self.update_image()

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
        if all_min_max[0] == big and all_min_max[1] == -big:  # :2197-2200
            all_min_max[0] = self.default_min_max[0]
            all_min_max[1] = self.default_min_max[1]
        if all_min_max[2] == big and all_min_max[3] == -big:  # :2201-2204
            all_min_max[2] = self.default_min_max[2]
            all_min_max[3] = self.default_min_max[3]
        return all_min_max

    def _get_min_and_max_of(self, all_min_max, enlarge_range, obj,
                            axis_range_flags) -> None:
        """`:2227-2263`, the `XY_DATA` arm."""
        inverted_x = self.current_min_max[1] < self.current_min_max[0]
        inverted_y = self.current_min_max[3] < self.current_min_max[2]
        if obj.type != PlotObject.XY_DATA:
            _refuse("shapes")
        if (axis_range_flags & X_RANGE) != 0:                 # :2231-2241
            suggested = 0
            if obj.shape not in (LINE, FILLED) or obj.y_e_values is not None:
                suggested = ALWAYS_ENLARGE
            self._min_max_axis(all_min_max, enlarge_range, suggested, 0, obj.x_values,
                               obj.x_e_values, inverted_x)
            if obj.shape in (BAR, SEPARATED_BAR):
                _refuse("shapes")
        if (axis_range_flags & Y_RANGE) != 0:                 # :2242-2252
            suggested = 0
            if obj.shape == DOT or obj.x_e_values is not None:
                suggested = ALWAYS_ENLARGE
            elif obj.shape not in (LINE, FILLED):
                suggested = USUALLY_ENLARGE
            self._min_max_axis(all_min_max, enlarge_range, suggested, 2, obj.y_values,
                               obj.y_e_values, inverted_y)
            if obj.shape in (BAR, SEPARATED_BAR):
                _refuse("shapes")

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
            if log_axis:
                _refuse("log")
            rng = min_max[a + 1] - min_max[a]
            tmp_min = min_max[a] - 0.015 * rng
            if self.enlarge_range[a] == USUALLY_ENLARGE:      # :2336-2337
                min_max[a] = 0 if tmp_min * min_max[a] <= 0 else tmp_min
            elif self.enlarge_range[a] == ALWAYS_ENLARGE:     # :2338-2339
                min_max[a] = tmp_min
            tmp_max = min_max[a + 1] + 0.015 * rng
            if self.enlarge_range[a + 1] == USUALLY_ENLARGE:  # :2341-2342
                min_max[a + 1] = 0 if tmp_max * min_max[a + 1] <= 0 else tmp_max
            elif self.enlarge_range[a + 1] == ALWAYS_ENLARGE:  # :2343-2344
                min_max[a + 1] = tmp_max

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
            if log_axis:
                _refuse("log")
            if (i == 0 and not self._simple_x_axis()) \
                    or (i == 2 and not self._simple_y_axis()):            # :2071
                min_gridspacing = MIN_X_GRIDSPACING if i == 0 else MIN_Y_GRIDSPACING
                frame_size = self.frame_width if i == 0 else self.frame_height
                # `Tools.getNumberFromList(pp.frame.options, "xinterval=")` is NaN for the
                # `null` options string every plot here carries, so `:2075-2080`'s
                # user-interval arm is skipped whole and the automatic one always runs.
                step = abs((self.current_min_max[i + 1] - self.current_min_max[i])
                           * max(1.0 / self.max_intervals,
                                 np.float32(self.sc(min_gridspacing)) / frame_size
                                 + (0.02 if self.max_intervals > 12 else 0.06)))  # :2082
                step = nice_number(step)                      # :2084
                self.steps[i // 2] = step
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

    # -- scaling -----------------------------------------------------------
    def scale_x_to_pxl(self, x: float) -> float:              # :1815-1824
        if self.x_min == self.x_max:
            if x == self.x_min:
                return float(self.x_base_pxl)
            return float("inf") if x > self.x_min else float("-inf")
        if self.log_x_axis:
            _refuse("log")
        return self.x_base_pxl + (x - self.x_min) * self.x_scale

    def scale_y_to_pxl(self, y: float) -> float:              # :1828-1837
        if self.y_min == self.y_max:
            # `:1830` tests `y == xMin` where every other line in the pair tests `yMin`.
            # Transcribed as written: it is reachable only for a plot whose y range is zero,
            # which this port cannot build from the three profile rows, and *correcting* it
            # would be inventing a branch ij1 does not have.
            if y == self.x_min:
                return float(self.y_base_pxl)
            return float("inf") if y > self.y_min else float("-inf")
        if self.log_y_axis:
            _refuse("log")
        return self.y_base_pxl - (y - self.y_min) * self.y_scale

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
        # `Tools.getNumberFromList(options, "addhspace=")` is NaN for a null options string
        # and `(int)NaN` is 0 in Java, so `:2025-2026`'s user space is zero on every plot
        # this port builds.
        add_h_space = add_v_space = 0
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

    @staticmethod
    def _non_null_font(font1, font2):                         # :2353-2361
        if font1 is not None:
            return font1
        if font2 is not None:
            return font2
        return None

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
            _refuse("legend")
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
        if obj.type != PlotObject.XY_DATA:                    # :3078-3205, :3242-3244
            if obj.type == PlotObject.LEGEND:
                _refuse("legend")
            _refuse("shapes")
        value = image_processor.color_value(self.ip, obj.color)             # :3024
        width = self.sc(obj.line_width)                       # :3025
        n_points = min(len(obj.x_values), len(obj.y_values))  # :3030
        if obj.shape in (BAR, SEPARATED_BAR, FILLED):         # :3032-3038
            _refuse("shapes")
        if obj.y_e_values is not None or obj.x_e_values is not None:        # :3042-3045
            _refuse("shapes")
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
        """`:3052-3053` and `:3068-3069` — the same four terms, spelled twice in ij1.

        A point is drawn when neither coordinate is NaN and, on a log axis, when the
        coordinate that axis is log of is positive. Both log flags are false for every plot
        this port draws, so the test reduces to the two NaNs — and it is written whole
        because the pair of conditions is what decides whether a marker is *missing* or
        *at zero*, which a reader of a gap in a plot has no other way to tell.
        """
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
            _refuse("shapes")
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
        """`:2499-2797` — grid lines, ticks, numbers and the two axis labels.

        Three of its five blocks are refused by name and the two that run are the ones a
        default linear plot takes. The structure is kept whole — the x block, the y block,
        the simple-axis min/max block and the two label blocks in ij1's order — because the
        y block's `max_num_width` is read by the *label* block 130 lines later and reordering
        them would lose it.
        """
        if self.ip is None:                                   # :2501-2502
            return
        if self.pp.x_label.label.startswith("{") or self.pp.y_label.label.startswith("{"):
            _refuse("categories")                             # :2503-2504
        sc_font_size = self.sc_font(self.pp.frame.get_font())[2]            # :2506
        ascent, _descent, _leading, height = self._font_metrics(sc_font_size)  # :2510-2511
        font_ascent = ascent
        base_size = sc_font_size

        # ---  A l o n g   X   A x i s  ---  :2513-2617
        y_of_x_axis_numbers = (self.top_margin + self.frame_height + height * 5 // 4
                               + self.sc(2))                  # :2514
        if self.has_flag(X_NUMBERS | (X_LOG_TICKS if not self.log_x_axis
                                      else (X_TICKS | X_MINOR_TICKS)) + X_GRID):  # :2515
            major_ticks = self.has_flag(X_TICKS)              # :2517
            minor_ticks = self.has_flag(X_MINOR_TICKS)        # :2518
            step = steps[0]                                   # :2520
            i1 = _java_cast_int(_jceil(
                _java_div(min(self.x_min, self.x_max), step) - 1e-10))        # :2521
            i2 = _java_cast_int(_jfloor(
                _java_div(max(self.x_min, self.x_max), step) + 1e-10))        # :2522
            digits = get_digits(self.x_min, step, 7, 0, n2=self.x_max)        # :2524
            y1 = self.top_margin                              # :2525
            y2 = self.top_margin + self.frame_height          # :2526
            if self.x_min == self.x_max:                      # :2527-2532
                if self.has_flag(X_NUMBERS):
                    s = _d2s(self.x_min, get_digits(self.x_min, 0.001 * self.x_min, 5, 0))
                    self._draw_string(s, self.x_base_pxl - self._string_width(
                        s, base_size) // 2, y_of_x_axis_numbers, base_size)
            else:
                if self.has_flag(X_NUMBERS):                  # :2534-2542
                    w1 = self._string_width(_d2s(self.current_min_max[0], digits),
                                            base_size)
                    w2 = self._string_width(_d2s(self.current_min_max[1], digits),
                                            base_size)
                    if max(w1, w2) > abs(step * self.x_scale) - self.sc(8):
                        _refuse("smallfont")
                for i in range(0, (i2 - i1) + 1):             # :2544-2582
                    v = (i + i1) * step
                    x = _java_round((v - self.x_min) * self.x_scale) + self.left_margin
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
                        if digits < 0:
                            _refuse("log")
                        s = _d2s(v, digits)
                        self._draw_string(s, x - self._string_width(s, base_size) // 2,
                                          y_of_x_axis_numbers, base_size)
                if minor_ticks:                               # :2584-2597
                    mstep = nice_number(step * 0.19)
                    minor_per_major = _java_div(step, mstep)
                    if abs(minor_per_major - _java_round_nan(minor_per_major)) > 1e-10:
                        mstep = step / 4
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

        # ---  A l o n g   Y   A x i s  ---  :2618-2744
        max_num_width = 0                                     # :2620
        x_number_right = (self.left_margin - self.sc(2)
                          - self._string_width("0", sc_font_size) // 2)      # :2621
        rect = image_processor.get_string_rect(self.ip, "0169", int(sc_font_size), STYLE,
                                               True, FAMILY)                 # :2622
        y_number_offset = -rect[1] - rect[3] // 2             # :2623
        base_size = sc_font_size
        if self.has_flag(Y_NUMBERS | (Y_LOG_TICKS if not self.log_y_axis
                                      else (Y_TICKS | Y_MINOR_TICKS)) + Y_GRID):  # :2624
            major_ticks = self.has_flag(Y_TICKS)              # :2627
            minor_ticks = self.has_flag(Y_MINOR_TICKS)        # :2628
            step = steps[1]                                   # :2630
            i1 = _java_cast_int(_jceil(
                _java_div(min(self.y_min, self.y_max), step) - 1e-10))        # :2631
            i2 = _java_cast_int(_jfloor(
                _java_div(max(self.y_min, self.y_max), step) + 1e-10))        # :2632
            digits = get_digits(self.y_min, step, 5, 0, n2=self.y_max)        # :2634
            x1 = self.left_margin                             # :2635
            x2 = self.left_margin + self.frame_width          # :2636
            if self.y_min == self.y_max:                      # :2637-2643
                if self.has_flag(Y_NUMBERS):
                    s = _d2s(self.y_min, get_digits(self.y_min, 0.001 * self.y_min, 5, 0))
                    max_num_width = self._string_width(s, base_size)
                    self._draw_string(s, x_number_right,
                                      self.y_base_pxl + font_ascent // 2 + self.sc(1),
                                      base_size, RIGHT)
            else:
                digits_for_width = digits                     # :2645
                if digits_for_width < 0:                      # :2646-2649
                    _refuse("log")
                str1 = _d2s(self.current_min_max[2], digits_for_width)       # :2650
                str2 = _d2s(self.current_min_max[3], digits_for_width)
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
                    if self.has_flag(Y_GRID):                 # :2685-2689
                        self.ip = image_processor.draw_line(self.ip, x1, y, x2, y, grid)
                    if major_ticks:                           # :2690-2693
                        self.ip = image_processor.draw_line(
                            self.ip, x1, y, x1 + self.sc(self.tick_length), y, black)
                        self.ip = image_processor.draw_line(
                            self.ip, x2, y, x2 - self.sc(self.tick_length), y, black)
                    if self.has_flag(Y_NUMBERS):              # :2694-2705
                        if digits < 0:
                            _refuse("log")
                        s = _d2s(v, digits)
                        w = self._string_width(s, base_size)
                        self._draw_string(s, x_number_right, y + y_number_offset,
                                          base_size, RIGHT)
                        max_num_width = max(max_num_width, w)
                if minor_ticks:                               # :2708-2722
                    mstep = nice_number(step * 0.19)
                    minor_per_major = _java_div(step, mstep)
                    if abs(minor_per_major - _java_round_nan(minor_per_major)) > 1e-10:
                        mstep = step / 4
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
        x_label_font = self.pp.x_label.get_font()             # :2778
        label_size = sc_font_size if x_label_font is None else self.sc_font(
            x_label_font)[2]
        x_label = self.string_to_pixels(x_label_to_draw, label_size)         # :2779
        if x_label is not None:                               # :2780-2784
            xpos = self.left_margin + (self.frame[2] - x_label.width) // 2
            ypos = y + int(sc_font_size) // 3
            self.ip = image_processor.insert(self.ip, x_label, xpos, ypos)
        y_label_font = self.pp.y_label.get_font()             # :2787
        label_size = sc_font_size if y_label_font is None else self.sc_font(
            y_label_font)[2]
        y_label = self.string_to_pixels(y_label_to_draw, label_size)         # :2788
        if y_label is not None:                               # :2789-2795
            y_label = image_processor.rotate_left(y_label)
            x_right_of_y_label = x_number_right - max_num_width - self.sc(2)
            xpos = x_right_of_y_label - y_label.width - self.sc(2)
            ypos = self.top_margin + (self.frame[3] - y_label.height) // 2
            self.ip = image_processor.insert(self.ip, y_label, xpos, ypos)

    def string_to_pixels(self, label, size):
        """`:2871-2973`, the plain arm — **an axis label is rasterised into its own
        ByteProcessor and then inserted, not drawn in place.**

        The box is `width*2` by `height*3` with the baseline two heights down, and the crop
        is the string's own bounds shifted by that baseline, so what comes back is the ink
        box and nothing else. That matters for the y label, which `:2790` then rotates:
        rotating the drawn box rather than the ink box would put the label in the wrong
        column by however much white space the font left above the cap height.

        Returns `None` for a zero-size box (`:2877-2879`), which is what an empty axis
        label gives and what `:2780` and `:2789` test.
        """
        if "^^" in label or "!!" in label:                    # :2898-2899
            _refuse("superscript")
        rect = image_processor.get_string_rect(self.ip, label, int(size), STYLE, True,
                                               FAMILY)        # :2873
        ww = rect[2] * 2                                      # :2874
        hh = rect[3] * 3                                      # :2875
        y0 = rect[3] * 2                                      # :2876
        if ww <= 0 or hh <= 0:                                # :2877-2879
            return None
        box = Plane(np.full((hh, ww), np.uint8(255), np.uint8), GRAY8)       # :2880-2883
        # `:2885-2888`'s `setAntialiasedText(pp.antialiasedText)` and the inverted-LUT arm;
        # the flag is then set again by `:2889`'s `setFont(bigFont)`, which is where the
        # `size>=14` rule decides it for every plot at the default size.
        box, _cy = image_processor.draw_string(box, label, 0, y0, int(size), STYLE, True,
                                               BLACK, LEFT, FAMILY)          # :2901
        crop_rect = (rect[0], rect[1] + y0, rect[2], rect[3])  # :2902-2903
        return image_processor.crop(box, image_processor.set_roi(box, crop_rect))  # :2904-2906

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

    def get_image_plus(self) -> ImagePlus:
        """`:1559-1582` — draws if it has not, **redraws if it has**, then wraps.

        The redraw at `:1570` is why `Plot.show()` can be called on a plot somebody already
        asked for a processor from and get the same pixels: `update_image` is
        `get_blank_processor` plus `draw_contents`, and both are idempotent.
        """
        if self.stack is not None:                            # :1560-1567
            _refuse("stack")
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

        if self.stack is not None:                            # :1636-1640
            _refuse("stack")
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


def _d2s(n, decimal_places):
    """`IJ.d2s`, imported at call time.

    `ij1/ij.py` pulls in `prefs` at import and `prefs.load` has to have run first
    (`histogram_plot._deferred`'s reason, the same one), so this module cannot name it at
    the top.
    """
    from pyfiji.ij1.ij import d2s
    return d2s(n, decimal_places)
