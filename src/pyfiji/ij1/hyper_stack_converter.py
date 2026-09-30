"""TRANSCRIPTION — ij/plugin/HyperStackConverter.java, two of `Image ▸ Hyperstacks`' rows.

325 lines, **two** menu rows at two arguments, and one of the two runs while the other
refuses — told apart by what each row's committed cell can *see*, not by how much of the
class each needs.

    Image ▸ Hyperstacks ▸ Stack to Hyperstack...   ("stacktohs")   IJ_Props.txt:186
    Image ▸ Hyperstacks ▸ Hyperstack to Stack      ("hstostack")   IJ_Props.txt:187

for [#317](https://github.com/aseeber/PyFiji/issues/317). No Fiji was launched: what decided
both rows is `docs/wayfinder/command-effects.tsv:209-210`, already committed. Findings:
`docs/wayfinder/hyperstack-rows.md`.

BOTH ROWS END AT THE SAME STATEMENT AND ONLY ONE CELL CAN SEE IT
================================================================
`new StackWindow(imp2)` is `:229` and `:311` — one statement per row, and in both it is
reached with `imp2 == imp` for an image that already has a window. That is ij1's *replacing*
constructor: `ImageWindow.java:107-131` builds a second window over the same `ImagePlus`,
`WindowManager.addWindow`s it, and then **closes the first** at `:125`.

~~*"PyFiji has the manager half of that close and not the screen half, which is
`ij.gui.ImageWindow.close`"*~~ — it has both as of
[#501](https://github.com/aseeber/PyFiji/issues/501), and **this row still refuses**, which is
the reading that ticket left here. The close was never the smaller half: `:107-131` is
twenty-five statements of which the close is one, and the other twenty-four are a second
window built over a live image — the canvas inherited (`:111`) or re-fitted (`:109`), the
location taken from the window about to go (`:112-113`), `pack`/`show` before rather than
after registration (`:114-119`), and `changes` saved and restored around the close
(`:122-126`) so that the window it destroys provably cannot prompt. Both of this port's
window classes construct over an image that has **no** window; there is no arm to extend.
So the mechanism is now `ij.gui.ImageWindow's replacing constructor`, named for the
constructor and not for `ij.gui.StackWindow`, whose own two lines `ui/stack_window.py`
already is.

`ij1/channel_splitter.py`'s rule is what separates the two rows, and it is quoted here because
it was written one submenu over for exactly this shape: *"What made #388's row refuse was that
its cell **measured the source's window going away**; this row's cell measures an error
message, so the divergence is not one this row's oracle can see."*

* **`Stack to Hyperstack...` is refused.** Its cell moves exactly one term — `undo=1>0`
  (`command-effects.tsv:209`, on both specimens) — and **nothing else in the method touches
  the undo slot**. `Undo.reset()` has two call sites on the way through that constructor:
  `WindowManager.removeWindow` at `:431`, reached by `previousWindow.close()`, and
  `WindowManager.setCurrentWindow` at `:48`, reached by `ImageWindow.java:131`. So the row's
  whole recorded effect *is* the window swap, and a transcription that stopped in front of it
  would match **none** of the cell's one moved key while looking finished. `MENU_GAPS` carries
  the sentence.
* **`Hyperstack to Stack` runs.** Its cell is `-` on both specimens (`:210`, 1 ms and 0 ms) —
  it measures nothing at all, because `:297-298` turns a plain stack away before any of this.
  That guard is transcribed and it is the measured click. The arm that reaches the replacement
  is named where it is, in `convert_hs_to_stack`.

SO THE SUBMENU COST NO NEW MECHANISM NAME, AND THEN IT COST ONE
===============================================================
`ij.gui.ImageWindow.close` was already in `command_survey.MECHANISM_NAMES` with three rows
behind it; #317 made it four and added nothing to the vocabulary, and the interesting case was
said to be the one where a whole submenu's refusal turns out to be a queue that already
exists. [#501](https://github.com/aseeber/PyFiji/issues/501) built that queue's method and
**this row is one of the two it did not free**, so the vocabulary grows here after all —
one ticket late, and for the reason the queue's own rule exists
([#148](https://github.com/aseeber/PyFiji/issues/148)): a row filed under a name that is not
quite its own is invisible until the name lands.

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
* **`convertStackToHS` (`:164-246`) whole**, in `convert_stack_to_hs` — the refused row.
* **`toHyperStack` (`:33-97`), the four-overload public static.** It ends at the same
  `CompositeImage` wrap the row does and it reads `imp.getLuts()` (`:87`) — an `ImagePlus`
  accessor no file of this tree holds — so it is left out rather than built to a call it has
  no reader for. It has no caller here: nothing in ij1 calls it either, outside the script
  `Recorder.recordCall` writes at `:239-244`.
* **`shuffle` (`:251-294`) and `shuffleVirtual`/`reorderVirtualStack` (`:107-160`)**, which
  only `convertStackToHS` and `toHyperStack` reach. The second pair also needs
  `VirtualStack.setIndexes`, which PyFiji's two virtual stacks do not have.
* **`newHyperStack` (`:320-322`)**, `IJ.runMacroFile("ij.jar:HyperStackMaker", "")` — the
  `"new"` argument, which **is not a menu row**: `IJ_Props.txt` sends both hyperstack-maker
  rows straight to `ij.plugin.HyperStackMaker` (`:26`, `:185`, and `ij1/hyper_stack_maker.py`
  is that class). So the argument is reachable from a script and from nothing a user can click.
"""

