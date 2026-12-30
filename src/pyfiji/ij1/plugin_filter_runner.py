"""TRANSCRIPTION — ij/plugin/filter/PlugInFilterRunner.java, the door between a click
and a `PlugInFilter`.

[ADR 0014](../../../docs/adr/0014-evidence-tiers.md) measures this as *"the single
largest mechanism at 105 rows across 33 classes"*, and until #106 it was the last one of
that size unbuilt: `ij1/plugin_filter.py` had the twenty flag bits with **nothing that
read them**, and four transcribed filters whose arithmetic was asserted against 3,000-odd
reference cells while every one of their menu rows still refused.

Reference: `docs/wayfinder/pfr-reference.tsv` and `-trace.tsv`, measured from ij1 1.54p
itself; findings in `docs/wayfinder/plugin-filter-runner.md`. The row and cell counts live in
`tests/test_plugin_filter_runner.py`, which asserts them — a number in prose here would go
stale the first time a row is added, and four were added by the mutation pass alone
(`CONTEXT.md`'s thirty-second caution).

WHAT A RUNNER IS, AND WHY IT COULD NOT BE MEASURED THROUGH A FILTER
==================================================================

Everything this class does is decided by the flag word `setup()` returns. PyFiji's four
transcribed filters return **five** distinct words between them, all of them
`DOES_ALL`-based, so measuring the runner through them would have left most of its
routing unreached — and would have mixed two questions, *is the routing right* and *is
the filter right*.

So `tools/pfr_reference.js` writes a filter **in JavaScript**, whose `setup` returns a
swept flag word and whose `run` records what it was handed. Nashorn implements a Java
interface from an object literal, so that filter is a real `PlugInFilter` and the real
runner drives it. `tools/pfr_survey.py` builds the same filter in Python against this
class. **The synthetic filter is the test double on both sides**, which is what makes a
branch no transcribed filter reaches still discriminated cell by cell rather than being
inert code that looks like coverage (`CONTEXT.md`'s fifteenth caution).

NO `ImageProcessor`, SO THE FOUR THINGS `ip` CARRIES ARE KEYWORDS
================================================================

ij1's runner is written against a **mutable** `ImageProcessor`: it calls `ip.snapshot()`,
`ip.setRoi(roi)`, `ip.getMask()`, `ip.setPixels(i, fp)` and `ip.reset(mask)`, and the
filter reads the roi and the mask back off the same object.
[ADR 0007](../../../docs/adr/0007-image-data-model.md) declined that object and
[#96](https://github.com/aseeber/PyFiji/issues/96) was open on what a class below the
command level gets instead. It is answered and the answer changes nothing here: a caller
gets free functions over numpy, ADR 0007 stands, and the only mechanisms PyFiji builds
below the command level are the ones that decide a byte an output carries (ADR 0020's #96
addendum). This ticket did not decide that question; it takes the shape
the four transcribed filters already have — `maximum_finder.find_maxima(plane, …, roi=,
mask=)` and `gaussian_blur.run(plane, roi=, snapshot=)` — and makes it the mechanism's
interface:

    setup(arg, imp) -> flags
    show_dialog(imp, command, pfr) -> flags        # ExtendedPlugInFilter only
    set_n_passes(n)                               # ExtendedPlugInFilter only
    run(plane, *, roi, mask, snapshot) -> Plane | None

`run` **returns** the new plane where ij1's mutates `ip`, and returns `None` for a filter
that changed nothing. That is not a free choice: `image_processor.Plane` is frozen, and
the alternative — putting a mutable roi, mask and snapshot on a value object four blitter
paths share — is the widening `Plane`'s own docstring refuses.

`None` and `NO_CHANGES` must agree, and the runner checks it. ij1 sets `ipChanged` from
the **flags** and not from anything the filter said (`:264`), so a filter that clears
`NO_CHANGES` and returns nothing would leave ij1 marking the image dirty and writing back
pixels it never received. Here that raises, because it is a contract error rather than a
divergence.

**All six transcribed filters take the contract now, and this paragraph used to say two of
four did not.** It read: *"`image_math.run(plane)` and `gaussian_blur.run(plane, roi,
snapshot)` are unreachable through this class today — both refuse inside `show_dialog`,
one step earlier — so widening them would add parameters nothing passes."* #145 built
`GaussianBlur.show_dialog` and #307 widened `ImageMath.run`, and
[#328](https://github.com/aseeber/PyFiji/issues/328) added `RankFilters` with nine rows
that reach `run` from a click. The Speculative Generality argument was right when it was
made and the answer to it arrived from the other direction: the parameters stopped being
speculative because the dialogs landed. Kept as a correction rather than deleted, because
`REACHABLE_FILTERS` below is where the same claim rotted a second time and the pair is the
reading.

WHAT IS BUILT AND WHAT IS NAMED
===============================

Built: the constructor's whole spine — `setup`, the type gate, the lock, `showDialog`,
`DONE` at both places it can arrive, the single-image path with its snapshot and undo
bookkeeping, the stack loop, `PARALLELIZE_STACKS`' thread split, `CONVERT_TO_FLOAT`'s
per-channel conversion, `SUPPORTS_MASKING`'s reset, `FINAL_PROCESSING`, and
`getSliceNumber`'s per-thread table.

Two of those branches were originally transcribed with **no input able to reach them**:
`PARALLELIZE_IMAGES` clearing `PARALLELIZE_STACKS` (`:93-94`), which is now reachable and live
for filters declaring `PARALLELIZE_IMAGES` on stacks, and the mask reset at `:271-275`
(`mask_of` refuses first). `plugin-filter-runner.md` §17 lists every branch the mutation pass
proved indistinguishable and why, which is the honest form of *"built"* for a mechanism
whose collaborators are not all here yet.

NOT TRANSCRIBED, each named rather than stubbed:

  * ~~**The preview thread** — `runPreview` (`:483`), `killPreview` (`:559`),
    `waitForPreviewDone` (`:572`) and the `KEEP_PREVIEW` keep-path at `:71-80`.~~
    **Synchronous preview implemented** in `dialog_item_changed`, `_run_preview`,
    `kill_preview`, and the `KEEP_PREVIEW` bracket at `:71-80`: headless-safe without
    spawning a background thread. What a preview *shows* for `MaximumFinder` is still a
    `PointRoi` (`MaximumFinder.java:780-785`), which raises inside `run()` when reached.
  * ~~**`PARALLELIZE_IMAGES`** and `processImageUsingThreads`/`processChannelUsingThreads`/
    `duplicateProcessor`/`interruptRoiThreads` (`:278-374`).~~ **Single-plane sequential
    execution enabled**: running on 1 plane sequentially is equivalent to `nThreads=1`,
    executing each plane through the filter contract without thread splitting over
    frozen `Plane`s, which enables filters like `Convolve...` to execute cleanly on
    single-slice images and stacks.
  * ~~**`Roi.getMask()` for the polygon family**~~ — **gone at
    [#638](https://github.com/aseeber/PyFiji/issues/638)**, which found all three of the
    *"unmeasured choices"* this entry named already answered: two of them in
    `tools/command_survey.py`'s `roi_string`, graded against three committed cells since
    #314, #355 and #621, and the third by ADR 0007 §6 giving `Roi` no float vertex array to
    choose. `SUPPORTS_MASKING` on any area selection now gets a mask —
    `roi.get_mask` is the one transcription and `mask_of` below is the runner's call to it.
    What is left is the **rounded** rectangle, which `Roi.getMask()` sends through
    `java.awt.geom.RoundRectangle2D` and ADR 0007 §6 declines.
    **Building the oval arm made `_reset_outside_mask` reachable**, and with it the mask's
    four `masking` reference rows: `--compare` reads 1857 cells where it read 1781, still 0
    disagreeing, and `write masking`'s output digest is the first check `ip.reset(mask)` has
    ever had. It also cost `image_processor.set_roi_mask` — `ip.setRoi(roi)` clips the mask
    as well as the rectangle, which `_prepare_processor` had no reason to notice while every
    roi carrying a mask was refused.
  * **`prepareProcessor`'s threshold carry** (`:214-222`) — a stack slice inherits the
    displayed slice's min/max threshold. PyFiji keeps one threshold on the `ImagePlus`
    (ADR 0007) and not a pair per slice, so there is nothing to carry between slices.
    **`resetBinaryThreshold` (`:123`) was named here as absent for the same reason and is
    not**: [#154](https://github.com/aseeber/PyFiji/issues/154) found a row whose two cells
    disagree on exactly that call — see `_one_slice`, which is where the one threshold does
    have somewhere to go and where the aliasing ij1 depends on is expressed as a rule.
  * **`ip.setLineWidth(Line.getWidth())`** (`:190`) — drawing, and ij1's own comment says
    it exists only because `stack.getProcessor` skips what `imp.getProcessor` does.
  * ~~**`roi.endPaste()`** (`:56`) — the clipboard, which PyFiji has none of.~~ **BUILT AT
    [#642](https://github.com/aseeber/PyFiji/issues/642)**, and this is the call site that
    decides `Benchmark`: `analyzeParticles:99`'s `Gaussian Blur...` is what commits the
    floating paste `:97` started, three statements before the pixels it measures are read.
    It is also why `Roi.paste_snapshot` cannot be clobbered by a filter's own `SNAPSHOT`
    flag — this line runs at `:56` and the runner's snapshot at `:109`.
  * **`Undo`'s `ColorProcessor` exception** (`:109`): `disableUndo` is overridden when the
    processor is a `ColorProcessor` **and a window titled "B&C" is open**. PyFiji has no
    `WindowManager.get_window(title)` and no `ContrastAdjuster` window, so the second term
    is always false; the first is transcribed and the pair is named here.
  * **`win.running`/`win.running2`** (`:173-177`) — the two flags an `ImageWindow` uses to
    stop an animation. `ui/` has no equivalent.
  * **Escape polling.** `IJ.escapePressed()` is read at `:161`, `:163` and `:200`, and
    `IJ.resetEscape()` called at `:127`. The reset and the reads are transcribed; nothing
    in PyFiji can set the flag mid-run yet, which is the same state `maximum_finder`
    records for its own seven interrupt checks.
  * **`IJ.showTime`'s string** (`:167`). The call is made; what it prints carries a wall
    clock, so no reference row can hold it — `IJ.show_time`'s own docstring says why it
    takes elapsed seconds rather than a start timestamp. In ij1 it is skipped in batch
    mode entirely (`IJ.java:964-965`), which is why the reference has no cell for it.
"""
from __future__ import annotations

