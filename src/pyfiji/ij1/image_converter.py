"""TRANSCRIPTION — ij/process/ImageConverter.java, one image's type change.

Only `convertToGray8` is here — milestone 1's conversion
(`docs/wayfinder/first-milestones.md`). The other eight `convertTo*` methods are
added when a menu row needs them.

TWO THINGS THIS FILE IS THE AUTHORITY ON
========================================

**`doScaling` is hard-coded `true` in 1.54p, and by commenting out rather than
deleting.** `ImageConverter.java:14-15`:

    //private static boolean doScaling = Prefs.getBoolean(Prefs.SCALE_CONVERSIONS,true);
    private static boolean doScaling = true;

So *Scale when converting* in `Edit ▸ Options ▸ Conversions…` is **session-scoped**
— it starts true every launch and nothing writes it. A `scale.conversions` key
read out of `IJ_Prefs.txt` would be reproducing a preference ij1 does not have;
`CONTEXT.md`'s tenth standing caution is about exactly this class of setting.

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
from pyfiji.ij1.lut import grayscale
from pyfiji.ij1.type_converter import convert_rgb_to_byte, convert_short_to_byte


class UnsupportedConversion(ValueError):
    """Stands in for the `IllegalArgumentException` ij1 throws for a conversion it
    genuinely does not support (`Converter.java:92`, `:132-140`).

    `Converter.convert` catches it and shows the *Supported Conversions* list, so
    this is a **reproduced** error path and not a PyFiji shortfall.
    """


class NotTranscribed(NotImplementedError):
    """A conversion ij1 supports and PyFiji has not built yet.

    Deliberately **not** a subclass of `UnsupportedConversion`: catching the two
    together would report Fiji's own supported conversions as unsupported, which
    is a fidelity lie that looks like faithfulness. This one propagates.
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
                # :31-35. `Prefs.calibrateConversions` cannot be true in 1.54p —
                # both its load and its save are commented out (`Prefs.java:600`,
                # `:633`) — so this branch is dead in the running application. The
                # guard is transcribed so the shape of the method survives; the
                # branch body is not, because nothing can reach it.
                raise NotTranscribed(
                    "ImageConverter.convertAndCalibrate (:34) — unreachable in "
                    "1.54p, where Prefs.calibrateConversions never loads")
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
            # :42-49, the two arms below `COLOR_RGB`. `isPseudoColorLut()` swaps the
            # palette for a grey one and redraws; anything else rebuilds a
            # `ColorProcessor` from `imp.getImage()` — the **displayed** 8-bit image —
            # so it is not the no-op it looks like: with a display range of 50..200 the
            # ramp is baked into the pixels. No transcribed click reaches either.
            raise NotTranscribed(
                "ImageConverter.convertToGray8's two 8-bit arms (:42-49) — note the "
                "second is NOT a no-op for an image whose display range is not 0..255, "
                "because ij1 rebuilds the ColorProcessor from getImage()")
        else:
            raise UnsupportedConversion(f"no 8-bit conversion for type {self.type}")

        # :51-54 — the inverting-LUT postlude, single-image only.
        if prefs.get(prefs.USE_INVERTING_LUT):
            raise NotTranscribed(
                "ImageConverter.convertToGray8's inverting-LUT postlude (:51-54) "
                "— inverts both the LUT and the pixels; no LUT command exists yet")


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
