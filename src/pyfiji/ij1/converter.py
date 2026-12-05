"""TRANSCRIPTION — ij/plugin/Converter.java, every row of `Image ▸ Type`.

**PyFiji's first command, so the shape here is the shape the next fifty inherit.**
Three properties of that shape, all of them ij1's rather than invented:

1. **The menu label is the argument.** `Converter` implements nine rows and
   dispatches on the label string — `"8-bit"`, `"16-bit"`, `"RGB Color"` and so on
   (`Converter.java:38-41`, `:72-92`, `:98-126`). That is the same
   labels-as-primary-keys pattern `ij1/menus.py` already relies on, so a menu row
   needs no identifier beyond the text the user reads.
2. **A command is a class with `run(arg)`**, matching `ij.plugin.PlugIn`. One
   module per ij1 source file, per `ij1/__init__.py`.
3. **The world arrives through module-level singletons** — `IJ`,
   `WindowManager` — which are instances so a test can swap them (#29's decision;
   see `ij.py`'s docstring).

WHAT `run` DOES BESIDES CONVERTING, AND WHY EACH ONE IS HERE
===========================================================

Five side effects, and every one is observable, which is why none is dropped
(`Converter.java:14-36`, `:41-55`, `:141-145`):

    imp.lock()                     fails if already locked, and then it logs
                                   `<<Converter: image is locked (...)>>` and
                                   converts nothing
    imp.setTitle(imp.getTitle())   the same string back. Its own comment says why:
                                   "updates size in Window menu" (`:31`)
    imp.deleteRoi() / setRoi(roi)  the selection survives the type change
    imp.isThreshold() -> reset     a threshold would otherwise scale by the
                                   *thresholding* formula (`type_converter`'s note)
    imp.changes = true             so closing prompts to save

Plus `IJ.showStatus("Converting to 8-bit...")` before, `IJ.showTime` after, and
`Menus.updateMenus()` last — which is what moves the check mark in `Image ▸ Type`
to the new type.

**`imp.changes` is restored, not merely set.** `saveChanges` is captured at `:53`
and put back on both failure paths (`:124`, `:136`), so an unsupported conversion
leaves a pristine image pristine. Setting the flag without the restore would make
every rejected click dirty the document.

UNDO IS ON ONE OF THE TWO BRANCHES, AND NOT THE ONE THE FIXTURE TAKES
=====================================================================

`Undo.setup(Undo.TYPE_CONVERSION, imp)` (`:96`) sits inside the **single-image**
`else` — the stack branch above it (`:59-93`) calls neither `setup` nor `reset`. So
**converting a stack to 8-bit is not undoable in Fiji**, which means milestone 1's
own two-slice fixture is one Fiji cannot undo either. Measured, not only read:
`tools/undo_reference.js`, case `stack_undo`.

It is still reachable with the team's own files, because the 68 PGMs in the slice
are single-plane — so one PGM converted to 8-bit *is* undoable, and that is the case
this call site serves. `ij1/undo.py` has the rest of it.

`Undo.reset()` on the failure path is `:135`, in ij1's own order — after
`unsupportedConversion` and `showStatus("")`, before `changes` is restored.

The four **reversible** conversions reset instead of setting up (`:105, 108, 111,
114`: `RGB Stack`, `HSB Stack`, `HSB (32-bit)`, `Lab Stack`), ij1's comment being
*"Reversible; no need for Undo"*. This paragraph used to end *"all four raise
`NotTranscribed` below, so the reset is unreachable"* — and
[#365](https://github.com/aseeber/PyFiji/issues/365) made all four reachable, because
`Undo.reset()` runs **before** the conversion each of them then refuses. So the four
resets are written now, and what they do is observable in the reference's `undo`
column: it reads 0 on every one of those rows, and an undoable edit made before the
click is gone whether the conversion happened or not.

NOT TRANSCRIBED, AND NAMED RATHER THAN SILENT
=============================================

`Recorder` (`ImageConverter.record()`) — the macro Recorder is fog on the map.

`run`'s two composite pre-checks (`:19` and `:25`) raise rather than being dropped: an
`Image ▸ Type ▸ RGB Color` click on a composite takes a different path entirely, and a
missing guard would silently run the wrong one. Both conditions are transcribed in full
rather than collapsed onto the label, which #365 corrected — the collapsed form refused
composites that ij1 converts, because `:19` excludes a stack already labelled `Red`/`Hue`/
`L*` and `:25` wants as many channels as slices.

**`:19`'s arm is no longer refused here**, as of
[#335](https://github.com/aseeber/PyFiji/issues/335): both of its doors into
`ij.plugin.RGBStackConverter` are transcribed (`ij1/rgb_stack_converter.py`), so a
composite asked for `RGB Color` walks into that class and stops at its composite arm's own
named absence rather than at this file's. One boundary crossed, one refusal moved, and the
row count unchanged — which is what building a *collaborator* rather than a row looks like.

Every remaining absence is one level down, in the method `convert` dispatches to, and each
names itself: `ij.plugin.CompositeConverter.run` (#357's row, reached from
`StackConverter.convertToRGBHyperstack`), `ij.process.MedianCut`,
`ij.process.ColorSpaceConverter`, and `ColorProcessor.getHSBStack`/`setHSB`. `MedianCut`
and `ColorSpaceConverter` back **no menu row at all** — `command-effects.tsv` files neither
— so those two are library work no row ticket will ever be handed.
"""
from __future__ import annotations

