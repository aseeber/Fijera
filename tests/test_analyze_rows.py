"""`Analyze`'s four remaining rows — #301.

`docs/wayfinder/analyze-rows.md` is the reading. This file is the evidence: every figure the
document states about a cell is read back off `docs/wayfinder/command-effects.tsv` here, and
every piece of arithmetic those rows compute before they refuse is graded against ij1's own
rules rather than against a number typed twice.

**The four rows all refuse**, so none of them can be graded by running it. What can be graded
is what each one had computed when it stopped, which is why each class keeps a `pending`
tuple, and what the cell says the reference saw.
"""
from __future__ import annotations

import csv
import io
import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))

import command_survey as cs  # noqa: E402

from pyfiji.ij1 import calibrator, curve_fitter, distribution, particle_analyzer, prefs
from pyfiji.ij1 import scale_dialog
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1 import executer
from pyfiji.ij1.executer import COMMANDS, MECHANISM_GAPS, NeedsMechanism
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed

ROOT = pathlib.Path(__file__).resolve().parents[1]
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
PREFS_FIXTURE = ROOT / "docs" / "wayfinder" / "ij-prefs-fixture.txt"

#: The ticket's four owned paths, from the issue body's `pyfiji-ticket-paths` marker.
OWNED = ("Analyze > Analyze Particles...", "Analyze > Calibrate...",
         "Analyze > Distribution...", "Analyze > Set Scale...")


def cells():
    """`paths -> (row, line number)` for the four rows, off the committed reference."""
    with EFFECTS.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        out = {}
        for lineno, row in enumerate(reader, start=2):
            if row["paths"] in OWNED:
                out[row["paths"]] = (row, lineno)
    return out


# --------------------------------------------------------------------------- the rows


def test_all_four_rows_are_registered_and_every_one_of_them_refuses():
    """The ticket's criterion, asserted where a test can see it rather than only in
    `destination_check`: each label is in the registry and a click on it refuses.

    ~~under `NeedsMechanism`~~ for three of the four. `Analyze Particles...` was
    `an unbuilt arm` from [#502](https://github.com/aseeber/PyFiji/issues/502) -- a
    `MENU_ROWS` label with an **empty** `BUILT_LABELS` beside it, which is
    `ij1/avi_writer.py:853-861`'s shape -- because the mechanism it named gates no statement
    on the arm `command-effects.tsv:348` records.

    **And [#564](https://github.com/aseeber/PyFiji/issues/564) built it**, so the criterion
    this test is named for is false for the **third** time and for the last: three of #301's
    four rows run and one is left. The arms below are the record of that, which is what the
    name is for -- it says what the menu looked like when somebody last counted it, and each
    arm says what has happened since. `tests/test_particle_analyzer.py` is where the fourth
    one's cell is asserted.
    """
    labels = ["Analyze Particles...", "Calibrate...", "Distribution...", "Set Scale..."]
    for label in labels:
        assert label in COMMANDS, label
        if label == "Analyze Particles...":
            assert COMMANDS[label][0] is particle_analyzer.ParticleAnalyzer
            assert particle_analyzer.BUILT_LABELS == (label,)
            assert label not in MECHANISM_GAPS
            assert executer.is_built(COMMANDS[label][0], label) is True
        elif label == "Set Scale...":
            # **And `Set Scale...` **runs** as of
            # [#553](https://github.com/aseeber/PyFiji/issues/553)**, which built
            # `GenericDialog.addPanel`. So the criterion this test was named for -- *every
            # one of them refuses* -- is false for the first time, 252 tickets after #301
            # measured it, and the test is kept under its old name with this arm rather
            # than renamed: the name is what a reader greps for when they want to know
            # what the menu looked like when somebody last counted it.
            assert COMMANDS[label][0] is scale_dialog.ScaleDialog
            assert label not in MECHANISM_GAPS
            assert executer.is_built(COMMANDS[label][0], label) is True
        elif label == "Calibrate...":
            # **And `Calibrate...` runs as of
            # [#562](https://github.com/aseeber/PyFiji/issues/562)**, which built
            # `GenericDialog.addTextAreas` and the two Buttons beside it. So two of #301's
            # four run, and the criterion this test is named for is false for the second
            # time — which is what makes the name worth keeping rather than correcting: it
            # records a count somebody took, and the arms below record what has happened to
            # it since.
            assert COMMANDS[label][0] is calibrator.Calibrator
            assert label not in MECHANISM_GAPS
            assert executer.is_built(COMMANDS[label][0], label) is True
        else:
            # **And `Distribution...` runs as of
            # [#598](https://github.com/aseeber/PyFiji/issues/598)**, which built
            # `ij.gui.HistogramWindow`'s second constructor and the copy of the drawing
            # behind it. **So the `else` arm is empty of refusals and this test's name is
            # false of every one of its four labels** — four tickets over 297 took them one
            # at a time, and the name is kept for the fourth time for the reason the first
            # arm gives. `tests/test_distribution.py` is where this one's cell is asserted,
            # as `tests/test_particle_analyzer.py` is for `Analyze Particles...`.
            assert COMMANDS[label][0] is distribution.Distribution, label
            assert label not in MECHANISM_GAPS, label
            assert executer.is_built(COMMANDS[label][0], label) is True
            assert NeedsMechanism is not COMMANDS[label][0]


