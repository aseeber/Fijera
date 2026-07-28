"""`GenericDialog`, against Fiji's own ZProjection dialog and the AWT peers.

Two references, and they are independent of each other:

  * `docs/wayfinder/stackwin-widgets.tsv` — the real dialog **as shown** (#36), every
    component with its bounds. What the layout is judged against.
  * `docs/wayfinder/awt-peer-metrics.tsv` — the peers swept alone under the bundled
    JRE (#37, `tools/awt_dialog_peers.js`). What the *rules* are judged against.

The measurer here is a table of **GDI** advances, not `QFontMetrics`, so nothing in
this file can pass by Qt agreeing with itself; `test_qt_measures_what_gdi_measures`
is the one place the two are tied together, and it is the only test that needs Qt.

`CONTEXT.md`'s thirtieth-odd habit applies throughout: drive from the *input* side —
the three `add*` calls `ZProjector` makes — never by feeding the reference's own
numbers back in.
"""
from __future__ import annotations

import csv
import math
import pathlib
import threading

import pytest

from pyfiji.ij1 import generic_dialog as gd
from pyfiji.ij1 import macro

WAYFINDER = pathlib.Path(__file__).resolve().parents[1] / "docs" / "wayfinder"

#: GDI's advances for Arial 12 px, the face `Dialog 12` resolves to
#: (`docs/wayfinder/font-faces.md:143`). Measured with `GetTextExtentPoint32W`, which
#: is what the AWT peers size themselves from.
GDI_ADVANCE_12 = {
    "Start slice:": 57, "Stop slice:": 57, "Projection type": 80,
    "  OK  ": 29, "Cancel": 39, "OK": 17, "Help": 26, "No": 16,
    "Browse...": 51, "W": 11, "0": 7, "": 0,
    "A": 7, "AA": 14, "AAAA": 28, "iiii": 12, "WWWW": 44,
    "Average Intensity": 92, "Max Intensity": 69, "Min Intensity": 67,
    "Sum Slices": 63, "Standard Deviation": 104, "Median": 40,
    "All time frames": 82, "Use virtual stack": 90,
    "Sort names numerically": 130,
    "Number of images:": 106, "Starting image:": 83, "Increment:": 58,
    "File name contains:": 108, "Enter pattern:": 73, "Scale images:": 79,
    "modification date": 94,
}

METHODS = ["Average Intensity", "Max Intensity", "Min Intensity",
           "Sum Slices", "Standard Deviation", "Median"]


def measure(text):
    """The seam, backed by the measured table. Raises on anything unmeasured, so a
    test cannot quietly lay out a string nobody measured."""
    if text not in GDI_ADVANCE_12:
        raise KeyError(f"no measured GDI advance for {text!r}")
    return GDI_ADVANCE_12[text]


@pytest.fixture(autouse=True)
def _no_leaked_options():
    """`macro`'s table is module state keyed by thread; a test that sets options and
    dies would send the next test's dialog down the non-showing branch.

    **And `generic_dialog.measurer` is cleared, which is a cross-*file* leak** (#39):
    `ui/generic_dialog.install` sets it, so any test anywhere that builds a
    `MainWindow` leaves this toolkit-free file with a Qt measurer installed — and
    `test_layout_without_a_measurer_says_so` then measured happily instead of raising.
    It failed only in a full-suite run and passed on its own, which is the shape of
    leak worth naming rather than patching in one test.
    """
    saved = gd.measurer
    gd.measurer = None
    macro.reset()
    yield
    gd.measurer = saved
    macro.reset()


def zprojection(start=1, stop=17, method=1, buttons=True):
    """What `ZProjector.buildControlDialog` builds, `ZProjector.java:293-301`.

    `method=1` is the team's own `.zproject.method`, so the dialog opens on **Max
    Intensity** where a PyFiji reading no preferences would offer Average.
    """
    d = gd.GenericDialog("ZProjection", measure)
    d.add_numeric_field("Start slice:", start, 0)
    d.add_numeric_field("Stop slice:", stop, 0)
    d.add_choice("Projection type", METHODS, METHODS[method])
    if buttons:
        d._add_buttons()
        d.layout()
    return d


# ---------------------------------------------------------------- the reference

def _widget_rows(dialog):
    path = WAYFINDER / "stackwin-widgets.tsv"
    with path.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f, delimiter="\t")
                if r["dialog"] == dialog]


