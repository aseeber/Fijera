"""`Analyze ▸ Tools ▸ Calibration Bar...` — [#354](https://github.com/aseeber/PyFiji/issues/354).

Three kinds of evidence, and none of them is a reading somebody typed:

* **the committed cell** (`docs/wayfinder/command-effects.tsv:372`), which is what the row
  does: a macro click flattens the bar onto a new RGB image and leaves the original carrying
  the overlay's calibration-bar flag;
* **the pinned 1.54p tree**, which is where every finding is — §2 asserts each of them out of
  `build/ij1src` rather than restating it in prose, including three **absences**;
* **`font_advances.txt`**, which is the whole of the geometry: §1 derives both measured
  specimens' `win_width` and label boxes from the shipped advance table and nothing else.

`build/ij1src` is gitignored, so the tree-reading tests **skip** rather than pass when it is
not unpacked — `tests/test_compiler_rows.py`'s `needs_tree` idiom, and for its reason.

**No Fiji was launched and no `jjs` was run.** This row needed no purpose-built reference:
the measured cell is already committed, the geometry is arithmetic over a table that is
already committed, and the findings are statements in a tree that is already pinned.
"""
from __future__ import annotations

import pathlib
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import calibration_bar as cb                         # noqa: E402
from pyfiji.ij1 import executer, fonts, generic_dialog, roi_decoder  # noqa: E402
from pyfiji.ij1 import ij as ij_module, macro                        # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                          # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

needs_tree = pytest.mark.skipif(not IJ1.exists(),
                                reason="build/ij1src is not unpacked")

#: The one label this ticket owns, as `IJ_Props.txt`'s `tools07` spells it.
LABEL = "Calibration Bar..."
PATH = "Analyze > Tools > " + LABEL

#: The mechanism the refusal names. **It was `GenericDialog.addCheckboxGroup` until
#: [#378](https://github.com/aseeber/PyFiji/issues/378)**, which built that widget for
#: `Analyze ▸ Tools ▸ Scale Bar...` and retired the name. The filing was re-measured
#: rather than re-pointed — §4 lays the dialog out and it fits — so this row moved down
#: its own class to `run:132` instead of sideways onto the layout pass the three other
#: rows at that widget went to. Declared since #288 and not a new name either.
#: **Re-filed a THIRD time by [#526](https://github.com/aseeber/PyFiji/issues/526)**, and
#: the first of the three with pixels under it: that ticket built `ImagePlus.flatten`, so
#: `:132` runs and what stops the row is one element kind of the overlay `:125` installed.
#: `updateColorBar` hangs a `TextRoi` per label at `:371`, and
#: `docs/wayfinder/flatten-reference.tsv` measures `drawString` under `KEY_ANTIALIASING` ON
#: at 32 distinct colours against 2 with it off. The bar's rectangles (`:247`, `:318`) and
#: its horizontal `Line` (`:310`) are all reproducible; the labels are not.
#:
#: **Re-filed a FOURTH time by [#629](https://github.com/aseeber/PyFiji/issues/629)**, and
#: this one is a filing the row kept rather than a wall it reached: that ticket measured the
#: coverage into `src/pyfiji/ij1/glyph_pixels_grey.txt`, and `ImagePlus.flatten` over this
#: row's own 136-element overlay then returned a **digest** instead of raising — five
#: `TextRoi`s down `roi.draw_roi`'s RECTANGLE arm, drawing their boxes, because ADR 0007
#: section 6 makes a `Roi` one class with a subtype and `ImageCanvas.java:418-419`'s fork
#: into `TextRoi.drawText` had nowhere to land. So the rasterisation #526 priced is paid and
#: four fifths of the statement the row waits on — the font, the justification, the
#: background fill, the `getAngle` rotation — was never about antialiasing at all.
MECHANISM = "ij.gui.TextRoi.drawText"

EFFECTS = {r["label"]: r for r in cs.effects()}


def source(*parts):
    return (IJ1.joinpath(*parts)).read_text(encoding="utf-8", errors="replace")


def lines_of(*parts):
    """The file as a 1-based list, so an index is a citation."""
    return [None] + source(*parts).split("\n")


BAR = ("plugin", "CalibrationBar.java")


# ---------------------------------------------------------------------------
# §0  The row, and where it lands
# ---------------------------------------------------------------------------

def test_the_row_is_declared_as_a_gap_and_not_as_a_built_row():
    """`MENU_GAPS`, no `MENU_ROWS` and no `MENU_COMMAND` — #141's rule.

    A label in `MENU_ROWS` with a reachable `NotTranscribed` is a row whose *measured* arm
    runs, and this row's measured arm is the flatten at `CalibrationBar.java:132`.
    """
    assert cb.MENU_GAPS == {LABEL: cb.NOT_TRANSCRIBED}
    assert not hasattr(cb, "MENU_ROWS")
    assert not hasattr(cb, "MENU_COMMAND")
    assert "MENU_GAPS" in executer.ROW_DECLARATIONS