def test_each_of_the_four_names_a_different_mechanism_and_no_two_are_the_same():
    """§0's table. Four rows, four stopping points, and no two on the same call — which is
    the whole finding and is the thing a later edit to any one module could quietly break.

    **Three of the four are still widgets and the fourth stopped being one with
    [#378](https://github.com/aseeber/PyFiji/issues/378)**, which is why this test no longer
    says *all four are widgets* in its name. That ticket built
    `GenericDialog.addCheckboxGroup` for `ij.plugin.ScaleBar`'s own dialog, so
    `Analyze Particles...` fell through to the layout underneath — measured at 240px of
    spanning cell against 196 — and the name it had carried left the vocabulary entirely.
    The property this test exists for is unchanged: four rows, four different stopping
    points."""
    # **And then [#502](https://github.com/aseeber/PyFiji/issues/502) measured that the
    # layout `Analyze Particles...` fell through to is not a stopping point for this row
    # either**: `GenericDialog.showDialog` returns at `:1509-1512` before `pack()`, so the
    # arm its cell records never asks for one. Its sentence now names the rest of its own
    # `showDialog` and then `ANALYSIS_ABSENT`, and the row is `an unbuilt arm` rather than a
    # queue entry -- so the fourth of the four has moved twice and is no longer in this
    # table at all. The property is still four rows and four different stopping points; the
    # fourth is read off its module rather than off the gap table.
    # **And [#553](https://github.com/aseeber/PyFiji/issues/553) took the third of the four
    # out of the table by building its mechanism.** `Set Scale...` has no sentence at all
    # now, so the test asserts three stopping points plus the one that is a row -- which is
    # the honest reading of a property that was about four refusals: two are still queue
    # entries, one is an unbuilt arm and one runs, and no two of the four stop in the same
    # place because one of them does not stop.
    # **And [#562](https://github.com/aseeber/PyFiji/issues/562) took the second of the
    # four out by building its mechanism**, so the table is one gap entry, one unbuilt arm
    # and **two** rows that run. The property is unchanged and is now carried by three
    # sentences rather than four: `Calibrate...`'s surviving refusal is
    # `calibrator.GLOBAL_CALIBRATION_ABSENT`, which is not a `MENU_GAPS` value and therefore
    # not answerable to the disjointness rule — read off the module, exactly as
    # `Analyze Particles...`' is, and for the same reason.
    # **And [#564](https://github.com/aseeber/PyFiji/issues/564) took the fourth out by
    # building its class**, which ends this table: one gap entry and three rows that run.
    # `Analyze Particles...` has no single stopping point any more — it has **ten**, one per
    # option `ParticleAnalyzer.NOT_TRANSCRIBED` names, and every one of them sits inside a
    # row that runs. So the property this test was written for is retired rather than
    # falsified: four rows, and the only two sentences left are not comparable to each other
    # because one is a queue entry and one is a module's own.
    # **And [#598](https://github.com/aseeber/PyFiji/issues/598) took the first out**, which
    # empties the table: `Distribution...` runs, `MECHANISM_GAPS` holds none of #301's four,
    # and the only sentence left anywhere in the ticket is `Calibrate...`' module-level one
    # and `ParticleAnalyzer`'s ten — neither of them a queue entry. So *four rows, four
    # different stopping points* is now **four rows and no stopping point that is a queue
    # entry**, which is the end state a submenu ticket is supposed to reach and the first
    # time one in this file has.
    named = {"Calibrate...": calibrator.GLOBAL_CALIBRATION_ABSENT}
    assert "ImagePlus.setGlobalCalibration" in named["Calibrate..."]
    assert "Distribution..." not in MECHANISM_GAPS
    assert len(set(named.values())) == 1
    assert "Set Scale..." not in MECHANISM_GAPS
    assert "Calibrate..." not in MECHANISM_GAPS
    assert "Analyze Particles..." not in MECHANISM_GAPS
    assert not hasattr(particle_analyzer, "NOT_TRANSCRIBED_SENTENCE")
    assert not hasattr(particle_analyzer, "ANALYSIS_ABSENT")
    # **Ten → nine with [#621](https://github.com/aseeber/PyFiji/issues/621)**, which built
    # `ij.plugin.filter.ThresholdToSelection` and so paid the `composite` arm. The paragraph
    # above says the table is *retired rather than falsified* and reads the ten as a count of
    # stopping points none of which is a queue entry; nine says the same thing with one fewer
    # stopping point, and the reading that matters is that **this number can only fall** —
    # the row has run since #564, so nothing can add an arm to it except a transcription that
    # finds an option it cannot serve, and none has.
    #
    # **NINE → TEN WITH [#638](https://github.com/aseeber/PyFiji/issues/638), AND THE CLAUSE
    # ABOVE IS WHAT IT FALSIFIES.** *"This number can only fall"* was wrong and its own
    # escape clause says how: the exception it names — *a transcription that finds an option
    # it cannot serve* — is exactly what happened, in the shape nobody anticipated. That
    # ticket **built** two of the eight `Show:` values and the count went **up**, because
    # the `show` entry had been one sentence saying two things (seven output images, and a
    # LUT file in the install) and only the first half is an output image. The second needed
    # a key of its own, `glasbey`.
    #
    # So this is a count of **sentences** and not of unbuilt arms, and a landing can raise
    # it by making a refusal more honest. That is `ij1/shape_roi.py`'s rule — *a refusal
    # that names a class rather than a statement goes stale* — arriving for an option word
    # instead of a class, and it is why the set is pinned by name in
    # `tests/test_particle_analyzer.py` rather than only by `len` here.
    #
    # **Ten → nine with the Display-results ticket**, which built `ResultsTable.addResults`
    # and `updateResults` and so paid `display`: a departure by building, as `composite` was.
    # **Nine → eight with Batch 4 (`B4-6`)**, which built `ParticleAnalyzer.update_slice_summary`
    # / `add_means` and `ResultsTable.get_default_heading` and so paid `summary`.
    # **Eight -> seven with Batch 5 (`B5-2`)**, which built `add_to_roi_manager` (`:1032`)
    # and paid `manager`.
    # **Seven -> six with Batch 24 (`B24-2`)**, which wired Ruling R2 `Overlay` and paid `overlay`.
    # **Six -> two with Batch 26 (`B26-1`)**, which built `show`, `circularity`, `insitu`, and `four`, leaving `glasbey` and `rgb`.
    assert len(particle_analyzer.NOT_TRANSCRIBED) == 2