def _peer_rows():
    path = WAYFINDER / "awt-peer-metrics.tsv"
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def test_the_reference_files_are_there_and_have_the_rows_we_think():
    """A reference nobody diffs against is not evidence, and a reference that has
    silently lost its rows is worse — every assertion below would vacuously pass."""
    assert len(_widget_rows("zprojection")) == 9
    peers = _peer_rows()
    assert len([r for r in peers if r["kind"] == "Label"]) == 15
    assert len([r for r in peers if r["kind"] == "TextField"]) == 15
    assert len([r for r in peers if r["kind"] == "Choice"]) >= 8
    assert any(r["kind"] == "Dialog" for r in peers)


# --------------------------------------------------------------- the peer model

@pytest.mark.parametrize("kind,pad", [("Label", gd.PEER_TEXT_PAD),
                                      ("Button", gd.PEER_TEXT_PAD),
                                      ("Checkbox", gd.PEER_CHECKBOX_PAD)])
def test_the_text_peers_are_the_advance_plus_their_pad(kind, pad):
    """Every measured `Label`, `Button` and `Checkbox`, against its own rule.

    Two peer classes sharing 14 is worth more than one measured twice — which is
    `CONTEXT.md`'s twenty-sixth caution, where two specimens turned out to be one
    kind of thing.
    """
    sizer = {"Label": gd.label_size, "Button": gd.button_size,
             "Checkbox": gd.checkbox_size}[kind]
    seen = 0
    for row in _peer_rows():
        if row["kind"] != kind:
            continue
        text = row["detail"].strip('"')
        if text not in GDI_ADVANCE_12:
            continue
        w, h = sizer(text, measure)
        assert w == int(row["prefW"]), f"{kind} {text!r}"
        assert h == int(row["prefH"]), f"{kind} {text!r}"
        assert w == measure(text) + pad
        seen += 1
    assert seen >= 4, f"only {seen} {kind} rows had a measured advance"


def test_a_text_field_is_columns_wide_and_the_text_does_not_enter_it():
    """The sweep's whole purpose. `columns=4` is 52 px whether the field holds `"1"`
    or twelve `8`s — measured both ways — and the width is linear in `columns`, which
    is what separates `charWidth('0')*columns` from a coincidence at one width."""
    for row in _peer_rows():
        if row["kind"] != "TextField":
            continue
        detail = row["detail"]
        columns = int(detail.split("columns=")[1].split()[0])
        w, h = gd.text_field_size(columns, measure)
        assert (w, h) == (int(row["prefW"]), int(row["prefH"])), detail
    assert gd.text_field_size(4, measure)[0] == 52
    assert gd.text_field_size(1, measure)[0] == 31
    assert gd.text_field_size(12, measure)[0] == 108


def test_the_text_field_rule_really_is_charwidth_and_not_the_number_seven():
    """The sweep's whole point, and the mutation that proved the 12 px tests cannot
    see it: at `Dialog 12` `charWidth('0')` **is** 7, so `7 * columns` passes
    everything above.

    Driven at the other swept sizes, where `charWidth('0')` is 6, 8 and 9, a literal
    7 is wrong at four of the seven. The measurer here returns the sweep's own
    `charWidth('0')` for that size, which is the one input the rule takes.
    """
    by_size = {}
    for row in _peer_rows():
        if row["kind"] != "sweep:TextField":
            continue
        px = int(row["detail"].split("px=")[1].split()[0])
        columns = int(row["detail"].split("columns=")[1])
        by_size.setdefault(px, []).append((columns, int(row["prefW"]),
                                           int(row["textAdvance"])))
    assert len(by_size) == 7, "the size sweep has lost rows"
    char_widths = set()
    for px, rows in sorted(by_size.items()):
        for columns, want_w, char0 in rows:
            char_widths.add(char0)
            got, _ = gd.text_field_size(columns, lambda _t, c=char0: c)
            assert got == want_w, f"{px}px columns={columns}"
    # the discrimination itself: a literal 7 could not have fitted these
    assert char_widths == {6, 7, 8, 9}


def test_a_choice_takes_its_width_from_the_longest_item_only():
    """`n=1 longest="Standard Deviation"` and `n=6 longest="Standard Deviation"` are
    both 132: the item *count* does not enter it. An empty Choice is the pad alone."""
    for row in _peer_rows():
        if row["kind"] != "Choice" or "longest=" not in row["detail"]:
            continue
        longest = row["detail"].split("longest=")[1].strip('"')
        if longest not in GDI_ADVANCE_12:
            continue
        assert gd.choice_size([longest], measure)[0] == int(row["prefW"])
    assert gd.choice_size(METHODS, measure)[0] == 132
    assert gd.choice_size(["Standard Deviation"], measure)[0] == 132
    assert gd.choice_size([], measure) == (gd.PEER_CHOICE_PAD,
                                           gd.PEER_CHOICE_HEIGHT)


