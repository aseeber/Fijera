"""Compare PyFiji's `File ▸ Save As ▸ XY Coordinates...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/xy_writer_survey.py --write-synth
    .venv/Scripts/python.exe tools/xy_writer_survey.py --measure
    .venv/Scripts/python.exe tools/xy_writer_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/xy-writer-rows.md`
([#450](https://github.com/aseeber/PyFiji/issues/450)).

WHAT A CASE IS, AND WHAT IS GRADED
==================================

A case is a **calibration and a selection**, and that is the whole of it:
`XYWriter.saveXYCoordinates` reads `getRoi()`, `getTitle()` and `getCalibration()` off the
image and never touches a pixel, so every case shares one 16x12 `ByteProcessor` left at zero
and no `env.pixels.*` group exists to mirror. What replaces it is `env.roi.<kind>` and
`env.cal.<name>`, which `mirror_check` diffs before a single graded cell.

What the reference records is the **file on disk** — length, md5, line count, first line, last
line and the whole body escaped onto one cell — plus the two predicates the class forks on.
Ten cells a case, 24 cases.

**One case is gated and it is named**, which is `avi_writer_survey`'s position rather than
`line_graph_survey`'s: `ovalf` is an `OvalRoi` built through the double constructor, so `:48`
sends it to `OvalRoi.getFloatPolygon():337-339`, which is `new ShapeRoi(new Ellipse2D.Double(
x-0.0004, y-0.0004, width+0.0008, height+0.0008)).getFloatPolygon()` — an `Area` flattening
ADR 0007 declines. PyFiji refuses it by name and the reference records what ij1 wrote, so the
cell is a measurement waiting for a mechanism rather than an agreement nobody took.

THE PREDICATES ARE ASKED, NOT TABULATED
=======================================

`subpixel` and `scaled` are not read out of `CASES`. `roi.sub_pixel_resolution()` and
`cal.scaled()` are called on the objects the run used, which is the whole point of the
`rect`/`rectint` pair: the same four corners, one built through `Roi(int,int,int,int)` and one
through `Roi(double,double,double,double)`, and a table that carried the answer per case would
agree with itself on both.

THE SEPARATOR IS PASSED, NOT TAKEN FROM THIS MACHINE
====================================================

`write_xy_coordinates` takes `line_separator` and this tool passes `\\r\\n` — the value
`env.line.separator` recorded from the measuring JVM. `ij1/results_table.py:1170-1177`'s
arrangement and its reason: the assertion is about `System.getProperty("line.separator")` on
the desktop the reference was taken on, not about `os.linesep` on whatever runs the
comparison.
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
SYNTH = REPO / "build" / "xy-writer-synth"
OUT = REPO / "build" / "xy-writer-py"
REFERENCE = REPO / "docs" / "wayfinder" / "xy-writer-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "xy-writer-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "xy_writer_reference.js"

MISSING = "<absent>"

#: `System.getProperty("line.separator")` on the desktop the reference was taken on, which
#: `:47` reads and `env.line.separator` carries. `--compare` checks it before it grades a cell.
CRLF = "\r\n"

#: The one case PyFiji cannot answer, with the reason. Named here rather than skipped
#: silently: a gate that is not printed is a gate nobody re-examines.
#: `docs/wayfinder/xy-writer-rows.md` §6.
GATED = {
    "ovalf": "OvalRoi.getFloatPolygon:337-339 flattens an Ellipse2D through ij.gui.ShapeRoi, "
             "which ADR 0007 declines -- PyFiji has no shape ROI and no Area arithmetic",
}

# --------------------------------------------------------------------- the calibrations
#
# Mirrored, not shared: `tools/xy_writer_reference.js` spells the same four recipes and builds
# its own `ij.measure.Calibration`. `env.cal.<name>` is the assertion that the two agree.

CALIBRATIONS: dict[str, dict] = {
    "raw": {"pw": 1.0, "ph": 1.0, "unit": None},
    "um": {"pw": 0.25, "ph": 0.5, "unit": "micron"},
    "unitonly": {"pw": 1.0, "ph": 1.0, "unit": "mm"},
    "third": {"pw": 1.0 / 3.0, "ph": 1.0 / 3.0, "unit": "inch"},
}

#: The eleven selections, and the set is chosen around `:48`'s predicate — see
#: `xy_writer.sub_pixel_resolution`. `rect` and `rectint` are the same four corners through
#: the two constructors; `line`, `linef` and `point` are the three the predicate answers with
#: a literal.
ROI_KINDS = ("rect", "rectint", "rectf", "oval", "ovalf", "poly", "polyf", "line", "linef",
             "polyline", "point")

CASES: dict[str, dict] = {
    "rect": {"cal": "raw", "roi": "rect"},
    "rectint": {"cal": "raw", "roi": "rectint"},
    "rectf": {"cal": "raw", "roi": "rectf"},
    "oval": {"cal": "raw", "roi": "oval"},
    "ovalf": {"cal": "raw", "roi": "ovalf"},
    "poly": {"cal": "raw", "roi": "poly"},
    "polyf": {"cal": "raw", "roi": "polyf"},
    "line": {"cal": "raw", "roi": "line"},
    "linef": {"cal": "raw", "roi": "linef"},
    "polyline": {"cal": "raw", "roi": "polyline"},
    "point": {"cal": "raw", "roi": "point"},
    "noroi": {"cal": "raw", "roi": "-"},
    "umrect": {"cal": "um", "roi": "rect"},
    "umoval": {"cal": "um", "roi": "oval"},
    "umpoly": {"cal": "um", "roi": "poly"},
    "umline": {"cal": "um", "roi": "line"},
    "umrectf": {"cal": "um", "roi": "rectf"},
    "umlinef": {"cal": "um", "roi": "linef"},
    "unitrect": {"cal": "unitonly", "roi": "rect"},
    "unitoval": {"cal": "unitonly", "roi": "oval"},
    "unitpoly": {"cal": "unitonly", "roi": "poly"},
    "unitline": {"cal": "unitonly", "roi": "line"},
    "thirdrect": {"cal": "third", "roi": "rect"},
    "thirdline": {"cal": "third", "roi": "line"},
}

#: The columns `--compare` grades, in the order the reference writes them. `case`, `cal` and
#: `roi` are the key and are not graded — they are what the case *is*. Two more are recorded
#: and not graded, each for its own reason:
#:
#: * `log`, because nothing in this class logs. The column is there so a future `IJ.error`
#:   shows up in the table rather than in nobody's console.
#: * `threw`, because it is `"" + e` and carries the exception's **class**, which no port can
#:   match: `:31`'s `IllegalArgumentException` has no Python counterpart and
#:   `ij1/binary_processor.py:241` fixes the translation as `ValueError`. `message` is the
#:   same throw with the class removed, and it **is** graded — so the sentence ij1 shows a
#:   caller is an assertion and the type name is not.
GRADED = ("outcome", "message", "subpixel", "scaled", "bytes", "md5", "lines", "first",
          "last", "body")

WIDTH = 16
HEIGHT = 12


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def calibration(name: str):
    """One calibration, built from the recipe the oracle's `applyCalibration` builds from."""
    on_path()
    from pyfiji.ij1.calibration import Calibration

    spec = CALIBRATIONS[name]
    cal = Calibration()
    cal.pixel_width = spec["pw"]
    cal.pixel_height = spec["ph"]
    if spec["unit"] is not None:
        cal.set_unit(spec["unit"])
    return cal


