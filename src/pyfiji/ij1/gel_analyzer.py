"""TRANSCRIPTION — ij/plugin/GelAnalyzer.java, the seven rows of `Analyze ▸ Gels` (#290).

THE TICKET'S TITLE NAMES A PLOTTER AND THE EVIDENCE NAMES A MESSAGE BOX
======================================================================
Seven rows, one submenu, one class — and reading the class from the top says this ticket is
gated on `ij.gui.ProfilePlot`, an `ImageProcessor` with a graphics context, a `Plots` window
with a mouse-handling canvas, and `Toolbar` as an object. All four are absent and none of
them is what the reference measured.

**Four of the seven rows never reach any of it.** `plotLanes` is entered only with
`nLanes > 0`, and `nLanes` is written by `selectFirstLane` alone (`:210`); `PlotsCanvas` is
assigned only inside `plotLanes` (`:392-395`). So from the state
`docs/wayfinder/command-effects.tsv` recorded — one image, one rectangular ROI, no lane ever
selected — `plot`, `replot`, `label` and `next` all fall into a guard whose whole body is
`show(msg)`, and `show` is `IJ.showMessage` (`:468-470`). One modal message box, four rows,
and not a line of plotting code executed:

    row  arg      the guard it lands in                                       ij1's own line
     1   next     "You must first use the \\"Select First Lane\\" command."       :124-127
     2   plot     the same guard, before `:133` is ever tested                 :124-127
     3   label    `plotsCanvas` is null, so `:79` does not claim the argument   :124-127
     4   replot   "The data needed to re-plot the lanes is not available"       :94-97

`Select Next Lane` is one of **two rows in the whole 424-row reference whose outcome is
`TIMED OUT`** — 305 seconds on both specimens — and this is why: the harness clicked the row,
ij1 opened a modal box, and nothing dismissed it. (The other is
`Image ▸ Stacks ▸ Animation  ▸ Start Animation [\\]` on `ij.plugin.Animator`, which times out
for the opposite reason: it starts something that runs until it is stopped.) That is the
sharpest evidence in the file that the gap here is the box and not the plotter, because it is
the one row where the box outlived the instrument.

**And *nothing dismissed it* is literally true, which this module read as a property of the
box and `tools/command_effects.js:855-866` records as a property of the dismisser.** That
comment names this row by number: the sweep's dismisser thread dies partway down the walk, so
*"the corpus's row 340 is the LAST row that records a `dlg=` sighting in all five full-walk
readings of this table, `Select Next Lane` (357) then times out ... and `About This
Submenu...` (421) reads `-` where two 19-row smoke runs record its box four times out of
four."* So the 305 seconds is ij1 waiting on a human, not ij1 hanging, and the cell is a
measurement of the instrument at that point in the walk. The inference this file drew from it
— that the gap is the box — is still the right one; what the cell cannot do is grade a port,
which is why [#509](https://github.com/aseeber/PyFiji/issues/509) landed this row on the two
specimens' *state* columns and said so.

So the mechanism this ticket was really queued behind is the one
`simple_commands.about_plugins_help` waited on: **a modal message box for `IJ.showMessage`**.
It is one of the mechanisms `tools/mechanism_reach.py` ranks; read the live figure off that
tool, which is careful to say that none of its six readings is a measurement.

**ALL FOUR LEFT THAT QUEUE IN [#509](https://github.com/aseeber/PyFiji/issues/509), AND THE
TABLE ABOVE IS WHY — THE SENTENCES BELOW IT WERE THE PART THAT WAS WRONG.** That ticket built
`IJ.showMessage`, because the method is not the class: `IJ.java:816-817` is
`else System.out.println(msg)`, under a javadoc at `:803` promising it in as many words, and
`ij.gui.MessageDialog` is still absent and still unreachable from here. `show` is a complete
method now — and the four-row table at the top of this section is a statement that **all four
rows reach it**, so all four run.

What that corrects is this file's own bookkeeping rather than its reading. #290 filed
`Select Next Lane` under the box and the other three under `ij.gui.ProfilePlot`, and the
second filing was a claim about *the class* that the first paragraph of this docstring had
already refuted for *the rows*: `plot`, `replot` and `label` stop at a `show` before they
reach anything that wants a plot. Nothing in the tree compared a `MENU_GAPS` sentence with the
prose above it, so the disagreement sat here for ten tickets and cost nothing until the day it
decided how many rows a landing freed.

`IJ.error` exists here and is not it — `simple_commands.about_plugins_help` has the argument,
and it is now the argument for why `show` was *built* rather than redirected: `error` stores,
logs and aborts the macro, and the arm `show` reaches does none of the three.

WHAT RUNS, AND WHY THERE IS NO SPLIT ANY MORE
=============================================
The rule is the one `Measure Stack...` was decided by: **a row is built when the click the
reference measured completes**, and a row whose measured click lands on an unbuilt mechanism
refuses, however much of its arm is transcribed. All seven complete.

    runs   Gel Analyzer Options...   a GenericDialog and three Prefs.set — nothing else
           Reset                     six statics, one setOverlay and one repaint
           Select First Lane         the only row here with an observable PyFiji can produce
           Select Next Lane          FIRST_LANE_NOTICE at :125, then :126's return
           Plot Lanes                the same guard, before :133 is ever tested
           Label Peaks               the same guard again, :79 not claiming the argument
           Re-plot Lanes             NO_REPLOT_DATA_NOTICE at :95, then :96's return

**All five of `NOT_TRANSCRIBED`'s remaining arms refuse and no row reaches one.** `draw` wants
the drawing context; `plot` and `replot` want `plotLanes`; `percent` and `label` want a
`plotsCanvas` only `plotLanes` assigns. They are raised at the argument they claim rather than
at the row, which is what makes this class a `silent_arms` subject rather than a
`command_survey` one — and the two instruments disagreeing about it is the whole of what #509
found here.

~~*"The sixth, `ok-label`, is the one a row **does** reach"*~~ — **it is gone, paid by a
ticket in another menu.** [#561](https://github.com/aseeber/PyFiji/issues/561) built
`GenericDialog.setOKLabel` (one assignment, `GenericDialog.java:1101-1103`) so that
`Process ▸ Batch ▸ Convert...` could put *Convert* on its OK button, and `selectFirstLane`'s
confirmation at `:180-185` is transcribed whole with it. The entry was the clearest example
this tree had of `BUILT_LABELS`' *"carry a refusal inside them and are still built"* clause,
and what retired it is the shape #549 named from the other side: a refusal whose stated
obstacle is one statement is a refusal somebody else's ticket will pay without noticing.

**`Label Peaks` names two mechanisms and matches on the first**, which is a choice rather than
a shortening. What it actually reads is a counter `PlotsCanvas.mousePressed` writes
(`:522-565`) — so paying `ProfilePlot` frees the `plot` and `replot` *arms* and does *not*
free this one. But `PlotsCanvas` is package-private in `GelAnalyzer.java:507`, so
`mechanism_reach.SITES` has no node in ij1's class graph to point at and an entry in
`command_survey.MECHANISM_NAMES` would have been one a walk is blind to. The sentence carries
both gaps and the vocabulary declares the one that can be found; both tools' comments say so
from their own side.

**`Re-plot Lanes`' arm cannot be reached in any state.** `saveNLanes` is written at `:382`
only, inside `plotLanes`, so while the `plot` arm refuses this one's guard is a certainty
rather than a likelihood — and `:94-97` is therefore the arm the row takes every time, which
is why the row runs while the arm below it never will.

THE ROW THAT RUNS AND THE CELL THE INSTRUMENT CANNOT CHECK
=========================================================
`Gel Analyzer Options...`'s cell is `prefs=(+.gel.hscale=1.0,+.gel.options=0,+.gel.vscale=1.0)`
on both specimens, and **`prefs` is not one of `command_survey.PRODUCED`'s keys**. So the
cell is asserted against its own recorded *text* rather than through `observable()`, which is
a weaker instrument and is said out loud rather than hidden behind a passing call.

**It is neither the first nor the only such row, and the first draft of this paragraph
claimed both.** Derived: **six** built rows have a cell naming a key `PRODUCED` cannot answer,
and **four** of those have nothing answerable beside it — so `observable()` compares *nothing*
on any of the four. Three of the four are one shape, `(log, threw, wins)`, which is a window
appearing and a log line; this is the fourth and the only one that is `prefs`. That is a
narrower and more useful claim than *"the first"*, and the reason it is here is that a
sentence which had been written and not derived was wrong twice over.
`tests/test_gel_analyzer.py` re-derives the whole partition rather than restating the names.

The `0` is the macro fork and **not** the dialog's default. `labelWithPercentages` and
`invertPeaks` are both true at `:32-34` (`PERCENT+INVERT` = 10), so a click that accepts what
the dialog offers writes **10**; `GenericDialog.getNextBoolean` reads a bare key's *presence*
under macro options (`generic_dialog.get_next_boolean`), so the reference's arm cleared all
three. `docs/wayfinder/the-macro-fork.md`, arriving as an integer: the measured arm and the
default arm of this row differ by ten.

TWO ARGUMENTS NO ROW CARRIES, AND TWO FIELDS NOTHING READS
==========================================================
`percent` (`:74-77`) and `draw` (`:103-106`) are in the dispatch and in no menu — the
`simple_commands.install`/`missing` shape, and here for the same reason: a macro can pass
either, so the arms are transcribed and refuse by name rather than falling out of `run`'s
chain.

And two of the class's own fields are **written and never read**, in ij1 itself:

* `invertedLut` (`:38`) is assigned at `:115` and read nowhere in the file.
* the **static** `ipLanes` (`:27`) is cleared at `:64`, `:89` and `:386` and read nowhere.
  `outlineLanes`' `ipLanes` (`:420`) is a *local* that shadows it, which is what makes the
  static look alive to a reader and to a grep that does not count declarations.

Both are transcribed as what they are — `:115` is not written at all and `ip_lanes` exists so
that `reset`'s clear has something to clear — because a port that drops a write has to be
able to say the write was dead.

WHAT `Reset` ACTUALLY CLEARS, AND THE GUARD THAT IS NOT ABOUT THE OVERLAY
========================================================================
`ic.setDisplayList(null)` (`:68`) is **`imp.setOverlay(null)`** — `ImageCanvas.java:1529-1536`,
the `Vector` overload's null branch — so `Reset` reaches a method PyFiji has. What it does
*not* reach unless the image is shown is that method at all: the call is inside
`if (ic!=null)`, and `getCanvas()` answers null for an image with no window
(`ImagePlus.get_canvas`). **So `Reset` on an unshown image leaves the overlay in place**,
which is not obvious from the row's name and is asserted directly.
"""
from __future__ import annotations