def test_the_choice_keeps_both_of_its_heights_apart():
    """21 lays it out, 22 covers the screen, and the two must not be conflated.

    The peer reports 21 and occupies 22 with **no layout manager in the picture**
    (`awt-peer-metrics.tsv`'s three `in Dialog` rows), so the peer adds the pixel.
    The measured `y=104` is what proves 21 is the one the layout used: in a 23 px
    row, `103 + (23-21)//2` is 104 and `103 + (23-22)//2` is 103.
    """
    assert gd.PEER_CHOICE_HEIGHT == 21
    assert gd.PEER_CHOICE_SCREEN_HEIGHT == 22
    rows = _peer_rows()
    pref = [r for r in rows if r["detail"] == "in Dialog, after pack (preferred)"]
    bounds = [r for r in rows if r["detail"] == "in Dialog, after pack (bounds)"]
    assert int(pref[0]["prefH"]) == gd.PEER_CHOICE_HEIGHT
    assert int(bounds[0]["prefH"]) == gd.PEER_CHOICE_SCREEN_HEIGHT
    choice = zprojection().cells[5]
    assert choice.kind == "Choice"
    assert (choice.h, choice.screen_h) == (21, 22)


def test_the_button_panel_gets_its_gap_at_both_ends():
    """111, not 101. `FlowLayout.preferredLayoutSize` counts `hgap * (n + 1)`, so a
    reading of "the gap between items" is two gaps short — and then OK and Cancel
    land at x=5 and x=53, which is what the measurement says."""
    assert gd.button_panel_size([gd.OK_LABEL, gd.CANCEL_LABEL], measure) == (111, 23)
    assert gd.button_panel_size([gd.OK_LABEL], measure) == (53, 23)
    assert gd.flow_layout_x(111, [gd.OK_LABEL, gd.CANCEL_LABEL], measure) == [5, 53]


def test_ok_keeps_its_four_spaces():
    """A one-character edit that would move the whole button row: `"  OK  "` is 43 px
    against `Cancel`'s 53, and a stripped `"OK"` is 31."""
    assert gd.OK_LABEL == "  OK  "
    assert gd.button_size(gd.OK_LABEL, measure)[0] == 43
    assert gd.button_size("OK", measure)[0] == 31


def test_the_window_insets_are_windows_grown_by_ten_a_side():
    """`getInsets()` is `super.getInsets()` plus 10 (`GenericDialog.java:1820-1823`),
    and `super`'s is the bare `java.awt.Dialog`'s — measured 31,8,8,8 — which gives
    the measured 41,18,18,18. The one piece of the frame ij1 owns."""
    bare = [r for r in _peer_rows() if r["kind"] == "Dialog"][0]
    assert gd.DIALOG_INSETS == (int(bare["prefW"]), int(bare["prefH"]),
                                int(bare["minW"]), int(bare["minH"]))
    assert gd.GenericDialog.window_insets() == (41, 18, 18, 18)


# ------------------------------------------------------------------ the layout

def test_every_component_lands_where_fiji_put_it():
    """The ticket's target: nine components, exact.

    Driven from `ZProjector`'s three `add*` calls, measured with GDI's advances,
    compared against the dialog Fiji actually showed. The TSV's depth-0 rows are
    frame-relative and carry the window insets; its depth-1 rows are relative to
    their own `Panel` and must not — getting that backwards is how this test first
    reported two false mismatches.
    """
    d = zprojection()
    top, left, _, _ = d.window_insets()
    flat = []
    for cell in d.cells:
        flat.append((cell, False))
        flat.extend((child, True) for child in cell.children)
    rows = _widget_rows("zprojection")
    assert len(flat) == len(rows)
    for (cell, nested), want in zip(flat, rows):
        x, y = (cell.x, cell.y) if nested else (cell.x + left, cell.y + top)
        assert (x, y, cell.w, cell.screen_h) == (
            int(want["x"]), int(want["y"]), int(want["w"]), int(want["h"])
        ), f"{cell.kind} {want['text'][:30]!r}"


def test_the_client_size_is_the_comparable_number_and_it_matches():
    """226x128 inside, 262x187 outside. The *client* is the comparable one because
    the frame carries Windows' decoration, which a themed desktop would move."""
    d = zprojection()
    assert d.client_size == (226, 128)
    assert d.frame_size() == (262, 187)


