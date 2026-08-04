"""PyFiji's side of the `addFileField` reference — build the dialogs, diff every cell.

    "$JRE/bin/jjs.exe" -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar \
        tools/file_field_reference.js
    python tools/file_field_survey.py --compare

`tools/file_field_reference.js` is the oracle; `docs/wayfinder/file-field-reference.tsv`
(the scalars), `-widgets.tsv` (the component trees) and `-env.tsv` are what it writes.
Findings in `docs/wayfinder/file-field.md` (#103).

NO TOOLKIT, ON PURPOSE
======================

This tool imports nothing from `PySide6`, which is the same rule
`tests/test_generic_dialog.py` keeps and for the same reason: the seam between the
transcription and Qt is `measure(text) -> px`, so a comparison that supplied its own
measurer would be able to pass by Qt agreeing with itself. The measurer here is the
reference's own `advance` group — AWT's `FontMetrics` for `Dialog 12` — which makes the
*layout* the thing under test and the advance its input.

That input is checkable from two other directions and both are already done. Qt's
`horizontalAdvance` is measured equal to GDI's at 12 px, and GDI's advances are what the
AWT peers size themselves from — and on the eight strings the reference shares with
`tests/test_generic_dialog.py`'s independently GDI-measured table (`Dir:` 19, `Count:` 36,
`Filter:` 30, `Step:` 28, `Browse` 42, `Start slice:` 57, `Use virtual stack` 90, `0` 7)
the two agree exactly. So a wrong advance would have to be wrong in three places at once.

WHAT THE REFERENCE CANNOT SEE, AND WHY THE FRAME ROWS STOP WHERE THEY DO
=======================================================================

ij1 adds OK/Cancel/Help inside `showDialog` (`GenericDialog.java:1515-1553`), which also
puts the window on screen — so every `frame` row here is a **packed, button-less** dialog
and its height is one row short of a real one's. Deliberate: the button row is already
measured *as shown*, on the Import Image Sequence dialog
(`docs/wayfinder/stackwin-widgets.tsv`, #36), and `tests/test_generic_dialog.py` asserts
it. What #103 added is the *file row*, and packing measures that exactly.

The consequence for `docs/wayfinder/plugin-dialog.md`'s 782 px prototype frame is worked
through in `docs/wayfinder/file-field.md` §5: the 13-parameter dialog's client is
Java-verified here, and the button row that turns it into a frame is Java-verified there.
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pyfiji.ij1 import generic_dialog as gd            # noqa: E402
from pyfiji.ij1 import macro                           # noqa: E402

WAYFINDER = ROOT / "docs" / "wayfinder"
REFERENCE = WAYFINDER / "file-field-reference.tsv"
WIDGETS = WAYFINDER / "file-field-widgets.tsv"

#: `<null>` and `<empty>` rather than a blank cell, because a TSV cannot tell a null from
#: an empty string and here they are different answers: the clamp keys on null
#: (`:362`) and `IJ.addSeparator` keys on length (`IJ.java:1918`).
NULL = "<null>"
EMPTY = "<empty>"


def unshow(cell):
    """The reference's `show()`, read back."""
    if cell == NULL:
        return None
    if cell == EMPTY:
        return ""
    return cell


def show(value):
    """`tools/file_field_reference.js`'s `show`, so both sides spell a null alike."""
    if value is None:
        return NULL
    if len(str(value)) == 0:
        return EMPTY
    return str(value)


def rows(path):
    with path.open(encoding="utf-8", newline="") as fh:
        # `DictReader`, by column **name**. A tab-counting reader is what
        # `tests/test_image_math.py` had to fix once already: the next revision of a
        # reference that adds a column would silently read the one beside it.
        return list(csv.DictReader(fh, delimiter="\t"))


def measurer(reference):
    """`measure(text, font=None) -> px` out of the reference's `advance` group.

    Raises on a string the reference did not record rather than guessing, because a
    guessed advance moves a whole dialog's width for a reason no measurement backs —
    `peer_row_height` refuses the same way and for the same reason.
    """
    table = {unshow(r["arg"]): int(r["columns"])
             for r in reference if r["group"] == "advance"}

    def measure(text, font=None):
        if font is not None and font[1] != gd.DIALOG_FONT_SIZE:
            raise SystemExit(f"no measured advance at {font[1]} px; the reference "
                             "sweeps Dialog 12 only, which is every dialog #103 builds")
        if text not in table:
            raise SystemExit(f"no measured advance for {text!r}; add it to STRINGS in "
                             "tools/file_field_reference.js and re-run the jjs step")
        return table[text]

    return measure