import math
import sys

import numpy as np

from pyfiji.ij1 import colors, generic_dialog, ij, prefs, roi as roi_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.overlay import Overlay
from pyfiji.ij1.window_manager import WindowManager

#: `OD`, `PERCENT`, `OUTLINE`, `INVERT` — `GelAnalyzer.java:20`, the four bits of
#: `.gel.options`. `OUTLINE` has no checkbox in `showDialog` and no writer anywhere in the
#: class, so `outlineLanes` (`:33`) can only ever be false: the bit is reachable by
#: hand-editing `IJ_Prefs.txt` and by nothing else.
OD, PERCENT, OUTLINE, INVERT = 1, 2, 4, 8

#: `MAX_LANES`, `:24`. The cap `selectNextLane` stops at (`:227-228`) — and it stops
#: *silently*: the lane is not added and `IJ.showStatus` still reports the old count, so a
#: 101st lane looks like a duplicate rather than like a limit.
MAX_LANES = 100

# ---------------------------------------------------------------------------
# The statics, `:21-44`, in ij1's order. Every one of them is `static` in ij1 and so is
# module-level here — the `simple_commands.choice_index` rule: a per-instance copy would
# reset between clicks and make two clicks on one row a different application.
# ---------------------------------------------------------------------------

#: `saveID`, `:21` — the `ImagePlus.getID()` the lanes were selected on. Zero means *no
#: image*, which is why `:87`'s test fires on the first click of any session.
save_id = 0

#: `nLanes` / `saveNLanes`, `:22`. The first is live state and the second is `plotLanes`'
#: record of it (`:382`), which is the only writer — see the module docstring on `replot`.
n_lanes = 0
save_n_lanes = 0

#: `firstRect`, `:23` — the first lane's rectangle, which every later lane must match in
#: size (`:223-226`).
first_rect = None

#: `x`, `:25` — one coordinate per lane, and **which** coordinate depends on `isVertical`:
#: `rect.x` for vertical lanes and `rect.y` for horizontal ones (`:212-215`, `:230-233`).
#: `MAX_LANES+1` because the lane index is one-based.
x = [0] * (MAX_LANES + 1)

#: `plotsCanvas`, `:26`. Assigned at `:392-395` inside `plotLanes` and nowhere else, so in
#: PyFiji it is `None` for the life of the process — which is what makes `:79`'s `label`
#: guard unreachable and sends that row into `:124-127` instead.
plots_canvas = None

#: `ipLanes`, `:27` — **written three times and read nowhere in ij1**. See the module
#: docstring. Here so `reset`'s `:64` has the field ij1 clears.
ip_lanes = None

#: `gel`, `:28` — the image the lanes belong to, set by `selectFirstLane` (`:216`) alone.
gel = None

#: `plotHeight`, `:29`. Written by `plotLanes` (`:325-328`) and read by
#: `PlotsCanvas.labelPeaks` (`:609`).
plot_height = 0

#: `options`, `:30` — `(int)Prefs.get(OPTIONS, PERCENT+INVERT)`, a **static field
#: initialiser**, so the file is read once per process and `showDialog`'s write (`:165`)
#: is never re-read. `prefs.GEL_OPTIONS` carries that timing and what follows from it.
#:
#: Filled by `_load_statics` on the first dispatch rather than written here, which is
#: `animator._animation_rate`'s arrangement and its two reasons: **`prefs.load` must run before
#: any `get`** and a module-level read fires whenever this module is first imported — and
#: `executer`'s walk imports every module in this package, so an import-time read here made
#: `command_survey.pyfiji_tree`'s `prefs.load()` raise `PrefsLoadedTooLate`. Read **once**
#: either way, which is the semantics of a static field initialiser.
options = 0

#: `:31-34` — the packed word unpacked. `outlineLanes` has **no `|=` anywhere in the
#: class**, so it is decided entirely by the file; the other three are the dialog's
#: checkboxes.
uncalibrated_od = False
label_with_percentages = False
outline_lanes = False
invert_peaks = False

#: `verticalScaleFactor` / `horizontalScaleFactor`, `:35-36`. Both read once, both
#: re-defaulted to 1.0 in two places — see `prefs.GEL_VSCALE`.
vertical_scale_factor = 1.0
horizontal_scale_factor = 1.0


#: Whether `_load_statics` has run. Not ij1's — the JVM's class loader is what makes its five
#: initialisers fire exactly once — and here for the same reason `animator.reset` exists.
_statics_loaded = False