def test_the_columns_are_the_widest_label_and_the_widest_field():
    """94 + 132 = 226, and that is the whole width rule. Both are `max` over the
    column, so the *longest* label sets where every field starts."""
    d = zprojection()
    labels = [c for c in d.cells if c.kind == "Label"]
    fields = [c for c in d.cells if c.kind in ("TextField", "Choice")]
    assert max(c.w for c in labels) == 94
    assert max(c.w for c in fields) == 132
    assert d.client_size[0] == 94 + 132
    # every field starts at the same x, which is the column boundary
    assert {c.x for c in fields} == {94}
    # every label's right edge is that boundary: anchor=EAST
    assert {c.x + c.w for c in labels} == {94}


def test_a_column_takes_its_widest_cell_and_not_its_last():
    """The ZProjection dialog **cannot tell these apart**, which a mutation found.

    Its widest label (`Projection type`, 94) is the *last* of the three and its widest
    field (the `Choice`, 132) is last too, so `col_w[col] = w` — last wins — gives the
    same 94 and 132 as `max`. `CONTEXT.md`'s sixteenth and twenty-ninth cautions are
    both this shape: work out what the fixture can discriminate, and where it cannot,
    build the specimen that can.

    Here that is a dialog whose longest label comes **first**. Under "last wins" its
    column would collapse to the width of the short one and every field would move
    left.
    """
    d = gd.GenericDialog("t", measure)
    d.add_numeric_field("File name contains:", 1, 0)     # 108 + 14 = 122, the widest
    d.add_numeric_field("Increment:", 2, 0)              # 58 + 14 = 72
    d.layout()
    labels = [c for c in d.cells if c.kind == "Label"]
    assert [c.w for c in labels] == [122, 72]
    assert d.client_size[0] == 122 + 52                  # the widest, not the last
    assert {c.x for c in d.cells if c.kind == "TextField"} == {122}


def test_a_remainder_span_reaches_the_end_of_the_grid():
    """`REMAINDER` is 0, so an unresolved `gridwidth` spans *zero* columns.

    Nothing in the ZProjection dialog exercises this — its button panel is an explicit
    `2` — which is why a mutation dropping the resolution survived. It is not idle
    generality: the Import-Image-Sequence dialog has `gridwidth=0` on four rows, so
    [#40](https://github.com/aseeber/PyFiji/issues/40) is built on this line.

    **The position matters, and the first version of this test picked the wrong one.**
    A REMAINDER cell anchored WEST at column *0* lands at the same x whether the span
    resolves to 2 or to 0, so it discriminates nothing. Put it where the measured
    dialog puts it — `gridx=RELATIVE`, so column 1 — and the span decides whether the
    cell counts as single-column and therefore whether it **widens its own column**.
    That is the difference between a 122 px dialog and a 72 px one.
    """
    d = gd.GenericDialog("t", measure)
    d.add_numeric_field("Increment:", 1, 0)                  # 72 | 52, at gridy=0
    # Exactly the shape of importsequence's four REMAINDER rows: a Label at gridx=0
    # and the field at gridx=-1 with gridwidth=0. The Label is what makes RELATIVE
    # resolve to column 1 — without it the field is alone in its row and RELATIVE
    # means column 0, which is how the first version of this test measured nothing.
    d.cells.append(gd.Cell("Label", gridx=0, gridy=1, gridwidth=1, anchor=gd.EAST,
                           insets=(0, 0, 0, 0), text="AAAA"))
    d.cells.append(gd.Cell("Choice", gridx=gd.RELATIVE, gridy=1,
                           gridwidth=gd.REMAINDER, anchor=gd.WEST,
                           insets=(0, 0, 0, 0),
                           items=["modification date"]))     # 94 + 28 = 122
    d.layout()
    spanning = d.cells[-1]
    assert spanning.w == 122
    # REMAINDER at column 1 resolves to a span of 1, so it is a single-column cell and
    # column 1 grows to hold it. Unresolved (span 0) it would feed nothing and the
    # dialog would be 72 + 52 instead.
    assert d.client_size[0] == 72 + 122
    assert spanning.x == 72


def test_a_column_count_below_one_is_floored():
    """`:187-188`, reachable only when a caller asks for fewer than three columns —
    `columns -= 2` on Windows takes 2 to 0, and a zero-column `TextField` is 24 px of
    border with no room for a digit. `ZProjector` asks for 6, so nothing in the real
    dialog reaches it and a mutation dropping it survived."""
    d = gd.GenericDialog("t", measure)
    d.add_numeric_field("Increment:", 1, 0, 2)          # 2 - 2 = 0
    assert d.cells[1].columns == 1
    d.add_numeric_field("Scale images:", 1, 0, 1)       # 1 - 2 = -1
    assert d.cells[3].columns == 1


