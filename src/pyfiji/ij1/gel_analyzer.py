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

So the mechanism this ticket is really queued behind is the one
`simple_commands.about_plugins_help` already waits on: **a modal message box for
`IJ.showMessage`**. It is one of the mechanisms `tools/mechanism_reach.py` ranks, and until
this ticket every row behind it was `ij.plugin.SimpleCommands`'; read the live figure off that
tool, which is careful to say that none of its six readings is a measurement.

`IJ.error` exists here and is not it — `simple_commands.about_plugins_help` has the argument,
and it applies unchanged to all four of these.

WHAT RUNS, AND WHY THE SPLIT IS THREE AND FOUR
==============================================
The rule is the one `Measure Stack...` was decided by: **a row is built when the click the
reference measured completes**, and a row whose measured click lands on an unbuilt mechanism
refuses, however much of its arm is transcribed.

    runs   Gel Analyzer Options...   a GenericDialog and three Prefs.set — nothing else
           Reset                     six statics, one setOverlay and one repaint
           Select First Lane         the only row here with an observable PyFiji can produce

    refuse Select Next Lane          IJ.showMessage, at :224 and :125
           Plot Lanes                ij.gui.ProfilePlot, at :291
           Re-plot Lanes             ij.gui.ProfilePlot, at :291 — and it can reach nothing else
           Label Peaks               ij.gui.ProfilePlot, and then a mouse

**`Label Peaks` names two mechanisms and matches on the first**, which is a choice rather than
a shortening. What it actually reads is a counter `PlotsCanvas.mousePressed` writes
(`:522-565`) — so paying `ProfilePlot` frees `Plot Lanes` and `Re-plot Lanes` and does *not*
free this row. But `PlotsCanvas` is package-private in `GelAnalyzer.java:507`, so
`mechanism_reach.SITES` has no node in ij1's class graph to point at and a ninth entry in
`command_survey.MECHANISM_NAMES` would have been one a walk is blind to. The sentence carries
both gaps and the vocabulary declares the one that can be found; both tools' comments say so
from their own side.

**`Re-plot Lanes` cannot reach its own body in any state.** `saveNLanes` is written at `:382`
only, inside `plotLanes`, so while `Plot Lanes` refuses this row's guard is a certainty rather
than a likelihood — the one row of the seven whose refusal does not depend on what the user
did first.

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

#: What each unbuilt argument is waiting on, in `run`'s own order. Read by `MENU_GAPS` for
#: the four that are menu rows and raised directly by the arm for the two that are not, so
#: a macro and a click get the same words — `simple_commands.NOT_TRANSCRIBED`'s contract.
#:
#: **Phrased as the mechanism and never as this class.** The class is transcribed from
#: today, so `NotBuilt`'s *"ij1 answers this row with `<class>`"* would be a lie about all
#: four rows: what is missing is underneath it.
NOT_TRANSCRIBED = {
    "next": ("a modal message box for IJ.showMessage, which Select Next Lane reaches "
             "with no first lane selected (GelAnalyzer.java:125) and again on a "
             "differently-sized selection (:224)"),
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
    "ok-label": ("GenericDialog.setOKLabel, for the \"Yes\" button on the "
                 "are-the-lanes-horizontal confirmation (GelAnalyzer.java:182)"),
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
                # `show` raises, so ij1's `:96` return is unreachable here and is not
                # written — the same rule every `show` call site below follows. Only the
                # day a message box exists does this become a `return`.
                self.show("The data needed to re-plot the lanes is not available")  # :95
            n_lanes = save_n_lanes                               # :98
            _refuse("replot")                                    # :99, plotLanes

        if arg == "draw":                                        # :103-106
            _refuse("draw")

        selection = imp.roi                                      # :108
        if selection is None or selection.type != roi_module.RECTANGLE:   # :109
            self.show("Rectangular selection required.")         # :110-111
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
            self.show('You must first use the "Select First Lane" command.')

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

        That confirmation is the one thing in this arm PyFiji cannot draw, and it is not
        the dialog: it is `gd.setOKLabel("Yes")` (`:182`), which `GenericDialog` here has
        no setter for. Refused **inside a working row**, which is
        `simple_commands.SimpleCommands.reset_clipboard`'s shape — the row is in
        `BUILT_LABELS` because a click on the arm the reference measured runs.
        """
        global is_vertical, show_lane_dialog, first_rect, n_lanes, save_n_lanes
        global gel, save_id, overlay

        rx, ry, rw, rh = rect
        if rw // rh >= 2 or IJ.alt_key_down():                         # :172
            if show_lane_dialog:                                       # :173
                gd = generic_dialog.GenericDialog("Gel Analyzer")      # :180
                gd.add_message(HORIZONTAL_LANES_MESSAGE)               # :181
                _refuse("ok-label")                                    # :182
                # `:183-185` — showDialog, the cancel return, and the one-shot clear.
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
            self.show("Selections must all be the same size.")         # :224-225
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

        Refused rather than routed to `IJ.error`, which is
        `simple_commands.about_plugins_help`'s argument and is not cosmetic: `ij.error`
        records and logs so that an undrawable error is not swallowed, and it also aborts a
        running macro (`Macro.abort`). `showMessage` does neither, and a notice that
        cancelled the caller's macro would be a different application.

        Reached with a **title** ij1 supplies and PyFiji cannot show, so the argument is
        carried into the sentence rather than dropped: a reader of the refusal sees which
        of the five notices they hit.
        """
        raise NotTranscribed(
            f"PyFiji has no modal message box for IJ.showMessage, so "
            f'"Gel Analyzer: {msg}" cannot be shown (GelAnalyzer.java:469)')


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
}

MENU_COMMAND = GelAnalyzer

#: All three of `MENU_ROWS`, which is `executer.ROW_DECLARATIONS`' `BUILT_LABELS` paragraph:
#: a module registering more than one label must declare the subset a click actually runs.
#:
#: **Equal to `MENU_ROWS` here for `simple_commands.BUILT_LABELS`' reason** — the four rows
#: this class does not run are not in `MENU_ROWS` at all, they are `MENU_GAPS`, so this
#: tuple has nothing to exclude. The declaration is still required, and it is the second
#: opinion that says the split was drawn at the registration.
#:
#: **Two of the three carry a refusal inside them and are still built.** `Select First Lane`
#: refuses on the are-the-lanes-horizontal arm and `run` refuses for `percent`, `draw` and
#: the four unbuilt rows; what puts a label here is that the click
#: `docs/wayfinder/command-effects.tsv` recorded completes, which is
#: `simple_commands`' `Reset...`/`Clipboard` precedent.
BUILT_LABELS = ("Gel Analyzer Options...", "Select First Lane", "Reset")

#: The rows that refuse, `label -> mechanism` — `executer.MECHANISM_GAPS`' entries for this
#: class, declared beside the arm each one stops on.
#:
#: **Two sentences over four rows, and the split is the ticket's finding**: `Select Next
#: Lane` waits on a message box, `Plot Lanes` and `Re-plot Lanes` on `ProfilePlot`, and
#: `Label Peaks` on the canvas that would have produced the numbers it labels. Reading the
#: class from the top would have put all four behind the plotter; reading the reference puts
#: one of them behind six lines.
MENU_GAPS = {
    "Select Next Lane": NOT_TRANSCRIBED["next"],
    "Plot Lanes": NOT_TRANSCRIBED["plot"],
    "Re-plot Lanes": NOT_TRANSCRIBED["replot"],
    "Label Peaks": NOT_TRANSCRIBED["label"],
}