def test_the_sentence_names_exactly_one_declared_mechanism():
    """`command_survey.mechanism_named` must pick one, and it must be the declared one.

    The path is also `an unmeasured Java2D advance`'s, which is named in the module
    docstring rather than in the sentence for this reason: two matches is red whichever one
    `mechanism_named` returns. `addCheckboxGroup` is no longer a name at all — #378 retired
    it — so the sentence could not collide with it even if it spelled it.
    """
    assert cs.mechanism_named(cb.NOT_TRANSCRIBED) == MECHANISM
    matched = [name for name, pattern in cs.MECHANISM_NAMES
               if re.search(pattern, cb.NOT_TRANSCRIBED)]
    assert matched == [MECHANISM]


def test_the_macro_fork_census_had_already_named_this_widget():
    """`docs/wayfinder/macro-fork.tsv:372` names the same statement this refuses at.

    The census was taken before any of this was built, so the agreement is a check on the
    reading rather than a restatement of it.
    """
    fork = {r["label"]: r for r in cs.read_tsv("macro-fork.tsv")}
    row = fork[LABEL]
    assert "checkbox-group" in row["families"]
    assert "CalibrationBar.showDialog:196" in row["sites"]


# ---------------------------------------------------------------------------
# §1  The geometry of both measured specimens, from font_advances.txt
# ---------------------------------------------------------------------------
#
# `docs/wayfinder/recorded-macros.tsv:175-176` is the click, identical on both arms:
#
#     run("Calibration Bar...", "location=[Upper Right] fill=White label=Black
#          number=5 decimal=0 font=12 zoom=1");
#
# so `IJ.isMacro()` is true, `run:107-114` forces the nine fields, and the option string
# carries no `bold`, `overlay` or `unit` keyword — all three checkboxes false.

def specimen_a():
    """`img=64x64x17:8bit`, `command-effects.a.tsv:372`'s precondition.

    One slice is enough: `drawBarAsOverlay` reads the current processor only, so the
    other sixteen cannot reach any number here. The pixel values are arbitrary for the
    same reason — an 8-bit processor's range is `0..255` whatever its pixels
    (`ByteProcessor.java:20`), which is `image_processor.Plane.range`'s own note.
    """
    return ImagePlus("s.tif",
                     (np.arange(64 * 64) % 256).astype(np.uint8)
                     .reshape(1, 1, 1, 64, 64))


def specimen_b():
    """`img=96x64x16:16bit` with `img.dmin=60000; img.dmax=65535`, from `.b.tsv:372`.

    The display range is the specimen and not the data: the cell records it moving to
    `0>255` only because the *flattened RGB result* has that range, and the source's is
    what `command-effects.b.tsv`'s delta reports it leaving.
    """
    pixels = np.full((1, 1, 1, 64, 96), 60000, dtype=np.uint16)
    pixels[0, 0, 0, 0, 0] = 65535
    imp = ImagePlus("s.tif", pixels)
    imp.set_display_range(60000, 65535)
    return imp


