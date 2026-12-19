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

from pyfiji.ij1 import generic_dialog as gd, macro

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
    # Import Image Sequence (#40). Every one of these plus the peer pads reproduces a
    # width in `stackwin-widgets.tsv` — `"Dir:"` 19+14=33, `"Count:"` 36+14=50,
    # `" %"` 14+14=28, `"default"` 37+28=65, `"Open as separate images"` 144+19=163,
    # `"Browse"` 42+14=56 — so the pads measured by the sweep are confirmed a third
    # time, on a dialog they were not derived from.
    "Dir:": 19, "Type:": 29, "Filter:": 30, "Start:": 28, "Count:": 36,
    "Step:": 28, "Scale:": 34, " %": 14,
    "default": 37, "16-bit": 31, "32-bit": 31, "RGB": 26,
    "Open as separate images": 144, "Browse": 42,
}

#: The same, at **10 px** — `IJ.font10`, which is the only other size a dialog reaches
#: (`addMessage(text, IJ.font10, Color.darkGray)`). Both hint labels are
#: `fill=HORIZONTAL`, so these advances never reach the geometry; they are here so the
#: measurer does not have to invent a number for a string it is handed.
GDI_ADVANCE_10 = {
    "drag and drop target": 96, "enclose regex in parens": 111, "": 0, "0": 6,
}

GDI = {12: GDI_ADVANCE_12, 10: GDI_ADVANCE_10}

METHODS = ["Average Intensity", "Max Intensity", "Min Intensity",
           "Sum Slices", "Standard Deviation", "Median"]


def measure(text, font=None):
    """The seam, backed by the measured tables. Raises on anything unmeasured, so a
    test cannot quietly lay out a string nobody measured.

    The optional `font` is `(family, pixel_size)`, the shape `advance` passes through
    for a cell with a font of its own — see `ij1/generic_dialog.advance` on why it is
    optional rather than required.
    """
    size = 12 if font is None else font[1]
    table = GDI[size]
    if text not in table:
        raise KeyError(f"no measured GDI advance for {text!r} at {size} px")
    return table[text]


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
    # **15 -> 37 with [#578](https://github.com/aseeber/PyFiji/issues/578)**: four strings
    # from `ImageMath`'s Expression Evaluator, the three lines of
    # `maximum_finder.THRESHOLD_WARNING`, the seven lines plus three widget labels of
    # `XYCoordinates.java:49-66`'s dialog, and the two lines plus three widget labels of
    # `SubstackMaker.java:155-158`'s. **Four dialogs hold a `MultiLineLabel`**, and every
    # one of them had to become layable in a toolkit-free test when that class stopped
    # being a refusal — three of the four reach `GridBagLayout`'s column-growth pass and
    # the fourth, `SubstackMaker`'s, lays out, which is the only one whose answer needed
    # real advances to settle. They are `Label` rows and not `MultiLineLabel` ones on
    # purpose: what a multi-line label needs is the **per line** advance, and a `Label` is
    # what measures one line.
    assert len([r for r in peers if r["kind"] == "Label"]) == 37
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
    `CONTEXT.md`'s hundred-and-thirty-fourth caution, where two specimens turned out to be one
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
    bare = next(r for r in _peer_rows() if r["kind"] == "Dialog")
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
    for (cell, nested), want in zip(flat, rows, strict=False):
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
    """OpenJDK `GridBagLayout.GetLayoutInfo` pass 3 widens the rightmost column of the
    spanning cell when `need > have` (`weightx == 0`)."""
    d = gd.GenericDialog("t", measure)
    d.add_numeric_field("A", 1, 0)
    # a panel wider than the 21 + 31 the two columns give
    d.cells.append(gd.Cell("Panel", 0, 1, 2, gd.EAST, (0, 0, 0, 0),
                           children=[gd.Cell("Button", 0, 0, 1, gd.WEST,
                                             (0, 0, 0, 0),
                                             text="Sort names numerically")]))
    assert d.layout() == (144, 54)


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
    # `d2s(2.5, 0)` is **"3"**: `IJ.java:124` gives `df[0]` HALF_UP and no other format.
    # It read `"2"` here until [#431](https://github.com/aseeber/PyFiji/issues/431), which
    # measured it — and the rounding is exactly what makes this test's claim worth having,
    # because a display string that moved the value by half is the one a reparse would lose.
    d.add_numeric_field("Increment:", 2.5, 0)
    assert d.cells[1].text == "3"
    assert d.get_next_number() == 2.5               # not 3.0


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

def test_a_checkbox_spans_both_columns_and_widens_neither():
    """`gridwidth=2` from `gridx=0` (`:557-558`), which is what keeps the widest of the
    Import dialog's three checkboxes — 163 px — out of the column arithmetic entirely.

    Was a refusal test until #40. `checkbox_size`'s 101 px is kept as the assertion it
    always was: the measured peer metric, now reachable from a built `add*`.
    """
    d = gd.GenericDialog("t", measure)
    cb = d.add_checkbox("All time frames", False)
    assert gd.checkbox_size("All time frames", measure) == (101, 23)
    assert (cb.gridx, cb.gridwidth, cb.anchor) == (0, 2, gd.WEST)
    assert cb.insets == (15, 20, 0, 0)                  # :553, the first one
    second = d.add_checkbox("Use virtual stack", True)
    assert second.insets == (0, 20, 0, 0)               # :555, every one after
    assert second.state is True                          # `cb.setState(defaultValue)`


def test_an_empty_units_string_is_the_no_panel_branch():
    """`units==null||units.equals("")` (`:210`) — **`""` means no panel**, and it is
    what `FolderOpener` passes for two of its three numeric fields.

    This was a refusal test, and the refusal was wrong in a way only a real caller
    would find: it raised for `units is not None`, so `Start:` and `Step:` — bare
    52 px fields in Fiji — would have raised instead of being built. That is
    `CONTEXT.md`'s twenty-second caution again, one ticket later.
    """
    d = gd.GenericDialog("t", measure)
    d.add_numeric_field("Start:", 1, 0, 6, "")
    assert [c.kind for c in d.cells] == ["Label", "TextField"]
    assert d.cells[1].columns == 4                       # 6 - 2, :184

    d2 = gd.GenericDialog("t", measure)
    d2.add_numeric_field("Scale:", 100, 0, 6, "%")
    assert [c.kind for c in d2.cells] == ["Label", "Panel"]
    panel = d2.cells[1]
    assert [c.kind for c in panel.children] == ["TextField", "Label"]
    # `new Label(" "+units)` — the leading space is ij1's, and it is 3 px of the 28.
    assert panel.children[1].text == " %"
    assert panel.preferred_size(measure) == (80, 23)     # measured, importsequence:17