from __future__ import annotations

from pyfiji.ij1 import duplicator, image_stack, lut
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB
from pyfiji.ij1.shortfall import NotTranscribed

#: `:15`'s six ordering constants and `:17`'s labels, in ij1's order. Declared even though
#: the two methods that read them are not transcribed, because both refusal sentences below
#: name the ordering and a reader who has to count the labels to learn that `xyczt(default)`
#: is index 0 has been made to do the class's work.
CZT, CTZ, ZCT, ZTC, TCZ, TZC = 0, 1, 2, 3, 4, 5
ORDERS = ("xyczt(default)", "xyctz", "xyzct", "xyztc", "xytcz", "xytzc")

#: What both rows stop at, and what `MENU_GAPS` hands the refused one. **One constant for the
#: class door and the row door**, rather than two sentences that drift apart — the contract
#: `gel_analyzer._refuse` states, kept without a helper so that the `raise` stays at the
#: statement it describes (`tools/port_barrier.py` reads `def`s, not call chains).
WINDOW_REPLACEMENT_ABSENT = (
    "ij.gui.ImageWindow's replacing constructor, ImageWindow.java:107-131 -- the arm a "
    "second window built over an image that already has one takes. "
    "HyperStackConverter.java:229 is new StackWindow(imp2) on exactly such an image, and "
    "the twenty-five statements under it inherit the old canvas (:111) or re-fit a new one "
    "(:109), take the outgoing window's location (:112-113), pack and show before "
    "registering (:114-119), and save and restore imp.changes around previousWindow.close() "
    "(:122-126) so the window being destroyed cannot prompt. Both of this port's window "
    "classes construct over an image with no window, so there is no arm to extend. Undo is "
    "the row's whole measured effect -- Stack to Hyperstack...'s cell moves undo=1>0 and "
    "nothing else (command-effects.tsv:209, both specimens) -- and all three of that "
    "constructor's Undo.reset() call sites are inside it: WindowManager.java:48 twice, "
    "through :104's addWindow and :131's setCurrentWindow, and :431 through the close")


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


