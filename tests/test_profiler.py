"""One class, two rows, zero new mechanism names — #325.

`ij.plugin.Profiler` is 113 lines and its whole answer was already in the vocabulary:
`Analyze ▸ Plot Profile` stops at `ij.gui.ProfilePlot`,
which [#290](https://github.com/aseeber/PyFiji/issues/290) declared for `Analyze ▸ Gels`, and
`Edit ▸ Options ▸ Plots...` stops at `GenericDialog.addCheckboxGroup`, which
[#327](https://github.com/aseeber/PyFiji/issues/327) declared for `Analyze ▸ Set
Measurements...`. Neither row cost `command_survey.MECHANISM_NAMES` an entry.

WHAT IS ASSERTED HERE THAT NO CELL COULD SAY
============================================

  * **Paying `addCheckboxGroup` will not make `Plots...` work.** The dialog it builds
    beforehand cannot be laid out, under three measurers including one that says every string
    is zero pixels wide. That is the ticket's finding and the mechanism queue's second
    recorded false promise — `ij.process.FHT` was #324's.
  * **`arrange_grid`'s explanation of that refusal was sufficient and not necessary.** It said
    the cause is a dialog with no labelled field in it; this one has five and fails anyway.
    The corrected paragraph is asserted, in the direction that fails if somebody reverts it.
  * **`pp.options` round-trips and no setting in it does.** Six named bits, one read at class
    load and a different one written at quit, sliced out of `PlotWindow.java` rather than
    retyped — so an upgrade that connects them fails here.
  * ~~**The two `PlotWindow` statics ij1's macro arm moves are two statements below the
    refusal**, so PyFiji reproduces neither.~~ **PyFiji reproduces both**, since
    [#502](https://github.com/aseeber/PyFiji/issues/502): the `_refuse("set")` that stood two
    statements above `showDialog` was on the widget #378 built, the macro arm never lays the
    dialog out, and `:73-109` is transcribed. Still asserted against both committed readings
    of that cell — `static-writers.tsv` row 13 and `tools/empty_cells.py`'s ruling — rather
    than against a sentence in the module, which is how the gap was visible at all.
  * **Both of `Plot Profile`'s measured cells reach the constructor**, because both specimens'
    preconditions carry a rectangle. Read off the effect reference, which is what makes the
    row's refusal a reading of the measurement rather than of the source.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (executer, fonts, generic_dialog, macro,     # noqa: E402
                        plot, plot_window, prefs, profile_plot, profiler,
                        roi as roi_module)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "plugin" / "Profiler.java").read_text(encoding="utf-8")
PW_JAVA = (IJ1 / "gui" / "PlotWindow.java").read_text(encoding="utf-8")
PP_JAVA = (IJ1 / "gui" / "ProfilePlot.java").read_text(encoding="utf-8")
ROI_JAVA = (IJ1 / "gui" / "Roi.java").read_text(encoding="utf-8")

#: `doOptions`' body alone, sliced rather than retyped for `test_fft.RUN_BODY`'s reason: an
#: upgrade that moves a statement fails here instead of leaving a stale sentence behind.
DO_OPTIONS_BODY = JAVA.split("public void doOptions() {")[1].split("\n\t}")[0]

#: `PlotWindow`'s static initialiser and `savePreferences`, the two halves of `pp.options`.
PW_STATIC_BLOCK = PW_JAVA.split("\tstatic {")[1].split("\n\t}")[0]
PW_SAVE_BODY = PW_JAVA.split(
    "public static void savePreferences(Properties prefs) {")[1].split("\n\t}")[0]

ROWS = {r["label"]: r for r in cs.effects()}

#: The two backlog paths #325 owns, off the issue body's own marker. Written out rather than
#: re-derived so that a row silently leaving the menu is a failure here too.
OWNED_PATHS = ("Analyze > Plot Profile", "Edit > Options > Plots...")


def crude(text):
    """7 px per character — `test_fft.crude`, for its reason."""
    return 7 * len(text)


def real(text):
    """ij1's own measured advances at `Dialog 12`, which is the font a `GenericDialog` has
    (`generic_dialog.DIALOG_FONT_SIZE`). The closest thing to the geometry a click would get
    without a toolkit installed."""
    return fonts.java_string_bounds_width(text, 12)


def zero(_text):
    """0 px for every string. `test_fft.test_the_refusal_does_not_depend_on_the_measurer`'s
    stand-in: what is left is the insets, and here the insets are enough on their own."""
    return 0


MEASURERS = (("real", real), ("crude", crude), ("zero", zero))


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the three modules' statics.

    `plot_window.reset()` and `profile_plot.reset()` are not ij1's and both matter for the
    same reason `fft.reset()` does: they are statics a dialog writes, so a test that drove
    the row would hand the next one a session that had already been configured. ~~Neither can
    actually be written today~~ — since #502 the measured arm writes both, so these resets
    stopped being a precaution against an impossible write and became the thing that keeps
    one test's answers out of the next.
    `test_the_measured_arm_moves_the_two_statics_both_committed_readings_name` is the
    assertion that says so, and `test_a_click_still_writes_nothing_because_it_cannot_reach_a_write`
    is the half of the old one that survived.
    """
    yield
    IJ.logs.clear()
    plot_window.reset()
    profile_plot.reset()
    prefs.vertical_profile = False
    prefs.auto_live_plots = False
    generic_dialog.measurer = None


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns `(letter, directory)`."""
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    return which, directory


# ---------------------------------------------------------------------------
# 1. Two rows, two mechanisms, and both mechanisms were already declared
# ---------------------------------------------------------------------------

def test_this_class_owns_both_rows_and_neither_answers_notbuilt():
    """**The ticket, at the level the survey can see it.**

    Counted off the inventory rather than off `MENU_GAPS`, so the class's own declaration
    cannot be the thing that decides how many rows it has.
    """
    ours = {r["label"] for r in cs.leaves() if r["klass"] == "ij.plugin.Profiler"}
    assert len(ours) == 2, "the inventory's own count of this class's rows"
    assert ours == set(profiler.MENU_GAPS) | set(profiler.MENU_ROWS) == set(profiler.LABELS)
    # ~~neither row runs, so there is no MENU_ROWS and no MENU_COMMAND -- #141's split~~.
    # [#502](https://github.com/aseeber/PyFiji/issues/502) put one row on each side: the
    # `_refuse("set")` that stopped `Plots...` stood on `:69-71`, the checkbox group #378
    # built, and `showDialog` under macro options returns at `:1509-1512` before `pack()` --
    # so `do_options` runs to `:109` on the arm `command-effects.tsv:137` measured. The
    # split is #141's and unchanged; which side a row is on is what moved.
    # ~~one row on each side~~. [#570](https://github.com/aseeber/PyFiji/issues/570) put
    # **both** on the running side by building `ij.gui.ProfilePlot`'s class and
    # `ij.gui.Plot`, so `MENU_GAPS` is now the empty derivation rather than a deleted
    # entry — which is the shape worth keeping, because an empty comprehension still says
    # where the sentences would come from.
    assert profiler.MENU_ROWS == {"Plot Profile": "plot", "Plots...": "set"}
    assert profiler.MENU_COMMAND is profiler.Profiler
    assert profiler.MENU_GAPS == {}
    assert profiler.NOT_TRANSCRIBED == {}


def test_both_paths_are_still_on_fijis_menu_bar():
    """The two paths the ticket names, against the committed inventory.

    A refusal is only an answer to a row that exists. If either of these leaves the menu the
    ticket's subject has changed and this file should not quietly keep passing.
    """
    paths = {row["paths"] for row in cs.effects()
             if row["klass"] == "ij.plugin.Profiler"}
    assert paths == set(OWNED_PATHS)


@pytest.mark.parametrize("label,mechanism", [])
def test_each_row_names_a_mechanism_the_survey_recognises(label, mechanism):
    """`command_survey.mechanism_named` on the sentence the row's door raises.

    The pairing is the assertion and not the pattern. It used to guard a collision:
    `Plots...`' sentence named **two** entries — `addCheckboxGroup` and, in its second
    clause, `column-growth pass` — and `mechanism_named` returns the first that matches, so
    the table's order was what put the row under the right one. #327's comment records that
    hazard.

    **[#378](https://github.com/aseeber/PyFiji/issues/378) removed the collision by building
    the widget**, so the sentence names one entry and the ordering no longer decides
    anything here. The pairing stays, because what it asserts is the row's *floor* and that
    is exactly what moved.

    **And then [#502](https://github.com/aseeber/PyFiji/issues/502) removed the second row
    from the table altogether**, by measuring that the floor #378 left it on is a wall in
    front of a click and not in front of the cell. One pair left, which is the parametrise
    doing its job: the surviving case is the one whose mechanism is still between its row
    and its cell.

    **And [#570](https://github.com/aseeber/PyFiji/issues/570) removed that one**, by
    building the plotter. The parametrise is now empty and the function is kept rather than
    deleted for the reason `MENU_GAPS`' comprehension is: this is the assertion a *new*
    refusal in this class would have to satisfy, and a deleted test asserts nothing about
    the next one. `test_this_class_owns_both_rows_and_neither_answers_notbuilt` above is
    what fails if a sentence comes back without a pair being added here.
    """
    assert cs.mechanism_named(profiler.MENU_GAPS[label]) == mechanism


def test_neither_mechanism_is_new_vocabulary():
    """**The ticket's cost to `MECHANISM_NAMES`, which is zero — and #378's, which is -2.**

    #325 added neither name: both were already there with rows, so it added a fourth row to
    one and a second to the other. [#378](https://github.com/aseeber/PyFiji/issues/378) then
    **retired** `GenericDialog.addCheckboxGroup` and `GenericDialog.enableYesNoCancel`, the
    first two names this table has lost because the mechanism landed rather than because it
    was renamed — building `ij.plugin.ScaleBar`'s own 3x2 checkbox grid and its
    `Remove Scale Bar` button built both.

    Read off `live_refusals` rather than off either module, so a row moving between tables
    shows up here.
    """
    by_mechanism = {}
    for row, sentence in cs.live_refusals().items():
        by_mechanism.setdefault(cs.mechanism_named(sentence), []).append(row)
    # **A fifth arrived, and this assertion is written as a whole set so that it would.**
    # [#389](https://github.com/aseeber/PyFiji/issues/389)'s `Image ▸ Stacks ▸ Tools  ▸ Plot
    # XY Profile` stops at `StackPlotter.run:65`, which is `new ProfilePlot(imp)` **inside a
    # loop** — the first of the five to ask for `length` profiles rather than one, and the
    # only one whose refusal is one statement below a write to the user's image.
    #
    # So the mechanism's five rows were three classes and five sentences.
    # `docs/wayfinder/stack-plotter-rows.md` §9 is `Plot XY Profile`'s account.
    #
    # **Then three of the five left without the mechanism being paid, which is the one
    # direction this whole-set assertion had never been written for.**
    # [#509](https://github.com/aseeber/PyFiji/issues/509) found that
    # `Analyze ▸ Gels`' `Plot Lanes`, `Re-plot Lanes` and `Label Peaks` never reached
    # `ProfilePlot` at all: #290 filed them here, but `GelAnalyzer.java:124-127` returns on
    # the no-first-lane guard above every arm that constructs one, so all three ended in the
    # `showMessage` notice and the arms that want the plotter are below a `return` no row of
    # the 422 gets past. `gel_analyzer.py`'s own first paragraph had said so for ten tickets
    # while its `MENU_GAPS` forty lines down said otherwise.
    #
    # The two that remain are the two whose refusals really are the constructor, and they are
    # two classes rather than one. Still a whole set rather than a count, for the reason the
    # paragraph above it records — an arrival names itself here — and now for the opposite
    # reason too: a departure does as well.
    #
    # **And then the fourth direction: the mechanism was PAID and BOTH of the two left.**
    # [#570](https://github.com/aseeber/PyFiji/issues/570) built `ij.gui.ProfilePlot`'s
    # constructor and both of its area arms, so `Plot Profile` runs — and `Plot XY Profile`
    # did **not** stay behind the name either, because `StackPlotter.run:65` constructs the
    # plotter inside a loop that now runs to its end and the wall is `:77`'s `plot.getSize()`
    # one statement past it. That row re-filed onto `ij.gui.Plot` and the entry retired.
    #
    # **Which makes this the first retirement in the vocabulary with a row still refusing on
    # the retired class.** The three line arms of `ProfilePlot` are absent and
    # `ij1/z_axis_profiler.py`'s `line` key still cites them; what no row does any more is
    # *wait* on them, and the queue's unit is rows that wait. So the whole set is asserted
    # as **absent** rather than as a smaller set, which is the only way this assertion can
    # say the difference between a name paid and a name emptied.
    #
    # **And then the fifth direction, which is the one that says what a mechanism name
    # cannot record.** [#579](https://github.com/aseeber/PyFiji/issues/579) built
    # `Plot.getSize` — `Plot.java:457-461`, **five lines** — and `Plot XY Profile` ran. The
    # name it had been filed under for three tickets was a 4,440-line class, and nothing in
    # this table, in `MECHANISM_NAMES` or in `mechanism_reach.SITES` can say *how much* of a
    # class a row wants. So the set under `ij.gui.Plot` shrinks to one, the entry survives
    # — which no retirement in this vocabulary has done on a landing that built 1,565 lines
    # of its class — and `Plot Z-axis Profile` is the label that keeps it, because
    # `ZAxisProfiler.java:108`'s one `setStyle` call selects `drawShape` and `fillShape`
    # where this row's one `getSize` call selected four statements.
    #
    # **And the fifth direction read once more, which closes it.**
    # [#587](https://github.com/aseeber/PyFiji/issues/587) built `Plot.setStyle` and the two
    # circle arms behind it, `Plot Z-axis Profile` runs, and `ij.gui.Plot` leaves this table
    # entirely. The price was about **fifteen** statements — `drawShape`'s `default:` label
    # is four `drawLine` calls and `fillShape`'s circle label is a 3x3 block of `drawDot` —
    # against the ~230 the paragraph above reached for, which is the size of both methods
    # together. So the same entry's three labels were paid at 1,565 lines, four statements
    # and fifteen, and the paragraph above made the pricing error it was written to warn
    # about, in the sentence that warns about it.
    assert "ij.gui.ProfilePlot" not in by_mechanism
    assert "Plot XY Profile" not in cs.live_refusals()
    assert "ij.gui.Plot" not in by_mechanism
    assert "Plot Z-axis Profile" not in cs.live_refusals()
    # **Three since [#301](https://github.com/aseeber/PyFiji/issues/301)**, and the third
    # is the largest class in this queue: `Analyze ▸ Analyze Particles...` reaches
    # `ParticleAnalyzer.showDialog:360` with its nine labels and nine states computed and
    # stops on the same call these two do. Asserted as the whole set rather than as a
    # count, so a fourth arrival names itself here.
    #
    # **And a fourth arrived, which is this assertion doing the job it was written for**:
    # [#354](https://github.com/aseeber/PyFiji/issues/354)'s `Analyze ▸ Tools ▸ Calibration
    # Bar...` stopped at `CalibrationBar.showDialog:196`. Its grid was the smallest of the
    # four — `addCheckboxGroup(2, 2, ...)` over **three** labels, so the last cell is empty,
    # which `ij1/particle_analyzer.py` had already recorded as the widget's behaviour from
    # the nine-in-ten side. Four rows, four classes, and no two of them asked the widget for
    # the same shape.
    #
    # **Then [#378](https://github.com/aseeber/PyFiji/issues/378) paid it, and the four went
    # four different ways** — which is the sharpest thing this assertion has recorded,
    # because a reader would expect a paid widget to turn its rows green together.
    # `ij.plugin.ScaleBar` needed the same widget and built it, so the name retired; what
    # each of the four does next was **measured** by laying its dialog out with the widget
    # present, and no two answers agree:
    #
    #   `Set Measurements...`    still blocked — 272px of spanning cell against 190 of column
    #   `Analyze Particles...`   still blocked — 240 against 196
    #   `Plots...`               still blocked — and it had said so in its own second clause
    #   `Calibration Bar...`     **fits**, so it moved to what was behind the widget
    #
    # The first three share `GridBagLayout's column-growth pass`, which is the thing the
    # widget needs and does not have. The fourth laid out under both live measurers and is
    # filed at `CalibrationBar.run:132` on `ImagePlus.flatten` instead — the statement
    # `docs/wayfinder/command-effects.tsv:372` actually reached, because `run:106-107` forces
    # `flatten` true under `IJ.isMacro()`. So paying a mechanism is not one event per row: it
    # moved three rows sideways onto a layout pass and one row **down its own class** by
    # thirty statements, and the only way to tell which was to build the dialog and measure.
    #
    # The retired name is asserted absent so this test fails if it ever comes back without a
    # row.
    assert "GenericDialog.addCheckboxGroup" not in by_mechanism
    # **And the sideways move was wrong for all three**, which
    # [#502](https://github.com/aseeber/PyFiji/issues/502) measured by driving each of the
    # seven labels on that name through `executer.run` with the sweep's own options string.
    # `GenericDialog.showDialog` returns at `:1509-1512` before `pack()`, so none of the
    # three was ever behind a layout on the arm its cell records: `Plots...` and
    # `Set Measurements...` were behind untranscribed tails of their own methods, and
    # `Analyze Particles...` behind its own `showDialog` and then its analysis. The name is
    # retired, which is what this assertion now says. The reading above stands as the
    # history: a paid widget did not move its four rows together, and three of the four
    # landed on a name that turned out not to be a floor at all.
    assert "GridBagLayout's column-growth pass" not in by_mechanism
    assert "Plots..." not in cs.live_refusals(), "the row runs"
    # **And the one row that moved *down its own class* moved a third time**
    # ([#526](https://github.com/aseeber/PyFiji/issues/526)), which is this block's reading
    # taken one step further than #378 could: `ImagePlus.flatten` is **built**, so `run:132`
    # is a call PyFiji makes, and the row stops at the `TextRoi` labels inside it. Three
    # filings, and only the last two were measured rather than read off a line number.
    assert "ImagePlus.flatten" not in by_mechanism, "built by #526"
    # **And a FOURTH filing with [#629](https://github.com/aseeber/PyFiji/issues/629)**,
    # which measured the rasterisation #526 priced: with the coverage built,
    # `ImagePlus.flatten` over that row's overlay returns a digest rather than raising,
    # because `roi.draw_roi` had no subtype test and five `TextRoi`s drew their boxes. So
    # the row stops at `ImageCanvas.java:418-419`'s fork into `TextRoi.drawText` — four
    # filings, each one closer to the statement, and the last two measured.
    assert "Java2D's antialiased coverage" not in by_mechanism, "measured by #629"
    # **And the fourth filing was the last** ([#636](https://github.com/aseeber/PyFiji/issues/636)):
    # `text_roi.draw_text` is `TextRoi.drawText:274-328` and `roi.draw_roi` forks to it on
    # the subtype, so the row **runs** and leaves this partition altogether. Four filings,
    # each one closer to the statement, the last three measured — and the fourth was still
    # not the whole answer, because `calibration_bar.add_text` had been placing every label
    # thirteen pixels low since #354 (`CalibrationBar.java:371`'s `y` is a baseline, not a
    # top edge). So the block above reads one way more: **paying a mechanism is not one
    # event per row, and paying the last mechanism is not the same as the row running.**
    assert "ij.gui.TextRoi.drawText" not in by_mechanism, "built by #636"
    assert "Calibration Bar..." not in cs.live_refusals(), "the row runs since #636"
    assert None not in by_mechanism, "every live refusal names a declared mechanism"


# ---------------------------------------------------------------------------
# 2. The finding: the dialog behind `addCheckboxGroup` cannot be laid out
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,measure", MEASURERS)
def test_the_dialog_refuses_on_the_column_growth_pass_under_every_measurer(name, measure):
    """**`Plots...` is not a row that turns green the day `addCheckboxGroup` lands.**

    `plot_defaults_dialog` is `doOptions:47-68` — everything ij1 builds before `:71` — and
    laying it out raises. Three measurers, because the claim is about the dialog's *shape*:
    ij1's own advances, a crude 7-px-per-character stand-in, and a measurer that says every
    string is zero pixels wide. The third is the one that makes the claim safe to state
    without a measured geometry, exactly as it was for `FFT Options...`.
    """
    gd, _ymin, _ymax = profiler.plot_defaults_dialog()
    with pytest.raises(NotTranscribed, match="column-growth") as raised:
        gd.layout(measure)
    assert name  # the parametrisation is the point; keep the label in the failure output
    needs, has = (float(n) for n in re.findall(r"needs (\d+(?:\.\d+)?)px where they give "
                                               r"(\d+(?:\.\d+)?)px", str(raised.value))[0])
    assert needs > has


def test_which_cell_overflows_depends_on_the_measurer_and_the_refusal_does_not():
    """The two halves of the finding, separated.

    Under a real or crude measurer the first spanning cell to overflow is the
    `---------- Plot Defaults ---------` message: 33 characters against two columns that
    between them hold a label and a six-column field. Under a zero-width measurer every
    string is 0 px and it is `Draw ticks` instead, on the 20 px left inset
    `setInsets(5, 20, 0)` gave it — 39 px against 38, which is the checkbox's own peer
    padding against a label's plus a text field's.

    **So the cell moves and the verdict does not**, which is the difference between a
    refusal that depends on a font and one that depends on a dialog.
    """
    kinds = {}
    for name, measure in MEASURERS:
        gd, _ymin, _ymax = profiler.plot_defaults_dialog()
        with pytest.raises(NotTranscribed) as raised:
            gd.layout(measure)
        kinds[name] = str(raised.value).split(" spanning")[0].removeprefix("a ")
    assert kinds == {"real": "Label", "crude": "Label", "zero": "Checkbox"}


def test_this_dialog_has_five_labelled_fields_so_neither_column_is_zero_wide():
    """**Why the third row is a different reading and not a third instance.**

    `arrange_grid`'s docstring explained the two rows before this one by *"a dialog with no
    `addNumericField`, `addStringField` or `addChoice` in it has no single-column cell at all
    and both columns come out 0 px wide."* True of those two, and this dialog calls
    `addNumericField` five times — so the sufficient cause is asserted absent here while the
    refusal is asserted present above.
    """
    assert DO_OPTIONS_BODY.count("gd.addNumericField") == 5
    for absent in ("addStringField", "addChoice", "addSlider"):
        assert absent not in DO_OPTIONS_BODY, absent

    gd, _ymin, _ymax = profiler.plot_defaults_dialog()
    singles = [c for c in gd.cells if c.gridwidth == 1]
    assert len(singles) == 10, "five label/field pairs"
    assert all(c.preferred_size(real)[0] > 0 for c in singles)


def test_arrange_grids_docstring_now_says_the_cause_was_not_necessary():
    """The correction, asserted in the direction that fails if somebody reverts it.

    `test_fft.py` does the same thing one sentence up — it asserts the struck-through
    *"Nothing measured reaches that"* — and the reason is the same: a docstring that explains
    a refusal by a cause the refusal does not need is a sentence a reader will trust.

    **The count in that heading went three to four with
    [#302](https://github.com/aseeber/PyFiji/issues/302)**, which is the same ratchet firing
    in the same place as `test_fft`'s: `Edit ▸ Options ▸ Roi Defaults...` is the fourth row to
    reach the raise. This ticket's own sentence — *sufficient and it is not necessary* — is
    what that row confirms from a third fielded dialog, and it is asserted here unchanged.

    **Four to five with [#308](https://github.com/aseeber/PyFiji/issues/308)**, whose row is
    the second fielded dialog to reach the raise after this one — `File ▸ Page Setup...` has an
    `addNumericField` and refuses on a checkbox spanning its two columns. So *sufficient and
    not necessary* now has two instances rather than one, which is what turns it from a
    correction into a rule; the assertion on that phrase below is unchanged and is the point.
    """
    doc = generic_dialog.arrange_grid.__doc__
    assert "**Six rows reach it" in doc, (
        "#317 added Image > Hyperstacks > Reduce Dimensionality... -- see "
        "tests/test_fft.py's docstring, which carries the ledger for this numeral")
    assert "sufficient and it is not necessary" in doc
    assert "profiler.plot_defaults_dialog" in doc
    assert "166 px against their 132" in doc


# ---------------------------------------------------------------------------
# 3. The row's own door, and what it does not write
# ---------------------------------------------------------------------------

def test_a_click_on_this_row_raises_in_the_layout_and_a_macro_does_not():
    """~~A click. `executer` raises the `MENU_GAPS` sentence and the class raises the same
    one.~~

    **There is no `MENU_GAPS` sentence any more** and the two doors have stopped agreeing,
    which is [#502](https://github.com/aseeber/PyFiji/issues/502)'s finding rather than a
    regression: `do_options` runs to its last statement under macro options and raises in
    `generic_dialog.arrange_grid` without them. Both are asserted, because the whole of the
    ticket is that these are two different arms and the row had been filed under the one
    its reference never took.

    The raise is `arrange_grid`'s own sentence and not one this module wrote -- the
    `_refuse("set")` that used to stand at `:69-71` is gone, so what a click gets is the
    geometry.
    """
    generic_dialog.measurer = lambda: crude
    generic_dialog.show_listener = lambda _gd: None
    with pytest.raises(NotTranscribed, match="column-growth pass") as raised:
        executer.run("Plots...")
    assert "spanning 2 columns" in str(raised.value)
    assert "Profiler.doOptions" not in str(raised.value)
    assert "set" not in profiler.NOT_TRANSCRIBED


def _eleven():
    """The eleven settings `doOptions` writes, in `:81-97`'s order — the tuple both tests
    below read, so a reading added to one cannot be missing from the other."""
    return (plot_window.no_ticks, plot_window.interpolate, plot_window.list_values,
            plot_window.get_auto_close(), plot_window.plot_width(),
            plot_window.plot_height(), plot_window.get_default_font_size(),
            profile_plot.get_fixed_min(), profile_plot.get_fixed_max(),
            prefs.vertical_profile, prefs.auto_live_plots)


def test_the_measured_arm_moves_the_two_statics_both_committed_readings_name():
    """~~The cost of stopping at `:71`, stated as the two writes that do not happen.~~
    **The two writes, happening** — #150's landing rule for this row.

    ij1's measured arm moves exactly two `PlotWindow` statics — `:86` sets `noTicks` false to
    true and `:96` sets `interpolate` true to false, both because `getNextBoolean` discards a
    checkbox's default under macro options.
    [#502](https://github.com/aseeber/PyFiji/issues/502) transcribed `:73-109` and this is
    the arm reproducing them, driven through `executer.run` with the options string
    `tools/command_effects.js` uses (`:517`).

    **Nine of the eleven do not move and that is the sharper half.** `plotWidth`,
    `plotHeight` and the font size are re-read off the dialog's own fields and written back
    unchanged; `listValues` and `autoClose` were already false; the y-axis pair goes to
    `(0.0, 0.0)` through `:104-106` because `fixedScale` comes back false and
    `wasFixedScale` was false too. So the cell being `-` is consistent with the row doing its
    whole job, which is why the statics and not a digest are the oracle here.
    """
    executer.register_menu_rows()
    # See `tests/test_printer.py`'s note on the same two lines: both are process-wide, this
    # module's `_clean` clears them after rather than before, and an earlier module's
    # refusal is still standing when this test starts.
    IJ.logs.clear()
    macro.reset_abort()
    before = _eleven()
    assert before == (False, True, False, False, 600, 340, 14, 0.0, 0.0, False, False), (
        "ij1's own declarations, and the two the macro arm moves are the first two")
    threading.current_thread().name = "Run$_test_profiler"
    macro.set_options("path=x.tif", threading.current_thread())
    try:
        executer.run("Plots...")
    finally:
        macro.set_options(None, threading.current_thread())
    after = _eleven()
    assert after == (True, False, False, False, 600, 340, 14, 0.0, 0.0, False, False)
    assert (before[0], after[0]) == (False, True), "noTicks, Profiler.java:86"
    assert (before[1], after[1]) == (True, False), "interpolate, Profiler.java:96"
    assert IJ.logs == [] and macro.aborted() is False


def test_a_click_still_writes_nothing_because_it_cannot_reach_a_write():
    """The other arm, and the half of the old assertion that survives.

    Every assignment in `doOptions` is below `showDialog` at `:73`, and a click raises inside
    it — so the eleven are untouched for ij1's reason rather than for a refusal PyFiji wrote.
    That is the same shape `tests/test_printer.py` ended up with on the same commit, on a
    different class.
    """
    generic_dialog.measurer = lambda: crude
    generic_dialog.show_listener = lambda _gd: None
    before = _eleven()
    with pytest.raises(NotTranscribed, match="column-growth pass"):
        profiler.Profiler().do_options()
    assert _eleven() == before


def test_the_two_writes_pyfiji_misses_are_the_two_both_committed_readings_name():
    """`static-writers.tsv` row 13 and `tools/empty_cells.py`'s ruling, read together.

    Two assets measured this row independently and they agree on the same pair. Read here
    rather than restated in the module, so the module's sentence about them has an oracle.
    """
    import io

    tsv = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
           / "static-writers.tsv")
    rows = [line.split("\t") for line
            in io.open(tsv, encoding="utf-8").read().splitlines()[1:]]
    header = io.open(tsv, encoding="utf-8").read().splitlines()[0].split("\t")
    ours = [dict(zip(header, r)) for r in rows if r[0] == "Plots..."]
    assert len(ours) == 1, "one committed write for this row, and it is interpolate"
    assert ours[0]["target"] == "PlotWindow.interpolate"
    assert ours[0]["site"] == "Profiler.java:96"
    assert (ours[0]["default"], ours[0]["wrote"]) == ("true", "false")

    from empty_cells import RULINGS                                # noqa: E402

    ruling = " ".join(RULINGS["Plots..."])
    assert "PlotWindow.noTicks from false to true" in ruling
    assert "PlotWindow.interpolate from true to false" in ruling

    # And both writes are below `:71`, which is the whole reason PyFiji reproduces
    # neither. The **assignment** form on both sides, because both fields are also *read*
    # above the checkbox group -- `:59` and `:70` fill the widgets from them -- so a test
    # on the bare name would pass for the wrong reason.
    before, after = DO_OPTIONS_BODY.split("addCheckboxGroup")
    for write in ("PlotWindow.noTicks = ", "PlotWindow.interpolate = "):
        assert write not in before, write
        assert write in after, write


# ---------------------------------------------------------------------------
# 4. `Plot Profile`: the guard PyFiji can run, and the arm the reference measured
# ---------------------------------------------------------------------------

def test_both_measured_cells_carry_a_rectangle_and_so_reach_the_constructor():
    """**The row's verdict, read off the reference rather than off the source.**

    `getPlot:33` admits a line, a rectangle or a rotated rectangle. Both specimens' `pre_`
    columns say `roi=32,32,16,16`, so both take the second disjunct, and both cells record a
    third image titled `Plot of s` at 696x405. There is no measured arm of this row that
    misses `new ProfilePlot`, which is what makes the refusal a reading of the measurement.
    """
    row = ROWS["Plot Profile"]
    for letter in ("a", "b"):
        assert "roi=32,32,16,16" in row[f"pre_{letter}"]
        assert "img.title=Plot of s" in row[f"after_{letter}"]
        assert "img.w=696" in row[f"after_{letter}"]
        assert "img.h=405" in row[f"after_{letter}"]
    assert row["tier"] == "specimen-dependent"
    assert row["outcome"] == "OK"


@pytest.mark.parametrize("roi_type", [roi_module.RECTANGLE, roi_module.LINE,
                                      roi_module.POLYLINE, roi_module.FREELINE,
                                      roi_module.ANGLE])
def test_every_admitted_selection_reaches_the_constructor(roi_type):
    """The five types `:33` admits that PyFiji can make, each reaching `:38`.

    `ANGLE` is in the list because `Roi.isLine()` is a **range** (`Roi.java:2311-2313`) and
    `ANGLE` is inside it — which is not obvious from the menu and is exactly the kind of thing
    a transcription that wrote the three line types out as a set would get wrong.

    ~~each refusing by name~~: [#570](https://github.com/aseeber/PyFiji/issues/570) built the
    constructor, and what the five types now split on is **which profile arm** `:71-81`
    takes. A rectangle is the only one this port can walk — the four line types all end in
    `ij.gui.Line.getPixels`, which `profile_plot.NOT_TRANSCRIBED["line"]` names — so the
    assertion is that the guard admits all five and that the refusal below it has moved one
    class down. That is a strictly better test than the old one: it would have passed on a
    port whose guard admitted nothing at all, because every path raised the same sentence.
    """
    subject = profiler.Profiler()
    if roi_type in (roi_module.POLYLINE, roi_module.FREELINE):
        subject.imp = _image_with(
            roi_module.Roi(0, 0, 8, 8, type=roi_type, xs=(0, 4, 8), ys=(0, 4, 8))
        )
        assert subject.get_plot() is not None
        subject.imp = _image_with(
            roi_module.Roi(0, 0, 8, 8, type=roi_type, xs=(0, 4, 8), ys=(0, 4, 8), stroke_width=3.0)
        )
        with pytest.raises(NotTranscribed, match=r"getWideLineProfile:297-321"):
            subject.get_plot()
        return
    subject.imp = _image_with(roi_module.Roi(0, 0, 8, 8, type=roi_type))
    assert subject.get_plot() is not None


@pytest.mark.parametrize("roi_type", [roi_module.OVAL, roi_module.POLYGON,
                                      roi_module.FREEROI, roi_module.TRACED_ROI,
                                      roi_module.POINT, roi_module.COMPOSITE])
def test_every_rejected_selection_gets_the_error_and_no_refusal(roi_type):
    """The other six types, each taking `:34-36` instead.

    `POINT` is the one worth naming: it is admitted by `isLineOrPoint` and rejected by
    `isLine`, so a transcription that reused the predicate PyFiji already had would have
    plotted a point selection. That is why `roi.is_line` was added rather than reused.
    """
    subject = profiler.Profiler()
    subject.imp = _image_with(roi_module.Roi(0, 0, 8, 8, type=roi_type))
    assert subject.get_plot() is None
    assert IJ.logs == ["<<error>> Plot Profile: Line or rectangular selection required"]


def test_no_selection_errors_once_and_then_goes_quiet():
    """`:34-36`'s `firstTime` gate, which is the live-plot arm seen from a click.

    The first call errors; a second call on the same instance does not, because `run:21`
    clears the flag between them. Nothing PyFiji can click makes that second call — `Executer`
    builds a new `Profiler` per row — so this asserts the field's behaviour directly, and it
    is the field the live-plot thread will read when `ij.gui.PlotWindow` lands.
    """
    subject = profiler.Profiler()
    subject.imp = _image_with(None)
    assert subject.get_plot() is None
    assert len(IJ.logs) == 1
    subject.first_time = False
    assert subject.get_plot() is None
    assert len(IJ.logs) == 1, ":34 gates the dialog and not the return"


def test_a_click_with_no_selection_errors_and_returns(staged):
    """The whole row, through `executer`, on the arm PyFiji can run.

    The precondition's rectangle is deleted first, which is what makes this the *unmeasured*
    arm: no committed cell has a specimen without a selection. So this is a transcription
    asserted against its citation, and the module docstring is the label saying so.
    """
    imp = WindowManager.current_image
    imp.roi = None
    subject = profiler.Profiler()
    subject.run("plot")
    assert subject.imp is imp, ":17 -- IJ.getImage()"
    assert IJ.logs == ["<<error>> Plot Profile: Line or rectangular selection required"]


def test_the_click_on_the_measured_state_runs_to_a_plot(staged):
    """The arm the reference took: the precondition's own rectangle, straight to `:38`.

    ~~refuses at the constructor~~ since
    [#570](https://github.com/aseeber/PyFiji/issues/570). The digest is
    `tests/test_plot.py`'s; what this asserts is the *row*, end to end through `Executer`
    with the specimen staged by `command_survey.precondition` — a third image titled
    `Plot of s`, carrying the two properties `img.prop=2:…` counts.
    """
    assert WindowManager.current_image.roi.bounds_rect() == (32, 32, 16, 16)
    executer.run("Plot Profile")
    plot_imp = WindowManager.current_image
    assert plot_imp.title == "Plot of s"
    assert (plot_imp.width, plot_imp.height) == (696, 405)
    assert plot_imp.get_property("Label") == "horizontal"
    assert plot_imp.get_property(plot.PROPERTY_KEY) is not None


def test_plot_vertically_comes_from_the_preference_and_the_alt_key_is_dead_here(staged):
    """`:19`, `Prefs.verticalProfile || IJ.altKeyDown()`.

    `IJ.alt_key_down` is false for every PyFiji gesture — `ij.py` says so at the accessor —
    so the preference decides this alone. Asserted in both directions, because the field is
    what `ProfilePlot(imp, verticalPlot)` will be handed and a transcription that dropped the
    disjunct would look identical today.

    A staged specimen rather than a stand-in, because `run:17` reads `IJ.getImage()` over
    whatever the caller put in the field — which is the reason `get_plot`'s own tests set
    `imp` directly and this one cannot.
    """
    WindowManager.current_image.roi = None
    subject = profiler.Profiler()
    subject.run("plot")
    assert subject.plot_vertically is False
    assert IJ.alt_key_down() is False

    prefs.vertical_profile = True
    other = profiler.Profiler()
    other.run("plot")
    assert other.plot_vertically is True


def test_get_source_image_is_the_only_plotmaker_method_pyfiji_can_honour():
    """`getSourceImage`, `:42-44`. The interface's other method refuses."""
    subject = profiler.Profiler()
    subject.imp = _image_with(None)
    assert subject.get_source_image() is subject.imp


def test_run_has_no_else_so_an_unknown_argument_takes_the_plot_arm(staged):
    """`:13`'s single test, sliced out of ij1 rather than described.

    A one-armed `if` and no `else`, so anything that is not `set` is the plot. That is ij1's
    behaviour and not a simplification here, which is worth an assertion because
    `options.run` transcribes the *opposite* shape one class over — a chain whose unknown
    argument returns having done nothing.
    """
    run_body = JAVA.split("public void run(String arg) {")[1].split("\n\t}")[0]
    assert run_body.count("if (arg") == 1
    assert "else" not in run_body

    WindowManager.current_image.roi = None
    profiler.Profiler().run("no such argument")
    assert IJ.logs == ["<<error>> Plot Profile: Line or rectangular selection required"]


# ---------------------------------------------------------------------------
# 5. `pp.options` round-trips and no setting in it does
# ---------------------------------------------------------------------------

def test_the_bit_the_initialiser_reads_is_not_the_bit_savepreferences_writes():
    """**The finding behind `prefs.PLOT_OPTIONS`, sliced out of `PlotWindow.java`.**

    Six named bits. The static initialiser masks exactly one out of the word and
    `savePreferences` builds a fresh local word containing exactly one, and they are
    different bits. So the key has a load site and a save site — `Key.persisted` says true —
    and carries no *setting* across a restart at all.
    """
    # Sliced from the `OPTIONS` declaration to the line after the last bit, so the four
    # other `private static final int`s in this file -- WIDTH, HEIGHT, FONT_SIZE and
    # NUM_MENU_ITEMS -- are outside the window rather than filtered out by name.
    block = PW_JAVA.split('private static final String OPTIONS = "pp.options";')[1]
    bits = re.findall(r"private static final int (\w+) = (\d+);",
                      block.split("private static String")[0])
    assert dict(bits) == {"SAVE_X_VALUES": "1", "AUTO_CLOSE": "2", "LIST_VALUES": "4",
                          "INTERPOLATE": "8", "NO_GRID_LINES": "16", "NO_TICKS": "32"}

    read = [name for name, _ in bits if f"options&{name}" in PW_STATIC_BLOCK]
    written = [name for name, _ in bits if f"options |= {name}" in PW_SAVE_BODY]
    assert read == ["AUTO_CLOSE"]
    assert written == ["INTERPOLATE"]
    assert set(read).isdisjoint(written)

    assert prefs.PLOT_OPTIONS.persisted is True
    assert prefs.PLOT_OPTIONS.default == 1, "SAVE_X_VALUES, which nothing masks out"
def test_pp_options_has_nothing_in_the_middle_where_prefs_options_does():
    """The contrast that makes the finding above a finding rather than a repeat.

    A bitfield with bits on one side only is already modelled here: `prefs.Bit.loaded` records
    bits `Prefs.loadOptions` no longer reads, and `prefs.INERT_DIFFERENCES` names four of
    `prefs.options`'. What `pp.options` adds is that it has **nothing in the middle** —
    `prefs.options` also has bits that round-trip, so a setting can survive it, and here none
    can. Asserted as the comparison, so the day a `pp.options` bit is connected at both ends
    this test is what says the sentence has to change.
    """
    assert any(b.loaded for b in prefs.OPTIONS_BITS), (
        "prefs.options still has a bit loadOptions reads; the contrast is the finding")
    assert not all(b.loaded for b in prefs.OPTIONS_BITS), (
        "and one it does not -- prefs.Bit.loaded's whole reason")
    assert len(prefs.INERT_DIFFERENCES) == 4

    bits = re.findall(r"private static final int (\w+) = (\d+);",
                      PW_JAVA.split('private static final String OPTIONS = "pp.options";')[1]
                      .split("private static String")[0])
    read = {name for name, _ in bits if f"options&{name}" in PW_STATIC_BLOCK}
    written = {name for name, _ in bits if f"options |= {name}" in PW_SAVE_BODY}
    assert read and written and not (read & written), "one bit each way and no overlap"


def test_savepreferences_reads_the_y_axis_pair_into_two_dead_locals():
    """`:779-780`, and the reason `profile_plot`'s docstring names them.

    `savePreferences` opens by reading `ProfilePlot.getFixedMin()` and `getFixedMax()` into
    locals called `min` and `max`, and then never mentions either again. Two dead locals are
    the whole residue of whatever used to persist the fixed y-axis, and they are why the pair
    looks like a preference and is not one.
    """
    assert "double min = ProfilePlot.getFixedMin();" in PW_SAVE_BODY
    assert "double max = ProfilePlot.getFixedMax();" in PW_SAVE_BODY
    body_after = PW_SAVE_BODY.split("getFixedMax();")[1]
    assert "min" not in body_after and "max" not in body_after
    for absent in ("fixedMin", "fixedMax", "PROFILE"):
        assert absent not in PW_SAVE_BODY, absent


def test_the_three_keys_that_do_round_trip_are_read_at_class_load(tmp_path):
    """`pp.width`, `pp.height` and `pp.fontsize`, off a file rather than off the defaults.

    `plot_window`'s four lazy fields answer *unread* as `None`, so this is also the assertion
    that the deferral works: the file is written, then loaded, and only then asked — which is
    the ordering `prefs.PrefsLoadedTooLate` exists to enforce and which a module-level read
    would have broken.
    """
    path = tmp_path / prefs.PREFS_NAME
    path.write_text("pp.width=901\npp.height=444\npp.fontsize=22\npp.options=2\n",
                    encoding="utf-8")
    prefs.reset()
    plot_window.reset()
    prefs.load(path)
    assert (plot_window.plot_width(), plot_window.plot_height()) == (901, 444)
    assert plot_window.get_default_font_size() == 22
    assert plot_window.font_size() == 22, ":58 -- fontSize = defaultFontSize, once"
    assert plot_window.get_auto_close() is True, "AUTO_CLOSE is the one bit :107 reads"


def test_the_font_size_floor_is_nine_and_is_silent():
    """`setDefaultFontSize`, `:920-923` — `if (size < 9) size = 9;` and no message.

    Sliced out of ij1 as well as exercised, because the floor is the kind of clamp a
    transcription drops: it changes a value the user typed and says nothing about it.
    """
    setter = PW_JAVA.split("public static void setDefaultFontSize(int size) {")[1].split(
        "\n\t}")[0]
    assert "if (size < 9) size = 9;" in setter
    assert "showMessage" not in setter and "error" not in setter

    plot_window.set_default_font_size(4)
    assert plot_window.get_default_font_size() == 9
    plot_window.set_default_font_size(40)
    assert plot_window.get_default_font_size() == 40
    assert plot_window.font_size() == 14, "the drawing size is not updated -- :58 ran once"


def test_neither_prefs_field_this_dialog_writes_has_a_preference_site():
    """`Prefs.verticalProfile` and `Prefs.autoLivePlots`, `disable_undo`'s shape.

    Plain `public static boolean`s with no line in `loadOptions`, no line in `saveOptions` and
    no bit in either options word — so every launch starts at the declaration. Sliced out of
    `Prefs.java`, which is what makes it a reading rather than a claim.
    """
    prefs_java = (IJ1 / "Prefs.java").read_text(encoding="utf-8")
    load = prefs_java.split("static void loadOptions() {")[1].split("\n\t}")[0]
    save = prefs_java.split("static void saveOptions(Properties prefs) {")[1].split(
        "\n\t}")[0]
    for field in ("verticalProfile", "autoLivePlots"):
        assert f"public static boolean {field}" in prefs_java
        assert field not in load, field
        assert field not in save, field
    assert prefs.vertical_profile is False and prefs.auto_live_plots is False


# ---------------------------------------------------------------------------
# 6. `ProfilePlot`'s two statics, and `Roi.isLine`
# ---------------------------------------------------------------------------

def test_set_min_and_max_validates_nothing_and_the_caller_is_what_orders_the_pair():
    """`ProfilePlot.setMinAndMax`, `:168-172` — two assignments and `IJ.register`.

    No `min<=max` test here; `Profiler.doOptions:103-107` is what swaps them. So a caller
    reaching this method directly can leave the pair inverted, and nothing in this class will
    say so. Both halves asserted: the source has no comparison, and the function stores what
    it is given.
    """
    setter = PP_JAVA.split("public static void setMinAndMax(double min, double max) {")[
        1].split("\n\t}")[0]
    assert "if" not in setter and ">" not in setter and "<" not in setter

    profile_plot.set_min_and_max(9.0, 2.0)
    assert (profile_plot.get_fixed_min(), profile_plot.get_fixed_max()) == (9.0, 2.0)
    profile_plot.reset()
    assert (profile_plot.get_fixed_min(), profile_plot.get_fixed_max()) == (0.0, 0.0)


def test_the_fixed_scale_checkbox_is_the_two_numbers_and_not_a_third_field():
    """`:49`, `fixedScale = ymin!=0.0 || ymax!=0.0` — derived, and stored nowhere.

    So `Minimum Y`, `Maximum Y` and *Fixed y-axis scale* are two doubles wearing three
    widgets, and `(0, 0)` is `getFixedMin`'s documented auto-scale sentinel. Asserted through
    the dialog the row builds, which is the only place PyFiji computes it.
    """
    gd, ymin, ymax = profiler.plot_defaults_dialog()
    tick = [c for c in gd.cells if c.text == "Fixed y-axis scale"][0]
    assert (ymin, ymax) == (0.0, 0.0) and tick.state is False

    profile_plot.set_min_and_max(0.0, 12.0)
    gd, ymin, ymax = profiler.plot_defaults_dialog()
    tick = [c for c in gd.cells if c.text == "Fixed y-axis scale"][0]
    assert (ymin, ymax) == (0.0, 12.0) and tick.state is True, "an `or`, not an `and`"
    assert "Auto-scaling is used if min=max=0" in PP_JAVA


def test_is_line_is_a_range_that_includes_angle_and_excludes_point():
    """`Roi.isLine`, `Roi.java:2311-2313`, sliced and exercised.

    The predicate PyFiji already had was `isLineOrPoint`, which differs from this one by
    exactly the type a profile plot must reject. Both boundaries are asserted, because a
    transcription off the prose in `is_line_or_point`'s own docstring — *"`LINE ||
    POLYLINE || FREELINE` plus `ANGLE`"* — would have got the set right and the range wrong
    the moment ij1 adds a type between `ANGLE` and `POINT`.
    """
    body = ROI_JAVA.split("public boolean isLine() {")[1].split("\n\t}")[0]
    assert "type>=LINE && type<=ANGLE" in body

    def line(kind):
        return roi_module.Roi(0, 0, 4, 4, type=kind).is_line()

    assert [line(k) for k in (roi_module.LINE, roi_module.POLYLINE,
                              roi_module.FREELINE, roi_module.ANGLE)] == [True] * 4
    assert line(roi_module.POINT) is False, "9 is the gap and POINT is 10"
    assert line(roi_module.RECTANGLE) is False
    assert roi_module.Roi(0, 0, 4, 4, type=roi_module.POINT).is_line_or_point() is True


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _image_with(roi):
    """An 8-bit image carrying one selection, which is all `getPlot` reads before `:38`.

    ~~The smallest thing `getPlot` reads: an object with a `roi`.~~ The stub was right while
    `:38` refused — *"a real `ImagePlus` would be staging a specimen for a method that never
    looks at one"* — and [#570](https://github.com/aseeber/PyFiji/issues/570) made `:38`
    construct a `ProfilePlot`, which reads the calibration, the processor and sixty-four
    pixels. The stub is replaced rather than widened: a fake with a `calibration` and a
    `processor` on it would be a second `ImagePlus` whose divergences nothing tests.

    The pixels are an arithmetic ramp so that a rectangle's profile is a straight line and
    a reader can see what the row would plot without running it.
    """
    import numpy as np
    from pyfiji.ij1 import image_plus

    x = np.arange(8)[None, :]
    y = np.arange(8)[:, None]
    imp = image_plus.ImagePlus("s.tif", ((x * 4 + y * 7) % 256).astype(np.uint8),
                               image_plus.GRAY8)
    imp.roi = roi
    return imp


def test_straight_line_profile_plot_and_roi_geometry():
    """`ProfilePlot` on a 1px `LINE` selection + `Roi.get_length` / `get_angle` / `get_pixels`."""
    import numpy as np
    from pyfiji.ij1 import calibration, image_plus, plot, profile_plot

    ys, xs = np.mgrid[0:256, 0:256]
    arr8 = ((xs + ys) & 0xFF).astype(np.uint8)
    imp = image_plus.ImagePlus("ramp8", arr8, image_plus.GRAY8)
    cal = calibration.Calibration()
    cal.pixel_width = 2.0
    cal.pixel_height = 3.0
    cal.set_unit("um")
    imp.set_calibration(cal)
    line = roi_module.Roi(
        10, 20, 40, 30, type=roi_module.LINE, bounds=(10.0, 20.0, 50.0, 50.0)
    )
    imp.roi = line

    assert line.get_raw_length() == 50.0
    assert line.get_length(cal) == 120.41594578792295
    assert line.get_angle(cal) == -48.366460663429805

    pp = profile_plot.ProfilePlot(imp)
    assert len(pp.profile) == 51
    assert pp.profile[0] == 30.0
    assert pp.profile[1] == 31.400000000000002
    assert pp.profile[-1] == 100.00000000000003
    assert pp.x_inc == 2.408318915758459

    subject = profiler.Profiler()
    subject.imp = imp
    result = subject.get_plot()
    assert isinstance(result, plot.Plot)


def test_wide_line_profile_refuses_straightener():
    """A line selection wider than 1px refuses cleanly via `NOT_TRANSCRIBED`."""
    from pyfiji.ij1 import profile_plot

    imp = _image_with(
        roi_module.Roi(0, 0, 6, 6, type=roi_module.LINE, stroke_width=2.0)
    )
    with pytest.raises(NotTranscribed, match=r"getWideLineProfile:297-321"):
        profile_plot.ProfilePlot(imp)
