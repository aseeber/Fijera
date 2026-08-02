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

from dataclasses import dataclass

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


#: `IJ.angstromSymbol` (`IJ.java:58`) — `'Å'`, the Latin-1 letter and **not**
#: U+212B ANGSTROM SIGN. Only `sanitize_unit` reads it.
ANGSTROM_SYMBOL = "Å"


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
    #: Calibration.java:32 — `public boolean loop = loopBackAndForth`, seeded from a
    #: **static** (`:31`) whose only setter is `setLoopBackAndForth` (`:518-520`),
    #: called from `Animation Options...` alone (`Animator.java:255`). That dialog
    #: needs `GenericDialog`, so the static can never be anything but false yet and
    #: is not transcribed; this field is here because `Animator`'s loop reads it
    #: (`:126,158,199`) and a branch with no field is a branch that cannot be tested.
    loop: bool = False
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
    #: `Analyzer` measurement flag PyFiji has no `Analyzer` for — so the field is carried
    #: and the *coordinate* rule is not. `FileSaver` writes `inverty=true` from it
    #: (`:797-798`), which is the whole of what reads it here.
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

    def scaled(self) -> bool:
        """Calibration.scaled — whether a spatial calibration is in force."""
        return (self.pixel_width != 1.0 or self.pixel_height != 1.0
                or self.pixel_depth != 1.0 or self.unit != "pixel")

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

    def disable_density_calibration(self) -> None:
        """Calibration.disableDensityCalibration, Calibration.java:298-302.

        `function = NONE; coefficients = null; cTable = null;` — and it does **not**
        reset `valueUnit` or `zeroClip`, which `setImage` works around by saving and
        restoring the unit for a 32-bit image (`:288-291`). So a disabled calibration can
        still make `getFileInfo` copy a non-default `valueUnit` through its `elif` arm.
        """
        self.function = NONE
        self.coefficients = None

    def set_signed_16bit(self) -> None:
        """Calibration.setSigned16BitCalibration, Calibration.java:495-500.

        `setFunction(STRAIGHT_LINE, {-32768, 1}, "Gray Value")` — the three-argument
        overload, so `zeroClip` stays false. It passes `DEFAULT_VALUE_UNIT` explicitly,
        which matters: `getFileInfo`'s `elif` arm only copies a `valueUnit` that *differs*
        from the default, so a signed 16-bit image's unit reaches the file through the
        `calibrated()` arm above it and not through that one.

        `bit_depth = 16` is not `setFunction`'s doing — ij1 sets it in `setImage`
        (`:503`), which runs when the calibration is attached to an image. Set here
        because `is_signed_16bit()` reads it and PyFiji has no `setImage` hook.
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

    def c_table(self):
        """Calibration.getCTable/make16BitCTable, Calibration.java:334-337, :387-394.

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

        **65,536 entries and not a formula**, because that is what
        `TypeConverter.convertShortToFloat` indexes and what its `length==65536` test
        checks (`TypeConverter.java:235`). A transcription that applied the polynomial
        per pixel would agree here and diverge on any function whose table ij1 quantises
        to `float` on the way in.

        Returns `None` for an uncalibrated image, exactly as `makeCTable` leaves the
        field null — and `getCTable`'s memoisation (`:335-336`) is not reproduced: ij1
        caches because it walks 65,536 doubles, and this is one numpy expression.

        THREE ARMS ABSENT, and each needs a caller PyFiji has not got:

        * **The 8-bit table** (`:369-383`), 256 entries with a `zeroClip` clamp of its
          own. `bitDepth==16` is tested *first* (`:363-364`) and returns, so a 16-bit
          image never reaches it; an 8-bit calibrated image would, and nothing opens one.
        * **`UNCALIBRATED_OD`** (`:369-372`), whose `od()` is a logarithm and 8-bit only.
        * **The other thirteen `CurveFitter` functions.** `STRAIGHT_LINE` is the only one
          `set_signed_16bit` writes and the only one any PyFiji reader produces, so the
          rest would be arithmetic no evidence covers. `function` outside
          `STRAIGHT_LINE..EXP_RECOVERY` returns `None` here as ij1's `else` does; a
          function *inside* that range but not `STRAIGHT_LINE` raises rather than
          silently taking the straight line, because those two answers differ.
        """
        if not (STRAIGHT_LINE <= self.function <= EXP_RECOVERY
                and self.coefficients is not None):          # :388
            return None                                      # :392-393
        if self.function != STRAIGHT_LINE:
            from pyfiji.ij1.image_converter import NotTranscribed
            raise NotTranscribed(
                f"Calibration.make16BitCTable for function {self.function} "
                "(Calibration.java:387-394 via CurveFitter.f, CurveFitter.java:471-...): "
                "only STRAIGHT_LINE is transcribed, which is the one "
                "setSigned16BitCalibration writes and the only one any PyFiji reader "
                "produces")
        c = self.coefficients
        i = np.arange(65536, dtype=np.float64)               # :389-391
        return np.asarray(c[0] + i * c[1], dtype=np.float32)