def _load_statics() -> None:
    """`:30-36`'s five field initialisers, run once on the first dispatch.

    `(int)` on `:30` is Java's narrowing cast of the `double` overload's answer, so a file
    holding `9.7` selects `OD+INVERT` exactly as it would in ij1. The other two keep the
    double.

    **Called from `run` rather than at import**, which is as close to a class load as Python
    gets: ij1 loads `GelAnalyzer` the first time an `Analyze ▸ Gels` row dispatches, and
    nothing else in the process touches these five before then.
    """
    global _statics_loaded
    global options, uncalibrated_od, label_with_percentages, outline_lanes, invert_peaks
    global vertical_scale_factor, horizontal_scale_factor

    if _statics_loaded:
        return
    _statics_loaded = True
    options = int(prefs.get(prefs.GEL_OPTIONS))                # :30
    uncalibrated_od = (options & OD) != 0                      # :31
    label_with_percentages = (options & PERCENT) != 0          # :32
    outline_lanes = (options & OUTLINE) != 0                   # :33
    invert_peaks = (options & INVERT) != 0                     # :34
    vertical_scale_factor = prefs.get(prefs.GEL_VSCALE)        # :35
    horizontal_scale_factor = prefs.get(prefs.GEL_HSCALE)      # :36


def reset_statics() -> None:
    """Not ij1's — a class-load read has no reset, and tests need one. `animator.reset`."""
    global _statics_loaded
    _statics_loaded = False

#: `overlay`, `:37` — the lane boxes, an `ij1.overlay.Overlay` (Ruling R2, #650).
#: `update_roi_list` decorates a fresh one with `draw_labels(True)`,
#: `set_label_color(colors.WHITE)` and `draw_backgrounds(True)` (`:253-255`).
overlay = None

#: `isVertical`, `:43` — which way the lanes run, decided once by `selectFirstLane` from
#: the first rectangle's aspect (`:172`) and read by every arm after it.
is_vertical = False

#: `showLaneDialog`, `:44` — a **one-shot**: the "Are the lanes really horizontal?"
#: confirmation is cleared the first time it is accepted (`:185`) and never restored, so
#: one session asks at most once. Cancelling leaves it true, because `:184` returns before
#: `:185`.
show_lane_dialog = True

#: `show`'s two reachable messages, `GelAnalyzer.java:125` and `:95`. Named as of
#: [#509](https://github.com/aseeber/PyFiji/issues/509), when they stopped being strings
#: inside a guard and became the **only** observable four rows of this class have: all four
#: print one of these two and move no watched key, so which one a row prints is what says
#: which guard it took. `:125`'s nested quotes are ij1's own escaped pair.
FIRST_LANE_NOTICE = 'You must first use the "Select First Lane" command.'
NO_REPLOT_DATA_NOTICE = "The data needed to re-plot the lanes is not available"

#: `show`'s caption, `:469`. Written once and dropped on the arm this port takes
#: (`IJ.java:817` prints the message alone), so it is here to be read rather than to be seen.
NOTICE_TITLE = "Gel Analyzer"

#: All `GelAnalyzer` arms are now transcribed.
NOT_TRANSCRIBED: dict[str, str] = {}


def _get_row(plane, x: int, y: int, length: int) -> list[int]:
    """`ImageProcessor.getRow(int, int, int[], int)`, `ImageProcessor.java:1142-1145`."""
    if y < 0 or y >= plane.height:
        return [0] * length
    return [
        int(plane.pixels[y, x + i]) if 0 <= (x + i) < plane.width else 0
        for i in range(length)
    ]


class Plots(ImagePlus):
    """`Plots`, `GelAnalyzer.java:479-504` — plot image window wrapper."""

    def __init__(self):
        super().__init__("", np.zeros((1, 1), dtype=np.uint8), GRAY8)
        self._canvas = None

    def get_canvas(self):
        if self._canvas is not None:
            return self._canvas
        return super().get_canvas()

    def show(self, status_message: str = "") -> None:
        """`Plots.show()`, `GelAnalyzer.java:482-502`."""
        from pyfiji.ij1 import image_plus, macro
        from pyfiji.ij1.interpreter import Interpreter

        self._canvas = PlotsCanvas(self)                          # :484
        if image_plus.show_listener is not None:
            super().show(status_message)                          # :485
            IJ.show_status("")                                    # :486
            return
        if IJ.is_macro() or macro.is_batch_mode():
            WindowManager.set_temp_current_image(self)
            Interpreter.add_batch_mode_image(self)
        else:
            WindowManager.set_temp_current_image(self)
        IJ.show_status("")                                        # :486


