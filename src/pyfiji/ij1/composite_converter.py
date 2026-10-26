"""TRANSCRIPTION — ij/plugin/CompositeConverter.java, `Image ▸ Color ▸ Make Composite`.

Read `docs/wayfinder/composite-converter-rows.md` before changing anything here. 48 cases of
ij1 1.54p were measured before a line of `run` was written
([#357](https://github.com/aseeber/PyFiji/issues/357)).

**This module used to open "Not the row."** — it carried `makeComposite` and the private
`convertRGBToComposite` alone, because `RGBStackMerge.mergeStacks()`' third dispatch arm
calls the first of them (`:192`) and [#90](https://github.com/aseeber/PyFiji/issues/90) is
that arm's ticket. #357 is the row's, and it is now here.

THE SAME THREE PLANES GET THREE ANSWERS, AND ONE OF THEM DEPENDS ON A PRIVATE STATIC
=====================================================================================

`run`'s dispatch is four arms and its second test reads a field nothing on screen can set:

    if (imp.getBitDepth()==24) { ... }                                        // :28
    else if (c>=2 || (IJ.macroRunning()&&c>=1) || threeSliceStack) { ... }     // :47
    else IJ.error("To create a composite, ...");                              // :77-78

`IJ.macroRunning()` is `IJ.java:434-436`, the bare `private static boolean` that only
`IJ.run`, `IJ.open`, `IJ.openImage` and `IJ.newImage` write — **not** `IJ.isMacro()`, which
is `macroRunning || Interpreter.getInstance()!=null` and which this same method asks at
`:45` and again at `:74`. Three questions about macros in thirty lines, two predicates, and
the one that decides which arm fires is the narrower. `docs/wayfinder/macro-fork.tsv:172`
recorded this row as `structural:macro-running@CompositeConverter.run:47` with both arms
`unread`; the reference's two doors are that reading.

`threeSliceStack` is `:27`, `imp.getStackSize()==3 && z==3`, so the axis three planes lie on
decides the answer as well. Measured, on one specimen digest (`a2d86fc1`) under two shapes:

    g8z3  1x3x1   click   ->  3 channels, slices relabelled Red|Green|Blue, composite
    g8t3  1x1x3   click   ->  IJ.error, Macro.abort, nothing touched
    g8t3  1x1x3   macro   ->  1 channel, 3 frames, composite, openAsHyperStack true

AND THE ARM THAT FIRES WRITES TO THE USER'S IMAGE NINE STATEMENTS ABOVE THE CANCEL
==================================================================================

`:48-54` is the `threeSliceStack` repair — `imp.setDimensions(3,1,1)` and three
`stack.setSliceLabel` calls — and `:59-62` is the dialog and its `if (gd.wasCanceled())
return`. So *Cancel* leaves a three-slice stack re-cut into three channels and relabelled
`Red`, `Green`, `Blue`, and there is no `Undo.setup` anywhere in the class. The writes are
measured (`src.dims` `3,1,1` and `src.labels` `Red|Green|Blue` on `g8z3`, both doors); that
they precede the cancel is read off the line numbers, because a macro-mode `showDialog`
cannot cancel (`GenericDialog.java:1509-1512` disposes and returns) and a real Cancel needs
the screen.

WHAT IT REFUSES, AND IT IS ONE STATIC ON THE HALF A WINDOW MAKES REACHABLE
===========================================================================

Both arms that build a composite end the same way::

    ImageWindow win = imp.getWindow();
    Point loc = win!=null?win.getLocation():null;
    ...
    if (loc!=null) ImageWindow.setNextLocation(loc);      // :33, and :72-73

`ij.gui.ImageWindow.setNextLocation` is a static that forces the position of the next window
opened, and `ij1/image_window.py` has `next_location`, which is the **cascade** this would
override. `ij1/rgb_stack_converter.convert_to_rgb` refuses by that name on the same static
(`RGBStackConverter.java:65`) and `ij1/image_converter.convert_to_lab` names it too, so this
is the third call site in the tree to stop there and the first that is a menu row.

The refusal is under `win is not None`, which is ij1's own guard, so **every case the
reference could reach runs whole**: a `jjs` JVM has no windows, `loc` is null and the
statement is skipped. In the running application the image does have a window, and then the
24-bit arm stops with the source's stack already emptied by `:32` and the composite unshown,
and the dialog arm stops with the source already hidden by `:71`. Both are recorded in
§6 of the rows doc rather than only here.

TWO ARMS AND ONE `null`, AND ONLY ONE OF THE ARMS CONSUMES ITS ARGUMENT
======================================================================

    24-bit, one plane    `new CompositeImage(imp, COMPOSITE)`, whose own constructor
                         splits the packed pixels through `getRGBStack`
                         (`CompositeImage.java:53-57`). Three channels, one z, one t,
                         **`openAsHyperStack` false**, and the source is untouched.
    24-bit, a stack      `convertRGBToComposite`, which walks the stack **deleting slice
                         1** and appending R, G and B — so it empties its argument, and
                         the result is `3 x z x t` with `openAsHyperStack` **true**.
    anything else        `null` (`:86-87`), which a Java caller then dereferences.

Both measured, and the pair is the point: one call, two answers about whether the image you
handed in survives. `RGBStackMerge` has the same asymmetry between its `keep` arms, and
between them they are the second instance of #88's *"a public static can consume the object
you handed it"* caution.

`convertRGBToComposite`'s own `getStackSize()==1` early return (`:93-94`) is what routes the
single-plane case to the constructor, and `:91-92`'s `IllegalArgumentException` is
unreachable through `makeComposite`, which has already tested the bit depth.

NOT TRANSCRIBED
===============

`Recorder.scriptMode()`/`recordCall` (`:83-84`) — the macro Recorder is fog, and it is a
`recordCall` rather than a `record`, so it emits a line of script and changes nothing.
"""
from __future__ import annotations