# -- the dialogs, one per `case` in the reference ------------------------------
#: The `mixed` case's choice items, and the only place this survey names a widget's
#: contents rather than taking them from the reference.
CHOICE_ITEMS = ["One", "Two"]


def build(case, measure):
    """One dialog per reference `case`, by the same `add*` calls the script makes.

    Not read out of the reference and fed back: the calls are the input on both sides
    and the cells are the answer, which is what makes the comparison worth anything.
    """
    d = gd.GenericDialog(case, measure)
    if case == "file25":
        d.add_file_field("File:", "C:\\a\\b.tif")
    elif case == "dir25":
        d.add_directory_field("Dir:", "C:\\a\\b.tif")
    elif case == "pair":
        d.add_file_field("File:", "C:\\a\\b.tif")
        d.add_directory_field("Dir:", "C:\\a\\b.tif")
    elif case == "wide":
        d.add_file_field("File:", "y" * 70)
    elif case == "mixed":
        d.add_numeric_field("Count:", 5, 0, 6, "")
        d.add_file_field("File:", "C:\\a\\b.tif")
        d.add_string_field("Filter:", "*.tif", 10)
        d.add_choice("Method:", CHOICE_ITEMS, "One")
        d.add_checkbox("Use virtual stack", False)
        d.add_numeric_field("Step:", 1, 0, 6, "")
        d.add_directory_field("Dir:", "C:\\a\\b")
    elif case == "spotfinder":
        spotfinder(d)
    else:
        raise SystemExit(f"no builder for case {case!r}")
    d.layout()
    return d


def spotfinder(d):
    """smFRET Spot Finder's thirteen parameters, two of them real file fields.

    Labels and defaults are `docs/wayfinder/reference-run.md`'s committed table in
    declaration order, which is what `docs/wayfinder/plugin-dialog.md`'s prototype used —
    so the two frames are comparable and the only thing that changed is the two `File`
    rows.
    """
    d.add_file_field("Image:", "")
    d.add_file_field("Mapping JSON file:", "")
    d.add_numeric_field("Start slice:", 1)
    d.add_numeric_field("End slice:", 30)
    d.add_numeric_field("Spot threshold:", 6.0)
    d.add_numeric_field("Spot tolerance:", 10.0)
    d.add_numeric_field("Spot prominence:", 1.8)
    d.add_numeric_field("Spot sigma:", 2.0)
    d.add_numeric_field("Camera black level:", 0)
    d.add_numeric_field("Camera gain:", 1.0)
    d.add_numeric_field("Spot spacing:", 3)
    d.add_numeric_field("Spot margin:", 4)
    d.add_numeric_field("Edge margin:", 5)


def every_cell(cells, depth=0):
    """Depth-first, which is the order the script's `walk` gave the `idx` column."""
    for cell in cells:
        yield depth, cell
        yield from every_cell(cell.children, depth + 1)


#: `Cell.kind` against `Component.getClass().getName()`. PyFiji has one kind where ij1
#: has two classes — `Button` covers `ij.gui.TrimmedButton`, whose `getPreferredSize`
#: subtracts `IJ.isMacOSX()?10:0` and so subtracts nothing on the pinned branch.
KINDS = {
    "java.awt.Label": "Label",
    "java.awt.Panel": "Panel",
    "java.awt.TextField": "TextField",
    "java.awt.Choice": "Choice",
    "java.awt.Checkbox": "Checkbox",
    "java.awt.Button": "Button",
    "ij.gui.TrimmedButton": "Button",
}


def cell_text(cell):
    """What the script's `walk` recorded in its `text` column, from PyFiji's side."""
    if cell.kind == "Choice":
        return "|".join(cell.items) + f" selected={cell.selected}"
    if cell.kind == "Panel":
        return "-"
    return show(cell.text)


def widgets_by_case():
    by_case = {}
    for row in rows(WIDGETS):
        by_case.setdefault(row["case"], []).append(row)
    return by_case


