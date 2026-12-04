"""TRANSCRIPTION — ij/plugin/HyperStackConverter.java, two of `Image ▸ Hyperstacks`' rows.

325 lines, **two** menu rows at two arguments, and both run as of
[#580](https://github.com/aseeber/PyFiji/issues/580).

    Image ▸ Hyperstacks ▸ Stack to Hyperstack...   ("stacktohs")   IJ_Props.txt:186
    Image ▸ Hyperstacks ▸ Hyperstack to Stack      ("hstostack")   IJ_Props.txt:187

for [#317](https://github.com/aseeber/PyFiji/issues/317) and #580. No Fiji was launched for
either: what decided both rows is `docs/wayfinder/command-effects.tsv:209-210`, already
committed. Findings: `docs/wayfinder/hyperstack-rows.md`.

BOTH ROWS END AT THE SAME STATEMENT AND ONLY ONE CELL COULD SEE IT
===================================================================
`new StackWindow(imp2)` is `:229` and `:311` — one statement per row, and in both it is
reached with `imp2 == imp` for an image that already has a window. That is ij1's *replacing*
constructor: `ImageWindow.java:107-131` builds a second window over the same `ImagePlus`,
`WindowManager.addWindow`s it, and then **closes the first** at `:125`.

~~*"PyFiji has the manager half of that close and not the screen half, which is
`ij.gui.ImageWindow.close`"*~~ — it has both as of
[#501](https://github.com/aseeber/PyFiji/issues/501), and **the row still refused**, which is
the reading that ticket left here. The close was never the smaller half: `:107-131` is
twenty-five statements of which the close is one, and the other twenty-four are a second
window built over a live image — the canvas inherited (`:111`) or re-fitted (`:109`), the
location taken from the window about to go (`:112-113`), `pack`/`show` before rather than
after registration (`:114-119`), and `changes` saved and restored around the close
(`:122-126`) so that the window it destroys provably cannot prompt.
`ui/image_window.ImageWindow.replace_previous_window` is that arm, and
`ui/main_window.open_image` — which has called itself this constructor's body since #38 —
is where the two reads above the registration happen.

**Twenty-five statements, twenty-three paid and two named.** `:110-111` is the branch that
*inherits* the outgoing window's canvas rather than fitting a new one, and it is selected by
`newCanvas` being false at `:87` — which needs a caller passing an `ImageCanvas`. ij1's four
are `ij.plugin.Converter`'s (`Converter.java:62,65,68,71`), named absent in
`ij1/converter.py` since #353, and neither of this class's two call sites is one of them. So
a price taken off a refusal's *statement count* overstated this row by two, which is #571's
reading of `drawstring-rows.md` arriving from the other direction: that column priced a row
off where it stops, and this one off how wide the thing it stops in is.

`ij1/channel_splitter.py`'s rule is what separated the two rows, and it is quoted here
because it was written one submenu over for exactly this shape: *"What made #388's row refuse
was that its cell **measured the source's window going away**; this row's cell measures an
error message, so the divergence is not one this row's oracle can see."*

* **`Stack to Hyperstack...` was refused for 263 tickets.** Its cell moves exactly one term —
  `undo=1>0` (`command-effects.tsv:209`, on both specimens) — and **nothing else in the
  method touches the undo slot**. `Undo.reset()` has two call sites on the way through that
  constructor (`UNDO_RESET_SITES`): `WindowManager.removeWindow` at `:431`, reached by
  `previousWindow.close()`, and `WindowManager.setCurrentWindow` at `:48`, reached by
  `ImageWindow.java:131` and again by `:104`'s `addWindow`. So the row's whole recorded
  effect *is* the window swap, and a transcription that stopped in front of it would have
  matched **none** of the cell's one moved key while looking finished.
* **`Hyperstack to Stack` ran from the start.** Its cell is `-` on both specimens (`:210`,
  1 ms and 0 ms) — it measures nothing at all, because `:297-298` turns a plain stack away
  before any of this. That guard is transcribed and it is the measured click. The arm that
  reaches the replacement is `:311`, and it is built with the other one.

SO THE SUBMENU COST NO NEW MECHANISM NAME, THEN COST ONE, THEN GAVE IT BACK
============================================================================
`ij.gui.ImageWindow.close` was already in `command_survey.MECHANISM_NAMES` with three rows
behind it; #317 made it four and added nothing to the vocabulary, and the interesting case was
said to be the one where a whole submenu's refusal turns out to be a queue that already
exists. [#501](https://github.com/aseeber/PyFiji/issues/501) built that queue's method and
this row was one of the two it did not free, so the vocabulary grew after all — one ticket
late, and for the reason the queue's own rule exists
([#148](https://github.com/aseeber/PyFiji/issues/148)): a row filed under a name that is not
quite its own is invisible until the name lands. #580 took the name straight out again, with
one label and one ticket behind it — the **shortest-lived entry** `MECHANISM_NAMES` has had,
and the only one whose whole life was the gap between a sibling mechanism landing and the
row it did not free being noticed.

THE MACRO-FORK TABLE'S ARM IS ONE NO COMMITTED SPECIMEN CAN REACH
=================================================================
`docs/wayfinder/macro-fork.tsv:209` files `Stack to Hyperstack...` as `checkbox`, site
`arg:checkbox@HyperStackConverter.convertStackToHS:183`, verdict *one arm of two*. That site is
`gd.addCheckbox("Convert RGB to 3 Channel Hyperstack", splitRGB)` and it lives inside
`if (rgb)` at `:181` — so the widget **exists only for a 24-bit image**. Both committed
specimens are 8-bit and 16-bit (`command-effects.tsv:209`), so neither run added the checkbox
at all and neither arm of that fork was taken. The `arg:` prefix already says the site is
argument-dependent; what the cell adds is that on these two arguments there is no fork. Row
`:210` reads `no fork site` and is the same answer arrived at statically.

NOT TRANSCRIBED, each named where it is
=======================================
* ~~**`convertStackToHS` (`:164-246`) whole**~~ and ~~**`shuffle` (`:251-294`)**~~ — both
  **built by #580**, in `convert_stack_to_hs` and `shuffle`.
* ~~**`toHyperStack` (`:33-97`), the four-overload public static**~~ — **built in
  `to_hyper_stack`** (with `HyperStackConverter.to_hyper_stack` as a staticmethod
  alias), and `projector.do_hyperstack_projections` now calls it directly.
* ~~**`shuffleVirtual`/`reorderVirtualStack` (`:107-160`)**~~ — **built by
  [#581](https://github.com/aseeber/PyFiji/issues/581)**, which built
  `ij1/virtual_stack.py` and with it `VirtualStack.setIndexes`, the one thing this pair
  wanted. The arm was refused here for four tickets on the grounds that `:207`'s second
  conjunct could never be true, and that was a fact about the *tree* rather than about the
  code: the moment anything constructed a lazy plane source the condition went live, and
  the refusal would have become a raise on a reachable click. So it is built on the same
  commit, and `shuffle_virtual` is six lines because ij1's `indexes2` is never written —
  `indexes1[dst] = indexes2[src]` is `shuffle`'s own source vector, spelt twice in ij1 and
  once here.
* **`newHyperStack` (`:320-322`)**, `IJ.runMacroFile("ij.jar:HyperStackMaker", "")` — the
  `"new"` argument, which **is not a menu row**: `IJ_Props.txt` sends both hyperstack-maker
  rows straight to `ij.plugin.HyperStackMaker` (`:26`, `:185`, and `ij1/hyper_stack_maker.py`
  is that class). So the argument is reachable from a script and from nothing a user can click.
"""