def test_a_refusal_sentence_never_quotes_another_refusals_name():
    """#314's rule, which `command_survey.mechanism_named` enforces by first-match-wins and
    which this ticket had two chances to break: `Calibrate...` waits on the text areas *and*
    on the button panel two statements later, and `Set Scale...` names four other `add*`
    calls in its own sentence.

    Spelled through the pattern the survey matches on rather than by retyping it, so the
    assertion cannot drift from the table.
    """
    # `Set Scale...` left this loop with
    # [#553](https://github.com/aseeber/PyFiji/issues/553): it has no refusal sentence to be
    # answerable for. Its *old* sentence named four other `add*` calls and quoted none of
    # their names, which was this test's sharpest instance — kept as a sentence here rather
    # than as a dead row, because the rule is about what a refusal may say and the specimen
    # is gone rather than refuted. `addPanel` also stops being a forbidden term on the three
    # that remain, because a retired name cannot be quoted from the vocabulary.
    # `addTextAreas` stops being a forbidden term on the two that remain with
    # [#562](https://github.com/aseeber/PyFiji/issues/562), for the reason `addPanel` did at
    # #553: a retired name cannot be quoted from a vocabulary it is no longer in. What
    # replaces it on `Calibrate...` is the rule read at its tightest — that row's sentence
    # names `ImagePlus.setGlobalCalibration`, which `MECHANISM_NAMES` also has no pattern
    # for, so the row is outside the queue and the sentence is answerable to nothing. The
    # assertion is kept because the *property* is a good one for any refusal sentence.
    # `Analyze Particles...` left this loop with
    # [#564](https://github.com/aseeber/PyFiji/issues/564) and it left differently from the
    # other two: it has **ten** sentences now rather than none, and none of them is
    # answerable to the rule because none is a `MENU_GAPS` value. What is asserted instead
    # is the property the rule is for, over all ten at once — `mechanism_named` must find
    # nothing in any of them, so no arm inside a running row can be mistaken for a queue
    # entry by the survey's first-match-wins pattern.
    # `Distribution...` left this loop with
    # [#598](https://github.com/aseeber/PyFiji/issues/598), and it left the way `Set
    # Scale...` did: it has no refusal sentence to be answerable for. `HistogramWindow` also
    # stops being a forbidden term on the one that remains, for the reason `addPanel` and
    # `addTextAreas` each did — a retired name cannot be quoted from a vocabulary it is no
    # longer in, and `ij.gui.HistogramWindow` left `MECHANISM_NAMES` on the same commit.
    others = {"Calibrate...": ("addCheckboxGroup",)}
    for label, forbidden in others.items():
        # `Calibrate...` stopped being a gap entry at #562, so its sentence is not
        # answerable to the disjointness rule at all -- `live_refusals` never sees it. It is
        # read off its module.
        sentence = {"Calibrate...": calibrator.GLOBAL_CALIBRATION_ABSENT}.get(
            label) or MECHANISM_GAPS[label]
        for name in forbidden:
            assert name not in sentence, (label, name)
        assert cs.mechanism_named(sentence) is None, label
    for arm, sentence in particle_analyzer.NOT_TRANSCRIBED.items():
        assert cs.mechanism_named(sentence) is None, arm


def test_the_four_cells_are_where_the_prose_says_they_are():
    """`docs/wayfinder/analyze-rows.md` and all four module docstrings cite a line number of
    `command-effects.tsv`. A citation nothing checks is the class of claim this repository
    does not trust, so the four are read back off the file."""
    at = {paths: lineno for paths, (_row, lineno) in cells().items()}
    assert at["Analyze > Analyze Particles..."] == 348
    assert at["Analyze > Distribution..."] == 350
    assert at["Analyze > Set Scale..."] == 354
    assert at["Analyze > Calibrate..."] == 355


def test_the_two_silent_rows_moved_nothing_on_either_specimen():
    """§1. `Set Scale...` and `Calibrate...` are `--pane tier`'s `silent` predicate, and the
    prose reads both as completed clicks rather than as early returns."""
    got = cells()
    for paths in ("Analyze > Set Scale...", "Analyze > Calibrate..."):
        row = got[paths][0]
        assert row["outcome_a"] == "OK" and row["outcome_b"] == "OK"
        assert row["after_a"] == "-" and row["obs_a"] == "-"
        assert row["after_b"] == "-" and row["obs_b"] == "-"


# --------------------------------------------------------------------------- Set Scale...


def test_the_dialog_is_seeded_off_the_selection_and_the_precondition_is_a_16_pixel_square():
    """§1a's first two lines, against the cell's own `pre` term rather than against a
    number retyped here."""
    pre = cells()["Analyze > Set Scale..."][0]["pre_a"]
    assert "roi=32,32,16,16" in pre
    roi = Roi(x=32, y=32, width=16, height=16)
    assert scale_dialog.seed_from_roi(roi) == (16.0, "16.00")
    assert scale_dialog.seed_from_roi(None) == (0.0, "0.00")


def test_a_selection_that_is_neither_a_line_nor_a_rectangle_seeds_nothing():
    """`seed_from_roi`'s third case, which ij1 leaves implicit by having no `else`."""
    from pyfiji.ij1.roi import OVAL

    assert scale_dialog.seed_from_roi(Roi(x=1, y=2, width=8, height=9, type=OVAL)) == (0.0, "0.00")


def test_the_line_arm_refuses_by_name_because_ADR_0007_has_no_Line_subclass():
    from pyfiji.ij1.roi import LINE

    with pytest.raises(NotTranscribed) as caught:
        scale_dialog.seed_from_roi(Roi(x=0, y=0, width=4, height=4, type=LINE))
    assert "getRawLength" in str(caught.value)


def test_the_defaults_are_a_fixed_point_of_apply_scale():
    """§1a, and the claim the empty cell cannot make on its own: the row completes and every
    write writes back what was there. Graded as a whole-`Calibration` equality, because the
    thing being asserted is *nothing moved* and naming the fields would miss a sixth."""
    cal = Calibration()
    before = cal.copy()
    scaled = scale_dialog.apply_scale(cal, measured=16.0, known=0.0, aspect_ratio=1.0,
                                      unit="pixel")
    assert scaled is False
    assert cal == before


