"""TRANSCRIPTION — ij/plugin/filter/FFTFilter.java, whole, and `Process ▸ FFT ▸ Bandpass
Filter...`.

The row is [#414](https://github.com/aseeber/PyFiji/issues/414)'s. Findings:
`docs/wayfinder/fft-filter-rows.md`.

| ij1 | here |
| --- | --- |
| `setup(arg, imp)` `:39-54` | `FFTFilter.setup` |
| `run(ip)` `:56-59` | `FFTFilter.run` |
| `filter(ip)` `:61-149` | `FFTFilter.filter` |
| `showStatus(msg)` `:151-156` | `FFTFilter._show_status` |
| `tileMirror(ip,w,h,x,y)` `:158-213` | `FFTFilter.tile_mirror` |
| `filterLargeSmall(ip,…)` `:225-405` | `FFTFilter.filter_large_small` |
| `showBandpassDialog(imp)` `:407-439` | `FFTFilter.show_bandpass_dialog` |
| the ten statics `:23`, `:28-37` | the module constants below, and `reset()` |

**Seven methods, and the seven the class file declares.** The `statics` group of
`docs/wayfinder/fft-filter-reference.tsv` is `getDeclaredMethods()` sorted, one row each, and
it exists because the tuple this file carried from
[#352](https://github.com/aseeber/PyFiji/issues/352) until now — `NOT_TRANSCRIBED_HERE` —
listed **six names of which three were not methods of this class at all**: `showDialog`,
`setSignedDouble` and `makeFilter`. It also missed `filter`, `showStatus` and
`showBandpassDialog`, which are three of the four it was supposed to be about. Nothing read
it, so nothing could say; the reference now does, and `tests/test_fft_filter.py` asserts the
module's own method list against that group.

THE FIRST FLOAT PIXELS THIS PORT HAS PUT THROUGH `ij.process.FHT`, AND THE FIRST INVERSE
=========================================================================================

`ij1/fht.py` landed with #352 and is 922 lines of Fast Hartley transform. It has had exactly
one measured cell behind it since: `Process ▸ FFT ▸ FFT`'s `command-effects.tsv:316`, which
`tests/test_fft.py` compares digest for digest — and that cell is a **16×16 8-bit power
spectrum**, a log scale and a quadrant swap over a 64×64 transform. 256 grey levels, forward
only.

`fft-invariant-rows.md`'s *What is left* named the gap that leaves in as many words: whether
`makeSinCosTables`' tables agree with ij1's *entry for entry*, rather than agreeing after an
8-bit log scaling has quantised the difference away. And nothing had touched
`inverseTransform` at all — `Inverse FFT` refuses on an absent property and #352's own row
throws eleven statements above its first `transform()`.

Every `filter` row of this ticket's reference is a forward transform, a filter bank and an
inverse transform compared byte for byte at float precision, and they agree. The engine was
right; what is new is that something now says so without a log scale in between.

`Math.exp` IS THE SECOND LIBRARY CALL THIS TREE TRUSTS AFTER `Math.cos`
=======================================================================

`filterLargeSmall` calls `Math.exp` once per row, per column and per meeting point, narrows
each result to `float`, and multiplies the transform by the product. `fht.make_sin_cos_tables`
already rests on `math.cos` and `math.sin` agreeing with Java's after a `(float)` narrowing,
and its docstring calls that *"a tested fact rather than a guaranteed one"*. The same sentence
now covers `math.exp`, and it is tested by the same means: the `bank` group is
`filterLargeSmall` on its own over four transform sizes and eight parameter sets, and the
digest is of the whole mutated array rather than of a summary.

**The narrowing is what makes it hold.** A last-bit disagreement between two `exp`
implementations is a disagreement in the 53rd bit of a double, and `(float)` keeps 24 — so the
two agree unless the double result straddles a float rounding boundary. That is an argument
for why it is *likely*, not a proof, which is why the reference and not the argument is what
this file rests on.

THE ROW IS A FIXED POINT ON ANY FLAT REGION, AND THE REASON IS ONE INDEX NOBODY WRITES
=======================================================================================

`filterLargeSmall`'s loops start at `j=1` and `col=1`, and its three meeting points are
`maxN/2`, `rowmid` and `maxN/2+rowmid`. **Index 0 — the zero-frequency term — is never
touched.** A region whose pixels are all equal transforms to a single non-zero coefficient at
index 0, survives the filter bank untouched, and inverse-transforms back to itself: the
bandpass leaves the mean exactly where it found it.

Thirteen rows of the reference's `filter` group are `out_md5 == in_md5` for exactly that
reason, and the partition between them and their neighbours is the tail rather than the
transform. With `doScaling` **off** a flat region comes back bit-identical; with it **on** it
does not, because `ContrastEnhancer.stretchHistogram` is handed a zero-width range and the
narrowing then divides by it. So *"a bandpass filter does nothing to a flat image"* is true of
this class only when the autoscale checkbox is clear.

WHAT THE ROW REFUSES, AND IT IS THE ARM `FFTCustomFilter` REFUSES TOO
=====================================================================

24-bit. `:65` is `((ColorProcessor)ip2).getBrightness()` and `:137` is
`((ColorProcessor)ip).setBrightness((FloatProcessor)ip2)` — a pair `ij1/color_processor.py`
does not have. Named at both sites rather than guessed at, which is
`gel_analyzer.NOT_TRANSCRIBED`'s contract: the refusal is a mechanism, the label is built, and
the click runs on the other three depths. `fft_custom_filter` names the same absence at its
own two line numbers and the two entries are deliberately separate — one absence reached
through two classes is two citations, not one shared string.

`ip.snapshot()` AT `:135` AND `:144` IS NOT HERE, AND IT IS NOT THE RUNNER'S EITHER
====================================================================================

Exactly one of the two runs on every arm — `:135` on the 24-bit path and `:144` on the other
three — and both are ij1 filling the processor's own snapshot buffer so `Edit ▸ Undo` has
something to put back. ADR 0007 made `Plane` a frozen value with no snapshot field, so there
is nothing here to fill; `plugin_filter_runner` threads a snapshot through
`run(plane, *, roi, mask, snapshot)` for the filters that *read* one, and this class reads
neither. `unsharp_mask.sharpen_float` is the one that does read it, and its header is where
that arrangement is argued.

The consequence is stated rather than hidden: PyFiji's Undo for this row is whatever
`plugin_filter_runner` and `ij1/undo.py` provide, and it is not this class's two lines.

`displayFilter` IS BUILT AND THE REFERENCE REFUSES TO MEASURE IT
================================================================

`:400-404` shows an `ImagePlus("Filter", …)` when the static is set **and** `slice==1`. The
static is false until the dialog's third checkbox is ticked, so no measured cell reaches it —
and `tools/fft_filter_reference.js` never sets it true, because a reference that opened a
window would leave `fiji-locks.md`'s *neither* bucket, which is the whole basis of running it
unattended. It is transcribed anyway, because a row that answers a click has to answer the
click the checkbox makes; what the reference gives up is stated in its header rather than
left for a reader to notice.

Two things about that branch are readable without running it and are asserted in the test:
the guard is `slice==1` as well as the static, so a stack shows **one** filter window and not
one per slice; and what it shows is the `filter` array — the accumulated multiplier — and not
the transform, which is why `filterLargeSmall` maintains a second array it otherwise never
reads.

NOT TRANSCRIBED
===============

`IJ.debugMode`'s log line at `:161` — PyFiji has no `IJ.debugMode`, the line writes where
nothing else reads, and inventing the flag to keep a log statement would be a preference
nothing sets.

`Recorder` is absent from this class entirely, so unlike its two neighbours in this submenu
there is nothing to omit.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import (blitter, composite_image, contrast_enhancer, fht,
                        generic_dialog, image_plus, image_processor, plugin_filter,
                        shortfall)
from pyfiji.ij1.ij import IJ, URL2
from pyfiji.ij1.image_plus import COLOR_RGB

#: **The base class and not a subclass** — `fft.NotTranscribed`'s ruling and its reason:
#: `tests/test_refusal_hierarchy.py` keeps a closed list of the modules that narrow the
#: sentence, and what refuses here is a pair of methods on another class.
NotTranscribed = shortfall.NotTranscribed

#: `:23` — `private static int filterIndex = 1`. **Declared and read nowhere in the class**,
#: which the reference's `statics` group is what establishes: `getDeclaredMethods` gives the
#: seven method bodies and none of them names it. It is here so that group has a PyFiji side
#: to compare against, and `reset()` restores it, because a constant with no reader is exactly
#: the kind this repo has watched go stale. The live twin one class over is
#: `fft_custom_filter.FILTER_INDEX`, which chooses that row's filter image; this one chooses
#: nothing.
FILTER_INDEX = 1

#: `:28-29` — the two structure sizes, in **pixels of the original image**. `filter` turns
#: them into fractions of the transform at `:83-84`.
FILTER_LARGE_DIA = 40.0
FILTER_SMALL_DIA = 3.0

#: `:30-32` — the Choice and its remembered item. `choiceDia` is `choices[0]`, so the default
#: suppression is the **string** `"None"` and not a null.
CHOICE_INDEX = 0
CHOICES = ("None", "Horizontal", "Vertical")
CHOICE_DIA = CHOICES[0]

#: `:33` — *Tolerance of direction*, a percentage. `filter:69` turns it into `sharpness`, and
#: the two ends of its range are the two the reference drives: 0 % is the widest stripe filter
#: and 100 % makes `scaleStripes` zero, which erases a whole row and column of the transform
#: rather than tapering them.
TOLERANCE_DIA = 5.0

#: `:34-35` — the two autoscale checkboxes. `saturateDia` is only read when `doScalingDia` is
#: set (`:125`'s `saturate?1.0:0.0` is inside the `if (doScaling)`).
DO_SCALING_DIA = True
SATURATE_DIA = True

#: `:36-37` — both `false` by their declarations, with no initialiser. `displayFilter` opens a
#: window (`:403`) and `processStack` is what puts `DOES_STACKS` in the flag word (`:53`).
DISPLAY_FILTER = False
PROCESS_STACK = False


def reset():
    """Not ij1's — the ten statics above, restored. `fft.reset`'s contract.

    ij1 has no such method and needs none: a fresh JVM is a fresh set of class initialisers.
    A test process is not fresh, and #222's finding is that a static outliving the row that
    wrote it is a measurement of the previous click.
    """
    global FILTER_INDEX, FILTER_LARGE_DIA, FILTER_SMALL_DIA, CHOICE_INDEX, CHOICE_DIA
    global TOLERANCE_DIA, DO_SCALING_DIA, SATURATE_DIA, DISPLAY_FILTER, PROCESS_STACK
    FILTER_INDEX = 1
    FILTER_LARGE_DIA = 40.0
    FILTER_SMALL_DIA = 3.0
    CHOICE_INDEX = 0
    CHOICE_DIA = CHOICES[0]
    TOLERANCE_DIA = 5.0
    DO_SCALING_DIA = True
    SATURATE_DIA = True
    DISPLAY_FILTER = False
    PROCESS_STACK = False


#: The one absence on this row, phrased as the mechanism rather than as this class
#: (`gel_analyzer.NOT_TRANSCRIBED`'s contract). Not a `MENU_GAPS` value: the label is built
#: and this refuses on a pixel type, which is `fft_custom_filter`'s position one class over.
NOT_TRANSCRIBED = {
    "brightness": (
        "ColorProcessor.getBrightness and ColorProcessor.setBrightness, the pair ij1 "
        "filters a 24-bit image through -- filter:65 extracts the brightness plane and "
        "filter:137 writes the filtered floats back into the colour image "
        "(ColorProcessor.java's HSB round trip). ij1/color_processor.py has neither, and "
        "inventing one would decide the colour model's brightness definition from this row "
        "rather than from the class that owns it"),
}


def _refuse(key: str):
    """One raiser, so the two sites that reach the absent pair say the same sentence."""
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


#: `1` promoted to `float` in every `1 - x` of `filterLargeSmall`. A named constant because
#: numpy would otherwise widen the expression to `float64` at that operator and change the
#: rounding of everything downstream of it.
_ONE = np.float32(1.0)


def _expf(x):
    """`(float) Math.exp(double)` — the narrowing `filterLargeSmall` does eighteen times.

    The exponent arrives as a `float64` (Java: an `int` times a `double`), `exp` answers a
    `float64`, and the cast keeps 24 bits of it. Written once so that a reader looking for
    where the transform's precision is decided finds one function rather than eighteen casts.
    """
    return np.float32(np.exp(x))


class FFTFilter:
    """`ij.plugin.filter.FFTFilter`, FFTFilter.java:19-441. A `PlugInFilter`."""

    def __init__(self):
        #: `:21`. Assigned by `setup` and read twice by `filter` — `getTitle()` for the
        #: wrapper image `ContrastEnhancer` stretches and `getBitDepth()` for the narrowing.
        self.imp = None
        #: `:22`. Assigned by `setup:40` and read nowhere else, which is this class's second
        #: dead field after `filterIndex`. Kept because `setup` writes it.
        self.arg = None
        #: `:24`. `setup:45` reads the image's `"FHT"` property into it and `:46` tests it;
        #: nothing else in the class touches it.
        self.fht = None
        #: `:25`. `run:57` increments it and `filterLargeSmall:400` reads it, so the filter
        #: window appears on the first slice of a stack and no other.
        self.slice = 0
        #: `:26`. `setup:44` assigns it and `showStatus` and `showBandpassDialog` read it.
        self.stack_size = 1

    # -------------------------------------------------------------- the row's own
    def setup(self, arg, imp) -> int:
        """`setup(String,ImagePlus)`, :39-54 — **the dialog is inside `setup`**.

        The same shape as `FFTCustomFilter.setup` and for the same reason: a plain
        `PlugInFilter` has no `showDialog(imp, cmd, pfr)` for `PlugInFilterRunner` to call,
        and this class cannot say which images it handles until the user has answered
        *Process entire stack* — `processStack` is what puts `DOES_STACKS` in the returned
        flag word (`:53`). `binary-rows.md` §2 is where the opposite arrangement is drawn.

        **The `getProperty("FHT")` guard is the mirror of `FFTMath.doMath`'s.** That one
        *wants* a frequency-domain image; this one refuses it, because everything below
        `filter` assumes it is being handed pixels rather than a transform. The property has
        exactly one writer in the pinned tree — `FFT.doForwardTransform:290` — which is what
        the reference's `guard` group records alongside the predicate itself.

        `stackSize` is read before the guard and the dialog, so an image that fails the guard
        still leaves the field set. Nothing reads it afterwards on that path; transcribed in
        ij1's order anyway.
        """
        self.arg = arg                                               # :40
        self.imp = imp                                               # :41
        if imp is None:                                              # :42-43
            IJ.no_image()
            return plugin_filter.DONE
        self.stack_size = imp.stack_size()                           # :44
        self.fht = imp.get_property("FHT")                           # :45
        if self.fht is not None:                                     # :46-49
            IJ.error("FFT Filter", "Spatial domain image required")
            return plugin_filter.DONE
        if not self.show_bandpass_dialog(imp):                       # :50-51
            return plugin_filter.DONE
        if PROCESS_STACK:                                            # :53
            return (plugin_filter.DOES_ALL + plugin_filter.DOES_STACKS
                    + plugin_filter.PARALLELIZE_STACKS)
        return plugin_filter.DOES_ALL

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, :56-59 — two statements.

            slice++;
            filter(ip);

        `mask` and `snapshot` are `plugin_filter_runner`'s keywords and both are **unread**,
        which is ij1's arrangement too: the flag word has neither `SUPPORTS_MASKING` nor
        `SNAPSHOT`, so the runner puts nothing back outside a shape and takes no copy.
        Accepted rather than omitted for the reason `gaussian_blur.run` gives — a filter that
        refused the keywords could not be clicked.

        `roi` is the one the runner does carry, and it is not decoration: `filter:67` reads
        the rectangle off the processor and every size below it follows from that rectangle
        rather than from the image.
        """
        self.slice += 1                                              # :57
        return self.filter(plane, roi=roi)                           # :58

    def filter(self, plane, roi=None):
        """`filter(ImageProcessor)`, :61-149 — the row, in eleven steps.

        Read as a pipeline: extract brightness if RGB, take the rectangle, pick a power of
        two at least 1.5× its longest side, mirror the rectangle into that square, transform,
        multiply by the filter bank, transform back, crop the square down to the rectangle,
        autoscale, narrow to the original depth, blit back at the rectangle's origin, and
        reset the range.

        **1.5×, not 1×** (`:75-80`), so a 32×24 selection transforms at 64×64 — the mirrored
        border is at least a quarter of the longest side on each side, which is what keeps
        the bank's ringing out of the cropped result. The comparison is against a `double`, so
        a longest side exactly 2/3 of a power of two still doubles.

        `Math.round((i-roiRect.width)/2.0)` is `floor(x+0.5)` in Java and is written that way
        here: Python's `round` is banker's rounding and would place an odd difference half a
        pixel the other way. `odd16` is the specimen that separates the two.

        **The bit depth that chooses the narrowing is the image's and not the plane's**
        (`:130`). They always agree on this path — the plane is the image's own processor —
        but `imp.getBitDepth()` is what ij1 wrote, and a transcription that read the plane
        would answer 32 for every arm the moment something handed this method a converted
        copy.

        `ip.resetMinAndMax()` at `:147` is the processor's in ij1 and the **image's** here:
        ADR 0007 put the display range on the `ImagePlus`, and `plugin_filter_runner`'s
        write-back carries pixels and not ranges. `image_calculator._apply_range` is the
        precedent and `fft_custom_filter.run` is the sibling. The returned plane has its own
        range cleared in the same statement, so the two objects cannot disagree about it.
        """
        ip2 = plane                                                  # :62
        if ip2.image_type == COLOR_RGB:                              # :63-66
            self._show_status("Extracting brightness")
            _refuse("brightness")
        roi_rect = image_processor.set_roi(ip2, roi)                 # :67
        max_n = max(roi_rect[2], roi_rect[3])                        # :68
        sharpness = (100.0 - TOLERANCE_DIA) / 100.0                  # :69
        do_scaling = DO_SCALING_DIA                                  # :70
        saturate = SATURATE_DIA                                      # :71
        IJ.show_progress_index(1, 20)                                # :73

        i = 2                                                        # :79
        while i < 1.5 * max_n:                                       # :80
            i *= 2
        filter_large = 2.0 * FILTER_LARGE_DIA / float(i)             # :83
        filter_small = 2.0 * FILTER_SMALL_DIA / float(i)             # :84

        fit_rect = (int(math.floor((i - roi_rect[2]) / 2.0 + 0.5)),   # :88
                    int(math.floor((i - roi_rect[3]) / 2.0 + 0.5)),   # :89
                    roi_rect[2], roi_rect[3])                         # :90-91

        self._show_status(f"Pad to {i}x{i}")                          # :95
        ip2 = self.tile_mirror(ip2, i, i, fit_rect[0], fit_rect[1],   # :96
                               roi=roi_rect)
        IJ.show_progress_index(2, 20)                                 # :97

        self._show_status(f"{i}x{i} forward transform")               # :100
        fht_obj = fht.FHT(ip2)                                        # :101
        fht_obj.set_show_progress(False)                              # :102
        fht_obj.transform()                                           # :103
        IJ.show_progress_index(9, 20)                                 # :104

        self._show_status("Filter in frequency domain")               # :108
        self.filter_large_small(fht_obj.plane, filter_large,          # :109
                                filter_small, CHOICE_INDEX, sharpness)
        IJ.show_progress_index(11, 20)                                # :111

        self._show_status("Inverse transform")                        # :114
        fht_obj.inverse_transform()                                   # :115
        IJ.show_progress_index(19, 20)                                # :116

        self._show_status("Crop and convert to original type")        # :120
        ip2 = image_processor.crop(fht_obj.plane, fit_rect)           # :121-122
        if do_scaling:                                                # :123
            imp2 = image_plus.ImagePlus.from_array(                   # :124
                self.imp.title + "-filtered", ip2.pixels,
                image_type=ip2.image_type)
            contrast_enhancer.ContrastEnhancer().stretch_histogram(   # :125
                imp2, 1.0 if saturate else 0.0)
            ip2 = imp2.processor()                                    # :126

        bit_depth = self.imp.bit_depth()                              # :130
        if bit_depth == 8:                                            # :132
            ip2 = image_processor.convert_to_byte(ip2, do_scaling)
        elif bit_depth == 16:                                         # :133
            ip2 = image_processor.convert_to_short(ip2, do_scaling)
        elif bit_depth == 24:                                         # :134-138
            # `:135`'s `ip.snapshot()` is the header's named absence.
            self._show_status("Setting brightness")
            _refuse("brightness")
        # `:139` — `case 32: break;`, a float image keeps the filtered floats as they are.

        if bit_depth != 24:                                           # :143
            # `:144`'s `ip.snapshot()` is the header's named absence.
            plane = image_processor.copy_bits(plane, ip2, roi_rect[0],  # :145
                                              roi_rect[1], blitter.COPY)
        if self.imp is not None:                                      # :147
            self.imp.reset_min_and_max()
        # The other half of `:147`: ADR 0007 splits one `resetMinAndMax` between the image's
        # LUT and the returned plane's own `dmin`/`dmax`, so both are cleared here.
        plane = plane.like(plane.pixels, dmin=None, dmax=None)
        IJ.show_progress_index(20, 20)                                # :148
        return plane

    def _show_status(self, msg: str) -> None:
        """`showStatus`, :151-156 — and the condition is **both** clauses.

            if (stackSize>1 && processStack)

        `FFTCustomFilter.showStatus` tests only the first, so the two classes disagree about
        what a one-slice-at-a-time click on a stack says: this one keeps the pipeline message
        and that one replaces it with a counter. Transcribed as each spells it.
        """
        if self.stack_size > 1 and PROCESS_STACK:                     # :152-153
            IJ.show_status(f"FFT Filter: {self.slice}/{self.stack_size}")
        else:                                                         # :154-155
            IJ.show_status(msg)

    def tile_mirror(self, ip, width: int, height: int, x: int, y: int, roi=None):
        """`tileMirror(ImageProcessor,int,int,int,int)`, FFTFilter.java:158-213.

        ij1's own comment: *"Puts ImageProcessor (ROI) into a new ImageProcessor of size
        width x height y at position (x,y). The image is mirrored around its edges to avoid
        wrap around effects of the FFT."*

        **`roi` is not a parameter of ij1's method and is one here.** `:169` is `ip.crop()`,
        which reads the rectangle off the processor — so the tile is the *selection* and not
        the image whenever a selection exists. ADR 0007's `Plane` has no ROI field, so the
        rectangle is passed, exactly as `image_processor.crop` takes one; `None` is the whole
        plane, which is what an unselected image gives ij1.

        `fft_custom_filter.new_fht` calls this method **without** a rectangle, and that is
        faithful only for an image with no selection — which is every image its own row can
        reach, because `FFTCustomFilter`'s measured cell stops in `getFilter` eleven
        statements earlier. It is written down here rather than left for the day that row
        opens: ij1's `newFHT` computes its square from `ip.getWidth()` and its tile from
        `ip.crop()`, so with a selection the two disagree in ij1 too.

        **`(i1%2) > 0.5` is an integer remainder compared against a double** (`:180`,
        `:182`), which is ij1 writing `i1` odd the long way; `i1` is non-negative here, so
        `i1 % 2` is 0 or 1 and the test is `== 1`. Transcribed as ij1 spells it, because a
        reader who simplifies it to `i1 & 1` has to satisfy themselves about the sign first
        and this is where that argument lives.

        **The four loops are one loop over the four parities of `(i, j)`**, and the flips
        between them are cumulative rather than absolute: `ip2` is flipped horizontally
        before the second group, vertically before the third, and horizontally again before
        the fourth — so the fourth group sees a vertically-flipped-only copy, which is the
        reflection an odd `j` with an even `i` needs. Writing them as one loop with a
        computed reflection would be a different program with the same output, and the
        flips-as-state form is what the citations point at.

        **`IJ.error` here takes one argument** (`:163`), which is the overload that aborts
        the macro itself off any thread not named `...JavaScript` — `ij.py`'s `error` and
        #351's reading. So a caller that hands this method an out-of-bounds origin does not
        get the `None` the signature promises; it gets a cancelled macro. Both halves are
        transcribed and `tests/test_fft_invariant_rows.py` §7 drives the guard.

        `IJ.debugMode`'s log line at `:161` is omitted: PyFiji has no `IJ.debugMode`, the
        line writes nothing anywhere else reads, and inventing the flag to keep a log
        statement would be a preference nothing sets.
        """
        if x < 0 or x > (width - 1) or y < 0 or y > (height - 1):   # :162
            IJ.error("Image to be tiled is out of bounds.")          # :163
            return None                                              # :164
        ipout = ip.create_processor(width, height)                   # :167
        ip2 = image_processor.crop(ip, roi)                          # :169
        w2 = ip2.width                                               # :170
        h2 = ip2.height                                              # :171
        i1 = int(math.ceil(x / float(w2)))                           # :174
        i2 = int(math.ceil((width - x) / float(w2)))                 # :175
        j1 = int(math.ceil(y / float(h2)))                           # :176
        j2 = int(math.ceil((height - y) / float(h2)))                # :177
        if (i1 % 2) > 0.5:                                           # :180-181
            image_processor.flip_horizontal(ip2)
        if (j1 % 2) > 0.5:                                           # :182-183
            image_processor.flip_vertical(ip2)
        for i in range(-i1, i2, 2):                                  # :185-189
            for j in range(-j1, j2, 2):
                image_processor.insert(ipout, ip2, x - i * w2, y - j * h2)
        image_processor.flip_horizontal(ip2)                         # :191
        for i in range(-i1 + 1, i2, 2):                              # :192-196
            for j in range(-j1, j2, 2):
                image_processor.insert(ipout, ip2, x - i * w2, y - j * h2)
        image_processor.flip_vertical(ip2)                           # :198
        for i in range(-i1 + 1, i2, 2):                              # :199-203
            for j in range(-j1 + 1, j2, 2):
                image_processor.insert(ipout, ip2, x - i * w2, y - j * h2)
        image_processor.flip_horizontal(ip2)                         # :205
        for i in range(-i1, i2, 2):                                  # :206-210
            for j in range(-j1 + 1, j2, 2):
                image_processor.insert(ipout, ip2, x - i * w2, y - j * h2)
        return ipout                                                 # :212

    def filter_large_small(self, plane, filter_large, filter_small,
                           stripes_hor_vert: int, scale_stripes) -> None:
        """`filterLargeSmall`, :225-405 — the filter bank, and the whole of this row's
        arithmetic.

        ij1's own comment:

            filterLarge: down to which size are large structures suppressed?
            filterSmall: up to which size are small structures suppressed?
            filterLarge and filterSmall are given as fraction of the image size
                        in the original (untransformed) image.
            stripesHorVert: filter out: 0) nothing more  1) horizontal  2) vertical stripes
                        (i.e. frequencies with x=0 / y=0)
            scaleStripes: width of the stripe filter, same unit as filterLarge

        **A flat index and a 2-D array.** ij1 takes `(float[])ip.getPixels()` and addresses it
        as `fht[col + row]` where `row = j*maxN`; a `Plane`'s pixels are 2-D and C-contiguous,
        so that pair is `[j, col]` and the four corner writes are `[j, col]`, `[maxN-j, col]`,
        `[j, maxN-col]` and `[maxN-j, maxN-col]`. The four index sets are disjoint for
        `1 <= j, col < maxN/2`, which is what lets the multiply be one vectorised statement
        per corner rather than a loop.

        **`scaleStripes` is squared onto its own parameter** (`:251`), so the name means two
        different things above and below that line. Kept as ij1 spells it.

        **The band factor is four `float` operations in a fixed order** (`:267`):

            factor = (1 - rowFactLarge*colFactLarge) * rowFactSmall*colFactSmall;

        every operand a `float`, `1` promoted, and left-associative — so the product rounds
        four times and not once. `_ONE` exists because numpy would widen `1 - x` to `float64`
        at that operator and change every rounding after it.

        **Two of the four re-assignments are dead and two are not, and they look identical.**
        `:315-316` recompute `rowFactLarge`/`rowFactSmall` from `(maxN/2)²` — the values
        `:286-287` already left in them, since nothing between the two writes either — so those
        two are dead. `:358-359` recompute `colFactLarge`/`colFactSmall` from the same
        `(maxN/2)²`, and those are **live**: the last assignment to them was `:319-320` inside
        the preceding loop, with a per-column argument. Both pairs are kept and spelled here
        (`row_large`/`row_small` from the meeting point's, `col_large_m`/`col_small_m` likewise)
        because a reader diffing the two files will look for them, and because the pair that
        matters is the one that is easiest to delete by mistake.

        **Index 0 is never written.** No loop starts below 1 and no meeting point is 0, so the
        zero-frequency term of the transform passes through untouched — see the header for
        what that makes the row on a flat region.

        The `filter` array (`:230-232`) is multiplied in step with the transform and read by
        nothing unless `displayFilter` is set. Built unconditionally, as ij1 builds it.
        """
        max_n = plane.width                                           # :227
        fht_px = plane.pixels                                         # :229
        flt = np.ones((max_n, max_n), dtype=np.float32)               # :230-232

        scale_large = filter_large * filter_large                     # :249
        scale_small = filter_small * filter_small                     # :250
        scale_stripes = scale_stripes * scale_stripes                 # :251

        half = max_n // 2
        js = np.arange(1, half, dtype=np.int64)                       # :255
        cols = np.arange(1, half, dtype=np.int64)                     # :263
        backcols = max_n - cols                                       # :264
        backrows = max_n - js                                         # :257

        if js.size:
            row_fact_large = _expf(-(js * js) * scale_large)[:, None]  # :258
            row_fact_small = _expf(-(js * js) * scale_small)[:, None]  # :259
            col_fact_large = _expf(-(cols * cols) * scale_large)[None, :]   # :265
            col_fact_small = _expf(-(cols * cols) * scale_small)[None, :]   # :266
            factor = ((_ONE - row_fact_large * col_fact_large)         # :267
                      * row_fact_small * col_fact_small)
            if stripes_hor_vert == 1:                                  # :269
                factor = factor * (_ONE - _expf(-(cols * cols)
                                                * scale_stripes)[None, :])
            elif stripes_hor_vert == 2:                                # :270
                factor = factor * (_ONE - _expf(-(js * js)
                                                * scale_stripes)[:, None])
            for arr in (fht_px, flt):                                  # :273-280
                arr[np.ix_(js, cols)] *= factor
                arr[np.ix_(backrows, cols)] *= factor
                arr[np.ix_(js, backcols)] *= factor
                arr[np.ix_(backrows, backcols)] *= factor

        # `:284-295` — the three meeting points (maxN/2,0), (0,maxN/2) and (maxN/2,maxN/2).
        # `rowmid = maxN * (maxN/2)` is the flat offset of row `maxN/2`, so the three flat
        # indices `maxN/2`, `rowmid` and `maxN/2 + rowmid` are `[0, half]`, `[half, 0]` and
        # `[half, half]`.
        row_large_m = _expf(-float(half * half) * scale_large)         # :286
        row_small_m = _expf(-float(half * half) * scale_small)         # :287
        fact_stripes = _expf(-float(half * half) * scale_stripes)      # :288
        for arr in (fht_px, flt):                                      # :290-295
            arr[0, half] *= (_ONE - row_large_m) * row_small_m
            arr[half, 0] *= (_ONE - row_large_m) * row_small_m
            arr[half, half] *= ((_ONE - row_large_m * row_large_m)
                                * row_small_m * row_small_m)
        if stripes_hor_vert == 1:                                      # :298-304
            for arr in (fht_px, flt):
                arr[0, half] *= (_ONE - fact_stripes)
                arr[half, 0] = 0
                arr[half, half] *= (_ONE - fact_stripes)
        elif stripes_hor_vert == 2:                                    # :305-311
            for arr in (fht_px, flt):
                arr[0, half] = 0
                arr[half, 0] *= (_ONE - fact_stripes)
                arr[half, half] *= (_ONE - fact_stripes)

        # `:314-355` — along row 0 and row maxN/2. `rowFactLarge`/`rowFactSmall` are
        # reassigned at `:315-316` with the values they already hold.
        if cols.size:
            row_large = row_large_m                                    # :315
            row_small = row_small_m                                    # :316
            col_large = _expf(-(cols * cols) * scale_large)             # :319
            col_small = _expf(-(cols * cols) * scale_small)             # :320
            band0 = (_ONE - col_large) * col_small
            bandmid = ((_ONE - col_large * row_large) * col_small * row_small)
            if stripes_hor_vert == 0:                                   # :323-332
                for arr in (fht_px, flt):
                    arr[0, cols] *= band0
                    arr[0, backcols] *= band0
                    arr[half, cols] *= bandmid
                    arr[half, backcols] *= bandmid
            elif stripes_hor_vert == 1:                                 # :333-343
                stripe = _ONE - _expf(-(cols * cols) * scale_stripes)    # :334
                for arr in (fht_px, flt):
                    arr[0, cols] *= band0 * stripe
                    arr[0, backcols] *= band0 * stripe
                    arr[half, cols] *= bandmid * stripe
                    arr[half, backcols] *= bandmid * stripe
            else:                                                       # :344-353
                stripe = _ONE - fact_stripes                            # :345
                for arr in (fht_px, flt):
                    arr[0, cols] = 0
                    arr[0, backcols] = 0
                    arr[half, cols] *= bandmid * stripe
                    arr[half, backcols] *= bandmid * stripe

        # `:357-399` — along column 0 and column maxN/2, the transpose of the block above
        # with `case 1` and `case 2` exchanged.
        if js.size:
            col_large_m = row_large_m                                   # :358
            col_small_m = row_small_m                                   # :359
            row_large2 = _expf(-(js * js) * scale_large)                 # :363
            row_small2 = _expf(-(js * js) * scale_small)                 # :364
            band0 = (_ONE - row_large2) * row_small2
            bandmid = ((_ONE - row_large2 * col_large_m)
                       * row_small2 * col_small_m)
            if stripes_hor_vert == 0:                                   # :367-376
                for arr in (fht_px, flt):
                    arr[js, 0] *= band0
                    arr[backrows, 0] *= band0
                    arr[js, half] *= bandmid
                    arr[backrows, half] *= bandmid
            elif stripes_hor_vert == 1:                                 # :377-387
                stripe = _ONE - fact_stripes                            # :378
                for arr in (fht_px, flt):
                    arr[js, 0] = 0
                    arr[backrows, 0] = 0
                    arr[js, half] *= bandmid * stripe
                    arr[backrows, half] *= bandmid * stripe
            else:                                                       # :388-397
                stripe = _ONE - _expf(-(js * js) * scale_stripes)        # :389
                for arr in (fht_px, flt):
                    arr[js, 0] *= band0 * stripe
                    arr[backrows, 0] *= band0 * stripe
                    arr[js, half] *= bandmid * stripe
                    arr[backrows, half] *= bandmid * stripe

        if DISPLAY_FILTER and self.slice == 1:                          # :400
            f = fht.FHT(image_processor.Plane(flt, image_processor.GRAY32))   # :401
            f.swap_quadrants()                                          # :402
            image_plus.ImagePlus.from_array("Filter", f.plane.pixels,   # :403
                                            image_type=image_processor.GRAY32).show()

    def show_bandpass_dialog(self, imp) -> bool:
        """`showBandpassDialog`, :407-439 — eight widgets, and one of them is conditional.

        **`processStack` is forced true for a composite image before a widget is built**
        (`:408-409`), so the checkbox the user then sees is already ticked and a composite is
        filtered whole whatever they do about the rest of the dialog. It is the only place in
        this class a *display mode* changes what the filter does.

        `addNumericField(label, default, 0, 4, "pixels")` is the five-argument overload, so
        the two structure sizes get 4-column fields and a units label; *Tolerance of
        direction* gets 2 and a `%`. `generic_dialog.add_numeric_field`'s `columns -= 2` is
        ADR 0001's, and the measured widths follow from the reduced count.

        **The underscores in the first two labels are ij1's macro-key trick**, not a typo:
        `GenericDialog.java:156-158` strips `_` for display and `Macro.getValue` matches on
        the stripped key's first word, so *"Filter_large structures down to"* draws as
        *"Filter large structures down to"* and records as `filter_large=`. Two labels that
        both began *"Filter"* would otherwise have collided on one macro key.

        The read-back order at `:428-437` is the build order, which is what `GenericDialog`'s
        cursor contract requires; the conditional checkbox is read under the same condition it
        was added under, so a stack and a single image walk different cursors and both are
        correct.
        """
        global FILTER_LARGE_DIA, FILTER_SMALL_DIA, CHOICE_INDEX, CHOICE_DIA
        global TOLERANCE_DIA, DO_SCALING_DIA, SATURATE_DIA, DISPLAY_FILTER, PROCESS_STACK

        if _composite_mode(imp) == composite_image.COMPOSITE:          # :408-409
            PROCESS_STACK = True
        gd = generic_dialog.GenericDialog("FFT Bandpass Filter")       # :410
        gd.add_numeric_field("Filter_large structures down to",        # :411
                             FILTER_LARGE_DIA, 0, 4, "pixels")
        gd.add_numeric_field("Filter_small structures up to",          # :412
                             FILTER_SMALL_DIA, 0, 4, "pixels")
        gd.add_choice("Suppress stripes:", list(CHOICES), CHOICE_DIA)   # :413
        gd.add_numeric_field("Tolerance of direction:",                 # :414
                             TOLERANCE_DIA, 0, 2, "%")
        gd.add_checkbox("Autoscale after filtering", DO_SCALING_DIA)    # :415
        gd.add_checkbox("Saturate image when autoscaling", SATURATE_DIA)  # :416
        gd.add_checkbox("Display filter", DISPLAY_FILTER)               # :417
        if self.stack_size > 1:                                         # :418-419
            gd.add_checkbox("Process entire stack", PROCESS_STACK)
        gd.add_help(URL2 + "/docs/menus/process.html#fft-bandpass")     # :420
        gd.show_dialog()                                                # :421
        if gd.was_canceled:                                             # :422-423
            return False
        if gd.invalid_number:                                           # :424-427
            IJ.error("Error", "Invalid input number")
            return False
        FILTER_LARGE_DIA = gd.get_next_number()                         # :428
        FILTER_SMALL_DIA = gd.get_next_number()                         # :429
        CHOICE_INDEX = gd.get_next_choice_index()                       # :430
        CHOICE_DIA = CHOICES[CHOICE_INDEX]                              # :431
        TOLERANCE_DIA = gd.get_next_number()                            # :432
        DO_SCALING_DIA = gd.get_next_boolean()                          # :433
        SATURATE_DIA = gd.get_next_boolean()                            # :434
        DISPLAY_FILTER = gd.get_next_boolean()                          # :435
        if self.stack_size > 1:                                         # :436-437
            PROCESS_STACK = gd.get_next_boolean()
        return True                                                     # :438