import threading
import time

import numpy as np

from pyfiji.ij1 import image_processor, plugin_filter, prefs, undo
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import NO_THRESHOLD
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: The first filter this class could drive, by module-qualified name — and **the sentence
#: that used to be here was a claim this tuple has outlived**. It said
#: `maximum_finder.MaximumFinder` was *the only one* whose `run` takes the keyword contract
#: this module defines and that the other three refused earlier inside `show_dialog`. That
#: stopped being true when #145 built `GaussianBlur.show_dialog` and #307 widened
#: `ImageMath.run`, and [#328](https://github.com/aseeber/PyFiji/issues/328) is the fifth:
#: `rank_filters.RankFilters.run(plane, *, roi, mask, snapshot)` is the contract exactly.
#:
#: Nothing derives from this tuple — its one reader is the literal assertion in
#: `tests/test_plugin_filter_runner.py`, which is why the sentence could rot without a
#: ratchet noticing. Left at one entry rather than grown to five, because *"the filters
#: this class can drive"* is now `executer.COMMANDS` filtered by `is_filter`, which that
#: same test computes from the registry and asserts at 28 rows; a hand-kept second list of
#: the same fact is what went stale here in the first place. Corrected rather than deleted
#: so the next reader sees which claim failed and how.
REACHABLE_FILTERS = ("pyfiji.ij1.maximum_finder.MaximumFinder",)


def wrong_type(flags, cmd):
    """`wrongType`, `:419-427` — the message, built from the flags.

    The list is the types the filter **accepts**, in bit order, one tab-indented line
    each, and the whole thing goes to `IJ.error(String)` with no title. Two things the
    reference settled that reading would not:

      * **The longest reachable message is four lines, not five.** The gate only calls
        this when the image's own type is *not* among the declared ones, and the `switch`
        at `:387-408` has five cases — so a filter declaring all five is never refused
        and `DOES_ALL` cannot produce a message at all.
      * **This refusal aborts the macro, and the sentence that stood here said it does
        not.** It read: *"`IJ.error(msg)` with a null title means `abortMacro` is false
        (`IJ.java:843`), so the refusal does not abort a macro the way `IJ.error(title,
        msg)` does."* That reads the two-argument body and stops there. The one-argument
        overload is `IJ.java:823-829` and its *last statement* is `Macro.abort()`, off any
        thread that is not JavaScript — so `abortMacro` being false only means the abort
        happens one frame up instead. **A committed cell measures it**:
        `command-effects.tsv:284`'s `Erode` on the 16-bit specimen records this very
        message beside `threw=java.lang.RuntimeException: Macro canceled`. Found by
        [#351](https://github.com/aseeber/PyFiji/issues/351), whose four rows refuse through
        the same overload; `docs/wayfinder/edm-rows.md` §6 has the three sites this
        misreading reached, and `ij.Ij.error` is where the rule itself is stated.
    """
    s = f'"{cmd}" requires an image of type:\n \n'                   # :420
    if flags & plugin_filter.DOES_8G:                                # :421
        s += "\t8-bit grayscale\n"
    if flags & plugin_filter.DOES_8C:                                # :422
        s += "\t8-bit color\n"
    if flags & plugin_filter.DOES_16:                                # :423
        s += "\t16-bit grayscale\n"
    if flags & plugin_filter.DOES_32:                                # :424
        s += "\t32-bit (float) grayscale\n"
    if flags & plugin_filter.DOES_RGB:                               # :425
        s += "\tRGB color\n"
    IJ.error(s)                                                      # :426
    return s


