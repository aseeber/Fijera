"""TRANSCRIPTION — ij/Undo.java, `Edit ▸ Undo`. One level, one slot, typed.

ij1's undo is **not a command history**. It is a single set of static fields plus
a `what` tag, and the tag decides both what `setup` saves and how `undo` puts it
back (`Undo.java:14-28` names ten types). So "implement undo" is a set of
per-type restore rules, and a type with no rule is not an error — see *THE SWITCH
IS THE POLICY* below.

**One slot for the whole application, and PyFiji reproduces that** rather than
giving each image its own. It is a decision, not an oversight
(docs/adr/0010-undo.md): ADR 0007 makes the data model a divergence where ij1's
shape is *invisible*, and undo's shape is visible — whether undo survives
switching windows is something a teammate can see. So ADR 0005's
reproduce-the-defects rule reaches it, and the reset sites below are transcribed
rather than dropped.

Held in an instance behind a module-level name, like `ij.py` and
`window_manager.py`, so a test can install its own — the reasoning is in `ij.py`'s
docstring.


WHAT THIS BUILDS, AND WHY IT IS TWO TYPES AND NOT TEN
=====================================================

`TYPE_CONVERSION` and `NOTHING`, because those are the only types PyFiji's built
commands can reach. Counting the 48 `Undo.setup` call sites in ij1 1.54p by type
says how much is deliberately absent:

    ROI                 15   ij/plugin/Selection.java (13), RoiRotator, RoiScaler
    FILTER               9   PlugInFilterRunner, BrushTool, RoiManager, Roi, ...
    TRANSFORM            7   Thresholder (2), Rotator, ContrastEnhancer, Plot, ...
    COMPOUND_FILTER(_DONE) 6 CanvasResizer, Rotator, RoiManager
    OVERLAY/_ADDITION    5   OverlayCommands (4), RoiProperties
    TYPE_CONVERSION      3   Converter:96, Binner:29, Resizer:146 (non-crop)
    PASTE                1   ImagePlus:2989
    MACRO                1   macro/Functions.java:155
    NOTHING              1   SimpleCommands:102

Not one of those command classes exists in PyFiji except `Converter`, so the other
eight types would be restore rules for commands that cannot run, with nothing to
test them against.

Worth noticing which type is biggest: **the largest consumer of `Edit ▸ Undo` is
selections, not pixels.** And `Undo.ROI` is a type *inside this file*, distinct
from `Roi.previousRoi` / `Edit ▸ Selection ▸ Restore Selection`, which is a
separate mechanism (noted in `ImagePlus.delete_roi`). The two are easy to
conflate; #33's own text did.


THE SWITCH IS THE POLICY, SO AN UNBUILT TYPE DEGRADES CORRECTLY
===============================================================

`setup` records `whatToUndo = what` for every type (`:55`), and `undo` dispatches
on it through a `switch` with a case per implemented type (`:133-200`). A type
with no case **falls out of the switch to `reset()` at `:201`** — so ij1's own
answer to "a type I cannot restore" is *do nothing, then empty the slot*.

That is exactly what this module does for the eight types above: `setup` stores
the tag and saves nothing, `undo` matches no branch and resets. It is a
transcription of ij1's structure rather than a shortcut, which is why `setup`
does **not** raise `NotTranscribed` — raising there would abort the command that
was only trying to make itself undoable, which is a worse outcome than an undo
that does nothing.


ONE LEVEL OF TYPE-CONVERSION UNDO COSTS NOTHING
===============================================

`setup` saves the processor **by reference**:

    ipCopy = imp.getProcessor();                            // :58
    calCopy = (Calibration)imp.getCalibration().clone();    // :59

No `duplicate()` — compare `MACRO` at `:66` and `COMPOUND_FILTER` at `:72`, which
both do copy. It works only because `ImageConverter` *replaces* the processor
rather than mutating it (`imp.setProcessor(null, ip.convertToByte(doScaling))`,
`ImageConverter.java:36`), so the saved object is the old pixel array — which
would otherwise be garbage. **The undo buffer for a type conversion is free.**

PyFiji's `set_processor` does the same thing (`self.planes = ArrayPlanes(arr)`),
so holding the outgoing `PlaneSource` reproduces it exactly. And that is the
answer to the aliasing trap #33 warned about: never snapshot `imp.plane()`, which
is a *view* into the live array — hold the outgoing `PlaneSource`, which is the
whole object the image is about to stop using.

The eager 16-MB-per-plane copying that trap was worried about belongs to a
different type. `TRANSFORM` calls `imp.duplicate()` and carries its own 200 MB
cap and a single-image-or-composite guard (`:61-64`); it is not built.


WHAT PYFIJI HAS TO SAVE THAT ij1 GETS FREE
==========================================

ij1 holds an `ImageProcessor`, and the display range travels inside it
(`ShortProcessor.min/max`), so `setProcessor(null, ipCopy)` brings the range back
without `Undo` mentioning it. ADR 0007 moved the range into `ImagePlus.luts`, so
here it has to be saved explicitly — measured, not assumed: `tools/undo_reference.js`
shows the range going out at `[245,2965]`, becoming `[0,255]` after the
conversion, and coming back at `[245,2965]`.

**`imp.changes` is *not* restored, and that is measured too.** The same run shows
`changes=false` before the conversion and `changes=true` after the undo — ij1's
`undo()` never touches the flag, so an undone image still prompts to save. The
only field of thirteen that does not come back.


WHERE THE SLOT IS EMPTIED
=========================

ij1 has 22 `Undo.reset()` call sites. Four are reachable in PyFiji and are
transcribed at the places that call them:

    WindowManager.java:48    setCurrentWindow  -> window_manager.set_current_image
    WindowManager.java:431   removeWindow      -> window_manager.remove_image
    Converter.java:135       the failure path  -> converter.Converter.convert
    ImageJ.java:404          mousePressed      -> ui/main_window.py

The last is the odd one and is deliberate: clicking the status bar throws your
undo away. The listener is on `statusLine` and `progressBar` (`ImageJ.java:181,
185`) and **not** on the toolbar or the frame, so picking a tool does not do it.
It lives in `ui/` because it is a widget event; everything else here is `ij1/`'s.

`setCurrentWindow` also calls `imp.trimProcessor()` on the *outgoing* image unless
`Prefs.keepUndoBuffers` (`:43`), which nulls that image's snapshot pixels. The
team's install has it off — read, not copied, since #30:
`prefs.bit(prefs.KEEP_UNDO_BUFFERS_BIT)` is false there — but PyFiji has no
snapshot pixels to trim, since that is `FILTER`'s mechanism, so there is nothing to
reproduce yet.

The other 18 sites are in classes PyFiji does not have. Two are worth naming
because the class *does* exist here in part:

- `Converter.java:105, 108, 111, 114` reset for the four **reversible**
  conversions (`RGB Stack`, `HSB Stack`, `HSB (32-bit)`, `Lab Stack`) — ij1's own
  comment is *"Reversible; no need for Undo"*. All four raise `NotTranscribed` in
  `converter.py`, so the reset is unreachable; recorded here rather than written
  as a line no test can reach.
- `ContrastAdjuster.java:339`, inside `setupNewImage` — so pointing B&C at a
  different image, type or slice discards undo. `contrast_adjuster.py` is only
  `auto_range`, with no window, so this is out of reach too.

**`reset()` is not always a reset**, and the two lines that make that true are
transcribed even though neither type can currently be set: `:109-110` returns
early when `what` is `COMPOUND_FILTER` or `OVERLAY_ADDITION`, so a reset during a
compound filter is a no-op.


NAMED ABSENCES
==============

- **The foreign-image branch** (`:124-132`). When the front image is not the one
  the slot belongs to, ij1 does **not** refuse: it calls
  `imp.getProcessor().swapPixelArrays()` on whatever *is* in front and redraws, so
  a stale filter snapshot on another image gets swapped in. It cannot fire here —
  `swapPixelArrays` needs `snapshotPixels`, which is `FILTER`'s mechanism and
  which PyFiji has none of (both `ByteProcessor.java:182` and
  `ShortProcessor.java:228` return immediately when it is null). Measured to be a
  no-op in Fiji too (`undo-reference.txt`, case `foreign`: the other image is
  untouched). So the branch is here in structure — the early return — and the swap
  is absent. `imp is None` still resets, which is the other half of the same
  branch and is reachable.
- **`swapImages` (`:214-231`) is dead code for this type.** `undo`'s
  `TYPE_CONVERSION` case tries it first (`:154-157`), but it returns false whenever
  width, height or bit depth differ (`:215-217`) — true at all three of
  `TYPE_CONVERSION`'s call sites, since a type conversion changes the bit depth and
  `Binner`/`Resizer` change the size. So the restore is always the `else`,
  `imp.setProcessor(null, ipCopy)`. **Which is why there is no redo**: the swap
  branch returns without resetting, the `setProcessor` branch falls through to
  `reset()` at `:201`. Measured (`undo-reference.txt`, case `plane_twice`: the
  second undo is a no-op) — where `FILTER` undo *does* toggle, returning at `:141`.
- **`Undo.saveOverlay`** (`:98-105`) and the overlay restore (`:205-212`). There
  are no overlays in PyFiji.
- **`IJ.debugMode` logging** at `:47` and `:123`.

Nothing here beeps. Only `OVERLAY_ADDITION` does (`:186, 192`), and an undo with
nothing to undo is silent in ij1 — the menu row is never disabled either, so a
teammate gets no feedback at all. Reproduced by doing nothing.
"""
from __future__ import annotations