def widget_pairs(case, want, measure):
    """Every component of one case as `(who, mine, theirs)` triples.

    The box **and** the constraints in one tuple, because a cell that lands right from
    the wrong constraints is the failure a geometry-only comparison misses — it works on
    this dialog and moves on the next one. Shared with `tests/test_file_field.py` for the
    reason `scalar_pair` is.
    """
    d = build(case, measure)
    got = list(every_cell(d.cells))
    top, left, _, _ = d.window_insets()
    if len(got) != len(want):
        yield (f"{case}: cell count", len(got), len(want))
        return
    for row, (depth, cell) in zip(want, got):
        who = f"{case}[{row['idx']}] {row['class']}"
        # Depth-0 bounds are the script's *frame* coordinates; a child's are inside
        # its own panel, which is where PyFiji's already are.
        off = (left, top) if depth == 0 else (0, 0)
        mine = [KINDS[row["class"]], depth, cell.x + off[0], cell.y + off[1],
                cell.w, cell.screen_h, cell_text(cell),
                "-" if cell.columns is None else str(cell.columns)]
        theirs = [KINDS[row["class"]], int(row["depth"]), int(row["x"]),
                  int(row["y"]), int(row["w"]), int(row["h"]), row["text"],
                  row["columns"]]
        if row["gbc"] != "-":
            want_gbc = dict(p.split("=", 1) for p in row["gbc"].split(" "))
            mine += [cell.gridx, cell.gridy, cell.gridwidth, cell.anchor, cell.fill,
                     cell.insets]
            theirs += [int(want_gbc["gridx"]), int(want_gbc["gridy"]),
                       int(want_gbc["gridwidth"]), int(want_gbc["anchor"]),
                       int(want_gbc["fill"]),
                       tuple(int(v) for v in want_gbc["insets"].split(","))]
        yield who, mine, theirs


def compare_widgets(reference, verbose=False):
    """Every component of every case: kind, box, and the constraints at depth 0."""
    measure = measurer(reference)
    agree = disagree = 0
    for case, want in widgets_by_case().items():
        for who, mine, theirs in widget_pairs(case, want, measure):
            if mine == theirs:
                agree += 1
                if verbose:
                    print(f"  ok {who} {mine}")
            else:
                disagree += 1
                print(f"  DISAGREE {who}: {theirs} against {mine}")
    return agree, disagree


def clamp_row(row):
    """A `clamp` or `explicit` row: the field's columns, gridwidth and text."""
    d = gd.GenericDialog("clamp")
    path = unshow(row["arg"])
    if row["group"] == "explicit":
        columns = int(row["arg"])
        path = "C:/a/b.tif"
        tf = (d.add_file_field("Path:", path, columns) if row["door"] == "file"
              else d.add_directory_field("Path:", path, columns))
    else:
        tf = (d.add_file_field("Path:", path) if row["door"] == "file"
              else d.add_directory_field("Path:", path))
    return {"columns": str(tf.columns),
            "gridwidth": str(tf.gridwidth) if row["group"] == "explicit" else "-",
            "text": show(tf.text)}


def macro_row(row):
    """A `macro` row: `show_dialog` under options, then `get_next_string`.

    The whole dialog end to end with no window, which is the branch `showDialog`'s
    `:1509-1512` takes — and the one place a file field is *read* rather than shown.
    """
    default = unshow(row["extra"].split("default=")[1].split(" labels=")[0])
    macro.set_options(row["arg"])
    try:
        d = gd.GenericDialog("macro")
        if row["door"] == "file":
            d.add_file_field("Path:", default)
        else:
            d.add_directory_field("Path:", default)
        d.show_dialog()
        text = d.get_next_string()
        labels = ",".join(sorted(v for v in d.labels.values() if v))
    finally:
        macro.set_options(None)
    return {"text": show(text), "labels": labels}


#: The one reference row this survey records and does not compare, and it is a
#: **declared** divergence rather than an omission: ij1 fills its label table only under
#: a macro or with the Recorder on (`:310`, `:383`), where PyFiji fills it always. The
#: reason is in `_save_label`'s docstring — a table built only under `macro` would be
#: empty exactly when a future `Recorder` arrives to need it. So `labels=<null>` is
#: right for ij1 and wrong for PyFiji on purpose, and the assertion that PyFiji really
#: does diverge here lives in `tests/test_file_field.py` where a divergence belongs.
DECLARED_DIVERGENCE = ("macro", "nomacro")