class HyperStackConverter:
    """HyperStackConverter, HyperStackConverter.java:14-324. A `PlugIn`: `run(arg)` and five
    methods, of which one is a row that runs and one is a row that refuses.

    ij1's class comment names **three** commands — *"Stack to HyperStack", "RGB to HyperStack"
    and "HyperStack to Stack"* — and the middle one has no props entry in 1.54p:
    `grep -n HyperStackConverter IJ_Props.txt` answers `:186` and `:187` and nothing else, and
    `docs/wayfinder/command-inventory.tsv:391-392` are the two rows the install actually draws.
    The comment is one release behind its own table; `ij.plugin.CompositeConverter` is what
    `Image ▸ Color ▸ Make Composite` reaches now.
    """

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
        """convertStackToHS, HyperStackConverter.java:164-246 — **NOT transcribed**, and the
        mechanism is the window.

        Eighty-three lines, of which PyFiji has all but three::

            GenericDialog gd = new GenericDialog("Convert to HyperStack");   // :175-184
            ...
            if (rgb && splitRGB==true) { new CompositeConverter().run(...); return; }  // :194
            imp.setDimensions(nChannels, nSlices, nFrames);                  // :206
            shuffle(imp, ordering);                                          // :210
            imp2 = new CompositeImage(imp, mode+1);                          // :215
            imp2.setOpenAsHyperStack(true);                                  // :224
            if (imp.getWindow()!=null || imp!=imp2) {
                if (Interpreter.isBatchMode()) imp2.show();
                else new StackWindow(imp2);                                  // :226-230
            }

        The dialog is nine widgets `ij1/generic_dialog.py` already draws, `setDimensions` and
        `shuffle` are array arithmetic, and the `CompositeImage` wrap is
        `composite_image.wrap`. **What stops it is `:229`**, and the reason it stops the whole
        row rather than one arm is the cell: `command-effects.tsv:209` moves `undo=1>0` and
        not one other key, on both specimens, and that single term is produced by the two
        `Undo.reset()` calls inside the replacement — nothing above `:229` touches the slot.
        A version built to `:228` would leave the undo buffer full, match zero of the cell's
        one moved key, and still classify as a running row.

        **Two more absences sit under the refusal and neither is what decides it.**
        `new CompositeConverter().run(...)` at `:195` is
        [#357](https://github.com/aseeber/PyFiji/issues/357)'s class — `ij1/composite_converter.py`
        holds `make_composite` and no `PlugIn` — and it is reachable only from a 24-bit image
        with the `Convert RGB to 3 Channel Hyperstack` box ticked, which is the fork
        `macro-fork.tsv:209` files and which neither committed specimen can even draw.
        `imp.getLuts()` at `:213` has no counterpart either; `composite_image.set_luts` is the
        writer and the reader was never wanted.

        **The Image5D branch at `:218-223` is dead here by construction.**
        `imp.getClass().getName().indexOf("Image5D")!=-1` asks whether a third-party plugin
        subclassed `ImagePlus`; ADR 0007 has one `ImagePlus` class and no subclasses at all, so
        the test is `False` for every image this tree can make. Named rather than transcribed,
        because transcribing it would mean writing a branch nothing can enter.
        """
        raise NotTranscribed(f"PyFiji has no {WINDOW_REPLACEMENT_ABSENT} yet")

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

        **The arm that refuses is the other one**: a non-composite hyperstack that is on
        screen, where `imp2 is imp` and the constructor *replaces* a live window. See
        `WINDOW_REPLACEMENT_ABSENT` — the same sentence `Stack to Hyperstack...` refuses with,
        because it is the same statement one line apart.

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
            if imp2 is imp:
                # `:311` with a live window on the same image — ImageWindow's replacing
                # constructor, `ImageWindow.java:107-131`.
                raise NotTranscribed(f"PyFiji has no {WINDOW_REPLACEMENT_ABSENT} yet")
            imp2.show()                                       # :311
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

#: The row that runs, at the argument its props entry carries.
MENU_ROWS = {
    "Hyperstack to Stack": "hstostack",                 # IJ_Props.txt:187 hyperstacks03
}
MENU_COMMAND = HyperStackConverter

#: The row that refuses, and since [#501](https://github.com/aseeber/PyFiji/issues/501) it is
#: the only label in the tree naming the *replacing constructor*, which is where the
#: twenty-four statements beside `ImageWindow`'s teardown are. Three other labels used to sit
#: beside it under one name; all three run now, out of `ij1/commands.py` and
#: `ij1/stack_editor.py`. No module may declare a label in both tables
#: (`executer._register_module`), which is why this class's two rows are split across them.
MENU_GAPS = {
    "Stack to Hyperstack...": WINDOW_REPLACEMENT_ABSENT,   # IJ_Props.txt:186 hyperstacks02
}
