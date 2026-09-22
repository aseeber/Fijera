"""TRANSCRIPTION — ij/plugin/MontageMaker.java, one image out of every slice of a stack.

`Image ▸ Stacks ▸ Make Montage...` (`IJ_Props.txt`'s `stacks09`, no argument). Two hundred
and eighty-eight lines, and the pixel loop is twenty of them (`:207-227`) — every statement in
it is a call to something `ij1/image_processor.py` already had:

    aSlice = stack.getProcessor(slice);                       // :208
    aSlice = aSlice.resize(width, height, averageWhenDownSizing);   // :212
    montage.insert(aSlice, x, y);                             // :214

WHAT THE CLASS ITSELF DECIDES, AND IT IS NOT THE ARITHMETIC
==========================================================

Three things, and the second is the one nobody expects.

1. **The geometry and the `break`.** `:218-224` walks the cells left to right and stops the
   moment `y` passes the bottom, so a grid smaller than the slice range silently drops the
   rest — `2 x 2` over seventeen slices montages four of them and says nothing.

2. **Which two colours the two fills use, by measuring the input.** `:176-190`: for a
   `ByteProcessor` or a `ColorProcessor` only, ij1 takes a `MODE` histogram of the bottom
   twelve rows of the *current* slice and calls the background white when the mode is 200 or
   more, then flips that again for an inverting LUT. So the ground of a montage is a property
   of the pixels in the corner of one slice. See the next section.

3. **The calibration**, `:239-243` — the montage's own pixel width and height divided by the
   scale, on the **copy** `setCalibration` installs (`ImagePlus.java:2747`), so the input's
   own calibration does not move. Reachable only when `cal.scaled()`, which the
   `montage-reference.tsv` specimen `cal8` is the only one of ten to satisfy.

THE TWELVE-ROW HISTOGRAM READS ROWS THAT ARE NOT THERE
======================================================

    ip.setRoi(0, stackHeight-12, stackWidth, 12);           // :179

`stackHeight` is the *stack's* height and there is no guard on it, so a stack less than twelve
rows high asks for a rectangle with a negative origin — and `ImageProcessor.setRoi` intersects
rather than refusing (`:856-865`), so the heuristic silently reads whatever rows exist. A
nine-row stack is measured over all nine of them, from `y=0`. `image_processor.set_roi` already
clips exactly this way and says so; this is its second caller and the first that reaches the
clip by arithmetic rather than by a selection.

**And the flip for an inverting LUT changes no pixel.** `:183-184` turns `whiteBackground` off
for an inverted palette, so the chosen `Color` becomes black where it would have been white —
and `ByteProcessor.setColor` is `getBestIndex(color)`, which on an inverted palette answers
**255** for black exactly as it answers 255 for white on a normal one. The two specimens
`tall8` and `inv8` carry identical pixels and identical montages down to the digest, and render
one white-grounded and one black-grounded. The flip is real and it is entirely in the LUT.

THE BORDER BARS ARE DRAWN IN THE FOREGROUND COLOUR
==================================================

`:191-199` sets the background, fills the whole montage, and then sets the **foreground** — and
that is the last `setColor` before `:228-237`, so the bars between the cells are filled with
the foreground value and not the background one. On a 16-bit montage that value is
`getMin() + (getMax()-getMin())*(index/255.0)` (`ShortProcessor.java:999`), which is why the
bars of `s16`'s bordered montage come out at **6383** — the display maximum of slice 1 — and
not at 65535.

WHAT IS NOT TRANSCRIBED, each named rather than dropped
=======================================================

  * **`drawLabel`** (`:267-280`), which is `getStringWidth` and `drawString` and nothing else.
    That is [#335](https://github.com/aseeber/PyFiji/issues/335)'s mechanism — `java.awt.
    Graphics2D`'s own rasterisation — and this is the eighth refusal to end at it. The
    truncation loop above it (`:268-272`) is arithmetic PyFiji *could* do, and is not done
    here: `ij1/fonts.advances` would answer a width for `SansSerif` 12, but a label whose
    width was computed and whose ink was refused would be a half-drawn montage rather than a
    refusal, and ADR 0018 wants the row to say what it cannot do. `LABEL_ABSENT` is the
    sentence.
  * **The composite arm of `run`** (`:37-59`), which reads each channel back through
    `ImagePlus.getImage()` — a `java.awt.Image` rendered by the canvas — and wraps it in a
    `ColorProcessor`. `COMPOSITE_ABSENT` is the sentence and `image_plus.display_image` is
    where the mechanism would land.
  * **`IJ.register`** (`:63`), which is `ij.register` and is a no-op wherever there is no
    class loader to pin — `ij1/ij.py` has it and it is called.

`gd.setSmartRecording(true)` (`:115`) is the macro recorder's, and `ij1/recorder.py` is where
that absence already lives; nothing it does changes a value this class reads.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import (channel_splitter, generic_dialog, image_plus, image_processor,
                        image_stack, macro, measurements, rgb_stack_merge, shortfall,
                        toolbar)
from pyfiji.ij1.image_statistics import get_statistics
from pyfiji.ij1.ij import IJ

#: `:267-280` — the whole of what this row waits on, as one sentence.
#:
#: **Not a `MENU_GAPS` value**: the row is registered and runs, and this string is raised from
#: inside `draw_label` rather than from the registry. `command_survey.MECHANISM_NAMES` is the
#: vocabulary for a row that refuses at the *door* and this one does not — the label checkbox
#: is unticked in the shipped defaults (`:15`, and `:91` forces it under a macro), so the
#: click `docs/wayfinder/command-effects.tsv:184` measured never reaches this.
LABEL_ABSENT = ("ImageProcessor.drawString, which MontageMaker.drawLabel:279 calls once per "
                "cell after getStringWidth:268-275 has truncated the label to fit -- the "
                "java.awt.Graphics2D rasterisation #335 named, and the same absence "
                "filler.Filler._draw_label and hyper_stack_maker name")

#: `:37-59`, the arm a `CompositeImage` in `IJ.COMPOSITE` mode takes before any montage is made.
COMPOSITE_ABSENT = ("ImagePlus.getImage, which MontageMaker.run:48 reads once per channel to "
                    "build a ColorProcessor from what the canvas would have painted -- a "
                    "java.awt.Image PyFiji renders in ui/ and ij1/ cannot ask for")

#: `private static final int defaultFontSize = 12`, `:19`. The only field of the twelve with an
#: initialiser that is not Java's own zero, and `:143` is what puts `FONT_SIZE` back to it.
DEFAULT_FONT_SIZE = 12

#: `:13-20` — ten `private static`s, which is the whole of the dialog's memory. `COLUMNS` is
#: the one `:74` tests, so a zero here is what makes the next image recompute its defaults; the
#: macro arm zeroes it again on the way out (`:147`) and a click does not.
COLUMNS = 0
ROWS = 0
FIRST = 0
LAST = 0
INC = 0
BORDER_WIDTH = 0
SCALE = 0.0
LABEL = False
USE_FOREGROUND_COLOR = False
SAVE_ID = 0
SAVE_STACK_SIZE = 0
FONT_SIZE = DEFAULT_FONT_SIZE

#: The reference's field names against this module's, for `tools/montage_survey.py`. Ten
#: statics, `fontSize` included, in `MontageMaker.java:13-20`'s own order.
STATIC_NAMES = {
    "columns": "COLUMNS", "rows": "ROWS", "first": "FIRST", "last": "LAST", "inc": "INC",
    "borderWidth": "BORDER_WIDTH", "scale": "SCALE", "label": "LABEL",
    "useForegroundColor": "USE_FOREGROUND_COLOR", "saveID": "SAVE_ID",
    "saveStackSize": "SAVE_STACK_SIZE", "fontSize": "FONT_SIZE",
}


def reset() -> None:
    """Every static back to its declaration, which Java gets from class loading.

    Not ij1's — there is no such method there, because a JVM that wants these back reloads the
    class. It exists for the same reason `prefs.reset` does: one process runs every case of
    `tools/montage_survey.py` and of `tests/test_montage_maker.py`, and `:74`'s
    `columns==0` test makes a leftover from the previous case decide the next one's geometry.
    """
    global COLUMNS, ROWS, FIRST, LAST, INC, BORDER_WIDTH, SCALE, LABEL
    global USE_FOREGROUND_COLOR, SAVE_ID, SAVE_STACK_SIZE, FONT_SIZE
    COLUMNS = ROWS = FIRST = LAST = INC = BORDER_WIDTH = 0
    SCALE = 0.0
    LABEL = False
    USE_FOREGROUND_COLOR = False
    SAVE_ID = SAVE_STACK_SIZE = 0
    FONT_SIZE = DEFAULT_FONT_SIZE


def _java_int(value) -> int:
    """`(int)aDouble` — truncate toward zero, and **NaN is 0**, not an error.

    `GenericDialog.getNextNumber` answers `Double.NaN` for a value it cannot parse
    (`GenericDialog.java:1217-1220`) and sets `invalidNumber`, which `:129` then tests — but
    `:112-122` has already cast six of those NaNs to `int` by the time the test runs, so this
    cast is reached with NaN on the `scale=x` case and Python's `int(float("nan"))` raises
    where Java's cast is defined to give 0.
    """
    if value != value:                                          # NaN
        return 0
    if value == math.inf:
        return 0x7FFFFFFF
    if value == -math.inf:
        return -0x80000000
    return int(value)


def _java_ratio(numerator: int, denominator: int) -> float:
    """`(double)(slice-first)/(last-first)`, `:225` — and `0/0` is **NaN**, not an error.

    The cast is on the numerator, so the whole expression is a `double` division and Java's
    rules apply: zero over zero is `NaN`, anything else over zero is an infinity, and
    `IJ.showProgress` takes all three without complaint. Python's `/` raises
    `ZeroDivisionError` for both.

    **And the zero denominator is a value the dialog accepts.** `:124-127` clamps `first<1`,
    `last>nSlices` and `first>last`, and lets `first==last` through all three — so
    `run("Make Montage...", "first=3 last=3")` is a montage of one slice, which ij1 completes
    and PyFiji threw out of before [#374](https://github.com/aseeber/PyFiji/issues/374) measured
    it. `montage-reference.tsv`'s `3,2,1.0,3,3,1,0,false` set and its `dialog` twin are that
    click on both sides.
    """
    if denominator == 0:
        return float("nan") if numerator == 0 else math.copysign(math.inf, numerator)
    return numerator / denominator


def _white_background(imp, plane) -> bool:
    """`:177-189` — the histogram that decides the montage's ground.

    `ImageStatistics.getStatistics(ip, MODE, null)` over a ROI that may not fit, and then
    `stats.mode>=200`. The ROI is set and reset on the *input's own processor* in ij1
    (`:179`, `:181`); a `Plane` has no ROI field (ADR 0007), so the rectangle is the argument
    here and there is nothing to reset — which is the whole content of the `srcRoi` cell.

    **The guard is on the processor class and not on the bit depth**, so `COLOR_256` — an
    8-bit image with an `IndexColorModel`, still a `ByteProcessor` — is inside it and a 16-bit
    image is outside it however bright the corner of it is.
    """
    if plane.image_type not in (image_processor.GRAY8, image_processor.COLOR_256,
                                image_processor.COLOR_RGB):
        return False
    rect = (0, imp.height - 12, imp.width, 12)                 # :179
    stats = get_statistics(plane, measurements.MODE, None, rect)   # :180
    white = stats.mode >= 200                                  # :182
    if imp.is_inverted_lut():                                  # :183-184
        white = not white
    return white


class MontageMaker:
    """MontageMaker, MontageMaker.java:11-286. `run(arg)` is the menu entry point."""

    def __init__(self):
        #: `:21`, `private boolean hyperstack` with no initialiser, so Java's `false`.
        #: `run` is its only writer and `makeMontage`/`makeMontage2` its only readers, which
        #: is why a scripted caller of `makeMontage2` never sees the hyperstack arm at all.
        self.hyperstack = False

    def run(self, arg):
        """MontageMaker.run, MontageMaker.java:23-64.

        **Two refusals and they are about different things.** `:25-28` is a *size* — one image
        is not a stack — and `:32-35` is a *shape*: a hyperstack with both a z axis and a t
        axis longer than one is refused whatever its size, because `makeHyperstackMontage`
        splits channels and has nowhere to put the second remaining axis.

        **`:30-31` is the line that makes a one-channel hyperstack an ordinary stack.** A
        1 x n x m image answers `isHyperStack()` true and comes through here with
        `hyperstack` false, so `makeMontage` reads `getStackSize()` rather than `getNSlices()`
        and montages every plane.
        """
        # `WindowManager.getCurrentImage()` and **not** `IJ.getImage()`, which is the
        # difference between a null and an abort: `:25`'s guard tests for null and reports
        # `"Stack required"` for it, where `IJ.getImage()` would have shown
        # `"There are no images open"` and killed the macro two statements earlier.
        from pyfiji.ij1.window_manager import WindowManager

        imp = WindowManager.current_image                      # :24
        if imp is None or imp.stack_size() == 1:               # :25-28
            _error("Stack required")
            return
        self.hyperstack = imp.is_hyperstack()                  # :29
        if imp.n_channels == 1:                              # :30-31
            self.hyperstack = False
        if self.hyperstack and imp.n_slices > 1 and imp.n_frames > 1:   # :32-35
            _error("5D hyperstacks are not supported")
            return
        channels = imp.n_channels                            # :36
        if not self.hyperstack and imp.composite and channels > 1:          # :37-59
            raise shortfall.NotTranscribed(f"PyFiji has no {COMPOSITE_ABSENT} yet")
        self.make_montage(imp)                                 # :60
        # `:61`'s `imp.updateImage()` is `ImagePlus.java:446-453`: with no window it nulls the
        # cached `java.awt.Image` and returns, and with one it rebuilds that image from the
        # processor. ADR 0007 keeps no rendered image on `ImagePlus` at all — `ui/painter.py`
        # builds one per repaint — so both arms are a no-op here, and it is **the source** it
        # is called on rather than the montage, which is a line a reader would otherwise
        # misread as the refresh that shows the result.
        global SAVE_ID
        SAVE_ID = imp.id                                       # :62
        IJ.register(MontageMaker)                              # :63

    def make_montage(self, imp):
        """makeMontage(ImagePlus), MontageMaker.java:66-149 — the defaults, the dialog, the call.

        **`:74`'s test is three disjuncts and the third is an `or` of two identities.** The
        defaults are recomputed when a macro is running, when `columns` is zero, or when
        *neither* the image's id nor the stack's size matches what was remembered — so opening
        a second stack of the same length as the first inherits the first one's grid, and that
        is the `saveStackSize` half of the test doing it.

        **`:75-78` is a square root and a remainder, and it never asks for fewer rows.**
        `columns = rows = (int)sqrt(n)`, then the leftover is spread over the *columns* alone,
        so seventeen slices come out `5 x 4` — twenty cells for seventeen slices — and never
        `4 x 5`.

        **`:88-93` and `:142-148` are the same four fields, forced twice.** Under a macro the
        font size, border, label and foreground flag are reset to their shipped values *before*
        the dialog is built, so the dialog **shows** those defaults; the macro's own keys are
        still read out of it at `:120-122` and `:133-134`, so `run("Make Montage...",
        "border=4")` does produce a bordered montage. Then all four are reset again on the way
        out, with `columns=0` added — which is what makes the *next* macro call recompute.
        """
        global COLUMNS, ROWS, SCALE, FIRST, LAST, INC, BORDER_WIDTH, FONT_SIZE
        global LABEL, USE_FOREGROUND_COLOR, SAVE_STACK_SIZE

        n_slices = imp.stack_size()                            # :67
        if self.hyperstack:                                    # :68-72
            n_slices = imp.n_slices
            if n_slices == 1:
                n_slices = imp.n_frames
        is_macro = macro.get_options() is not None             # :73
        if is_macro or COLUMNS == 0 or not (imp.id == SAVE_ID
                                            or n_slices == SAVE_STACK_SIZE):     # :74
            COLUMNS = int(math.sqrt(n_slices))                 # :75
            ROWS = COLUMNS                                     # :76
            n = n_slices - COLUMNS * ROWS                      # :77
            if n > 0:                                          # :78
                COLUMNS += int(math.ceil(n / ROWS))
            SCALE = 1.0                                        # :79
            if imp.width * COLUMNS > 800:                      # :80-81
                SCALE = 0.5
            if imp.width * COLUMNS > 1600:                     # :82-83
                SCALE = 0.25
            INC = 1                                            # :84
            FIRST = 1                                          # :85
            LAST = n_slices                                    # :86
        if is_macro:                                           # :88-93
            FONT_SIZE = DEFAULT_FONT_SIZE
            BORDER_WIDTH = 0
            LABEL = False
            USE_FOREGROUND_COLOR = False
        SAVE_STACK_SIZE = n_slices                             # :94

        gd = generic_dialog.GenericDialog("Make Montage")       # :96
        gd.add_numeric_field("Columns:", COLUMNS, 0)            # :97
        gd.add_numeric_field("Rows:", ROWS, 0)                  # :98
        gd.add_numeric_field("Scale factor:", SCALE, 2)         # :99
        if not self.hyperstack:                                 # :100-103
            gd.add_numeric_field("First slice:", FIRST, 0)
            gd.add_numeric_field("Last slice:", LAST, 0)
        gd.add_numeric_field("Increment:", INC, 0)              # :104
        gd.add_numeric_field("Border width:", BORDER_WIDTH, 0)  # :105
        gd.add_numeric_field("Font size:", FONT_SIZE, 0)        # :106
        gd.add_checkbox("Label slices", LABEL)                  # :107
        gd.add_checkbox("Use foreground color", USE_FOREGROUND_COLOR)     # :108
        gd.show_dialog()                                        # :109
        if gd.was_canceled:                                     # :110-111
            return
        COLUMNS = _java_int(gd.get_next_number())               # :112
        ROWS = _java_int(gd.get_next_number())                  # :113
        SCALE = gd.get_next_number()                            # :114
        # `gd.setSmartRecording(true)` (`:115`) — the macro recorder's, and nothing this method
        # reads afterwards depends on it. See the module docstring.
        if not self.hyperstack:                                 # :116-119
            FIRST = _java_int(gd.get_next_number())
            LAST = _java_int(gd.get_next_number())
        INC = _java_int(gd.get_next_number())                   # :120
        BORDER_WIDTH = _java_int(gd.get_next_number())          # :121
        FONT_SIZE = _java_int(gd.get_next_number())             # :122
        if BORDER_WIDTH < 0:                                    # :123
            BORDER_WIDTH = 0
        if FIRST < 1:                                           # :124
            FIRST = 1
        if LAST > n_slices:                                     # :125
            LAST = n_slices
        if FIRST > LAST:                                        # :126-127
            FIRST, LAST = 1, n_slices
        if INC < 1:                                             # :128
            INC = 1
        if gd.invalid_number:                                   # :129-132
            _error("Invalid number")
            return
        LABEL = gd.get_next_boolean()                           # :133
        USE_FOREGROUND_COLOR = gd.get_next_boolean()            # :134
        if self.hyperstack:                                     # :136-137
            imp2 = self.make_hyperstack_montage(imp, COLUMNS, ROWS, SCALE, INC,
                                                BORDER_WIDTH, LABEL)
        else:                                                   # :138-139
            imp2 = self.make_montage2(imp, COLUMNS, ROWS, SCALE, FIRST, LAST, INC,
                                      BORDER_WIDTH, LABEL)
        if imp2 is not None:                                    # :140-141
            imp2.show()
        if is_macro:                                            # :142-148
            FONT_SIZE = DEFAULT_FONT_SIZE
            BORDER_WIDTH = 0
            LABEL = False
            USE_FOREGROUND_COLOR = False
            COLUMNS = 0

    def make_montage2(self, imp, columns, rows, scale, first, last, inc, border_width,
                      labels):
        """makeMontage2, MontageMaker.java:158-246 — the whole of the class's pixel work.

        **`int nSlices = imp.getStackSize()` at `:161` is dead.** It is assigned and never
        read; the loop bounds are the `first`/`last` parameters. Transcribed as a comment
        rather than as a statement, because a Python local nothing reads is a lint error where
        a Java one is not.

        **`:162-163` truncate and `:164-165` do not.** `width` and `height` are
        `(int)(stackWidth*scale)`, so a 12-wide slice at 0.5 gives 6 and a 9-high one gives 4
        — the montage of a 12x9 stack at half scale has cells that are not half a cell. The
        montage's own size is then exact arithmetic over those two truncated numbers.

        **The order of the two `setColor`s is the finding** — see the module docstring. The
        background is chosen, the whole montage filled, and *then* the foreground is chosen,
        which leaves it as the value the border bars at `:228-237` write.

        **`:168-170` MOVE TO THE END, AND EXACTLY ONE THING THEY DID STAYS WHERE IT WAS.**
        ij1 builds the `ImagePlus` before the loop so that `:170`'s `getProcessor()` can hand
        back the *same* processor with the calibration table installed on it
        (`ImagePlus.java:982-985`), and then draws into that processor in place. ADR 0007's
        `Plane` is frozen and `image_processor.fill` hands back a new one over a copy, so an
        image wrapped around the montage at `:168` would be holding the array the first fill
        stopped writing to — the first comparison run had every probe at zero and every digest
        wrong for that reason, on all sixty-two montage cases at once. The image is therefore
        built from the finished plane, and the one effect `:170` has that the deferral would
        lose — the calibration table — is applied to the plane directly. `Calibration.
        calibrated()` is the *density* function and not the spatial one, so it is false for
        every specimen in `montage-reference.tsv` including `cal8`; the line is here because
        the next caller's input may set one, not because this one's does.
        """
        from dataclasses import replace
        stack_width = imp.width                                # :159
        stack_height = imp.height                              # :160
        # `:161`'s `nSlices` — assigned, never read.
        width = _java_int(stack_width * scale)                 # :162
        height = _java_int(stack_height * scale)               # :163
        montage_width = width * columns + border_width * (columns - 1)      # :164
        montage_height = height * rows + border_width * (rows - 1)          # :165

        ip = imp.processor()                                   # :166
        montage = ip.create_processor(montage_width, montage_height)        # :167
        # `:168-170`, the half of them that has to stay here — see the docstring. `:168` and
        # `:169` are at the foot of this method.
        src_cal = imp.calibration
        montage = replace(montage,
                          c_table=src_cal.c_table() if src_cal.calibrated() else None)  # :170

        fg_color = (255, 255, 255)                             # :171, Color.white
        bg_color = (0, 0, 0)                                   # :172, Color.black
        if USE_FOREGROUND_COLOR:                               # :173-176
            fg_color = toolbar.FOREGROUND_COLOR
            bg_color = toolbar.BACKGROUND_COLOR
        elif _white_background(imp, ip):                       # :177-189
            fg_color = (0, 0, 0)                               # :187
            bg_color = (255, 255, 255)                         # :188

        if math.isnan(toolbar.BACKGROUND_VALUE):               # :191-194
            ground = image_processor.color_value(montage, bg_color)
        else:
            ground = image_processor.global_background_value(montage)
        montage = image_processor.fill(montage, None, ground)  # :195
        if math.isnan(toolbar.FOREGROUND_VALUE):               # :196-199
            pen = image_processor.color_value(montage, fg_color)
        else:
            pen = image_processor.global_foreground_value(montage)
        # `:200-201`'s `setFont(new Font("SansSerif", PLAIN, fontSize))` and
        # `setAntialiasedText(true)` are two fields on the processor that only `drawString`
        # reads, and `draw_label` below refuses before it would have. A `Plane` carries
        # neither, so there is nothing to set and nothing is stubbed.

        stack = image_stack.stack_of(imp)                      # :202
        x = 0                                                  # :203
        y = 0                                                  # :204
        slice_ = first                                         # :206
        while slice_ <= last:                                  # :207
            a_slice = stack.get_processor(slice_)              # :208
            if scale != 1.0:                                   # :209-213
                # `setInterpolationMethod(BILINEAR)` at `:210` is the processor field
                # `resize` reads; PyFiji passes it as `resize`'s own argument (ADR 0007).
                average_when_down_sizing = width < 200         # :211
                a_slice = image_processor.resize_averaging(
                    a_slice, width, height, average_when_down_sizing,
                    method=image_processor.BILINEAR)           # :212
            montage = image_processor.insert(montage, a_slice, x, y)        # :214
            label = stack.get_short_slice_label(slice_)        # :215
            if labels:                                         # :216-217
                self.draw_label(montage, slice_, label, x, y, width, height, border_width)
            x += width + border_width                          # :218
            if x >= montage_width:                             # :219-224
                x = 0
                y += height + border_width
                if y >= montage_height:
                    break
            IJ.show_progress(_java_ratio(slice_ - first, last - first))     # :225
            slice_ += inc                                      # :226

        if border_width > 0:                                   # :228-237
            x = width
            while x < montage_width:
                montage = image_processor.fill(montage, (x, 0, border_width, montage_height),
                                               pen)
                x += width + border_width
            y = height
            while y < montage_height:
                montage = image_processor.fill(montage, (0, y, montage_width, border_width),
                                               pen)
                y += height + border_width
        IJ.show_progress(1.0)                                  # :238
        imp2 = _new_image("Montage", montage)                  # :168, deferred
        imp2.set_calibration(src_cal)                          # :169, and it installs a copy
        cal = imp2.calibration                                 # :239
        if cal.scaled():                                       # :240-243
            cal.pixel_width /= scale
            cal.pixel_height /= scale
        # `:244`. `setProperty(String,Object)` writes the `properties` table, which is
        # `ImagePlus.get_property` here and **not** `get_prop` — `Image ▸ Show Info...` reads
        # this one and `stack_maker` parses these two keys back out of it
        # (`ij1/stack_maker.py:60-61`).
        imp2.set_property("Info", f"xMontage={columns}\nyMontage={rows}\n")
        return imp2                                            # :245

    def make_hyperstack_montage(self, imp, columns, rows, scale, inc, border_width, labels):
        """makeHyperstackMontage, MontageMaker.java:249-261 — n montages, merged.

        **Every channel is montaged on its own and the results are merged back**, so the
        channel axis survives and the z axis becomes the grid: a `2 x 3 x 1` input comes back
        `2 x 1 x 1`. `last` is each channel's own stack size (`:254`) rather than a parameter,
        which is why this overload has no `first`/`last` at all — and why the dialog hides
        those two fields when `hyperstack` is set (`:100-103`).

        **The calibration is taken from `montages[0]`** (`:258`), after `makeMontage2` has
        already divided it by the scale — so the merged image inherits the first channel's
        divided calibration rather than the input's, and `mergeHyperstacks`' own answer is
        overwritten.
        """
        channels = channel_splitter.split(imp)                 # :250
        n = len(channels)                                      # :251
        montages = []                                          # :252
        for i in range(n):                                     # :253-256
            last = channels[i].stack_size()                    # :254
            montages.append(self.make_montage2(channels[i], columns, rows, scale, 1, last,
                                               inc, border_width, labels))       # :255
        montage = rgb_stack_merge.RGBStackMerge().merge_hyperstacks(montages, False)   # :257
        montage.set_calibration(montages[0].calibration)       # :258
        montage.title = "Montage"                              # :259
        return montage                                         # :260

    def draw_label(self, montage, slice_, label, x, y, width, height, border_width):
        """drawLabel, MontageMaker.java:267-280 — **and it is two calls and no arithmetic here**.

            if (label!=null && !label.equals("") && montage.getStringWidth(label)>=width) {
                do { label = label.substring(0, label.length()-1); }
                while (label.length()>1 && montage.getStringWidth(label)>=width);
            }

        The truncation loop, the `""+slice` fallback and the centring at `:275-278` are all
        arithmetic over one number PyFiji cannot produce for a *processor*: `getStringWidth` is
        `getFontMetrics().stringWidth(s)` over the font `:200` set on it, and both that and
        `drawString` are `java.awt.Graphics2D`. Refused whole rather than computed to the last
        statement, for the reason the module docstring gives.
        """
        raise shortfall.NotTranscribed(f"PyFiji has no {LABEL_ABSENT} yet")

    def set_font_size(self, font_size):
        """setFontSize, MontageMaker.java:282-284 — `this.fontSize = fontSize` on a **static**.

        ij1's assignment is `this.fontSize`, which reads as an instance field and is not one:
        `fontSize` is `private static` (`:20`), so the qualifier is legal, silently writes the
        class's field, and a second `MontageMaker` in the same session sees it. Written here as
        the global it is, because Python has no spelling that would hide the difference.
        """
        global FONT_SIZE
        FONT_SIZE = font_size


def _error(msg):
    """error, MontageMaker.java:263-265 — `IJ.error("Make Montage", msg)`.

    The title is the row's own label minus its ellipsis, which is not something the other
    classes of this submenu manage: `GroupedZProjector` spells its command three ways in
    eighty-seven lines and none of them is its label.
    """
    IJ.error("Make Montage", msg)


def _new_image(title, plane):
    """`new ImagePlus(String, ImageProcessor)` over ADR 0007's `Plane`.

    `ImagePlus(String,ImageProcessor)` takes the processor's colour model and its display
    range through `setProcessor` (`ImagePlus.java:2909-2925`), and both are fields on the
    `Plane` here — so the LUT `createProcessor` carried from the input arrives on the image,
    which is what makes `inv8`'s montage answer `isInvertedLut()` true.
    """
    from pyfiji.ij1.lut import Lut

    luts = None if plane.palette is None else [Lut(plane.palette, plane.dmin, plane.dmax)]
    imp = image_plus.ImagePlus.from_array(title, plane.pixels, image_type=plane.image_type,
                                          luts=luts)
    if luts is None and plane.dmin is not None:
        imp.set_display_range(plane.dmin, plane.dmax)
    return imp


#: `IJ_Props.txt`'s `stacks09`, whose value is a bare class name with nothing in parentheses —
#: so the argument is `""` and `run("")` is the live path. Nothing in this class reads `arg`:
#: `:23`'s parameter is never mentioned again.
MENU_ROWS = {"Make Montage...": ""}                            # stacks09
MENU_COMMAND = MontageMaker
