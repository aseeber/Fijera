"""Diff PyFiji's five `ij.plugin.filter.Filler` rows against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/filler_survey.py --write-synth
    .venv/Scripts/python.exe tools/filler_survey.py --measure     # runs the oracle under jjs
    .venv/Scripts/python.exe tools/filler_survey.py --compare

`Edit > Clear`, `Edit > Clear Outside`, `Edit > Fill`, `Edit > Draw` and `Analyze > Label`
([#426](https://github.com/aseeber/PyFiji/issues/426)) — one class, two submenus, and the
first rows in this port whose answer is an **outline** rather than a transform of every
pixel. `docs/wayfinder/filler-rows.md` is the account.

WHY THE TABLE HAS A `door` GROUP AT ALL
=======================================

`Filler.java` is 233 lines and names **seventeen** distinct `ImageProcessor` methods, of
which PyFiji had five before this ticket. So the table drives the doors **twice**: once
through the class, where the argument decides which one is reached, and once directly, where
the door's own parameters are swept. A row group alone would have graded `drawDot` at one
line width and `fillOutside` on one selection, and both are where the divergence was.

THE TWO ARMS THIS ORACLE CANNOT REACH, AND THEY ARE THE SAME ABSENCE
====================================================================

`Filler.label:124` and `Filler.fill:98` both open on `IJ.isMacro()`, which is
`macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`). `macroRunning` is
private with no setter, `Interpreter.setInstance` is package-private (`Interpreter.java:2178`),
and reaching either through `IJ.run` needs a command table and therefore an ImageJ instance
— which is the launch `docs/agents/measuring.md` §3 exists to avoid. **So every row here is
measured on the arm a menu click takes**, and that is not a narrowing: PyFiji's `Executer`
sets `macroRunning` only in `executer.run` (`IJ.run`) and never on the click path, so a click
and this oracle are on the same arm of ij1's own fork, which is what
`docs/wayfinder/the-macro-fork.md` is the account of.

What that costs is written down rather than glossed: `label`'s particle and counter arms and
`fill`'s `fillValueSet` arm are transcribed from source and graded by no cell. Both are named
in `docs/wayfinder/fiji-locks.md` §3.

WHY NO FILE IS OPENED
=====================

`measuring.md` §3 and #89: resolving `ij.io.Opener` runs a static initialiser that reaches
`Prefs.load`, so a reference that opens a TIFF has read this machine's preferences before it
measures anything. Every specimen here is a constructor call over an array this file and the
oracle build from the same recipe.

**And the witness for that is the `ijPrefs` key set rather than its size**, which is this
oracle's own finding: resolving `ij.gui.PointRoi` reads two defaults out of an empty table and
writes them straight back (`PointRoi.java:61-64`, `:540`, `:568`), so `ijPrefs` holds two
entries before the first row on a run that opened nothing. `filler-env.tsv` records
`prefs.keysBefore`, `prefs.keysAfter`, `prefs.selfWritten` and `prefs.foreign`, and `measure`
below refuses the table when the last of those is non-empty. `docs/agents/measuring.md` §3
carries the hazard beside `ij.io.Opener`'s.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "filler-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "filler-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "filler-env.tsv"

# The bundled JRE, which is where `jjs` is — `measuring.md` §3. One jar on `-cp`, because
# `jjs -cp "a;b"` dies with `Illegal char <:>` (`measuring.md:572-582`).
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "filler_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The specimens, `name -> (bits, height, width, fills)`, where each fill is
#: `[y0, y1, x0, x1, value]` in numpy's half-open convention. Both languages build from this
#: recipe and the `in_md5` column is the check that they agreed — `filters_survey.SPECIMENS`'
#: arrangement and the same reason: a table joined on a specimen name is joined on nothing.
#:
#: Five rather than fifteen, because what a `Filler` row does to a pixel is decided by
#: `fill_value`/`color_value` and those are already graded cell for cell by
#: `docs/wayfinder/canvas-pixels-*.tsv`. What is *not* already graded is the **geometry** —
#: which pixels an outline touches — so the sweep here is over selections and line widths,
#: and one specimen of each pixel type is what says the geometry does not depend on the type.
SPECIMENS = {
    "plain8": (8, 16, 24, [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]),
    "tiny8": (8, 3, 5, [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]),
    "imp16": (16, 16, 24, [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]),
    "f32": (32, 16, 24, [
        [0, 16, 0, 24, -1000.0], [0, 16, 12, 24, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]),
    "rgb": (24, 16, 24, [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]),
}

SPECIMEN_ORDER = ("plain8", "tiny8", "imp16", "f32", "rgb")

#: The selections, `name -> (kind, geometry)`. Every one of them fits inside the 24x16 the
#: four full-size specimens share; `tiny8` is 5x3 and every selection hangs off it, which is
#: the clip arm and is the reason that specimen is in the table.
#:
#: `line` and `wideline` are the **same two endpoints** and differ only in stroke width,
#: because that one number is what `Filler.clear:82`, `Filler.fill:101` and
#: `Line.drawPixels:549` each fork on and they do not fork the same way.
ROIS = {
    "none": ("none", ()),
    "rect": ("rect", (3, 2, 10, 8)),
    "oval": ("oval", (3, 2, 11, 9)),
    "polygon": ("polygon", ((2, 14, 18, 8), (1, 3, 9, 13))),
    "line": ("line", (2, 3, 18, 12, 0.0)),
    "wideline": ("line", (2, 3, 18, 12, 5.0)),
    "polyline": ("polyline", ((2, 10, 18), (2, 11, 4))),
    "point": ("point", (7, 6)),
    # **The one selection whose mask has an empty border row.** The `mask` group found it:
    # `OvalRoi(0,0,2,9).getMask()` is 2x9 with rows 0 and 8 empty, so the polygon `ShapeRoi`
    # traces off it spans 2x8 and the two masks have different bounds. It is in `DOORS`
    # below so that the one box of twelve where `ShapeRoi` and `OvalRoi` disagree is graded
    # as pixels rather than argued about — see `image_processor.fill_outside`.
    "ovalthin": ("oval", (3, 2, 2, 9)),
}

#: The selections the `setup` group drives. `wideline` and `polygon` are left out of it
#: because `Filler.setup` reads only `roi.getType()` and `isLine()`, and `polyline` already
#: stands for every non-area type that is not `POINT` or `LINE`.
SETUP_ROIS = ("none", "rect", "oval", "line", "polyline", "point")

#: Every selection, in the order the `row` group drives them.
ROI_ORDER = ("none", "rect", "oval", "polygon", "line", "wideline", "polyline", "point")

#: The five arguments `Filler.run` dispatches on (`:57`, `:61`, `:63`, `:65`, `:67`), in the
#: order the class writes them — which is not the order either menu draws them.
#: `filler.MENU_ROWS` carries the label each one draws.
ARGUMENTS = ("clear", "fill", "draw", "label", "outside")

#: A sixth, and it names nothing. `Filler.setup`'s chain ends in a terminal `else`
#: (`:52-53`) rather than a refusal, so a misspelled argument gets `DOES_ALL+ROI_REQUIRED
#: +SUPPORTS_MASKING` through `IJ.setupDialog` — and `run`'s chain has no `else` at all, so
#: the click then touches nothing and reports success. `tools/macro_fork.py:460` reads that
#: terminal `else` as moving five rows; this is the cell that says what it does with a sixth.
UNKNOWN_ARGUMENT = "notanarg"

#: `setup`'s third decision, as the `state` column spells it: one plane or seventeen.
#: Seventeen because `Shadows`' and `Filters`' references used it, so the three tables are
#: comparable on the one thing they share — `IJ.setupDialog`'s stack fork.
#: The third state is the other side of one fork rather than a third stack:
#: `IJ.setupDialog`'s macro arm returns `flags+DOES_STACKS` when the options string contains
#: `stack ` and `flags` when it does not (`IJ.java:1262-1265`). `n17stack` is an options
#: string that contains it. Without that state the 17-slice rows would be indistinguishable
#: from the one-slice rows, which is what the first run of this table was.
STATE_SLICES = {"n1": 1, "n17": 17, "n17stack": 17}
STATE_ORDER = ("n1", "n17", "n17stack")

#: The options string in force while a `setup` row runs, mirroring
#: `tools/filler_reference.js`. **It names no key any dialog reads** — this class has no
#: `GenericDialog` at all — and it is installed only so `Macro.getOptions()` is non-null,
#: which is the arm of `IJ.setupDialog` that answers without a modal `YesNoCancelDialog`.
#: `docs/wayfinder/the-macro-fork.md` is the whole account.
MACRO_OPTIONS = "fillerreference=1 "
MACRO_OPTIONS_STACK = "fillerreference=1 stack "

#: The `door` group: `(door, state)` pairs, each driven over every specimen. These are the
#: `ImageProcessor` methods `Filler` reaches, swept over the parameters the class itself
#: holds fixed — which is where `drawDot`'s two arms and `fillOutside`'s four selections are.
DOORS = (
    ("fill", "bg"),                 # setGlobalBackgroundColor, setRoi(rect), fill()
    ("fill", "fg"),                 # setGlobalForegroundColor, setRoi(rect), fill()
    ("fillMask", "oval"),           # setRoi(oval), fill(getMask())
    ("fillOutside", "rect"),
    ("fillOutside", "oval"),
    ("fillOutside", "polygon"),
    ("fillOutside", "ovalthin"),    # the one box `ShapeRoi` and `OvalRoi` disagree on
    ("fillOutside", "line"),        # `:1757` — not an area, so it returns
    ("fillPolygon", "polygon"),
    ("drawRect", "1"),
    ("drawRect", "3"),
    ("drawLine", "1"),
    ("drawLine", "2"),
    ("drawLine", "3"),
    ("drawPolygon", "1"),
    ("drawDot", "1"),
    ("drawDot", "2"),
    ("drawDot", "3"),
    ("drawDot", "5"),
    ("values", "-"),                # getForegroundValue / fillValueSet, into `value`
)

#: The boxes the `mask` group sweeps, `(width, height)`.
#:
#: **The group exists to answer one question and the answer decides whether `Clear Outside`
#: can be built at all.** `ImageProcessor.fillOutside` (`:1756-1770`) does not use the
#: selection's own mask: it builds `new ShapeRoi(roi)`, XORs it with a `ShapeRoi` of the
#: whole image and fills the composite's mask. `ShapeRoi.getMask` rasterises through
#: `java.awt.geom.Area` and a `BufferedImage` — the Java2D mechanism
#: [#335](https://github.com/aseeber/PyFiji/issues/335) named and `ij1/lut_viewer.py`
#: refuses on — where `OvalRoi.getMask` is thirteen lines of integer arithmetic PyFiji
#: already has (`ij1/oval_mask.py`, #107). If the two disagree on one box, `Clear Outside`
#: needs a rasteriser; if they agree on all of them, it needs `oval_mask` and nothing else.
#:
#: Boxes chosen to include both degenerate axes, both parities in each axis, and the two the
#: `row` group uses, so the answer is not a property of one shape.
MASK_BOXES = ((1, 1), (2, 2), (3, 3), (4, 3), (5, 5), (7, 4),
              (9, 7), (11, 9), (12, 12), (16, 9), (3, 11), (2, 9))

#: The reference's columns, in order. `-` is an absent cell everywhere.
COLUMNS = ("group", "specimen", "door", "arg", "state", "roi",
           "w", "h", "bits", "in_md5", "outcome", "out_md5", "value", "probe", "note")

#: The cells `--compare` diffs. `in_md5` is checked separately and earlier — it is the join,
#: not an answer — and the shape columns are inputs.
RESULT_COLUMNS = ("outcome", "out_md5", "value", "probe", "note")


def _fill_value(v):
    """A fill's value, where `["bits", n]` is a float32 **bit pattern**.

    Mirrors the oracle's `fillValue`; no specimen here needs one and the shape is kept so
    that the two recipes cannot mean different things by the next one that does.
    """
    if isinstance(v, (list, tuple)):
        return float(np.float32(np.uint32(v[1]).view(np.float32)))
    return v


def build(name: str) -> np.ndarray:
    """The specimen `name`, as the 2-D array `Plane.pixels` wants."""
    bits, h, w, fills = SPECIMENS[name]
    a = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, value in fills:
        a[y0:y1, x0:x1] = _fill_value(value)
    return a


def digest(a) -> str:
    """MD5 of the pixel bytes, little-endian and in C order — the oracle's `pixelDigest`."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def hex64(value: float) -> str:
    """One `double` as its sixteen-hex-digit IEEE bit pattern — `Double.doubleToLongBits`.

    `getForegroundValue()` returns a `double` and Nashorn prints a Java `double` as a
    JavaScript number (`measuring.md` §1), so the `value` column carries the bits.
    """
    return f"{struct.unpack('>Q', struct.pack('>d', float(value)))[0]:016x}"