def test_the_two_slice_labels_are_equally_wide_by_coincidence_not_by_column():
    """Both 71, and it would be easy to read that as a column effect and make every
    label the width of the longest.

    They are equal because `"Start slice:"` and `"Stop slice:"` are **both 57 px in
    Arial** — a property of the font. `"Projection type"` is in the same column and
    is 94, which is what proves the column does not set the width.
    """
    d = zprojection()
    labels = [c for c in d.cells if c.kind == "Label"]
    assert [c.w for c in labels] == [71, 71, 94]
    assert measure("Start slice:") == measure("Stop slice:") == 57


def test_the_rows_stack_by_their_own_insets():
    """The vertical arithmetic, which is entirely insets: 5/3, 0/3, 5/5, 15/0 giving
    rows of 31, 26, 33, 38 — and 128."""
    d = zprojection()
    assert [c.insets for c in d.cells if c.kind == "Label"] == [
        (5, 0, 3, 0), (0, 0, 3, 0), (5, 0, 5, 0)]
    assert d.cells[-1].insets == (15, 0, 0, 0)
    assert d.client_size[1] == 31 + 26 + 33 + 38


def test_the_first_numeric_field_gets_a_different_top_inset_than_the_second():
    """`firstNumericField` is a flag, not a row index — so a dialog whose *second*
    field is numeric still gets `(0,0,3,0)` on it."""
    d = gd.GenericDialog("t", measure)
    d.add_numeric_field("Start slice:", 1, 0)
    assert d.cells[0].insets == (5, 0, 3, 0)
    d.add_numeric_field("Stop slice:", 17, 0)
    assert d.cells[2].insets == (0, 0, 3, 0)


def test_the_first_choice_gets_a_different_inset_than_a_later_one():
    """`addChoice` keys off whether any choice exists, not off a flag."""
    d = gd.GenericDialog("t", measure)
    d.add_choice("Projection type", METHODS, None)
    assert d.cells[0].insets == (5, 0, 5, 0)
    d.add_choice("Enter pattern:", ["Median"], None)
    assert d.cells[2].insets == (0, 0, 5, 0)


def test_the_button_panel_spans_two_columns_and_not_remainder():
    """The ticket said `gridwidth=REMAINDER` on the full-width rows. This dialog has
    none: `showDialog` writes `addToSameRowCalled ? REMAINDER : 2`
    (`GenericDialog.java:1551`) and nothing called `addToSameRow`.

    `REMAINDER` is 0 in `GridBagConstraints`, and the measured TSV has `gridwidth=0`
    on **four rows of the Import-Image-Sequence dialog and none of this one** — so
    the constant is real and lives in #40's dialog, not here.
    """
    d = zprojection()
    assert d.cells[-1].kind == "Panel"
    assert d.cells[-1].gridwidth == 2
    assert gd.REMAINDER == 0
    zproj = [r for r in _widget_rows("zprojection") if "gridwidth=0" in r["gbc"]]
    imports = [r for r in _widget_rows("importsequence") if "gridwidth=0" in r["gbc"]]
    assert zproj == []
    assert len(imports) == 4


def test_a_spanning_cell_too_wide_for_its_columns_refuses_by_name():
    """`GridBagLayout`'s column-growth pass is not transcribed, because nothing
    measured reaches it — the panel is 111 px inside a 226 px span. A guessed
    distribution rule dressed as a transcription is worse than a refusal."""
    d = gd.GenericDialog("t", measure)
    d.add_numeric_field("A", 1, 0)
    # a panel far wider than the 21 + 31 the two columns give
    d.cells.append(gd.Cell("Panel", 0, 1, 2, gd.EAST, (0, 0, 0, 0),
                           children=[gd.Cell("Button", 0, 0, 1, gd.WEST,
                                             (0, 0, 0, 0),
                                             text="Sort names numerically")]))
    with pytest.raises(Exception) as e:
        d.layout()
    assert "column-growth" in str(e.value)


def test_columns_minus_two_is_the_windows_branch_and_it_moves_the_dialog():
    """`columns -= 2` (`GenericDialog.java:186`). A 6-column request becomes 4, so
    the measured 52 px follows from 4; keeping 6 would give 66 and a 240 px dialog."""
    d = zprojection()
    fields = [c for c in d.cells if c.kind == "TextField"]
    assert [c.columns for c in fields] == [4, 4]
    assert gd.text_field_size(6, measure)[0] == 66      # what 6 would have given


def test_layout_without_a_measurer_says_so():
    """The seam is required, and the message names who supplies it."""
    d = gd.GenericDialog("t")
    d.add_numeric_field("A", 1, 0)
    with pytest.raises(ValueError) as e:
        d.layout()
    assert "measure" in str(e.value)


# ------------------------------------------------------------- the value queue

def test_the_numbers_come_back_in_the_order_they_were_added():
    d = zprojection(start=3, stop=12)
    assert d.get_next_number() == 3.0
    assert d.get_next_number() == 12.0