def test_the_not_transcribed_class_is_the_one_executer_re_raises():
    """Not a parallel class with the same name. `Executer.run` re-raises
    `NotTranscribed` by identity so the UI reports PyFiji's shortfall in words; a
    second class would be caught by the `except Exception` beside it and filed as an
    ij1 exception report."""
    from pyfiji.ij1 import shortfall
    assert gd.NotTranscribed is shortfall.NotTranscribed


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


# ---------------------------------------------------------------------------
# The Import Image Sequence dialog, all 27 components (#40)
# ---------------------------------------------------------------------------
# The measured directory is redacted in the reference (`len=64 exists=false`), so the
# path here is a synthetic 64-character one. That length is what matters and it is the
# only thing the reference exposes: `addDirectoryField` derives the field's columns from
# it, clamped to 60, so any path over 60 characters gives the measured 444 px field.
# A *shorter* remembered path would legitimately produce a narrower dialog — see
# `add_directory_field`'s docstring.
REDACTED_DIR = "C:/" + "x" * 58 + "/yy"


def import_sequence():
    """The Import dialog as `FolderOpener.showDialog` builds it, through the real thing.

    Driven from `folder_opener` rather than from eleven `add*` calls copied into this
    file, which is the point of #40's answer to *"where do the calls live"*: a
    transcription only a test ever calls has never been run by a command, and every live
    bug #39 found was that shape. So the assertions below judge the production path.
    """
    from pyfiji.ij1 import folder_opener, prefs

    prefs.set(prefs.IMPORT_SEQUENCE_DIR, REDACTED_DIR)
    built = {}
    saved_listener, saved_measurer = gd.show_listener, gd.measurer
    gd.show_listener = lambda d: built.setdefault("gd", d)
    gd.measurer = lambda: measure
    try:
        folder_opener.FolderOpener().show_dialog()
    finally:
        gd.show_listener, gd.measurer = saved_listener, saved_measurer
    return built["gd"]


def _flatten(cells, depth=0):
    """Every cell, depth-first — the order `stackwin-widgets.tsv`'s `idx` column has,
    because the Fiji-side script walked the container the same way."""
    for cell in cells:
        yield depth, cell
        yield from _flatten(cell.children, depth + 1)


def test_the_import_dialog_matches_fiji_on_every_one_of_its_27_components():
    """The whole reference, in one test — box, constraints and fill, for all 27.

    One test rather than 27 parametrised ones because the *set* is the claim: a
    component PyFiji adds or drops would pass 26 cases and never be noticed, and the
    length assertion is what catches it. Its cost is that a single failure reports one
    row; the row is named in the message.

    Everything here is driven from the eleven `add*` calls and a table of GDI advances.
    Not one number is read out of the reference and fed back in — `CONTEXT.md`'s habit,
    and the reason this can be believed at all.
    """
    d = import_sequence()
    rows = _widget_rows("importsequence")
    got = list(_flatten(d.cells))
    assert len(got) == len(rows) == 27

    top, left, _, _ = d.window_insets()
    for row, (depth, cell) in zip(rows, got, strict=False):
        who = f"row {row['idx']} {row['class']} {row['text'][:30]!r}"
        assert int(row["depth"]) == depth, who
        # Depth-0 bounds are in frame coordinates; a child's are inside its panel.
        off = (left, top) if depth == 0 else (0, 0)
        assert (cell.x + off[0], cell.y + off[1]) == (int(row["x"]), int(row["y"])), who
        assert (cell.w, cell.screen_h) == (int(row["w"]), int(row["h"])), who
        if row["gbc"]:
            want = dict(p.split("=", 1) for p in row["gbc"].split(" "))
            assert cell.gridx == int(want["gridx"]), who
            assert cell.gridy == int(want["gridy"]), who
            assert cell.gridwidth == int(want["gridwidth"]), who
            assert cell.anchor == int(want["anchor"]), who
            assert cell.fill == int(want["fill"]), who
            assert cell.insets == tuple(
                int(v) for v in want["insets"].split(",")), who


def test_the_import_dialogs_client_and_frame_are_fijis_own():
    """`550x376` and `586x435`, which is what the ticket measured.

    The client is the comparable one: the frame adds Windows' decoration insets, which
    a themed desktop would move — the same caveat `DIALOG_INSETS` carries.
    """
    d = import_sequence()
    assert d.client_size == (550, 376)
    assert d.frame_size() == (586, 435)
    # And the width is column 0 plus column 1, each set by a single cell: `"Count:"` is
    # the widest label at 50 and the Dir panel the widest field at 500. **Neither is
    # last in its column**, which is what makes this dialog able to tell "widest wins"
    # from "last wins" where the ZProjection one could not — the coincidence
    # `arrange_grid`'s docstring records as needing a second dialog to break.
    assert 50 + 500 == sum(d.client_size[:1]) == 550


def test_a_horizontal_fill_takes_the_band_and_not_its_preferred_width():
    """`addMessage`'s `fill=HORIZONTAL` (`:805`) — the only thing in this layout that
    makes a component wider than the peer asked for.

    495 is `550 - 55` of left inset, and the label's own text wants 110. Asserted as
    the relation rather than the number, so a change to either term shows up.
    """
    d = import_sequence()
    hints = [c for _, c in _flatten(d.cells) if c.fill == gd.HORIZONTAL]
    assert len(hints) == 2
    for hint in hints:
        assert hint.w == d.client_size[0] - hint.insets[1]
        assert hint.w > gd.label_size(hint.text, measure, hint.font)[0]
    # And `fill` does not leak onto the next row — `c.fill = NONE` at `:815`.
    assert all(c.fill == gd.NONE
               for _, c in _flatten(d.cells) if c not in hints)


def test_a_label_in_ij_font10_is_21_tall_and_not_23():
    """The two hint rows, and the reason the peer heights are a table.

    `IJ.font10` is the only font a built dialog names, and the sweep says a `Label` is
    21 px at 10 and 23 at 12. Two pixels a row, which is 4 px of dialog height — and the
    client height is asserted exactly, so one number for both would fail there too.
    """
    from pyfiji.ij1.ij import FONT10

    assert gd.peer_row_height(None) == 23
    assert gd.peer_row_height(FONT10) == 21
    d = import_sequence()
    assert [c.screen_h for _, c in _flatten(d.cells) if c.font == FONT10] == [21, 21]


def test_an_unswept_font_size_raises_rather_than_being_interpolated():
    """21,22,23,24,**24**,25,27 — a repeat then a jump of two, so there is no formula.

    A dialog cannot reach another size today; the raise is here because the *next* one
    to name a font would otherwise get a plausible number from nowhere.
    """
    with pytest.raises(Exception) as e:
        gd.peer_row_height(("SansSerif", 9))
    assert "no measured peer height at 9" in str(e.value)