def test_a_real_scale_takes_the_other_arm_and_pixel_depth_is_guarded():
    """`apply_scale`'s else-arm, and the asymmetry `:100-101` puts in it: `pixelDepth`
    follows the width only when it is still ij1's default."""
    cal = Calibration()
    assert scale_dialog.apply_scale(cal, 16.0, 4.0, 1.0, "mm") is True
    assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (0.25, 0.25, 0.25)
    anisotropic = Calibration(pixel_depth=3.0)
    scale_dialog.apply_scale(anisotropic, 16.0, 4.0, 2.0, "mm")
    assert anisotropic.pixel_depth == 3.0
    assert anisotropic.pixel_height == 0.5


def test_the_unit_named_A_becomes_the_angstrom_symbol():
    cal = Calibration()
    scale_dialog.apply_scale(cal, 10.0, 1.0, 1.0, "A")
    assert cal.unit == "Å"


def test_getDecimalPlaces_short_circuits_on_a_whole_number_and_says_minus_two_on_E_notation():
    """`ij.util.Tools.getDecimalPlaces`, which `docs/wayfinder/analyze-rows.md` describes as
    *"through `image_plus.java_double_string` because `""+n` is `Double.toString` and Python's
    `repr` is not it"*. The `-2` is not a count and `IJ.d2s` reads it as *use scientific
    notation*, so it is the one answer a naive `len(str(n).split('.')[1])` could not give."""
    assert scale_dialog.get_decimal_places(16.0) == 0
    assert scale_dialog.get_decimal_places(1.5) == 1
    assert scale_dialog.get_decimal_places(1.0 / 3.0) == 4         # clamped at four
    assert scale_dialog.get_decimal_places(5e-4) == -2             # Java's "5.0E-4"
    assert scale_dialog.get_decimal_places(float("nan")) == 0
    assert scale_dialog.get_decimal_places(math.inf) == 0


def test_python_repr_would_have_answered_five_decimals_where_java_answers_minus_two():
    """The reason `get_decimal_places` goes through `image_plus.java_double_string`, stated
    as a comparison rather than as a claim: Python switches to exponent form below `1e-4`
    and Java below `1e-3`, so this is a value the two languages spell differently."""
    assert repr(5e-4) == "0.0005"
    assert scale_dialog.get_decimal_places(5e-4) == -2


def test_the_listener_says_pixel_where_run_says_pixels_for_a_scale_of_one():
    """§1's divergence: `SetScaleDialog.textValueChanged:177` has a singular arm and
    `ScaleDialog.run:60` does not. Both spellings are ij1's."""
    assert scale_dialog.scale_string(3.0, 3.0, "mm") == "1 pixel/mm"
    assert scale_dialog.scale_string(16.0, 2.0, "mm") == "8 pixels/mm"
    assert scale_dialog.scale_string(16.0, 0.0, "pixel") == scale_dialog.NO_SCALE
    assert scale_dialog.scale_string(16.0, 2.0, "pixels") == scale_dialog.NO_SCALE


def test_the_row_builds_the_dialog_pending_used_to_stand_in_for():
    """~~*"What `pending` is for: the refusal is the widget and not the state, so the state
    has to be inspectable or the claim is unfalsifiable."*~~ —
    [#553](https://github.com/aseeber/PyFiji/issues/553) built the widget, so the state is
    inspectable as the thing itself: `ScaleDialog.gd` is the dialog where `pending` was a
    four-tuple standing in for one.

    The four values are the same four and they are read off the object now. `scale` is the
    subclass's `initial_scale`, `length` its `length`, `global1` the *Global* checkbox's
    state, and `calOrig` the copy `:109` compares against — which this method no longer has
    to keep, because `run` reaches `:109` itself. So the assertion that survives is the
    first three, and the fourth is asserted by the row running at all
    (`tests/test_scale_dialog.py` §5).

    Driven under macro options, because `show_dialog` on the click arm reaches
    `arrange_grid`'s column-growth raise — this row's picture, and §5 of that file.
    """
    import threading

    from pyfiji.ij1 import macro

    class Img:
        def __init__(self):
            self.calibration = Calibration()
            self.roi = Roi(x=32, y=32, width=16, height=16)
            self.changes = False

        def set_calibration(self, cal):
            self.calibration = cal

        def repaint_window(self):
            pass

    saved = threading.current_thread().name
    threading.current_thread().name = "Run$_test_analyze_rows"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        plugin = scale_dialog.ScaleDialog()
        plugin.setup("", Img())
        plugin.run(None)
    finally:
        macro.set_options(None)
        threading.current_thread().name = saved
    gd = plugin.gd
    assert gd.initial_scale == scale_dialog.NO_SCALE
    assert gd.length == "16.00"
    assert gd.checkbox[0].state is False
    assert not hasattr(plugin, "pending")


# --------------------------------------------------------------------------- Calibrate...


def test_the_function_list_is_eighteen_entries_and_fourteen_of_them_are_the_fitters():
    """`function_list`'s layout, and the slice `Calibration`'s gate decides. Asserted against
    `curve_fitter.FIT_LIST` rather than against retyped strings, so the two cannot drift."""
    listed = calibrator.function_list(custom=False)
    assert len(listed) == calibrator.N_FITS + 4 == 18
    assert listed[0] == calibrator.NONE
    assert listed[1:15] == list(curve_fitter.FIT_LIST[:14])
    assert listed[15] == "-"
    assert listed[16:] == [calibrator.INVERTER, calibrator.UNCALIBRATED_OD]
    assert calibrator.function_list(custom=True)[18] == calibrator.CUSTOM


def test_the_fit_list_is_all_twenty_five_of_ij1s_and_the_gate_takes_the_first_fourteen():
    """ij1's own comment at `Calibrator.java:28` is *"don't set to CurveFitter.fitList.length;
    Calibration can't cope with it"*, so the two numbers are different on purpose."""
    assert len(curve_fitter.FIT_LIST) == 25
    assert calibrator.N_FITS == 14
    assert curve_fitter.FIT_LIST[curve_fitter.LOG2] == "y = a+b*ln(x-c)"
    assert curve_fitter.FIT_LIST[curve_fitter.EXP_RECOVERY] == "Exponential Recovery"


