"""PyFiji's `addFileField` against ij1 1.54p's own, cell for cell.

The reference is `docs/wayfinder/file-field-reference.tsv` (94 scalar rows) and
`-widgets.tsv` (67 components), measured by `tools/file_field_reference.js`, which
constructs and packs real `ij.gui.GenericDialog`s under the bundled JRE's `jjs` with the
ij jar on the classpath — **no Fiji running, no window shown, `IJ_Prefs.txt` never
opened**. Findings in `docs/wayfinder/file-field.md` (#103).

Three tiers, failing differently on purpose, the arrangement `test_image_math.py` and
`test_new_image.py` share:

- **Against the committed reference** — every component of every case and every scalar
  row, plus a test of the reference's own *shape*, because a reference that has quietly
  lost a group still reports that every cell agrees.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference
  in front of it: that the two doors share one column clamp and differ only in
  `IJ.addSeparator`, that a null default is `""` in the field and `None` in the store,
  that the panel takes the *field's* constraints, that two labels are saved and only one
  is ever read, and what the thirteen-parameter dialog does to
  `plugin-dialog.md`'s 782 px.
- **The named absences** — that `addFileField` has left the absence list and that the
  three that remain are still there, so building a method and forgetting to withdraw its
  absence turns the suite red.

**No Qt here.** The measurer is the reference's own `advance` group, so nothing in this
file can pass by Qt agreeing with itself — the same rule `tests/test_generic_dialog.py`
keeps. The Browse *button*, whose click needs a widget, is
`tests/test_generic_dialog_qt.py`'s.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import file_field_survey as ffs                                      # noqa: E402

from pyfiji.ij1 import generic_dialog as gd                          # noqa: E402
from pyfiji.ij1 import macro                                         # noqa: E402

from tests.test_generic_dialog import GDI_ADVANCE_12                 # noqa: E402

REF = ffs.rows(ffs.REFERENCE)
WIDGETS = ffs.widgets_by_case()
MEASURE = ffs.measurer(REF)
GROUPS = sorted({r["group"] for r in REF})


@pytest.fixture(autouse=True)
def _no_macro_leaks():
    """The `macro` group sets thread options; a leak would send the *next* test's
    `get_next_string` down the parser for nothing."""
    macro.reset()
    yield
    macro.reset()


# ---------------------------------------------------------------------------
# 1. against the committed reference
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("case", sorted(WIDGETS))
def test_every_component_of_every_case_agrees_with_ij1(case):
    """Box **and** constraints, for all 67 components of the six dialogs.

    One test per case rather than one per component, because the *set* is part of the
    claim: a component PyFiji adds or drops would pass every surviving comparison and
    never be noticed, and `widget_pairs` reports the count as its own mismatch.
    """
    for who, mine, theirs in ffs.widget_pairs(case, WIDGETS[case], MEASURE):
        assert mine == theirs, who


@pytest.mark.parametrize("group", GROUPS)
def test_every_scalar_row_agrees_with_ij1(group):
    """The `clamp`, `explicit`, `macro`, `frame` and `listener` groups.

    `advance` is skipped by `scalar_pair` because it is the measurer's *input*, and the
    one `macro` row that is skipped is a declared divergence — both are asserted below
    rather than left as silent gaps.
    """
    compared = 0
    for row in [r for r in REF if r["group"] == group]:
        pair = ffs.scalar_pair(row, MEASURE)
        if pair is None:
            continue
        mine, theirs = pair
        assert mine == theirs, f"{group} {row['case']} {row['door']}"
        compared += 1
    if group != "advance":
        assert compared, f"nothing compared in group {group!r}"


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has lost a group still reports that every cell agrees.

    So the counts are pinned. 94 scalar rows and 67 components as of #103; the `clamp`
    group is 19 paths through both doors, which is what makes "the columns agree and the
    text does not" a sweep rather than an anecdote.
    """
    assert len(REF) == 94
    assert sum(len(v) for v in WIDGETS.values()) == 67
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {"advance": 26, "clamp": 38, "explicit": 14, "frame": 6,
                      "listener": 2, "macro": 8}
    assert counts["clamp"] == 19 * 2 and counts["explicit"] == 7 * 2
    assert sorted(WIDGETS) == ["dir25", "file25", "mixed", "pair", "spotfinder", "wide"]
    # Both doors on every comparable group, so no rule below rests on one of them.
    for group in ("clamp", "explicit", "listener"):
        assert {r["door"] for r in REF if r["group"] == group} == {"file", "dir"}
    # And the `frame` rows carry Windows' decoration insets, unchanged from #37's.
    for row in [r for r in REF if r["group"] == "frame"]:
        assert (int(row["in_top"]), int(row["in_left"]), int(row["in_bottom"]),
                int(row["in_right"])) == gd.GenericDialog.window_insets()


