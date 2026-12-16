"""TRANSCRIPTION — ij/plugin/SurfacePlotter.java, and `Analyze ▸ Surface Plot...`.

468 lines, eight methods, ten statics — and the row's one committed reference cell is the
arm a click never takes. For [#407](https://github.com/aseeber/PyFiji/issues/407);
findings in `docs/wayfinder/surface-plotter-rows.md`.

    run(arg)                          the guards, the dialog, setupDialog, the show  :42-94
    showDialog()                      one numeric field, seven checkboxes, two clamps :96-126
    makeSurfacePlot(ip)               the whole plot: resize, strip, occlude, blit    :128-261
    drawAndLabelAxis(ip, ip2, roi)    the three labels — and the row's refusal        :263-321
    drawAxis(ip, x1,y1,x2,y2, ...)    the trig, three lines and a rotated caption     :323-365
    drawString(ip, s, a)              the caption's own scratch processor             :367-406
    clearAboveProfile(ipProfile, ...) the silhouette, written as white                :408-418
    trimPlot(plot, maxTrim)           the single-image crop, and its `if (trim>10)`   :420-434
    fixLut(ip)                        0 and 255 reserved, on a non-grey LUT           :437-465

THE COMMITTED CELL IS THE ARM A CLICK NEVER TAKES, AND IT IS THE ARM PyFiji CAN BUILD
=====================================================================================

`docs/wayfinder/command-effects.tsv:358` is this row driven by a running Fiji, and
`docs/wayfinder/recorded-defaults.md:117` is the same row's **click** recorded by ij1's own
Recorder. They disagree, and this is one of the twelve rows where that document says
`diverges` — *"the committed cell describes a behaviour a click does not produce"*:

    the click                 polygon=100 shade draw_axis smooth
    the reference's arm       polygon=100                            (and one plane)

The whole of the difference is `GenericDialog.getNextBoolean` (`:1340-1354`), which reads
the widget's state and **discards it**, answering `isMatch(options, key+" ")` — so
`command_effects.js`' one options string left **every one of this dialog's seven
checkboxes false**, and `IJ.setupDialog`'s `macroOptions!=null` arm (`IJ.java:1262-1267`)
took one plane of the stack rather than all seventeen.

That arm is the one this port reaches end to end. With `Shade`, `Draw_Axis` and `Smooth`
all clear there is no grayscale ramp, no `ImageProcessor.smooth` and — decisively — no
`drawString`: the plot is a resize, a profile strip and 87 transparent blits, and every
one of those is arithmetic PyFiji has. **Both digests reproduce.**

    specimen a   64x64x17  8-bit   roi 32,32,16,16   530x585   img.px=2763e139
    specimen b   96x64x16  16-bit  roi 32,32,16,16   530x585   img.px=a5482858

`tests/test_surface_plotter.py` rebuilds each specimen from `command_effects.js`'
arithmetic recipe (`:1922-1955`), drives this module, and SHA-256s the result exactly as
`stackDigest` does (`:1212-1218`, first four bytes). Those two cells were taken on a
running Fiji months before this module existed and nothing about them can be fitted to.

**And the click's arm is the one that refuses**, which is what makes this a
`NeedsMechanism` row rather than a built one: `Draw_Axis` is ticked by default
(`:22`, `showAxis=true`), so `drawAndLabelAxis:303` reaches `ImageProcessor.drawString`.

THE FIRST `drawString` THIS CLASS EXECUTES IS THE ONE THAT DOES NOTHING
=======================================================================

`drawAndLabelAxis` draws the z-axis first (`:279`) and its caption is
`cal.getValueUnit()` — *"Gray Value"* on an uncalibrated image, which `:276-277` rewrites
to the **empty string**. `drawAxis` hands that to the `drawString` helper at `:349`, which
builds a scratch processor for it at `:390` and calls `ipText.drawString("", …)` at
`:396` — and `ImageProcessor.drawString(String)` is

    if (s==null || s.equals("")) return;                       ImageProcessor.java:1425

a guard **above** `setupFontMetrics`, so nothing is rasterised and nothing is owed. The
scratch processor is `tW` by `ipH`, and for an empty string `ipH` is 0: a zero-row
`ByteProcessor` that `:362`'s blit then declines through `Rectangle.intersects`. So the
class's first `drawString` is transcribable in full, and the refusal is the **second** —
`:303`'s `ip2.drawString(s, …)` for the z-axis maximum, `"255.0"` on an 8-bit image.

That ordering is why `draw_axis` and `_label_box` below are built rather than named: the
row executes both, once, before it stops.

TWO FONT METRICS IN FOUR LINES, AND ONE OF THEM IS THE WRONG PROCESSOR'S
========================================================================

`:301-306` is

    s = String.valueOf( (double) Math.round(max*10)/10);
    w =  ip.getFontMetrics().stringWidth(s);                   // ip, the resized selection
    h =  ip.getFontMetrics().getHeight();
    ip2.drawString(s, (int) p1x-18-w, (int) p1y-255 +h/2);
    s = String.valueOf( (double) Math.round(min*10)/10);
    w =  ip2.getFontMetrics().stringWidth(s);                  // ip2, the plot

`:264` set the 14 px `SansSerif` font on **`ip2`**. `ip` never had one, so its
`getFontMetrics` answers `ImageProcessor.font`'s default — `IJ.font12`, 12 px — and the
**maximum** label is positioned with a width and a height measured in a font it is not
drawn in, while the **minimum** label one line below is positioned with `ip2`'s. Measured
in `docs/wayfinder/surface-plotter-reference.tsv`'s `metrics` group: `"255.0"` is 31 px at
12 px and 36 px at 14 px, so the two labels are left-aligned five pixels apart on a
default 8-bit click. Recorded rather than repaired — `:302`'s `h` is read from `ip` and
used for *both* labels, so a transcription that tidied `:301` would have to decide about
`:302` as well, and neither is this port's decision to take.

THE FLAG THE RESIZE DOES NOT DROP, AND WHY IT COSTS NOTHING
============================================================

`:144` is `ip.setInterpolate(!oneToOne)` and `:145` replaces `ip` with `ip.resize(...)`,
which reads like the flag is thrown away one statement after it is set. It is not:
`ByteProcessor.createProcessor:141` is `ip2.setInterpolationMethod(interpolationMethod)`
and `setInterpolationMethod:1004` assigns `interpolate` with it, so `:216`'s `getLine`
takes `ImageProcessor.java:1126-1130`'s **interpolated** arm on the shipped default.

It cannot tell. `getLine(0, row, width-1, row)` makes `n` exactly `width-1` and `xinc`
exactly 1.0, so every sample lands on an integer coordinate where the bilinear gather is
the pixel itself. Measured both ways over all 87 rows of the harness arm's resized
selection and over four shapes in the reference's `line` group: the three axis-aligned
cases agree cell for cell and the diagonal does not. Transcribed as the flag rather than
as the shortcut, because the equality is a property of this call and not of the method.

NOT TRANSCRIBED
===============

Three sites, all of them at or below `:303`, and `MENU_GAPS` names only the first:

    label    :303, :306, :313, :319   ImageProcessor.drawString   the row's refusal
    text     :396                     ImageProcessor.drawString   the caption, for a
                                                                  non-empty string
    stacks   :63-82                   IJ.setupDialog's DOES_STACKS arm

`ij.setup_dialog` already refuses `:57` by name when a **stack** is in front — *"a modal
three-button message box PyFiji has no host for"* — and that refusal is reached before
this one on that input. It is not what `MENU_GAPS` names, for the reason the module
docstring of `ij1/ij.py` gives about its own arms: a single-plane image takes `:1293`'s
return instead and the row goes on to the axis. `java.awt.Graphics2D's own rasterisation`
is owed on **every** input; the message box is owed on some. The alternative ruling and
what would overturn this one are in `docs/wayfinder/surface-plotter-rows.md` §7.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import (
    blitter,
    fonts,
    ij as ij_module,
    image_plus,
    image_processor,
    lut,
    plugin_filter,
    window_manager,
)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import java_int_cast
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.shortfall import NotTranscribed

#: `java.awt.Color.black` and `Color.white`, the two `drawAndLabelAxis:265-268` and
#: `drawAxis:324-327` choose between on `blackFill` — and `:358`'s `setTransparentColor`
#: takes the **opposite** one of the same pair, which is the whole of how a caption's
#: background is made not to copy.
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

#: `IJ.font12`, which is `ImageProcessor.font`'s initialiser (`ImageProcessor.java:120`)
#: and therefore the size `getFontMetrics` answers on a processor nothing has called
#: `setFont` on. `drawAndLabelAxis:301-302` reads the metrics off exactly such a
#: processor; `FONT_SIZE` above is the one `:264` installed on the other.
IJ_FONT12 = 12

#: `:15` — `static final int fontSize = 14`, the size `drawAndLabelAxis:264` puts on the
#: plot and the one `_label_box` puts on every caption. `SansSerif PLAIN`, `:264`/`:391`.
FONT_SIZE = 14

#: `:31` and `:33` — the two view angles, both `double` fields with initialisers and
#: **neither reachable from the dialog**: `:95-97` are three commented-out
#: `addNumericField` calls, so `Plot Width`, `Angle` and the 35 degrees below have been
#: dialog-less since whenever those lines were commented out. `plotWidth` at `:17` is a
#: `static` and the other two are not, which is the only trace left of that difference.
ANGLE_IN_DEGREES = 35.0
ANGLE2_IN_DEGREES = 15.0

#: `:36` — `yinc2 = Math.sin(angle2)`, computed once in the field initialiser and read in
#: four places: the strip's height (`:160`), the ramp's shear (`:193`), the silhouette's
#: slope (`clearAboveProfile`) and the wireframe's (`:229`). One number, and it is the
#: whole of the plot's obliqueness.
YINC2 = math.sin((ANGLE2_IN_DEGREES / 360.0) * 2.0 * math.pi)

# ---------------------------------------------------------------------------
# `:17-26` — ten statics. `plotWidth` and `polygonMultiplier` carry values; the
# seven booleans are the dialog's seven checkboxes and `firstTime` is a latch.
#
# `docs/wayfinder/static-writers.tsv:25-27` is the measured census of what a driven
# row does to them: `showAxis`, `showGrayscale` and `smooth` each go `true -> false`
# under the harness's arm and the other four are already false, so three of the ten
# move and the census calls all three *"confined to its own row"* — nothing else in
# ij1 reads a `SurfacePlotter` static.
# ---------------------------------------------------------------------------
plot_width = 350                     # :17, `static int`
polygon_multiplier = 100             # :18
one_to_one = False                   # :19
first_time = True                    # :20
show_wireframe = False               # :22
show_grayscale = True                # :23
show_axis = True                     # :24
white_background = False             # :25
black_fill = False                   # :26
smooth = True                        # :27


def reset_statics():
    """Back to the ten declarations, for a test that must not inherit another's dialog.

    `stack_labeler.reset_statics`' contract. ij1 has no such method — the statics live
    for the session — so this is PyFiji's seam and not a transcription, and it is named
    after what it does rather than after anything in the Java.
    """
    global plot_width, polygon_multiplier, one_to_one, first_time
    global show_wireframe, show_grayscale, show_axis, white_background
    global black_fill, smooth
    plot_width = 350
    polygon_multiplier = 100
    one_to_one = False
    first_time = True
    show_wireframe = False
    show_grayscale = True
    show_axis = True
    white_background = False
    black_fill = False
    smooth = True


#: The mechanism each site waits on. `stack_labeler.NOT_TRANSCRIBED`'s shape, and
#: `MENU_GAPS` below is derived from it so the class door and the row door cannot say
#: different sentences.
#:
#: **Three keys and one of them is the row's.** Only `label` is in `MENU_GAPS`:
#: `tests/test_command_registry.py`'s
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires *exactly one* entry
#: of `command_survey.MECHANISM_NAMES` to match each live sentence, and `label` and `text`
#: would both match `java.awt.Graphics2D's own rasterisation` if they were both rows.
#: `text` is the same statement reached from a different caller and is declared for
#: `profile_plot.MIN_WIDTH`'s reason — a reader finding a bare `return` at `:396` would
#: have to guess whether the absence had been read. `stacks` names the arm `:57`'s
#: `PlugInFilter.DONE` test guards and is not a mechanism of this class at all.
#:
#: **One key where there were three.** `label` and `text` both named
#: `ImageProcessor.drawString`, at `:303` and at `:396`, and
#: [#563](https://github.com/aseeber/PyFiji/issues/563) paid both.
#:
#: `text` was first **rewritten** rather than retired, under #549's rule that a refusal
#: whose stated obstacle has been removed must state the obstacle that is left: with the
#: rasteriser built, its one site stopped at `ColorBlitter.COPY_TRANSPARENT` instead. That
#: sentence lived for about an hour. Ungating `surface_plotter_survey`'s three `Draw_Axis`
#: cases ran a pseudo-coloured specimen straight into it, and the obstacle turned out to be
#: **one `np.where`** -- `blitter.color_blit`'s copy block already had the shape and the
#: mode was simply still in `COLOR_REFUSED`. So the rewritten sentence was correct, useful
#: for exactly as long as it took to drive it, and is gone too. The lesson is the one #561
#: wrote down: a refusal's third obstacle can be one statement away, and only running the
#: row finds out which.
#: All named refusals in `SurfacePlotter` are now transcribed (`stacks` retired; only
#: `_fm_width`'s missing-advance-row guard remains).
NOT_TRANSCRIBED: dict[str, str] = {}


# ---------------------------------------------------------------------- the dialog
def show_dialog() -> bool:
    """showDialog, SurfacePlotter.java:96-126 — one numeric field, seven checkboxes.

        gd.addNumericField("Polygon Multiplier (10-200%):", polygonMultiplier, 0);
        gd.addCheckbox("Draw_Wireframe", showWireframe);
        gd.addCheckbox("Shade", showGrayscale);
        gd.addCheckbox("Draw_Axis", showAxis);
        gd.addCheckbox("Source Background is Lighter", whiteBackground);
        gd.addCheckbox("Fill Plot Background with Black", blackFill);
        gd.addCheckbox("One Polygon Per Line", oneToOne);
        gd.addCheckbox("Smooth", smooth);

    **The label says 10-200 and the clamp says 10-400** (`:123-124`), so a macro asking
    for `polygon=300` gets 300 and a reader of the dialog is told it cannot. Both numbers
    are ij1's and neither is repaired here.

    **Two of the seven labels carry an underscore and five do not**, which is what decides
    the macro key: `Macro.trimKey` stops at the first space, so `Draw_Wireframe` and
    `Draw_Axis` are the keys `draw_wireframe` and `draw_axis` while
    `Source Background is Lighter` is `source`, `Fill Plot Background with Black` is
    `fill`, `One Polygon Per Line` is `one` and `Shade`/`Smooth` are themselves. That is
    why `recorded-defaults.md:117`'s recorded click is `polygon=100 shade draw_axis
    smooth` — four keys for seven boxes, three of them clear.

    `:121-122`'s `if (showWireframe && !showGrayscale) blackFill = false;` is a **third**
    write to a static after the seven reads, and it is the only one that is not a
    `getNext*`: an unshaded wireframe cannot also have a black fill, whatever the box
    said.
    """
    global polygon_multiplier, show_wireframe, show_grayscale, show_axis
    global white_background, black_fill, one_to_one, smooth

    gd = GenericDialog("Surface Plotter")                            # :97
    # `:98-99` are two commented-out `addNumericField` calls — Plot Width and Angle.
    # Named rather than transcribed as nothing, because the two fields they would have
    # carried are live statics this class still reads, and `:111-112` are their two
    # commented-out readers.
    gd.add_numeric_field("Polygon Multiplier (10-200%):",            # :100
                         polygon_multiplier, 0)
    gd.add_checkbox("Draw_Wireframe", show_wireframe)                # :101
    gd.add_checkbox("Shade", show_grayscale)                         # :102
    gd.add_checkbox("Draw_Axis", show_axis)                          # :103
    gd.add_checkbox("Source Background is Lighter", white_background)  # :104
    gd.add_checkbox("Fill Plot Background with Black", black_fill)   # :105
    gd.add_checkbox("One Polygon Per Line", one_to_one)              # :106
    gd.add_checkbox("Smooth", smooth)                                # :107
    gd.show_dialog()                                                 # :108
    if gd.was_canceled:                                              # :109
        return False                                                 # :110
    polygon_multiplier = java_int_cast(gd.get_next_number())         # :113
    show_wireframe = gd.get_next_boolean()                           # :114
    show_grayscale = gd.get_next_boolean()                           # :115
    show_axis = gd.get_next_boolean()                                # :116
    white_background = gd.get_next_boolean()                         # :117
    black_fill = gd.get_next_boolean()                               # :118
    one_to_one = gd.get_next_boolean()                               # :119
    smooth = gd.get_next_boolean()                                   # :120
    if show_wireframe and not show_grayscale:                        # :121
        black_fill = False                                           # :122
    if polygon_multiplier > 400:                                     # :123
        polygon_multiplier = 400
    if polygon_multiplier < 10:                                      # :124
        polygon_multiplier = 10
    return True                                                      # :125


# ------------------------------------------------------------------- the plot itself
class Corners:
    """`p1x`..`p3y`, `:37-39` — six `double` fields `makeSurfacePlot` writes and only
    `drawAndLabelAxis` reads.

        p1x, p1y   left bottom corner
        p2x, p2y   center bottom corner
        p3x, p3y   right bottom corner

    ij1 keeps them on the instance and computes them **inside the `showAxis` guard**
    (`:168-179`), so on an unticked *Draw_Axis* they hold whatever the previous plot left
    — a leak with no reader, because the only reader is under the same guard. Returned
    beside the pixels here rather than stored, so a caller who did not ask for an axis
    gets `None` and cannot read a stale corner by accident.
    """

    __slots__ = ("p1x", "p1y", "p2x", "p2y", "p3x", "p3y")

    def __init__(self, p1x, p1y, p2x, p2y, p3x, p3y):
        self.p1x, self.p1y = p1x, p1y
        self.p2x, self.p2y = p2x, p2y
        self.p3x, self.p3y = p3x, p3y

    def as_tuple(self):
        return (self.p1x, self.p1y, self.p2x, self.p2y, self.p3x, self.p3y)


def clear_above_profile(ip_profile: Plane, profile, width: int, yinc2: float) -> Plane:
    """clearAboveProfile, SurfacePlotter.java:408-418 — the silhouette, written as 255.

        double ydelta = 0.0;
        int height = ipProfile.getHeight();
        for(int x=0; x<width; x++) {
            ydelta += yinc2;
            int top = height - (int)(profile[x]+ydelta);
            for (int y=0,index=x; y<top; y++, index+=width)
                pixels[index] = (byte)255;
        }

    Everything **above** each column's profile value becomes 255, which is
    `ByteBlitter`'s default `transparent` — so the blit at `:221` writes the strip's
    remaining rows and leaves the destination alone above them. That is the whole of how
    an oblique plot occludes the rows behind it: there is no depth test anywhere in this
    class, only a colour that does not copy.

    **`ydelta` is a running sum and not `x*yinc2`.** It is incremented *before* the read,
    so column 0 is offset by one `yinc2` and not by zero, and the accumulated `double`
    differs from the product in the last bits — which reaches the pixels through the
    `(int)` truncation on the line below.

    `top` is clamped rather than guarded in ij1: a profile value large enough to make it
    negative simply runs no iterations, and it cannot exceed `height` because `profile`
    and `ydelta` are both non-negative.

    Mutates `ip_profile.pixels` in place, as ij1 writes through `getPixels()`.
    """
    mask = _silhouette_mask(ip_profile.height, profile, width, yinc2)
    np.copyto(ip_profile.pixels[:mask.shape[0], :width], np.uint8(255), where=mask)
    return ip_profile


_YDELTA_CACHE: dict = {}
_ROWS_CACHE: dict = {}


def _ydelta(width: int, yinc2: float):
    """`:410`/`:413`'s running sum, `ydelta += yinc2` `width` times — read-only, memoised.

    The same `np.cumsum` of a constant column as before, so every entry is the
    accumulated `double` and never `x*yinc2`; only the allocation is saved.
    """
    key = (int(width), float(yinc2))
    cached = _YDELTA_CACHE.get(key)
    if cached is None:
        cached = np.cumsum(np.full(key[0], key[1], dtype=np.float64))
        cached.setflags(write=False)
        if len(_YDELTA_CACHE) > 16:
            _YDELTA_CACHE.clear()
        _YDELTA_CACHE[key] = cached
    return cached


def _silhouette_mask(height: int, profile, width: int, yinc2: float):
    """`(rows, width)` bool: `y < top[x]`, the pixels `clearAboveProfile` writes 255 to.

    `rows` is the deepest `top`, not `height`: a row at or below it is False in every column,
    so callers apply the mask to `pixels[:mask.shape[0], :width]`.

    `top = height - (int)(profile[x]+ydelta)` is `:414` unchanged. ij1's `top` is not
    clamped and `y < top` for a negative `top` runs no iterations, which is what the
    comparison below does by itself, so no clip is needed.
    """
    # Rows and `top` are compared in the narrowest integer that holds `0..height`: the
    # comparison is `height*width` elements and its cost is the bytes it reads.
    dtype = np.int16 if height < 32767 else np.int64
    rows = _ROWS_CACHE.get(height)
    if rows is None:
        rows = np.arange(height, dtype=dtype)[:, None]
        if len(_ROWS_CACHE) > 16:
            _ROWS_CACHE.clear()
        _ROWS_CACHE[height] = rows
    # `(int)(profile[x]+ydelta)` — `astype` truncates toward zero, as the cast does.
    top = height - (np.asarray(profile[:width], dtype=np.float64)
                    + _ydelta(width, yinc2)).astype(np.int64)   # :414
    # `rows` is `0..height-1`, so a `top` outside `0..height` answers exactly as its clip.
    top = np.minimum(np.maximum(top, 0), height).astype(dtype)
    # Only the rows above the deepest `top` can be True; the rest are never read.
    return rows[:int(top.max()) if top.size else 0] < top[None, :]


def trim_plot(plot: Plane, max_trim: int) -> Plane:
    """trimPlot, SurfacePlotter.java:420-434 — **only on a single-image source**.

        int background = plot.getPixel(0, 0);
        int trim = maxTrim-5;
        a: for (int y=0; y<(maxTrim-5); y++)
            for (int x=0; x<width; x++)
                if (plot.getPixel(x,y)!=background)
                    {trim = y-5; break a;}
        if (trim>10) { plot.setRoi(0, trim, width, height-trim); plot = plot.crop(); }

    `maxTrim` is `ybase`, the strip's own shear, so the most this can cut is the blank
    band the obliqueness left at the top. Two details decide it:

    * **the labelled break leaves `trim` at `y-5`**, five rows *above* the first
      non-background pixel, and the loop's fall-through value is `maxTrim-5`. So a plot
      whose top band is entirely background is cropped by `ybase-5` and one with ink in
      row 0 is cropped by -5, which fails the `trim>10` test and crops nothing.
    * **`if (trim>10)`, not `if (trim>0)`** — a trim of ten rows or fewer is discarded, so
      a plot can carry up to ten rows of measured blank band that this method found and
      declined to remove.

    `:257`'s guard is `img.getStackSize()==1`, so neither ADR 0014 specimen reaches this
    method: both are stacks, and their 585-row cells are the untrimmed height.
    """
    background = int(plot.pixels[0, 0])                              # :421
    width = plot.width                                               # :422
    height = plot.height                                             # :423
    trim = max_trim - 5                                              # :424
    limit = max_trim - 5                                             # :425
    if limit > 0:
        band = plot.pixels[:min(limit, height), :width]
        hits = np.nonzero(np.any(band != background, axis=1))[0]     # :426-428
        if hits.size:
            trim = int(hits[0]) - 5                                  # :428
    if trim > 10:                                                    # :429
        return image_processor.crop(plot, (0, trim, width, height - trim))  # :430-431
    return plot                                                      # :433


def fix_lut(plane: Plane, table) -> Plane:
    """fixLut, SurfacePlotter.java:437-465 — reserve 0 and 255, on a **non-grey** LUT.

        if(!lut.isGrayscale() && lut.getMapSize() == 256){
            ... every 0 becomes 1 and every 255 becomes 254 ...
            rLUT[0]=gLUT[0]=bLUT[0]=0;  rLUT[255]=gLUT[255]=bLUT[255]=255;
            ip.setColorModel(new IndexColorModel(8, 256, rLUT, gLUT, bLUT));
        }

    So a pseudo-coloured source gets a plot whose palette is its own with the two ends
    **overwritten** — index 0 forced black and index 255 forced white — and every pixel
    that would have landed on one of those two is nudged one step inwards. Black is the
    plot's ink and white is its background (`:209-213`), and this is what stops the LUT
    from claiming either.

    **`ip2` is passed in and the guard is read off `img.createLut()`** (`:252`, `:438`),
    which is the *source* image's colour model and not the plot's. On a grey source the
    whole method is a no-op, which is both ADR 0014 specimens and is why neither cell
    exercises a line of it.

    **`lut.getReds()` hands back the `LookUpTable`'s own array** (`LookUpTable.java:96`),
    so `:455-460` mutate the object `:252` built rather than a copy. Nothing reads it
    again — `:437`'s `isGrayscale` has already been answered — so the leak is invisible,
    and it is transcribed as a copy here because a frozen `Lut` cannot be written through
    and nothing in ij1 depends on the write being seen.

    `table` is the source's `Lut`; returns the plot with its palette installed.
    """
    if table is None or table.is_grayscale() or len(table.palette) != 256:   # :438
        return plane
    px = plane.pixels
    # `:442-446` — `getPixelValue`/`putPixelValue` on a `ByteProcessor` are the raw byte
    # both ways (`ByteProcessor.java:301`, `:390`), so the two comparisons are exact.
    px[px == 0] = 1                                                  # :443
    px[px == 255] = 254                                              # :445
    palette = np.array(table.palette, copy=True)                     # :451-453
    palette[0] = (0, 0, 0)                                           # :455-457
    palette[255] = (255, 255, 255)                                   # :458-460
    return plane.like(px, palette=palette)                           # :462


def geometry(roi_width: int, roi_height: int) -> dict:
    """`:137-179`'s twelve numbers, lifted out so they can be measured.

    `profiler.plot_defaults_dialog`'s seam and its reason: *"a geometry inside a method
    that raises two statements later cannot be measured. Splitting it is what makes the
    claim testable."* Here the raise is further down still — `drawAndLabelAxis:303` — but
    the case is the same one: every number below decides the plot's shape, none of them
    is observable in the returned pixels on its own, and `surface_plotter_reference.js`
    reads all twelve off a live ij1 through reflection.

    The keys are ij1's own local and field names. `corners` is `None` unless `showAxis`,
    which is `:168`'s guard and not a convenience: `p1x`..`p3y` are instance fields ij1
    leaves at the previous plot's values when the box is clear.
    """
    polygons = java_int_cast(plot_width * (polygon_multiplier / 100.0) / 4)   # :138
    if one_to_one:                                                   # :139
        polygons = roi_height                                        # :140
    angle = (ANGLE_IN_DEGREES / 360.0) * 2.0 * math.pi               # :137
    xinc = 0.8 * plot_width * math.sin(angle) / polygons             # :141
    yinc = 0.8 * plot_width * math.cos(angle) / polygons             # :142
    width, height = plot_width, polygons                             # :146-147
    xstart = 10.0                                                    # :157
    if xinc < 0.0:                                                   # :158
        xstart += abs(xinc) * polygons                               # :159
    profile_height = java_int_cast(256 + width * YINC2)              # :160
    ystart = YINC2 * width                                           # :163
    ybase = java_int_cast(ystart + 0.5)                              # :164
    window_width = java_int_cast(plot_width + polygons * abs(xinc) + 20.0)   # :165
    window_height = java_int_cast(profile_height + polygons * yinc + 10.0)   # :166
    corners = None
    if show_axis:                                                    # :168
        xstart += 50 + 20                                            # :169
        ystart += 10                                                 # :170
        window_width += 60 + 20                                      # :171
        window_height += 20                                          # :172
        p1x = xstart                                                 # :173
        p1y = ystart + 255                                           # :174
        p2x = xstart + xinc * height                                 # :175, and its `;;`
        p2y = p1y + yinc * height                                    # :176
        p3x = p2x + width - 1                                        # :177
        p3y = p2y - YINC2 * width                                    # :178
        corners = Corners(p1x, p1y, p2x, p2y, p3x, p3y)
    return {"polygons": polygons, "xinc": xinc, "yinc": yinc, "xstart": xstart,
            "ystart": ystart, "ybase": ybase, "profileHeight": profile_height,
            "windowWidth": window_width, "windowHeight": window_height,
            "corners": corners}


def make_surface_plot(ip: Plane, *, roi, calibration=None, bit_depth: int = 8,
                      stack_size: int = 1, source_range=None, inverted_lut=False,
                      source_lut=None) -> Plane:
    """makeSurfacePlot, SurfacePlotter.java:128-261 — the whole plot in one method.

    `ip` is the **source slice** and `roi` its selection rectangle, which is what ij1
    reads back off `img.getProcessor()` at `:130` rather than off the argument.
    `calibration`, `bit_depth` and `stack_size` are the three things `:251-258` reads off
    `img` and a `Plane` does not carry.

    THE GEOMETRY IS FOUR NUMBERS AND TWO OF THEM ARE THE WINDOW
    ===========================================================
        polygons = (int)(plotWidth*(polygonMultiplier/100.0)/4);   // 87 at the defaults
        xinc = 0.8*plotWidth*Math.sin(angle)/polygons;
        yinc = 0.8*plotWidth*Math.cos(angle)/polygons;
        windowWidth  = (int)(plotWidth + polygons*Math.abs(xinc) + 20.0);
        windowHeight = (int)(ipProfile.getHeight() + polygons*yinc + 10.0);

    At the shipped `Polygon Multiplier` that is 530 by 585 whatever the selection's shape
    — **the plot's size is a function of the dialog and not of the image** — and it is
    why both ADR 0014 specimens, 64x64 and 96x64, produce the same `img.w` and `img.h`.
    The selection decides the *content* through `:145`'s resize to `plotWidth x polygons`
    and nothing else.

    `oneToOne` is the one input that breaks that: `:139-140` replaces `polygons` with
    `roi.height`, so a tall selection makes a tall window. It also turns interpolation off
    at `:144`, which is the point — one polygon per source line means no resampling.

    THE STRIP IS BUILT ONCE AND RESTORED 87 TIMES
    ==============================================
    `ipProfile` is `width` by `(int)(256+width*yinc2)` — 350 by 346 at the defaults — and
    is filled either with the 255-step grey ramp (`:181-194`, sheared by `yinc2` per
    column) or flat 254 (`:196-197`). `:200` snapshots it; each row of the loop clears its
    own silhouette into it, blits, and `:222` resets it. So the ramp is computed once and
    the per-row work is a `where` and a blit.

    **254 and not 255 on the unshaded arm**, and that one value is the arm's whole
    correctness: 255 is `ByteBlitter`'s `transparent`, so a flat-255 strip would copy
    nothing at all and the plot would come out blank.

    `:203-208`'s `setColorModel` is under `showGrayscale`, so an unshaded plot keeps the
    default grey ramp and `fixLut` is not called either.
    """
    ip = ip.like(np.array(ip.pixels, copy=True))                     # :129, duplicate()
    roi_x, roi_y, roi_width, roi_height = image_processor.set_roi(ip, roi)   # :130-131
    if ip.image_type != image_plus.GRAY8:                            # :132
        lo, hi = source_range if source_range is not None else ip.range()
        ip = image_processor.set_min_and_max(ip, lo, hi)             # :133
        ip = image_processor.convert_to_byte(ip, True)               # :134
        # `:135`'s `ip.setRoi(roi)` — the converted processor is a new one and the ROI
        # does not survive the conversion, which is why ij1 sets it twice.
    geom = geometry(roi_width, roi_height)                           # :137-142, :157-179
    polygons = geom["polygons"]
    xinc, yinc = geom["xinc"], geom["yinc"]
    IJ.show_progress(0.01)                                           # :143
    method = (image_processor.NONE if one_to_one                     # :144
              else image_processor.BILINEAR)
    ip = image_processor.resize(ip, plot_width, polygons,            # :145
                                (roi_x, roi_y, roi_width, roi_height), method)
    width = ip.width                                                 # :146
    height = ip.height                                               # :147
    # `:148-149`'s `min`/`max` are assigned and never read — two dead locals, shadowed
    # by `drawAndLabelAxis`'s own pair. Named rather than computed.
    if inverted_lut:                                                 # :151
        ip = image_processor.invert(ip)
    if white_background:                                             # :152
        ip = image_processor.invert(ip)
    if smooth:                                                       # :153
        ip = image_processor.smooth(ip)

    xstart, ystart = geom["xstart"], geom["ystart"]                  # :157-159, :163
    profile_height = geom["profileHeight"]                           # :160
    ip_profile = Plane(np.full((profile_height, width), 255, np.uint8),   # :160-162
                       image_plus.GRAY8)
    ybase = geom["ybase"]                                            # :164
    window_width, window_height = geom["windowWidth"], geom["windowHeight"]   # :165-172
    corners = geom["corners"]                                        # :173-178

    if show_grayscale:                                               # :181
        rows = np.arange(255)                                        # :183-190
        column = rows if white_background else 255 - rows
        base = ip_profile.height - 255                               # :191
        for col in range(width):                                     # :192
            image_processor.put_column(ip_profile, col,              # :193
                                       base - java_int_cast(YINC2 * col + 0.5),
                                       column, 255)
    else:
        ip_profile.pixels[:, :] = 254                                # :196-197

    snapshot = ip_profile.pixels                                     # :200
    snap_opaque = (snapshot != 255) if show_grayscale else None
    y_dtype = np.int16 if profile_height < 32767 else np.int64
    rows_col = _ROWS_CACHE.get(profile_height)
    if rows_col is None:
        rows_col = np.arange(profile_height, dtype=y_dtype)[:, None]
        if len(_ROWS_CACHE) > 16:
            _ROWS_CACHE.clear()
        _ROWS_CACHE[profile_height] = rows_col
    ydelta_arr = _ydelta(width, YINC2)

    ip2 = Plane(np.zeros((window_height, window_width), np.uint8),   # :202
                image_plus.GRAY8)
    if show_grayscale:                                               # :203
        table = source_lut                                           # :204
        if inverted_lut and table is not None:                       # :205-206
            table = image_processor.invert_lut(table)
        # **`Plane.palette` is the Nx3 array and not the `Lut`** — the dataclass's own
        # field, where `ImagePlus.color_model` is the wrapper. `fix_lut` below takes the
        # wrapper instead, because `:438`'s guard is `LookUpTable.isGrayscale`.
        ip2 = ip2.like(ip2.pixels,
                       palette=None if table is None else table.palette)
        ip2 = fix_lut(ip2, source_lut)                               # :207
    dst_px = ip2.pixels
    dst_px[:, :] = 255 if not black_fill else 0                      # :209-213
    dst_shape = dst_px.shape
    src_shape = snapshot.shape

    for row in range(height):                                        # :215
        # **`interpolate` survives `:145`'s resize**, because
        # `ByteProcessor.createProcessor:141` is `setInterpolationMethod(
        # interpolationMethod)` — so `:144`'s `setInterpolate(!oneToOne)` is the flag this
        # `getLine` reads and the shipped default takes the interpolated arm. It cannot
        # tell: `(0,row)` to `(width-1,row)` makes `xinc` exactly 1.0, so every sample is
        # an integer coordinate where the gather is the pixel. `image_processor.get_line`
        # carries the measurement.
        if width >= 2:
            profile = ip.pixels[row, :width].astype(np.float64)      # :216
        else:
            profile = image_processor.get_line(ip, 0, row, width - 1, row,   # :216
                                               interpolate=not one_to_one)
        ixstart = java_int_cast(xstart + 0.5)                        # :218
        iystart = java_int_cast(ystart + 0.5)                        # :219
        # Composite `snapshot` directly into `ip2` for pixels at or below the silhouette
        # (`y >= top[x]` and `snapshot != 255`), matching `clear_above_profile` +
        # `COPY_TRANSPARENT` + snapshot restore (`:217`, `:221`, `:222`) bit-for-bit without
        # mutating `ip_profile`.
        region = blitter._region(dst_shape, src_shape, ixstart, iystart - ybase)
        if region is not None:
            (dy_slice, dx_slice), (sy_slice, sx_slice) = region
            top = profile_height - (profile[sx_slice] + ydelta_arr[sx_slice]).astype(np.int64)
            top = np.minimum(np.maximum(top, 0), profile_height).astype(y_dtype)
            if top.size:
                y_min = int(top.min())
                s0, s1 = sy_slice.start, sy_slice.stop
                if y_min < s1:
                    if y_min > s0:
                        shift = y_min - s0
                        sy_slice = slice(y_min, s1)
                        dy_slice = slice(dy_slice.start + shift, dy_slice.stop)
                    keep = rows_col[sy_slice] >= top[None, :]
                    if show_grayscale:
                        keep &= snap_opaque[sy_slice, sx_slice]
                        np.copyto(dst_px[dy_slice, dx_slice], snapshot[sy_slice, sx_slice],
                                  where=keep)
                    else:
                        np.copyto(dst_px[dy_slice, dx_slice], np.uint8(254), where=keep)
        if show_wireframe:                                           # :224
            _wireframe(ip2, profile, width, ixstart, iystart, ystart)  # :225-235
        xstart += xinc                                               # :237
        ystart += yinc                                               # :238
        if (row % 10) == 0:                                          # :239
            IJ.show_progress(row / height)
    IJ.show_progress(1.0)                                            # :242

    # `:244-249` re-invert `ip` — the *resized* processor, which nothing reads again.
    # Two more dead statements, and `:246`'s `ip.invertLut()` is the only `invertLut`
    # in the class that is not `ip2`'s.

    if show_axis:                                                    # :251
        if source_lut is not None and not source_lut.is_grayscale() and show_grayscale:
            ip2 = image_processor.convert_to_rgb(ip2)                # :252-253
        ip2 = draw_and_label_axis(ip, ip2, (roi_x, roi_y, roi_width, roi_height),
                                  corners, calibration=calibration,
                                  bit_depth=bit_depth,
                                  source_range=source_range if source_range is not None
                                  else (0.0, 255.0))                 # :254
    if stack_size == 1:                                              # :257
        ip2 = trim_plot(ip2, ybase)                                  # :258
    return ip2                                                       # :260


def _wireframe(ip2: Plane, profile, width: int, ixstart: int, iystart: int,
               ystart: float) -> Plane:
    """`:224-235` — the per-row polyline and its three closing lines.

        ip2.setValue(0);
        double ydelta = 0.0;
        ip2.moveTo(ixstart, (int)(ystart+255.5 - profile[0]) );
        for(int i=1; i<width; i++) {
            ydelta += yinc2;
            ip2.lineTo( ixstart+i,  (int) (ystart+255.5-(profile[i]+ydelta)));
        }
        ip2.drawLine(ixstart, iystart+255, ixstart + width-1, (int)( ystart+255.5-ydelta) );
        ip2.drawLine( ixstart, iystart+255-(int) (profile[0]+0.5), ixstart, iystart+255 );
        ip2.drawLine( ixstart+width-1, (int) ( ystart+255.5-ydelta),
                      ixstart+width-1, (int) (ystart+255.5-(profile[width-1]+ydelta)) );

    Lifted out of the loop body so that the polyline's shared pen is one `_Pen` — which
    is what `moveTo` plus `width-1` `lineTo`s is, and what a per-call `draw_line` would
    silently turn into `width-1` unconnected segments.

    **The polyline uses `ystart` and the three lines use `iystart` and `ystart` both**,
    which is not a tidy-up waiting to happen: `iystart` is `(int)(ystart+0.5)` and the
    expressions add 255.5 before truncating, so the two differ by a pixel wherever the
    fraction of `ystart` crosses a half. Transcribed term for term.

    **`ydelta` is the value the loop left**, so the closing lines are drawn against the
    accumulated shear of the whole row rather than against `width*yinc2`.
    """
    pen = image_processor._Pen(ip2, image_processor.fill_value(ip2, 0))   # :225
    ydelta = 0.0                                                     # :226
    y_first = java_int_cast(ystart + 255.5 - profile[0])
    pen.move_to(ixstart, y_first)                                    # :227
    # `:229`'s `ydelta` and `:230`'s targets, as arrays: `_ydelta` is the same running sum and
    # `ystart + 255.5 - (profile[i] + ydelta)` the same IEEE operations element for element.
    # `astype` is the `(int)` cast for any finite value in range; NaN, infinities and the
    # out-of-range fall back to `java_int_cast` one by one.
    # Column `i` has been through `i` additions, so it reads entry `i-1` of the sum.
    targets = ystart + 255.5 - (np.asarray(profile[1:width], dtype=np.float64)
                                + _ydelta(width, YINC2)[:width - 1])
    if targets.size == 0 or np.abs(targets).max() < 2147483648.0:
        ys = targets.astype(np.int64).tolist()
    else:
        ys = [java_int_cast(t) for t in targets.tolist()]
    if (width > 1 and pen.clip_x_min <= ixstart and ixstart + width - 1 <= pen.clip_x_max
            and pen.clip_y_min <= y_first <= pen.clip_y_max
            and pen.clip_y_min <= min(ys) and max(ys) <= pen.clip_y_max):
        # **Every vertex inside the clip: `Pen.line_to`'s in-clip arm, inlined.** Each
        # segment runs one column right (`dx` is 1) to `y2`, so `n = max(|dy|, 1)`. With
        # `|dy| <= 1` that is `n == 1`, `xinc == 1.0`, `yinc == dy`: two whole-number steps.
        # Beyond it `n == |dy|`, `yinc` is +-1.0 exactly and `xinc` is `1/n` summed per
        # step (`:1261-1270`), the one float walk, rounded by `Math.round` = `floor(x+0.5)`.
        # The pen is one colour, so the order the pixels land in is not visible.
        pixels, value, floor = pen.pixels, pen.value, math.floor
        x1, y1 = ixstart, y_first
        for y2 in ys:                                                # :228-230
            dy = y2 - y1
            if -1 <= dy <= 1:
                pixels[y1, x1] = value
                pixels[y2, x1 + 1] = value
            else:
                n = dy if dy > 0 else -dy
                xinc = 1 / n
                step = 1 if dy > 0 else -1
                x, y = float(x1), y1
                for _ in range(n + 1):
                    pixels[y, floor(x + 0.5)] = value
                    x += xinc
                    y += step
            x1 += 1
            y1 = y2
        pen.cx, pen.cy = x1, y1                                      # :1236
        ydelta = float(_ydelta(width, YINC2)[width - 2])             # :229, `width-1` sums
    else:
        for i in range(1, width):                                    # :228
            ydelta += YINC2                                          # :229
            pen.line_to(ixstart + i, ys[i - 1])                      # :230
    # Draw all three closing lines on the same `pen` before writing `pen.pixels` back once,
    # avoiding three per-row full-plane allocations in `draw_line`.
    y_right_base = java_int_cast(ystart + 255.5 - ydelta)
    pen.move_to(ixstart, iystart + 255)                              # :232
    pen.line_to(ixstart + width - 1, y_right_base)
    for x1, y1, y2 in (
            (ixstart, iystart + 255 - java_int_cast(profile[0] + 0.5),
             iystart + 255),                                         # :233
            (ixstart + width - 1, y_right_base,
             java_int_cast(ystart + 255.5 - (profile[width - 1] + ydelta)))):  # :234
        y_lo = y1 if y1 <= y2 else y2
        y_hi = y2 if y1 <= y2 else y1
        if (pen.clip_x_min <= x1 <= pen.clip_x_max
                and pen.clip_y_min <= y_lo and y_hi <= pen.clip_y_max):
            pen.pixels[y_lo:y_hi + 1, x1] = pen.value
            pen.cx, pen.cy = x1, y2
        else:
            pen.move_to(x1, y1)
            pen.line_to(x1, y2)
    ip2.pixels[:, :] = pen.pixels
    return ip2


# -------------------------------------------------------------------------- the axis
def draw_and_label_axis(ip: Plane, ip2: Plane, roi, corners: Corners, *,
                        calibration, bit_depth: int, source_range) -> Plane:
    """drawAndLabelAxis, SurfacePlotter.java:263-321 — **and the row stops at `:303`.**

    Everything above that statement is transcribed and graded:

        :264       the 14 px SansSerif font, on ip2
        :265-268   black ink, or white when the plot is filled black
        :275-277   the z caption, and "Gray Value" rewritten to ""
        :278-279   its width, and the z axis itself
        :281-296   the range the two labels carry, and `cal.getCValue` on both ends
        :299-302   the antialias flag again, the maximum's string, and two metrics

    `:303` is `ip2.drawString(s, (int)p1x-18-w, (int)p1y-255+h/2)` and is the refusal —
    `NOT_TRANSCRIBED["label"]`.

    **`min` and `max` are the *image's* display range and not the plot's** (`:281-287`),
    and on an 8-bit image they are the literals 0 and 255 rather than anything measured:
    `:281-283` short-circuits the whole question on `getBitDepth()==8`. So the z axis of
    an 8-bit plot is always labelled 0 to 255 even when the selection holds neither.
    `:293-296` then runs both through `cal.getCValue`, which is the identity on an
    uncalibrated image — so a calibrated 8-bit image is labelled with the calibrated
    values of 0 and 255 and not of its own extremes.

    **`(double)Math.round(max*10)/10` is how both labels are rounded** (`:300`, `:304`),
    an integer round of ten times the value divided back — so 255 prints as `255.0` and a
    calibrated 0.123 prints as `0.1`. The `.0` on an integral value is `String.valueOf`
    of a `double` and is why the labels read `255.0` rather than `255`.
    """
    # `:264` — the font goes on ip2, which is what makes `:301`'s metric the odd one out.
    antialiased = image_processor.antialiased_text(ip2, FONT_SIZE, True)   # :269
    # `:265-268`'s `setColor` is read by `drawAxis` through its own `:324-327`, which
    # asks `blackFill` again rather than the processor — so the two agree and this
    # assignment reaches no statement of its own.
    caption = calibration.value_unit if calibration is not None else ""   # :275
    if caption == "Gray Value":                                      # :276
        caption = ""                                                 # :277
    # `:278`'s `w` is assigned and never read — the third dead local in this class.
    _fm_width(caption, FONT_SIZE)
    ip2 = draw_axis(ip2, java_int_cast(corners.p1x),                 # :279
                    java_int_cast(corners.p1y) - 255,
                    java_int_cast(corners.p1x), java_int_cast(corners.p1y),
                    caption, 10, -1, 0, 1, antialiased=antialiased)
    if bit_depth == 8:                                               # :281
        lo, hi = 0.0, 255.0                                          # :282-283
    else:
        lo, hi = source_range                                        # :285-286
    if calibration is not None and calibration.calibrated():         # :293
        lo = calibration.get_c_value(java_int_cast(lo))              # :294
        hi = calibration.get_c_value(java_int_cast(hi))              # :295
    ink = WHITE if black_fill else BLACK                             # :265-268
    label = _rounded(hi)                                             # :300
    # `:301-302` read `ip`'s metrics and not `ip2`'s — see the module docstring. The width
    # that places the maximum is therefore measured in the font `ip` never had set, 12 px,
    # while the glyphs that land come off `ip2`'s 14 px. `:305` then measures the minimum
    # through `ip2` and gets the other answer, so the two labels of one axis are positioned
    # by two different rulers. Both are transcribed; neither is tidied.
    w = _fm_width(label, IJ_FONT12)                                  # :301
    h = fonts.java_font_metrics(IJ_FONT12)[3]                        # :302
    ip2, _cy = image_processor.draw_string(                          # :303
        ip2, label, java_int_cast(corners.p1x) - 18 - w,
        java_int_cast(corners.p1y) - 255 + h // 2,
        FONT_SIZE, "PLAIN", antialiased, ink)
    label = _rounded(lo)                                             # :304
    w = _fm_width(label, FONT_SIZE)                                  # :305
    ip2, _cy = image_processor.draw_string(                          # :306
        ip2, label, java_int_cast(corners.p1x) - 18 - w,
        java_int_cast(corners.p1y) + h // 2,
        FONT_SIZE, "PLAIN", antialiased, ink)

    # `:309-310`'s comment is ij1's own — `// why swapped?` — and the swap is transcribed
    # rather than corrected: the **x** axis is captioned with the roi's HEIGHT and the y
    # axis with its WIDTH, and when the two unit strings differ the x caption takes
    # `getYUnit` and the y caption `getXUnit`.
    units_match = _x_unit(calibration) == _y_unit(calibration)       # :309
    x_units = _units(calibration) if units_match else _y_unit(calibration)   # :310
    caption = (_rounded(roi[3] * _pixel_height(calibration))         # :311
               + " " + x_units)
    _fm_width(caption, FONT_SIZE)                                    # :312
    ip2 = draw_axis(ip2, java_int_cast(corners.p1x), java_int_cast(corners.p1y),      # :313
                    java_int_cast(corners.p2x), java_int_cast(corners.p2y),
                    caption, 10, -1, 1, 1, antialiased=antialiased)
    y_units = _units(calibration) if units_match else _x_unit(calibration)   # :316
    caption = (_rounded(roi[2] * _pixel_width(calibration))          # :317
               + " " + y_units)
    _fm_width(caption, FONT_SIZE)                                    # :318
    ip2 = draw_axis(ip2, java_int_cast(corners.p2x), java_int_cast(corners.p2y),      # :319
                    java_int_cast(corners.p3x), java_int_cast(corners.p3y),
                    caption, 10, 1, -1, 1, antialiased=antialiased)
    return ip2


# `getUnits`, `getXUnit`, `getYUnit`, `pixelWidth` and `pixelHeight` on an image with no
# calibration object at all. ij1 always has one — `ImagePlus.getCalibration` makes a default
# — so these are the default's own answers rather than a branch of this class.
def _x_unit(cal):
    return cal.get_x_unit() if cal is not None else "pixel"


def _y_unit(cal):
    return cal.get_y_unit() if cal is not None else "pixel"


def _units(cal):
    return cal.get_units() if cal is not None else "pixels"


def _pixel_width(cal):
    return cal.pixel_width if cal is not None else 1.0


def _pixel_height(cal):
    return cal.pixel_height if cal is not None else 1.0


def _fm_width(text: str, size: int) -> int:
    """`ip.getFontMetrics().stringWidth(s)`, which is every width this class measures.

    **Not `ImageProcessor.getStringWidth`**, which is what an earlier draft of these six
    sites used. The two differ by a pixel wherever a glyph's ink overhangs its advance, and
    the difference is observable here because `:303` and `:306` subtract the width from the
    label's x: all four captions landed one pixel left of ij1's on every row of
    `docs/wayfinder/surface-plot-axis.tsv`. `fonts.font_metrics_string_width` has the
    distinction and the citation.

    Three of the six sites (`:278`, `:312`, `:318`) assign a local nothing reads; they are
    called anyway, because a width that cannot be measured has to raise where ij1 would
    have measured it and not two statements later.
    """
    width = fonts.font_metrics_string_width(text, size, "PLAIN")
    if width is None:
        raise NotTranscribed(
            f"no measured advances for PLAIN {size}px, or a code point outside them in "
            f"{text!r} -- src/pyfiji/ij1/font_advances.txt, and #18's rule that a missing "
            f"row is not the nearest one")
    return width


def _rounded(value: float) -> str:
    """`String.valueOf((double)Math.round(v*10)/10)`, `:300` and `:304`.

    `Math.round` of a `double` returns a `long`, so the cast back to `double` is exact and
    the division by ten is the only inexact step; `String.valueOf(double)` is Java's
    shortest round-tripping form, which prints `255.0` and `0.1` rather than `255` and
    `0.10000000000000001`.
    """
    return image_plus.java_double_string(image_plus.java_round_to_int(value * 10) / 10)


def draw_axis(ip: Plane, x1: int, y1: int, x2: int, y2: int, label: str, offset: int,
              offset_x_direction: int, offset_y_direction: int, label_side: int, *,
              antialiased: bool) -> Plane:
    """drawAxis, SurfacePlotter.java:323-365 — the trig, three lines and one caption.

        double m = -(double) (y2-y1)/(double) (x2-x1);
        if(m==0) m=.0001;
        double mTangent = -1/m;
        double theta = Math.atan(mTangent);

    **A vertical axis divides by zero on purpose.** The z axis is called with
    `x1==x2` (`:279`), so `m` is `-Infinity`, `mTangent` is negative zero and `theta` is
    `-0.0` — every offset below multiplies by `cos(-0.0)=1` or `sin(-0.0)=-0.0` and the
    axis is drawn exactly where it was asked for. The `if(m==0) m=.0001` guard on the line
    above is for the *other* degenerate case, a horizontal axis, and it is the one ij1
    wrote a line for.

    **The caption's blitter is chosen off the destination's type** (`:353-359`) and takes
    a `setTransparentColor` — `ByteBlitter.java:20-22`, `ip.getBestIndex(c)` — so this is
    the one site in the class that does not use `blitter.DEFAULT_TRANSPARENT`.

    On the z axis the caption is the empty string, `_label_box` returns a zero-row
    processor and `:362`'s blit declines through `Rectangle.intersects`. That is the only
    call a click completes; `:313` and `:319` pass real captions and are below the row's
    refusal.
    """
    value = image_processor.color_value(ip, WHITE if black_fill else BLACK)   # :324-327
    with np.errstate(divide="ignore", invalid="ignore"):
        m = -float(y2 - y1) / float(x2 - x1) if (x2 - x1) != 0 else (   # :329
            -math.inf if (y2 - y1) > 0 else math.inf)
    if m == 0:                                                       # :331
        m = 0.0001                                                   # :332
    m_tangent = -1 / m                                               # :333
    theta = math.atan(m_tangent)                                     # :334
    dy = -offset_x_direction * java_int_cast(7 * math.sin(theta))    # :336
    dx = -offset_x_direction * java_int_cast(7 * math.cos(theta))    # :337
    x1 += offset_x_direction * java_int_cast(offset * math.cos(theta))   # :339
    x2 += offset_x_direction * java_int_cast(offset * math.cos(theta))   # :340
    y1 += offset_y_direction * java_int_cast(offset * math.sin(theta))   # :342
    y2 += offset_y_direction * java_int_cast(offset * math.sin(theta))   # :343
    ip = image_processor.draw_line(ip, x1, y1, x2, y2, value)        # :345
    ip = image_processor.draw_line(ip, x1, y1, x1 + dx, y1 - dy, value)   # :347
    ip = image_processor.draw_line(ip, x2, y2, x2 + dx, y2 - dy, value)   # :348
    ip_text = _label_box(ip, label, java_int_cast(math.atan(m) / 2 / math.pi * 360),
                         antialiased=antialiased)                    # :349
    if black_fill:                                                   # :350
        ip_text = image_processor.invert(ip_text)                    # :351
    transparent = image_processor.best_index(ip, BLACK if black_fill else WHITE)  # :353-359
    xloc = ((x1 + x2) // 2 - ip_text.width // 2                      # :360
            + offset_x_direction * label_side * java_int_cast(15 * math.cos(theta)))
    yloc = ((y1 + y2) // 2 - ip_text.height // 2                     # :361
            + offset_y_direction * label_side * java_int_cast(15 * math.sin(theta)))
    # `:353-357` — the blitter is chosen by the processor's own type, and `ipText` is a
    # ByteProcessor either way, so the RGB arm is the one that blits **8-bit source pixels
    # into packed destination pixels**. `ColorProcessor.copyBits` converts the source
    # first (`ColorProcessor.java:623`, `convertToRGB`); `drawAxis` reaches the blitter
    # directly, so the conversion is done here and `:359`'s transparent colour is a packed
    # RGB rather than the palette index the byte arm takes.
    if ip.image_type == image_plus.COLOR_RGB:                        # :357
        # `ColorBlitter.copyBits:38-47` converts the source itself, through the colour
        # model and **without** scaling by the display range — which is not what
        # `convertToRGB` does. `blitter.color_blit_source` is that method's own arm.
        text_rgb = blitter.color_blit_source(ip_text)
        trans_rgb = (0x000000 if black_fill else 0xFFFFFF)           # :358-359
        blitter.color_blit(ip.pixels, text_rgb, xloc, yloc,          # :362
                           blitter.COPY_TRANSPARENT, trans_rgb)
    else:                                                            # :354-355
        blitter.byte_blit(ip.pixels, ip_text.pixels, xloc, yloc,     # :362
                          blitter.COPY_TRANSPARENT, transparent)
    return ip


def _label_box(ip: Plane, s: str, a: int, *, antialiased: bool) -> Plane:
    """drawString(ImageProcessor, String, int), SurfacePlotter.java:367-406.

    The scratch processor an axis caption is drawn into and then rotated:

        double r = Math.sqrt( (w/2)*(w/2) + (h/2)*(h/2) );
        double aR = (a/360.0)*2.0*Math.PI;
        double aBaseR = Math.acos( (w/2)/r );
        ipW = (int) Math.abs(r*Math.cos(aBaseR+aR));
        ipH = (int) Math.abs(r*Math.sin(aBaseR+aR));
        if((int) Math.abs(r*Math.cos(-aBaseR+aR))>ipW) ipW = ...
        if((int) Math.abs(r*Math.sin(-aBaseR+aR))>ipH) ipH = ...
        ipW *= 2; ipH *= 2;

    **`w/2` and `h/2` are `int` divisions inside a `double` expression**, so the half-box
    is the floor and an odd width is a pixel short of centred. The two extra tests take
    the larger of the two diagonal corners' projections, which is the rotated box's real
    extent, and the doubling turns half-extents into a size.

    **The empty string is the case a click takes and it degenerates.** `w` is 0, so `r` is
    `h/2`, `aBaseR` is `acos(0)` = pi/2 and `ipH` is `|r*sin(0)|` = 0 — a scratch
    processor with zero rows. `ipText.drawString("")` returns at
    `ImageProcessor.java:1425`, `rotate` moves nothing, and the caller's blit declines. So
    `:390-400` run in full on the one call a click makes, and the refusal here is for a
    caption that has ink.

    `tW = max(w, ipW)` (`:387-389`) is the scratch's width, and `:399`'s ROI takes the
    middle `ipW` of it back out.
    """
    w = _fm_width(s, FONT_SIZE)                                      # :368
    h = fonts.java_font_metrics(FONT_SIZE)[3]                        # :369
    r = math.sqrt((w // 2) * (w // 2) + (h // 2) * (h // 2))         # :372
    a_r = (a / 360.0) * 2.0 * math.pi                                # :373
    a_base_r = math.acos((w // 2) / r) if r else 0.0                 # :374
    ip_w = java_int_cast(abs(r * math.cos(a_base_r + a_r)))          # :376
    ip_h = java_int_cast(abs(r * math.sin(a_base_r + a_r)))          # :377
    if java_int_cast(abs(r * math.cos(-a_base_r + a_r))) > ip_w:     # :379
        ip_w = java_int_cast(abs(r * math.cos(-a_base_r + a_r)))     # :380
    if java_int_cast(abs(r * math.sin(-a_base_r + a_r))) > ip_h:     # :381
        ip_h = java_int_cast(abs(r * math.sin(-a_base_r + a_r)))     # :382
    ip_w *= 2                                                        # :384
    ip_h *= 2                                                        # :385
    t_w = w                                                          # :387
    if ip_w > w:                                                     # :388
        t_w = ip_w                                                   # :389
    ip_text = Plane(np.zeros((ip_h, t_w), np.uint8), image_plus.GRAY8)   # :390
    ip_text.pixels[:, :] = 255                                       # :392-393
    # `:394`'s ink is black and `:392`'s fill is white, both unconditionally — `blackFill`
    # is answered by the caller's `:350-351` invert and not here, which is why this scratch
    # processor is the one place in the class whose colours do not ask the flag.
    ip_text, _cy = image_processor.draw_string(                      # :396
        ip_text, s, t_w // 2 - w // 2, ip_h // 2 + h // 2,
        FONT_SIZE, "PLAIN", antialiased, BLACK)
    ip_text = image_processor.rotate(ip_text, -a, None,              # :397-398
                                     image_processor.BILINEAR)
    return image_processor.crop(ip_text, (t_w // 2 - ip_w // 2, 0, ip_w, ip_h))   # :399-400


# --------------------------------------------------------------------------- the row
class SurfacePlotter:
    """run, SurfacePlotter.java:42-94 — five guards, a dialog, `setupDialog`, and a show.

    **`firstTime` is a latch that reads an image and writes a static** (`:49-52`): on the
    very first click of a session an inverted LUT sets `whiteBackground` true, and on
    every click after it the box keeps whatever the last dialog left. So the same image
    plots differently depending on whether it was the first one opened, and
    `docs/wayfinder/static-writers.tsv` does not carry `firstTime` because the harness's
    arm writes `false` into a static that starts `true` **before** the sweep's first row.

    `:57-59` is `IJ.setupDialog(img, 0)` and `PlugInFilter.DONE`, which is where a click
    with a stack in front stops — `NOT_TRANSCRIBED["stacks"]`, raised by
    `ij1/ij.py`'s own `setup_dialog` and not by this module.

    `:60` and `:86-93` bracket the whole render with two `java.util.Date`s and report the
    difference in the status bar, which is the one thing in this class that is not
    reproducible: `IJ.showStatus("Done in " + difference + " msec.")`.
    """

    def run(self, arg):
        global first_time

        img = window_manager.WindowManager.current_image             # :43
        if img is None:                                              # :44
            IJ.no_image()                                            # :45
            return
        if img.image_type == image_plus.COLOR_RGB:                   # :46
            IJ.error("Surface Plotter",                              # :47
                     "Grayscale or pseudo-color image required")
            return
        inverted_lut = img.is_inverted_lut()                         # :48
        if first_time:                                               # :49
            if inverted_lut:                                         # :50
                globals()["white_background"] = True                 # :51
            first_time = False                                       # :52
        if not show_dialog():                                        # :54
            return                                                   # :55
        stack_flags = ij_module.setup_dialog(img, 0)                 # :57
        if stack_flags == plugin_filter.DONE:                        # :58
            return                                                   # :59
        stack_size = img.stack_size()
        table = img.color_model                                      # :61, createLut()
        # **`==` and not a mask**, which is `:63` as ij1 wrote it: `run` passes 0 into
        # `setupDialog`, so the answer is either 0 or `DOES_STACKS` alone and the two
        # spellings agree — but a caller passing flags of its own would part them.
        if (stack_flags == plugin_filter.DOES_STACKS                 # :63
                and stack_size > 1):
            c, z, t = img.position_from_index(1)                     # :64-65
            ip = img.processor(c, z, t)
            plot = make_surface_plot(                                # :66
                ip, roi=_selection(img, ip), calibration=img.calibration,
                bit_depth=img.bit_depth(), stack_size=stack_size,
                source_range=ip.range(), inverted_lut=inverted_lut, source_lut=table)
            arr = np.empty((stack_size, plot.height, plot.width),    # :67
                           dtype=plot.pixels.dtype)
            for idx in range(stack_size):                            # :69-70
                arr[idx] = plot.pixels
            out = image_plus.ImagePlus.from_array("Surface Plot", arr)  # :72
            if plot.palette is not None:                             # :68
                out.color_model = lut.Lut(plot.palette)
            out.show()                                               # :73
            for i in range(2, stack_size + 1):                       # :74
                IJ.show_status(                                      # :75
                    f"Drawing slice {i}... ({100 * (i - 1) // stack_size}% done)")
                c, z, t = img.position_from_index(i)                 # :76
                ip = img.processor(c, z, t)
                plot = make_surface_plot(                            # :77
                    ip, roi=_selection(img, ip), calibration=img.calibration,
                    bit_depth=img.bit_depth(), stack_size=stack_size,
                    source_range=ip.range(), inverted_lut=inverted_lut,
                    source_lut=table)
                win = out.get_window()                               # :78
                if win is not None and getattr(win, "closed", False):  # :79
                    break
                arr[i - 1] = plot.pixels                             # :80
                out.set_slice(i)                                     # :81
        else:
            source = img.processor()                                 # :84, getProcessor()
            plot = make_surface_plot(                                # :84
                source, roi=_selection(img, source), calibration=img.calibration,
                bit_depth=img.bit_depth(), stack_size=stack_size,
                source_range=source.range(), inverted_lut=inverted_lut,
                source_lut=table)
            out = image_plus.ImagePlus.from_array("Surface Plot", plot.pixels)  # :85
            if plot.palette is not None:
                out.color_model = lut.Lut(plot.palette)
            out.show()                                               # :85
        # `:60` and `:86-93` — two `java.util.Date`s around the render and
        # `IJ.showStatus("Done in " + difference + " msec.")`. The elapsed time is the
        # one thing this class produces that no reference can hold, so the status line
        # is named rather than written: a cell carrying a duration is a cell that
        # disagrees with itself on the next run.
        IJ.register(SurfacePlotter)                                  # :92
        return out


def _selection(img, source: Plane):
    """`img.getProcessor().getRoi()`, `:130` — the selection's bounds, or the whole plane.

    ij1 asks the **processor** and not the image, and `ImagePlus.getProcessor` is what
    puts the image's ROI on it (`ImagePlus.java:1055-1060`). PyFiji's `Plane` carries no
    ROI (ADR 0007), so the same two facts are read one layer up and the rectangle is
    passed into `make_surface_plot` instead.
    """
    if img.roi is not None:
        return img.roi.bounds_rect()
    return (0, 0, source.width, source.height)


#: The one row, and it **runs** as of
#: [#563](https://github.com/aseeber/PyFiji/issues/563).
#:
#: ~~*"no `MENU_ROWS`/`MENU_COMMAND` either, because the click does not finish: a module
#: that registered this class as a command would have `command_survey.classify_row` answer
#: **runs** for a row that raises inside its own axis, which is the one answer this port
#: must never give"*~~ — the click finishes now, and the sentence is struck rather than
#: deleted because it is the reason this module waited rather than registering early.
#:
#: **What the row still refuses is not on its own path.** `NOT_TRANSCRIBED["stacks"]` wants
#: a stack in front and `["text"]` wants a pseudo-coloured LUT; a click on either specimen
#: of `docs/wayfinder/command-effects.tsv` reaches neither, which is `channels.py`'s shape
#: and is what lets a row run with named absences inside it.
#:
#: **No `BUILT_LABELS`** — `executer.is_built`'s `built is None` fallthrough, for a module
#: that registers one label.
MENU_ROWS = {
    # **Not a props row.** `IJ_Props.txt` has no entry for this label at all; the row is
    # hard-coded in `Menus.addPlugInItem(analyze, "Surface Plot...", "ij.plugin.
    # SurfacePlotter", 0, false)` (`Menus.java:226`), which `ij1/menus.py:3362-3363`
    # transcribes. So the argument is the empty string by the call and not by a parse, and
    # there is no `analyzeNN` key to cite.
    "Surface Plot...": "",
}

MENU_COMMAND = SurfacePlotter
