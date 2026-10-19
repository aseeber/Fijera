"""Compare PyFiji's `Image ▸ Stacks ▸ Plot Z-axis Profile` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/z_axis_profiler_survey.py --write-synth
    .venv/Scripts/python.exe tools/z_axis_profiler_survey.py --measure
    .venv/Scripts/python.exe tools/z_axis_profiler_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/z-axis-profile-rows.md`
([#409](https://github.com/aseeber/PyFiji/issues/409)).

TWO GROUPS, AND THE SPLIT IS THE TICKET'S FINDING
=================================================

    plot      what `getPlot` computes **above** the statement that stops this port: the
              length, the title, the two axis labels, `timeProfile`, `showingDialog`, the
              static `choice` the hyperstack dialog writes, and the x values — read back off
              the `Plot` object ij1 builds and out of `z_axis_profiler`'s own functions here.
    profile   the y values, `y[0]`, `y[-1]`, and the `firstTime` write at `:141`. Every one
              of these is **gated** on this side, and the gate is the measurement: PyFiji
              refuses at `ZAxisProfiler.java:252`, whose first statement is
              `ResultsTable.setDefaultHeadings`.

A gated cell is never counted as an agreement — `compare()` prints the reasons and the count
separately, which is `grouped_z_project_survey`'s shape. **There are two reasons, not one**,
and that is worth the extra line: the `dense` calibration reaches `image_statistics`'
narrowed cTable refusal one statement *earlier* than `saveResults`, and the `line` selection
reaches `ij.gui.ProfilePlot` one statement earlier still. Three absences on one row, in the
order a click meets them.

NOTHING IS OPENED, AND ON THIS ROW THAT DECIDES A CELL
======================================================

#89's rule, and it is not hygiene here: `Analyzer.getMeasurements()` is
`Prefs.getInt(MEASUREMENTS, AREA+MEAN+MIN_MAX)`, and `getZAxisProfile:223` reads it into the
option word every `ImageStatistics` call on this path is made with. A side that had loaded a
real `IJ_Prefs.txt` would be measuring the team's *Set Measurements* dialog. The oracle
records `analyzer.measurements` in the env table; this side calls `prefs.reset()` and does
not load.

WHY THE ORACLE DRIVES `getPlot` AND NOT `run`
=============================================

`run`'s third statement is `plot.show()`, and `ij.gui.PlotWindow` is a `java.awt.Frame` with
no macro arm to take instead. `getPlot()` is public, returns the object, and is the whole of
the row bar the `stackSize<2` guard — which is transcription carrying a citation on both
sides rather than a measured cell. The oracle's header has the rest of that reading.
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
SYNTH = REPO / "build" / "z-axis-profile-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "z-axis-profile-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "z-axis-profile-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "z_axis_profiler_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 24: np.uint32, 32: np.float32}

#: The oracle's `SPECIMENS`, `[bits, slices, h, w, nc, nz, nt]`.
SPECIMENS: dict[str, list] = {
    "z8": [8, 7, 5, 6, 1, 7, 1],
    "z16": [16, 5, 4, 4, 1, 5, 1],
    "f32": [32, 4, 3, 5, 1, 4, 1],
    "rgb": [24, 3, 4, 4, 1, 3, 1],
    "t5": [8, 5, 4, 5, 1, 1, 5],
    "hyz": [8, 6, 4, 5, 2, 3, 1],
    "hyper": [8, 12, 4, 5, 2, 3, 2],
    "one": [8, 1, 4, 4, 1, 1, 1],
}
SPECIMEN_ORDER = ("z8", "z16", "f32", "rgb", "t5", "hyz", "hyper", "one")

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
    if name == "t5":
        return (s * 23 + x * 5 + y * 3) % 256
    if name == "hyz":
        return (s * 19 + x * 3 + y * 2) % 256
    if name == "one":
        return (x * 7 + y * 3) % 256
    return (s * 11 + x * 3 + y) % 256                              # hyper


def build(name: str) -> np.ndarray:
    """One specimen as ADR 0007's canonical `(nT, nZ, nC, H, W)` array.

    The slices are filled in ij1's **flat stack order** and then reshaped, which is the
    whole of the mapping: `getStackIndex` is `(t-1)*nC*nZ + (z-1)*nC + c`, and that is the
    C order of `(nT, nZ, nC)` plus one. So a reshape is the relabelling and nothing moves.
    """
    bits, n, h, w, nc, nz, nt = SPECIMENS[name]
    flat = np.empty((n, h, w), dtype=DTYPE[bits])
    for k in range(1, n + 1):
        for y in range(h):
            for x in range(w):
                flat[k - 1, y, x] = value_at(name, k, x, y)
    return flat.reshape(nt, nz, nc, h, w)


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
        bits, n, h, w, nc, nz, nt = SPECIMENS[name]
        print(f"{name:6s} {w:2d}x{h:<2d} x{n:<3d} {bits:2d}-bit  "
              f"{nc},{nz},{nt}  {digest(a)}")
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
        print("the JVM loaded this machine's IJ_Prefs.txt, so Analyzer.getMeasurements "
              "answered the team's Set Measurements dialog and not ij1's default (#89) — "
              "the reference is not usable", file=sys.stderr)
        return 1
    if env.get("prefs.written", "-") != "-":
        print(f"the oracle left {env.get('prefs.written')} in the preference table",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"measurements={env.get('analyzer.measurements')}, "
          f"instance={env.get('ij.instance')}, headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _reset():
    """Every singleton a drive touches, back to where it started.

    **`prefs.reset()` and no `load`**, which is where #89's rule reaches *this* side:
    `prefs.load(None)` runs ij1's own search and finds the install's real `IJ_Prefs.txt`,
    whose `.measurements` key is whatever the team last ticked — and that word is what
    `getZAxisProfile:223` reads. `z_axis_profiler.choice` is ij1's `private static` and the
    hyperstack dialog writes it at `:166`, so a case after that one would read the case
    before it.
    """
    on_path()
    from pyfiji.ij1 import macro, prefs, profile_plot
    from pyfiji.ij1 import z_axis_profiler as zap
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    prefs.reset()
    macro.reset()
    zap.choice = zap.CHOICES[0]                                    # `:16`
    profile_plot.set_min_and_max(0.0, 0.0)                         # `:18-19`


def image(name: str, cal_name: str, roi_name: str):
    """The specimen as an `ImagePlus`, calibrated and selected — the oracle's three lines."""
    on_path()
    from pyfiji.ij1.image_plus import ImagePlus

    _bits, _n, _h, _w, nc, nz, nt = SPECIMENS[name]
    imp = ImagePlus.from_array(name, build(name))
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
    on_path()
    from pyfiji.ij1 import calibration as cal_module

    cal = imp.calibration
    cal.set_unit("micron")
    if name == "space":
        cal.pixel_width, cal.pixel_height = 0.5, 0.25
    if name == "depth":
        cal.pixel_width, cal.pixel_height = 0.5, 0.5
        cal.pixel_depth, cal.z_origin = 1.3, 3.0
    if name == "zunit":
        cal.pixel_depth = 1.5
        cal.set_z_unit("nm")
    if name == "zdep0":
        cal.pixel_width, cal.pixel_depth = 0.5, 0.0
    if name == "frame":
        cal.frame_interval = 0.3
        cal.set_time_unit("sec")
    if name == "fr0":
        cal.pixel_width, cal.frame_interval = 0.5, 0.0
    if name == "dense":
        cal.pixel_width = 0.5
        cal.set_function(cal_module.STRAIGHT_LINE, [0.0, 2.0], "gray value")
    imp.set_calibration(cal)


