"""One row, refused, and the evidence that the refused arm is the measured one — #318.

`Image > Overlay > Labels...` is `ij.plugin.OverlayLabels`: six widgets over five fields of
`ij.gui.Overlay` that [ADR 0007](../docs/adr/0007-image-data-model.md) §6 declined. The
ticket's question was whether to move that decision or to name it, and the answer is in
`run`'s three-step binding: the reference's precondition carries an overlay, so the arm it
measured is the one that binds the *image's* list, and that list cannot answer the first
statement of `showDialog`. The class's own `defaultOverlay` is the other arm and nothing
measured it.

WHAT THIS FILE ASSERTS AND WHERE EACH ASSERTION'S EVIDENCE COMES FROM
=====================================================================
* **ij1's own source**, for every claim about the two arms, the font default and the five
  declarations. Each reads the pinned tree and skips when `build/ij1src` is not unpacked,
  which is `tests/test_overlay_commands.py`'s rule.
* **The committed effect cell**, for the invariant: `command-effects.tsv` records this row
  as moving nothing on both specimens, and the refusal reproduces that for a different
  reason than ij1 had — which is the only kind of agreement a refusal can offer and is the
  shape `overlay_commands.NOT_TRANSCRIBED["image-roi"]` already relies on.
* **The declarations**, for the registration: the row answers `NeedsMechanism`, the sentence
  is the registry's own object, and `command_survey.MECHANISM_NAMES` declares exactly one
  name for it.
* **The handoff**, for `createOverlay`, which moved here from `ij1/overlay_commands.py` with
  the ticket.

THE SELF-SWEEP TRAP, AND WHY IT CANNOT FIRE HERE
================================================
`tools/silent_arms.py` sweeps `src/pyfiji/ij1/` only, so this file is outside its corpus.
`line_citations`, `range_citations` and `bullet_citations` read `git ls-files` and this file
is in it — so every `File.java:NNN` below is a real citation that resolves, and the ones
that name a value are checked against the pinned tree by the test that uses them rather than
by being quoted. **The mechanism sentence is never spelled here**, only read off
`overlay_labels.NOT_TRANSCRIBED`, so this file cannot become a second home for a refusal
`tools/claim_audit.py` would then find twice.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                      # noqa: E402
from pyfiji.ij1 import analyzer, executer, overlay as overlay_module, overlay_labels
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

LABEL = "Labels..."

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this module's one global.

    Three tests below put an image in the window manager, and two of them add an overlay
    to it; a leaked front image moves the observable of any later test in the suite that
    reads a snapshot without staging a precondition first, which is exactly the shape that
    fixture exists for. `overlay_labels.default_overlay` is saved as well, for
    `test_overlay_commands.py`'s reason about `default_roi`: it is ij1's `private static`,
    nothing in the shipped port appends to it, and the two tests that assert it is still
    empty would go green on a leak rather than red.
    """
    saved = list(overlay_labels.default_overlay)
    yield
    overlay_labels.default_overlay[:] = saved


def _lines(relative):
    """One file of the pinned tree as a 1-based line list, or a skip.

    `build/` is gitignored (`check_sweep.py:126`), so a test that quietly stopped comparing
    would be exactly the failure a ratchet is for."""
    path = IJ1 / relative
    if not path.exists():
        pytest.skip(f"pinned ij1 tree not unpacked: {path}")
    return [""] + path.read_text(encoding="utf-8", errors="replace").splitlines()


def _shown_image(overlay=None):
    """A small 8-bit image in the window manager, as the front one, with an optional overlay."""
    import numpy as np                                           # noqa: PLC0415

    from pyfiji.ij1.image_plus import ImagePlus                  # noqa: PLC0415

    WindowManager.reset()
    imp = ImagePlus.from_array("t.tif", np.zeros((8, 8), np.uint8))
    imp.overlay = overlay
    WindowManager.set_temp_current_image(imp)
    return imp


# ---------------------------------------------------------------------------
# 1. The row: one label, one mechanism, and the registry's own sentence
# ---------------------------------------------------------------------------

def test_the_row_refuses_by_a_mechanism_the_survey_declares_and_is_the_registrys_own():
    """`NeedsMechanism`, not `NotBuilt` — and the sentence is one object, not two spellings.

    Identity against `executer.MECHANISM_GAPS` for the same reason
    `test_overlay_commands.py` asserts it: the module and the registry cannot hold two
    wordings of one refusal. `cs.mechanism_named` for the other half, which is what
    `--pane mechanism` fails on.
    """
    factory, _entry = executer.COMMANDS[LABEL]
    assert factory.__name__ == "NeedsMechanism"
    sentence = overlay_labels.MENU_GAPS[LABEL]
    assert executer.MECHANISM_GAPS[LABEL] is sentence
    assert sentence is overlay_labels.NOT_TRANSCRIBED
    assert cs.mechanism_named(sentence) == "an overlay's label properties"