def macro_bar(imp):
    """A `CalibrationBar` in the state `run:102-114` leaves it in, for `Upper Right`."""
    bar = cb.CalibrationBar()
    bar.flatten = True                                          # :107
    bar.fill_color = cb.COLORS[0]                               # :108
    bar.text_color = cb.COLORS[3]                               # :109
    bar.location = cb.LOCATIONS[cb.UPPER_RIGHT]                 # :110
    bar.zoom = 1                                                # :111
    bar.num_labels = 5                                          # :112
    bar.font_size = 12                                          # :113
    bar.decimal_places = 0                                      # :114
    bar.imp = imp
    bar.inset_pad = max(4, (imp.width + imp.height) // 100)     # :102-104
    bar.cal = imp.calibration
    return bar


@pytest.mark.parametrize("build,labels,width,x", [
    (specimen_a, ["0 ", "64 ", "128 ", "191 ", "255 "], 61, -1),
    (specimen_b, ["60000 ", "61384 ", "62768 ", "64151 ", "65535 "], 75, 17),
])
def test_the_upper_right_geometry_of_both_measured_specimens(build, labels, width, x):
    """`win_width` and the x it decides, derived rather than recorded.

    `win_width = (int)(XMARGIN*zoom) + 5 + (int)(BAR_THICKNESS*zoom) + maxTextWidth
    + (int)((XMARGIN/2)*zoom)` (`:242`), and at `zoom=1` that is `32 + maxTextWidth`.
    `XMARGIN/2` is **integer** division in ij1 because both operands are `int`, which is
    why the last term is 5 and not 5.0.

    **The 8-bit specimen's x is negative**, and that is the derivation's own answer rather
    than an error: 61 pixels of bar plus a 4-pixel inset do not fit in a 64-pixel image, so
    `imp.getWidth()-insetPad-win_width` is -1 and the box's left column is off the image.
    """
    imp = build()
    bar = macro_bar(imp)
    texts = []
    measured = cb.string_width

    def spy(text, size, style="PLAIN", family="SansSerif"):
        texts.append(text)
        return measured(text, size, style, family)

    cb.string_width = spy
    try:
        bar.calculate_width()                                   # :169
    finally:
        cb.string_width = measured
    assert texts == labels
    assert bar.win_width == width
    assert imp.width - bar.inset_pad - bar.win_width == x        # :170


def test_the_label_widths_are_the_advance_table_and_nothing_else():
    """`FontMetrics.stringWidth` over `font_advances.txt`, SansSerif PLAIN 12.

    Arial's digits are **tabular** — every one of the ten advances 7 at this size — which is
    what makes the five labels of the 8-bit specimen 10, 17, 24, 24, 24 and what keeps the
    `+5` defect below out of both measured cells.
    """
    first, table = fonts.advances(12, "PLAIN", "SansSerif")
    digits = {table[ord(d) - first] for d in "0123456789"}
    assert digits == {7}
    assert table[ord(" ") - first] == 3
    assert [cb.string_width(s, 12) for s in ("0 ", "64 ", "128 ", "191 ", "255 ")] \
        == [10, 17, 24, 24, 24]


def test_the_overlay_is_one_box_one_ramp_one_outline_and_five_labels():
    """135 ROIs, all named `|CB|`, on both specimens.

    1 fill box (`:247`) + `BAR_LENGTH*zoom` ramp lines (`:305-314`) + 1 bar outline
    (`:318-321`) + `numLabels` text ROIs (`:371-373`). The box outline at `:259` adds
    nothing, because `boxOutlineColor` is `colors[8]` and has no writer.
    """
    for build in (specimen_a, specimen_b):
        imp = build()
        bar = macro_bar(imp)
        bar.calculate_width()
        overlay = bar.draw_bar_as_overlay(
            imp, imp.width - bar.inset_pad - bar.win_width, bar.inset_pad)
        assert len(overlay) == 1 + 128 + 1 + 5
        assert {r.name for r in overlay} == {cb.CALIBRATION_BAR}
        assert sum(1 for r in overlay if r.subtype == roi_decoder.SUBTYPE_TEXT) == 5
        box = overlay[0]
        assert (box.x, box.y, box.width, box.height) == \
            (imp.width - bar.inset_pad - bar.win_width, bar.inset_pad,
             bar.win_width, cb.box_height(1))


def test_the_bottom_label_hangs_below_the_box_it_is_drawn_on():
    """The lowest label's box ends past the fill box's bottom edge, on the measured cell.

    `addText:371` places the label at `yLabel + fontHeight/2` where `yLabel` is already the
    bar's bottom row (`:349`, `i==0`), so half a line of text is below the bar — and the
    fill box stops `YMARGIN*zoom` below the bar, which at `zoom=1` is 10 against a font
    height of 16. Derived here rather than asserted as a constant so the relation is what
    fails if either term moves.
    """
    imp = specimen_a()
    bar = macro_bar(imp)
    bar.calculate_width()
    overlay = bar.draw_bar_as_overlay(
        imp, imp.width - bar.inset_pad - bar.win_width, bar.inset_pad)
    box = overlay[0]
    labels = [r for r in overlay if r.subtype == roi_decoder.SUBTYPE_TEXT]
    lowest = max(labels, key=lambda r: r.y)
    assert bar.font_height == 16
    assert lowest.y + lowest.height > box.y + box.height


def test_the_whole_bar_is_taller_than_either_measured_specimen():
    """148 px of box on two images 64 px tall — the measured cell is mostly clipped bar."""
    assert cb.box_height(1) == 2 * cb.YMARGIN + cb.BAR_LENGTH == 148
    for build in (specimen_a, specimen_b):
        assert build().height < cb.box_height(1)


# ---------------------------------------------------------------------------
# §1b  The ramp's top row, and the accumulator's pad
# ---------------------------------------------------------------------------

def test_the_ramp_never_reaches_the_entry_the_top_label_maps_to():
    """`:306`'s divisor is the length where the last index is length-1.

    At `zoom=1` over a 256-entry table the step is 2, so the top row is entry **254** while
    the top label's value maps to 255. The bottom row is exactly `start`, so the error is at
    one end only.
    """
    span = cb.BAR_LENGTH * 1
    top = cb.java_round((span - 1) * 256.0 / span)
    bottom = cb.java_round(0 * 256.0 / span)
    assert (bottom, top) == (0, 254)


def test_a_narrow_eight_bit_range_is_sampled_above_its_own_maximum():
    """`:307-308` clamps against `mapSize` and not against `max`.

    With `min=100, max=110` the ramp's top index is 111 — one past the display maximum the
    top label prints, and nowhere near `mapSize`, so no clamp fires.
    """
    colors = float(110 - 100 + 1)
    span = cb.BAR_LENGTH * 1
    assert 100 + cb.java_round((span - 1) * colors / span) == 111


def test_the_width_accumulator_compares_a_raw_width_against_a_padded_one():
    """`addText:376-377`, and the defect neither measured specimen reaches.

    `maxLength` holds `width + 5` and `:376` tests the next raw width against it, so a label
    wider than the running maximum by 1 to 5 pixels is dropped.
    """
    assert cb.max_text_width([10, 17, 24, 24, 24]) == 29 == max([10, 17, 24, 24, 24]) + 5
    assert cb.max_text_width([50, 53]) == 55
    assert max([50, 53]) + 5 == 58
    assert cb.max_text_width([]) == 0


# ---------------------------------------------------------------------------
# §2  The findings, out of the pinned tree
# ---------------------------------------------------------------------------

@needs_tree
def test_the_histogram_is_written_once_and_read_never():
    """`histogram` (`:63`) has exactly two sites in the file: the declaration and `:234`."""
    hits = [n for n, line in enumerate(lines_of(*BAR))
            if line is not None and "histogram" in line]
    assert hits == [63, 234]


@needs_tree
def test_the_statistics_reach_two_locals_and_the_two_locals_reach_nothing():
    """`stats` has four readers and all four are dead ends.

    `:61` declares it, `:231` writes it, and the three reads are `:234` — into `histogram`,
    which the test above shows nothing reads — and `:330-331`, into `hmin` and `hmax`. The
    third grep is an **absence**: neither local appears again. That is the one a prose
    paragraph could not keep true.

    The boundaries exclude `ImageStatistics` and `getStatistics`.
    """
    body = lines_of(*BAR)
    stats = [n for n, line in enumerate(body)
             if line is not None and re.search(r"(?<![A-Za-z])stats(?![A-Za-z])", line)]
    assert stats == [61, 231, 234, 330, 331]
    for name in ("hmin", "hmax"):
        sites = [n for n, line in enumerate(body)
                 if line is not None and re.search(rf"\b{name}\b", line)]
        assert sites == [330 if name == "hmin" else 331], name


@needs_tree
def test_what_the_two_dead_locals_would_have_held_is_not_what_the_labels_hold():
    """`histMin`/`histMax` are the type's extent on 8-bit and the data's on 16-bit.

    `ByteStatistics.java:84-85` ends `getRawStatistics` with the literals; `ShortStatistics`
    `:43-44` takes them off `getRawMinAndMax`. Neither is `ipOrig.getMin()/getMax()`, which
    is what `addText:355-356` reads instead.
    """
    byte_stats = lines_of("process", "ByteStatistics.java")
    assert "histMin = 0.0;" in byte_stats[84]
    assert "histMax = 255.0;" in byte_stats[85]
    short_stats = lines_of("process", "ShortStatistics.java")
    assert "histMin = min;" in short_stats[43]
    assert "histMax = max;" in short_stats[44]
    bar = lines_of(*BAR)
    assert "ipOrig.getMin()" in bar[355]
    assert "ipOrig.getMax()" in bar[356]


@needs_tree
def test_twelve_more_declarations_have_no_reader():
    """The field block's dead half, one grep each.

    `value` is excluded and named instead: `:441`'s `String value` is a **local** of
    `LiveDialog.textValueChanged` shadowing the `Label value` field, so the field looks alive
    to a plain search and is not.
    """
    body = lines_of(*BAR)
    dead = {
        "BOX_PAD": 31, "img": 64, "setup": 65, "redraw": 65, "insert": 65,
        "unInsert": 65, "locGroup": 67, "newMaxCount": 69, "logScale": 70,
        "userPadding": 72, "backupPixels": 75, "byteStorage": 76,
    }
    for name, declared_at in dead.items():
        sites = [n for n, line in enumerate(body)
                 if line is not None and re.search(rf"(?<![A-Za-z]){name}(?![A-Za-z])", line)]
        assert sites == [declared_at], (name, sites)


@needs_tree
def test_get_font_height_has_no_caller_and_disagrees_with_the_live_path():
    """`getFontHeight` (`:386-391`) is called nowhere, and it is not a copy of `addText`'s.

    `addText:338-339` floors the size at 9 and `getFontHeight:388` does not, so the two
    build different faces below `fontSize == 9`.
    """
    body = lines_of(*BAR)
    sites = [n for n, line in enumerate(body)
             if line is not None and "getFontHeight" in line]
    assert sites == [386]
    assert "fontSize<9" in body[338]
    assert "fontSize<9" not in body[388]
    # the same divergence as a value, on this side
    bar = cb.CalibrationBar()
    bar.font_size, bar.zoom, bar.bold_text = 8, 1, False
    assert bar.get_font_height() == fonts.java_font_metrics(8)[3]
    assert fonts.java_font_metrics(9)[3] != fonts.java_font_metrics(8)[3]


@needs_tree
def test_the_calibration_bar_flag_has_three_writers_and_one_reader():
    """`Overlay.isCalibrationBar` — every site in the 1.54p tree.

    Three writers, all in this file; one reader outside `Overlay.java`, and it is
    `ContrastAdjuster.java:1123`, above the `switch` that answers every Brightness/Contrast
    action.
    """
    writers = []
    readers = []
    for path in sorted(IJ1.rglob("*.java")):
        text = path.read_text(encoding="utf-8", errors="replace")
        rel = path.relative_to(IJ1).as_posix()
        for n, line in enumerate(text.split("\n"), start=1):
            if "setIsCalibrationBar" in line:
                writers.append((rel, n))
            elif "isCalibrationBar()" in line:
                readers.append((rel, n))
    assert writers == [("gui/Overlay.java", 327),
                       ("gui/Overlay.java", 435),
                       ("plugin/CalibrationBar.java", 120),
                       ("plugin/CalibrationBar.java", 139),
                       ("plugin/CalibrationBar.java", 260)]
    assert readers == [("gui/Overlay.java", 439),
                       ("plugin/frame/ContrastAdjuster.java", 1123)]
    ca = lines_of("plugin", "frame", "ContrastAdjuster.java")
    assert "IJ.beep();" in ca[1124]
    assert 'IJ.showStatus("Has calibration bar");' in ca[1125]
    assert "return;" in ca[1126]


@needs_tree
def test_the_arm_every_macro_takes_removes_the_rois_and_leaves_the_flag():
    """`run:153` against `:119-120` and `:138-139`.

    Cancel clears the flag; `Separate Image` clears the flag; the OK-and-flatten arm removes
    the bar's ROIs at `:153` and clears nothing. `run:106-107` forces `flatten` true for
    every macro, so `:153` is the arm the measured cell takes.
    """
    body = lines_of(*BAR)
    assert "overlay.remove(CALIBRATION_BAR);" in body[119]
    assert "overlay.setIsCalibrationBar(false);" in body[120]
    assert "overlay.setIsCalibrationBar(false);" in body[139]
    assert "overlay.remove(CALIBRATION_BAR);" in body[153]
    # the absence: nothing between :140 and :158 clears it again
    assert not any("setIsCalibrationBar" in line for line in body[140:159])
    assert "IJ.isMacro()" in body[106]
    assert "flatten = true;" in body[107]


@needs_tree
def test_an_emptied_overlay_is_still_a_non_null_one():
    """`ImagePlus.getOverlay` returns the field, so `:153` cannot make the guard false.

    `ContrastAdjuster:1123`'s first conjunct is `imp.getOverlay()!=null`, and `Overlay.remove
    (String)` removes list entries rather than the overlay, so the stranded flag is reachable.
    """
    imp_src = lines_of("ImagePlus.java")
    assert "public Overlay getOverlay() {" in imp_src[3413]
    assert imp_src[3414].strip() == "return overlay;"
    ov = lines_of("gui", "Overlay.java")
    assert "public void remove(String name) {" in ov[82]
    assert not any("null" in line and "list" in line for line in ov[83:89])


@needs_tree
def test_one_placement_of_six_scales_the_inset_by_the_zoom():
    """`updateColorBar:161-182` — `insetPad*zoom` has exactly one site, and it is `:172`."""
    body = lines_of(*BAR)
    scaled = [n for n, line in enumerate(body)
              if line is not None and "insetPad*zoom" in line]
    assert scaled == [172]
    spends = [n for n, line in enumerate(body[:183])
              if line is not None and "insetPad" in line]
    assert spends == [85, 102, 103, 104, 167, 170, 172, 175, 176, 179]


def test_the_two_lower_placements_disagree_whenever_the_zoom_is_not_one():
    """The asymmetry as a value, and its reach from `run:100-101`.

    A canvas at half magnification gives `zoom == 2` before the dialog opens, so a
    1024x1024 image puts `Lower Left` 40 px above the bottom edge and `Lower Right` 20.
    """
    inset_pad = (1024 + 1024) // 100
    assert inset_pad == 20
    assert cb.bottom_inset(cb.LOCATIONS[cb.LOWER_LEFT], inset_pad, 2.0) == 40
    assert cb.bottom_inset(cb.LOCATIONS[cb.LOWER_RIGHT], inset_pad, 2.0) == 20
    for zoom in (1, 1.0):
        assert (cb.bottom_inset(cb.LOCATIONS[cb.LOWER_LEFT], inset_pad, zoom)
                == cb.bottom_inset(cb.LOCATIONS[cb.LOWER_RIGHT], inset_pad, zoom))
    with pytest.raises(ValueError):
        cb.bottom_inset(cb.LOCATIONS[cb.UPPER_RIGHT], 4, 2.0)


@needs_tree
def test_the_width_is_measured_before_the_precision_sentinel_is_replaced():
    """`:241` measures and `:253-254` then changes the format `:258` draws with."""
    body = lines_of(*BAR)
    assert "int maxTextWidth = addText(null, 0, 0);" in body[241]
    assert "if (decimalPlaces == -1)" in body[253]
    assert "decimalPlaces = Analyzer.getPrecision();" in body[254]
    assert "addText(overlay, x + (int)(BAR_THICKNESS*zoom), y);" in body[258]


@needs_tree
def test_the_refusal_is_at_the_statement_the_docstring_names():
    """`run:132` is `imp.flatten()`, and `:127` is the gate that decides whether it runs.

    `:196`'s `addCheckboxGroup` is still asserted, because the thirty statements between the
    two are what #378 paid for and a tree that moved one of them should say so. `:149` is the
    `Separate Image` arm's second call to the same method, which is why nothing under `:127`
    can be reached without it.
    """
    body = lines_of(*BAR)
    assert "gd.addCheckboxGroup(2, 2, labels, states);" in body[196]
    assert "gd.setInsets(10, 30, 0);" in body[195]
    assert "gd.showDialog();" in body[200]
    assert "return true;" in body[224]
    assert "if (flatten || separate) {" in body[127]
    assert "imp2 = imp.flatten();" in body[132]
    assert "impSep = impSep.flatten();" in body[149]


# ---------------------------------------------------------------------------
# §3  The pieces, on their own
# ---------------------------------------------------------------------------

def test_an_unknown_colour_is_white_and_only_None_is_none():
    """`getColor:393-412` has no `else`, and `c` is initialised to white at `:394`."""
    assert cb.get_color("White") == (255, 255, 255)
    assert cb.get_color("Black") == (0, 0, 0)
    assert cb.get_color("None") is None
    assert cb.get_color("Chartreuse") == (255, 255, 255)
    assert len(cb.AWT_COLORS) == len(cb.COLORS) == 9


def test_a_none_label_colour_drops_the_text_term_from_the_width():
    """`addText:328-329` returns 0, so `win_width` is the five constants and nothing else."""
    imp = specimen_a()
    bar = macro_bar(imp)
    bar.text_color = cb.COLORS[8]
    bar.calculate_width()
    assert bar.win_width == 10 + 5 + 12 + 0 + 5


def test_the_box_height_floors_the_margin_before_doubling_it():
    """`(int)(WIN_HEIGHT*zoom + 2*(int)(YMARGIN*zoom))` — two truncations, nested."""
    assert cb.box_height(1) == 148
    # 1.5 is the zoom where the two spellings agree, because `YMARGIN*1.5` is whole.
    assert cb.box_height(1.5) == int(128 * 1.5 + 2 * 15) == int(128 * 1.5 + 2 * 10 * 1.5)
    # 1.05 is where they do not: the margin is 10.5 and the inner cast takes it to 10.
    assert cb.box_height(1.05) == int(128 * 1.05 + 2 * 10) == 154
    assert int(128 * 1.05 + 2 * (10 * 1.05)) == 155


def test_the_live_dialogs_four_guards_are_not_the_same_guard():
    """`:452`, `:460`, `:470` and `:481` — three integers and a double, and one prefix."""
    assert cb.live_dialog_refresh("num_labels", "0") is None          # :452-453
    assert cb.live_dialog_refresh("num_labels", "1") == ("num_labels", 1)
    assert cb.live_dialog_refresh("decimal_places", "0") == ("decimal_places", 0)   # :460
    assert cb.live_dialog_refresh("decimal_places", "-1") is None
    assert cb.live_dialog_refresh("font_size", "0") is None           # :470-471
    # `:480` is `getValue("0" + value)`, the one field that can read a bare `.5`
    assert cb.live_dialog_refresh("zoom", ".5") == ("zoom", 0.5)
    assert cb.live_dialog_refresh("font_size", ".5") is None
    assert cb.live_dialog_refresh("zoom", "0") is None                # :481-482
    assert cb.live_dialog_refresh("zoom", "") is None                 # :443-444
    with pytest.raises(ValueError):
        cb.live_dialog_refresh("fill_color", "White")


def test_java_division_answers_an_infinity_where_python_would_raise():
    """`addText:361` divides by `numLabels-1`, and the dialog admits `numLabels == 1`."""
    assert cb.java_div(1.0, 0) == float("inf")
    assert cb.java_div(-1.0, 0) == float("-inf")
    assert np.isnan(cb.java_div(0.0, 0))
    assert cb.java_div(10.0, 4) == 2.5


def test_a_single_label_prints_the_infinity_rather_than_raising():
    """The whole point of `java_div`: `numLabels == 1` is reachable from a macro."""
    imp = specimen_a()
    bar = macro_bar(imp)
    bar.num_labels = 1
    bar.calculate_width()
    assert bar.win_width > 32


def test_add_named_and_remove_named_are_the_overlay_methods():
    """`Overlay.add(Roi,String)` `:43-46` and `Overlay.remove(String)` `:81-88`."""
    from pyfiji.ij1 import roi as roi_module
    overlay = []
    a = roi_module.Roi(0, 0, 1, 1)
    b = roi_module.Roi(1, 1, 1, 1)
    cb.add_named(overlay, a, cb.CALIBRATION_BAR)
    cb.add_named(overlay, b, "mine")
    assert a.name == cb.CALIBRATION_BAR
    cb.remove_named(overlay, cb.CALIBRATION_BAR)
    assert overlay == [b]
    cb.remove_named(overlay, None)                              # :83
    assert overlay == [b]


def test_the_eight_bit_colour_model_is_the_stretch_read_backwards():
    """`getCurrentColorModel` over `min..max` recovers the base palette.

    `ByteProcessor.setMinAndMax` maps `min..max` onto the base table's full extent, and
    `addVerticalColorBar:297-303` then indexes the result from `min`. The two compose.
    """
    imp = specimen_a()
    imp.set_display_range(40, 200)
    cm = cb.current_color_model(imp)
    base = imp.color_model.palette
    assert cm.shape == base.shape
    assert tuple(cm[40]) == tuple(base[0])
    assert tuple(cm[200]) == tuple(base[255])


def test_the_sixteen_bit_colour_model_is_the_palette_unchanged():
    """`ShortProcessor.setMinAndMax` does not touch the model — `:283-293`'s assumption."""
    imp = specimen_b()
    assert np.array_equal(cb.current_color_model(imp), imp.color_model.palette)


def test_string_width_is_the_rounded_sum_and_not_the_bounds_double():
    """`FontMetrics.stringWidth` `(int)(0.5 + width)` against `TextRoi.stringWidth`."""
    assert cb.string_width("255 ", 12) == int(0.5 + fonts.java_string_bounds_width("255 ", 12))
    assert cb.string_width("255 ", 33) is None                  # no measured row at 33
    assert fonts.advances(33, "PLAIN", "SansSerif") is None


def test_the_statics_are_the_nine_remembered_fields_and_show_unit_is_not_among_them():
    """`:38-46`, and `showUnit` (`:74`) is an instance field with no static behind it."""
    cb.reset_statics()
    assert set(cb.STATICS) == {
        "s_fill_color", "s_text_color", "s_location", "s_zoom", "s_num_labels",
        "s_font_size", "s_decimal_places", "s_flatten", "s_bold_text"}
    assert "s_show_unit" not in cb.STATICS
    bar = cb.CalibrationBar()
    assert bar.show_unit is False
    assert bar.location == cb.LOCATIONS[cb.UPPER_RIGHT]
    cb.STATICS["s_num_labels"] = 9
    assert cb.CalibrationBar().num_labels == 9
    cb.reset_statics()
    assert cb.CalibrationBar().num_labels == 5


def test_stats_is_dead_names_the_three():
    assert cb.stats_is_dead() == ("histogram", "hmin", "hmax")


# ---------------------------------------------------------------------------
# §4  The refusal itself
# ---------------------------------------------------------------------------

#: `docs/wayfinder/recorded-macros.tsv:175-176`, the option string the measured cell was
#: driven with. Used verbatim rather than simplified: `:106-114`'s nine overwrites are what
#: put the row on the flatten arm, and they only happen because this string makes
#: `IJ.isMacro()` true.
RECORDED_OPTIONS = ("location=[Upper Right] fill=White label=Black number=5 "
                    "decimal=0 font=12 zoom=1")


def _real(text):
    """ij1's own measured advances at `Dialog 12`, `test_profiler.real`'s function.

    `show_dialog` reaches `gd.showDialog()` at `:200` now that the widget above it is built,
    and `GenericDialog.layout` will not guess a font. The measurer is this row's **evidence**
    and not a fixture detail: `tests/test_profiler.py` lays this dialog out under `real` and
    under `crude` and it fits under both, which is why the refusal moved down this class
    rather than sideways onto `GridBagLayout's column-growth pass` beside the three rows that
    still overflow.
    """
    return fonts.java_string_bounds_width(text, 12)


@pytest.fixture
def measured():
    """Install `_real`, and a listener that answers OK, for the duration."""
    previous, listener = generic_dialog.measurer, generic_dialog.show_listener
    generic_dialog.measurer = lambda: _real
    generic_dialog.show_listener = lambda gd: None
    try:
        yield
    finally:
        generic_dialog.measurer = previous
        generic_dialog.show_listener = listener


@pytest.fixture
def driven():
    """Both halves of the door `tools/command_effects.js` drove the committed cell through.

    `IJ.run(command, options)` does two things and this row reads both: it sets the options
    for the calling thread, which is what `GenericDialog`'s macro arm answers from, **and**
    it sets `macroRunning` (`IJ.java:324`), which is the only thing `IJ.isMacro()` reads
    here — `ij1/ij.py`'s note on the permanently-false second disjunct. Setting the options
    alone leaves `:106` and `:213` on the click's arm, so a fixture that did would drive a
    dialog nobody can reach and assert the wrong nine statics.
    """
    macro.set_options(RECORDED_OPTIONS, macro.threading.current_thread())
    ij_module.IJ.set_macro_running(True)
    try:
        yield
    finally:
        ij_module.IJ.set_macro_running(False)
        macro.set_options(None, macro.threading.current_thread())


def test_show_dialog_lays_the_whole_dialog_out_and_returns_without_refusing(measured):
    """`:185-224` runs end to end — the statement this row used to stop at is `:196`.

    That the method *returns* is the whole measurement behind the refusal having moved:
    there is nothing left in it to stop on.
    """
    bar = macro_bar(specimen_a())
    assert bar.show_dialog() is True


def test_the_nine_statics_are_untouched_by_a_macro_and_written_by_a_click(measured, driven):
    """`:213`'s `if (!IJ.isMacro())` guards all nine.

    Asserted now that `show_dialog` reaches them: until the widget was paid this was a claim
    about a method nobody could run to the end. Both arms, because a guard asserted from one
    side is a guard nobody has tested.
    """
    cb.reset_statics()
    before = dict(cb.STATICS)
    assert macro_bar(specimen_a()).show_dialog() is True
    assert cb.STATICS == before                              # the macro arm writes none

    macro.set_options(None, macro.threading.current_thread())
    ij_module.IJ.set_macro_running(False)
    bar = macro_bar(specimen_a())
    bar.location = cb.LOCATIONS[cb.LOWER_LEFT]
    assert bar.show_dialog() is True
    assert cb.STATICS["s_location"] == cb.LOCATIONS[cb.LOWER_LEFT]


def test_run_reaches_the_flatten_and_stops_there(measured, driven):
    """`:89-131` runs, including `:105`'s and `:125`'s two `updateColorBar` calls.

    The macro arm is the one with evidence behind it: `:106-107` forces `flatten = true`, so
    `:127`'s gate opens and `:132` is reached. `docs/wayfinder/command-effects.tsv:372` was
    recorded through exactly this door, which is why the row is filed here.
    """
    imp = specimen_a()
    cb.reset_statics()
    bar = cb.CalibrationBar()
    saved = ij_module.IJ.get_image
    ij_module.IJ.get_image = lambda: imp
    try:
        with pytest.raises(NotTranscribed) as excinfo:
            bar.run("")
    finally:
        ij_module.IJ.get_image = saved
    assert cb.NOT_TRANSCRIBED in str(excinfo.value)
    # ~~`ImagePlus.flatten`~~ — that method is built by
    # [#526](https://github.com/aseeber/PyFiji/issues/526), so `:132` is a call this port
    # makes and the raise moved *inside* it, to the one element kind of the bar's overlay
    # whose rasterisation that ticket measured as blended. Both negatives are kept, because
    # each names a filing this row has had and left: the widget #378 built, and the method
    # #526 built.
    assert MECHANISM in str(excinfo.value)
    assert "ImagePlus.flatten" not in str(excinfo.value)
    assert "addCheckboxGroup" not in str(excinfo.value)
    # And a third negative as of #629: the sentence no longer prices the labels by their
    # colour count, because that table is measured. A sentence still carrying the number
    # would be naming a mechanism this tree has.
    assert "32 distinct colours" not in str(excinfo.value)
    assert bar.flatten is True                               # `:107`, not a default
    assert imp.overlay is not None
    assert bar.win_width == 61


def test_a_click_with_overlay_ticked_falls_past_the_gate_and_finishes(measured):
    """`:127` is `flatten || separate` and the shipped click makes both false.

    This is the arm nobody has a measurement of, and it is asserted rather than described
    because it is what makes `MENU_GAPS` a *choice* here: the row is refused at the door
    while its default arm runs to the end. #378's resolution rules on that explicitly and
    records what would overturn it, so this assertion is the one that has to move if the
    ruling is ever reversed.
    """
    imp = specimen_a()
    cb.reset_statics()
    bar = cb.CalibrationBar()
    assert bar.flatten is False                      # `:45`, so `Overlay` arrives ticked
    bar.location = cb.LOCATIONS[cb.UPPER_RIGHT]
    saved = ij_module.IJ.get_image
    ij_module.IJ.get_image = lambda: imp
    try:
        assert bar.run("") is None
    finally:
        ij_module.IJ.get_image = saved
    assert imp.overlay is not None
    assert len(imp.overlay) == 135
    assert cb.STATICS["s_location"] == cb.LOCATIONS[cb.UPPER_RIGHT]

def test_an_rgb_image_returns_before_anything_is_built():
    """`run:90-93` — and the return is a return, not a refusal."""
    imp = ImagePlus("rgb", np.zeros((1, 1, 1, 8, 8), dtype=np.uint32))
    from pyfiji.ij1 import ij as ij_module
    saved_img, saved_err = ij_module.IJ.get_image, ij_module.IJ.error
    seen = []
    ij_module.IJ.get_image = lambda: imp
    ij_module.IJ.error = lambda title, msg=None: seen.append((title, msg))
    try:
        assert cb.CalibrationBar().run("") is None
    finally:
        ij_module.IJ.get_image, ij_module.IJ.error = saved_img, saved_err
    assert seen == [("Calibration Bar",
                     "RGB and composite images are not supported")]
    assert imp.overlay is None