def make_roi(name: str):
    """The oracle's `makeRoi`. `getPlot:99-102` reads only the bounds.

    **ADR 0007 §6 is why this side assigns a `type` where the oracle names a class**: ij1
    has `OvalRoi` and `Line` as subclasses and PyFiji has one `Roi` carrying the type, so
    `specify_roi.py:181`'s `roi.type = OVAL` is the idiom and this is the same two lines.
    The oracle's `new Line(1,1,4,3)` has bounds `(1,1,3,2)`, which is the box written here —
    a line's endpoints are not modelled, and `getPlot:100-101` reads the bounds anyway.
    """
    if name == "none":
        return None
    on_path()
    from pyfiji.ij1 import roi as roi_module

    if name == "rect":
        return roi_module.Roi(1, 1, 3, 2)
    if name == "oval":
        oval = roi_module.Roi(1, 0, 4, 4)
        oval.type = roi_module.OVAL
        return oval
    line = roi_module.Roi(1, 1, 3, 2)
    line.type = roi_module.LINE
    return line


def _bits_of(values) -> str:
    """The oracle's `bitsOf` — a `float[]` as its raw 32-bit patterns, comma-joined.

    `np.float32(v).view(np.int32)` is `Float.floatToRawIntBits`, and the unsigned fix-up is
    Java's signed `int` printing: Nashorn writes `-1082130432` where numpy's `uint32` view
    would write `3212836864`.
    """
    out = []
    for v in values:
        out.append(str(int(np.float32(v).view(np.int32))))
    return ",".join(out)


