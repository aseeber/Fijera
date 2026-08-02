"""TRANSCRIPTION — ij/process/LUT.java, the palette plus the display range.

ij1's `LUT extends IndexColorModel` and adds two public fields, `min` and `max`
(`LUT.java:11`) — so the display range travels *with* the palette rather than
beside it. That is the arrangement ADR 0007 keeps, and it is why a PyFiji image
holds one `Lut` per channel and nothing else needs a display-range field.

ij1 stores the same range in two further places: `ImageProcessor.min/max` (the
copy the canvas reads) and `ImageStack.min/max` (the copy that seeds a freshly
built processor, `ImageStack.java:268-269`). ADR 0007 collapses all three into
this one, because they exist to serve a single semantic — for a non-composite
image, one range covers every slice, channels included.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

# LUT.java:15,21 — a LUT is 256 entries of 8-bit RGB, and `bits` must be 8.
SIZE = 256


def _grayscale_palette() -> np.ndarray:
    ramp = np.arange(SIZE, dtype=np.uint8)
    return np.stack([ramp, ramp, ramp], axis=1)


@dataclass
class Lut:
    """One channel's palette and its display range.

    `min`/`max` are `None` when unset, where ij1 uses a `minMaxSet` flag beside
    0.0/0.0 (`ShortProcessor.java:249,255`). The *sentinel* is still reproduced
    though, because it is behaviour and not merely storage: `setMinAndMax(0, 0)`
    means **reset**, not "an empty range" (`ShortProcessor.java:268-271`), so
    `ImagePlus.set_display_range(0, 0)` resets too.
    """
    palette: np.ndarray = field(default_factory=_grayscale_palette)
    min: float | None = None
    max: float | None = None

    def __post_init__(self):
        self.palette = np.ascontiguousarray(self.palette, dtype=np.uint8)
        shape = self.palette.shape
        # **Up to 256, not exactly 256, and ij1's own second constructor is why.**
        # `LUT(byte[],byte[],byte[])` requires 256 (`LUT.java:15-17`) but
        # `LUT(int bits, int size, ...)` documents *"'size' must be less than or equal
        # to 256"* (`:19-22`), and `ImageProcessor.cm` is a plain `IndexColorModel`
        # whose map size is whatever the file's palette holds. Insisting on 256 here
        # was stricter than ij1 and unobservable until #57: `centipede-mivart.png` is
        # a 2-entry indexed PNG and the effect reference records its palette as
        # `2:47e37c66` — a value `command_survey.lut_string` already digests by
        # `len(palette)` rather than by a constant.
        if len(shape) != 2 or shape[1] != 3 or not 1 <= shape[0] <= SIZE:
            raise ValueError(f"a LUT is 1..{SIZE} x 3 8-bit RGB, got {shape}")

    @property
    def is_set(self) -> bool:
        return self.min is not None and self.max is not None

    def is_inverted(self) -> bool:
        """ImageProcessor.isInvertedLut, ImageProcessor.java:299-319.

        Not "reds[0] > reds[255]", which is the obvious guess and a different
        rule. ij1 sums R+G+B per entry and looks for **any** ascending step:

            for (int i=1; i<255; i++) {
                v1 = icm.getRed(i-1)+icm.getGreen(i-1)+icm.getBlue(i-1);
                v2 = icm.getRed(i)+icm.getGreen(i)+icm.getBlue(i);
                if (v1<v2) { hasAscendingStep = true; break; }
            }
            invertedLut = !hasAscendingStep;

        Two consequences worth keeping. `i<255` means **entry 255 is never
        examined** — a palette flat to 254 that rises only at the last entry
        reads as inverted. And ij1 caches the answer in `inversionTested`, so a
        palette mutated in place keeps its first verdict; nothing here caches,
        which is a deliberate divergence in favour of not lying.
        """
        sums = self.palette.astype(np.int32).sum(axis=1)
        return not bool(np.any(sums[1:255] > sums[0:254]))

    def is_grayscale(self) -> bool:
        """LookUpTable.isGrayscale, LookUpTable.java:67-75.

            boolean isGray = true;
            if (mapSize < 256) return false;
            for (int i=0; i<mapSize; i++)
                if ((rLUT[i] != gLUT[i]) || (gLUT[i] != bLUT[i])) isGray = false;
            return isGray;

        Note it does **not** break out of the loop, which changes nothing, and that
        `mapSize < 256` returns false — so a two-entry palette is "not grayscale" even
        if both entries are grey. `centipede-mivart.png` is such a palette (#57), which
        is why the size test is transcribed rather than assumed unreachable.

        Distinct from `is_default` below on exactly the inverting ramp: white-to-black
        is grey at every entry and is not the identity, and `ImagePlus.get_file_info`
        joins the two with `or` for that reason.
        """
        if len(self.palette) < SIZE:
            return False
        p = self.palette
        return bool(np.all(p[:, 0] == p[:, 1]) and np.all(p[:, 1] == p[:, 2]))

    def is_default(self) -> bool:
        """ImageProcessor.isDefaultLut, ImageProcessor.java:387-410.

        The identity ramp: 256 entries with `reds[i]==greens[i]==blues[i]==i`. ij1
        returns false for any other map size — `mapSize!=256`, not `<256`, so a
        hypothetical larger palette fails too.

        **`cm==null` is not a `false` case.** ij1 calls `makeDefaultColorModel()` first
        (`:388-389`), so an image whose processor has no colour model yet answers
        *true* — which is what makes a freshly built `ByteProcessor` a GRAY8 file and
        not a COLOR8 one. PyFiji has no null palette to reach that branch through:
        `ImagePlus.__init__` seeds `_color_model` from `luts[0]`, whose default is the
        grayscale ramp, so the branch is taken care of by construction rather than
        transcribed.
        """
        if len(self.palette) != SIZE:
            return False
        ramp = np.arange(SIZE, dtype=np.uint8)
        p = self.palette
        return bool(np.array_equal(p[:, 0], ramp) and np.array_equal(p[:, 1], ramp)
                    and np.array_equal(p[:, 2], ramp))

    def get_bytes(self):
        """LUT.getBytes, LUT.java:53-61 — 768 bytes, planar R then G then B.

        `None` for any palette that is not exactly 256 entries, and that null is
        load-bearing: `FileSaver.saveDisplayRangesAndLuts` abandons the **whole**
        `channelLuts` array on the first channel that returns it
        (`FileSaver.java:277-278`'s `{fi.channelLuts=null; break;}`), so one odd-sized
        channel palette means no LUTs are saved for any channel.
        """
        if len(self.palette) != SIZE:
            return None
        p = self.palette
        return np.concatenate([p[:, 0], p[:, 1], p[:, 2]])

    def copy(self) -> "Lut":
        return Lut(self.palette.copy(), self.min, self.max)


def grayscale() -> Lut:
    """The default: a linear black-to-white ramp, range unset."""
    return Lut()


def inverting() -> Lut:
    """`Prefs.useInvertingLut`'s palette — white to black.

    Applied after a conversion by `ImageConverter.java:51-54`, which inverts the
    **pixels as well as** the LUT. So this is not a display-only change and it
    reaches exported data; see `prefs.USE_INVERTING_LUT`.
    """
    ramp = np.arange(SIZE - 1, -1, -1, dtype=np.uint8)
    return Lut(np.stack([ramp, ramp, ramp], axis=1))
