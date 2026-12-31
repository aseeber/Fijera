"""TRANSCRIPTION — ij/plugin/filter/EDM.java, whole.

The four `Process ▸ Binary` rows `IJ_Props.txt:282-285` registers — `Distance Map`
(`edm`), `Ultimate Points` (`points`), `Watershed` (`watershed`) and `Voronoi`
(`voronoi`) — plus the three public methods other ij1 classes reach this one through.
Findings: `docs/wayfinder/edm-rows.md`
([#351](https://github.com/aseeber/PyFiji/issues/351)).

EVERY MEASURED CELL STOPPED ONE LINE INTO `setup`, AND THAT IS THE WHOLE OF THE ROWS'
REFERENCE
=========================================================================================

`docs/wayfinder/command-effects.tsv:292-295` records all four rows as `THREW` on **both**
specimens, with one log line each:

    log=(Fiji Is Just) ImageJ: 8-bit binary image (0 and 255) required.
    threw=java.lang.RuntimeException: Macro canceled

That is `EDM.java:130-133`, the third statement of `setup`, and it fires before
`showDialog`, before `imp.lock()`, before the snapshot and before `run` — the runner
returns at `PlugInFilterRunner.java:49` on the `DONE` flag. So the invariant tier's
evidence for these four rows says nothing at all about the EDM: specimen a is 8-bit but
carries a 51-199 threshold and intermediate greys, specimen b is 16-bit, and
`ip.isBinary()` (`byte_processor.is_binary`) is false for both — for the second one
without a pixel being read, because the base `isBinary` is a flat `return false`.

**This is `ij.plugin.FFT`'s shape** ([#324](https://github.com/aseeber/PyFiji/issues/324),
three of five rows never reaching the transform) with one difference that decides the
whole ticket: PyFiji *can* make an image that passes this guard. `Process ▸ Binary ▸ Make
Binary` and `Convert to Mask` are built (`thresholder.MENU_ROWS`), and they produce
exactly an 8-bit plane of 0 and 255. FFT's frequency-domain guard reads a property one
line of ij1 writes and PyFiji does not, so its far side is unreachable and naming it was
honest; this guard's far side is one click away, so the four rows are answered by
transcribing the class rather than by naming what is missing behind it.

THE ORACLE IS IN THE CLASS'S OWN JAVADOC, AND IT IS FALSIFIABLE WITHOUT A LAUNCH
================================================================================

`EDM.java:38-43` states the algorithm's error against the true Euclidean distance map:

    The algorithm provides a fast approximation of the EDM, with the deviation from a
    full calculation being between -0.09 and 0. The algorithm is exact for distances<13.
    For d>=13, deviations from the true result can occur, but are very rare: typically
    the fraction of pixels deviating from the exact result is in the 10^-5 range, with
    most deviations between -0.03 and -0.04.

An exact EDM is computable independently — for every foreground pixel, the minimum
distance to a background pixel, by brute force — so the sentence above is a **two-sided**
test of this transcription and not a claim to be taken on trust:

  * below distance 13 the two must agree **exactly**, which a broken transcription fails;
  * at and above 13 the deviation must be in `[-0.09, 0]` and must not be identically
    zero, which an *exact* distance transform written in place of this algorithm fails.

`tests/test_edm.py` asserts both directions, and the second one is the half that matters:
it is the assertion that says this file transcribes 8SSEDT and not `scipy`. The derived
figures on the specimens there — how many pixels deviate and by how much — are in
`docs/wayfinder/edm-rows.md` §2, with the command that re-derives them. **What is still
owed is a reading of ij1's own output** on those specimens; the guard means no committed
reference holds one, and `docs/wayfinder/find-maxima.md:221-223` asked for the same reading
in its own words for `MaximumFinder`'s sake.

WHAT MAKES THE OTHER THREE ROWS CHEAPER THAN `Distance Map`
===========================================================

`points`, `watershed` and `voronoi` are `MaximumFinder` applied to the EDM
(`EDM.java:27-28`), and that half was already here:
[#107](https://github.com/aseeber/PyFiji/issues/107) built `watershedSegment` and its nine
neighbours and threaded `isEDM` through every one of them. **The only route into that flag
was a title.** `MaximumFinder.run:226` infers it — `imp.bit_depth() == 32 and
imp.title.startswith("EDM of ")` — and `"EDM of "` is `TITLE_PREFIX[PROCESS_EDM]` below, a
string nothing in PyFiji wrote until this file. `maximum_finder.find_maxima(...,
is_edm=True)` here is the first call site that passes it as a fact rather than a guess about
a window's name. So the three `USES_MAX_FINDER` rows cost this file six lines each on top of
`make_float_edm`, and `#107`'s `edm32` specimen — hand-built on what
`find-maxima.md:161-165` records as *"a wrong belief about ij1's EDM"* — has a real
generator one module over.

FOUR ARMS OF THE CLASS ARE UNREACHABLE FROM A CLICK, AND ONE STATIC IS WHY
==========================================================================

`outputType` (`EDM.java:101`) is a private static that starts at `BYTE_OVERWRITE`, and
the whole `FLOAT`/`SHORT`/`BYTE` half of `run` plus all of `showOutput` hangs off it. Its
only two setters in the pinned tree are

    Binary.java:99         Process ▸ Binary ▸ Options...    (`ij.plugin.filter.Binary`)
    Selection.java:925     Edit ▸ Selection ▸ Make Band...  (`ij.plugin.Selection`)

and neither row is built — `Options...` is the fifth row of this submenu's backlog group
and `Make Band...` is [#293](https://github.com/aseeber/PyFiji/issues/293)'s. So a click
in PyFiji today always takes the `BYTE_OVERWRITE` arm. The other three arms are
transcribed and asserted through `set_output_type` directly, which is what the two absent
rows will drive when they arrive; the `outStack` half of them is transcribed and *not*
asserted, because it additionally needs `DOES_STACKS`, and `ij.setup_dialog` refuses the
one question that grants it.

**`Selection.makeBand` is the second reason to build rather than name.** It runs
`IJ.run(edm, "Distance Map", "")` (`Selection.java:926`) with `blackBackground` forced
false and the output type forced to `BYTE_OVERWRITE` around it — ij1 driving this row as a
subroutine. So `Make Band...` cannot work until `Distance Map` does, whatever else #293
pays for, and the same holds for `ij.plugin.RoiEnlarger`, which calls `make_float_edm` and
`to_edm` directly at four sites (`RoiEnlarger.java:161`, `:199`, `:239`, `:263`).

NOT TRANSCRIBED
===============

`byteFromFloat` (`EDM.java:395-404`) has no caller in the pinned tree, so it is absent rather
than kept as a stub — `gaussian_blur.run`'s ruling on ij1's unread `Rectangle roi`. What
`run`'s `BYTE_OVERWRITE` arm reaches instead is `image_processor.set_pixels`, which is a
transcription of the same rounding one class down: the `+0.5f` and the 0..255 clamp of
`byte_processor.set_pixels_from_float`.

`Thread.currentThread().isInterrupted()` (`:295`, `:308`) is the escape hatch a long EDM
is cancelled through, and PyFiji's threads are not interruptible; it is `_thread_interrupted`
below, a named false test rather than a deleted branch, so the `interrupted` field and the
`maxIp == null` arm above it stay reachable from a test.
"""
from __future__ import annotations