def test_the_pixel_inverter_is_a_straight_line_recovered_from_its_coefficients():
    """`default_choice`'s second arm, and the 16-bit case ij1 gets wrong: `:180` writes
    65535 and `:81` tests for 255.0, so a 16-bit inversion re-opens as *Straight Line*."""
    from pyfiji.ij1 import calibration as cal_module

    assert calibrator.default_choice(cal_module.NONE, None) == calibrator.NONE
    assert calibrator.default_choice(0, (255.0, -1.0)) == calibrator.INVERTER
    assert calibrator.default_choice(0, (65535.0, -1.0)) == "Straight Line"
    assert calibrator.default_choice(cal_module.UNCALIBRATED_OD, None) == calibrator.UNCALIBRATED_OD
    assert calibrator.default_choice(cal_module.CUSTOM, None) == calibrator.CUSTOM


def test_get_means_is_empty_until_something_measures():
    """`Analyzer.getUMeans()` is `None` until `saveResults` runs, and `saveResults` is in the
    refusing arm — so the left column of a dialog nobody can draw would open empty anyway."""
    assert calibrator.get_means() == ""


def test_the_row_runs_and_the_state_pending_stood_in_for_is_what_the_dialog_read_back():
    """~~*"the row stops at `addTextAreas` with its choice list already built"*~~ — the row
    **runs** as of [#562](https://github.com/aseeber/PyFiji/issues/562), and `pending` is
    now what `showDialog` *read back* rather than what it had computed when it stopped.

    The same four values, asserted the same way. `scale_dialog.ScaleDialog.pending` made the
    same move at #553 and the same bet came in: every value was right before anything could
    read it through a widget.

    Driven under macro options, because this dialog's picture has the same wall
    `Set Scale...`'s does.
    """
    import threading

    from pyfiji.ij1 import macro
    from pyfiji.ij1.image_plus import GRAY8

    class Img:
        image_type = GRAY8

        def __init__(self):
            self.calibration = Calibration()

        def set_calibration(self, cal):
            self.calibration = cal

        def get_bit_depth(self):
            return 8

        def repaint_window(self):
            pass

    saved = threading.current_thread().name
    threading.current_thread().name = "Run$_test_analyze_rows"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        plugin = calibrator.Calibrator()
        plugin.setup("", Img())
        plugin.run(None)
    finally:
        macro.set_options(None)
        threading.current_thread().name = saved

    functions, choice, unit, x_text, y_text = plugin.pending
    assert functions == calibrator.function_list(False)
    assert choice == calibrator.NONE
    assert (x_text, y_text) == ("", "")
    assert unit == calibrator.cal_module.DEFAULT_VALUE_UNIT
    # `:101-102`'s `IJ.isMacro()?false:...` — a macro opens with both boxes clear, which is
    # what keeps `GLOBAL_CALIBRATION_ABSENT` off the arm the committed cell records.
    assert plugin.global2 is False and plugin.show_plot_flag is False


def test_a_ticked_global_calibration_box_is_the_one_refusal_left_below_the_dialog():
    """`calibrate:199` and ADR 0007 §7. The box is clear on every macro, so this is the
    arm a *hand* click reaches and the reference never did — which is why the row runs and
    the sentence survives."""
    from pyfiji.ij1.image_plus import GRAY8

    class Img:
        image_type = GRAY8

        def __init__(self):
            self.calibration = Calibration()

        def set_calibration(self, cal):
            self.calibration = cal

        def get_bit_depth(self):
            return 8

        def repaint_window(self):
            pass

    plugin = calibrator.Calibrator()
    plugin.setup("", Img())
    plugin.global2 = True
    with pytest.raises(NotTranscribed) as caught:
        plugin.calibrate(plugin.imp)
    assert "setGlobalCalibration" in str(caught.value)
    assert "ADR 0007" in str(caught.value) or "section 7" in str(caught.value)


def test_get_data_deletes_every_character_but_ten_and_says_nothing():
    """`getData:366-373`, and the comma is the trap: it survives the filter and is not a
    separator, so `1,2` is one token, fails `Double.valueOf` and comes back `0.0`."""
    assert calibrator.get_data("1 2 3") == [1.0, 2.0, 3.0]
    assert calibrator.get_data("12 apples") == [12.0]
    assert calibrator.get_data("1e3") == [13.0]
    assert calibrator.get_data("1,2") == [0.0]
    assert calibrator.get_data("") == []
    assert calibrator.get_data("1\t2") == [12.0], "a tab is not one of the ten"


def test_the_refusal_and_the_dialog_method_are_one_object_and_not_two_equal_strings():
    """§5. `ij1/calibrator.py` has no refusal constant of its own — the widget raises — so
    this is the identity a `_refuse` helper buys, bought for free.

    ~~*"`batch_converter._refuse`"*~~ was the comparison until
    [#561](https://github.com/aseeber/PyFiji/issues/561), which deleted that helper by making
    the row run. **`ij1/batch_processor.py` took this arrangement instead**, and on the same
    constant: its two `MENU_GAPS` values are now `GenericDialog.TEXT_AREAS_ABSENT` itself, so
    three rows across two submenus are one object. A row named here as the counter-example has
    become a second instance of the thing."""
    # ~~`assert calibrator.NOT_TRANSCRIBED_SENTENCE is GenericDialog.TEXT_AREAS_ABSENT`~~ —
    # **the shared object retired with the widget**
    # ([#562](https://github.com/aseeber/PyFiji/issues/562)), and the arrangement it was
    # named for is what made the retirement one edit: three rows across two submenus held
    # the dialog class's own constant, so building the method emptied all three entries with
    # nothing to grep for. The identity this test asserted is therefore the reason it has
    # nothing left to assert, which is the best outcome available to a test about drift.
    #
    # What is asserted instead is the negative: the constant is gone, this module owns its
    # own sentence again, and that sentence is **not** a `MENU_GAPS` value — so there is no
    # second spelling to drift from.
    assert not hasattr(GenericDialog, "TEXT_AREAS_ABSENT")
    assert "Calibrate..." not in MECHANISM_GAPS
    assert calibrator.GLOBAL_CALIBRATION_ABSENT not in MECHANISM_GAPS.values()
    assert calibrator.GLOBAL_CALIBRATION_ABSENT is not calibrator.CALIBRATE_ABSENT