from pyfiji.ij1 import color_processor, composite_image, generic_dialog, image_stack, macro
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `:59` — the dialog's title, and it is the row's label without the verb. The `Choice`'s
#: own label is `:60`'s `"Display Mode:"`.
DIALOG_TITLE = "Make Composite"
CHOICE_LABEL = "Display Mode:"

#: `:55` — `String[] modes = {"Composite", "Color", "Grayscale"}`, and their **order is the
#: answer**: `:63`'s `gd.getNextChoiceIndex()` is used as `index+1`, which is
#: `CompositeImage.COMPOSITE`, `COLOR`, `GRAYSCALE` (`CompositeImage.java:13`). So the three
#: strings are an enumeration written twice in two files, and a fourth entry here would be
#: `TRANSPARENT`, which `:12`'s own comment says *"has not yet been implemented"*.
MODES = ("Composite", "Color", "Grayscale")

#: `:77-78`'s sentence, whole, including the leading space on its second line. It reaches
#: `IJ.error(String)` — the **one-argument** overload, which aborts off any thread whose
#: name does not end `JavaScript` (`IJ.java:823-829`). Measured: `error` is this string and
#: `aborted` is `true` on all five cases that reach it.
NO_COMPOSITE_ERROR = ("To create a composite, the current image must be\n"
                      " a stack with at least 2 channels or be in RGB format.")

#: What both composite-building arms stop on in the running application, spelled once so the
#: two sites cannot drift apart. **The same static `ij1/rgb_stack_converter.py:129-133`
#: refuses on** (`RGBStackConverter.java:65`) and `ij1/image_converter.py:953-957` names
#: inside a larger absence — this is the third call site in the tree and the first that is a
#: menu row.
#:
#: It is **not** a `MENU_GAPS` entry and so not a name in
#: `command_survey.MECHANISM_NAMES`: the guard is `win!=null`, ij1's own, and every case
#: `docs/wayfinder/composite-converter-reference.tsv` records runs past it. What puts the
#: label in `MENU_ROWS` is `gel_analyzer.BUILT_LABELS`' rule — the click
#: `docs/wayfinder/command-effects.tsv:172` recorded completes here — and the arm a window
#: makes reachable is §6 of the rows doc rather than a mechanism-queue entry.
NEXT_LOCATION_ABSENT = (
    "PyFiji has no ij.gui.ImageWindow.setNextLocation, the static that forces the "
    "position of the next window opened (CompositeConverter.java:33 and :72-73, reached "
    "only when the image already has one). ij1/image_window.py has next_location, which "
    "is the cascade this would override, and ImagePlus.win is held opaquely here so the "
    "getLocation() one statement above each call has nothing to read either")