def cal_description(name: str) -> str:
    """`env.cal.<name>`, spelled exactly as the oracle's `calDescription` spells it."""
    on_path()
    from pyfiji.ij1.image_plus import java_double_string

    cal = calibration(name)
    return ";".join([java_double_string(cal.pixel_width),
                     java_double_string(cal.pixel_height),
                     cal.get_unit(),
                     "true" if cal.scaled() else "false"])


def _vertex_roi(kind, type_, xs, ys, sub_pixel):
    """A polygon-family selection whose integer box is **derived** rather than written down.

    ij1's `PolygonRoi` constructor ends in `finishPolygon` (`PolygonRoi.java:110`), which
    takes the vertices' envelope and hands it to `Roi.setIntBounds` — `ij1/roi.py:int_bounds`,
    whose two arms are the whole reason this is a derivation and not four literals: the line
    convention rounds the origin and reaches a pixel further, so the same three vertices are a
    `9x8` box as a polygon and a `13x7` box as a polyline.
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
    """`Roi(double,double,double,double)`, `Roi.java:182-187` — the **other** integer box rule.

        this((int)x, (int)y, (int)Math.ceil(width), (int)Math.ceil(height));
        bounds = new Rectangle2D.Double(x, y, width, height);
        subPixel = true;

    Truncation of the origin and a ceiling of the *size*, which is neither of `int_bounds`'
    arms — floor-and-ceiling-the-far-edge would make `Roi(3.25,2.5,7.5,5.25)` a `8x6` box at
    `3,2` by coincidence and `Roi(3.9,0,1.2,1)` a `2x1` where this rule gives `2x1` at `3,0`
    and `int_bounds` gives `3x1`. Spelled here because ij1 spells it in a constructor and
    PyFiji's one `Roi` has no constructors to spell it in.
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
    to `setIntBounds` under the **line** convention, and never touches `subPixel` — the
    constructor it opened with is `super((int)(ox1+0.5),(int)(oy1+0.5),0,0)`, the integer one.
    PyFiji's `Roi.bounds` carries a line's **endpoints** rather than that envelope
    (`ij1/roi.py:1329-1341`), so the envelope is computed here and thrown away after the box
    comes out of it.
    """
    on_path()
    from pyfiji.ij1 import roi as roi_module

    fx, fy = min(x1, x2), min(y1, y2)
    x, y, w, h = roi_module.int_bounds(fx, fy, abs(x2 - x1), abs(y2 - y1), True)
    return roi_module.Roi(x=int(x), y=int(y), width=int(w), height=int(h),
                          type=roi_module.LINE,
                          bounds=(float(x1), float(y1), float(x2), float(y2)))


def make_roi(kind: str):
    """The eleven selections, built to what ij1's constructors leave behind.

    PyFiji has one `Roi` carrying a `type` rather than ij1's eleven subclasses
    (`ij1/roi.py:16-21`), so what a constructor *does* has to be spelled out here where ij1
    spells it in a superclass call — and **three different integer-box rules** are reachable
    from the four constructors this table uses, which is why the boxes are derived by the
    three helpers above instead of copied out of `env.roi.<kind>`. A recipe that copied them
    would make `mirror_check` an assertion that the file was transcribed correctly.

    `PointRoi(int,int)` is the one that needs saying twice: it goes through the **float**
    `PolygonRoi` constructor (`PointRoi.java:113-117`), so `subPixel` is set, and then forces
    `width=1; height=1` — which is what the line convention's `int_bounds` answers for a
    zero-sized envelope anyway, so the forcing is transcribed by not being needed.
    """
    on_path()
    from pyfiji.ij1 import roi as roi_module

    if kind == "-":
        return None
    if kind == "rect":
        return roi_module.Roi(x=3, y=2, width=7, height=5, type=roi_module.RECTANGLE)
    if kind == "rectint":
        return _double_ctor_roi(roi_module.RECTANGLE, 3.0, 2.0, 7.0, 5.0)
    if kind == "rectf":
        return _double_ctor_roi(roi_module.RECTANGLE, 3.25, 2.5, 7.5, 5.25)
    if kind == "oval":
        return roi_module.Roi(x=3, y=2, width=9, height=7, type=roi_module.OVAL)
    if kind == "ovalf":
        return _double_ctor_roi(roi_module.OVAL, 3.25, 2.5, 9.0, 7.0)
    if kind == "poly":
        return _vertex_roi(kind, roi_module.POLYGON, (2, 11, 6), (1, 3, 9), False)
    if kind == "polyf":
        return _vertex_roi(kind, roi_module.POLYGON, (2.5, 11.25, 6.75), (1.5, 3.25, 9.5),
                           True)
    if kind == "line":
        return _line_roi(1, 1, 12, 9)
    if kind == "linef":
        return _line_roi(1.5, 1.25, 12.75, 9.5)
    if kind == "polyline":
        return _vertex_roi(kind, roi_module.POLYLINE, (1, 7, 13), (2, 8, 4), False)
    if kind == "point":
        return _vertex_roi(kind, roi_module.POINT, (4.0,), (3.0,), True)
    raise SystemExit(f"unknown roi {kind}")


#: The six names `roi_description` can spell, out of `Roi.getTypeAsString`'s eleven
#: (`Roi.java:2333-2357`). **Not a transcription of that method**, which ends in two
#: `instanceof` arms — `TextRoi` and `ImageRoi` — that PyFiji's single `Roi` dataclass has no
#: shape for; `ij1/roi.py:16-21` is the note about the eleven constants and the eleven classes
#: being two different elevens.
TYPE_NAMES = {0: "Rectangle", 1: "Oval", 2: "Polygon", 5: "Straight Line", 6: "Polyline",
              10: "Point"}


def roi_description(roi) -> str:
    """`env.roi.<kind>`, spelled exactly as the oracle's `roiDescription` spells it."""
    on_path()
    from pyfiji.ij1 import xy_writer

    if roi is None:
        return "<null>"
    x, y, w, h = roi.bounds_rect()
    return ";".join([TYPE_NAMES.get(roi.type, str(roi.type)), f"{x},{y},{w},{h}",
                     "true" if xy_writer.sub_pixel_resolution(roi) else "false"])


