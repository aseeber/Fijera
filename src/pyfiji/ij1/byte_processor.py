"""TRANSCRIPTION — ij/process/ByteProcessor.java, 8-bit pixels to screen.

**The display range does not touch 8-bit pixels — it rewrites the LUT.**
`ByteProcessor.setMinAndMax` remaps the 256 colour-table entries and leaves
`pixels` alone (`ByteProcessor.java:433-473`), where `ShortProcessor` rescales
every sample into a separate 8-bit buffer. Same user-visible effect, different
mechanism, and a **different formula**:

    8-bit   index = (int)(256.0*(i-min)/(max-min))       ByteProcessor.java:461
    16-bit  value = (int)((v-min)*256.0/(max-min+1)+0.5) ShortProcessor.java:132,140

No `+1` in the denominator and no `+0.5` before the truncation. So the two are
not one formula with a bit depth substituted, and `short_processor.to_display` is
not reusable here — which is what its docstring has always said.

Milestone 1 only ever sees the identity case: `Converter` leaves an 8-bit image
with a 0..255 range, and `ramp(0, 255)` is the identity for every value (255 maps
to 256 and clamps back). The general form is transcribed anyway, because the
moment Brightness/Contrast is applied to a converted image it is what draws.

NOT TRANSCRIBED: the `rLUT1`/`rLUT2` double-buffering (`:438-448`) is ij1 caching
the base table so a second `setMinAndMax` remaps from the original rather than
from the already-remapped one. PyFiji keeps the base LUT in `lut.Lut` and derives
the ramp on demand, so there is nothing to invalidate — the observable behaviour
is the same and the cache has no observable behaviour of its own.
"""
from __future__ import annotations

import numpy as np


def ramp(dmin, dmax):
    """ByteProcessor.setMinAndMax's index map, ByteProcessor.java:449-470.

    Returns the 256 base-LUT indices, so `base_lut[ramp(lo, hi)]` is the colour
    table ij1 would install. ij1's loop, verbatim:

        for (int i=0; i<256; i++) {
            if (i<min) { ... rLUT1[0] ... }
            else if (i>max) { ... rLUT1[255] ... }
            else {
                index = i-this.min;
                index = (int)(256.0*index/(max-min));
                if (index < 0) index = 0;
                if (index > 255) index = 255;
                ... rLUT1[index] ...
            }
        }

    Two details that look like slips and are not:

      * **The comparisons use the unrounded arguments while the subtraction uses
        the rounded fields.** `i<min` and `i>max` test the `double` parameters,
        but `index = i-this.min` reads the `int` field `setMinAndMax` has just
        stored via `Math.round` (`:436-437`). With `min=10.4` the value 10 takes
        the `i<min` branch, so the discrepancy is invisible here — but it is the
        source's shape and reproducing it costs one extra variable.
      * **`max<min` returns without doing anything** (`:434-435`), leaving the
        previous table installed. `ShortProcessor` has no such guard.
    """
    lo_i, hi_i = int(round(dmin)), int(round(dmax))
    if dmax < dmin:
        raise ValueError("max<min; ij1 returns early and leaves the LUT alone")
    i = np.arange(256)
    span = hi_i - lo_i
    if span == 0:
        # ij1 divides by zero here and Java yields +/-Infinity, which the two
        # clamps then pull to 0 or 255 — so the table is a hard step rather than
        # an error. Reproduced deliberately: `numpy` would warn and produce nan.
        idx = np.where(i < lo_i, 0, 255)
    else:
        idx = (256.0 * (i - lo_i) / span).astype(np.int64)
    idx = np.clip(idx, 0, 255)
    idx = np.where(i < dmin, 0, idx)
    idx = np.where(i > dmax, 255, idx)
    return idx.astype(np.uint8)


def to_display(img8, dmin=0.0, dmax=255.0):
    """The 8-bit greyscale actually drawn, for a grayscale base LUT.

    A LUT rewrite and never a pixel change (trap #2), so this is a lookup rather
    than arithmetic on the samples: `ramp()` already is the table, and for a
    grayscale base LUT the index *is* the grey.
    """
    return ramp(dmin, dmax)[np.asarray(img8)]