def _dts(value) -> str:
    """The oracle's `d2s` — `Double.toString(v)` over a `float[]` element widened to double.

    **The widening is what makes it printable**: `ys` is a `float[]`, so Java's `toString`
    is handed the exact double a float narrowing left, and `16.5f` prints `16.5` where a
    three-decimal formatter would print `16.500`.

    **Not `results_table._java_double_to_string`**, which answers only `NaN` and the two
    infinities and says so — it is `d2s`' sentinel printer and not this. Python's `repr` is
    the shortest round-tripping decimal, which is what `Double.toString` promises, and the
    two agree on every finite double in `[1e-3, 1e7)`: outside that range Java switches to
    `1.0E7`-style computerised scientific notation and `repr` does not, at a different
    threshold. **Guarded rather than assumed**, so a reference re-take whose profile leaves
    that band fails here instead of quietly comparing two notations. All 26 distinct values
    the committed reference carries are inside it, from `1.5` to `21176.5`.
    """
    v = float(np.float32(value))
    if math.isnan(v):
        return "NaN"
    if math.isinf(v):
        return "Infinity" if v > 0 else "-Infinity"
    if v != 0.0 and not 1e-3 <= abs(v) < 1e7:
        raise ValueError(f"Double.toString is E-notation for {v!r}; see _dts")
    return repr(v)


def _jstr(value) -> str:
    """Java's `"" + x`, where a boolean prints lower case and a null prints `null`."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    return (row["specimen"], row["cal"], row["roi"], row["options"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends nine rows of `plot` and four of
    `profile` on one `getPlot`, and the hyperstack arm's dialog must be opened once.
    """
    if row["group"] == "statics":
        return _drive_statics()
    key = case_key(row)
    if row["group"] == "cell":
        # Keyed under the group as well, because a `cell` case and a `plot` case are two
        # different drives of this port — `get_plot` against the whole click — and the four
        # columns `case_key` reads happen not to separate them today only because no synth
        # specimen is called `a`.
        key = ("cell",) + key
        if key not in _CASES:
            _CASES[key] = _drive_cell(row)
        return _CASES[key]
    if key not in _CASES:
        _CASES[key] = _drive(row)
    return _CASES[key]


def _drive_statics() -> dict:
    on_path()
    from pyfiji.ij1 import analyzer, image_plus, profile_plot
    from pyfiji.ij1 import z_axis_profiler as zap

    _reset()
    fresh = zap.ZAxisProfiler()
    return {"outcome": "OK",
            "choices.length": str(len(zap.CHOICES)),
            "choices[0]": zap.CHOICES[0],
            "choices[1]": zap.CHOICES[1],
            "choice.initial": zap.choice,
            "firstTime.initial": _jstr(fresh.first_time),
            "timeProfile.initial": _jstr(fresh.time_profile),
            "showingDialog.initial": _jstr(fresh.showing_dialog),
            "isPlotMaker.initial": _jstr(fresh.is_plot_maker),
            "Analyzer.getMeasurements": str(analyzer.get_measurements()),
            "ProfilePlot.getFixedMin": repr(float(profile_plot.get_fixed_min())),
            "ProfilePlot.getFixedMax": repr(float(profile_plot.get_fixed_max())),
            "ImageProcessor.NO_THRESHOLD": repr(float(image_plus.NO_THRESHOLD))}


#: `tools/command_effects.js:482-497`'s one options string, the same literal
#: `tests/test_z_axis_profiler.py` uses. This row reads no key out of it.
HARNESS_OPTIONS = "path=F:/PyFiji/build/cef/w/o.tif"