def write_synth() -> int:
    """Print every calibration and every selection, and what each recipe makes of it.

    Nothing downstream reads a file — both sides build from the rule — so this is a
    **listing**, and its job is to make a recipe edit visible before the jjs step runs rather
    than after it. `line_graph_survey.write_synth`'s wording and its reason; what it writes is
    a JSON listing rather than a pixel array, because this row's specimen has no pixels.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    listing = {"calibrations": {n: cal_description(n) for n in sorted(CALIBRATIONS)},
               "rois": {k: roi_description(make_roi(k)) for k in ROI_KINDS}}
    (SYNTH / "recipes.json").write_text(json.dumps(listing, indent=2), encoding="utf-8")
    for name, text in listing["calibrations"].items():
        print(f"cal {name:9s} {text}")
    for name, text in listing["rois"].items():
        print(f"roi {name:9s} {text}")
    print(f"\n{len(CALIBRATIONS)} calibrations, {len(ROI_KINDS)} selections under {SYNTH}")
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

    **`noroi` is expected to be `THREW`**, because `:30-31` raises on a null selection, so the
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
    print(f"{env.get('rows')} rows, {env.get('windows.constructed', '0')} window(s) built, "
          f"0 showing, separator={env.get('line.separator')!r}, "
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
    """The specimen as an `ImagePlus`: 16x12 of zeros, the case's calibration, its selection.

    The pixels are never read — `saveXYCoordinates` asks the image for a selection, a title
    and a calibration and nothing else — so they are zeros rather than a recipe, and this
    docstring is the reason there is no `build`/`digest` pair in this tool.
    """
    on_path()
    import numpy as np

    from pyfiji.ij1.image_plus import ImagePlus

    imp = ImagePlus.from_array("xyw", np.zeros((HEIGHT, WIDTH), dtype=np.uint8))
    imp.calibration = calibration(case["cal"])
    roi = make_roi(case["roi"])
    if roi is not None:
        imp.roi = roi
    return imp


def answers(name: str, case: dict) -> dict[str, str]:
    """PyFiji's whole answer for one case, keyed the way the reference's columns are."""
    on_path()
    from pyfiji.ij1 import xy_writer

    _reset()
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{name}.txt"
    if target.exists():
        target.unlink()
    imp = image(case)
    roi = imp.roi
    row = {"outcome": "OK", "message": "<null>",
           "subpixel": ("<null>" if roi is None else
                        ("true" if xy_writer.sub_pixel_resolution(roi) else "false")),
           "scaled": "true" if imp.calibration.scaled() else "false"}
    try:
        xy_writer.write_xy_coordinates(imp, target, line_separator=CRLF)
    except Exception as e:                                          # noqa: BLE001
        row["outcome"] = "THREW"
        row["message"] = _cell(str(e))
    if target.exists():
        data = target.read_bytes()
        text = data.decode("utf-8", "replace")
        parts = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        while parts and parts[-1] == "":
            parts.pop()
        row.update({"bytes": str(len(data)),
                    "md5": hashlib.md5(data).hexdigest(),
                    "lines": str(len(parts)),
                    "first": _cell(parts[0] if parts else ""),
                    "last": _cell(parts[-1] if parts else ""),
                    "body": _cell(text)})
    else:
        row.update({"bytes": "-1", "md5": "<null>", "lines": "-1", "first": "<null>",
                    "last": "<null>", "body": "<null>"})
    return row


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
            diffs.append(f"{name:10s} {column:8s} ij1={want!r} pyfiji={got!r}")
    return cells, diffs, gated, per_column


def mirror_check() -> list[str]:
    """The calibrations and selections the two sides did **not** build identically, as lines.

    The recipes here and in `tools/xy_writer_reference.js` are two spellings of one rule, and
    a reference that graded only the file would report a selection built one pixel over as a
    disagreement about the writer. This is the only assertion in this tool that is about the
    *instrument* rather than about the row.
    """
    env = read_env()
    bad = []
    for name in CALIBRATIONS:
        want, got = env.get(f"cal.{name}", MISSING), cal_description(name)
        if want != got:
            bad.append(f"cal.{name}: ij1 built {want}, this side built {got}")
    for kind in ROI_KINDS:
        want, got = env.get(f"roi.{kind}", MISSING), roi_description(make_roi(kind))
        if want != got:
            bad.append(f"roi.{kind}: ij1 built {want}, this side built {got}")
    return bad


#: The `env.fpoly.*` keys PyFiji refuses, with the reason — the float accessor's own gate,
#: separate from `GATED` above because that one is a row of the table and these are two cells
#: of the env group. Both ovals are here and it is one absence: `OvalRoi.getFloatPolygon`
#: ignores `subPixelResolution()` entirely, so an oval built from ints reaches `ShapeRoi` just
#: as one built from doubles does, and `env.fpoly.oval` and `env.fpoly.ovalf` are byte for
#: byte the same 24 points.
POLY_GATED = {
    "fpoly.oval": "OvalRoi.getFloatPolygon:337-339, an Ellipse2D flattened through ShapeRoi",
    "fpoly.ovalf": "the same override -- it does not read subPixelResolution at all",
}


def polygon_check() -> tuple[int, int, int, list[str]]:
    """`(sampled, agreed, gated, unexpected)` for the `env.poly.*` and `env.fpoly.*` groups.

    **This is the half of the reference that outlives the row.** `Roi.getPolygon` and
    `Roi.getFloatPolygon` have **eight implementations across four classes** in the pinned
    tree and any one case reaches exactly one, so a table of files grades whichever arm that
    case happened to need — seven of the eight, as it turns out, because a `Line` answers
    `:48` with a literal and never arrives at `:53`, which makes `Line.getPolygon`
    unreachable through this row entirely. The oracle records both accessors for all eleven
    selections instead, so `ij1/roi.py`'s outline surface is graded here rather than inferred
    from twenty-four files.

    It is also where `Roi.polygon` was measured into existence: the polygon family's int
    accessor rounds `xpf` **relative to `getXBase()`** and then adds the integer `x`, and
    `poly.polyf` is the one cell that can tell that from rounding the absolute vertices.
    """
    on_path()
    from pyfiji.ij1.image_plus import java_float_string
    from pyfiji.ij1.shortfall import NotTranscribed

    env = read_env()
    sampled = agreed = gated = 0
    unexpected = []
    for key, want in env.items():
        if not (key.startswith("poly.") or key.startswith("fpoly.")):
            continue
        if key in POLY_GATED:
            gated += 1
            continue
        sampled += 1
        kind = key.split(".", 1)[1]
        roi = make_roi(kind)
        try:
            if key.startswith("fpoly."):
                xs, ys = roi.float_polygon()
                got = ";".join(f"{java_float_string(x)},{java_float_string(y)}"
                               for x, y in zip(xs, ys))
            else:
                xs, ys = roi.polygon()
                got = ";".join(f"{int(x)},{int(y)}" for x, y in zip(xs, ys))
        except NotTranscribed as e:
            got = f"<refused: {e}>"
        if got == want:
            agreed += 1
        else:
            unexpected.append(f"{key}: ij1 {want!r}, this side {got!r}")
    return sampled, agreed, gated, unexpected


#: The `env.d2s.*` cells `ij1/ij.py`'s `d2s` cannot reproduce, with the mechanism. Named here
#: rather than skipped silently: a residue that is not printed is a residue nobody
#: re-examines. `docs/wayfinder/xy-writer-rows.md` §8.
D2S_RESIDUE = {
    "5.0E-5": "DecimalFormat rounds the double's **shortest decimal spelling** and Python "
              "rounds its exact binary value -- 5.0E-5 is a tie at four places and HALF_EVEN "
              "keeps the 0, where 5.0000000000000002e-05 is above the tie and rounds up",
}


def d2s_check() -> tuple[int, int, list[str]]:
    """`(sampled, agreed, unexpected)` for the `env.d2s.*` group.

    `ij1/ij.py`'s `d2s` against `IJ.d2s` itself, over the values the oracle chose: `:51` and
    `:57` are this class's only two callers and both pass 4, so every number in every file
    below goes through this one formatter. Sampled separately from the graded rows because a
    formatter disagreement and a geometry disagreement are two different findings, and a
    reference that only had rows could not tell them apart.
    """
    on_path()
    from pyfiji.ij1.ij import d2s
    from pyfiji.ij1.image_plus import java_double_string

    sampled = agreed = 0
    unexpected = []
    for key, want in read_env().items():
        if not key.startswith("d2s."):
            continue
        sampled += 1
        value = float(key[len("d2s."):])
        got = d2s(value, 4)
        if got == want:
            agreed += 1
        elif key[len("d2s."):] not in D2S_RESIDUE:
            unexpected.append(f"d2s({java_double_string(value)},4): "
                              f"ij1 {want!r}, this side {got!r}")
    return sampled, agreed, unexpected


def compare() -> int:
    """Diff PyFiji against the recorded reference, cell by cell."""
    env = read_env()
    if env.get("line.separator") != "\\r\\n":
        print(f"the reference was taken on a JVM whose line.separator is "
              f"{env.get('line.separator')!r}; this tool passes CRLF", file=sys.stderr)
        return 1
    reference = read_reference()
    mirrored = mirror_check()
    sampled, agreed, unexpected = d2s_check()
    pn, pa, pg, poly_bad = polygon_check()
    cells, diffs, gated, per_column = grade(reference)
    built = len(CALIBRATIONS) + len(ROI_KINDS)
    print(f"{built} recipes, {built - len(mirrored)} built the same on both sides")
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
    print(f"getPolygon/getFloatPolygon: {pn} outlines sampled, {pa} agree, {pg} gated")
    for name, why in sorted(POLY_GATED.items()):
        print(f"  gated {name}: {why}")
    for line in poly_bad:
        print("  UNEXPECTED " + line)
    print(f"IJ.d2s(n,4): {sampled} values sampled, {agreed} agree, "
          f"{len(D2S_RESIDUE)} known residue")
    for value, why in sorted(D2S_RESIDUE.items()):
        print(f"  {value}  {why}")
    for line in unexpected:
        print("  UNEXPECTED " + line)
    return 1 if diffs or mirrored or unexpected or poly_bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="list the recipes under build/xy-writer-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/xy_writer_reference.js under jjs")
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