#: `ImagePlus.getType()`'s five values against the bit each one demands, `:387-408`. A
#: table rather than five `if`s, because ij1's `switch` has no `default` and the mapping
#: is the whole of the gate — `test_plugin_filter_runner` sweeps 6x5 against the
#: reference's `flags` group, which is ADR 0014's "every row, not one per code path"
#: applied to a mechanism.
#:
#: **`COLOR_256` passes in none of the thirty measured cells**, and that is a property of
#: `ImagePlus` rather than of this table: `imageType` starts at `GRAY8` and
#: `setProcessor`'s `ByteProcessor` arm leaves it there, so an 8-bit image with a colour
#: LUT answers `GRAY8` however colourful its palette. The only writers of `COLOR_256` are
#: `ImageConverter`, `FileOpener` and `Opener` reading an indexed file, and no reference
#: specimen comes from one. The row is here because the *mapping* is asserted; the reason
#: it is never taken is recorded so nobody reads the gap as coverage.
_TYPE_BIT = {
    0: plugin_filter.DOES_8G,       # ImagePlus.GRAY8
    1: plugin_filter.DOES_16,       # ImagePlus.GRAY16
    2: plugin_filter.DOES_32,       # ImagePlus.GRAY32
    3: plugin_filter.DOES_8C,       # ImagePlus.COLOR_256
    4: plugin_filter.DOES_RGB,      # ImagePlus.COLOR_RGB
}


def check_image_plus(imp, flags, cmd):
    """`checkImagePlus`, `:379-415` — whether this image may be filtered at all.

    Four refusals in one method, and the order matters because each returns: no image,
    wrong type, no selection, not a stack. `IJ.noImage()` and the three `IJ.error` calls
    are the only things a user sees when a row declines, so the strings are measured
    rather than written (the `refuse` group).
    """
    image_required = (flags & plugin_filter.NO_IMAGE_REQUIRED) == 0   # :380
    if image_required and imp is None:                                # :381-382
        IJ.no_image()
        return False
    if not image_required:                                            # :383's `if`
        return True
    bit = _TYPE_BIT.get(imp.image_type)                               # :386-408
    if bit is not None and (flags & bit) == 0:
        wrong_type(flags, cmd)
        return False
    if (flags & plugin_filter.ROI_REQUIRED) and imp.roi is None:      # :409-410
        IJ.error(cmd, "This command requires a selection")
        return False
    if (flags & plugin_filter.STACK_REQUIRED) and imp.stack_size() == 1:  # :411-412
        IJ.error(cmd, "This command requires a stack")
        return False
    return True                                                       # :414


def mask_of(imp):
    """`imp.getMask()` for the runner's purposes — `roi.get_mask`, with the area test.

    ij1's `ImagePlus.getMask()` returns `roi.getMask()` — `null` for a rectangle and a
    rasterised `ByteProcessor` the size of the bounding box for every other area type.

    **THIS NAMED AN ABSENCE FOR 542 ISSUE NUMBERS AND THE ANSWER WAS IN THIS REPOSITORY FOR
    MOST OF THEM.** From [#96](https://github.com/aseeber/PyFiji/issues/96) to
    [#638](https://github.com/aseeber/PyFiji/issues/638) it raised for the polygon family
    and the composite, on the ground that `PolygonRoi.getMask()` was *"three decisions this
    ticket had no reference for"* — which arm a `PolygonRoi` takes, how its box is sized,
    and `ShapeRoi` for `COMPOSITE`. All three had been answered somewhere else:

      * `tools/command_survey.py`'s `roi_string` has built the polygon mask since
        [#314](https://github.com/aseeber/PyFiji/issues/314) and the composite one since
        [#621](https://github.com/aseeber/PyFiji/issues/621), **graded byte for byte**
        against `command-effects.tsv:115`, `:112` and `:324`;
      * `image_processor.roi_mask` has built the oval and the polygon arms since #121,
        one module over, for `fill`;
      * and the first of the three decisions is not a measurement at all — ADR 0007 §6's
        `Roi` has no `xpf` and no `xSpline`, so the integer arm is the only one there is.

    `roi.get_mask` is now the one transcription and all three callers reach it. What this
    function keeps is the thing that is about the *runner*: ij1 asks the processor, which
    has had `setRoi(roi)` called on it, so a non-area selection has already been reduced to
    a rectangle by the time `getMask` is asked — `roi.is_area()` is that reduction.

    The refusal that is left is the rounded rectangle, which `roi.get_mask` raises by name.
    """
    roi = None if imp is None else imp.roi
    if roi is None or not roi.is_area():
        return None
    from pyfiji.ij1 import roi as roi_module

    return roi_module.get_mask(roi)


def resets_binary_threshold(flags, store_at_capture, imp):
    """`:122-123`'s guard, plus the rule that stands in for ij1's aliasing.

        if ((flags&PlugInFilter.NO_CHANGES)==0 && (flags&PlugInFilter.KEEP_THRESHOLD)==0)
            ip.resetBinaryThreshold();

    **The one call in this file whose outcome differs between two specimens of one row**, and
    [#154](https://github.com/aseeber/PyFiji/issues/154) is where it stopped being a named
    absence. ij1 calls the method on the processor captured at `:99`, and the call reaches the
    *image* only while that processor is still the image's. PyFiji's `processor()` hands back a
    fresh frozen `Plane` every time, so that identity does not exist here at any level — what
    does exist is the plane **store**, and `set_stack`/`set_processor` are the only two methods
    that swap it, which is exactly when ij1's `ip` goes detached.

    `Apply LUT` is the row that separates the two answers, through `Thresholder`: on the 8-bit
    specimen the mask is written into the existing planes, so the store is the same object, the
    reset lands, and the recorded cell reads `img.thr=none`. On the 16-bit one
    `Thresholder.applyShortOrFloatThreshold:317` calls `imp.setStack`, so the store is a
    different object, ij1 is holding a detached `ShortProcessor`, and the cell keeps
    `img.thr=255-255`. **Same value, same call, opposite outcome, and the only difference is
    which object is still being held.**

    **It is a rule standing in for an identity, and that is worth stating plainly.** A filter
    that detached ij1's processor by any other means is covered, because
    `ImagePlus.setProcessor` swaps the store too; a filter that somehow kept the store while
    replacing the processor would not be, and no such path exists in ij1 — `ip` is rebuilt
    *from* the store rather than held beside it. That asymmetry is what makes the rule sound
    rather than merely convenient, and `CONTEXT.md`'s ninety-ninth caution is the general form.

    A function rather than three lines inside `_one_slice` so that a test can hand it a store
    that moved, a store that did not, and each of the two flags — the case a whole-cell
    comparison cannot reach, because the reference has one row at each answer and none at the
    two flag combinations.
    """
    if flags & plugin_filter.NO_CHANGES:                              # :122
        return False
    if flags & plugin_filter.KEEP_THRESHOLD:                          # :122
        return False
    return imp.planes is store_at_capture