def test_set_insets_applies_to_exactly_one_row_and_forces_the_right_to_zero():
    """`customInsets` is one-shot (`:1153-1157`), and it is what puts three of the
    Import dialog's twelve rows on insets no `add*` would produce.

    Asserted against what the `add*` would otherwise have given, so the test says which
    rows `setInsets` is responsible for rather than restating the reference.
    """
    d = gd.GenericDialog("t", measure)
    d.set_insets(5, 0, 0)
    d.add_string_field("Dir:", "", 60)
    assert d.cells[0].insets == (5, 0, 0, 0)      # setInsets', with right forced to 0
    # The very next row falls back to `addStringField`'s own rule, unchanged.
    d.add_string_field("Filter:", "", 10)
    assert d.cells[2].insets == (0, 0, 5, 0)
    # And without `setInsets` the first string row would have been (5,0,5,0).
    d2 = gd.GenericDialog("t", measure)
    d2.add_string_field("Dir:", "", 60)
    assert d2.cells[0].insets == (5, 0, 5, 0)


def test_a_string_field_does_not_narrow_itself_and_a_numeric_one_does():
    """The rule this dialog discriminates and no earlier one could.

    `columns -= 2` is `addNumericField`'s alone (`:184`). `Count:` and `Start:` are both
    asked for at 6 columns, four rows apart, and Fiji draws them 66 and 52.
    """
    d = gd.GenericDialog("t", measure)
    count = d.add_string_field("Count:", "---", 6)
    start = d.add_numeric_field("Start:", 1, 0, 6, "")
    assert (count.columns, start.columns) == (6, 4)
    assert count.preferred_size(measure)[0] == 66
    assert start.preferred_size(measure)[0] == 52


def test_a_string_field_wider_than_eight_columns_spans_the_remainder():
    """`gridwidth = columns <= 8 ? 1 : REMAINDER` (`:300`) — the boundary, both sides.

    ij1's javadoc says such a field "must be the last item of a row", and this is the
    line that enforces it. 8 and 9 are asserted rather than 6 and 60, because the
    boundary is where an off-by-one lives.
    """
    d = gd.GenericDialog("t", measure)
    assert d.add_string_field("Filter:", "", 8).gridwidth == 1
    assert d.add_string_field("Filter:", "", 9).gridwidth == gd.REMAINDER


def test_a_directory_fields_columns_come_from_the_path_clamped_to_25_and_60():
    """`:329-331` — both clamps and the `None` arm.

    The measured 444 px field is the *upper* clamp, so it says nothing about the stored
    path beyond "longer than 60 characters". Asserted here so the reference's one
    specimen is not mistaken for the rule.
    """
    d = gd.GenericDialog("t", measure)
    assert d.add_directory_field("Dir:", "short").columns == 25         # lower clamp
    assert d.add_directory_field("Dir:", "y" * 40).columns == 40        # neither
    assert d.add_directory_field("Dir:", "y" * 999).columns == 60       # upper clamp
    assert d.add_directory_field("Dir:", None).columns == 25            # the null arm


def test_a_directory_field_reparents_its_own_field_into_the_browse_panel():
    """`:344-348`. In AWT that is a real move, because a Component has one parent — so
    the dialog's children are `Label, Panel` and the field is *inside* the panel.

    Which is why `ui/`'s read-back had to learn to recurse: the directory is the one
    value the whole command is about, and a flat walk of `gd.cells` misses it.
    """
    d = gd.GenericDialog("t", measure)
    field = d.add_directory_field("Dir:", "y" * 70)
    assert [c.kind for c in d.cells] == ["Label", "Panel"]
    panel = d.cells[1]
    assert panel.children[0] is field                   # the same object, moved
    assert [c.kind for c in panel.children] == ["TextField", "Button"]
    # The panel wears the *field's* constraints, copied at `:346-347`.
    assert (panel.gridx, panel.gridwidth, panel.anchor) == (
        field.gridx, field.gridwidth, field.anchor)
    # `TrimmedButton("Browse", IJ.isMacOSX()?10:0)` — trim 0 here, so an ordinary Button.
    assert panel.children[1].text == "Browse"
    assert panel.children[1].preferred_size(measure) == (56, 23)
    assert panel.children[1].browse == ("Dir:", "dir")


def test_every_string_field_gets_a_drop_target_and_no_numeric_one_does():
    """`:308-309` is inside `addStringField`, so all three of the Import dialog's string
    fields accept a drop and neither numeric field does.

    Worth asserting as a set: the hint label points at the directory field, and wiring
    the drop only there would match the hint while diverging from ij1.
    """
    d = import_sequence()
    fields = [c for _, c in _flatten(d.cells) if c.kind == "TextField"]
    # Dir, Filter, Start, Count, Step, Scale — in the container's own order, so the two
    # panel-wrapped ones (Dir and Scale) sit where their panels do.
    assert [c.drop_target for c in fields] == [True, True, False, True, False, False]
    assert len(d.string_field) == 3 and len(d.number_field) == 3
    assert all(c.drop_target for c in d.string_field)
    assert not any(c.drop_target for c in d.number_field)


def test_the_help_button_only_exists_when_addhelp_was_called():
    """`helpURL!=null` decides it (`:1528`), and it lands **last** on Windows.

    The client width does not change: the panel is EAST-anchored inside a span it does
    not fill, so all three buttons move left by 45 instead.
    """
    plain = zprojection()
    assert [c.text for c in plain.cells[-1].children] == [gd.OK_LABEL, gd.CANCEL_LABEL]
    assert plain.cells[-1].w == 111

    with_help = zprojection(buttons=False)
    with_help.add_help("http://example.invalid/x")
    with_help._add_buttons()
    with_help.layout()
    assert [c.text for c in with_help.cells[-1].children] == [
        gd.OK_LABEL, gd.CANCEL_LABEL, gd.HELP_LABEL]
    assert with_help.cells[-1].w == 156           # 111 + Help's 40 + one more 5px gap
    assert plain.client_size[0] == with_help.client_size[0]


def test_a_flow_layouts_left_and_centre_only_coincide_at_the_preferred_width():
    """The term #37's naive `(panel - used)//2` was missing, and why nothing caught it.

    AWT lays the run out inside `width - hgap*2` starting at `insets.left + hgap`, and
    `CENTER` adds half of what is left over. At a panel's own *preferred* width the
    leftover is zero, so both alignments agree — which is every panel any measured
    dialog has, including this ticket's two new `LEFT` ones. Widen it and they separate.
    """
    # The button row at its preferred width.
    assert gd.flow_layout_positions(111, [43, 53], 5, gd.CENTER) == [5, 53]
    assert gd.flow_layout_positions(111, [43, 53], 5, gd.LEFT) == [5, 53]
    # The two LEFT panels this ticket added, hgap 0.
    assert gd.flow_layout_positions(500, [444, 56], 0, gd.LEFT) == [0, 444]
    assert gd.flow_layout_positions(80, [52, 28], 0, gd.LEFT) == [0, 52]
    # And wider than preferred, where they differ. No measured dialog reaches this, so
    # it is asserted from AWT's rule rather than from a reference.
    assert gd.flow_layout_positions(200, [43, 53], 5, gd.LEFT) == [5, 53]
    assert gd.flow_layout_positions(200, [43, 53], 5, gd.CENTER) == [49, 97]


