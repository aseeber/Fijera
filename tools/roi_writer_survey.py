"""Compare PyFiji's `File ▸ Save As ▸ Selection...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/roi_writer_survey.py --write-synth
    .venv/Scripts/python.exe tools/roi_writer_survey.py --measure
    .venv/Scripts/python.exe tools/roi_writer_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `xy_writer_survey` gave the
pair one props line below this row: an unattended session cannot type a `jjs` command line,
and the same measurement behind a tool's flag can. Findings in
`docs/wayfinder/roi-writer-rows.md`
([#430](https://github.com/aseeber/PyFiji/issues/430)).

WHAT A CASE IS, AND WHY IT IS SAVED TWICE
=========================================

A case is a **selection and a basename**, and it is driven **twice**: the same untouched
selection to the same path, with nothing changed in between but `RoiWriter.saveRoi:51`, which
ran. That statement renames the selection to the file it was written to, and
`RoiEncoder.java:89` had already read the *old* name — so the second blob is not the first
and the row has no fixed point until the third click.

What is graded is therefore both files whole — length, md5 and every byte as hex — plus the
selection's own state three times, before and between and after. Fourteen cells a case.

`saveRoi` touches no pixel, so every case shares one 16×12 `ByteProcessor` left at zero and
no `env.pixels.*` group exists to mirror. What replaces it is `env.roi.<kind>` and
`env.attrs.<kind>` — the geometry and the thirteen non-outline fields `RoiEncoder` reads —
which `mirror_check` diffs before a single graded cell.

TWO CASES ARE GATED AND BOTH ARE `roi_encoder`'S OWN REFUSALS
=============================================================

`point` and `polyf` are arms `ij1/roi_encoder.py` refuses by name, and the refusals are
[#123](https://github.com/aseeber/PyFiji/issues/123)'s rather than this row's: a `PointRoi`'s
point type, size and per-point counters and a sub-pixel polygon's second float copy of every
vertex are all things `roi_decoder` reads past, and a writer cannot round-trip what the reader
discarded. ij1 wrote both files and the reference has every byte of them, so each cell is a
measurement waiting on a mechanism rather than an agreement nobody took.

THE FILENAME IS AN INPUT AND THE LAST FOUR CASES ARE ABOUT NOTHING ELSE
=======================================================================

`txtext`, `upper`, `bare` and `noext` hold the selection at `rect` and vary only the basename,
because `:49-50` — `endsWith(".roi")` and `substring(0, length()-4)` — is the one statement
pair in the class that reads it. Case-sensitive and positional, so `rect.ROI` keeps its
extension and `.roi` becomes the empty string.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "roi-writer-synth"
OUT = REPO / "build" / "roi-writer-py"
REFERENCE = REPO / "docs" / "wayfinder" / "roi-writer-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "roi-writer-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "roi_writer_reference.js"

MISSING = "<absent>"

#: `:41`'s `imp.getTitle()`, held constant by the oracle — see its header. It feeds
#: `defaultName` and the macro arm discards it, so no cell here grades it.
TITLE = "blob"

#: The two cases PyFiji cannot answer, with the reason. Named here rather than skipped
#: silently: a gate that is not printed is a gate nobody re-examines. Both refusals are
#: `ij1/roi_encoder.py`'s and predate this row.
#: `docs/wayfinder/roi-writer-rows.md` §5.
GATED = {
    "point": "RoiEncoder.java:229-237 writes a point type and a size and putPointCounters "
             "(:447-453) one int per point; roi_decoder keeps none of the three, so "
             "roi_encoder refuses a POINT by name",
    "polyf": "RoiEncoder.java:130-144 writes a second, float copy of every vertex; "
             "roi_decoder refuses the same copy on the way in, so roi_encoder refuses a "
             "sub-pixel polygon by name",
}

#: The seventeen selections, mirrored from `tools/roi_writer_reference.js`'s `makeRoi`. The
#: set is chosen around **what `RoiEncoder` reads**: a geometry per stored type, then one
#: specimen per header2 field, then `huge` for the one arm that mutates its argument.
ROI_KINDS = ("rect", "rectsub", "oval", "poly", "polyf", "polyline", "line", "linef",
             "point", "named", "props", "group", "stroke", "fill", "linefill", "czt",
             "position", "corner", "huge")

CASES: dict[str, dict] = {
    "rect": {"roi": "rect", "fname": "rect.roi"},
    "rectsub": {"roi": "rectsub", "fname": "rectsub.roi"},
    "oval": {"roi": "oval", "fname": "oval.roi"},
    "poly": {"roi": "poly", "fname": "poly.roi"},
    "polyf": {"roi": "polyf", "fname": "polyf.roi"},
    "polyline": {"roi": "polyline", "fname": "polyline.roi"},
    "line": {"roi": "line", "fname": "line.roi"},
    "linef": {"roi": "linef", "fname": "linef.roi"},
    "point": {"roi": "point", "fname": "point.roi"},
    "named": {"roi": "named", "fname": "named.roi"},
    "props": {"roi": "props", "fname": "props.roi"},
    "group": {"roi": "group", "fname": "group.roi"},
    "stroke": {"roi": "stroke", "fname": "stroke.roi"},
    "fill": {"roi": "fill", "fname": "fill.roi"},
    "linefill": {"roi": "linefill", "fname": "linefill.roi"},
    "czt": {"roi": "czt", "fname": "czt.roi"},
    "position": {"roi": "position", "fname": "position.roi"},
    "corner": {"roi": "corner", "fname": "corner.roi"},
    "huge": {"roi": "huge", "fname": "huge.roi"},
    "noroi": {"roi": "-", "fname": "noroi.roi"},
    "txtext": {"roi": "rect", "fname": "rect.txt"},
    "upper": {"roi": "rect", "fname": "rect.ROI"},
    "bare": {"roi": "rect", "fname": ".roi"},
    "noext": {"roi": "rect", "fname": "selection"},
}

#: The basenames `env.sdname.<fname>` records `SaveDialog.getFileName()` for.
SD_NAMES = ("rect.roi", "rect.txt", "rect.ROI", ".roi", "selection")

#: The columns `--compare` grades, in the order the reference writes them. `case`, `roi` and
#: `fname` are the key and are not graded — they are what the case *is*. Two more are
#: recorded and not graded, each for its own reason:
#:
#: * `log`, because nothing in this class logs. The column is there so a future `IJ.error`
#:   shows up in the table rather than in nobody's console.
#: * `threw`, because it is `"" + e` and carries the exception's **class**, which no port can
#:   match: `:38`'s `IllegalArgumentException` has no Python counterpart and
#:   `ij1/binary_processor.py:241` fixes the translation as `ValueError`. `message` is the
#:   same throw with the class removed, and it **is** graded.
GRADED = ("outcome", "message", "name0", "roi0",
          "bytes1", "md51", "hex1", "name1", "roi1",
          "bytes2", "md52", "hex2", "name2", "roi2")

WIDTH = 16
HEIGHT = 12

#: `Roi.getTypeAsString`'s six reachable names — `xy_writer_survey.TYPE_NAMES`' table, and
#: **not** a transcription of that method, which ends in two `instanceof` arms PyFiji's single
#: `Roi` dataclass has no shape for.
TYPE_NAMES = {0: "Rectangle", 1: "Oval", 2: "Polygon", 5: "Straight Line", 6: "Polyline",
              10: "Point"}


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _vertex_roi(type_, xs, ys, sub_pixel):
    """A polygon-family selection whose integer box is **derived** rather than written down.

    ij1's `PolygonRoi` constructor ends in `finishPolygon` (`PolygonRoi.java:110`), which
    takes the vertices' envelope and hands it to `Roi.setIntBounds` — `ij1/roi.py:int_bounds`,
    whose two arms are the whole reason this is a derivation and not four literals: the line
    convention rounds the origin and reaches a pixel further, so the same three vertices are a
    `9x8` box as a polygon and a `13x7` box as a polyline. `xy_writer_survey`'s helper, kept
    as a second spelling rather than imported, because these two tools are mirrors of two
    different `.js` files and a shared recipe would make one of them evidence for the other.
    """
    on_path()
    from pyfiji.ij1 import roi as roi_module

    fx, fy = float(min(xs)), float(min(ys))
    fw, fh = float(max(xs)) - fx, float(max(ys)) - fy
    line = type_ in (roi_module.LINE, roi_module.POLYLINE, roi_module.FREELINE,
                     roi_module.ANGLE, roi_module.POINT)
    x, y, w, h = roi_module.int_bounds(fx, fy, fw, fh, line)
    return roi_module.Roi(x=int(x), y=int(y), width=int(w), height=int(h), type=type_,
                          xs=tuple(xs), ys=tuple(ys), sub_pixel=sub_pixel,
                          bounds=(fx, fy, fw, fh) if sub_pixel else None)


def _double_ctor_roi(type_, x, y, width, height):
    """`Roi(double,double,double,double)`, `Roi.java:182-187` — truncate the origin, **ceiling
    the size**, and set `subPixel`.

        this((int)x, (int)y, (int)Math.ceil(width), (int)Math.ceil(height));
        bounds = new Rectangle2D.Double(x, y, width, height);
        subPixel = true;

    Neither of `int_bounds`' two arms, which is why it is spelled out: ij1 spells it in a
    constructor and PyFiji's one `Roi` has no constructors to spell it in.
    """
    import math

    on_path()
    from pyfiji.ij1 import roi as roi_module

    return roi_module.Roi(x=int(x), y=int(y), width=int(math.ceil(width)),
                          height=int(math.ceil(height)), type=type_, sub_pixel=True,
                          bounds=(float(x), float(y), float(width), float(height)))


def _line_roi(x1, y1, x2, y2):
    """`Line(double,double,double,double)` and its int delegate, `Line.java:27-42`.

    `updateCoordinates:350-364` builds the float envelope `(min, min, |dx|, |dy|)`, hands it
    to `setIntBounds` under the **line** convention, and never touches `subPixel`. PyFiji's
    `Roi.bounds` carries a line's **endpoints** rather than that envelope
    (`ij1/roi.py:1329-1341`) — which is what `roi_encoder.py:374-384` reads for the four
    floats at 22..37 — so the envelope is computed here and thrown away after the box comes
    out of it.
    """
    on_path()
    from pyfiji.ij1 import roi as roi_module

    fx, fy = min(x1, x2), min(y1, y2)
    x, y, w, h = roi_module.int_bounds(fx, fy, abs(x2 - x1), abs(y2 - y1), True)
    return roi_module.Roi(x=int(x), y=int(y), width=int(w), height=int(h),
                          type=roi_module.LINE,
                          bounds=(float(x1), float(y1), float(x2), float(y2)))


def make_roi(kind: str):
    """The seventeen selections, built to what ij1's constructors and setters leave behind.

    PyFiji has one `Roi` carrying a `type` rather than ij1's eleven subclasses
    (`ij1/roi.py:16-21`), so what a constructor *does* has to be spelled out here where ij1
    spells it in a superclass call. `env.roi.<kind>` and `env.attrs.<kind>` are the assertion
    that the two spellings land on the same object, and they are checked before a single
    graded cell.

    **`stroke` goes through `set_stroke_width` and not through the field**, because
    `Roi.setStrokeWidth:2076-2078` also sets `scaleStrokeWidth` — options bit 8192 in the
    blob — and a recipe that assigned the field would build a selection ij1 cannot make.
    """
    on_path()
    from pyfiji.ij1 import roi as roi_module

    if kind == "-":
        return None
    if kind == "rect":
        return roi_module.Roi(x=3, y=2, width=7, height=5, type=roi_module.RECTANGLE)
    if kind == "rectsub":
        return _double_ctor_roi(roi_module.RECTANGLE, 3.25, 2.5, 7.5, 5.25)
    if kind == "oval":
        return roi_module.Roi(x=3, y=2, width=9, height=7, type=roi_module.OVAL)
    if kind == "poly":
        return _vertex_roi(roi_module.POLYGON, (2, 11, 6), (1, 3, 9), False)
    if kind == "polyf":
        return _vertex_roi(roi_module.POLYGON, (2.5, 11.25, 6.75), (1.5, 3.25, 9.5), True)
    if kind == "polyline":
        return _vertex_roi(roi_module.POLYLINE, (1, 7, 13), (2, 8, 4), False)
    if kind == "line":
        return _line_roi(1, 1, 12, 9)
    if kind == "linef":
        return _line_roi(1.5, 1.25, 12.75, 9.5)
    if kind == "point":
        return _vertex_roi(roi_module.POINT, (4.0,), (3.0,), True)
    if kind == "named":
        roi = make_roi("rect")
        roi.name = "spot"
        return roi
    if kind == "props":
        roi = make_roi("rect")
        # `Roi.getProperties:2559-2577` sorts the keys and joins them as `key: value\n`,
        # which for one `setProperty("kind","spot")` is this exact string. Spelled rather
        # than built, because PyFiji has no `Properties` behind the field — and
        # `env.attrs.props` is what says the two agree.
        roi.properties = "kind: spot\n"
        return roi
    if kind == "group":
        roi = make_roi("rect")
        # ij1's `setGroup(7)` also sets a stroke colour off a Glasbey LUT it reads from the
        # filesystem and falls back to `Roi.getColor()` when it cannot find one
        # (`Roi.java:1888-1898`, `:1901-1918`). The oracle overwrites that colour with an
        # explicit green for exactly that reason, and the field is assigned here because
        # PyFiji has no `set_group` and the colour is pinned rather than derived.
        roi.group = 7
        roi.stroke_color = (0, 255, 0)
        return roi
    if kind == "stroke":
        roi = make_roi("rect")
        roi.set_stroke_width(3.5)
        roi.stroke_color = (255, 0, 0)
        return roi
    if kind == "fill":
        roi = make_roi("rect")
        roi.stroke_color = (255, 0, 0)
        # **Through the setter**, because `Roi.setFillColor:1986-1987` nulls the stroke
        # colour on an area selection — so this specimen ends with no stroke colour and
        # `linefill` below, the same two calls on a line, ends with both.
        roi.set_fill_color((0, 0, 255))
        return roi
    if kind == "linefill":
        roi = _line_roi(1, 1, 12, 9)
        roi.stroke_color = (255, 0, 0)
        roi.set_fill_color((0, 0, 255))
        return roi
    if kind == "czt":
        roi = make_roi("rect")
        roi.set_position(2, 3, 4)
        return roi
    if kind == "position":
        roi = make_roi("rect")
        roi.set_position(7)
        return roi
    if kind == "corner":
        roi = make_roi("rect")
        roi.corner_diameter = 8
        return roi
    if kind == "huge":
        return roi_module.Roi(x=70000, y=1, width=10, height=10,
                              type=roi_module.RECTANGLE)
    raise SystemExit(f"unknown roi {kind}")


def roi_description(roi) -> str:
    """`env.roi.<kind>` and the three `roi<n>` columns, spelled as the oracle spells them.

    The type, the integer box, and `subPixelResolution()` — and no float box, for the reason
    the oracle's `roiDescription` gives: PyFiji's `Roi.bounds` carries a line's endpoints
    where ij1's carries its envelope, so a float box here would read as a disagreement on
    every line in the table. What this cell has to catch is `RoiEncoder.java:82-83`'s
    promotion, which moves `subPixelResolution()` from false to true.
    """
    if roi is None:
        return "<null>"
    x, y, w, h = roi.bounds_rect()
    return ";".join([TYPE_NAMES.get(roi.type, str(roi.type)), f"{x},{y},{w},{h}",
                     "true" if roi.sub_pixel_resolution() else "false"])


def _colour(value) -> str:
    """`Color.getRGB()` as eight hex digits, or `-`.

    PyFiji's `Roi` holds `(r, g, b)` and `roi_encoder._argb` writes `0xFF` into the alpha
    byte, which is what `new Color(r,g,b)` produces — so this spells the same opaque int the
    encoder will write, and a recipe built with a translucent colour would fail here rather
    than one byte into a blob.
    """
    if value is None:
        return "-"
    r, g, b = value
    return f"{(0xFF << 24) | (r << 16) | (g << 8) | b:08x}"


def attr_description(roi) -> str:
    """`env.attrs.<kind>` — the thirteen fields `RoiEncoder` reads that are not the outline.

    `hasstroke` is `stroke_width > 0` and not a second field, which is `roi_encoder`'s own
    ruling read back as an assertion: *zero means no stroke at all rather than a zero-width
    one* (`Roi.getStroke`, `:2124-2129`), so one field answers both of ij1's questions and
    this cell is where that stops being a comment.
    """
    on_path()
    from pyfiji.ij1.image_plus import java_double_string

    if roi is None:
        return "<null>"
    return ";".join([
        roi.name if roi.name else "-",
        roi.properties.replace("\n", "\\n") if roi.properties else "-",
        str(roi.group),
        java_double_string(roi.stroke_width),
        "true" if roi.stroke_width > 0 else "false",
        "true" if roi.scale_stroke_width else "false",
        str(roi.corner_diameter),
        _colour(roi.stroke_color),
        _colour(roi.fill_color),
        str(roi.position),
        f"{roi.c_position()},{roi.z_position()},{roi.t_position()}",
        "true" if roi.hyperstack_position else "false",
        str(len(roi.xs)),
    ])


def write_synth() -> int:
    """Print every selection and what each recipe makes of it.

    Nothing downstream reads a file — both sides build from the rule — so this is a
    **listing**, and its job is to make a recipe edit visible before the jjs step runs rather
    than after it. `xy_writer_survey.write_synth`'s wording and its reason; what it writes is
    a JSON listing rather than a pixel array, because this row's specimen has no pixels.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    listing = {"rois": {k: roi_description(make_roi(k)) for k in ROI_KINDS},
               "attrs": {k: attr_description(make_roi(k)) for k in ROI_KINDS},
               "names": {f: pathlib.PurePath(f).name for f in SD_NAMES}}
    (SYNTH / "recipes.json").write_text(json.dumps(listing, indent=2), encoding="utf-8")
    for name in ROI_KINDS:
        print(f"roi   {name:9s} {listing['rois'][name]}")
        print(f"attrs {name:9s} {listing['attrs'][name]}")
    print(f"\n{len(ROI_KINDS)} selections and {len(CASES)} cases under {SYNTH}")
    return 0


