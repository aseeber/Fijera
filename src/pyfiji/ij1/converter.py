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

NOT TRANSCRIBED, AND NAMED RATHER THAN SILENT
=============================================

`Undo.setup(Undo.TYPE_CONVERSION, imp)` (`:96`) — `ij/Undo.java` does not exist in
PyFiji, so a converted image is undoable in Fiji and is not here. `Edit ▸ Undo` is
not wired to anything either, so nothing can currently observe the gap; it is
recorded in `ij.py`'s docstring rather than stubbed with a no-op that would make
this call site look finished.

`Recorder` (`ImageConverter.record()`) — the macro Recorder is fog on the map.

The composite and RGB-stack pre-checks at `:17-27` are guarded and raise, rather
than being dropped: an `Image ▸ Type ▸ RGB Color` click on a composite takes a
different path entirely, and a missing guard would silently run the wrong one.
"""
from __future__ import annotations

import time

from pyfiji.ij1 import menus
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import (ImageConverter, NotTranscribed,
                                        UnsupportedConversion)
from pyfiji.ij1.stack_converter import StackConverter
from pyfiji.ij1.window_manager import WindowManager

#: Converter.java:40 — the nine labels this command implements, in the order the
#: docstring lists them. `ij1/menus.py`'s `Type>` rows are these plus `8-bit
#: Color`, which is `:88-92`/`:118-122` and shows a `GenericDialog`.
LABELS = ("8-bit", "16-bit", "32-bit", "8-bit Color", "RGB Color", "RGB Stack",
          "HSB Stack", "Lab Stack", "HSB (32-bit)")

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
                else:
                    raise NotTranscribed(
                        f"Converter.convert's stack {item!r} branch "
                        "(Converter.java:74-92)")
            else:
                # :96 — Undo.setup(Undo.TYPE_CONVERSION, imp). See the docstring.
                if item == "8-bit":
                    ImageConverter(imp).convert_to_gray8()       # :98-99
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
            imp.changes = save_changes
            menus.update_menus()
            return

        if roi is not None:                      # :141-142
            imp.roi = roi
        IJ.show_time(imp, time.monotonic() - start, "")   # :143
        imp.repaint_window()                     # :144
        menus.update_menus()                  # :145