def test_the_click_and_the_class_refuse_in_the_same_words():
    """`show_dialog` raises the sentence `MENU_GAPS` publishes, so the two cannot drift.

    `NeedsMechanism.run` prints *"PyFiji has no {arg} yet"* around the same noun phrase, so a
    reader who reaches the class by calling it and a reader who reaches it by clicking are
    told the same thing. `gel_analyzer`'s arrangement, and the reason `NOT_TRANSCRIBED` is a
    module constant rather than a literal in two places.
    """
    with pytest.raises(NotTranscribed) as raised:
        overlay_labels.OverlayLabels().show_dialog()
    assert overlay_labels.NOT_TRANSCRIBED in str(raised.value)


def test_the_row_is_not_claimed_by_the_class_next_door():
    """`ij.plugin.OverlayCommands` owns fourteen rows and this is not one of them.

    The two classes share a submenu and one method, and until #318 they shared a module as
    well. `overlay_commands` must now claim neither the label nor the refusal, or the
    registry would have two owners for one row and `executer` would raise `MisdeclaredRows`
    at import — which is the check this makes visible rather than trusting.
    """
    from pyfiji.ij1 import overlay_commands                      # noqa: PLC0415

    assert LABEL not in overlay_commands.MENU_ROWS
    assert LABEL not in overlay_commands.MENU_GAPS
    assert not hasattr(overlay_commands, "create_overlay")


# ---------------------------------------------------------------------------
# 2. The ruling: which arm the reference took
# ---------------------------------------------------------------------------

def test_run_binds_the_images_overlay_when_there_is_one_and_the_static_when_there_is_not():
    """`OverlayLabels.java:25-35`, both arms, each one statement from the raise.

    **This is the whole of the ruling.** The class's own `defaultOverlay` is a list PyFiji
    could give the five properties to; the image's overlay is not, by ADR 0007 §6. If the
    reference had clicked this row on an image with no overlay, half of it would be
    buildable. It did not — see the cell below — so building the half would be running on the
    arm nothing measured and refusing on the arm that was.
    """
    imp = _shown_image(overlay=[Roi(4, 4, 8, 8)])
    plugin = overlay_labels.OverlayLabels()
    with pytest.raises(NotTranscribed):
        plugin.run("")
    assert plugin.overlay is imp.overlay, ":32 bound the image's list"

    _shown_image(overlay=None)
    other = overlay_labels.OverlayLabels()
    with pytest.raises(NotTranscribed):
        other.run("")
    assert other.overlay is overlay_labels.default_overlay, ":35 fell through to the static"


def test_the_preconditions_overlay_is_what_puts_the_reference_on_the_refused_arm():
    """Both committed preconditions carry an overlay, so `:31`'s test was false in ij1.

    Read out of `command-effects.tsv` rather than retyped: the specimen state both effect
    tables were taken against installs one overlay ROI at 4,4,8,8, and that single fact is
    what decides which of `run`'s two arms this row's cell belongs to. It is the same
    precondition `test_overlay_commands.py`'s `staged` fixture describes, which is why the
    two files can disagree about nothing.
    """
    row = {r["label"]: r for r in cs.effects()}[LABEL]
    assert "ovl=1:4,4,8,8" in row["pre_a"], row["pre_a"]
    assert "ovl=1:4,4,8,8" in row["pre_b"], row["pre_b"]


def test_the_row_is_invariant_and_moved_nothing_which_is_what_the_refusal_reproduces():
    """`docs/wayfinder/command-effects.tsv:245`, both specimens, and the agreement is real.

    A refusal cannot reproduce a cell that moves, and this one does not have to: ij1 opened
    the dialog, its listener read every value back unchanged, `changes` at
    `OverlayLabels.java:84-86` was false and the write block never ran. PyFiji's refusal is
    above every statement that could move a watched term. Same cell, different reason, and
    the reason is written down so nobody reads the agreement as a build.
    """
    row = {r["label"]: r for r in cs.effects()}[LABEL]
    assert row["tier"] == "invariant"
    assert row["after_a"] == "-" and row["obs_a"] == "-"
    assert row["after_b"] == "-" and row["obs_b"] == "-"
    assert row["outcome_a"] == "OK" and row["outcome_b"] == "OK", (
        "ij1 completed the row -- the cell is empty because nothing moved, not because it threw")


# ---------------------------------------------------------------------------
# 3. The five fields, from ij1's source
# ---------------------------------------------------------------------------