import os

import numpy as np

from pyfiji.ij1 import (
    blitter,
    float_processor,
    image_plus,
    image_processor,
    maximum_finder,
    plugin_filter,
    prefs,
)
from pyfiji.ij1.image_processor import Plane

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

#: `:57-63` — the four output types, and the first is *"overwrite current 8-bit image"*.
BYTE_OVERWRITE, BYTE, SHORT, FLOAT = 0, 1, 2, 3

#: `:65-71` — the three units of the old 16-bit EDM, *"for compatibility only"*. `ONE` is
#: the only one `make_16bit_edm` reads; `SQRT2` and `SQRT5` are what a caller of the old
#: method compared against and are kept because they are public API in the pinned jar.
ONE, SQRT2, SQRT5 = 41, 58, 92

#: `:87` — `EDM = 0, WATERSHED = 1, UEP = 2, VORONOI = 3`. The first is `PROCESS_EDM` here
#: because ij1 gives the constant and the class the same name and Python cannot; nothing
#: else about the four is renamed, and the three tables below are indexed by them.
PROCESS_EDM, WATERSHED, UEP, VORONOI = 0, 1, 2, 3

#: `:89-96` — the three per-`processType` tables, verbatim.
USES_MAX_FINDER = (False, True, True, True)
USES_WATERSHED = (False, True, False, True)
TITLE_PREFIX = ("EDM of ", None, "UEPs of ", "Voronoi of ")

#: `:97` — *"no nearest point in array of nearest points"*. A sentinel in the same `int`
#: as a packed `x | y<<16`, and it is `-1` rather than an out-of-range coordinate because
#: `minDist2` tests identity against it (`pDiag!=p0`, `pPrev!=pDiag`) and not a range.
NO_POINT = -1

#: `:98-99` — *"reasonable values are 0.3 ... 0.8; segmentation is more aggressive with
#: smaller values"*. The tolerance every `MaximumFinder` call below passes, and the reason
#: none of the three rows offers the *Prominence* field `Find Maxima...` does.
MAXFINDER_TOLERANCE = 0.5

#: `:277` — `makeFloatEDM`'s progress granularity, in image rows. An image shorter than
#: this gets `nProgressUpdates == 0` and therefore an addendum of zero, so every one of
#: its `addProgress` calls moves the bar by nothing; the calls still happen, and so does
#: the interruption test beside them.
PROGRESS_INTERVAL = 100

#: `Float.MAX_VALUE`, the fill `makeFloatEDM` gives every foreground pixel before the four
#: passes (`:281-282`). It is a *squared* distance at that point, which is why the value
#: has to be the largest finite float and not a plausible large number: any real squared
#: distance must compare below it.
FLOAT_MAX = np.float32(np.finfo(np.float32).max)

#: `Integer.MAX_VALUE`, the `yDist` that means *"edges are not background"* (`:284`) and
#: the `distSqr` `edmLine` starts each foreground pixel with (`:326`).
INT_MAX = 2 ** 31 - 1

#: The static of `:101`, and `docs/wayfinder/edm-rows.md` §4 is about it. Module-level rather
#: than a class attribute because it is `private static` — one value for the process, which
#: `Selection.makeBand:924-927` relies on by saving and restoring it around a run.
#:
#: **This comment used to say `BYTE_OVERWRITE` is the value every click sees, "because the two
#: rows that call `set_output_type` are both unbuilt", and
#: [#412](https://github.com/aseeber/PyFiji/issues/412) made half of that false.** The two
#: setters are still the only two (`Binary.java:99`, `Selection.java:925`) and `Make Band...`
#: is still unbuilt; `Process ▸ Binary ▸ Options...` is not, so a user who picks *32-bit* from
#: its *EDM output:* choice moves this static and makes three arms of `run` and all of
#: `showOutput` reachable from the menu. Nothing here changed and nothing in ij1 changed — a
#: different class's row was built three files away — which is exactly how a correctly
#: measured reading goes stale. `tests/test_edm.py` asserts the new shape in both directions.
#:
#: **What no *measurement* has reached is still `BYTE_OVERWRITE`.** Both of #412's reference
#: arms drove `Options...` under macro options, where `getNextChoiceIndex` answers the
#: choice's own default — which is `outputTypes[getOutputType()]`, the value already in force
#: — so the cell records this static going out and coming back unchanged.
_output_type = BYTE_OVERWRITE


def set_output_type(type_):
    """`setOutputType`, :441-446. Raises for anything outside the four.

        if (type<BYTE_OVERWRITE || type>FLOAT)
            throw new IllegalArgumentException("Invalid type: "+type);
    """
    global _output_type
    if type_ < BYTE_OVERWRITE or type_ > FLOAT:              # :443-444
        raise ValueError(f"Invalid type: {type_}")
    _output_type = type_


def get_output_type():
    """`getOutputType`, :449-451."""
    return _output_type


def _thread_interrupted():
    """`Thread.currentThread().isInterrupted()`, the test at `:295` and `:308`.

    ij1 checks it once every `PROGRESS_INTERVAL` rows so that a user's Escape can abandon
    an EDM of a large image; `makeFloatEDM` then returns null and `run` sets `interrupted`,
    which suppresses both the rest of the stack and `showOutput`.

    **False in PyFiji, and named rather than deleted.** Nothing here interrupts a thread:
    `IJ.escape_pressed` is the flag PyFiji's own long loops read (`rank_filters.run`), and
    it is not this one — ij1's EDM never asks it. Kept as a function so the null-return arm
    and `EDM.interrupted` are reachable from a test, which is `test_edm`'s
    `test_an_interrupted_pass_abandons_the_row_and_the_output`.
    """
    return False


_ORIG_THREAD_INTERRUPTED = _thread_interrupted


