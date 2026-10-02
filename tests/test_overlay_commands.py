"""Fourteen rows, five that run, and a prose absence that had outlived ij1 — #288.

`ij.plugin.OverlayCommands` reads like the cheapest class left in the backlog: thirteen
arms, nine of them three lines or fewer, and `--pane tier` saying six of its fourteen rows
moved nothing on either specimen. What it actually costs is four absent collaborators, and
the ticket's finding is not any of the four -- it is that `ImagePlus.setOverlay` clears
`hideOverlay` and PyFiji's transcription both omitted the call and **denied it in prose**,
under a line range belonging to another method.

WHAT THIS FILE ASSERTS AND WHERE EACH ASSERTION'S EVIDENCE COMES FROM
=====================================================================
Four kinds, kept apart because they are not equally strong:

* **The committed effect cells**, for `Add Selection...` and `Remove Overlay` -- whole-cell
  comparisons on both specimens through `command_survey.precondition` and `observable`. Two
  keys each (`undo` and `img.ovl`), and both keys move.
* **The committed census cells**, for `Hide Overlay`, `Show Overlay` and `Toggle Overlay`.
  `command-effects.tsv` does not watch `hideOverlay`, so those three rows read `-` there and
  the whole of their observable is `image_census`'s `hideovl` column -- two arms, two
  specimens, four tables. Read out of the tables rather than retyped.
* **ij1's own source**, for the two claims about the pinned tree: `setOverlay`'s second
  statement and `Roi.isDrawingTool`'s commented-out body. Both skip rather than pass quietly
  when `build/ij1src` is not unpacked, which is `tests/test_clipboard.py`'s rule.
* **The declarations**, for the split: which rows run, which refuse, and that every refusal
  names a mechanism `command_survey.MECHANISM_NAMES` declares.

THE SELF-SWEEP TRAP, AND WHY IT CANNOT FIRE HERE
================================================
`tools/silent_arms.py` sweeps `src/pyfiji/ij1/` only, so this file is outside its corpus
whatever it spells. `tools/line_citations.py`, `range_citations` and `bullet_citations` read
`git ls-files`, and this file is in it -- so every `File.java:NNN` written below is a real
citation that resolves, and the two that name a *line* are checked against the pinned tree
by the tests that use them rather than by being quoted. Nothing here spells a citation that
is not one, which is the only form of the rule that does not need an exemption.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                      # noqa: E402
import image_census as ic                                        # noqa: E402
from pyfiji.ij1 import executer, overlay_commands, prefs, roi as roi_module, undo
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

ROWS = {r["label"]: r for r in cs.effects()}

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")

#: The three rows whose whole observable is `hideovl`, in `image_census.HIDE_TRIO`'s order.
#: Read off that tool rather than written here, so a corpus change breaks the join.
TRIO = ic.HIDE_TRIO


def _source(relative):
    """One file of the pinned tree, or a skip. `build/` is gitignored (`check_sweep.py:126`),
    so a test that silently stopped comparing would be the shape `DECLINES` exists for."""
    path = IJ1 / relative
    if not path.exists():
        pytest.skip(f"pinned ij1 tree not unpacked: {path}")
    return path.read_text(encoding="utf-8", errors="replace")


def _method(text, signature):
    """The body of a Java method, from its signature line to the first line that is a closing
    brace at one tab of indent. Enough for the two single-method claims below and deliberately
    not a parser: a claim about four statements does not need one."""
    start = text.index(signature)
    end = text.index("\n\t}", start)
    return text[start:end]


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this module's one global.

    `overlay_commands.default_roi` is ij1's `private static` and two of the class's own doors
    write it -- both refused today, so nothing in the shipped port moves it, but
    `test_set_position_reads_the_default_rois_position_and_nothing_else` does. A leak would
    make the next test's `Add Selection...` position its ROI differently, which is the one
    field of the added ROI the reference cannot see.
    """
    saved = overlay_commands.default_roi
    yield
    overlay_commands.default_roi = saved


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns `(letter, directory)`.

    The precondition leaves an overlay of one ROI at 4,4,8,8 and a rectangular selection at
    32,32,16,16 -- which is what makes both effect cells below two-key cells rather than one,
    and what keeps `add_selection`'s two internal refusals off the path.
    """
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    return which, directory


# ---------------------------------------------------------------------------
# 1. The fourteen rows, and the split is five and eight over thirteen labels
# ---------------------------------------------------------------------------

def test_this_class_owns_fourteen_rows_over_thirteen_labels_and_none_answers_notbuilt():
    """The ticket at the level the survey can see it, counted off the inventory.

    **Fourteen rows and thirteen labels**, and the gap is `<roipopup> > Add to Overlay`, whose
    action command is `Add Selection...`. That is `ImageCanvas.addPopupItem`'s doing and it is
    why this ticket's row count and its label count differ -- the popup item carries a label
    of its own and sends somebody else's.

    Derived from `cs.leaves()` rather than from the two declarations, so a row this module
    forgot to declare shows up as a `NotBuilt` here rather than as a smaller total.
    """
    from pyfiji.ij1 import image_canvas                          # noqa: PLC0415

    owned = [r for r in cs.leaves() if r["klass"] == "ij.plugin.OverlayCommands"]
    labels = {r["label"] for r in owned}
    assert len(owned) == len(labels) == 13, "the inventory has no <roipopup> entry"
    popup = dict(image_canvas.ROI_POPUP_ROWS)
    assert popup["Add to Overlay"] == "Add Selection..."
    assert "Add Selection..." in labels
    declared = set(overlay_commands.MENU_ROWS) | set(overlay_commands.MENU_GAPS)
    assert declared == labels
    assert len(overlay_commands.MENU_ROWS) == 5
    assert len(overlay_commands.MENU_GAPS) == 8
    for label in declared:
        factory, _entry = executer.COMMANDS[label]
        assert factory.__name__ != "NotBuilt", label


def test_the_popup_row_is_answered_by_add_selection_and_carries_no_entry_of_its_own():
    """`<roipopup> > Add to Overlay` is the fourteenth row and is not a fourteenth command.

    Asserted in both directions, which is `tests/test_main_window.py`'s treatment of the same
    pair one layer up: the popup's own label reaches nothing, and the command it sends runs.
    A registration keyed off the popup label would satisfy the first half alone.
    """
    assert "Add to Overlay" not in executer.COMMANDS
    assert "Add to Overlay" not in overlay_commands.MENU_ROWS
    factory, _entry = executer.COMMANDS["Add Selection..."]
    assert executer.is_built(factory, "Add Selection...")
    assert overlay_commands.MENU_ROWS["Add Selection..."] == "add"


def test_every_refusal_names_a_mechanism_the_survey_declares_and_is_the_registrys_own():
    """The eight `MENU_GAPS` sentences, checked by identity and by the declared vocabulary.

    Identity rather than string equality, so the registry and the module cannot hold two
    spellings of one sentence; `cs.mechanism_named` for the other half, which is the
    assertion `--pane mechanism` fails on and the one #288 had to move four entries for.

    **It was four names over eight rows and is six over eight**
    ([#493](https://github.com/aseeber/PyFiji/issues/493)). Two rows still share
    `ij.gui.ImageRoi` and two still share `ij.plugin.frame.RoiManager`; the pair that shared
    `a displayed ResultsTable` does not share anything any more, because #493 built the thing
    they had in common and what was left underneath was two different methods.

    That is the sharpest thing this test now says, and it is a claim about *sharing* rather
    than about either row: an entry serving two rows is a bet that they are waiting on one
    thing, and this class held two such bets. One of them — the ROI Manager's — is still
    standing. The other was settled by paying it, and lost.

    **`Measure Overlay`'s name moved again with
    [#508](https://github.com/aseeber/PyFiji/issues/508), and it lost a second bet of the
    same kind.** After #493 the row was filed behind `ResultsTable.setDefaultHeadings` —
    the mechanism under `Analyze ▸ Measure`, one menu away, on the reading that this row
    drives that one once per overlay element. #508 built it and the row did not move,
    because on its own recorded precondition `OverlayCommands.measure:83` never calls
    `IJ.run` at all: the selection and the single overlay element are disjoint rectangles,
    so the centroid-containment guard is false. The row waits on the guard's **input**,
    which is `ImageStatistics.getCentroid`. Two tickets, two names, one row, and both
    wrong readings were *"it needs what the row next door needs"*.
    """
    named = {}
    for label, sentence in overlay_commands.MENU_GAPS.items():
        assert executer.MECHANISM_GAPS[label] is sentence, label
        mechanism = cs.mechanism_named(sentence)
        assert mechanism is not None, label
        named[label] = mechanism
    assert named == {
        "Add Image...": "ij.gui.ImageRoi",
        "Image to Selection...": "ij.gui.ImageRoi",
        "Flatten": "ImagePlus.flatten",
        "From ROI Manager": "ij.plugin.frame.RoiManager",
        "To ROI Manager": "ij.plugin.frame.RoiManager",
        "List Elements": "OverlayCommands.listRois",
        "Measure Overlay": "ImageStatistics.getCentroid",
        "Overlay Options...": "ij.gui.RoiProperties",
    }
    # Six distinct names over eight rows, and exactly two names serve two rows each — asserted
    # as the shape rather than as the total, because a ticket that retired one name and
    # declared another would leave the total right and the roster wrong.
    assert len(set(named.values())) == 6
    shared = {name for name in named.values()
              if list(named.values()).count(name) > 1}
    assert shared == {"ij.gui.ImageRoi", "ij.plugin.frame.RoiManager"}
    # ~~And `Measure Overlay`'s name is one `Analyze ▸ Measure` already carried, so the
    # split cost the alphabet one entry and not two.~~ **`Measure` is not in the gap table
    # at all as of [#508](https://github.com/aseeber/PyFiji/issues/508)** — it runs — so the
    # borrowed name is gone and this row carries one of its own. Asserted the other way
    # round, because that is the fact worth defending now: the two labels are a menu apart
    # and a *class* apart, and the readings that made them one gap were reading a call site
    # rather than the guard above it.
    assert "Measure" not in executer.MECHANISM_GAPS
    assert named["Measure Overlay"] == "ImageStatistics.getCentroid"


# ---------------------------------------------------------------------------
# 2. The finding: setOverlay un-hides, and the docstring said it did not
# ---------------------------------------------------------------------------

def test_ij1s_set_overlay_clears_hide_overlay_and_pyfijis_now_does_too():
    """The correction, asserted against the pinned source rather than against a memory of it.

    `ImagePlus.setOverlay(Overlay)` is four statements and the second is `setHideOverlay
    (false)`. `image_plus.set_overlay` had three of them and a docstring saying the fourth was
    absent from ij1, cited to `:3315-3325` -- which is inside `flattenImage`. Both halves are
    checked here: ij1's body, and that a PyFiji image whose overlay is hidden comes back
    visible when an overlay is installed.

    **The behavioural half is what a line-range fix alone would not have caught.** A
    transcription can carry a wrong citation and the right code; this one carried a wrong
    citation, the wrong code, and a sentence asserting the code was right.
    """
    text = _source("ImagePlus.java")
    body = _method(text, "\tpublic void setOverlay(Overlay overlay) {")
    assert "setHideOverlay(false);" in body
    assert body.count(";") == 4, "four statements, and the second is the one that was missing"

    imp = _shown_image()
    imp.set_hide_overlay(True)
    assert imp.get_hide_overlay() is True
    imp.set_overlay([Roi(1, 1, 2, 2)])
    assert imp.get_hide_overlay() is False


def test_hide_puts_the_overlay_back_through_set_overlay_so_it_also_un_hides():
    """`ImagePlus.hide`'s `:467` is `setOverlay(overlay2)`, and PyFiji had a field assignment.

    The second site of the same correction, and the one nothing in the port could observe
    before this ticket: `hideOverlay` had no writer, so a `hide()` that failed to clear it
    cleared a flag that was already false. Asserted through the writer this ticket landed.
    """
    text = _source("ImagePlus.java")
    body = _method(text, "\tpublic void hide() {")
    assert "setOverlay(overlay2);" in body

    # Driven with a stub window rather than a real one: `ImagePlus.hide` needs `win` and
    # `close()` below it, and what is asserted is the one line #288 changed -- that `:467`
    # routes through the writer instead of assigning the field. A test that showed a real
    # window would be asserting `close()` as well.
    imp = _shown_image()
    imp.set_overlay([Roi(1, 1, 2, 2)])
    imp.set_hide_overlay(True)
    imp.win = _StubWindow(imp)
    imp.hide()
    assert imp.overlay == [Roi(1, 1, 2, 2)], "the overlay came back"
    assert imp.get_hide_overlay() is False, "ij1's hide() un-hides what it puts back"


def test_is_drawing_tool_is_a_commented_out_body_so_the_default_stroke_block_is_dead():
    """`Roi.java:2323-2326` returns `false` with the real test commented out above it.

    Two of this class's methods gate a four-statement block on `!roi.isDrawingTool()`, so in
    1.54p the gate is dead and the block is unconditional. Asserted against the source because
    it is a claim about *this version*: a future ij1 that uncommented the line would make the
    block conditional again, and `overlay_commands._apply_default_stroke` would then be
    transcribing a constant that had stopped being one.
    """
    body = _method(_source("gui/Roi.java"), "\tpublic boolean isDrawingTool() {")
    assert "//return cornerDiameter>0;" in body
    assert "return false;" in body


# ---------------------------------------------------------------------------
# 3. The two rows with committed effect cells
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_add_selection_reproduces_both_of_fijis_cells(staged):
    """Two keys on each specimen: the undo tag and the overlay, whole-cell.

    `undo=1>7` is `Undo.OVERLAY_ADDITION`, set as the method's last statement, and
    `img.ovl=1;0:4,4,8,8 > 2;0:4,4,8,8;0:32,32,16,16` is the selection cloned in beside the
    ROI the precondition left. The added element reads `0:` because `ovlStr` records
    `getType()` and a rectangle is type 0 -- **not** a position, which is what makes this cell
    reproducible from either arm of the macro fork; see the module under test.
    """
    which, _ = staged
    cell = ROWS["Add Selection..."]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys == ["undo", "img.ovl"], "the whole of this row's observable"
    executer.run("Add Selection...")
    assert cs.observable(keys) == cell


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_remove_overlay_reproduces_both_of_fijis_cells(staged):
    """`undo=1>10` and `img.ovl=...>none`, and the tag is set *before* the overlay is cleared.

    Tag 10 is `Undo.OVERLAY`, the pair `Add Selection...` does not use. The order is asserted
    separately below rather than here, because this cell would pass either way: `Undo.setup`
    records the image, not the overlay.
    """
    which, _ = staged
    cell = ROWS["Remove Overlay"]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys == ["undo", "img.ovl"]
    executer.run("Remove Overlay")
    assert cs.observable(keys) == cell
    assert undo.Undo.what == undo.OVERLAY


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_remove_overlay_is_silent_with_nothing_open_where_add_selection_is_not(staged):
    """`WindowManager.getCurrentImage()` at `:293` against `IJ.getImage()` at `:100`.

    Two of the thirteen arms use the plain getter and eleven use the one that shows *"There
    are no images open"*; `remove` and `options` are the two, and `options` refuses. So this
    is the only row of the class where the difference is reachable, and it is transcribed
    rather than tidied.
    """
    WindowManager.reset()
    calls = []
    saved = IJ.no_image
    try:
        IJ.no_image = lambda: calls.append(1)
        executer.run("Remove Overlay")
        assert calls == [], "the plain getter, so no dialog"
        executer.run("Add Selection...")
        assert calls == [1], "IJ.getImage, so the dialog"
    finally:
        IJ.no_image = saved


# ---------------------------------------------------------------------------
# 4. The trio, against `image-census`'s `hideovl` column
# ---------------------------------------------------------------------------

def test_the_census_corpus_still_holds_the_trio_and_the_column_is_their_whole_observable():
    """The join, before anything is driven through it.

    `command-effects.tsv` records all three rows as moving nothing, because `hideOverlay` is
    not one of its watched keys -- #173 added the four keys that see it. So the effect
    reference is asserted **empty** for the trio and the census reference is asserted to carry
    them, which is what says the two are not disagreeing.
    """
    for label in TRIO:
        assert ROWS[label]["after_a"] == "-", label
        assert ROWS[label]["after_b"] == "-", label
    tables = ic.tables()
    assert len(tables) == 4
    for rows in tables.values():
        found = {r["label"]: r for r in rows if r["label"] in TRIO}
        assert set(found) == set(TRIO)
        for label, row in found.items():
            assert row["klass"] == "ij.plugin.OverlayCommands", label
            assert row["hideovl"] in ("0>0", "0>1", "1>0", "1>1"), label


@pytest.mark.parametrize("label", TRIO)
@pytest.mark.parametrize("arm", ["pristine", "armed"])
def test_the_trio_reproduces_every_hideovl_cell_of_the_census(label, arm):
    """Six cells per specimen pair, driven through the shipped rows.

    The census's `armed_how` for these three is `setHideOverlay(true)` on the armed arm and
    nothing on the pristine one, so the input is a single boolean and the whole assertion is
    the transition. Both specimens are checked and are required to **agree** -- the census
    tables record these rows as invariant, and a specimen-dependent answer here would mean the
    port had found a dependence the reference says is not there.
    """
    tables = ic.tables()
    cells = {spec: next(r["hideovl"] for r in tables[f"{arm}.{spec}"] if r["label"] == label)
             for spec in ("a", "b")}
    assert cells["a"] == cells["b"], "the census calls these rows invariant"
    before, _, after = cells["a"].partition(">")

    imp = _shown_image()
    imp.set_overlay([Roi(4, 4, 8, 8)])
    imp.set_hide_overlay(arm == "armed")
    assert imp.get_hide_overlay() is (before == "1"), "the census's own precondition"
    executer.run(label)
    assert imp.get_hide_overlay() is (after == "1")


def test_show_over_a_visible_overlay_is_the_arm_the_roi_manager_never_gets():
    """`:283`'s `getOverlay()==null` is the branch, and every census cell is the other side.

    With an overlay present ij1 stops after `setHideOverlay(false)`. The manager arm below it
    is unreachable in PyFiji for a second reason -- there is no `RoiManager` class -- so this
    asserts the *branch* and not the body: an image with no overlay at all reaches the arm and
    still moves the field, which is what says the two absences are independent.
    """
    imp = _shown_image()
    imp.overlay = None
    imp.set_hide_overlay(True)
    executer.run("Show Overlay")
    assert imp.get_hide_overlay() is False, "the field moves whichever branch is taken"


def test_toggle_moves_nothing_when_there_is_no_overlay_because_the_manager_arm_is_empty():
    """`ImagePlus.toggleOverlay`'s `else`, which is the ROI Manager's and is not this class's.

    The one place in the trio where a null manager changes the *answer* rather than skipping a
    repaint: with no overlay, ij1 moves `hideOverlay` only if a manager is open. PyFiji has
    none, so the field holds -- and that is ij1's behaviour with the window closed, which is
    why the row is built rather than refused.
    """
    imp = _shown_image()
    imp.overlay = None
    imp.set_hide_overlay(False)
    executer.run("Toggle Overlay")
    assert imp.get_hide_overlay() is False


# ---------------------------------------------------------------------------
# 5. The macro fork's `needs a reading`, read
# ---------------------------------------------------------------------------

def test_the_macro_fork_verdict_for_add_selection_is_needs_a_reading_over_four_sites():
    """`docs/wayfinder/macro-fork.tsv`'s one unresolved row in this class, pinned as it stands.

    The verdict is a claim about the *tool* -- that its two arm columns could not be filled --
    and this ticket resolves it in prose rather than by editing the asset, which is #304's
    treatment of the `no fork site` cell one row over: whichever side moves first is a
    finding. What is asserted here is the verdict, the four sites, and that no other row of
    the class carries it.
    """
    import csv                                                   # noqa: PLC0415

    import macro_fork                                            # noqa: PLC0415

    with open(macro_fork.ASSET, encoding="utf-8", newline="") as fh:
        rows = {r["label"]: r for r in csv.DictReader(fh, delimiter="\t")
                if r["klass"] == "ij.plugin.OverlayCommands"}
    assert len(rows) == 13
    unresolved = {label for label, r in rows.items() if r["verdict"] == "needs a reading"}
    assert unresolved == {"Add Selection..."}
    sites = rows["Add Selection..."]["sites"].split("|")
    assert len(sites) == 4
    assert {s.rsplit(":", 1)[-1] for s in sites} == {"101", "102", "137"}
    assert rows["Add Selection..."]["reference_arm"] == "get-options=unread;macro-running=unread"


def test_the_watched_overlay_keys_cannot_tell_the_two_arms_of_that_fork_apart():
    """Why the cell agrees with both arms, which is the reading the verdict asked for.

    `command_effects.ovlStr` records the element count and then `getType()` and the bounds per
    element -- and every field `RoiProperties` can move on the added ROI is a stroke colour, a
    fill colour, a stroke width or a position. So the alt arm and the plain click produce the
    same cell, and the reference could not have discriminated them however it was driven.

    Asserted against the recorder's own source, so a future watcher that started recording the
    stroke would break this rather than silently making the reading stale.
    """
    js = (pathlib.Path(__file__).resolve().parent.parent / "tools"
          / "command_effects.js").read_text(encoding="utf-8")
    body = js[js.index("function ovlStr("):js.index("function filesStr(")]
    assert ".getType()" in body and ".getBounds()" in body
    for unwatched in ("getStrokeColor", "getFillColor", "getStrokeWidth", "getPosition"):
        assert unwatched not in body, unwatched


def test_the_alt_arm_refuses_by_name_and_no_pyfiji_gesture_reaches_it(staged):
    """`:137`'s `IJ.altKeyDown() || (IJ.macroRunning() && Macro.getOptions()!=null)`.

    Both halves: the refusal exists and names `RoiProperties`, and neither disjunct can be
    true at a click. `IJ.alt_key_down` is `clipboard`'s finding reused -- a plain static ij1
    sets from a real modifier and PyFiji never does.
    """
    assert IJ.alt_key_down() is False
    assert IJ.macro_running() is False

    saved = IJ.alt_key_down
    try:
        IJ.alt_key_down = lambda: True
        with pytest.raises(NotTranscribed) as raised:
            executer.run("Add Selection...")
    finally:
        IJ.alt_key_down = saved
    assert "RoiProperties" in str(raised.value)
    assert "OverlayCommands.java:138-139" in str(raised.value)


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_only_a_composite_selection_reaches_the_brush_gate(staged):
    """`:156`'s `brushRoi`, whose first conjunct is the one PyFiji can read.

    Three conjuncts -- a `COMPOSITE` ROI, the oval tool current, a brush size above zero --
    and `ij1/toolbar.py` holds neither of the last two. So the refusal is placed at the first,
    which is the narrowest place it can go: any other ROI type makes the conjunction false
    whatever the toolbar says. Asserted in both directions, because a guard that refused every
    ROI would pass the positive half alone.
    """
    imp = WindowManager.current_image
    imp.roi = Roi(32, 32, 16, 16, type=roi_module.COMPOSITE)
    with pytest.raises(NotTranscribed) as raised:
        executer.run("Add Selection...")
    assert "brushRoi" in str(raised.value)
    # ij1 appends at `:154` and tests at `:157`, so the refused ROI is already in the overlay
    # when the guard fires. Transcribed in that order and asserted here rather than tidied: a
    # guard moved above the append would be a different method.
    assert len(imp.overlay) == 2

    imp.roi = Roi(32, 32, 16, 16)
    executer.run("Add Selection...")
    assert len(imp.overlay) == 3, "a rectangle takes the gate's false arm and is added"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_a_multi_point_selection_is_deleted_after_being_added_and_a_single_point_is_not(staged):
    """`:136`'s `getNCoordinates()>1`, which is the asymmetry the disjunct exists for.

    Both arms, because *"points are deleted"* is the natural reading and is wrong for a
    one-point selection. `prefs.keep_arrow_selections` is asserted beside it as the other
    readable disjunct's other half -- `False`, ij1's declared value, with the only writer a
    row PyFiji does not build.
    """
    assert prefs.keep_arrow_selections is False
    imp = WindowManager.current_image

    imp.roi = Roi(5, 5, 1, 1, type=roi_module.POINT, xs=(5, 9), ys=(5, 9))
    executer.run("Add Selection...")
    assert imp.roi is None, "more than one coordinate, so deleteRoi"

    imp.roi = Roi(5, 5, 1, 1, type=roi_module.POINT, xs=(5,), ys=(5,))
    executer.run("Add Selection...")
    assert imp.roi is not None, "one coordinate, so the selection stays"


# ---------------------------------------------------------------------------
# 6. `setPosition`, `createOverlay`, and the no-selection dialog
# ---------------------------------------------------------------------------

def test_set_position_reads_the_default_rois_position_and_nothing_else():
    """`:259`'s `setPos = defaultRoi.getPosition()!=0`, and the single-plane no-op above it.

    The class's whole default behaviour on a stack is one field of a 1x1 rectangle nobody
    sees, set by the static initialiser's own comment (*"set stacks positions by default"*).
    Both arms are driven by moving that static, which is the only door PyFiji has to it --
    the two ij1 writers are `options()` and the alt arm, and both refuse.
    """
    imp = _shown_image(slices=4)
    roi = Roi(1, 1, 2, 2)
    imp.set_slice(3)
    overlay_commands.set_position(imp, roi)
    assert roi.position == 3, "pinned to the current slice"

    overlay_commands.default_roi = Roi(0, 0, 1, 1)
    assert overlay_commands.default_roi.position == 0
    other = Roi(1, 1, 2, 2)
    overlay_commands.set_position(imp, other)
    assert other.position == 0, "setPos is false, so the whole method is a no-op"

    flat = _shown_image(slices=1)
    third = Roi(1, 1, 2, 2)
    overlay_commands.set_position(flat, third)
    assert third.position == 0, "stackSize==1, so :260 is false whatever the default says"


def test_create_overlay_went_home_to_its_own_class_and_this_one_still_reaches_it():
    """`createOverlay` is `ij.plugin.OverlayLabels`' method and lived here until #318.

    It was in this module for the ordinary reason a method of a class nobody had written
    lives in its one caller. #318 wrote the class -- as a refusal, `ij1/overlay_labels.py` --
    and took the method with it, so what this file owns now is the **call site** and nothing
    else. The three negatives below are the registry half: one label, one owner, and it is
    not this one.

    That ticket also answered the question the old version of this test was holding open. It
    said *"the day it is not unbuilt, ADR 0007 §6 is the decision that moves"*; the row is no
    longer unbuilt and ADR 0007 §6 did **not** move, because the arm the reference measured
    binds the image's overlay rather than the class's static. `tests/test_overlay_labels.py`
    is where that is asserted.
    """
    from pyfiji.ij1 import overlay_labels                        # noqa: PLC0415

    assert overlay_labels.create_overlay() == []
    assert not hasattr(overlay_commands, "create_overlay")
    factory, _entry = executer.COMMANDS["Labels..."]
    assert factory.__name__ == "NeedsMechanism"
    assert "Labels..." not in overlay_commands.MENU_ROWS
    assert "Labels..." not in overlay_commands.MENU_GAPS


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_no_selection_with_an_overlay_offers_to_remove_it(staged):
    """`:107-119`, the two-widget dialog, and its tag is `OVERLAY` rather than `OVERLAY_ADDITION`.

    Both answers, because the checkbox defaults to false and a dialog dismissed with OK must
    leave the overlay alone. Driven through `GenericDialog`'s headless door rather than a
    widget, which is `test_options`'s treatment of the same class.
    """
    from pyfiji.ij1 import macro                                 # noqa: PLC0415

    imp = WindowManager.current_image
    imp.roi = None
    assert imp.overlay is not None

    # `GenericDialog`'s macro door, which is `tests/test_options.py`'s way of driving one and
    # is ij1's own: with options set, `showDialog` shows nothing and `getNextBoolean` reads the
    # checkbox key's *presence*.
    #
    # **Called directly rather than through `executer.run`, and the reason is the next test.**
    # That entry point sets `macroRunning` for the duration, as `IJ.java:324-327` does, and
    # `:102`'s whole-overlay arm needs exactly `macroRunning` plus an options string containing
    # `remove` -- which is the same word as this checkbox's key. Driven through `run`, the two
    # arms are indistinguishable by their effect and the wrong one answers.
    assert IJ.macro_running() is False
    try:
        # `keep` is not a key of this dialog, so the checkbox reads clear -- and an empty
        # string would not do: `macro.set_options("")` *removes* the entry, so
        # `get_options()` comes back `None` and the dialog takes its widget path.
        macro.set_options("keep ")
        overlay_commands.add_selection()
        assert imp.overlay is not None, "the checkbox is clear, so nothing is removed"
        macro.set_options("remove ")
        overlay_commands.add_selection()
        assert imp.overlay is None, "and ticked, it removes the overlay"
    finally:
        macro.set_options(None)
    assert undo.Undo.what == undo.OVERLAY


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_the_macro_only_remove_arm_is_reachable_and_leaves_no_undo(staged):
    """`:102`'s arm, and the reading `macro-fork.tsv` asked for, driven from both doors.

    The two arms clear the same overlay and are told apart by the **undo slot**: `:103` is a
    bare `setOverlay(null)` with no `Undo.setup` anywhere near it, while the dialog's own yes
    at `:115-116` sets `Undo.OVERLAY` first. So the fork this row carries is observable after
    all -- not in `img.ovl`, which is why `command-effects.tsv` could not take the reading, but
    in `undo`, which that reference does watch and which is empty for this row because the
    reference never drove it without a selection.

    `executer.run` is PyFiji's `IJ.run` and sets `macroRunning` for the duration
    (`executer.py:1819`); `executer.do_command` is the click path and does not. So this is the
    macro door on one side and the dialog on the other, and neither needs an interpreter.
    """
    imp = WindowManager.current_image
    imp.roi = None
    from pyfiji.ij1 import macro                                 # noqa: PLC0415

    undo.Undo.setup(undo.NOTHING, None)
    try:
        macro.set_options("remove ")
        executer.run("Add Selection...")
    finally:
        macro.set_options(None)
    assert imp.overlay is None, "the macro-only arm cleared it"
    assert undo.Undo.what == undo.NOTHING, ":103 has no Undo.setup; the dialog's yes does"


def test_the_run_ladder_has_no_else_in_ij1_and_names_that_where_pyfiji_raises():
    """`:26-53` is thirteen `else if`s and no `else`, so ij1's answer to a fourteenth is silence.

    PyFiji raises instead, and the raise is unreachable from any row -- the eight unbuilt
    arguments refuse at the registry. Asserted against ij1's source so the *"no else"* half is
    a reading of the tree and not of this test.
    """
    body = _method(_source("plugin/OverlayCommands.java"), "\tpublic void run(String arg) {")
    assert body.count("else if") == 12
    assert "\t\telse\n" not in body

    with pytest.raises(NotTranscribed) as raised:
        overlay_commands.OverlayCommands().run("flatten")
    assert "no built arm" in str(raised.value)
    assert "ladder has no else" in str(raised.value)


class _StubWindow:
    """The two members `ImagePlus.hide` reaches: a `close()` that detaches, and `mag`.

    `command_survey.precondition`'s own stand-in has neither, which is why this is here rather
    than borrowed -- that one exists for the frame arithmetic `img.win` records.
    """

    def __init__(self, imp):
        self.imp = imp
        self.mag = 1.0
        self.bounds = (0, 0, 8, 8)

    def close(self):
        self.imp.win = None


def _shown_image(slices=1):
    """A small 8-bit image in the window manager, as the front one."""
    import numpy as np                                           # noqa: PLC0415

    from pyfiji.ij1.image_plus import ImagePlus                  # noqa: PLC0415

    WindowManager.reset()
    arr = np.zeros((slices, 8, 8), dtype=np.uint8) if slices > 1 else np.zeros((8, 8), np.uint8)
    imp = ImagePlus.from_array("t.tif", arr)
    WindowManager.set_temp_current_image(imp)
    return imp
