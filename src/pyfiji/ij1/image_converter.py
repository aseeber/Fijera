"""TRANSCRIPTION — ij/process/ImageConverter.java, one image's type change.

`convertToGray8` (milestone 1's conversion, `docs/wayfinder/first-milestones.md`),
`convertToGray32` (#92's), [#365](https://github.com/aseeber/PyFiji/issues/365)'s
`convertToGray16` and `convertToRGB`, [#606](https://github.com/aseeber/PyFiji/issues/606)'s
`convertRGBtoIndexedColor`, `convertRGBStackToRGB`, `convertToRGBStack` /
`convertToHSB` / `convertToHSB32`, and `convertToLab` / `convertHSBToRGB` /
`convertHSB32ToRGB` / `convertLabToRGB` are all transcribed — so **all thirteen of the
class's `convertTo*`/`convert*To*` methods are here and all thirteen convert.**

Only `_stack_extremes` still carries a `NotTranscribed` guard, for `StackStatistics` with
an active ROI (`StackStatistics.java:255-263`).

**The two are not two instances of one shape**, which is worth knowing before reading
either. `convertToGray8` reads two preferences and records a macro option; `convertToGray32`
reads none and records nothing. `convertToGray8`'s stack check is the *first* thing it does;
`convertToGray32`'s comes after the type guard and after the display range has been read, so
a stack of the wrong type refuses here rather than inside `StackConverter`. And
`convertToGray8` is reached only for one image — `Converter.convert` sends a stack straight
to `StackConverter` — where **`convertToGray32` is reached for both**, which makes it the
only row in `Image ▸ Type` whose stack path goes through this class.

TWO THINGS THIS FILE IS THE AUTHORITY ON
========================================

**`doScaling` is hard-coded `true` in 1.54p, and by commenting out rather than
deleting.** `ImageConverter.java:14-15`:

    //private static boolean doScaling = Prefs.getBoolean(Prefs.SCALE_CONVERSIONS,true);
    private static boolean doScaling = true;

So *Scale when converting* in `Edit ▸ Options ▸ Conversions…` is **session-scoped**
— it starts true every launch and nothing *persists* it. This sentence used to say
that nothing assigns it either, which is a different claim and a false one:
`Options.java:186` assigns the static whenever that dialog is accepted, and
[#189](https://github.com/aseeber/PyFiji/issues/189) measured what follows. The
effect reference drives `Conversions...` fifteen rows before `Image ▸ Type ▸ 8-bit`
with every checkbox unticked, so the committed cell for that row is the *unscaled*
conversion — a blank white stack — and 292 rows of the sweep after it inherited a
flag no column records. `tools/static_writers.py` is the census and the arithmetic.
A `scale.conversions` key read out of `IJ_Prefs.txt` would still be reproducing a
preference ij1 does not have; `CONTEXT.md`'s tenth standing caution is about
exactly this class of setting.

**A stack never reaches this method's body.** `convertToGray8` delegates and
returns at `:25-28`:

    if (imp.getStackSize()>1) {
        new StackConverter(imp).convertToGray8();
        return;
    }

The `return` is before the `Prefs.useInvertingLut` postlude at `:51-54`, so
**converting a stack does not apply the inverting LUT and converting one image
does.** `first-milestones.md` described the fixture's path as "`ImageConverter`'s
stack branch", which reads as though the body ran; it does not, and the milestone
fixture is a stack (#28). Corrected there, measured here.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import calibration, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, GRAY16, GRAY32, COLOR_256, COLOR_RGB
from pyfiji.ij1.lut import Lut, grayscale, inverting
# The general refusal, raised by four of the branches below. It lived *here* until
# [#118](https://github.com/aseeber/PyFiji/issues/118), for the reason `shortfall.py`
# gives: `Converter` was PyFiji's first command, so a conversion PyFiji had not built
# was the only shortfall there was. This module is one of its 30-odd callers now.
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.type_converter import (convert_float_to_byte, convert_rgb_to_byte,
                                       convert_short_to_byte)


class UnsupportedConversion(ValueError):
    """Stands in for the `IllegalArgumentException` ij1 throws for a conversion it
    genuinely does not support (`Converter.java:92`, `:132-140`).

    `Converter.convert` catches it and shows the *Supported Conversions* list, so
    this is a **reproduced** error path and not a PyFiji shortfall.

    **This one stays here and `NotTranscribed` did not** (#118). The two are the same
    sentence in a reader's head — *PyFiji will not do that* — and they are opposite
    facts: this is ij1 declining, and a shortfall is PyFiji not having built ij1's
    answer. That is also why it is a `ValueError` while `NotTranscribed` is a
    `NotImplementedError`: they must stay **uncatchable together**, or one `except`
    clause reports Fiji's own supported conversions as unsupported. ADR 0008's
    Decision is the whole argument.
    """


def get_do_scaling() -> bool:
    """ImageConverter.getDoScaling, ImageConverter.java:391.

    Kept in `prefs` rather than in a module global here. ij1's home for it is a
    `static` field on this class, but `prefs.DO_SCALING` already exists to record
    *why* it is session-scoped, and two stores for one value is how the two
    disagree later. `prefs.set` writes nothing to disk, which is exactly ij1's
    behaviour for this key.
    """
    return prefs.get(prefs.DO_SCALING)


def set_do_scaling(value: bool) -> None:
    """ImageConverter.setDoScaling, ImageConverter.java:385."""
    prefs.set(prefs.DO_SCALING, bool(value))


def straight_line_through(min2: float, max2: float, max_range: int) -> tuple[float, float]:
    """`CurveFitter(x, y).doFit(STRAIGHT_LINE, false)` for the two points
    `(0, min2)` and `(max_range, max2)` — ImageConverter.java:105-113 — **as a closed
    form, because that is what it was measured to be.**

    `convertAndCalibrate` fits a straight line through exactly two points. A two-point
    least-squares straight line is the line through them, so the parameters ought to be
    `(min2, (max2 - min2) / max_range)` — but *ought to* is the reading, and ij1's
    `CurveFitter` is a simplex minimiser with a linear-regression fast path, so whether it
    lands on the closed form **bit for bit** is a measurement and not an argument.

    It does, on all 18 cases of `docs/wayfinder/calibrate-reference.tsv`'s `fit` group:
    both parameters recorded as `Double.doubleToRawLongBits`, beside the closed form
    computed in the same JVM, and every row answers `closed-form`. The cases cover the
    degenerate line (`min2 == max2`, where the slope is zero and the intercept is the
    value), a negative interval, a signed 16-bit span, and both values of `max_range`.

    **So PyFiji does not owe a `CurveFitter`**, and that is the whole of why this method
    is transcribed rather than refused. `curve_fitter.py` has `f()` — evaluating a fitted
    function — and no `do_fit`; adding one for this caller would have been a mechanism
    ticket (ADR 0014 counts those separately) and it is not needed.

    A `max_range` of zero is not reachable from either caller — `:104` is a two-way choice
    between 255 and 65535 — so no guard is transcribed for it.
    """
    return float(min2), (float(max2) - float(min2)) / max_range


def convert_and_calibrate(imp, type_name: str) -> None:
    """ImageConverter.convertAndCalibrate, ImageConverter.java:79-120.

    **Reachable, and the shortfall that used to stand here was the second half of a
    corrected claim.** `Prefs.calibrateConversions` cannot be true at *startup* — its load
    and its save are both commented out — and it is assigned inside a session by
    `Options.java:187`. #189 corrected the comment; this ticket built the row that does the
    assigning, so the branch is reachable in PyFiji too and the refusal had to go.

    WHAT SEPARATES THIS FROM `convertToGray8`'s OTHER ARM
    ====================================================
    One thing, and it moves pixels: `:86` calls `resetMinAndMax()` **before** converting,
    so the scale factor is over the image's own data range and not over the display range.
    `docs/wayfinder/calibrate-reference.tsv`'s `b16r` is the specimen that says so — its
    display range is 500..3000 and its pixels run 1000..65535, and the two arms return
    different digests off the same input. About half the specimens there return the *same
    pixels* on both arms and still differ, because of the second thing:

    **it always installs a calibration**, `STRAIGHT_LINE` with the fitted pair and the unit
    `"8-bit converted"` (`:114`). A pixel digest alone cannot see that, which is why the
    reference carries `calfunc`, `calunit` and `calibrated` as columns of their own.

    The display range afterwards is the *old* range put back through the *new* calibration
    (`:115-116`), so it comes out in calibrated units — and then the `ByteProcessor` it now
    lands on quantises it, `-1.9756721159060973..7.902688463624389` becoming `-2..8`. The
    reference records both: the unrounded pair in the `dbg` group's Log line, which is the
    only place `:117` makes it visible, and the stored pair in `range`.

    THE STACK ARM IS REACHABLE, AND NOT FROM HERE
    =============================================
    `convertToGray8` returns to `StackConverter` at `:25-28`, before the flag is ever read,
    so `:90`'s `stackSize>1` cannot be true on the path that leaves this module. It is
    reachable all the same: **`StackConverter.convertToGray8` carries its own copy of the
    same branch** (`StackConverter.java:45-50`) and calls straight back here. The reference
    measured that before the source was read — `st16`'s two rows differ — which is this
    map's own rule about reading working exactly as advertised.

    `:92`'s `new StackStatistics(imp)` is **not** a transcription PyFiji owes, and that is
    also measured rather than assumed. `StackStatistics` reports *calibrated* values, so on
    a calibrated specimen it answers something that is not a pixel — but `:91` disables the
    density calibration one line before it is constructed, and after that its `min`/`max`
    are the stack's raw extremes on every specimen (`stats` group's `disabled` door). So the
    arm is `planes.min()` and `planes.max()`, and both doors are in the table because a
    reference with only the disabled one would have been right for the wrong reason.

    **A selection is the other precondition, and it is a refusal** — `StackStatistics`
    restricts its histogram to the ROI and a whole-plane scan does not. See
    `_stack_extremes`.

    WHAT IS REFUSED, AND EACH BY NAME
    =================================
    `_stack_extremes` still refuses a stack with an active ROI (`StackStatistics` with a
    selection). The 32-bit `convert_to_byte` arm (`:99`, `:137`, reaching
    `TypeConverter.convertFloatToByte`) is now transcribed via `type_converter.convert_to_byte`.
    """
    from pyfiji.ij1.image_processor import Plane

    set_do_scaling(True)                                          # :80
    cal = imp.calibration                                         # :81
    stack_size = imp.stack_size()                                 # :83
    # :84-85 — read **before** the reset, and they are the range the *display* is showing.
    lo, hi = imp.display_range()
    imp.reset_min_and_max()                                       # :86
    min2, max2 = imp.display_range()                              # :87-88
    eight_bit = type_name == "8-bit"                              # :89
    if type_name not in ("8-bit", "16-bit"):
        # Not ij1's guard — ij1 has none, and `:98-101`'s `if (eightBitConversion)` sends
        # anything else down the 16-bit arm while `:114` stores the unrecognised string as
        # the calibration's unit. Two callers exist and they pass those two literals
        # (`:34`, `:72`, and `StackConverter.java:48`, `:131`); a third string is a caller
        # bug rather than a conversion, so it says so here instead of silently writing a
        # `"Lab Stack converted"` unit over a 16-bit conversion.
        raise ValueError(
            f"convertAndCalibrate takes '8-bit' or '16-bit' (ImageConverter.java:89, "
            f":104), not {type_name!r}")

    if stack_size > 1:                                            # :90
        cal.disable_density_calibration()                         # :91
        # :92-94 — `StackStatistics` after the line above is the raw extremes; see the
        # docstring's `stats` paragraph for the measurement that says so. Walked plane by
        # plane rather than through `ArrayPlanes.array`, because `PlaneSource` is the
        # contract and a `FilePlanes` stack has no single array to take a `min()` of.
        min2, max2 = _stack_extremes(imp)
        _convert_stack(imp, eight_bit, min2, max2)                # :95
    elif not eight_bit:
        # **:101, and it needs no ladder where `:99`'s arm below has one.**
        # `ip.convertToShort(true)` is `TypeConverter.convertToShort`, whose four arms are
        # all built — `convertByteToShort`, the `case SHORT` identity,
        # `convertFloatToShort`, and the RGB two-step — so the type this arrives with
        # changes which method runs and not whether one exists. The 8-bit arm's three
        # refusals are the asymmetry, not this.
        #
        # `ip` in ij1 is the **live** processor and `:86`'s `resetMinAndMax` has already
        # written `min2`/`max2` into it, so the conversion scales by the image's own data
        # range. ADR 0007 keeps the range off the plane, hence the explicit
        # `set_min_and_max` — and it goes through `image_processor`'s so the *rounding* is
        # the source type's: `ShortProcessor.setMinAndMax` rounds to an int and
        # `FloatProcessor`'s narrows to float32 (`:272-273` against `:128-129`). Both
        # callers reach this arm with a 32-bit image, which is the one that does **not**
        # round, so a `java_round` here would have been wrong in the only place it runs.
        from pyfiji.ij1 import image_processor, type_converter

        plane = image_processor.set_min_and_max(
            Plane(imp.plane(), imp.image_type), min2, max2)
        out = type_converter.convert_to_short(plane, True)         # :101
        imp.set_processor(None, out.pixels, GRAY16)                 # :102
        # `:74`'s constructor scan, for `convert_to_gray16`'s reason — and **`:118`
        # overwrites it two statements below**, which is why the 8-bit arm's
        # `_reset_byte_range` is equally invisible in any cell. Written because ij1
        # executes it, not because a test can tell: `CONTEXT.md`'s thirty-ninth caution.
        imp.set_display_range(*Plane(out.pixels, GRAY16).range())
    else:                                                         # :96
        # :97-102 — `ip.convertToByte(true)`, and the `true` is not `getDoScaling()`:
        # this arm scales unconditionally.
        #
        # **Substituting `get_do_scaling()` for the literal is an equivalent mutant**, and
        # recorded rather than killed because the equivalence *is* the transcribed fact:
        # `:80` set the static true as this method's first statement and nothing between
        # can move it, which is precisely why ij1 puts that line where it does. A test
        # separating the two would have to reach in and change the static mid-method, i.e.
        # test a state the method cannot be in.
        #
        # **Which method `convertToByte` is depends on the processor**, so the refusal has
        # to as well. A single `!= GRAY16` guard named `convertFloatToByte` for every type
        # it turned away, including an 8-bit image, where the method ij1 reaches is the
        # identity and there is nothing to build. `dbg/a8` is the row that said so.
        if imp.image_type == GRAY16:
            # **No rounding here and there is one in `_convert_stack`**, which looks like an
            # inconsistency and is the difference between the two arms in ij1: `convertStack`
            # goes through `ip1.setMinAndMax(min, max)` (`:135`), whose `ShortProcessor`
            # override rounds, and this arm never calls it at all — `convertToByte` reads the
            # processor's own min and max, which `resetMinAndMax` has just set from the
            # pixels. A `java_round` here transcribes nothing. It made no difference to any
            # measurable cell either, because both arms' bounds are integral on every
            # reachable input; a mutation pass found it that way and it came out rather than
            # being kept as harmless.
            out = convert_short_to_byte(imp.plane(), min2, max2, True)
            imp.set_processor(None, out, GRAY8)
            _reset_byte_range(imp)
        elif imp.image_type == GRAY8:
            # `TypeConverter.convertToByte` returns the `ByteProcessor` it was handed
            # (`TypeConverter.java:35-36`, the `case BYTE: return ip;` arm of `:33-46`),
            # so `:102`'s `setProcessor` installs the same
            # pixels back and the whole of this arm's effect is the postlude below.
            # Unreachable from `convertToGray8`, whose guard at `:30` excludes GRAY8 —
            # and `convertAndCalibrate` is `public static`, so ADR 0020's hosted code can
            # call it directly and the reference has both doors.
            pass
        else:
            from pyfiji.ij1 import type_converter

            out = type_converter.convert_to_byte(imp.processor(), True)  # :99
            imp.set_processor(None, out.pixels, GRAY8)                   # :102
            if imp.image_type == GRAY8 and out.palette is None:
                imp.color_model = grayscale()
                imp.luts = [grayscale()]
            _reset_byte_range(imp)

    max_range = 255 if eight_bit else 65535                       # :104
    parameters = straight_line_through(min2, max2, max_range)     # :105-113
    # :114 — and `cal` is the **live** calibration object, mutated after the processor was
    # replaced. `set_processor`/`set_stack` do not install a copy over it, so the write
    # lands; `imp.calibration` is read back rather than `cal` wherever that matters.
    cal.set_function(calibration.STRAIGHT_LINE, parameters, type_name + " converted")
    lo = cal.get_raw_value(lo)                                    # :115
    hi = cal.get_raw_value(hi)                                    # :116
    # :117 — `if (IJ.debugMode) IJ.log(...)`. PyFiji has no `IJ.debugMode`, so the line is
    # a no-op here rather than a shortfall: nothing can set the flag, and the pair it
    # would print is the pair `:118` stores unrounded. The reference's `dbg` group is
    # where that pair is recorded, because it is invisible after the quantisation below.
    imp.set_display_range(lo, hi)                                 # :118
    imp.repaint_window()                                          # :119


def _stack_extremes(imp) -> tuple[float, float]:
    """`new StackStatistics(imp).min/max` for an **uncalibrated** stack,
    ImageConverter.java:92-94.

    Not a transcription of `StackStatistics` and not a stand-in for one: it is the answer
    that class gives in this one context, measured. `docs/wayfinder/calibrate-reference.tsv`'s
    `stats` group asks the question twice per specimen — once as built and once after
    `disableDensityCalibration()`, which is what `:91` has just done — and the second door
    answers the raw extremes on all eight. Called anywhere else, `StackStatistics` answers
    calibrated values and this function would be wrong, which is why it is private and its
    one caller is the line below `:91`.

    **The guard is what makes `:91` load-bearing here, and it is there because a mutation
    pass said it was not.** Deleting `cal.disable_density_calibration()` from the caller
    survived every test: a raw numpy scan does not care whether a calibration is installed,
    where `StackStatistics` does, so PyFiji agreed with ij1 for a reason PyFiji did not
    have. That is an equivalent mutant *today* and a live defect the day this function is
    replaced by a real `StackStatistics` — so rather than record it as equivalent, the
    precondition the docstring already claimed is asserted.

    **AND IT RESTRICTS TO THE SELECTION, WHICH IS THE SECOND PRECONDITION AND A REFUSAL.**
    `StackStatistics.sum16BitHistograms` (`StackStatistics.java:255-263`) reads
    `imp.getRoi()` and sets it on each slice before taking the histogram, so `min2`/`max2`
    come from *inside* the selection. A whole-plane scan is simply wrong there — measured,
    not argued: `docs/wayfinder/calibrate-reference.tsv`'s `roi` and `noroi` groups drive
    the same specimen with and without a 2x1 rectangle, and on `stroi16` the pixels, the
    display range and **both calibration coefficients** all move.

    **No menu row can reach it, and the reason is one line in a third class**:
    `Converter.convert` deletes the ROI at `Converter.java:50` before converting and puts
    it back at `:141-142`. So the population of this refusal is the `public static` door
    alone, which ADR 0020's hosted code can take. It refuses rather than guessing, because
    the alternative is a silently wrong scale factor on an arm nothing else watches — and
    the first `roi` specimen this reference had could not tell the two apart, which is how
    close this came to being recorded as *"the ROI does not matter"*.
    """
    if imp.calibration.calibrated():
        raise AssertionError(
            "_stack_extremes stands in for StackStatistics, which reports CALIBRATED "
            "values; ImageConverter.java:91 disables the density calibration one line "
            "before :92 constructs it, and this image still has one")
    if imp.roi is not None:
        raise NotTranscribed(
            "StackStatistics with a selection (StackStatistics.java:255-263) — "
            "ImageConverter.java:92 takes its scaling range from inside the ROI, and "
            "PyFiji scans whole planes. Unreachable from a menu row, because "
            "Converter.java:50 deletes the selection before converting")
    nT, nZ, nC, _, _ = imp.planes.shape
    lo = hi = None
    for t in range(nT):
        for z in range(nZ):
            for c in range(nC):
                px = imp.planes.plane(t, z, c)
                p_lo, p_hi = float(px.min()), float(px.max())
                lo = p_lo if lo is None or p_lo < lo else lo
                hi = p_hi if hi is None or p_hi > hi else hi
    return lo, hi


def _convert_stack(imp, eight_bit: bool, min2: float, max2: float) -> None:
    """ImageConverter.convertStack, ImageConverter.java:122-150 — **both arms**.

    ij1 walks the stack destructively — `:134`'s `getProcessor(1)` and `:140`'s
    `deleteSlice(1)` into a second
    stack — which reverses nothing and is transcribed as a straight iteration, the same
    reading `stack_converter.convert_to_gray8` takes of its own loop.

    **The range is set on each slice and the rounding is the SOURCE type's** (`:135`):
    `ip1.setMinAndMax(min, max)` is `ShortProcessor`'s `(int)Math.round(...)` for a 16-bit
    slice (`ShortProcessor.java:272-273`) and `FloatProcessor`'s bare `(float)` cast for a
    32-bit one (`FloatProcessor.java:128-129`) — so *which* rule applies is decided by the
    stack, and the two arms of this function arrive with different types by construction.
    The 8-bit arm is only ever reached with a 16-bit stack (its caller guards on it) and
    the 16-bit arm only with a 32-bit one (both of `convertAndCalibrate`'s callers pass
    `"16-bit"` under `type==GRAY32`), so the arm that rounds and the arm that does not are
    exactly the two that exist. `image_processor.set_min_and_max` is asked rather than the
    rule being spelled here, which is [#365](https://github.com/aseeber/PyFiji/issues/365)'s
    correction: a `java_round` at the top of this function was right for the only arm there
    was and would have been wrong for the arm it grew.

    After the range, `convertToByte` truncates its bounds (`int(dmin)`, matching
    `(int)ip.getMin()`) while `convertFloatToShort` uses them as floats — so round-then-
    truncate and truncate differ for any fractional bound on the 8-bit arm, and on the
    16-bit arm the fraction survives into the scale factor.

    **Equivalent mutant, recorded rather than killed**: on the 8-bit arm the rounding is
    invisible, because `_stack_extremes` returns a uint16 array's own extremes and those
    are integral on every input that reaches it. The step is kept because it is a line ij1
    executes and the equivalence is a property of the *specimens*, not of the method — a
    `StackStatistics` transcription that ever returned a fractional bound would make the two
    differ, which is the direction this file is heading in. On the 16-bit arm it is *not*
    invisible: a 32-bit stack's extremes are routinely fractional, and rounding them would
    move `65535.0/(max-min)`.

    `:149`'s `ImageConverter.record()` is the Recorder, which PyFiji does not have; it is
    the same absence `converter.py` records for the rest of the class.
    """
    from pyfiji.ij1 import image_processor, type_converter
    from pyfiji.ij1.image_plus import ArrayPlanes
    from pyfiji.ij1.image_processor import Plane

    nT, nZ, nC, h, w = imp.planes.shape
    # :129-130 — `inc = nSlices/20; if (inc<1) inc = 1;`, integer division, so a stack
    # reports progress about twenty times however long it is.
    n_slices = imp.stack_size()
    inc = max(n_slices // 20, 1)
    source = imp.image_type
    out = np.empty((nT, nZ, nC, h, w),
                   dtype=np.uint8 if eight_bit else np.uint16)
    i = 0
    for t in range(nT):
        for z in range(nZ):
            for c in range(nC):
                i += 1
                plane = image_processor.set_min_and_max(          # :135
                    Plane(imp.planes.plane(t, z, c), source), min2, max2)
                converted = (type_converter.convert_to_byte(plane, True)   # :137
                             if eight_bit else
                             type_converter.convert_to_short(plane, True))  # :139
                out[t, z, c] = converted.pixels
                if i % inc == 0:
                    IJ.show_progress(i / n_slices)                # :143
                    # :144 — "Converting to 16-bits", **on the 8-bit arm too**. The string
                    # is wrong in ij1 for half of this method's callers and it is
                    # user-visible, so it is reproduced rather than corrected per arm.
                    IJ.show_status(f"Converting to 16-bits: {i}/{n_slices}")
    # **`:147` then `:148`, and the order is ij1's rather than the obvious one**: the
    # progress bar is driven to full *before* the converted stack is installed, not after.
    # Writing these the other way round is the natural thing to do and a caller watching
    # `show_progress` would then see the bar finish one step late on every stack.
    IJ.show_progress(1.0)                                         # :147
    imp.set_stack(None, ArrayPlanes(out),                         # :148
                  GRAY8 if eight_bit else GRAY16)


class ImageConverter:
    """ImageConverter, ImageConverter.java:11-21."""

    def __init__(self, imp):
        self.imp = imp
        self.type = imp.image_type

    def convert_to_gray8(self):
        """ImageConverter.convertToGray8, ImageConverter.java:24-55."""
        imp = self.imp
        if imp.stack_size() > 1:
            # :25-28 — and the `return` skips the postlude below. See the docstring.
            from pyfiji.ij1.stack_converter import StackConverter
            StackConverter(imp).convert_to_gray8()
            return

        if self.type in (GRAY16, GRAY32):
            if prefs.get(prefs.CALIBRATE_CONVERSIONS):
                # :31-35. `Prefs.calibrateConversions` cannot be true AT STARTUP in
                # 1.54p — both its load and its save are commented out
                # (`Prefs.java:600`, `:633`). It can still be true *within* a
                # session: `Options.java:187` assigns it from the *Calibrate* box in
                # `Edit ▸ Options ▸ Conversions…` and `:190-191` reads it back. So
                # the branch is reachable in ij1 and this comment used to say it was
                # dead — #189's finding, one field over from `doScaling`'s.
                #
                # **It is reachable in PyFiji now too**, because #224 built that row:
                # `options.Options.conversions` is the assignment, and the shortfall
                # that used to stand here is discharged. What is still refused is
                # narrower and it is refused inside `convert_and_calibrate`, by the
                # method each arm needs.
                if self.type == GRAY16 and imp.calibration.calibrated():
                    # :32-33 — a *calibrated* 16-bit image is converted to 32-bit
                    # first, so `convertAndCalibrate` receives a FloatProcessor and
                    # the refusal it raises is `convertFloatToByte`'s. The detour
                    # itself is built, which is why it runs before the refusal
                    # rather than being folded into it: a reader of the traceback
                    # sees the conversion that happened and the one that did not.
                    self.convert_to_gray32()
                convert_and_calibrate(imp, "8-bit")               # :34
            else:
                # **`:36-37`, and it is ij1's `else` rather than a fall-through.** This
                # used to be straight-line code beneath the branch above, which was
                # harmless only while that branch could not return: it raised on every
                # path. Now that it converts, the two arms have to be exclusive or a
                # calibrated conversion would be immediately overwritten by an
                # uncalibrated one — the same pixels ij1 does *not* produce.
                if self.type == GRAY32:
                    # :36 again, reaching `TypeConverter.convertToByte`'s float case
                    # (`TypeConverter.java:39-40`) and so `convertFloatToByte`
                    # (`:76-89`). `imp.processor()` carries the display range, unset
                    # meaning scanned, which is what `create8BitImage` scales through:
                    # 0 at the minimum, 255 at the maximum. The palette rides along as
                    # ij1's `bp.setColorModel(ip.getColorModel())` (`:79`, `:85`).
                    out = convert_float_to_byte(imp.processor(), get_do_scaling())
                    imp.set_processor(None, out.pixels, GRAY8)
                    # A new ByteProcessor's range is 0..255 (`ByteProcessor.java:20`);
                    # on the unscaled arm `:86`'s `resetMinAndMax` says the same.
                    _reset_byte_range(imp)
                else:
                    lo, hi = imp.display_range()
                    out = convert_short_to_byte(imp.plane(), lo, hi, get_do_scaling())
                    # :36 — `imp.setProcessor(null, ip.convertToByte(doScaling))`. The
                    # explicit GRAY8 is the one thing that cannot be transcribed: ij1
                    # derives the type from the processor's Java class, and a `uint8`
                    # array is ambiguous between GRAY8 and COLOR_256.
                    imp.set_processor(None, out, GRAY8)
                    _reset_byte_range(imp)
            # :38 — `record()`, the Recorder, which PyFiji does not have. Both arms
            # reach it and neither returns, so `:50-54`'s `useInvertingLut` postlude
            # runs for the calibrated conversion exactly as it does for the plain one.
        elif self.type == COLOR_RGB:
            # :40-41 — `imp.setProcessor(null, ip.convertToByte(doScaling))`, straight
            # through `TypeConverter.convertRGBToByte`'s weighted loop. **This arm is
            # ij1's own `else if (type==ImagePlus.COLOR_RGB)` and it is not the same as
            # the `else` two branches below**, which rebuild a `ColorProcessor` from the
            # *displayed* image first (`:45-46`) and so bake the display range into the
            # pixels. Splitting them was #57's, and the split matters: `Dot Blot` reaches
            # this arm with a range of 0..255, and taking the `else` instead would agree
            # on that file and disagree the moment a range had been narrowed.
            #
            # `doScaling` never reaches the arithmetic — `convertRGBToByte`'s only use of
            # it is the dead `getNChannels()==1` guard (see `convert_rgb_to_byte`).
            out = convert_rgb_to_byte(imp.plane())
            # The explicit GRAY8 for the reason the 16-bit branch above gives, and the
            # colour model is **dropped** here, which is `:117`'s `cm = null`: the
            # resulting ByteProcessor has none and synthesises the grey ramp.
            imp.set_processor(None, out, GRAY8)
            imp.luts = [grayscale()]
            imp.color_model = grayscale()
            _reset_byte_range(imp)
        elif self.type in (GRAY8, COLOR_256):
            # :42-49, the two arms below `COLOR_RGB`, and **which one runs is decided by a
            # statistic rather than by the bit depth** — see `ImagePlus.is_pseudo_color_lut`.
            if imp.is_pseudo_color_lut():
                # :42-45. `setColorModel(createGrayscaleColorModel(invertedLut))` then
                # `updateAndDraw()`: no pixel is read and none is written. An ordinary grey
                # image lands here, because a grey ramp scores 0.0624 against the rule's 20
                # — which is why smFRETanalyzer's QC image can hand this method an already
                # 8-bit plane and get its own bytes back (#131).
                #
                # **`invertedLut` is read before the swap and handed on**, so an inverting
                # image stays inverting; `lut.inverting()` is that palette, named for
                # `Prefs.useInvertingLut` because that is its other caller.
                imp.color_model = inverting() if imp.is_inverted_lut() else grayscale()
            else:
                # :46-48 — `ip = new ColorProcessor(imp.getImage())`, then `convertToByte`.
                argb = imp.display_argb()                         # :47
                out = convert_rgb_to_byte(argb)                   # :48
                imp.set_processor(None, out, GRAY8)               # :48
                imp.luts = [grayscale()]
                imp.color_model = grayscale()
                _reset_byte_range(imp)
        else:
            raise UnsupportedConversion(f"no 8-bit conversion for type {self.type}")

        # :50-54 — the inverting-LUT postlude, single-image only.
        if (prefs.get(prefs.USE_INVERTING_LUT)
                and imp.image_type in (GRAY8, COLOR_256)
                and not imp.is_inverted_lut()
                and not imp.is_color_lut()):                    # :51
            from pyfiji.ij1 import image_processor
            from pyfiji.ij1.image_plus import ArrayPlanes

            current = imp.color_model
            if current is None:
                current = grayscale()
            inverted_lut = image_processor.invert_lut(current)    # :52
            image_processor.set_color_model(imp, inverted_lut)
            inv = image_processor.invert(imp.processor())         # :53
            if isinstance(imp.planes, ArrayPlanes):
                imp.planes.plane(0, 0, 0)[:] = inv.pixels
            else:
                imp.set_processor(None, inv.pixels, imp.image_type)

    def convert_to_gray16(self):
        """ImageConverter.convertToGray16, ImageConverter.java:58-77.

            if (type==ImagePlus.GRAY16) return;
            if (!(type==GRAY8||type==GRAY32||type==COLOR_RGB))
                throw new IllegalArgumentException("Unsupported conversion");
            if (imp.getStackSize()>1) { new StackConverter(imp).convertToGray16(); return; }
            ImageProcessor ip = imp.getProcessor();
            if (type==ImagePlus.GRAY32) record();
            imp.trimProcessor();
            if (Prefs.calibrateConversions && type==ImagePlus.GRAY32)
                convertAndCalibrate(imp,"16-bit");
            else {
                imp.setProcessor(null, ip.convertToShort(doScaling));
                imp.setCalibration(imp.getCalibration()); //update calibration
            }

        **THE GUARD HERE AND `StackConverter`'s DISAGREE, AND THE DISAGREEMENT IS REACHABLE.**
        `:61` admits `COLOR_RGB`; `StackConverter.java:128` does not — so an **RGB stack**
        passes this method's type test at `:61`, reaches the delegate at `:63-64`, and throws
        from inside `StackConverter` instead. Same `IllegalArgumentException`, same dialog,
        two different lines, and no route by which an RGB stack is ever converted to 16-bit
        even though the supported-conversions list this class's caller prints says nothing
        about stacks for that pair. A single RGB *image* does convert, through
        `TypeConverter.convertToShort`'s two-step `convertRGBToByte` then `convertByteToShort`
        (`TypeConverter.java:150-152`) — so it arrives capped at 255, which is
        `type_converter.convert_to_short`'s own finding.

        **`record()` is on one arm only** (`:68-69`), where `convertToGray8` reaches it on
        both. So a 32-bit source writes a macro option and an 8-bit one does not. Where the
        Recorder is declared missing for this whole class is `converter.py`, and it is not
        restated here — a second copy of one absence is what `tools/claim_audit.py` exists to
        find, and the four-line window `tools/silent_arms.py` reads would have attributed it
        to the `trimProcessor` sentence below.

        **`imp.trimProcessor()` is at `:70`, after `ip` was read at `:67`.** The order is
        load-bearing in ij1 for the reason `convertToGray32` has the same pair: `trimProcessor`
        drops the snapshot buffer, and `ip` is the live processor whose pixels `:74` still
        needs. Reading it after the trim would be the same object here, and is transcribed in
        ij1's order because the *next* statement is a conversion of it.

        **AND THERE IS NO `IJ.setMinAndMax` AT THE END**, which is the one asymmetry against
        `convertToGray32` that shows in a cell. `:74`'s new `ShortProcessor` runs
        `findMinAndMax` in its constructor, so the display range becomes the converted pixels'
        own extremes — where the 32-bit method carries the *calibrated* pre-conversion range
        across on purpose (`:188`). `command-effects.tsv:147`'s `after_a` names neither
        `img.dmin` nor `img.dmax`, and that silence is the measurement: specimen a is 8-bit at
        0..255 and `convertByteToShort` keeps its numbers, so slice 1's extremes are the same
        0..255 it went in with. A conversion that had *carried* the range would agree on that
        specimen and disagree on any image whose pixels do not reach both ends.
        """
        from pyfiji.ij1 import type_converter
        from pyfiji.ij1.image_processor import Plane
        from pyfiji.ij1.stack_converter import StackConverter

        imp = self.imp
        if self.type == GRAY16:                                      # :59-60
            return
        if self.type not in (GRAY8, GRAY32, COLOR_RGB):              # :61-62
            raise UnsupportedConversion("Unsupported conversion")
        if imp.stack_size() > 1:                                     # :63-66
            StackConverter(imp).convert_to_gray16()
            return
        ip = imp.processor()                                          # :67
        # :68-69 — `record()`, the Recorder, on the 32-bit arm only. See the docstring.
        imp.trim_processor()                                          # :70
        if prefs.get(prefs.CALIBRATE_CONVERSIONS) and self.type == GRAY32:
            convert_and_calibrate(imp, "16-bit")                      # :71-72
        else:
            out = type_converter.convert_to_short(ip, get_do_scaling())
            # :74. The explicit GRAY16 for the reason `convert_to_gray8` gives about GRAY8:
            # ij1 reads the type off the processor's Java class and a `uint16` array cannot
            # say it. The **range is left to be scanned** — `Plane(pixels, GRAY16).range()`
            # is `ShortProcessor.getMin`'s own `findMinAndMax`, which is what the new
            # processor's constructor did — so `set_processor` installing it reproduces
            # `:74`'s side effect rather than carrying the source's window forward.
            imp.set_processor(None, out.pixels, GRAY16)
            imp.set_display_range(*Plane(out.pixels, GRAY16).range())
            imp.set_calibration(imp.calibration)                      # :75

    def convert_to_gray32(self):
        """ImageConverter.convertToGray32, ImageConverter.java:170-189.

            if (type==ImagePlus.GRAY32) return;
            if (!(type==GRAY8||type==GRAY16||type==COLOR_RGB))
                throw new IllegalArgumentException("Unsupported conversion");
            Calibration cal = imp.getCalibration();
            double min = cal.getCValue(imp.getDisplayRangeMin());
            double max = cal.getCValue(imp.getDisplayRangeMax());
            if (imp.getStackSize()>1) {
                new StackConverter(imp).convertToGray32();
                IJ.setMinAndMax(imp, min, max);
                return;
            }
            ImageProcessor ip = imp.getProcessor();
            imp.trimProcessor();
            imp.setProcessor(null, ip.convertToFloat());
            imp.setCalibration(cal);
            IJ.setMinAndMax(imp, min, max);

        **This is the method `Converter` reaches for a stack as well as for one image**, and it
        is the only type in the submenu that works that way: `8-bit`, `16-bit`, `RGB Color`,
        `RGB Stack`, `HSB Stack`, `HSB (32-bit)`, `Lab Stack` and `8-bit Color` all call
        `StackConverter` directly from `Converter.convert`'s stack branch (`:72-91`), and
        `32-bit` calls this (`:76-77`). Two things come with the detour and both are observable:
        the type guard below, and the `IJ.setMinAndMax` at `:181` — measured as the difference
        between the reference's `ic` and `sc` rows for `sts16` (7232 against 40000).

        **COLOR_256 is not in the allowed set**, so `Image ▸ Type ▸ 32-bit` on an 8-bit colour
        image raises — and the *Supported Conversions* list agrees, offering
        `8-bit Color -> 8-bit (grayscale)` and `-> RGB Color` and nothing else.

        THE `getCValue`/`getRawValue` PAIR DOES NOT CANCEL, AND THAT IS THE WHOLE METHOD
        ==============================================================================

        `min` is read through the calibration *before* the conversion and written back through
        `IJ.setMinAndMax` — whose first two lines are `cal.getRawValue(...)` — *after* it. The
        two are inverses for a straight line, so read as a pair they do nothing.

        They do not cancel because the calibration is **gone** by then, twice over:

          1. `setProcessor` -> `setType` calls `getLocalCalibration().setImage(this)` whenever
         the type changed, and `Calibration.setImage` disables the density calibration for a
         32-bit image (`Calibration.java:290-294`). `cal` here is the **live object**, so
         this clears the very thing the local points at.
          2. `imp.setCalibration(cal)` at `:187` then installs a *copy* of that cleared object
         and `setImage`s it again.

        So `getRawValue` is asked of a `function == NONE` calibration and is the identity, and
        the stored range is the **calibrated** one — which is what the calibrated pixels need.
        A signed 16-bit image comes out at -32768..32767 with a matching range; keeping the
        calibration would have put the range back at 0..65535 over those pixels.

        `imp.setCalibration(cal)` is `:187`'s comment *"update calibration"* and it is not a
        no-op even though the object is already the image's: `setCalibration` **copies**, so the
        image stops sharing with whatever else held a reference — and the copy's `setImage` is
        what fixes `bitDepth` at 32 while keeping `valueUnit`.

        NOT HERE, AND NAMED: `record()` (`ImageConverter.java:152-168`) is called by
        `convertToGray8`, `convertToGray16`, `convertStack` and
        `StackConverter.convertToGray8` — and by **neither** 32-bit method. So the 32-bit arm
        writes no macro option and reads no preference, which is why
        `docs/wayfinder/convert32-env.tsv` records `calibrateConversions` and `useInvertingLut`
        as measurements rather than as inputs.
        """
        from pyfiji.ij1 import type_converter
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.stack_converter import StackConverter

        imp = self.imp
        if self.type == GRAY32:                                      # :172-173
            return
        if self.type not in (GRAY8, GRAY16, COLOR_RGB):              # :174-175
            raise UnsupportedConversion("Unsupported conversion")
        cal = imp.calibration                                        # :176
        lo, hi = imp.display_range()
        lo = cal.get_c_value(lo)                                     # :177
        hi = cal.get_c_value(hi)                                     # :178
        if imp.stack_size() > 1:                                     # :179-183
            StackConverter(imp).convert_to_gray32()                  # :180
            IJ.set_min_and_max(imp, lo, hi)                          # :181
            return
        ip = imp.processor()                                         # :184
        imp.trim_processor()                                         # :185
        # :186. **The palette survives and nothing here has to carry it**:
        # `convertByteToFloat` and `convertShortToFloat` both hand `ip.getColorModel()` to
        # the new `FloatProcessor` (`TypeConverter.java:223`, `:243`), and PyFiji's
        # `set_processor` does not touch `_color_model` — so an inverting LUT is still
        # inverting afterwards for the same reason it is in ij1, one store left alone rather
        # than two kept in step. `docs/wayfinder/convert32-reference.tsv`'s `inv8` row is
        # the only one whose `palette` cell is not the grey ramp, and it is what says so.
        out = type_converter.convert_to_float(ip, ip.c_table)
        imp.set_processor(None, out.pixels, GRAY32)
        imp.set_calibration(cal)                                     # :187
        IJ.set_min_and_max(imp, lo, hi)                              # :188

    def convert_to_rgb(self):
        """ImageConverter.convertToRGB, ImageConverter.java:192-202.

            if (imp.getBitDepth()==24) return;
            if (imp.getStackSize()>1) { new StackConverter(imp).convertToRGB(); return; }
            ImageProcessor ip = imp.getProcessor();
            imp.setProcessor(null, ip.convertToRGB());
            imp.setCalibration(imp.getCalibration()); //update calibration

        **ONE OF TWO `convertTo*` IN THIS CLASS THAT CANNOT THROW**, and that is the finding
        rather than an omission. `convertToGray16` and `convertToGray32` each throw for a
        type outside their triple and the five RGB-source methods below all throw *"Image
        must be RGB"*; this one converts whatever it is handed, because
        `TypeConverter.convertToRGB` has an answer for all four (`TypeConverter.java:248-255`:
        `case RGB` returns the processor and everything else goes `convertToByte(doScaling)`
        then `new ColorProcessor(ip2.createImage())`).

        **The other one is `convertToGray8`**, whose four-way ladder looks like a guard and is
        not: its final `else` at `:46-49` builds a `ColorProcessor` from the displayed image
        and converts, rather than throwing, and the four arms are exhaustive over ij1's five
        image types. So `Image ▸ Type ▸ 8-bit` and `Image ▸ Type ▸ RGB Color` are the two rows
        of the submenu that cannot reach the *Supported Conversions* dialog — and the list
        that dialog prints agrees, offering `-> 8-bit (grayscale)` and `-> RGB Color` from
        every source it names. (PyFiji's own `convert_to_gray8` ends in an
        `UnsupportedConversion` ij1 has no counterpart for; it is unreachable, because the
        arms above it answer all five types, and it is named here rather than removed under a
        ticket that does not own that row.)

        **The guard it does have is `getBitDepth()==24` and not `type==COLOR_RGB`**, which is
        the same set by a different reading: `getBitDepth` answers 24 for `COLOR_RGB` alone
        (`ImagePlus.java:1447-1457`). It matters as a fact about the *check*, because the
        sibling early-returns are written as `type==GRAY16` and `type==GRAY32` off the field
        this class captured in its constructor, and this one asks the image live.

        **No `trimProcessor()`**, unlike the 16-bit and 32-bit methods. So a snapshot taken
        before an `Image ▸ Type ▸ RGB Color` survives the conversion in ij1 as a buffer of
        the *old* pixel type, which nothing then reads.

        The display range afterwards is 0..255 for the reason `_reset_byte_range` gives —
        `ColorProcessor.java:18` is the same `int min=0, max=255` pair `ByteProcessor.java:20`
        has — and `command-effects.tsv:150` records exactly that on both specimens, `img.dmin=0`
        and `img.dmax=255`, moving from 60000/65535 on the 16-bit one.
        """
        from pyfiji.ij1 import type_converter
        from pyfiji.ij1.stack_converter import StackConverter

        imp = self.imp
        if imp.bit_depth() == 24:                                    # :193-194
            return
        if imp.stack_size() > 1:                                     # :195-198
            StackConverter(imp).convert_to_rgb()
            return
        ip = imp.processor()                                         # :199
        out = type_converter.convert_to_rgb(ip)                      # :200
        imp.set_processor(None, out.pixels, COLOR_RGB)
        _reset_byte_range(imp)
        imp.set_calibration(imp.calibration)                         # :201

    def convert_to_rgb_stack(self):
        """ImageConverter.convertToRGBStack, ImageConverter.java:205-233.

            if (type!=ImagePlus.COLOR_RGB) throw new IllegalArgumentException("Image must be RGB");
            ColorProcessor cp = (ColorProcessor)imp.getProcessor();
            byte[] R,G,B = new byte[width*height]; cp.getRGB(R, G, B);
            imp.trimProcessor();
            ColorModel cm = LookUpTable.createGrayscaleColorModel(false);
            ImageStack stack = new ImageStack(width, height, cm);
            stack.addSlice("Red", R); stack.addSlice("Green", G); stack.addSlice("Blue", B);
            imp.setStack(null, stack);
            imp.setDimensions(3, 1, 1);
            if (imp.isComposite()) ((CompositeImage)imp).setMode(IJ.GRAYSCALE);

        `color_processor.get_rgb` extracts the three 8-bit channels (dropping alpha, per
        `ColorProcessor.java:527-538`), `imp.trim_processor()` clears any paste snapshot,
        and `_install_three_channel_stack` installs the `"Red"`, `"Green"`, `"Blue"` stack
        with dimensions `(3, 1, 1)` and grayscale 0..255 LUTs.
        """
        from pyfiji.ij1 import color_processor, composite_image

        if self.type != COLOR_RGB:                                   # :206-207
            raise UnsupportedConversion("Image must be RGB")
        imp = self.imp
        r, g, b = color_processor.get_rgb(imp.processor())           # :211-220
        _install_three_channel_stack(
            imp, GRAY8, (("Red", r), ("Green", g), ("Blue", b)))     # :221-230
        if imp.composite:                                            # :231-232
            composite_image.set_mode(imp, composite_image.GRAYSCALE)

    def convert_to_hsb(self):
        """ImageConverter.convertToHSB, ImageConverter.java:236-248 — `getHSBStack`.

            if (type!=ImagePlus.COLOR_RGB) throw new IllegalArgumentException("Image must be RGB");
            ColorProcessor cp = (ColorProcessor)imp.getProcessor();
            ImageStack stack = cp.getHSBStack();
            imp.trimProcessor();
            imp.setStack(null, stack);
            imp.setDimensions(3, 1, 1);

        `color_processor.get_hsb` transcribes `ColorProcessor.getHSB(byte[],byte[],byte[])`
        (`ColorProcessor.java:444-457`) via `java_color.rgb_to_hsb` and the widening
        `(byte)((int)(hsb[i]*255.0))` truncation (`:453-455`), then
        `ColorProcessor.getHSBStack` (`:477-490`) builds three 8-bit slices labelled
        `"Hue"`, `"Saturation"`, `"Brightness"` with a grayscale color model and 0..255
        display range.
        """
        from pyfiji.ij1 import color_processor

        if self.type != COLOR_RGB:                                   # :237-238
            raise UnsupportedConversion("Image must be RGB")
        imp = self.imp
        h, s, b = color_processor.get_hsb(imp.processor())           # :240-244, ColorProcessor:477-490
        _install_three_channel_stack(
            imp, GRAY8, (("Hue", h), ("Saturation", s), ("Brightness", b)))  # :245-247

    def convert_to_hsb32(self):
        """ImageConverter.convertToHSB32, ImageConverter.java:251-263 — `getHSB32Stack`.

        The 32-bit float counterpart of `convert_to_hsb` via
        `ColorProcessor.getHSB(float[],float[],float[])` (`ColorProcessor.java:460-473`) and
        `getHSB32Stack` (`:494-507`), storing unquantised `float32` `hsb[0..2]` values in
        `"Hue"`, `"Saturation"`, `"Brightness"` slices. Because `getHSB32Stack` leaves the
        stack range unset (`Double.MAX_VALUE`), `imp.setStack` + `getProcessor(1)` scans slice
        1 (`Hue`) with `FloatProcessor.findMinAndMax`, and that range persists across slice
        switches on the reused processor.

        **`imp.setDimensions(3, 1, 1)` and not `(3, nSlices, 1)`**, which is the asymmetry
        against `StackConverter.convertToHSB32Hyperstack` (`StackConverter.java:328`) — this
        method's input is one plane, so the three channels are all there is.
        """
        from pyfiji.ij1 import color_processor, java_color

        if self.type != COLOR_RGB:                                   # :252-253
            raise UnsupportedConversion("Image must be RGB")
        imp = self.imp
        r, g, b = color_processor.get_rgb(imp.processor())
        h, s, b = java_color.rgb_to_hsb(r, g, b)                     # :255-259, ColorProcessor:494-507
        _install_three_channel_stack(
            imp, GRAY32, (("Hue", h), ("Saturation", s), ("Brightness", b)))  # :260-262

    def convert_to_lab(self):
        """ImageConverter.convertToLab, ImageConverter.java:266-281.

            if (type!=ImagePlus.COLOR_RGB) throw new IllegalArgumentException("Image must be RGB");
            ColorSpaceConverter converter = new ColorSpaceConverter();
            ImagePlus imp2 = converter.RGBToLab(imp);
            Point loc = null; ImageWindow win = imp.getWindow();
            if (win!=null) loc = win.getLocation();
            ImageWindow.setNextLocation(loc);
            imp2.show(); imp.hide(); imp2.copyAttributes(imp);
            imp.changes = false; imp.close();

        Builds a second `ImagePlus` via `ColorSpaceConverter.RGBToLab`, displays it
        (through `imp2.show()` when a UI/batch/macro host is wired, or registering as
        the current image headless), hides `imp`, copies attributes onto `imp2`, and
        closes `imp` without prompting to save (`imp.changes = False`).
        """
        from pyfiji.ij1.color_space_converter import ColorSpaceConverter

        imp = self.imp
        if self.type != COLOR_RGB:                                   # :267-268
            raise UnsupportedConversion("Image must be RGB")
        imp2 = ColorSpaceConverter().rgb_to_lab_image(imp)           # :269-270
        win = imp.get_window()                                       # :272
        if win is not None:                                          # :273-275
            # `loc = win.getLocation(); ImageWindow.setNextLocation(loc)`: window cascade
            # placement is skipped because `ij1/` does not position Qt windows directly.
            pass
        _show_headless_safe(imp2)                                    # :276
        imp.hide()                                                   # :277
        _copy_attributes(imp2, imp)                                  # :278
        imp.changes = False                                          # :279
        imp.close()                                                  # :280

    def convert_rgb_stack_to_rgb(self):
        """ImageConverter.convertRGBStackToRGB, ImageConverter.java:284-307.

            int stackSize = imp.getStackSize();
            if (stackSize<2 || stackSize>3 || type!=ImagePlus.GRAY8)
                throw new IllegalArgumentException("2 or 3 slice 8-bit stack required");
            byte[] R = stack.getPixels(1); G = getPixels(2); B = stackSize>2?getPixels(3):new byte[..];
            imp.trimProcessor();
            ColorProcessor cp = new ColorProcessor(width, height);
            cp.setRGB(R, G, B);
            if (imp.isInvertedLut()) cp.invert();
            imp.setImage(cp.createImage());
            imp.killStack();
            if (IJ.isLinux()) imp.setTitle(imp.getTitle());

        **Reached only through `Converter.convert:60-62`'s `stack.isRGB()`**, which is a test
        on slice 1's *label* being `"Red"` (`ImageStack.java:360-362`) — so a 3-slice 8-bit
        stack is turned into an RGB image only if something labelled it, and the only thing
        that does is `convertToRGBStack` above.

        **A two-slice stack is legal here and the blue channel is then zeros** (`:294-297`),
        which is the one arm of the five that a reading of the menu would not predict.
        """
        from pyfiji.ij1 import color_processor, image_processor, image_stack
        from pyfiji.ij1.image_processor import Plane

        imp = self.imp
        size = imp.stack_size()                                      # :285
        if size < 2 or size > 3 or self.type != GRAY8:               # :286-287
            raise UnsupportedConversion("2 or 3 slice 8-bit stack required")
        width, height = imp.width, imp.height                        # :288-289
        stack = image_stack.stack_of(imp)                            # :290
        r = stack.get_pixels(1)                                      # :291
        g = stack.get_pixels(2)                                      # :292
        b = (stack.get_pixels(3) if size > 2                         # :293-297
             else np.zeros((height, width), dtype=np.uint8))
        imp.trim_processor()                                         # :298
        packed = color_processor.set_rgb(r, g, b)                    # :299-300
        if imp.is_inverted_lut():                                    # :301
            packed = image_processor.invert(Plane(packed, COLOR_RGB)).pixels  # :302
        _install_rgb_from_stack(imp, packed)                         # :303-304

    def convert_hsb_to_rgb(self):
        """ImageConverter.convertHSBToRGB, ImageConverter.java:310-326.

            if (imp.getStackSize()!=3) throw new IllegalArgumentException("3-slice 8-bit stack required");
            byte[] H,S,B = stack.getPixels(1..3);
            imp.trimProcessor();
            ColorProcessor cp = new ColorProcessor(width, height);
            cp.setHSB(H, S, B);
            imp.setImage(cp.createImage()); imp.killStack();

        **The guard reads `getStackSize()!=3` and says nothing about the bit depth** even
        though its own message claims *"3-slice 8-bit stack required"* — the cast that would
        fail is `(byte[])stack.getPixels(1)` at `:314`, a `ClassCastException` rather than
        the `IllegalArgumentException` `Converter.convert` catches. Reached only through
        `Converter.convert:63`'s `stack.isHSB()`, which *does* test `bitDepth==8`
        (`ImageStack.java:365-367`), so the mismatch is unreachable from a click and live
        through the public door.
        """
        from pyfiji.ij1 import color_processor, image_stack

        imp = self.imp
        if imp.stack_size() != 3:                                    # :311-312
            raise UnsupportedConversion("3-slice 8-bit stack required")
        if imp.image_type not in (GRAY8, COLOR_256):                 # :314-316 `(byte[])`
            raise TypeError(
                "ij.process.ImageProcessor pixels cannot be cast to byte[] "
                "(ImageConverter.java:314)")
        stack = image_stack.stack_of(imp)                            # :313
        h = stack.get_pixels(1)                                      # :314
        s = stack.get_pixels(2)                                      # :315
        b = stack.get_pixels(3)                                      # :316
        imp.trim_processor()                                         # :319
        packed = color_processor.set_hsb(h, s, b)                    # :320-321
        _install_rgb_from_stack(imp, packed)                         # :322-323

    def convert_hsb32_to_rgb(self):
        """ImageConverter.convertHSB32ToRGB, ImageConverter.java:329-345.

        The float overload of the same three lines, and **its message is copied from the
        8-bit method without being corrected** — `"3-slice 8-bit stack required"` for a
        method whose `:333-335` casts to `float[]`. Reproduced, because it is the string a
        user sees; `Converter.convert:66`'s `stack.isHSB32()` is what routes here and it
        tests `bitDepth==32`.

        `setHSB(float[],float[],float[])` (`ColorProcessor.java:594-597`) passes the floats
        to `Color.HSBtoRGB` **unclamped**, where the byte overload divides by 255 first.
        """
        from pyfiji.ij1 import color_processor, image_stack

        imp = self.imp
        if imp.stack_size() != 3:                                    # :330-331
            raise UnsupportedConversion("3-slice 8-bit stack required")
        if imp.image_type != GRAY32:                                 # :333-335 `(float[])`
            raise TypeError(
                "ij.process.ImageProcessor pixels cannot be cast to float[] "
                "(ImageConverter.java:333)")
        stack = image_stack.stack_of(imp)                            # :332
        h = stack.get_pixels(1)                                      # :333
        s = stack.get_pixels(2)                                      # :334
        b = stack.get_pixels(3)                                      # :335
        imp.trim_processor()                                         # :338
        packed = color_processor.set_hsb(h, s, b)                    # :339-340
        _install_rgb_from_stack(imp, packed)                         # :341-342

    def convert_lab_to_rgb(self):
        """ImageConverter.convertLabToRGB, ImageConverter.java:348-355.

            if (imp.getStackSize()!=3) throw new IllegalArgumentException("3-slice 32-bit stack required");
            ImagePlus imp2 = new ColorSpaceConverter().LabToRGB(imp);
            imp2.setCalibration(imp.getCalibration());
            imp.setImage(imp2);

        **`imp.setImage(ImagePlus)` and not `setImage(Image)`**, unlike the three siblings
        above — a different overload that copies the second image's stack, type and
        calibration into the first, so this one does *not* swap the window the way
        `convertToLab` does.
        """
        from pyfiji.ij1.color_space_converter import ColorSpaceConverter

        imp = self.imp
        if imp.stack_size() != 3:                                    # :349-350
            raise UnsupportedConversion("3-slice 32-bit stack required")
        imp2 = ColorSpaceConverter().lab_to_rgb_image(imp)           # :351-352
        imp2.set_calibration(imp.calibration)                        # :353
        imp.set_image(imp2)                                          # :354
        imp.slice_labels = imp2.slice_labels
        imp.display_mode = None
        _reset_byte_range(imp)

    def convert_rgb_to_indexed_color(self, n_colors: int):
        """ImageConverter.convertRGBtoIndexedColor, ImageConverter.java:359-381.

            if (type!=ImagePlus.COLOR_RGB) throw new IllegalArgumentException("Image must be RGB");
            if (nColors<2) nColors = 2;
            if (nColors>256) nColors = 256;
            IJ.showProgress(0.1); IJ.showStatus("Grabbing pixels");
            ImageProcessor ip = imp.getProcessor(); ip.snapshot();
            int[] pixels = (int[])ip.getPixels();
            imp.trimProcessor();
            MedianCut mc = new MedianCut(pixels, width, height);
            ImageProcessor ip2 = mc.convertToByte(nColors);
            imp.setProcessor(null, ip2);
            imp.setTypeToColor256();

        **The clamps are here and `Converter.getNumber` has its own pair**, so a click's
        count is clamped twice and the public door once — see `converter._get_number`.

        `ip.snapshot()` at `:371` is taken **before** `trimProcessor()` at `:373` drops it,
        which is the one statement in this method that cannot matter: ij1 fills the snapshot
        buffer and throws it away two lines later. Transcribed as a comment rather than a
        call, because PyFiji's undo is `ij1/undo.py`'s and not a processor buffer.

        `ij.process.MedianCut` is 527 lines of Heckbert median-cut colour quantisation with a
        32x32x32 histogram, and `setTypeToColor256` is the type assignment that makes the
        result `COLOR_256` rather than `GRAY8` — the ambiguity `set_processor`'s explicit
        type parameter exists for.

        **The quantiser arrived at [#606](https://github.com/aseeber/PyFiji/issues/606)**,
        built because `GifWriter.java:91` calls this method once per slice of an 8-bit stack
        with an overlay — so `command-effects.tsv:71`'s first digest is this method's output
        run through ij1's own LZW. `ij1/median_cut.py` is the transcription, and the palette
        it hands back is **`ncubes` entries long and not 256**: a quantisation that ran out
        of cubes to split stops early, and `GifWriter.Process8bitCLT:423` reads exactly that
        length off `getMapSize()`.

        `imp.setProcessor(null, ip2)` installs a *fresh* `ByteProcessor`, whose `min`/`max`
        fields are 0 and 255 (`ByteProcessor.java:19`) — so the display window the RGB image
        was carrying does not survive, and the LUT is replaced here rather than ramped.
        """
        from pyfiji.ij1 import median_cut as median_cut_mod

        imp = self.imp
        if self.type != COLOR_RGB:                                   # :360-361
            raise UnsupportedConversion("Image must be RGB")
        n_colors = max(2, min(256, int(n_colors)))                   # :362-363
        width = imp.width                                            # :368
        height = imp.height                                          # :369
        pixels = imp.plane()                                         # :372, after :371's
        # `ip.snapshot()` at `:371` fills a buffer that `trimProcessor()` drops two lines
        # later; PyFiji's undo is `ij1/undo.py`'s, so the pair is a comment.
        imp.trim_processor()                                         # :373
        mc = median_cut_mod.MedianCut(pixels, width, height)         # :377
        pixels8, cm = mc.convert_to_byte(n_colors)                   # :378
        imp.set_processor(None, pixels8, GRAY8)                      # :379
        imp.luts = [Lut(cm.palette)]
        imp.color_model = Lut(cm.palette)
        imp.set_type_to_color256()                                   # :380


def _reset_byte_range(imp):
    """Put the converted image's display range at 0..255.

    **In ij1 this is not a call at all** — `ByteProcessor` declares
    `private int min=0, max=255` (`ByteProcessor.java:20`) and its constructor
    never touches them, so a freshly built one simply *has* the full range and
    `setProcessor` installing it is what makes the range 0..255.

    **`ColorProcessor.java:18` is the same pair**, which is why `convert_to_rgb` calls this
    too as of [#365](https://github.com/aseeber/PyFiji/issues/365): an RGB processor's range
    is 0..255 whatever its packed pixels are, and `Plane.range()` already answers that for
    `COLOR_RGB`. `command-effects.tsv:150` is the measurement — `img.dmin=60000>0` and
    `img.dmax=65535>255` on the 16-bit specimen.

    PyFiji keeps the range on the `Lut` rather than on the plane (ADR 0007), so
    the old 16-bit range would survive the swap and the converted image would
    display scaled by 0..10870. The explicit set is therefore reproducing ij1's
    field initialiser, and every `dispmax_after` in
    `docs/wayfinder/convert-reference.tsv` is the measurement that says 255.
    """
    for lut in imp.luts:
        lut.min, lut.max = 0.0, 255.0


def _install_three_channel_stack(
    imp,
    image_type: int,
    labeled_slices: tuple[tuple[str, np.ndarray], ...],
) -> None:
    """Trim the processor, install a 3-slice stack, and reshape to `(3, 1, 1)`."""
    from pyfiji.ij1 import float_processor, image_stack

    imp.trim_processor()                                             # :221 / :245 / :260
    cm = grayscale()                                                 # :224 / ColorProcessor:484 / :501
    stack = image_stack.Stack(imp.width, imp.height, image_type,
                              palette=cm.palette)                    # :225 / :485 / :502
    for label, pixels in labeled_slices:
        stack.add_slice(pixels, label)
    image_stack.set_stack(imp, stack)                                # :229 / :246 / :261
    imp.set_dimensions(3, 1, 1)                                      # :230 / :247 / :262
    imp.color_model = cm
    imp.luts = [grayscale() for _ in range(3)]
    if image_type == GRAY8:
        _reset_byte_range(imp)
    else:
        lo, hi = float_processor.find_min_and_max(labeled_slices[0][1])
        for lut in imp.luts:
            lut.min, lut.max = lo, hi


def _install_rgb_from_stack(imp, packed: np.ndarray) -> None:
    """Install packed RGB plane onto `imp`, replacing its stack (`ImagePlus.setImage`, ImagePlus.java:647-670)."""
    imp.roi = None                                               # :647
    imp.set_processor(None, packed, COLOR_RGB)                   # :660-664
    imp.composite = False
    imp.display_mode = None
    imp.luts = [grayscale()]
    imp.color_model = grayscale()
    _reset_byte_range(imp)
    imp.has_stack = False
    imp.slice_labels = None
    imp.trim_processor()
    if imp.win is not None:                                      # :666-670
        imp.repaint_window()


def _show_headless_safe(imp2) -> None:
    """Call `imp2.show()` when a UI/batch/macro host is wired; otherwise register as temp current."""
    from pyfiji.ij1 import image_plus, macro
    from pyfiji.ij1.window_manager import WindowManager

    if image_plus.show_listener is not None or macro.is_batch_mode() or IJ.is_macro():
        imp2.show()
    else:
        WindowManager.set_temp_current_image(imp2)


def _copy_attributes(dst, src) -> None:
    """ImagePlus.copyAttributes, ImagePlus.java:2696-2713."""
    from pyfiji.ij1 import plot as plot_mod

    if src is None or src.get_window() is not None:              # :2698-2699
        raise ValueError("Source image is null or displayed")
    dst.id = src.id                                              # :2700
    dst.set_title(src.title)                                     # :2701
    dst.set_calibration(src.calibration)                         # :2702
    fi = src.original_file_info()                                # :2703
    if fi is not None:                                           # :2704-2705
        dst.file_info = fi
    info = src.get_property("Info")                              # :2706
    if info is not None:                                         # :2707-2708
        dst.set_property("Info", info)
    dst.set_properties(src.properties_as_array())                # :2709
    plot_obj = src.get_property(plot_mod.PROPERTY_KEY)           # :2710
    if plot_obj is not None:                                     # :2711-2712
        dst.set_property(plot_mod.PROPERTY_KEY, plot_obj)