# ---------------------------------------------------------------------------
# isMatch, the checkbox protocol's whole parser
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("options,key,want", [
    # The prefix arm (`:1356-1357`), which is the only way a key at position 0 matches.
    ("sort use ", "sort ", True),
    # Word boundary: a longer word ending in the key does not answer for it.
    ("resort use ", "sort ", False),
    ("dir=x sort ", "sort ", True),
    # A bracketed literal is skipped, so a *value* containing the key is not a match.
    # **The space matters**: `[sort ...]` is already excluded by the word boundary above,
    # so `[a sort b]` is the input that actually reaches the bracket state machine —
    # which is what a mutation removing it proved by surviving the first version of this
    # case.
    ("title=[a sort b] ", "sort ", False),
    ("title=[sort by name] ", "sort ", False),
    # ...and the scan resumes after the literal closes.
    ("title=[a b] sort ", "sort ", True),
    # A candidate immediately after `=` is skipped (`:1370`) — and again the space is
    # what reaches it. `mode=sort` fails on the word boundary alone; `mode= sort` is the
    # one the `=` guard decides.
    ("mode= sort ", "sort ", False),
    ("mode=sort ", "sort ", False),
    # Nothing at all.
    ("", "sort ", False),
    ("use virtual ", "sort ", False),
])
def test_is_match_reads_a_bare_keys_presence(options, key, want):
    """isMatch, GenericDialog.java:1355-1382 — four rules, three of them invisible on
    happy input. Each case here is one of them."""
    assert gd.is_match(options, key) is want


def test_is_match_needs_a_space_after_the_key_which_is_why_there_is_no_false():
    """The consequence, stated as its own test because it is the live hazard.

    `getNextBoolean` looks for `key + " "`, so **both** `=` spellings miss and a
    checkbox written `sort=false` comes back the same as `sort=true`: clear. Omitting
    the key is the only way to mean False. Harmless in ij1, where `Recorder` writes
    checkbox keys bare; a trap for PyFiji, whose option strings are hand-written.
    """
    assert gd.is_match("dir=x sort=true ", "sort ") is False
    assert gd.is_match("dir=x sort=false ", "sort ") is False
    assert gd.is_match("dir=x sort ", "sort ") is True


def test_a_bare_key_at_the_very_end_needs_getoptions_trailing_space():
    """A rule that looks local to `isMatch` and is not.

    `key + " "` cannot match a string that ends in the key — so the last option in a
    macro string would never tick a checkbox if `Macro.getOptions` did not pad
    (`Macro.java:90`). Both halves asserted, because the padding is two files away and
    a reader of either alone would not see the dependency.
    """
    assert gd.is_match("dir=x sort", "sort ") is False        # unpadded: no match
    macro.set_options("dir=x sort")
    assert macro.get_options().endswith(" ")                  # what getOptions does
    assert gd.is_match(macro.get_options(), "sort ") is True


# ---------------------------------------------------------------------------
# The three read-back queues #40 completed
# ---------------------------------------------------------------------------

def test_the_string_and_checkbox_queues_are_positional_and_independent():
    """Five queues, one counter each — so interleaving kinds does not interleave reads.

    The Import dialog is the first to prove it with more than two kinds in play: three
    string fields and three numeric ones alternate, and each sequence comes back in the
    order it was added regardless of what sat between.
    """
    d = gd.GenericDialog("t", measure)
    d.add_string_field("Dir:", "a", 6)
    d.add_numeric_field("Start:", 1, 0, 6, "")
    d.add_string_field("Filter:", "b", 6)
    d.add_checkbox("Sort names numerically", True)
    d.add_numeric_field("Step:", 2, 0, 6, "")
    d.add_string_field("Count:", "c", 6)
    d.add_checkbox("Use virtual stack", False)
    assert [d.get_next_string() for _ in range(3)] == ["a", "b", "c"]
    assert [d.get_next_number() for _ in range(2)] == [1.0, 2.0]
    assert [d.get_next_boolean() for _ in range(2)] == [True, False]


def test_an_empty_queue_answers_without_raising():
    """`:1308-1309` and `:1341-1342` — `""` and `False`, not an IndexError.

    Which is what keeps `ZProjector`'s conditional checkbox read safe: on a stack with
    one frame no checkbox is added, and a read that happened anyway would answer
    `False` rather than blow up.
    """
    d = gd.GenericDialog("t", measure)
    assert d.get_next_string() == ""
    assert d.get_next_boolean() is False


def test_reset_counters_resets_all_five():
    """`:1598-1606`. Called before showing, not after — a `PlugInFilter` preview reads
    its fields more than once and depends on where the reset is."""
    d = gd.GenericDialog("t", measure)
    d.add_string_field("Dir:", "a", 6)
    d.add_checkbox("Sort names numerically", True)
    d.get_next_string()
    d.get_next_boolean()
    assert (d.sf_index, d.cb_index) == (1, 1)
    d.reset_counters()
    assert (d.nf_index, d.sf_index, d.cb_index, d.choice_index) == (0, 0, 0, 0)


def test_is_match_has_ij1s_own_off_by_one_at_index_one():
    """`i > 1`, not `i > 0` (`:1370`) — so the `=` guard is **not applied** at index 1.

    An options string beginning `= ` therefore ticks the checkbox that follows, which no
    `Recorder`-written string can be and a hand-written one can. Asserted rather than
    fixed: it is ij1's arithmetic, and the divergence would be PyFiji's.

    Found by a mutation to `i > 0` surviving — the first version of these cases never
    reached index 1 at all.
    """
    assert gd.is_match("= sort ", "sort ") is True
    # One character earlier and the prefix arm answers instead, so this is the only
    # index where the guard's bound is observable.
    assert gd.is_match(" = sort ", "sort ") is False


def test_custom_insets_never_carry_a_right_inset():
    """`getInsets` returns `new Insets(topInset, leftInset, bottomInset, 0)` (`:1155`).

    Every `setInsets` caller in a built dialog sits on an `add*` whose own right inset is
    already 0, so the forced zero is invisible there — a mutation keeping the caller's
    right survived the whole suite. Asserted on the rule directly, because a future
    `add*` with a non-zero right would be where it starts to matter.
    """
    assert gd.insets(1, 2, 3, 4) == (1, 2, 3, 4)
    assert gd.insets(1, 2, 3, 4, custom=(9, 8, 7)) == (9, 8, 7, 0)


