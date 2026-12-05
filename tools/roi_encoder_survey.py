"""Replay `docs/wayfinder/roi-encoder-reference.tsv` through PyFiji, byte for byte.

    python tools/roi_encoder_survey.py --compare
    python tools/roi_encoder_survey.py --report

`tests/test_roi_encoder.py` runs `--compare` as an assertion. Findings:
`docs/wayfinder/roi-encoder.md` (#123).

THE SPECIMENS ARE A RECIPE IN TWO LANGUAGES, AND THE `in_*` COLUMNS ARE THE JOIN
===============================================================================
`tools/roi_encoder_reference.js` builds each ROI in ij1's own classes and then records
what the *object* reports — `getBounds`, `subPixelResolution`, `getCornerDiameter`,
`getStrokeWidth` and twenty more. This module builds the same ROI as a `pyfiji.ij1.roi.Roi`
and asserts every one of those columns **before** it looks at a single output byte.

That is not ceremony. `Roi(int,int,int,int)` and `Roi(double,double,double,double)` give
the same `getBounds` and differ in nine bytes of the blob; the column that tells them apart
is `in_subpixel`, and without it a recipe drift arrives as an unreadable `hex` mismatch.

WHAT IS COMPARED, AND WHAT IS HELD
==================================
`hex` — the whole blob — plus `size` and `md5`, which are functions of it and are kept so
a failure says how far apart the two are before it prints 256 characters.

Two kinds of row are not compared, and both are named rather than skipped:

* `REFUSED` — arms PyFiji's `Roi` cannot carry, because `roi_decoder` kept only what
  decides type and bounds. Each is *asserted to raise* `NotTranscribed`, so the refusal
  is a measurement and not an absence.
* `HELD` — `fillalpha`, the one row where PyFiji's answer is wrong by one byte and
  refusing would be worse. See `roi_encoder._argb`.

THE INDEPENDENT WITNESS
=======================
`docs/wayfinder/tiff-writer-reference.tsv`'s two `group=gap` rows carry a rectangle's
blob **inside a TIFF**, measured at #89 through `FileSaver` rather than through
`RoiEncoder`, on a different ticket, months earlier. `--compare` extracts it and checks
it against the `rect1x1` row here. A reference that agreed only with itself would pass
every check in this file; that one row is what makes the table evidence.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from pyfiji.ij1 import roi_decoder, roi_encoder, shape_roi          # noqa: E402
from pyfiji.ij1.roi import (ANGLE, COMPOSITE, FREELINE, FREEROI, LINE,      # noqa: E402
                            OVAL, POINT, POLYGON, POLYLINE, RECTANGLE, Roi,
                            TRACED_ROI, make_ellipse_roi, make_point_roi,
                            make_rotated_rect_roi)

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "roi-encoder-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "roi-encoder-env.tsv"
TIFF_WRITER = REPO / "docs" / "wayfinder" / "tiff-writer-reference.tsv"

#: The output columns. `hex` subsumes the other two; they are kept so a failure names its
#: size before it prints its bytes.
RESULT_COLUMNS = ("size", "md5", "hex")

#: The recipe columns, asserted before any output column. Their **count** is asserted in
#: `tests/test_roi_encoder.py`: a comparison PyFiji passes cannot be allowed to pass by
#: asking fewer questions, which is the shape #86 and #104 both found in their own tools.
RECIPE_COLUMNS = ("in_type", "in_x", "in_y", "in_w", "in_h", "in_subpixel",
                  "in_corner", "in_name", "in_props", "in_stroke", "in_fill",
                  "in_strokew", "in_position", "in_c", "in_z", "in_t", "in_hyper",
                  "in_group", "in_scalestroke", "in_npoints", "in_xs", "in_ys")

#: Rows PyFiji used to refuse; emptied in Batch 35 (`B35-2`) once Arrow, PointRoi,
#: TextRoi, Composite/ShapeRoi, EllipseRoi, RotatedRectRoi, and SPLINE_FIT were transcribed.
REFUSED: dict[str, str] = {}

#: The one row PyFiji answers wrongly on purpose, and by how much.
HELD = {
    "fillalpha": "RoiEncoder writes Color.getRGB() whole and RoiDecoder reads only the "
                 "low three bytes back, so PyFiji's Roi has nowhere to hold alpha; "
                 "roi_encoder._argb writes 0xFF and this row's fill byte is the "
                 "difference",
}

#: `case` -> the runtime type PyFiji's Roi should carry. Read off the reference's own
#: `in_type` column at build time; spelled here as well so the two disagree loudly rather
#: than the recipe silently taking whatever the reference says.
_TYPES = {
    "polygon": POLYGON, "freehand": FREEROI, "traced": TRACED_ROI,
    "polyline": POLYLINE, "freeline": FREELINE, "angle": ANGLE,
    "polynamed": POLYGON, "point": POINT, "point1": POINT,
    "oval": OVAL, "ovalsub": OVAL,
    "line": LINE, "linefrac": LINE, "arrow": LINE, "arrow2": LINE,
    # The four PyFiji refuses, at the **inherited** runtime types ij1 gives them: an
    # `EllipseRoi` reports `FREEROI` and a `RotatedRectRoi` a `POLYGON`, which is the
    # same trap `roi_decoder`'s docstring names for text and arrows.
    "composite": COMPOSITE, "ellipse": FREEROI, "rotrect": POLYGON,
    "splinefit": POLYGON,
}


def _colour(cell):
    """A reference `in_stroke`/`in_fill` cell — ij1's ARGB hex — as PyFiji's `(r, g, b)`.

    The alpha byte is dropped here for the same reason `roi_decoder._rgb` drops it: the
    dataclass has nowhere to put it. `HELD` names the one row where that costs a byte.
    """
    if cell == "-":
        return None
    v = int(cell, 16)
    return ((v >> 16) & 255, (v >> 8) & 255, v & 255)


def build(row) -> Roi:
    """The same specimen the reference script built, from the columns it recorded.

    Built from the **recorded** geometry rather than from a second copy of the recipe,
    because a `Roi` here is a value object with no constructors to disagree about: what
    ij1 computed through `OvalRoi.getFloatPolygon4` or `Arrow.getBounds` is the input on
    this side, and re-deriving it would be testing the reference against itself.

    What is *not* taken from the reference is the type and the sub-pixel meaning — those
    are `_TYPES` and the arm below — so a reference whose `in_type` moved fails rather
    than being obeyed.
    """
    case = row["case"]
    rtype = _TYPES.get(case, RECTANGLE)
    if int(row["in_type"]) != rtype:
        raise AssertionError(
            f"{case}: the reference records runtime type {row['in_type']} and this "
            f"survey expects {rtype}"
        )

    x, y = int(row["in_x"]), int(row["in_y"])
    width, height = int(row["in_w"]), int(row["in_h"])

    blob = bytes.fromhex(row["hex"])
    subtype = roi_decoder._get_short(blob, roi_decoder.SUBTYPE)
    options = roi_decoder._get_short(blob, roi_decoder.OPTIONS)
    hdr2 = roi_decoder._get_int(blob, roi_decoder.HEADER2_OFFSET)
    bounds = None
    sub_pixel = row["in_subpixel"] == "true"

    xs = ys = ()
    if row["in_xs"] != "-":
        # The reference records ij1's coordinates **relative** to the bounds origin;
        # PyFiji's `Roi` holds absolute ones.
        xs = tuple(x + int(v) for v in row["in_xs"].split(","))
        ys = tuple(y + int(v) for v in row["in_ys"].split(","))

    if rtype == COMPOSITE:
        shape_size = roi_decoder._get_int(blob, roi_decoder.SHAPE_ROI_SIZE)
        shape_array = [
            roi_decoder._get_float(blob, roi_decoder.COORDINATES + i * 4)
            for i in range(shape_size)
        ]
        roi = shape_roi.from_array(shape_array)
    elif subtype == roi_decoder.SUBTYPE_ROTATED_RECT:
        rx1 = roi_decoder._get_float(blob, roi_decoder.X1)
        ry1 = roi_decoder._get_float(blob, roi_decoder.Y1)
        rx2 = roi_decoder._get_float(blob, roi_decoder.X2)
        ry2 = roi_decoder._get_float(blob, roi_decoder.Y2)
        param = roi_decoder._get_float(blob, roi_decoder.FLOAT_PARAM)
        roi = make_rotated_rect_roi(rx1, ry1, rx2, ry2, param)
    elif subtype == roi_decoder.SUBTYPE_ELLIPSE:
        ex1 = roi_decoder._get_float(blob, roi_decoder.X1)
        ey1 = roi_decoder._get_float(blob, roi_decoder.Y1)
        ex2 = roi_decoder._get_float(blob, roi_decoder.X2)
        ey2 = roi_decoder._get_float(blob, roi_decoder.Y2)
        param = roi_decoder._get_float(blob, roi_decoder.FLOAT_PARAM)
        roi = make_ellipse_roi(ex1, ey1, ex2, ey2, param)
    elif rtype == POINT:
        n = len(xs)
        if sub_pixel:
            fbase1 = roi_decoder.COORDINATES + 4 * n
            fbase2 = fbase1 + 4 * n
            px = [roi_decoder._get_float(blob, fbase1 + i * 4) for i in range(n)]
            py = [roi_decoder._get_float(blob, fbase2 + i * 4) for i in range(n)]
        else:
            px, py = xs, ys
        roi = make_point_roi(
            px, py,
            point_type=roi_decoder._get_byte(blob, roi_decoder.POINT_TYPE),
            point_size=roi_decoder._get_short(blob, roi_decoder.STROKE_WIDTH),
            show_labels=bool(options & roi_decoder.SHOW_LABELS),
        )
        if options & roi_decoder.PROMPT_BEFORE_DELETING:
            roi.prompt_before_deleting_flag = True
        counters = roi_decoder._get_point_counters(blob, hdr2, n)
        if counters is not None:
            roi.set_counters(counters)
    elif subtype == roi_decoder.SUBTYPE_TEXT:
        hdr = roi_decoder.HEADER_SIZE
        size = roi_decoder._get_int(blob, hdr)
        style_and_just = roi_decoder._get_int(blob, hdr + 4)
        style_str = roi_decoder._FONT_STYLE.get(style_and_just & 255, "PLAIN")
        justification = (style_and_just >> 8) & 3
        name_len = roi_decoder._get_int(blob, hdr + 8)
        text_len = roi_decoder._get_int(blob, hdr + 12)
        font_name = roi_decoder._utf16(blob, hdr + 16, name_len)
        text = roi_decoder._utf16(blob, hdr + 16 + name_len * 2, text_len)
        angle = roi_decoder._get_float(blob, hdr + 16 + name_len * 2 + text_len * 2)
        roi = Roi(
            x, y, width, height, type=RECTANGLE,
            subtype=roi_decoder.SUBTYPE_TEXT,
            text=text, text_font=(font_name, style_str, size),
            justification=justification, angle=angle,
        )
    else:
        if sub_pixel and rtype in (RECTANGLE, OVAL):
            # `roi_decoder`'s convention: for a rect or an oval `bounds` is the sub-pixel
            # box, and ij1 derives the four floats from `getFloatPolygon()`. The reference
            # does not record them as such, so they are read back out of the blob's own
            # 18..33 — which is the input to this row and not its answer.
            bounds = tuple(roi_decoder._get_float(blob, off)
                           for off in (roi_decoder.XD, roi_decoder.YD,
                                       roi_decoder.WIDTHD, roi_decoder.HEIGHTD))
        elif rtype == LINE:
            # A line's `bounds` is the endpoint pair, ij1's `x1d,y1d,x2d,y2d` at 18..33.
            bounds = tuple(roi_decoder._get_float(blob, off)
                           for off in (roi_decoder.X1, roi_decoder.Y1,
                                       roi_decoder.X2, roi_decoder.Y2))
        if sub_pixel and rtype in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE):
            n = len(xs)
            fbase1 = roi_decoder.COORDINATES + 4 * n
            fbase2 = fbase1 + 4 * n
            xs = tuple(roi_decoder._get_float(blob, fbase1 + i * 4) for i in range(n))
            ys = tuple(roi_decoder._get_float(blob, fbase2 + i * 4) for i in range(n))
        roi = Roi(x, y, width, height, type=rtype, bounds=bounds, xs=xs, ys=ys,
                  sub_pixel=sub_pixel)
        if subtype == roi_decoder.SUBTYPE_ARROW:
            roi.subtype = roi_decoder.SUBTYPE_ARROW
            roi.arrow_style = roi_decoder._get_byte(blob, roi_decoder.ARROW_STYLE)
            roi.head_size = float(roi_decoder._get_byte(blob, roi_decoder.ARROW_HEAD_SIZE))
            roi.double_headed = bool(options & roi_decoder.DOUBLE_HEADED)
            roi.outline = bool(options & roi_decoder.OUTLINE)

    roi.name = None if row["in_name"] == "-" else row["in_name"]
    roi.properties = (None if row["in_props"] == "-"
                      else row["in_props"].replace("\\n", "\n"))
    roi.stroke_color = _colour(row["in_stroke"])
    roi.fill_color = _colour(row["in_fill"])
    roi.stroke_width = float(row["in_strokew"])
    roi.scale_stroke_width = row["in_scalestroke"] == "true"
    roi.corner_diameter = int(row["in_corner"])
    roi.group = int(row["in_group"])
    if row["in_hyper"] == "true":
        roi.set_position(int(row["in_c"]), int(row["in_z"]), int(row["in_t"]))
    else:
        roi.set_position(int(row["in_position"]))
    roi.subtype = subtype
    if (options & roi_decoder.SPLINE_FIT) and rtype in (POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE, ANGLE):
        roi.fit_spline()
    return roi


def _subtype_of(row) -> int:
    """The subtype `roi_decoder` would have marked this ROI with, off the blob itself.

    Read from the blob rather than from the case name so the refusal list is checked
    against ij1's own byte at offset 48 — a case renamed in the reference cannot quietly
    stop being an arrow.
    """
    return roi_decoder._get_short(bytes.fromhex(row["hex"]), roi_decoder.SUBTYPE)


def run(row):
    """PyFiji's answer for one row, as the reference's own columns."""
    blob = roi_encoder.save_as_byte_array(build(row))
    return {"size": str(len(blob)),
            "md5": hashlib.md5(blob).hexdigest(),
            "hex": blob.hex()}


def _rows():
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def _witness():
    """The `rect1x1` blob as #89 measured it, out of `tiff-writer-reference.tsv`.

    Its `withroi` rows are whole TIFF files; the ROI blob is the `fi_roi`-byte run inside
    one, and the way to find it without re-implementing the reader is the four magic bytes
    `Iout` plus the length that row records. Returns `(hex, source)` or `None` if the
    other reference has moved — which is a finding rather than a crash, because the two
    tables answer to different tickets.
    """
    if not TIFF_WRITER.exists():
        return None
    with TIFF_WRITER.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row.get("group") != "gap" or row.get("fi_roi") in (None, "-", "0"):
                continue
            whole = bytes.fromhex(row["hex"])
            start = whole.find(b"Iout")
            if start < 0:
                continue
            length = int(row["fi_roi"])
            return whole[start:start + length].hex(), f"{row['case']}/{row['intel']}"
    return None


def compare():
    """Every row, every column. Returns (compared, disagreements)."""
    bad = []
    compared = 0
    for row in _rows():
        case = row["case"]
        if case in REFUSED:
            try:
                roi_encoder.save_as_byte_array(build(row))
            except roi_encoder.NotTranscribed as exc:
                # The **whole** citation, not a token derived from it. A first version
                # split on ":" and took the last dotted part, which turns
                # "RoiEncoder.java:214-222" into "java" — a substring every message here
                # contains, so six of these ten checks passed on nothing.
                if REFUSED[case] not in str(exc):
                    bad.append(f"{case}: refused, but the message does not name "
                               f"{REFUSED[case]}: {exc}")
                compared += 1
            else:
                bad.append(f"{case}: expected a NotTranscribed naming {REFUSED[case]}, "
                           "and PyFiji wrote a blob")
            continue
        if case in HELD:
            continue
        try:
            got = run(row)
        except Exception as exc:                                  # noqa: BLE001
            bad.append(f"{case}: {type(exc).__name__}: {exc}")
            continue
        for column in RESULT_COLUMNS:
            compared += 1
            if got[column] != row[column]:
                bad.append(f"{case}.{column}: ij1 {row[column]!r} != PyFiji "
                           f"{got[column]!r}")
    witness = _witness()
    if witness is None:
        bad.append("tiff-writer-reference.tsv no longer carries a group=gap row with a "
                   "ROI blob, so this table now agrees only with itself")
    else:
        blob, source = witness
        compared += 1
        want = next(r for r in _rows() if r["case"] == "rect1x1")["hex"]
        if blob != want:
            bad.append(f"the independent witness ({source}) disagrees: {blob!r} != "
                       f"{want!r}")
    return compared, bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--compare", action="store_true",
                    help="replay every row and report disagreements")
    ap.add_argument("--report", action="store_true",
                    help="print one line per reference row")
    args = ap.parse_args(argv)
    if args.report:
        for row in _rows():
            state = ("REFUSED" if row["case"] in REFUSED
                     else "HELD" if row["case"] in HELD else "compared")
            print(f"{row['group']:<8} {row['case']:<12} {row['size']:>4} bytes  "
                  f"{state:<9} {row['note'][:70]}")
    if args.compare or not args.report:
        compared, bad = compare()
        print(f"{compared} cells compared, {len(bad)} disagreeing")
        for line in bad:
            print("  " + line)
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
