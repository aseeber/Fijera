"""TRANSCRIPTION — ij/plugin/CanvasResizer.java, `Image ▸ Adjust ▸ Canvas Size...`.

130 lines, one row, and **the measured click resizes nothing.** For
[#316](https://github.com/aseeber/PyFiji/issues/316); findings in
`docs/wayfinder/adjust-rows.md`.

    Image ▸ Adjust ▸ Canvas Size...    ij.plugin.CanvasResizer    IJ_Props.txt:127 adjust07

THE CELL IS TWO KEYS AND NEITHER OF THEM IS A PIXEL
====================================================
`command-effects.tsv:161` records the same two-term `after` on both specimens:

    prefs=(~.resizer.zero=true>false); img.thr=none

`OK`, 9 ms and 12 ms. No `img.w`, no `img.h`, no `img.px`, no `img.labels`, no `img.roi`,
no `img.ovl` — a command whose whole subject is the canvas leaves a 64x64x17 stack at
64x64x17 and a 96x64x16 one at 96x64x16, to the byte. **That is not the row doing nothing;
it is the row doing its work with the numbers the dialog handed it**, and the two terms it
*did* move are the two things that are not the canvas:

* **`~.resizer.zero=true>false` is the macro fork, written to a file.** `zeroFill` is an
  instance field initialised from the preference (`:14`), the team's `IJ_Prefs.txt` carries
  `.resizer.zero=true` (`docs/wayfinder/ij-prefs-fixture.txt:141`), and the dialog's
  checkbox therefore opens **ticked**. `command_effects.js` drives every row through
  `IJ.run` with an options string nothing matches, and `GenericDialog.getNextBoolean` under
  macro options answers *is this label in the string* — which is `false`. So `:48` reads the
  arm the user never selected and `:49` **saves it back**. `docs/wayfinder/macro-fork.tsv:161`
  names the site: `structural:checkbox@CanvasResizer.run:40`, verdict `one arm of two`.
  `ij.plugin.HyperStackMaker` is the standing precedent for a shipped default that the
  measured arm inverts ([#370](https://github.com/aseeber/PyFiji/issues/370)); this row adds
  the half that one had not — the inverted default is **persisted**, so a subsequent *click*
  on this desktop would open with the box clear.
* **`img.thr=none` is `setStack`, not this class.** `:82`'s `imp.setStack(null, stackNew)`
  ends at `setProcessor2`, and a freshly built processor carries no threshold
  (`ImagePlus.java:846,852`) — the line `ij1/image_plus.py`'s `set_stack` transcribes as an
  unconditional `reset_threshold`. `Image ▸ Transform ▸ Bin...` is the row that found it and
  `ij.plugin.StackReverser` is the other row that records it.

**Why the canvas does not move, in the dialog's own numbers.** `:37-39` seed *Width* with
`wOld`, *Height* with `hOld` and *Position* with `sPositions[4]` — `"Center"`. Under macro
options every `getNextNumber`/`getNextChoiceIndex` reads that default back, so `wNew==wOld`,
`hNew==hOld` and `iPos==4`; `:52-55` then give `xC == xR == yC == yB == 0` and `:66-67`
picks `xOff=xC, yOff=yC`. `expandStack` allocates a same-size processor per slice, fills it
with the background, and pastes the old slice at `(0,0)` — so every pixel is overwritten by
the one that was there. The fill is real and it is invisible, which is why `img.px` is
absent from the cell rather than present-and-equal.

**The other three fork sites are the Undo pair and they are on the arm this row did not
take.** `macro-fork.tsv:161` also names `structural:macro-running@CanvasResizer.run:84` and
`:91`. Both sit inside the `else` of `if (fIsStack)`, and both specimens are stacks, so the
recorded cell says nothing about either. `macro_fork` publishes the `macro-running` family
with **no ruling** (43 sites, `unread`), and the reading this module takes is stated at
`run` rather than assumed: `IJ.run` sets `macroRunning` (`IJ.java:325-326`), so the
reference's own arm would have skipped `Undo.setup` even had it reached those lines.

WHAT IS NOT TRANSCRIBED
=======================
* **`:87-88`, the frozen plot.** `win instanceof PlotWindow` then
  `((PlotWindow)win).getPlot().setFrozen(true)`. `ij1/plot_window.py` is that class's
  *preference state* and nothing else — its own docstring says the window is the mechanism
  `Analyze ▸ Plot Profile` waits on — so no `ImagePlus.win` in this tree can be one and the
  branch is dead rather than missing. Written as a guard that cannot fire, with the reading
  named, because a reader meeting a bare `imp.win` here would have to guess.
* **`IJ.showProgress` at `:106`** is called, not absent: `ij.py` has it.

Nothing else. The class has no other method, no static, and no second entry point.
"""
from __future__ import annotations