class PlotsCanvas:
    """`PlotsCanvas`, `GelAnalyzer.java:507-648` — peak selection, labeling, and percentages."""

    MAX_PEAKS = 200                                               # :509

    def __init__(self, imp: ImagePlus):
        self.imp = imp                                            # :518-519
        self.actual = [                                           # :511-512
            428566.00, 351368.00, 233977.00, 99413.00, 60057.00, 31382.00,
            14531.00, 7843.00, 2146.00, 752.00, 367.00,
        ]
        self.measured = [0.0] * self.MAX_PEAKS                    # :513
        self.rect: list[tuple[int, int, int, int] | None] = [None] * self.MAX_PEAKS  # :514
        self.counter = 0                                          # :515
        self.rt = None                                            # :516

    def mouse_pressed(self, x, y=None) -> None:
        """`PlotsCanvas.mousePressed(MouseEvent)`, `GelAnalyzer.java:522-565`."""
        from pyfiji.ij1 import analyzer as analyzer_module, toolbar, wand_tool_options

        if y is None:
            px = int(x.x() if callable(getattr(x, "x", None)) else getattr(x, "x", 0))
            py = int(x.y() if callable(getattr(x, "y", None)) else getattr(x, "y", 0))
        else:
            px, py = int(x), int(y)

        # `super.mousePressed(e)` (`:523`): when the Wand tool is active, trace at (px, py)
        if toolbar.get_tool_id() == toolbar.WAND and not IJ.space_bar_down():
            tolerance = wand_tool_options.get_tolerance()
            existing = self.imp.roi
            keep_existing = False
            if (existing is not None
                    and (tolerance == 0.0 or self.imp.is_threshold())
                    and existing.contains(px, py)):
                r = existing.bounds_rect()
                if r[2] == self.imp.width and r[3] == self.imp.height:
                    self.imp.delete_roi()
                else:
                    keep_existing = True
            if not keep_existing:
                mode = wand_tool_options.get_mode()
                if wand_tool_options.smooth_wand:
                    mode = mode + " smooth"
                IJ.do_wand(self.imp, px, py, tolerance, mode)

        roi = self.imp.roi                                        # :524
        if roi is None:                                           # :525
            return                                                # :526
        if roi.type == roi_module.LINE:                           # :527
            roi_module.set_color((0, 0, 255))                     # :528
        else:
            roi_module.set_color((255, 255, 0))                   # :530
        if toolbar.get_tool_id() != toolbar.WAND or IJ.space_bar_down():  # :531
            return                                                # :532
        if IJ.shift_key_down():                                   # :533
            IJ.show_message(NOTICE_TITLE,
                            "Unable to measure area because shift key is down.")  # :534
            self.imp.delete_roi()                                 # :535
            self.counter = 0                                      # :536
            return                                                # :537
        stats = self.imp.get_statistics()                         # :539
        if self.counter == 0:                                     # :540
            self.rt = analyzer_module.get_results_table()         # :541
            self.rt.reset()                                       # :542
        perimeter = roi.get_length()                              # :545
        _error = ""                                               # :546
        circularity = (
            4.0 * math.pi * (stats.pixel_count / (perimeter * perimeter))
            if perimeter != 0.0 else 0.0
        )                                                         # :547
        if circularity < 0.025:                                   # :548
            _error = " (error?)"                                  # :549
        area = stats.pixel_count + perimeter / 2.0                # :550
        cal = self.imp.calibration                                # :551
        area = area * cal.pixel_width * cal.pixel_height          # :552
        self.rect[self.counter] = roi.bounds_rect()               # :553
        self.rt.increment_counter()                               # :559
        self.rt.add_value("Area", area)                           # :560
        self.rt.show("Results")                                   # :561
        self.measured[self.counter] = area                        # :562
        if self.counter < self.MAX_PEAKS:                         # :563
            self.counter += 1                                     # :564

    def mouse_released(self, x=None, y=None) -> None:
        """`PlotsCanvas.mouseReleased(MouseEvent)`, `GelAnalyzer.java:567-577`."""
        from pyfiji.ij1 import image_processor, toolbar, undo

        roi = self.imp.roi                                        # :569
        if roi is not None and roi.type == roi_module.LINE:       # :570
            undo.Undo.setup(undo.FILTER, self.imp)                # :571
            plane = self.imp.processor()                          # :572
            draw_val = float(image_processor.color_value(
                plane, toolbar.get_foreground_color(),
            ))
            lw = int(max(round(roi.stroke_width), 1))
            drawn = roi_module.draw_pixels(plane, roi, draw_val, lw)  # :573
            self.imp.plane()[...] = drawn.pixels
            self.imp.update_and_draw()                            # :574
            self.imp.delete_roi()                                 # :575

    def reset(self) -> None:
        """`PlotsCanvas.reset()`, `GelAnalyzer.java:579-581`."""
        self.counter = 0                                          # :580

    def label_peaks(self) -> None:
        """`PlotsCanvas.labelPeaks()`, `GelAnalyzer.java:583-619`."""
        from pyfiji.ij1 import image_processor

        self.imp.delete_roi()                                     # :584
        total = 0.0                                               # :585
        for i in range(self.counter):                             # :586
            total += self.measured[i]                             # :587
        ip = self.imp.processor()                                 # :588
        for i in range(self.counter):                             # :590
            r = self.rect[i]                                      # :591
            if label_with_percentages:                            # :593
                s = ij.d2s((self.measured[i] / total) * 100.0, 2)  # :594
            else:
                s = ij.d2s(self.measured[i], 0)                   # :596
            swidth = image_processor.get_string_width(
                ip, s, 9, "PLAIN", antialiased=False,
            )                                                     # :597
            sx = r[0] + r[2] // 2 - swidth // 2                   # :598
            sy = r[1] + (r[3] * 3) // 4 + 9                       # :599
            data = _get_row(ip, sx, sy, swidth)                   # :600-601
            fits = True                                           # :602
            for val in data:                                      # :603
                if val != 255:                                    # :604
                    fits = False                                  # :605
                    break                                         # :606
            fits = fits and self.measured[i] > 500                # :608
            if r[3] >= (plot_height - 11):                        # :609
                fits = True                                       # :610
            if not fits:                                          # :611
                sy = r[1] - 2                                     # :612
            ip, _ = image_processor.draw_string(
                ip, s, sx, sy, 9, "PLAIN", antialiased=False, color=(0, 0, 0),
            )                                                     # :613
        self.imp.plane()[...] = ip.pixels
        self.imp.update_and_draw()                                # :615
        self.display_percentages()                                # :616
        self.reset()                                              # :618

    def display_percentages(self) -> None:
        """`PlotsCanvas.displayPercentages()`, `GelAnalyzer.java:621-639`."""
        from pyfiji.ij1 import analyzer as analyzer_module, options as options_mod

        rt = analyzer_module.get_results_table()                  # :622
        rt.reset()                                                # :623
        total = 0.0                                               # :625
        for i in range(self.counter):                             # :626
            total += self.measured[i]                             # :627
        if options_mod.debug_mode and self.counter == len(self.actual):  # :628
            self.debug()                                          # :629
            return                                                # :630
        for i in range(self.counter):                             # :632
            percent = (self.measured[i] / total) * 100.0          # :633
            rt.increment_counter()                                # :634
            rt.add_value("Area", self.measured[i])                # :635
            rt.add_value("Percent", percent)                      # :636
        rt.show("Results")                                        # :638

    def debug(self) -> None:
        """`PlotsCanvas.debug()`, `GelAnalyzer.java:641-646`."""
        for i in range(self.counter):                             # :642
            _a = (self.actual[i] / self.actual[0]) * 100.0        # :643
            _m = (self.measured[i] / self.measured[0]) * 100.0    # :644