def test_a_second_read_needs_a_reset_because_the_counter_advances():
    """The queue is positional and the counter is the position. `showDialog` resets
    it before showing (`:1567`), which is where a preview's repeat read depends on.

    Reading past the end **raises**, where ij1's `numberField.elementAt(nfIndex)`
    throws `ArrayIndexOutOfBoundsException` (`:1192`). Not softened to a default: a
    command asking for a field it never added is a bug in the command, and
    `Executer.run`'s handler reports it the way ij1's `catch (Throwable)` reports the
    AWT exception.
    """
    d = zprojection(start=3, stop=12)
    assert (d.get_next_number(), d.get_next_number()) == (3.0, 12.0)
    with pytest.raises(IndexError):
        d.get_next_number()
    d.reset_counters()
    assert d.get_next_number() == 3.0


def test_interleaving_kinds_does_not_interleave_the_reads():
    """Five queues, five counters: a choice added between two numbers does not sit
    between them on the way back out."""
    d = gd.GenericDialog("t", measure)
    d.add_numeric_field("Start slice:", 1, 0)
    d.add_choice("Projection type", METHODS, METHODS[1])
    d.add_numeric_field("Stop slice:", 17, 0)
    assert d.get_next_number() == 1.0
    assert d.get_next_number() == 17.0
    assert d.get_next_choice_index() == 1


def test_the_choice_counter_advances_too_and_one_choice_cannot_show_it():
    """A mutation stopping `choice_index` advancing survived every test above, because
    the ZProjection dialog has **one** choice and a counter that never moves is
    indistinguishable from one that does.

    The same shape as the 17-slice stack that could not tell two rounding rules apart
    (`CONTEXT.md`'s sixteenth caution) and as `17//10 == 1` hiding a page-step bug in
    #38. Two choices cost one line and separate them.
    """
    d = gd.GenericDialog("t", measure)
    d.add_choice("Projection type", METHODS, "Median")
    d.add_choice("Enter pattern:", ["Sum Slices", "Median"], "Median")
    assert d.get_next_choice_index() == 5           # Median in METHODS
    assert d.get_next_choice_index() == 1           # Median in the second list
    d.reset_counters()
    assert d.get_next_choice() == "Median"
    assert d.get_next_choice() == "Median"          # the second Choice, not the first
    assert d.choice_index == 2


def test_show_dialog_resets_the_counters_before_showing():
    """`:1567`, and it is **inert in PyFiji today** — a distinction worth naming
    rather than leaving to look finished (`CONTEXT.md`'s fifteenth caution).

    ij1 needs it because a `PlugInFilter` preview reads every field while the dialog is
    still up, so the counters have already been walked by the time OK is pressed.
    PyFiji has no preview, so nothing in the application can reach a non-zero counter
    before `show_dialog`. This drives it directly instead: read two fields, then show,
    and the next read must start from the top again.

    Deliberately **not** through the macro branch, which was the first attempt: under
    macro options `show_dialog` returns before it resets anything, and
    `get_next_number` reads the options string whether or not the dialog was shown —
    so the reset is unreachable on that path and the test would have been asserting
    the parser instead.
    """
    saved = gd.show_listener
    gd.show_listener = lambda _d: None
    try:
        d = zprojection(buttons=False)
        assert (d.get_next_number(), d.get_next_number()) == (1.0, 17.0)
        assert d.nf_index == 2
        d.show_dialog()
        assert d.nf_index == 0
        assert d.get_next_number() == 1.0
    finally:
        gd.show_listener = saved


def test_an_unchanged_field_returns_the_stored_float_not_a_reparse():
    """`:1204-1206`. The default is kept as a `float` and handed back when the text
    is untouched, so a value `d2s` rounded for display does not come back rounded."""
    d = gd.GenericDialog("t", measure)
    d.add_numeric_field("Increment:", 2.5, 0)       # d2s(2.5, 0) is "2" (half-even)
    assert d.cells[1].text == "2"
    assert d.get_next_number() == 2.5               # not 2.0


def test_an_edited_field_is_parsed_and_a_bad_one_is_nan():
    d = zprojection()
    d.cells[1].text = "9"
    assert d.get_next_number() == 9.0
    d.reset_counters()
    d.cells[1].text = "not a number"
    assert math.isnan(d.get_next_number())
    assert d.invalid_number
    assert "invalid number" in d.error_message


def test_hexadecimal_is_a_branch():
    """`:1207-1208`, and it is reachable from any numeric field."""
    d = zprojection()
    d.cells[1].text = "0xff"
    assert d.get_next_number() == 255.0