# --------------------------------------------------------------- Analyze Particles...


def read_fixture_key(key):
    """One key off the redacted copy of the team's `IJ_Prefs.txt`."""
    for line in io.open(PREFS_FIXTURE, encoding="utf-8"):
        name, _, value = line.partition("=")
        if name == key:
            return value.strip()
    raise AssertionError(f"{key} is not in the fixture")


def test_the_teams_options_word_ticks_four_boxes_where_ij1s_default_ticks_one():
    """§2a, with both words read rather than retyped: the fixture's own line supplies one and
    `prefs.AP_OPTIONS.default` the other. The prose's arithmetic is asserted as the
    decomposition rather than as the literal, so a wrong bit cannot pass by matching 264257."""
    measured = int(read_fixture_key("ap.options"))
    assert measured == (particle_analyzer.OVERLAY | particle_analyzer.ADD_TO_MANAGER
                        | particle_analyzer.CLEAR_WORKSHEET | particle_analyzer.SHOW_RESULTS)
    assert prefs.AP_OPTIONS.default == particle_analyzer.CLEAR_WORKSHEET

    ticked = [label for label, state
              in zip(particle_analyzer.CHECKBOX_LABELS,
                     particle_analyzer.checkbox_states(measured)) if state]
    assert ticked == ["Display results", "Clear results", "Overlay", "Add to Manager"]

    shipped = [label for label, state
               in zip(particle_analyzer.CHECKBOX_LABELS,
                      particle_analyzer.checkbox_states(prefs.AP_OPTIONS.default)) if state]
    assert shipped == ["Clear results"]


def test_the_nine_labels_and_the_nine_bits_pair_positionally():
    assert len(particle_analyzer.CHECKBOX_LABELS) == 9
    assert len(particle_analyzer.CHECKBOX_BITS) == 9
    assert len(particle_analyzer.checkbox_states(0)) == 9
    assert particle_analyzer.checkbox_states(0) == [False] * 9


def test_the_preference_key_has_no_dot_and_so_is_reachable_by_neither_set_nor_savePluginPrefs():
    """§2b. `prefs.Key.dotted` is the property that decides, and this is the first key here
    whose plugin owns it and which still lives in the undotted block."""
    assert prefs.AP_OPTIONS.name == "ap.options"
    assert prefs.AP_OPTIONS.dotted is False
    assert prefs.AP_OPTIONS.persisted is True


def test_the_selection_is_restored_only_on_the_last_slice_which_is_never_slice_one_of_a_stack():
    """§2's oracle. The two stack sizes are read off the cell's own `pre` terms, so the
    claim is about the specimens the reference used and not about two numbers typed here."""
    row = cells()["Analyze > Analyze Particles..."][0]
    sizes = []
    for term in (row["pre_a"], row["pre_b"]):
        img = [t for t in term.split() if t.startswith("img=")][0]
        sizes.append(int(img.split("x")[2].split(":")[0]))
    assert sizes == [17, 16]
    for size in sizes:
        assert particle_analyzer.restores_selection(1, size) is False
    assert particle_analyzer.restores_selection(1, 1) is True


def test_the_cells_only_observable_is_the_selection_going_away():
    row = cells()["Analyze > Analyze Particles..."][0]
    assert row["obs_a"] == "img.roi=0:32,32,16,16>none"
    assert row["obs_b"] == "img.roi=0:32,32,16,16>none"
    assert row["after_a"] == "img.roi=none"


def test_the_size_field_opens_zero_to_Infinity_on_an_uncalibrated_image():
    """`size_strings`, and the infinity guard at `:325` that keeps the upper bound from
    printing with two decimals."""
    assert particle_analyzer.size_strings(1.0, 0.0, math.inf) == ("0", "Infinity")
    assert particle_analyzer.size_strings(1.0, 0.5, 20.0) == ("0.50", "20.00")


def test_the_show_choice_is_two_lists_and_a_permutation():
    """`showStrings` is the constant order and `showStrings2` the drawn one; reading either
    as the other selects Overlay where Outlines was asked for."""
    order = particle_analyzer.SHOW_STRING_ORDER
    assert len(particle_analyzer.SHOW_STRINGS) == len(particle_analyzer.SHOW_STRINGS2) == 8
    assert sorted(order) == list(range(8))
    for drawn, constant in enumerate(order):
        assert particle_analyzer.SHOW_STRINGS2[drawn] == particle_analyzer.SHOW_STRINGS[constant]


def test_the_dialog_seeds_all_nine_states_before_the_layout_it_still_cannot_do(monkeypatch):
    """~~*"the row stops at the layout"*~~ — **the row runs** since
    [#564](https://github.com/aseeber/PyFiji/issues/564) and its *picture* still does not.

    What is asserted is the pair: the five things `showDialog` has computed by `:360` are
    unchanged, and a **click** on this dialog reaches `arrange_grid`'s column-growth raise
    exactly where #502 measured it. `tests/test_particle_analyzer.py` carries the three
    measurers' figures; this is the seed, and the raise is here because `pending` is only
    inspectable on a path that reaches it.
    """
    from pyfiji.ij1 import generic_dialog, macro as macro_module
    from pyfiji.ij1.fonts import java_string_bounds_width

    class Img:
        def __init__(self):
            self.calibration = Calibration()

        def bit_depth(self):
            return 8

    monkeypatch.setattr(generic_dialog, "measurer",
                        lambda: (lambda text: java_string_bounds_width(text, 12)))
    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: None)
    monkeypatch.setattr(macro_module, "get_options", lambda *a, **k: None)
    plugin = particle_analyzer.ParticleAnalyzer()
    with pytest.raises(NotTranscribed) as caught:
        plugin.setup("", Img())
    assert "column-growth pass" in str(caught.value)
    size, circularity, show, labels, states = plugin.pending
    assert size == "0-Infinity"
    # `IJ.d2s(double)` is the two-decimal overload, so ij1's own default circularity
    # field reads `0.00-1.00` and not `0-1` -- and `:374`'s `Tools.split(size, " -")`
    # is what makes both spellings parse back to the same pair.
    assert circularity == "0.00-1.00"
    assert show == "Nothing"
    assert labels == list(particle_analyzer.CHECKBOX_LABELS)
    assert len(states) == 9