class PlugInFilterRunner:
    """`PlugInFilterRunner`, `:12-633`. **Constructing it runs the filter.**

    ij1 does all the work in the constructor and keeps the object only so the dialog's
    preview can call back into it (`setDialog`, `dialogItemChanged`) and so the filter can
    ask which slice it is on (`getSliceNumber`). Reproduced as a constructor for that
    reason rather than tidied into a `run()` method: `GenericDialog.add_preview_checkbox`
    is handed `this` from inside `showDialog`, which is itself called from the constructor,
    so a half-built object being useful is part of the contract.

    `imp` comes from `WindowManager` and is not a parameter, exactly as at `:47` — ADR
    0008's rule that a command reaches its world through statics. A test sets the temp
    current image for its thread, which is what `Executer.start` does for a click.
    """

    def __init__(self, the_filter, command, arg=""):
        self.command = command                                       # :46
        self.the_filter = the_filter                                 # :45
        self.imp = WindowManager.current_image                       # :47
        #: `:25`. Set from the **flags** at `:258`/`:264`, never from what the filter
        #: returned; see the module docstring on why that distinction is checked here.
        self.ip_changed = False
        #: `:26` — the slice the preview already did, so the stack loop can skip it. Always
        #: 0 here: only the preview path writes it.
        self.processed_as_preview = 0
        self.snapshot_pixels = None                                  # :27
        self.slices_for_thread = {}                                  # :28
        #: `:30`, and ij1's one field with no `private` — the filter reads it through
        #: `getSliceNumber()`. Keyed by thread, and locked, because the stack loop's
        #: background threads write it concurrently.
        self.slice_for_thread = {}
        self._slice_lock = threading.Lock()
        self.n_passes = 0                                            # :31
        self.pass_ = 0                                               # :32
        self.do_stack = False                                        # :33
        self.gd = None                                               # :22
        self.preview_checkbox = None                                 # :23
        self.preview_checkbox_on = False                             # :18
        self.preview_time = 0                                        # :24
        self.original_overlay = None                                 # :17
        self._original_roi = None
        self._preview_active = False
        self._preview_pos = None
        #: NOT an ij1 field. The runner's record of every `run(...)` call and what was on
        #: the plane when it made it — the one thing a filter cannot record about itself,
        #: since it is handed the roi and the mask rather than asked for them.
        #:
        #: **`run` and nothing else.** `setup`, `show_dialog` and `set_n_passes` are all
        #: recorded by the *filter* in `tools/pfr_survey.py`, so a runner that also logged
        #: them produced each one twice and the merged sequence read
        #: `...>run>run>run>setNPasses`. A mechanism's observable is its call sequence, so
        #: the two halves have to partition it rather than overlap.
        self.trace = []

        self.flags = the_filter.setup(arg, self.imp)                  # :48
        if self.flags & plugin_filter.DONE:                           # :49
            return
        if not check_image_plus(self.imp, self.flags, command):        # :50
            return
        if self.flags & plugin_filter.NO_IMAGE_REQUIRED:               # :51-52
            self.imp = None
        if self.imp is not None:                                      # :54-60
            # `:55-56`, built at [#642](https://github.com/aseeber/PyFiji/issues/642).
            # ij1's own comment on the line is *"prepare the image: finish previous paste
            # operation (if any)"*, and it runs **before** `lock()` — so a filter that bails
            # out at `:58` because the image is in use has still committed the paste.
            # Transcribed in ij1's order rather than folded into the locked branch.
            roi = self.imp.roi                                        # :55
            if roi is not None:                                       # :56
                roi.end_paste(self.imp)
            if not self.imp.lock():                                   # :57-58
                return
            self.n_passes = (image_processor.get_n_channels(self.imp.processor())
                             if self.flags & plugin_filter.CONVERT_TO_FLOAT
                             else 1)                                  # :59
        if self._is_extended():                                       # :61
            try:
                self.flags = the_filter.show_dialog(                   # :63
                    self.imp, command, self)
            except NotTranscribed:
                # ij1 catches `Exception` here and rethrows only `MACRO_CANCELED`
                # (`:64-68`), swallowing everything else after `killPreview()`. PyFiji's
                # own admission that a dialog is unbuilt must not be swallowed — the same
                # reason `Executer.run` re-raises it by identity — so any active preview is
                # reverted and the image is unlocked first before the exception goes on.
                self.kill_preview()
                if self.imp is not None:
                    self.imp.unlock()
                raise
            if self.snapshot_pixels is not None:                       # :69-70
                undo.Undo.setup(undo.FILTER, self.imp)
            keep_preview_flag = bool(self.flags & plugin_filter.KEEP_PREVIEW)
            if (keep_preview_flag
                    and not (self.flags & plugin_filter.DONE)
                    and self.imp is not None
                    and self._preview_active
                    and self.ip_changed
                    and self.preview_checkbox is not None
                    and self.preview_checkbox_on):                     # :71-76
                self._preview_active = False
                self.processed_as_preview = self.imp.current_slice     # :76
            else:                                                      # :77-80
                self.kill_preview()
                self.preview_time = 0                                  # :79
        if self.flags & plugin_filter.DONE:                           # :82-85
            if self.imp is not None:
                self.imp.unlock()
            return
        if self.imp is None:                                          # :86-88
            the_filter.run(None)
            return

        slices = self.imp.stack_size()                                # :91
        if self.flags & plugin_filter.PARALLELIZE_IMAGES:              # :93-94
            self.flags &= ~plugin_filter.PARALLELIZE_STACKS
        self.do_stack = (slices > 1
                         and bool(self.flags & plugin_filter.DOES_STACKS))  # :95
        started = time.monotonic()                                    # :96, startTiming
        try:
            if self.do_stack or self.processed_as_preview == 0:        # :97
                self.pass_ = 0                                        # :100
                if not self.do_stack:                                 # :101-123
                    self._one_slice()
                else:
                    self._whole_stack(slices)
            if (self.flags & plugin_filter.FINAL_PROCESSING            # :161-162
                    and not IJ.escape_pressed()):
                the_filter.setup("final", self.imp)
            if IJ.escape_pressed():                                   # :163-165
                IJ.show_status(command + " INTERRUPTED")
                IJ.show_progress(1.0)
            else:
                # `:167`. The string carries a wall clock and no reference row holds it; see
                # the module docstring.
                #
                # **`preview_time` is in seconds here where ij1's is milliseconds**, and the
                # two agree only because it is always 0 while the preview thread is unbuilt.
                # `IJ.show_time` takes elapsed seconds (its own docstring says why), so the
                # subtraction has to be in the same units — noted rather than left, because a
                # preview thread that started writing milliseconds into it would make this
                # line wrong by a factor of a thousand and the status string is the one thing
                # no reference row can catch.
                IJ.show_time(self.imp, time.monotonic() - started - self.preview_time,
                             command + ": ", slices if self.do_stack else 1)
            IJ.show_progress(1.0)                                     # :168
            if self.ip_changed:                                       # :169-172
                self.imp.changes = True
                self.imp.repaint_window()                             # :171, updateAndDraw
            # `:173-177`'s `win.running`/`running2` are a named absence.
        finally:
            self.imp.unlock()                                         # :178

    # ------------------------------------------------------------------ the two paths
    def _one_slice(self):
        """`:101-123` — a single image, or a stack the filter did not ask to iterate.

        The snapshot rule is the subject: a filter that clears `NO_CHANGES` gets one
        unless undo is disabled, and `disableUndo` is `Prefs.disableUndo || NO_UNDO`
        (`:108`). `Prefs.disableUndo` has no load line and no preference bit at all, so
        the left term is `False` in every session ij1 itself starts and the flag decides
        it alone — which is the whole of what the reference's `write plain` /
        `write no undo` pair separates (undo slot 1 against 0).
        """
        plane = self.imp.processor()                                  # :99
        # **What stands in for `ip == imp.getProcessor()`, and #154's whole ADR 0007 answer.**
        # ij1's `ip` above is a live reference; `:122-123` then calls a method on it, and
        # whether that call reaches the image depends on whether the filter *replaced* the
        # image's pixel store in between. PyFiji's `processor()` builds a fresh frozen `Plane`
        # on every call, so the identity ij1 relies on does not exist at any level here — see
        # `docs/wayfinder/thresholder.md` §1 on why giving the threshold a per-slice home
        # would not have created it either. The plane **store** is an object PyFiji does keep,
        # and `set_stack`/`set_processor` are the two methods that swap it, which is exactly
        # when ij1's `ip` goes detached. Captured here rather than asked for later, because the
        # question is about *this* moment; `resets_binary_threshold` is the rule.
        store_at_capture = self.imp.planes
        roi_rect, mask = self._prepare_processor(plane)               # :103
        self._announce_slice_number(self.imp.current_slice)           # :104
        if self._is_extended():                                      # :105-106
            self.the_filter.set_n_passes(self.n_passes)
        if (self.flags & plugin_filter.NO_CHANGES) == 0:              # :107-113
            disable_undo = prefs.disable_undo or bool(
                self.flags & plugin_filter.NO_UNDO)                   # :108
            # `:109`'s `(ip instanceof ColorProcessor) && getWindow("B&C")!=null`
            # override is a named absence; its second term is always false here.
            if not disable_undo:
                plane, self.snapshot_pixels = image_processor.snapshot(plane)
        result = self._process_one_image(plane, roi_rect, mask,
                                        self.snapshot_pixels)         # :114
        if result is not None and (self.flags & plugin_filter.NO_CHANGES) == 0:
            self._write_back(result)
        if (self.flags & plugin_filter.NO_CHANGES) == 0:              # :115-121
            if self.snapshot_pixels is not None:
                undo.Undo.setup(undo.FILTER, self.imp)                # :118
            else:
                undo.Undo.reset()                                     # :120
        if resets_binary_threshold(self.flags, store_at_capture, self.imp):   # :122
            self.imp.reset_binary_threshold()                          # :123

    def _whole_stack(self, slices):
        """`:124-159` — one `run` per slice, optionally across threads.

        Three things happen before any pixel moves, and the first is the one a reader
        would not predict: **the undo slot is emptied** (`:125-126`), because a stack
        filter has nothing to restore. `NO_UNDO_RESET` opts out, and that pair needs a
        slot that already holds something to discriminate at all — the reference's
        `write stack clears undo` / `write stack keeps undo` rows load one first for
        exactly that reason.
        """
        if (self.flags & plugin_filter.NO_UNDO_RESET) == 0:            # :125-126
            undo.Undo.reset()
        IJ.reset_escape()                                             # :127
        slices_to_do = (slices - 1 if self.processed_as_preview else slices)  # :128
        self.n_passes *= slices_to_do                                 # :129
        if self._is_extended():                                       # :130-131
            self.the_filter.set_n_passes(self.n_passes)
        threads = 1                                                   # :132
        if self.flags & plugin_filter.PARALLELIZE_STACKS:              # :133-137
            threads = prefs.get_threads()
            if threads > slices_to_do:
                threads = slices_to_do
        if threads > 1 and hasattr(self.imp, "materialise_stack"):
            self.imp.materialise_stack()
        start_slice = 1                                               # :138
        workers = []
        for i in range(1, threads):                                   # :139-147
            end_slice = (slices_to_do * i) // threads                  # :140
            if self.processed_as_preview and self.processed_as_preview <= end_slice:
                end_slice += 1                                        # :141
            worker = threading.Thread(
                target=self._process_stack, args=(start_slice, end_slice),
                name=f"{self.command} {start_slice}-{end_slice}")      # :142
            self.slices_for_thread[worker] = (start_slice, end_slice)   # :143
            workers.append(worker)
            worker.start()                                            # :144
            start_slice = end_slice + 1                               # :146
        self._process_stack(start_slice, slices)                       # :149
        for worker in workers:                                        # :150-158
            worker.join()
            del self.slices_for_thread[worker]

    def _process_stack(self, first_slice, end_slice):
        """`processStack`, `:186-203` — the slices one thread is responsible for.

        **The order of the two writes at `:196-198` is what makes the trace read the way
        it does.** ij1 reuses *one* `ImageProcessor` and points it at each slice's pixel
        array in turn, clearing the snapshot each time, so a stack row's `run` sees
        `snap=null` on every slice however the flags are set. PyFiji has no processor to
        re-point, so the equivalent is a fresh `Plane` per slice and `snapshot=None`
        passed explicitly — the same observable by construction rather than by accident.
        """
        roi_rect, mask = None, None
        for n in range(first_slice, end_slice + 1):                    # :193
            if n == self.processed_as_preview:                         # :194
                continue
            self._announce_slice_number(n)                            # :195
            c, z, t = self.imp.position_from_index(n)
            plane = self.imp.processor(c, z, t)                        # :196
            if roi_rect is None:                                      # :189, once
                roi_rect, mask = self._prepare_processor(plane)
            result = self._process_one_image(plane, roi_rect, mask, None)  # :199
            if result is not None and (self.flags & plugin_filter.NO_CHANGES) == 0:
                self._write_back(result, c, z, t)
            if IJ.escape_pressed():                                   # :200
                IJ.beep()
                break

    # ------------------------------------------------------------------ the call itself
    def _prepare_processor(self, plane):
        """`prepareProcessor`, `:207-225` — the roi and the mask, and nothing else here.

        ij1 sets both on the processor; PyFiji returns them, because they are what
        `run`'s keywords carry. `setRoi((Roi)null)` for a non-area selection (`:213`) is
        the branch worth naming: **a line selection is not a roi to a filter**, so a
        `PlugInFilter` run with a line gets the whole image and the reference's `line` row
        records `roi=0,0,12,9`. The threshold carry at `:214-222` is a named absence.

        **`ip.setRoi(roi)` clips the mask as well as the rectangle**, and the two calls
        below are that one method's two halves — `ImageProcessor.java:856-884`, split
        because a frozen `Plane` holds neither. An oval hanging off an edge keeps only the
        part of its mask still on the image, and one wholly outside loses it; skipping
        `set_roi_mask` would hand the filter a mask a size larger than the rectangle beside
        it. Unexercised while `mask_of` refused every roi that has a mask.
        """
        roi = self.imp.roi
        rect = None
        if roi is not None and roi.is_area():                          # :210-211
            rect = (roi.x, roi.y, roi.width, roi.height)
        # `:208`'s `ImageProcessor mask = imp.getMask()` is **dead in ij1** — assigned and
        # never read. The mask a filter sees is the one `ip.setRoi(roi)` puts on the
        # processor, which `processOneImage` reads back; here that is `mask_of`, called
        # once for both purposes because PyFiji has no processor to hold it.
        mask = image_processor.set_roi_mask(plane, rect, mask_of(self.imp))
        return image_processor.set_roi(plane, rect), mask               # :210-213

    def _process_one_image(self, plane, roi_rect, mask, snapshot_pixels):
        """`processOneImage`, `:235-276` — one call to the filter, and the two wrappers.

        `doMasking` and `SNAPSHOT` share one condition (`:243`), and the shape of it is
        the finding: **a masking filter is snapshotted even when it declared
        `NO_CHANGES`**, because the runner needs the original pixels to put back outside
        the shape. The reference's `masking oval` row is that — `NO_CHANGES` set and
        `snap=len108` on the processor anyway.

        `CONVERT_TO_FLOAT` runs the filter once per channel and puts each result back
        through `set_pixels` (`:247-262`), which for an RGB image is three calls with
        three `FloatProcessor`s. The reference's `convert to float rgb` row records
        exactly that and its `ext convert to float` twin adds `setNPasses(3)`.
        """
        # `:236-239`: In ij1, PARALLELIZE_IMAGES delegates to `processImageUsingThreads`,
        # which splits each channel/plane's ROI into Prefs.getThreads() horizontal bands
        # across threads. Under PyFiji's frozen Plane model and deterministic execution,
        # running sequentially on 1 plane matches ij1 with nThreads=1, executing the
        # filter contract with identical snapshot, ROI, masking, and slice handling.
        convert_to_float = (bool(self.flags & plugin_filter.CONVERT_TO_FLOAT)
                            and plane.image_type != image_processor.GRAY32)   # :241
        do_masking = (bool(self.flags & plugin_filter.SUPPORTS_MASKING)
                      and mask is not None)                            # :242
        if snapshot_pixels is None and (                               # :243
                do_masking or (self.flags & plugin_filter.SNAPSHOT
                               and not convert_to_float)):
            plane, snapshot_pixels = image_processor.snapshot(plane)    # :244
            self.snapshot_pixels = snapshot_pixels                     # :245
        out = None
        if convert_to_float:                                          # :247-262
            channels = image_processor.get_n_channels(plane)
            fp = None
            for i in range(channels):                                 # :248
                fp = image_processor.to_float(plane, i, fp)            # :249
                #: `:252`'s snapshot, **and the filter is given it**. In ij1 the copy is a
                #: field of the `FloatProcessor`, so `fp.snapshot()` here and a filter's
                #: `fp.getSnapshotPixels()` are the same object seen twice; a frozen `Plane`
                #: has no such field (ADR 0007) and this runner threads the array through
                #: `run(..., snapshot=)` instead. It was taken and **discarded** here until
                #: [#448](https://github.com/aseeber/PyFiji/issues/448), which was invisible
                #: for as long as it was because the only transcribed filter setting
                #: `CONVERT_TO_FLOAT` was `convolver`, which refuses above the read.
                #: `unsharp_mask.sharpen_float:51` is the first line in this tree to ask.
                fp_snapshot = None
                if self.flags & plugin_filter.SNAPSHOT:                # :252
                    fp, fp_snapshot = image_processor.snapshot(fp)
                if self.do_stack:                                     # :253
                    IJ.show_progress(self.pass_ / self.n_passes)
                returned = self._call(fp, roi_rect, mask, fp_snapshot)  # :254
                self.pass_ += 1                                       # :257
                if (self.flags & plugin_filter.NO_CHANGES) == 0:       # :258-261
                    self.ip_changed = True
                    out = image_processor.set_pixels(
                        out if out is not None else plane, i,
                        returned if returned is not None else fp)      # :260
                    # **And this is where a `CONVERT_TO_FLOAT` row clears the threshold.**
                    # `:260`'s `ip.setPixels(i, fp)` ends in `setMinAndMax` on three of its
                    # four overrides, and each of those clears the minimum threshold
                    # (`ByteProcessor.java:471`, `ShortProcessor.java:276`,
                    # `FloatProcessor.java:132`); `ColorProcessor` has no `setMinAndMax` at
                    # all. ADR 0007 puts the threshold on the `ImagePlus` rather than on the
                    # frozen `Plane`, so the assignment lands here, in the frame that holds
                    # the image — the same seam `gaussian_blur.run` uses for the *other*
                    # `setPixels`, the one inside `blurGaussian`. `Unsharp Mask...`'s cell
                    # (`command-effects.tsv:331`) carries `img.thr=...>none` on both
                    # specimens and this is the line that answers for it.
                    if (self.imp is not None
                            and plane.image_type != image_processor.COLOR_RGB):
                        self.imp.min_threshold = NO_THRESHOLD
        else:
            if (self.flags & plugin_filter.NO_CHANGES) == 0:            # :264
                self.ip_changed = True
            if self.do_stack:                                          # :265
                IJ.show_progress(self.pass_ / self.n_passes)
            returned = self._call(plane, roi_rect, mask, snapshot_pixels)  # :266
            if (self.flags & plugin_filter.NO_CHANGES) == 0:
                out = returned
            self.pass_ += 1                                            # :267
        if do_masking and (self.flags & plugin_filter.NO_CHANGES) == 0:  # :271-275
            # `ip.reset(ip.getMask())` — put back every pixel of the bounding rectangle
            # that the mask says is outside the shape. **Reached since #121**, by the
            # reference's own `write masking` row, whose output digest is what compares.
            # It was unreachable for as long as `mask_of` refused every roi type that has
            # a mask, and was kept as the arithmetic it is so the refusal was the only
            # thing missing; that arithmetic is now checked rather than only present.
            out = _reset_outside_mask(out if out is not None else plane,
                                     snapshot_pixels, roi_rect, mask)
        return out

    def _call(self, plane, roi_rect, mask, snapshot_pixels):
        """The one place `filter.run(...)` is called, and the contract check.

        ij1's `run(ip)` is void and the pixels come back through the processor. Here they
        come back as a return value, so a filter clearing `NO_CHANGES` and returning
        `None` is a contract error rather than a silent no-op: the runner would set
        `ipChanged`, mark the image dirty and have nothing to write. Raised as
        `NotTranscribed` because that is what it is — a filter PyFiji has not finished.

        **`changes_the_image_itself` is the one exemption, and it is ij1's shape rather than a
        loophole** ([#154](https://github.com/aseeber/PyFiji/issues/154)). `LutApplier` on a
        thresholded image hands the work to `Thresholder`, which edits the `ImagePlus`
        directly — in place on the 8-bit arm, by `setStack` on the 16-bit one. So the pixels
        are already in the image and there is no `Plane` worth returning; on the 16-bit
        specimen returning the captured one would push 16-bit samples into the 8-bit store the
        conversion just installed. In ij1 the distinction does not arise, because its `run(ip)`
        is `void` either way and the processor *is* the image's — this flag is where ADR 0007's
        value object shows through the contract.

        A **declaration on the filter** rather than a class-name test here, so that the reason
        lives with the filter that has it and a second such filter needs no edit to this file.
        """
        returned = self.the_filter.run(plane, roi=roi_rect, mask=mask,
                                      snapshot=snapshot_pixels)
        self.trace.append(("run", trace_detail(plane, self.get_slice_number(),
                                              roi_rect, mask, snapshot_pixels)))
        writes = ((self.flags & plugin_filter.NO_CHANGES) == 0
                  and not getattr(self.the_filter, "changes_the_image_itself", False))
        if writes and returned is None:
            raise NotTranscribed(
                f"{type(self.the_filter).__name__}.run returned nothing but its setup "
                "flags do not carry NO_CHANGES, so PlugInFilterRunner has pixels to "
                "write back and none to write. See plugin_filter_runner's docstring on "
                "the run(plane, *, roi, mask, snapshot) -> Plane | None contract")
        return returned

    def _write_back(self, result, c=None, z=None, t=None):
        """`ip.setPixels(...)` reaching the `ImagePlus`, which ij1 gets for free.

        ij1's processor holds the *same* array the stack does, so a filter writing through
        `ip` has already changed the image. PyFiji's filters return a new `Plane`, so the
        write is explicit — into the plane view, which is what keeps the `ImagePlus`'s own
        `PlaneSource` the one store (ADR 0007). A file-backed stack has no view to write
        into, so it is materialised first, exactly as `ImagePlus.getStack()` would.
        """
        self.imp.materialise_stack()
        view = self.imp.plane(c, z, t)
        view[...] = result.pixels
        # **The display range does NOT come back this way, and that is a ruling**
        # ([#578](https://github.com/aseeber/PyFiji/issues/578)). It was written here first
        # and it cannot work: a `Plane`'s range is a value, so the runner can only see
        # *whether it differs*, and `ip.resetMinAndMax()` on an 8-bit image changes no
        # range at all while still clearing the threshold (`ByteProcessor:476-478` is
        # `setMinAndMax(0,255)` and `:472` assigns `minThreshold=NO_THRESHOLD`).
        # `command-effects.tsv`'s `Macro...` records exactly that — specimen a moves
        # `img.thr` and not `img.dmin` — so a diff-based propagation reproduces one
        # specimen and not the other. Carrying it unconditionally is worse: it fired
        # `set_display_range` for every filter and reset the threshold on `Gamma...`,
        # whose cell says it does not move.
        #
        # A filter that resets the range therefore calls `imp.reset_min_and_max()` itself,
        # which is `ip.resetMinAndMax()` reaching the image — the identity ij1 has for
        # free, because `processOneImage`'s processor **is** the `ImagePlus`'s `ip`.
        # `image_math._reset_image_min_and_max` is the worked example and names the three
        # arms that need it.

    # ------------------------------------------------------------------ small parts
    def _is_extended(self):
        """`theFilter instanceof ExtendedPlugInFilter` (`:61`, `:105`, `:130`).

        Python has no interface to test, and duck-typing on `show_dialog` alone would
        make a filter that grew the method by accident change what the runner does. Both
        methods, because ij1's interface declares both and a filter with one is not one.
        """
        return (hasattr(self.the_filter, "show_dialog")
                and hasattr(self.the_filter, "set_n_passes"))

    def _announce_slice_number(self, slice_number):
        """`announceSliceNumber`, `:432-437` — synchronized, and it has to be.

        The stack loop's background threads all write this table, and `getSliceNumber` is
        what a filter asks to find out which slice it is on. ij1 synchronizes on the
        `Hashtable` itself; a `dict` plus a lock is the same guarantee.
        """
        with self._slice_lock:
            self.slice_for_thread[threading.current_thread()] = slice_number

    def get_slice_number(self):
        """`getSliceNumber`, `:442-447` — **-1 when the calling thread is not filtering.**

        The sentinel is the interesting half: a filter that asks from the wrong thread
        gets -1 rather than an exception or a plausible 1, and ij1's own javadoc calls
        that "on error".
        """
        with self._slice_lock:
            return self.slice_for_thread.get(threading.current_thread(), -1)

    def set_dialog(self, gd):
        """`setDialog`, `:588-596` — the dialog registers itself, if it can preview.

        Called from `GenericDialog.show_dialog` and **only if the dialog has a preview
        checkbox**: the guard is `getPreviewCheckbox() != null`, so a dialog without one
        never becomes `this.gd` and `dialogItemChanged` then has nothing to do. That is
        why the two halves can be built while the preview thread is not — the wiring is
        real and the thread it would start is the named absence.
        """
        if gd is not None and self.imp is not None:                    # :589
            self.preview_checkbox = gd.get_preview_checkbox()          # :590
            if self.preview_checkbox is not None:                      # :591
                gd.add_dialog_listener(self)                           # :592
                self.gd = gd                                           # :593

    def _run_preview(self):
        """`runPreview`, `:483-555` — synchronous headless-safe preview pass."""
        if self.imp is None:
            return
        if not self._preview_active:
            self._preview_active = True
            self._original_roi = self.imp.roi                        # :488
            self.original_overlay = self.imp.get_overlay()           # :489
            self._preview_pos = self.imp.position_from_index(self.imp.current_slice)
            plane = self.imp.processor(*self._preview_pos)           # :487
            if (self.snapshot_pixels is None
                    and (self.flags & plugin_filter.NO_CHANGES) == 0):  # :493
                plane, self.snapshot_pixels = image_processor.snapshot(plane)  # :494-495
        else:
            plane = self.imp.processor(*self._preview_pos)
        if self.gd is not None:
            self.gd.preview_running(True)                            # :499
        try:
            if self.imp.roi is not self._original_roi:               # :501
                self.imp.set_roi(self._original_roi, update_display=False)  # :502
            if self.ip_changed and self.snapshot_pixels is not None:  # :508-511
                plane = image_processor.reset(plane, self.snapshot_pixels)
                view = self.imp.plane(*self._preview_pos)
                view[...] = plane.pixels
            self.ip_changed = False                                  # :512
            roi_rect, mask = self._prepare_processor(plane)          # :491
            self._announce_slice_number(self.imp.current_slice)      # :492
            start_time = time.monotonic()                            # :514
            self.pass_ = 0                                           # :515
            if self._is_extended():                                  # :516-517
                self.the_filter.set_n_passes(self.n_passes)
            result = self._process_one_image(                        # :521
                plane, roi_rect, mask, self.snapshot_pixels)
            if result is not None:
                self._write_back(result, *self._preview_pos)
            IJ.show_progress(1.0)                                    # :522
            self.preview_time = time.monotonic() - start_time        # :526
            self.imp.update_and_draw()                               # :527
        finally:
            if self.gd is not None:
                self.gd.preview_running(False)                       # :531
            IJ.show_status("")                                       # :532
            with self._slice_lock:
                self.slice_for_thread.pop(threading.current_thread(), None)  # :554

    def kill_preview(self):
        """`killPreview`, `:559-569` + `:545-554` — stop preview and revert the image."""
        if not self._preview_active:
            return
        self._preview_active = False
        if self.imp is not None:
            if self.imp.roi is not self._original_roi:
                self.imp.set_roi(self._original_roi, update_display=False)  # :546
            if self.ip_changed and self.snapshot_pixels is not None:  # :547-551
                c, z, t = self._preview_pos
                plane = self.imp.processor(c, z, t)
                restored = image_processor.reset(plane, self.snapshot_pixels)
                view = self.imp.plane(c, z, t)
                view[...] = restored.pixels
                self.ip_changed = False
            if self.imp.get_overlay() is not self.original_overlay:  # :568
                self.imp.set_overlay(self.original_overlay)
            self.imp.update_and_draw()                               # :553
        if self.gd is not None:
            self.gd.preview_running(False)
        self.snapshot_pixels = None
        self.preview_time = 0
        with self._slice_lock:
            self.slice_for_thread.pop(threading.current_thread(), None)

    def dialog_item_changed(self, gd, event):
        """`dialogItemChanged`, `:609-631` — the runner listening to its own dialog.

        **Always returns true** (ij1's javadoc says so, and the return value is what
        decides whether OK stays enabled), so the runner never disables the button; only
        the *filter's* listener can. Runs the preview pass synchronously when the
        preview checkbox is on, and reverts the snapshot when toggled off.
        """
        if self.preview_checkbox is None or self.imp is None:           # :610
            return True
        if gd is not None and self.gd is None:
            self.gd = gd
        self.preview_checkbox_on = self.preview_checkbox.state          # :611
        if self.preview_checkbox_on:                                    # :612
            self._run_preview()
            return True                                                 # :621
        if self._preview_active:                                        # :623-626
            self.kill_preview()
        return True                                                     # :630