import time

from pyfiji.ij1 import float_processor, generic_dialog, macro, menus
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import ImageConverter, UnsupportedConversion
from pyfiji.ij1.image_plus import COLOR_RGB
from pyfiji.ij1.stack_converter import StackConverter
from pyfiji.ij1.undo import TYPE_CONVERSION, Undo
from pyfiji.ij1.window_manager import WindowManager

#: Converter.java:40 — the nine labels this command implements, in the order the
#: docstring lists them. `ij1/menus.py`'s `Type>` rows are these plus `8-bit
#: Color`, which is `:88-92`/`:118-122` and shows a `GenericDialog`.
LABELS = ("8-bit", "16-bit", "32-bit", "8-bit Color", "RGB Color", "RGB Stack",
          "HSB Stack", "Lab Stack", "HSB (32-bit)")

#: The labels a click can actually run — **all nine as of
#: [#365](https://github.com/aseeber/PyFiji/issues/365)**, where it had been two since #92.
#: Named rather than left implicit because `tests/test_menus.py`'s ratchets count them and
#: `LABELS` above counts the rows the class is *registered* for.
#:
#: **The difference is not what `NotBuilt` measures**, which this comment said until
#: [#141](https://github.com/aseeber/PyFiji/issues/141) and which was the reading that made the
#: overstatement invisible: a `Converter` row is registered under `Converter`, so it never reaches
#: `NotBuilt` and never appeared in the backlog at all. The seven that moved were the survey's
#: `an unbuilt arm` bucket, and this tuple is one of six such declarations rather than a
#: special case — see `executer.ROW_DECLARATIONS`.
#:
#: **WHAT "RUNS" MEANS FOR THE FIVE THAT REFUSE, BECAUSE IT IS NOT THE OBVIOUS THING.**
#: `8-bit Color`, `RGB Stack`, `HSB Stack`, `HSB (32-bit)` and `Lab Stack` are in this tuple
#: and none of them converts either of ADR 0014's specimens: each reaches a guard in
#: `StackConverter` whose `IllegalArgumentException` is caught at `Converter.java:132-140`
#: and shown as the *Supported Conversions* dialog. **That is what Fiji does**, identically
#: on both specimens — `command-effects.tsv:149` and `:151-154`, five cells recorded twice
#: and agreeing — so a row that reproduces it has done its job, and a `NotTranscribed` there
#: would be PyFiji claiming a shortfall ij1 does not have. ADR 0008's split between
#: `UnsupportedConversion` and `NotTranscribed` is exactly this distinction, and these five
#: rows are where the whole of a row's measured behaviour is the first of the two.
#:
#: Each of the five still names an absence for an **RGB** input, which no cell of
#: `command-effects.tsv` holds — `MedianCut`, `ColorSpaceConverter`,
#: `ColorProcessor.getHSBStack`, and `ij.plugin.CompositeConverter.run`, which is #357's own
#: row. **Those arms were already reachable and what changed is the answer**, which is worth
#: getting right because the plausible sentence is that `RGB Color` made them reachable and
#: it is false: `File ▸ Open Samples` has seven colour rows — five single-plane
#: (`Clown`, `Leaf`, `Nile Bend`, `Embryos`, `Cardio (RGB DICOM)`) and two stacks (`Fly
#: Brain` at 57 slices, `First-instar brain (6.3MB)` at 56) — and every one of them has
#: recorded `img.bd=24` since #43. Before #365 a click on an RGB image got `Converter.convert`'s
#: two catch-all raises, which named the *branch* (`Converter.convert's single-image 'HSB
#: Stack' branch`); now each arm names the *mechanism*. What `RGB Color` adds is a route that
#: needs no download: those seven rows fetch over the network, so on a machine with no cached
#: samples the arms were unreachable in practice and are not now.
#: `docs/wayfinder/converter-rows.md` §4 is the partition and the follow-up.
BUILT_LABELS = LABELS