def _composite_mode(imp) -> int:
    """`ImagePlus.getCompositeMode()`, ImagePlus.java:3113-3118.

        if (isComposite()) return ((CompositeImage)this).getMode();
        else return -1;

    **-1 and not 0 for a non-composite**, which matters wherever the test is
    `getCompositeMode()==IJ.COMPOSITE` and `IJ.COMPOSITE` is 1: a zero would be just as safe
    here and is not the value.

    A third spelling of two lines, and it is written down as one. `duplicator._composite_mode`
    and `overlay_commands`' inline pair at `:229-231` are the other two; ADR 0007 put the mode
    on the `ImagePlus` rather than on a `CompositeImage` subclass, so the method has no class
    of its own to live on and each caller has reached for it separately. Whoever gives it a
    home should retire all three together.

    **And the span is not the one the other two cite.** They say `:3585-3590`, which
    [#235](https://github.com/aseeber/PyFiji/issues/235) pinned as a disagreeing citation --
    `ImagePlus.java` is 3548 lines, so it is past the end -- and the three sites carrying it
    are that ticket's debt rather than this one's. Copying it here would have made a pinned
    debt grow, which `range_citations --check` said in as many words on the first run; the
    method is at `:3113-3118` and this file says so. The debt stays at three sites and is not
    this row's to discharge.
    """
    return imp.display_mode if imp.composite else -1


#: `IJ_Props.txt:316` `fft06` — one label, one class, no argument.
MENU_ROWS = {"Bandpass Filter...": ""}
MENU_COMMAND = FFTFilter