def test_an_RGB_image_is_turned_away_above_the_dialog():
    """`setup:246`. The guard's second conjunct is structurally false here, because the only
    thing in ij1 that sets the `"Mask"` property is `ColorThresholder` and `ij1/color_
    thresholder.py` has no path that does."""
    class Rgb:
        def bit_depth(self):
            return 24

    plugin = particle_analyzer.ParticleAnalyzer()
    assert plugin.setup("", Rgb()) == 4096


# --------------------------------------------------------------------------- Distribution...


def test_the_plot_is_the_same_image_on_two_different_specimens():
    """§3, and it is the cell reading itself rather than a claim about it: every term of the
    new image is identical across two specimens that share no dimension."""
    row = cells()["Analyze > Distribution..."][0]
    assert row["after_a"] == row["after_b"]
    assert "img.px=b274536f" in row["after_a"]
    assert "img.w=300" in row["after_a"] and "img.h=246" in row["after_a"]
    assert "img.bd=24" in row["after_a"]
    # the two specimens really do differ, which is what makes the agreement a finding
    assert row["pre_a"] != row["pre_b"]


def test_both_preconditions_carry_a_two_row_results_table_so_the_empty_arm_is_not_the_one_measured():
    row = cells()["Analyze > Distribution..."][0]
    assert "rt=2" in row["pre_a"] and "rt=2" in row["pre_b"]


def test_the_range_field_survives_a_negative_lower_bound():
    """`parse_range`'s substitution, which is why ij1 does not `split("-")`."""
    assert distribution.parse_range("0-0") == (0.0, 0.0, "0-0")
    assert distribution.parse_range("2-9") == (2.0, 9.0, "2-9")
    assert distribution.parse_range("-3--1") == (-3.0, -1.0, "-3--1")
    assert distribution.parse_range("1 - 2") == (1.0, 2.0, "1 - 2")


def test_an_unparseable_range_resets_the_field_rather_than_raising():
    assert distribution.parse_range("abc") == (0.0, 0.0, "0-0")
    assert distribution.parse_range("1-2-3") == (0.0, 0.0, "0-0")


def test_the_four_moments_are_ij1s_two_denominators_three_lines_apart():
    """`stats`, against the arithmetic written out rather than against numbers this file
    produced: `var` is the *sample* variance and `adev` the *population* mean deviation."""
    data = [1.0, 2.0, 3.0, 4.0, 9.0]
    pars = distribution.stats(data)
    n = len(data)
    mean = sum(data) / n
    assert pars[1] == float(n)
    assert pars[2] == pytest.approx(sum(data))
    assert (pars[3], pars[4]) == (1.0, 9.0)
    assert pars[5] == pytest.approx(mean)
    assert pars[6] == pytest.approx(sum(abs(v - mean) for v in data) / n)
    assert pars[8] == pytest.approx(sum((v - mean) ** 2 for v in data) / (n - 1))
    assert pars[7] == pytest.approx(math.sqrt(pars[8]))


def test_a_constant_column_leaves_skew_and_kurtosis_alone_and_still_gets_two_bins():
    """`stats:174`'s `var > 0` guard, and `bin_count`'s division that is `0/0` in Java."""
    pars = distribution.stats([4.0] * 6)
    assert pars[7] == 0.0
    assert (pars[9], pars[10]) == (0.0, 0.0)
    assert distribution.bin_count(6, pars) == 2


def test_scotts_rule_is_floor_of_x_plus_a_half_and_never_below_two():
    pars = distribution.stats([float(v) for v in range(40)])
    width = 3.49 * pars[7] * 40 ** (-1.0 / 3.0)
    assert distribution.bin_count(40, pars) == int(math.floor((pars[4] - pars[3]) / width + 0.5))
    assert distribution.bin_count(40, pars) >= 2


def test_the_binning_checkbox_only_ever_clears():
    """`text_value_changed`. Typing a value and typing the original back leaves it off in
    ij1 — neither arm sets the box — which is why the defaults are captured before the
    fields exist."""
    assert distribution.text_value_changed("10", "0-0", "10", "0-0") is True
    assert distribution.text_value_changed("12", "0-0", "10", "0-0") is False
    assert distribution.text_value_changed("10", "1-2", "10", "0-0") is False


def test_the_remembered_column_is_a_name_the_dialog_resolves_to_a_position():
    assert distribution.Distribution.index_of(["Area", "Mean"]) == 0
    assert distribution.Distribution.index_of(["Mean", "Area"]) == 1
    assert distribution.Distribution.index_of(["Mean", "Min"]) == 0


def test_an_empty_results_table_is_the_arm_the_reference_did_not_take():
    """`run(String):29`. It returns at the guard rather than opening anything, so it produces
    no image at all — which is the opposite of the measured cell, whose two preconditions both
    carry `rt=2`.

    **`IJ.error` with a title aborts a *macro*, not a click**, which is the distinction
    `ij1/straightener.py:116` draws one menu over: `abortMacro = title!=null` reaches
    `Macro.abort()` only when one is running, so a plain call here logs and returns. The
    assertion is therefore that nothing was raised and nothing was built, which is the whole
    of what this arm does."""
    from pyfiji.ij1 import analyzer

    assert analyzer.get_results_table().size() == 0
    plugin = distribution.Distribution()
    assert plugin.run("") is None
    assert plugin.pending is None


# --------------------------------------------------------------- what the rows added below them


