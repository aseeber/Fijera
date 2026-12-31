"""TRANSCRIPTION — ij/plugin/filter/Convolver.java, and one row in Process ▸ Filters.

Four hundred and sixty-one lines of ij1 behind a single menu label, `Convolve...`
([#413](https://github.com/aseeber/PyFiji/issues/413)). The class is ij1's general
convolver: an arbitrary odd-sized kernel typed into a text area, in `double`, over a
`FloatProcessor`. It is **not** the machinery `Process ▸ Shadows` and `Process ▸ Sharpen`
use — those are `ImageProcessor.convolve3x3`, nine `int`s and a `(sum+scale/2)/scale`
rounding term ([#433](https://github.com/aseeber/PyFiji/issues/433),
[#427](https://github.com/aseeber/PyFiji/issues/427)) — and the two disagree about
everything except the word.

    Process ▸ Filters ▸ Convolve...   ""   showDialog → run → convolve   :63-68, :195-219

THE KERNEL IMAGEJ SHIPS SUMS TO ZERO, WHICH MAKES ITS OWN CHECKBOX A NO-OP
==========================================================================

`defaultKernelText` (`:33`) is a 5x5 of twenty-four `-1`s around a `24`. That sums to
**exactly 0**, and `getScale` (`:355-363`) is

    double scale = 1.0;
    double sum = 0.0;
    for (int i=0; i<kernel.length; i++) sum += kernel[i];
    if (sum!=0.0) scale = 1.0/sum;
    return scale;

so the `sum!=0.0` guard fires and the scale is 1.0. `normalize` defaults to true (`:25`)
and `Normalize Kernel` is drawn checked (`:84`, from `defaultNormalizeFlag` at `:34`) — so
**the checkbox ImageJ ships ticked does nothing to the kernel ImageJ ships**, and the guard
that makes that a no-op rather than a division by zero is reached by that default and, among
the kernels a menu row can draw, by nothing else. `docs/wayfinder/convolver-reference.tsv`'s
`scale` group is one row per kernel with the scale as an IEEE bit pattern, and `default5`'s
is `3ff0000000000000`.

This is the third time this port has measured a kernel's sum deciding which arm of a
convolver is live and the third different answer: `Shadows`' nine kernels all sum to 1, so
#433 could not reach `convolve3x3`'s rounding term at all; `sharpen`'s sums to 4, which is
what finally reached it (#427); and here the shipped kernel sums to 0, which reaches a guard
neither of those classes has.

THE MENU NEVER REACHES THE TYPE CONVERSIONS, AND THAT IS `setup`'s DOING
=======================================================================

`convolve` (`:195-219`) opens with twelve lines of type handling — convert to float, refuse
RGB, convolve, convert back, `setPixels`. **None of it runs on a click.** `setup` declares
`CONVERT_TO_FLOAT` (`:27`), and `PlugInFilterRunner.java:241-254` answers that flag by
converting the image itself, one channel at a time, and calling `run(fp)` with a
`FloatProcessor`. So `notFloat` at `:200` is false for every pixel type the menu offers,
and five things are unreachable from the row:

  * `:203-204`'s `throw new IllegalArgumentException("RGB images not supported")` — an RGB
    image reaches `run` as three float planes and convolves fine;
  * `:205`'s `convertToFloat()`;
  * `:211-216`'s `convertToByte(false)` / `convertToShort(false)` / `setPixels(Object)`.

All five are measured anyway, because the public `convolve(ip, kernel, kw, kh)` is ij1's own
API and eleven classes call it directly with whatever processor they hold. The
`docs/wayfinder/convolver-reference.tsv` `convolve` group is that entry point, and its
fourteen RGB rows are `outcome=RAISED`.

**The write-back differs on the two paths, and only in the display range.** `:216` is
`ip.setPixels(ip2.getPixels())` — the raw array, so the converted processor's range is
discarded and the original keeps whatever it had. The runner's `:260` is
`ip.setPixels(i, fp)`, the *channel* overload, whose last statement is
`setMinAndMax(fp.getMin(), fp.getMax())`. Same pixels — both round with `value+0.5f` and
clamp (`ByteProcessor.java:1272-1277`, reached from `TypeConverter.java:84` too) — and two
different windows. The reference's `range` column is where that is a cell: `impulse16`
convolved by `default5` comes back holding 24000 and displaying through `0/1000`.

THE TWO DECODERS, AND THE ONE COMMAND `GenericDialog` KNOWS BY NAME
===================================================================

`decodeKernel:112` forks on whether the kernel text contains a newline, and the two halves
agree about nothing that matters:

                             newline (`:114-142`)        no newline (`:152-178`)
    shape                    kh = rows, kw = row 0       kw = kh = (int)sqrt(n)
    non-square               allowed                     inexpressible
    1xN and Nx1              allowed (odd only)          refused, `kw>=3` at `:161`
    extra tokens             a row-length error          **silently dropped** by `n=kw*kh`
    an unparsable token      `parseDouble(s, 0.0)` → 0   `parseDouble(s)` → **NaN**

`docs/wayfinder/convolver-reference.tsv`'s `decode` group drives both over the same ten
tokens: `nonewline_10` decodes nine of them and discards the tenth without a word, and
`newline_garbage` puts `00000000` where `nonewline_garbage` puts `7fc00000`.

**`ij.gui.GenericDialog` carries a literal `cmd.equals("Convolve...")`** at
`GenericDialog.java:1494-1498`, in `getNextText`'s recorder branch, and all it does is append
a newline if the recorded text has none. That is the only command name hard-coded into that
class for this reason, and the reason is the table above: a kernel recorded without a
trailing newline would replay through the *other* decoder. Three lines of a general-purpose
dialog class exist to keep one menu row on the decoder it was recorded from.

THE KERNEL IS DECODED BY A WINDOW-CLOSING METHOD
================================================

Under macro options `showDialog`'s `gd.showDialog()` is `dispose()` and nothing else
(`GenericDialog.java:1508-1511`). `dispose` (`:1939-1950`) calls `finalizeRecording`
(`:1573-1589`), which calls **the first** dialog listener once — and Convolver's only
listener is itself. So `dialogItemChanged` runs, `getNextText` takes
`Macro.getValue(macroOptions, "text1", …)`, and `decodeKernel` fills `kw`, `kh` and
`kernel`. Nothing else ever calls it on that path: `run:66-67` reads `kernelError` and
`kernel`, and if the listener had not been called `kernel` would be null and `convolve:196`
would return false having touched nothing. `docs/wayfinder/convolver-rows.md` §3 is the
account; the `decode` group drove the real chain rather than reading it.

`dialogItemChangedCalled` (`:39`, set at `:103`) is written and **never read anywhere in
ij1**. Transcribed as a field for that reason and asserted dead by
`tests/test_convolver.py`.

WHAT THE ROW WAITED ON, AND WHAT PAID IT
========================================

~~*"`showDialog:81` is `gd.addTextAreas(kernelText, null, 10, 30)` … `java.awt.TextArea` is
in no row of `docs/wayfinder/awt-peer-metrics.tsv` and `arrange_grid` has no cell kind for
the container it sits in."*~~ — **both halves were already false when they were last
re-read**, and that is the stalest sentence this landing found: #545 measured the peer into
`awt-peer-metrics.tsv:242-276` and gave `Cell` its `TextArea` arm, and
`generic_dialog.TEXT_AREAS_ABSENT` and `ij1/calibrator.py` were both rewritten to say so.
This module's docstring was not, so a reader of **the row's own file** was told the
obstacle was a measurement nobody had taken, seventeen tickets after it was taken. A
refusal sentence and the prose around it are two things and only one of them is swept.

`Convolve...` **runs** as of [#562](https://github.com/aseeber/PyFiji/issues/562).
`addTextAreas` is built, and so are the two buttons beside it — which is the finding, not a
coincidence of scheduling: `TEXT_AREAS_ABSENT`'s last clause said *building them would move
no row* because both its labels stop two statements later at `makeButtonPanel`, and that is
a statement about where a **ticket** stops rather than about the mechanism.

The dialog's **picture** is a declared divergence and #502 is the ruling that makes the row
green anyway: every cell in `command-effects.tsv` was taken under macro options, where
`showDialog` is `dispose(); return;` and nothing is laid out. A *click* reaches
`arrange_grid`'s column-growth raise, because every row of this dialog spans both columns —
the message, the text-area panel, the button panel and the two checkboxes — so no
single-column cell sizes a column and the first spanning cell overflows a grid of zero
width. `docs/wayfinder/column-growth-rows.md` is where that wall is read.

Three earlier calls in `showDialog` could have been the refusal and were not, which is why
the mechanism was named by driving rather than by reading: `GUI.newNonBlockingDialog`
(`:76`) takes its `else` arm on this desktop and hands back a plain `GenericDialog`
(`gui.new_non_blocking_dialog`), `setInsets` and `addMessage` are built, and
`makeButtonPanel` (`:83`) is behind `!GraphicsEnvironment.isHeadless()`.

WHAT IS NOT HERE
================

~~*"`save()` (`:373-399`), `open()` (`:401-440`), `makeButtonPanel` (`:181-191`) and
`actionPerformed` (`:452-459`) are the Open.../Save... buttons, reachable by a pointer and by
nothing else. They raise by name below."*~~ — **all four are built as of
[#562](https://github.com/aseeber/PyFiji/issues/562)**, which is the ticket that paid
`GenericDialog.addTextAreas` and found that the widget and the buttons beside it were one
piece of work and not two. `showProgress` and `setNPasses` are transcribed
because `nPasses` and `pass` decide what fraction `IJ.showProgress` is handed, and the escape
arm at `:264-271` is a condition no headless oracle can reach — `filters_reference.js`'s
finding about `gd.wasCanceled()`, one class over.

What is left: `Recorder.disablePathRecording()` (`:454`), a suppression of a recording this
port does not make; the `selectAll()`/`select(0, 0)` pair in `save` (`:375`, `:377`), a
selection a `Cell` cannot hold; and the dialog's **picture**, which reaches
`arrange_grid`'s column-growth raise — see `show_dialog`.
"""
from __future__ import annotations