def cell_specimen(which: str):
    """ADR 0014's specimen, with the selection and the one-pixel edit — the oracle's
    `buildCellSpecimen`.

    `tools/surface_plotter_survey.py`'s `specimen_pixels` is the shared recipe, as it is for
    `plot_survey._specimen`; the `source` cell of the `cell` group is what proves the three
    spellings agree, and it is compared before any pixel of the plot is.
    """
    on_path()
    import surface_plotter_survey as sp
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1 import roi as roi_module

    planes = sp.specimen_pixels(which).copy()
    n, h, w = planes.shape
    planes[0, 1, 0] = (int(planes[0, 1, 0]) + 1) % (256 if which == "a" else 65536)
    image_type = image_plus.GRAY8 if which == "a" else image_plus.GRAY16
    imp = image_plus.ImagePlus("s.tif", planes.reshape(1, n, 1, h, w), image_type)
    imp.roi = roi_module.Roi(32, 32, 16, 16)
    if which == "b":
        imp.set_display_range(60000, 65535)
    return imp


def _drive_cell(row: dict[str, str]) -> dict:
    """One `cell` case: **the whole click**, under the static at the value the case names.

    The other two groups drive `get_plot` because that is what the oracle can drive without
    a window; this one drives `executer.run_with_options`, which is the door a click comes
    through, and the oracle's side is `new ZAxisProfiler().run("")` under
    `Interpreter.batchMode`. So the two sides differ in the *dispatch* and in nothing below
    `run`'s first statement — stated here rather than left for a reader of a disagreeing
    `title` cell to work out.

    `plot_window.no_ticks` is the case, not a setting this side chose: `noTicks1` is the
    value `Edit ▸ Options ▸ Plots...` leaves behind on every macro-driven click and is what
    `command-effects.tsv:189` was recorded under; `noTicks0` is the shipped default and is
    the control. Both are measured on the ij1 side, so neither digest is this port's opinion
    of its own output.
    """
    on_path()
    from pyfiji.ij1 import executer, image_plus, plot_window
    from pyfiji.ij1.window_manager import WindowManager

    _reset()
    plot_window.reset()
    plot_window.no_ticks = row["options"] == "noTicks1"
    plot_window.interpolate = row["options"] != "noTicks1"
    which = row["specimen"]
    imp = cell_specimen(which)
    answers = {"outcome": "OK", "source": digest(imp.planes.array)}
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    previous = image_plus.show_listener
    shown = []
    try:
        image_plus.show_listener = lambda target: (shown.append(target), object())[-1]
        executer.run_with_options("Plot Z-axis Profile", HARNESS_OPTIONS)
    finally:
        image_plus.show_listener = previous
        plot_window.reset()
    made = shown[-1] if shown else None
    if made is None:
        return answers
    cal = made.calibration
    answers.update({"title": made.title,
                    "width": str(made.width),
                    "height": str(made.height),
                    "bitDepth": str(made.bit_depth()),
                    "pixels": digest(made.processor().pixels),
                    "pixelWidth": repr(float(cal.pixel_width)),
                    "pixelHeight": repr(float(cal.pixel_height)),
                    "thePlot": _jstr(made.get_property(plot_module_key()) is not None)})
    return answers


def plot_module_key() -> str:
    """`Plot.PROPERTY_KEY` — `"thePlot"`, read off the module rather than retyped."""
    on_path()
    from pyfiji.ij1 import plot

    return plot.PROPERTY_KEY