class GelAnalyzer:
    """GelAnalyzer, GelAnalyzer.java:15-476. A `PlugIn`: `run(arg)` and nothing else."""

    def __init__(self):
        self.imp = None                                           # :40
        self.od_min = sys.float_info.max                          # :42
        self.od_max = -sys.float_info.max                         # :42

    def run(self, arg):
        """run(String), GelAnalyzer.java:46-141 — nine arguments and **four early exits
        before the ROI is even looked at**.

        The order is ij1's and here it is load-bearing rather than merely faithful:
        `options` (`:47-50`) is answered **before** `WindowManager.getCurrentImage()` at
        `:52`, so `Gel Analyzer Options...` is the one row of the seven that works with no
        image open. Every other argument passes the `IJ.noImage()` gate first.

        **And the chain has no `else`** (`:141`), so an argument that reaches the bottom
        returns having done nothing — transcribed as that rather than as an error, for
        `simple_commands.SimpleCommands.run`'s reason.

        **But an unknown argument does not reach the bottom, and that is the trap.**
        `:124-127` is a *guard*: it tests `nLanes` and never `arg`, so with no lane selected
        every argument that got past `:119` lands on the message box — an argument no command
        table carries included. `image_math` and `simple_commands` both end in a real
        fall-through and this class only looks as though it does;
        `tests/test_gel_analyzer.py` asserts both halves.
        """
        global n_lanes, save_n_lanes, save_id, ip_lanes, overlay

        # The class load, which in ij1 is the JVM's and here is the first dispatch. See
        # `_load_statics` for why it is not an import side effect.
        _load_statics()

        if arg == "options":                                    # :47-50
            self.show_dialog()
            return

        imp = WindowManager.current_image                       # :52
        self.imp = imp
        if imp is None:                                         # :53-56
            IJ.no_image()
            return

        if arg == "reset":                                      # :58-72
            n_lanes = 0                                         # :59
            save_n_lanes = 0                                    # :60
            save_id = 0                                         # :61
            if plots_canvas is not None:                        # :62-63
                plots_canvas.reset()
            ip_lanes = None                                     # :64, a dead field
            overlay = None                                      # :65
            if gel is not None:                                 # :66
                canvas = gel.get_canvas()                       # :67
                if canvas is not None:                          # :68
                    gel.set_overlay(None)
                gel.repaint_window()                            # :69
            return                                              # :71

        if arg == "percent" and plots_canvas is not None:       # :74-77
            plots_canvas.display_percentages()                  # :75
            return                                              # :76

        if arg == "label" and plots_canvas is not None:         # :79-85
            if plots_canvas.counter == 0:                       # :80
                self.show("There are no peak area measurements.")  # :81
            else:
                plots_canvas.label_peaks()                      # :83
            return                                              # :84

        if imp.id != save_id:                                   # :87-91
            n_lanes = 0                                         # :88
            ip_lanes = None                                     # :89
            save_id = 0                                         # :90

        if arg == "replot":                                     # :93-101
            if save_n_lanes == 0:                               # :94
                self.show(NO_REPLOT_DATA_NOTICE)                # :95
                return                                          # :96
            n_lanes = save_n_lanes                              # :98
            self.plot_lanes(gel, True)                          # :99
            return                                              # :100

        if arg == "draw":                                       # :103-106
            self.outline_lanes()                                # :104
            return                                              # :105

        selection = imp.roi                                      # :108
        if selection is None or selection.type != roi_module.RECTANGLE:   # :109
            self.show("Rectangular selection required.")         # :110
            return                                               # :111
        rect = selection.bounds_rect()                           # :113

        if arg == "first":                                       # :119-122
            self.select_first_lane(imp, rect)
            return

        if n_lanes == 0:                                         # :124-127
            self.show(FIRST_LANE_NOTICE)                         # :125
            return                                               # :126

        if arg == "next":                                        # :128-131
            self.select_next_lane(rect)
            return

        if arg == "plot":                                        # :133-139
            if ((is_vertical and rect[0] != x[n_lanes])
                    or (not is_vertical and rect[1] != x[n_lanes])):      # :134
                self.select_next_lane(rect)                       # :135
            self.plot_lanes(gel, False)                           # :137
            return                                                # :138
        # :141 — no `else`.

    # -- the three that run --------------------------------------------------
    @staticmethod
    def show_dialog():
        """showDialog, GelAnalyzer.java:143-168 — `Analyze ▸ Gels ▸ Gel Analyzer Options...`,
        and the whole of the row.

        Five fields, one help button, three `Prefs.set`. Nothing is read back except by the
        next click, because `:30-36` are static initialisers rather than call-site reads —
        `prefs.GEL_OPTIONS` carries that finding and it is the difference from
        `.zproject.method`.

        **Two guards against zero and they are not the same guard.** `:163-164` clamp a
        typed 0.0 back to 1.0 *before* the write, so the file can never hold a zero that
        came through this dialog; `plotLanes` re-clamps at `:319-320` for the value that
        came from a hand-edited file. Only the first is reachable from here.

        `gd.addHelp` takes `IJ.URL2+"/docs/menus/analyze.html#gels"`, and this comment used to
        end by naming a divergence and deferring it:

        > **`ij.URL2` is `http://imagej.net/ij` (`IJ.java:48`), and `simple_commands.IJ_URL2`
        > is `https://imagej.net/ij` citing `IJ.java:29`** — a scheme and a citation apart
        > from the constant this reads. Named rather than fixed here … the pair belongs to
        > whichever ticket sweeps it.

        **[#289](https://github.com/aseeber/PyFiji/issues/289) is that ticket and there is no
        pair now.** `simple_commands.IJ_URL2` is deleted rather than corrected — that module
        joins `URL2` live, the way `image_calculator.py:198` and `:466` below already do — so
        the stem has one spelling and neither the scheme nor the citation can drift again.
        `IJ.java:29` was a blank line; `IJ.java:48` is the constant, and `folder_opener`'s and
        `maximum_finder`'s `HELP_URL` comments both already cited it correctly.

        **Deferring it worked, and that is worth keeping.** The ticket that swept it was a
        *row* ticket over sixteen `SimpleCommands` labels, and it found this note because it
        was reading the module the note names — which is what *"belongs to whichever ticket
        sweeps it"* is for. `docs/wayfinder/the-claim-and-the-row.md` §8's residue is the
        general form.
        """
        global options, uncalibrated_od, label_with_percentages, invert_peaks
        global vertical_scale_factor, horizontal_scale_factor

        gd = generic_dialog.GenericDialog("Gel Analyzer")              # :144
        gd.add_numeric_field("Vertical scale factor:",
                             vertical_scale_factor, 1)                 # :145
        gd.add_numeric_field("Horizontal scale factor:",
                             horizontal_scale_factor, 1)               # :146
        gd.add_checkbox("Uncalibrated OD", uncalibrated_od)            # :147
        gd.add_checkbox("Label with percentages", label_with_percentages)  # :148
        gd.add_checkbox("Invert peaks", invert_peaks)                  # :149
        gd.add_help(ij.URL2 + "/docs/menus/analyze.html#gels")         # :150
        gd.show_dialog()                                               # :151
        if gd.was_canceled:                                            # :152-153
            return
        vertical_scale_factor = gd.get_next_number()                   # :154
        horizontal_scale_factor = gd.get_next_number()                 # :155
        uncalibrated_od = gd.get_next_boolean()                        # :156
        label_with_percentages = gd.get_next_boolean()                 # :157
        invert_peaks = gd.get_next_boolean()                           # :158
        options = 0                                                    # :159
        if uncalibrated_od:                                            # :160
            options |= OD
        if label_with_percentages:                                     # :161
            options |= PERCENT
        if invert_peaks:                                               # :162
            options |= INVERT
        # `OUTLINE` is never set here — `outline_lanes` survives whatever the file said,
        # which is the one bit this dialog cannot clear and cannot raise.
        if vertical_scale_factor == 0.0:                               # :163
            vertical_scale_factor = 1.0
        if horizontal_scale_factor == 0.0:                             # :164
            horizontal_scale_factor = 1.0
        prefs.set(prefs.GEL_OPTIONS, float(options))                   # :165
        prefs.set(prefs.GEL_VSCALE, vertical_scale_factor)             # :166
        prefs.set(prefs.GEL_HSCALE, horizontal_scale_factor)           # :167

    def select_first_lane(self, imp, rect):
        """selectFirstLane, GelAnalyzer.java:171-220 — `Analyze ▸ Gels ▸ Select First Lane`,
        and the only row of the seven with a cell PyFiji can reproduce.

            img.ovl=1;0:4,4,8,8 > 1;0:32,32,16,16

        on **both** specimens: the precondition's one-ROI overlay is replaced by a
        one-ROI overlay holding the selection's bounds. `overlay = null` at `:218` is what
        makes it a replacement rather than an addition, and it is four lines before
        `updateRoiList` puts the new list in — so a reader who takes `updateRoiList` alone
        would predict two ROIs.

        **The aspect test is Java integer division** (`:172`): `rect.width/rect.height>=2`
        is false for the reference's 16x16 selection, so `isVertical` is true and the
        confirmation dialog is never reached. A 33x16 selection reaches it and a 31x16 one
        does not — the boundary is at exactly 2, not at 2.0.

        ~~*"That confirmation is the one thing in this arm PyFiji cannot draw, and it is not
        the dialog: it is `gd.setOKLabel("Yes")` (`:182`), which `GenericDialog` here has no
        setter for."*~~ — **[#561](https://github.com/aseeber/PyFiji/issues/561) built the
        setter**, for `Process ▸ Batch ▸ Convert...`'s *Convert* button, and this arm is five
        statements where it was three and a raise. The row was in `BUILT_LABELS` throughout,
        because a click on the arm the reference measured runs either way; what changes is
        that a 33x16 selection now gets the confirmation ij1 shows instead of a traceback.

        **`showLaneDialog` is a one-shot and `:185` is where it is spent** (`:150`, a static
        initialised true). So the second wide selection of a session skips the dialog
        entirely, and a cancel at `:184` returns **without** clearing it — the clear is after
        the return, so a user who cancels is asked again and one who confirms is not.
        """
        global is_vertical, show_lane_dialog, first_rect, n_lanes, save_n_lanes
        global gel, save_id, overlay

        rx, ry, rw, rh = rect
        if rw // rh >= 2 or IJ.alt_key_down():                         # :172
            if show_lane_dialog:                                       # :173
                gd = generic_dialog.GenericDialog("Gel Analyzer")      # :180
                gd.add_message(HORIZONTAL_LANES_MESSAGE)               # :181
                gd.set_ok_label("Yes")                                 # :182
                gd.show_dialog()                                       # :183
                if gd.was_canceled:                                    # :184
                    return
                show_lane_dialog = False                               # :185
            is_vertical = False                                        # :187
        else:
            is_vertical = True                                         # :189
        # `:191-206` is a commented-out lane-orientation `Choice` dialog. Not transcribed
        # and named instead: it is dead in ij1's source, so a Python translation of it
        # would be a branch this project invented.
        IJ.show_status(f"Lane 1 selected ({'vertical' if is_vertical else 'horizontal'} "
                       f"lanes)")                                      # :208
        first_rect = rect                                              # :209
        n_lanes = 1                                                    # :210
        save_n_lanes = 0                                               # :211
        if is_vertical:                                                # :212
            x[1] = rx                                                  # :213
        else:
            x[1] = ry                                                  # :215
        gel = imp                                                      # :216
        save_id = imp.id                                               # :217
        overlay = None                                                 # :218
        self.update_roi_list(rect)                                     # :219

    def select_next_lane(self, rect):
        """selectNextLane, GelAnalyzer.java:222-246 — reached from `Plot Lanes` as well as
        from its own row (`:135`), which is why it is here while `Select Next Lane` refuses.

        **Its first line is a message box** (`:223-225`), so the row is a `MENU_GAPS` entry;
        the method is transcribed because `plot` calls it before `plotLanes` and a port
        that stopped at the row would have nothing for that call to reach.

        Three subtleties in twenty lines:

        * **the cap is silent** — `:227-228` stops at `MAX_LANES` without a message, and
          `:229`'s status line then reports the *old* count;
        * **a duplicate is undone rather than prevented** (`:234-237`): `nLanes` is
          incremented, the coordinate written, and only then compared with its predecessor,
          so the increment is rolled back and the write is left behind in `x`;
        * **the rectangle is dragged back into line** (`:238-244`) — a lane selected at a
          different `y` is moved to `firstRect`'s, and `gel.setRoi(rect)` puts the moved
          box back on screen. `ImagePlus` here has no `set_roi`, so that write is the
          field, and the difference is named at the line.
        """
        global n_lanes

        rx, ry, rw, rh = rect
        if rw != first_rect[2] or rh != first_rect[3]:                 # :223
            self.show("Selections must all be the same size.")         # :224
            return                                                      # :225
        if n_lanes < MAX_LANES:                                        # :227
            n_lanes += 1                                               # :228
        IJ.show_status(f"Lane {n_lanes} selected")                     # :229
        x[n_lanes] = rx if is_vertical else ry                         # :230-233
        if x[n_lanes] == x[n_lanes - 1]:                               # :234
            n_lanes -= 1                                               # :235
            return                                                     # :236
        if is_vertical and ry != first_rect[1]:                        # :238
            rect = (rx, first_rect[1], rw, rh)                         # :239
            self.set_gel_roi(rect)                                     # :240
        elif not is_vertical and rx != first_rect[0]:                  # :241
            rect = (first_rect[0], ry, rw, rh)                         # :242
            self.set_gel_roi(rect)                                     # :243
        self.update_roi_list(rect)                                     # :245

    @staticmethod
    def set_gel_roi(rect):
        """`gel.setRoi(rect)`, GelAnalyzer.java:240 and :243.

        `ImagePlus.setRoi(Rectangle)` is not transcribed — `image_plus.py` has the `roi`
        field and `delete_roi` and no setter — so this writes the field ij1's method would
        have written after clipping the rectangle to the image
        (`ImagePlus.java:2506-2525`). **The clip is the divergence and it is unreachable
        from here**: `rect` came out of `Roi.getBounds()` on a selection this image already
        holds, so it is inside the image by construction and there is nothing to clip.
        Named rather than silently equated, so the ticket that builds `setRoi` knows this
        call site is waiting for it.
        """
        rx, ry, rw, rh = rect
        gel.roi = roi_module.Roi(rx, ry, rw, rh)

    @staticmethod
    def update_roi_list(rect):
        """updateRoiList, GelAnalyzer.java:248-259 — one lane box appended to the overlay.

        Constructs an `Overlay` with `draw_labels(True)`, `set_label_color(colors.WHITE)`,
        and `draw_backgrounds(True)` (`:251-255`) when `overlay` is `None`, appends a `Roi`
        of the rectangle, and calls `setOverlay` on every call — including the calls where
        the overlay is already installed, which is ij1's own redundancy and is kept.

        `new Roi(x, y, width, height, null)` (`:257`) is the four-argument constructor plus
        an explicit null `ImagePlus`; `Roi` here takes no image at all, so the null is the
        default rather than an argument.
        """
        global overlay

        if gel is None:                                                # :249-250
            return
        if overlay is None:                                            # :251
            overlay = Overlay()                                        # :252
            overlay.draw_labels(True)                                  # :253
            overlay.set_label_color(colors.WHITE)                      # :254
            overlay.draw_backgrounds(True)                             # :255
        rx, ry, rw, rh = rect
        overlay.add(roi_module.Roi(rx, ry, rw, rh))                    # :257
        gel.set_overlay(overlay)                                       # :258

    def plot_lanes(self, imp, replot: bool = False) -> None:
        """`plotLanes(ImagePlus, boolean)`, `GelAnalyzer.java:261-396`."""
        from pyfiji.ij1 import gui, image_converter, image_processor, profile_plot, toolbar

        global n_lanes, save_n_lanes, save_id, ip_lanes, plot_height, plots_canvas
        global vertical_scale_factor, horizontal_scale_factor

        top_margin = 16                                           # :262
        bottom_margin = 2                                         # :263
        min_val = sys.float_info.max                              # :264
        max_val = -sys.float_info.max                             # :265
        profiles = [None] * (MAX_LANES + 1)                       # :268
        IJ.show_status(f"Plotting {n_lanes} lanes")               # :269
        ip_rotated = imp.processor()                              # :270
        if is_vertical:                                           # :271
            ip_rotated = image_processor.rotate_left(ip_rotated)  # :272
        imp2 = ImagePlus("", ip_rotated.pixels, ip_rotated.image_type)  # :273
        imp2.set_calibration(imp.calibration)                     # :274
        if uncalibrated_od and imp2.image_type in (GRAY16, GRAY32):  # :275
            image_converter.ImageConverter(imp2).convert_to_gray8()  # :276
        if invert_peaks:                                          # :277
            ip2 = image_processor.invert(imp2.processor())        # :278-279
            imp2.set_processor(None, ip2.pixels, ip2.image_type)  # :280

        for i in range(1, n_lanes + 1):                           # :284
            if is_vertical:                                       # :285
                imp2.roi = roi_module.Roi(
                    first_rect[1],
                    ip_rotated.height - x[i] - first_rect[2],
                    first_rect[3], first_rect[2],
                )                                                 # :286-288
            else:
                imp2.roi = roi_module.Roi(
                    first_rect[0], x[i], first_rect[2], first_rect[3],
                )                                                 # :290
            pp = profile_plot.ProfilePlot(imp2)                   # :291
            profiles[i] = np.array(pp.get_profile(), dtype=np.float64)  # :292
            if pp.get_min() < min_val:                            # :293
                min_val = pp.get_min()                            # :294
            if pp.get_max() > max_val:                            # :295
                max_val = pp.get_max()                            # :296
            if uncalibrated_od:                                   # :297
                profiles[i] = self.od(profiles[i])                # :298
        if uncalibrated_od:                                       # :300
            min_val = self.od_min                                 # :301
            max_val = self.od_max                                 # :302

        if is_vertical:                                           # :305
            plot_width = first_rect[3]                            # :306
        else:
            plot_width = first_rect[2]                            # :308
        if plot_width < 650:                                      # :309
            plot_width = 650                                      # :310
        if is_vertical:                                           # :311
            if plot_width > 4 * first_rect[3]:                    # :312
                plot_width = 4 * first_rect[3]                    # :313
        else:
            if plot_width > 4 * first_rect[2]:                    # :315
                plot_width = 4 * first_rect[2]                    # :316

        if vertical_scale_factor == 0.0:                          # :319
            vertical_scale_factor = 1.0
        if horizontal_scale_factor == 0.0:                        # :320
            horizontal_scale_factor = 1.0
        if gui.screen_bounds_listener is not None:                # :321-323
            _, _, screen_w, _ = gui.screen_bounds()
            if screen_w > 0 and plot_width > screen_w - screen_w // 6:
                plot_width = screen_w - screen_w // 6
        plot_width = int(plot_width * horizontal_scale_factor)    # :324
        plot_height = plot_width // 2                             # :325
        if plot_height < 250:                                     # :326
            plot_height = 250
        plot_height = int(plot_height * vertical_scale_factor)    # :328
        h = top_margin + n_lanes * plot_height + bottom_margin    # :329
        ip = image_processor.Plane(
            np.full((h, plot_width), 255, dtype=np.uint8), GRAY8,
        )                                                         # :329-331
        pen = image_processor._Pen(ip, 0, 1)                      # :332
        pen.move_to(0, 0)                                         # :335
        pen.line_to(plot_width - 1, 0)                            # :336
        pen.line_to(plot_width - 1, h - 1)                        # :337
        pen.line_to(0, h - 1)                                     # :338
        pen.line_to(0, 0)                                         # :339
        pen.move_to(0, h - 2)                                     # :340
        pen.line_to(plot_width - 1, h - 2)                        # :341
        s = imp.title + "; "                                      # :342
        cal = imp.calibration                                     # :343
        if cal.calibrated():                                      # :344
            s += cal.value_unit                                   # :345
        elif uncalibrated_od:                                     # :346
            s += "Uncalibrated OD"                                # :347
        else:
            s += "Uncalibrated"                                   # :349
        ip = ip.like(pen.pixels)
        ip, _ = image_processor.draw_string(
            ip, s, 5, top_margin, 12, color=(0, 0, 0),
        )                                                         # :350-351
        pen = image_processor._Pen(ip, 0, 1)
        x_scale = float(plot_width) / len(profiles[1])            # :352
        if (max_val - min_val) == 0.0:                            # :354
            y_scale = 1.0                                         # :355
        else:
            y_scale = plot_height / (max_val - min_val)           # :357
        for i in range(1, n_lanes + 1):                           # :358
            profile = profiles[i]                                 # :359
            top = (i - 1) * plot_height + top_margin              # :360
            base = top + plot_height                              # :361
            pen.move_to(0, base)                                  # :362
            pen.line_to(int(len(profile) * x_scale), base)        # :363
            pen.move_to(0, base - int((profile[0] - min_val) * y_scale))  # :364
            for j in range(1, len(profile)):                      # :365
                pen.line_to(
                    int(j * x_scale + 0.5),
                    base - int((profile[j] - min_val) * y_scale + 0.5),
                )                                                 # :366
        ip = ip.like(pen.pixels)
        roi_module.line_width = 1                                 # :368
        plots = Plots()                                           # :369
        plots.set_processor("Plots of " + imp.short_title(), ip.pixels, ip.image_type)  # :370
        plots.changes = True                                      # :371
        plots.set_threshold(0.0, 0.0, image_processor.NO_LUT_UPDATE)  # :372
        if cal.calibrated():                                      # :373
            pixels_averaged = float(first_rect[2] if is_vertical else first_rect[3])  # :374
            scale = math.sqrt((x_scale * y_scale) / pixels_averaged)  # :375
            plots_cal = plots.calibration                         # :376
            plots_cal.set_unit("unit")                            # :377
            plots_cal.pixel_width = 1.0 / scale                   # :378
            plots_cal.pixel_height = 1.0 / scale                  # :379
        plots.show()                                              # :381
        save_n_lanes = n_lanes                                    # :382
        n_lanes = 0                                               # :383
        save_id = 0                                               # :384
        ip_lanes = None                                           # :386
        toolbar.set_foreground_color((0, 0, 0))                   # :388
        toolbar.set_tool(toolbar.LINE)                            # :389
        win = WindowManager.current_window                        # :390
        canvas = (
            win.get_canvas()
            if (win is not None and hasattr(win, "get_canvas"))
            else plots.get_canvas()
        )                                                         # :391
        if isinstance(canvas, PlotsCanvas):                       # :392
            plots_canvas = canvas                                 # :393
        else:
            plots_canvas = None                                   # :395

    def od(self, profile):
        """`od(double[])`, `GelAnalyzer.java:398-408`."""
        for i in range(len(profile)):                             # :400
            v = 0.434294481 * math.log(255.0 / (255.0 - profile[i]))  # :401
            if v < self.od_min:                                   # :403
                self.od_min = v
            if v > self.od_max:                                   # :404
                self.od_max = v
            profile[i] = v                                        # :405
        return profile                                            # :407

    def outline_lanes(self) -> None:
        """`outlineLanes()`, `GelAnalyzer.java:410-447`."""
        from pyfiji.ij1 import image_processor, lut as lut_module

        if gel is None or overlay is None:                        # :411
            self.show("Data needed to outline lanes is no longer available.")  # :412
            return                                                # :413
        canvas = gel.get_canvas()                                 # :415
        mag = canvas.get_magnification() if canvas is not None else 1.0
        line_width = int(1.0 / mag)                               # :415
        if line_width < 1:                                        # :416
            line_width = 1                                        # :417
        font_family = "Helvetica"                                 # :418
        font_size = 12 * line_width                               # :418
        ip = gel.processor()                                      # :419
        ip_lanes_local = ip                                       # :420
        if ip_lanes_local.image_type != GRAY8:                    # :421
            ip_lanes_local = image_processor.convert_to_byte(ip_lanes_local, True)  # :422
        ip_lanes_local = self.set_custom_lut(ip_lanes_local)      # :425
        lanes = ImagePlus("Lanes of " + gel.short_title(),
                          ip_lanes_local.pixels, ip_lanes_local.image_type)  # :426
        if ip_lanes_local.palette is not None:
            image_processor.set_color_model(lanes, lut_module.Lut(ip_lanes_local.palette))
        lanes.changes = True                                      # :427
        lanes.roi = gel.roi                                       # :428
        gel.delete_roi()                                          # :429
        for i in range(overlay.size()):                           # :430
            roi = overlay.get(i)                                  # :431
            r = roi.bounds_rect()                                 # :432
            ip_lanes_local = image_processor.draw_rect(
                ip_lanes_local, r[0], r[1], r[2], r[3], 1.0, line_width=line_width,
            )                                                     # :433
            s = str(i + 1)                                        # :434
            sw = image_processor.get_string_width(
                ip_lanes_local, s, font_size, "PLAIN",
            )
            if is_vertical:                                       # :435
                yloc = r[1]                                       # :436
                if yloc < line_width * 12:                        # :437
                    yloc += line_width * 14
                ip_lanes_local, _ = image_processor.draw_string(
                    ip_lanes_local, s, r[0] + r[2] // 2 - sw // 2, yloc,
                    font_size, "PLAIN", color=(255, 0, 0), family=font_family,
                )                                                 # :438
            else:
                xloc = r[0] - sw - 2                              # :440
                if xloc < line_width * 10:                        # :441
                    xloc = r[0] + 2
                ip_lanes_local, _ = image_processor.draw_string(
                    ip_lanes_local, s, xloc, r[1] + r[3] // 2 + 6,
                    font_size, "PLAIN", color=(255, 0, 0), family=font_family,
                )                                                 # :442
        lanes.plane()[...] = ip_lanes_local.pixels
        lanes.delete_roi()                                        # :445
        lanes.show()                                              # :446

    @staticmethod
    def set_custom_lut(ip):
        """`setCustomLut(ImageProcessor)`, `GelAnalyzer.java:449-466`."""
        from pyfiji.ij1 import lut as lut_module

        if ip.palette is not None:                                # :450-456
            palette = np.array(ip.palette, dtype=np.uint8, copy=True)
        else:
            palette = lut_module._grayscale_palette()
        palette[1] = (255, 0, 0)                                  # :457-459
        pixels = np.array(ip.pixels, copy=True)                   # :461
        pixels[pixels == 1] = 0                                   # :462-464
        return ip.like(pixels, palette=palette)                   # :460

    @staticmethod
    def get_gel_image():
        """`getGelImage()`, `GelAnalyzer.java:472-474`."""
        return gel

    # -- notice helper -------------------------------------------------------
    @staticmethod
    def show(msg):
        """show, GelAnalyzer.java:468-470 — `IJ.showMessage("Gel Analyzer", msg)`."""
        IJ.show_message(NOTICE_TITLE, msg)                             # :469