def test_a_string_fields_left_inset_is_zeroed_where_its_label_keeps_it():
    """`c.insets.left = 0` after the label (`:301`) — the *field* loses the row's left
    inset and the `Label` keeps it.

    Invisible in both measured dialogs, whose string rows all have a left inset of 0
    anyway, so a mutation removing it survived. `setInsets(2, 55, 10)` is what makes the
    two differ, and it is a call `FolderOpener` really makes — just not before a string
    field.
    """
    d = gd.GenericDialog("t", measure)
    d.set_insets(2, 55, 10)
    d.add_string_field("Filter:", "", 10)
    label, field = d.cells
    assert label.insets == (2, 55, 10, 0)
    assert field.insets == (2, 0, 10, 0)


def test_a_directory_fields_text_is_the_stored_path_plus_a_separator():
    """`IJ.addSeparator` runs before `addStringField` (`:335`), so what the field shows
    is not what the preference holds.

    A mutation dropping the call survived, because every assertion on the Dir field's
    text went through a helper that applied the same rule. Spelled literally here.
    """
    from pyfiji.ij1.ij import IJ

    d = gd.GenericDialog("t", measure)
    assert d.add_directory_field("Dir:", "C:/a/b").text == "C:/a/b/"
    d2 = gd.GenericDialog("t", measure)
    assert d2.add_directory_field("Dir:", "C:\\a\\b").text == (
        "C:\\a\\b\\" if IJ.is_windows() else "C:\\a\\b/"
    )
    d3 = gd.GenericDialog("t", measure)
    assert d3.add_directory_field("Dir:", "C:/a/b/").text == "C:/a/b/"


def test_an_empty_message_is_a_spacer_with_no_leading_gap():
    """`getInsets("".equals(text)?0:10, 20, 0, 0)` (`:802`) — an `addMessage("")` is how
    ij1 inserts vertical space, and giving it the 10 px top would make the spacer taller
    than the thing it separates.

    No built dialog calls it; the branch is real and a mutation flattening it survived,
    so it is asserted directly rather than left to the next dialog to discover.
    """
    d = gd.GenericDialog("t", measure)
    assert d.add_message("").insets == (0, 20, 0, 0)
    assert d.add_message("drag and drop target",
                         ("SansSerif", 10)).insets == (10, 20, 0, 0)


# ------------------------------------------- the Scrollbar, TextArea and nested panel (#545)
#
# Every assertion below is read **off `docs/wayfinder/awt-peer-metrics.tsv`** rather than
# written out, for `_peer_rows`' reason one level up: a peer row is the only evidence here
# that is not this repository agreeing with itself, and a number copied out of it into a
# test is the same number copied twice. The `SliderPanel` rows are `panel.doLayout()`'s own
# answer under the bundled JRE, so what these tests ask is whether `arrange_grid` is a
# `GridBagLayout`.


def _peer(kind, detail):
    """The one row with this `kind` and `detail`, or an `AssertionError` naming both.

    Looked up rather than indexed, because the sweep appends and a positional read would
    silently follow the wrong row the next time somebody adds a section.
    """
    hits = [r for r in _peer_rows() if r["kind"] == kind and r["detail"] == detail]
    assert len(hits) == 1, (kind, detail, len(hits))
    return hits[0]


def test_the_peer_sweep_grew_three_sections_and_kept_the_190_rows_it_had():
    """The control for the whole ticket, and the reason the new rows were **appended**.

    [#545](https://github.com/aseeber/PyFiji/issues/545) re-ran `tools/awt_dialog_peers.js`
    about 500 tickets after #37 wrote it, on the same desktop and the same bundled JRE, and
    the first 190 rows came back **byte for byte** -- `git diff --numstat` read `89 0`. That
    is the only available evidence that the font, the theme and the Windows build this
    project's whole dialog model rests on have not moved underneath it, and it is worth more
    than any single new row.

    Asserted as a shape rather than as the diff itself, which only a working tree can see:
    the counts the older test above pins are unchanged, and the new kinds are here.

    **[#578](https://github.com/aseeber/PyFiji/issues/578) is the third re-run and the
    third `0` in the delete column**: `git diff --numstat` read `14 0` after the
    `MultiLineLabel` and `FontMetrics` sections and `36 0` once twenty-two `Label` strings
    were added for them across four re-runs, on a tree where the control run before any
    edit came back byte-identical. Six re-runs, five hundred tickets apart, and nothing
    underneath has moved.
    """
    peers = _peer_rows()
    # 15 -> 37; see the sibling test above for which twenty-two and why they are `Label`
    # rows rather than `MultiLineLabel` ones.
    assert len([r for r in peers if r["kind"] == "Label"]) == 37
    assert len([r for r in peers if r["kind"] == "TextField"]) == 15
    assert len([r for r in peers if r["kind"] == "Scrollbar"]) == 18
    assert len([r for r in peers if r["kind"] == "TextArea"]) == 32
    assert len([r for r in peers if r["kind"] == "SliderPanel"]) == 33
    assert len([r for r in peers if r["kind"] == "PlainPanel"]) == 6

    # **A fourth section, [#578](https://github.com/aseeber/PyFiji/issues/578)'s**, and it
    # is the first one in this file that is not a native peer: `ij.gui.MultiLineLabel` is
    # a `Canvas` whose `getPreferredSize` is eight lines of ij1's own arithmetic. Seven
    # texts, chosen for the three ways `StringTokenizer` drops an empty token -- a
    # trailing newline, a blank line between two others, and a leading one -- because
    # each of those is one row of height a `str.split` would have added.
    #
    # It is also why this instrument grew a `-cp`: every kind above it is `java.awt`'s.
    multi = [r for r in peers if r["kind"] == "MultiLineLabel"]
    assert len(multi) == 7
    # `num_lines * fm.getHeight() + 2*margin_height`, and the heights here are the proof:
    # 44 for two lines, 60 for three, 28 for one -- at `FONT_METRICS_HEIGHTS[12] == 16`.
    assert {int(r["prefH"]) for r in multi} == {28, 44, 60}
    for row in multi:
        assert int(r"prefH" and row["prefH"]) - int(row["minH"]) == 12, row["detail"]
        assert int(row["prefW"]) - int(row["minW"]) == 12, row["detail"]

    # And the `FontMetrics` height sweep the arithmetic above reads, which is **not** the
    # peer row height beside it: 14,15,16,18,19,20,21 against 21,22,23,24,24,25,27.
    fm = {r["detail"]: int(r["prefH"]) for r in peers
          if r["kind"] == "sweep:FontMetrics"}
    assert len(fm) == 7
    assert {int(k.split("=")[1]): v for k, v in fm.items()} == gd.FONT_METRICS_HEIGHTS
    assert gd.FONT_METRICS_HEIGHTS != gd.PEER_ROW_HEIGHTS