def probe_points(w: int, h: int) -> tuple[tuple[int, int], ...]:
    """Nine coordinates: the four corners, the four edge midpoints and the centre.

    Deduplicated and in a fixed order, so a 5x3 specimen yields fewer points rather than a
    repeated one. The digest is what catches a wrong pixel; this is what says *which*.
    """
    xs = (0, w // 2, w - 1)
    ys = (0, h // 2, h - 1)
    seen, out = set(), []
    for y in ys:
        for x in xs:
            if (x, y) not in seen:
                seen.add((x, y))
                out.append((x, y))
    return tuple(out)


def _cell(value, bits: int) -> str:
    """One pixel, hex and exact: 2 digits for 8-bit, 4 for 16, 8 for a float32 bit pattern
    and 8 for a packed RGB int."""
    if bits == 8:
        return f"{int(value) & 0xFF:02x}"
    if bits == 16:
        return f"{int(value) & 0xFFFF:04x}"
    if bits == 32:
        return f"{np.float32(value).view(np.uint32):08x}"
    return f"{int(value) & 0xFFFFFFFF:08x}"


def probe(a: np.ndarray, bits: int) -> str:
    """`x,y=<hex>` for each of `probe_points`, joined by `|`."""
    h, w = a.shape
    return "|".join(f"{x},{y}={_cell(a[y, x], bits)}" for x, y in probe_points(w, h))


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files: this is a **listing**, so an edit to the recipe shows
    as a changed digest here before the `jjs` step runs.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        bits, h, w, _fills = SPECIMENS[name]
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        print(f"{name:8s} {w:2d}x{h:<2d} {bits:2d}-bit {digest(a)} {probe(a, bits)}")
    print(f"wrote {len(SPECIMEN_ORDER)} specimens to {SYNTH}")
    return 0


# --------------------------------------------------------------------- the oracle
def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"]
                for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE)}