class EDM:
    """`ij.plugin.filter.EDM`, an `ExtendedPlugInFilter` over four arguments."""

    #: `:85` — `DOES_8G | PARALLELIZE_STACKS | FINAL_PROCESSING`, 98305. Three readings:
    #: only 8-bit grey is offered to the runner (`checkImagePlus` would refuse the rest,
    #: though `setup`'s own guard gets there first at `PlugInFilterRunner.java:48-50`);
    #: a stack may be filtered in parallel threads once `DOES_STACKS` is granted; and
    #: `setup` is called a second time with `"final"` when the run ends, which is the only
    #: route to `showOutput`.
    SETUP_FLAGS = (plugin_filter.DOES_8G | plugin_filter.PARALLELIZE_STACKS
                   | plugin_filter.FINAL_PROCESSING)

    def __init__(self):
        self.imp = None                 # `:73` the input
        self.out_imp = None             # `:74` the output, if a new window is wanted
        self.pfr = None                 # `:74` for `get_slice_number`
        #: `:75`'s `private String command; //for showing status` is **absent**: nothing in
        #: the class assigns it and nothing reads it, `showDialog`'s parameter of the same
        #: name included. `gaussian_blur.run`'s ruling on ij1's unread `Rectangle roi` —
        #: absent rather than kept as a stub, because a field a transcription assigns and
        #: ij1 does not is a state the two do not share.
        self.out_image_type = BYTE_OVERWRITE            # `:77`
        self.out_stack = None           # `:78`
        self.process_type = PROCESS_EDM  # `:79`, and Java's int default is the same 0
        #: `:80` — *"we use only one MaximumFinder (nice progress bar)"*. One instance per
        #: EDM instance, and `maximum_finder.MaximumFinder`'s own docstring says why that
        #: matters: a reused instance carries the previous call's coordinate list.
        self.max_finder = maximum_finder.MaximumFinder()
        self.progress_done = 0.0        # `:81`
        self.n_passes = 0               # `:82`
        self.interrupted = False        # `:83`
        self.background255 = False      # `:84`
        self.flags = self.SETUP_FLAGS   # `:85`

    # ------------------------------------------------------------ the row's own
    def setup(self, arg: str, imp) -> int:
        """`setup`, :106-140 — the argument dispatch, the guard, and the polarity.

        **The `final` arm is first and returns `DONE`** (`:107-110`), so the runner's
        second call at the end of the run reaches `showOutput` and nothing else.
        `FINAL_PROCESSING` is in `SETUP_FLAGS` unconditionally, so every one of the four
        rows takes that second call — including `Watershed`, whose `showOutput` does
        nothing because its output type is always `BYTE_OVERWRITE`.

        **`edm` matches no branch.** `:112-119` tests `watershed`, `points` and `voronoi`;
        `Distance Map`'s argument falls through and `processType` keeps the `0` Java gave
        it, which is `PROCESS_EDM`. So does an argument nobody registered, and so does the
        empty string the class comment at `:31` documents as EDM's own — the dispatch has no
        else arm at all, where `rank_filters.setup:103-105` answers a misspelled argument
        with an `IJ.error` and `DONE`.

        **`Watershed` is the only argument that reaches `KEEP_THRESHOLD`** (`:113-115`),
        and it needs it: `run`'s watershed arm sets a binary threshold at `:192` that the
        runner would otherwise clear two lines later
        (`PlugInFilterRunner.java:122-123`).

        **The output type is read once, here, and not for `watershed`** (`:121-125`).
        `NO_CHANGES` follows from it, so three of the four rows can be made not to write
        their image at all — see `docs/wayfinder/edm-rows.md` §4 for why no click does.

        **The guard, `:127-133`, and everything the reference recorded.**
        `ip.isBinary()` is `image_processor.is_binary`; the message is ij1's own and the
        abort is `IJ.error`'s. Two divergences from the recorded cell, both declared:
        PyFiji's log line is `<<error>> <msg>` where Fiji's is `(Fiji Is Just) ImageJ:
        <msg>` (the app name is `imagej-legacy`'s patch and is nowhere in the pinned
        tree), and `Macro canceled` is a thrown `RuntimeException` there and
        `macro.aborted()` here — `fft.py`'s ruling, same two.

        **`ip.resetRoi()` (`:134`) has no expression here and is not skipped.** ADR 0007
        keeps the roi on the `ImagePlus`, so a `Plane` has none to reset; what ij1's call
        buys is that `run` reads the whole image, and `run` below does exactly that — it
        takes the runner's `roi`/`mask` keywords and ignores them, which is the class
        comment at `:30`: *"Note: These functions do not take ROIs into account."*
        `test_edm` asserts the indifference on a specimen with a selection.

        **`background255` (`:136-137`) is a two-term disjunction over two independent
        facts**, and it is the same expression `ImageProcessor.setBinaryThreshold` uses
        (`image_plus.ImagePlus.set_binary_threshold`, `:823`). An inverted LUT and a black
        background cancel: with both or neither, the background is the 255 end.
        """
        from pyfiji.ij1.ij import IJ

        if arg == "final":                                   # :107-110
            self._show_output()
            return plugin_filter.DONE
        self.imp = imp                                       # :111
        if arg == "watershed":                               # :113-115
            self.process_type = WATERSHED
            self.flags += plugin_filter.KEEP_THRESHOLD
        elif arg == "points":                                # :116-117
            self.process_type = UEP
        elif arg == "voronoi":                               # :118-119
            self.process_type = VORONOI
        if self.process_type != WATERSHED:                   # :121-122
            self.out_image_type = _output_type
        if self.out_image_type != BYTE_OVERWRITE:            # :124-125
            self.flags |= plugin_filter.NO_CHANGES
        if imp is not None:                                  # :128
            plane = imp.processor()                          # :129
            if not image_processor.is_binary(plane):         # :130
                IJ.error("8-bit binary image (0 and 255) required.")   # :131
                return plugin_filter.DONE                    # :132
            inverted_lut = imp.is_inverted_lut()             # :136
            self.background255 = (                           # :137
                (inverted_lut and prefs.black_background())
                or (not inverted_lut and not prefs.black_background()))
        return self.flags                                    # :139

    def show_dialog(self, imp, command, pfr) -> int:
        """`showDialog`, :142-158 — **and EDM builds no dialog of its own**.

        Zero fields, no `GenericDialog`: the whole body is `IJ.setupDialog` plus the output
        stack a parallel run would write into. So `macro-fork.tsv:292-295`' attribution of
        these four rows to `structural:setup-dialog@EDM.showDialog:152` is exact — the fork
        is *Process all N images?* and nothing else — and it is also, on the measured
        specimens, an attribution to a line no run reached, because the guard in `setup`
        stopped all four one method earlier.

        A single-plane image never sees the question (`IJ.java:1256`); a stack raises by
        name from inside `ij.setup_dialog`, which is the arm three of #145's rows already
        refuse on and is not this class's to answer.

        **The `outStack` branch needs both halves of a condition PyFiji cannot reach
        together** (`:153-156`): `DOES_STACKS` comes only from the question above, and a
        non-`BYTE_OVERWRITE` output type only from the two unbuilt rows of §4. Transcribed
        and unasserted, deliberately.
        """
        from pyfiji.ij1.ij import setup_dialog

        self.pfr = pfr                                       # :147
        width, height = imp.width, imp.height                # :148-149
        self.flags = setup_dialog(imp, self.flags)           # :152
        if (self.flags & plugin_filter.DOES_STACKS) and self.out_image_type != BYTE_OVERWRITE:
            self.out_stack = np.zeros((imp.stack_size(), height, width),
                                     _OUT_DTYPE[self.out_image_type])   # :154
            self.max_finder.set_n_passes(imp.stack_size())   # :155
        return self.flags                                    # :157

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, :161-217 — one EDM and then one of five endings.

        `roi`, `mask` and `snapshot` are the runner's and every one of them is unread, per
        the class comment at `:30` and `setup`'s `resetRoi` at `:134`. `EDM` sets neither
        `SUPPORTS_MASKING` nor `SNAPSHOT`, so the runner asks nothing of them either.

        **The background value is the polarity flipped for one of the four rows**
        (`:166-168`): Voronoi is the EDM of the *background*, so it swaps which pixel value
        the distance is measured to. ij1 writes the 255 case as `(byte)255`, i.e. `-1` as a
        signed byte, and the javadoc at `:265` says so in as many words; a `uint8` plane
        compares against 255 and the two are the same test.

        **`nPasses = 0` for the two watershed rows** (`:169`) — *"watershed has its own
        progress bar"* — which is why `_add_progress` is a no-op for `Watershed` and
        `Voronoi` and moves the bar for `Distance Map` and `Ultimate Points`.

        **`resetMasked`'s third argument is the one asymmetry between UEP and Voronoi**
        (`:181`): the UEP output keeps the EDM value where the maxima are and zeroes the
        rest, and Voronoi keeps it where the *lines* are — one mask, two polarities, and
        the second is `-1` because `MaximumFinder`'s `SEGMENTED` output marks with 255.

        **Watershed is the only arm that writes the input through `copyBits`** (`:189-192`)
        rather than through `setPixels`, because what it has is already 8-bit: the
        segmented mask, inverted first if the background is the 255 end. The threshold it
        then sets is what `KEEP_THRESHOLD` protects.

        Returns the new plane for the two arms that overwrite, and `None` for the three
        output types that build a window instead — which is the runner's contract, and
        `NO_CHANGES` is set for exactly those (`setup:124-125`).
        """
        if self.interrupted:                                 # :162
            return plane
        _height, _width = plane.pixels.shape                 # :163-164
        if self.process_type == VORONOI:                     # :166-168
            background_value = 0 if self.background255 else 255
        else:
            background_value = 255 if self.background255 else 0
        if USES_WATERSHED[self.process_type]:                # :169
            self.n_passes = 0
        float_edm = self.make_float_edm(plane.pixels, background_value, False)   # :170
        if float_edm is None:                                # the `:295`/`:308` null
            self.interrupted = True
            return plane

        max_pixels = None
        if USES_MAX_FINDER[self.process_type]:               # :173
            if self.process_type == VORONOI:                 # :175
                float_edm = float_processor.multiply(float_edm, -1)
            max_output_type = (maximum_finder.SEGMENTED if USES_WATERSHED[self.process_type]
                               else maximum_finder.SINGLE_POINTS)      # :176
            is_edm = self.process_type != VORONOI            # :177
            max_pixels = self.max_finder.find_maxima(        # :178-179
                float_edm, MAXFINDER_TOLERANCE, False, maximum_finder.NO_THRESHOLD,
                max_output_type, False, is_edm)
            if max_pixels is None:                           # :180-182
                self.interrupted = True
                return plane
            elif self.process_type != WATERSHED:             # :183-186
                if self.process_type == VORONOI:
                    float_edm = float_processor.multiply(float_edm, -1)
                _reset_masked(float_edm, max_pixels,
                              255 if self.process_type == VORONOI else 0)

        out_plane = None
        if self.process_type == WATERSHED:                   # :190-193
            if self.background255:
                # `maxIp.invert()` — `ImageProcessor.invert` is `process(INVERT, 0)`, whose
                # byte table is `v = 255 - i` (`ImageProcessor.java:1035-1037`). Written
                # here rather than through `image_processor.process`, whose `INVERT` arm
                # refuses for want of a `Plane` caller; the operand is `find_maxima`'s bare
                # `uint8` array, which is `maximum_finder._inverted_copy`'s own reason.
                max_pixels = np.uint8(255) - max_pixels
            result = plane.like(plane.pixels.copy())
            image_processor.copy_bits(result, Plane(max_pixels, image_plus.GRAY8),
                                      0, 0, blitter.COPY)    # :191
            if self.imp is not None:
                # `ip.setBinaryThreshold()` (`:192`). ADR 0007 keeps the threshold on the
                # `ImagePlus`, so an API caller with `imp=None` cannot be given one — ij1
                # sets it on the processor and would. Named, not silent.
                self.imp.set_binary_threshold()
            return result
        if self.out_image_type == FLOAT:                     # :194-196
            out_plane = Plane(float_edm, image_plus.GRAY32)
        elif self.out_image_type == SHORT:                   # :197-200
            fp = image_processor.set_min_and_max(Plane(float_edm, image_plus.GRAY32),
                                                 0., 65535.)
            out_plane = image_processor.convert_to_short(fp, True)
        elif self.out_image_type == BYTE:                    # :201-204
            fp = image_processor.set_min_and_max(Plane(float_edm, image_plus.GRAY32),
                                                 0., 255.)
            out_plane = image_processor.convert_to_byte(fp, True)
        else:                                                # :205-208, BYTE_OVERWRITE
            result = plane.like(plane.pixels.copy())
            result = image_processor.set_pixels(result, 0,
                                                Plane(float_edm, image_plus.GRAY32))
            if Plane(float_edm, image_plus.GRAY32).range()[1] > 255.:   # :207
                # Otherwise the byte plane keeps the *float* EDM's range, which
                # `setPixels` just installed and which a distance over 255 makes absurd.
                result = image_processor.reset_min_and_max(result)
            return result

        if self.out_image_type != BYTE_OVERWRITE:            # :211-216
            if self.out_stack is None:
                self.out_imp = image_plus.ImagePlus.from_array(
                    TITLE_PREFIX[self.process_type] + self.imp.short_title(),
                    out_plane.pixels, image_type=out_plane.image_type)   # :213
            else:
                self.out_stack[self.pfr.get_slice_number() - 1] = out_plane.pixels  # :215
        return None

    def set_n_passes(self, n_passes: int) -> None:
        """`setNPasses`, :223-227 — and it forwards to the `MaximumFinder`.

            this.nPasses = nPasses;
            progressDone = 0;
            if (USES_MAX_FINDER[processType]) maxFinder.setNPasses(nPasses);

        So the three rows that find maxima report one bar between the two classes, which is
        `:80`'s *"we use only one MaximumFinder (nice progress bar)"* arriving at the only
        line that depends on it.
        """
        self.n_passes = n_passes                             # :224
        self.progress_done = 0.0                             # :225
        if USES_MAX_FINDER[self.process_type]:                # :226
            self.max_finder.set_n_passes(n_passes)

    # ------------------------------------------------------- the public methods
    def to_edm(self, plane):
        """`toEDM`, :234-237. *"Converts a binary image into a 8-bit grayscale EDM."*

            ip.setPixels(0, makeFloatEDM(ip, 0, false));
            ip.resetMinAndMax();

        **Not the same as the `Distance Map` row**, and the difference is the two things
        `run` does that this does not: no polarity (background is hard-coded 0, so an
        inverted LUT is ignored) and an unconditional `resetMinAndMax` where `run`'s
        `BYTE_OVERWRITE` arm resets only when the EDM exceeds 255.

        Two callers in the pinned tree, both `ij.plugin.RoiEnlarger` (`:239`, `:263`), and
        both unbuilt. Returns the new plane rather than mutating in place, which is
        `plugin_filter_runner`'s contract for every filter here.
        """
        result = plane.like(plane.pixels.copy())
        result = image_processor.set_pixels(
            result, 0, Plane(self.make_float_edm(plane.pixels, 0, False),
                             image_plus.GRAY32))             # :235
        return image_processor.reset_min_and_max(result)     # :236

    def to_watershed(self, plane):
        """`toWatershed`, :244-248 — **and `Blitter.AND`, not `COPY`**.

            FloatProcessor floatEdm = makeFloatEDM(ip, 0, false);
            ByteProcessor maxIp = maxFinder.findMaxima(floatEdm, MAXFINDER_TOLERANCE,
                    ImageProcessor.NO_THRESHOLD, MaximumFinder.SEGMENTED, false, true);
            if (maxIp != null) ip.copyBits(maxIp, 0, 0, Blitter.AND);

        The row's watershed arm copies the segmented mask over the image; this one ANDs it
        in, so a pixel already background stays background whatever the segmentation says.
        The polarity is hard-coded (background 0) as in `to_edm`, and the null test is the
        interruption arm rather than an error.

        No caller in the pinned tree — the `Watershed` row goes through `run` — and it is
        public API in the shipped jar, which is why it is here.
        """
        float_edm = self.make_float_edm(plane.pixels, 0, False)          # :245
        if float_edm is None:
            return plane.like(plane.pixels.copy())
        max_pixels = self.max_finder.find_maxima(            # :246-247
            float_edm, MAXFINDER_TOLERANCE, False, maximum_finder.NO_THRESHOLD,
            maximum_finder.SEGMENTED, False, True)
        result = plane.like(plane.pixels.copy())
        if max_pixels is not None:                           # :248
            image_processor.copy_bits(result, Plane(max_pixels, image_plus.GRAY8),
                                      0, 0, blitter.AND)
        return result

    def make_16bit_edm(self, plane):
        """`make16bitEDM`, :255-260 — *"For compatibility with previous versions"*.

            floatEdm.setMinAndMax(0, 65535./ONE);
            return (ShortProcessor)floatEdm.convertToShort(true);

        The unit is `ONE = 41`, so a distance of one pixel is 41 and the scaling divides
        65535 by it rather than by 65535: the conversion's window is `0 .. 1598.4`, which
        maps a distance of 1 onto 41 and saturates at 1598. `SQRT2 = 58` and `SQRT5 = 92`
        are the two values a caller of this method compared against and are the check on
        the arithmetic: `41*sqrt(2)` is 57.98 and `41*sqrt(5)` is 91.68, both of which the
        scaling rounds to ij1's constants. `test_edm` asserts exactly that.

        No caller in the pinned tree.
        """
        fp = image_processor.set_min_and_max(
            Plane(self.make_float_edm(plane.pixels, 0, False), image_plus.GRAY32),
            0, 65535. / ONE)                                 # :257
        return image_processor.convert_to_short(fp, True)    # :258

    def make_float_edm(self, pixels, background_value, edges_are_background):
        """`makeFloatEDM`, :271-315 — the 8SSEDT variant, four passes over two buffers.

        Leymarie & Levine's algorithm (`:35-37`) reduced to one array of *nearest
        background point so far* per image column, carried down the image and back up it:

            pass 1 & 2   increasing y, `edmLine` left-to-right then right-to-left
            pass 3 & 4   decreasing y, the same two

        Each pass proposes three candidate nearest points for a pixel — the one found for
        the same column on the previous line, the one found for the previous column on this
        line, and the diagonal between them — and keeps the smallest **squared** distance.
        `fPixels` therefore holds squared distances throughout, which is why the fill at
        `:281-282` is `Float.MAX_VALUE` and why the whole thing ends in one `fp.sqrt()`.

        **The two buffers are the two directions, and they are re-cleared between the pass
        pairs** (`:284-291`, `:299-303`): a left-to-right pass may not reuse the
        right-to-left pass's candidates, and a downward pass may not reuse an upward one's.

        `edgesAreBackground` is false at every call site in the pinned tree — `run`,
        `to_edm`, `to_watershed`, `make_16bit_edm` and both `RoiEnlarger` sites all pass
        `false` — and it is transcribed because it is public API and because it is the only
        thing `yDist` and `edmLine`'s `distSqr` are for. `test_edm` drives it directly.

        **The `int` arithmetic is the documented size limit.** `minDist2` sums two squared
        pixel offsets in a Java `int`, so a diagonal over `sqrt(2^31)` overflows, which is
        `:46`'s *"Maximum image diagonal for EDM: 46340 pixels (sqrt(2^31))"*. Python's
        integers do not overflow and no test image comes within three orders of magnitude of
        the bound, so the limit is recorded here rather than emulated.

        Returns a `(height, width)` float32 array — ij1's `FloatProcessor` without the
        wrapper, because `find_maxima` takes the array and `Plane` is what the two callers
        that need a processor build around it. `None` for the interrupted case.
        """
        values = np.ascontiguousarray(pixels)
        height, width = values.shape
        f_pixels = np.zeros((height, width), np.float32)      # :273, a new FloatProcessor
        n_progress_updates = height // PROGRESS_INTERVAL      # :278
        progress_addendum = 0.5 / n_progress_updates if n_progress_updates > 0 else 0.0

        f_pixels[values != background_value] = FLOAT_MAX       # :281-282
        if width == 0 or height == 0:
            return float_processor.process(f_pixels, image_processor.SQRT, 0).reshape(
                height, width)

        n_ticks = 2 * ((height - 1) // PROGRESS_INTERVAL + 1)
        ticks_done = 0

        if (
            _fijera_accel is not None
            and os.environ.get("FIJERA_NO_ACCEL") != "1"
            and _thread_interrupted is _ORIG_THREAD_INTERRUPTED
            and values.dtype == np.uint8
            # The native integer argument must preserve the byte comparison above.
            and 0 <= background_value <= 255
            and background_value == int(background_value)
        ):
            _fijera_accel.edm_float(
                values, f_pixels, int(background_value), bool(edges_are_background)
            )
            for _ in range(n_ticks):
                self._add_progress(progress_addendum)
            return f_pixels

        bg_mask = values == background_value
        has_bg = bool(bg_mask.any())
        has_fg = not bool(bg_mask.all())

        if not has_fg:
            # All background: f_pixels is already all 0.0; preserve progress/interruption ticks.
            while ticks_done < n_ticks:
                if _thread_interrupted():
                    return None
                self._add_progress(progress_addendum)
                ticks_done += 1
        elif not has_bg and not edges_are_background:
            # All foreground and edges are not background: every pixel stays INT_MAX.
            while ticks_done < n_ticks:
                if _thread_interrupted():
                    return None
                self._add_progress(progress_addendum)
                ticks_done += 1
            f_pixels.fill(np.float32(INT_MAX))
        elif width == 1:
            # 1-column image: exact 1D vertical passes (stride width-1 == 0 cannot be sliced).
            bg_1d = bg_mask[:, 0]
            f_1d = f_pixels[:, 0]
            for y_iter, is_down in ((range(height), True), (range(height - 1, -1, -1), False)):
                last_bg = -1
                for y in y_iter:
                    if bg_1d[y]:
                        last_bg = y
                    else:
                        d2 = INT_MAX
                        if edges_are_background:
                            y_dist = y + 1 if is_down else height - y
                            d2 = 1 if 1 < y_dist else y_dist * y_dist
                        if last_bg >= 0:
                            dy = y - last_bg
                            cand = dy * dy
                            if cand < d2:
                                d2 = cand
                        v = np.float32(d2)
                        if v < f_1d[y]:
                            f_1d[y] = v
                    if y % PROGRESS_INTERVAL == 0:
                        if _thread_interrupted():
                            return None
                        self._add_progress(progress_addendum)
        else:
            # Exact 4-pass anti-diagonal wavefront (:284-310).
            # In mirrored coordinates (r, c) for each of the four passes (Down L->R, Down R->L,
            # Up L->R, Up R->L), every pixel on anti-diagonal r + c == d depends strictly on
            # diagonals d - 1 (North=(r-1,c), West=(r,c-1)) and d - 2 (North-West=(r-1,c-1)),
            # giving the exact same dataflow graph and tie-breaking as IJ1's four edmLine passes
            # with zero sequential Python propagation loops.
            use_i32 = (width * width + height * height) < INT_MAX
            dt = np.int32 if use_i32 else np.int64
            int_max = dt(INT_MAX)
            no_pt = dt(-1)

            bg_flat = bg_mask.ravel()
            f_flat = f_pixels.ravel()
            n_diags = height + width - 1
            max_len = min(height, width)

            pr_d2 = np.full((4, height + 1), no_pt, dtype=dt)
            pc_d2 = np.full((4, height + 1), no_pt, dtype=dt)
            pr_d1 = np.full((4, height + 1), no_pt, dtype=dt)
            pc_d1 = np.full((4, height + 1), no_pt, dtype=dt)
            pr_cur = np.full((4, height + 1), no_pt, dtype=dt)
            pc_cur = np.full((4, height + 1), no_pt, dtype=dt)

            bg_buf = np.empty((4, max_len), dtype=bool)
            best_d2 = np.empty((4, max_len), dtype=dt)
            out_r = np.empty((4, max_len), dtype=dt)
            out_c = np.empty((4, max_len), dtype=dt)
            dr_buf = np.empty((4, max_len), dtype=dt)
            dc_buf = np.empty((4, max_len), dtype=dt)
            cand_d2 = np.empty((4, max_len), dtype=dt)
            m_buf = np.empty((4, max_len), dtype=bool)
            w_buf = np.empty((4, max_len), dtype=bool)
            f_cand = np.empty((4, max_len), dtype=np.float32)

            rs_all = np.arange(height, dtype=dt)
            cs_rev = np.arange(width - 1, -1, -1, dtype=dt)
            if edges_are_background:
                r1_sq_all = (rs_all + 1) * (rs_all + 1)
                c1_sq_rev = (cs_rev + 1) * (cs_rev + 1)
                ed_buf = np.empty(max_len, dtype=dt)

            step0 = width - 1
            step1 = width + 1
            hm1_w = (height - 1) * width
            wm1 = width - 1

            for d in range(n_diags):
                if ticks_done < n_ticks and d * n_ticks >= ticks_done * n_diags:
                    if _thread_interrupted():
                        return None
                    self._add_progress(progress_addendum)
                    ticks_done += 1

                r0 = 0 if d < width else d - width + 1
                r1 = height if d + 1 >= height else d + 1
                diag_len = r1 - r0
                c0 = d - r0
                c_rev_start = wm1 - c0

                s0 = r0 * width + c0
                bg_buf[0, :diag_len] = bg_flat[s0:s0 + diag_len * step0:step0]
                s1 = r0 * width + c_rev_start
                bg_buf[1, :diag_len] = bg_flat[s1:s1 + diag_len * step1:step1]
                s2 = hm1_w - r0 * width + c0
                e2 = s2 - diag_len * step1
                bg_buf[2, :diag_len] = bg_flat[s2:(None if e2 < 0 else e2):-step1]
                s3 = hm1_w - r0 * width + c_rev_start
                e3 = s3 - diag_len * step0
                bg_buf[3, :diag_len] = bg_flat[s3:(None if e3 < 0 else e3):-step0]

                r_vec = rs_all[r0:r1]
                c_vec = cs_rev[c_rev_start:c_rev_start + diag_len]

                bd = best_d2[:, :diag_len]
                or_ = out_r[:, :diag_len]
                oc_ = out_c[:, :diag_len]
                dr = dr_buf[:, :diag_len]
                dc = dc_buf[:, :diag_len]
                cd = cand_d2[:, :diag_len]
                m = m_buf[:, :diag_len]
                w = w_buf[:, :diag_len]
                bg = bg_buf[:, :diag_len]

                if edges_are_background:
                    ed = ed_buf[:diag_len]
                    np.minimum(r1_sq_all[r0:r1], c1_sq_rev[c_rev_start:c_rev_start + diag_len], out=ed)
                    bd[:] = ed
                else:
                    bd.fill(int_max)

                # 1. p0 = North (r - 1, c)
                p0_r = pr_d1[:, r0:r1]
                p0_c = pc_d1[:, r0:r1]
                np.copyto(or_, p0_r)
                np.copyto(oc_, p0_c)
                np.subtract(r_vec, p0_r, out=dr)
                np.subtract(c_vec, p0_c, out=dc)
                np.multiply(dr, dr, out=dr)
                np.multiply(dc, dc, out=dc)
                np.add(dr, dc, out=cd)
                np.greater_equal(p0_r, 0, out=m)
                np.less(cd, bd, out=w)
                w &= m
                np.copyto(bd, cd, where=w)

                # 2. p_diag = North-West (r - 1, c - 1)
                pd_r = pr_d2[:, r0:r1]
                pd_c = pc_d2[:, r0:r1]
                np.subtract(r_vec, pd_r, out=dr)
                np.subtract(c_vec, pd_c, out=dc)
                np.multiply(dr, dr, out=dr)
                np.multiply(dc, dc, out=dc)
                np.add(dr, dc, out=cd)
                np.greater_equal(pd_r, 0, out=m)
                np.less(cd, bd, out=w)
                w &= m
                np.copyto(or_, pd_r, where=w)
                np.copyto(oc_, pd_c, where=w)
                np.copyto(bd, cd, where=w)

                # 3. p_prev = West (r, c - 1)
                pp_r = pr_d1[:, r0 + 1:r1 + 1]
                pp_c = pc_d1[:, r0 + 1:r1 + 1]
                np.subtract(r_vec, pp_r, out=dr)
                np.subtract(c_vec, pp_c, out=dc)
                np.multiply(dr, dr, out=dr)
                np.multiply(dc, dc, out=dc)
                np.add(dr, dc, out=cd)
                np.greater_equal(pp_r, 0, out=m)
                np.less(cd, bd, out=w)
                w &= m
                np.copyto(or_, pp_r, where=w)
                np.copyto(oc_, pp_c, where=w)
                np.copyto(bd, cd, where=w)

                np.copyto(or_, r_vec, where=bg)
                np.copyto(oc_, c_vec, where=bg)

                if r0 > 0:
                    pr_cur[:, r0] = no_pt
                if r1 < height:
                    pr_cur[:, r1 + 1] = no_pt
                pr_cur[:, r0 + 1:r1 + 1] = or_
                pc_cur[:, r0 + 1:r1 + 1] = oc_

                fc = f_cand[:, :diag_len]
                fc[:] = bd
                sl0 = f_flat[s0:s0 + diag_len * step0:step0]
                np.minimum(sl0, fc[0], out=sl0)
                sl1 = f_flat[s1:s1 + diag_len * step1:step1]
                np.minimum(sl1, fc[1], out=sl1)
                sl2 = f_flat[s2:(None if e2 < 0 else e2):-step1]
                np.minimum(sl2, fc[2], out=sl2)
                sl3 = f_flat[s3:(None if e3 < 0 else e3):-step0]
                np.minimum(sl3, fc[3], out=sl3)

                pr_d2, pr_d1, pr_cur = pr_d1, pr_cur, pr_d2
                pc_d2, pc_d1, pc_cur = pc_d1, pc_cur, pc_d2

            while ticks_done < n_ticks:
                if _thread_interrupted():
                    return None
                self._add_progress(progress_addendum)
                ticks_done += 1

        del bg_mask

        # `fp.sqrt()` (`:313`) is `process(SQRT, 0)`, whose float arm widens to `double`,
        # calls `Math.sqrt` and narrows once — chunked by rows to avoid 4x full-frame float64 peak RAM.
        for y0 in range(0, height, 128):
            y1 = min(height, y0 + 128)
            f_pixels[y0:y1] = float_processor.process(
                f_pixels[y0:y1], image_processor.SQRT, 0
            ).reshape(y1 - y0, width)
        return f_pixels

    def _add_progress(self, delta_progress):
        """`addProgress`, :435-439. **`nPasses == 0` is the switch that turns the bar off.**

            if (nPasses == 0) return;
            progressDone += deltaProgress;
            IJ.showProgress(progressDone/nPasses);

        So an EDM run with no `setNPasses` call, and every `Watershed` or `Voronoi` run
        (`run:169`), reports nothing at all — and `IJ.showProgress` is reached rather than
        recorded locally, because `IJ` already records it and a second store is how the two
        drift.
        """
        from pyfiji.ij1.ij import IJ

        if self.n_passes == 0:                               # :436
            return
        self.progress_done += delta_progress                 # :437
        IJ.show_progress(self.progress_done / self.n_passes)  # :438

    def _show_output(self):
        """`showOutput`, :416-432 — the second `setup` call's whole body.

            if (interrupted) return;
            if (outStack!=null) { ...a new ImagePlus over the stack, dimensions, labels... }
            if (outImageType != BYTE_OVERWRITE) {
                ImageProcessor ip = outImp.getProcessor();
                if (!Prefs.blackBackground) ip.invertLut();
                ip.resetMinAndMax();
                outImp.show();
            }

        **For a click this is a no-op**, because `outImageType` is `BYTE_OVERWRITE` (§4 of
        `docs/wayfinder/edm-rows.md`) — the row has already written its own image and there
        is nothing to show. The `invertLut` is the same convention `MaximumFinder`'s output
        follows and both LUT stores are written for ADR 0007 §2's reason.

        The `outStack` half needs `DOES_STACKS`, which `ij.setup_dialog` refuses; it is
        transcribed and unasserted.
        """
        from pyfiji.ij1 import lut

        if self.interrupted:                                 # :417
            return
        if self.out_stack is not None:                       # :418-424
            self.out_imp = image_plus.ImagePlus(
                TITLE_PREFIX[self.process_type] + self.imp.short_title(),
                image_plus.ArrayPlanes(self.out_stack))
            d = self.imp.dimensions()                        # :420
            self.out_imp.set_dimensions(d[2], d[3], d[4])    # :421
            for i in range(1, self.imp.stack_size() + 1):    # :422-423
                self.out_imp.slice_labels[i - 1] = self.imp.slice_label(i)
        if self.out_image_type != BYTE_OVERWRITE:            # :425-431
            if not prefs.black_background():                 # :427
                inverted = lut.inverting()
                self.out_imp.luts[0] = inverted
                self.out_imp.color_model = inverted
            self.out_imp.reset_display_range()               # :429
            self.out_imp.show()                              # :430


def _edm_line(b_pixels, f_pixels, point_bufs, width, offset, y, background_value, y_dist):
    """`edmLine`, :318-356 — *"Handle a line; two passes: left-to-right and right-to-left"*.

    One line of the image, twice, against a different buffer each way. Three things in it
    are easy to get wrong and each has a test:

      * **`pNextDiag` is read before `points[x]` is written** (`:328`, `:347`), so the
        diagonal a pixel sees is the *previous line's* answer for the previous column and
        not this line's. Dropping that one line makes the transform wrong only for pixels
        whose nearest background point is diagonal, which is most of them.
      * **A background pixel writes its own coordinates and computes no distance**
        (`:330-331`), and `f_pixels` already holds 0 there from the fill.
      * **`offset--` between the passes** (`:340`), because the loop that ran to `width`
        left it one past the line's last pixel.

    `distSqr` is `Integer.MAX_VALUE` unless the edges are background, in which case it is
    the squared distance to the nearer of the two edges this pass can see (`:334-335`,
    `:351-352`) — the x-edge measured from this pass's direction, the y-edge in `y_dist`.
    ij1 computes the x term as `(x+1)` and `(width-x)`, so an edge pixel is at distance 1
    from outside the image and not 0.

    Mutates `f_pixels` and `point_bufs` in place, as ij1 does. Free function rather than a
    method because it reads no field of the instance, which is also why ij1 could
    parallelise stacks over it.
    """
    points = point_bufs[0]                                   # :319
    p_prev = NO_POINT                                        # :320
    p_diag = NO_POINT                                        # :321
    edges_are_background = y_dist != INT_MAX                 # :324
    dist_sqr = INT_MAX                                       # :325
    for x in range(width):                                   # :327
        p_next_diag = points[x]                              # :328
        if b_pixels[offset] == background_value:             # :329
            points[x] = x | y << 16                          # :330
        else:                                                # :331
            if edges_are_background:                         # :332-333
                dist_sqr = (x + 1) * (x + 1) if x + 1 < y_dist else y_dist * y_dist
            dist2 = _min_dist2(points, p_prev, p_diag, x, y, dist_sqr)   # :335
            if f_pixels[offset] > dist2:                     # :336
                f_pixels[offset] = dist2
        p_prev = points[x]                                   # :338
        p_diag = p_next_diag                                 # :339
        offset += 1
    offset -= 1                                              # :341
    points = point_bufs[1]                                   # :342
    p_prev = NO_POINT                                        # :343
    p_diag = NO_POINT                                        # :344
    for x in range(width - 1, -1, -1):                       # :346
        p_next_diag = points[x]                              # :347
        if b_pixels[offset] == background_value:             # :348
            points[x] = x | y << 16                          # :349
        else:                                                # :350
            if edges_are_background:                         # :351-352
                dist_sqr = ((width - x) * (width - x)
                            if width - x < y_dist else y_dist * y_dist)
            dist2 = _min_dist2(points, p_prev, p_diag, x, y, dist_sqr)   # :353
            if f_pixels[offset] > dist2:                     # :354
                f_pixels[offset] = dist2
        p_prev = points[x]                                   # :356
        p_diag = p_next_diag
        offset -= 1


def _min_dist2(points, p_prev, p_diag, x, y, dist_sqr):
    """`minDist2`, :365-392 — the three candidates, and **one of them cannot win**.

        int p0 = points[x];
        int nearestPoint = p0;
        if (p0 != NO_POINT) { ...if (dist1Sqr < distSqr) distSqr = dist1Sqr; }
        if (pDiag!=p0 && pDiag!=NO_POINT) { ...nearestPoint = pDiag; distSqr = dist1Sqr; }
        if (pPrev!=pDiag && pPrev!=NO_POINT) { ...nearestPoint = pPrev; distSqr = ...; }
        points[x] = nearestPoint;
        return (float)distSqr;

    **The `p0` arm updates `distSqr` and not `nearestPoint`** — because `nearestPoint` was
    initialised to `p0` two lines above, so the two are already equal. That is not a bug
    and the asymmetry is worth reading twice: the other two arms have to assign both.

    **The `distSqr` argument can beat all three**, and then `nearestPoint` stays whatever
    the first candidate was while the returned distance is the edge's. Reachable only with
    `edgesAreBackground`, and it means the buffer can carry a point the answer did not come
    from — which is correct, because the edge is not a point.

    The identity tests (`pDiag!=p0`, `pPrev!=pDiag`) are the cheap way to skip a candidate
    that is the same *packed coordinate* as one already measured, and not a distance
    comparison.

    The two `& 0xffff` unpackings (`:369`, `:375`, `:383`) are the other half of `:47`'s
    *"if the particles are dense enough it also works for width, height <=65534"*: a point at
    (65535, 65535) packs to `0xffffffff`, which **is** `NO_POINT`, so the last coordinate of a
    65536-wide image is a background pixel the buffer cannot remember.
    """
    p0 = points[x]                                           # :366
    nearest_point = p0                                       # :367
    if p0 != NO_POINT:                                       # :368
        x0, y0 = p0 & 0xffff, (p0 >> 16) & 0xffff            # :369
        dist1_sqr = (x - x0) * (x - x0) + (y - y0) * (y - y0)  # :370
        if dist1_sqr < dist_sqr:                             # :371-372
            dist_sqr = dist1_sqr
    if p_diag != p0 and p_diag != NO_POINT:                  # :374
        x1, y1 = p_diag & 0xffff, (p_diag >> 16) & 0xffff    # :375
        dist1_sqr = (x - x1) * (x - x1) + (y - y1) * (y - y1)  # :376
        if dist1_sqr < dist_sqr:                             # :377-380
            nearest_point = p_diag
            dist_sqr = dist1_sqr
    if p_prev != p_diag and p_prev != NO_POINT:              # :382
        x1, y1 = p_prev & 0xffff, (p_prev >> 16) & 0xffff    # :383
        dist1_sqr = (x - x1) * (x - x1) + (y - y1) * (y - y1)  # :384
        if dist1_sqr < dist_sqr:                             # :385-388
            nearest_point = p_prev
            dist_sqr = dist1_sqr
    points[x] = nearest_point                               # :390
    return float_processor.java_float(dist_sqr)             # :391


def _reset_masked(float_edm, mask_pixels, reset_on_this):
    """`resetMasked`, :407-413. *"set values in floatEdm to zero if pixel in mask equals"*.

    ij1's `resetOnThis` is a signed byte read: `0` for the UEP arm and `-1` for Voronoi,
    where `-1` is `(byte)255` and therefore `MaximumFinder`'s marked pixels. A `uint8`
    array compares against 255 for the second, and `run` passes it that way.

    Mutates in place; two callers, both in `run:186`.
    """
    float_edm[np.asarray(mask_pixels) == reset_on_this] = np.float32(0)   # :412


#: `showDialog:154`'s `new ImageStack(width, height, imp.getStackSize())` needs a dtype the
#: output type decides, which ij1 gets for free from the `ImageProcessor` subclass it later
#: stores. Unreachable with `BYTE_OVERWRITE`, whose arm writes the input instead.
_OUT_DTYPE = {BYTE: np.uint8, SHORT: np.uint16, FLOAT: np.float32}


#: The four rows, from `IJ_Props.txt:282-285` — `binary14`-`binary17`, in the file's order
#: rather than the menu's. `Distance Map`'s argument is `edm`, which `setup` matches with no
#: branch at all; see its docstring.
MENU_ROWS = {
    "Distance Map": "edm",                                   # IJ_Props.txt:282 binary14
    "Ultimate Points": "points",                             # :283 binary15
    "Watershed": "watershed",                                # :284 binary16
    "Voronoi": "voronoi",                                    # :285 binary17
}
MENU_COMMAND = EDM

#: Every row in `MENU_ROWS`, because every one of them is built. A label in `MENU_ROWS` and
#: not here classifies as `an unbuilt arm` and stays in the backlog
#: (`command_survey.classify_row`), which is what this tuple is for.
BUILT_LABELS = tuple(MENU_ROWS)