import os

import numpy as np

from pyfiji.ij1 import generic_dialog, gui, image_plus, image_processor, macro, plugin_filter
from pyfiji.ij1.ij import d2s
from pyfiji.ij1.open_dialog import OpenDialog
from pyfiji.ij1.save_dialog import SaveDialog
from pyfiji.ij1.text_reader import TextReader, default_charset

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

# ~~`from pyfiji.ij1.shortfall import NotTranscribed`~~ — **this module imports no
# shortfall as of [#562](https://github.com/aseeber/PyFiji/issues/562)**, and that is the
# plainest statement of what the landing did: `BUTTONS_ABSENT` was its one refusal sentence
# and four methods raised it, so removing the import is the same edit as building them.
# The import carried a comment about `tests/test_refusal_hierarchy.py`'s closed list of the
# eleven modules that may *narrow* `NotTranscribed`; this module never was one of the
# eleven — it bound the base class — so the list is untouched by the removal, which is
# worth saying because the comment made the two look related.


#: `Convolver.java:33` — the kernel the dialog opens with, spelled exactly as ij1 spells it,
#: trailing newline included.
#:
#: **It sums to zero**, which is the module docstring's first finding. The trailing `\n` is
#: load-bearing twice over: it puts this text on the newline decoder (`:112`), and it is what
#: `GenericDialog.getNextText:1494-1498` appends to a *recorded* kernel so a replay lands on
#: the same one.
DEFAULT_KERNEL_TEXT = ("-1 -1 -1 -1 -1\n-1 -1 -1 -1 -1\n-1 -1 24 -1 -1\n"
                       "-1 -1 -1 -1 -1\n-1 -1 -1 -1 -1\n")

#: `:34` — and it is `true`, so `Normalize Kernel` is drawn ticked over a kernel the ticking
#: cannot change. See the module docstring.
DEFAULT_NORMALIZE_FLAG = True

#: `:35-36` — the two statics that remember the last *interactive* dialog. A macro-driven
#: click reads neither and writes neither (`:71-75`, `:91-94`), so a macro cannot disturb what
#: the next hand-driven dialog opens with, and does not inherit it either.
#:
#: Module-level rather than class attributes for `filters._sd`'s reason: ij1's are `private
#: static` on the class, and a per-instance copy would make two clicks independent where ij1
#: makes them share.
_last_kernel_text = DEFAULT_KERNEL_TEXT
_last_normalize_flag = DEFAULT_NORMALIZE_FLAG

#: `:76` and `:84-85` — the dialog's title and its two checkbox labels, in the order
#: `addCheckbox`/`addPreviewCheckbox` add them. The **second** is `GenericDialog`'s own
#: `previewLabel` and Convolver never reads it; it is named here because `getNextBoolean`
#: counts checkboxes and a transcription that omitted it would read the wrong one.
DIALOG_TITLE = "Convolver..."
NORMALIZE_LABEL = "Normalize Kernel"
PREVIEW_LABEL = "Preview"

#: `:78` — *"reserve two lines"*, says ij1's own comment. The leading space is what makes it
#: two lines rather than one: `addMessage` gives a `MultiLineLabel` and `" \nKernel:"` is two
#: of them, the first blank. `decodeKernel:134` overwrites this label with `"5x5 kernel"` or
#: with an error, which is why the height has to be reserved before anything is known.
MESSAGE_TEXT = " \nKernel:"

#: `:81` — `gd.addTextAreas(kernelText, null, 10, 30)`. Named rather than inlined because
#: the pair is a row in `docs/wayfinder/awt-peer-metrics.tsv` (`:243`, `260 x 180`) and the
#: panel around it is another (`:276`, `270 x 190`), so these two numbers are the ones a
#: geometry assertion reads back.
TEXT_AREA_ROWS = 10
TEXT_AREA_COLUMNS = 30

#: `setup:27`'s flags, as the sum ij1 writes. **17129567**, and it is written as the sum
#: rather than as the number because only the sum says why the type conversions in `convolve`
#: are dead: `CONVERT_TO_FLOAT` is in it. `PARALLELIZE_IMAGES` and `PARALLELIZE_STACKS` are
#: added later, at `:55-58`, by the stack size.
SETUP_FLAGS = (plugin_filter.DOES_ALL | plugin_filter.CONVERT_TO_FLOAT
               | plugin_filter.SUPPORTS_MASKING | plugin_filter.KEEP_PREVIEW
               | plugin_filter.FINAL_PROCESSING | plugin_filter.SNAPSHOT)

# ~~`BUTTONS_ABSENT`~~ — **struck by [#562](https://github.com/aseeber/PyFiji/issues/562).**
# It named `ij.io.SaveDialog` *and* a `java.awt.Panel` of two Buttons, and by the time it
# was paid **neither clause was the obstacle**: #482 built `SaveDialog` eighteen rows ago
# and #553 built `addPanel`. What was actually left when this ticket opened was the widget
# the panel sits *beside*, which the sentence mentioned only as the thing it was not:
#
#     "ij.io.SaveDialog and the java.awt.Panel of two Buttons that reaches it
#      (Convolver.java:181-191), which makeButtonPanel builds only when
#      GraphicsEnvironment.isHeadless() is false (:82-83). save() writes the text area's
#      contents through a SaveDialog (:381) and open() reads a kernel back through
#      ij.plugin.TextReader (:408-409); both are reachable by a pointer on a Button and by
#      nothing else, so neither is on any path a click on Convolve... takes"
#
# **Its last clause was the true one and it is why this module never went red**: neither
# method is on the row's path, so four refusing methods sat behind a fifth refusal for 149
# tickets and no test, no sweep and no reference could tell whether their reasons were
# still true. That is the general shape worth keeping — **a refusal behind another refusal
# cannot go stale loudly**, which is #557's `IJ.URL2` finding (a `NameError` under an
# untaken branch) one level up: there the hidden thing was a defect and here it was two
# obsolete clauses, and in both cases what hid it was that nothing could execute the line.

#: `:184`, `:188` and the two words `actionPerformed:455-457` dispatches on. The labels are
#: ij1's button text; the words are this port's substitute for `e.getSource()` and are the
#: labels minus the ellipsis, which is `batch_converter.INPUT_WORD`'s shape.
OPEN_LABEL = "Open..."
SAVE_LABEL = "Save..."
OPEN_WORD = "Open"
SAVE_WORD = "Save"

#: `:183` — `new FlowLayout(FlowLayout.CENTER, 5, 0)`, the gap seven of ij1's nine Button
#: panels use. `panel_size` puts it at both ends as well as between.
PANEL_HGAP = 5

#: `:402` and `:381` — the two file dialogs' arguments, spelled as ij1 spells them.
#:
#: **`SAVE_TITLE` is shared with `Calibrator.save:408` character for character** and the two
#: classes mean different files by it, which is ij1's, not a copy error here: a `SaveDialog`
#: title is also a macro key (`Macro.trimKey` cuts at the first space and lower-cases, so
#: both look up `save`), so a macro that saves a kernel and a macro that saves a calibration
#: address the same key. Declared rather than inlined so `tests/test_convolver.py` can hold
#: the two spellings against each other.
OPEN_TITLE = "Open Kernel..."
SAVE_TITLE = "Save as Text..."
SAVE_DEFAULT_NAME = "kernel"
SAVE_EXTENSION = ".txt"