def make_composite(imp: ImagePlus) -> ImagePlus | None:
    """makeComposite, CompositeConverter.java:81-88.

        if (imp.getBitDepth()==24) {
            ...
            return convertRGBToComposite(imp);
        } else
            return null;

    **`null` for every depth but 24**, and `RGBStackMerge` dereferences it immediately
    (`:192-193` does `imp2.setTitle`), so an 8-bit source reaching that arm is a
    `NullPointerException` in ij1. It cannot: the arm is guarded by `isRGB`. Three
    reference rows say the null is the answer rather than an error.
    """
    if imp.bit_depth() == 24:                                       # :82
        return _convert_rgb_to_composite(imp)                       # :85
    return None                                                     # :86-87


def _convert_rgb_to_composite(imp: ImagePlus) -> ImagePlus:
    """convertRGBToComposite, CompositeConverter.java:90-117 — the private, and it consumes.

        if (imp.getStackSize()==1)
            return new CompositeImage(imp, IJ.COMPOSITE);            // :93-94
        ...
        for (int i=0; i<n; i++) {
            ColorProcessor ip = (ColorProcessor)stack1.getProcessor(1);
            stack1.deleteSlice(1);                                   // :104
            ...
            ip.getRGB(R, G, B);
            stack2.addSlice(null, R);                                // :109-111
            stack2.addSlice(null, G);
            stack2.addSlice(null, B);
        }
        ImagePlus imp2 = new ImagePlus(imp.getTitle(), stack2);
        imp2.setDimensions(3, z, t);
        imp2 = new CompositeImage(imp2, IJ.COMPOSITE);

    Three things worth keeping straight:

    * **The single-plane arm goes through `CompositeImage`'s constructor**, which does its
      own split (`getRGBStack`, `CompositeImage.java:53-57`) and leaves the source's stack
      alone. So a one-plane RGB image survives the call and a stack does not — and it takes
      **two** cells to say so, which [#357](https://github.com/aseeber/PyFiji/issues/357)
      measured: `srcsize` is `getStackSize()` and answers **1 for both**, because
      `ImagePlus.java:1242-1244` floors an empty stack at 1, while `srcraw` is
      `getStack().getSize()` and answers 1 against **0**. The sentence here used to cite one
      number and give the pair's values, which was right about the row and wrong about which
      reading produced them.
    * **The interleave is R, G, B per slice**, so the merged order is channel-fastest, which
      is what `setDimensions(3, z, t)` then reads it as.
    * **The title is the source's, unchanged** — where `RGBStackMerge` overwrites it with
      `"Composite"` at its own `:193`, so the two write different titles onto the same
      object one line apart.

    `n = z*t` (`:100`) rather than `getStackSize()`, which for an RGB stack are the same
    number because an RGB image has one channel.
    """
    if imp.stack_size() == 1:                                       # :93-94
        # `new CompositeImage(imp, COMPOSITE)`, whose own 24-bit arm does the split —
        # `composite_image.wrap` carries it (`CompositeImage.java:52-61`), and #90 is what
        # made that arm reachable. The source is left alone, which is the half of this
        # method's asymmetry the loop below does not have.
        return composite_image.wrap(imp, composite_image.COMPOSITE)
    width, height = imp.width, imp.height                           # :95-96
    stack1 = image_stack.stack_of(imp)                               # :97
    z, t = imp.n_slices, imp.n_frames                                # :98-99
    n = z * t                                                        # :100
    stack2 = image_stack.Stack(width, height, GRAY8)                 # :101
    for _i in range(n):                                             # :102
        plane = stack1.get_processor(1)                              # :103
        stack1.delete_slice(1)                                      # :104
        r, g, b = color_processor.get_rgb(plane)                     # :105-108
        stack2.add_slice(r)                                         # :109
        stack2.add_slice(g)                                         # :110
        stack2.add_slice(b)                                         # :111
    imp2 = ImagePlus(imp.title,                                     # :113
                     stack2.volume().reshape(1, stack2.size(), 1, height, width),
                     GRAY8)
    imp2.set_dimensions(3, z, t)                                    # :114
    return composite_image.wrap(imp2, composite_image.COMPOSITE)     # :115


