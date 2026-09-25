"""Compare PyFiji's `Analyze ▸ Tools ▸ Save XY Coordinates...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/xy_coordinates_survey.py --write-synth
    .venv/Scripts/python.exe tools/xy_coordinates_survey.py --measure
    .venv/Scripts/python.exe tools/xy_coordinates_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/xy-coordinates-rows.md`
([#408](https://github.com/aseeber/PyFiji/issues/408)).

WHAT A CASE IS, AND WHAT IS GRADED
==================================

A case is a specimen, a selection, a value for `IJ.macroRunning` and a macro options string.
What the reference records is the **file on disk** — length, md5, line count, first line and
last line, five columns that tile it — plus the Log, the selection the row left behind, and
the sequence of `IJ.showProgress` calls. Sixteen cells a case, 26 cases.

**Nothing is gated.** Every cell is an agreement and none is excused, which is
`line_graph_survey`'s position and not `avi_writer_survey`'s: this row's only absence is the
chooser, and `xy_coordinates.write_coordinates` and `write_selection_coordinates` return
everything below it.

The three cells that *are* excused are in the env table and not this one — `float.00000001`,
`float.00800000` and `float.4ceb79a3`, three bit patterns where Java 8's `Float.toString`
emits a digit shortest-round-trip does not need (JDK-4511638). `image_plus.java_float_string`
records the divergence and `--compare` prints it as a named residue rather than a failure,
because no value any specimen writes reaches it: all 220 floats the four 32-bit cases print
are reproduced exactly.

THE DOOR IS COMPUTED, NOT TABULATED
===================================

`answers` asks `xy_coordinates.takes_selection_door(imp)` which of the two writers a case
reaches, rather than carrying the answer in `CASES`. That is the whole point of the
`legacy`/`notlegacy` pair: same specimen, same rectangle, same options string, and the only
thing between them is `IJ.macroRunning`. A table that named the door per case would agree
with itself on both.

THE DIALOG IS DRIVEN, NOT TABULATED EITHER
==========================================

`background` is not read out of `CASES`. `xy_coordinates.read_dialog` builds the real
`ij1/generic_dialog.py` under the case's own macro options and reads the number back, which
is what makes `f32typed` and `f32typed2` worth having: `background=0.0123` and
`background=0.01230` are the same number spelled two ways, and
`GenericDialog.getNextNumber`'s `theText.equals(originalText)` shortcut (`:1203-1205`) gives
them different answers.

THE SEPARATOR IS PASSED, NOT TAKEN FROM THIS MACHINE
====================================================

Both writers take `line_separator`, and this tool passes `\\r\\n` — the value
`env.line.separator` recorded from the measuring JVM. `ij1/results_table.py:1170-1177`'s
arrangement and its reason: the assertion is about `PrintWriter.println` on the desktop the
reference was taken on, not about `os.linesep` on whatever runs the comparison.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "xy-coordinates-synth"
OUT = REPO / "build" / "xy-coordinates-py"
REFERENCE = REPO / "docs" / "wayfinder" / "xy-coordinates-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "xy-coordinates-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "xy_coordinates_reference.js"

MISSING = "<absent>"

#: `PrintWriter.println`'s separator on the desktop the reference was taken on, which
#: `env.line.separator` carries and `--compare` checks before it grades a cell.
CRLF = "\r\n"

#: The three `env.float.*` cells `image_plus.java_float_string` cannot reproduce, with the
#: reason. Named here rather than skipped silently: a residue that is not printed is a
#: residue nobody re-examines. `docs/wayfinder/xy-coordinates-rows.md` §6.
FLOAT_RESIDUE = {
    "00000001": "Float.MIN_VALUE -- Java 8 prints 1.4E-45 where shortest round-trip is 1.0E-45",
    "00800000": "Float.MIN_NORMAL -- 1.17549435E-38 against 1.1754944E-38",
    "4ceb79a3": "123456792.0 -- 1.23456792E8 against 1.2345679E8",
}

# --------------------------------------------------------------------- the specimens
#
# Mirrored, not shared: `tools/xy_coordinates_reference.js` spells the same arithmetic in
# JavaScript and builds its own `ImageProcessor`s from it. `env.pixels.<name>` is the
# assertion that the two rules agree, diffed by `mirror_check` before a single graded cell —
# #429's rule, and the only assertion in this tool that is about the instrument rather than
# about the row.

SPECIMENS: dict[str, dict] = {
    "g8": {"kind": "8", "w": 12, "h": 9, "slices": 1,
           "value": lambda x, y, z: (x * 7 + y * 13) % 11},
    "g16": {"kind": "16", "w": 10, "h": 8, "slices": 1,
            "value": lambda x, y, z: (x * 1013 + y * 7919) % 977},
    "f32": {"kind": "32", "w": 9, "h": 7, "slices": 1,
            "value": lambda x, y, z: (x + 1) * 0.0123456789 + y * 0.25},
    "f32nan": {"kind": "32", "w": 7, "h": 5, "slices": 1,
               "value": lambda x, y, z: (float("nan")
                                         if (x == 0 and y == 0) or (x == 3 and y == 2)
                                         else x + y * 0.5)},
    "rgb": {"kind": "rgb", "w": 8, "h": 6, "slices": 1,
            "value": lambda x, y, z: ((x * 31) & 0xFF, (y * 41) & 0xFF,
                                      ((x + y) * 17) & 0xFF)},
    "rgbdup": {"kind": "rgb", "w": 6, "h": 4, "slices": 1,
               "value": lambda x, y, z: (
                   (3, 3, 3) if (x == 0 and y == 0) else
                   (9, 0, 0) if (x == 2 and y == 1) else
                   ((x * 20 + 40) & 0xFF, (y * 30 + 50) & 0xFF, ((x * y * 7) + 60) & 0xFF))},
    "stk": {"kind": "8", "w": 6, "h": 5, "slices": 3,
            "value": lambda x, y, z: (x * 3 + y * 5 + z * 7) % 9},
    "tall": {"kind": "8", "w": 4, "h": 25, "slices": 1,
             "value": lambda x, y, z: (x * 3 + y) % 7},
}

#: Keyed by name, so there is no `join_keys` site to declare — `avi_writer_survey.SPECIMENS`'
#: shape and #429's own note about the one it should have had.
CASES: dict[str, dict] = {
    "plain": {"specimen": "g8", "roi": "-", "macro": False, "options": "", "ext": ".txt"},
    "invert": {"specimen": "g8", "roi": "-", "macro": False, "options": "invert",
               "ext": ".txt"},
    "suppress": {"specimen": "g8", "roi": "-", "macro": False, "options": "suppress",
                 "ext": ".txt"},
    "bg3": {"specimen": "g8", "roi": "-", "macro": False, "options": "background=3",
            "ext": ".txt"},
    "bgnone": {"specimen": "g8", "roi": "-", "macro": False, "options": "background=-1",
               "ext": ".txt"},
    "g16": {"specimen": "g16", "roi": "-", "macro": False, "options": "", "ext": ".txt"},
    "f32": {"specimen": "f32", "roi": "-", "macro": False, "options": "", "ext": ".txt"},
    "f32typed": {"specimen": "f32", "roi": "-", "macro": False,
                 "options": "background=0.0123", "ext": ".txt"},
    "f32typed2": {"specimen": "f32", "roi": "-", "macro": False,
                  "options": "background=0.01230", "ext": ".txt"},
    "f32inv": {"specimen": "f32", "roi": "-", "macro": False, "options": "invert",
               "ext": ".txt"},
    "f32nan": {"specimen": "f32nan", "roi": "-", "macro": False, "options": "",
               "ext": ".txt"},
    "rgb": {"specimen": "rgb", "roi": "-", "macro": False, "options": "", "ext": ".txt"},
    "rgbdup": {"specimen": "rgbdup", "roi": "-", "macro": False, "options": "",
               "ext": ".txt"},
    "stack": {"specimen": "stk", "roi": "-", "macro": False, "options": "process",
              "ext": ".txt"},
    "stack1": {"specimen": "stk", "roi": "-", "macro": False, "options": "", "ext": ".txt"},
    "stackinv": {"specimen": "stk", "roi": "-", "macro": False,
                 "options": "process invert", "ext": ".txt"},
    "tall": {"specimen": "tall", "roi": "-", "macro": False, "options": "", "ext": ".txt"},
    "tallinv": {"specimen": "tall", "roi": "-", "macro": False, "options": "invert",
                "ext": ".txt"},
    "line": {"specimen": "g8", "roi": "line", "macro": False, "options": "", "ext": ".txt"},
    "sel": {"specimen": "g8", "roi": "rect", "macro": False, "options": "", "ext": ".csv"},
    "seltxt": {"specimen": "g8", "roi": "rect", "macro": False, "options": "",
               "ext": ".txt"},
    "seloval": {"specimen": "g8", "roi": "oval", "macro": False, "options": "",
                "ext": ".csv"},
    "selpoly": {"specimen": "g8", "roi": "poly", "macro": False, "options": "",
                "ext": ".csv"},
    "selrgb": {"specimen": "rgb", "roi": "rect", "macro": False, "options": "",
               "ext": ".csv"},
    "legacy": {"specimen": "g8", "roi": "rect", "macro": True, "options": "background=0",
               "ext": ".txt"},
    "notlegacy": {"specimen": "g8", "roi": "rect", "macro": False,
                  "options": "background=0", "ext": ".txt"},
}

#: The columns `--compare` grades, in the order the reference writes them. `case`,
#: `specimen`, `roi`, `macro.running`, `options` and `ext` are the key and are not graded —
#: they are what the case *is*.
GRADED = ("outcome", "corner", "bytes", "md5", "lines", "first", "last", "log", "roi.after",
          "progress")


# --------------------------------------------------------------------- building a specimen
def build(name: str) -> np.ndarray:
    """One specimen as a `(slices, h, w)` array in the dtype `ImagePlus.from_array` wants."""
    spec = SPECIMENS[name]
    w, h, slices = spec["w"], spec["h"], spec["slices"]
    if spec["kind"] == "rgb":
        out = np.zeros((slices, h, w), dtype=np.uint32)
    elif spec["kind"] == "8":
        out = np.zeros((slices, h, w), dtype=np.uint8)
    elif spec["kind"] == "16":
        out = np.zeros((slices, h, w), dtype=np.uint16)
    else:
        out = np.zeros((slices, h, w), dtype=np.float32)
    for z in range(slices):
        for y in range(h):
            for x in range(w):
                v = spec["value"](x, y, z)
                if spec["kind"] == "rgb":
                    out[z, y, x] = (v[0] << 16) | (v[1] << 8) | v[2]
                else:
                    out[z, y, x] = v
    return out


def digest(name: str) -> str:
    """`env.pixels.<name>`, spelled exactly as `specimenDigest` in the oracle spells it.

    A semicolon-joined decimal listing rather than raw bytes, because the two sides have
    different array machinery and the same *string* is the cheapest thing both can build
    without agreeing about endianness first.
    """
    spec = SPECIMENS[name]
    parts = []
    for z in range(spec["slices"]):
        for y in range(spec["h"]):
            for x in range(spec["w"]):
                v = spec["value"](x, y, z)
                if spec["kind"] == "rgb":
                    parts.append(f"{v[0]},{v[1]},{v[2]}")
                elif spec["kind"] == "32":
                    bits = int(np.float32(v).view(np.int32))
                    parts.append(str(bits))
                else:
                    parts.append(str(int(v)))
    return hashlib.md5(";".join(parts).encode("utf-8")).hexdigest()


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files — both sides build from the rule — so this is a
    **listing**, and its job is to make a rule edit visible as a changed digest before the
    jjs step runs rather than after it. `line_graph_survey.write_synth`'s wording and its
    reason.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name, spec in SPECIMENS.items():
        arr = build(name)
        np.save(SYNTH / f"{name}.npy", arr)
        kind = "rgb" if spec["kind"] == "rgb" else f"{spec['kind']}-bit"
        print(f"{name:8s} {spec['w']:2d}x{spec['h']:<2d}x{spec['slices']} "
              f"{kind:>6s}  {digest(name)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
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
              f"{env.get('frames.up')} AWT frame(s) — the macro arm of GenericDialog or "
              f"SaveDialog was not taken", file=sys.stderr)
        return 1
    reference = read_reference()
    bad = [r["case"] for r in reference if r["outcome"] != "OK"]
    if bad or len(reference) != len(CASES):
        print(f"{len(reference)} of {len(CASES)} case(s) recorded, "
              f"{len(bad)} not OK: {', '.join(bad) or '-'}", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('windows.constructed')} dialog(s) built and "
          f"disposed, 0 showing, separator={env.get('line.separator')!r}, "
          f"encoding={env.get('file.encoding')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _reset() -> None:
    """Every singleton a drive touches, back to where it started.

    **`prefs.reset()` and no `load`** — #89's rule: `prefs.load(None)` runs ij1's own search
    and finds the install's real `IJ_Prefs.txt`, and `ResultsTable.save_as` reads
    `dontSaveRowNumbers` out of it. The oracle records `prefs.dont.save.row.numbers` for the
    same pair to be checkable.

    The three statics on `XYCoordinates` are reset too. They are never an *input* under macro
    options — `getNextBoolean` answers the key's presence and throws the widget's default
    away — but resetting them is what makes that claim falsifiable rather than assumed.
    """
    on_path()
    from pyfiji.ij1 import macro, prefs, xy_coordinates
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()
    IJ.set_macro_running(False)
    IJ.logs.clear()
    IJ.progress.clear()
    xy_coordinates.XYCoordinates.process_stack = False
    xy_coordinates.XYCoordinates.invert_y = False
    xy_coordinates.XYCoordinates.suppress = False


#: The four names `roi.after` can carry here, out of `Roi.getTypeAsString`'s eleven
#: (`Roi.java:2345-2367`). **Not a transcription of that method**, which ends in two
#: `instanceof` arms — `TextRoi` and `ImageRoi` — that PyFiji's single `Roi` dataclass has no
#: shape for; `ij1/roi.py:16-21` is the note about the eleven constants and the eleven
#: classes being two different elevens. Four names, four selections, and the mapping is
#: named here rather than hidden in an f-string.
TYPE_NAMES = {0: "Rectangle", 1: "Oval", 2: "Polygon", 5: "Straight Line"}


def make_roi(kind: str):
    """The four selections, built to the bounds the oracle's `makeRoi` builds.

    PyFiji has one `Roi` carrying a `type` rather than ij1's eleven subclasses
    (`ij1/roi.py:16-21`), so `new OvalRoi(3,2,5,4)` is a `type=OVAL` and
    `new PolygonRoi(xs, ys, 3, POLYGON)` is the vertices with the box derived from them —
    which is what `PolygonRoi.java:570-575` does too.
    """
    on_path()
    from pyfiji.ij1 import roi as roi_module

    if kind == "-":
        return None
    if kind == "rect":
        return roi_module.Roi(x=3, y=2, width=5, height=4, type=roi_module.RECTANGLE)
    if kind == "oval":
        return roi_module.Roi(x=3, y=2, width=5, height=4, type=roi_module.OVAL)
    # The box is written beside the vertices rather than derived from them —
    # `ij1/roi.py:855-864` says why: `roi_decoder` writes both, so nothing in the package
    # recomputes, and a caller that supplies vertices supplies the box too.
    if kind == "poly":
        return roi_module.Roi(x=2, y=1, width=7, height=6,
                              type=roi_module.POLYGON, xs=(2, 9, 6), ys=(1, 3, 7))
    if kind == "line":
        return roi_module.Roi(x=1, y=1, width=7, height=5,
                              type=roi_module.LINE, xs=(1, 8), ys=(1, 6))
    raise SystemExit(f"unknown roi {kind}")


def roi_name(roi) -> str:
    """How a selection is spelled in the `roi.after` column — `Roi.getTypeAsString` and the
    bounds, which is what the oracle writes."""
    if roi is None:
        return "<null>"
    x, y, w, h = roi.bounds_rect()
    return f"{TYPE_NAMES.get(roi.type, str(roi.type))}:{x},{y},{w},{h}"


def image(case: dict):
    """The specimen as an `ImagePlus`, with its selection set."""
    on_path()
    from pyfiji.ij1.image_plus import ImagePlus

    arr = build(case["specimen"])
    imp = ImagePlus.from_array(case["specimen"], arr if arr.shape[0] > 1 else arr[0])
    roi = make_roi(case["roi"])
    if roi is not None:
        imp.roi = roi
    return imp


def answers(name: str, case: dict) -> dict[str, str]:
    """PyFiji's whole answer for one case, keyed the way the reference's columns are."""
    on_path()
    from pyfiji.ij1 import macro, xy_coordinates
    from pyfiji.ij1.ij import IJ

    _reset()
    OUT.mkdir(parents=True, exist_ok=True)
    target = OUT / f"{name}{case['ext']}"
    if target.exists():
        target.unlink()
    imp = image(case)
    corner = float(xy_coordinates.pixel_values(imp.processor())[0, 0])
    IJ.set_macro_running(case["macro"])
    macro.set_options(case["options"] + (" " if case["options"] else "") + "path=[x]")
    row = {"outcome": "OK", "corner": _float_text(corner)}
    try:
        if xy_coordinates.takes_selection_door(imp):
            xy_coordinates.write_selection_coordinates(imp, target, line_separator=CRLF)
        else:
            values = xy_coordinates.read_dialog(imp)
            xy_coordinates.write_coordinates(imp, target, *values, line_separator=CRLF)
    except Exception as e:                                      # noqa: BLE001
        row["outcome"] = "THREW"
        row["threw"] = f"{type(e).__name__}: {e}"
    finally:
        macro.set_options(None)
        IJ.set_macro_running(False)
    row["log"] = _log_text(IJ.logs)
    row["roi.after"] = roi_name(imp.roi)
    row["progress"] = _progress_text(IJ.progress)
    if target.exists():
        data = target.read_bytes()
        lines = data.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
        parts = [p for p in lines.split("\n")]
        while parts and parts[-1] == "":
            parts.pop()
        row.update({"bytes": str(len(data)),
                    "md5": hashlib.md5(data).hexdigest(),
                    "lines": str(len(parts)),
                    "first": _cell(parts[0] if parts else ""),
                    "last": _cell(parts[-1] if parts else "")})
    else:
        row.update({"bytes": "-1", "md5": "<null>", "lines": "-1",
                    "first": "<null>", "last": "<null>"})
    return row


def _float_text(value: float) -> str:
    """The `corner` column — `Float.toString` of `getPixelValue(0,0)`, which is what the
    oracle records through `java.util.Objects.toString(Float)`."""
    on_path()
    from pyfiji.ij1.image_plus import java_float_string

    return java_float_string(value)


def _cell(value: str) -> str:
    """One TSV cell, escaped as the oracle escapes it."""
    if value == "":
        return "<empty>"
    return value.replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")


def _log_text(logs) -> str:
    """The Log, as `System.out.println` left it in the oracle's capture.

    **ij1 with no `ImageJ` instance writes the Log to stdout** (`IJ.java:575-578`), one
    `println` per `IJ.log` call, so each message picks up the platform separator on the way
    out. `IJ.logs` here is the list of messages; the separator is added the same way so the
    two strings are comparable.
    """
    if not logs:
        return "<empty>"
    return _cell("".join(str(message) + CRLF for message in logs))


def _progress_text(calls) -> str:
    """The `IJ.showProgress` sequence, spelled as the oracle's `ProgressBar` subclass spells
    it: `java.util.ArrayList.toString` over `Double.toString` of each fraction.

    Both sides funnel `showProgress(int,int)` into the same fraction before recording —
    ij1 at `ProgressBar.java:118-126`, PyFiji at `ij1/ij.py:581-607` — so this is one flat
    list on both and the index pair is not a second spelling.
    """
    on_path()
    from pyfiji.ij1.image_plus import java_double_string

    return "[" + ", ".join(java_double_string(v) for v in calls) + "]"


def grade(reference=None):
    """`(cells, diffs, per_column)` — the comparison, without printing any of it.

    Split out of `compare` so a mutation pass can read the number of cells a one-decision
    change moves **off the shipped derivation** rather than off a scratch script. #195's
    rule, and #338's restatement of it.
    """
    reference = read_reference() if reference is None else reference
    cells = 0
    diffs: list[str] = []
    per_column: dict[str, int] = {}
    for row in reference:
        name = row["case"]
        mine = answers(name, CASES[name])
        for column in GRADED:
            cells += 1
            want = row[column]
            got = mine.get(column, MISSING)
            if got == want:
                continue
            per_column[column] = per_column.get(column, 0) + 1
            diffs.append(f"{name:10s} {column:9s} ij1={want!r} pyfiji={got!r}")
    return cells, diffs, per_column


def mirror_check() -> list[str]:
    """The specimens the two sides did **not** build identically, as lines.

    `build` here and `buildSpecimen` there are two spellings of one recipe, and a reference
    that graded only the writers would report a pixel landing one row down as a disagreement
    about the writer. The oracle digests each specimen's own values into `pixels.<name>`;
    this digests the same rule the same way, and the pair is the only assertion in this tool
    that is about the *instrument* rather than about the row.
    """
    env = read_env()
    bad = []
    for name in SPECIMENS:
        want = env.get(f"pixels.{name}", MISSING)
        got = digest(name)
        if want != got:
            bad.append(f"{name}: ij1 built {want}, this side built {got}")
    return bad


def float_check() -> tuple[int, int, list[str]]:
    """`(sampled, agreed, residue)` for the `env.float.*` group.

    `image_plus.java_float_string` against ij1's own `Float.toString`, over the bit patterns
    the oracle chose. The three in `FLOAT_RESIDUE` are printed as a named residue; a fourth
    disagreement is a failure, which is what keeps the residue from growing quietly.
    """
    on_path()
    import struct

    from pyfiji.ij1.image_plus import java_float_string

    sampled = agreed = 0
    unexpected = []
    for key, want in read_env().items():
        if not key.startswith("float."):
            continue
        bits = key[len("float."):]
        sampled += 1
        got = java_float_string(struct.unpack(">f", bytes.fromhex(bits))[0])
        if got == want:
            agreed += 1
        elif bits not in FLOAT_RESIDUE:
            unexpected.append(f"float.{bits}: ij1 {want!r}, this side {got!r}")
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
    sampled, agreed, unexpected = float_check()
    cells, diffs, per_column = grade(reference)
    print(f"{len(SPECIMENS)} specimens, {len(SPECIMENS) - len(mirrored)} built the same "
          f"pixels on both sides")
    for line in mirrored:
        print("  " + line)
    print(f"{cells} cells over {len(reference)} rows: {cells - len(diffs)} agree, "
          f"{len(diffs)} differ, 0 gated")
    if per_column:
        print("  by column: " + ", ".join(f"{k}={v}" for k, v in sorted(per_column.items())))
    for line in diffs[:20]:
        print("  " + line)
    if len(diffs) > 20:
        print(f"  ... and {len(diffs) - 20} more")
    print(f"Float.toString: {sampled} bit patterns sampled, {agreed} agree, "
          f"{len(FLOAT_RESIDUE)} known residue")
    for bits, why in sorted(FLOAT_RESIDUE.items()):
        print(f"  {bits}  {why}")
    for line in unexpected:
        print("  UNEXPECTED " + line)
    return 1 if diffs or mirrored or unexpected else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/xy-coordinates-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/xy_coordinates_reference.js under jjs")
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