def get_scale(kernel) -> float:
    """`getScale(float[])`, Convolver.java:355-363 — **a guard, and it is the whole method.**

        double scale = 1.0;
        double sum = 0.0;
        for (int i=0; i<kernel.length; i++) sum += kernel[i];
        if (sum!=0.0) scale = 1.0/sum;
        return scale;

    `static` in ij1 and a module function here, because it reads no field and three groups of
    the reference call it without a `Convolver`.

    **The sum is over `float`s widened to `double`, one at a time, in index order**, and that
    is not the same number as a sum of the decimals a reader sees. `frac3`'s coefficients are
    the nine decimals `0.1 0.2 0.1 0.2 0.3 0.2 0.1 0.2 0.1`, whose exact sum is 1.5 and whose
    float32 sum is `3ff8000000000001` — one ulp above it. A transcription that summed Python
    floats would get 1.5, a scale of exactly two thirds, and a different pixel in every cell
    of that kernel's rows. Hence the explicit loop: `np.sum` is free to pair the additions up
    and ij1 is not.

    **No sign test.** `:221-223`'s javadoc says the division *"preserv[es] image brightness"*;
    a kernel summing to -1 gets a scale of -1.0 and the image comes back negated, which the
    `neg3` rows of the reference are.
    """
    scale = 1.0                                              # :356
    total = 0.0                                              # :357
    for value in np.asarray(kernel, dtype=np.float32):       # :358-359
        total += float(value)
    if total != 0.0:                                         # :360
        scale = 1.0 / total                                  # :361
    return scale                                             # :362