def test_the_choice_opens_on_the_teams_own_preference():
    """`.zproject.method=1`, so **Max Intensity** — index 1 of 6. A PyFiji reading no
    preferences would show Average, which is what ADR 0011's read is worth here."""
    d = zprojection(method=1)
    assert d.cells[5].items == METHODS
    assert d.get_next_choice_index() == 1
    assert zprojection(method=1).get_next_choice() == "Max Intensity"


def test_an_unknown_default_item_selects_the_first():
    """`:761-764` — `Choice.select(String)` on an absent item is a no-op in AWT, so
    the selection stays at 0 rather than raising."""
    d = gd.GenericDialog("t", measure)
    d.add_choice("Projection type", METHODS, "Median-ish")
    assert d.get_next_choice_index() == 0


# ------------------------------------------------------------- the macro branch

def test_under_macro_options_the_dialog_shows_nothing():
    """`:1509-1512` — `dispose()`, and no buttons are ever added, so there is no
    button row in the cell list at all."""
    macro.set_options("start=3 stop=12")
    d = zprojection(buttons=False)
    assert d.macro
    d.show_dialog()
    assert [c.kind for c in d.cells] == [
        "Label", "TextField", "Label", "TextField", "Label", "Choice"]


def test_the_values_come_from_the_options_string_by_label_key():
    macro.set_options("start=3 stop=12 projection=[Sum Slices]")
    d = zprojection(buttons=False)
    d.show_dialog()
    assert d.get_next_number() == 3.0
    assert d.get_next_number() == 12.0
    assert d.get_next_choice_index() == 3


def test_a_key_the_options_omit_falls_back_to_the_field_default():
    macro.set_options("projection=Median")
    d = zprojection(buttons=False)
    d.show_dialog()
    assert (d.get_next_number(), d.get_next_number()) == (1.0, 17.0)
    assert d.get_next_choice_index() == 5


def test_macro_is_fixed_at_construction_not_at_show_time():
    """`:117-118` reads `Macro.getOptions()` in the constructor, so a macro starting
    between construction and `showDialog` does not silently suppress the dialog."""
    d = zprojection(buttons=False)
    assert not d.macro
    macro.set_options("start=3")
    assert not d.macro                       # unchanged
    assert d.macro_options is None


def test_the_options_belong_to_one_thread():
    """`Macro.table` is keyed by thread (`Macro.java:86-94`), for the reason
    `WindowManager`'s temp current image is (ADR 0009): a synchronous `executer.run`
    and a threaded `do_command` can be in flight together, and one slot would let one
    read the other's answer. `CONTEXT.md`'s eleventh caution is this exact shape."""
    macro.set_options("start=3")
    seen = {}

    def other():
        seen["options"] = macro.get_options()
        seen["macro"] = gd.GenericDialog("t", measure).macro

    t = threading.Thread(target=other)
    t.start()
    t.join()
    assert seen["options"] is None
    assert seen["macro"] is False
    assert macro.get_options() == "start=3 "          # this thread still has it


def test_an_empty_options_string_removes_the_entry_rather_than_storing_one():
    """`:97-104`. A stored `""` would read as "a macro with no arguments" and send
    every `get_next_*` down the parser for nothing."""
    macro.set_options("start=3")
    macro.set_options("")
    assert macro.get_options() is None
    macro.set_options("start=3")
    macro.set_options(None)
    assert macro.get_options() is None


def test_get_options_pads_with_a_trailing_space():
    """`:91`, and it is load-bearing: `get_value`'s bare-token branch needs a space
    after the value, so an unpadded string loses the **last** option in it."""
    macro.set_options("start=3 stop=12")
    assert macro.get_options() == "start=3 stop=12 "
    # the failure the padding prevents, shown directly
    assert macro.get_value("start=3 stop=12", "stop", "D") == "12"   # parser re-pads
    assert macro.get_value("start=3 stop=12 ", "stop", "D") == "12"


# ------------------------------------------------------------------ the parser