def test_a_horizontal_scrollbar_is_one_size_whatever_you_do_to_it():
    """`scrollbar_size`, and the sweep is the assertion rather than the illustration.

    Eleven `Scrollbar` rows move the value, the visible amount and both ends of the range --
    including the five menu rows' own numbers, a range of 1 and a range of 100,000 -- and
    seven more move the font from 10 px to 16. **All eighteen horizontal ones are `50 x 17`**,
    which is what makes this a constant rather than `PEER_TEXTFIELD_PAD`'s kind of rule.

    The vertical row is the control: `17 x 50`, the same two numbers transposed, which says
    the peer is reading one Windows system metric and not computing anything.
    """
    horizontal = [r for r in _peer_rows()
                  if r["kind"] == "Scrollbar" and not r["detail"].startswith("VERTICAL")]
    assert len(horizontal) == 17
    assert {(int(r["prefW"]), int(r["prefH"])) for r in horizontal} == {(50, 17)}
    assert gd.scrollbar_size() == (50, 17)
    assert gd.scrollbar_size() == (gd.PEER_SCROLLBAR_LONG, gd.PEER_SCROLLBAR_THICK)

    vertical = _peer("Scrollbar", "VERTICAL value=0 visible=1 min=0 max=100")
    assert (int(vertical["prefW"]), int(vertical["prefH"])) == (17, 50)
    assert gd.scrollbar_size(horizontal=False) == (17, 50)


def test_a_text_area_is_sized_by_its_column_count_and_not_by_its_contents():
    """`text_area_size`, against every `TextArea` row the sweep took.

    Three findings are asserted here and none of them is a reading of `:828-858`:

    * the **scrollbars argument does nothing to the size** -- `SCROLLBARS_NONE`, `_BOTH`,
      `_VERTICAL_ONLY` and `_HORIZONTAL_ONLY` are one number at `(20, 14)`, so `:832-839`'s
      suffix-on-the-content trick cannot change a dialog's width;
    * the **content does nothing either**, exactly as a `TextField`'s does not;
    * both axes are `n * per + 20`, with the *same* pad on each.
    """
    none = _peer("TextArea", "rows=20 columns=14 SCROLLBARS_NONE  (Calibrator.java:98)")
    assert (int(none["prefW"]), int(none["prefH"])) == (132, 340)
    for bars in ("BOTH", "VERTICAL_ONLY", "HORIZONTAL_ONLY"):
        row = _peer("TextArea", "rows=20 columns=14 SCROLLBARS_" + bars)
        assert (int(row["prefW"]), int(row["prefH"])) == (132, 340), bars
    for text in ('text="WWWWWWWWWWWWWWWWWWWW"', "text=20 lines"):
        row = _peer("TextArea", "rows=20 columns=14 SCROLLBARS_NONE " + text)
        assert (int(row["prefW"]), int(row["prefH"])) == (132, 340), text

    # the two sweeps, each against the function
    for cols in range(1, 7):
        row = _peer("TextArea", f"sweep rows=20 columns={cols} SCROLLBARS_NONE")
        assert gd.text_area_size(20, cols) == (int(row["prefW"]), int(row["prefH"]))
    for rows in range(1, 7):
        row = _peer("TextArea", f"sweep rows={rows} columns=14 SCROLLBARS_NONE")
        assert gd.text_area_size(rows, 14) == (int(row["prefW"]), int(row["prefH"]))
    # and the font sweep, which is why the two tables are tables
    for px in range(10, 17):
        row = _peer("TextArea",
                    f"sweep rows=20 columns=14 SCROLLBARS_NONE SansSerif px={px}")
        assert gd.text_area_size(20, 14, ("SansSerif", px)) == (int(row["prefW"]),
                                                                int(row["prefH"]))
    # off the end of the swept range is a refusal and not an interpolation
    with pytest.raises(gd.NotTranscribed):
        gd.text_area_size(20, 14, ("SansSerif", 17))


def test_a_plain_panels_vgap_lands_at_both_ends_the_way_its_hgap_does():
    """`panel_size`'s new third term, and the row that refutes the old docstring.

    `addTextAreas` wraps its areas in a bare `new Panel()` (`:830`), whose layout is
    `FlowLayout(CENTER, 5, 5)` -- **vgap 5**, where all three panels `panel_size` was written
    for pass 0. The same OK+Cancel pair is `111 x 23` under the committed
    `FlowLayout(CENTER,5,0)` row and `111 x 33` under the default: same width, ten pixels
    taller, which is the gap at both ends.

    Asserted against both rows at once, because the claim is a *difference* between two
    panels holding identical children and either one alone would be a number.
    """
    flat = _peer("Panel", "FlowLayout(CENTER,5,0) OK+Cancel")
    plain = _peer("PlainPanel", "new Panel() + OK + Cancel  (default FlowLayout, vgap 5)")
    assert int(flat["prefW"]) == int(plain["prefW"]) == 111
    assert int(flat["prefH"]) == 23 and int(plain["prefH"]) == 33

    kids = [(43, 23), (53, 23)]
    assert gd.panel_size(kids, 5) == (111, 23)
    assert gd.panel_size(kids, 5, 5) == (111, 33)
    # and the two text-area panels the next ticket will want
    one = _peer("PlainPanel", "new Panel() + one TextArea(20,14)")
    assert gd.panel_size([gd.text_area_size(20, 14)], 5, 5) == (int(one["prefW"]),
                                                                int(one["prefH"]))
    two = _peer("PlainPanel", "new Panel() + two TextArea(20,14)  (Calibrator.java:98)")
    assert gd.panel_size([gd.text_area_size(20, 14)] * 2, 5, 5) == (int(two["prefW"]),
                                                                    int(two["prefH"]))


#: `(label, min, max, default, step)` for each of the five `addSlider` calls a menu row
#: makes, with the `detail` its `SliderPanel` rows carry. The `CircularRoiMaker` entry is
#: the four-argument overload (`step=None`); `RankFilters`' is the radius slider at `:127`,
#: whose row refused at the *second* one until
#: [#556](https://github.com/aseeber/PyFiji/issues/556) built the uncalibrated-statistics
#: door its span is computed from (`ImagePlus.java:1111-1117`). **All five of these calls are
#: now made by a row that runs**, where three of five were when this table was written — so
#: it has stopped being a mix, and the `detail` column is five live dialogs rather than two
#: live ones and three hypotheticals.
SLIDER_ROWS = (
    ("Angle:", -90, 90, 15.0, 0.1, 'Rotate... Angle: columns=3 text="15.00"'),
    ("X offset:", -100, 100, 0.0, 0.1, 'Translate... X offset: columns=3 text="0.0"'),
    ("Value:", 0.0, 5.0, 1.0, 0.02, 'Gamma... Value: columns=2 text="1.00"'),
    ("Radius:", 0, 32, 16.0, None,
     'Make Circular Selection... Radius: columns=2 text="16"'),
    ("Radius:", 0.5, 25, 2.0, 0.5, 'Remove Outliers... Radius: columns=2 text="2.0"'),
)


