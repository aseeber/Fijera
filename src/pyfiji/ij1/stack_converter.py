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

from pyfiji.ij1 import image_converter, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import UnsupportedConversion, get_do_scaling
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32,
                                   ArrayPlanes)
from pyfiji.ij1.shortfall import NotTranscribed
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
            # :45-50, and **this is the reachable stack path into `convertAndCalibrate`**.
            #
            # The comment that used to stand here said *unreachable in 1.54p* and pointed
            # at `image_converter`'s note for the argument. #189 corrected that note and
            # this copy did not move — which is the hazard of a claim that cites a sibling
            # instead of carrying its own evidence, and it is worth a sentence because the
            # correction was already committed one file away.
            #
            # It was wrong twice over. The flag is reachable at all (`Options.java:187`,
            # #189's finding), and separately **`ImageConverter.convertToGray8` can never
            # deliver a stack to it**: `ImageConverter.java:25-28` returns here before its
            # own copy of this test. So `convertAndCalibrate`'s `stackSize>1` arm is
            # reached through *this* line and nowhere else on the 8-bit path.
            # `docs/wayfinder/calibrate-reference.tsv`'s `st16` pair measured it before
            # the source was read: the two rows differ, and a stack that returned early
            # could not have moved.
            #
            # `:46-47`'s calibrated detour is `convertToGray32` on the stack, which lands
            # in `convert_and_calibrate`'s named refusal for a 32-bit stack.
            if self.type == GRAY16 and imp.calibration.calibrated():
                self.convert_to_gray32()                          # :46-47
            image_converter.convert_and_calibrate(imp, "8-bit")   # :48
            return                                                # :49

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

    def convert_to_gray32(self):
        """StackConverter.convertToGray32, StackConverter.java:181-223.

            if (type==ImagePlus.GRAY32) return;
            if (!(type==GRAY8||type==GRAY16||type==COLOR_RGB))
                throw new IllegalArgumentException("Unsupported conversion");
            ImageStack stack1 = imp.getStack();
            ImageStack stack2 = new ImageStack(width, height);
            int inc = nSlices/20; if (inc<1) inc = 1;
            Calibration cal = imp.getCalibration();
            double min = imp.getDisplayRangeMin();
            double max = imp.getDisplayRangeMax();
            int channels = imp.getNChannels();
            LUT[] luts = imp.getLuts();
            if ((luts!=null && luts.length!=channels) || cal.calibrated())
                luts = null;
            for(int i=1; i<=nSlices; i++) {
                label = stack1.getSliceLabel(1);
                ip1 = stack1.getProcessor(1);
                ip1.setCalibrationTable(cal.getCTable());
                ip2 = ip1.convertToFloat();
                stack1.deleteSlice(1);
                stack2.addSlice(label, ip2);
                if ((i%inc)==0) { showProgress; showStatus("Converting to 32-bits: …"); }
            }
            IJ.showProgress(1.0);
            imp.setStack(null, stack2);
            imp.setCalibration(imp.getCalibration());
            if (type==ImagePlus.COLOR_RGB) { imp.resetDisplayRange(); imp.updateAndDraw(); }
            if (imp.isHyperStack() && luts!=null)
                ((CompositeImage)imp).setLuts(luts);
            else if (!cal.calibrated())
                imp.setDisplayRange(min, max);

        **THE SAME EXPRESSION IS ASKED TWICE AND ANSWERS DIFFERENTLY.** `cal` is the image's
        *live* calibration (`ImagePlus.getCalibration` returns the field, not a copy), and
        `imp.setStack` -> `setProcessor2` -> `setType` calls `setImage` on it — which
        disables the density calibration for a 32-bit image. So `cal.calibrated()` is
        **true** at `:197`, where it drops the LUTs, and **false** at `:220`, where it lets
        the display range be restored. Nothing between the two lines assigns to it.

        That is the whole reason a calibrated stack comes out of this method with the
        display range it went in with — `stcal8` goes in at 0..255 (an 8-bit image's
        hard-coded range) and comes out at 0..255 over pixels that are now 102.5..227.5.
        `ImageConverter.convertToGray32` then corrects it with `IJ.setMinAndMax` at `:181`,
        which is why the reference's `ic` and `sc` rows for that specimen disagree and why
        `Converter` routes the stack through `ImageConverter` at all.

        THE LAST THREE BRANCHES, AND ONE OF THEM CRASHES
        ===============================================

        `:214-217` resets the range for an RGB source — and then `:220-221` overwrites it,
        because an RGB image can never be calibrated (`Calibration.setImage` disables for
        `COLOR_RGB`) and can never have `luts!=null` here (`ColorProcessor.getLut()` is null,
        so `getLuts()` is a zero-length array and `length!=channels`). **So `:215` is dead in
        ij1**, measured: `strgb` comes back at 0/255 on both paths, which is
        `getDisplayRangeMin/Max` read before the loop and not the reset. It is transcribed
        anyway, which is `CONTEXT.md`'s thirty-ninth caution.

        `:218-219` casts to `CompositeImage` guarded only by `isHyperStack() && luts!=null` —
        and `isHyperStack()` is `getNDimensions()>3` with no window in it
        (`ImagePlus.java:1296-1297`), while `getLuts()` on a **non-composite** returns a
        one-element array (`:410-420`). A one-channel 3x2 hyperstack therefore satisfies both
        and ij1 throws **`ClassCastException`**, which `Converter.convert` does not catch —
        it catches `IllegalArgumentException` — so it escapes to `Executer` and leaves the
        image **locked**, because `Converter.run`'s `unlock` is not in a `finally`
        (`Converter.java:28-31`). Measured on the `hyp8` specimen through all three doors,
        and the conversion has already happened by then: a half-applied 32-bit image with no
        display range and a lock nobody will release.

        PyFiji raises the same failure at the same point rather than routing around it —
        ADR 0005's rule about reproducing Fiji's defects — but the lock is released, because
        ADR 0008 already chose a `try`/`finally` in `Converter.run` and that decision is
        older than this ticket. `docs/wayfinder/thirty-two-bit-conversion.md` names it.

        WHAT IS DIVERGENT HERE, AND IT IS THE LAYOUT AGAIN
        =================================================

        ij1 drains `stack1` as it fills `stack2` (`:201`, `:204`), for the memory reason
        `convert_to_gray8`'s docstring gives. PyFiji holds one `(nT, nZ, nC, H, W)` array
        (ADR 0007) and writes into a preallocated `float32` one. Nothing observable rests on
        it — the reference's `outdepth` and `labels` columns are what say so.
        """
        from pyfiji.ij1 import composite_image, type_converter
        from pyfiji.ij1.image_processor import Plane

        imp = self.imp
        if self.type == GRAY32:                                  # :182-183
            return
        if self.type not in (GRAY8, GRAY16, COLOR_RGB):          # :184-185
            raise UnsupportedConversion("Unsupported conversion")
        cal = imp.calibration                                    # :192
        # :193-194 — read **before** the loop, off the *current* slice's processor.
        lo, hi = imp.display_range()
        channels = imp.n_channels                                # :195
        # :196-198. `getLuts()` answers one element for a non-composite and `nChannels` for a
        # composite, so the length test only fires for a composite whose channel count moved
        # — and `cal.calibrated()` is the arm that actually drops them here, while it still
        # answers true.
        # **`getLuts()` returns clones** (`CompositeImage.java:582`, `ImagePlus.java:414-419`
        # hands back the processor's own for a non-composite), and the clone is what makes
        # this work: `setStack` below runs `resetDisplayRanges`, which writes new ranges into
        # the image's LUTs — so a captured *reference* would be mutated and `:219` would put
        # back what it was trying to replace. Measured: `cmp8`'s channel 2 comes back at
        # 0..255 and not at the 40..150 its float pixels give.
        luts = ([l.copy() for l in imp.luts] if imp.composite
                else [imp.lut.copy()])
        if len(luts) != channels or cal.calibrated():            # :197
            luts = None
        # `cal.getCTable()` is asked **inside** the loop in ij1 (`:202`) and once here: it is
        # memoised there (`Calibration.java:335-336`) and pure here, so one read is the same
        # answer for every slice either way.
        c_table = cal.c_table() if cal.calibrated() else None
        nT, nZ, nC, h, w = imp.planes.shape
        out = np.empty((nT, nZ, nC, h, w), dtype=np.float32)
        inc = max(self.n_slices // 20, 1)                        # :189-190
        i = 0
        for t in range(nT):
            for z in range(nZ):
                for c in range(nC):
                    i += 1
                    plane = Plane(imp.planes.plane(t, z, c), self.type,
                                  c_table=c_table)               # :201-202
                    out[t, z, c] = type_converter.convert_to_float(
                        plane, c_table).pixels                   # :203
                    if i % inc == 0:                             # :206-209
                        IJ.show_progress(i / self.n_slices)
                        # :208 — "32-bits", with the plural s, where `Converter.convert`
                        # said "Converting to 32-bit...". Both are user-visible and they
                        # differ, exactly as the 8-bit pair does.
                        IJ.show_status(
                            f"Converting to 32-bits: {i}/{self.n_slices}")
        IJ.show_progress(1.0)                                    # :211
        # :212 — and this is the line that disables `cal`, through `setType`.
        imp.set_stack(None, ArrayPlanes(out), GRAY32)
        imp.set_calibration(imp.calibration)                     # :213
        if self.type == COLOR_RGB:                               # :214-217
            # Dead in ij1 — `:220-221` always overwrites it for an RGB source. See above.
            imp.reset_display_range()
        if imp.is_hyperstack() and luts is not None:             # :218
            if not imp.composite:
                # **`((CompositeImage)imp)` at `:219`, and the guard above does not protect
                # it.** A one-channel hyperstack satisfies both tests and is not a
                # `CompositeImage`, so ij1 throws — measured on `hyp8` through all three
                # doors. Reproduced rather than routed around (ADR 0005): a PyFiji that
                # quietly succeeded here would write a file Fiji cannot produce. `TypeError`
                # because that is Python's cast failure; the message names ij1's.
                raise TypeError(
                    "ij.ImagePlus cannot be cast to ij.CompositeImage "
                    "(StackConverter.java:219) — a one-channel hyperstack satisfies "
                    "isHyperStack() and leaves getLuts() one element long, which equals "
                    "getNChannels(), so ij1's own guard lets it through")
            composite_image.set_luts(imp, luts)                  # :219
        elif not cal.calibrated():                               # :220 — now false where
            imp.set_display_range(lo, hi)                        # :197 was true