def trace_detail(plane, slice_number, roi_rect, mask, snapshot_pixels):
    """One `run` call, in the reference's own words.

    The format is `tools/pfr_reference.js`'s, because the reference is the older of the
    two and a survey that reformatted it would be comparing its own spelling. `cls` is
    the ij1 processor class the plane's pixel type corresponds to — the one place this
    has to name a class PyFiji does not have, and it is named rather than dropped because
    `CONVERT_TO_FLOAT` is only visible as `ByteProcessor` becoming `FloatProcessor`.

    `slice_number` is `getSliceNumber()`'s answer for the calling thread, where ij1 reads
    `ip.getSliceNumber()` — the same number by a different route, because ij1's processor
    carries it and PyFiji's `Plane` does not. Under `CONVERT_TO_FLOAT` ij1 copies it onto
    the `FloatProcessor` explicitly (`:250`), which is why the converted rows report the
    slice rather than -1.
    """
    x, y, w, h = roi_rect
    if mask is None:
        mask_text = "null"
    else:
        bits = "".join("1" if v else "0" for v in np.asarray(mask).ravel())
        mask_text = f"{w}x{h}:{bits}"
    snap = "null" if snapshot_pixels is None else f"len{snapshot_pixels.size}"
    return (f"cls={_PROCESSOR_CLASS[plane.image_type]} slice={slice_number} "
            f"roi={x},{y},{w},{h} mask={mask_text} snap={snap}")