def test_the_five_properties_are_declared_with_no_initialiser_so_a_new_overlay_has_defaults():
    """`Overlay.java:15-19` — and the first of them is spelled `label`, not `drawLabels`.

    This is what makes `create_overlay`'s reduction exact: a `new Overlay()` carries `false`,
    `false`, `false`, null and null, which is what an empty list carries too. The assertion
    is that none of the five declarations assigns anything, because an initialiser on any one
    of them would make the reduction a lie in one field.
    """
    src = _lines("gui/Overlay.java")
    declared = [src[n].strip() for n in range(15, 20)]
    assert declared == [
        "private boolean label;",
        "private boolean drawNames;",
        "private boolean drawBackgrounds;",
        "private Color labelColor;",
        "private Font labelFont;",
    ]
    assert not any("=" in line for line in declared)


def test_pyfijis_overlay_module_offers_no_accessor_for_any_of_the_five():
    """ADR 0007 §6, asserted rather than quoted — the reduction is a decision and not an
    oversight.

    `ij1/overlay.py` is four functions over a list. If any of these five ever grew an
    accessor there, this row would stop being a refusal and this test is what would say so
    first.
    """
    for name in ("draw_labels", "draw_names", "draw_backgrounds", "label_color", "label_font",
                 "get_draw_labels", "set_label_color", "set_label_font"):
        assert not hasattr(overlay_module, name), name


def test_the_adr_decision_gates_this_row_and_overlay_options_and_the_prose_counts_both():
    """**The §6 ruling frees two labels, not one**
    ([#519](https://github.com/aseeber/PyFiji/issues/519)) — derived, not asserted in prose.

    `Image > Overlay > Overlay Options...` is filed behind `ij.gui.RoiProperties`, a 456-line
    dialog that is genuinely first on its path. But its *whole measured cell* is two
    statements below that dialog, and `image-census.pristine.a.tsv` is where they are: the
    row moves `drawlabels` and `ovllab` and nothing else. Those are
    `Analyzer.drawLabels(false)` and `overlay.drawBackgrounds(true)`
    (`RoiProperties.java:245-246`), the first of which `analyzer.draw_labels` already is and
    the second of which is one of the five this module refuses.

    So building `RoiProperties` whole would leave both terms of that row's cell where they
    are, and that is the fact the ruling is owed. Read off the committed census and the
    pinned source rather than restated, because a prose claim that a mechanism is *not* the
    binding one is exactly the kind nothing else in the tree would ever check.
    """
    import image_census as ic                                      # noqa: PLC0415

    row = next(r for r in ic.tables()["pristine.a"]
               if r["label"] == "Overlay Options...")
    moved = tuple(row["moved"].split(","))
    assert moved == (ic.LEAK_TERM, "ovllab"), "the row's whole measured observable"
    assert row[ic.LEAK_TERM] == "1>0" and row["ovllab"] == "lnb/null/null>lnB/null/null"
    assert row["note"].endswith("(RoiProperties.java:245-246)")

    # The two statements the note names, off the pinned source, so the reading above is the
    # file's and not this test's memory of it.
    src = _lines("gui/RoiProperties.java")
    assert src[244].strip() == "overlay.drawLabels(labels);"
    assert src[245].strip() == "Analyzer.drawLabels(labels);"
    assert src[246].strip() == "overlay.drawBackgrounds(true);"
    # `overlay!=null` at `:236` is the guard, and ADR 0014's precondition always satisfies it.
    assert src[236].strip() == "if (overlay!=null) {"

    # One of the two is here and one is not, which is the split that makes the row
    # unbuildable on the dialog alone.
    assert hasattr(analyzer, "draw_labels")
    assert not hasattr(overlay_module, "draw_backgrounds")

    # And the twelve `Overlay.java` methods the prose prices the move at, derived.
    import re                                                      # noqa: PLC0415

    names = ("label", "drawNames", "drawBackgrounds", "labelColor", "labelFont")
    pattern = re.compile(r"\b(" + "|".join(names) + r")\b")
    methods, current = set(), None
    for line in _lines("gui/Overlay.java")[1:]:
        signature = re.match(r"\s*(public|private|protected)[\w\s\[\]<>,]*\s(\w+)\s*\(", line)
        if signature:
            current = signature.group(2)
        if current and pattern.search(line):
            methods.add(current)
    assert len(methods) == 12, sorted(methods)
    assert "create" in methods, "the one PyFiji reaches, through overlay.duplicate"