from dataclasses import replace

from pyfiji.ij1.window_manager import WindowManager

# Undo.java:14-28 — all ten, because the numbers are a contract with every call
# site in ij1 and a partial list would make a future citation unresolvable. Only
# the two marked BUILT have a restore rule; see the module docstring.
NOTHING = 0                 # BUILT
FILTER = 1
TYPE_CONVERSION = 2         # BUILT
PASTE = 3
COMPOUND_FILTER = 4
COMPOUND_FILTER_DONE = 5
TRANSFORM = 6
OVERLAY_ADDITION = 7
ROI = 8
MACRO = 9
OVERLAY = 10


class UndoState:
    """The static fields of `ij.Undo`, as one object.

    NOT transcribed: `impCopy`, `roiCopy` and `lutCopy` (`:32-39`) — stores for types
    with no restore rule here. `lutCopy` is dead in ij1 as well: the only lines that
    would write it are commented out at `:91-92`.

    **`overlayCopy` and `overlayImageID` are here since
    [#377](https://github.com/aseeber/PyFiji/issues/377)**, and this sentence used to
    list them with the others. `ij.plugin.Resizer` calls the public
    `Undo.saveOverlay(imp)` directly (`Resizer.java:147-148`) whenever the image it is
    about to resize has an overlay, and both reference specimens do — so the write is on
    a route a click takes even though nothing here reads it back. `options.py`'s ruling
    is the precedent: *writing the value ij1 writes is the row's job, and having a reader
    for it is the other row's job.* The reader would be `undoOverlay` (`:205-212`), whose
    swap is a named absence with the rest of `undo`'s restores.
    """

    def __init__(self):
        #: :30 — the tag that decides everything.
        self.what = NOTHING
        #: :31 — which image the slot belongs to. `0` is ij1's empty value and is
        #: not a valid id, since `ImagePlus` ids count down from -2.
        self.image_id = 0
        #: :32, as a `PlaneSource` rather than an `ImageProcessor`. Saved by
        #: reference, exactly as ij1 saves it — see the docstring.
        self.planes = None
        #: Not an ij1 field. ij1 reads the type off the processor's Java class;
        #: PyFiji has no processor object, so `set_processor`'s third argument has
        #: to come from somewhere (`image_plus.set_processor`'s docstring).
        self.image_type = None
        #: Not an ij1 field either — ADR 0007 moved the display range out of the
        #: processor and into the LUTs, so it no longer travels with the pixels.
        self.luts = None
        #: :34
        self.calibration = None
        #: :38 — the overlay `save_overlay` duplicates, or `None`.
        self.overlay = None
        #: :39 — **which image that overlay belongs to**, and `undoOverlay` checks it
        #: (`:206`) where the pixel restores check `image_id`. Two independent guards
        #: for two independent stores, so an overlay saved from one image cannot be put
        #: back onto another.
        self.overlay_image_id = 0

    # -- Undo.saveOverlay, Undo.java:96-105 --------------------------------
    def save_overlay(self, imp):
        """`Undo.saveOverlay(ImagePlus)`, `:98-105` — public, and ij1's javadoc says why.

            /** This function should be called from PlugInFilters that modify the overlay
             *  prior to the operation. For the type 'FILTER', undo of overlays requires
             *  that the modified image also has an overlay. */
            public static void saveOverlay(ImagePlus imp) {
                Overlay overlay = imp!=null?imp.getOverlay():null;
                if (overlay!=null) {
                    overlayCopy = overlay.duplicate();
                    overlayImageID = imp.getID();
                } else
                    overlayCopy = null;
            }

        **A null overlay clears the store and leaves `overlayImageID` alone** (`:103-104`),
        so the id can outlive the copy it identified — harmless, because `undoOverlay`
        tests the copy first, and transcribed rather than tidied for that reason.

        `imp==null` is folded into the same `else` by the ternary, which is the one arm
        `Undo.setup(OVERLAY, null)` could reach — except that `setup` returns at `:42-46`
        before it gets here, so the null-image case is only reachable through this public
        door.

        The copy is `Overlay.duplicate()`, which clones every ROI (`overlay.duplicate`), so
        a later `set_location` on the live overlay cannot move the saved one.
        """
        from pyfiji.ij1 import overlay as overlay_module

        overlay = imp.overlay if imp is not None else None       # :99
        if overlay is not None:                                  # :100
            self.overlay = overlay_module.duplicate(overlay)     # :101
            self.overlay_image_id = imp.id                       # :102
        else:
            self.overlay = None                                  # :104

    # -- Undo.setup, Undo.java:41-94 ---------------------------------------
    def setup(self, what, imp):
        """Record the slot. `imp=None` empties it, whatever `what` says.

        `:42-46` is the empty-the-slot idiom, and it is ij1's own — the one
        `SimpleCommands.java:102` uses as `Undo.setup(Undo.NOTHING, null)`. Note
        the order: `whatToUndo = NOTHING` happens **before** `reset()`, which is
        what lets it empty a slot holding one of the two types whose `reset`
        returns early (`:109-110`). Reversing those two lines would leave a
        compound-filter slot in place.

        The `FILTER`-during-compound early return (`:48-49`) and the
        `COMPOUND_FILTER_DONE` promotion (`:50-54`) are transcribed with it: they
        are the only paths where `setup` declines to overwrite the slot, and
        getting them wrong would make a future compound filter undo the wrong
        step rather than fail visibly.
        """
        if imp is None:                                   # :42-46
            self.what = NOTHING
            self.reset()
            return
        if what == FILTER and self.what == COMPOUND_FILTER:    # :48-49
            return
        if what == COMPOUND_FILTER_DONE:                  # :50-54
            if self.what == COMPOUND_FILTER:
                self.what = what
            return
        self.what = what                                  # :55
        self.image_id = imp.id                            # :56
        if what == TYPE_CONVERSION:                       # :57-59
            self.planes = imp.planes
            self.image_type = imp.image_type
            self.luts = [lut.copy() for lut in imp.luts]
            # `clone()` on ij1's Calibration is Object's shallow one; every field
            # of PyFiji's is immutable, so `replace` with no changes matches it.
            self.calibration = replace(imp.calibration)
        else:
            # :89-93's else, plus the seven types whose stores are absent. The tag
            # is still recorded, so `undo` matches no branch and resets — ij1's
            # own behaviour for a type its switch has no case for.
            self.planes = None
            self.image_type = None
            self.luts = None
            self.calibration = None

    # -- Undo.reset, Undo.java:107-119 ------------------------------------
    def reset(self):
        """Empty the slot — except for two types, where this does nothing.

        `:109-110`'s early return is unreachable today (nothing sets either type)
        and is transcribed anyway, because it is the rule that makes `Undo.reset()`
        an unreliable name: a `reset` in the middle of a compound filter must not
        discard the step the filter is still building.
        """
        if self.what in (COMPOUND_FILTER, OVERLAY_ADDITION):   # :109-110
            return
        self.what = NOTHING                               # :111
        self.image_id = 0                                 # :112
        self.planes = None                                # :113
        self.image_type = None
        self.luts = None
        self.calibration = None                           # :115
        self.overlay = None                               # :118
        # `overlayImageID` is **not** cleared here either (`:107-119` never assigns it),
        # for the reason `save_overlay`'s null arm gives.

    # -- Undo.undo, Undo.java:121-202 -------------------------------------
    def undo(self):
        """Put the slot back, then empty it. Silent when there is nothing to do.

        The `imp is None` half of `:124-132` resets and returns. The other half —
        a foreign image in front — returns **without** resetting, because ij1's
        swap-and-redraw path falls out at `:131` and only the null path reaches
        `reset()` at `:130`. The swap itself is a named absence; see the docstring.
        """
        imp = WindowManager.current_image
        if imp is None or self.image_id != imp.id:        # :124
            if imp is None:                              # :125-130, inverted
                self.reset()
            return                                       # :131
        # The type check is ij1's `switch` (`:133`, `:148`, `:168`) and the `planes` check
        # is its `if (ipCopy!=null)` (`:151`). The second is redundant here — only
        # `TYPE_CONVERSION` ever stores planes — and both are kept because they are
        # two different guards in ij1 and the redundancy is what makes adding a ninth
        # type safe rather than a matter of remembering. **Adding the ninth is what
        # [#642](https://github.com/aseeber/PyFiji/issues/642) did**, and it cost one `elif`
        # for exactly that reason.
        if self.what == TYPE_CONVERSION:                 # :148
            if self.planes is not None:                  # :151
                # ij1 restores the calibration first (`:152-153`). The order is
                # unobservable in PyFiji — the saved calibration's `bit_depth`
                # always matches the type being restored, so `set_processor`
                # recomputing it changes nothing — and it is kept as ij1's.
                if self.calibration is not None:         # :152-153
                    imp.calibration = replace(self.calibration)
                # :154-157's swapImages cannot succeed for this type — the bit
                # depth always differs — so this is always ij1's `:158` else.
                # `TYPE_CONVERSION` is only ever set up for a single-plane image
                # (`Converter.java:96` is inside the `stackSize>1` else), so plane
                # (0,0,0) is the whole image and `set_processor` is the right
                # call rather than `set_stack`.
                imp.set_processor(None, self.planes.plane(0, 0, 0),
                                  self.image_type)       # :158
                # Not ij1's, because ij1 did not have to: the range rides inside
                # the ImageProcessor it just put back. See the docstring.
                imp.luts = [lut.copy() for lut in self.luts]
        elif self.what == PASTE:                         # :168
            # `:169-171`, built at [#642](https://github.com/aseeber/PyFiji/issues/642) —
            # **the second type this class can restore, and the only one whose restore lives
            # entirely in another class.** `ImagePlus.paste:2989` arms the slot when a
            # floating paste starts and `Roi.end_paste` re-arms it as `FILTER` the moment
            # the paste lands (`Roi.java:1774`), so this case is reachable only *during* the
            # float — `Edit ▸ Undo` a moment later takes `FILTER`'s path instead, and that
            # one is still a tag with no store.
            #
            # ij1's `case PASTE:` ends in `break` and not `return`, so it falls through to
            # `:201`'s `reset()` exactly as the arm above does. The `ROI` case is the one
            # that returns early (`:179`, *"don't reset"*), and it is still absent.
            roi = imp.roi                                # :169
            if roi is not None:                          # :170
                roi.abort_paste(imp)                     # :171
        # Every other type falls out of ij1's switch to here. `imp.changes` is
        # deliberately untouched — measured: an undone image stays modified.
        self.reset()                                     # :201


#: The module-level instance. See `ij.py`'s docstring on why these are instances.
Undo = UndoState()