# --------------------------------------------------------------------- the oracle
def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument**: the oracle catches a failed case into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would go
    on to `--compare` against a table with a hole in it and report the hole as agreement.
    `outcome` is the tell, and so are `windows.open` and `threads.timed.out` — a non-zero in
    either means a modal dialog reached somebody's desktop, which is the one thing this
    instrument is built not to do.

    **`noroi` is expected to be `THREW`**, because `:37-38` raises on a null selection, so the
    check below asks for `OK` everywhere else rather than everywhere.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE)]
    print(" ".join(cmd))
    status = subprocess.call(cmd, cwd=str(REPO))
    if status != 0:
        return status
    if not ENV.exists():
        print(f"{ENV.name} was not written — the oracle did not reach its writer",
              file=sys.stderr)
        return 1
    env = read_env()
    if env.get("threads.timed.out") != "0":
        print(f"the oracle timed out on {env.get('threads.timed.out')} case(s), which means "
              f"a thread was sitting in a modal setVisible(true)", file=sys.stderr)
        return 1
    if env.get("windows.open") != "0" or env.get("frames.up") != "0":
        print(f"the oracle left {env.get('windows.open')} window(s) showing and "
              f"{env.get('frames.up')} AWT frame(s) — SaveDialog's macro arm was not taken",
              file=sys.stderr)
        return 1
    reference = read_reference()
    want = {name: ("THREW" if case["roi"] == "-" else "OK") for name, case in CASES.items()}
    bad = [r["case"] for r in reference if r["outcome"] != want.get(r["case"])]
    if bad or len(reference) != len(CASES):
        print(f"{len(reference)} of {len(CASES)} case(s) recorded, "
              f"{len(bad)} unexpected: {', '.join(bad) or '-'}", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, 0 window(s) showing, title={env.get('title')!r}, "
          f"encoding={env.get('file.encoding')}")
    return 0


