"""TRANSCRIPTION — ij/plugin/filter/PlugInFilter.java and ExtendedPlugInFilter.java.

Twenty flag bits and two method signatures. There is no arithmetic here at all, which
is why it took three tickets to earn a module of its own — and one wrong constant to
prove it needed one.

**#89 wrote `NO_CHANGES = 0x20` in `writer.py` and asserted it in a test.** The value
is **128** (`PlugInFilter.java:57`), so `Writer.setup`'s `DOES_ALL+NO_CHANGES` is 159
and not 63. Nothing read it, so nothing failed: `PlugInFilterRunner` is the only
consumer of a setup flag and `executer.MECHANISM_GAPS` says why it does not exist yet.
The bug was found by #87 reaching for the same table for `GaussianBlur` — which is the
argument for this file existing rather than for each filter carrying its own copy.
There are 33 `ij/plugin/filter` classes behind ADR 0014's largest unbuilt mechanism,
and a fourth answer to *"what is NO_CHANGES"* was one filter away.

WHAT THE FLAGS ARE FOR, GIVEN THAT NOTHING READS THEM YET
=========================================================

`setup(arg, imp)` returns them and `PlugInFilterRunner` acts on them: which pixel
types the filter accepts, whether it wants a snapshot, whether it may be handed one
slice at a time. A filter that returns the wrong number will do the wrong thing the
moment a runner exists, and the number is not otherwise observable — so these are
transcribed *as values* and asserted against ij1's source, which is the only evidence
available for a constant that no measurement can reach.

`DOES_ALL` is a sum of five bits and **`DOES_8C` is separate from `DOES_8G`**: an
8-bit image with a colour LUT is a different declaration from a greyscale one, even
though both are a `ByteProcessor`. `GaussianBlur` sets `DOES_ALL`, so it takes both.
"""
from __future__ import annotations

# --------------------------------------------------------------------------
# PlugInFilter.java:38-92 — the pixel types a filter declares
# --------------------------------------------------------------------------
#: `:39` — 8-bit greyscale.
DOES_8G = 1
#: `:41` — 8-bit **indexed colour**. A separate declaration from `DOES_8G` and the
#: same `ByteProcessor` behind it; see the module docstring.
DOES_8C = 2
#: `:43` — 16-bit.
DOES_16 = 4
#: `:45` — 32-bit float.
DOES_32 = 8
#: `:47` — RGB.
DOES_RGB = 16
#: `:49` — the sum of the five above, 31.
DOES_ALL = DOES_8G + DOES_8C + DOES_16 + DOES_32 + DOES_RGB

# --------------------------------------------------------------------------
# PlugInFilter.java:50-92 — what the filter asks the runner to do
# --------------------------------------------------------------------------
#: `:52` — call `run` once per slice.
DOES_STACKS = 32
#: `:56` — for a non-rectangular roi, restore the part inside the bounding rectangle
#: and outside the roi. `GaussianBlur` sets this; the restoring is the runner's work
#: and `GaussianBlur.resetOutOfRoi` is the part the filter does itself, for the rows
#: *above and below* the rectangle that the runner would not touch.
SUPPORTS_MASKING = 64
#: `:58` — **128**, and the constant #89 got wrong. See the module docstring.
NO_CHANGES = 128
#: `:60`
NO_UNDO = 256
#: `:62`
NO_IMAGE_REQUIRED = 512
#: `:64`
ROI_REQUIRED = 1024
#: `:66`
STACK_REQUIRED = 2048
#: `:68` — the filter does not want `run` called at all. `showDialog` returns this on
#: a cancel.
DONE = 4096
#: `:72`
CONVERT_TO_FLOAT = 8192
#: `:74` — the filter requires a copy of the pixel array. `GaussianBlur.setup` adds
#: this **conditionally**, and the condition is about the roi's rows and not its
#: columns; see `gaussian_blur.GaussianBlur.setup`.
SNAPSHOT = 16384
#: `:79`
PARALLELIZE_STACKS = 32768
#: `:83`
FINAL_PROCESSING = 65536
#: `:85`
KEEP_THRESHOLD = 131072
#: `:90`
PARALLELIZE_IMAGES = 262144
#: `:92`
NO_UNDO_RESET = 524288

# --------------------------------------------------------------------------
# ExtendedPlugInFilter.java:70 — the one bit above the reserved boundary that
# matters here. `PlugInFilter.java`'s last comment reserves 0x01000000 and above
# for the extended interface, and `KEEP_PREVIEW` is the first of them.
# --------------------------------------------------------------------------
#: `ExtendedPlugInFilter.java:70` — 0x1000000. Set by `GaussianBlur`.
KEEP_PREVIEW = 0x1000000
