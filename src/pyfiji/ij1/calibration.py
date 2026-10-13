"""TRANSCRIPTION — ij/measure/Calibration.java, spatial and density calibration.

ij1's `Calibration` is a bag of mutable public fields (`Calibration.java:16-38`)
hanging off `ImagePlus`, plus a *density* calibration — a function and a lookup
table that map raw pixel values to physical ones. ADR 0007 keeps the shape and
makes one change: **ij1's `static globalCalibration` becomes application state
rather than class state**, because `Analyze > Set Scale`'s Global checkbox makes
it user-visible and a per-class static is the wrong home for something a user
toggles.

Only what something already built or decided needs is transcribed. The density
calibration's fourteen function forms (`Calibration.java:8-10`) are not: nothing
in either milestone calibrates pixel values, and `isSigned16Bit` — which *is*
needed, because it gates a branch of `reset_display_range` — asks about the
coefficients rather than about the functions.

**One of the fourteen arrived with #86**, and only for 16-bit.
`Process ▸ Image Calculator...` on a signed 16-bit image converts through
`TypeConverter.convertShortToFloat`, which reads the *table* rather than the
coefficients — so `c_table` below builds it, for `STRAIGHT_LINE` alone. See its
docstring for the three arms of `makeCTable` that are still absent and why the one
here is the whole of what a signed 16-bit image needs.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# Calibration.java:8-10 — the function IDs. Only the two that isSigned16Bit's
# range test needs are named here; the rest exist as the bounds of that test.
NONE = 20                    # Calibration.java:10, the default
STRAIGHT_LINE = 0            # Calibration.java:8, the low bound
EXP_RECOVERY = 13            # Calibration.java:9, the high bound
#: `Calibration.java:11`. **Outside** the `STRAIGHT_LINE..EXP_RECOVERY` range and needing no
#: coefficients, which is why `FileOpener.setCalibration:421-422` reaches it through a
#: separate `||` arm rather than by widening the range. Named by #55, which built that block.
UNCALIBRATED_OD = 21

#: `Calibration.java:11` — `NONE=20, UNCALIBRATED_OD=21, CUSTOM=22`. `CUSTOM` is what
#: `setCTable` installs (`:356`), a table with no function behind it, and the one place it
#: is *read* is `FileSaver.getDescriptionString`'s gate at `:738`: a custom table's
#: coefficients cannot be written, so an image carrying one saves no `cf=` line at all —
#: unless it is 32-bit, where the same gate lets it through to write `vunit=` alone.
CUSTOM = 22

DEFAULT_VALUE_UNIT = "Gray Value"    # Calibration.java:12

#: `Calibration.java:13` — `private static final int UNKNOWN = 0`, the `bitDepth` field's
#: initialiser (`:73`). Private in ij1 and module-level here because two transcribed methods
#: test it and one **assigns past it**: `setImage`'s disable arm is skipped while it holds
#: (`:290`) and `makeCTable` replaces it with 8 (`:365-366`). So it is not "no answer yet" —
#: it is a state with its own behaviour.
UNKNOWN = 0


#: `IJ.angstromSymbol` (`IJ.java:58`) — `'Å'`, the Latin-1 letter and **not**
#: U+212B ANGSTROM SIGN. Only `sanitize_unit` reads it.
ANGSTROM_SYMBOL = "Å"


#: `Calibration.loopBackAndForth`, `Calibration.java:31` — `private static boolean`, and it
#: is the seed for every **new** `Calibration`'s `loop` field (`:32`) rather than a value any
#: existing one re-reads. So setting it changes the images opened after it and none of the
#: images already open, which is ij1's and is why the two are separate storage here as well.
#:
#: Its one setter is `setLoopBackAndForth` (`:518-520`) and its one caller is
#: `Animator.doOptions` (`Animator.java:255`), built by
#: [#303](https://github.com/aseeber/PyFiji/issues/303). (~~*"That row's `options` branch of
#: `animator.Animator.run` raises, so the static can never be anything but false yet and is
#: not transcribed"*~~ — true for as long as the row was unbuilt, and #303 is the ticket that
#: built it. The field below was already here because `Animator`'s loop reads it.)
_loop_back_and_forth = False


def set_loop_back_and_forth(loop):
    """Calibration.setLoopBackAndForth, Calibration.java:518-520."""
    global _loop_back_and_forth
    _loop_back_and_forth = bool(loop)


def loop_back_and_forth():
    """The static's current value. Not ij1's — its field is read by an initialiser."""
    return _loop_back_and_forth


def reset():
    """Not ij1's. A static a menu row writes outlives the row that wrote it, which is
    [#222](https://github.com/aseeber/PyFiji/issues/222)'s shape, so the one door that
    writes it (`Animation Options...`) needs one that puts it back."""
    set_loop_back_and_forth(False)


def sanitize_unit(unit):
    """Calibration.sanitizeUnit, Calibration.java:128-137 — three rewrites, one of them
    empty-to-`"pixel"`.

        if (unit==null || unit.equals("")) return "pixel";
        else if (unit.equals("um")) unit = "\\u00B5m";
        else if (unit.equals("A")) unit = ""+IJ.angstromSymbol;
        return unit;

    Exact-match only, so `"um2"` and `" um"` pass through untouched, and the rewrite is
    what a saved TIFF's `unit=` line carries — see `set_unit`. Private in ij1 and
    module-level here because all three setters call it.
    """
    if unit is None or unit == "":
        return "pixel"
    if unit == "um":
        return "µm"
    if unit == "A":
        return ANGSTROM_SYMBOL
    return unit


def plural_form(unit):
    """Calibration.pluralForm, Calibration.java:159-170 — three irregular plurals.

        if (unit.equals("pixel")) return "pixels";
        else if (unit.equals("micron")) return "microns";
        else if (unit.equals("inch")) return "inches";
        else return unit;

    Everything else is returned unchanged, so `mm` stays `mm` and the `µm` a
    `setUnit("um")` rewrite produces stays `µm`. Exact match, so `"Micron"` and `"microns"`
    both pass straight through — the second being already plural and the first being a
    different string.

    Private in ij1 and module-level here for `sanitize_unit`'s reason: four methods call it
    (`getUnits`, `getXUnits`, `getYUnits`, `getZUnits`) and none of them owns it. Extracted
    by [#378](https://github.com/aseeber/PyFiji/issues/378), which needed the X and Y forms
    separately; `get_units` had carried the three branches inline since #38, when it was
    the only caller.
    """
    if unit == "pixel":                                            # :161-162
        return "pixels"
    if unit == "micron":                                           # :163-164
        return "microns"
    if unit == "inch":                                             # :165-166
        return "inches"
    return unit                                                    # :167-168


@dataclass
class Calibration:
    """Pixel sizes, origins, units, and the density function's coefficients.

    Every default matches ij1's field initialisers: 1.0 for the three pixel
    dimensions, 0 for the origins and the frame interval, `"pixel"` for the
    distance unit and `"sec"` for time (`Calibration.java:16-70`).
    """
    pixel_width: float = 1.0
    pixel_height: float = 1.0
    pixel_depth: float = 1.0
    frame_interval: float = 0.0
    fps: float = 0.0
    #: Calibration.java:32 — `public boolean loop = loopBackAndForth`, seeded from the
    #: **static** above whose only setter is `setLoopBackAndForth` (`:518-520`), called
    #: from `Animation Options...` alone (`Animator.java:255`). A `default_factory` and
    #: not a default, because ij1's is a field initialiser and reads the static **per
    #: construction**: an image opened before the checkbox is ticked keeps its own
    #: `loop` and one opened after gets the new value. A plain `= _loop_back_and_forth`
    #: would freeze the class-definition-time value, which is the one reading that is
    #: wrong in both directions.
    loop: bool = field(default_factory=loop_back_and_forth)
    x_origin: float = 0.0
    y_origin: float = 0.0
    z_origin: float = 0.0
    unit: str = "pixel"
    y_unit: str | None = None
    z_unit: str | None = None
    value_unit: str = DEFAULT_VALUE_UNIT
    time_unit: str = "sec"
    function: int = NONE
    coefficients: tuple[float, ...] | None = None
    bit_depth: int = 0                     # Calibration.java:73, 0 = UNKNOWN
    info: str | None = None
    #: `Calibration.java:74`'s `private boolean zeroClip`, set only by the four-argument
    #: `setFunction` (`:275`) and read by `zeroClip()` (`:503-505`), by the three
    #: `getCValue` arms that clamp a negative calibrated value to zero (`:378`, `:412`,
    #: `:432`) and by `FileSaver.getDescriptionString`, which writes `zeroclip=true` for a
    #: calibrated image below 32 bits (`:747-748`). #89 needs the last of those.
    zero_clip: bool = False
    #: `Calibration.java:75`'s `private boolean invertY`. Written by `setInvertY` and read
    #: by the two coordinate converters (`:218`, `:250`), which also consult a global
    #: `Analyzer` measurement flag. `FileSaver` writes `inverty=true` from it (`:797-798`).
    #:
    #: **This note read *PyFiji has no `Analyzer` for* that flag until
    #: [#316](https://github.com/aseeber/PyFiji/issues/316), and it had gone false.**
    #: `ij1/analyzer.py` holds `get_measurements` and `update_y`, and `measurements.py`
    #: holds `INVERT_Y = 4096`; #327 is the ticket that built them. So the *coordinate*
    #: rule is transcribed now, at `get_y_with_height` below — the two-argument `getY`
    #: overload `ij.plugin.Coordinates` calls, which is the one door in the tree that
    #: reaches it.
    invert_y: bool = False

    def set_unit(self, unit) -> None:
        """Calibration.setUnit, Calibration.java:106-111 — through `sanitizeUnit`.

        Assigning `cal.unit` directly bypasses the rewrite below, which is why these
        three setters exist rather than being left to the fields: `"um"` becomes `"µm"`
        and that lands in a saved TIFF's `unit=` line as `\\u00B5m`, five bytes longer
        than the string the caller passed. #89 found it that way round — the reference's
        `origins` row was five bytes bigger than PyFiji's file.
        """
        self.unit = sanitize_unit(unit)

    def set_x_unit(self, unit) -> None:
        """Calibration.setXUnit, Calibration.java:108-110 — `setUnit(unit)`, one statement.

        **The same statement as `set_unit`, under a different name**, and both are kept for
        `get_unit`/`get_x_unit`'s reason one screen down: ij1 keeps both because the X unit
        *is* the default unit, having no field of its own, and a caller asking to set the X
        unit is asking a different question from a caller setting the default. Collapsing the
        pair would put `ij.plugin.filter.ImageProperties:150` — which sets X because its three
        unit boxes are X, Y and Z — under a name that says *default*.

        Added by [#319](https://github.com/aseeber/PyFiji/issues/319), whose row is the only
        caller of it in this package. Its sibling `:146` calls `setUnit` in the *legacy macro*
        arm, where there is one unit field and the question really is about the default — so
        that one class reaches both names, five lines apart, and the distinction is visible.
        """
        self.set_unit(unit)                                               # :109

    def set_y_unit(self, unit) -> None:
        """Calibration.setYUnit, Calibration.java:114-119.

            if (unit==null || unit.equals("")) yunit = null; else yunit = sanitizeUnit(unit);

        **Empty clears to null**, where `setUnit` sends the empty string through
        `sanitizeUnit` and gets `"pixel"`. So the X unit can never be null and the Y and Z
        units can, which is what `getYUnit`'s fallback to `unit` exists for.
        """
        self.y_unit = None if unit is None or unit == "" else sanitize_unit(unit)

    def set_z_unit(self, unit) -> None:
        """Calibration.setZUnit, Calibration.java:120-126 — `setYUnit`'s twin."""
        self.z_unit = None if unit is None or unit == "" else sanitize_unit(unit)

    def set_time_unit(self, unit) -> None:
        """Calibration.setTimeUnit, Calibration.java:193-198.

            if (unit==null || unit.equals("")) timeUnit = "sec"; else timeUnit = unit;

        **The third rule of the three, and it is neither of the other two.** `setUnit` sends
        an empty string through `sanitizeUnit` and gets `"pixel"`; `setYUnit` stores `None`;
        this one substitutes the field initialiser. So the time unit can never be null and
        never be empty, and there is nothing for `get_time_unit` to fall back through.

        **No `sanitizeUnit`**, which is the other half of the asymmetry: a time unit of
        `"um"` stays `"um"` where a length unit of `"um"` becomes `"µm"`. The one rewrite this
        field does get is its caller's — `ImageProperties:179-180` turns `"usec"` into
        `"µsec"` before calling, using `IJ.micronSymbol` directly.

        Added by [#319](https://github.com/aseeber/PyFiji/issues/319). Written as a setter
        rather than left to the field for exactly the reason `set_unit`'s docstring gives:
        assigning `cal.time_unit = ""` bypasses the substitution and lands an empty unit in a
        saved TIFF's `tunit=` line, where ij1 can only write `sec`.
        """
        self.time_unit = "sec" if unit is None or unit == "" else unit     # :194-197

    def get_time_unit(self) -> str:
        """Calibration.getTimeUnit, Calibration.java:200-203 — `return timeUnit`.

        A plain read, kept beside its setter so the pair reads as ij1's does and so a caller
        that has one does not have to know the field name to get the other.
        """
        return self.time_unit                                             # :202

    def get_units(self) -> str:
        """Calibration.getUnits, Calibration.java:173-175 — `pluralForm(getUnit())`.

        Three irregular plurals hard-coded and everything else returned unchanged
        (`pluralForm`, `:159-170`): `pixel`→`pixels`, `micron`→`microns`,
        `inch`→`inches`. So `mm` stays `mm` and the µm a `setUnit("um")` rewrite produces
        stays `µm` — which is why the caller below tests against the string `"pixels"`
        rather than against `scaled()`.

        **Read by exactly one thing PyFiji has**: `GaussianBlur.showDialog:88` asks
        `!getUnits().equals("pixels")` to decide whether to offer *Scaled Units*, and
        that comparison is the reason the plural form exists at all — an uncalibrated
        image's `unit` is the *singular* `"pixel"`, so comparing the raw field would
        offer the checkbox on every image. `getUnit()` itself is `:140`'s plain field
        read, inlined here because `unit` can never be null (`setUnit` sends `""` and
        `None` through `sanitizeUnit`, which returns `"pixel"`).
        """
        return plural_form(self.get_unit())                        # :174

    def get_x_units(self) -> str:
        """Calibration.getXUnits, Calibration.java:178-180 — `pluralForm(getXUnit())`.

        The same statement as `get_units` today, because X has no unit field of its own
        (`get_x_unit`'s note), and kept separate for that note's reason: a caller asking
        about X is not asking about the default. `ij.plugin.ScaleBar.getHUnit:267` is one,
        and it is what brought both plurals here ([#378](https://github.com/aseeber/PyFiji/issues/378)).
        """
        return plural_form(self.get_x_unit())                      # :179

    def get_y_units(self) -> str:
        """Calibration.getYUnits, Calibration.java:183-185 — `pluralForm(getYUnit())`.

        **This one is not `get_units`**, and that is why the pair is worth having: `yunit`
        is a real field, so an image with `setYUnit("mm")` over a micron default answers
        `microns` here and `mm` there. `ScaleBar` labels its horizontal bar from the first
        and its vertical bar from the second (`:267`, `:277`), so a bar drawn on such an
        image carries two different units — which is the whole reason the class has two
        unit methods rather than one.
        """
        return plural_form(self.get_y_unit())                      # :184

    def scaled(self) -> bool:
        """Calibration.scaled — whether a spatial calibration is in force."""
        return (self.pixel_width != 1.0 or self.pixel_height != 1.0
                or self.pixel_depth != 1.0 or self.unit != "pixel")

    def get_unit(self) -> str:
        """Calibration.getUnit, Calibration.java:139-141 — `return unit`.

        **The same statement as `get_x_unit` below, under a different name**, and both are
        kept because ij1 keeps both: `getUnit` is *the default length unit* and `getXUnit`
        is *the X length unit*, and the only reason they can be one line is that X has no
        field of its own. Callers do not use them interchangeably —
        `ij.plugin.Coordinates:72` asks `getUnit()` and then compares the **Y** and **Z**
        units against that answer (`:77`, `:79`), which is a question about the default and
        not about X. A transcription that collapsed the pair would put that comparison
        under a name that says the opposite of what it means.
        """
        return self.unit                                                  # :140

    def get_x_unit(self) -> str:
        """Calibration.getXUnit, Calibration.java:144-146 — `return unit`.

        **The X unit is the default unit, with no field of its own**, where Y and Z each
        have one that falls back (`:149-156`). So `setXUnit` is `setUnit` (`:108-110`) and
        an image can have a Y unit that differs from its X unit but never an X unit that
        differs from its own default. `SpecifyROI:112` is what makes that visible: it asks
        whether the two units match and prints `"µm x mm"` when they do not.
        """
        return self.unit                                                  # :145

    def get_y_unit(self) -> str:
        """Calibration.getYUnit, Calibration.java:149-151 — `yunit!=null?yunit:unit`.

        `set_y_unit` stores `None` for an empty string as well as for null (`:120-126`'s
        twin above), so the fallback covers both and the field never holds `""`.
        """
        return self.y_unit if self.y_unit is not None else self.unit      # :150

    def get_z_unit(self) -> str:
        """Calibration.getZUnit, Calibration.java:154-156 — `get_y_unit`'s twin."""
        return self.z_unit if self.z_unit is not None else self.unit      # :155

    def scaled_or_offset(self) -> bool:
        """Calibration.scaledOrOffset, Calibration.java:97-100.

            return pixelWidth!=1.0 || pixelHeight!=1.0 || pixelDepth!=1.0
                || xOrigin!=0.0 || yOrigin!=0.0 || zOrigin!=0.0;

        **Not `scaled()` with the origins added on**, and the difference runs both ways:
        this one reads the three origins that `scaled` ignores, and `scaled` reads the
        `unit` that this one ignores. So an image whose unit was set to `"mm"` with every
        pixel dimension left at 1.0 is `scaled()` and **not** `scaledOrOffset()`, and one
        shifted by `setXOrigin` alone is the reverse.

        `ij.plugin.SpecifyROI` is the caller that makes the pair visible: it asks
        `scaledOrOffset()` four times — for the digit count (`:96`), for the fourth
        checkbox (`:111`), for the units conversion in `dialogItemChanged` (`:192`) and
        for `drawRoi`'s own (`:137`) — and never asks `scaled()`, because what it converts
        with is `cal.getX`/`getRawX`, which are origins-and-widths and have nothing to say
        about a unit string. `ij.plugin.RoiEnlarger` asks the opposite question one row
        away (`RoiEnlarger.java:56`) and gets the unit name out of it.
        """
        return (self.pixel_width != 1.0 or self.pixel_height != 1.0       # :98
                or self.pixel_depth != 1.0
                or self.x_origin != 0.0 or self.y_origin != 0.0           # :99
                or self.z_origin != 0.0)

    def get_x(self, x: float) -> float:
        """Calibration.getX(double), Calibration.java:206-208 — `(x-xOrigin)*pixelWidth`."""
        return (x - self.x_origin) * self.pixel_width                     # :207

    def get_y(self, y: float) -> float:
        """Calibration.getY(double), Calibration.java:211-213 — `(y-yOrigin)*pixelHeight`.

        **The one-argument overload, and the two-argument one is a different rule.**
        `getY(double,int)` (`:217-230`) consults `invertY` and the global
        *Invert Y Coordinates* measurement bit and can return `(yOrigin-y)*pixelHeight`
        instead. `SpecifyROI:60` calls this one, so a selection specified on a
        Y-inverted image is placed by the uninverted arithmetic — which is ij1's
        behaviour and not an omission here.
        """
        return (y - self.y_origin) * self.pixel_height                    # :212

    def get_y_with_height(self, y: float, image_height: int) -> float:
        """Calibration.getY(double,int), Calibration.java:217-225 — **the other overload,
        and it is a different rule in three ways.**

            if (invertY || (Analyzer.getMeasurements()&Measurements.INVERT_Y)!=0) {
                if (yOrigin!=0.0) return (yOrigin-y)*pixelHeight;
                else              return (imageHeight-y-1)*pixelHeight;
            } else
                return (y-yOrigin)*pixelHeight;

        Named for the argument that separates it, `get_c_value_int`'s convention — Python
        has no overloading and the pair differ in what they *answer*, not only in arity.

        **Two flags, either of which flips it**, and they are not the same kind of thing:
        `invertY` is this image's own field and the `INVERT_Y` bit is
        `Analyze ▸ Set Measurements...`' global. `analyzer.update_y` is the same bit read
        for the same purpose one class over and its docstring says these two converters are
        its other callers — this is that call, arriving.

        **And the inverted arm has two sub-arms whose disagreement is a whole pixel.**
        With an origin, the answer is measured *down* from it; without one, it is measured
        from `imageHeight-1` — the last row rather than the height. A reader who took the
        origin-less arm for `(imageHeight-y)*pixelHeight` would be off by one `pixelHeight`
        on every y a row reported.

        `ij.plugin.Coordinates` is the caller here (`Coordinates.java:59,65,66`), and on
        both of ADR 0014's specimens the first test is false twice over — `invert_y` is
        `False` and the team's `measurements` word has the bit clear — so the row runs the
        `else` and `command-effects.tsv:163` records nothing moving.
        """
        from pyfiji.ij1 import analyzer, measurements

        if self.invert_y or (analyzer.get_measurements()                  # :218
                             & measurements.INVERT_Y) != 0:
            if self.y_origin != 0.0:                                      # :219
                return (self.y_origin - y) * self.pixel_height            # :220
            return (image_height - y - 1) * self.pixel_height             # :222
        return (y - self.y_origin) * self.pixel_height                    # :224

    def get_z(self, z: float) -> float:
        """Calibration.getZ(double), Calibration.java:228-230 — `(z-zOrigin)*pixelDepth`.

        The depth twin of `get_x`, and the one of the three with **no** second overload:
        there is no `invertZ` and no measurement bit for it, so a stack's front and back
        convert the same way whichever end you ask from.
        """
        return (z - self.z_origin) * self.pixel_depth                     # :229

    def set_invert_y(self, invert_y_coordinates: bool) -> None:
        """Calibration.setInvertY, Calibration.java:508-510 — one assignment.

        A method rather than a field write because `ij.plugin.Coordinates:115` derives it
        from a computed sign (`cal.pixelHeight < 0`) and the next line then takes the
        absolute value — so the flag and the number it was read from part company two
        statements apart, and a reader of the field alone cannot see where it came from.
        """
        self.invert_y = bool(invert_y_coordinates)                        # :509

    def get_invert_y(self) -> bool:
        """Calibration.getInvertY, Calibration.java:513-515 — the field.

        Its one caller here is `ij.plugin.Coordinates:93`, which chooses the **sign** of
        `pixelHeight` to divide a point's y-offset by. Not folded into a bare field read at
        that call site, because `get_y_with_height` above consults the same flag *and* a
        global the field cannot see — two readers, two rules, and only one of them is this
        one line.
        """
        return self.invert_y                                              # :514

    def get_raw_x(self, x: float) -> float:
        """Calibration.getRawX(double), Calibration.java:233-235 — `x/pixelWidth+xOrigin`.

        `get_x`'s inverse, and **not** its exact inverse in floating point: the pair is
        a multiply and a divide by the same `pixelWidth`, so a round trip through both
        can move the last bit. `SpecifyROI` runs exactly that round trip when the
        *Scaled units* checkbox is toggled (`:194-204`), which is why its own
        `dialogItemChanged` re-writes the text fields rather than trusting the numbers
        it already holds.
        """
        return x / self.pixel_width + self.x_origin                       # :234

    def get_raw_y(self, y: float) -> float:
        """Calibration.getRawY(double), Calibration.java:238-240 — `get_raw_x`'s twin."""
        return y / self.pixel_height + self.y_origin                      # :239

    def is_signed_16bit(self) -> bool:
        """Calibration.isSigned16Bit, Calibration.java:489-492.

            return (bitDepth==16 && function>=STRAIGHT_LINE
                && function<=EXP_RECOVERY && coefficients!=null
                && coefficients[0]==-32768.0 && coefficients[1]==1.0);

        A signed 16-bit image in ij1 is not a distinct type — it is an unsigned
        one carrying a calibration that subtracts 32,768. Which is why the test
        interrogates the *coefficients* rather than a flag, and why 16-bit signed
        data has to be recognised rather than declared.

        It matters here because `ImagePlus.reset_display_range` refuses the
        default-16-bit-range branch for a signed image (`ImagePlus.java:3160`):
        0..2**n-1 would be the wrong half of the range.
        """
        return (self.bit_depth == 16
                and STRAIGHT_LINE <= self.function <= EXP_RECOVERY
                and self.coefficients is not None
                and len(self.coefficients) >= 2
                and self.coefficients[0] == -32768.0
                and self.coefficients[1] == 1.0)

    def set_function(self, function, coefficients, unit, zero_clip=False) -> None:
        """Calibration.setFunction, Calibration.java:267-278.

            if (function==NONE) {disableDensityCalibration(); return;}
            if (coefficients==null && function>=STRAIGHT_LINE && function<=EXP_RECOVERY)
                return;
            this.function = function; this.coefficients = coefficients;
            this.zeroClip = zeroClip;
            if (unit!=null) valueUnit = unit;
            cTable = null;

        Two early returns and each is a silent no-op rather than an error: `NONE` clears
        the calibration outright, and a fitted function with no coefficients **leaves
        everything as it was**, so a caller that forgot them gets the previous
        calibration back rather than a broken one. `unit==null` also leaves `valueUnit`
        alone, which is why `set_signed_16bit` below has to pass one.

        `cTable = null` is ij1 dropping its memoised table; `c_table()` here computes on
        demand and caches nothing, so there is nothing to invalidate.
        """
        if function == NONE:                                       # :268-269
            self.disable_density_calibration()
            return
        if coefficients is None and STRAIGHT_LINE <= function <= EXP_RECOVERY:  # :270-271
            return
        self.function = function                                   # :272
        self.coefficients = tuple(coefficients) if coefficients is not None else None
        self.zero_clip = zero_clip                                 # :275
        if unit is not None:                                       # :276-277
            self.value_unit = unit

    def set_value_unit(self, unit) -> None:
        """Calibration.setValueUnit, Calibration.java:311-314 — **three lines and a guard.**

            if (unit!=null)
                valueUnit = unit;

        A `null` leaves the field alone rather than clearing it, which is the same rule
        `set_function` applies to the same field at `:276-277` and the reason both can be
        called with whatever a dialog happened to read.

        **`Calibrator.calibrate:194-195` is the one caller that makes it load-bearing**,
        and it is load-bearing *against the statement above it*: `setFunction(NONE, …)`
        reaches `disableDensityCalibration`, which resets `valueUnit` to the class default
        (`:302`), and this puts the dialog's unit back. So the pair is a reset and a
        restore, and a port that had only the first would silently change the unit of every
        image someone opened `Analyze ▸ Calibrate...` on.
        """
        if unit is not None:                                    # :312
            self.value_unit = unit                              # :313

    def disable_density_calibration(self) -> None:
        """Calibration.disableDensityCalibration, Calibration.java:298-303.

            function = NONE;
            coefficients = null;
            cTable = null;
            valueUnit = DEFAULT_VALUE_UNIT;

        > **#92 corrected this: it DOES reset `valueUnit`.** The docstring here used to say
        > it did not — and the code agreed with the docstring, which is precisely the drift a
        > second spelling invites. The reset is what makes `setImage`'s save-and-restore
        > (`:291-293`) mean anything: a **32-bit** image keeps its unit because `setImage`
        > puts it back, and an **RGB** one loses it because nothing does. Measured as a pair
        > in `docs/wayfinder/convert32-reference.tsv`'s `setimg` group — an affine
        > calibration attached to a 32-bit image comes back `u=OD` and to an RGB image
        > `u=Gray Value`.

        It does **not** reset `zeroClip`, so a disabled calibration still carries the flag —
        and `FileSaver.getDescriptionString` reads it (`:747-748`).
        """
        self.function = NONE                                    # :299
        self.coefficients = None                                # :300
        self.value_unit = DEFAULT_VALUE_UNIT                    # :302

    def set_signed_16bit(self) -> None:
        """Calibration.setSigned16BitCalibration, Calibration.java:495-500.

        `setFunction(STRAIGHT_LINE, {-32768, 1}, "Gray Value")` — the three-argument
        overload, so `zeroClip` stays false. It passes `DEFAULT_VALUE_UNIT` explicitly,
        which matters: `getFileInfo`'s `elif` arm only copies a `valueUnit` that *differs*
        from the default, so a signed 16-bit image's unit reaches the file through the
        `calibrated()` arm above it and not through that one.

        `bit_depth = 16` is not `setFunction`'s doing — ij1 sets it in `setImage` (`:295`),
        which runs when the calibration is attached to an image.

        > **#92 built `set_image`, and this line is still here.** Every caller of this method
        > mutates `imp.calibration` in place rather than going through
        > `ImagePlus.set_calibration`, so none of them reaches the hook — the workaround's
        > reason has narrowed rather than gone. It is a **divergence from ij1's method body**
        > either way, which is why `tools/convert32_survey.py`'s `setimg` rows call
        > `set_function` directly: the reference measures `new Calibration()` with `bitDepth`
        > at UNKNOWN, and that is a different input.
        """
        self.set_function(STRAIGHT_LINE, (-32768.0, 1.0), DEFAULT_VALUE_UNIT)
        self.bit_depth = 16

    def calibrated(self) -> bool:
        """Calibration.calibrated, Calibration.java:326-328 — `return function!=NONE`.

        The gate `ImagePlus.getProcessor` uses to decide whether a processor gets a
        calibration table at all (`ImagePlus.java:982-985`), which is what makes an
        uncalibrated image's `convertToFloat` return its raw values. Two lines apart from
        `scaled()` above and asking a different question: `scaled` is about *pixel
        sizes* and this is about the *density function*.
        """
        return self.function != NONE

    def set_image(self, imp) -> None:
        """Calibration.setImage, Calibration.java:282-296 — **and this is the method that
        makes `Image ▸ Type ▸ 32-bit` work.**

            int type = imp.getType();
            int newBitDepth = imp.getBitDepth();
            if (newBitDepth==16 && imp.getLocalCalibration().isSigned16Bit()) {
                double[] coeff = {-32768.0, 1.0};
                setFunction(STRAIGHT_LINE, coeff, DEFAULT_VALUE_UNIT);
            } else if ((newBitDepth!=bitDepth&&bitDepth!=UNKNOWN) || type==GRAY32
                       || type==COLOR_RGB) {
                String saveUnit = valueUnit;
                disableDensityCalibration();
                if (type==GRAY32) valueUnit = saveUnit;
            }
            bitDepth = newBitDepth;

        `ImageConverter.convertToGray32` reads the display range through `getCValue`
        *before* the conversion and writes it back through `IJ.setMinAndMax` — which starts
        with `getRawValue` — *after* it (`ImageConverter.java:177-178`, `:188`). Read as a
        pair those two would cancel, and a signed 16-bit image's pixels would come out at
        -32768..32767 while its display range went back to 0..65535. They do not cancel
        because **this method has disabled the calibration in between**: `ImagePlus.setType`
        calls it whenever the type actually changed (`ImagePlus.java:1414-1418`), so
        `getRawValue` is asked of a `function == NONE` calibration and is the identity.

        Three details, each of which changes an answer:

        * **`bitDepth == UNKNOWN` disables nothing.** The second arm's first test is
          `newBitDepth!=bitDepth && bitDepth!=UNKNOWN`, so attaching a fresh calibration —
          whose `bitDepth` is 0 — to an 8- or 16-bit image leaves the function alone. That
          is how `setCalibration` can install a calibration at all.
        * **GRAY32 keeps its `valueUnit` and COLOR_RGB does not.**
          `disableDensityCalibration` resets the unit to `"Gray Value"` (`:302`) and only
          the 32-bit arm puts it back (`:293`). Measured both ways in
          `docs/wayfinder/convert32-reference.tsv`'s `setimg` group: an affine calibration
          attached to a 32-bit image comes back `f=20 u=OD`, and to an RGB image
          `f=20 u=Gray Value`.
        * **The signed-16-bit arm reads `getLocalCalibration()`, not `this`.** So it
          re-installs the signed function on a calibration that does not carry it, if the
          *image's* one does — which is what keeps a signed 16-bit image signed across a
          `setCalibration` that would otherwise clear it.

        `bitDepth` is assigned last and unconditionally, so it moves even when neither arm
        ran — and it is the field `c_table` branches on.
        """
        from pyfiji.ij1.image_plus import COLOR_RGB, GRAY32

        if imp is None:                                            # :283-284
            return
        image_type = imp.image_type
        new_bit_depth = imp.bit_depth()
        if new_bit_depth == 16 and imp.calibration.is_signed_16bit():   # :287-289
            self.set_function(STRAIGHT_LINE, (-32768.0, 1.0), DEFAULT_VALUE_UNIT)
        elif ((new_bit_depth != self.bit_depth and self.bit_depth != UNKNOWN)
                or image_type == GRAY32 or image_type == COLOR_RGB):    # :290
            save_unit = self.value_unit                             # :291
            self.disable_density_calibration()                      # :292
            if image_type == GRAY32:                                # :293
                self.value_unit = save_unit
        self.bit_depth = new_bit_depth                              # :295

    def equals(self, cal) -> bool:
        """Calibration.equals(Calibration), Calibration.java:475-486 — **five fields of twenty.**

            if (cal==null) return false;
            boolean equal = true;
            if (cal.pixelWidth!=pixelWidth || cal.pixelHeight!=pixelHeight
                || cal.pixelDepth!=pixelDepth) equal = false;
            if (!cal.unit.equals(unit)) equal = false;
            if (!cal.valueUnit.equals(valueUnit) || cal.function!=function) equal = false;
            return equal;

        **It is not `==` and the difference is the point.** This class is a dataclass, so
        Python generates an `__eq__` that compares *every* field — the three origins, the
        frame interval, `fps`, `loop`, `invert_y`, the Y and Z units, the time unit, the
        coefficients, `bit_depth`, `info` and `zero_clip` included. ij1's method compares
        three pixel dimensions, the default unit, the value unit and the function, and nothing
        else. So a calibration that differs only in its origin is `equals` and not `==`, and
        the two answers are both correct about different questions.

        **Five callers in ij1, and three of them ask a question the other two do not.**
        `ScaleDialog:109`, `ImageProperties:195` and `Calibrator:196` are all *"has the user
        changed anything worth writing back"* — each against a `calOrig` copy of the same
        image's calibration — and every one of them mutates the image's live calibration
        *before* asking, so what the test decides is whether `setCalibration` replaces the
        object with a copy of itself, not whether the image keeps the change. The six fields
        it does not compare therefore take effect either way, which is the reading
        [#319](https://github.com/aseeber/PyFiji/issues/319) took off
        `ij1/image_properties.py`'s `apply_properties`. `FFTMath:154` and `ImagesToStack:283`
        are the other two and both ask whether **two different images** are calibrated alike
        before doing something across them — the sites where the short field list is the
        whole of the answer rather than a formality.

        **This paragraph said four for fifty-odd tickets and `ImagesToStack:283` was the one
        it missed** ([#337](https://github.com/aseeber/PyFiji/issues/337)), which is a claim
        about ij1's tree that nothing here had ever re-derived.
        `tests/test_images_to_stack.py` now greps `build/ij1src` for it, so the count has an
        oracle rather than a reading.

        `cal.unit` and `cal.valueUnit` are dereferenced without a null test where `cal` itself
        gets one; neither field can be null, because `setUnit` routes an empty string through
        `sanitizeUnit` to `"pixel"` and `value_unit` has a non-null initialiser. A name
        rather than a defence.
        """
        if cal is None:                                                   # :476-477
            return False
        equal = True                                                      # :478
        if (cal.pixel_width != self.pixel_width                           # :479-480
                or cal.pixel_height != self.pixel_height
                or cal.pixel_depth != self.pixel_depth):
            equal = False
        if cal.unit != self.unit:                                         # :481-482
            equal = False
        if cal.value_unit != self.value_unit or cal.function != self.function:   # :483-484
            equal = False
        return equal                                                      # :485

    def copy(self) -> "Calibration":
        """Calibration.copy, Calibration.java:465-467 — `(Calibration)clone()`.

        A **shallow** clone, which matters for exactly one field: `coefficients` is a
        `double[]` and `clone()` copies the reference, so ij1's copy and its original share
        the array. Here it is a tuple and so immutable, which is the same observable
        behaviour arrived at differently — nothing can mutate one copy's coefficients
        through another's.

        `cTable` is shared too in ij1, and `set_function` is what clears it there; `c_table`
        computes on demand here and caches nothing, so there is nothing to share.
        """
        from dataclasses import replace

        return replace(self)

    def get_c_value(self, value):
        """Calibration.getCValue, Calibration.java:426-439 — **the `double` overload**.

            if (function==NONE) return value;
            else {
                if (function>=STRAIGHT_LINE && function<=EXP_RECOVERY && coefficients!=null) {
                    double v = CurveFitter.f(function, coefficients, value);
                    if (zeroClip && v<0.0) return 0.0; else return v;
                } else
                    return getCValue((int)value);
            }

        **The two overloads are different methods and they disagree.** For a
        coefficient-backed function this one evaluates `CurveFitter.f` at the *exact*
        argument, where `get_c_value_int` looks the value up in a `float32` table — so
        `getCValue(12.7)` on `{100, 0.5}` is `106.35` and `getCValue(12)` is `106.0`. Not a
        rounding difference: one is arithmetic and the other is a quantised lookup.
        Measured across seven calibrations and eleven values in the reference's `cal` group.

        For a function *without* coefficients — `UNCALIBRATED_OD`, or a `CUSTOM` table —
        this method falls through to the `int` overload through a **cast**, so `12.7` and
        `12` do agree there. Which arm a calibration takes is therefore what decides whether
        a fractional display range survives the conversion.
        """
        from pyfiji.ij1 import curve_fitter

        if self.function == NONE:                                   # :427-428
            return value
        if (STRAIGHT_LINE <= self.function <= EXP_RECOVERY
                and self.coefficients is not None):                 # :430
            v = curve_fitter.f(self.function, self.coefficients, value)   # :431
            if self.zero_clip and v < 0.0:                          # :432-433
                return 0.0
            return v
        return self.get_c_value_int(int(value))                     # :437

    def get_c_value_int(self, value: int):
        """Calibration.getCValue, Calibration.java:407-423 — **the `int` overload**.

            if (function==NONE) return value;
            if (function>=STRAIGHT_LINE && function<=EXP_RECOVERY && coefficients!=null) {
                double v = CurveFitter.f(function, coefficients, value);
                if (zeroClip && v<0.0) return 0.0; else return v;
            }
            if (cTable==null) makeCTable();
            if (cTable!=null && value>=0 && value<cTable.length) return cTable[value];
            else return value;

        **The out-of-range answer is the index itself, not a clamp and not an error**
        (`:421-422`). So an 8-bit `UNCALIBRATED_OD` calibration asked about 256 answers
        **256** — a raw value passed straight through a calibration that would have mapped
        anything inside its table. That is the arm a 16-bit image with an OD calibration
        reaches for every value above 255, and `make16BitCTable` has no OD branch, so its
        table is `None` and *every* value passes through. Both measured.

        Named `get_c_value_int` rather than overloaded, because Python has no overload
        resolution and the two answers differ — a single method taking a number would pick
        one silently.
        """
        from pyfiji.ij1 import curve_fitter

        if self.function == NONE:                                   # :408-409
            return value
        if (STRAIGHT_LINE <= self.function <= EXP_RECOVERY
                and self.coefficients is not None):                 # :410
            v = curve_fitter.f(self.function, self.coefficients, value)
            if self.zero_clip and v < 0.0:                          # :412-413
                return 0.0
            return v
        table = self.c_table()                                      # :417-418
        if table is not None and 0 <= value < len(table):           # :419
            return float(table[value])                              # :420
        return value                                                # :422

    def get_raw_value(self, value):
        """Calibration.getRawValue, Calibration.java:442-462 — **not `get_c_value`'s inverse**.

            if (function==NONE) return value;
            if (function==STRAIGHT_LINE && coefficients!=null && coefficients.length==2
                    && coefficients[1]!=0.0)
                return (value-coefficients[0])/coefficients[1];
            if (cTable==null) makeCTable();
            float fvalue = (float)value;
            float smallestDiff = Float.MAX_VALUE;
            ...
            for (int i=0; i<cTable.length; i++) { ... }
            return index;

        Three arms and only the first two are an inverse:

        * `NONE` is the identity, and it is the arm `IJ.setMinAndMax` lands on after a
          32-bit conversion — because `set_image` has just cleared the function. **That is
          why the conversion's `getCValue`/`getRawValue` pair does not cancel.**
        * `STRAIGHT_LINE` with a two-element, non-zero-slope coefficient array is
          closed-form and **unbounded** — no clamp to the table, so a signed 16-bit
          calibration asked about 65535 answers 98303.
        * Everything else is a **nearest-neighbour scan of the whole table returning an
          index**, in `float32`. So it answers an integer in `0..len-1` whatever it was
          asked, ties go to the lowest index (`diff<smallestDiff`, strictly), and a table of
          constants answers **0** for every input. A zero slope is enough to reach it: the
          `coefficients[1]!=0.0` guard would otherwise divide by zero.

        A `None` table reaches the loop with nothing to scan; ij1 would throw a
        `NullPointerException` at `:453`, so that is what happens here rather than a
        graceful 0 — the reference's `od`/16-bit combination is the one that gets there, and
        no caller in PyFiji sends it.
        """
        from pyfiji.ij1 import float_processor

        if self.function == NONE:                                   # :443-444
            return value
        if (self.function == STRAIGHT_LINE and self.coefficients is not None
                and len(self.coefficients) == 2
                and self.coefficients[1] != 0.0):                   # :445
            return (value - self.coefficients[0]) / self.coefficients[1]   # :446
        table = self.c_table()                                      # :447-448
        if table is None:
            raise TypeError(
                "Calibration.getRawValue's table scan (Calibration.java:453) with a null "
                "cTable — ij1 throws NullPointerException here, and only an out-of-range "
                "function or a bit depth makeCTable has no arm for can produce it")
        # `float fvalue = (float)value` (`:449`) — the comparison is in **float32**, so two
        # doubles that differ below float precision pick the same index.
        fvalue = float(float_processor.java_float(value))
        diff = np.abs(fvalue - np.asarray(table, dtype=np.float32))
        # `if (diff<smallestDiff)` is strict, so the **first** minimum wins — which is
        # `argmin`'s tie-break too.
        return int(np.argmin(diff))                                 # :461

    def c_table(self):
        """Calibration.getCTable/makeCTable/make16BitCTable, Calibration.java:334-337, :362-394.

            void make16BitCTable() {
                if (function>=STRAIGHT_LINE && function<=EXP_RECOVERY && coefficients!=null) {
                    cTable = new float[65536];
                    for (int i=0; i<65536; i++)
                        cTable[i] = (float)CurveFitter.f(function, coefficients, i);
                } else
                    cTable = null;
            }

        and `CurveFitter.f`'s `STRAIGHT_LINE` arm is `p[0] + x*p[1]`
        (`CurveFitter.java:474-475`). So a signed 16-bit image's table is `i - 32768`
        narrowed to `float`, and `cTable[0]` is `-32768.0` — which is where the
        reference's `signed16 / b16` rows begin.

        **The length is the whole point of the method**, because `makeCTable` dispatches on
        `bitDepth` before it looks at the function at all (`:363-368`):

            if (bitDepth==16) {make16BitCTable(); return;}
            if (bitDepth==UNKNOWN) bitDepth = 8;
            if (bitDepth!=8) return;

        so a 16-bit calibration's table is **65,536** entries, an 8-bit one's is **256**,
        and a 24- or 32-bit one's is **null** — and `bitDepth==UNKNOWN` is *assigned* 8 on
        the way past, which is a mutation inside a getter. `convertByteToFloat` and
        `convertShortToFloat` then test the length rather than trusting the caller
        (`TypeConverter.java:216`, `:235`), so a table of the wrong length is not an error
        but a **silent fall through to the uncalibrated arm**.

        > **#86 built this method for 16-bit only, and #92 is where that cost something.**
        > It returned 65,536 entries whatever the bit depth, so a calibrated **8-bit** image
        > converted to 32-bit would have handed `convertByteToFloat` a 65,536-entry table,
        > failed its `length==256` test, and come out carrying **raw** values where Fiji has
        > calibrated ones. Nothing before this ticket converted a calibrated 8-bit image, so
        > nothing had asked. `docs/wayfinder/convert32-reference.tsv`'s `inctab` column is
        > the measurement, at 256 for `a8cal` and 65536 for `cal16`.

        **The tables are `float32` and not a formula**, because that is what ij1 indexes —
        a transcription that applied the polynomial per pixel would agree on a straight line
        and diverge on any function whose table ij1 quantises on the way in.

        Returns `None` for an uncalibrated image, exactly as `makeCTable` leaves the field
        null — and `getCTable`'s memoisation (`:335-336`) is not reproduced: ij1 caches
        because it walks 65,536 doubles, and this is one numpy expression.

        TWO ARMS OF `makeCTable` REMAIN ABSENT, and both are 8-bit-only:

        * **`zeroClip` on the 8-bit table** is transcribed (`:377-380`) — it is the one
          `docs/wayfinder/convert32-reference.tsv`'s `a8clip` specimen reaches. What is
          *not* here is the same clamp on the 16-bit table, because `make16BitCTable` has
          none: `:389-391` writes `CurveFitter.f` straight through. Two arms of one concept
          with different behaviour, so they are two blocks below rather than one.
        * **The `invertedLut` half of `UNCALIBRATED_OD`** (`curve_fitter.od`'s other
          branch). `makeCTable` reads `Calibration.invertedLut`, a field only
          `Analyzer.setOption` and the OD calibration dialog write, and neither exists here.
          The flag is not carried, so the non-inverted branch is the only reachable one and
          the argument is passed explicitly rather than defaulted silently.
        """
        from pyfiji.ij1 import curve_fitter

        # :363-364 — the 16-bit test comes first and returns, so a 16-bit calibration never
        # reaches the 8-bit arm however its function is spelled.
        if self.bit_depth == 16:
            return self._make_16bit_c_table()
        # :365-368 — `if (bitDepth==UNKNOWN) bitDepth = 8;` is an **assignment**, so asking
        # a fresh calibration for its table is what fixes it at 8 bits.
        if self.bit_depth == UNKNOWN:
            self.bit_depth = 8
        if self.bit_depth != 8:
            return None                                      # :367-368
        if self.function == UNCALIBRATED_OD:                  # :369-372
            i = np.arange(256, dtype=np.float64)
            return np.asarray(curve_fitter.od(i), dtype=np.float32)
        if not (STRAIGHT_LINE <= self.function <= EXP_RECOVERY
                and self.coefficients is not None):           # :373
            return None                                       # :382-383
        i = np.arange(256, dtype=np.float64)                  # :374-381
        v = curve_fitter.f(self.function, self.coefficients, i)
        if self.zero_clip:                                    # :377-378
            v = np.where(v < 0.0, 0.0, v)
        return np.asarray(v, dtype=np.float32)

    def _make_16bit_c_table(self):
        """Calibration.make16BitCTable, Calibration.java:387-394.

        **No `zeroClip` clamp**, unlike the 8-bit arm three lines above it — so the same
        calibration attached to an 8-bit and a 16-bit image gives tables that differ in more
        than length. And **no `UNCALIBRATED_OD` arm**, so a 16-bit image carrying that
        function gets `None` and every value falls through `getCValue`'s range test to
        answer itself.
        """
        from pyfiji.ij1 import curve_fitter

        if not (STRAIGHT_LINE <= self.function <= EXP_RECOVERY
                and self.coefficients is not None):          # :388
            return None                                      # :392-393
        i = np.arange(65536, dtype=np.float64)               # :389-391
        return np.asarray(curve_fitter.f(self.function, self.coefficients, i),
                          dtype=np.float32)