from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (composite_converter, composite_image, duplicator, image_plus,
                        image_stack, lut, macro)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, java_int_cast
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

#: `:15`'s six ordering constants and `:17`'s labels, in ij1's order.
CZT, CTZ, ZCT, ZTC, TCZ, TZC = 0, 1, 2, 3, 4, 5
ORDERS = ("xyczt(default)", "xyctz", "xyzct", "xyztc", "xytcz", "xytzc")

#: `:16`'s `static final int C=0, Z=1, T=2` — **axis slots, not orderings**, and the two
#: sets of constants are easy to confuse because `CZT` and `C` sit on consecutive lines of
#: ij1 and both are 0. These three are indices into `shuffle`'s `index[3]` array; the six
#: above are values of the `ordering` static. `shuffle` reads both in one expression.
C, Z, T = 0, 1, 2

#: What ij1 calls `Undo` for, reached twice through one statement — see
#: `ImageWindow.replace_previous_window`. Kept as a module constant so the module docstring's
#: claim and `tests/test_hyperstack_rows.py` cannot drift: `WindowManager.java:48` and
#: `:431` are the two `Undo.reset()` sites a click on this row reaches, and nothing above
#: `:229` touches the slot.
UNDO_RESET_SITES = (("WindowManager.java", 48), ("WindowManager.java", 431))

#: ~~`WINDOW_REPLACEMENT_ABSENT`~~ — the sentence both rows stopped at between
#: [#317](https://github.com/aseeber/PyFiji/issues/317) and
#: [#580](https://github.com/aseeber/PyFiji/issues/580), and the only label in the tree that
#: ever named `ij.gui.ImageWindow's replacing constructor`. It is **gone** rather than
#: struck through in place, because a refusal constant is read by `executer` and by three
#: sweeps and a kept-but-unused one would stay in `claim_audit`'s residue; what survives it
#: is `ui/image_window.ImageWindow.replace_previous_window`, which is `:107-131`, and
#: `UNDO_RESET_SITES` above, which is the half of that sentence that was a measurement.


def is_composite(imp) -> bool:
    """`ImagePlus.isComposite`, ImagePlus.java:3107-3109 — **four conjuncts, not one field**.

        return compositeImage && nChannels>=1 && imageType!=COLOR_RGB
               && (this instanceof CompositeImage);

    ADR 0007 has no `CompositeImage` subclass, so the fourth conjunct and the first are one
    field here — `imp.composite`, which `composite_image.wrap` is the only writer of. The
    third is spelled out because it is **not** implied by the first: `imp.composite` is set on
    an image whose type is `COLOR_RGB` by nothing in this tree today, and the day something
    does, `convert_hs_to_stack`'s guard below is one of the places that would answer
    differently from ij1. `nChannels>=1` is true of every `ImagePlus` there is.

    A module function rather than a method on `ImagePlus`, because this is the first caller
    that needs the whole predicate: every other reader in the tree tests the bare field, and
    moving them is not this row's work.
    """
    return bool(imp.composite) and imp.image_type != COLOR_RGB


