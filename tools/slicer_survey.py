"""Compare PyFiji's `Image ▸ Stacks ▸ Reslice [/]...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/slicer_survey.py --write-synth
    .venv/Scripts/python.exe tools/slicer_survey.py --measure
    .venv/Scripts/python.exe tools/slicer_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/reslice-rows.md`
([#386](https://github.com/aseeber/PyFiji/issues/386)).

FOUR GROUPS, AND NONE OF THEM IS GATED
======================================

    statics   the four `private static`s the dialog remembers, the `starts` array, and
              whether `Slicer.java:29`'s field initialiser tracks `Prefs`' bit 29 — asked
              with the preference planted **both** ways, because the ambient value is a
              different question on the two sides (see below).
    reslice   the output image: its title, its shape, its bit depth, its calibration, its
              display range, its LUT, an MD5 over every plane in stack order, and whether
              output slices 1 and 2 hold the same pixels.
    source    what the click did to the image it was handed — the selection, the
              calibration, ij1's last error message, and the four statics afterwards.
    size      `getOutputStackSize` and `d2s`, driven by reflection on the oracle's side
              because their one live caller is a `GenericDialog` message string.

**This is the first survey in this family with no gate at all.** `ij1/slicer.py` raises in
exactly one place — `draw_line`, which `run:436-437` skips whenever `IJ.isMacro()` — and every
case here is macro-driven, so no cell is a measured absence. `compare()` still prints a gated
count, because a survey that could not report one would be asserting its own result.

THE PREFERENCE THIS ROW OWNS IS THE ONE THING THE TWO SIDES ANSWER DIFFERENTLY
=============================================================================

`Prefs.avoidResliceInterpolation` is bit 29 of `prefs.options` and is in ij1's own
`defaultOptions` (`Prefs.java:552`), so the shipped answer is **true**. But the static is
assigned only inside `loadOptions`, so a JVM that never loaded a preferences file answers
Java's **false** — which is the oracle's JVM, by #89's rule. `prefs.bit` on this side answers
the shipped word.

That is a difference between *what was asked*, not between the two ports: the reference
records the unloaded value as `avoidResliceInterpolation.unloaded` in the env table and
compares the question both sides can answer — whether the field initialiser tracks the bit,
with the bit planted each way. `_reset` below plants it false, exactly as the oracle's
`resetStatics` does, so the two are in the same state before every case.

NOTHING IS OPENED AND NOTHING IS SHOWN
======================================

`run:87` is `imp2.show()`. On the oracle's side `IJ.macroRunning` is planted true and there is
no ImageJ instance, so `ImagePlus.java:496`'s first arm is `setTempCurrentImage` and a return;
on this side `image_plus.show_listener` is a one-line lambda that does the same thing, which is
`montage_survey`'s arrangement and for its reason — the door under test is `run`, not the
window it would open.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import math
import pathlib
import subprocess
import sys
import threading

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "reslice-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "reslice-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "reslice-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "slicer_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 24: np.uint32, 32: np.float32}

#: The oracle's `SPECIMENS`, `[bits, slices, h, w, nc, nz, nt, invertedLut]`.
SPECIMENS: dict[str, list] = {
    "z8": [8, 7, 5, 6, 1, 7, 1, False],
    "z16": [16, 5, 6, 5, 1, 5, 1, False],
    "f32": [32, 4, 5, 6, 1, 4, 1, False],
    "rgb": [24, 3, 4, 5, 1, 3, 1, False],
    "one": [8, 1, 4, 4, 1, 1, 1, False],
    "inv8": [8, 4, 5, 6, 1, 4, 1, True],
    "hyz": [8, 12, 4, 5, 2, 3, 2, False],
    "tlap": [8, 8, 4, 5, 2, 1, 4, False],
}
SPECIMEN_ORDER = ("z8", "z16", "f32", "rgb", "one", "inv8", "hyz", "tlap")

#: The oracle's `POLY_X`/`POLY_Y` and `FREE_X`/`FREE_Y`.
POLY_X, POLY_Y = (0, 3, 5), (0, 2, 1)
FREE_X, FREE_Y = (0, 1, 2, 3, 4, 5), (0, 1, 1, 2, 2, 3)

MISSING = "<absent>"


def value_at(name: str, s: int, x: int, y: int):
    """One pixel of one slice — the oracle's `valueAt`, character for character."""
    if name == "f32":
        return np.float32((s * 2.5) + (x * 0.25) - (y * 1.5))
    if name == "z16":
        return (s * 4099 + x * 313 + y * 37) % 65536
    if name == "rgb":
        return (((s * 40 + x * 9) % 256) * 65536
                + ((s * 17 + y * 11) % 256) * 256
                + ((s * 5 + x * 3 + y * 7) % 256))
    if name == "z8":
        return (s * 7 + x * 3 + y) % 256
    if name == "one":
        return (x * 7 + y * 3) % 256
    if name == "inv8":
        return (s * 13 + x * 5 + y * 2) % 256
    if name == "hyz":
        return (s * 19 + x * 3 + y * 2) % 256
    return (s * 23 + x * 5 + y * 3) % 256                          # tlap


