"""TRANSCRIPTION — ij/plugin/StackReverser.java, `Image ▸ Stacks ▸ Tools ▸ Reverse` and
`Image ▸ Transform ▸ Flip Z`.

45 lines, two rows, two submenus, **one argument**, and ij1's own class comment names both
rows in one sentence. For [#391](https://github.com/aseeber/PyFiji/issues/391); findings in
`docs/wayfinder/stack-reverser-rows.md`.

    Image ▸ Stacks ▸ Tools  ▸ Reverse    ij.plugin.StackReverser    IJ_Props.txt:181 tools_11
    Image ▸ Transform ▸ Flip Z           ij.plugin.StackReverser    IJ_Props.txt:194 transform03

TWO ROWS THAT ARE THE SAME CLICK, MEASURED
==========================================
Both props entries are a **bare class name**, so both arguments are `""` and `run` never
reads `arg` at all — the two labels reach one statement, `flipStack(imp)` at `:20`. The
reference agrees to the byte: `docs/wayfinder/command-effects.tsv:206` (`Reverse`) and
`:219` (`Flip Z`) have identical `after_a`, identical `after_b`, identical `pre_a`/`pre_b`,
and `OK` on both specimens. Three keys move and they are the same three:

    after_a   img.px=620ba656; img.labels=6ae6850a; img.thr=none
    after_b   img.px=be4775af; img.labels=038c141e; img.thr=none

So `BUILT_LABELS` is both labels and there is no per-label arm anywhere below.

**The third term is not this class's doing.** `img.thr=51-199>none` on specimen a and
`61259-62009>none` on b is `imp.setStack(stack2)` at `:37` — `setStack` ends at
`setProcessor2(title, newStack.getProcessor(currentSlice), newStack)`
(`ImagePlus.java:846,852`) and a freshly built processor has no threshold, which
`ImagePlus.set_stack` transcribes as an unconditional `reset_threshold()`.
`Image ▸ Transform ▸ Bin...` is the row that found that line and it is one submenu over.

WHY THE TIER IS SPECIMEN-DEPENDENT, AND WHY NO PURPOSE-BUILT REFERENCE WAS TAKEN
===============================================================================
`command-effects.tsv`'s `tier` column reads `specimen-dependent` for both rows, and ADR
0014:165-169 prices that at *"a purpose-built reference whose specimens separate candidate
rules"*. **The tier here is a fact about digests, not about arithmetic.** The whole rule is
`n-i+1` at `:33-34` — a permutation whose only free parameter is the slice count — and any
row that writes pixels at all has an `img.px` after-value that differs between an 8-bit
64x64x17 stack and a 16-bit 96x64x16 one. The tier is measured and it is correct; what it
does not imply here is that the two committed specimens fail to separate the rivals.

They separate them, and ADR 0014:92-99's own four rules are why:

* **`stack_digest` is one SHA-256 over the concatenation in stack order**
  (`tools/command_survey.py:3529-3546`), so slice order is *inside* the answer. An
  off-by-one in `n-i+1`, a rotation, or a stack assembled forwards all miss `620ba656`.
* **Odd against even separates the fixed point.** 17 slices leave slice 9 where it was and
  16 leave nothing where it was, so a pairwise-swap spelling whose loop bound is wrong by
  one agrees with a on the midpoint and disagrees with b everywhere.
* **8-bit against 16-bit separates the byte order.** `bytes_of` lays a `short[]` out
  big-endian because `ByteBuffer.allocate` does (`command_survey.py:3505-3527`), and
  forgetting it is the difference between `95e1f19c` and `fd623a5b` on the *precondition*
  alone — so specimen b grades the swap twice, before and after.
* **`img.labels` is a second, independent order.** `labels_digest` hashes `"|A1"…"|A17"`
  down the stack, so a transcription that reversed the pixels and left the labels — or the
  reverse — fails one digest and passes the other. `:34` is a separate statement from `:33`
  in ij1 for the same reason.

`ij.plugin.Binner` is the standing precedent: `Image ▸ Transform ▸ Bin...` is
specimen-dependent (`command-effects.tsv:224`), has real arithmetic, and `tools/` holds no
`binner_reference.js`. What it has is `tests/test_binner.py` asserting both committed cells.
This module is held to the same bar, per ADR 0014:144-153 — *"PyFiji's observable on
specimen A equals the reference's value for A, and likewise B"* — and that assertion is in
`tests/test_stack_reverser.py`.

WHAT NO CELL REACHES: THREE ARMS, AND ONE OF THEM IS REFUSED
=============================================================
Neither specimen is one slice, a hyperstack, or a composite, so three of the six statements
in `run`/`flipStack` that can end the call are ungraded by any committed cell:

* **`:12-14`, the one-slice guard.** `IJ.error("Flip Z", "This command requires a stack")`,
  which logs `<<error>> Flip Z: This command requires a stack`, stores `lastErrorMessage`,
  and calls `Macro.abort` because the title is non-null (`IJ.java:852-853`). That last one
  **sets a flag and does not unwind** on any thread PyFiji can name, which is
  `ij1/macro.py`'s own transcribed reading of `Macro.java:71-78` — so the row returns
  normally and there is no `threw` to expect. Built, and tested against the source rather
  than against a cell.
* **`:16-18`, the hyperstack guard.** Same shape, and note the title is `"Flip Z"` on **both**
  errors whichever row was clicked — ij1 hard-codes it, so `Reverse` reports a failure under
  the other row's name. Transcribed as written.
* **`:26-27`, `flipStack`'s own `n==1` early return**, which `run` has already made
  unreachable through the row and which a Fiji plugin calling `flipStack` directly has not.

The fourth is `:38-41`, and it is **refused**: see `COMPOSITE_SETUP_ABSENT`.

NOT TRANSCRIBED, named where it is: `CompositeImage.reset` at `:39` and the
`updateAndDraw` that follows it, in `COMPOSITE_SETUP_ABSENT`. Nothing else — the class has
no other method, no field, and no dialog.
"""
from __future__ import annotations