def test_the_analyzer_static_and_a_fresh_overlays_flag_start_disagreeing():
    """`Analyzer.java:19` is `= true` and `Overlay.java:15` is a default `false`.

    `OverlayLabels.java:93-94` is the only place in ij1 that writes both, and it is inside the
    `changes` guard — so the two agree only after somebody moves a widget on the row this
    file refuses. PyFiji holds the first and not the second, which is the asymmetry
    `analyzer._draw_labels`' note now records.
    """
    src = _lines("plugin/filter/Analyzer.java")
    assert src[19].strip() == "private static boolean drawLabels = true;"
    assert analyzer._draw_labels is True                          # noqa: SLF001

    writes = _lines("plugin/OverlayLabels.java")
    assert writes[93].strip() == "overlay.drawLabels(showLabels);"
    assert writes[94].strip() == "Analyzer.drawLabels(showLabels);"


# ---------------------------------------------------------------------------
# 4. The font the dialog offers and the font the canvas draws
# ---------------------------------------------------------------------------

def test_the_dialog_shows_twelve_for_an_overlay_the_canvas_would_draw_at_nine_or_twelve():
    """`OverlayLabels.java:51` against `ImageCanvas.java:446`, which disagree by construction.

    `:51` sets `fontSize = 12` before `:52` looks for a font, so an overlay that has never
    been through this dialog offers **12**. With `labelFont` null the canvas does not use 12:
    it picks per ROI off the selection's screen box, and `ImageCanvas.java:458-464` then sets
    `smallFont` or `largeFont`. Both numbers are in `FONT_SIZES`; neither is the answer,
    because with no font the answer is per ROI and a `Choice` has one slot.
    """
    labels = _lines("plugin/OverlayLabels.java")
    assert labels[51].strip() == "fontSize = 12;"
    assert labels[52].strip() == "Font font = overlay.getLabelFont();"

    canvas = _lines("gui/ImageCanvas.java")
    assert canvas[446].strip() == "int size = width>40 || height>40?12:9;"
    assert "9" in overlay_labels.FONT_SIZES and "12" in overlay_labels.FONT_SIZES


def test_the_offered_sizes_are_ij1s_twelve_in_ij1s_order():
    """`OverlayLabels.java:12`, read back rather than trusted.

    The order is what `getNextChoice` reads positionally, so a re-sorted tuple would be a
    different dialog even though it offers the same numbers.
    """
    line = _lines("plugin/OverlayLabels.java")[12]
    quoted = [part for i, part in enumerate(line.split('"')) if i % 2 == 1]
    assert tuple(quoted) == overlay_labels.FONT_SIZES


def test_three_of_the_six_widgets_turn_labels_on_and_only_one_of_them_is_that_checkbox():
    """`OverlayLabels.java:88-92`, the block that ticks a checkbox the user did not tick.

    Changing the colour turns labels on. So does changing the size, and so does ticking *Use
    names as labels* — and the last of the three is one-directional, where the other two are
    equality tests, so un-ticking names does not turn labels off again.
    """
    src = _lines("plugin/OverlayLabels.java")
    assert src[88].strip() == "if ((showNames&&!showNames2) || colorChanged || sizeChanged) {"
    assert src[89].strip() == "showLabels = true;"
    assert src[91].strip() == "((Checkbox)checkboxes.elementAt(0)).setState(true);"
    # `:82-83` are the two equality tests the block's other disjuncts read.
    assert src[82].strip() == "boolean colorChanged = !colorName.equals(colorName2);"
    assert src[83].strip() == "boolean sizeChanged = fontSize!=fontSize2;"


# ---------------------------------------------------------------------------
# 5. createOverlay, which came home with the ticket
# ---------------------------------------------------------------------------

def test_create_overlay_is_a_fresh_empty_list_and_not_the_static_itself():
    """`OverlayLabels.java:116-118` — `defaultOverlay.duplicate()`, reduced to the list.

    A **copy**, because ij1's `duplicate()` builds a new `Overlay` through `create()`. Handing
    back `default_overlay` itself would let `overlay_commands.add_selection` append to this
    module's static, which is the one way an empty list stops being empty.
    """
    made = overlay_labels.create_overlay()
    assert made == []
    assert made is not overlay_labels.default_overlay
    assert overlay_labels.default_overlay == []


def test_add_selection_still_reaches_create_overlay_through_this_module():
    """The handoff, end to end: the one caller `createOverlay` ever had still gets its list.

    `OverlayCommands.java:152-153` calls it whenever the image has no overlay yet, so a
    selection added to a bare image is the path that proves the move did not break the row
    that was built.
    """
    from pyfiji.ij1 import overlay_commands                      # noqa: PLC0415

    imp = _shown_image(overlay=None)
    imp.roi = Roi(2, 2, 3, 3)
    overlay_commands.add_selection()
    assert imp.overlay is not None and len(imp.overlay) == 1
    assert imp.overlay[0].bounds_rect() == (2, 2, 3, 3)
    assert overlay_labels.default_overlay == [], "the static is still empty"
