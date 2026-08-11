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
*"Reversible; no need for Undo"*. All four raise `NotTranscribed` below, so the
reset is unreachable and is recorded here rather than written as a line no test can
reach.

NOT TRANSCRIBED, AND NAMED RATHER THAN SILENT
=============================================

`Recorder` (`ImageConverter.record()`) — the macro Recorder is fog on the map.

The composite and RGB-stack pre-checks at `:17-27` are guarded and raise, rather
than being dropped: an `Image ▸ Type ▸ RGB Color` click on a composite takes a
different path entirely, and a missing guard would silently run the wrong one.
"""
from __future__ import annotations

import time

from pyfiji.ij1 import macro, menus
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import ImageConverter, UnsupportedConversion
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.stack_converter import StackConverter
from pyfiji.ij1.undo import TYPE_CONVERSION, Undo
from pyfiji.ij1.window_manager import WindowManager

#: Converter.java:40 — the nine labels this command implements, in the order the
#: docstring lists them. `ij1/menus.py`'s `Type>` rows are these plus `8-bit
#: Color`, which is `:88-92`/`:118-122` and shows a `GenericDialog`.
LABELS = ("8-bit", "16-bit", "32-bit", "8-bit Color", "RGB Color", "RGB Stack",
          "HSB Stack", "Lab Stack", "HSB (32-bit)")

#: The labels a click can actually run, as of #92 — two of the nine. Named rather than left
#: implicit because `tests/test_menus.py`'s ratchets count them and `LABELS` above counts the
#: rows the class is *registered* for.
#:
#: **The difference is not what `NotBuilt` measures**, which this comment said until
#: [#141](https://github.com/aseeber/PyFiji/issues/141) and which was the reading that made the
#: overstatement invisible: a `Converter` row is registered under `Converter`, so it never reaches
#: `NotBuilt` and never appeared in the backlog at all. The seven are the survey's
#: `an unbuilt arm` bucket, and this tuple is now one of six such declarations rather than a
#: special case — see `executer.ROW_DECLARATIONS`.
BUILT_LABELS = ("8-bit", "32-bit")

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
        """Converter.run, Converter.java:14-36."""
        self.imp = WindowManager.current_image
        if self.imp is None:
            IJ.no_image()                        # :35
            return
        imp = self.imp
        if imp.composite and arg in ("RGB Color", "RGB Stack"):
            # :19-27 — two separate composite paths, neither of them this one.
            raise NotTranscribed(
                f"Converter.run's composite {arg!r} path (Converter.java:19-27) "
                "— RGBStackConverter / convertCompositeToRGBStack")
        if imp.lock():                           # :28
            try:
                self.convert(arg)
            finally:
                imp.unlock()                     # :30
            imp.set_title(imp.title)             # :31, "updates size in Window menu"
        else:
            IJ.log(f"<<Converter: image is locked ({imp!r})>>")   # :33

    def convert(self, item):
        """Converter.convert, Converter.java:41-146.

        The `try`/`except UnsupportedConversion` mirrors ij1's
        `catch (IllegalArgumentException e)` at `:132-140`, including the order of
        the four things it does on the way out.
        """
        imp = self.imp
        is_stack = imp.stack_size() > 1          # :44-45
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

        try:
            if is_stack:
                if item == "8-bit":
                    StackConverter(imp).convert_to_gray8()       # :72-73
                elif item == "32-bit":
                    # **:76-77, and it is the one row that does not call `StackConverter`.**
                    # Every other type in the stack branch goes straight there; `32-bit`
                    # goes through `ImageConverter`, which adds its own type guard and the
                    # `IJ.setMinAndMax` that restores the calibrated display range. See
                    # `ImageConverter.convert_to_gray32`.
                    ImageConverter(imp).convert_to_gray32()      # :76-77
                else:
                    raise NotTranscribed(
                        f"Converter.convert's stack {item!r} branch "
                        "(Converter.java:74-92)")
            else:
                Undo.setup(TYPE_CONVERSION, imp)                  # :96
                if item == "8-bit":
                    ImageConverter(imp).convert_to_gray8()       # :98-99
                elif item == "32-bit":
                    ImageConverter(imp).convert_to_gray32()      # :102-103
                elif item in LABELS:
                    raise NotTranscribed(
                        f"Converter.convert's single-image {item!r} branch "
                        "(Converter.java:100-122)")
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

#: `Image ▸ Type`'s nine rows, and **the argument is the label**: `Converter.run` switches on it
#: (`Converter.java:40`), so the props value repeats what the menu draws.
#:
#: All nine are registered even though `BUILT_LABELS` is two. The other seven raise
#: `NotTranscribed` naming the ij1 method, which is a better answer to a click than a menu row
#: that does nothing and gives no reason — and `NotBuilt` cannot say it, because the class *is*
#: transcribed.
#:
#: Derived from `LABELS` rather than typed again: a second copy of nine labels is nine places one
#: can drift, and the drift no test of the registration itself could see.
MENU_ROWS = {label: label for label in LABELS}
MENU_COMMAND = Converter