def _reset() -> None:
    """Every singleton a drive touches, back to where it started.

    **`prefs.reset()` and no `load`** — #89's rule: `prefs.load(None)` runs ij1's own search
    and finds the install's real `IJ_Prefs.txt`. Nothing this row reads comes out of it, which
    is a claim `env.prefs.use.jfilechooser` makes checkable rather than one this comment
    asserts.
    """
    on_path()
    from pyfiji.ij1 import macro, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()
    IJ.set_macro_running(False)
    IJ.logs.clear()
    IJ.progress.clear()


def image(case: dict):
    """The specimen as an `ImagePlus`: 16×12 of zeros, the case's selection, one title.

    The pixels are never read — `saveRoi` asks the image for a selection and a title and
    nothing else — so they are zeros rather than a recipe, and this docstring is the reason
    there is no `build`/`digest` pair in this tool.
    """
    on_path()
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus

    imp = ImagePlus.from_array(TITLE, np.zeros((HEIGHT, WIDTH), dtype=np.uint8))
    roi = make_roi(case["roi"])
    if roi is not None:
        imp.roi = roi
    return imp


def answers(name: str, case: dict) -> dict[str, str]:
    """PyFiji's whole answer for one case, keyed the way the reference's columns are.

    Two saves, of the same selection to the same path, with the state read off the image
    between them — `imp.roi` and never the local, because `:51` renames whatever the image
    holds and reading it back is what makes that a measurement rather than an assumption.
    """
    on_path()
    from pyfiji.ij1 import roi_writer

    _reset()
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / case["fname"]
    if target.exists():
        target.unlink()
    imp = image(case)
    held = imp.roi
    row = {"outcome": "OK", "message": "<null>",
           "name0": _name_cell(held), "roi0": roi_description(held)}
    try:
        roi_writer.write_roi(imp, target)
    except Exception as e:                                          # noqa: BLE001
        row["outcome"] = "THREW"
        row["message"] = _cell(str(e))
    row.update(_blob_cells(target, "1"))
    row["name1"] = _name_cell(imp.roi)
    row["roi1"] = roi_description(imp.roi)
    if row["outcome"] == "OK":
        try:
            roi_writer.write_roi(imp, target)
        except Exception as e:                                      # noqa: BLE001
            row["outcome"] = "THREW2"
            row["message"] = _cell(str(e))
    row.update(_blob_cells(target, "2"))
    row["name2"] = _name_cell(imp.roi)
    row["roi2"] = roi_description(imp.roi)
    return row