def test_the_measured_advances_agree_with_the_gdi_table_measured_another_way():
    """The one thing that keeps this file's measurer from being self-referential.

    Every width here is `advance + a pad`, and the advances come out of the same JVM that
    laid the dialogs out — so an advance that is wrong cancels and the comparison says
    nothing. `tests/test_generic_dialog.py`'s table was measured with
    `GetTextExtentPoint32W` instead, against no dialog at all, and the eight strings the
    two share agree exactly. That is the join, and it is asserted rather than asserted
    about in a comment.
    """
    shared = {s: int(r["columns"]) for r in REF if r["group"] == "advance"
              for s in [ffs.unshow(r["arg"])] if s in GDI_ADVANCE_12}
    assert len(shared) >= 8
    for text, advance in shared.items():
        assert advance == GDI_ADVANCE_12[text], text


# ---------------------------------------------------------------------------
# 2. against nothing at all
# ---------------------------------------------------------------------------
def test_the_two_doors_share_one_column_clamp_and_differ_only_in_the_separator():
    """The pair check, as the relation over all nineteen paths rather than on one.

    `addFileField(label, path)` and `addDirectoryField(label, path)` are
    character-identical but for `IJ.addSeparator` (`:335`), so:

      * `columns` is equal on **every** path — which is why `_browse_columns` is one
        helper and not two transcriptions of a measured `[25, 60]`; and
      * `text` differs on exactly the paths `addSeparator` touches, and the four it does
        not are `null`, `""` and the two already ending in a separator, which is that
        method's own guard (`IJ.java:1916-1918`) rather than a coincidence.
    """
    by_path = {}
    for row in [r for r in REF if r["group"] == "clamp"]:
        by_path.setdefault(row["arg"], {})[row["door"]] = row
    assert len(by_path) == 19
    same_text = set()
    for arg, doors in by_path.items():
        assert doors["file"]["columns"] == doors["dir"]["columns"], arg
        if doors["file"]["text"] == doors["dir"]["text"]:
            same_text.add(arg)
        else:
            assert doors["dir"]["text"].endswith(("/", "\\")), arg
    assert same_text == {"<null>", "<empty>", "C:\\a\\b\\", "C:/a/b/"}


def test_the_clamp_reaches_both_ends_and_the_explicit_overload_ignores_it():
    """`[25, 60]` on the one-argument overload, and **no clamp at all** on the other.

    `addFileField(label, path, 100)` really does make a hundred-column field
    (`:367-368` goes straight to `addStringField`), so the clamp belongs to the overload
    that derives a width and not to the method. Both ends are in the sweep — 24 and 25
    both give 25, 60 and 61 both give 60 — because a clamp measured only in the middle is
    a clamp nobody checked.
    """
    d = gd.GenericDialog("clamp", MEASURE)
    assert d.add_file_field("File:", "y" * 10).columns == 25        # lower clamp
    assert d.add_file_field("File:", "y" * 40).columns == 40        # neither
    assert d.add_file_field("File:", "y" * 999).columns == 60       # upper clamp
    assert d.add_file_field("File:", None).columns == 25            # the null arm
    assert d.add_file_field("File:", "y" * 999, 100).columns == 100  # no clamp here
    assert gd.GenericDialog._browse_columns("y" * 24) == 25
    assert gd.GenericDialog._browse_columns("y" * 61) == 60


