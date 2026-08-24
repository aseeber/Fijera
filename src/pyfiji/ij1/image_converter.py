"""TRANSCRIPTION — ij/process/ImageConverter.java, one image's type change.

`convertToGray8` (milestone 1's conversion, `docs/wayfinder/first-milestones.md`) and
`convertToGray32` (#92's). The other seven `convertTo*` methods are added when a menu row
needs them.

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

from pyfiji.ij1 import prefs
from pyfiji.ij1.image_plus import GRAY8, GRAY16, GRAY32, COLOR_256, COLOR_RGB
from pyfiji.ij1.lut import grayscale, inverting
# The general refusal, raised by four of the branches below. It lived *here* until
# [#118](https://github.com/aseeber/PyFiji/issues/118), for the reason `shortfall.py`
# gives: `Converter` was PyFiji's first command, so a conversion PyFiji had not built
# was the only shortfall there was. This module is one of its 30-odd callers now.
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.type_converter import convert_rgb_to_byte, convert_short_to_byte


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
                # dead — #189's finding, one field over from `doScaling`'s. It is
                # unreachable in PyFiji only because `Conversions...` is not built,
                # which makes this a shortfall rather than dead code. The guard is
                # transcribed so the shape of the method survives.
                raise NotTranscribed(
                    "ImageConverter.convertAndCalibrate (:34) — reachable in 1.54p "
                    "only after Edit > Options > Conversions sets Calibrate, which "
                    "PyFiji has not built")
            if self.type == GRAY32:
                raise NotTranscribed(
                    "TypeConverter.convertFloatToByte (TypeConverter.java:76) — "
                    "32-bit to 8-bit is not milestone 1's conversion")
            lo, hi = imp.display_range()
            out = convert_short_to_byte(imp.plane(), lo, hi, get_do_scaling())
            # :36 — `imp.setProcessor(null, ip.convertToByte(doScaling))`. The
            # explicit GRAY8 is the one thing that cannot be transcribed: ij1
            # derives the type from the processor's Java class, and a `uint8`
            # array is ambiguous between GRAY8 and COLOR_256.
            imp.set_processor(None, out, GRAY8)
            _reset_byte_range(imp)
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
                # :46-48. `ip = new ColorProcessor(imp.getImage())` — the **displayed**
                # image, so with a display range of 50..200 the ramp is baked into the
                # pixels and this is not the no-op it looks like. It needs `createImage`
                # and `ColorProcessor(Image)`, neither of which is transcribed.
                raise NotTranscribed(
                    "ImageConverter.convertToGray8's ColorProcessor arm (:46-48) — reached "
                    "only by a palette ij1's isPseudoColorLut statistic calls real colour, "
                    "and NOT a no-op, because ij1 rebuilds the ColorProcessor from "
                    "getImage() and so bakes the display range into the pixels")
        else:
            raise UnsupportedConversion(f"no 8-bit conversion for type {self.type}")

        # :51-54 — the inverting-LUT postlude, single-image only.
        if prefs.get(prefs.USE_INVERTING_LUT):
            raise NotTranscribed(
                "ImageConverter.convertToGray8's inverting-LUT postlude (:51-54) "
                "— inverts both the LUT and the pixels; no LUT command exists yet")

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


def _reset_byte_range(imp):
    """Put the converted image's display range at 0..255.

    **In ij1 this is not a call at all** — `ByteProcessor` declares
    `private int min=0, max=255` (`ByteProcessor.java:20`) and its constructor
    never touches them, so a freshly built one simply *has* the full range and
    `setProcessor` installing it is what makes the range 0..255.

    PyFiji keeps the range on the `Lut` rather than on the plane (ADR 0007), so
    the old 16-bit range would survive the swap and the converted image would
    display scaled by 0..10870. The explicit set is therefore reproducing ij1's
    field initialiser, and every `dispmax_after` in
    `docs/wayfinder/convert-reference.tsv` is the measurement that says 255.
    """
    for lut in imp.luts:
        lut.min, lut.max = 0.0, 255.0