def _blob_cells(target: pathlib.Path, suffix: str) -> dict[str, str]:
    """`bytes<n>`, `md5<n>` and `hex<n>` for one save, or the absent triple."""
    if not target.exists():
        return {f"bytes{suffix}": "-1", f"md5{suffix}": "<null>", f"hex{suffix}": "<null>"}
    data = target.read_bytes()
    return {f"bytes{suffix}": str(len(data)),
            f"md5{suffix}": hashlib.md5(data).hexdigest(),
            f"hex{suffix}": data.hex()}


def _name_cell(roi) -> str:
    """One `name<n>` cell: `<null>` for no selection *and* for a selection with no name.

    The two are one cell on purpose — ij1's `getName()` answers `null` for both and the
    oracle spells them the same — and the case that keeps it honest is `bare`, whose name
    after the save is the **empty string**, which this writes as `<empty>` and not as
    `<null>`. `RoiEncoder.java:90-91` treats the two alike and `:39-40` does not.
    """
    if roi is None or roi.name is None:
        return "<null>"
    return _cell(roi.name)


def _cell(value: str) -> str:
    """One TSV cell, escaped as the oracle escapes it."""
    if value == "":
        return "<empty>"
    return value.replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def grade(reference=None):
    """`(cells, diffs, gated, per_column)` — the comparison, without printing any of it.

    Split out of `compare` so a mutation pass can read the number of cells a one-decision
    change moves **off the shipped derivation** rather than off a scratch script. #195's rule,
    and #338's restatement of it.
    """
    reference = read_reference() if reference is None else reference
    cells = 0
    gated = 0
    diffs: list[str] = []
    per_column: dict[str, int] = {}
    for row in reference:
        name = row["case"]
        if name in GATED:
            gated += len(GRADED)
            continue
        mine = answers(name, CASES[name])
        for column in GRADED:
            cells += 1
            want = row[column]
            got = mine.get(column, MISSING)
            if got == want:
                continue
            per_column[column] = per_column.get(column, 0) + 1
            diffs.append(f"{name:10s} {column:7s} ij1={_short(want)} pyfiji={_short(got)}")
    return cells, diffs, gated, per_column