from pyfiji.ij1 import generic_dialog, image_processor, image_stack, overlay, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.undo import COMPOUND_FILTER, COMPOUND_FILTER_DONE, Undo

#: `:29-33`, the nine anchors in ij1's own order. The index is the whole of what `:57-78`
#: switches on, and `sPositions[4]` — `"Center"` — is the dialog's default, which is the
#: value the measured arm read back.
POSITIONS = ("Top-Left", "Top-Center", "Top-Right",
             "Center-Left", "Center", "Center-Right",
             "Bottom-Left", "Bottom-Center", "Bottom-Right")

#: `:39`'s `sPositions[4]`.
DEFAULT_POSITION = POSITIONS[4]

#: `:35`, and the title is the one thing about this dialog that reads the image: a stack
#: gets *Resize Stack Canvas* and a single plane *Resize Image Canvas*. Two strings rather
#: than one formatted, because ij1 spells both.
STACK_TITLE = "Resize Stack Canvas"
IMAGE_TITLE = "Resize Image Canvas"


class CanvasResizer:
    """CanvasResizer, CanvasResizer.java:13-130 — a `PlugIn`, three methods, one field.

    The field is the interesting one: `boolean zeroFill = Prefs.get("resizer.zero", false)`
    at `:14` is an **instance** initialiser, so a fresh `CanvasResizer` is constructed per
    click (`ij.Executer` → `IJ.runPlugIn`) and an edit to `IJ_Prefs.txt` reaches this row on
    the very next click. `ij.plugin.RoiEnlarger` is the other class in the tree shaped that
    way and `prefs.ENLARGER_DISTANCE`'s note is where the timing is argued; `prefs.CALL_SITE`
    is the name for it.

    `expandStack` and `expandImage` are **public** and read `zeroFill` off the instance, so a
    Fiji plugin holding a `CanvasResizer` gets whatever the file said when it was built. Both
    are transcribed as their own methods for that reason rather than folded into `run`.
    """

    def __init__(self):
        """`:14`, the one field initialiser.

        `prefs.get` and not a module constant: the key is read per construction, which is
        what `prefs.CALL_SITE` means and what separates this class from the statics in
        `ij.plugin.RoiScaler`.
        """
        self.zero_fill = prefs.get(prefs.RESIZER_ZERO)          # :14

    def run(self, arg):
        """CanvasResizer.run, CanvasResizer.java:16-97 — a dialog, nine offsets, two arms.

        `arg` is never read; `IJ_Props.txt:127` is a bare class name, so the live path is
        `run("")`.

        **`okToDeleteRoi` at `:23` is asked before anything is built and its answer is
        discarded on `false`.** It is `true` for every selection but a multi-point one on a
        windowed image (`ImagePlus.java:2218-2233`), which PyFiji refuses by name; both
        specimens carry a rectangle, so the reference passed straight through.

        **The stack test is `getSize() > 1`, not `isStack()`** (`:26`), and it is read off
        `imp.getStack()` rather than off the image — so a one-slice image takes the `else`
        and a 17-slice one takes the `if`. That decides three things at once: the dialog's
        title, whether `Undo` is armed, and whether the pixels go through `expandStack` or
        `expandImage`.
        """
        imp = IJ.get_image()                                     # :20
        if imp is None:                                          # `get_image`'s divergence
            return
        w_old = imp.width                                        # :21
        h_old = imp.height                                       # :22
        if not imp.ok_to_delete_roi():                           # :23
            return
        stack_old = image_stack.stack_of(imp)                    # :25
        is_stack = stack_old is not None and stack_old.size() > 1        # :26-27

        gd = generic_dialog.GenericDialog(                       # :35-36
            STACK_TITLE if is_stack else IMAGE_TITLE)
        gd.add_numeric_field("Width:", w_old, 0, 5, "pixels")    # :37
        gd.add_numeric_field("Height:", h_old, 0, 5, "pixels")   # :38
        gd.add_choice("Position:", list(POSITIONS), DEFAULT_POSITION)    # :39
        gd.add_checkbox("Zero Fill", self.zero_fill)             # :40
        gd.show_dialog()                                         # :41
        if gd.was_canceled:                                      # :42
            return                                               # :43

        w_new = int(gd.get_next_number())                        # :45
        h_new = int(gd.get_next_number())                        # :46
        i_pos = gd.get_next_choice_index()                       # :47
        self.zero_fill = gd.get_next_boolean()                   # :48
        prefs.set(prefs.RESIZER_ZERO, self.zero_fill)            # :49

        x_off, y_off = self.offsets(i_pos, w_new - w_old, h_new - h_old)  # :51-78

        if is_stack:                                             # :80
            stack_new = self.expand_stack(stack_old, w_new, h_new, x_off, y_off)   # :81
            image_stack.set_stack(imp, stack_new)                # :82
        else:
            if not IJ.macro_running():                           # :84
                Undo.setup(COMPOUND_FILTER, imp)                 # :85
            # `:86-88` — `ImageWindow win = imp.getWindow(); if (win instanceof PlotWindow)
            # ((PlotWindow)win).getPlot().setFrozen(true);`. **Dead here**: `ij1/plot_window.py`
            # is `PlotWindow`'s ten static preference fields and nothing that draws, so no
            # window this tree installs is one. Named in the module docstring rather than
            # spelled as a test against a class that does not exist.
            new_ip = self.expand_image(imp.processor(), w_new, h_new, x_off, y_off)   # :89
            imp.set_processor(None, new_ip.pixels, new_ip.image_type)                # :90
            if not IJ.macro_running():                           # :91
                Undo.setup(COMPOUND_FILTER_DONE, imp)            # :92

        current = imp.overlay                                    # :94
        if current is not None:                                  # :95
            overlay.translate(current, x_off, y_off)             # :96

    @staticmethod
    def offsets(i_pos: int, dw: int, dh: int) -> tuple[int, int]:
        """`:51-78`, the nine-case switch — **as the four numbers it is built from.**

            int xC = (wNew - wOld)/2;    int xR = (wNew - wOld);
            int yC = (hNew - hOld)/2;    int yB = (hNew - hOld);

        then one `case` per anchor, `default` repeating `case 4`. The grid is
        `{0, xC, xR} x {0, yC, yB}` read in row-major order, which is exactly ij1's
        `POSITIONS` order — so the switch is a lookup and is written as one. A reader who
        wanted the nine cases spelled out would be reading nine copies of two tables.

        **Java's `/` on ints truncates toward zero and Python's `//` does not.** `(wNew -
        wOld)/2` with a *shrinking* canvas is negative — `-5/2` is `-2` in Java and `-3` in
        Python — so the centre offset of an odd shrink differs by one pixel between the two
        spellings, and `int(x / 2)` is the one that agrees. Nothing in the reference reaches
        it, because the measured arm has `dw == dh == 0`; it is written this way because the
        first *click* that shrinks a canvas by an odd number would find out.
        """
        xs = (0, int(dw / 2), dw)                                # :52-53, and `0` for left
        ys = (0, int(dh / 2), dh)                                # :54-55, and `0` for top
        if not 0 <= i_pos < 9:                                   # `default:` at :76-77
            i_pos = 4
        return xs[i_pos % 3], ys[i_pos // 3]

    def expand_stack(self, stack_old, w_new: int, h_new: int, x_off: int, y_off: int):
        """expandStack, CanvasResizer.java:99-117 — one processor per slice, and **the
        template is slice 1 for all of them.**

            int nFrames = stackOld.getSize();
            ImageProcessor ipOld = stackOld.getProcessor(1);
            ImageStack stackNew = new ImageStack(wNew, hNew, stackOld.getColorModel());
            for (int i=1; i<=nFrames; i++) {
                IJ.showProgress((double)i/nFrames);
                ipNew = ipOld.createProcessor(wNew, hNew);
                if (zeroFill) ipNew.setValue(0.0); else ipNew.setGlobalBackgroundColor();
                ipNew.fill();
                ipNew.insert(stackOld.getProcessor(i), xOff, yOff);
                stackNew.addSlice(stackOld.getSliceLabel(i), ipNew);
            }

        **`ipOld` is hoisted out of the loop** (`:101`), so every new slice's type, colour
        model and display range come from slice **1** and not from the slice being copied.
        On a stack whose slices agree — every stack `ImageStack` can hold — that is
        invisible. It stops being invisible through `addSlice(String, ImageProcessor)`,
        which converts a slice of the wrong depth into the stack's
        (`ImageStack.java:129-141`), and the stack's depth was decided by slice 1 here too.

        **The three-argument `new ImageStack(w, h, ColorModel)` is the colour-model form**,
        not `StackReverser`'s `(w, h, n)` null-slot form: this one starts empty and grows by
        `addSlice`. `Stack(w, h, None, palette=...)` is that constructor — `image_type=None`
        is ij1's `bitDepth==0`, which the first `add_slice_processor` fills in.

        **The slice labels survive** (`:114`) and the reference proves it: `img.labels` is
        absent from a cell that would have reported the digest moving.
        """
        n_frames = stack_old.size()                              # :100
        ip_old = stack_old.get_processor(1)                      # :101
        stack_new = image_stack.Stack(w_new, h_new, None,        # :102
                                      palette=stack_old.palette)
        for i in range(1, n_frames + 1):                         # :105
            IJ.show_progress(i / n_frames)                       # :106
            ip_new = ip_old.create_processor(w_new, h_new)       # :107
            # `:108-111` — `setValue(0.0)` or `setGlobalBackgroundColor()`, both of which
            # ij1 stores in `fgColor` for the `fill()` on the next line. A frozen `Plane`
            # has no such field (ADR 0007), so the value is the argument and
            # `image_processor.fill` is where the per-type cast happens — `Edit ▸ Cut`'s
            # own idiom (`image_plus.py:2916-2920`).
            value = 0.0 if self.zero_fill else (                 # :108-109
                image_processor.global_background_value(ip_new))             # :110-111
            ip_new = image_processor.fill(ip_new, None, value)   # :112
            ip_new = image_processor.insert(                     # :113
                ip_new, stack_old.get_processor(i), x_off, y_off)
            stack_new.add_slice_processor(                       # :114
                ip_new, stack_old.get_slice_label(i))
        return stack_new                                         # :116

    def expand_image(self, ip_old, w_new: int, h_new: int, x_off: int, y_off: int):
        """expandImage, CanvasResizer.java:119-128 — one slice of `expand_stack`, exactly.

            ImageProcessor ipNew = ipOld.createProcessor(wNew, hNew);
            if (zeroFill) ipNew.setValue(0.0); else ipNew.setGlobalBackgroundColor();
            ipNew.fill();
            ipNew.insert(ipOld, xOff, yOff);
            return ipNew;

        The duplication is ij1's and is kept, because the two methods are both public and a
        Fiji plugin calls whichever it holds an argument for. What is *not* duplicated is the
        template: here the source and the template are the same processor, where
        `expandStack` hoists slice 1 and copies slice `i`.
        """
        ip_new = ip_old.create_processor(w_new, h_new)            # :120
        value = 0.0 if self.zero_fill else (                      # :121-122
            image_processor.global_background_value(ip_new))                 # :123-124
        ip_new = image_processor.fill(ip_new, None, value)        # :125
        return image_processor.insert(ip_new, ip_old, x_off, y_off)          # :126-127


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. A bare class name in `IJ_Props.txt`, so the argument is
#: `""` and `run("")` is the live path.
MENU_ROWS = {
    "Canvas Size...": "",                             # IJ_Props.txt:127 adjust07
}
MENU_COMMAND = CanvasResizer
