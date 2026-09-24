"""Compare PyFiji's `Image ▸ Stacks ▸ 3D Project...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/projector_survey.py --write-synth
    .venv/Scripts/python.exe tools/projector_survey.py --measure
    .venv/Scripts/python.exe tools/projector_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `slicer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/projector-rows.md`
([#376](https://github.com/aseeber/PyFiji/issues/376)).

THREE GROUPS, AND ONE OF THEM IS A CLICK THAT RAISES
====================================================

    statics   the ten `private static`s the dialog remembers, the two label arrays its two
              Choices are built from, and `BIGPOWEROF2` — read before any case, and read
              again after every one, because `showDialog:152-161` writes all ten on **every**
              click where `Slicer.showDialog:328-333` writes its four on none.
    project   the output image: its title, its shape, its bit depth, its calibration, its
              display range, its LUT, the extremes and the ink of its first plane, the slice
              it was left showing, and an MD5 over every plane in stack order.
    source    what the click did to the image it was handed — the selection, the
              calibration `showDialog:137-139` writes into it, the stack size `zScale` can
              change, ij1's last error message, `Prefs.useInvertingLut`, and the ten statics.

**A case is allowed to raise and one of them does.** `doOneProjectionZ:704-707` takes its z
range off the slice count, so a one-slice volume makes `zmaxminuszmintimes100` zero and the
depth cue divides by it. ij1 answers `java.lang.ArithmeticException` and Python answers
`ZeroDivisionError`; both sides write the Java spelling into `out`, because the cell is the
fact that a menu row divides by zero and not the name of the language's word for it.

NOTHING IS OPENED AND NOTHING IS SHOWN
======================================
`run:100`, `doRGBProjections:259` and `doHyperstackProjections:228` are three `show()` calls,
one per arm. On the oracle's side `IJ.macroRunning` is planted true and there is no ImageJ
instance, so `ImagePlus.java:496`'s first arm is `setTempCurrentImage` and a return; on this
side `image_plus.show_listener` is a one-line lambda that does the same thing, which is
`slicer_survey`'s arrangement and for its reason — the door under test is `run`, not the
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
SYNTH = REPO / "build" / "projector-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "projector-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "projector-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "projector_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 24: np.uint32, 32: np.float32}

#: The oracle's `SPECIMENS`, `[bits, slices, h, w, nc, nz, nt, invertedLut]`.
SPECIMENS: dict[str, list] = {
    "z8": [8, 7, 5, 6, 1, 7, 1, False],
    "z16": [16, 5, 6, 5, 1, 5, 1, False],
    "f32": [32, 4, 5, 6, 1, 4, 1, False],
    "rgb": [24, 3, 4, 5, 1, 3, 1, False],
    "one": [8, 1, 4, 4, 1, 1, 1, False],
    "inv8": [8, 4, 5, 6, 1, 4, 1, True],
    "hyz1": [8, 6, 4, 5, 1, 3, 2, False],
    "hyz2": [8, 12, 4, 5, 2, 3, 2, False],
    "hytl": [8, 6, 4, 5, 2, 1, 3, False],
}
SPECIMEN_ORDER = ("z8", "z16", "f32", "rgb", "one", "inv8", "hyz1", "hyz2", "hytl")

MISSING = "<absent>"

#: What ij1 calls the arithmetic `_idiv` refuses. See the module docstring.
ARITHMETIC = "java.lang.ArithmeticException"


def value_at(name: str, s: int, x: int, y: int):
    """One pixel of one slice — the oracle's `valueAt`, character for character."""
    if name == "f32":
        return np.float32((s * 2.5) + (x * 0.25) - (y * 1.5))
    if name == "z16":
        return ((x * 313 + y * 37) % (s * 400 + 100)) + s * 50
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
    if name == "hyz1":
        return (s * 19 + x * 3 + y * 2) % 256
    if name == "hyz2":
        return (s * 23 + x * 5 + y * 3) % 256
    return (s * 29 + x * 7 + y * 5) % 256                          # hytl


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
    `rows.threw` is the tell — and it is **not** `cases.threw`, which counts the clicks whose
    `run` raised on purpose and is a finding rather than a failure.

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
        print("the JVM loaded this machine's IJ_Prefs.txt, so Prefs.useInvertingLut answered "
              "the team's options word and not ij1's field initialiser (#89) — the reference "
              "is not usable", file=sys.stderr)
        return 1
    if env.get("prefs.written", "-") != "-":
        print(f"the oracle left {env.get('prefs.written')} in the preference table",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"cases={env.get('cases.driven')}, raised={env.get('cases.threw')}, "
          f"instance={env.get('ij.instance')}, headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _reset():
    """Every singleton a drive touches, back to where it started.

    **`prefs.reset()` and no `load`**, which is where #89's rule reaches *this* side, and
    then one plant on top of it: the oracle's `resetStatics` sets `Prefs.useInvertingLut` to
    `false` per case, so bit 11 of `prefs.options` is cleared here to match. The RGB cases
    are the ones that move it, and `useInvertingLut.after` is what says they put it back.

    `image_plus.show_listener` is the door all three `show()` calls take; see the module
    docstring.
    """
    on_path()
    from pyfiji.ij1 import image_plus, macro, prefs, projector
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()
    projector.reset()                                              # `:27-36`
    mask = prefs.USE_INVERTING_LUT_BIT.mask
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
    if name == "depth":
        cal.pixel_width, cal.pixel_height, cal.pixel_depth = 0.5, 0.5, 1.3
    if name == "zerow":
        cal.pixel_width, cal.pixel_depth = 0.0, 1.0
    if name == "negdep":
        cal.pixel_width, cal.pixel_depth = 0.5, -0.7
    if name == "huge":
        cal.pixel_width, cal.pixel_depth = 1.0, 200.0
    imp.set_calibration(cal)


def make_roi(name: str):
    """The oracle's `makeRoi`.

    **ADR 0007 §6 is why this side assigns a `type` where the oracle names a class.** ij1 has
    `OvalRoi` and `Line` as subclasses and PyFiji has one `Roi` carrying the type; a line's
    endpoints live in `bounds` (`roi.py:1329-1341`). The box is written out here because
    `Roi.bounds_rect` reads stored fields where ij1's `Line.getBounds` derives them from the
    endpoints through `setIntBounds`.
    """
    if name == "none":
        return None
    on_path()
    from pyfiji.ij1 import roi as roi_module

    if name == "rect":
        return roi_module.Roi(1, 1, 4, 3)
    if name == "thin":
        #: One pixel tall — the only shape that collapses the X arm's z range. See the
        #: oracle's `makeRoi`.
        return roi_module.Roi(0, 1, 4, 1)
    if name == "narrow":
        #: The same turned ninety degrees, and the control that says `:333-334`'s evening of
        #: `projwidth` is what stops the Y arm collapsing the way X does.
        return roi_module.Roi(1, 0, 1, 4)
    if name == "oval":
        oval = roi_module.Roi(1, 1, 3, 3)
        oval.type = roi_module.OVAL
        return oval
    line = roi_module.Roi(*_line_box(1, 1, 3, 2))                  # line, (1,1)-(4,3)
    line.type = roi_module.LINE
    line.bounds = (1.0, 1.0, 4.0, 3.0)
    return line


def _line_box(x, y, width, height):
    """`Roi.setIntBounds`'s **line** arm, Roi.java:532-536 — the box an open line reports.

        x = (int)Math.floor(bounds.x + 0.5);
        width = (int)Math.floor(bounds.x + bounds.width + 1.5) - x;

    A whole pixel wider and taller than the span, because *"for PointRois & open lines,
    ensure the 'draw' area is enclosed"*. Written out here because PyFiji's `Roi` stores the
    box where `Line` derives it, and this row reads the box back in exactly one place —
    `roiCell`, which is what says the click did not move the selection.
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


def _plane_range(imp) -> str:
    """The oracle's `planeRange` — the extremes of the **low byte** of projection 1.

    `px[i] & 0xff` on the oracle's side is the whole pixel for a byte projection and the
    **blue** channel for the RGB arm's merged result, because `ColorProcessor.getPixels()` is
    an `int[]`. Same here, and the cell is defined as that rather than as brightness.
    """
    on_path()
    from pyfiji.ij1 import image_stack

    first = np.asarray(image_stack.stack_of(imp).get_pixels(1)).astype(np.int64) & 0xff
    return f"{int(first.min())}/{int(first.max())}"


def _plane_ink(imp) -> str:
    """The oracle's `planeInk` — how many pixels of projection 1's low byte are non-zero."""
    on_path()
    from pyfiji.ij1 import image_stack

    first = np.asarray(image_stack.stack_of(imp).get_pixels(1)).astype(np.int64) & 0xff
    return str(int(np.count_nonzero(first)))


_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    """The four columns that name one drive — **and `group` is deliberately not among them**.

    One `run` produces both the `project` rows and the `source` rows of a case, so keying on
    the group would drive every click twice and read the second one's statics. The group that
    is not a click carries its own coordinates and cannot collide with a click's: the
    `statics` rows are all `-`.
    """
    return (row["specimen"], row["cal"], row["roi"], row["options"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends seventeen rows of `project` and
    nineteen of `source` on one `run`, and a second drive of the same click would measure the
    statics the first one left behind.
    """
    if row["group"] == "statics":
        return _drive_statics()
    if row["group"] == "hyper":
        return _drive_hyper(row)
    key = case_key(row)
    if key not in _CASES:
        _CASES[key] = _drive(row)
    return _CASES[key]


def _drive_statics() -> dict:
    """The class's memory before any click, and the three finals underneath it."""
    on_path()
    from pyfiji.ij1 import projector

    _reset()
    answers = {"outcome": "OK",
               "axisList.length": str(len(projector.AXIS_LIST)),
               "methodList.length": str(len(projector.METHOD_LIST)),
               "BIGPOWEROF2": str(projector.BIGPOWEROF2)}
    for i, name in enumerate(projector.AXIS_LIST):
        answers[f"axisList[{i}]"] = name
    for i, name in enumerate(projector.METHOD_LIST):
        answers[f"methodList[{i}]"] = name
    for key, value in _statics().items():
        answers[f"{key}.initial"] = value
    return answers


def _drive_hyper(row: dict[str, str]) -> dict:
    """The oracle's `hyper` group — what `run:83` and `:177-189` read before projecting.

    Not a click: five specimens, each asked whether it is a hyperstack, which frame is
    current, and what `Duplicator.run(imp, 1, 1, 1, nSlices, 1, 1)` hands back for it. The
    group exists because the first draft of this survey disagreed with the reference on the
    **pixels** of a hyperstack projection and could not say whether the projection or the
    sub-volume was at fault.
    """
    on_path()
    from pyfiji.ij1 import duplicator

    _reset()
    imp = image(row["specimen"], "raw", "none")
    dup = duplicator.Duplicator().run_hyperstack(imp, 1, 1, 1, imp.n_slices, 1, 1)
    nf = imp.n_frames
    dup_next = duplicator.Duplicator().run_hyperstack(imp, 1, 1, 1, imp.n_slices, 2, 2)
    dup_over = duplicator.Duplicator().run_hyperstack(imp, 1, 1, 1, imp.n_slices,
                                                      nf + 1, nf + 1)
    dup_last = duplicator.Duplicator().run_hyperstack(imp, 1, 1, 1, imp.n_slices, nf, nf)
    over, last = digest(_volume(dup_over)), digest(_volume(dup_last))
    return {"outcome": "OK",
            "isHyperStack": _jstr(imp.is_hyperstack()),
            "nDimensions": str(imp.n_dimensions()),
            "getFrame": str(imp.position[2]),
            "getCurrentSlice": str(imp.current_slice),
            "dup.n": str(dup.stack_size()),
            "dup.md5": digest(_volume(dup)),
            "dupNext.md5": digest(_volume(dup_next)),
            "dupOver.md5": over,
            "dupOverIsLast": _jstr(over == last)}


def _statics() -> dict[str, str]:
    """The ten module-scope statics, under ij1's own names — `staticCells`' other half."""
    on_path()
    from pyfiji.ij1 import projector

    return {"axisOfRotationS": str(projector.AXIS_OF_ROTATION_S),
            "projectionMethodS": str(projector.PROJECTION_METHOD_S),
            "initAngleS": str(projector.INIT_ANGLE_S),
            "totalAngleS": str(projector.TOTAL_ANGLE_S),
            "angleIncS": str(projector.ANGLE_INC_S),
            "opacityS": str(projector.OPACITY_S),
            "depthCueSurfS": str(projector.DEPTH_CUE_SURF_S),
            "depthCueIntS": str(projector.DEPTH_CUE_INT_S),
            "interpolateS": _jstr(projector.INTERPOLATE_S),
            "allTimePointsS": _jstr(projector.ALL_TIME_POINTS_S)}


def _drive(row: dict[str, str]) -> dict:
    """One click, end to end — `Projector().run("")` with the case's macro options in force."""
    on_path()
    from pyfiji.ij1 import image_plus, macro, projector, shortfall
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

    answers = {"outcome": "OK"}
    try:
        projector.Projector().run("")
    except shortfall.NotTranscribed as gate:
        image_plus.show_listener = None
        return {"gated": _gate_reason(str(gate))}
    except ZeroDivisionError:
        # `projector._idiv`'s one refusal, which is ij1's `ArithmeticException` — the module
        # docstring says why the Java spelling is what both sides write.
        answers["out"] = ARITHMETIC
    if "out" not in answers:
        out = WindowManager.current_image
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
                "out.range1": _plane_range(out),
                "out.ink1": _plane_ink(out),
                "out.slice": str(out.current_slice),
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
        "src.n": str(imp.stack_size()),
        "src.cal.pw": repr(float(src_cal.pixel_width)),
        "src.cal.ph": repr(float(src_cal.pixel_height)),
        "src.cal.pd": repr(float(src_cal.pixel_depth)),
        "src.cal.unit": src_cal.get_unit(),
        "error": _jstr(IJ.last_error_message),
        "useInvertingLut.after": _jstr(_inverting_bit()),
    })
    for key, value in _statics().items():
        answers[f"{key}.after"] = value
    image_plus.show_listener = None
    return answers


def _inverting_bit() -> bool:
    """`Prefs.useInvertingLut`, read back — the packed word **is** the store here."""
    on_path()
    from pyfiji.ij1 import prefs

    return prefs.bit(prefs.USE_INVERTING_LUT_BIT)


#: The two sentences `ij1/projector.py` raises, each shortened to the mechanism it names.
#: Spelled in halves for `tools/redaction_sweep.py`'s rule — a tool whose own corpus is
#: `git ls-files` must not be its own first hit — and matched on the half that is stable.
_GATES = (("three-argument IJ." + "run", "the three-argument IJ." + "run"),
          ("HyperStackConverter.to" + "HyperStack", "HyperStackConverter.to" + "HyperStack"))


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
              f'{r["options"]:34s} {r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/projector-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/projector_reference.js under jjs")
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