def _short(value: str) -> str:
    """A cell for a diff line — `hex1` is 256 characters and a failure has to stay readable."""
    return repr(value) if len(value) <= 48 else repr(value[:45] + "...")


def mirror_check() -> list[str]:
    """The selections the two sides did **not** build identically, as lines.

    The recipes here and in `tools/roi_writer_reference.js` are two spellings of one rule, and
    a reference that graded only the file would report a selection built one pixel over as a
    disagreement about the writer. Two groups rather than one: the geometry, and the thirteen
    fields `RoiEncoder` reads that are not the outline — because on this row a specimen that
    differs only in its `scaleStrokeWidth` produces a blob that differs only in bit 8192 of a
    word, and a geometry check would pass it.

    This and `name_check` are the only assertions in this tool that are about the
    *instrument* rather than about the row.
    """
    env = read_env()
    bad = []
    if env.get("title") != TITLE:
        bad.append(f"title: ij1 used {env.get('title')}, this side uses {TITLE}")
    for kind in ROI_KINDS:
        want, got = env.get(f"roi.{kind}", MISSING), roi_description(make_roi(kind))
        if want != got:
            bad.append(f"roi.{kind}: ij1 built {want}, this side built {got}")
        want, got = env.get(f"attrs.{kind}", MISSING), attr_description(make_roi(kind))
        if want != got:
            bad.append(f"attrs.{kind}: ij1 built {want}, this side built {got}")
    return bad