def _replicated(pixels: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """The plane shifted by `(dy, dx)` with `getPixel`'s clamp on both axes.

    `getPixel` (`:365-371`) clamps `x<=0` to 0 and `x>=width` to `width-1`, and the same for
    `y` — edge replication, and ij1 applies it only to the pixels `convolveFloat:279` called
    edge pixels. **One gather is enough for both arms**: for an interior pixel the clamp is
    the identity, so a clamped read and the direct `pixels2[offset+u]` at `:288` are the same
    number by construction, and the `edgePixel` test is an optimisation rather than a
    behaviour. `tests/test_convolver.py` runs that as an experiment rather than asserting it.

    Note `x<=0` and not `x<0`: at `x==0` the branch is taken and assigns 0 to a variable that
    is already 0. Transcribed as the clamp it is; nothing can observe the difference.
    """
    h, w = pixels.shape
    ys = np.clip(np.arange(h) + dy, 0, h - 1)
    xs = np.clip(np.arange(w) + dx, 0, w - 1)
    return pixels[np.ix_(ys, xs)]


class Convolver:
    """`Convolver implements ExtendedPlugInFilter, DialogListener, ActionListener`.

    Twenty-two fields at `:17-39`. The ones that decide anything are `kernel`/`kw`/`kh` (what
    `decodeKernel` left), `kernelError` (the only one `run` reads), `normalize` (the
    arithmetic), `canceled` and `isLineRoi`. `mainThread`, `pfr`, `nPasses` and `pass` are
    progress and interruption; `open`, `save`, `gd` and `messageLabel` are widgets.
    """

    def __init__(self):
        self.imp = None                                      # :17
        self.kw = 0                                          # :18
        self.kh = 0                                          # :18
        self.canceled = False                                # :19
        self.kernel = None                                   # :20
        self.is_line_roi = False                             # :21
        #: `:22`'s `private Button open, save` — the two `Cell`s `make_button_panel`
        #: builds, assigned into this object by their own constructors exactly as ij1's
        #: `:184`/`:188` do. Nothing here reads them: the dispatch is a closure per button
        #: rather than `actionPerformed`'s `e.getSource()` comparison, so these exist to
        #: say that ij1 keeps a handle rather than to be tested against —
        #: `scale_dialog.SetScaleDialog.unscale_button`'s arrangement.
        self.open_button = None                              # :22
        self.save_button = None                              # :22
        self.gd = None                                       # :23
        self.message_label = None                            # :24
        self.normalize = True                                # :25
        self.n_slices = 0                                    # :26
        self.flags = SETUP_FLAGS                             # :27
        self.n_passes = 1                                    # :28
        self.kernel_error = False                            # :29
        self.pfr = None                                      # :30
        self.main_thread = None                              # :31
        self.pass_ = 0                                       # :32
        self.kernel_text = DEFAULT_KERNEL_TEXT               # :37
        self.normalize_flag = DEFAULT_NORMALIZE_FLAG         # :38
        #: `:39`, assigned at `:103` and **read nowhere in ij1**. Kept because a field that
        #: exists and is dead is a fact about the class; `tests/test_convolver.py` asserts
        #: the deadness by grepping the pinned tree rather than by trusting this comment.
        self.dialog_item_changed_called = False

    # ------------------------------------------------------------------ the row
    def setup(self, arg: str, imp) -> int:
        """`setup(String, ImagePlus)`, Convolver.java:41-61 — **two arguments and two exits.**

            this.imp = imp;
            mainThread = Thread.currentThread();
            if (imp==null) {IJ.noImage(); return DONE;}
            if (arg.equals("final") && imp.getRoi()==null) {
                imp.getProcessor().resetMinAndMax();
                imp.updateAndDraw();
                return DONE;
            }
            ...
            return flags;

        **`arg` is `""` for the click and `"final"` for the callback.** `FINAL_PROCESSING` is
        in `SETUP_FLAGS`, so `PlugInFilterRunner` calls `setup` a *second* time after the last
        slice with `"final"`, and that call is the only thing in the class that touches the
        display range — `resetMinAndMax()` at `:47`.

        **And it is skipped when there is a selection**, because `:46`'s second conjunct is
        `imp.getRoi()==null`. So convolving a whole image rescales what is shown and
        convolving inside a rectangle does not, which is a difference between two clicks that
        no pixel cell can show. The reference's `setup` group carries the range before and
        after in `out_md5` for exactly that reason.

        With a roi the `"final"` call falls through to `:51-60` and returns the flags again,
        re-`|=`-ing a bit that is already set and calling `startTiming` a second time. Both
        are idempotent; transcribed because a reader who assumed `"final"` always returns
        `DONE` would build the wrong runner.

        `IJ.noImage()` is a message box in ij1 and `ij.no_image` records it here, so the
        `null` state is an `outcome=OK` row with `DONE` in `value` rather than a refusal.
        """
        import time

        from pyfiji.ij1.ij import IJ

        self.imp = imp                                       # :42
        self.main_thread = _current_thread()                 # :43
        if imp is None:                                      # :44
            IJ.no_image()                                    # :45
            return plugin_filter.DONE                        # :45
        if arg == "final" and imp.roi is None:               # :46
            # `imp.getProcessor().resetMinAndMax()`, which is **not**
            # `ImagePlus.resetDisplayRange` — `composite_image`'s
            # `test_reset_min_and_max_is_the_processors_method_and_not_resetDisplayRange`
            # is the assertion that keeps the two apart, and `ImagePlus.reset_min_and_max`
            # is the one this line wants.
            imp.reset_min_and_max()                          # :47
            imp.update_and_draw()                            # :48
            return plugin_filter.DONE                        # :49
        IJ.reset_escape()                                    # :51
        roi = imp.roi                                        # :52
        self.is_line_roi = roi is not None and roi.is_line()  # :53
        self.n_slices = imp.stack_size()                     # :54
        if imp.stack_size() == 1:                            # :55
            self.flags |= plugin_filter.PARALLELIZE_IMAGES   # :56
        else:                                                # :57
            self.flags |= plugin_filter.PARALLELIZE_STACKS   # :58
        # `imp.startTiming()` — one local, `binner.py:288`'s substitution for the same
        # call. ij1 stores the moment on the `ImagePlus` so `IJ.showTime` can print an
        # elapsed line; nothing in this class reads it back.
        self.start_time = time.monotonic()                   # :59
        return self.flags                                    # :60

    def show_dialog(self, imp, command: str, pfr):
        """`showDialog(ImagePlus, String, PlugInFilterRunner)`, Convolver.java:70-96.

        **This is where the row stops, and the stop is at `:81`.** Seven calls precede the
        raise and every one of them is built, which is what makes the mechanism a measurement
        rather than a guess — `gui.new_non_blocking_dialog` takes its `else` arm on this
        desktop (`Prefs.nonBlockingFilterDialogs` is clear and the specimen has no window),
        `set_insets` and `add_message` are ordinary, and `get_message` hands back the
        `MultiLineLabel` `decodeKernel` later writes into.

        `interactive` is `Macro.getOptions()==null` and it gates **both** the read of the two
        statics at `:73-74` and their write-back at `:92-93`. So a macro-driven click neither
        inherits what the last hand-driven dialog held nor leaves anything behind for the next
        one — the two directions are one flag, which is easy to transcribe as two.

        `makeButtonPanel` at `:83` is behind `!GraphicsEnvironment.isHeadless()`, so the row
        this port draws would skip it even with a text area; it raises by name below.
        """
        global _last_kernel_text, _last_normalize_flag
        from pyfiji.ij1.ij import setup_dialog

        interactive = macro.get_options() is None            # :71
        if interactive:                                      # :72
            self.kernel_text = _last_kernel_text             # :73
            self.normalize_flag = _last_normalize_flag       # :74
        self.gd = gd = gui.new_non_blocking_dialog(DIALOG_TITLE, imp)          # :76
        gd.set_insets(5, 20, 0)                              # :77
        gd.add_message(MESSAGE_TEXT)                         # :78
        self.message_label = gd.get_message()                # :79
        gd.set_insets(5, 20, 0)                              # :80
        gd.add_text_areas(self.kernel_text, None,            # :81
                          TEXT_AREA_ROWS, TEXT_AREA_COLUMNS)
        if not _is_headless():                               # :82
            gd.add_panel(self.make_button_panel(gd))         # :83
        gd.add_checkbox(NORMALIZE_LABEL, self.normalize_flag)                  # :84
        gd.add_preview_checkbox(pfr)                         # :85
        gd.add_dialog_listener(self)                         # :86
        gd.show_dialog()                                     # :87
        if gd.was_canceled:                                  # :88
            return plugin_filter.DONE                        # :89
        self.pfr = pfr                                       # :90
        if interactive:                                      # :91
            _last_kernel_text = self.kernel_text             # :92
            _last_normalize_flag = self.normalize_flag       # :93
        return setup_dialog(imp, self.flags)                 # :95

    def dialog_item_changed(self, gd, event) -> bool:
        """`dialogItemChanged(GenericDialog, AWTEvent)`, Convolver.java:98-109.

        **Called once on every macro-driven click, by `dispose()`.** Not by `showDialog`,
        which under macro options does nothing but dispose — `GenericDialog.dispose:1948`
        calls `finalizeRecording:1573`, which calls the first listener. The module docstring
        has the chain, and it is **reachable now**: `get_next_text` arrived with
        [#562](https://github.com/aseeber/PyFiji/issues/562), so this method reads the two
        widgets ij1 reads instead of being routed around. ~~*`decode_from_options` below is
        this method without the widgets*~~ — that method is gone; see the comment where it
        was.

        Its return value is a veto and the two arms are not symmetric: a decoded kernel
        returns true, and a broken one returns `!gd.isPreviewActive()` — so a bad kernel
        vetoes the dialog only when a preview is running, and otherwise lets OK through with
        `kernelError` set for `run` to find.
        """
        self.kernel_text = gd.get_next_text()                # :99
        self.normalize_flag = gd.get_next_boolean()          # :100
        self.normalize = self.normalize_flag                 # :101
        self.kernel_error = not self.decode_kernel(self.kernel_text)           # :102
        self.dialog_item_changed_called = True               # :103
        if not self.kernel_error:                            # :104
            from pyfiji.ij1.ij import IJ

            IJ.show_status(f"Convolve: {self.kw}x{self.kh} kernel")            # :105
            return True                                      # :106
        return not gd.is_preview_active()                    # :108

    # ~~`decode_from_options(options)`~~ — **deleted by
    # [#562](https://github.com/aseeber/PyFiji/issues/562), and it is the only method this
    # port has ever deleted for being *paid* rather than for being wrong.** It was not an
    # ij1 method. It existed because `dialog_item_changed`'s first statement is
    # `gd.getNextText()` and there was no text area to read, so it re-implemented
    # `GenericDialog`'s two macro branches inline:
    #
    #     self.kernel_text = macro.get_value(options, "text1", self.kernel_text)
    #     key = macro.trim_key(NORMALIZE_LABEL)
    #     self.normalize_flag = generic_dialog.is_match(options, key + " ")
    #
    # **What makes it worth a tombstone is that it could be written at all**, and that is a
    # property of `getNextText` and of no other reader: its macro key is the **literal**
    # `"text1"` (`GenericDialog.java:1482`) where every other `getNext*` looks the key up in
    # the dialog's own label table. A stand-in for `getNextString` would have had to
    # reproduce `_save_label`'s trimming and its `_0` uniquifier — that is, to reproduce the
    # dialog — so the one reader a row could be routed around is the one this row needed.
    #
    # Its two callers now drive the real chain instead, which is strictly more evidence
    # than they had: `tools/convolver_survey.py`'s `decode` group builds a `GenericDialog`
    # and calls `show_dialog()`, so the listener is reached the way ij1 reaches it — through
    # `dispose()` and `finalizeRecording` — rather than by hand. The group's own docstring
    # used to say *"the survey calls `dialog_item_changed` itself — which is an assertion
    # about the decoder and not about the click"*, and that caveat is retired with it.

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, Convolver.java:63-68 — six lines and three of them guards.

            if (canceled) return;
            if (isLineRoi) ip.resetRoi();
            if (!kernelError)
                convolve(ip, kernel, kw, kh);

        `plugin_filter_runner`'s contract: a `Plane` in, a `Plane` out, with the roi, the mask
        and the snapshot as parameters where ij1 keeps them on the processor.

        **`isLineRoi` is `roi.isLine()` and not `!roi.isArea()`** — which is `Filters.setup`'s
        test one class over and a different set. A *point* selection is neither a line nor an
        area, so `Filters` throws the rectangle away for it and `Convolver` does not; a
        polyline is a line for both. The two classes sit in the same package and disagree
        about what a non-area selection means.

        **`mask` is accepted and not read.** `SUPPORTS_MASKING` means the runner restores the
        outside of a non-rectangular selection after this returns
        (`PlugInFilterRunner.java:271-275`); nothing in ij1's `Convolver` consults a mask
        either.

        A `kernelError` makes this a no-op that reports success, and so does a `kernel` of
        `None` — by a different route, `convolve:196` returning false.
        """
        if self.canceled:                                    # :64
            return plane
        if self.is_line_roi:                                 # :65
            roi = None                                       # :65, ip.resetRoi()
        if not self.kernel_error:                            # :66
            plane, _ok = self.convolve(plane, self.kernel, self.kw, self.kh,   # :67
                                       roi=roi, snapshot=snapshot)
        return plane

    # ------------------------------------------------------------------ the arithmetic
    def convolve(self, plane, kernel, kw: int, kh: int, *, roi=None, snapshot=None):
        """`convolve(ImageProcessor, float[], int, int)`, Convolver.java:195-219.

        Returns `(plane, ok)` where ij1 returns a boolean and mutates its argument, because
        `Plane` is frozen. Both observables are graded: the reference's `value` column is the
        boolean and `out_md5` is the pixels.

        **Two adjacent guards with two different answers.** `:196-197` returns **false** when
        the kernel is null or its length disagrees with `kw*kh` — quietly, having touched
        nothing, and a caller that ignored the return would see a successful no-op. `:198-199`
        **throws** when either dimension is even. `docs/wayfinder/convolver-reference.tsv`'s
        `guard` group is those two rows side by side, and `mismatch3` is the one whose
        `out_md5` equals its `in_md5`.

        **Everything from `:200` to `:217` is dead on a click**, because `setup` declares
        `CONVERT_TO_FLOAT` — see the module docstring. It is transcribed in full because the
        public method is ij1's own API and eleven classes call it with a `ByteProcessor`.

        `:211-216` is the round trip, and the `setPixels(Object)` at `:216` is why the result
        keeps the *original* plane's display range: the converted processor is discarded and
        only its array survives. `convertToByte(false)` and `convertToShort(false)` round with
        `value+0.5f` and clamp (`TypeConverter.java:82-88`, `:179-187`), which is the same
        arithmetic the runner's `setPixels(int, FloatProcessor)` does and a different window.
        """
        if self.canceled or kernel is None or kw * kh != len(kernel):           # :196
            return plane, False                              # :197
        if (kw & 1) != 1 or (kh & 1) != 1:                   # :198
            raise ValueError(                                # :199
                f"Kernel width or height not odd ({kw}x{kh})")
        not_float = plane.image_type != image_plus.GRAY32               # :200
        plane2 = plane                                       # :201
        if not_float:                                        # :202
            if plane.image_type == image_plus.COLOR_RGB:               # :203
                raise ValueError("RGB images not supported")  # :204
            plane2 = image_processor.convert_to_float(plane)  # :205
        if kw == 1 or kh == 1:                               # :207
            plane2 = self.convolve_float_1d(                 # :208
                plane2, kernel, kw, kh,
                get_scale(kernel) if self.normalize else 1.0,
                roi=roi, snapshot=snapshot)
        else:                                                # :209
            plane2 = self.convolve_float(plane2, kernel, kw, kh,               # :210
                                         roi=roi, snapshot=snapshot)
        if not_float:                                        # :211
            if plane.image_type == image_plus.GRAY8:                   # :212
                plane2 = image_processor.convert_to_byte(plane2, False)        # :213
            else:                                            # :214
                plane2 = image_processor.convert_to_short(plane2, False)       # :215
            plane = plane.like(plane2.pixels)                # :216, setPixels(Object)
        else:
            plane = plane2
        return plane, not self.canceled                      # :218

    def convolve_float(self, plane, kernel, kw: int, kh: int, *, roi=None, snapshot=None):
        """`convolveFloat(ImageProcessor, float[], int, int)`, Convolver.java:231-295.

        **The source is the snapshot and the destination is the plane**, and `:245-247` is
        `getSnapshotPixels()` falling back to `getPixelsCopy()` — so a filter run without a
        runner convolves a copy of itself and one run with a runner convolves what the runner
        saved. The two are the same array unless something has already written to the plane,
        which on the preview path is exactly what has happened.

        **The roi bounds the write and not the read.** `:237-241` takes `x1,y1,x2,y2` from the
        rectangle and `:258`/`:275` loop over it, but `edgePixel` at `:279` is computed from
        the *image's* bounds — so a convolution inside a selection reads pixels outside it,
        without a clamp and without a mask, and only pixels near an image edge are replicated.
        The reference's `roi` group is where that is a measurement: `inner` touches no image
        edge and every one of its source reads is an ordinary interior read.

        The accumulation is a `double` per pixel over `float` products in row-major kernel
        order, stored once as `(float)(sum*scale)` at `:291`. The `+=` per kernel tap below is
        that order exactly; a single `np.tensordot` would be free to reassociate and is not
        the same number.

        `:249-273` is progress, interruption and the Escape key. `IJ.escapePressed` is a
        condition no headless oracle can reach — `filters_reference.js`'s finding — so `pass`
        is incremented and `show_progress` called, and the escape arm raises nothing and
        refuses nothing because there is nothing to refuse: it is a key that was not pressed.
        """
        if plane.image_type != image_plus.GRAY32:                      # :232
            raise ValueError("FloatProcessor required")      # :233
        if self.canceled:                                    # :234
            return plane
        kern = np.ascontiguousarray(kernel, dtype=np.float32).ravel()
        if kern.size != kw * kh:
            raise ValueError(f"Expected {kw * kh} kernel coefficients, got {kern.size}")
        _height, _width = plane.pixels.shape                 # :235-236
        x1, y1, w, h = image_processor.set_roi(plane, roi)   # :237-241
        x2, y2 = x1 + w, y1 + h
        uc, vc = kw // 2, kh // 2                            # :242-243
        pixels2 = plane.pixels if snapshot is None else snapshot               # :245-247
        if snapshot is None:
            pixels2 = np.array(pixels2, copy=True)           # :247, getPixelsCopy
        scale = get_scale(kern) if self.normalize else 1.0                     # :248
        self.pass_ += 1                                      # :251, isMainThread
        self.show_progress(1.0)                              # :272
        out = np.array(plane.pixels, copy=True)
        roi_h = y2 - y1
        roi_w = x2 - x1
        if roi_h <= 0 or roi_w <= 0:
            return plane.like(out)
        if _tap is not _ORIG_TAP:
            total = np.zeros((roi_h, roi_w), dtype=np.float64)
            i = 0
            for v in range(-vc, vc + 1):
                for u in range(-uc, uc + 1):
                    total += _tap(pixels2, v, u, kern[i])[y1:y2, x1:x2]
                    i += 1
            out[y1:y2, x1:x2] = (total * scale).astype(np.float32)
            return plane.like(out)
        if (
            _fijera_accel is not None
            and os.environ.get("FIJERA_NO_ACCEL") != "1"
            and kw >= 1
            and kh >= 1
            and (kw & 1) == 1
            and (kh & 1) == 1
            # NumPy and C can select different payloads when two NaNs meet.
            and not np.isnan(kern).any()
            and not np.isnan(pixels2).any()
        ):
            src_c = np.ascontiguousarray(pixels2, dtype=np.float32)
            out_c = np.ascontiguousarray(out, dtype=np.float32)
            _fijera_accel.convolve_float_2d(
                src_c, out_c, kern, int(kw), int(kh), float(scale),
                int(x1), int(y1), int(x2), int(y2),
            )
            return plane.like(out_c)
        padded = np.pad(
            pixels2.astype(np.float32, copy=False),
            ((vc, vc), (uc, uc)),
            mode="edge",
        )
        # Preserve exact IJ1 float32 product + row-major float64 accumulation order
        # (`Convolver.java:280-291`) inside L2-resident row bands, optionally across threads.
        from pyfiji.ij1 import prefs as _prefs
        n_threads = min(8, max(1, int(_prefs.get_threads())))
        strip_h = max(16, min(64, 131072 // max(roi_w, 1)))
        if roi_h * roi_w >= 256 * 256 and kw * kh >= 9 and n_threads > 1 and roi_h >= n_threads * 16:
            import concurrent.futures

            band_h = (roi_h + n_threads - 1) // n_threads
            bands = [(y1 + off, min(y1 + off + band_h, y2)) for off in range(0, roi_h, band_h)]

            def _run_band(by0: int, by1: int) -> None:
                acc_buf = np.empty((min(strip_h, by1 - by0), roi_w), dtype=np.float64)
                prod_buf = np.empty((min(strip_h, by1 - by0), roi_w), dtype=np.float32)
                for sy0 in range(by0, by1, strip_h):
                    sy1 = min(sy0 + strip_h, by1)
                    sh = sy1 - sy0
                    acc = acc_buf[:sh]
                    prod = prod_buf[:sh]
                    acc[:] = 0.0
                    idx_k = 0
                    for v in range(-vc, vc + 1):
                        py0 = sy0 + vc + v
                        py1 = sy1 + vc + v
                        for u in range(-uc, uc + 1):
                            px0 = x1 + uc + u
                            np.multiply(padded[py0:py1, px0 : px0 + roi_w], kern[idx_k], out=prod)
                            acc += prod
                            idx_k += 1
                    acc *= scale
                    out[sy0:sy1, x1:x2] = acc.astype(np.float32)

            with concurrent.futures.ThreadPoolExecutor(max_workers=len(bands)) as pool:
                futs = [pool.submit(_run_band, b0, b1) for b0, b1 in bands]
                for fut in futs:
                    fut.result()
        else:
            acc_buf = np.empty((min(strip_h, roi_h), roi_w), dtype=np.float64)
            prod_buf = np.empty((min(strip_h, roi_h), roi_w), dtype=np.float32)
            for sy0 in range(y1, y2, strip_h):
                sy1 = min(sy0 + strip_h, y2)
                sh = sy1 - sy0
                acc = acc_buf[:sh]
                prod = prod_buf[:sh]
                acc[:] = 0.0
                idx_k = 0
                for v in range(-vc, vc + 1):
                    py0 = sy0 + vc + v
                    py1 = sy1 + vc + v
                    for u in range(-uc, uc + 1):
                        px0 = x1 + uc + u
                        np.multiply(padded[py0:py1, px0 : px0 + roi_w], kern[idx_k], out=prod)
                        acc += prod
                        idx_k += 1
                acc *= scale
                out[sy0:sy1, x1:x2] = acc.astype(np.float32)
        return plane.like(out)

    def convolve_float_1d(self, plane, kernel, kw: int, kh: int, scale=None,
                          *, roi=None, snapshot=None):
        """`convolveFloat1D(FloatProcessor, float[], int, int[, double])`, `:299-353`.

        Two overloads in ij1 and one here: the four-argument form (`:299-301`) is the
        five-argument form with `normalize?getScale(kernel):1.0`, which is what `scale=None`
        means below. `convolve:208` calls the five-argument form directly with that same
        expression, so the four-argument one has **no caller inside this class**.

        **`vertical = kw==1`** (`:319`), which makes a 1x1 kernel vertical: `one1x1` runs the
        v-loop once over `getPixel(x+uc, y+0)` and is a pure multiply. The two arms differ in
        which axis `edgePixel` tests — `:331` tests `y` alone and `:341` tests `x` alone — and
        that is correct rather than an oversight, because the axis with the unit extent can
        never reach out of bounds.

        There is **no progress, no Escape and no `pass`** here, unlike `convolveFloat`. A 1xN
        kernel is the fast path in every sense including the one nobody asked for: a
        convolution that cannot be interrupted.
        """
        kern = np.ascontiguousarray(kernel, dtype=np.float32).ravel()
        if kern.size != kw * kh:
            raise ValueError(f"Expected {kw * kh} kernel coefficients, got {kern.size}")
        if scale is None:                                    # :300
            scale = get_scale(kern) if self.normalize else 1.0
        x1, y1, w, h = image_processor.set_roi(plane, roi)   # :308-312
        x2, y2 = x1 + w, y1 + h
        uc, vc = kw // 2, kh // 2                            # :313-314
        pixels2 = plane.pixels if snapshot is None else snapshot               # :316-318
        if snapshot is None:
            pixels2 = np.array(pixels2, copy=True)           # :318
        vertical = kw == 1                                   # :319
        if (
            _tap is _ORIG_TAP
            and _fijera_accel is not None
            and os.environ.get("FIJERA_NO_ACCEL") != "1"
            and (kw == 1 or kh == 1)
            and kw >= 1
            and kh >= 1
            and (kw & 1) == 1
            and (kh & 1) == 1
            and y2 > y1
            and x2 > x1
            and not np.isnan(kern).any()
            and not np.isnan(pixels2).any()
        ):
            src_c = np.ascontiguousarray(pixels2, dtype=np.float32)
            out_c = np.array(plane.pixels, dtype=np.float32, copy=True, order="C")
            _fijera_accel.convolve_float_2d(
                src_c, out_c, kern, int(kw), int(kh), float(scale),
                int(x1), int(y1), int(x2), int(y2),
            )
            return plane.like(out_c)
        total = np.zeros((y2 - y1, x2 - x1), dtype=np.float64)
        i = 0
        if vertical:                                         # :330
            for v in range(-vc, vc + 1):                     # :333
                total += _tap(pixels2, v, uc, kern[i])[y1:y2, x1:x2]           # :335, :337
                i += 1
        else:                                                # :340
            for u in range(-uc, uc + 1):                     # :343
                total += _tap(pixels2, vc, u, kern[i])[y1:y2, x1:x2]           # :345, :347
                i += 1
        out = np.array(plane.pixels, copy=True)
        out[y1:y2, x1:x2] = (total * scale).astype(np.float32)                 # :350
        return plane.like(out)

    def set_normalize(self, normalize_kernel: bool) -> None:
        """`setNormalize(boolean)`, Convolver.java:224-226 — and its javadoc is wrong.

        *"divide each kernel coefficient by the sum of the coefficients, preserving image
        brightness"* (`:221-223`). It does not divide the coefficients — `getScale` returns a
        multiplier and `:291` applies it to the *sum*, once per pixel, which is the same
        arithmetic only when the arithmetic is exact and is not in `float`. And it preserves
        brightness only for a kernel whose sum is positive: `neg3` sums to -1 and the scale is
        -1.0.
        """
        self.normalize = normalize_kernel                    # :225

    # ------------------------------------------------------------------ the decoders
    #: Where `decode_kernel` and `decode_square_kernel` leave the message `:134-139` would
    #: have written into the `MultiLineLabel`, or `IJ.error` would have shown. It is a field
    #: rather than a return value because ij1 writes it into a widget and returns only a
    #: boolean, and the reference's `note` column grades the text.
    _error = None

    def decode_kernel(self, text: str) -> bool:
        """`decodeKernel(String)`, Convolver.java:111-143 — **the fork, at its first line.**

            if (Macro.getOptions()!=null && !hasNewLine(text))
                return decodeSquareKernel(text);

        Both conjuncts matter and the first is the surprising one: a hand-typed kernel with no
        newline in it — one row, which is a legal 1xN — goes through *this* decoder, and the
        same text arriving from a macro goes through the other. The module docstring's table
        is what the two do differently.

        **The error is assigned and the loop does not stop.** `:125-126` sets `err` for a row
        whose token count differs from the first row's and then skips it, leaving `i` where it
        was — so a *later* row's coefficients land in the skipped row's slots and the tail of
        the array stays zero. `newline_ragged` in the reference is that: `3x3`, indices 3-5
        holding the third row and 6-8 holding nothing. It returns false, so nothing uses it;
        recorded because a transcription that returned early would produce a different array
        for a case nobody looks at, and the next reader would have no way to tell which was
        ij1's.

        **`:131-132` overwrites `:126`.** A kernel that is both ragged and even-dimensioned
        reports only the even-dimension message, which is why `newline_even` and
        `newline_ragged` are separate rows.
        """
        self._error = None
        if macro.get_options() is not None and not self.has_new_line(text):     # :112
            return self.decode_square_kernel(text)           # :113
        rows = _split(text.strip(), "\n")                    # :114
        self.kh = len(rows)                                  # :115
        if self.kh == 0:                                     # :116
            return False
        values = _split(rows[0].strip())                     # :117
        self.kw = len(values)                                # :118
        self.kernel = [np.float32(0.0)] * (self.kw * self.kh)                   # :119
        i = 0                                                # :121
        err = None                                           # :122
        for y in range(self.kh):                             # :123
            values = _split(rows[y])                         # :124
            if len(values) != self.kw:                       # :125
                err = (f"Row {y + 1} is not the same length\n"                  # :126
                       "as the first row")
            else:
                for _x in range(self.kw):                    # :128
                    self.kernel[i] = np.float32(_parse_double(values[_x], 0.0))  # :129
                    i += 1
        if (self.kw & 1) != 1 or (self.kh & 1) != 1:         # :131
            err = ("Kernel must have odd width and height.\n"                   # :132
                   f"This one is {self.kw}x{self.kh}.")
        if err is None:                                      # :133
            self._message(f"{self.kw}x{self.kh} kernel")     # :134
        else:
            self._error = err                                # :137, :139
            return False                                     # :140
        return True                                          # :142

    def has_new_line(self, text: str) -> bool:
        """`hasNewLine(String)`, Convolver.java:145-150 — `text.indexOf('\\n') >= 0`, spelled
        as a loop. One character decides which of two decoders runs; see the module
        docstring."""
        for ch in text:                                      # :146
            if ch == "\n":                                   # :147
                return True
        return False                                         # :149

    def decode_square_kernel(self, text: str) -> bool:
        """`decodeSquareKernel(String)`, Convolver.java:152-178 — **it truncates silently.**

            int n = values.length;
            kw = (int)Math.sqrt(n);
            kh = kw;
            n = kw*kh;

        Ten tokens give `kw=3` and then `n=9`, and the tenth is never read and never
        mentioned. `nonewline_10` in the reference decodes to the same nine floats as
        `nonewline_9` and the same `3x3`, which is the whole of the evidence that a macro
        carrying a malformed kernel runs a *different* one rather than failing.

        Two more disagreements with the newline decoder, both in this method:

        * **`Tools.parseDouble(values[i])` is the one-argument form**, which is
          `parseDouble(s, Double.NaN)` (`Tools.java:203-205`). So an unparsable token is NaN
          here and 0.0 there, and a NaN coefficient makes every pixel its window touches NaN.
          `nonewline_garbage` holds `7fc00000` where `newline_garbage` holds `00000000`.
        * **`kw>=3`** at `:161`, so this decoder cannot express a 1x1 or a 1x3 at all and
          refuses four tokens with a message the other decoder would never produce.

        On success it **rewrites the text area** with the kernel laid out in rows (`:162-172`),
        which is ij1 normalising the macro's spelling into the newline decoder's — the same
        job `GenericDialog.getNextText`'s `Convolve...` special case does from the other end.
        ~~*"`gd.getTextArea1().setText(...)` at `:172` is on the widget this row waits for"*~~
        — it is built as of #562, and with it **this method has an unguarded `self.gd`**,
        exactly as ij1 has an unguarded `gd`: a `Convolver` whose `showDialog` never ran
        raises here rather than quietly skipping the rewrite. That is what retired
        `decode_from_options`, which existed only so that something with no dialog could
        reach these two statements.
        """
        values = _split(text)                                # :153
        n = len(values)                                      # :154
        self.kw = int(np.sqrt(n))                            # :155
        self.kh = self.kw                                    # :156
        n = self.kw * self.kh                                # :157
        self.kernel = [np.float32(0.0)] * n                  # :158
        for i in range(n):                                   # :159
            self.kernel[i] = np.float32(_parse_double(values[i]))               # :160
        if self.kw >= 3 and (self.kw & 1) == 1:              # :161
            lines = []                                       # :162-170
            i = 0
            for _y in range(self.kh):
                row = []
                for _x in range(self.kw):
                    row.append(_format_float(self.kernel[i]))
                    i += 1
                lines.append(" ".join(row))
            self.kernel_text = "\n".join(lines) + "\n"       # :171
            self.gd.get_text_area1().text = self.kernel_text  # :172
            return True                                      # :173
        self._error = ("Kernel must be square with odd width. "                 # :175
                       f"This one is {self.kw}x{self.kh}.")
        return False                                         # :176

    # ------------------------------------------------------------------ progress
    def set_n_passes(self, n_passes: int) -> None:
        """`setNPasses(int)`, Convolver.java:442-445 — and it **resets `pass` to 0**.

        `ExtendedPlugInFilter`'s contract: the runner says how many times `run` will be called
        before the first call. For an RGB image under `CONVERT_TO_FLOAT` that is 3, one per
        channel (`PlugInFilterRunner.java:59`), so the progress bar of a single RGB
        convolution is three thirds and not one whole.
        """
        self.n_passes = n_passes                             # :443
        self.pass_ = 0                                       # :444

    def show_progress(self, percent: float) -> None:
        """`showProgress(double)`, Convolver.java:447-450 — `(pass-1)/nPasses + percent/nPasses`.

        `pass` is incremented at `:251`, *inside* `convolveFloat` and only on the main thread,
        so the `-1` is what turns a 1-based counter into the fraction already finished. A
        parallelised run leaves it alone, which is why the bar does not go backwards when
        `PARALLELIZE_IMAGES` is set.
        """
        from pyfiji.ij1.ij import IJ

        percent = (self.pass_ - 1) / self.n_passes + percent / self.n_passes    # :448
        IJ.show_progress(percent)                            # :449

    # ------------------------------------------------------------- the two buttons
    #
    # ~~*"Four methods whose every path raises, so none of them carries `silent_arms`'
    # inline marker"*~~ — **all four are built as of
    # [#562](https://github.com/aseeber/PyFiji/issues/562)**, and the population that
    # comment put them in (#195's empty one: methods whose every path raises) has lost its
    # first four members by being paid rather than by being re-worded. What put them there
    # was never this class — `BUTTONS_ABSENT` named `ij.io.SaveDialog`, which #482 built
    # eighteen rows ago, and a `java.awt.Panel` of Buttons, which #553 made placeable and
    # #561 gave a listener seam. The one thing left was the widget the panel sits beside.
    def make_button_panel(self, gd):
        """`makeButtonPanel(GenericDialog)`, Convolver.java:181-191 — **built since #562.**

            Panel buttons = new Panel();
            buttons.setLayout(new FlowLayout(FlowLayout.CENTER, 5, 0));
            open = new Button("Open...");
            open.addActionListener(this);
            buttons.add(open);
            save = new Button("Save...");
            save.addActionListener(this);
            buttons.add(save);
            return buttons;

        Nine statements and the same shape as `Calibrator.makeButtonPanel:123-133`, which is
        this method character for character with a different javadoc — the two classes are
        the one *pair* of `addPanel` callers in ij1 whose panels are identical.

        **ij1's own javadoc on this method is wrong**: *"Creates a panel containing
        `Save...`, `Save...` and `Preview` buttons"*. Three buttons, one of them named
        twice, and the method builds two with neither name. Recorded because a transcription
        that trusted the comment over the body would have produced a third button.

        `FlowLayout(CENTER, 5, 0)` is the gap seven of ij1's nine Button panels use, and
        `panel_size` puts it at both ends as well as between — so this panel is fifteen
        pixels wider than its two buttons.

        **The call site is behind `!GraphicsEnvironment.isHeadless()`** (`:82-83`), which is
        the one guard in this class that decides whether a widget exists at all;
        `_is_headless` is where that is read and `show_dialog` is where it is taken.
        """
        return generic_dialog.new_panel(                      # :182-183, :186, :190
            [self._open_cell(), self._save_cell()],
            align=generic_dialog.CENTER, hgap=PANEL_HGAP, vgap=0)

    def _open_cell(self):
        """`:184-185` — the button and its listener, which ij1 writes as two statements.

        Separate from `make_button_panel` for `scale_dialog.ScaleDialog._unscale_cell`'s
        reason: `generic_dialog.new_button` will not build a button without an action, so the
        assignment into the field and the binding cannot come apart even by accident.

        The binding is a closure over **which** button this is, where ij1 has one listener
        and a `source==open` test at `:457`. `new_button`'s docstring is the ruling.
        """
        self.open_button = generic_dialog.new_button(         # :184-185
            OPEN_LABEL, lambda: self.action_performed(OPEN_WORD))         # :457
        return self.open_button

    def _save_cell(self):
        """`:188-189` — the second button, the second listener. See `_open_cell`."""
        self.save_button = generic_dialog.new_button(         # :188-189
            SAVE_LABEL, lambda: self.action_performed(SAVE_WORD))         # :455
        return self.save_button

    def save(self):
        """`save()`, Convolver.java:373-399 — **built since #562.**

            TextArea ta1 = gd.getTextArea1();
            ta1.selectAll();
            String text = ta1.getText();
            ta1.select(0, 0);
            if (text==null || text.length()==0) return;
            text += "\n";
            SaveDialog sd = new SaveDialog("Save as Text...", "kernel", ".txt");
            String name = sd.getFileName();
            if (name == null) return;
            String directory = sd.getDirectory();
            ... new PrintWriter(new BufferedOutputStream(new FileOutputStream(...))) ...
            IJ.wait(250);  // give system time to redraw ImageJ window
            pw.print(text);
            pw.close();

        **`selectAll()` then `select(0, 0)` is a flash and not a no-op**, and it is the one
        pair of statements here that PyFiji cannot reproduce: a `Cell` carries text and no
        selection, so the kernel is briefly highlighted in ij1 and is not here. Named rather
        than skipped silently because the sequence reads like dead code and is not —
        `Calibrator.save:401-406` writes the same four statements twice, once per column.

        **The trailing newline is appended to the file and not to the widget** (`:380`), so
        a kernel saved and re-opened comes back through `decodeKernel`'s newline arm whatever
        the widget held. That is the same normalisation `getNextText`'s `Convolve...` special
        case (`:1496-1498`) performs on a *recorded* kernel, from the other end.

        **The order of the two `SaveDialog` reads is ij1's and it matters under a macro**:
        `getFileName()` is called first and the `null` check is on it, so a cancelled dialog
        returns before `getDirectory()` is ever asked.

        `IJ.wait(250)` is transcribed. Its comment says *"give system time to redraw the
        ImageJ window"* and it is a quarter of a second of real sleep before every kernel is
        written; it is ij1's, it is observable as latency, and `tests/test_convolver.py`
        pays it.

        `catch (IOException e) { IJ.error("" + e); return; }` wraps the **stream
        construction only** (`:386-396`) — a write that fails after the stream opened is not
        caught on either side.
        """
        from pyfiji.ij1.ij import IJ

        ta1 = self.gd.get_text_area1()                        # :374
        # `:375` and `:377` — `selectAll()` and `select(0, 0)`. See the docstring.
        text = ta1.text                                       # :376
        if text is None or len(text) == 0:                    # :378
            return                                            # :379
        text += "\n"                                          # :380
        sd = SaveDialog(SAVE_TITLE, SAVE_DEFAULT_NAME, SAVE_EXTENSION)    # :381
        name = sd.get_file_name()                             # :382
        if name is None:                                      # :383
            return                                            # :384
        directory = sd.get_directory()                        # :385
        try:
            stream = open(directory + name, "w",           # :387-389
                             encoding=default_charset(), newline="")
        except OSError as exc:                                # :392
            IJ.error("" + str(exc))                           # :393
            return                                            # :394
        IJ.wait(250)                                          # :396
        with stream:
            stream.write(text)                                # :397
        # `:398`'s `pw.close()` is the `with` above.

    def open(self):
        """`open()`, Convolver.java:401-440 — **built since #562.**

            OpenDialog od = new OpenDialog("Open Kernel...", "");
            ... if (name==null) return; ...
            ImageProcessor ip = new TextReader().open(directory + name);
            if (ip==null) return;
            if ((width&1)!=1 || (height&1)!=1) { IJ.error("Convolver", ...); return; }
            ... two passes over the pixels ...
            gd.getTextArea1().setText(new String(sb));

        **Two passes over the same pixels and the first one decides the formatting of the
        second** (`:418-425`, `:426-436`): if every value is an integer the whole kernel is
        written with `IJ.d2s(v, 0)` and otherwise every value is written with Java's
        `""+float`. So one non-integer coefficient anywhere changes the spelling of all of
        them, and a 3x3 of `1 2 1 …` read from a file comes back `1 2 1` where the same
        kernel with a `0.5` in it comes back `1.0 2.0 1.0 … 0.5`.

        **The odd-size check is on the file and the error message has a typo in it** —
        *"Kernel must be have odd width and height"* — transcribed as ij1 spells it, because
        `IJ.error` stores `lastErrorMessage` and a test can read it.

        `TextReader.open(String)` is `text_reader.TextReader.open_path` here, and it answers
        a 2-D array rather than an `ImageProcessor` — `ij1/text_reader.py` is where that
        divergence is declared. `getPixelValue(x, y)` is therefore `ip[y, x]`, and the
        `(int)v != v` test is Java's cast-to-int truncation, which `int()` matches for the
        finite values a text file can hold.

        **`OpenDialog(title, "")` and not `OpenDialog(title)`**: the empty string takes the
        two-argument constructor's macro branch, which looks the title up as a key and then
        falls back to `path=`. So `Open Kernel...` is a macro-addressable file dialog and
        `ij1/open_dialog.py:281-287` is the arm.
        """
        from pyfiji.ij1.ij import IJ

        od = OpenDialog(OPEN_TITLE, "")                       # :402
        directory = od.get_directory()                        # :403
        name = od.get_file_name()                             # :404
        if name is None:                                      # :405
            return                                            # :406
        path = directory + name                               # :407
        tr = TextReader()                                     # :408
        ip = tr.open_path(path)                               # :409
        if ip is None:                                        # :410
            return                                            # :411
        height, width = ip.shape                              # :412-413
        if (width & 1) != 1 or (height & 1) != 1:             # :414
            IJ.error("Convolver", "Kernel must be have odd width and height")   # :415
            return                                            # :416
        integers = True                                       # :419
        for y in range(height):                               # :420
            for x in range(width):                            # :421
                v = float(ip[y, x])                           # :422
                if int(v) != v:                               # :423
                    integers = False                          # :424
        rows = []                                             # :418, :426-436
        for y in range(height):
            row = []
            for x in range(width):
                v = float(ip[y, x])                           # :430
                row.append(d2s(v, 0) if integers              # :432
                           else _format_float(np.float32(v)))  # :434
            rows.append(" ".join(row))                        # :429
        self.gd.get_text_area1().text = "\n".join(rows)        # :435-437

    def action_performed(self, which: str):
        """`actionPerformed(ActionEvent)`, Convolver.java:452-459 — **built since #562.**

            Object source = e.getSource();
            Recorder.disablePathRecording();
            if (source==save) save();
            else if (source==open) open();

        `which` is the closure's argument where ij1 reads `e.getSource()`, which is
        `generic_dialog.new_button`'s substitution and `batch_converter.action_performed`'s
        shape — the listener is one method here as it is there, so ij1's two-way `if` chain
        survives rather than being dissolved into the bindings.

        **`Recorder.disablePathRecording()` is the interesting statement and it is a named
        absence**: without it, the path the user picks in the file dialog is recorded into a
        macro that then cannot be replayed on another machine. PyFiji has no `Recorder`
        (`ij1/recorder.py` is the module and `RECORDER_ABSENT` is its sentence), so what is
        missing here is a *suppression* of a thing that does not happen — which is the one
        shape of absence that cannot be observed from outside, and is why it is a comment
        and not a raise.
        """
        # `:454` — `Recorder.disablePathRecording()`. See the docstring.
        if which == SAVE_WORD:                                # :455
            self.save()                                       # :456
        elif which == OPEN_WORD:                              # :457
            self.open()                                       # :458

    def _message(self, text: str) -> None:
        """`messageLabel.setText(...)` (`:134`, `:139`) — kept as the field the reference's
        `note` column grades, because the label it would be written into is on the widget this
        row waits for."""
        self._error = None
        self.message = text


# --------------------------------------------------------------------------
# `ij.util.Tools` and `java.lang`, as far as the two decoders reach
# --------------------------------------------------------------------------
def _split(text: str, delim: str = " \t\n\r"):
    """`Tools.split(String[, String])`, Tools.java:244-263.

    A `StringTokenizer` over a delimiter *set*, which is not `str.split`: consecutive
    delimiters collapse and leading and trailing ones produce no empty token. `split(s, "\\n")`
    has its own branch at `:251-252` (`splitLines`) and the decoders never take it — `:114`
    passes `"\\n"`, so they do — so both spellings are here and the default set is the one
    `:117`, `:124` and `:153` use.
    """
    if delim == "\n":
        return [line for line in text.split("\n")]           # :265-, splitLines
    out, token = [], []
    for ch in text:
        if ch in delim:
            if token:
                out.append("".join(token))
                token = []
        else:
            token.append(ch)
    if token:
        out.append("".join(token))
    return out


def _parse_double(s, default_value=float("nan")) -> float:
    """`Tools.parseDouble(String[, double])`, Tools.java:186-205.

    **The one-argument form defaults to `Double.NaN`** (`:203-204`) and the two-argument form
    to whatever it is given — which is the decoders' sharpest disagreement and the reason this
    function has the default it has rather than raising.

    `Double.parseDouble` accepts leading and trailing whitespace, a leading `+`, `Infinity`
    and `NaN`, and the hex form `0x1p3`; Python's `float()` accepts all but the last and
    accepts `1_0`, which Java does not. Neither difference is reachable from a kernel a
    `Tools.split` produced, and the underscore one is refused explicitly so it cannot become
    reachable quietly.
    """
    if s is None:                                            # :187-188
        return default_value
    try:
        if "_" in s:
            raise ValueError(s)
        return float(s)                                      # :190
    except ValueError:                                       # :191
        return default_value                                 # :192


def _format_float(value) -> str:
    """`sb.append(""+kernel[i++])` (`:166`) — a `float` through `Float.toString`.

    Java prints the shortest decimal that round-trips to the same `float`; Python's `repr`
    does the same for a `double`, so a `np.float32` has to be widened through its own repr
    rather than through `float()`. `1.0` prints `1.0` in both, which is every coefficient a
    kernel this decoder accepts has so far had.
    """
    text = repr(float(np.float32(value)))
    return text


def _is_headless() -> bool:
    """`GraphicsEnvironment.isHeadless()` (`Convolver.java:82`), and it is **false** here.

    PyFiji draws no windows and still models a display: `generic_dialog` computes AWT
    geometry against `docs/wayfinder/awt-peer-metrics.tsv`, which was measured on a machine
    with a screen, and every dialog row in this tree is graded against that. So the arm ij1
    takes on this desktop is the arm taken here, and `make_button_panel` is reached and
    refuses by name rather than being skipped into a false green.

    Unreachable from the row regardless — `:81` raises one line earlier — which is why it is
    a function rather than a constant: a reader who sees `False` inlined would have to work
    out whether the choice was made or defaulted.
    """
    return False


def _tap(pixels: np.ndarray, dy: int, dx: int, coefficient) -> np.ndarray:
    """One kernel tap: `pixels2[offset+u]*kernel[i]` widened for a `double` accumulator.

    **The multiply is `float`, and only the `+=` is `double`.** `sum` is declared `double` at
    `:252` and the two operands of `:286`/`:288` are both `float`, so Java's binary numeric
    promotion makes the *product* a `float` — rounded to 24 bits — and widens that to double
    for the addition. A transcription that widened the operands first computes the product in
    53 bits and is right up to the last bit of the answer, which is where it is wrong.

    Measured, not read: `frac3` is the only kernel in
    `docs/wayfinder/convolver-reference.tsv` whose coefficients are not exactly representable,
    and it was the only one that disagreed — always by one ulp, on `row32`'s `426bbbbb`
    against a widen-first `426bbbbc`. Every other kernel in the table is small integers, whose
    products are exact in both orders and cannot see the difference. That is the argument for
    the kernel being in the table at all.

    `tests/test_convolver.py` runs the substitution rather than asserting the rule, and the
    count it pins is **7 of `frac3`'s 9 rows** — the two that do not move are the impulses,
    where eight of the nine taps multiply a zero.
    """
    return (_replicated(pixels, dy, dx) * np.float32(coefficient)).astype(np.float64)


_ORIG_TAP = _tap


def _current_thread():
    """`Thread.currentThread()` (`:43`), kept as an identity `convolveFloat:250` compares.

    ij1 uses it for one test — *is this the thread `setup` ran on, or a preview thread?* —
    which decides whether `pass` is incremented and progress shown. PyFiji has no preview
    thread, so this is always the main thread and the comparison at `:250` is always true;
    named rather than dropped because a reader of `convolve_float` would otherwise not know
    the `pass_` increment is conditional in ij1.
    """
    import threading

    return threading.current_thread()


#: The one row, and it **runs** as of [#562](https://github.com/aseeber/PyFiji/issues/562).
#:
#: ~~*"**No `MENU_ROWS` and no `MENU_COMMAND`**, which is `ij1/calibrator.py`'s shape and is
#: required rather than chosen … The value is `generic_dialog.GenericDialog.TEXT_AREAS_ABSENT`
#: itself rather than a copy of its words … `Convolve...` is the **second** label here."*~~ —
#: the borrowing was the right arrangement and it is what let the sentence be struck in one
#: place: `MENU_GAPS` held the dialog class's own object, so retiring the widget retired the
#: entry here with no second spelling to find.
#:
#: **The ordinal in that comment was the part to distrust and it said so.** *"Read the count
#: off `command_survey --pane mechanism` and not off this comment"* — and by the time the
#: mechanism was paid the entry held **four** labels, not two: #561 re-filed
#: `Process ▸ Batch ▸ Macro... ` and `Virtual Stack...` onto it off `GenericDialog.addPanel`.
#: So the comment was right about the hazard, wrote a number anyway, and the number was
#: stale by two within eight tickets.
#:
#: **No `BUILT_LABELS`** — `executer.is_built`'s `built is None` fallthrough, for a module
#: that registers one label.
MENU_ROWS = {
    "Convolve...": "",                             # IJ_Props.txt:323
}

MENU_COMMAND = Convolver