def to_stack(imp) -> None:
    """toStack, HyperStackConverter.java:99-105 — **the public static, and it is not the row**.

        public static void toStack(ImagePlus imp) {
            if (imp.isHyperStack()||imp.isComposite()) {
                imp.setDimensions(1,imp.getStackSize(),1);
                imp.draw();
            }
        }

    **This is what a recorded `Hyperstack to Stack` replays, and it does something the click
    does not.** `convertHSToStack` at `:236-237` writes `HyperStackConverter.toStack(imp);`
    into the Recorder when script mode is on, and that call flattens the dimensions to
    `1, n, 1` — a statement the clicked row never executes. The click's non-composite arm sets
    `openAsHyperStack` false and rebuilds the window, leaving c/z/t where they were; this
    collapses them and repaints. Two doors onto one command that do not agree, which is the
    shape `ij1/commands.py` records for `File ▸ New ▸ Image...`'s Alt arm, here with the
    *recorder* rather than a modifier key selecting the other door.

    So it is transcribed even though nothing in PyFiji calls it: the audience is a script, and
    a script that found the method missing would be told the class is absent when it is here.
    `imp.draw()` is `ImagePlus.java:702-706`'s repaint, which ADR 0005's one-window-per-image
    seam makes `repaint_window`.
    """
    if imp.is_hyperstack() or is_composite(imp):             # :101
        imp.set_dimensions(1, imp.stack_size(), 1)            # :102
        imp.repaint_window()                                  # :103, `imp.draw()`


def to_hyper_stack(imp, c: int, z: int, t: int,
                   order: str | None = "xyczt",
                   mode: str | None = "composite"):
    """toHyperStack, HyperStackConverter.java:33-97 — static overloads merged.

    Converts the specified stack into a hyperstack with ``c`` channels, ``z`` slices, and
    ``t`` frames. Defaults ``order="xyczt"`` and ``mode="composite"`` match the 4- and
    5-argument overloads at ``:33-42``.
    """
    n = imp.stack_size()                                      # :57
    if n == 1:                                                # :58
        raise ValueError("Stack required")                    # :59
    if (imp.bit_depth() == 24                                 # :60
            and mode is not None and mode.lower() == "composite"):
        mode = "color"                                        # :61
    if c * z * t != n:                                        # :62
        raise ValueError("C*Z*T not equal stack size")        # :63
    imp.set_dimensions(c, z, t)                               # :64
    if order is None or order == "default" or order == "xyczt":   # :65
        order = ORDERS[0]                                     # :66
    int_order = CZT                                           # :67
    for i, label in enumerate(ORDERS):                        # :68-73
        if order == label:
            int_order = i
            break
    converter = HyperStackConverter()
    if int_order != CZT and imp.planes.is_virtual():          # :74
        converter.reorder_virtual_stack(imp, int_order)       # :75
    else:                                                     # :76
        converter.shuffle(imp, int_order)                     # :77
    imp2 = imp                                                # :78
    int_mode = composite_image.COMPOSITE                      # :79
    if mode is not None:                                      # :80
        low = mode.lower()
        if low == "color":                                    # :81
            int_mode = composite_image.COLOR                  # :82
        elif low == "grayscale":                              # :83
            int_mode = composite_image.GRAYSCALE              # :84
    if c > 1:                                                 # :86
        luts = imp.get_luts()                                 # :87
        if luts is not None and len(luts) < c:                # :88
            luts = None                                       # :89
        imp2 = composite_image.new_composite(imp, int_mode)   # :90
        if luts is not None:                                  # :91
            composite_image.set_luts(imp2, luts)              # :92
    imp2.open_as_hyperstack = True                            # :94
    imp2.set_overlay(imp.overlay)                             # :95
    return imp2                                               # :96


