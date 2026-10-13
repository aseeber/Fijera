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

from pyfiji.ij1 import generic_dialog, ij, prefs, roi as roi_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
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
#: `PlotsCanvas.labelPeaks` (`:609`); neither is built, so nothing moves it yet.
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

#: `overlay`, `:37` — the lane boxes, **a plain list of `Roi` per ADR 0007 §6**. ij1's
#: `updateRoiList` decorates it with `drawLabels(true)`, `setLabelColor(Color.white)` and
#: `drawBackgrounds(true)` (`:253-255`); those are three of the properties that ADR
#: declined, `overlay.py`'s *"WHAT IS NOT HERE"* names all three, and `overlay.duplicate`
#: already drops the same trio from the other direction. So they are absent here for a
#: recorded reason rather than forgotten, and the reference agrees they are unobservable:
#: `img.ovl` records count, index and bounds and nothing about a label.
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

#: What each unbuilt argument is waiting on, in `run`'s own order. **No longer read by
#: `MENU_GAPS`**, which #509 emptied — every one of the five is raised directly by its arm
#: now, from a state no row reaches, so a macro is the only caller that can see one.
#:
#: **Phrased as the mechanism and never as this class.** The class is transcribed from
#: today, so `NotBuilt`'s *"ij1 answers this row with `<class>`"* would be a lie about all
#: four rows: what is missing is underneath it.
NOT_TRANSCRIBED = {
    # **`next` was here and its mechanism was built**, removed by
    # [#509](https://github.com/aseeber/PyFiji/issues/509). Its sentence was
    #
    #     a modal message box for IJ.showMessage, which Select Next Lane reaches with no
    #     first lane selected (GelAnalyzer.java:125) and again on a differently-sized
    #     selection (:224)
    #
    # — accurate about both sites, and wrong about one word. `IJ.showMessage` has an
    # `ij==null` arm (`IJ.java:816-817`); `ij.gui.MessageDialog`, which the sentence meant,
    # has not. Both of those sites are now a `show` and a `return`.
    "plot": ("ij.gui.ProfilePlot, for the per-lane profile Plot Lanes draws "
             "(GelAnalyzer.java:291-292)"),
    "replot": ("ij.gui.ProfilePlot, for the per-lane profile Re-plot Lanes redraws "
               "(GelAnalyzer.java:291-292) — and saveNLanes is written only by that "
               "same method (:382), so this row cannot get past :94 until it exists"),
    "label": ("ij.gui.ProfilePlot and then a mouse: Label Peaks reads a counter only "
              "PlotsCanvas.mousePressed writes (GelAnalyzer.java:522-565), and that "
              "canvas exists only once Plot Lanes has drawn (GelAnalyzer.java:392-395)"),
    "percent": ("ij.gui.ProfilePlot and then a mouse, for the same reason Label Peaks "
                "gives (GelAnalyzer.java:621-639)"),
    "draw": ("an ImageProcessor drawing context — drawRect, drawString and setFont on a "
             "duplicated processor (GelAnalyzer.java:419-446)"),
    # ~~`"ok-label"`~~ — **struck by [#561](https://github.com/aseeber/PyFiji/issues/561)**,
    # which built `GenericDialog.setOKLabel` for another menu's row. It read:
    #
    #     "GenericDialog.setOKLabel, for the \"Yes\" button on the
    #      are-the-lanes-horizontal confirmation (GelAnalyzer.java:182)"
    #
    # and it was the one key of the six a row could reach. Deleted rather than kept, for
    # `tests/test_command_registry.py`'s dead-vocabulary rule read one level down: a key in
    # this dict that nothing raises is a sentence `tools/claim_audit.py` would keep auditing
    # against a tree that no longer contradicts it.
}