def _drive(row: dict[str, str]) -> dict:
    """One case: the shape decision, the x axis, the title — and the gate the profile hits."""
    on_path()
    from pyfiji.ij1 import macro
    from pyfiji.ij1 import z_axis_profiler as zap
    from pyfiji.ij1.shortfall import NotTranscribed

    _reset()
    imp = image(row["specimen"], row["cal"], row["roi"])
    options = "" if row["options"] == "(none)" else row["options"]
    macro.set_options(options, threading.current_thread())

    instance = zap.ZAxisProfiler()
    instance.imp = imp
    instance.is_plot_maker = True

    # `getPlot:61-65`'s fork, taken here so the two shape methods are driven the way a click
    # drives them — the hyperstack one opens the dialog and writes the static `choice`.
    if imp.is_hyperstack():
        shape = instance.hyperstack_profile_shape(imp)
        if shape is None:
            return {"outcome": "OK", "plot": "null"}
        _time_profile, n = shape
    else:
        n = instance.z_axis_profile_shape(imp)

    x, x_label, _cal_factor, _origin = instance.x_axis(imp, n)
    answers = {"outcome": "OK",
               "n": str(n),
               "title": zap.plot_title(imp),
               "xLabel": x_label,
               "yLabel": zap.Y_AXIS_LABEL,
               "timeProfile": _jstr(instance.time_profile),
               "showingDialog": _jstr(instance.showing_dialog),
               "choice.after": zap.choice,
               "x.bits": _bits_of(x)}

    # And the profile, which **was** the gate. Driven rather than assumed: a gate that is
    # asserted instead of measured is one that would go on reporting an absence the day it
    # was filled — and [#508](https://github.com/aseeber/PyFiji/issues/508) is the day it
    # was. `ResultsTable.setDefaultHeadings` landed, both loops run to the end, and the
    # three `y` fields are answers now where they were reasons.
    min_threshold, max_threshold = zap._thresholds(imp)
    try:
        if imp.is_hyperstack():
            values = instance.get_hyperstack_profile(imp, min_threshold, max_threshold)
        else:
            values = instance.get_z_axis_profile(imp, min_threshold, max_threshold)
    except NotTranscribed as exc:
        answers["gated"] = _gate_reason(str(exc))
        return answers
    if values is not None:
        answers["y.bits"] = _bits_of(values)                 # reference :482
        answers["y.first"] = _dts(values[0])                 # :483
        answers["y.last"] = _dts(values[-1])                 # :484

    # `firstTime.after` is **not** one of them, and the reference says why in as many words:
    # `:141` writes it false at the bottom of `getPlot`, thirty-six statements below the
    # `new Plot(...)` this port now stops at. So the fourth field of the `profile` group is
    # still gated and is gated on a different name — which is measured here by driving
    # `get_plot` the way the oracle drives it, rather than declared.
    try:
        instance.get_plot()
    except NotTranscribed as exc:
        answers["gated"] = _gate_reason(str(exc))
    else:
        answers["firstTime.after"] = _jstr(instance.first_time)
    return answers


#: The three absences a click meets on this row, in the order it meets them, keyed by a
#: phrase of the sentence each one raises. Spelled in halves so **this file is not its own
#: first hit** — `tools/redaction_sweep.py`'s rule, applied to a tool whose own corpus is
#: `git ls-files` and whose reasons would otherwise be readable as live claims by
#: `prose_pins` and `range_citations`.
#:
#: **`ResultsTable.setDefaultHeadings` left the list with
#: [#508](https://github.com/aseeber/PyFiji/issues/508)**, which built it, and `ij.gui.Plot`
#: took its place at the *end* rather than in the middle: the order here is the order a
#: click meets them, and the one that landed was the earliest of the three.
_GATES = (("ij.gui." + "ProfilePlot", "ij.gui." + "ProfilePlot"),
          ("Calibration's " + "cTable", "ij.measure." + "Calibration's cTable"),
          ("ij.gui." + "Plot, which", "ij.gui." + "Plot"))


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


def is_gated(row: dict[str, str], answers: dict) -> bool:
    """Is **this cell** one the gate stopped, rather than one in a gated group?

    ~~`row["group"] == "profile" and answers.get("gated")`~~ until
    [#508](https://github.com/aseeber/PyFiji/issues/508), and the two readings differed by
    nothing for four tickets because the gate was above *every* field of the group.

    It is not any more. `ResultsTable.setDefaultHeadings` landed and the loop runs, so
    `y.bits`, `y.first` and `y.last` are measured answers while `firstTime.after` is still
    written below a refusal — one group, four fields, two verdicts. A cell is gated when
    the drive raised **and** the field is one the raise prevented; a field the port
    produced is compared whatever else the case could not reach.

    Written as a predicate rather than inline because `compare` and
    `tests/test_z_axis_profiler.py` both ask it, and a group-shaped gate in one of them
    and a field-shaped gate in the other is two different coverage figures for one run.
    """
    return bool(answers.get("gated")) and row["field"] not in answers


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
        if is_gated(row, answers):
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
    print(f"{total} reference cells over {len(_CASES)} cases: {compared} compared, "
          f"{compared - len(differ)} agree, {len(differ)} disagree, "
          f"{sum(gated.values())} gated")
    for reason in sorted(reasons):
        print(f"    gated on {reason}: {reasons[reason]} cell(s)")
    for group in sorted(counts):
        bad = sum(1 for r, _g, _w in differ if r["group"] == group)
        note = f", {gated[group]} gated" if group in gated else ""
        print(f"    {group:9s} {counts[group]:5d} cells, {bad} disagree{note}")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:7s} {r["specimen"]:6s} {r["cal"]:6s} {r["roi"]:5s} '
              f'{r["options"]:16s} {r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/z-axis-profile-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/z_axis_profiler_reference.js under jjs")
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