def test_a_file_field_carries_no_separator_where_its_pair_does():
    """The single line of difference, at the seam a caller sees.

    Both doors, one path, one assertion each — the sweep above proves the general rule
    and this is the worked example a reader can hold: a file field shows the path it was
    given, a directory field shows it with a separator appended.
    """
    d = gd.GenericDialog("pair", MEASURE)
    assert d.add_file_field("File:", "C:\\a\\b").text == "C:\\a\\b"
    assert d.add_directory_field("Dir:", "C:\\a\\b").text == "C:\\a\\b\\"


def test_a_null_default_is_empty_in_the_field_and_still_null_in_the_store():
    """Two slots, two values, because ij1 has two — and this is the arm a port reaches.

    A SciJava `File` parameter has no default, so `add_file_field(label, None)` is what
    smFRETanalyzer's four parameters port to. ij1 hands the null to
    `new TextField(null, columns)`, whose `java.awt.TextComponent` constructor stores
    `""`, while `defaultStrings.addElement(defaultText)` (`:305`) keeps the null. So
    `get_next_string` comes back `""` — reference rows `m5`/`m6` — and
    `set_default_string`'s slot still holds `None`.

    Worth its own test because the cell is *both* of ij1's two things in PyFiji, and the
    first draft of `add_file_field` returned `None` from `get_next_string`: a value that
    would have reached `QLineEdit(None, parent)` and thrown inside Qt, on the one input
    a ported plugin passes every time.
    """
    # **Options before the constructor**, because `macro` is fixed at `:120-121` and not
    # at show time — the transcription fact `GenericDialog.__init__` documents, and the
    # first draft of this test set them afterwards and went looking for an OK button.
    macro.set_options("other=1")
    d = gd.GenericDialog("null", MEASURE)
    tf = d.add_file_field("Path:", None)
    assert tf.text == ""
    assert d.default_strings == [None]
    d.show_dialog()
    assert d.get_next_string() == ""


def test_the_panel_takes_the_fields_constraints_and_holds_it_as_its_first_child():
    """The reparent (`:371-382`) — a list edit here, a real move in AWT.

    Four claims, and the geometry alone would catch none of them: the dialog's child list
    ends `Label, Panel` with the field *gone* from the top level; the panel's constraints
    are the field's own rather than freshly built ones; the field is the panel's first
    child and the button its second, which is the order `_sibling_field` and ij1's
    listener both rely on; and the `Button` is a `TrimmedButton` whose trim is zero on
    the pinned branch, so it is an ordinary `Button` for sizing.
    """
    d = gd.GenericDialog("reparent", MEASURE)
    tf = d.add_file_field("File:", "y" * 70)
    assert [c.kind for c in d.cells] == ["Label", "Panel"]
    panel = d.cells[-1]
    assert tf not in d.cells
    assert (panel.gridx, panel.gridy, panel.gridwidth, panel.anchor, panel.insets) == (
        tf.gridx, tf.gridy, tf.gridwidth, tf.anchor, tf.insets)
    assert [c.kind for c in panel.children] == ["TextField", "Button"]
    assert panel.children[0] is tf
    assert panel.children[1].text == gd.BROWSE_LABEL == "Browse"
    assert panel.children[1].browse == ("File:", "file")
    # The field is still the one `string_field` will be read from, panel or no panel.
    assert d.string_field == [tf]


def test_two_labels_are_saved_and_only_the_fields_is_ever_read():
    """`saveLabel(tf, label)` then `saveLabel(panel, label)` — so the uniquifier fires.

    ij1's own table comes back `path,path_0` (the `macro` rows), and the `_0` is the
    **panel's**: `addStringField` saved the field's first. `get_next_string` looks the
    field up, so `path=` in an options string reaches the field and the panel's entry is
    inert — which is worth pinning, because a transcription that saved the panel's label
    first would put `path_0` on the field and make every macro silently take the default.
    """
    macro.set_options("path=C:/from/macro.tif")     # before the constructor — `:120`
    d = gd.GenericDialog("labels", MEASURE)
    tf = d.add_file_field("Path:", "C:/default.tif")
    panel = d.cells[-1]
    assert sorted(d.labels.values()) == ["path", "path_0"]
    assert d.labels[id(tf)] == "path"
    assert d.labels[id(panel)] == "path_0"
    d.show_dialog()
    assert d.get_next_string() == "C:/from/macro.tif"