def name_check() -> tuple[int, int, list[str]]:
    """`(sampled, agreed, unexpected)` for the `env.sdname.*` group.

    `write_roi` takes the basename of the path it is given and hands it to `:49-50`, where ij1
    takes `sd.getFileName()`. That is a claim about a **mechanism PyFiji refuses at**, so it
    is asserted where it can be: the oracle drives a real `SaveDialog` under the same macro
    options each case uses and records what it answers, and this asks `pathlib` the same
    question. The five basenames are every distinct one in the case list.

    It is also the one group here that would catch `SaveDialog.setExtension` running — it does
    not, because the macro arm returns two lines above it (`SaveDialog.java:28-29` against
    `:31`), and `rect.txt` coming back as `rect.roi` is what that failure would look like.
    """
    env = read_env()
    sampled = agreed = 0
    unexpected = []
    for fname in SD_NAMES:
        want = env.get(f"sdname.{fname}", MISSING)
        sampled += 1
        got = pathlib.PurePath(fname).name
        if got == want:
            agreed += 1
        else:
            unexpected.append(f"sdname.{fname}: ij1 {want!r}, this side {got!r}")
    return sampled, agreed, unexpected


def compare() -> int:
    """Diff PyFiji against the recorded reference, cell by cell."""
    reference = read_reference()
    mirrored = mirror_check()
    sampled, agreed, unexpected = name_check()
    cells, diffs, gated, per_column = grade(reference)
    print(f"{len(ROI_KINDS)} selections, {len(ROI_KINDS) - len([m for m in mirrored])} "
          f"recipe check(s) clean")
    for line in mirrored:
        print("  " + line)
    print(f"{cells} cells over {len(reference) - len(GATED)} rows: {cells - len(diffs)} "
          f"agree, {len(diffs)} differ, {gated} gated over {len(GATED)} row(s)")
    for name, why in sorted(GATED.items()):
        print(f"  gated {name}: {why}")
    if per_column:
        print("  by column: " + ", ".join(f"{k}={v}" for k, v in sorted(per_column.items())))
    for line in diffs[:20]:
        print("  " + line)
    if len(diffs) > 20:
        print(f"  ... and {len(diffs) - 20} more")
    print(f"SaveDialog.getFileName: {sampled} basenames sampled, {agreed} agree")
    for line in unexpected:
        print("  UNEXPECTED " + line)
    return 1 if diffs or mirrored or unexpected else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="list the recipes under build/roi-writer-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/roi_writer_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, cell by cell")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
