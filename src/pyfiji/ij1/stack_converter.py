"""TRANSCRIPTION — ij/process/StackConverter.java, a stack's type change.

**This is the branch milestone 1's fixture actually takes.**
`z35250_green_cam0_l12decon.tif` opens as a two-slice stack (#28), so
`Converter.convert` sees `getStackSize()>1` (`Converter.java:44-45`) and reaches
`StackConverter.convertToGray8` — not `ImageConverter`'s single-image body. Only
`convertToGray8` is transcribed; the other seven are added when a menu row needs
one.

ONE RANGE FOR THE WHOLE STACK, READ ONCE, BEFORE THE LOOP
=========================================================

`StackConverter.java:29, 55-56, 70`:

    ImageProcessor ip = imp.getProcessor();      // the CURRENT slice's
    ...
    double min = ip.getMin();
    double max = ip.getMax();
    for(int i=1; i<=nSlices; i++) {
        ...
        ip.setMinAndMax(min, max);
        stack2.addSlice(label, ip.convertToByte(scale));

So every slice is scaled by the range the **displayed** slice was showing. On the
fixture that is plane 1's `0..10870`, and plane 2 — whose own extent is `0..992` —
is scaled by it, losing most of its range. That is not a defect to route around:
it is exactly the broadcast semantics [ADR 0007] chose, arrived at from ij1's
storage rather than from ij1's docs, and `docs/wayfinder/convert-reference.tsv`
holds both digests so the difference is asserted rather than described —
`stack_open` plane 2 and `plane2_reset` are different bytes from the same input.

ESCAPE DOES NOT STOP THIS, IN FIJI EITHER
=========================================

`StackConverter` is **not** one of the 22 files that poll `IJ.escapePressed()`, so
converting a 68-slice stack cannot be cancelled in Fiji — the progress bar moves and
Escape does nothing. That is reproduced rather than improved on, which is ADR 0005's
rule about Fiji's defects applied to a behaviour rather than a pixel; adding a poll
here would make PyFiji's `8-bit` interruptible where Fiji's is not, and a teammate
who learned that Escape works would then find it fails on the next command. The
absence is the transcription, and it is stated because a reader arriving from
`ij1/opener.py` — which does poll — would otherwise read it as an oversight.

A composite image is the exception (`:59, 65-69`): `luts[(i-1)%luts.length]`
supplies a per-channel range. In PyFiji's canonical `(nT, nZ, nC, H, W)` order the
C-order flat index's fastest axis *is* the channel, so `(i-1) % nC` is the channel
index and the arithmetic is derived rather than copied — the same reasoning
`image_plus.stack_index` uses.

WHAT IS DIVERGENT HERE, AND IT IS THE LAYOUT AGAIN
==================================================

ij1's loop **consumes** its input: `getProcessor(1)` then `deleteSlice(1)`, over
and over, so slice 1 is always the next one and the source stack is empty at the
end (`:62-64`). That is a memory tactic for a `short[]`-per-slice `Object[]` — it
lets each 16-bit plane be freed as its 8-bit replacement is built. PyFiji holds one
`(nT, nZ, nC, H, W)` array (ADR 0007), so there is nothing to drain and draining
would mean rebuilding the array per slice. The output is written into a
preallocated `uint8` array instead. Nothing observable rests on the difference,
and the peak memory is the same 1.5x.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import (NotTranscribed, UnsupportedConversion,
                                        get_do_scaling)
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32,
                                   ArrayPlanes)
from pyfiji.ij1.type_converter import convert_short_to_byte


class StackConverter:
    """StackConverter, StackConverter.java:11-23."""

    def __init__(self, imp):
        # :19-20 — a genuine guard, and it throws rather than degrading.
        if imp.stack_size() < 2:
            raise UnsupportedConversion("Stack required")
        self.imp = imp
        self.type = imp.image_type
        self.n_slices = imp.stack_size()

    def convert_to_gray8(self):
        """StackConverter.convertToGray8, StackConverter.java:26-91."""
        imp = self.imp
        if self.type in (COLOR_RGB, COLOR_256):
            # :40-44 — convertRGBToGray8, which needs the weighted RGB conversion.
            raise NotTranscribed(
                "StackConverter.convertRGBToGray8 (:94) — milestone 1's fixture is "
                "16-bit grayscale")
        if self.type == GRAY8:
            # :33-39 handles a pseudocolour LUT by swapping in a grayscale colour
            # model and returning; a grayscale 8-bit stack falls through to the
            # loop below and is rescaled by its own display range, which is a
            # pixel change rather than a no-op. Neither is milestone 1's.
            raise NotTranscribed(
                "StackConverter.convertToGray8 on an already-8-bit stack (:33-39) "
                "— the pseudocolour branch returns early, the grayscale one does "
                "not and rescales the pixels")
        if self.type == GRAY32:
            raise NotTranscribed(
                "TypeConverter.convertFloatToByte (TypeConverter.java:76) — "
                "32-bit to 8-bit is not milestone 1's conversion")
        if self.type != GRAY16:
            raise UnsupportedConversion(f"no 8-bit conversion for type {self.type}")
        if prefs.get(prefs.CALIBRATE_CONVERSIONS) and not imp.composite:
            # :45-50. Unreachable in 1.54p; see `image_converter`'s note.
            raise NotTranscribed(
                "ImageConverter.convertAndCalibrate (:48) — unreachable in 1.54p")

        scale = get_do_scaling()
        nT, nZ, nC, h, w = imp.planes.shape
        # :55-56 — one read, from the *current* slice, before the loop.
        lo, hi = imp.display_range()

        out = np.empty((nT, nZ, nC, h, w), dtype=np.uint8)
        # :57-58 — `inc = nSlices/20; if (inc<1) inc = 1;`, so a stack reports
        # progress about twenty times however long it is. Integer division.
        inc = max(self.n_slices // 20, 1)
        i = 0
        for t in range(nT):
            for z in range(nZ):
                for c in range(nC):
                    i += 1
                    plo, phi = (imp.luts[c].min, imp.luts[c].max) \
                        if imp.composite else (lo, hi)
                    out[t, z, c] = convert_short_to_byte(
                        imp.planes.plane(t, z, c), plo, phi, scale)
                    if i % inc == 0:
                        IJ.show_progress(i / self.n_slices)
                        # :74 — "8-bits", with the plural s, where
                        # `Converter.convert` said "Converting to 8-bit...".
                        # Both strings are user-visible and they differ.
                        IJ.show_status(
                            f"Converting to 8-bits: {i}/{self.n_slices}")

        # :77-78 — setStack then setCalibration. The current slice survives.
        imp.set_stack(None, ArrayPlanes(out), GRAY8)
        # :79-87 — for a composite, every channel's range is reset to 0..255 when
        # scaling. For a plain image the same 0..255 arrives via the new
        # ByteProcessor's field defaults; see `image_converter._reset_byte_range`.
        if scale:
            for lut in imp.luts:
                lut.min, lut.max = 0.0, 255.0
        IJ.show_progress(1.0)
