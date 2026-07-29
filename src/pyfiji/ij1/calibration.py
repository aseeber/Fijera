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
"""
from __future__ import annotations

from dataclasses import dataclass

# Calibration.java:8-10 — the function IDs. Only the two that isSigned16Bit's
# range test needs are named here; the rest exist as the bounds of that test.
NONE = 20                    # Calibration.java:10, the default
STRAIGHT_LINE = 0            # Calibration.java:8, the low bound
EXP_RECOVERY = 13            # Calibration.java:9, the high bound
#: `Calibration.java:11`. **Outside** the `STRAIGHT_LINE..EXP_RECOVERY` range and needing no
#: coefficients, which is why `FileOpener.setCalibration:421-422` reaches it through a
#: separate `||` arm rather than by widening the range. Named by #55, which built that block.
UNCALIBRATED_OD = 21

DEFAULT_VALUE_UNIT = "Gray Value"    # Calibration.java:12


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

    def set_signed_16bit(self) -> None:
        """Calibration.setSigned16BitCalibration, Calibration.java:495-500."""
        self.function = STRAIGHT_LINE
        self.coefficients = (-32768.0, 1.0)
        self.bit_depth = 16
