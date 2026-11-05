"""TRANSCRIPTION — ij/plugin/ContrastEnhancer.java, whole.

The one `Process` row `IJ_Props.txt:196` registers — `Enhance Contrast...`, with no
argument — plus the six public methods other ij1 classes reach this one through.
Findings: `docs/wayfinder/contrast-enhancer-rows.md`
([#358](https://github.com/aseeber/PyFiji/issues/358)).

THE ROW IS SPECIMEN-DEPENDENT AND ITS PURPOSE-BUILT REFERENCE MEASURES A SECOND CLASS
=====================================================================================

`docs/wayfinder/command-effects.tsv:266` records this row as `OK` on both specimens with
one observable apiece — `img.dmax=255>254` and a threshold cleared on the 8-bit one,
`img.dmin=60000>61576; img.dmax=65535>61846` on the 16-bit one. Those two cells say the
row moves a **display range** and say nothing about how it picks one, which is why ADR
0014:141 files the row at the specimen-dependent tier and makes it owe a purpose-built
reference: `docs/wayfinder/contrast-enhancer-reference.tsv`, 546 rows measured from
`ij-1.54p.jar` under `jjs` with no Fiji running and no file opened.

**Half of that reference is about `ij.process.ImageStatistics`, and it has to be.** This
class computes nothing: it calls `ImageStatistics.getStatistics(ip, MIN_MAX, null)`
(`:112`, `:119`) and then reads seven fields off the result. A wrong `binSize` and a wrong
histogram scan arrive as one wrong `dmax`, so the reference records the statistics
themselves beside the range they produce — and `image_statistics.py` is the class those
cells grade. That module's header is where the four subclasses' disagreements are written
down.

`saturated/200.0` IS A HALF AT EACH END, AND THE COMPARISON IS STRICT
=====================================================================

`getMinAndMax` (`:173-206`) is the whole of the row's arithmetic and it is eleven lines:

    if (saturated>0.0)
        threshold = (int)(stats.pixelCount*saturated/200.0);
    else
        threshold = 0;
    ...
    do { i++; count += histogram[i]; found = count>threshold; } while (!found && i<maxindex);

Three separate rules, each falsifiable on its own specimen and each measured:

  * **`/200.0` and not `/100.0`** — the percentage is split between the two ends, so
    `saturated=0.35` clips 0.175% at each. A transcription that divided by 100 is right
    about the shape and wrong about every number.
  * **`(int)` and not a round.** 768 pixels at 0.35% is 1.344, so the threshold is 1.
  * **`count>threshold` and not `>=`.** `spike8` is built on that one: one pixel at grey
    5 and two at grey 9, so the cumulative count after bin 5 is exactly 1, which the
    strict comparison rejects, and after bin 9 it is 3, which it accepts. Measured
    `hmin=9`; a `>=` says 5.

And the loop's guard is the fourth rule. `saturated=200` makes the threshold the whole
pixel count, so no cumulative count is ever greater and both do/while loops run to their
bound: `hmin` comes out at the top index and `hmax` at 0. Measured on `spike8`:
`(255, 0)`. That is `hmax < hmin`, and `if (hmax>hmin)` at `:135` is what makes the row a
silent no-op rather than an inverted range — the guard is reachable, and `flat8` reaches
it the other way, with `hmin == hmax` on a single-valued image.

A 16-BIT IMAGE'S RANGE IS TWO RAW INDICES AND EVERY OTHER TYPE'S IS A BIN EDGE
==============================================================================

`:136-141` is the line that decides what the row actually writes:

    double min = stats.histMin+hmin*stats.binSize;
    double max = stats.histMin+hmax*stats.binSize;
    if (stats.histogram16!=null && ip instanceof ShortProcessor) {
        min = hmin;
        max = hmax;
    }

`histogram16` is non-null for exactly one pixel type, so a `ShortProcessor` throws the
binning away and uses the raw histogram's indices — which are pixel values. Every other
type scales `hmin` back through `histMin` and `binSize`, and those two are a different
formula per type (`image_statistics`' header). The `&&` is not redundant either: a
`StackStatistics` over a 16-bit stack also fills `histogram16`, so the second term is what
keeps the raw arm off a `FloatProcessor` handed a stack's statistics.

`setProcessStack` WRITES A FIELD THAT IS NOT IN ITS NAME
========================================================

    public void setProcessStack(boolean processStack) {
        this.processStack = processStack;
        this.normalize = true;
    }

`:351-354`, and `setNormalize`, `setEqualize`, `setSaturated` and `setUseStackHistogram`
each write exactly the one field they name. So a caller that asks for a stack gets a
**normalisation** it did not ask for, and `showDialog` reaches the same state by a
different route — `if (processStack && !equalize) normalize = true` (`:91-92`). The
reference records the flag after the setter (`nflag`) rather than inferring it, because
this is the only one of the five setters whose name is not the whole of what it writes.

It is not the only method in the class with a side effect its name does not carry:
`stretchHistogram(ImageProcessor, double)` clears `useStackHistogram` on its first line
(`:128`). The difference is that the overload's clearing is *load-bearing* — a one-slice
wrapper image cannot have a stack histogram — where this one is a convenience the caller
cannot decline.

WHAT ADR 0007 MOVES, AND WHERE THE SEAM IS
==========================================

ij1 mutates an `ImageProcessor`: `ip.setMinAndMax(min, max)` changes the display range of
the object the `ImagePlus` is holding. PyFiji's `Plane` is frozen and detached
(`image_processor.py:14-18`) and the range lives on the image's LUTs, so the three
`stretchHistogram` overloads split three ways here:

    stretch_histogram(imp, saturated)              the row's own door; writes
                                                   `imp.set_display_range`
    stretch_histogram_ip(plane, saturated)         `:127-130`, the two-argument overload —
                                                   returns a new `Plane`. This is the door
                                                   `RankFilters.setDisplayRange` uses
                                                   (`RankFilters.java:845`), and
                                                   `rank_filters.set_display_range` is now
                                                   a call to it rather than a refusal
    stretch_histogram_stats(plane, saturated,      `:132-156`, the three-argument one; takes
                            stats, rect, mask,     `imp` when the caller has one, because
                            imp)                   that is what mutating the image's
                                                   processor means here

The pixels are a different matter and need no seam: `normalize` and `equalize` write
through `plane.pixels`, which is a view into the image's plane source, so a stack's slices
change in place exactly as ij1's do.

THE ROW RUNS, EXCEPT WITH AN AREA SELECTION ON ANYTHING BUT AN RGB IMAGE
========================================================================

`showDialog` adds one checkbox for an area roi and the bit depth chooses its label
(`:61-64`):

    String label = bitDepth==24?"Update entire image":"Update all when normalizing";

**The second one does not fit.** On ij1's own advances at `Dialog 12` — the font a
`GenericDialog` has, and the only one PyFiji can draw — that checkbox wants **195 px**
where the dialog's two columns give **178 px**, so `generic_dialog.layout` raises
[#324](https://github.com/aseeber/PyFiji/issues/324)'s `GridBagLayout's column-growth
pass`. It refuses under the crude 7-px measurer too (228 against 206), so this is not a
font artefact; the zero-width measurer refuses one cell earlier, on the `%` units panel,
and therefore says nothing about the cause.

Three consequences, and the first is why the row is still `runs`:

  * **No new mechanism name.** `command_survey.MECHANISM_NAMES` declares that pass
    already, for `ij.gui.RoiDefaultsDialog` ([#302](https://github.com/aseeber/PyFiji/issues/302))
    and `ij.plugin.filter.Printer` ([#308](https://github.com/aseeber/PyFiji/issues/308)).
    This is the third dialog to reach it.
  * **The classification is honest rather than lucky.** ADR 0014's reference measured this
    row `OK` on both specimens (`command-effects.tsv:266`), and the arm it measured has no
    area selection. So the row runs where a click usually lands and refuses by an
    already-named mechanism where it does not — `rank_filters`' arrangement, and
    `printer`'s.
  * **17 px, which is `Printer`'s margin exactly.** Its `Center on page` wants 124 px
    against 107 px given. Two dialogs, different strings, the same shortfall — and both
    include `addCheckbox`'s own 20 px left inset (`GenericDialog.java:534`), which is a
    tenth of the width the columns give and is therefore load-bearing.

`tests/test_contrast_enhancer.py`'s
`test_an_area_selection_overflows_the_dialog_on_the_only_font_pyfiji_can_draw` pins all
three measurers, and the RGB branch that *does* lay out.

TWO CALLS THAT LOOK LIKE ABSENCES AND ARE BUILT
===============================================

Both are worth a sentence because a reader of the Java would go looking for them, and both
are spelled in **PyFiji's** names below rather than ij1's: a Java call name inside a
paragraph about what is missing reads to `tools/silent_arms.py` as the absent subject,
which is [#351](https://github.com/aseeber/PyFiji/issues/351)'s finding and cost this file
two `stale:` findings before these two sentences were rewritten.

`generic_dialog.add_help` is one line and `show_dialog` calls it at `:71`; the URL it takes
is `ij.URL2 + "/docs/menus/process.html#enhance"`, which is the one string in this class a
reader would otherwise hunt for in `IJ_Props.txt`.

`generic_dialog.add_help`'s argument is `ij.URL2`, **module state and not a field of
`IJ`** — `IJ.URL2` is the spelling a reader of the Java writes and it is an
`AttributeError` here, which the row's own end-to-end test found and nothing else could:
every one of the reference's 546 cells enters through a public method and no public method
opens a dialog. `browser_launcher.py:72` imports it the same way.

`ij.IJ.alt_key_down` is built and is a flat `return False` (`ij.py:977-990`), so
`classic_equalization` is unreachable from a PyFiji gesture and the square-root arm of
`_weighted_values` is the only one a click can take. The classic arm is transcribed and
driven from `tests/test_contrast_enhancer.py` against the reference's own `classic` rows,
which is the arrangement `edm.set_output_type` has for the three arms no built row reaches.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * ~~**`equalize(imp)`'s 32-bit arm** (`:253-256`), which shows a message box and then
    returns.~~ **Built by [#509](https://github.com/aseeber/PyFiji/issues/509)**, and the
    old entry is worth keeping as a refuted one because it was wrong in a way only the fix
    makes visible. It read: *"`ij.py:886-889` already ruled that `ij.gui.MessageDialog` is a
    raw modal `java.awt.Dialog` and genuinely has no stand-in here, and `ij.IJ.error` is not
    it: `error` aborts the macro where a plain message box does not, and this arm's caller
    carries on to redraw the image."* The `IJ.error` half is exactly right and is why the arm
    could not be redirected. The `MessageDialog` half quoted a ruling about a **class** and
    applied it to a **method**: `IJ.showMessage`'s `ij==null` arm (`IJ.java:816-817`) is a
    `System.out.println`, so a headless PyFiji does neither of the three things `error` does
    and the caller carries on exactly as the entry said it should. The decision this entry
    *did* get right survives unchanged and is now cheap rather than principled: **it was a
    raise at the site and not an entry in `MENU_GAPS`**, so when the mechanism landed the row
    needed no re-declaration at all. `rank_filters.set_display_range` argues that choice in
    the same words, and this is the first time it has been read back after a landing.
  * ~~**The clipboard's paste state** (`:27`).~~ **BUILT AT
    [#642](https://github.com/aseeber/PyFiji/issues/642)**, and the sentence that stood here
    — *"nothing here can be in a paste"* — was a claim about the tree and not about this
    class: ij1 puts the call here precisely because something *can* be, and what made it
    true was that no `Roi` in this port could hold a clipboard. `image_plus.trim_processor`,
    whose ruling this entry cited, is built now too and is `:23`'s own statement.
  * **`Undo.TRANSFORM`'s restore** (`:29`). `undo.setup(undo.TRANSFORM, imp)` is correct
    and built — it records the tag and saves nothing, which is ij1's own behaviour for a
    type whose `undo` switch has no case (`undo.py:50-63`) — but `Edit ▸ Undo` after this
    row will not put the pixels back. Named because `undo.py:31` already lists this class
    among `TRANSFORM`'s seven call sites.
  * **A non-rectangular selection.** `updateSelectionOnly`'s mask arm goes through
    `plugin_filter_runner.mask_of`, which refuses a polygon, freehand, traced or composite
    roi by name (`plugin_filter_runner.py:301-306`). That refusal is that module's and is
    reached rather than repeated here.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import shortfall
from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32
from pyfiji.ij1.measurements import MIN_MAX, MODE

#: **The base class and not a subclass of it** — `rank_filters`' ruling, for its reason:
#: `tests/test_refusal_hierarchy.py` keeps a closed list of the modules that narrow the
#: sentence, and nothing catches a contrast refusal specifically.
#:
#: **This module raises nothing as of
#: [#509](https://github.com/aseeber/PyFiji/issues/509)** — its one `raise` was the 32-bit
#: notice — and the alias is kept rather than deleted with it, because the ruling above is
#: about which *class* this module would use and that question outlives the one site that
#: asked it. `tests/test_refusal_hierarchy.py` reads the name, not a raise.
NotTranscribed = shortfall.NotTranscribed

#: `:10`, `static final double defaultSaturated = 0.35`. The dialog's opening value and
#: the field initialiser both come from here, and the reference's `statics` row is what
#: says a transcription did not invent a different one.
DEFAULT_SATURATED = 0.35

#: `:11-12`, the two class statics. **Only `showDialog` reads or writes them** (`:49-50`,
#: `:94-95`), so they are the dialog's memory between clicks and nothing else touches
#: them — which is why they are module state here rather than fields, exactly as
#: `image_calculator`'s remembered choices are.
_g_saturated = DEFAULT_SATURATED
_g_equalize = False


def g_saturated() -> float:
    """`gSaturated`, `:11`. A reader, so the reference can assert the initial value."""
    return _g_saturated


def g_equalize() -> bool:
    """`gEqualize`, `:12`."""
    return _g_equalize


#: `equalize`'s 32-bit notice, `ContrastEnhancer.java:254`. The title is the class's name with
#: a space and the body carries ij1's full stop, which the old refusal sentence quoted and
#: nothing executed; these are the literals `IJ.show_message` is handed now.
MESSAGE_TITLE = "Contrast Enhancer"
MESSAGE_32_BIT = "Equalization of 32-bit images not supported."

# **`NOT_TRANSCRIBED` and `_refuse` are gone**, removed by
# [#509](https://github.com/aseeber/PyFiji/issues/509). The table held one key and the raiser
# had one caller, and the sentence was:
#
#     a modal message box, which `Equalize histogram` needs on a 32-bit image and on no other
#     type: ContrastEnhancer.java:254 is IJ.showMessage("Contrast Enhancer", "Equalization of
#     32-bit images not supported.") and then a return, so the row has to say no and carry on.
#     ij.gui.MessageDialog is a raw modal java.awt.Dialog (ij.py's showMessage ruling) and
#     IJ.error is not it, because error aborts the macro where showMessage does not
#
# Every clause of it is still true except the one that decided the arm. *"ij.py's showMessage
# ruling"* was a ruling about `ij.gui.MessageDialog`, which is still absent; `IJ.showMessage`
# is a different thing and has an `ij==null` arm (`IJ.java:816-817`). So the arm **says no and
# carries on**, which is what the sentence itself said it had to do.


class ContrastEnhancer:
    """`ij.plugin.ContrastEnhancer`, `:9-360`. `run(arg)` is the menu entry point.

    Two fields are renamed and both because Python has one namespace where Java has two:
    ij1's `equalize` field collides with its three `equalize` methods and is
    `equalize_flag` here, and its `max`/`range` pair — used only inside the private
    `equalize(ip, histogram)` — are `max_value` and `value_range`. Every other field keeps
    ij1's name, snake-cased, and carries the line that initialises it.
    """

    def __init__(self):
        self.saturated = DEFAULT_SATURATED          # :13
        #: `:14`, and both are written only by the private `equalize(ip, histogram)`.
        self.max_value = 0
        self.value_range = 0
        self.classic_equalization = False           # :15
        #: `:16`. **0 until `run` sets it**, and `stretchHistogram`'s stack arm reads
        #: `this.stackSize==0?stack.size():this.stackSize` (`:106`) — so through any door
        #: but `run` the whole stack is walked.
        self.stack_size = 0
        self.update_selection_only = False          # :17
        self.equalize_flag = False                  # :18, ij1's `equalize` field
        self.normalize = False                      # :18
        self.process_stack = False                  # :18
        self.use_stack_histogram = False            # :18
        self.entire_image = False                   # :18

    # -- the menu entry point -------------------------------------------------
    def run(self, arg):
        """`run(String)`, `:20-41` — the row.

        `imp.trimProcessor()` (`:23`) is `image_plus.trim_processor`, which is an empty
        body with a docstring saying why (PyFiji has no processor-level snapshot to trim),
        so it costs nothing and is called rather than skipped.

        **`Undo.setup` takes one of two arms on the stack size** (`:28-31`) and the else
        is `Undo.reset()`, not a second `setup`. So a single-image run leaves a
        `TRANSFORM` slot and a stack run *empties* whatever slot was there — which is what
        `command-effects.tsv:266`'s `undo=1>0` records on both specimens, both of them
        stacks.

        `:36-39`'s post-hoc `setMinAndMax` is the one place the row touches the range
        after the histogram work, and its second argument is
        `ip.getBitDepth()==32?1.0:ip.maxValue()` — 1.0 for a float image because
        `normalizeFloat` has just mapped it into 0..1.
        """
        from pyfiji.ij1 import image_processor, undo
        from pyfiji.ij1.ij import IJ

        imp = IJ.get_image()                                    # :21
        if imp is None:
            return
        self.stack_size = imp.stack_size()                      # :22
        imp.trim_processor()                                    # :23
        if not self.show_dialog(imp):                           # :24-25
            return
        # `:26-27`, built at [#642](https://github.com/aseeber/PyFiji/issues/642).
        # **The order against `:23`'s `trimProcessor` is ij1's and it is not redundant**:
        # `trimProcessor` ends a paste too (`ImagePlus.java:1000-1001`), but only when the
        # image is *unlocked*, and `:24`'s dialog sits between the two — so a paste that
        # survived a locked image still lands here, before `Undo.setup` re-arms the slot.
        roi = imp.roi                                           # :26
        if roi is not None:
            roi.end_paste(imp)                                  # :27
        if self.stack_size == 1:                                # :28-29
            undo.Undo.setup(undo.TRANSFORM, imp)
        else:                                                   # :30-31
            undo.Undo.reset()
        if self.equalize_flag:                                  # :32-33
            self.equalize(imp)
        else:                                                   # :34-35
            self.stretch_histogram(imp, self.saturated)
        if self.normalize:                                      # :36-39
            depth = imp.bit_depth()
            top = (1.0 if depth == 32
                   else image_processor.max_value(imp.image_type))
            imp.set_display_range(0, top)
        imp.repaint_window()                                    # :40, updateAndDraw

    def show_dialog(self, imp) -> bool:
        """`showDialog(ImagePlus)`, `:43-98` — six widgets, and which six depends.

        The dialog is **conditional in three places**, and each condition removes a
        `getNext*` reader as well as a widget, so the read order at `:75-88` is the same
        set of branches a second time. Getting one of the six wrong shifts every later
        read by one field, which is the failure mode `generic_dialog`'s macro path makes
        silent rather than loud.

        `normalize_all` is rewritten to `process_all` in the options string (`:45-46`)
        before anything reads it — a back-compatibility alias for a recorded macro, and
        the one line of this method that runs before `isMacro` is even decided.

        The two statics are read only when a human is driving (`:48-51`) and written back
        only then (`:93-96`), so a macro neither sees nor disturbs the dialog's memory.

        `saturated` is clamped to 0..100 **here and not in `stretchHistogram`** (`:89-90`),
        which is why the public method answers a negative or a 200 at all — the reference's
        `sat=-1` and `sat=200` rows are that gap, and they are reachable from
        `RankFilters` and from any other caller of the public method.
        """
        from pyfiji.ij1 import generic_dialog, macro
        # **`URL2` is module state and not a field of `IJ`**, which `browser_launcher` also
        # imports this way (`browser_launcher.py:72`). ij1 has it as a static on the class,
        # so `IJ.URL2` is the spelling a reader of the Java writes — and it is an
        # `AttributeError` here. Found by the row's own end-to-end test and by nothing else:
        # the reference drives the public methods, which never open a dialog.
        from pyfiji.ij1.ij import IJ, URL2

        global _g_saturated, _g_equalize

        options = macro.get_options() if IJ.is_macro() else None        # :44
        if options is not None and "normalize_all" in options:          # :45-46
            macro.set_options(options.replace("normalize_all", "process_all"))
        is_macro = options is not None                                  # :47
        if not is_macro:                                                # :48-51
            self.equalize_flag = _g_equalize
            self.saturated = _g_saturated
        bit_depth = imp.bit_depth()                                     # :52
        composite = bool(imp.composite)                                 # :53
        if composite:                                                   # :54
            self.stack_size = 1
        roi = imp.roi                                                   # :55
        area_roi = roi is not None and roi.is_area() and not composite  # :56
        gd = generic_dialog.GenericDialog("Enhance Contrast")           # :57
        gd.add_numeric_field("Saturated pixels:", self.saturated, 2, 5, "%")   # :58
        if bit_depth != 24 and not composite:                           # :59-60
            gd.add_checkbox("Normalize", self.normalize)
        if area_roi:                                                    # :61-64
            label = ("Update entire image" if bit_depth == 24
                     else "Update all when normalizing")
            gd.add_checkbox(label, self.entire_image)
        gd.add_checkbox("Equalize histogram", self.equalize_flag)       # :65
        if self.stack_size > 1:                                         # :66-70
            if not composite:
                gd.add_checkbox(f"Process_all {self.stack_size} slices", self.process_stack)
            gd.add_checkbox("Use stack histogram", self.use_stack_histogram)
        gd.add_help(URL2 + "/docs/menus/process.html#enhance")          # :71
        gd.show_dialog()                                                # :72
        if gd.was_canceled:                                             # :73-74
            return False
        self.saturated = gd.get_next_number()                           # :75
        if bit_depth != 24 and not composite:                           # :76-79
            self.normalize = gd.get_next_boolean()
        else:
            self.normalize = False
        if area_roi:                                                    # :80-85
            self.entire_image = gd.get_next_boolean()
            self.update_selection_only = not self.entire_image
            if not self.normalize and bit_depth != 24:
                self.update_selection_only = False
        self.equalize_flag = gd.get_next_boolean()                      # :86
        self.process_stack = (gd.get_next_boolean() if self.stack_size > 1
                              else False)                               # :87
        self.use_stack_histogram = (gd.get_next_boolean() if self.stack_size > 1
                                    else False)                         # :88
        if self.saturated < 0.0:                                        # :89
            self.saturated = 0.0
        if self.saturated > 100.0:                                      # :90
            self.saturated = 100.0
        if self.process_stack and not self.equalize_flag:               # :91-92
            self.normalize = True
        if not is_macro:                                                # :93-96
            _g_equalize = self.equalize_flag
            _g_saturated = self.saturated
        return True

    # -- stretchHistogram, three overloads ------------------------------------
    def stretch_histogram(self, imp, saturated) -> None:
        """`stretchHistogram(ImagePlus, double)`, `:100-125` — the row's own door.

        Four arms decided by two flags, and the order of the two tests is the finding:
        `useStackHistogram` is consulted **first and unconditionally** (`:102-103`), so a
        stack histogram is computed even when `processStack` is false and the range then
        applies to one slice out of a whole stack's statistics. That is the
        `-+useStackHistogram` row of the reference's `stack` group, and it is a different
        answer from every other combination on all three stack specimens.

        `int size = this.stackSize==0?stack.size():this.stackSize` (`:106`) is why the
        public door walks the whole stack: `stackSize` is only ever set by `run`.
        """
        from pyfiji.ij1 import image_statistics, image_stack
        from pyfiji.ij1.ij import IJ

        stats = None
        if self.use_stack_histogram:                            # :102-103
            stats = image_statistics.stack_statistics(imp)
        rect = imp.roi.bounds_rect() if imp.roi is not None else None
        mask = self._mask_of(imp)
        if self.process_stack:                                  # :104-114
            stack = image_stack.stack_of(imp)
            size = stack.size() if self.stack_size == 0 else self.stack_size    # :106
            for i in range(1, size + 1):                        # :107
                IJ.show_progress_index(i, size)                 # :108
                plane = stack.get_processor(i)                  # :109
                if not self.use_stack_histogram:                # :111-112
                    stats = image_statistics.get_statistics(plane, MIN_MAX, None, rect)
                self.stretch_histogram_stats(plane, saturated, stats,
                                             rect=rect, mask=mask, imp=imp)     # :113
        else:                                                   # :115-124
            plane = imp.processor()                             # :116
            if stats is None:                                   # :118-119
                stats = image_statistics.get_statistics(plane, MIN_MAX, None, rect)
            if imp.composite:                                   # :120-121
                self.stretch_composite_image_histogram(imp, saturated, stats)
            else:                                               # :122-123
                self.stretch_histogram_stats(plane, saturated, stats,
                                             rect=rect, mask=mask, imp=imp)

    def stretch_histogram_ip(self, plane, saturated):
        """`stretchHistogram(ImageProcessor, double)`, `:127-130` — and it clears a flag.

            useStackHistogram = false;
            stretchHistogram(new ImagePlus("", ip), saturated);

        **The `useStackHistogram = false` is not defensive**, it is what makes this
        overload answerable: the wrapper `ImagePlus` is one slice, so a stack histogram
        would be that slice's histogram under another name, and ij1 clears the flag rather
        than letting the two paths agree by accident.

        This is the door `RankFilters.setDisplayRange` uses after a variance or a top-hat
        on anything that is not a `ByteProcessor` or a `ColorProcessor`
        (`RankFilters.java:844-845`), so `rank_filters.set_display_range` is a call to
        this method rather than the refusal it was before #358.

        **The wrapper image is built rather than short-circuited**, and on one pixel type
        that is the difference between an answer and a refusal. `ip.setMinAndMax` on a
        `ColorProcessor` is not a range write at all — it rescales the pixels through a
        ramp and forces the alpha byte opaque (`ColorProcessor.java:161-186`), and PyFiji's
        transcription of that method is `color_processor.set_min_and_max`, which takes an
        `ImagePlus` because the range it stores lives there. So an RGB plane handed to this
        door needs an image, ij1 makes one on this very line, and
        `image_plus.ImagePlus.from_array` shares the pixel array rather than copying it —
        so the rescale reaches the caller's plane exactly as ij1's reaches the caller's
        processor.

        Returns the wrapper's processor, because the range and the pixels are both the
        answer and the wrapper is thrown away.
        """
        from pyfiji.ij1 import image_plus

        self.use_stack_histogram = False                        # :128
        imp = image_plus.ImagePlus.from_array("", plane.pixels,
                                              image_type=plane.image_type)   # :129
        self.stretch_histogram(imp, saturated)                  # :129
        return imp.processor()

    def stretch_histogram_stats(self, plane, saturated, stats, rect=None, mask=None,
                                imp=None):
        """`stretchHistogram(ImageProcessor, double, ImageStatistics)`, `:132-156`.

        The eleven lines that turn two bin indices into a range or a table. Returns
        `(plane, rect_after)` — the second because `ip.resetRoi()` at `:143` is a *state
        change on the processor* that `updateSelectionOnly` decides, and the reference
        records the rectangle that survived.

        **`ip.reset(mask)` in the else arm restores nothing**, and that is worth not
        collapsing. `:147-151` snapshots, calls `setMinAndMax`, then resets through the
        mask — but `setMinAndMax` changes no pixel, so the snapshot and the reset are a
        no-op pair on this branch. They are there because `applyTable` (`:228-236`) has the
        same shape and needs them, and ij1 spells the shape twice.

        `imp` is ADR 0007's seam: mutating the range of the processor an `ImagePlus` is
        holding is `imp.set_display_range` here, and the module header says why there is a
        parameter where ij1 has none.
        """
        from pyfiji.ij1 import image_processor

        hmin, hmax = self.get_min_and_max(plane, saturated, stats)      # :133-134
        if hmax > hmin:                                                 # :135
            minimum = stats.hist_min + hmin * stats.bin_size            # :136
            maximum = stats.hist_min + hmax * stats.bin_size            # :137
            if stats.histogram16 is not None and plane.image_type == GRAY16:   # :138-141
                minimum = float(hmin)
                maximum = float(hmax)
            if not self.update_selection_only:                          # :142-143
                rect = None
            if self.normalize:                                          # :144-145
                plane = self.normalize_plane(plane, minimum, maximum,
                                             rect=rect, mask=mask, imp=imp)
            elif self.update_selection_only:                            # :147-151
                snapshot = None
                if mask is not None:
                    plane, snapshot = image_processor.snapshot(plane)
                plane = self._set_range(plane, minimum, maximum, imp)
                if mask is not None:
                    plane = self._reset_masked(plane, snapshot, rect, mask)
            else:                                                       # :152-153
                plane = self._set_range(plane, minimum, maximum, imp)
        return plane, image_processor.set_roi(plane, rect)

    def stretch_composite_image_histogram(self, imp, saturated, stats) -> None:
        """`stretchCompositeImageHistogram`, `:158-171` — `:132-156` with two lines gone.

        No `normalize`, no `updateSelectionOnly`, no `resetRoi`: a composite image's range
        is `imp.setDisplayRange(min, max)` and nothing else. And the raw-index arm tests
        `imp.getBitDepth()==16` (`:165`) where the sibling tests
        `ip instanceof ShortProcessor` — the same condition read off the image instead of
        off the processor, which for a composite is the only place it can be read.

        `imp.set_display_range` on a composite writes **only the current channel's** LUT
        (`image_plus.py:1952-1953`), which is `CompositeImage.setDisplayRange`'s own
        semantics, so this needs nothing `composite_image` does not already have.
        """
        plane = imp.processor()                                         # :159
        hmin, hmax = self.get_min_and_max(plane, saturated, stats)      # :160-161
        if hmax > hmin:                                                 # :162
            minimum = stats.hist_min + hmin * stats.bin_size            # :163
            maximum = stats.hist_min + hmax * stats.bin_size            # :164
            if stats.histogram16 is not None and imp.bit_depth() == 16:  # :165-168
                minimum = float(hmin)
                maximum = float(hmax)
            imp.set_display_range(minimum, maximum)                     # :169

    def get_min_and_max(self, plane, saturated, stats) -> tuple[int, int]:
        """`getMinAndMax(ImageProcessor, double, ImageStatistics)`, `:173-206`.

        The module header states the four rules this method is; the code is the code.

        `hsize` is `histogram.length` and **not 256** on a 16-bit image: `histogram16` is
        `ShortProcessor.getHistogram2()`'s `max+1` array whenever the roi is under 250000
        pixels, so `maxindex` is the brightest pixel's value rather than 65535
        (`image_statistics.get_histogram2`). It cannot move `hmin`/`hmax` — every bin the
        shorter array drops is empty by construction — but it is what `hsize` *is*, and
        the reference records it.

        Both loops are `do/while`, so `histogram[0]` and `histogram[hsize-1]` are read
        before either guard is tested. A transcription with a `while` at the top answers
        the same on every specimen except an empty histogram, where ij1 reads bin 0 and a
        `while` reads nothing.
        """
        histogram = stats.histogram
        if stats.histogram16 is not None and plane.image_type == GRAY16:   # :177-178
            histogram = stats.histogram16
        hsize = len(histogram)                                          # :179
        if saturated > 0.0:                                             # :180-181
            threshold = int(stats.pixel_count * saturated / 200.0)
        else:                                                           # :182-183
            threshold = 0
        maxindex = hsize - 1                                            # :187

        i = -1                                                          # :184
        found = False
        count = 0
        while True:                                                     # :188-192
            i += 1
            count += int(histogram[i])
            found = count > threshold
            if found or i >= maxindex:
                break
        hmin = i                                                        # :193

        i = hsize                                                       # :195
        count = 0
        while True:                                                     # :197-201
            i -= 1
            count += int(histogram[i])
            found = count > threshold
            if found or i <= 0:
                break
        hmax = i                                                        # :202
        return hmin, hmax                                               # :203-205

    # -- normalize ------------------------------------------------------------
    def normalize_plane(self, plane, minimum, maximum, rect=None, mask=None, imp=None):
        """`normalize(ImageProcessor, double, double)`, `:208-226`.

            int min2 = 0;
            int max2 = 255;
            int range = 256;
            if (ip instanceof ShortProcessor)
                {max2 = 65535; range=65536;}
            else if (ip instanceof FloatProcessor)
                normalizeFloat(ip, min, max);

        **There is no `return` after `normalizeFloat`.** A float image is mapped into
        0..1 by that call and then a 256-entry table is built for it anyway and handed to
        `applyTable`, whose `FloatProcessor` override is an **empty body**
        (`FloatProcessor.java:444`). So the table is dead work on exactly one of the four
        pixel types, and the observable is identical either way — which is why this is a
        note and not a divergence. It is transcribed with the table built, because a
        transcription that returned early would be right about the pixels and wrong about
        what the method does.

        `min2` is assigned and never read, in ij1 as here — `gaussian_blur.run`'s ruling on
        an unread local applies and it is absent rather than kept.

        **`i<=min` and `i>=max` compare an `int` loop counter against a `double`**
        (`:218-220`), so a window at 10.5 clamps at 10 on the low side and at 11 on the
        high side, and one where `max<min` degenerates into a threshold at `min` — every
        `i` is caught by one of the two arms and the ramp is unreachable. The reference's
        `normdirect` group sweeps six windows across that.
        """
        max2 = 255                                                      # :210
        value_range = 256                                               # :211
        if plane.image_type == GRAY16:                                  # :212-213
            max2 = 65535
            value_range = 65536
        elif plane.image_type == GRAY32:                                # :214-215
            plane = self.normalize_float(plane, minimum, maximum)
        i = np.arange(value_range, dtype=np.float64)                    # :217
        lut = np.where(i <= minimum, 0,                                 # :218-219
                       np.where(i >= maximum, max2,                     # :220-221
                                _truncate((i - minimum) / _span(maximum, minimum)
                                          * max2)))                    # :222-223
        return self.apply_table(plane, lut.astype(np.int64), rect=rect, mask=mask,
                                imp=imp)                               # :225

    def normalize_float(self, plane, minimum, maximum):
        """`normalizeFloat(ImageProcessor, double, double)`, `:238-250`.

            double scale = max>min?1.0/(max-min):1.0;
            ...
            v = pixels[i] - min;
            if (v<0.0) v = 0.0;
            v *= scale;
            if (v>1.0) v = 1.0;
            pixels[i] = (float)v;

        **`int size = ip.getWidth()*ip.getHeight()`** — the roi is ignored here where
        `applyTable` respects it, so `updateSelectionOnly` on a 32-bit image maps the whole
        plane and then restores the outside through the mask. That asymmetry is ij1's and
        the reference's `selonly` group measures it on `f32`.

        The three float specials fall out of the comparisons rather than being handled:
        `NaN` fails both `v<0.0` and `v>1.0` and survives as `NaN`; `-inf` is caught by the
        first and becomes 0.0; `+inf` is caught by the second and becomes 1.0. `nan32`
        carries all three.

        Mutates `plane.pixels` in place, because a `Plane`'s pixels are a view into the
        image's plane source and ij1's write reaches the image the same way.
        """
        from pyfiji.ij1 import float_processor

        scale = 1.0 / (maximum - minimum) if maximum > minimum else 1.0    # :239
        v = np.asarray(plane.pixels, dtype=np.float64) - minimum           # :244
        v = np.where(v < 0.0, 0.0, v)                                      # :245
        v = v * scale                                                      # :246
        v = np.where(v > 1.0, 1.0, v)                                      # :247
        plane.pixels[:] = float_processor.java_float(v)                    # :248
        return plane

    def apply_table(self, plane, lut, rect=None, mask=None, imp=None):
        """`applyTable(ImageProcessor, int[])`, `:228-236`.

            if (updateSelectionOnly) {
                ImageProcessor mask = ip.getMask();
                if (mask!=null) ip.snapshot();
                    ip.applyTable(lut);
                if (mask!=null) ip.reset(mask);
            } else
                ip.applyTable(lut);

        The stray indentation on the middle `applyTable` is cosmetic — it is a statement
        after the `if`, not inside it — so the table is applied on both arms and the
        selection-only one only adds the snapshot and the restore. A reader who took the
        indentation at face value would have the table skipped whenever the mask is null,
        which is *every rectangular selection*.

        **`ip.getMask()` is null for a rectangle** (`plugin_filter_runner.mask_of`), so on
        a rectangular selection this arm reduces to the table over the roi with no
        snapshot at all — and the roi is what `stretch_histogram_stats` did not reset.
        """
        from pyfiji.ij1 import image_processor

        if self.update_selection_only:                                  # :229
            snapshot = None
            if mask is not None:                                        # :231
                plane, snapshot = image_processor.snapshot(plane)
            plane = self._apply_table(plane, lut, rect, imp)            # :232
            if mask is not None:                                        # :233
                plane = self._reset_masked(plane, snapshot, rect, mask)
        else:                                                           # :235
            plane = self._apply_table(plane, lut, rect, imp)
        return plane

    def _apply_table(self, plane, lut, rect, imp):
        """`ip.applyTable(int[])`, four overrides and **no two of the same shape**.

            ByteProcessor.java:504-512      256 entries, the roi, no scan
            ShortProcessor.java:463-477     65536 entries, the roi, **and
                                            `findMinAndMax()`** — so a 16-bit table moves
                                            the display range and an 8-bit one cannot
            ColorProcessor.java:629-642     one table over all three channels, and the
                                            alpha byte forced to 0xff
            FloatProcessor.java:444         `public void applyTable(int[] lut) {}` — an
                                            **empty body**, which is what makes
                                            `normalize`'s missing `return` harmless

        The short arm's scan is the reason this helper takes `imp`: `findMinAndMax` writes
        the processor's range, which for an image-backed plane is
        `imp.set_display_range`.
        """
        from pyfiji.ij1 import byte_processor, color_processor, image_processor
        from pyfiji.ij1 import short_processor

        if plane.image_type == GRAY32:                          # FloatProcessor.java:444
            return plane
        x, y, w, h = image_processor.set_roi(plane, rect)
        box = plane.pixels[y:y + h, x:x + w]
        if plane.image_type in (GRAY8, COLOR_256):
            box[:] = byte_processor.apply_table(box, lut)
            return plane
        if plane.image_type == COLOR_RGB:
            box[:] = color_processor.apply_table(box, np.asarray(lut))
            return plane
        pixels, (lo, hi) = short_processor.apply_table(plane.pixels, lut,
                                                      rect=(x, y, w, h))
        plane.pixels[:] = pixels
        return self._set_range(plane, lo, hi, imp)

    # -- equalize -------------------------------------------------------------
    def equalize(self, imp) -> None:
        """`equalize(ImagePlus)`, `:252-288`.

        Two things here are **not** symmetric with `stretchHistogram`'s stack arm and both
        are measured:

          * **`histogram` is hoisted out of the loop** (`:258`, `:271-272`), so with
            `useStackHistogram` false and `processStack` true, slice 1's histogram is
            computed once and then reused for *every later slice*. ij1's own
            `stretchHistogram` recomputes per slice (`:111-112`). The reference's `stack`
            group runs `equalizeImp` under all four flag combinations for exactly this:
            `processStack+-` and `-+-` come out identical on `stk16`, which is what a
            reused histogram looks like.
          * **The tail is a two-armed range reset** (`:281-287`), and the first arm needs
            all three of 16-bit, `processStack` and a stack size above 1 — then the range
            comes from the statistics of the **middle** slice, `stack.getProcessor(
            stack.size()/2)` with Java's integer division, so a three-slice stack is graded
            on slice 1.

        `classicEqualization = IJ.altKeyDown()` (`:257`) is read here and nowhere else, so
        it is per-call state rather than a field a caller can set through the public API.
        """
        from pyfiji.ij1 import image_statistics, image_stack
        from pyfiji.ij1.ij import IJ

        if imp.bit_depth() == 32:                               # :253
            IJ.show_message(MESSAGE_TITLE, MESSAGE_32_BIT)      # :254
            return                                              # :255
        self.classic_equalization = IJ.alt_key_down()           # :257
        histogram = None                                        # :258
        if self.use_stack_histogram:                            # :259-264
            stats = image_statistics.stack_statistics(imp)
            histogram = stats.histogram
            if stats.histogram16 is not None and imp.bit_depth() == 16:
                histogram = stats.histogram16
        if self.process_stack:                                  # :265-274
            stack = image_stack.stack_of(imp)
            size = stack.size() if self.stack_size == 0 else self.stack_size    # :267
            for i in range(1, size + 1):                        # :268
                IJ.show_progress_index(i, size)                 # :269
                plane = stack.get_processor(i)                  # :270
                if histogram is None:                           # :271-272
                    histogram = image_statistics.get_histogram(plane)
                self.equalize_histogram(plane, histogram, imp=imp)      # :273
        else:                                                   # :275-280
            plane = imp.processor()                             # :276
            if histogram is None:                               # :277-278
                histogram = image_statistics.get_histogram(plane)
            self.equalize_histogram(plane, histogram, imp=imp)  # :279
        if (imp.bit_depth() == 16 and self.process_stack
                and imp.stack_size() > 1):                      # :281
            stack = image_stack.stack_of(imp)                   # :282
            plane = stack.get_processor(stack.size() // 2)      # :283
            stats = image_statistics.get_statistics(plane, MIN_MAX | MODE)   # :284
            imp.set_display_range(stats.min, stats.max)         # :285
        else:                                                   # :286-287
            imp.reset_min_and_max()

    def equalize_ip(self, plane):
        """`equalize(ImageProcessor)`, `:300-302` — one line, and **no bit-depth guard**.

            public void equalize(ImageProcessor ip) {
                equalize(ip, ip.getHistogram());
            }

        So the 32-bit refusal the `ImagePlus` overload carries is *not* on this door: a
        `FloatProcessor` handed here is equalised against
        `FloatProcessor.getHistogram()`'s 256 bins, gets a 256-entry table, and then
        `FloatProcessor.applyTable`'s empty body drops it — the whole call is inert and
        no message box is reached. That asymmetry is what lets this module keep the
        refusal at the site rather than in `MENU_GAPS`.

        The javadoc above it (`:290-299`) is the class's own account of the algorithm:

            This method uses a similar algorithm, but uses the square root of the
            histogram values, so its effects are less extreme. Hold the alt key down to
            use the standard histogram equalization algorithm.
        """
        from pyfiji.ij1 import image_statistics

        return self.equalize_histogram(plane, image_statistics.get_histogram(plane))

    def equalize_histogram(self, plane, histogram, imp=None):
        """The private `equalize(ImageProcessor, int[])`, `:304-330` — Richard Kirk's.

            sum = getWeightedValue(histogram, 0);
            for (int i=1; i<max; i++)
                sum += 2 * getWeightedValue(histogram, i);
            sum += getWeightedValue(histogram, max);
            double scale = range/sum;
            int[] lut = new int[range+1];
            lut[0] = 0;
            sum = getWeightedValue(histogram, 0);
            for (int i=1; i<max; i++) {
                double delta = getWeightedValue(histogram, i);
                sum += delta;
                lut[i] = (int)Math.round(sum*scale);
                sum += delta;
                }
            lut[max] = max;

        **The first loop is not the second loop's total.** The normalising sum weights
        every interior bin by 2 and the endpoints by 1 — a trapezoid — while the second
        loop adds each interior delta *twice around* the table write, so `lut[i]` is the
        cumulative sum through the midpoint of bin `i`. Both ends are pinned by hand
        (`lut[0]=0`, `lut[max]=max`) rather than falling out of the arithmetic, so a
        transcription that ran the loop to `max` inclusive would overwrite the second pin
        and be wrong only at the very top.

        `max` and `range` differ by one on a byte image and are **equal** on a short one:
        `max=255, range=255` against `max=65535, range=65535` (`:306-312`), so the table is
        `range+1` long either way and the `ShortProcessor` test is on the *class* and not
        on the bit depth — a 16-bit plane handed a 256-bin stack histogram still takes the
        65536 arm and would index past the array, which is why `equalize(imp)` picks
        `histogram16` for a 16-bit stack (`:262-263`).

        `ip.resetRoi()` at `:305` is unconditional here, so equalisation is never
        restricted to a selection even when `updateSelectionOnly` is set — and
        `applyTable` then has no roi to respect. Transcribed as the `rect=None` it is.
        """
        from pyfiji.ij1 import image_plus

        histogram = np.asarray(histogram, dtype=np.int64)
        if plane.image_type == GRAY16:                          # :306-308
            self.max_value = 65535
            self.value_range = 65535
        else:                                                   # :309-312
            self.max_value = 255
            self.value_range = 255
        top = self.max_value
        weighted = self._weighted_values(histogram, top)
        total = weighted[0] + 2.0 * float(weighted[1:top].sum()) + weighted[top]  # :314-317
        scale = self.value_range / total                        # :318
        lut = np.zeros(self.value_range + 1, dtype=np.int64)    # :319-320
        # `sum += delta` on both sides of the write, so the running value at `lut[i]` is
        # the total through bin `i`'s midpoint: `weighted[0] + 2*sum(weighted[1:i]) +
        # weighted[i]`. Written as a cumulative sum because the loop is 65534 iterations
        # on a 16-bit image and the arithmetic is exact either way — every term is a
        # `double` and the additions are in index order.
        running = weighted[0] + 2.0 * np.cumsum(weighted[1:top]) - weighted[1:top]
        lut[1:top] = image_plus.java_round_to_int_array(running * scale)   # :325
        lut[top] = top                                          # :328
        # `:305`'s `resetRoi()` is why `rect` is `None` and not the caller's rectangle.
        return self.apply_table(plane, lut, rect=None, mask=None, imp=imp)   # :329

    def _weighted_values(self, histogram, top: int) -> np.ndarray:
        """`getWeightedValue(int[], int)`, `:332-336`, over the whole table at once.

            int h = histogram[i];
            if (h<2 || classicEqualization) return (double)h;
            return Math.sqrt((double)(h));

        **`h<2` and not `h<=0`**: a bin holding exactly one pixel is returned as 1.0,
        which `sqrt` would also give — so the guard is only load-bearing for the *zero*
        bin, where `sqrt(0)` is 0.0 as well. It is therefore a fast path in ij1 and not a
        rule, and the reference proves it by comparing the `classic` and `weighted` arms on
        `ramp8`, where every bin holds exactly one pixel and the two come out identical.

        `bimodal8` is the specimen where they cannot: two bins of 128, so `sqrt(128)` is
        11.3137 against 128 and the tables differ everywhere.
        """
        h = histogram[:top + 1].astype(np.float64)
        if self.classic_equalization:                           # :334
            return h
        return np.where(h < 2.0, h, np.sqrt(h))                 # :334-335

    # -- the four setters -----------------------------------------------------
    def set_normalize(self, normalize: bool) -> None:
        """`setNormalize`, `:338-340` — one field."""
        self.normalize = normalize

    def set_equalize(self, equalize: bool) -> None:
        """`setEqualize`, `:343-345` — one field."""
        self.equalize_flag = equalize

    def set_saturated(self, saturated: float) -> None:
        """`setSaturated`, `:347-349` — one field, and **no clamp**.

        The 0..100 clamp lives in `showDialog` (`:89-90`), so a caller can set 200 here and
        `stretchHistogram` will answer it: the threshold becomes the whole pixel count and
        the row is a no-op. The reference sweeps that value.
        """
        self.saturated = saturated

    def set_process_stack(self, process_stack: bool) -> None:
        """`setProcessStack`, `:351-354` — **two** fields, and the module header is why.

            this.processStack = processStack;
            this.normalize = true;

        And `normalize` is set to `true` unconditionally, so `setProcessStack(False)` also
        turns normalisation on. Transcribed as the unconditional write it is.
        """
        self.process_stack = process_stack
        self.normalize = True

    def set_use_stack_histogram(self, use_stack_histogram: bool) -> None:
        """`setUseStackHistogram`, `:356-358` — one field."""
        self.use_stack_histogram = use_stack_histogram

    # -- the ADR 0007 seam ----------------------------------------------------
    def _set_range(self, plane, minimum, maximum, imp):
        """`ip.setMinAndMax(min, max)` where the processor may belong to an image.

        `image_processor.set_min_and_max` is the processor-level rule — four overrides that
        agree about nothing (its own docstring) — and `imp.set_display_range` is where the
        range lives when an `ImagePlus` is holding the plane. Both are called when there is
        an image, because a `Plane` is frozen and a caller reading the returned one has to
        see the same pair the image now reports.

        **`ColorProcessor`'s override is a fourth thing entirely** and is dispatched here
        rather than there: it rescales the pixels through a ramp and forces the alpha byte
        opaque (`ColorProcessor.java:161-186`), so it is `color_processor.set_min_and_max`
        and it needs the image. `image_processor.set_min_and_max` refuses that type by name
        and pointing at exactly this call, so a detached RGB plane — which no built row can
        produce, because `stretch_histogram_ip` wraps one in an image and
        `rank_filters.set_display_range` returns early for RGB — reaches that refusal
        instead of a wrong answer.
        """
        from pyfiji.ij1 import color_processor, image_processor

        if plane.image_type == COLOR_RGB and imp is not None:
            color_processor.set_min_and_max(imp, minimum, maximum)
            return imp.processor()
        plane = image_processor.set_min_and_max(plane, minimum, maximum)
        if imp is not None:
            imp.set_display_range(minimum, maximum)
        return plane

    def _mask_of(self, imp):
        """`ip.getMask()` for the plane an `ImagePlus` is holding.

        `plugin_filter_runner.mask_of` is the transcription — null for a rectangle, which
        is ij1's own answer, an oval's mask for an oval, and a named refusal for a polygon,
        freehand, traced or composite roi. Reached through that module rather than
        repeated, which is a layering the module header names: a `PlugIn` importing from
        the filter runner is not tidy, and the alternative is two spellings of one rule.
        """
        from pyfiji.ij1 import plugin_filter_runner

        return plugin_filter_runner.mask_of(imp)

    def _reset_masked(self, plane, snapshot, rect, mask):
        """`ip.reset(ImageProcessor mask)` — restore the pixels the mask excludes.

        `plugin_filter_runner._reset_outside_mask` is the transcription, for `_mask_of`'s
        reason.
        """
        from pyfiji.ij1 import image_processor, plugin_filter_runner

        if snapshot is None:
            return plane
        return plugin_filter_runner._reset_outside_mask(
            plane, snapshot, image_processor.set_roi(plane, rect), mask)


def _span(maximum: float, minimum: float) -> float:
    """`max-min` in `normalize`'s ramp, with the zero the ramp cannot reach.

    `:222`'s `(i-min)/(max-min)` divides by zero when `min == max` — and is unreachable
    there, because `i<=min` and `i>=max` between them catch every `i`. numpy evaluates
    both arms of a `where` regardless, so the denominator is nudged for the arm that is
    discarded rather than the expression restructured; `math.nan` would be the honest
    alternative and it would print a warning on every 8-bit row.
    """
    return (maximum - minimum) or 1.0


def _truncate(a):
    """`(int)` of the ramp, `:223` — Java's cast, so toward zero and not `np.rint`.

    `float_processor.java_int` is the rule; this wrapper exists because the ramp is an
    array expression inside a `np.where` and the saturation arm of `java_int` is
    unreachable here (a 0..1 fraction times 65535).
    """
    from pyfiji.ij1 import float_processor

    return float_processor.java_int(a)


#: The one row, from `IJ_Props.txt:196`. The argument is empty — the props entry is a bare
#: class name, so `run("")` is the live path and `arg` is unread.
MENU_ROWS = {
    "Enhance Contrast...": "",                               # IJ_Props.txt:196
}
MENU_COMMAND = ContrastEnhancer

#: Every row in `MENU_ROWS`, because it is built. A label in `MENU_ROWS` and not here
#: classifies as `an unbuilt arm` and stays in the backlog
#: (`command_survey.classify_row`), which is what this tuple is for.
BUILT_LABELS = tuple(MENU_ROWS)