def test_the_slider_panel_reproduces_the_peers_own_layout_for_all_five_callers():
    """**The ticket's whole claim, and it is graded rather than argued.**

    `tools/awt_dialog_peers.js` builds `addSlider`'s panel constraint for constraint
    (`:1002-1016`), parents it into a packed `Frame`, calls `panel.doLayout()` and writes
    down what AWT did. This asserts that `arrange_grid` produces the same three rectangles
    for every one of the five callers -- the panel's preferred size, the scrollbar's bounds
    and the field's bounds, `x`, `y`, `w` and `h`.

    What makes it a real test of the **engine** rather than of five numbers is that the two
    cells disagree about everything a `GridBagLayout` has to reconcile: the scrollbar is
    `WEST` with no insets and `ipadx = 85`, the field is `EAST` with `Insets(5,5,0,0)` and
    none, and the row's height is the field's `23 + 5` while the scrollbar's own is `17`. A
    layout that dropped `ipadx`, that anchored in the uninset band, or that centred on the
    wrong height gets a different answer for at least one of the twelve numbers.
    """
    for label, lo, hi, default, step, detail in SLIDER_ROWS:
        panel_row = _peer("SliderPanel", detail + " (panel preferred)")
        bar_row = _peer("SliderPanel", detail + " (scrollbar bounds x,y,w,h)")
        field_row = _peer("SliderPanel", detail + " (field bounds x,y,w,h)")

        d = gd.GenericDialog("t", measure)
        d.add_slider(label, lo, hi, default, step)
        panel = [c for c in d.cells if c.kind == "Panel"][-1]
        assert panel.bag is True, label
        assert panel.preferred_size(measure) == (int(panel_row["prefW"]),
                                                 int(panel_row["prefH"])), label

        gd.arrange_grid(panel.children, measure)
        bar, field = panel.children
        assert (bar.x, bar.y, bar.w, bar.h) == (
            int(bar_row["prefW"]), int(bar_row["prefH"]),
            int(bar_row["minW"]), int(bar_row["minH"])), label
        assert (field.x, field.y, field.w, field.h) == (
            int(field_row["prefW"]), int(field_row["prefH"]),
            int(field_row["minW"]), int(field_row["minH"])), label


def test_the_column_sweep_makes_the_sliders_panel_width_a_rule():
    """Six column counts against six measured panels, which is what separates the rule
    from the five values the test above checks.

    The scrollbar's bounds are identical in all six -- `ipadx` does not care how wide the
    field is -- and only the panel's width and the field's width move, by exactly the
    `TextField` peer's 7 px per column.
    """
    for cols in range(1, 7):
        panel_row = _peer("SliderPanel", f"sweep columns={cols} (panel preferred)")
        field_row = _peer("SliderPanel", f"sweep columns={cols} (field bounds x,y,w,h)")
        bar = gd.Cell("Scrollbar", gridx=0, gridy=0, gridwidth=1, anchor=gd.WEST,
                      insets=(0, 0, 0, 0), ipadx=gd.SLIDER_IPADX)
        field = gd.Cell("TextField", gridx=1, gridy=0, gridwidth=1, anchor=gd.EAST,
                        insets=(5, 5, 0, 0), text="1", columns=cols)
        assert gd.arrange_grid([bar, field], measure) == (int(panel_row["prefW"]),
                                                          int(panel_row["prefH"])), cols
        assert (field.x, field.w) == (int(field_row["prefW"]),
                                      int(field_row["minW"])), cols
        assert (bar.x, bar.w) == (0, gd.PEER_SCROLLBAR_LONG + gd.SLIDER_IPADX), cols


def test_ipadx_widens_the_component_and_not_the_gap_around_it():
    """`ipadx`'s one live value, isolated -- because `arrange_grid` could have added it to
    the column instead of to the cell and would still lay the five rows out correctly.

    The two are told apart by where the *scrollbar* ends: added to the component it is
    135 px wide and the field starts at 140; added to the column it would be 50 px wide
    inside a 135 px band and the field would still start at 140. The measured bounds say
    135, so the component is what grows -- which is `java.awt.GridBagLayout`'s rule and the
    reason `Cell.ipadx` is read in `arrange_grid`'s `sizes` pass rather than in `col_w`.
    """
    bar = _peer("SliderPanel",
                'Rotate... Angle: columns=3 text="15.00" (scrollbar bounds x,y,w,h)')
    assert int(bar["minW"]) == gd.PEER_SCROLLBAR_LONG + gd.SLIDER_IPADX == 135

    plain = gd.Cell("Scrollbar", gridx=0, gridy=0, gridwidth=1, anchor=gd.WEST,
                    insets=(0, 0, 0, 0))
    assert plain.preferred_size(measure) == (50, 17), "ipadx is not part of the peer"
    gd.arrange_grid([plain], measure)
    assert plain.w == 50
    padded = gd.Cell("Scrollbar", gridx=0, gridy=0, gridwidth=1, anchor=gd.WEST,
                     insets=(0, 0, 0, 0), ipadx=gd.SLIDER_IPADX)
    gd.arrange_grid([padded], measure)
    assert padded.w == 135


def test_slider_columns_is_ij1s_arithmetic_and_the_measured_panels_agree_with_it():
    """`slider_columns`, `:924-932` and `:983-985`, against the `detail` each measured
    panel carries.

    The sweep's `detail` column names the column count the oracle built its `TextField`
    with, and those counts were worked out from ij1's source by hand when the script was
    written. This asserts the transcription produces the same five -- so the function and
    the picture cannot drift apart, and a `columns -= 2` dropped on Windows shows up as a
    14 px error in two of the five panels rather than as nothing.
    """
    for label, lo, hi, default, step, detail in SLIDER_ROWS:
        mn, mx, _d, _scale, digits, text = gd.slider_parameters(label, lo, hi, default,
                                                                step)
        assert f"columns={gd.slider_columns(mn, mx, digits)} " in detail, label
        assert 'text="' + text + '"' in detail, label

    # `minValue<0.0` reads the SCALED minimum (`:926`), which is the one way a caller of the
    # public overload can be surprised: `Rotate...` passes -90 and the test is on -900.
    assert gd.slider_columns(-900.0, 900.0, 2) == 3
    assert gd.slider_columns(0.0, 900.0, 2) == 2, "the sign bit is the whole difference"
    # the arm with no caller in ij1's tree, transcribed anyway (`:928-929`)
    assert gd.slider_columns(0.0, 20000.0, 0) == 3, "mv is 5 characters and digits is 0"
    assert gd.slider_columns(0.0, 900.0, 0) == 2, "mv is 3, so the arm does not fire"


