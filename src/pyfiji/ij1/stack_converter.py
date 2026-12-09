"""TRANSCRIPTION — ij/process/StackConverter.java, a stack's type change.

**This is the branch milestone 1's fixture actually takes.**
`z35250_green_cam0_l12decon.tif` opens as a two-slice stack (#28), so
`Converter.convert` sees `getStackSize()>1` (`Converter.java:44-45`) and reaches
`StackConverter.convertToGray8` — not `ImageConverter`'s single-image body.

**And it is the branch every one of `Image ▸ Type`'s nine rows takes on both of ADR 0014's
specimens**, because both of those are stacks too — which is why
[#365](https://github.com/aseeber/PyFiji/issues/365) had to bring the rest of this class in
at once. All ten of ij1's methods are here now and all ten are transcribed: `convertToGray8`,
`convertRGBToGray8`, `convertToGray16`, `convertToGray32`, `convertToRGB`,
`convertToRGBHyperstack`, `convertToHSBHyperstack`, `convertToHSB32Hyperstack`,
`convertToLabHyperstack` and `convertToIndexedColor`.

`convertToRGBHyperstack`, `convertToHSBHyperstack`, `convertToHSB32Hyperstack` and
`convertToIndexedColor` each open with `if (type!=COLOR_RGB) throw`, and that throw is
the whole of what `RGB Stack`, `HSB Stack`, `HSB (32-bit)` and `8-bit Color` do on both
non-RGB specimens (`command-effects.tsv:149` and `:151-153`, four cells recorded twice
and agreeing). `convertToLabHyperstack` refuses unconditionally — see that method.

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
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32, ArrayPlanes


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
        from pyfiji.ij1 import (
            composite_image,
            image_processor,
            image_stack,
            lut as lut_mod,
            type_converter,
        )
        from pyfiji.ij1.image_processor import Plane

        imp = self.imp
        current_slice = imp.current_slice                              # :28
        color_lut = imp.is_color_lut()                                 # :30
        pseudo_color_lut = color_lut and imp.is_pseudo_color_lut()     # :31
        composite = imp.composite                                      # :32
        if self.type == GRAY8 and pseudo_color_lut and not composite:  # :33-39
            new_cm = (lut_mod.inverting() if imp.is_inverted_lut()     # :34-35
                      else lut_mod.grayscale())
            image_processor.set_color_model(imp, new_cm)               # :35
            image_stack.stack_of(imp).palette = new_cm.palette         # :36
            imp.update_and_draw()                                      # :37
            return                                                     # :38
        if not composite and (self.type in (COLOR_RGB, COLOR_256)
                              or color_lut):                           # :40-44
            self.convert_rgb_to_gray8()                                # :41
            imp.set_slice(current_slice)                               # :42
            return                                                     # :43
        if self.type not in (GRAY8, GRAY16, GRAY32):
            raise UnsupportedConversion(f"no 8-bit conversion for type {self.type}")
        if prefs.get(prefs.CALIBRATE_CONVERSIONS) and not composite:   # :45-50
            # :45-50, and **this is the reachable stack path into `convertAndCalibrate`**.
            if self.type == GRAY16 and imp.calibration.calibrated():
                self.convert_to_gray32()                               # :46-47
            image_converter.convert_and_calibrate(imp, "8-bit")        # :48
            return                                                     # :49

        scale = get_do_scaling()                                       # :60
        nT, nZ, nC, h, w = imp.planes.shape
        # :55-56 — one read, from the *current* slice, before the loop.
        lo, hi = imp.display_range()
        luts = [l.copy() for l in imp.luts] if composite else None     # :59

        out = np.empty((nT, nZ, nC, h, w), dtype=np.uint8)
        # :57-58 — `inc = nSlices/20; if (inc<1) inc = 1;`, so a stack reports
        # progress about twenty times however long it is. Integer division.
        inc = max(self.n_slices // 20, 1)
        i = 0
        for t in range(nT):
            for z in range(nZ):
                for c in range(nC):
                    i += 1
                    if luts is not None:                               # :65-69
                        plo, phi = ((luts[c].min, luts[c].max)
                                    if luts[c].is_set else (0.0, 0.0))
                    else:
                        plo, phi = lo, hi
                    plane = image_processor.set_min_and_max(           # :70
                        Plane(imp.planes.plane(t, z, c), self.type), plo, phi)
                    out[t, z, c] = type_converter.convert_to_byte(     # :71
                        plane, scale).pixels
                    if i % inc == 0:
                        IJ.show_progress(i / self.n_slices)
                        # :74 — "8-bits", with the plural s, where
                        # `Converter.convert` said "Converting to 8-bit...".
                        # Both strings are user-visible and they differ.
                        IJ.show_status(
                            f"Converting to 8-bits: {i}/{self.n_slices}")

        # :77-78 — setStack then setCalibration. The current slice survives.
        imp.set_stack(None, ArrayPlanes(out), GRAY8)
        imp.set_calibration(imp.calibration)                           # :78
        if composite and luts is not None:                             # :79-87
            if scale:
                for lut in luts:
                    lut.min, lut.max = 0.0, 255.0
            composite_image.set_luts(imp, luts)
        elif self.type != GRAY8:
            image_converter._reset_byte_range(imp)
        imp.set_slice(current_slice)                                   # :89
        IJ.show_progress(1.0)                                          # :90

    def convert_rgb_to_gray8(self):
        """StackConverter.convertRGBToGray8, StackConverter.java:94-122."""
        from pyfiji.ij1 import byte_processor, lut as lut_mod, type_converter
        from pyfiji.ij1.image_processor import Plane

        imp = self.imp
        scale = get_do_scaling()                                       # :113
        nT, nZ, nC, h, w = imp.planes.shape
        lo, hi = imp.display_range()
        raw_pal = (imp.color_model.palette if imp.color_model is not None
                   else lut_mod.grayscale().palette)
        if len(raw_pal) < 256:
            palette = np.zeros((256, 3), dtype=np.uint8)
            palette[:len(raw_pal)] = raw_pal
        else:
            palette = raw_pal
        out = np.empty((nT, nZ, nC, h, w), dtype=np.uint8)
        inc = max(self.n_slices // 20, 1)                              # :105-106
        i = 0
        for t in range(nT):
            for z in range(nZ):
                for c in range(nC):
                    i += 1
                    pixels = imp.planes.plane(t, z, c)
                    if self.type in (GRAY8, COLOR_256):                # :111-112
                        disp = byte_processor.to_display(pixels, lo, hi)
                        rgb = palette[np.asarray(disp, dtype=np.intp)]
                        packed = (np.uint32(0xFF000000)
                                  | (rgb[..., 0].astype(np.uint32) << 16)
                                  | (rgb[..., 1].astype(np.uint32) << 8)
                                  | rgb[..., 2].astype(np.uint32))
                        plane = Plane(packed, COLOR_RGB)
                    else:
                        plane = Plane(pixels, self.type)
                    out[t, z, c] = type_converter.convert_to_byte(     # :114
                        plane, scale).pixels
                    if i % inc == 0:                                   # :115-118
                        IJ.show_progress(i / self.n_slices)
                        IJ.show_status(
                            f"Converting to 8-bits: {i}/{self.n_slices}")

        imp.set_stack(None, ArrayPlanes(out), GRAY8)                   # :120
        imp.color_model = lut_mod.grayscale()
        imp.luts = [lut_mod.grayscale() for _ in range(nC)]
        image_converter._reset_byte_range(imp)
        IJ.show_progress(1.0)                                          # :121

    def convert_to_gray16(self):
        """StackConverter.convertToGray16, StackConverter.java:125-178.

            if (type==ImagePlus.GRAY16) return;
            if (!(type==ImagePlus.GRAY8 || type==ImagePlus.GRAY32))
                throw new IllegalArgumentException("Unsupported conversion");
            if (Prefs.calibrateConversions && imp.getNChannels()==1 && type==GRAY32) {
                ImageConverter.convertAndCalibrate(imp,"16-bit"); return; }
            ImageProcessor ip = imp.getProcessor();
            double min = ip.getMin(); double max = ip.getMax();
            ImageStack stack1 = imp.getStack(); ImageStack stack2 = new ImageStack(w,h);
            int channels = imp.getNChannels();
            LUT[] luts = channels>1?imp.getLuts():null;
            if (luts!=null && luts.length!=channels) luts = null;
            int inc = nSlices/20; if (inc<1) inc = 1;
            boolean scale = type==ImagePlus.GRAY32 && ImageConverter.getDoScaling();
            for (int i=1; i<=nSlices; i++) {
                label = stack1.getSliceLabel(1);
                ip1 = stack1.getProcessor(1);
                if (luts!=null) { int index=(i-1)%luts.length; min=luts[index].min; max=luts[index].max; }
                ip1.setMinAndMax(min, max);
                ip2 = ip1.convertToShort(scale);
                stack1.deleteSlice(1);
                stack2.addSlice(label, ip2);
                if ((i%inc)==0) { showProgress; showStatus("Converting to 16-bits: …"); }
            }
            IJ.showProgress(1.0);
            imp.setStack(null, stack2);
            if (imp.isComposite() && luts!=null) {
                if (scale) { luts[i].min = 0; luts[i].max = 65535; }
                ((CompositeImage)imp).setLuts(luts);
                imp.updateAndDraw();
            } else if (scale)
                imp.setDisplayRange(0,65535);

        **`Image ▸ Type ▸ 16-bit`'s measured cell is this method and its early return**
        ([#365](https://github.com/aseeber/PyFiji/issues/365)). Both of ADR 0014's specimens
        are stacks, so `Converter.convert:74-75` sends both here: specimen a is 8-bit and
        takes the loop, specimen b is already 16-bit and returns at `:126-127` having
        converted nothing. `command-effects.tsv:147` is the pair —
        `img.bd=8>16; img.px=d3ad2131>0c35d71b` on one pass against `img.thr=61259-62009>none`
        alone on the other, and the threshold is `Converter.convert:51-52`'s rather than this
        method's. That asymmetry is the *whole* reason the row is `specimen-dependent`.

        FOUR THINGS THIS DOES NOT SHARE WITH `convertToGray8` ABOVE
        ===========================================================

        * **`scale` is `type==GRAY32 && getDoScaling()`** (`:146`), where `convertToGray8`
          reads the preference alone (`:60`). So converting an 8-bit stack to 16-bit
          **never** scales whatever the *Scale when converting* box says, and
          `convertByteToShort` keeps the source's numbers (`TypeConverter.java:159-165`,
          which ignores the flag it is passed). This is why `after_a` names no `img.dmin`
          and no `img.dmax`: the 0..255 an 8-bit stack came in with is the 0..255 its 16-bit
          pixels reach.
        * **The LUTs are taken on `getNChannels()>1`, not on `isComposite()`** (`:140`), and
          through `ImagePlus.getLuts` rather than the composite override. A non-composite
          multi-channel image therefore gets a **one-element** array from `:410-420` and the
          `luts.length!=channels` test one line later throws it away — so the two spellings
          agree in effect and disagree in what they ask, and this one asks the cheaper
          question first.
        * **No `setCalibration`, no `record()`, no `setSlice`** — `convertToGray8` has all
          three (`:78`, `:88`, `:89`). The Recorder call for this conversion lives one class
          up, in `ImageConverter.convertToGray16:68-69`, and only for a 32-bit source.
        * **The type guard excludes `COLOR_RGB`** (`:128`) where `ImageConverter`'s own
          guard admits it (`ImageConverter.java:61`). See that method: an RGB *stack* passes
          the outer test, arrives here, and refuses.

        AND THE DISPLAY RANGE AFTERWARDS IS SLICE 1'S, WHICH ij1 GETS FOR FREE
        =====================================================================

        `:166`'s `setStack` installs `newStack.getProcessor(currentSlice)`, and
        `ImageStack.getProcessor` sets that processor's range from the **stack's** `min`/`max`
        (`ImageStack.java:329-330`) — which `addSlice(String, ImageProcessor)` copied off the
        *first* slice added (`:115-119`), i.e. the converted source slice 1, whose own
        `ShortProcessor` constructor had just scanned it. So a non-scaling 16-bit conversion
        comes out displaying slice 1's extremes.

        ADR 0007 keeps the range on the image's `Lut` rather than on a processor, so that
        arrives as an assignment here — the same divergence `image_converter._reset_byte_range`
        exists for, and stated the same way round: what is a consequence of the swap in ij1
        has to be written down here or the source's window survives it.
        """
        from pyfiji.ij1 import composite_image, image_processor, type_converter
        from pyfiji.ij1.image_processor import Plane

        imp = self.imp
        if self.type == GRAY16:                                  # :126-127
            return
        if self.type not in (GRAY8, GRAY32):                     # :128-129
            raise UnsupportedConversion("Unsupported conversion")
        if (prefs.get(prefs.CALIBRATE_CONVERSIONS) and imp.n_channels == 1
                and self.type == GRAY32):                        # :130-133
            image_converter.convert_and_calibrate(imp, "16-bit")
            return
        # :135-136 — one read, off the *current* slice, before the loop, exactly as
        # `convert_to_gray8` does it.
        lo, hi = imp.display_range()
        channels = imp.n_channels                                # :139
        # :140-142. `getLuts()` clones (`CompositeImage.java:582`) and the clone is what
        # makes `:174` work — see `convert_to_gray32`'s note, which found the same trap.
        luts = None
        if channels > 1:
            luts = ([l.copy() for l in imp.luts] if imp.composite
                    else [imp.lut.copy()])
            if len(luts) != channels:
                luts = None
        scale = self.type == GRAY32 and get_do_scaling()         # :146
        nT, nZ, nC, h, w = imp.planes.shape
        out = np.empty((nT, nZ, nC, h, w), dtype=np.uint16)
        inc = max(self.n_slices // 20, 1)                        # :144-145
        i = 0
        for t in range(nT):
            for z in range(nZ):
                for c in range(nC):
                    i += 1
                    # :151-155 — `luts[(i-1)%luts.length]`, and in ADR 0007's
                    # `(nT, nZ, nC, H, W)` order the flat index's fastest axis *is* the
                    # channel, so `(i-1) % nC` is `c`. Derived rather than copied, the same
                    # reading `convert_to_gray8` takes of its own copy of this line.
                    plo, phi = ((luts[c].min, luts[c].max) if luts is not None
                                else (lo, hi))
                    # :156 — and the rounding is the **source** type's:
                    # `ShortProcessor.setMinAndMax` rounds to an int, `FloatProcessor`'s
                    # narrows to float32. `image_processor.set_min_and_max` is asked so
                    # that one spelling of that per-type rule serves both callers.
                    plane = image_processor.set_min_and_max(
                        Plane(imp.planes.plane(t, z, c), self.type), plo, phi)
                    out[t, z, c] = type_converter.convert_to_short(  # :157
                        plane, scale).pixels
                    if i % inc == 0:                             # :160-163
                        IJ.show_progress(i / self.n_slices)
                        # :162 — "16-bits", with the plural s, where `Converter.convert`
                        # said "Converting to 16-bit...". The pair differs exactly as the
                        # 8-bit and 32-bit pairs do.
                        IJ.show_status(
                            f"Converting to 16-bits: {i}/{self.n_slices}")
        IJ.show_progress(1.0)                                    # :165
        imp.set_stack(None, ArrayPlanes(out), GRAY16)            # :166
        if imp.composite and luts is not None:                   # :167
            if scale:                                            # :168-173
                for lut in luts:
                    lut.min, lut.max = 0.0, 65535.0
            composite_image.set_luts(imp, luts)                  # :174
        elif scale:                                              # :176-177
            imp.set_display_range(0.0, 65535.0)
        elif not imp.composite:
            # Not an ij1 line: `ImageStack.getProcessor`'s `setMinAndMax(stack.min,
            # stack.max)` at `:166`, which ADR 0007 has nowhere to put. Slice 1 of the
            # converted stack, because that is the slice `addSlice` took the stack's pair
            # from. Guarded on `not composite` because a composite's range lives on the
            # channel LUTs and `set_stack` has already rebuilt those.
            imp.set_display_range(*Plane(out[0, 0, 0], GRAY16).range())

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

    def convert_to_rgb(self):
        """StackConverter.convertToRGB, StackConverter.java:226-259.

            int z = imp.getNSlices();
            int t = imp.getNFrames();
            if (imp.isComposite()) { RGBStackConverter.convertToRGB(imp); return; }
            ImageStack stack1 = imp.getStack();
            if (stack1 instanceof PlotVirtualStack) { setBitDepth(24); imp.setStack(stack1); return; }
            ImageStack stack2 = new ImageStack(width, height);
            int inc = nSlices/20; if (inc<1) inc = 1;
            Calibration cal = imp.getCalibration();
            for(int i=1; i<=nSlices; i++) {
                label = stack1.getSliceLabel(i);
                ip1 = stack1.getProcessor(i);
                ip2 = ip1.convertToRGB();
                stack2.addSlice(label, ip2);
                if ((i%inc)==0) { showProgress; showStatus("Converting to RGB: …"); }
            }
            IJ.showProgress(1.0);
            imp.setStack(null, stack2);
            imp.setDimensions(1, z, t);
            imp.setCalibration(imp.getCalibration()); //update calibration

        **`Image ▸ Type ▸ RGB Color`'s measured cell is this method on both specimens**
        ([#365](https://github.com/aseeber/PyFiji/issues/365)), and it is one of **two** rows
        of `Image ▸ Type` that convert *both* of them — `32-bit` is the other.
        `command-effects.tsv:150` moves `img.bd=8>24` on one pass and `img.bd=16>24` on the
        other, with two different pixel digests, which is what makes it `specimen-dependent`.
        The three other converting rows each move one specimen and not the other: `8-bit`
        leaves specimen a's pixels alone (it is already 8-bit) and `16-bit` leaves specimen
        b's.

        **THE THREE GREYSCALE CONVERSIONS DRAIN THEIR SOURCE AND THIS ONE DOES NOT**, and it
        is the difference a transcription cannot paper over: `getSliceLabel(i)` and
        `getProcessor(i)` with no `deleteSlice` (`:246-247`), where `convertToGray8`,
        `convertToGray16` and `convertToGray32` all read slice **1** and delete it. So this
        one leaves the source stack intact — the peak memory those three avoid is paid here,
        and `Converter.convert:43`'s `stack` local is still a full stack afterwards. PyFiji
        holds one array either way (ADR 0007), so what would be an observable difference in
        ij1 is a comment here.

        The two HSB hyperstack methods below read `getProcessor(i)` too, so this is not the
        only non-draining loop in the class — it is the only one PyFiji executes, because
        both of those refuse above their loops.

        **`getProcessor(i)` carries the *stack's* display range onto every slice**
        (`ImageStack.java:329-330`), and the stack's pair is the current slice's, copied by
        `ImagePlus.getStack`'s `s.update(ip)` (`:1796`). So all sixteen slices of the 16-bit
        specimen are squeezed through slice 1's `60000..65535` window before `convertToByte`
        — the same broadcast semantics `convert_to_gray8`'s docstring is about, arrived at
        through a different line.

        **`Calibration cal` at `:244` is never read.** A dead local, and it is named rather
        than dropped silently because the *next* statement after the loop looks like its
        reader and is not: `:258` asks `imp.getCalibration()` again.

        `imp.setDimensions(1, z, t)` at `:257` **collapses the channel axis**, with `z` and
        `t` read at `:227-228` before anything moved. For a plain stack that is the identity;
        for a multi-channel non-composite it is a re-cut, and `ImagePlus.set_dimensions`
        carries ij1's own `nChannels*nSlices*nFrames != stackSize` reset.

        TWO ARMS REFUSED, AND ONE OF THEM IS ANOTHER TICKET'S CLASS
        ==========================================================

        `:229-232`'s composite arm is `ij.plugin.RGBStackConverter.convertToRGB`, which
        [#335](https://github.com/aseeber/PyFiji/issues/335) transcribed
        (`ij1/rgb_stack_converter.py`) — so this arm now stops one call in, at that class's
        own composite refusal, and the raise below names the blend rather than the class.
        `:234-238`'s is `PlotVirtualStack.setBitDepth(24)`, which needs **that** class and
        not a virtual stack in general: `ij.gui.PlotVirtualStack` is a `VirtualStack`
        subclass of its own that generates plots on demand, and nothing in this port has it.
        `ij1/virtual_stack.py` landing at [#581](https://github.com/aseeber/PyFiji/issues/581) does not change that, and the
        reading it does change is the sibling's: `image_stack.py`'s *"no virtual-stack
        door"* is about `Stack`, which is still always resident. Neither arm
        is reachable from either specimen: both are plain non-composite resident stacks.
        """
        from pyfiji.ij1 import image_processor, type_converter
        from pyfiji.ij1.image_processor import Plane

        imp = self.imp
        z, t_dim = imp.n_slices, imp.n_frames                    # :227-228
        if imp.composite:                                        # :229-232
            from pyfiji.ij1 import rgb_stack_converter

            # `:230` is `RGBStackConverter.convertToRGB(imp); return;` — transcribed, so
            # this is a call and not a raise, and what comes back out of it is that
            # module's `BLEND_ABSENT`. The image here always has a window (this method is
            # reached from a click), so the static's own `win!=null` branch is the one that
            # answers first. #335.
            rgb_stack_converter.convert_to_rgb(imp)              # :230
            return                                              # :231
        # `:234-238` — `stack1 instanceof PlotVirtualStack`. `Stack.is_virtual()` is ij1's
        # own `false` and PyFiji has no `PlotVirtualStack`, so the arm is unreachable here
        # for the reason it is unreachable in ij1 for any resident stack. Named rather than
        # branched: a test on a class that cannot exist is a line no test could enter.
        nT, nZ, nC, h, w = imp.planes.shape
        out = np.empty((nT, nZ, nC, h, w), dtype=np.uint32)
        inc = max(self.n_slices // 20, 1)                        # :241-242
        # `:245-247` — the stack's range, which is the **current** slice's, broadcast onto
        # every slice by `ImageStack.getProcessor`. Read once here for the reason ij1 reads
        # it once: `imp.getStack()` copied it before the loop began.
        lo, hi = imp.processor().range()
        i = 0
        for tt in range(nT):
            for zz in range(nZ):
                for c in range(nC):
                    i += 1
                    plane = Plane(imp.planes.plane(tt, zz, c), self.type)
                    if self.type != COLOR_RGB:
                        # `ImageStack.java:329-330`'s install is guarded on
                        # `!(ip instanceof ColorProcessor)`, so an **already-RGB** stack
                        # gets no range written onto its slices — and it must not: PyFiji's
                        # `image_processor.set_min_and_max` raises `NotTranscribed` for
                        # `COLOR_RGB` because `ColorProcessor.setMinAndMax` rescales the
                        # *pixels*. Reachable, and reached: `Image ▸ Type ▸ RGB Color` on
                        # the RGB stack this method has just produced comes straight back
                        # here, because `StackConverter.convertToRGB` has no early return
                        # for bit depth 24 the way `ImageConverter.convertToRGB:193-194`
                        # does.
                        plane = image_processor.set_min_and_max(plane, lo, hi)
                    out[tt, zz, c] = type_converter.convert_to_rgb(plane).pixels  # :248
                    if i % inc == 0:                             # :250-253
                        IJ.show_progress(i / self.n_slices)
                        # :252 — "Converting to RGB", with **no plural s and no colon-space
                        # count suffix difference**: this is the one status string in the
                        # class that matches `Converter.convert:46`'s stem exactly.
                        IJ.show_status(f"Converting to RGB: {i}/{self.n_slices}")
        IJ.show_progress(1.0)                                    # :255
        imp.set_stack(None, ArrayPlanes(out), COLOR_RGB)         # :256
        # `:256`'s `setStack` hands `ImageStack.getProcessor` a `ColorProcessor`, and that
        # method's range install is guarded on `!(ip instanceof ColorProcessor)` — so the
        # 0..255 that arrives is `ColorProcessor.java:18`'s field initialiser and not the
        # stack's pair. `image_converter._reset_byte_range` is that initialiser; the cell's
        # `img.dmin=60000>0` and `img.dmax=65535>255` are the measurement.
        image_converter._reset_byte_range(imp)
        imp.set_dimensions(1, z, t_dim)                          # :257
        imp.set_calibration(imp.calibration)                     # :258

    def convert_to_rgb_hyperstack(self):
        """StackConverter.convertToRGBHyperstack, StackConverter.java:263-267.

            if (type!=ImagePlus.COLOR_RGB)
                throw new IllegalArgumentException("RGB stack required");
            new ij.plugin.CompositeConverter().run("composite");

        **Two statements, and the first is `Image ▸ Type ▸ RGB Stack`'s whole measured
        behaviour.** Neither of ADR 0014's specimens is RGB, so the throw is what
        `command-effects.tsv:151` records — the *Supported Conversions* dialog, `undo=0`,
        the selection and threshold gone, and `Macro.abort()` — identically on both passes,
        which is why the row is `invariant`.

        **The second statement is a different row's command**, which is the finding worth
        carrying: `ij.plugin.CompositeConverter.run` is `Image ▸ Color ▸ Make Composite`, and
        [#357](https://github.com/aseeber/PyFiji/issues/357) is its ticket.

        **That ticket landed and this arm is a call now.** It used to refuse here, saying the
        arm was *"waiting on #357 and not on this class"* — which was true, and #388's rule is
        that building a class retires every sentence that named it. `converter.py:250-251`
        carried the same deferral and is corrected in the same commit, beside the arm one
        line above it that `Stack to RGB` ([#335](https://github.com/aseeber/PyFiji/issues/335))
        had already turned into a call: two rows, the same shape, the same retirement.

        `run` reads `IJ.getImage()` rather than this class's `imp` (`CompositeConverter.java:15`),
        so the image it composites is the current one and not necessarily the one
        `StackConverter` was constructed on. Transcribed as ij1 wrote it; the two are the
        same image through `Converter.convert`, which is the only caller.
        """
        if self.type != COLOR_RGB:                               # :264-265
            raise UnsupportedConversion("RGB stack required")
        # Imported here rather than at module level: `composite_converter` reaches
        # `ij1/composite_image.py` and `ij1/generic_dialog.py`, and a top-level import
        # would widen this module's import graph for one statement. `converter.py`'s
        # `rgb_stack_converter` import two rows over is the same deferral for the same
        # reason.
        from pyfiji.ij1 import composite_converter

        composite_converter.CompositeConverter().run("composite")   # :266

    def _convert_to_hsb_hyperstack(self, *, thirty_two_bit: bool):
        """Shared body for `convertToHSBHyperstack` (`:271-300`) and `convertToHSB32Hyperstack` (`:304-332`)."""
        from pyfiji.ij1 import color_processor, composite_image, image_stack

        if self.type != COLOR_RGB:                               # :272-273 / :305-306
            raise UnsupportedConversion("RGB stack required")
        imp = self.imp
        stack1 = image_stack.stack_of(imp)                       # :274 / :307
        n_slices = stack1.size()                                 # :276 / :309
        cal = imp.calibration                                    # :277 / :310
        out_type = GRAY32 if thirty_two_bit else GRAY8
        stack2 = image_stack.Stack(imp.width, imp.height, out_type)  # :275 / :308
        inc = max(n_slices // 20, 1)                             # :278-279 / :311-312
        get_stack = (color_processor.get_hsb32_stack if thirty_two_bit
                     else color_processor.get_hsb_stack)
        for i in range(1, n_slices + 1):                         # :280 / :313
            label = stack1.get_slice_label(i)                    # :281 / :314
            stack_hsb = get_stack(stack1.get_processor(i))       # :282-283 / :315-316
            if i == 1:
                stack2.palette = stack_hsb.palette
            for ch in (1, 2, 3):                                 # :284-286 / :317-319
                stack2.add_slice(stack_hsb.get_pixels(ch), label)
            if i % inc == 0:                                     # :287-290 / :320-323
                IJ.show_progress(i / n_slices)
                IJ.show_status(f"Converting to HSB: {i}/{n_slices}")
        IJ.show_progress(1.0)                                    # :292 / :325
        image_stack.set_stack(imp, stack2)                       # :293 / :326
        if not thirty_two_bit:
            imp.set_prop("HSB_Stack", "true")                    # :294
        imp.set_calibration(cal)                                 # :295 / :327
        imp.set_dimensions(3, n_slices, 1)                       # :296 / :328
        ci = composite_image.new_composite(imp, composite_image.GRAYSCALE)  # :297 / :329
        image_converter._show_headless_safe(ci)                  # :298 / :330
        imp.hide()                                               # :299 / :331

    def convert_to_hsb_hyperstack(self):
        """StackConverter.convertToHSBHyperstack, StackConverter.java:271-300.

            if (type!=ImagePlus.COLOR_RGB) throw new IllegalArgumentException("RGB stack required");
            for each slice: stackHSB = ((ColorProcessor)stack1.getProcessor(i)).getHSBStack();
                            stack2.addSlice(label, stackHSB.getProcessor(1..3));
            imp.setStack(null,stack2);
            imp.setProp("HSB_Stack", "true");
            imp.setCalibration(cal);
            imp.setDimensions(3, nSlices, 1);
            CompositeImage ci = new CompositeImage(imp, IJ.GRAYSCALE);
            ci.show();
            imp.hide();

        **`setProp("HSB_Stack", "true")` at `:294` is on this method and on neither of its
        two siblings.** `convertToHSB32Hyperstack` does not write it and
        `ImageConverter.convertToHSB` does not either, so an 8-bit HSB *hyperstack* carries a
        property that an 8-bit HSB *stack* from the single-image path does not.
        """
        self._convert_to_hsb_hyperstack(thirty_two_bit=False)

    def convert_to_hsb32_hyperstack(self):
        """StackConverter.convertToHSB32Hyperstack, StackConverter.java:304-332.

        The float overload of `convertToHSBHyperstack`, using `getHSB32Stack` (`:316`) and
        without `setProp("HSB_Stack", "true")`, while keeping `"Converting to HSB: …"`
        (`:322`).
        """
        self._convert_to_hsb_hyperstack(thirty_two_bit=True)

    def convert_to_lab_hyperstack(self):
        """StackConverter.convertToLabHyperstack, StackConverter.java:336-341 — **and it
        is two guards with no body at all**.

            if (type!=ImagePlus.COLOR_RGB)
                throw new IllegalArgumentException("RGB stack required");
            if (imp!=null)
                throw new IllegalArgumentException("Stacks currently not supported");

        `imp` is the field this class's constructor assigned from its argument (`:16`), so
        the second test is **unconditionally true**. `Image ▸ Type ▸ Lab Stack` on a stack
        therefore always throws, RGB or not, and the two throws are indistinguishable
        downstream: `Converter.convert` catches `IllegalArgumentException` without reading
        its message and prints the same *Supported Conversions* dialog either way.

        **So this row is fully transcribed rather than partly**, which none of the other
        four refusing rows of `Image ▸ Type` is
        ([#365](https://github.com/aseeber/PyFiji/issues/365)). ij1 has no Lab-stack
        conversion for a stack to build, and its own comment says so in the message: *Stacks
        currently not supported*. The single-image path is a different method and does exist
        — `ImageConverter.convertToLab`, which needs `ColorSpaceConverter`.

        Both raises are here, in ij1's order, even though the first can never change the
        outcome: `PyFiji` reproducing only the second would give an RGB stack and an 8-bit
        stack the same message where ij1 gives them different ones, and a caller reading
        `str(exc)` — `tools/convert32_survey.py` reads exactly that column — would see one
        string for two facts.
        """
        if self.type != COLOR_RGB:                               # :337-338
            raise UnsupportedConversion("RGB stack required")
        # :339-340, and `imp` is never None: the constructor at `:16` assigned it and
        # `:19-20` already refused a one-slice image. Written as ij1's guarded raise rather
        # than as a bare one so that the reason a reader can check is the reason in the
        # source.
        if self.imp is not None:
            raise UnsupportedConversion("Stacks currently not supported")

    def convert_to_indexed_color(self, n_colors: int):
        """StackConverter.convertToIndexedColor, StackConverter.java:345-362.

            if (type!=ImagePlus.COLOR_RGB) throw new IllegalArgumentException("RGB stack required");
            ImageProcessor montage = new ColorProcessor(width*size, height);
            for (i) montage.insert(stack.getProcessor(i+1), i*width, 0);
            MedianCut mc = new MedianCut((ColorProcessor)montage);
            montage = mc.convertToByte(nColors);
            for (i) { montage.setRoi(i*width, 0, width, height); stack2.addSlice(null, montage.crop()); }
            imp.setStack(null, stack2);
            imp.setTypeToColor256();

        **The body quantises the whole stack as one image**: every slice is pasted side by
        side into a `width*size` wide montage, `MedianCut` is run once over that, and the
        result is cropped back into slices so all slices share one palette.
        """
        from pyfiji.ij1 import image_processor, image_stack, median_cut as median_cut_mod
        from pyfiji.ij1.image_processor import Plane
        from pyfiji.ij1.lut import Lut

        imp = self.imp
        if self.type != COLOR_RGB:                               # :346-347
            raise UnsupportedConversion("RGB stack required")
        width, height = imp.width, imp.height
        stack = image_stack.stack_of(imp)                        # :348
        size = stack.size()                                      # :349
        montage = Plane(
            np.zeros((height, width * size), dtype=np.uint32),
            COLOR_RGB,
        )                                                        # :350
        for i in range(size):                                    # :351-352
            montage = image_processor.insert(
                montage, stack.get_processor(i + 1), i * width, 0)
        mc = median_cut_mod.MedianCut(
            montage.pixels, width * size, height)                # :353
        pixels8, cm = mc.convert_to_byte(int(n_colors))          # :354
        montage8 = Plane(pixels8, GRAY8, palette=cm.palette)
        stack2 = image_stack.Stack(width, height, GRAY8,
                                   palette=cm.palette)           # :355
        for i in range(size):                                    # :356-359
            cropped = image_processor.crop(
                montage8, (i * width, 0, width, height))
            stack2.add_slice(cropped.pixels, None)
        image_stack.set_stack(imp, stack2)                       # :360
        imp.luts = [Lut(cm.palette) for _ in range(imp.n_channels)]
        imp.color_model = Lut(cm.palette)
        image_converter._reset_byte_range(imp)
        imp.set_type_to_color256()                               # :361
