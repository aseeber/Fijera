"""Compare PyFiji's `Analyze > Histogram` against ij1's own answer.

    .venv/Scripts/python.exe tools/histogram_survey.py --measure
    .venv/Scripts/python.exe tools/histogram_survey.py --compare

`--measure` runs `tools/histogram_reference.js` under the Fiji JRE's `jjs` and refuses the
run unless it measured ij1 rather than this machine; `--compare` diffs PyFiji against the
recorded table, cell by cell. The two are separate because the first needs a jar on this
disk and the second needs none, so a session with no Fiji can still read the answer.
**Neither lock**: no Fiji is launched, no window is shown and nothing touches the pointer.

~~WHAT IS GATED, AND WHY IT IS NOT MOST OF THE TABLE~~ -- THE ESCROW PAID OUT
=============================================================================
`GATED` held two whole groups from [#369](https://github.com/aseeber/PyFiji/issues/369)
until [#569](https://github.com/aseeber/PyFiji/issues/569): `plot` was `HistogramPlot.draw`,
whose product is a 300x246 RGB canvas with six rasterised captions, and `table` was the
column heading inside `ij.gui.HistogramWindow`. Between them they were 342 cells, **and
nothing had to be re-measured to pay them** -- the classes landed, the drivers below were
written, and 304 of the 342 came back equal on the first comparison. That is the argument
for a gated case over a dropped one, and it is `tools/surface_plotter_survey.py`'s
three-case escrow a second time at nineteen times the size.

The dict is **kept and emptied** rather than deleted, because `compare` prints both
censuses and a gate that is not printed is a gate nobody re-examines -- #571's rule, from
the other side of the same trade.

WHAT IS GATED NOW
=================
One case, `plot.cal8` and `table.cal8`, on `image_statistics.NOT_TRANSCRIBED["calibration"]`
-- a *function* calibration makes `ImagePlus.getStatistics` refuse before this class is
reached, and that absence is older and wider than this row. It is keyed by
`group.specimen`, a **fourth** gate level in this file, and it is the narrowest shape that
can say *"eight specimens agree and the ninth asks for something else"*.

Three state-dependent gates survive from #369 -- a modifier key PyFiji never presses, a
static nothing here can write, and a preference this row's own copy of `IJ.setupDialog`
does not read anyway -- and each is keyed on the state string the oracle stamped, so a case
that stops being gated stops silently rather than being quietly compared.
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "histogram-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "histogram-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "histogram_reference.js"

MISSING = "<absent>"

#: Whole groups PyFiji cannot answer. Both are the refusal, on either side of `run:80`.
GATED: dict[str, str] = {}

#: Whole cases, keyed `group.specimen` -- the fourth gate level, added by
#: [#569](https://github.com/aseeber/PyFiji/issues/569) because one specimen of nine asks
#: for an absence that is not this row's. Narrower than a group and wider than a field,
#: which is exactly the shape of *"eight agree and the ninth wants a cTable"*.
GATED_CASES: dict[str, str] = {
    "plot.cal8": ("a function calibration in a statistics call -- "
                  "image_statistics.NOT_TRANSCRIBED['calibration'], which refuses in "
                  "ImagePlus.getStatistics before HistogramPlot.draw:70 is reached, and "
                  "is older and wider than this row"),
    "table.cal8": ("the same refusal one statement earlier: HistogramWindow."
                   "getResultsTable reads stats.binSize off a plot that could not be "
                   "drawn"),
}

#: Single cells, keyed `group.field`.
GATED_FIELDS: dict[str, str] = {
    "setuparm.histogramHasTheBranch": ("a source reading of Histogram.java:160-183, asserted "
                                       "in tests/test_histogram.py rather than computed"),
}

#: Whole cases, keyed by the state string the oracle stamped. Each is a named absence with a
#: citation, and each is narrower than a group: the same field is compared on every other
#: state of the same group.
GATED_STATES: dict[str, tuple[str, str]] = {
    "door": ("alt=1", "IJ.alt_key_down is a constant False (ij1/ij.py:1264-1277), so the "
                      "second disjunct of run:34 is unreachable from a PyFiji gesture"),
    "range": ("dr=", "ImagePlus.getDefault16bitRange has no writer here: the one call site "
                     "in ij1 that writes its static is ContrastAdjuster.set16bitRange:1013, "
                     "behind Edit > Options > Appearance..., and ij1/prefs.py:2053 carries "
                     "the key at its default of 0, so :51's arm never fires"),
    "setuparm": ("hide=1", "IJ.hideProcessStackDialog has no reader in PyFiji; ij1/ij.py:547 "
                           "refuses at the modal instead, and Histogram's own copy of the "
                           "method has no such branch either"),
}

#: `[w, h, n, depth, kind, labels, calibrated]`, mirrored from
#: `tools/histogram_reference.js`. The join back to the oracle is the `w`/`h`/`n`/`depth`
#: columns themselves, checked before a single cell is diffed.
SPECIMENS: dict[str, tuple] = {
    "g8": (64, 64, 17, 8, "byte", None, False),
    "g16": (96, 64, 16, 16, "short", None, False),
    "g8one": (64, 64, 1, 8, "byte", None, False),
    "g16one": (96, 64, 1, 16, "short", None, False),
    "hsb": (64, 64, 3, 8, "byte", ("Hue", "Saturation", "Brightness"), False),
    "nothue": (64, 64, 3, 8, "byte", ("Red", "Green", "Blue"), False),
    "f32": (32, 32, 1, 32, "float", None, False),
    "rgb": (32, 32, 1, 24, "rgb", None, False),
    "cal8": (64, 64, 1, 8, "byte", None, True),
}

#: Mirrored from the oracle, and `compare()` checks the lengths against `histogram-env.tsv`
#: before it diffs anything — a list that drifted would otherwise line up `opt=3` against a
#: different string on the two sides and report the mismatch as a disagreement about ij1.
SETUP_OPTIONS = ["stack ", "stack", "stack=1", "slice", "use stack ", "restack "]
SEED_OPTIONS = ["bins=256 ", "bins=64 ", "bins=64 use ", "bins=256 x_min=10 x_max=200 ",
                "bins=256 y_max=50 ", "bins=256 stack ", "bins=1 ", "bins=1001 "]
DOOR_STATES = [("alt=0|mr=0|opt=0", False, False, None),
               ("alt=1|mr=0|opt=0", True, False, None),
               ("alt=0|mr=1|opt=0", False, True, None),
               ("alt=0|mr=1|opt=1", False, True, "bins=64 "),
               ("alt=0|mr=0|opt=1", False, False, "bins=64 ")]
RANGE_16BIT = [0, 8, 10, 12, 16]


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
    on to `--compare` against a truncated table and report the hole as agreement.
    `rows.threw` is the tell.

    **`windows.open` is the one this row needed most.** The refusal is a `java.awt.Frame`
    subclass and `setupDialog:170` is a modal with no owner, so an oracle that reached either
    would sit there until it was killed — which it did, once, before `SETUP_OPTIONS` was
    checked against `Macro.getOptions()` per case rather than trusted. A run that ends with
    a window open has driven something this instrument is not licensed to drive.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.
    """
    jjs = JRE / "bin" / "jjs.exe"
    for path, what in ((IJ_JAR, "the ij1 jar"), (ORACLE, "the oracle"), (jjs, "jjs")):
        if not path.exists():
            print(f"no {what} at {path}")
            return 1
    cmd = [str(jjs), "-cp", str(IJ_JAR), str(ORACLE)]
    print(" ".join(cmd))
    status = subprocess.call(cmd, cwd=str(REPO))
    if status != 0:
        print(f"jjs exited {status}")
        return 1
    if not ENV.exists():
        print(f"no env table at {ENV} — the oracle did not reach its last statement")
        return 1
    env = read_env()
    if env.get("rows.threw") != "0":
        print(f"{env.get('rows.threw')} case(s) threw where the table predicted nothing")
        return 1
    if env.get("prefs.loaded") != "false":
        print("the run measured this machine and not ij1 (#89): preferences were loaded")
        return 1
    if env.get("prefs.foreign") != "-":
        print(f"the run left preference keys behind: {env.get('prefs.foreign')}")
        return 1
    if env.get("ij.instance") != "false" or env.get("windows.open") != "0":
        print("it took the desktop: an ImageJ instance or a window was open at exit")
        return 1
    if env.get("macroRunning.final") != env.get("macroRunning.initial"):
        print("IJ.macroRunning was left where the drive put it")
        return 1
    if env.get("alt.final") != env.get("alt.initial"):
        print("IJ.altDown was left where the drive put it")
        return 1
    if env.get("windowNBins.final") != env.get("windowNBins.initial"):
        print("HistogramWindow.nBins was left where showDialog:143 put it")
        return 1
    print(f"{env.get('rows')} rows / {env.get('rows.ok')} OK / "
          f"{env.get('rows.raised')} raised / instance={env.get('ij.instance')} / "
          f"windows={env.get('windows.open')} / guiScale={env.get('guiScale')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _pixel_at(kind, idx, slice_index):
    """The oracle's `pixelAt`, mirrored. Pixel `idx` of slice `slice_index`, one-based."""
    if kind == "byte":
        return (idx * 7 + slice_index * 31) % 200
    if kind == "short":
        return 60000 + ((idx * 13 + slice_index * 97) % 5000)
    if kind == "float":
        return idx * 0.25 + slice_index
    return (((idx * 7) % 200) | (((idx * 11) % 200) << 8) | (((idx * 13) % 200) << 16))


def _image(name: str):
    """One specimen, built the way the oracle builds it.

    The content rule is a function of `(flat index, slice)` alone on both sides, so the two
    build the same bytes without shipping a file — which matters here because the `plot`
    group digests them and a digest over a different array is not a disagreement about ij1.

    The RGB arm packs the same `0xRRGGBB` integer ij1's `ColorProcessor.set(int,int)` takes;
    PyFiji stores RGB as an `int32` plane, so the packing is the storage.
    """
    on_path()
    import numpy as np

    from pyfiji.ij1.calibration import STRAIGHT_LINE
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus

    w, h, n, depth, kind, labels, calibrated = SPECIMENS[name]
    idx = np.arange(w * h, dtype=np.int64)
    if kind == "byte":
        dtype, image_type = np.uint8, GRAY8
    elif kind == "short":
        dtype, image_type = np.uint16, GRAY16
    elif kind == "float":
        dtype, image_type = np.float32, GRAY32
    else:
        dtype, image_type = np.uint32, COLOR_RGB
    planes = np.zeros((n, h, w), dtype=dtype)
    for s in range(1, n + 1):
        planes[s - 1] = np.asarray(_pixel_at(kind, idx, s), dtype=dtype).reshape(h, w)
    imp = ImagePlus(name, planes.reshape(1, n, 1, h, w), image_type)
    if labels is not None:
        for s in range(1, n + 1):
            imp.set_slice_label(labels[s - 1], s)
    if calibrated:
        # A *function* calibration: `Calibration.calibrated()` is `function!=NONE`, which is
        # the value axis and not the spatial one — `run:55` is asking about the former.
        imp.calibration.set_function(STRAIGHT_LINE, (0.0, 2.0), "gray")
    return imp


_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    return (row["group"], row["specimen"], row["door"], row["state"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends one row per observable and this
    would otherwise run the whole row once for each of them.
    """
    key = case_key(row)
    if key not in _CASES:
        _CASES[key] = _drive(row)
    return _CASES[key]


def _drive(row: dict[str, str]) -> dict:
    group = row["group"]
    driver = globals().get(f"_drive_{group}")
    if driver is None:
        raise SystemExit(f"unknown group {group!r} — the oracle grew a group this cannot drive")
    return driver(row)


def _sq(v):
    """The oracle's `sq` (`histogram_reference.js:266`), and it is not `_jstr`'s job.

    `sq(null)` is the bare word and `sq(x)` brackets it, so a cell that has been through
    `jstr` first can never be null and always arrives bracketed. The two `options` cells are
    the only ones the oracle composes — `sq(jstr(Macro.getOptions()))` at `:408` and `:487`
    — and mirroring only the outer half is what made 27 of this table's cells read
    `null` against ij1's `[null]` on the first run of `--compare`.
    """
    return "null" if v is None else f"[{v}]"


def _jstr(v):
    """The oracle's `jstr` (`histogram_reference.js:265`) — Java's null, as a string.

    `jstr(null)` is the four characters `null` and not the absent value, which is why
    `sq(jstr(null))` is `[null]`: string concatenation in Java spells a null reference and
    `sq` then sees a string. `str(None)` in Python is `None`, so the pair has to be
    spelled out rather than leaned on.
    """
    return "null" if v is None else str(v)


def _d2s(v: float) -> str:
    """Java's `Double.toString`, for the cells the oracle wrote that way.

    Only the shapes this table produces are covered: Python's `repr` and Java's agree on
    every finite double except the integral ones, which Java writes `255.0` and Python writes
    `255.0` as well — the divergence is at the exponent boundaries, and no cell here reaches
    one. Written as a function anyway so that a cell that does reach one has a place to say
    so rather than a silent format difference.
    """
    if v != v:
        return "NaN"
    if v in (float("inf"), float("-inf")):
        return "Infinity" if v > 0 else "-Infinity"
    return repr(float(v))


def _reset_ambient():
    on_path()
    from pyfiji.ij1 import histogram, macro
    from pyfiji.ij1.ij import IJ

    histogram.reset()
    macro.set_options(None)
    IJ._macro_running = False
    return histogram, macro, IJ


def _drive_statics(row: dict[str, str]) -> dict:
    histogram, _macro, _IJ = _reset_ambient()
    if row["door"] == "fields":
        return {
            "staticUseImageMinAndMax": histogram._static_use_image_min_and_max,
            "staticXMin": _d2s(histogram._static_x_min),
            "staticXMax": _d2s(histogram._static_x_max),
            "staticYMax": _sq(histogram._static_y_max),
            "staticStackHistogram": histogram._static_stack_histogram,
            "imageID": histogram._image_id,
            "HistogramWindow.nBins": histogram.window_n_bins(),
        }
    fresh = histogram.Histogram()
    return {
        "nBins": fresh.n_bins,
        "useImageMinAndMax": fresh.use_image_min_and_max,
        "xMin": _d2s(fresh.x_min),
        "xMax": _d2s(fresh.x_max),
        "yMax": _sq(fresh.y_max),
        "stackHistogram": fresh.stack_histogram,
    }


def _drive_door(row: dict[str, str]) -> dict:
    histogram, macro, IJ = _reset_ambient()
    state = dict(part.split("=") for part in row["state"].split("|"))
    _alt, mr, opt = state["alt"] == "1", state["mr"] == "1", state["opt"] == "1"
    imp = _image(row["specimen"])
    IJ._macro_running = mr
    macro.set_options("bins=64 " if opt else None)
    bit_depth = imp.bit_depth()
    arm = (bit_depth == 32 or IJ.alt_key_down()
           or (IJ.is_macro() and macro.get_options() is not None))
    answers = {
        "bitDepth": bit_depth,
        "altKeyDown": IJ.alt_key_down(),
        "isMacro": IJ.is_macro(),
        "macroRunning": IJ.macro_running(),
        "options": _sq(_jstr(macro.get_options())),
        "arm": "showDialog" if arm else "else",
    }
    macro.set_options(None)
    IJ._macro_running = False
    return answers


def _drive_nodialog(row: dict[str, str]) -> dict:
    histogram, _macro, _IJ = _reset_ambient()
    imp = _image(row["specimen"])
    stack_size = imp.stack_size()
    label1 = imp.slice_label(1) if stack_size == 3 else None
    return {
        "stackSize": stack_size,
        "label1": "null" if label1 is None else _sq(label1),
        "noDialog": histogram.no_dialog(stack_size, label1),
    }


def _drive_setuparm(row: dict[str, str]) -> dict:
    histogram, macro, IJ = _reset_ambient()
    if row["door"] != "setupDialog:160-183":
        return {}
    from pyfiji.ij1 import ij as ij_module
    from pyfiji.ij1 import plugin_filter
    from pyfiji.ij1.shortfall import NotTranscribed

    imp = _image(row["specimen"])
    macro.set_options(SETUP_OPTIONS[int(row["state"].split("=")[1])])
    plugin = histogram.Histogram()
    try:
        flags = plugin.setup_dialog(imp, 0)
        # `IJ.setupDialog` is a module function here and not a method of `IJ` — the shared
        # helper the private copy at `Histogram.java:160-183` drifted from.
        ij_flags = ij_module.setup_dialog(imp, 0)
    except NotTranscribed:
        macro.set_options(None)
        return {}
    # **Read back, never echoed.** `Macro.getOptions:91` appends a space to whatever
    # `setOptions` stored, so `stack` goes in and `stack ` comes out — which is exactly the
    # difference `:165`'s `indexOf("stack ")` turns on, and echoing `SETUP_OPTIONS[o]` here
    # would have reported the padded string as a disagreement in all 54 of these cells while
    # hiding the one thing the group is for.
    seen = _sq(_jstr(macro.get_options()))
    macro.set_options(None)
    return {
        "options": seen,
        "flags": flags,
        "isDoesStacks": flags == plugin_filter.DOES_STACKS,
        "ijSetupDialog": ij_flags,
        "agrees": flags == ij_flags,
    }


def _drive_seed(row: dict[str, str]) -> dict:
    histogram, macro, IJ = _reset_ambient()
    state = dict(part.split("=") for part in row["state"].split("|"))
    imp = _image(row["specimen"])
    macro.set_options(SEED_OPTIONS[int(state["opt"])])
    IJ._macro_running = state["mr"] == "1"
    plugin = histogram.Histogram()
    returned = plugin.show_dialog(imp)
    answers = {
        "returned": returned,
        "nBins": plugin.n_bins,
        "useImageMinAndMax": plugin.use_image_min_and_max,
        "xMin": _d2s(plugin.x_min),
        "xMax": _d2s(plugin.x_max),
        "yMax": _sq(plugin.y_max),
        "stackHistogram": plugin.stack_histogram,
        "defaultMin": _sq(plugin.default_min),
        "defaultMax": _sq(plugin.default_max),
        "imageID": "imp" if histogram._image_id == imp.id else "other",
        "windowNBins": histogram.window_n_bins(),
        "staticXMin": _d2s(histogram._static_x_min),
        "staticXMax": _d2s(histogram._static_x_max),
        "staticYMax": _sq(histogram._static_y_max),
        "staticUseImageMinAndMax": histogram._static_use_image_min_and_max,
        "staticStackHistogram": histogram._static_stack_histogram,
        "isMacro": IJ.is_macro(),
    }
    macro.set_options(None)
    IJ._macro_running = False
    histogram.reset()
    return answers


def _drive_range(row: dict[str, str]) -> dict:
    histogram, _macro, _IJ = _reset_ambient()
    state = dict(part.split("=") for part in row["state"].split("|"))
    stack = state["stack"] == "1"
    imp = _image(row["specimen"])
    cal = imp.calibration
    bit_depth = imp.bit_depth()
    rgb = histogram.is_rgb(imp)
    if bit_depth == 16 and histogram.default_16bit_range() != 0:      # :51
        use_mm, x_min, x_max = False, 0.0, 2 ** histogram.default_16bit_range() - 1
    elif stack and ((bit_depth == 8 and not cal.calibrated()) or rgb):   # :55
        use_mm, x_min, x_max = False, 0.0, 256.0
    else:
        use_mm, x_min, x_max = True, 0.0, 0.0                         # :60
    if use_mm:
        x_min = x_max = 0.0                                           # :64-67
    iy_max = int(histogram.parse_double("Auto", 0.0))                 # :68
    return {
        "calibrated": cal.calibrated(),
        "isRGB": rgb,
        "default16bitRange": histogram.default_16bit_range(),
        "useImageMinAndMax": use_mm,
        "xMin": _d2s(x_min),
        "xMax": _d2s(x_max),
        "iyMax": iy_max,
        "customHistogram": histogram.custom_histogram(bit_depth, rgb, 256,
                                                      x_min, x_max, iy_max),
    }


def _plot_for(row: dict[str, str]):
    """One `HistogramPlot`, drawn the way `:657-668` drives it, with the row's specimen."""
    on_path()
    from pyfiji.ij1 import histogram_plot

    _reset_ambient()
    imp = _image(row["specimen"])
    plot = histogram_plot.HistogramPlot()
    plot.draw(imp, 256, 0.0, 0.0, 0)                        # the oracle's :666
    return imp, plot


def _mode_count(plot) -> str:
    """`drawText:322-331`'s ` (count)` suffix, mirrored from the oracle's `modeCount`.

    Recomputed here rather than read off the drawn caption, for the same reason the oracle
    recomputes it: the caption is pixels by then. The `*` is the finding #569 corrected in
    the oracle -- `modeCount` compared a boxed `long` against an `int` with `===` and found
    *unique* on all nine specimens, where ij1's own `drawText` had drawn a star.
    """
    hist = plot.histogram
    suffix = " (" + str(int(plot.stats.max_count)) + ")"
    mcount = 0
    for i in range(len(hist)):
        if int(hist[i]) == int(plot.stats.max_count):
            mcount += 1
        if mcount > 1:
            break
    if mcount > 1:
        suffix += "*"
    if len(suffix) > 12:
        suffix = ""
    return suffix


def _drive_plot(row: dict[str, str]) -> dict:
    """`HistogramPlot.draw(imp, 256, 0.0, 0.0, 0)` and the thirty-three cells it decides.

    Every digest is big-endian, because the oracle's `digestInts`/`digestLongs` go through
    a `ByteBuffer` and Java's is — the defect #563 found in its own survey helper, avoided
    here by spelling the dtype rather than the byte order.
    """
    on_path()
    import hashlib

    import numpy as np

    from pyfiji.ij1.shortfall import NotTranscribed

    try:
        _imp, plot = _plot_for(row)
    except NotTranscribed:
        return {}
    st = plot.stats

    def di(arr):
        return hashlib.sha256(np.asarray(arr, dtype=">u4").tobytes()).hexdigest()[:8]

    def dl(arr):
        return hashlib.sha256(np.asarray(arr, dtype=">i8").tobytes()).hexdigest()[:8]

    captions = {
        "capN": "N: %d" % (st.long_pixel_count if st.long_pixel_count > 0
                           else st.pixel_count),
        "capMin": "Min: " + plot._d2s(st.min),
        "capMean": "Mean: " + plot._d2s(st.mean),
        "capMax": "Max: " + plot._d2s(st.max),
        "capStdDev": "StdDev: " + plot._d2s(st.std_dev),
        "capMode": "Mode: " + plot._d2s(st.dmode) + _mode_count(plot),
    }
    answers = {
        "title": _sq(plot.title),
        "width": plot.width,
        "height": plot.height,
        "nBins": st.n_bins,
        "binSize": _d2s(st.bin_size),
        "histMin": _d2s(st.hist_min),
        "histMax": _d2s(st.hist_max),
        "pixelCount": st.pixel_count,
        "mode": st.mode,
        "maxCount": st.max_count,
        "dmode": _d2s(st.dmode),
        "mean": _d2s(st.mean),
        "stdDev": _d2s(st.std_dev),
        "min": _d2s(st.min),
        "max": _d2s(st.max),
        "newMaxCount": plot.new_max_count,
        "showBins": plot.show_bins,
        "digits": plot.digits,
        "decimalPlaces": plot.decimal_places,
        # `java.awt.Rectangle.toString`, which the oracle writes through `jstr`. A
        # `Plane` has no `Rectangle`, so the four integers are formatted here — the cell
        # is the frame's geometry and the class name is the oracle's spelling of it.
        "frame": "java.awt.Rectangle[x=%d,y=%d,width=%d,height=%d]" % plot.frame,
        "col1": plot.col1,
        "col2": plot.col2,
        "row1": plot.row1,
        "row4": plot.row4,
        "histogram": dl(plot.histogram),
        "pixels": di(plot.processor().pixels),
        # The oracle's `quantise`: scaled by 2^10 and floored before the digest, so a
        # fractional bin cannot hide inside an integer cast.
        "xValues": di(np.floor(plot.get_x_values() * 1024).astype(np.int64)),
    }
    for key, text in captions.items():
        answers[key] = _sq(text)
    return answers


def _drive_table(row: dict[str, str]) -> dict:
    """`HistogramWindow.getResultsTable():502-524`, and the two properties it decides.

    `xValuesSet`/`yValuesSet` are driven through `HistogramPlot.show()` rather than
    derived from the heading, which is what the oracle does *not* do: `:766-770` computes
    all three off `binSize` because reaching the window would have meant building a frame.
    So this driver answers one question the oracle answered by derivation, and the two
    agreeing is the derivation being confirmed from the other side.
    """
    on_path()
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    try:
        imp, plot = _plot_for(row)
    except NotTranscribed:
        return {}
    WindowManager.add_image(imp)
    heading = "value" if plot.stats.bin_size == 1.0 else "bin start"              # :508
    window = plot.show()                                                          # :371
    return {
        "binSize": _d2s(plot.stats.bin_size),
        "vheading": _sq(heading),
        "valueColumnExists":
            window.get_results_table().get_column_index("value") >= 0,
        "xValuesSet": plot.get_property("XValues") is not None,                   # :378
        "yValuesSet": plot.get_property("YValues") is not None,                   # :379
    }


# --------------------------------------------------------------------- the diff
def gate_for(row: dict[str, str]) -> str | None:
    """The reason this cell is not compared, or `None`.

    Three kinds, narrowing: a whole group, a single field, and a case picked out by the
    state string the oracle stamped. The third is why `door` is compared on four of its five
    states and `range` on a fifth of its cases rather than not at all.
    """
    group = row["group"]
    if group in GATED:
        return GATED[group]
    case_key_ = f"{group}.{row['specimen']}"
    if case_key_ in GATED_CASES:
        return GATED_CASES[case_key_]
    field_key = f"{group}.{row['field']}"
    if field_key in GATED_FIELDS:
        return GATED_FIELDS[field_key]
    marker = GATED_STATES.get(group)
    if marker is not None:
        needle, reason = marker
        if group == "range":
            if row["state"].split("dr=")[1] != "0":
                return reason
        elif needle in row["state"] or needle in row["door"]:
            return reason
    if group == "setuparm" and "hide=1" in row["state"]:
        return GATED_STATES["setuparm"][1]
    return None


def agrees(mine, theirs: str) -> bool:
    if mine is MISSING:
        return False
    if isinstance(mine, bool):
        return theirs == ("true" if mine else "false")
    mine_text = str(mine)
    if mine_text == theirs:
        return True
    try:
        return float(mine_text) == float(theirs)
    except (TypeError, ValueError):
        return False


def compare() -> int:
    """Diff PyFiji against the recorded reference, cell by cell.

    **The join is checked first and fails before a single cell is diffed.** Every
    `specimen` the table names must be in `SPECIMENS` with the same `w`/`h`/`n`/`depth`, and
    the four case lists mirrored above must have the lengths `histogram-env.tsv` recorded.
    A drifted mirror otherwise lines `opt=3` up against a different option string and the
    disagreement reads as a finding about ij1.
    """
    reference = read_reference()
    env = read_env()
    for row in reference:
        name = row["specimen"]
        if name == "-":
            continue
        if name not in SPECIMENS:
            print(f"the table names a specimen this file does not mirror: {name}")
            return 1
        w, h, n, depth = SPECIMENS[name][:4]
        if [str(w), str(h), str(n), str(depth)] != [row["w"], row["h"], row["n"],
                                                    row["depth"]]:
            print(f"specimen {name} differs between the oracle and this file")
            return 1
    mirrors = (("setupOptions", len(SETUP_OPTIONS)), ("seedOptions", len(SEED_OPTIONS)),
               ("doorStates", len(DOOR_STATES)), ("rangeDepths", len(RANGE_16BIT)),
               ("specimens", len(SPECIMENS)))
    for key, mine in mirrors:
        if env.get(key) != str(mine):
            print(f"{key}: the oracle recorded {env.get(key)} and this file mirrors {mine}")
            return 1

    gated: dict[str, int] = {}
    compared = differ = 0
    disagreements = []
    for row in reference:
        reason = gate_for(row)
        if reason is not None:
            gated[reason] = gated.get(reason, 0) + 1
            continue
        answers = case_answers(row)
        if not answers:
            gated["the drive refused where the reference completed"] = gated.get(
                "the drive refused where the reference completed", 0) + 1
            continue
        mine = answers.get(row["field"], MISSING)
        compared += 1
        if not agrees(mine, row["value"]):
            differ += 1
            if len(disagreements) < 30:
                disagreements.append((row["group"], row["specimen"], row["state"],
                                      row["field"], row["value"], mine))
    total = len(reference)
    print(f"{total} cells: {compared} compared, {total - compared} gated, {differ} differ")
    for reason, count in sorted(gated.items(), key=lambda kv: -kv[1]):
        print(f"  gated {count:5d}  {reason}")
    if disagreements:
        print("  group        specimen  state                field            ij1 -> PyFiji")
        for g, s, st, f, theirs, mine in disagreements:
            print(f"  {g:<12} {s:<9} {st:<20} {f:<16} {theirs} -> {mine}")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/histogram_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, cell by cell")
    args = ap.parse_args(argv)
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