from pyfiji.ij1 import image_stack
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: What `flipStack:38-41` refuses with, and it is a **refusal at the arm** rather than a
#: `MENU_GAPS` entry at the row — `straightener.SPLINE_ABSENT`'s reading of the same shape.
#: Both rows are built: their measured clicks complete, at `:42`, and a mechanism name here
#: would put an entry in `command_survey.MECHANISM_NAMES`' queue with no refused row behind
#: it. The raise is what a caller gets, so there is no other arm to describe.
#:
#: **And the branch is unreachable from either row today, twice over.** `run:16-18` turns
#: away every hyperstack before `flipStack` is called, so the only composite that can arrive
#: is one with a **single channel** — `isComposite()` asks `nChannels>=1`
#: (`ImagePlus.java:3107-3109`) where `isHyperStack()` asks `getNDimensions()>3`
#: (`:1296-1308`), and those two agree on every image but that one. `composite_image.wrap`
#: has **eight** call sites here and not one of them can produce that image: five gate on a
#: channel count above one (`opener.make_composite` at `Opener.java:1103-1104`,
#: `ij.create_image` at `:2347`, `ij.create_hyper_stack` at `:2367`, `concatenator.concat` at
#: `Concatenator.java:296` and `duplicator.run`'s `last_c > first_c` at `Duplicator.java:428`);
#: one copies the dimensions of a source that is **already** composite
#: (`Duplicator.java:271-272`), so it closes the property rather than introducing it; and
#: `composite_converter`'s two are RGB-only — its multi-slice arm sets three channels
#: (`CompositeConverter.java:116`) and its single-slice arm wraps an RGB image, which
#: `isComposite()` excludes outright. So the arm is refused rather than built because
#: nothing can reach it, and this sentence is what a reader meets the day that changes.
COMPOSITE_SETUP_ABSENT = (
    "a counterpart for CompositeImage.setup (CompositeImage.java:130-145), which "
    "CompositeImage.reset calls at :634 and which fills cip[] -- ij1's array of per-channel "
    "processors, one pulled out of the stack per channel and given that channel's LUT. "
    "ADR 0007 makes the plane source the cache, so ij1/composite_image.py records in three "
    "places that cip[] has no counterpart here; what reset would have left observable is "
    "setupLuts and a setPosition to slice 1, and neither is worth a second class's method "
    "on an arm no measured cell reaches")