def test_get_string_fields_answers_None_on_a_dialog_that_has_none():
    """`get_numeric_fields`' twin, and the `None` is load-bearing for the same reason:
    `Distribution:67` indexes the result without a size test."""
    gd = GenericDialog("t")
    assert gd.get_string_fields() is None
    gd.add_string_field("and range:", "0-0")
    assert len(gd.get_string_fields()) == 1


def test_add_text_areas_builds_the_measured_pair_and_a_second_call_is_a_no_op():
    """~~*"refuses rather than drawing an unmeasured widget"*~~ — the widget was measured at
    #545 and built at [#562](https://github.com/aseeber/PyFiji/issues/562).

    `Calibrator`'s own call, `(20, 14)` twice: `awt-peer-metrics.tsv:242` is `132 x 340` per
    area and `:275` is `279 x 350` for the bare `new Panel()` around them, which is
    `2*132 + 3*5` by `340 + 2*5`.

    `:829`'s guard is the second assertion and it is a **silent** no-op, not an error: a
    class that called this twice would get one editor in ij1 and gets one here.
    """
    gd = GenericDialog("t")
    panel = gd.add_text_areas("", "", 20, 14)
    assert [c.kind for c in panel.children] == ["TextArea", "TextArea"]
    assert gd.text_area1 is panel.children[0]
    assert gd.text_area2 is panel.children[1]
    assert panel.children[0].preferred_size(None) == (132, 340)
    assert panel.preferred_size(None) == (279, 350)
    assert gd.add_text_areas("other", None, 5, 5) is None, ":829"
    assert gd.text_area1.rows == 20 and len(gd.cells) == 1


def test_get_next_text_is_the_one_reader_with_a_literal_macro_key_and_a_none():
    """`getNextText:1475-1503`. Two things no other `getNext*` does: the key is the literal
    `text1`/`text2` rather than the field's label, and a third call returns `None` because
    `textAreaIndex++` is outside both arms."""
    from pyfiji.ij1 import macro

    macro.set_options("text1=[left] text2=[right] ")
    try:
        gd = GenericDialog("t")
        gd.add_text_areas("a", "b", 20, 14)
        assert gd.get_next_text() == "left"
        assert gd.get_next_text() == "right"
        assert gd.get_next_text() is None
        gd.reset_counters()
        assert gd.get_next_text() == "left", "resetCounters zeroes textAreaIndex (:1603)"
    finally:
        macro.set_options(None)

    empty = GenericDialog("t")
    assert empty.get_next_text() is None, "no text area at all, and None rather than ''"


def test_the_dialogs_surviving_refusal_is_the_widget_kind_and_not_the_placement():
    """~~*"The two refusals of the dialog are the two widget kinds it cannot place.
    `add_to_same_row` is about* where *a component goes and `add_text_areas` about* what *it
    is; #314's entry in `port_barrier` is where the pair is argued."*~~ —
    [#525](https://github.com/aseeber/PyFiji/issues/525) built the first of the two, and the
    pair coming apart is what settled the argument: *where* was `GridBagConstraints`
    arithmetic inside `ij.gui.GenericDialog`, and *what* is a `java.awt.TextArea` with no
    row in `docs/wayfinder/awt-peer-metrics.tsv`. Only the second needs a measurement.

    The last assertion is the one the disjointness rule needs and it is now stronger than it
    was: a retired name is one `command_survey.mechanism_named` has no pattern for at all,
    so a sentence quoting it would file the row under nothing.
    """
    # **And [#562](https://github.com/aseeber/PyFiji/issues/562) built the second**, so the
    # dialog has *no* surviving widget refusal and this test's subject is an empty set. The
    # name is kept and the assertion inverted, because what it now says is the finding: the
    # two refusals this class carried from #314 to #562 were a geometry and a peer, both
    # were priced as things PyFiji could not know, and both turned out to be one measurement
    # or one transcription away. `ij.gui.GenericDialog` is the class this port has the most
    # lines of and it has stopped being a mechanism in the queue at all.
    #
    # One guarded raise survives inside `add_text_areas` and is not a widget refusal: the
    # `SCROLLBARS_*` suffix arms, which no caller of `addTextAreas` in ImageJ reaches.
    assert not hasattr(GenericDialog, "SAME_ROW_ABSENT")
    assert not hasattr(GenericDialog, "TEXT_AREAS_ABSENT")
    assert not hasattr(GenericDialog, "SLIDER_ABSENT")
    assert not hasattr(GenericDialog, "PANEL_ABSENT")


def test_the_sealed_walk_can_see_a_class_declared_beside_another_in_one_file():
    """§4. Six of ij1's thirty-three sibling classes resolve to an in-tree base, and the one
    this ticket needed is the first: without it `ScaleDialog.run:71` is not an edge and
    `mechanism_reach`'s `second-reading:` clause fires on the row.

    **The edge outlived the mechanism it was found for.**
    [#553](https://github.com/aseeber/PyFiji/issues/553) built `addPanel` and took it out of
    `SITES`, so there is no longer a declared mechanism at `ScaleDialog.java:71` to ask
    `witness` about — and the thing §4 is actually about is the *resolution*, not the
    mechanism. It is asserted here against the graph directly: `run` has an edge to
    `GenericDialog.addPanel` at `:71` only because `SetScaleDialog` resolves to its sibling
    base, which is the whole of `Tree._sibling_bases`.
    """
    import sys

    sys.path.insert(0, str(ROOT / "tools"))
    import mechanism_reach as mr

    tree = mr.Tree()
    assert tree.sibling_base["SetScaleDialog"] == "ij.gui.GenericDialog"
    assert set(tree.sibling_base) == {"SetScaleDialog", "LutWindow", "ColorGenerator",
                                      "Plots", "PlotsCanvas", "PixelInspector"}
    edges = tree._edges()[("ij.plugin.filter.ScaleDialog", "run")]
    assert {lineno for (target, _guard), lineno in edges.items()
            if target == ("ij.gui.GenericDialog", "addPanel")} == {71}