def scalar_pair(row, measure):
    """One scalar reference row as `(mine, theirs)`, or `None` where it is not compared.

    Shared by `--compare` and `tests/test_file_field.py` so there is one definition of
    what each group's cells mean. The test asserts and this prints; splitting them was
    how the two drifted in an earlier ticket.
    """
    group = row["group"]
    if group == "advance":
        return None                     # the measurer's input, not an answer
    if (group, row["case"]) == DECLARED_DIVERGENCE:
        return None
    if group in ("clamp", "explicit"):
        return clamp_row(row), {"columns": row["columns"],
                                "gridwidth": row["gridwidth"], "text": row["text"]}
    if group == "macro":
        return macro_row(row), {"text": row["text"],
                                "labels": row["extra"].split("labels=")[1].split(" ")[0]}
    if group == "frame":
        d = build(row["case"], measure)
        fw, fh = d.frame_size()
        cw, ch = d.client_size
        return ({"frame_w": str(fw), "frame_h": str(fh),
                 "insets": ",".join(str(v) for v in d.window_insets()),
                 "client": f"{cw}x{ch}"},
                {"frame_w": row["frame_w"], "frame_h": row["frame_h"],
                 "insets": ",".join([row["in_top"], row["in_left"],
                                     row["in_bottom"], row["in_right"]]),
                 "client": row["extra"].split("client=")[1]})
    if group == "listener":
        return listener_row(row), {
            "mode": row["extra"].split("mode=")[1].split(" ")[0],
            "label": row["extra"].split("label=")[1].split(" holdsPanelField=")[0],
            "holdsPanelField": row["extra"].split("holdsPanelField=")[1].split(" ")[0],
            "buttonLabel": row["extra"].split("buttonLabel=")[1].split(" ")[0]}
    raise SystemExit(f"no comparison for group {group!r}")


def compare_scalars(reference, verbose=False):
    """The `clamp`, `explicit`, `macro`, `frame` and `listener` groups."""
    agree = disagree = skipped = 0
    measure = measurer(reference)
    for row in reference:
        who = f"{row['group']} {row['case']} {row['door']}"
        pair = scalar_pair(row, measure)
        if pair is None:
            skipped += 1
            continue
        mine, theirs = pair
        if mine == theirs:
            agree += 1
            if verbose:
                print(f"  ok {who} {mine}")
        else:
            disagree += 1
            print(f"  DISAGREE {who}: {theirs} against {mine}")
    print(f"  {skipped} rows recorded and not compared "
          f"({len(reference) - agree - disagree - skipped} unaccounted for)")
    return agree, disagree


def listener_row(row):
    """A `listener` row: what `Cell.browse` carries and where the button sits.

    ij1's answer came out of a private inner class by reflection; PyFiji's is a tuple on
    the cell, so the columns that can be compared are the ones that mean the same thing
    — the mode, the label it derives a title from, whether the listener's field is the
    panel's own, and the button's text.
    """
    d = gd.GenericDialog("listener")
    label = "Mapping JSON file:"
    tf = (d.add_file_field(label, "C:/a/b.tif") if row["door"] == "file"
          else d.add_directory_field(label, "C:/a/b.tif"))
    panel = d.cells[-1]
    button = panel.children[1]
    return {"mode": button.browse[1], "label": button.browse[0],
            # ij1's listener holds the TextField it was constructed with; PyFiji's
            # `_sibling_field` finds it through the panel, so the comparable claim is
            # that the panel's first child IS the field `add_string_field` returned.
            "holdsPanelField": str(panel.children[0] is tf).lower(),
            "buttonLabel": button.text}


def compare(verbose=False):
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run the jjs step first")
    reference = rows(REFERENCE)
    print(f"{len(reference)} scalar rows, {len(rows(WIDGETS))} component rows")
    sa, sd = compare_scalars(reference, verbose)
    wa, wd = compare_widgets(reference, verbose)
    print(f"scalars: {sa} agree, {sd} disagree")
    print(f"components: {wa} agree, {wd} disagree")
    return 1 if sd or wd else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, row by row")
    ap.add_argument("--verbose", action="store_true",
                    help="print the agreeing rows too")
    args = ap.parse_args(argv)
    if args.compare:
        return compare(args.verbose)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