def plot_lanes(imp, replot: bool = False) -> None:
    """Module-level entry for `GelAnalyzer.plot_lanes`."""
    GelAnalyzer().plot_lanes(imp, replot)


def run_outline_lanes() -> None:
    """`outlineLanes()`, `GelAnalyzer.java:410-447`, as a module-level entry.

    **Not named for the method**, unlike `plot_lanes` above: `outlineLanes` is also the
    static of `:33` this module declares at the top, and ij1 keeps the field and the
    method in two namespaces where Python has one. The entry takes the `run_` prefix so
    the flag keeps its ij1 name — the flag is what `_load_statics` maintains.
    """
    GelAnalyzer().outline_lanes()


def set_custom_lut(ip):
    """Module-level entry for `GelAnalyzer.set_custom_lut`."""
    return GelAnalyzer.set_custom_lut(ip)


#: `:174-179`'s message, transcribed rather than dropped, because it is the whole of the
#: confirmation the `set_ok_label` gap holds up: when the setter exists this arm is the
#: dialog and no more work is owed. The newlines and the lone `" \\n"` paragraph break are
#: ij1's — `simple_commands.ABOUT_PLUGINS_MESSAGE`'s rule about AWT spacing.
HORIZONTAL_LANES_MESSAGE = (
    "Are the lanes really horizontal?\n \n"
    "ImageJ assumes the lanes are\n"
    "horizontal if the selection is more\n"
    "than twice as wide as it is tall. Note\n"
    "that the selection can only be moved\n"
    "vertically when the lanes are horizontal.")