class HyperStackConverter:
    """HyperStackConverter, HyperStackConverter.java:14-324. A `PlugIn`: `run(arg)` and
    methods including `to_hyper_stack` (`:33-97`), `convert_stack_to_hs`, and
    `convert_hs_to_stack`.

    ij1's class comment names **three** commands — *"Stack to HyperStack", "RGB to HyperStack"
    and "HyperStack to Stack"* — and the middle one has no props entry in 1.54p:
    `grep -n HyperStackConverter IJ_Props.txt` answers `:186` and `:187` and nothing else, and
    `docs/wayfinder/command-inventory.tsv:391-392` are the two rows the install actually draws.
    The comment is one release behind its own table; `ij.plugin.CompositeConverter` is what
    `Image ▸ Color ▸ Make Composite` reaches now.
    """

    to_hyper_stack = staticmethod(to_hyper_stack)

    #: `:18`, `static int ordering = CZT` — **a static the dialog writes on every click**
    #: (`:187`), and `docs/wayfinder/static-writers.tsv:24` has no row for it while it does
    #: have one for `splitRGB`, which `:193` writes only for a 24-bit image. Both readers
    #: are inside `convertStackToHS` and both reader sets are therefore closed under any row
    #: set, so the omitted one is harmless and the recorded one is the conditional write —
    #: which is the shape [#577](https://github.com/aseeber/PyFiji/issues/577) found going
    #: the other way. `tests/test_hyperstack_rows.py` asserts both halves.
    ordering = CZT                                            # :18

    #: `:19`, `static boolean splitRGB = true`. Ticked by default, and neither committed
    #: specimen can draw the checkbox that reads it (`macro-fork.tsv:209`).
    split_rgb = True                                          # :19

    def run(self, arg):
        """run(String), HyperStackConverter.java:21-29 — **three arguments, two of them rows**.

            if (arg.equals("new"))
                {newHyperStack(); return;}
            ImagePlus imp = IJ.getImage();
            if (arg.equals("stacktohs"))
                convertStackToHS(imp);
            else if (arg.equals("hstostack"))
                convertHSToStack(imp);

        **`"new"` is tested before the image is fetched** and that ordering is observable: a
        `run("new")` with no image open opens the hyperstack dialog, where either row's
        argument on the same empty desktop stops at `IJ.getImage()`'s *"There are no images
        open"*. Neither is reachable from a click — `"new"` has no props entry at all — so the
        only reader of the order is a script.

        **Neither row's argument falls through.** `arg` that is none of the three reaches the
        `else if` and does nothing, silently, after having already fetched the image. That is
        ij1's own shape and it is transcribed rather than turned into an error.
        """
        if arg == "new":                                      # :22
            self.new_hyper_stack()                            # :23
            return                                            # :23
        imp = IJ.get_image()                                  # :24
        if imp is None:                                       # `get_image`'s divergence
            return
        if arg == "stacktohs":                                # :25
            self.convert_stack_to_hs(imp)                     # :26
        elif arg == "hstostack":                              # :27
            self.convert_hs_to_stack(imp)                     # :28

    def convert_stack_to_hs(self, imp):
        """convertStackToHS, HyperStackConverter.java:164-246 — the row, and **the window
        swap is the whole of what its cell measured**.

        Eighty-three lines of which the last ten are the mechanism, and
        [#317](https://github.com/aseeber/PyFiji/issues/317) read the pair exactly right
        three tickets before anything could be done about it: `command-effects.tsv:209` moves
        `undo=1>0` and not one other key, on both specimens, and nothing above `:229` touches
        the undo slot. `UNDO_RESET_SITES` is the two call sites that do — both inside
        `ImageWindow.java:107-131`, which `ui/image_window.ImageWindow
        .replace_previous_window` now is. So a version built to `:228` would have matched
        **zero** of the cell's one moved key while classifying as a running row, and this row
        runs because the last statement arrived rather than because the first eighty did.

        FOUR GUARDS, AND THREE OF THEM ARE `IJ.error` RATHER THAN A RETURN
        ------------------------------------------------------------------
        `:169-172` (a one-slice stack), `:198-201` (RGB with more than one channel) and
        `:202-205` (`c*z*t` disagreeing with the stack size) all log and return. The third is
        the one a user meets, because the dialog offers three free integers and nothing stops
        a typed triple that does not multiply out. It sits **above** `setDimensions`, which is
        what keeps ADR 0007's product invariant safe here: `image_plus.set_dimensions` raises
        on a product that disagrees where ij1's `verifyDimensions` silently repairs it, and
        this guard is the reason that raise is unreachable from a click.

        THE `getLuts` BRANCH IS DEAD FOR EVERY PLAIN STACK, AND THAT IS NOT OBVIOUS
        ---------------------------------------------------------------------------
        `:213-217` reads the source's LUTs and puts them back on the composite — but `:214`
        discards the array whenever it is shorter than `nChannels`, and `ImagePlus.getLuts`
        answers with **exactly one** LUT for a non-composite image (`:410-420`) while `:212`
        requires `nChannels>1`. So the palettes survive only when the source was *already* a
        composite, whose override pads to `nChannels` and can never be short
        (`CompositeImage.java:575-587`); a plain stack cut into channels gets `setup_luts`'
        fresh ones. `ImagePlus.get_luts` carries the whole reading and is built here because
        this is its only caller in ij1 outside `toHyperStack`, which has no door.

        WHAT IS NOT TRANSCRIBED, EACH NAMED WHERE IT IS
        -----------------------------------------------
        * **The Image5D branch at `:218-223`** is dead here by construction.
          `imp.getClass().getName().indexOf("Image5D")!=-1` asks whether a third-party plugin
          subclassed `ImagePlus`; ADR 0007 has one `ImagePlus` class and no subclasses at all,
          so the test is `False` for every image this tree can make. Named rather than
          transcribed, because transcribing it would mean writing a branch nothing can enter.
        * **`:236-245`, the `Recorder` branch**, for `convert_hs_to_stack`'s reason:
          `IJ.recording()` is false here, and what it would write is `toHyperStack`, which
          this module names as absent for want of a reader.
        * **A window `:206` itself can build, one layer down.** `ImagePlus.setDimensions`
          (`:1275-1289`) ends in `new StackWindow(this)` whenever `updateWin` holds, and
          `updateWin` is `isDisplayedHyperStack() && the triple changed`
          (`isDisplayedHyperStack` is `win!=null && win instanceof StackWindow &&
          ((StackWindow)win).isHyperStack()`, `:1311-1313`). On **both committed specimens
          it is false**, because each is a plain z-stack whose `openAsHyperStack` is unset,
          so `:206` assigns three fields and `:229` builds the only window the row makes.
          It is **not** unreachable in general: running this row on an image that is already
          a displayed hyperstack and changing the triple makes ij1 build *two* windows, one
          inside `setDimensions` and one at `:229`, where this port builds one.
          `image_plus.set_dimensions` carries none of that block, which is older than this
          row; the condition is named here because this is the first row to call it on an
          image that has a window. `newSingleImage`, the other disjunct, needs a `1,1,1`
          triple and `:169`'s guard has already turned a one-plane stack away.

        ~~*"`new CompositeConverter().run(...)` at `:195` is #357's class — `ij1/
        composite_converter.py` holds `make_composite` and no `PlugIn`"*~~ — it holds both,
        and has since that ticket; this docstring went on saying otherwise from #357 to #580
        because the sentence was shielded by the row's own `MECHANISM_GAPS` entry, which is
        #571's rule and #578's one level up. The arm is reachable only from a 24-bit image
        with the `Convert RGB to 3 Channel Hyperstack` box ticked — the fork
        `macro-fork.tsv:209` files, which neither committed specimen can even draw — and that
        class's own `NEXT_LOCATION_ABSENT` raise is one statement into it for an image that
        is on screen. So this row's RGB arm refuses by `ij.gui.ImageWindow.nextLocation` and
        by nothing of its own.
        """
        n_channels = imp.n_channels                            # :165
        n_slices = imp.n_slices                                # :166
        n_frames = imp.n_frames                                # :167
        stack_size = imp.image_stack_size()                    # :168
        if stack_size == 1:                                    # :169
            IJ.error("Stack to HyperStack", "Stack required")  # :170
            return                                             # :171
        rgb = imp.bit_depth() == 24                            # :173
        modes = ["Composite", "Color", "Grayscale"]            # :174
        gd = GenericDialog("Convert to HyperStack")            # :175
        gd.add_choice("Order:", ORDERS, ORDERS[HyperStackConverter.ordering])   # :176
        gd.add_numeric_field("Channels (c):", n_channels, 0)   # :177
        gd.add_numeric_field("Slices (z):", n_slices, 0)       # :178
        gd.add_numeric_field("Frames (t):", n_frames, 0)       # :179
        gd.add_choice("Display Mode:", modes, modes[1])        # :180
        if rgb:                                                # :181
            gd.set_insets(15, 0, 0)                            # :182
            gd.add_checkbox("Convert RGB to 3 Channel Hyperstack",
                            HyperStackConverter.split_rgb)     # :183
        gd.show_dialog()                                       # :185
        if gd.was_canceled:                                    # :186
            return
        HyperStackConverter.ordering = gd.get_next_choice_index()     # :187
        n_channels = java_int_cast(gd.get_next_number())       # :188
        n_slices = java_int_cast(gd.get_next_number())         # :189
        n_frames = java_int_cast(gd.get_next_number())         # :190
        mode = gd.get_next_choice_index()                      # :191
        if rgb:                                                # :192
            HyperStackConverter.split_rgb = gd.get_next_boolean()     # :193
        if rgb and HyperStackConverter.split_rgb:              # :194
            composite_converter.CompositeConverter().run(      # :195
                "composite" if mode == 0 else "color")
            return                                             # :196
        if rgb and n_channels > 1:                             # :198
            IJ.error("HyperStack Converter",                   # :199
                     "RGB stacks are limited to one channel")
            return                                             # :200
        if n_channels * n_slices * n_frames != stack_size:     # :202
            IJ.error("HyperStack Converter",                   # :203
                     "channels x slices x frames <> stack size")
            return                                             # :204
        imp.set_dimensions(n_channels, n_slices, n_frames)     # :206
        # `:207`'s second conjunct is `imp.getStack().isVirtual()`, and asking it that way
        # here would answer `False` for a lazily-read stack: `image_stack.stack_of` builds
        # a resident `Stack` view and `Stack.is_virtual` is ij1's **base class** `false`,
        # because ADR 0007 puts the virtual seam on the *plane source* instead. So the
        # condition is `imp.planes.is_virtual()` — `PlaneSource.is_virtual`, which
        # [#581](https://github.com/aseeber/PyFiji/issues/581) added when a second lazy
        # source arrived and the `isinstance(..., FilePlanes)` that used to stand here went
        # silently false for it. Sending a virtual stack down `shuffle` would materialise
        # every plane it was built not to read, and `:275`'s `imp.planes.array` would raise.
        if HyperStackConverter.ordering != CZT and imp.planes.is_virtual():
            self.reorder_virtual_stack(imp, HyperStackConverter.ordering)   # :208
        else:
            self.shuffle(imp, HyperStackConverter.ordering)    # :210
        imp2 = imp                                             # :211
        if n_channels > 1 and imp.bit_depth() != 24:           # :212
            luts = imp.get_luts()                              # :213
            if luts is not None and len(luts) < n_channels:    # :214
                luts = None
            imp2 = composite_image.new_composite(imp, mode + 1)      # :215
            if luts is not None:                               # :216
                composite_image.set_luts(imp2, luts)           # :217
        imp2.open_as_hyperstack = True                         # :224
        if imp.get_window() is not None or imp is not imp2:    # :225
            if macro.is_batch_mode():                          # :226
                imp2.show()                                    # :227
            else:
                # `:229`, `new StackWindow(imp2)` — **not** `show()`, which returns at
                # `ImagePlus.java:493` for the image this row is usually run on. The two
                # spellings are four statements apart in ij1 and are different doors; see
                # `image_plus.new_window`.
                image_plus.new_window(imp2)                    # :229
        if imp is not imp2:                                    # :231
            imp2.set_overlay(imp.overlay)                      # :232
            imp.hide()                                         # :233
            if imp2.get_window() is not None:
                # `:234` is `setCurrentWindow(imp2.getWindow())`, whose first statement
                # returns for a null window (`WindowManager.java:31-32`) — so in batch mode,
                # where `:227` showed nothing, it is a no-op rather than a clear.
                # `ij1/composite_converter.py:298` is the same reading one class over.
                #
                # **`WindowManager.set_current_window` exists since
                # [#613](https://github.com/aseeber/PyFiji/issues/613) and this site still
                # calls `set_current_image`** — a declared debt rather than an oversight,
                # and the two differ in ways this row's cells would see. The real method
                # does not append to the image list where this one does, and it adds
                # `saveRoi` on the outgoing image, `Menus.updateMenus` and the activation
                # list. `composite_converter:38` switched on the same commit because its
                # argument is provably null on every reachable path, so the real call is
                # provably inert there; here `imp2` has a window by the guard above, so the
                # switch is a behaviour change and belongs to whoever re-drives this row.
                WindowManager.set_current_image(imp2)          # :234

    def shuffle(self, imp, order):
        """shuffle, HyperStackConverter.java:251-294 — **a permutation of the stack, in
        place**, and the half ADR 0007 pays for.

        ij1 walks the destination in c-fastest order and reads the source through a triple
        of axis slots (`:286-287`)::

            dstIndex = index[0] + index[1]*nChannels + index[2]*nChannels*nSlices;
            srcIndex = index[first] + index[middle]*nFirst + index[last]*nFirst*nMiddle;

        `index[0..2]` are **c, z and t of the destination**; `first`/`middle`/`last` say
        which of the three the *source* varied fastest. So `ZCT` means the file ran z fastest
        and the source index is `z + c*nSlices + t*nSlices*nChannels`.

        **The destination expression is ADR 0007's flat index and nothing else.**
        `ImagePlus.stack_index` is the same arithmetic (`ImagePlus.java:1916-1924`), and ADR
        0007 chose the canonical `(nT, nZ, nC, H, W)` order precisely so that it is a C-order
        ravel — so only the *source* needs computing, and a port that wrote both loops out
        would be transcribing the half that ADR made free.

        **Permuted inside the array the image already holds**, not into a fresh one:
        `:288-289`'s `images1[dstIndex] = images2[srcIndex]` writes into the live `Object[]`
        where `images2` is `System.arraycopy`'s snapshot, so an `ImagePlus` sharing the stack
        sees the new order. `composite_image.new_composite` makes exactly such a share four
        statements later.

        **`:274`'s `if (order!=CZT)` guards the whole body**, so the default ordering is five
        assignments, a switch and a predicate — the arm this row's committed cell takes on
        both specimens (`order=xyczt(default)`, `recorded-macros.tsv:76-77`). ij1 computes
        the slots and then declines to use them; transcribed as written rather than hoisted,
        because the switch has no side effect and moving the guard above it would be a tidier
        method that no longer says what ij1 does.

        `:279-281`'s label array is permuted with the pixels. `ImageStack.getSliceLabels`
        returns `null` for an **empty** stack (`ImageStack.java:250-255`) and ij1 would throw
        on `labels1.length`; ADR 0007 keeps the canonical labels on the `ImagePlus` and
        `slice_labels` is `None` for a stack nobody has labelled — a far commoner state, and
        not an empty stack at all — so the permutation is guarded here where ij1's absence of
        a guard would be a crash.
        """
        n_channels, n_slices = imp.n_channels, imp.n_slices        # :252-253
        n_frames = imp.n_frames                                    # :254
        first, middle, last = C, Z, T                              # :255
        n_first, n_middle = n_channels, n_slices                   # :256
        if order == CTZ:                                           # :258-260
            first, middle, last = C, T, Z
            n_first, n_middle = n_channels, n_frames
        elif order == ZCT:                                         # :261-263
            first, middle, last = Z, C, T
            n_first, n_middle = n_slices, n_channels
        elif order == ZTC:                                         # :264-266
            first, middle, last = Z, T, C
            n_first, n_middle = n_slices, n_frames
        elif order == TCZ:                                         # :267-269
            first, middle, last = T, C, Z
            n_first, n_middle = n_frames, n_channels
        elif order == TZC:                                         # :270-272
            first, middle, last = T, Z, C
            n_first, n_middle = n_frames, n_slices
        if order == CZT:                                           # :274
            return
        # `:283-285`'s three nested loops as the destination's own ravel: `index` holds
        # (c, z, t) per destination plane in c-fastest order, which is `dstIndex` at `:286`.
        # `np.indices` counts t slowest, so the rows are reversed into ij1's `index[0..2]`.
        index = np.indices((n_frames, n_slices, n_channels)).reshape(3, -1)[::-1]
        src = (index[first] + index[middle] * n_first              # :287
               + index[last] * n_first * n_middle)
        arr = imp.planes.array                                     # :275-276
        n_t, n_z, n_c, h, w = arr.shape
        arr[...] = arr.reshape(n_t * n_z * n_c, h, w)[src].reshape(arr.shape)   # :288
        if imp.slice_labels is not None:                           # :279-281, :289
            labels = list(imp.slice_labels)
            imp.slice_labels = [labels[i] for i in src]

    def reorder_virtual_stack(self, imp, order):
        """reorderVirtualStack + shuffleVirtual, HyperStackConverter.java:107-160.

            if (!(imp.getStack() instanceof VirtualStack)) return;      // :108-109
            int[] indexes = shuffleVirtual(imp, order);                 // :110
            VirtualStack vstack = (VirtualStack)imp.getStack();         // :111
            vstack.setIndexes(indexes);                                 // :112

        **`shuffleVirtual` is `shuffle`'s source vector and nothing else.** Its two index
        arrays are both initialised to the identity (`:143-148`) and `indexes2` is never
        written, so `indexes1[dstIndex] = indexes2[srcIndex]` is `indexes1[dst] = src` —
        the same `src` the method above derives from the same switch. ij1 spells the switch
        twice; here it is spelt once, and `shuffle`'s docstring is where the derivation is
        argued. Nothing else about the two arms is shared: one permutes **pixels** and this
        one permutes a **lookup table** the stack reads on every `getProcessor`.

        `:108`'s guard is `imp.planes.is_virtual()` here rather than an `instanceof`,
        because ADR 0007 puts the seam on the plane source — and it is not redundant with
        `:207`'s second conjunct even though both are the same question: ij1 asks twice and
        a caller may reach this method directly.

        Declared and not paid by [#580](https://github.com/aseeber/PyFiji/issues/580),
        which could not reach it because nothing in this tree built a virtual stack. #581
        built one, so the arm went live on the commit that would otherwise have sent a
        `virtual_stack.VirtualStack` down `shuffle` and into an `AttributeError` on
        `planes.array`.
        """
        if not imp.planes.is_virtual():                            # :108
            return                                                 # :109
        indexes = self.shuffle_virtual(imp, order)                 # :110
        imp.planes.set_indexes(indexes)                            # :111-112

    def shuffle_virtual(self, imp, order):
        """shuffleVirtual, HyperStackConverter.java:119-160 — the source vector, as a list.

        `shuffle`'s `src` is the same array; see that method for the switch and for why the
        *destination* index needs no computing. ij1 returns `int[]` and
        `VirtualStack.translate` indexes it one-based, so the zero-based values go across
        unchanged.

        **`order==CZT` is not guarded here** where `shuffle:274` guards it, because this
        method's one caller has already tested it at `:207`. ij1 has the same asymmetry and
        it is why the identity table is a legal answer rather than a bug.
        """
        n_channels, n_slices = imp.n_channels, imp.n_slices        # :121-122
        n_frames = imp.n_frames                                    # :123
        first, middle, last = C, Z, T                              # :124
        n_first, n_middle = n_channels, n_slices                   # :125
        if order == CTZ:                                           # :127-129
            first, middle, last = C, T, Z
            n_first, n_middle = n_channels, n_frames
        elif order == ZCT:                                         # :130-132
            first, middle, last = Z, C, T
            n_first, n_middle = n_slices, n_channels
        elif order == ZTC:                                         # :133-135
            first, middle, last = Z, T, C
            n_first, n_middle = n_slices, n_frames
        elif order == TCZ:                                         # :136-138
            first, middle, last = T, C, Z
            n_first, n_middle = n_frames, n_channels
        elif order == TZC:                                         # :139-141
            first, middle, last = T, Z, C
            n_first, n_middle = n_frames, n_slices
        index = np.indices((n_frames, n_slices, n_channels)).reshape(3, -1)[::-1]
        src = (index[first] + index[middle] * n_first              # :154
               + index[last] * n_first * n_middle)
        return [int(i) for i in src]                               # :159

    def convert_hs_to_stack(self, imp):
        """convertHSToStack, HyperStackConverter.java:296-318 — **the guard is the measured
        click**.

            void convertHSToStack(ImagePlus imp) {
                if (!(imp.isHyperStack()||imp.isComposite()))
                    return;
                ImagePlus imp2 = imp;
                if (imp.isComposite()) {
                    ImageStack stack = imp.getStack();
                    imp2 = imp.createImagePlus();
                    imp2.setStack(imp.getTitle(), stack);
                    int[] dim = imp.getDimensions();
                    imp2.setDimensions(dim[2], dim[3], dim[4]);
                    ImageProcessor ip2 = imp2.getProcessor();
                    ip2.setColorModel(ip2.getDefaultColorModel());
                }
                imp2.setOpenAsHyperStack(false);
                if (imp.getWindow()!=null || imp!=imp2)
                    new StackWindow(imp2);
                if (imp!=imp2) {
                    imp2.setOverlay(imp.getOverlay());
                    imp.hide();
                }
                ...
            }

        **`:297-298` is the whole of what the reference measured.**
        `command-effects.tsv:210` is `-` on specimen a and `-` on b — no key moved, 1 ms and
        0 ms — because both are plain 17- and 16-slice stacks: `getNDimensions()` is 3 and
        `isComposite()` is false, so the row returns having read two predicates. That is the
        one row of this submenu whose committed cell is a *proof of silence* rather than a
        list of changes, and it is reproduced exactly.

        **The composite arm is built, and `new StackWindow(imp2)` there is a plain show.**
        When `isComposite()` holds, `imp2` is a fresh `ImagePlus` that has never had a window,
        so ij1's constructor takes its `previousWindow==null` branch (`ImageWindow.java:132`)
        and does what `ImagePlus.show` does — `ImagePlus.java:509-515` picks `StackWindow` for
        any image whose stack is longer than one, and a `CompositeImage` always is. So `show()`
        is the transcription and not an approximation of one.

        ~~**The arm that refuses is the other one**~~ — **it runs as of
        [#580](https://github.com/aseeber/PyFiji/issues/580)**, and the entry is kept because
        it is the clearest statement of why this method had a raise in it while its own row
        ran: a non-composite hyperstack that is on screen reaches `:311` with `imp2 is imp`,
        and the constructor there *replaces* a live window exactly as `:229` does one method
        down. One statement, two call sites, and the row whose cell could see it was the
        other one.

        **`setDimensions(dim[2], dim[3], dim[4])` writes back what it read** (`:304-305`) and
        is transcribed anyway: ij1 copies the source's c/z/t onto a `createImagePlus` result
        that already carries them, so the pair is a fixed point in ij1 and would be a fixed
        point here too — except that `duplicator.create_image_plus` derives its dimensions from
        the *stack* it is handed, which for a composite is one flat run of planes. The call is
        what makes the copy a 3x10x1 again instead of a 1x30x1.

        **The colour model reverts to grey** (`:306-307`). `getDefaultColorModel()` builds a
        256-entry ramp with `r[i]=g[i]=b[i]=i` (`ImageProcessor.java:2668-2681`), which is
        `lut.grayscale()` to the byte; ADR 0007 keeps the model on the image, so ij1's two
        statements through a processor are one assignment here. Without it the de-composited
        image would still be showing its first channel's colour.

        **`imp.hide()` and not `close()`** (`:314`), which is the pair `ImagePlus.hide`'s own
        docstring is about: the overlay is read, the window goes, the overlay is put back. The
        source keeps its overlay and loses `changes`, and `imp2` was handed a copy of that same
        overlay one line earlier.

        NOT transcribed: `:316-317`, `IJ.recording() && Recorder.scriptMode()` — PyFiji has no
        Recorder, `IJ.recording()` is false, and what the branch would have written is
        `to_stack` above, which is here.
        """
        if not (imp.is_hyperstack() or is_composite(imp)):   # :297-298
            return
        imp2 = imp                                            # :299
        if is_composite(imp):                                # :300
            stack = image_stack.stack_of(imp)                 # :301
            # `:302-303` — `createImagePlus()` and the `setStack` its every caller follows it
            # with, which `duplicator.create_image_plus` is the one transcription of.
            imp2 = duplicator.create_image_plus(imp, imp.title, stack)
            dim = imp.dimensions()                            # :304
            imp2.set_dimensions(dim[2], dim[3], dim[4])       # :305
            imp2.color_model = lut.grayscale()                # :306-307
        imp2.open_as_hyperstack = False                       # :309
        if imp.get_window() is not None or imp is not imp2:   # :310
            # `:311` is `new StackWindow(imp2)` and **not** `imp2.show()`, which is the
            # distinction this arm used to be split on: for `imp2 is imp` with a live
            # window, `show()` returns at `ImagePlus.java:493` and the window is never
            # replaced, where the constructor takes `ImageWindow.java:107-131`. One call
            # now serves both, because `image_plus.new_window` is the constructor.
            image_plus.new_window(imp2)                       # :311
        if imp is not imp2:                                   # :312
            imp2.set_overlay(imp.overlay)                     # :313
            imp.hide()                                        # :314

    def new_hyper_stack(self):
        """newHyperStack, HyperStackConverter.java:320-322 — **NOT transcribed, and not a row**.

            void newHyperStack() {
                IJ.runMacroFile("ij.jar:HyperStackMaker", "");
            }

        One statement, and it runs a **macro** out of the jar rather than calling the class of
        the same name: `IJ.runMacroFile` hands the text to `ij.macro.Interpreter`
        (`IJ.java:307-320`), which is the mechanism `ij1/macro.py` says this tree has none of.

        **Nothing can click it.** The `"new"` argument has no `IJ_Props.txt` entry — the two
        rows that make a hyperstack, `File ▸ New ▸ Hyperstack...` and
        `Image ▸ Hyperstacks ▸ New Hyperstack...`, both carry `ij.plugin.HyperStackMaker` with
        an empty argument (`:26`, `:185`) and reach `ij1/hyper_stack_maker.py` directly. So
        this is a third door onto that dialog, open only to a script, and it goes the long way
        round through a macro that ij1 ships beside the class.

        It raises rather than being absent because `run` dispatches to it: an argument that
        reached no callable would drop out of the chain silently and `executer.is_built` would
        be none the wiser — `stack_editor.convert_stack_to_images`' rule.
        """
        raise NotTranscribed(
            "ij.macro.Interpreter, which IJ.runMacroFile(\"ij.jar:HyperStackMaker\", \"\") "
            "needs to read the macro HyperStackConverter.newHyperStack runs at :321. The "
            "dialog that macro opens is ij1/hyper_stack_maker.py's, reached from "
            "File > New > Hyperstack... and Image > Hyperstacks > New Hyperstack... with no "
            "interpreter in the way (IJ_Props.txt:26, :185), so this argument is a third "
            "door onto a built class and not a row")


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: **Both rows, each at the argument its props entry carries** — and `MENU_GAPS` is gone
#: rather than left empty, because `executer._register_module` reads the table's presence
#: and a module with an empty one is a module claiming it still owes something.
#:
#: Between [#317](https://github.com/aseeber/PyFiji/issues/317) and
#: [#580](https://github.com/aseeber/PyFiji/issues/580) `Stack to Hyperstack...` was the only
#: label in the tree naming `ij.gui.ImageWindow's replacing constructor`, so building it
#: retires that entry from `command_survey.MECHANISM_NAMES` outright. Three other labels used
#: to sit beside it under the *close* half of the same class; all three ran at #501, which is
#: when this one's name narrowed from the teardown to the twenty-five statements around it.
MENU_ROWS = {
    "Stack to Hyperstack...": "stacktohs",              # IJ_Props.txt:186 hyperstacks02
    "Hyperstack to Stack": "hstostack",                 # IJ_Props.txt:187 hyperstacks03
}
MENU_COMMAND = HyperStackConverter

#: **Both of them**, which `executer`'s multi-label rule requires a module to say rather than
#: default: a default of *all of `MENU_ROWS`* would read a newly-added label as built until
#: somebody remembered otherwise, and that is the error eleven rows sat behind at #141.
#: This table arrives with the second entry, because until #580 the class registered one
#: label here and one in `MENU_GAPS` and was not a multi-label module at all.
BUILT_LABELS = tuple(MENU_ROWS)