def test_a_second_slider_lands_on_a_row_of_its_own():
    """`Translate...` calls `addSlider` twice (`:49`, `:50`), so it is the first dialog in
    this tree with two nested `GridBagLayout` panels -- and the thing worth asserting is the
    bookkeeping between them, not the geometry, which the test above already grades.

    Neither call sets the same-row flag, so `:940`'s `c.gridy++` runs both times and the
    four cells land on two rows. The `slider_indexes` join is asserted too: it is an index
    into `number_field`, which is the same as the slider's own index only while no
    `addNumericField` shares the dialog.
    """
    d = gd.GenericDialog("t", measure)
    d.add_slider("X offset:", -100, 100, 0.0, 0.1)
    d.add_slider("Y offset:", -100, 100, 0.0, 0.1)
    rows = sorted({c.gridy for c in d.cells})
    assert len(rows) == 2, "two sliders, two rows"
    assert len(d.slider) == len(d.number_field) == 2
    assert d.slider_indexes == [0, 1]
    assert d.slider_scales == [10.0, 10.0]
    assert d.slider_digits == [1, 1]

    # and with a numeric field in front, where the two indexes stop agreeing
    e = gd.GenericDialog("t", measure)
    e.add_numeric_field("Count:", 3, 0)
    e.add_slider("X offset:", -100, 100, 0.0, 0.1)
    assert len(e.slider) == 1 and len(e.number_field) == 2
    assert e.slider_indexes == [1], "the join is into number_field, not into slider"


class _FixedCell(gd.Cell):
    def __init__(self, gridx, gridy, gridwidth, w, h, insets=(0, 0, 0, 0)):
        super().__init__("Label", gridx, gridy, gridwidth, gd.WEST, insets)
        self._fixed = (w, h)

    def preferred_size(self, _measure):
        return self._fixed


@pytest.mark.parametrize("name,specs,expected_w,expected_h,expected_last_x_w", [
    # Values measured from OpenJDK 8 java.awt.GridBagLayout via headless jjs.
    ("gw2_overflow", [
        (0, 0, 1, 60, 20, (0, 5, 0, 10)),
        (gd.RELATIVE, 0, 1, 40, 20, (0, 0, 0, 5)),
        (0, 1, 2, 200, 20, (0, 10, 0, 20)),
    ], 230, 40, (10, 200)),
    ("rem_2col_overflow", [
        (0, 0, 1, 50, 20, (0, 20, 0, 0)),
        (gd.RELATIVE, 0, 1, 50, 20, (0, 0, 0, 0)),
        (0, 1, gd.REMAINDER, 180, 20, (0, 20, 0, 10)),
    ], 210, 40, (20, 180)),
    ("rem_3col_overflow", [
        (0, 0, 1, 40, 20, (0, 0, 0, 0)),
        (gd.RELATIVE, 0, 1, 50, 20, (0, 0, 0, 0)),
        (gd.RELATIVE, 0, 1, 30, 20, (0, 0, 0, 0)),
        (0, 1, gd.REMAINDER, 200, 20, (0, 10, 0, 15)),
    ], 225, 40, (10, 200)),
    ("zero_single_col_rem", [
        (0, 0, gd.REMAINDER, 120, 20, (0, 20, 0, 0)),
        (0, 1, gd.REMAINDER, 180, 20, (0, 10, 0, 15)),
    ], 205, 40, (10, 180)),
    ("ascending_span_order", [
        (0, 0, 1, 30, 20, (0, 0, 0, 0)),
        (gd.RELATIVE, 0, 1, 30, 20, (0, 0, 0, 0)),
        (gd.RELATIVE, 0, 1, 30, 20, (0, 0, 0, 0)),
        (0, 1, 3, 150, 20, (0, 0, 0, 0)),
        (0, 2, 2, 110, 20, (0, 0, 0, 0)),
    ], 150, 60, (0, 110)),
    ("span2_col1_and_span3", [
        (0, 0, 1, 30, 20, (0, 0, 0, 0)),
        (gd.RELATIVE, 0, 1, 30, 20, (0, 0, 0, 0)),
        (gd.RELATIVE, 0, 1, 30, 20, (0, 0, 0, 0)),
        (1, 1, 2, 100, 20, (0, 0, 0, 0)),
        (0, 2, 3, 120, 20, (0, 0, 0, 0)),
    ], 130, 60, (0, 120)),
    ("zero_single_col_gw2", [
        (0, 0, 2, 150, 20, (0, 5, 0, 10)),
        (0, 1, 2, 90, 20, (0, 10, 0, 5)),
    ], 165, 40, (10, 90)),
    ("convolve_like", [
        (0, 0, gd.REMAINDER, 200, 100, (10, 20, 0, 20)),
        (0, 1, 2, 140, 20, (0, 20, 0, 0)),
        (0, 2, 2, 240, 20, (5, 20, 0, 0)),
    ], 260, 155, (20, 240)),
])
def test_arrange_grid_column_growth_matches_jjs_oracle(
    name, specs, expected_w, expected_h, expected_last_x_w
):
    cells = [_FixedCell(*s) for s in specs]
    assert gd.arrange_grid(cells, measure) == (expected_w, expected_h), name
    assert (cells[-1].x, cells[-1].w) == expected_last_x_w, name


def test_arrange_grid_ascending_span_order_places_third_column_at_jjs_x():
    """Verify exact column boundary from ascending span order: col_w=[30, 80, 40], col_x=[0, 30, 110]."""
    cells = [
        _FixedCell(0, 0, 1, 30, 20),
        _FixedCell(gd.RELATIVE, 0, 1, 30, 20),
        _FixedCell(gd.RELATIVE, 0, 1, 30, 20),
        _FixedCell(0, 1, 3, 150, 20),
        _FixedCell(0, 2, 2, 110, 20),
    ]
    assert gd.arrange_grid(cells, measure) == (150, 60)
    assert [c.x for c in cells[:3]] == [0, 30, 110]


def test_ui_generic_dialog_set_ok_label_and_deleted_parent_guard(monkeypatch):
    import threading

    import shiboken6
    from PySide6.QtWidgets import QApplication, QWidget

    from pyfiji.ui import generic_dialog as ui_gd

    _app = QApplication.instance() or QApplication([])

    d = gd.GenericDialog("Replace File?", lambda text, font=None: 7 * len(text))
    d.add_message("File exists.")
    d.set_ok_label("Replace")
    d._add_buttons()
    d.layout()
    dlg = ui_gd.Ij1Dialog(d)
    assert dlg._ok.text() == "Replace"
    dlg._ok.click()
    assert d.was_oked is True
    assert d.was_canceled is False
    dlg.close()
    dlg.deleteLater()

    # Destroyed parent widget must not crash _imagej_screen() or _open().
    parent = QWidget()
    monkeypatch.setattr(ui_gd, "_parent", parent)
    shiboken6.delete(parent)
    assert ui_gd._imagej_screen() is not None

    d2 = gd.GenericDialog("After Delete", lambda text, font=None: 7 * len(text))
    d2.add_message("Safe.")
    d2._add_buttons()
    d2.layout()
    box = {"done": threading.Event()}
    monkeypatch.setattr(ui_gd, "run_modal", lambda _dlg: None)
    monkeypatch.setattr(ui_gd, "place", lambda _dlg, _gd: None)
    ui_gd._open((d2, box))
    assert box["done"].is_set()