def read_reference() -> list[dict[str, str]]:
    """The committed table, read back **with CSV quoting off**.

    `csv.DictReader`'s default `quotechar` is `"`, and the oracle writes none: `cell()`
    strips tabs and newlines and nothing else. So a cell that *starts* with a double quote
    gets silently unquoted on the way in — and one does. `Filler.clearOutside:212` is
    `IJ.error("\\"Clear Outside\\" does not work with line selections.")`, quotes and all,
    and the first run of this survey reported eight disagreements where PyFiji had the
    message exactly right and the reader had eaten ij1's first and last characters.

    A reader is part of the instrument, and an instrument that edits its own input is the
    shape `docs/agents/testing-instruments.md` warns about.
    """
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument** (`rank_filters_survey.measure`'s finding): the
    oracle catches a failed row into an `outcome=THREW` cell and keeps going, so a driver
    that trusted `subprocess.call` alone would go on to `--compare` against a truncated table
    and report the hole as a divergence. `rows.threw` is the tell.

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
    # **A throw is not a hole when the oracle declared it**, and this is the ticket that had
    # to draw that distinction: `Filler.draw:118` really does dereference a null roi when the
    # class is driven without the runner in front of it, and a driver that refused the whole
    # table for it would have thrown away ij1's own answer. `EXPECTED_THROWS` in the oracle
    # is the authored half; these two rows are the guard in both directions.
    if env.get("throws.undeclared", "-") != "-":
        print(f"the oracle threw at {env.get('throws.undeclared')}, which "
              f"EXPECTED_THROWS does not declare — that is a broken oracle, not a "
              f"measurement", file=sys.stderr)
        return 1
    if env.get("throws.unseen", "-") != "-":
        print(f"EXPECTED_THROWS declares {env.get('throws.unseen')} and no row threw "
              f"there, so the declaration is about nothing", file=sys.stderr)
        return 1
    # **The witness is the key set, not `ijPrefs`' size**, and this oracle is where that
    # distinction had to be drawn: resolving `ij.gui.PointRoi` runs a static initialiser that
    # reads two defaults and writes them straight back (`PointRoi.java:61-64`, `:540`,
    # `:568`), so `ijPrefs` holds two entries before the first row and a size test would call
    # that a loaded file. `prefs.foreign` is what is left after those two are accounted for.
    if env.get("prefs.loaded") != "false":
        print(f"the JVM loaded this machine's IJ_Prefs.txt — {env.get('prefs.foreign')} "
              f"came from outside this run, so it measured this machine and not ij1 (#89) "
              f"— the reference is not usable", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"instance={env.get('ij.instance')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def _plane(name: str):
    """The specimen as a `Plane`, **with the display range ij1's constructor scanned.**

    `new ShortProcessor(w, h, pixels, null)` and `new FloatProcessor(...)` both end in
    `findMinAndMax()`, so a processor handed to a command has a range before anything draws
    on it. A bare `Plane` has `dmin is None and dmax is None`, and that is the literal test
    `image_processor.color_value` makes for ij1's *unset* arm (`ShortProcessor.java:990`) —
    the arm that also calls `setMinAndMax(0,255)` and which `color_value` refuses rather
    than half-answer.

    So the first run of this survey refused forty rows, and every one of them was this:
    the port was right and the specimen was not a processor. `reset_min_and_max` is the
    scan, and putting it here rather than in `color_value` is deliberate — a `color_value`
    that scanned would be answering a question ij1 answers in the constructor.
    """
    from pyfiji.ij1 import image_plus, image_processor
    from pyfiji.ij1.image_processor import Plane

    bits = SPECIMENS[name][0]
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16,
                  32: image_plus.GRAY32, 24: image_plus.COLOR_RGB}[bits]
    plane = Plane(pixels=build(name), image_type=image_type)
    if bits in (16, 32):
        plane = image_processor.reset_min_and_max(plane)
    return plane


def _image(name: str, slices: int, roi_name: str = "none"):
    """An `ImagePlus` of `slices` copies of the specimen, with `roi_name` selected."""
    from pyfiji.ij1 import image_plus

    arr = np.repeat(build(name)[None, :, :], slices, axis=0)
    imp = image_plus.ImagePlus(name, arr if slices > 1 else arr[0])
    imp.roi = make_roi(roi_name)
    return imp


def make_roi(name: str):
    """One entry of `ROIS` as PyFiji's `Roi` — the dataclass, keyed by `type`.

    **`Roi` here is one class where ij1 has eleven** (`ij1/roi.py`'s own opening), so what
    the oracle spells as `new OvalRoi(3,2,11,9)` is spelled as a `type` field. The
    `xs`/`ys` vertices and the `bounds` endpoint pair are the two fields that carry what a
    subclass carries in ij1, and `stroke_width` is the third — which is the one
    `Filler.clear:82` and `Line.drawPixels:549` fork on.
    """
    from pyfiji.ij1 import roi as roi_module

    kind, g = ROIS[name]
    if kind == "none":
        return None
    if kind == "rect":
        return roi_module.Roi(x=g[0], y=g[1], width=g[2], height=g[3],
                              type=roi_module.RECTANGLE)
    if kind == "oval":
        return roi_module.Roi(x=g[0], y=g[1], width=g[2], height=g[3],
                              type=roi_module.OVAL)
    if kind in ("polygon", "polyline"):
        xs, ys = g
        x0, y0 = min(xs), min(ys)
        return roi_module.Roi(
            x=x0, y=y0, width=max(xs) - x0, height=max(ys) - y0,
            type=roi_module.POLYGON if kind == "polygon" else roi_module.POLYLINE,
            xs=tuple(xs), ys=tuple(ys))
    if kind == "line":
        x1, y1, x2, y2, width = g
        return roi_module.Roi(
            x=min(x1, x2), y=min(y1, y2), width=abs(x2 - x1), height=abs(y2 - y1),
            type=roi_module.LINE, bounds=(float(x1), float(y1), float(x2), float(y2)),
            stroke_width=width, sub_pixel=True)
    return roi_module.Roi(x=g[0], y=g[1], width=0, height=0, type=roi_module.POINT,
                          xs=(g[0],), ys=(g[1],))


def _as_double(plane, value) -> float:
    """What `getForegroundValue()` would return for a fill value — and on RGB that is a
    **signed** int widened to a double.

    `ColorProcessor.fgColor` is an `int` (`ColorProcessor.java:39`) and `getForegroundValue`
    returns it as a `double` (`:134-136`), so white is `0xFFFFFFFF` as a value and `-1.0` as
    a foreground value. PyFiji's `color_value` returns `np.uint32`, which is the same
    thirty-two bits read the other way — `4294967295.0`.

    So this is a **reading** and not a conversion the port owes: `fill` writes the same
    word either way, and the only place the sign is observable is a cell that prints the
    number. The first run of this survey put the unsigned form in the `value` column and
    called ij1 wrong; it was the column that was wrong.
    """
    from pyfiji.ij1 import image_plus

    if plane.image_type == image_plus.COLOR_RGB:
        return float(np.int32(np.uint32(value)))
    return float(value)


def _flatten(message) -> str:
    """One `IJ.error` message as the table spells it — the oracle's `cell()` rule, this side.

    `cell()` replaces every tab, carriage return and newline with a space, because a TSV
    cannot carry one. **`Filler.label`'s message has a newline inside it**
    (`Filler.java:125`, between `Analyze>` and `Set Measurements`), so eight rows of the
    reference carry the flattened form and PyFiji's `filler.LABEL_REFUSAL` carries ij1's
    real string with the break in it. Flattening here rather than storing the flat form is
    the direction that keeps the port honest: what a PyFiji dialog would show is what ij1
    shows, and the table's spelling is the table's business.
    """
    if not message:
        return "-"
    for ch in ("\t", "\r", "\n"):
        message = message.replace(ch, " ")
    return message


def _out(plane, bits: int) -> tuple[str, str]:
    """The `out_md5`/`probe` pair for a `Plane` PyFiji produced."""
    return digest(plane.pixels), probe(plane.pixels, bits)


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    **Shared with `tests/test_filler.py` on purpose** — `filters_survey.pyfiji_row`'s
    arrangement. Two spellings of *"what PyFiji answers"* is how a survey and a suite drift
    apart, and one function read by both is how they cannot.

    A `NotTranscribed` becomes `outcome=REFUSED` with its message in `note`, which
    `--compare` counts separately from a disagreement: a refusal is PyFiji declining to
    answer and a disagreement is PyFiji answering wrongly, and collapsing the two would let
    a row that was never built read as a row that was built wrong.
    """
    from pyfiji.ij1.shortfall import NotTranscribed

    try:
        return _drive(row)
    except NotTranscribed as exc:
        return {"outcome": "REFUSED", "out_md5": "-", "value": "-", "probe": "-",
                "note": str(exc)}


def _drive(row: dict[str, str]) -> dict[str, str]:
    group = row["group"]
    if group == "setup":
        return _drive_setup(row)
    if group in ("row", "type"):
        return _drive_row(row)
    if group == "door":
        return _drive_door(row)
    if group == "mask":
        return _drive_mask(row)
    raise AssertionError(f"no driver for group {group!r}")


def _blank(row):
    return {"outcome": "OK", "out_md5": "-", "value": "-", "probe": "-", "note": "-"}


def _drive_setup(row: dict[str, str]) -> dict[str, str]:
    """`Filler.setup(arg, imp)` — the flag word, and the message when it returns `DONE`."""
    from pyfiji.ij1 import filler, macro
    from pyfiji.ij1.ij import IJ

    imp = _image(row["specimen"], STATE_SLICES[row["state"]], row["roi"])
    # The same options the oracle installs, and for the same reason: `IJ.setupDialog`'s
    # stack arm is a modal dialog unless `Macro.getOptions()` answers instead.
    macro.set_options(MACRO_OPTIONS_STACK if row["state"] == "n17stack"
                      else MACRO_OPTIONS)
    IJ.get_error_message()                                    # clear any earlier message
    f = filler.Filler()
    try:
        flags = f.setup(row["arg"], imp)
    finally:
        macro.set_options(None)
    message = IJ.get_error_message()
    out = _blank(row)
    out["value"] = str(flags)
    out["note"] = _flatten(message)
    return out


def _drive_row(row: dict[str, str]) -> dict[str, str]:
    """`setup` then `run` — a whole menu row, on one slice."""
    from pyfiji.ij1 import filler, plugin_filter
    from pyfiji.ij1.ij import IJ

    name = row["specimen"]
    bits = SPECIMENS[name][0]
    imp = _image(name, 1, row["roi"])
    IJ.get_error_message()
    f = filler.Filler()
    flags = f.setup(row["arg"], imp)
    out = _blank(row)
    out["value"] = str(flags)
    plane = _plane(name)
    if flags != plugin_filter.DONE:
        # The rectangle `PlugInFilterRunner.prepareProcessor` would have set, and nothing
        # else: every mask these five arms want they take off `self.roi`, which is where
        # `ip.setRoi(roi)` put ij1's.
        rect = imp.roi.bounds_rect() if imp.roi is not None else None
        try:
            plane = f.run(plane, roi=rect)
        except AttributeError as exc:
            # ij1's NullPointerException, in Python. `EQUIVALENT_THROWS` is the translation
            # and `compare` is where the two are held against each other.
            out["outcome"] = "THREW"
            out["out_md5"] = "-"
            out["probe"] = "-"
            out["note"] = type(exc).__name__
            return out
    out["out_md5"], out["probe"] = _out(plane, bits)
    out["note"] = _flatten(IJ.get_error_message())
    return out


def _drive_door(row: dict[str, str]) -> dict[str, str]:
    """One `ImageProcessor` method, with the class taken out of the way."""
    from pyfiji.ij1 import image_processor as ip

    name, door, state = row["specimen"], row["door"], row["state"]
    bits = SPECIMENS[name][0]
    plane = _plane(name)
    out = _blank(row)
    if door == "values":
        out["value"] = (f"{hex64(ip.foreground_value(plane))}/"
                        f"{'true' if ip.fill_value_set(plane) else 'false'}/"
                        f"{hex64(_as_double(plane, ip.global_foreground_value(plane)))}/"
                        f"{hex64(_as_double(plane, ip.global_background_value(plane)))}")
        return out
    if door == "fill":
        value = (ip.global_background_value(plane) if state == "bg"
                 else ip.global_foreground_value(plane))
        plane = ip.fill(plane, ROIS["rect"][1], value)
    elif door == "fillMask":
        value = ip.global_foreground_value(plane)
        rect = ROIS["oval"][1]
        plane = ip.fill(plane, rect, value, ip.roi_mask(plane, make_roi("oval")))
    elif door == "fillOutside":
        plane = ip.fill_outside(plane, make_roi(state),
                                ip.global_background_value(plane))
    elif door == "fillPolygon":
        xs, ys = ROIS["polygon"][1]
        plane = ip.fill_polygon(plane, xs, ys, ip.global_foreground_value(plane))
    elif door == "drawRect":
        x, y, w, h = ROIS["rect"][1]
        plane = ip.draw_rect(plane, x, y, w, h,
                             ip.global_foreground_value(plane), int(state))
    elif door == "drawLine":
        x1, y1, x2, y2, _w = ROIS["line"][1]
        plane = ip.draw_line(plane, x1, y1, x2, y2,
                             ip.global_foreground_value(plane), int(state))
    elif door == "drawPolygon":
        xs, ys = ROIS["polygon"][1]
        plane = ip.draw_polygon(plane, xs, ys,
                                ip.global_foreground_value(plane), int(state))
    elif door == "drawDot":
        plane = ip.draw_dot(plane, 7, 6, ip.global_foreground_value(plane), int(state))
    else:
        raise AssertionError(f"no driver for door {door!r}")
    out["out_md5"], out["probe"] = _out(plane, bits)
    return out


def _drive_mask(row: dict[str, str]) -> dict[str, str]:
    """The `MASK_BOXES` question: does PyFiji's oval mask equal ij1's rasterised one?

    PyFiji has one answer where ij1 has two, which is the whole finding — so this returns
    that one digest twice, and a `value` cell of `<a>/<b>` with `a != b` in the reference
    would be a disagreement here rather than a silent pass.
    """
    from pyfiji.ij1 import oval_mask, roi as roi_module
    from pyfiji.ij1.polygon_filler import traced_polygon_mask

    w, h = int(row["w"]), int(row["h"])
    own = np.asarray(oval_mask.get_mask(w, h), dtype=np.uint8)
    # ij1's other route, through the two classes `ShapeRoi.getMask` actually uses:
    # `OvalRoi.getPolygon()` traces the mask (`roi.oval_polygon`) and `PolygonFiller` fills
    # the trace back in. PyFiji has both, so this is the same derivation and not a model of
    # one — the only thing `ShapeRoi` adds is the box it builds the array at, which is what
    # `_on_canvas` takes back out.
    xs, ys = roi_module.oval_polygon(0, 0, w, h)
    x0, y0, refilled = traced_polygon_mask(list(xs), list(ys), len(xs))
    refilled = np.asarray(refilled, dtype=np.uint8)
    out = _blank(row)
    out["value"] = (f"{digest(_on_canvas(own, 0, 0))}/"
                    f"{digest(_on_canvas(refilled, x0, y0))}")
    out["note"] = f"{int((own != 0).sum())}/{int((refilled != 0).sum())}"
    return out


#: The `mask` group's canvas, mirroring `tools/filler_reference.js`' `CANVAS`. Big enough
#: for every box in `MASK_BOXES` at its own origin, and fixed so that two masks of different
#: array shapes marking the same pixels digest the same.
MASK_CANVAS = 32


def _on_canvas(mask: np.ndarray, x: int, y: int) -> np.ndarray:
    """One mask drawn into the shared canvas at `(x, y)` — the `mask` group's unit.

    **The canvas is what turns a comparison of two arrays into a comparison of two pixel
    sets**, and the group needs that because ij1's two routes to an oval's mask disagree
    about the array and not about the pixels: `OvalRoi(0,0,2,9).getMask()` is 2x9 with its
    first and last rows empty, and the polygon `ShapeRoi` traces off it spans the seven rows
    in between — so `ShapeRoi` builds an 8-row array where `OvalRoi` built a 9-row one. Both
    mark the same fourteen pixels. Digesting the arrays would call that a divergence;
    digesting the canvas calls it what it is, and `image_processor.fill_outside` — whose
    whole correctness rests on the pixel set — is the caller that agrees.
    """
    canvas = np.zeros((MASK_CANVAS, MASK_CANVAS), dtype=np.uint8)
    h, w = mask.shape
    canvas[y:y + h, x:x + w][mask != 0] = 255
    return canvas


#: What a Java throw is called when Python makes it — the one translation this table needs,
#: written down once rather than fudged at the comparison.
#:
#: **One entry, and it is the same event in two languages.** `Filler.draw:118` dereferences
#: the selection `setup` left null; ij1 calls that `java.lang.NullPointerException` and
#: CPython calls it `AttributeError`, and there is no third possibility for either — both
#: are *"a method was asked of nothing"*. Every other cell of this table is compared as a
#: string, and this one is compared through here because comparing the two spellings
#: directly would be asking a port to reproduce a language's exception names.
#:
#: A reference row whose `note` is not a key here and whose `outcome` is `THREW` is a
#: **disagreement**, not a pass: an untranslated throw is exactly the case where PyFiji
#: threw for its own reason.
EQUIVALENT_THROWS = {
    "java.lang.NullPointerException": ("AttributeError", "TypeError"),
}


def compare() -> int:
    """Diff every reference row against PyFiji and print a one-line score."""
    rows = read_reference()
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the recipe now makes {have}, the reference "
                  f"measured {'/'.join(sorted(want))} — the join is broken and the "
                  f"answers below would be diffed against the wrong pixels",
                  file=sys.stderr)
            return 1
    agree = disagree = refused = 0
    for row in rows:
        ours = pyfiji_row(row)
        key = (f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
               f"/{row['state']}/{row['roi']}")
        if ours["outcome"] == "REFUSED":
            refused += 1
            print(f"REFUSED {key}: {ours['note']}")
            continue
        if row["outcome"] == "THREW":
            accepted = EQUIVALENT_THROWS.get(row["note"], ())
            if ours["outcome"] == "THREW" and ours["note"] in accepted:
                agree += len(RESULT_COLUMNS)
            else:
                disagree += len(RESULT_COLUMNS)
                print(f"{key}: ij1 threw {row['note']!r} and PyFiji answered "
                      f"{ours['outcome']} {ours['note']!r}")
            continue
        for column in RESULT_COLUMNS:
            if row[column] == ours[column]:
                agree += 1
            else:
                disagree += 1
                print(f"{key} {column}: ij1 {row[column]!r} != PyFiji {ours[column]!r}")
    cells = agree + disagree
    print(f"{len(rows)} rows, {cells} cells: {agree} agree, {disagree} disagree, "
          f"{refused} rows refused")
    return 1 if disagree or refused else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build every specimen under build/ and list its digest")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/filler_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the committed reference, row by row")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "src"))
    raise SystemExit(main())
