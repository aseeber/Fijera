"""Compare PyFiji's `Image ▸ Stacks ▸ Tools  ▸ Plot XY Profile` against ij1's own answer.

Two commands, in this order:

    .venv/Scripts/python.exe tools/stack_plotter_survey.py --measure
    .venv/Scripts/python.exe tools/stack_plotter_survey.py --compare

The first one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is `circular_roi_maker_survey`'s and
`grid_survey`'s shape: an unattended session cannot type a `jjs` command line, and the same
measurement behind a tool's flag can. **No `--write-synth`**: a specimen here is a shape, a
bit depth, a pixel formula and a selection box, and the formula is four lines mirrored
between this file and `tools/stack_plotter_reference.js`. Findings in
`docs/wayfinder/stack-plotter-rows.md`
([#389](https://github.com/aseeber/PyFiji/issues/389)).

WHAT IS GATED AND WHY IT IS TWO WHOLE GROUPS RATHER THAN A LIST OF FIELDS
========================================================================
`GATED` here is keyed by **group**, not by field, and holds two entries — `run` and
`ylimits`. That is the shape the refusal has: `StackPlotter.run:65` is `new
ProfilePlot(imp)` inside the loop, so everything the row computes above it is reachable and
nothing below it is, and the two groups below it are below it *entirely*. A per-field table
like `grid_survey`'s would be twelve copies of one sentence.

The five graded groups are not a consolation prize. `extent` is the dispatch that decides
which of four arms this row takes, `walk` is every `setPosition` the loop makes before it
stops, `guard` is the two exits that never reach a plot at all, and `dims` is every
`ImagePlus` answer the dispatch reads — including `getImageStackSize` beside `getStackSize`
and `oneSliceStack`, which is the trio `image_plus.image_stack_size`'s docstring argues
from.

WHY THE `run` GROUP IS MEASURED AT ALL
======================================
It is the reference whoever pays `ij.gui.ProfilePlot` will grade against, and it is cheap:
the same drive that produces the graded groups produces it. It also carries the one cell
this row's finding turns on — `out.currentSlice` on the `deep` specimen, where `:86`'s
`output.setSlice(slice)` is handed a **z** index for a stack indexed by **frame**.

`--measure` refuses a run whose `windows.open` is not zero, which is this instrument's whole
promise: the oracle drives `output.show()` and only `Interpreter.setBatchMode(true)` keeps
that from building a `StackWindow`.
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "stack-plotter-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "stack-plotter-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "stack_plotter_reference.js"

MISSING = "<absent>"

#: Keyed by **group**, and the value is the ij1 statement that stops the port. ~~Two
#: entries~~ **— empty since [#579](https://github.com/aseeber/PyFiji/issues/579)**, which
#: built the row. The two that were here were
#:
#:     "run":     "StackPlotter.java:65, new ProfilePlot(imp) -- the refusal, and :71-91
#:                 is everything after it"
#:     "ylimits": "StackPlotter.java:65, new ProfilePlot(imp) -- getMin/getMax are the
#:                 mechanism's own numbers"
#:
#: and the shape they had is what made them leave together: the gate was keyed on a
#: **group** rather than on a field because one statement stopped both groups entirely, so
#: the ticket that paid that statement emptied the table in one move. `grid_survey`'s
#: per-field gate would have had twelve entries to retire one at a time and no way to say
#: that they were one absence.
#:
#: The mapping is **kept** rather than deleted, which is `profiler.MENU_GAPS`' shape one
#: tool over: `compare` still prints *"0 gated"*, and a later arm of this row that cannot be
#: driven lands here rather than in a comment. `check_clauses` reads the empty-gate path
#: through `test_every_ungated_cell_of_the_reference_agrees`.
#:
#: `compare` prints the reason and the count rather than the absence: a gate that is not
#: printed is a gate nobody re-examines.
GATED: dict[str, str] = {}

#: `[w, h, nC, nZ, nT, depth, fill, roi, entry]`, mirrored from
#: `tools/stack_plotter_reference.js`. `roi` is `None` or `(x, y, w, h)`; `entry` is the
#: `(c, z, t)` the image is positioned at before the drive.
#:
#: The join back to the oracle is the `w`/`h`/`nc`/`nz`/`nt`/`depth` columns themselves
#: rather than a digest — `compare` checks all six before it diffs a single answer, because
#: two files hold this table and nothing else ties them together.
SPECIMENS: dict[str, tuple] = {
    "st8":   (64, 64, 1, 17, 1, 8, "ramp", (32, 32, 16, 16), (1, 1, 1)),
    "st16":  (96, 64, 1, 16, 1, 16, "ramp", (32, 32, 16, 16), (1, 1, 1)),
    "high":  (32, 32, 1, 5, 1, 8, "high", (8, 8, 16, 16), (1, 1, 1)),
    "plane": (32, 32, 1, 1, 1, 8, "ramp", (8, 8, 16, 16), (1, 1, 1)),
    "noroi": (32, 32, 1, 5, 1, 8, "ramp", None, (1, 1, 1)),
    "mid":   (32, 32, 1, 6, 1, 8, "ramp", (8, 8, 16, 16), (1, 4, 1)),
    "zt":    (32, 32, 1, 3, 4, 8, "ramp", (8, 8, 16, 16), (1, 2, 3)),
    "cz":    (32, 32, 3, 4, 1, 8, "ramp", (8, 8, 16, 16), (2, 3, 1)),
    "czt":   (32, 32, 2, 3, 4, 8, "ramp", (8, 8, 16, 16), (2, 2, 2)),
    "deep":  (32, 32, 1, 9, 2, 8, "ramp", (8, 8, 16, 16), (1, 7, 2)),
}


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

    `windows.open` matters more here than in any earlier reference of this shape, because
    this oracle is the first one to drive an `ImagePlus.show()` on purpose. `batch.mode` is
    checked as well: a run that left batch mode on would have shown the window and a run
    that never turned it on would have shown eight of them.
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
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this machine "
              "and not ij1 (#89) — the reference is not usable", file=sys.stderr)
        return 1
    if env.get("ij.instance") != "false" or env.get("windows.open") != "0":
        print(f"the run had an ImageJ instance ({env.get('ij.instance')}) or "
              f"{env.get('windows.open')} window(s) open — it took the desktop",
              file=sys.stderr)
        return 1
    if env.get("batch.mode") != "false":
        print("the oracle left batch mode on, so a later instrument in the same JVM would "
              "silently stop showing windows", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}, "
          f"headless={env.get('headless')}, batch images={env.get('batch.images')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _pixel_value(fill, depth, x, y, n):
    """The oracle's `pixelValue`, mirrored — `n` is the one-based flat stack index."""
    if fill == "high":
        return 120 + ((x + y + n) % 40)
    if depth == 16:
        return 60000 + ((x * 7 + y * 13 + n * 29) % 4001)
    return (x * 7 + y * 13 + n * 29) % 251