#: The three rows a click **runs**, `label -> argument`. All seven of this class's rows come
#: from `IJ_Props.txt`'s `gels` block, so the arguments are the props values verbatim.
MENU_ROWS = {
    "Gel Analyzer Options...": "options",
    "Select First Lane": "first",
    "Reset": "reset",
    # **[#509](https://github.com/aseeber/PyFiji/issues/509) brought all four**, which is more
    # than that ticket set out to land and is this module's own docstring collecting: *"four
    # of the seven rows cannot reach any of it ... those four land in a guard whose entire
    # body is `show(msg)`"*. `show` is `ij.show_message` now, so each of the four reaches a
    # printed notice and a `return` from the state the reference measured. `Select Next Lane`
    # and `Plot Lanes` take `:124-127`, `Label Peaks` takes it too because `plotsCanvas` is
    # null at `:79`, and `Re-plot Lanes` stops earlier still at `:94-97`.
    #
    # **So `ij.gui.ProfilePlot` gated none of these rows and three of them were filed under
    # it.** That is not a misfiling: the sentences said *"`Plot Lanes` draws a per-lane
    # profile"*, which is what the class does and what the row cannot reach. The arms that
    # want the plotter are still refused by name below — `NOT_TRANSCRIBED` keeps all five —
    # and what changed is which door the label goes through.
    "Select Next Lane": "next",
    "Plot Lanes": "plot",
    "Re-plot Lanes": "replot",
    "Label Peaks": "label",
}