def build(name: str) -> np.ndarray:
    """One specimen as ADR 0007's canonical `(nT, nZ, nC, H, W)` array.

    The slices are filled in ij1's **flat stack order** and then reshaped, which is the
    whole of the mapping: `getStackIndex` is `(t-1)*nC*nZ + (z-1)*nC + c`, and that is the
    C order of `(nT, nZ, nC)` plus one. So a reshape is the relabelling and nothing moves.
    """
    bits, n, h, w, nc, nz, nt, _inv = SPECIMENS[name]
    flat = np.empty((n, h, w), dtype=DTYPE[bits])
    for k in range(1, n + 1):
        for y in range(h):
            for x in range(w):
                flat[k - 1, y, x] = value_at(name, k, x, y)
    return flat.reshape(nt, nz, nc, h, w)


def inverting_palette() -> np.ndarray:
    """The oracle's `invertingLut()` — a descending grey ramp, which is what
    `ImagePlus.isInvertedLut` tests for (`getRed(0)>getRed(255)`)."""
    ramp = np.arange(255, -1, -1, dtype=np.uint8)
    return np.stack([ramp, ramp, ramp], axis=1)


def digest(arr: np.ndarray) -> str:
    """Every plane in stack order, as one digest — **big-endian** raw bytes in C order.

    The oracle fills a `ByteBuffer` at `ByteOrder.BIG_ENDIAN`, which is Java's own order and
    not this machine's. An 8-bit specimen has no order to get wrong and is the control that
    says the rest of the pipeline is right when a 16-bit one disagrees.
    """
    a = np.ascontiguousarray(arr)
    if a.dtype == np.uint8:
        return hashlib.md5(a.tobytes()).hexdigest()
    if a.dtype == np.uint32:                                       # the RGB specimen
        return hashlib.md5(a.astype(">u4").tobytes()).hexdigest()
    return hashlib.md5(a.astype(a.dtype.newbyteorder(">")).tobytes()).hexdigest()


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files — both sides build from the rule — so this is a
    **listing**, and its job is to make a rule edit visible as a changed digest before the
    jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits, n, h, w, nc, nz, nt, inv = SPECIMENS[name]
        print(f"{name:6s} {w:2d}x{h:<2d} x{n:<3d} {bits:2d}-bit  "
              f"{nc},{nz},{nt}  {'inv' if inv else '   '}  {digest(a)}")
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
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would
    go on to `--compare` against a truncated table and report the hole as agreement.
    `rows.threw` is the tell.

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
    if env.get("rows.threw") != "0":
        print(f"the oracle recorded {env.get('rows.threw')} THREW rows; see the `value` "
              f"column of {REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so Prefs.avoidResliceInterpolation "
              "answered the team's options word and not ij1's field initialiser (#89) — the "
              "reference is not usable", file=sys.stderr)
        return 1
    if env.get("prefs.written", "-") != "-":
        print(f"the oracle left {env.get('prefs.written')} in the preference table",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"cases={env.get('cases.driven')}, instance={env.get('ij.instance')}, "
          f"headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _reset():
    """Every singleton a drive touches, back to where it started.

    **`prefs.reset()` and no `load`**, which is where #89's rule reaches *this* side, and
    then one plant on top of it: the oracle's `resetStatics` sets
    `Prefs.avoidResliceInterpolation` to `false` per case, so bit 29 of `prefs.options` is
    cleared here to match. Without it the two sides would start every case with the field
    initialiser at different values — and `showDialog:278` would then hide the difference
    on every macro-driven case and show it on none, which is the worst of both.

    `image_plus.show_listener` is `run:87`'s door; see the module docstring.
    """
    on_path()
    from pyfiji.ij1 import image_plus, macro, prefs, slicer
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()
    slicer.reset()                                                 # `:20-23`
    mask = prefs.AVOID_RESLICE_INTERPOLATION_BIT.mask
    prefs.set(prefs.OPTIONS, prefs.get(prefs.OPTIONS) & ~mask)
    IJ.last_error_message = None
    image_plus.show_listener = lambda i: (WindowManager.set_current_image(i), "shown")[1]


def image(name: str, cal_name: str, roi_name: str):
    """The specimen as an `ImagePlus`, calibrated and selected — the oracle's four lines."""
    on_path()
    from pyfiji.ij1.image_plus import ImagePlus, Lut

    _bits, _n, _h, _w, nc, nz, nt, inv = SPECIMENS[name]
    kw = {"luts": [Lut(inverting_palette())]} if inv else {}
    imp = ImagePlus.from_array(name, build(name), **kw)
    imp.set_dimensions(nc, nz, nt)
    calibrate(imp, cal_name)
    roi = make_roi(roi_name)
    if roi is not None:
        imp.roi = roi
    return imp


def calibrate(imp, name: str) -> None:
    """The oracle's `calibrate`, recipe for recipe.

    `Calibration.setUnit` is what makes `scaled()` true, so every recipe but `raw` sets it
    first — see the oracle's table for what each one is for.
    """
    if name == "raw":
        return
    cal = imp.calibration
    cal.set_unit("micron")
    if name == "space":
        cal.pixel_width, cal.pixel_height = 0.5, 0.25
    if name == "depth":
        cal.pixel_width, cal.pixel_height, cal.pixel_depth = 0.5, 0.5, 1.3
    if name == "aniso":
        cal.pixel_width, cal.pixel_height, cal.pixel_depth = 1.0, 2.0, 1.0
    if name == "negdep":
        cal.pixel_width, cal.pixel_depth = 0.5, -0.7
    if name == "zerow":
        cal.pixel_width, cal.pixel_depth = 0.0, 1.0
    imp.set_calibration(cal)


def make_roi(name: str):
    """The oracle's `makeRoi`.

    **ADR 0007 §6 is why this side assigns a `type` where the oracle names a class.** ij1 has
    `OvalRoi`, `Line` and `PolygonRoi` as subclasses and PyFiji has one `Roi` carrying the
    type; a line's endpoints live in `bounds` (`roi.py:1329-1341`) and a polygon's vertices
    in `xs`/`ys`, **absolute** where ij1's `getXCoordinates` are bounds-relative. The box is
    written out here because `Roi.bounds_rect` reads stored fields where ij1's
    `PolygonRoi.getBounds` derives them from the vertices (`PolygonRoi.java:570-575`).
    """
    if name == "none":
        return None
    on_path()
    from pyfiji.ij1 import roi as roi_module

    if name == "rect":
        return roi_module.Roi(1, 1, 4, 3)
    if name == "oval":
        oval = roi_module.Roi(1, 1, 3, 3)
        oval.type = roi_module.OVAL
        return oval
    if name in ("hline", "vline", "obliq", "vlong"):
        x1, y1, x2, y2 = {"hline": (1, 1, 5, 1), "vline": (1, 0, 1, 4),
                          "obliq": (0, 0, 5, 3), "vlong": (2, 0, 2, 7)}[name]
        box = _line_box(min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1))
        line = roi_module.Roi(*box)
        line.type = roi_module.LINE
        line.bounds = (float(x1), float(y1), float(x2), float(y2))
        return line
    xs, ys = (POLY_X, POLY_Y) if name == "poly" else (FREE_X, FREE_Y)
    box = _line_box(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
    poly = roi_module.Roi(*box, xs=tuple(xs), ys=tuple(ys))
    poly.type = roi_module.POLYLINE if name == "poly" else roi_module.FREELINE
    return poly


def _line_box(x, y, width, height):
    """`Roi.setIntBounds`'s **line** arm, Roi.java:532-536 — the box an open line reports.

        x = (int)Math.floor(bounds.x + 0.5);
        width = (int)Math.floor(bounds.x + bounds.width + 1.5) - x;

    A whole pixel wider and taller than the span, because *"for PointRois & open lines,
    ensure the 'draw' area is enclosed"* — so a horizontal line from (1,1) to (5,1) reports
    `1,1,5,1` and not `1,1,4,0`. Written out here because PyFiji's `Roi` stores the box
    where `Line` and `PolygonRoi` derive it, and `Slicer.getOutputStackSize:738-741` and
    `doIrregularSetup:596-597` both read it back.

    **And it is the opposite rounding from the endpoints it is derived from** — `floor(v+0.5)`
    here against `(int)v` at `Line.java:362`, which `slicer._line_int` records.
    """
    return (math.floor(x + 0.5), math.floor(y + 0.5),
            math.floor(x + width + 1.5) - math.floor(x + 0.5),
            math.floor(y + height + 1.5) - math.floor(y + 0.5))


def _jstr(value) -> str:
    """Java's `"" + x`, where a boolean prints lower case and a null prints `null`."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _first_two_agree(imp) -> str:
    """The oracle's `firstTwoAgree` — the `ortho` finding as a cell rather than an inference."""
    if imp.stack_size() < 2:
        return "n/a"
    first = imp.plane(*imp.position_from_index(1))
    second = imp.plane(*imp.position_from_index(2))
    return "true" if np.array_equal(first, second) else "false"


def _roi_cell(imp) -> str:
    """The oracle's `roiCell` — the type and the bounding box, or `none`."""
    roi = imp.roi
    if roi is None:
        return "none"
    x, y, w, h = roi.bounds_rect()
    return f"{roi.type}:{x},{y},{w},{h}"


def _volume(imp) -> np.ndarray:
    """Every plane in stack order, as the array `digest` wants."""
    on_path()
    from pyfiji.ij1 import image_stack

    stack = image_stack.stack_of(imp)
    return np.stack([np.ascontiguousarray(stack.get_pixels(n))
                     for n in range(1, stack.size() + 1)])


_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    """The four columns that name one drive — **and `group` is deliberately not among them**.

    One `run` produces both the `reslice` rows and the `source` rows of a case, so keying on
    the group would drive every click twice and read the second one's statics. The two groups
    that are not clicks carry their own coordinates and cannot collide with a click's: the
    `statics` rows are all `-`, and the `size` rows name specimens (`big8` and friends) that
    no case above uses.
    """
    return (row["specimen"], row["cal"], row["roi"], row["options"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends fifteen rows of `reslice` and eleven
    of `source` on one `run`, and a second drive of the same click would measure the statics
    the first one left behind.

    The two non-click groups are **not** cached: `_drive_statics` and `_drive_size` are a
    handful of calls each and caching them would put a second kind of thing in `_CASES`,
    whose length is what `--compare` reports as the number of clicks.
    """
    if row["group"] == "statics":
        return _drive_statics()
    if row["group"] == "size":
        return _drive_size(row)
    key = case_key(row)
    if key not in _CASES:
        _CASES[key] = _drive(row)
    return _CASES[key]


def _drive_statics() -> dict:
    """The class's memory, and whether `:29` tracks the preference bit — planted both ways."""
    on_path()
    from pyfiji.ij1 import prefs, slicer

    _reset()
    mask = prefs.AVOID_RESLICE_INTERPOLATION_BIT.mask
    prefs.set(prefs.OPTIONS, prefs.get(prefs.OPTIONS) | mask)
    nointerp_true = slicer.Slicer().nointerpolate
    prefs.set(prefs.OPTIONS, prefs.get(prefs.OPTIONS) & ~mask)
    nointerp_false = slicer.Slicer().nointerpolate
    return {"outcome": "OK",
            "starts.length": str(len(slicer.STARTS)),
            "starts[0]": slicer.STARTS[0],
            "starts[1]": slicer.STARTS[1],
            "starts[2]": slicer.STARTS[2],
            "starts[3]": slicer.STARTS[3],
            "startAtS.initial": slicer.START_AT_S,
            "rotateS.initial": _jstr(slicer.ROTATE_S),
            "flipS.initial": _jstr(slicer.FLIP_S),
            "sliceCountS.initial": str(slicer.SLICE_COUNT_S),
            "nointerpolate.prefTrue": _jstr(nointerp_true),
            "nointerpolate.prefFalse": _jstr(nointerp_false)}


#: The oracle's `SIZE_SPECS`, `[bits, slices, h, w]` — zero-filled images of a real size,
#: because `getOutputStackSize` rounds to megabytes and every specimen above answers 0.
SIZE_SPECS: dict[str, list] = {
    "big8": [8, 16, 768, 1024], "big16": [16, 16, 768, 1024],
    "bigrgb": [24, 16, 768, 1024], "bigf32": [32, 16, 768, 1024],
}


def _build_big(name: str):
    """The oracle's `buildBig`/`bigRoi` pair, as one `ImagePlus` — zeros, no pixel loop."""
    on_path()
    from pyfiji.ij1.image_plus import ImagePlus

    bits, n, h, w = SIZE_SPECS[name]
    return ImagePlus.from_array(name, np.zeros((n, h, w), dtype=DTYPE[bits]))


def _big_roi(name: str):
    """`rect` is **wider than it is tall** on purpose; a square would hide `:740-741`."""
    if name == "none":
        return None
    on_path()
    from pyfiji.ij1 import roi as roi_module

    if name == "rect":
        return roi_module.Roi(10, 10, 700, 500)
    line = roi_module.Roi(*_line_box(10, 10, 700, 0))              # hline
    line.type = roi_module.LINE
    line.bounds = (10.0, 10.0, 710.0, 10.0)
    return line


def _drive_size(row: dict[str, str]) -> dict:
    """`getOutputStackSize` and `d2s`, with the three fields the oracle plants by reflection.

    `imp`, `nointerpolate` and `gLength` are private in ij1 and plain attributes here, so the
    plant is an assignment on this side and a `setAccessible` on the other — the same three
    numbers reaching the same method.
    """
    on_path()
    from pyfiji.ij1 import slicer

    _reset()
    if row["options"] == "d2s":
        instance = slicer.Slicer()
        values = (1.0, 0.5, 0.25, 1.3, 2.0, 0.05, 100.0, 0.0, -0.7)
        answers = {"outcome": "OK"}
        for v in values:
            answers[f"d2s({repr(float(v))})"] = instance.d2s(v)
        return answers
    in_spacing, out_spacing, count = row["options"].split("/")
    imp = _build_big(row["specimen"])
    roi = _big_roi(row["roi"])
    if roi is not None:
        imp.roi = roi
    instance = slicer.Slicer()
    instance.imp = imp
    instance.nointerpolate = row["cal"] == "avoid"
    instance.g_length = 700.0
    return {"outcome": "OK",
            "size": str(instance.get_output_stack_size(float(in_spacing),
                                                       float(out_spacing), int(count)))}


def _drive(row: dict[str, str]) -> dict:
    """One click, end to end — `Slicer().run("")` with the case's macro options in force."""
    on_path()
    from pyfiji.ij1 import image_plus, macro, slicer
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    _reset()
    imp = image(row["specimen"], row["cal"], row["roi"])
    options = "" if row["options"] == "(none)" else row["options"]
    # The **two-argument** `Macro.setOptions`, which stores `""` where the one-argument form
    # removes it (`macro.py:130-172`). That is what makes the plain click a macro-driven one
    # with every key at its widget default, exactly as the oracle's `setOptions` does.
    macro.set_options(options, threading.current_thread())
    WindowManager.set_current_image(imp)

    slicer.Slicer().run("")
    out = WindowManager.current_image
    answers = {"outcome": "OK"}
    if out is None or out is imp:
        answers["out"] = "null"
    else:
        cal = out.calibration
        lo, hi = out.display_range()
        answers.update({
            "out.title": out.title,
            "out.w": str(out.width),
            "out.h": str(out.height),
            "out.n": str(out.stack_size()),
            "out.bits": str(out.bit_depth()),
            "out.dims": f"{out.n_channels},{out.n_slices},{out.n_frames}",
            "out.md5": digest(_volume(out)),
            "out.p1eq2": _first_two_agree(out),
            "out.min": repr(float(lo)),
            "out.max": repr(float(hi)),
            "out.invertedLut": _jstr(out.is_inverted_lut()),
            "out.cal.pw": repr(float(cal.pixel_width)),
            "out.cal.ph": repr(float(cal.pixel_height)),
            "out.cal.pd": repr(float(cal.pixel_depth)),
            "out.cal.unit": cal.get_unit(),
        })
    src_cal = imp.calibration
    answers.update({
        "src.roi": _roi_cell(imp),
        "src.md5": digest(_volume(imp)),
        "src.cal.pw": repr(float(src_cal.pixel_width)),
        "src.cal.ph": repr(float(src_cal.pixel_height)),
        "src.cal.pd": repr(float(src_cal.pixel_depth)),
        "src.cal.unit": src_cal.get_unit(),
        "error": _jstr(IJ.last_error_message),
        "startAtS.after": slicer.START_AT_S,
        "rotateS.after": _jstr(slicer.ROTATE_S),
        "flipS.after": _jstr(slicer.FLIP_S),
        "sliceCountS.after": str(slicer.SLICE_COUNT_S),
        "avoid.after": _jstr(_avoid_bit()),
    })
    image_plus.show_listener = None
    return answers


def _avoid_bit() -> bool:
    """`Prefs.avoidResliceInterpolation`, read back — the packed word **is** the store here."""
    on_path()
    from pyfiji.ij1 import prefs

    return prefs.bit(prefs.AVOID_RESLICE_INTERPOLATION_BIT)


#: Kept for the shape every survey in this family has, and **empty on purpose**:
#: `ij1/slicer.py`'s one raise is `draw_line`, which `run:436-437` skips on every macro-driven
#: click. Spelled in halves for `tools/redaction_sweep.py`'s rule — a tool whose own corpus is
#: `git ls-files` must not be its own first hit — even though nothing matches it today, because
#: the property wanted is that the file *cannot* be, not that it happens not to be.
_GATES = (("java.awt." + "Graphics2D", "java.awt." + "Graphics2D over ij.gui.ImageCanvas"),)


def _gate_reason(message: str) -> str:
    for needle, name in _GATES:
        if needle in message:
            return name
    return message.split(",")[0]


def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits (`1.0E7` against `10000000.0`). So a cell that parses as a number on both
    sides is compared as a number and everything else as a string.

    `NaN` compares equal to `NaN`, because a value that is undefined on both sides is an
    agreement and `==` says otherwise.
    """
    if got is MISSING:
        return False
    if str(got) == want:
        return True
    try:
        target, value = float(want), float(got)
    except (TypeError, ValueError):
        return False
    if math.isnan(target) or math.isnan(value):
        return math.isnan(target) and math.isnan(value)
    return value == target


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say which field moved."""
    on_path()
    rows = read_reference()

    # The join, and it fails before a single answer is diffed.
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the rule now makes {have}, the reference measured "
                  f"{'/'.join(sorted(want))} — the join is broken", file=sys.stderr)
            return 1

    counts: dict[str, int] = {}
    gated: dict[str, int] = {}
    reasons: dict[str, int] = {}
    differ = []
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        answers = case_answers(row)
        if answers.get("gated"):
            gated[row["group"]] = gated.get(row["group"], 0) + 1
            reasons[answers["gated"]] = reasons.get(answers["gated"], 0) + 1
            continue
        if answers["outcome"] != row["outcome"]:
            differ.append((row, f"outcome {answers['outcome']}", row["outcome"]))
            continue
        if row["outcome"] != "OK":
            continue
        got = answers.get(row["field"], MISSING)
        if agrees(unescape(row["value"]), got):
            continue
        differ.append((row, got, unescape(row["value"])))

    total = len(rows)
    compared = total - sum(gated.values())
    print(f"{total} reference cells over {len(_CASES)} clicks: {compared} compared, "
          f"{compared - len(differ)} agree, {len(differ)} disagree, "
          f"{sum(gated.values())} gated")
    for reason in sorted(reasons):
        print(f"    gated on {reason}: {reasons[reason]} cell(s)")
    for group in sorted(counts):
        bad = sum(1 for r, _g, _w in differ if r["group"] == group)
        note = f", {gated[group]} gated" if group in gated else ""
        print(f"    {group:9s} {counts[group]:5d} cells, {bad} disagree{note}")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:7s} {r["specimen"]:5s} {r["cal"]:6s} {r["roi"]:5s} '
              f'{r["options"]:22s} {r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/reslice-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/slicer_reference.js under jjs")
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