class CompositeConverter:
    """CompositeConverter, CompositeConverter.java:12-119 — a `PlugIn` and two statics.

    No fields at all, so no `__init__`: everything `run` needs it reads off the image or
    off a static of `IJ`. That is rarer than it looks in this package — `CircularRoiMaker`
    and `GelAnalyzer` both carry state between a click and a dialog listener, and this
    class has no listener.
    """

    def run(self, arg):
        """run, CompositeConverter.java:14-79 — four arms and three questions about macros.

        The module docstring is the argument; this is the statement-by-statement reading.
        Two things about the shape are worth having in front of the code:

        **`c`, `z` and `t` are read at `:24-26` and the arm at `:47` uses those values**,
        not the ones `:49`'s `setDimensions(3,1,1)` leaves. So a three-slice stack enters
        the arm on `threeSliceStack` with `c` still 1, and `:57`'s `c==1 && z*t>7` is asked
        of the *old* triple as well — which is why `g8z3` gets the Composite default even
        though the image it is about to build has three channels.

        **`:36`'s `z*t==1` is the old triple too**, and it decides whether the 24-bit arm
        hides the source or closes it. `rgb1` takes the hide and `rgb3` takes the close, and
        the argument `run` was given is read on the close side alone (`:40`) — so
        `Make Composite` and `RGB Stack`'s `run("composite")` differ on a stack and agree on
        a plane. Measured, four cases: `rgb1` answers `mode=1` for both spellings and
        `rgb3` answers `1` and `2`.
        """
        imp = IJ.get_image()                                        # :15
        if imp is None:                                             # `get_image`'s divergence
            # ij1 reaches `System.exit(0)` here with no `ij` instance and `Macro.abort()`
            # with one (`IJ.java:1806-1816`); `ij1/ij.py`'s `get_image` returns `None` and
            # says why, and *"every caller tests for it"* is that docstring's own sentence.
            # `circular_roi_maker.run:203-204` is the precedent.
            return
        if imp.composite:                                           # :16
            # `:17`'s cast is the type system's, not a statement: ADR 0007 has no
            # `CompositeImage` object to cast to, and `imp.composite` is the predicate
            # `isComposite()` reads.
            if imp.display_mode != composite_image.COMPOSITE:       # :18
                composite_image.set_mode(imp, composite_image.COMPOSITE)   # :19
                imp.update_and_draw()                               # :20
            return                                                  # :22
        c = imp.n_channels                                          # :24
        z = imp.n_slices                                            # :25
        t = imp.n_frames                                            # :26
        three_slice_stack = imp.stack_size() == 3 and z == 3        # :27
        if imp.bit_depth() == 24:                                   # :28
            win = imp.get_window()                                  # :29
            # **`:30`'s `win.getLocation()` is not read**, and the reason is that its only
            # consumer is the refusal: `loc` is non-null exactly when `win` is (`:30` is
            # `win!=null?win.getLocation():null`), and `:33` does nothing else with the
            # value. So the test below is `:30` and `:33` together, and asking the handle
            # for a number first could only fail — `ImagePlus.win` is held *opaquely*
            # (`get_window`: a thirteen-member protocol two unrelated classes implement, and
            # a field a caller may set directly), and a first draft that read `bounds()` off
            # it died with `TypeError` on `tests/test_converter_rows.py`'s stub, whose
            # `bounds` is a tuple.
            #
            # **What a stub must now carry is `close()`**, since
            # [#501](https://github.com/aseeber/PyFiji/issues/501): `imp.hide()` at `:37` and
            # `:71` is `win.close(); win = null` in ij1, so both arms below call into the
            # handle before they refuse. Reading a *number* off it is still what this
            # paragraph rules out; making the one call ij1 makes is not the same thing.
            slice_no = imp.current_slice                            # :31
            imp2 = make_composite(imp)                              # :32
            if win is not None:                                     # :30, :33
                raise NotTranscribed(NEXT_LOCATION_ABSENT)
            imp2.show()                                             # :34
            imp.changes = False                                     # :35
            if z * t == 1:                                          # :36
                imp.hide()                                          # :37
                # `:38`, and it is a **no-op on every path that can reach it**. ij1's own
                # method returns at its first statement for a null window
                # (`WindowManager.java:31-33`), and `imp2` has one only if `imp` had one —
                # which is the condition the raise at `:33` above already took. So the
                # reachable argument is always null and the call does nothing; `imp2.show()`
                # at `:34` has already made the image current, which is what the reference's
                # `cur.same=false` records.
                #
                # ~~*"and PyFiji has no `WindowManager.set_current_window` to call with it:
                # `set_current_image` is the nearest, and it would move the front image
                # where ij1 returns without doing so"*~~ — built by
                # [#613](https://github.com/aseeber/PyFiji/issues/613), so the line ij1
                # writes is now the line here, and the guard that makes it inert is ij1's
                # own rather than this comment's. The analysis above was right and the
                # workaround it declined is no longer the only option.
                WindowManager.set_current_window(imp2.get_window())  # :38
            else:
                if arg is not None and arg == "color":              # :40
                    composite_image.set_mode(imp2, composite_image.COLOR)   # :41
                imp2.set_slice(slice_no)                            # :42
                imp.close()                                         # :43
            if IJ.is_macro() and not macro.is_batch_mode():         # :45
                IJ.wait(500)                                        # :46
        elif c >= 2 or (IJ.macro_running() and c >= 1) or three_slice_stack:   # :47
            if three_slice_stack:                                   # :48
                # **The user's image, written to nine statements above the Cancel.** See
                # the module docstring; there is no `Undo.setup` anywhere in this class.
                imp.set_dimensions(3, 1, 1)                         # :49
                imp.set_slice_label("Red", 1)                       # :51
                imp.set_slice_label("Green", 2)                     # :52
                imp.set_slice_label("Blue", 3)                      # :53
            mode = MODES[0]                                         # :56
            if c == 1 and z * t > 7:                                # :57
                mode = MODES[2]                                     # :58
            gd = generic_dialog.GenericDialog(DIALOG_TITLE)         # :59
            gd.add_choice(CHOICE_LABEL, list(MODES), mode)          # :60
            gd.show_dialog()                                        # :61
            if gd.was_canceled:                                     # :62
                return
            index = gd.get_next_choice_index()                      # :63
            # `new CompositeImage(imp, index+1)` — a **second object**, and this row is
            # what made that observable. `composite_image.new_composite` is the
            # constructor over a sibling; `wrap` would return `imp` itself and the
            # reference's `cur.same` column says ij1 returns something else.
            ci = composite_image.new_composite(imp, index + 1)      # :64
            if imp.bit_depth() != 8:                                # :65
                composite_image.reset(ci)                           # :66
                composite_image.reset_display_ranges(ci)            # :67
            win = imp.get_window()                                  # :69
            # `:70`'s `win.getLocation()`, unread for the reason the 24-bit arm above gives.
            imp.hide()                                              # :71
            if win is not None:                                     # :70, :72-73
                raise NotTranscribed(NEXT_LOCATION_ABSENT)
            if IJ.is_macro():                                       # :74
                IJ.wait(250)                                        # :75
            ci.show()                                               # :76
        else:
            IJ.error(NO_COMPOSITE_ERROR)                            # :77-78


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: `IJ_Props.txt:140`, `color08="Make Composite",ij.plugin.CompositeConverter` — no
#: argument, so this is a `PlugIn` and ADR 0008's command protocol fits with no
#: `PlugInFilterRunner`. The label has no ellipsis even though one arm of the class opens a
#: dialog, which is ij1's own: three of the four arms do not.
#:
#: **No `BUILT_LABELS`**, which `executer.is_built`'s `label not in rows` fallthrough makes
#: the right declaration for a one-label module — `channel_splitter.py`'s shape, and its
#: rule for what makes a label built: the click `docs/wayfinder/command-effects.tsv:172`
#: recorded completes here. That click is a 17-slice 8-bit stack under `IJ.run`, so it is
#: `:47`'s arm with `macroRunning` true and `:57`'s Grayscale default — `g8z17`/`running` in
#: the reference, which runs to `ci.show()`.
MENU_ROWS = {"Make Composite": ""}
MENU_COMMAND = CompositeConverter