def _image(name: str):
    """One specimen, built the way the oracle builds it — planes, dimensions, selection,
    entry position.

    The flat plane order is ij1's: `ImageStack.addSlice` in index order, and
    `ImagePlus.convertIndexToPosition` walks channel fastest, then slice, then frame
    (`ImagePlus.java:1953-1955`). PyFiji's array is `(nT, nZ, nC, h, w)`, whose C-order flat
    index is the same walk, so one `reshape` puts the oracle's slice `i` in the plane ij1
    would have found it in — which is what makes the two pixel recipes comparable at all.
    """
    on_path()
    import numpy as np

    from pyfiji.ij1.image_plus import GRAY8, GRAY16, ImagePlus
    from pyfiji.ij1.roi import RECTANGLE, Roi

    w, h, nc, nz, nt, depth, fill, box, entry = SPECIMENS[name]
    n = nc * nz * nt
    dtype = np.uint16 if depth == 16 else np.uint8
    planes = np.zeros((n, h, w), dtype=dtype)
    xs = np.arange(w, dtype=np.int64)[None, :]
    ys = np.arange(h, dtype=np.int64)[:, None]
    for i in range(1, n + 1):
        if fill == "high":
            planes[i - 1] = (120 + ((xs + ys + i) % 40)).astype(dtype)
        elif depth == 16:
            planes[i - 1] = (60000 + ((xs * 7 + ys * 13 + i * 29) % 4001)).astype(dtype)
        else:
            planes[i - 1] = ((xs * 7 + ys * 13 + i * 29) % 251).astype(dtype)
    image_type = GRAY16 if depth == 16 else GRAY8
    imp = ImagePlus(name, planes.reshape(1, n, 1, h, w), image_type)
    imp.set_dimensions(nc, nz, nt)
    if box is not None:
        imp.roi = Roi(x=box[0], y=box[1], width=box[2], height=box[3], type=RECTANGLE)
    imp.set_position(*entry)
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
    if group in GATED:
        return {"gated": GATED[group]}
    if group == "statics":
        return _drive_statics()
    if group == "dims":
        return _drive_dims(row)
    if group == "extent":
        return _drive_extent(row)
    if group == "guard":
        return _drive_guard(row)
    if group == "walk":
        return _drive_walk(row)
    if group == "ylimits":
        return _drive_ylimits(row)
    if group == "run":
        return _drive_run(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _reset():
    """The globals a drive can move, back where the oracle found them.

    `macro.reset_abort` is the one that is **sticky**: `IJ.error` with a title calls
    `macro.abort()` and nothing clears it, so without this the `guard` group's second case
    would read `true` because its first one did. The oracle clears the same static by
    reflection between cases, which is what makes the pair comparable.
    """
    on_path()
    from pyfiji.ij1 import macro, profile_plot
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.reset()
    macro.reset()
    macro.reset_abort()
    profile_plot.reset()
    IJ.logs.clear()
    IJ.last_error_message = None


def _drive_statics() -> dict:
    on_path()
    _reset()
    from pyfiji.ij1 import profile_plot, stack_plotter

    fresh = stack_plotter.StackPlotter()
    return {"outcome": "OK",
            "channel.initial": fresh.channel,
            "slice.initial": fresh.slice,
            "frame.initial": fresh.frame,
            "frames.initial": fresh.frames,
            "profilePlot.fixedMin": profile_plot.get_fixed_min(),
            "profilePlot.fixedMax": profile_plot.get_fixed_max()}


def _roi_box(imp) -> str:
    roi = imp.roi
    if roi is None:
        return "null"
    x, y, w, h = roi.bounds_rect()
    return f"{x},{y},{w},{h}"


def _drive_dims(row: dict[str, str]) -> dict:
    """Every `ImagePlus` answer `run` reads, at the entry position, nothing driven."""
    on_path()
    _reset()
    imp = _image(row["specimen"])
    c, z, t = imp.position
    return {"outcome": "OK",
            "nDimensions": imp.n_dimensions(),
            "stackSize": imp.stack_size(),
            "imageStackSize": imp.image_stack_size(),
            # PyFiji has no `oneSliceStack`; ADR 0007 leaves the count to the shape. The
            # constant answer is the claim `image_plus.image_stack_size`'s docstring makes,
            # and the reference measures `false` on all ten specimens.
            "oneSliceStack": "false",
            "nChannels": imp.n_channels,
            "nSlices": imp.n_slices,
            "nFrames": imp.n_frames,
            "channel": c,
            "slice": z,
            "frame": t,
            "currentSlice": imp.current_slice,
            "roi.box": _roi_box(imp)}


def _drive_extent(row: dict[str, str]) -> dict:
    """`plot_extent` and the two guards around it, which is `run:24-50` whole.

    `guard` is derived here the way `run` derives it — the selection test first, then the
    dimension test — rather than read off a field, because ij1 has no field for it either.
    """
    on_path()
    _reset()
    from pyfiji.ij1 import stack_plotter

    imp = _image(row["specimen"])
    plugin = stack_plotter.StackPlotter()
    if imp.roi is None:
        return {"outcome": "OK", "guard": "noRoi", "dim": -1, "length": 0,
                "plotFrames": "true", "channel": plugin.channel, "slice": plugin.slice,
                "frame": plugin.frame, "frames": plugin.frames}
    dim, length, plot_frames = plugin.plot_extent(imp)
    if dim < 3:
        return {"outcome": "OK", "guard": "notStack", "dim": dim, "length": 0,
                "plotFrames": "true", "channel": plugin.channel, "slice": plugin.slice,
                "frame": plugin.frame, "frames": plugin.frames}
    return {"outcome": "OK", "guard": "plot", "dim": dim, "length": length,
            "plotFrames": str(plot_frames).lower(), "channel": plugin.channel,
            "slice": plugin.slice, "frame": plugin.frame, "frames": plugin.frames}


def _drive_guard(row: dict[str, str]) -> dict:
    """`run("")` on the two arms that never reach a plot, through the menu's own door.

    The whole method runs here — `IJ.get_image` included — so what is graded is the row and
    not a helper: `window_manager.set_temp_current_image` is what `IJ.getImage` reads, the
    same way the oracle set it.
    """
    on_path()
    _reset()
    from pyfiji.ij1 import macro, profile_plot, stack_plotter
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.shortfall import NotTranscribed
    from pyfiji.ij1.window_manager import WindowManager

    imp = _image(row["specimen"])
    WindowManager.set_temp_current_image(imp)
    plugin = stack_plotter.StackPlotter()
    refused = None
    try:
        plugin.run("")
    except NotTranscribed as exc:                   # pragma: no cover - a guard row cannot
        refused = str(exc)
    finally:
        WindowManager.set_temp_current_image(None)
    if refused is not None:
        return {"outcome": "THREW",
                "note": "a guard arm reached the refusal: " + refused}
    c, z, t = imp.position
    return {"outcome": "OK",
            "error.message": IJ.get_error_message(),
            "macro.abort": str(macro.aborted()).lower(),
            "imp.position": f"{c},{z},{t}",
            "imp.currentSlice": imp.current_slice,
            "roi.box": _roi_box(imp),
            "profilePlot.fixedMin": profile_plot.get_fixed_min(),
            "profilePlot.fixedMax": profile_plot.get_fixed_max(),
            # `WindowManager.getWindowCount()` counts the frames ij1 has on screen; PyFiji
            # has no frames, so what stands in for it is the image list — which
            # `set_temp_current_image` does not add to, exactly as ij1's does not. Both
            # answer 0, and the cell exists so that an arm which grew a window on either
            # side would be read as the divergence it is rather than going unmeasured.
            "windows.open": len(WindowManager.images),
            "channel": plugin.channel,
            "slice": plugin.slice,
            "frame": plugin.frame,
            "frames": plugin.frames}


def _drive_walk(row: dict[str, str]) -> dict:
    """`:57-64`'s position sequence, re-driven one `set_position` at a time.

    **`run` cannot be used here and the reason is the finding**: it stops inside the first
    iteration, so driving it would answer `pos.0` and nothing else. What is graded instead
    is the loop's own statements against the same `plot_extent` the row uses, which is every
    call the loop would make — the refusal is the statement *after* each of them.
    """
    on_path()
    _reset()
    from pyfiji.ij1 import stack_plotter

    imp = _image(row["specimen"])
    plugin = stack_plotter.StackPlotter()
    dim, length, plot_frames = plugin.plot_extent(imp)
    answers: dict = {"outcome": "OK", "length": length}
    for i in range(length):
        if dim == 3:
            imp.set_position(*imp.position_from_index(i + 1))        # :58
        if dim > 3:                                                  # :59
            if plot_frames:
                imp.set_position(plugin.channel, plugin.slice, i + 1)   # :61
            else:
                imp.set_position(plugin.channel, i + 1, plugin.frame)   # :63
        c, z, t = imp.position
        answers[f"pos.{i}"] = f"{c},{z},{t}"
        answers[f"slice.{i}"] = imp.current_slice
    return answers


def _drive_ylimits(row: dict[str, str]) -> dict:
    """`:56-68`'s accumulator, restated beside the answer the data alone would give.

    The oracle's own block, statement for statement — and it does **not** call `run`, for
    the same reason `_drive_walk` does not: `run` reports one triple of numbers and this
    group wants `length` of them, each one named for the frame it came from. Driving `run`
    and then asking `ProfilePlot`'s statics would answer `0.0, 0.0`, because `:90` puts
    them back.

    `zeroAnchored` is the cell the group exists for: `ymin != dataMin || ymax != dataMax`
    is true on all eight specimens, which is `:55-56`'s seed-at-zero showing up as a
    property of every plot this row has ever drawn.
    """
    on_path()
    _reset()
    from pyfiji.ij1 import profile_plot, stack_plotter

    imp = _image(row["specimen"])
    plugin = stack_plotter.StackPlotter()
    dim, length, plot_frames = plugin.plot_extent(imp)
    ymin = ymax = 0.0                                                # :55-56
    data_min = data_max = None
    answers: dict = {"outcome": "OK"}
    for i in range(length):
        if dim == 3:
            imp.set_position(*imp.position_from_index(i + 1))        # :58
        if dim > 3:                                                  # :59
            if plot_frames:
                imp.set_position(plugin.channel, plugin.slice, i + 1)   # :61
            else:
                imp.set_position(plugin.channel, i + 1, plugin.frame)   # :63
        pp = profile_plot.ProfilePlot(imp)                           # :65
        lo, hi = pp.get_min(), pp.get_max()
        if lo < ymin:                                                # :67
            ymin = lo
        if hi > ymax:                                                # :68
            ymax = hi
        data_min = lo if data_min is None or lo < data_min else data_min
        data_max = hi if data_max is None or hi > data_max else data_max
        answers[f"pp.min.{i}"] = lo
        answers[f"pp.max.{i}"] = hi
    answers["ymin"] = ymin
    answers["ymax"] = ymax
    answers["dataMin"] = data_min
    answers["dataMax"] = data_max
    answers["zeroAnchored"] = str(ymin != data_min or ymax != data_max).lower()
    return answers


def _plot_digest(plane) -> str:
    """`stack_plotter_reference.js:276-293` — **MD5 over four bytes per pixel**, and it is
    not the digest `command-effects.tsv` takes of the same image.

    The oracle walks `ip.get(x, y)` and feeds the value big-endian in four bytes whatever
    the processor's depth is, then takes the first four bytes of the MD5. `command_effects.
    js:685-694` hashes a `[B` array's **own** bytes with SHA-256. So an 8-bit plot has two
    committed digests that cannot be compared with each other, and `tests/test_stack_
    plotter.py` §9 reproduces both rather than deriving one from the other.

    Spelled here rather than borrowed, because the two instruments disagree on the hash,
    the stride and the byte order, and a helper shared between them would be wrong in one.
    """
    import hashlib

    import numpy as np

    values = np.ascontiguousarray(plane).astype(">u4")
    return hashlib.md5(values.tobytes()).hexdigest()[:8]


def _drive_run(row: dict[str, str]) -> dict:
    """`run("")` end to end under batch mode — the whole row, including `output.show()`.

    **`macro.batch_mode` is what keeps this headless**, and it is the same statement the
    oracle made: `Interpreter.setBatchMode(true)` sends `ImagePlus.show()` down
    `ImagePlus.java:496-503` into the batch table, and `image_plus.show:5083-5085` is that
    arm here. Without it `show_listener` is unset and the row raises a `RuntimeError` that
    has nothing to do with this port's fidelity.

    `windows.open` stands in for `WindowManager.getWindowCount()` the way `_drive_guard`'s
    does: batch mode adds no image to the list, so both answer `0` and a drive that grew a
    window on either side would read as the divergence it is.
    """
    on_path()
    _reset()
    from pyfiji.ij1 import image_stack, macro, profile_plot, stack_plotter
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    imp = _image(row["specimen"])
    WindowManager.set_temp_current_image(imp)
    plugin = stack_plotter.StackPlotter()
    macro.batch_mode = True
    try:
        plugin.run("")                                               # :21-91
        out = WindowManager.current_image
        c, z, t = imp.position
        answers: dict = {"outcome": "OK",
                         "out.title": out.title,
                         "out.w": out.width,
                         "out.h": out.height,
                         "out.bitDepth": out.bit_depth(),
                         "out.stackSize": out.stack_size(),
                         "out.currentSlice": out.current_slice,
                         "imp.position": f"{c},{z},{t}",
                         "imp.currentSlice": imp.current_slice,
                         "profilePlot.fixedMin": profile_plot.get_fixed_min(),
                         "profilePlot.fixedMax": profile_plot.get_fixed_max(),
                         "error.message": IJ.get_error_message(),
                         "macro.abort": str(macro.aborted()).lower(),
                         "windows.open": len(WindowManager.images),
                         "channel": plugin.channel,
                         "slice": plugin.slice,
                         "frame": plugin.frame,
                         "frames": plugin.frames}
        stack = image_stack.stack_of(out)
        for j in range(1, stack.size() + 1):
            answers[f"out.px.{j - 1}"] = _plot_digest(stack.get_pixels(j))
        return answers
    finally:
        macro.batch_mode = False
        WindowManager.set_temp_current_image(None)


# --------------------------------------------------------------------- the diff
def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than
    matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits (`1.0E7` against `10000000.0`). So a numeric cell is compared as a number
    and a string cell as a string, and which it is depends on what PyFiji put there.

    `None` is the one answer that is neither: `IJ.get_error_message` drains to it and the
    oracle's `Objects.toString(null)` writes `null`, so the two have to be spelled the same
    before either comparison can run.
    """
    if got is MISSING:
        return False
    if got is None:
        return want == "null"
    if isinstance(got, str):
        return got == want
    try:
        target = float(want)
    except ValueError:
        return False
    value = float(got)
    if math.isnan(target) or math.isnan(value):
        return math.isnan(target) and math.isnan(value)
    return value == target


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say which field moved."""
    on_path()
    rows = read_reference()

    # The join, and it fails before a single answer is diffed: the specimen recipes are
    # mirrored between two files and nothing else ties them together.
    for row in rows:
        name = row["specimen"]
        if name == "-":
            continue
        if name not in SPECIMENS:
            print(f"specimen {name} is in the reference and not in this file — the recipe "
                  f"mirror is broken", file=sys.stderr)
            return 1
        w, h, nc, nz, nt, depth = SPECIMENS[name][:6]
        mine = (str(w), str(h), str(nc), str(nz), str(nt), str(depth))
        theirs = (row["w"], row["h"], row["nc"], row["nz"], row["nt"], row["depth"])
        if mine != theirs:
            print(f"specimen {name}: this file says {mine}, the reference measured "
                  f"{theirs} — the join is broken", file=sys.stderr)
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
    print(f"{total} reference cells over {len(_CASES)} cases: {compared} compared, "
          f"{compared - len(differ)} agree, {len(differ)} disagree, "
          f"{sum(gated.values())} gated")
    for reason in sorted(reasons):
        print(f"    gated on {reason}: {reasons[reason]} cell(s)")
    for group in sorted(counts):
        bad = sum(1 for r, _g, _w in differ if r["group"] == group)
        note = f", {gated[group]} gated" if group in gated else ""
        print(f"    {group:11s} {counts[group]:5d} cells, {bad} disagree{note}")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:10s} {r["specimen"]:8s} {r["door"]:12s} {r["state"]:14s} '
              f'{r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/stack_plotter_reference.js under jjs")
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