def _refuse(key):
    """The mechanism sentence for one argument, raised.

    A function rather than an inline `raise` at each site, so `NOT_TRANSCRIBED` is the one
    place a mechanism is named and `tests/test_gel_analyzer.py` can walk it —
    `simple_commands.SimpleCommands.refuse`'s reason, and the same shape.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


class GelAnalyzer:
    """GelAnalyzer, GelAnalyzer.java:15-476. A `PlugIn`: `run(arg)` and nothing else.

    Registered under three labels that work and four that name a mechanism, plus two
    arguments no menu row carries. See the module docstring for the split and `MENU_ROWS`
    for the declaration the registry walk reads.
    """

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
        if imp is None:                                         # :53-56
            IJ.no_image()
            return

        if arg == "reset":                                      # :58-72
            n_lanes = 0                                         # :59
            save_n_lanes = 0                                    # :60
            save_id = 0                                         # :61
            if plots_canvas is not None:                        # :62-63
                # Unreachable: nothing assigns `plots_canvas` outside `plotLanes`, which
                # refuses. Kept as ij1's branch rather than dropped, so the day a plot
                # window exists this line is already here — `show_directory`'s rule for a
                # guard whose condition PyFiji cannot currently produce.
                plots_canvas.reset()
            ip_lanes = None                                     # :64, a dead field
            overlay = None                                      # :65
            if gel is not None:                                 # :66
                canvas = gel.get_canvas()                       # :67
                if canvas is not None:                          # :68
                    # `ic.setDisplayList(null)` is `imp.setOverlay(null)` —
                    # `ImageCanvas.java:1529-1536`. The guard is the canvas's, so an
                    # image that was never shown keeps its overlay; see the module
                    # docstring.
                    gel.set_overlay(None)
                # `gel.draw()` — `ImagePlus.java:1461-1464` is
                # `if (win!=null) win.getCanvas().repaint()`. **`ImagePlus.draw` is not
                # transcribed and `repaint_window` is the only repaint PyFiji has**: ij1's
                # `repaintWindow` is `draw()` plus `win.repaint()` (`:1466-1469`), and
                # `image_plus.repaint_window` collapses both into a single
                # `repaint_listener` call — so the narrower of the two has nothing here to
                # be narrower with. A declared divergence, and an unobservable one: no key
                # `command_survey.PRODUCED` answers moves on a repaint.
                gel.repaint_window()                            # :69
            return                                              # :71

        if arg == "percent" and plots_canvas is not None:       # :74-77
            # **Unreachable today**, and the guard is why: `plots_canvas` is written only
            # inside `plotLanes`. So `percent` falls through this arm exactly as it would
            # in a Fiji with no plot window in front, and reaches `:108`'s selection test
            # instead. The refusal goes live the day `Plot Lanes` does.
            _refuse("percent")

        if arg == "label" and plots_canvas is not None:         # :79-85
            # Unreachable while `plots_canvas` is None, which is why `Label Peaks` lands
            # in `:124-127` instead and refuses for the message box rather than for the
            # canvas. The arm is transcribed at the argument it claims, not at the row.
            _refuse("label")

        if imp.id != save_id:                                   # :87-91
            n_lanes = 0                                         # :88
            ip_lanes = None                                     # :89
            save_id = 0                                         # :90

        if arg == "replot":                                     # :93-101
            if save_n_lanes == 0:                               # :94
                # The comment here used to read *"`show` raises, so ij1's `:96` return is
                # unreachable and is not written ... only the day a message box exists does
                # this become a `return`"*. That day is
                # [#509](https://github.com/aseeber/PyFiji/issues/509), and all four of this
                # class's `show` sites took their returns on it.
                self.show(NO_REPLOT_DATA_NOTICE)                     # :95
                return                                           # :96
            n_lanes = save_n_lanes                               # :98
            _refuse("replot")                                    # :99, plotLanes

        if arg == "draw":                                        # :103-106
            _refuse("draw")

        selection = imp.roi                                      # :108
        if selection is None or selection.type != roi_module.RECTANGLE:   # :109
            self.show("Rectangular selection required.")         # :110
            return                                               # :111
        rect = selection.bounds_rect()                           # :113
        # `:114-117`'s `if (nLanes==0)` block writes two things and PyFiji writes neither.
        # `:115`'s `invertedLut = imp.isInvertedLut()` is a field read nowhere in the class
        # (module docstring), so reproducing the write would carry state to no reader;
        # `:116`'s `IJ.register(GelAnalyzer.class)` keeps the class from being
        # garbage-collected, which has no Python meaning at all. Two named absences and no
        # branch, because a branch with an empty body reads as coverage.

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
            _refuse("plot")                                       # :137, plotLanes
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
                if gd.was_canceled():                                  # :184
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

        The three decoration calls at `:253-255` are ADR 0007 §6's declined properties; see
        the `overlay` global above. What is left is ij1's exactly: a new list when there is
        none, a `Roi` of the rectangle appended, and `setOverlay` on every call — including
        the calls where the list is the one already installed, which is ij1's own
        redundancy and is kept.

        `new Roi(x, y, width, height, null)` (`:257`) is the four-argument constructor plus
        an explicit null `ImagePlus`; `Roi` here takes no image at all, so the null is the
        default rather than an argument.
        """
        global overlay

        if gel is None:                                                # :249-250
            return
        if overlay is None:                                            # :251
            overlay = []                                               # :252, `new Overlay()`
            # `:253-255` — drawLabels(true), setLabelColor(white), drawBackgrounds(true).
        rx, ry, rw, rh = rect
        overlay.append(roi_module.Roi(rx, ry, rw, rh))                 # :257
        gel.set_overlay(overlay)                                       # :258

    # -- the four that refuse, plus the notice all four of them reach --------
    @staticmethod
    def show(msg):
        """show, GelAnalyzer.java:468-470 — `IJ.showMessage("Gel Analyzer", msg)`.

        **One method, six call sites, four rows.** `:81`, `:95`, `:110`, `:125`, `:224` and
        `:412` all funnel here, and the four rows this ticket leaves unbuilt each land on one
        of them from the state the reference measured — which is the finding in the module
        docstring, expressed as the fact that this three-line method is the whole gap.
        (`PlotsCanvas` has two more `show(` calls at `:561` and `:638` and neither is this
        method: they are `ResultsTable.show("Results")`, which is the *other* mechanism
        `Label Peaks` waits on. Counting the name rather than the method finds eight.)

        **Built by [#509](https://github.com/aseeber/PyFiji/issues/509), and the argument
        against routing it to `IJ.error` is why it had to be built rather than redirected.**
        That argument is `simple_commands.about_plugins_help`'s and it is not cosmetic:
        `ij.error` records and logs so that an undrawable error is not swallowed, and it also
        aborts a running macro (`Macro.abort`). `showMessage` does neither, and a notice that
        cancelled the caller's macro would be a different application. The method that *does*
        do neither is `ij.show_message`, whose `ij==null` arm is `System.out.println(msg)`
        (`IJ.java:816-817`) — no store, no log, no abort, which is exactly the three absences
        the old refusal was protecting.

        Reached with a **title** ij1 supplies and `:817` drops, so `"Gel Analyzer"` is written
        once here and is not in what a headless run prints. One statement, six call sites, and
        the four rows that used to end here now split: `Select Next Lane` runs, and
        `Plot Lanes`, `Re-plot Lanes` and `Label Peaks` go on refusing one and two statements
        later for `ij.gui.ProfilePlot` and for the canvas — which is this module's original
        finding read back after the box landed, and it held.
        """
        IJ.show_message(NOTICE_TITLE, msg)                             # :469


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