MENU_COMMAND = GelAnalyzer

#: **All seven**, which is `executer.ROW_DECLARATIONS`' `BUILT_LABELS` paragraph: a module
#: registering more than one label must declare the subset a click actually runs.
#:
#: **Equal to `MENU_ROWS`, and for the first time that is because there is no `MENU_GAPS` at
#: all.** `simple_commands.BUILT_LABELS`' reason used to apply here — the unbuilt rows were in
#: the other table, so this tuple had nothing to exclude — and now there is no other table.
#: The declaration is still required and is still the second opinion that says the split was
#: drawn at the registration; what it says today is that there is no split.
#:
#: **Five of the seven carry a refusal inside them and are still built**, which is the largest
#: ratio of any class in the tree and is the point of the rule rather than a strain on it.
#: `Select First Lane` refuses on the are-the-lanes-horizontal arm; `run` refuses for `draw`,
#: for `percent` and `label` behind a `plotsCanvas` nothing can create, and for `replot` behind
#: a `saveNLanes` only `plotLanes` writes. What puts a label here is that the click
#: `docs/wayfinder/command-effects.tsv` recorded **completes**, which is `simple_commands`'
#: `Reset...`/`Clipboard` precedent, and all seven of these do.
#:
#: **`Select Next Lane` is the one whose click did not complete in the reference** — its cell
#: is `TIMED OUT` — and it is listed here under the same rule read against ij1 instead of
#: against the cell. `tools/command_effects.js:855-866` says why the cell reads that way: the
#: sweep's dismisser was dead by then, so the 305 seconds is ij1 waiting on a human. `:125`
#: prints and returns, which is a completed click, and the cell's two *state* columns are what
#: `tests/test_gel_analyzer.py` grades it on.
BUILT_LABELS = ("Gel Analyzer Options...", "Select First Lane", "Reset",
                "Select Next Lane", "Plot Lanes", "Re-plot Lanes", "Label Peaks")

# **`MENU_GAPS` is gone**, emptied by
# [#509](https://github.com/aseeber/PyFiji/issues/509), and it held:
#
#     "Select Next Lane": NOT_TRANSCRIBED["next"],      # a modal message box
#     "Plot Lanes":       NOT_TRANSCRIBED["plot"],      # ij.gui.ProfilePlot
#     "Re-plot Lanes":    NOT_TRANSCRIBED["replot"],    # ij.gui.ProfilePlot
#     "Label Peaks":      NOT_TRANSCRIBED["label"],     # ProfilePlot, and then a mouse
#
# #290's finding was that these four did **not** all wait on the plotter the class is about,
# and it split them two ways. The split was right and the arithmetic it implied was wrong: it
# predicted that paying the box would free `Select Next Lane`, and paying the box freed all
# four, because the three filed under `ProfilePlot` reach `show` *before* they reach anything
# that wants a plot. The module docstring had the whole of it — *"four of the seven rows
# cannot reach any of it ... those four land in a guard whose entire body is `show(msg)`"* —
# so the table was declaring one mechanism while the file's own first paragraph described
# another, for ten tickets, with nothing in the tree able to compare the two.
#
# **`NOT_TRANSCRIBED` keeps all five sentences** and every one of them is still raised, from
# states no row of the 422 reaches: `plot` and `replot` at `plotLanes`, `label` and `percent`
# behind a `plotsCanvas` only `plotLanes` assigns, `draw` at the drawing context. A mechanism
# that gates *arms* and no *rows* is exactly what `silent_arms` exists to keep visible, and
# this class is now one of its largest entries.