def test_the_macro_key_is_the_lower_cased_one_and_a_capital_misses_it():
    """`Path=` does not answer a lookup of `path` — measured, reference row `m3`.

    `_save_label` runs the label through `macro.trim_key`, which lower-cases, and
    `macro.get_value` searches for that key verbatim. So an options string written with
    the label's own capitalisation silently takes the **default**, which is the hazard
    `docs/wayfinder/generic-dialog.md` already records for `getValue` and which a file
    field inherits whole. Asserted here because ij1's `Recorder` writes lower-cased keys
    and PyFiji's option strings are hand-written, so PyFiji is where it will bite.
    """
    macro.set_options("Path=C:/capitalised.tif")    # before the constructor — `:120`
    d = gd.GenericDialog("case", MEASURE)
    d.add_file_field("Path:", "C:/default.tif")
    d.show_dialog()
    assert d.get_next_string() == "C:/default.tif"


def test_the_browse_title_strips_one_colon_and_falls_back_by_mode():
    """`browse_title` (`:2032-2037`) — in `ij1/` since #103, so this needs no toolkit.

    The middle branch is an `else if`, so an empty label takes the fallback and the colon
    strip never sees it. Unreachable from either caller, and asserted anyway: the two arms
    are one `else` apart in ij1, and a version that stripped first would give `"Select "`
    for a label of `":"` where ij1 gives `"Select "` — the same answer by accident — while
    an empty label would differ.
    """
    assert gd.browse_title("Dir:", "dir") == "Select Dir"
    assert gd.browse_title("Mapping JSON file:", "file") == "Select Mapping JSON file"
    assert gd.browse_title("No colon", "file") == "Select No colon"
    assert gd.browse_title("", "dir") == "Select a Folder"
    assert gd.browse_title("", "file") == "Select a File"
    assert gd.browse_title(None, "dir") == "Select a Folder"
    assert gd.browse_title(None, "file") == "Select a File"
    # **One** colon comes off, and only from the end — `title[:-1]` and not `rstrip(":")`.
    # `"A:B:"` cannot tell those apart and `"A::"` can, which is the whole distance
    # between an assertion and a mutant that survived it.
    assert gd.browse_title("A:B:", "file") == "Select A:B"
    assert gd.browse_title("A::", "file") == "Select A:"


def test_a_file_row_does_not_disturb_the_insets_rules_around_it():
    """Every `add*` keys its first-of-kind insets off its **own** vector, and a file field
    is a *string* field for that purpose.

    So in the `mixed` case the file row takes the string rule's `(5,0,5,0)` and the plain
    `addStringField` two rows later takes the `(0,0,5,0)` continuation — the file field
    primed it. Meanwhile the second numeric field still gets the numeric continuation and
    the choice and checkbox still get their own firsts. That is four rules crossing one
    row, and the reference agrees on all of them; this states the rule the cells imply.
    """
    d = ffs.build("mixed", MEASURE)
    kinds = [(c.kind, c.insets) for c in d.cells]
    assert kinds[0] == ("Label", (5, 0, 3, 0))          # first numeric
    assert kinds[2] == ("Label", (5, 0, 5, 0))          # first string — the file row
    assert kinds[4] == ("Label", (0, 0, 5, 0))          # the plain string field after it
    assert kinds[6] == ("Label", (5, 0, 5, 0))          # first choice
    assert kinds[8] == ("Checkbox", (15, 20, 0, 0))     # first checkbox
    assert kinds[9] == ("Label", (0, 0, 3, 0))          # second numeric
    assert kinds[11] == ("Label", (0, 0, 5, 0))         # directory field, third string


