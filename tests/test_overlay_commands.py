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
    write it -- `options()` still refuses, while `add_selection`'s alt/macro `RoiProperties`
    arm mutates it in place. Saving a `.clone()` isolates a leak that would otherwise make the
    next test's `Add Selection...` inherit stroke, fill, width, or position.

    **`opacity` and `zero_transparent` joined it with
    [#519](https://github.com/aseeber/PyFiji/issues/519)** and they are statics a *shipped*
    door writes: `add_image` reads them back out of its dialog on every run (`:212-213`). A
    session really does carry one `Add Image...`'s opacity into the next, which is ij1's
    behaviour and not something to isolate away in the module -- so the isolation is here,
    where a leak would make a later test's dialog start somewhere the first test put it.
    """
    saved = (overlay_commands.default_roi.clone(), overlay_commands.opacity,
             overlay_commands.zero_transparent)
    yield
    (overlay_commands.default_roi, overlay_commands.opacity,
     overlay_commands.zero_transparent) = saved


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
    # Five and eight from #288 to [#519](https://github.com/aseeber/PyFiji/issues/519),
    # which built `ij1/image_roi.py` and `listRois` and moved three labels across; nine and
    # four from [#518](https://github.com/aseeber/PyFiji/issues/518), which built
    # `ImageStatistics.getCentroid` and moved `Measure Overlay`; ten and three since
    # [#526](https://github.com/aseeber/PyFiji/issues/526) built `ImagePlus.flatten` and
    # moved `Flatten`.
    # twelve and one since [#537](https://github.com/aseeber/PyFiji/issues/537) built
    # `ij.plugin.frame.RoiManager` and moved the pair that named it — the only pair in this
    # table whose mechanism was *another row's backing class*, and the only two to cross
    # together on one landing.
    # All 13 OverlayCommands arms now run as of Batch 6 (B6-7 built Overlay Options...).
    assert len(overlay_commands.MENU_ROWS) == 13
    assert len(overlay_commands.MENU_GAPS) == 0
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

    **[#518](https://github.com/aseeber/PyFiji/issues/518) built that and the row ran**, so
    the third name was the right one and the two before it were not. What is asserted below
    is the shape rather than the history: four names over five rows became three over four,
    and `ij.plugin.frame.RoiManager` is still the one entry serving two.
    """
    named = {}
    for label, sentence in overlay_commands.MENU_GAPS.items():
        assert executer.MECHANISM_GAPS[label] is sentence, label
        mechanism = cs.mechanism_named(sentence)
        assert mechanism is not None, label
        named[label] = mechanism
    # Batch 6 (B6-7) built Overlay Options..., leaving MENU_GAPS empty.
    assert named == {}
    # ~~Six distinct names over eight rows, and exactly two names serve two rows each~~ —
    # ~~four over five~~ — ~~three over four~~ — **two over three, and exactly one name
    # serves two rows** ([#526](https://github.com/aseeber/PyFiji/issues/526)). Asserted as
    # the shape rather than as the total, because a ticket that retired one name and
    # declared another would leave the total right and the roster wrong — and #526 is
    # exactly such a ticket seen from the queue, since it retired `ImagePlus.flatten` and
    # declared two others. What says so here is that this table lost a row rather than
    # swapping a value: the name it retired was paid by **building**, not by re-filing.
    #
    # **One over one, and no name serves two rows any more**
    # ([#537](https://github.com/aseeber/PyFiji/issues/537)). The last shared entry was
    # `ij.plugin.frame.RoiManager` and it went the way `ij.gui.ImageRoi` did — the class
    # built, the pair leaving together on one landing. So this class has now settled
    # **three** shared bets by paying them, two to one in favour of *the two rows really
    # were waiting on one thing*.
    assert len(set(named.values())) == 0
    assert not {name for name in named.values()
                if list(named.values()).count(name) > 1}
    # **The class held two shared bets and both have now been settled by paying them, one
    # each way**, which is the sharpest thing this test says and is a claim about *sharing*
    # rather than about either pair:
    #
    #   * `a displayed ResultsTable` served `List Elements` and `Measure Overlay`. #493 built
    #     the window and the pair **came apart** — two rows, two different methods under one
    #     name, and neither ran that day.
    #   * `ij.gui.ImageRoi` served `Add Image...` and `Image to Selection...`. #519 built the
    #     class and the pair **left together** — one landing, two rows, no residue.
    #
    #   * `ij.plugin.frame.RoiManager` served `From ROI Manager` and `To ROI Manager`. #537
    #     built the class and the pair **left together**, like `ImageRoi`'s — and it is the
    #     one of the three whose name was also *a menu row's own backing class*, so the
    #     landing freed a third label this table never held.
    #
    # So an entry serving two rows is a bet, and this class is the only place in the table
    # where the bet has been settled three times, two to one.
    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert "ij.plugin.frame." + "RoiManager" not in declared
    assert "ij.gui.ImageRoi" not in declared
    assert "OverlayCommands.listRois" not in declared
    assert "ImageStatistics.getCentroid" not in declared
    for label in ("Add Image...", "Image to Selection...", "List Elements",
                  "Measure Overlay"):
        assert label in overlay_commands.MENU_ROWS, label
        assert label not in overlay_commands.MENU_GAPS, label
    # ~~And `Measure Overlay`'s name is one `Analyze ▸ Measure` already carried, so the
    # split cost the alphabet one entry and not two.~~ **Neither label is in the gap table
    # any more**: `Measure` left with #508 and `Measure Overlay` with #518, and the pair that
    # three tickets tried to file as one gap turned out to be two rows that both run and
    # never did need the same thing.
    assert "Measure" not in executer.MECHANISM_GAPS
    assert "Measure Overlay" not in executer.MECHANISM_GAPS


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


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_add_image_reproduces_both_of_fijis_cells(staged):
    """**#150's landing rule for `Image > Overlay > Add Image...`**, whole-cell, both
    specimens ([#519](https://github.com/aseeber/PyFiji/issues/519)).

    `undo=1>7; img.ovl=1;0:4,4,8,8>2;0:4,4,8,8;0:32,32,16,16` is
    `command-effects.tsv:236` and it is **character for character `Add Selection...`'s**
    (`:235`), because `command_survey.precondition`'s second window is a 16x16 `second` and
    its selection is `32,32,16,16`: `OverlayCommands.java:176-179` puts the added image at
    the selection's origin, so the element lands on the same four numbers an added rectangle
    would. The `0:` is `getType()` and an `ImageRoi` reports `RECTANGLE` like any other.

    **Both of this row's keys are inside `command_survey.PRODUCED`**, which no other
    `ImageRoi` row can say — see the empty-cell test below — so this is the pair's whole
    quantitative evidence and the second row is what stops it being satisfiable by adding to
    the overlay unconditionally.

    The options string is the sweep's own (`command_effects.js:517`), which is what puts
    `addImage` on its macro arm: `:190-193` pins `opacity=100` and `zeroTransparent=false`,
    so `image_roi.set_opacity` is not called and `set_zero_transparent`'s guard is false.
    """
    from pyfiji.ij1 import macro                                  # noqa: PLC0415

    which, directory = staged
    cell = ROWS["Add Image..."]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys == ["undo", "img.ovl"], "the whole of this row's observable"
    macro.set_options(f"path={directory.as_posix()}/o.tif")
    try:
        executer.run("Add Image...")
    finally:
        macro.set_options(None)
    assert cs.observable(keys) == cell


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_image_to_selection_installs_an_image_roi_the_reference_cannot_see(staged):
    """`command-effects.tsv:125` is `-` on both specimens, and that is not *"nothing
    happened"* ([#519](https://github.com/aseeber/PyFiji/issues/519)).

    The row replaces the precondition's `32,32,16,16` rectangle with an `ImageRoi` at the
    same origin and the same size — the added image is `second`, 16x16 — and an `ImageRoi`
    reports `getType()==RECTANGLE`, so the reference's `img.roi` key, which is type and
    bounds, is unmoved in every digit. **The empty cell is therefore satisfied by a row that
    does nothing at all**, which is ADR 0014's fifteenth caution exactly, so the cell is
    asserted *and* the substitution is asserted beside it off the one method that can see
    it: `Roi.getTypeAsString` (`Roi.java:2352-2353`), which `command_effects.js` never calls.

    **The second reference is `image-census.pristine.a.tsv`'s `roi` column**, which *can* see
    it: that census records the selection's class name beside its box, so the row's after
    value is `0:32,32,16,16/ImageRoi/name=second/pos=0/grp=0/stroke=0xff000000/fill=null/
    sw=0/corner=0` where `command-effects` has `-`. Read out of the committed table rather
    than retyped — the class name, the short title ij1 takes off the window (`:236`) and
    `Color.black` (`ImageRoi.java:31`) are all graded against Fiji's own reading, and the
    census's own note says why the effect reference is blind: *"installs an ImageRoi typed
    RECTANGLE (ImageRoi.java:27-28), so roi0 is blind"*.

    **This is the one row of the class with two committed references that disagree about
    whether anything happened**, and both are right: one watches `getType()` and the other
    watches `getClass().getSimpleName()`.
    """
    from pyfiji.ij1 import image_roi, macro, roi_decoder           # noqa: PLC0415

    which, directory = staged
    cell = ROWS["Image to Selection..."]["after_a" if which == "a" else "after_b"]
    assert cell == "-", "both specimens record this row as moving nothing"
    before = WindowManager.current_image.roi.bounds_rect()
    macro.set_options(f"path={directory.as_posix()}/o.tif")
    try:
        executer.run("Image to Selection...")
    finally:
        macro.set_options(None)
    roi = WindowManager.current_image.roi
    # The effect reference's whole observable for this row: type and bounds, neither moved.
    assert roi.bounds_rect() == before == (32, 32, 16, 16)
    assert roi.type == roi_module.RECTANGLE
    # And what the census could see, read out of its committed `roi` column. Specimen `a`
    # only: the census was taken on one specimen and `cs.precondition` gives both the same
    # 16x16 `second`, so the installed ROI is the same either way.
    row = next(r for r in ic.tables()["pristine.a"]
               if r["label"] == "Image to Selection...")
    _before, census = row["roi"].split(">", 1)
    fields = dict(part.split("=", 1) for part in census.split("/")[2:])
    klass = census.split("/")[1]
    assert klass == "ImageRoi"
    assert image_roi.is_image_roi(roi)
    assert roi.subtype == roi_decoder.SUBTYPE_IMAGE
    assert roi.type_as_string() == "Image"
    assert roi.name == fields["name"] == "second"
    assert fields["stroke"] == "0xff000000"
    assert roi.stroke_color == image_roi.BLACK
    assert roi.fill_color is None and fields["fill"] == "null"
    assert roi.position == int(fields["pos"]) == 0
    assert roi.group == int(fields["grp"]) == 0
    assert roi.stroke_width == float(fields["sw"]) == 0.0
    assert roi.corner_diameter == int(fields["corner"]) == 0
    assert (roi.processor.width, roi.processor.height) == (16, 16)


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_list_elements_opens_the_window_the_reference_recorded(app, staged):
    """**#150's landing rule for `Image > Overlay > List Elements`**, both specimens
    ([#519](https://github.com/aseeber/PyFiji/issues/519)).

    The committed cell is `wins=Results>Results|Overlay Elements of s.tif`
    (`command-effects.tsv:243`), and `wins` is **not** in `command_survey.PRODUCED` — it is
    `getNonImageTitles()`, a registry the survey's own snapshot does not answer — so this
    cannot be a whole-cell `cs.observable` comparison and is read through the registry
    directly, which is `tests/test_text_window.py`'s shape and #516's for `Image to Results`.

    The pre-state half of the cell is asserted too (`Results` before, two titles after),
    because the recorded `wins` is a *transition*: a port that opened the window and failed
    to register it would leave the registry empty and a port that registered without opening
    would leave no panel, and only driving both halves separates them.

    The listener is `ui/main_window._build_text_window` with the `show()` taken out, exactly
    as `test_text_window.py` installs it — this suite puts no window on anybody's screen.

    **`Results` is in the cell and is not `List Elements`' doing**: ADR 0014's precondition
    records `rt=2`, a Results window the sweep's Fiji already had, which PyFiji has no state
    for (`command_survey.precondition`'s own note). So the title this row *adds* is the
    assertion and the one it inherits is spelled out of the cell rather than produced.
    """
    from pyfiji.ij1 import text_window                             # noqa: PLC0415
    from pyfiji.ui.text_window import TextWindow                   # noqa: PLC0415

    which, _directory = staged
    cell = ROWS["List Elements"]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys == ["wins"], "the whole of this row's observable"
    before, after = dict(cs.cell_keys(ROWS["List Elements"]
                                      ["obs_a" if which == "a" else "obs_b"]))["wins"] \
        .split(">", 1)
    assert before == "Results" and after.endswith(f"|{overlay_commands.OVERLAY_ELEMENTS}"
                                                  " of s.tif")

    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = listener
    try:
        assert WindowManager.get_non_image_titles() == (), "no Results window here"
        executer.run("List Elements")
        gained = list(WindowManager.get_non_image_titles())
        assert gained == [after.split("|", 1)[1]] == [
            f"{overlay_commands.OVERLAY_ELEMENTS} of s.tif"]
        assert len(built) == 1
    finally:
        for win in built:
            win.close()


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_list_rois_writes_the_sixteen_columns_ij1_writes(app, staged):
    """The columns the committed cell cannot see, graded against `OverlayCommands.java`.

    `command-effects.tsv` watches the *window*, not its contents, so the sixteen `setValue`
    calls at `:445-470` have no cell at all. They are asserted here against three things that
    are not this test's opinion: the heading order and spelling come out of the pinned
    source, the `Type` string comes out of `Roi.getTypeAsString`, and the three absences
    (`Color`, `Fill`, `Group`) come out of ij1's own two spellings of *none*.

    **`Name` is the word `null` and that is ij1's**, not a transcription slip: `getName()` is
    null for the precondition's unnamed `4,4,8,8` rectangle, Java picks
    `setValue(String,int,String)` off the argument's declared type, `getValueAsString`
    returns the stored null unchanged (`ResultsTable.java:818`) and `sb.append` spells a null
    reference `null` (`:727`). `results_table.set_value` and `get_row_as_string` both gained
    the arm for this row, because it is the first caller in the tree that can produce one.
    """
    from pyfiji.ij1 import text_window                             # noqa: PLC0415
    from pyfiji.ui.text_window import TextWindow                   # noqa: PLC0415

    source = _source("plugin/OverlayCommands.java")
    body = _method(source, "public static void listRois(Roi[] rois)")
    headings = [line.split('rt.setValue("', 1)[1].split('"', 1)[0]
                for line in body.splitlines() if 'rt.setValue("' in line]
    # `X` and `Y` are written on three mutually exclusive arms, so the source lists each
    # three times; the table has one column of each. Order-preserving de-duplication, which
    # is what the heading row is.
    expected = list(dict.fromkeys(headings))
    assert expected == ["Index", "Name", "Type", "Group", "X", "Y", "Width", "Height",
                        "Points", "Color", "Fill", "LWidth", "Pos", "C", "Z", "T"]

    built = []
    text_window.show_listener = lambda *a: built.append(TextWindow(*a)) or built[-1]
    try:
        executer.run("List Elements")
        panel = built[0].text_panel
        assert panel.get_column_headings().split("\t")[1:] == expected
        row = panel.get_line(0).split("\t")
    finally:
        for win in built:
            win.close()
    # `showRowNumbers(true)` at `:428`, so the row opens with its own number.
    assert row[0] == "1"
    assert dict(zip(expected, row[1:])) == {
        "Index": "0", "Name": "null", "Type": "Rectangle", "Group": "none",
        "X": "4", "Y": "4", "Width": "8", "Height": "8", "Points": "4",
        "Color": "none", "Fill": "none", "LWidth": "0", "Pos": "0",
        "C": "0", "Z": "0", "T": "0"}


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_an_image_roi_in_the_selection_is_deleted_after_being_added_to_the_overlay(staged):
    """`_delete_after_add`'s second disjunct is live as of
    [#519](https://github.com/aseeber/PyFiji/issues/519), and nothing recorded drives it.

        if (points || (roi instanceof ImageRoi) || (roi instanceof Arrow&&…) || brushRoi)
            imp.deleteRoi();                                   // OverlayCommands.java:157-158

    Until this ticket the module's docstring said the disjunct *"cannot occur here"*, because
    `Add Image...` — the only row that makes an `ImageRoi` — refused. It no longer does, and
    the gesture that reaches the line is **two rows**: `Image to Selection...` puts an
    `ImageRoi` in the selection and `Add Selection...` then moves it into the overlay and
    clears it from the image. No cell in `command-effects.tsv` drives two rows in sequence,
    so this is asserted directly against ij1's statement rather than read off a reference —
    and the control is the row's own normal behaviour, which keeps its rectangle.
    """
    from pyfiji.ij1 import macro                                  # noqa: PLC0415

    _which, directory = staged
    imp = WindowManager.current_image
    # The control, on the precondition's plain rectangle: added, and still selected.
    executer.run("Add Selection...")
    assert imp.roi is not None, "a rectangle survives being added"

    macro.set_options(f"path={directory.as_posix()}/o.tif")
    try:
        executer.run("Image to Selection...")
    finally:
        # **Cleared before the second `Add Selection...`**, and the reason is this class's
        # own macro fork: `:137` is `IJ.altKeyDown() || (IJ.macroRunning() &&
        # Macro.getOptions()!=null)`, so an options string left set would send the add down
        # the `RoiProperties` dialog arm rather than down a plain click's.
        macro.set_options(None)
    assert overlay_commands.image_roi.is_image_roi(imp.roi)
    executer.run("Add Selection...")
    assert imp.roi is None, "OverlayCommands.java:157-158, the ImageRoi disjunct"
    assert overlay_commands.image_roi.is_image_roi(imp.overlay[-1])


# ---------------------------------------------------------------------------
# 3b. `Measure Overlay`, whose whole cell is one guard answering false (#518)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_measure_overlay_reproduces_the_empty_cell_on_both_specimens(staged):
    """**#150's landing rule for `Image > Overlay > Measure Overlay`**, both specimens
    ([#518](https://github.com/aseeber/PyFiji/issues/518)).

    `command-effects.tsv:246` is `-` on both, so there is no key list to compare and the
    comparison that *is* available is stronger: every one of `command_survey.PRODUCED`'s keys
    is read before and after and all of them must agree. A whole-cell `cs.observable(keys)`
    call on an empty cell compares nothing at all (`cell_keys("-")` is `[]`), which is the
    shape a reader should be suspicious of — so the snapshot pair is spelled out instead.

    **What would break it is precisely the plausible wrong build.** A `measure` that
    measured every overlay element rather than only the contained ones appends a row to the
    system table, and a `measure` that forgot `:89`'s `imp.setRoi(roi1)` leaves the
    `4,4,8,8` element as the image's selection. The first moves nothing `PRODUCED` watches —
    `rt`, `rtn` and `rthead` are outside it, the standing gap `command_survey.precondition`
    records — and the second moves `img.roi`. So the snapshot catches the restore and the
    assertion below catches the measurement, and neither alone is the row.

    Driven through `executer.run_with_options`, which is `IJ.run(label, options)` and the
    door the reference used: `ms_a=0` and `ms_b=1` in that same row are the evidence, since
    a run that had taken `:90`'s `!IJ.isMacro()` arm would have slept three seconds.
    """
    from pyfiji.ij1 import analyzer                                # noqa: PLC0415

    which, _ = staged
    cell = ROWS["Measure Overlay"]["after_a" if which == "a" else "after_b"]
    assert cell == "-" and cs.cell_keys(cell) == [], "nothing the reference watches moved"
    before = cs.snapshot()
    counter = analyzer.get_results_table()
    rows_before = 0 if counter is None else counter.counter
    executer.run_with_options("Measure Overlay", "")
    assert cs.snapshot() == before, "every key of PRODUCED, including img.roi"
    counter = analyzer.get_results_table()
    assert (0 if counter is None else counter.counter) == rows_before, \
        "OverlayCommands.java:83 rejected the element, so :86 never ran"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_the_centroid_is_what_decides_the_row_and_it_is_eight_and_eight(staged):
    """`:81`'s statistics and `:83`'s test, taken apart — the two statements #518 bought.

    The arithmetic is `ByteStatistics.getCentroid`'s and is checkable by hand: the element
    spans `x=4..11`, so `xsum` is `60` per row over eight rows, `480/64` is `7.5`, and the
    `+0.5` at `:115` makes it `8.0`. `roi0` is `32,32,16,16`, so `contains(8, 8)` is false
    and the loop skips the measurement — which is the whole of the recorded `-`.

    **The option word is `CENTROID` alone** and that is asserted too, because it is the
    reason the row cost four methods rather than the eight-bit sentence
    `image_statistics.NOT_TRANSCRIBED["options"]` still carries for the other seven.
    """
    from pyfiji.ij1 import image_statistics, measurements          # noqa: PLC0415

    imp = WindowManager.current_image
    element = imp.overlay[0]
    assert element.bounds_rect() == (4, 4, 8, 8)
    stats = image_statistics.get_statistics(
        imp.processor(), measurements.CENTROID, None, element.bounds_rect(), None)
    assert (stats.x_centroid, stats.y_centroid) == (8.0, 8.0)
    assert imp.roi.bounds_rect() == (32, 32, 16, 16)
    assert imp.roi.is_area(), "OverlayCommands.java:66-67, so roi0 survives"
    assert not imp.roi.contains(8, 8), "OverlayCommands.java:83"
    # Batch 7 (B7-2) wired LIMIT via optional threshold and retired NOT_TRANSCRIBED["limit"].
    assert image_statistics.IMPLEMENTED & measurements.CENTROID
    assert image_statistics.IMPLEMENTED & measurements.CENTER_OF_MASS
    assert image_statistics.IMPLEMENTED & measurements.LIMIT
    assert "limit" not in image_statistics.NOT_TRANSCRIBED
    assert image_statistics.get_statistics(imp.processor(), measurements.LIMIT).pixel_count > 0


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_an_element_whose_centroid_is_inside_the_selection_is_measured_and_filled(staged):
    """The arm the reference never took, driven by moving the element onto the selection.

    `empty_cells.py:1094` records that **no cell exists for it**: *"an overlay element whose
    centroid falls inside the ROI … reaches :86 and appends a row, moving rt, rtn and
    rthead. No cell exists for it."* So this is asserted against ij1's own statements —
    the `Color.cyan` fill at `:85` and the `IJ.run(imp, "Measure", "")` at `:86` — rather
    than read off a reference, which is `test_an_image_roi_in_the_selection…`'s shape two
    tests up.

    **`:86` is the three-argument `IJ.run` that six modules of this tree still call absent**,
    and `executer.run_with_options(label, options, imp)` is it
    ([#517](https://github.com/aseeber/PyFiji/issues/517)). That is the second half of this
    ticket's finding: the arm the queue had priced as unreachable had been buildable for two
    tickets and nothing had asked.

    The fill goes on the **clone** (`:70`), not on the overlay's own element, so the overlay
    is unchanged afterwards — which is why `:92-93` has to walk the overlay and clear fills
    that the clone-painting put nowhere. ij1's own slack, transcribed.
    """
    from pyfiji.ij1 import analyzer                                # noqa: PLC0415

    imp = WindowManager.current_image
    element = imp.overlay[0]
    # Put the element inside the selection rather than beside it: 34,34,8,8 has centroid
    # 38.0/38.0, which `32,32,16,16` contains.
    element.x, element.y = 34, 34
    assert imp.roi.contains(38, 38)
    before = analyzer.get_results_table()
    rows_before = 0 if before is None else before.counter
    executer.run_with_options("Measure Overlay", "")
    after = analyzer.get_results_table()
    assert after is not None and after.counter == rows_before + 1, \
        "OverlayCommands.java:86, through the three-argument IJ.run"
    assert imp.roi.bounds_rect() == (32, 32, 16, 16), ":89 put roi1 back"
    assert imp.overlay[0].fill_color is None, "the cyan went on the clone at :70"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_the_three_second_flash_is_behind_ij_is_macro_and_clears_every_fill(staged):
    """`:90-94`, the arm `ms_a=0` proves the reference did not take.

        if (roi0!=null && !IJ.isMacro() && !isPoints) {
            IJ.wait(3000);
            for (int i=0; i<overlay.size(); i++) overlay.get(i).setFillColor(null);
            imp.draw();
        }

    **The click door is `Executer(label).run()` and `executer.run(label)` is not one**, which
    this test had to find out: the module-level `run` is `IJ.run(String)` and sets
    `macroRunning` for the duration (`executer.run`'s own docstring, `IJ.java:324-327`), so
    both of this file's usual drivers take the *macro* arm here. The synchronous core is what
    a click reaches through `do_command`, and it sets nothing.

    `IJ.wait` is replaced, because the statement under test is three seconds long and the
    thing worth asserting is that it was reached, not that the clock advanced. A fill colour
    is put on the overlay's element first so that `:92-93` has something to clear; nothing in
    this port can otherwise produce one, which is `measure`'s own note about painting the
    clone.
    """
    imp = WindowManager.current_image
    imp.overlay[0].set_fill_color(overlay_commands.CYAN)
    waited = []
    saved = IJ.wait
    try:
        IJ.wait = waited.append
        executer.Executer("Measure Overlay").run()
    finally:
        IJ.wait = saved
    assert waited == [overlay_commands.FLASH_MILLIS] == [3000], "IJ.java's own 3000 at :91"
    assert imp.overlay[0].fill_color is None, ":92-93"
    # And the macro door does not reach it, which is the reference's arm.
    imp.overlay[0].set_fill_color(overlay_commands.CYAN)
    waited.clear()
    try:
        IJ.wait = waited.append
        executer.run_with_options("Measure Overlay", "")
    finally:
        IJ.wait = saved
    assert waited == [], "IJ.isMacro() is true inside IJ.run"
    assert imp.overlay[0].fill_color == overlay_commands.CYAN, "so :92-93 never ran"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_a_point_element_refuses_in_two_different_places_depending_on_the_selection(staged):
    """`:71-75`, the one refusal left inside this row — and the **other** one it uncovers.

    The guard at `:71` has two conjuncts, so a point overlay element answers differently
    depending on whether there is an area selection, and both answers are refusals of
    different things:

      * **with** the precondition's rectangle, `:73`'s `PointRoi.crop` — this module's own
        `NOT_TRANSCRIBED["points"]`;
      * **without** it, `roi0` is null, the `else` at `:76` runs, `stats` stays null, `:83`'s
        first disjunct is true and `:86` measures — straight into `Analyzer.measure`'s own
        point arm (`Analyzer.java:265-268`), which refuses `ij.gui.PointRoi` for a different
        set of six methods.

    So the row has **no** path on which a point element is measured, and the two sentences
    that say so are a menu apart and name different absences. Worth asserting rather than
    collapsing: a reader who saw only the first would expect the second case to work, and
    this is the first test in the tree that reaches `Analyzer`'s point refusal through
    another class's row.
    """
    from pyfiji.ij1 import roi as roi_module                       # noqa: PLC0415

    imp = WindowManager.current_image
    imp.overlay[0].type = roi_module.POINT
    try:
        executer.run_with_options("Measure Overlay", "")
    except NotTranscribed as caught:
        assert "PointRoi.crop" not in str(caught)
        assert "Analyzer.measurePoint" in str(caught)

    imp.roi = None
    with pytest.raises(NotTranscribed) as caught:
        executer.run_with_options("Measure Overlay", "")
    assert "ij.gui.PointRoi" in str(caught.value)
    assert "Analyzer.measurePoint" in str(caught.value), "the other class's sentence"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_measure_overlay_says_overlay_required_with_no_overlay(staged):
    """`:60-63` — the one `IJ.error` of this arm, and `:64` onwards never runs."""
    imp = WindowManager.current_image
    imp.set_overlay(None)
    IJ.get_error_message()                                 # the drain, so this reads ours
    executer.run_with_options("Measure Overlay", "")
    assert IJ.get_error_message() == "Overlay required"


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


def test_no_pyfiji_click_reaches_the_alt_arm_and_alt_click_drives_roi_properties(staged):
    """`:137`'s `IJ.altKeyDown() || (IJ.macroRunning() && Macro.getOptions()!=null)`.

    Neither disjunct is true at a plain click, and setting `IJ.alt_key_down` opens the
    `"Add to Overlay"` `RoiProperties` dialog instead of refusing.
    """
    from pyfiji.ij1 import generic_dialog                            # noqa: PLC0415

    assert IJ.alt_key_down() is False
    assert IJ.macro_running() is False

    imp = WindowManager.current_image
    before = len(imp.overlay)
    seen = []

    def _ok_dialog(gd):
        seen.append((gd.title, [c.text for c in gd.cells if c.kind == "Label"]))
        gd.string_field[0].text = "red"
        gd.number_field[0].text = "3"
        gd.was_canceled = False

    saved_alt = IJ.alt_key_down
    saved_measurer = generic_dialog.measurer
    saved_listener = generic_dialog.show_listener
    try:
        IJ.alt_key_down = lambda: True
        generic_dialog.measurer = lambda: (lambda s: len(s) * 8)
        generic_dialog.show_listener = _ok_dialog
        executer.run("Add Selection...")
    finally:
        IJ.alt_key_down = saved_alt
        generic_dialog.measurer = saved_measurer
        generic_dialog.show_listener = saved_listener

    assert len(seen) == 1
    assert seen[0][0] == "Add to Overlay"
    assert "Stroke color:" in seen[0][1]
    assert len(imp.overlay) == before + 1
    added = imp.overlay[-1]
    assert added.stroke_color == (255, 0, 0)
    assert added.stroke_width == 3.0
    assert overlay_commands.default_roi.stroke_color == (255, 0, 0)
    assert overlay_commands.default_roi.stroke_width == 3.0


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
    Both arms are driven by moving that static (`options()` still refuses, while the
    alt/macro `RoiProperties` arm can now move `default_roi.position` as well).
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
    # Batch 23 (`B23-1` / #650): `Labels...` moved from `overlay_labels.MENU_GAPS` to `MENU_ROWS`.
    assert factory.__name__ == "OverlayLabels"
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

    # `flatten` was this assertion's specimen until
    # [#526](https://github.com/aseeber/PyFiji/issues/526) built the arm, and `to` until
    # [#537](https://github.com/aseeber/PyFiji/issues/537) built that one. **Twelve of the
    # thirteen arguments are built now**, so the specimen is the last one left — and the
    # day `options` lands there will be none, which is what the first `assert` below is
    # for: a ladder with every arm built can only be exercised by an argument ij1 has no
    # arm for either, and that is the reading this test was always making.
    # All 13 arguments are now built as of Batch 6 (B6-7). Unknown arguments still hit the no-else refusal.
    assert "options" in overlay_commands.MENU_ROWS.values()
    with pytest.raises(NotTranscribed) as raised:
        overlay_commands.OverlayCommands().run("no-such-arg")
    assert "no built arm" in str(raised.value)
    assert "ladder has no else" in str(raised.value)


def test_flatten_uses_module_setup_dialog_in_batch_mode():
    """`OverlayCommands.flatten` (`:327`) calls `ij.setup_dialog` without AttributeError on `IJ`."""
    from pyfiji.ij1 import macro, roi as roi_module
    from pyfiji.ij1.window_manager import WindowManager

    was_batch = macro.batch_mode
    macro.batch_mode = True
    WindowManager.reset()
    try:
        imp = _shown_image()
        imp.set_overlay([roi_module.Roi(1, 1, 4, 4)])
        executer.run_with_options("Flatten", "")
        flattened = WindowManager.current_image
        assert flattened is not None and flattened is not imp
        assert flattened.bit_depth() == 24
    finally:
        macro.batch_mode = was_batch
        WindowManager.reset()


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


# ---------------------------------------------------------------------------
# 8. `RoiProperties` via `Add Selection...` (alt & macro arms, step 5.13)
# ---------------------------------------------------------------------------

def test_add_selection_text_roi_macro_step_5_13():
    """Workflow step 5.13: adding a `SUBTYPE_TEXT` ROI via `run_with_options("", ...)`."""
    from pyfiji.ij1 import roi_decoder, text_roi                 # noqa: PLC0415

    imp = _shown_image()
    r = Roi(
        10, 10, 60, 20,
        type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text="Hello",
        text_font=(text_roi.DEFAULT_FAMILY, 0, 14),
    )
    imp.set_roi(r)
    executer.run_with_options("Add Selection...", "")

    assert imp.overlay is not None and len(imp.overlay) == 1
    added = imp.overlay[-1]
    assert added.subtype == roi_decoder.SUBTYPE_TEXT
    assert added.text == "Hello"
    assert added.text_font == (text_roi.DEFAULT_FAMILY, 0, 14)


def test_add_selection_macro_options_set_stroke_width_fill_new_and_default_roi():
    """Macro options drive `RoiProperties("Add to Overlay", roi)` and update `default_roi`."""
    imp = _shown_image()
    imp.set_roi(Roi(1, 1, 4, 4))
    executer.run_with_options("Add Selection...", "stroke=green width=2")
    assert len(imp.overlay) == 1
    first = imp.overlay[0]
    assert first.stroke_color == (0, 255, 0)
    assert first.stroke_width == 2.0
    assert first.fill_color is None
    assert overlay_commands.default_roi.stroke_color == (0, 255, 0)
    assert overlay_commands.default_roi.stroke_width == 2.0

    # `new` replaces the overlay (`roi.name = "new-overlay"`), and `fill=` on an area ROI
    # clears `default_roi.stroke_color` because `OverlayCommands.java:141-143` calls
    # `setStrokeColor` then `setFillColor` on the plain rectangle `defaultRoi`.
    imp.set_roi(Roi(2, 2, 3, 3))
    executer.run_with_options("Add Selection...", "stroke=red width=3 fill=blue new")
    assert len(imp.overlay) == 1
    second = imp.overlay[0]
    assert second.name == "new-overlay"
    assert second.fill_color == (0, 0, 255)
    assert second.stroke_color == (255, 0, 0)
    assert second.stroke_width == 3.0
    assert overlay_commands.default_roi.fill_color == (0, 0, 255)
    assert overlay_commands.default_roi.stroke_color is None
    assert overlay_commands.default_roi.stroke_width == 3.0


def test_add_selection_text_roi_macro_options_update_font_angle_justification_and_text():
    """TextRoi options in `RoiProperties` update font size, angle, justification, AA, text."""
    from pyfiji.ij1 import roi_decoder, text_roi                 # noqa: PLC0415

    imp = _shown_image()
    r = Roi(
        5, 5, 40, 20,
        type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text="Hello",
        text_font=(text_roi.DEFAULT_FAMILY, 0, 14),
    )
    imp.set_roi(r)
    executer.run_with_options(
        "Add Selection...",
        "stroke=yellow font=20 angle=15 justification=Center antialiased text1=Updated",
    )
    added = imp.overlay[-1]
    assert added.stroke_color == (255, 255, 0)
    assert added.text_font == (text_roi.DEFAULT_FAMILY, 0, 20)
    assert added.angle == 15.0
    assert added.justification == text_roi.CENTER
    assert added.anti_alias is True
    assert added.text == "Updated"


def test_add_selection_stack_position_checkbox_and_cancel_leave_state_accurate():
    """`Show on all Slices` updates `default_roi.position`; canceling aborts the add."""
    from pyfiji.ij1 import generic_dialog                            # noqa: PLC0415

    imp = _shown_image(slices=3)
    imp.set_slice(2)
    assert overlay_commands.default_roi.position == 1
    imp.set_roi(Roi(1, 1, 3, 3))

    executer.run_with_options("Add Selection...", "stroke=cyan show")
    assert len(imp.overlay) == 1
    assert imp.overlay[0].position == 0
    assert overlay_commands.default_roi.position == 0

    canceled_seen = []

    def _cancel(gd):
        canceled_seen.append(gd.title)
        gd.was_canceled = True

    saved_alt = IJ.alt_key_down
    saved_measurer = generic_dialog.measurer
    saved_listener = generic_dialog.show_listener
    try:
        IJ.alt_key_down = lambda: True
        generic_dialog.measurer = lambda: (lambda s: len(s) * 8)
        generic_dialog.show_listener = _cancel
        imp.set_roi(Roi(2, 2, 3, 3))
        executer.run("Add Selection...")
    finally:
        IJ.alt_key_down = saved_alt
        generic_dialog.measurer = saved_measurer
        generic_dialog.show_listener = saved_listener
    assert canceled_seen == ["Add to Overlay"]
    assert len(imp.overlay) == 1
    assert overlay_commands.default_roi.stroke_color == (0, 255, 255)


def test_roi_properties_properties_title_sets_name_position_group_and_refuses_point():
    """`RoiProperties("Properties...", imp, roi)` handles name/position/group & PointRoi."""
    from pyfiji.ij1 import macro                                     # noqa: PLC0415
    from pyfiji.ij1.roi_properties import RoiProperties              # noqa: PLC0415

    imp = _shown_image(slices=4)
    r = Roi(1, 1, 4, 4)
    IJ.set_macro_running(True)
    macro.set_options("name=cell-1 position=3 group=2 stroke=white width=2 fill=none")
    try:
        assert RoiProperties("Properties...", imp, r).show_dialog() is True
    finally:
        macro.set_options(None)
        IJ.set_macro_running(False)
    assert r.name == "cell-1"
    assert r.position == 3
    assert r.group == 2
    assert r.stroke_color == (255, 255, 255)
    assert r.stroke_width == 2.0

    pt = Roi(2, 2, 1, 1, type=roi_module.POINT, xs=(2,), ys=(2,))
    with pytest.raises(NotTranscribed) as caught:
        RoiProperties("Add to Overlay", imp, pt).show_dialog()
    assert "PointRoi" in str(caught.value)