#: `Converter.unsupportedConversion`'s dialog text, `Converter.java:149-172` —
#: **byte for byte, including the two `" \\n"` separator lines**, which are a space and a
#: newline rather than an empty line. #92 found the difference: `IJ.error` stores the message
#: in `lastErrorMessage` and the reference reads it back, so the blank line PyFiji had was a
#: one-character disagreement in the `error` column of every refusal row.
SUPPORTED_CONVERSIONS = """Supported Conversions:
 
8-bit -> 16-bit*
8-bit -> 32-bit*
8-bit -> RGB Color*
16-bit -> 8-bit*
16-bit -> 32-bit*
16-bit -> RGB Color*
32-bit -> 8-bit*
32-bit -> 16-bit
32-bit -> RGB Color*
8-bit Color -> 8-bit (grayscale)*
8-bit Color -> RGB Color
RGB -> 8-bit (grayscale)*
RGB -> 8-bit Color*
RGB -> RGB Stack*
RGB -> HSB Stack*
RGB -> Lab Stack
RGB Stack -> RGB Color
HSB Stack -> RGB Color
 
* works with stacks
"""


class Converter:
    """Converter, Converter.java:8-203. `run(label)` is the menu entry point."""

    def __init__(self):
        self.imp = None

    def run(self, arg):
        """Converter.run, Converter.java:14-36.

        **THE FIRST STATEMENT IS A PROPERTY DELETE AND IT RUNS BEFORE ANY GUARD**
        (`:17-18`). `"RGB Color".equals(arg)` then `imp.setProp(LUT.nameKey, null)`, so a
        click on that row clears the image's `CurrentLUT` property *whatever happens next* —
        before the composite branches, before the lock, and therefore also when the lock
        fails and nothing converts. It is here as of
        [#365](https://github.com/aseeber/PyFiji/issues/365); the statement was absent
        until then, and `ij1/lut.py`'s `NAME_KEY` had been added one ticket earlier by #372
        for the palette rows.

        `:129-130` is the **same statement again**, inside `convert` and after the
        conversion, which is not redundant in ij1: `ic.convertToRGB` and
        `StackConverter.convertToRGB` both run `setStack`/`setProcessor`, and a
        `Properties` that survived them would still name a palette the image no longer has.
        Two writes of one key, and the first is the one a failed lock leaves behind.

        THE TWO COMPOSITE BRANCHES, AND WHAT THEIR CONDITIONS EXCLUDE
        =============================================================

        This method used to collapse `:19-27` into one refusal for any composite asked for
        `RGB Color` or `RGB Stack`, which **over-refused**: both branches carry conditions
        beyond the label, and a composite failing them falls through to `imp.lock()` and
        converts normally.

        * `:19` — `RGB Color` on a composite whose stack is **not** already RGB, HSB or Lab.
          A composite that *is* one of those three (by slice 1's label —
          `ImageStack.java:360-377`) skips this branch and lands in `convert`'s own
          `:60-71`, which is the arm that reassembles it.
        * `:25` — `RGB Stack` on a composite with more than one channel **and** as many
          channels as slices, i.e. a pure multi-channel image with no z or t. A 2-channel
          3-slice composite fails the second test and converts through `convert`.
        """
        from pyfiji.ij1 import image_stack, lut

        self.imp = WindowManager.current_image
        if self.imp is None:
            IJ.no_image()                        # :35
            return
        imp = self.imp
        if arg == "RGB Color":                   # :17-18
            imp.set_prop(lut.NAME_KEY, None)
        # `:19`'s three `imp.getStack()` calls sit behind two `&&`s, so the stack is
        # materialised only for a composite asked for `RGB Color` — which matters, because
        # `getStack()` on a single-plane image *builds and caches* a one-slice stack
        # (`ImagePlus.java:1771-1786`). Java's short-circuit is the transcription.
        reassembles = False
        if imp.composite and arg == "RGB Color":
            run_stack = image_stack.stack_of(imp)
            reassembles = not (run_stack.is_rgb() or run_stack.is_hsb()
                               or run_stack.is_lab())
        if reassembles:                          # :19
            # `:20-24` — two doors into the same class, chosen on whether the image has a
            # window and whether the macro interpreter is in batch mode. `:22`'s
            # `new RGBStackConverter().run("")` is **another row's command**:
            # `command-effects.tsv` files `ij.plugin.RGBStackConverter` under
            # `Image > Color > Stack to RGB`, which
            # [#335](https://github.com/aseeber/PyFiji/issues/335) built — so this arm is
            # transcribed rather than refused, and what it reaches is that module's own
            # composite refusal (`rgb_stack_converter.BLEND_ABSENT`) one call further in.
            # The boundary `convert_to_rgb_hyperstack` hits at `ij.plugin.
            # CompositeConverter` (#357) was the same shape and was *"still a row away"*
            # until that row landed; it is a call now too, for the same reason and in the
            # same commit. Two rows, one rule: #388's *building a class retires every
            # sentence that named it*.
            #
            # **`stack.isHSB32()` is missing from `:19`'s test and that is ij1's**, not a
            # transcription slip: the other three are all there, so a composite HSB-32
            # stack takes this branch where an HSB-8 one does not.
            # Imported here rather than at module level: `rgb_stack_converter` reaches
            # `ij1/image_converter.py`, which reaches this module, and a top-level import
            # would close the cycle. `executer`'s walk imports every module of the package
            # anyway, so nothing is deferred except the edge.
            from pyfiji.ij1 import rgb_stack_converter

            if imp.get_window() is None and not macro.is_batch_mode():    # :20
                rgb_stack_converter.convert_to_rgb(imp)                  # :21
            else:                                                        # :22-24
                rgb_stack_converter.RGBStackConverter().run("")
                imp.set_title(imp.title)         # :23, "updates size in Window menu"
            return
        if (imp.composite and imp.n_channels > 1
                and imp.n_channels == imp.stack_size()
                and arg == "RGB Stack"):         # :25
            self._convert_composite_to_rgb_stack(imp)
            return                               # :25-26
        if imp.lock():                           # :27
            try:
                self.convert(arg)
            finally:
                imp.unlock()                     # :29
            imp.set_title(imp.title)             # :30, "updates size in Window menu"
        else:
            IJ.log(f"<<Converter: image is locked ({imp!r})>>")   # :32

    def _convert_composite_to_rgb_stack(self, imp):
        """Converter.convertCompositeToRGBStack, Converter.java:189-201."""
        from pyfiji.ij1 import (
            channel_splitter,
            composite_image,
            image_processor,
            image_stack,
        )

        composite_image.set_mode(imp, composite_image.COLOR)         # :190
        if imp.n_channels != imp.stack_size():                       # :191
            IJ.run(imp, "Reduce Dimensionality...", "channels")      # :192
        channels = channel_splitter.split(imp)                       # :193
        stack = image_stack.Stack(imp.width, imp.height, None)       # :194
        for ch in channels:                                          # :195
            ip = image_processor.convert_to_rgb(ch.processor())      # :196-197
            stack.add_slice_processor(ip)                            # :198
        imp.composite = False                                        # ImagePlus.isComposite:3108
        image_stack.set_stack(imp, stack)                            # :200

    def convert(self, item):
        """Converter.convert, Converter.java:41-146 — **all nine labels, both branches**.

        The `try`/`except UnsupportedConversion` mirrors ij1's
        `catch (IllegalArgumentException e)` at `:132-140`, including the order of
        the four things it does on the way out.

        WHICH BRANCH THE MEASURED CELLS TAKE, AND WHY THAT SETTLED SEVEN ROWS AT ONCE
        =============================================================================

        Both of ADR 0014's specimens are stacks (an 8-bit 64x64x17 and a 16-bit 96x64x16),
        so every one of the nine rows is measured on the `stack != null` side — `:59-93` —
        and never on the single-image side below it. Five of the nine labels reach a method
        there whose **first statement** is `if (type != COLOR_RGB) throw`, and neither
        specimen is RGB, so those five refuse identically on both passes:
        `command-effects.tsv:149` and `:151-154` are the same cell twice over, which is
        exactly what ADR 0014 calls `invariant`. That is why
        [#365](https://github.com/aseeber/PyFiji/issues/365) discharged seven rows without
        transcribing a single new pixel loop for five of them: *the measured behaviour of a
        refusing row is a guard, and a guard is two lines.*

        The other two labels convert on both passes and are `specimen-dependent`:
        `16-bit` (`:74-75`, and specimen b is already 16-bit so it returns having done
        nothing — `StackConverter.java:126-127`) and `RGB Color` (`:78-79`).

        **`int type = imp.getType()` at `:42` is never read**, in either branch. A dead
        local, and it is named rather than dropped because the four `stack.isX()` tests just
        below it look like its readers and are not — they ask the *stack*, whose answer is
        slice 1's **label** rather than any type (`ImageStack.java:360-377`).

        THE FOUR REASSEMBLY BRANCHES COME FIRST, AND THEY ARE DECIDED BY A STRING
        ========================================================================

        `:60-71` tests `stack.isRGB()`, `isHSB()`, `isHSB32()` then `isLab()`, each against
        `item.equals("RGB Color")` — so `RGB Color` on a three-slice stack whose slice 1 is
        labelled `Red`, `Hue` or `L*` is a *reassembly* rather than a conversion, and the
        ordinary `:78-79` arm is reached only when none of the four matches. Nothing in
        PyFiji labels a stack that way yet: `ImageConverter.convertToRGBStack` and
        `getHSBStack` are the writers and both are named absences, so the four branches are
        unreachable here for want of a producer rather than for want of a consumer.

        Each of the four also carries `if (win!=null) new ImageWindow(imp, imp.getCanvas())`
        — *replace StackWindow with ImageWindow*, ij1's own comment — which is the window
        replacement `ImagePlus.set_stack`'s docstring already names as absent at
        `ImagePlus.java:867-878`. ~~*"So even with a producer, those branches would owe a
        window constructor `ij1/` has no toolkit to call."*~~ —
        [#580](https://github.com/aseeber/PyFiji/issues/580) built that constructor
        (`ui/image_window.ImageWindow.replace_previous_window`) and these four lines are
        **the one arm of it that stayed named**: they are ij1's only callers passing an
        `ImageCanvas`, which is what selects `ImageWindow.java:110-111`'s *inherit the
        outgoing window's canvas* branch over `:109`'s re-fit. So the debt is now one
        statement rather than a constructor, it is owed by these four lines and by nothing
        else in ij1, and it is still unreachable here for want of a producer.

        `boolean wasVirtual = stack.isVirtual()` at `:57` and its `:93` reader are here for
        completeness: `Stack.is_virtual()` is ij1's own base-class `false` and PyFiji has no
        `VirtualStack`, so the `setTitle` never fires — the same unreachability ij1 has for
        any resident stack.
        """
        from pyfiji.ij1 import image_stack, lut

        imp = self.imp
        # :42 — `int type = imp.getType()`, and nothing reads it. See the docstring.
        stack = image_stack.stack_of(imp) if imp.stack_size() > 1 else None  # :43-45
        IJ.show_status(f"Converting to {item}...")   # :46-47
        start = time.monotonic()                 # :48
        roi = imp.roi                            # :49
        imp.delete_roi()                         # :50
        if imp.is_threshold():                   # :51-52
            imp.reset_threshold()
        save_changes = imp.changes               # :53
        # :54 — `imp.changes = IJ.getApplet()==null`. There is no applet, and there
        # has been no applet since Java 9; the condition is always true.
        imp.changes = True
        # :56 — `ImageWindow win = imp.getWindow()`, and its only readers are the four
        # `if (win!=null) new ImageWindow(imp, imp.getCanvas())` lines at `:62`, `:65`,
        # `:68` and `:71`. Every one of those sits **after** a call that raises here, so the
        # local has no reader and is recorded rather than assigned — the same treatment the
        # four `Undo.reset()`s used to get, and for the same reason: a line no test can
        # reach is worse than a sentence saying why.

        try:
            if stack is not None:
                was_virtual = stack.is_virtual()                 # :57
                if stack.is_rgb() and item == "RGB Color":       # :60-62
                    ImageConverter(imp).convert_rgb_stack_to_rgb()
                elif stack.is_hsb() and item == "RGB Color":     # :63-65
                    ImageConverter(imp).convert_hsb_to_rgb()
                elif stack.is_hsb32() and item == "RGB Color":   # :66-68
                    ImageConverter(imp).convert_hsb32_to_rgb()
                elif stack.is_lab() and item == "RGB Color":     # :69-71
                    ImageConverter(imp).convert_lab_to_rgb()
                elif item == "8-bit":
                    StackConverter(imp).convert_to_gray8()       # :72-73
                elif item == "16-bit":
                    StackConverter(imp).convert_to_gray16()      # :74-75
                elif item == "32-bit":
                    # **:76-77, and it is the one *type* whose ordinary stack arm does not
                    # call `StackConverter`.** Every other label's does; `32-bit` goes
                    # through `ImageConverter`, which adds its own type guard and the
                    # `IJ.setMinAndMax` that restores the calibrated display range. See
                    # `ImageConverter.convert_to_gray32`.
                    #
                    # The four reassembly branches above are also `ImageConverter`'s and are
                    # not the exception to this: they are not a label's ordinary arm but
                    # `RGB Color`'s, taken only when the stack's slice 1 already carries a
                    # `Red`/`Hue`/`L*` label — its ordinary arm is `:78-79`'s.
                    ImageConverter(imp).convert_to_gray32()      # :76-77
                elif item == "RGB Color":
                    StackConverter(imp).convert_to_rgb()         # :78-79
                elif item == "RGB Stack":
                    StackConverter(imp).convert_to_rgb_hyperstack()      # :80-81
                elif item == "HSB Stack":
                    StackConverter(imp).convert_to_hsb_hyperstack()      # :82-83
                elif item == "HSB (32-bit)":
                    StackConverter(imp).convert_to_hsb32_hyperstack()    # :84-85
                elif item == "Lab Stack":
                    StackConverter(imp).convert_to_lab_hyperstack()      # :86-87
                elif item == "8-bit Color":                      # :88-91
                    n_colors = self._get_number()
                    if n_colors != 0:                            # :90
                        StackConverter(imp).convert_to_indexed_color(n_colors)
                else:
                    # :92 — `else throw new IllegalArgumentException()`, with **no message**,
                    # so an unrecognised label on a *stack* reaches the Supported
                    # Conversions dialog where the same label on a single image returns
                    # silently at `:123-126`. Two exits for one mistake, and which one you
                    # get depends on the slice count.
                    raise UnsupportedConversion("")
                if was_virtual:                                  # :93
                    imp.set_title(imp.title)
            else:
                Undo.setup(TYPE_CONVERSION, imp)                  # :96
                ic = ImageConverter(imp)                          # :97
                if item == "8-bit":
                    ic.convert_to_gray8()                        # :98-99
                elif item == "16-bit":
                    ic.convert_to_gray16()                       # :100-101
                elif item == "32-bit":
                    ic.convert_to_gray32()                       # :102-103
                elif item == "RGB Stack":
                    # **:104-106, and `Undo.reset()` comes FIRST** — ij1's comment is
                    # *"Reversible; no need for Undo"*. So four of the nine labels undo the
                    # `Undo.setup` two lines above them rather than never taking it, which
                    # is observable: an undoable edit made *before* the click is gone
                    # either way, and the reference's `undo` column reads 0 on all of them.
                    Undo.reset()                                 # :105
                    ic.convert_to_rgb_stack()                    # :106
                elif item == "HSB Stack":
                    Undo.reset()                                 # :108
                    ic.convert_to_hsb()                          # :109
                elif item == "HSB (32-bit)":
                    Undo.reset()                                 # :111
                    ic.convert_to_hsb32()                        # :112
                elif item == "Lab Stack":
                    Undo.reset()                                 # :114
                    ic.convert_to_lab()                          # :115
                elif item == "RGB Color":
                    # **No `Undo.reset()` here**, unlike the four above, even though
                    # RGB Color is no more reversible than they are. ij1's asymmetry.
                    ic.convert_to_rgb()                          # :116-117
                elif item == "8-bit Color":                      # :118-122
                    n_colors = self._get_number()                # :119
                    # :120 — `start = System.currentTimeMillis()` **again**, so the
                    # `IJ.showTime` at `:143` reports only the quantisation and not the
                    # time the dialog was on screen. The one label whose timing excludes
                    # its own dialog.
                    start = time.monotonic()
                    if n_colors != 0:                            # :121
                        ic.convert_rgb_to_indexed_color(n_colors)
                else:
                    # :123-126 — an unknown label restores `changes` and returns
                    # *without* the error dialog. Not the same exit as :132-140.
                    imp.changes = save_changes
                    return
                # :127, and note where it sits: **inside** the single-image `else`.
                # A stack's final `showProgress(1.0)` comes from `StackConverter`
                # itself (`StackConverter.java:90`), so putting this outside the
                # branch would report one progress call too many for every stack.
                IJ.show_progress(1.0)
            if item == "RGB Color":                              # :129-130
                # The second write of the key `run` already cleared at `:17-18`. Inside the
                # `try`, so a refusal skips it — which is why the first one exists.
                imp.set_prop(lut.NAME_KEY, None)
        except UnsupportedConversion:
            # :132-140, in ij1's order.
            IJ.error("Converter", SUPPORTED_CONVERSIONS)
            IJ.show_status("")
            Undo.reset()                                          # :135
            imp.changes = save_changes
            menus.update_menus()
            # **:138, and it was absent until #92.** `IJ.error` has *already* aborted —
            # `abortMacro = title!=null` and the title here is `"Converter"`
            # (`IJ.java:843`, `:852-853`) — so this is the second write to one flag, and
            # dropping it looked free for exactly that reason. It is not: the two writers
            # are independent, and a future `IJ.redirectErrorMessages(true)` takes the
            # `IJ.error` arm that does *not* abort for a title containing "Open" or
            # "Reader" (`:847-848`). The reference's `abort` column is what says ij1 ends
            # up with the flag set on every refusal row.
            macro.abort()                                         # :138
            return

        if roi is not None:                      # :141-142
            imp.roi = roi
        IJ.show_time(imp, time.monotonic() - start, "")   # :143
        imp.repaint_window()                     # :144
        menus.update_menus()                  # :145

    def _get_number(self):
        """Converter.getNumber, Converter.java:175-187.

            if (imp.getType()!=ImagePlus.COLOR_RGB) return 256;
            GenericDialog gd = new GenericDialog("MedianCut");
            gd.addNumericField("Number of Colors (2-256):", 256, 0);
            gd.showDialog();
            if (gd.wasCanceled()) return 0;
            int n = (int)gd.getNextNumber();
            if (n<2) n = 2;
            if (n>256) n = 256;
            return n;

        **THE FIRST LINE IS WHY `8-bit Color` REFUSES WITHOUT SHOWING A DIALOG**, and it is
        the one thing about that row a reading of the menu would get wrong. A non-RGB image
        returns 256 immediately — no widget, no `MedianCut` title on screen — and the caller
        then hands that 256 to a method whose own first statement throws *"Image must be
        RGB"*. So the row **decides a colour count it never uses** and the user sees only
        the *Supported Conversions* dialog. `command-effects.tsv:149`'s cell carries no
        `dlg=` term on either specimen, which is the measurement that says the widget never
        appeared.

        **The clamps are duplicated in `ImageConverter.convertRGBtoIndexedColor:362-363`**,
        so a click's count is clamped twice and the public static's once. Both copies are
        transcribed, because the pair is what makes the public door safe on its own.

        `(int)gd.getNextNumber()` is a **truncating** narrowing cast of a double, so `2.9`
        is 2 and `-0.5` is 0 before the `n<2` clamp lifts it to 2. `NaN` — which is what
        `getNextNumber` returns for an unparseable field — casts to 0 and is then clamped
        to 2, so a garbage entry quantises to two colours rather than cancelling.
        """
        imp = self.imp
        if imp.image_type != COLOR_RGB:                          # :176-177
            return 256
        gd = generic_dialog.GenericDialog("MedianCut")            # :178
        gd.add_numeric_field("Number of Colors (2-256):", 256, 0)  # :179
        gd.show_dialog()                                          # :180
        # `:181-182`, and `was_canceled` is a **property** here where ij1's is a method
        # (`GenericDialog.java:1583`) — `generic_dialog.py:863` reads and `:894` writes it.
        # Spelled with the parentheses this was a `TypeError` that `Executer`'s
        # `catch (Throwable)` swallowed into the Log, which is the shape #365 walked into:
        # a defect on an unmeasured arm reads as a *silent success* from the row's cell.
        if gd.was_canceled:
            return 0
        # :183 — `(int)` of a `double` is JLS §5.1.3, whose NaN arm is **0** and not an
        # exception, so `float_processor.java_int` is the cast rather than Python's `int()`.
        # A `float("nan")` from an unparseable field would raise there and be clamped to 2
        # here, which is the difference between a `ValueError` in the traceback and two
        # colours on the screen.
        n = int(float_processor.java_int(gd.get_next_number()))
        return max(2, min(256, n))                                # :184-186

#: `Image ▸ Type`'s nine rows, and **the argument is the label**: `Converter.run` switches on it
#: (`Converter.java:40`), so the props value repeats what the menu draws.
#:
#: All nine are registered and, as of [#365](https://github.com/aseeber/PyFiji/issues/365), all
#: nine are in `BUILT_LABELS`. Where a click cannot be answered it raises `NotTranscribed`
#: naming the ij1 method, which is a better answer than a menu row that does nothing and gives
#: no reason — and `NotBuilt` cannot say it, because the class *is* transcribed.
#:
#: Derived from `LABELS` rather than typed again: a second copy of nine labels is nine places one
#: can drift, and the drift no test of the registration itself could see.
MENU_ROWS = {label: label for label in LABELS}
MENU_COMMAND = Converter