#: `ip.getClass().getSimpleName()`, which the reference records per `run` call. The four
#: subclasses ADR 0007 replaced with numpy arrays, kept as the *names* they are so the
#: trace can be compared: `COLOR_256` and `GRAY8` are both a `ByteProcessor`, which is the
#: distinction `plugin_filter.DOES_8C`'s docstring already makes.
_PROCESSOR_CLASS = {
    image_processor.GRAY8: "ByteProcessor",
    image_processor.COLOR_256: "ByteProcessor",
    image_processor.GRAY16: "ShortProcessor",
    image_processor.GRAY32: "FloatProcessor",
    image_processor.COLOR_RGB: "ColorProcessor",
}


def _reset_outside_mask(plane, snapshot_pixels, roi_rect, mask):
    """`ip.reset(ip.getMask())`, ImageProcessor's four overrides — restore what is outside.

    Only the pixels of the roi's **bounding rectangle** whose mask entry is zero go back;
    everything beyond the rectangle was never touched. `resetOutOfRoi` on a filter — which
    is what `GaussianBlur` does for itself — is the rows above and below, a different job.

    **Reachable since [#121](https://github.com/aseeber/PyFiji/issues/121)** — `mask_of`
    refused every roi that has a mask, so nothing below this line had ever run.

    All four `reset(ImageProcessor)` overrides open with
    `if (mask==null || snapshotPixels==null) return;` — so with no snapshot this returns the
    plane untouched, even for a mask of the wrong size — and then a size check that throws
    before touching a pixel:

        if (mask.getWidth()!=roiWidth||mask.getHeight()!=roiHeight)
            throw new IllegalArgumentException(maskSizeError(mask));

    `maskSizeError` (`ImageProcessor.java:2652-2655`) is the message, verbatim.
    **It cannot fire through the runner, and that is a fact about `setRoi` rather than
    about this method.** The obvious way to reach it — an oval hanging off an edge, where
    the roi's own bounds are bigger than the clipped rectangle — is exactly the case
    `image_processor.set_roi_mask` handles: ij1 crops the mask to the intersection at
    `:866-873` and drops it entirely at `:878-879` if it still disagrees, so a filter is
    never handed a pair that disagrees. Transcribed anyway, because ij1 asserts it anyway
    and because a caller that builds `(rect, mask)` by hand — every test below that does —
    reaches it by the same door. Without it the mismatch would surface as numpy's
    `cannot reshape array of size 42`: a `ValueError` of the right *type* naming neither
    the mask nor the roi.

    **The check reads the mask's `shape`, where ij1 reads two fields beside a flat array.**
    A `ByteProcessor` carries `width`/`height` next to a 1-D `byte[]`; PyFiji's mask is a
    `(height, width)` ndarray and its shape *is* those two fields, so a 2-D array is the
    contract rather than a convenience. This line used to `reshape(h, w)` instead, which
    would have accepted a flat mask of the right length and silently invented its width —
    the one input the guard exists to reject.
    """
    if snapshot_pixels is None:      # `ByteProcessor.java:192-194`: `snapshotPixels==null` returns
        return plane                 # quietly, BEFORE the mask-size check below
    x, y, w, h = roi_rect
    mask = np.asarray(mask)
    if mask.ndim != 2:
        raise ValueError(f"Mask is {mask.ndim}-D; a mask carries its own height and width")
    mask_h, mask_w = mask.shape
    if mask_w != w or mask_h != h:                         # `ByteProcessor.java:195-196`
        raise ValueError(f"Mask size ({mask_w}x{mask_h}) != ROI size ({w}x{h})")
    pixels = np.array(plane.pixels, copy=True)
    inside = mask != 0
    window = pixels[y:y + h, x:x + w]
    original = np.asarray(snapshot_pixels).reshape(plane.pixels.shape)[y:y + h, x:x + w]
    pixels[y:y + h, x:x + w] = np.where(inside, window, original)
    return plane.like(pixels)