@pytest.mark.parametrize("options,key,want", [
    ("start=3 stop=12 ", "start", "3"),
    ("start=3 stop=12 ", "stop", "12"),
    ("type=[Sum Slices] x=1 ", "type", "Sum Slices"),
    ("t='a b c' x=1 ", "t", "a b c"),
    ("a=[x[y]z] q=2 ", "a", "x[y]z"),
    ("a=[unclosed q=2 ", "a", "DEFAULT"),
    ("t='unclosed q=2 ", "t", "DEFAULT"),
    ("other=1 ", "start", "DEFAULT"),
    ("first_slice=9 slice=4 ", "slice", "9"),
    ("slice=4 ", "slice", "4"),
    ("Start=7 ", "start", "DEFAULT"),
])
def test_get_value_parses_what_ij1_parses(options, key, want):
    """`Macro.java:115-156`. The `first_slice`/`slice` case is the one worth staring
    at: `_` is **not** a letter, so `first_slice=9` *does* match a lookup of `slice`
    at the position after the underscore. That is ij1's behaviour, not a bug here —
    and it is exactly why its javadoc insists the first word of every label be
    unique and tells authors to add underscores, which `saveLabel` then trims.

    And the last case is the asymmetry: `getValue` lower-cases the **key** it is
    looking for (via `trimKey`) and never touches the options string, so `Start=7`
    does not answer a lookup of `start`. That is not a defect — a real options string
    is written by `Recorder` from the same `trimKey`, so its keys are already trimmed
    and lower-cased. It matters here because PyFiji's option strings are hand-written
    by tests and by whatever eventually replaces the interpreter, and a capitalised
    key would silently read as absent.
    """
    assert macro.get_value(options, key, "DEFAULT") == want


def test_a_key_preceded_by_a_letter_does_not_match():
    """The `do/while` at `:120-124`. Without the loop, `stop` would match inside
    `nonstop=` and read the wrong field."""
    assert macro.get_value("nonstop=1 stop=7 ", "stop", "D") == "7"
    assert macro.get_value("nonstop=1 ", "stop", "D") == "D"


@pytest.mark.parametrize("label,key", [
    ("Start slice:", "start"),
    ("Stop slice:", "stop"),
    ("Projection type", "projection"),
    ("All time frames", "all"),
    ("Increment:", "increment"),
    ("SHOUTING", "shouting"),
])
def test_trim_key_takes_the_first_word_lowercased(label, key):
    """`Macro.java:159-168` — space first, then colon, then lower-case. `"Projection
    type"` truncates at the space and the colon rule never runs."""
    assert macro.trim_key(label) == key


def test_two_labels_sharing_a_first_word_get_distinct_keys():
    """`saveLabel`'s uniquifier, `:229-241`. Both labels trim to `start`, so the
    second becomes `start_0` — without which the two fields read each other.

    The collision has to be on the **whole first word**, which is narrower than it
    looks: `"Starting image:"` trims to `starting`, not to `start`, so it does *not*
    collide with `"Start slice:"`. Getting that wrong is how this test first failed.
    """
    d = gd.GenericDialog("t", measure)
    a = d.add_numeric_field("Start slice:", 1, 0)
    b = d.add_numeric_field("Start frame:", 5, 0)
    assert d.labels[id(a)] == "start"
    assert d.labels[id(b)] == "start_0"
    # the near miss, which does not collide
    c = d.add_numeric_field("Starting image:", 9, 0)
    assert d.labels[id(c)] == "starting"


# -------------------------------------------------------------- named absences

def test_add_checkbox_refuses_by_name_and_says_what_is_missing():
    """The peer metric is measured; the queue and `getNextBoolean` are not. #40 owns
    the dialogs that need it."""
    d = gd.GenericDialog("t", measure)
    with pytest.raises(Exception) as e:
        d.add_checkbox("All time frames", False)
    assert "addCheckbox" in str(e.value)
    # but the arithmetic is ready and measured
    assert gd.checkbox_size("All time frames", measure) == (101, 23)


def test_a_units_argument_refuses_rather_than_being_ignored():
    """`:212-217` wraps the field in a second Panel. Silently dropping the argument
    would lay the dialog out too narrow and look like it worked."""
    d = gd.GenericDialog("t", measure)
    with pytest.raises(Exception) as e:
        d.add_numeric_field("Increment:", 1, 0, 6, "pixels")
    assert "units" in str(e.value)


def test_the_not_transcribed_class_is_the_one_executer_re_raises():
    """Not a parallel class with the same name. `Executer.run` re-raises
    `NotTranscribed` by identity so the UI reports PyFiji's shortfall in words; a
    second class would be caught by the `except Exception` beside it and filed as an
    ij1 exception report."""
    from pyfiji.ij1 import image_converter
    assert gd.NotTranscribed is image_converter.NotTranscribed


def test_show_dialog_with_no_listener_and_no_options_says_which_to_set():
    """Neither a UI nor a macro: a programming error, and the message names both
    ways out rather than failing somewhere inside Qt."""
    saved = gd.show_listener
    gd.show_listener = None
    try:
        d = zprojection(buttons=False)
        with pytest.raises(RuntimeError) as e:
            d.show_dialog()
        assert "show_listener" in str(e.value)
        assert "macro options" in str(e.value)
    finally:
        gd.show_listener = saved