def test_the_thirteen_parameter_dialog_loses_369_px_and_not_one_of_height():
    """What `add_file_field` does to `docs/wayfinder/plugin-dialog.md`'s prototype.

    That prototype had no `add_file_field`, so it fell back to
    `add_string_field(label, "", 40)` for smFRET Spot Finder's two `File` parameters and
    measured **782x449**. With the real method both fields narrow to 25 columns and gain a
    Browse button, and the frame becomes **413x449**: 369 px narrower and **exactly as
    tall**, because a file row is a string row's height and the two rows were already
    string rows. The client half of that (`377x352` button-less) is AWT's own — it is a
    `frame` row — and the button panel that turns it into 449 is #36's, measured as shown
    on another dialog.
    """
    d = ffs.build("spotfinder", MEASURE)
    assert d.client_size == (377, 352)
    assert d.frame_size() == (413, 411)
    # The button row, whose 111 px panel is narrower than the columns and so moves the
    # height only. `GDI_ADVANCE_12` is where `"  OK  "` and `"Cancel"` are measured.
    def with_buttons(text, font=None):
        return GDI_ADVANCE_12[text] if text in GDI_ADVANCE_12 else MEASURE(text, font)
    d2 = gd.GenericDialog("spotfinder", with_buttons)
    ffs.spotfinder(d2)
    d2._add_buttons()
    d2.layout()
    assert d2.frame_size() == (413, 449)
    assert d2.cells[-1].w == 111
    assert 449 - 411 == d2.cells[-1].h + d2.cells[-1].insets[0] == 38
    # Two file fields and eleven numeric ones, and the file rows are what set column 1.
    assert len(d.string_field) == 2 and len(d.number_field) == 11
    assert all(c.columns == 25 for c in d.string_field)


# ---------------------------------------------------------------------------
# 3. the named absences
# ---------------------------------------------------------------------------
def test_add_file_field_has_left_the_absence_list_and_the_others_have_not():
    """The ratchet that catches a method built and an absence left standing.

    `ij1/generic_dialog.py`'s docstring names every unbuilt `add*` by its ij1 spelling,
    and #103 removes exactly one of them. A test on prose is worth having here for the
    same reason `MECHANISM_GAPS` is asserted by count: the list is the only place a
    reader learns what is missing, and a stale entry is a fidelity lie in the one
    direction nothing else checks.
    """
    # The list, not the whole docstring: `addFileField` is *named* elsewhere in the module
    # docstring now, in the paragraph that says it added no peer kind. Scoping the
    # assertion to the paragraph after `NOT TRANSCRIBED` is what makes it about the
    # absence rather than about the word.
    absences = gd.__doc__.split("NOT TRANSCRIBED", 1)[1]
    assert "addFileField" not in absences
    for still_missing in ("addButton", "addImageChoice", "addDialogListener",
                          "addToSameRow", "MultiLineLabel", "setEchoChar"):
        assert still_missing in absences, still_missing
    assert hasattr(gd.GenericDialog, "add_file_field")


def test_the_headless_return_and_the_recorder_gate_are_the_two_lines_not_reproduced():
    """Both are named absences in `_reparent_into_browse_panel`, and both are visible in what it does.

    `GraphicsEnvironment.isHeadless()` returns *before* the button (`:369-370`), so a
    headless ij1 gives a bare string field with no panel at all — PyFiji has no headless
    mode (ADR 0002) and always builds the panel, which this asserts as the divergence it
    is rather than leaving it to a docstring. And `saveLabel` is gated on
    `IJ.recording() || macro` (`:383`) where PyFiji fills the table unconditionally, which
    is the one reference row `--compare` records and does not compare.
    """
    d = gd.GenericDialog("headless", MEASURE)
    d.add_file_field("File:", "C:/a/b.tif")
    assert d.cells[-1].kind == "Panel"          # never the headless shape
    # No macro, no Recorder — ij1's label table would be null here and PyFiji's is not.
    assert macro.get_options() is None
    assert sorted(d.labels.values()) == ["file", "file_0"]
    assert ffs.DECLARED_DIVERGENCE == ("macro", "nomacro")