class StackReverser:
    """StackReverser, StackReverser.java:8-45 — a `PlugIn`, two methods, no fields.

    ij1's class comment is the whole specification and it names both rows:

        /** This plugin implements the Image/Transform/Flip Z and
            Image/Stacks/Tools/Reverse commands. */

    `flipStack` is public and has **no caller in the pinned tree** other than `run:20`, and it
    is transcribed as its own method rather than folded in because of what that implies: a
    Fiji plugin holding an `ImagePlus` is the audience ij1 gave it a second guard for, and that
    audience reaches `:26-27`'s early return, which the row cannot.
    """

    def run(self, arg):
        """StackReverser.run, StackReverser.java:10-21 — two guards and one call.

            ImagePlus imp = IJ.getImage();
            if (imp.getStackSize()==1) {
                IJ.error("Flip Z", "This command requires a stack");
                return;
            }
            if (imp.isHyperStack()) {
                IJ.error("Flip Z", "This command does not currently work with hyperstacks.");
                return;
            }
            flipStack(imp);

        **`arg` is never read**, which is what makes two menu rows one behaviour. Both props
        entries are bare class names (`IJ_Props.txt:181`, `:194`), so both arrive here as
        `""`, and there is no `equals` anywhere in the class to tell them apart.

        **Both errors say `"Flip Z"`.** A click on `Image ▸ Stacks ▸ Tools ▸ Reverse` over a
        single image reports *Flip Z: This command requires a stack*, under the other row's
        label. Not a divergence to fix — `IJ.error`'s title is a literal at `:13` and `:17`
        and nothing in ij1 passes the command through.
        """
        imp = IJ.get_image()                                     # :11
        if imp is None:                                          # `get_image`'s divergence
            return
        if imp.stack_size() == 1:                                # :12
            IJ.error("Flip Z", "This command requires a stack")  # :13
            return                                               # :14
        if imp.is_hyperstack():                                  # :16
            IJ.error("Flip Z",                                   # :17
                     "This command does not currently work with hyperstacks.")
            return                                               # :18
        self.flip_stack(imp)                                     # :20

    def flip_stack(self, imp):
        """StackReverser.flipStack, StackReverser.java:23-43 — **a new stack, not a swap.**

            ImageStack stack = imp.getStack();
            int n = stack.size();
            if (n==1) return;
            Calibration cal = imp.getCalibration();
            double min = cal.getCValue(imp.getDisplayRangeMin());
            double max = cal.getCValue(imp.getDisplayRangeMax());
            ImageStack stack2 = new ImageStack(imp.getWidth(), imp.getHeight(), n);
            for (int i=1; i<=n; i++) {
                stack2.setPixels(stack.getPixels(i), n-i+1);
                stack2.setSliceLabel(stack.getSliceLabel(i), n-i+1);
            }
            stack2.setColorModel(stack.getColorModel());
            imp.setStack(stack2);
            if (imp.isComposite()) {
                ((CompositeImage)imp).reset();
                imp.updateAndDraw();
            }
            IJ.setMinAndMax(imp, min, max);

        **The pixel arrays are moved, not copied.** `stack.getPixels(i)` hands over the
        slice's own array and `stack2.setPixels` stores that same reference, so the two
        stacks share every plane until `setStack` replaces the image's. That is why an
        in-place pairwise swap would have been the obvious spelling and is not what ij1
        wrote: the three-argument `new ImageStack(w, h, n)` (`ImageStack.java:36-42`)
        allocates `n` **null** slots, and every one of them is filled exactly once by the
        loop, so no reader ever meets a null. PyFiji builds the same shape — `Stack(w, h,
        type, [None] * n)` — and `Stack.set_pixels` is where the null goes away.

        **The display range is read before and restored after**, and `:37` is why: `setStack`
        swaps in a processor built by `ImageStack.getProcessor`, which carries only a colour
        model and the stack's own `min`/`max`. Without `:42` a 16-bit image would come back
        showing whatever the new stack scanned to. Through the **calibration** in both
        directions — `getCValue` out at `:29-30` and `IJ.setMinAndMax`'s `getRawValue` back
        in (`IJ.java:1404-1412`) — so a calibrated image's range survives the round trip in
        calibrated units. Both specimens are uncalibrated, so both conversions are the
        identity and the recorded cells carry no `img.dmin`/`img.dmax` term at all; the pair
        is transcribed anyway because dropping it would be invisible here and wrong the day a
        calibrated stack is reversed.

        **`:29-30` are two getters and one PyFiji call.** ADR 0007 keeps the display range as
        one pair on the image, so `ImagePlus.display_range()` answers both; the two
        `getCValue` conversions stay two statements because ij1's are.
        """
        stack = image_stack.stack_of(imp)                        # :24
        n = stack.size()                                         # :25
        if n == 1:                                               # :26
            return                                               # :27
        cal = imp.calibration                                    # :28
        display_min, display_max = imp.display_range()           # :29-30, two getters here
        minimum = cal.get_c_value(display_min)                   # :29
        maximum = cal.get_c_value(display_max)                   # :30
        # `:31` — `new ImageStack(w, h, n)`, the three-argument form: `n` null slots and no
        # bit depth (`ImageStack.java:36-42`). `image_type=None` is that `bitDepth==0`, and
        # the first `set_pixels` below names the type, exactly as `:225-226` does.
        stack2 = image_stack.Stack(imp.width, imp.height, None, [None] * n)
        for i in range(1, n + 1):                                # :32
            stack2.set_pixels(stack.get_pixels(i), n - i + 1)    # :33
            stack2.set_slice_label(stack.get_slice_label(i), n - i + 1)   # :34
        # `:36` — `setColorModel(getColorModel())`. `Stack.palette` **is** `ImageStack.cm`
        # (`ImageStack.java:22`, and the field's own note here says so), so the pair of
        # accessors is a field read and a field write; `Stack.duplicate` already spells it
        # this way.
        stack2.palette = stack.palette
        image_stack.set_stack(imp, stack2)                       # :37
        if imp.composite:                                        # :38
            # `:39-40` — `((CompositeImage)imp).reset()` and the repaint that follows it.
            raise NotTranscribed(f"PyFiji has no {COMPOSITE_SETUP_ABSENT}")
        IJ.set_min_and_max(imp, minimum, maximum)                # :42


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The two labels, in two submenus, at one argument. Both props entries are bare class
#: names, so both arguments are `""` and `run("")` is the live path for each.
MENU_ROWS = {
    "Reverse": "",                                    # IJ_Props.txt:181 tools_11
    "Flip Z": "",                                     # IJ_Props.txt:194 transform03
}
MENU_COMMAND = StackReverser

#: Both rows run. A label in `MENU_ROWS` and not here classifies as `an unbuilt arm` and
#: stays in the backlog (`command_survey.classify_row`), and with more than one label this
#: tuple is required rather than optional (`executer.ROW_DECLARATIONS`' note).
BUILT_LABELS = tuple(MENU_ROWS)
