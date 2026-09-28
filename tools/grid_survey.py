"""Compare PyFiji's `Analyze ▸ Tools ▸ Grid...` against ij1's own answer.

Two commands, in this order:

    .venv/Scripts/python.exe tools/grid_survey.py --measure
    .venv/Scripts/python.exe tools/grid_survey.py --compare

The first one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is `circular_roi_maker_survey`'s shape:
an unattended session cannot type a `jjs` command line, and the same measurement behind a
tool's flag can. **No `--write-synth`**, because this row never reads a pixel: a specimen here
is a width, a height and a calibration, and the recipe is five lines mirrored between this
file and `tools/grid_reference.js`. Findings in `docs/wayfinder/grid-rows.md`
([#367](https://github.com/aseeber/PyFiji/issues/367)).

THE ROW REFUSES AT `new ShapeRoi` AND THE GATES ARE WHAT THAT COSTS
===================================================================

`GATED` below is **not empty**, and that is this reference's one real asymmetry.
`Grid.drawGrid:127` is `new ShapeRoi(shape)`; everything above it — the six-way dispatch, the
five path builders, the whole of `dialogItemChanged`'s arithmetic and both arms of the
overlay bookkeeping when the shape is null — is transcribed and compared. Everything the
`ShapeRoi` is then *used for* (`:128-144`: its colour, its stroke width, its name, and the
overlay it is added to) cannot be, because the object does not exist.

**`path.*` and `roi.box` are on the compared side of that line and it is worth saying why.**
The path is ij1's data and `ij1/grid.py`'s `Path` builds it; the box is
`ShapeRoi.java:92`'s `super(s.getBounds())`, which is `java.awt.geom.Path2D`'s rule and not
ij1's, and the path has to know it anyway — what `getShape()` hands back is the path shifted
by exactly that origin, so a comparison that could not compute the box could not compare a
single coordinate either.

WHERE THE TWO SIDES GENUINELY DISAGREE, AND IT IS FOUR CELLS
=============================================================

`GenericDialog.showDialog` disposes without showing under macro options and `dispose` calls
the first listener a second time, so a scripted click runs `dialogItemChanged` **twice**. For
fifteen of the sixteen cases the second call writes the same numbers as the first. For
`random` it does not — `:231-232` draws two more doubles off the stream — so the `run`
group's `xstart` and `ystart` are the *second* pair and PyFiji, which refuses inside the
first call, holds the first. Those cells are gated by name in `_drive_run`, and the `once`
group is the ungated reading of the same arithmetic.
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "grid-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "grid-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "grid_reference.js"

MISSING = "<absent>"

#: The seed `tools/grid_reference.js` reseeds `Grid.random` with before every drive, mirrored.
#: `Grid.java:19` is `new Random(System.currentTimeMillis())`, so without this there is no
#: repeatable answer to compare — see the module docstring of `ij1/grid.py`.
SEED = 367

#: The one reason that is not about the refusal: `GenericDialog.showDialog` disposes without
#: showing under macro options and `dispose:1948` calls the first listener a second time
#: (`generic_dialog.finalize_recording`), so a scripted click runs `dialogItemChanged` twice
#: and `Grid.java:231-232` draws a second pair of doubles off the stream. PyFiji refuses
#: inside the **first** call, so on the `random` and `both` states its offsets are the first
#: pair and ij1's are the second. The `once` group is the ungated reading of the same
#: arithmetic, and `docs/wayfinder/grid-rows.md` §5 is the account.
SECOND_CALL = ("Grid.java:231-232 through GenericDialog.dispose -- the macro arm's second "
               "listener call, which PyFiji's refusal is inside the first of")

#: Every field below `Grid.drawGrid:127`'s `new ShapeRoi(shape)`, with the statement that
#: produces it. **Per field and not per case**: the same cells compare for `grid=None`, where
#: no shape is built and the null arm runs end to end in PyFiji, so the gate is applied by
#: `_drive_*` only on the drives that reached the refusal.
GATED = {
    "roi.type": "Grid.java:127, new ShapeRoi(shape) -- ij.gui.ShapeRoi, the refusal itself",
    "roi.float": "Grid.java:127, Roi.getFloatBounds on the ShapeRoi the refusal did not build",
    "roi.name": "Grid.java:143, overlay.add(roi, GRID) -- below the refusal",
    "roi.stroke": "Grid.java:128, roi.setStrokeColor -- below the refusal",
    "roi.strokeWidth": "Grid.java:129-136, the bold arm -- below the refusal",
    "overlay": "Grid.java:138-144, the add half of the overlay bookkeeping -- below the "
               "refusal",
    "xstart": SECOND_CALL,
    "ystart": SECOND_CALL,
    "linesV": SECOND_CALL,
    "linesH": SECOND_CALL,
    "path.n": SECOND_CALL,
    "path.ops": SECOND_CALL,
    "path.md5": SECOND_CALL,
    "path.head": SECOND_CALL,
    "path.tail": SECOND_CALL,
    "roi.box": SECOND_CALL,
}

#: The ten fields above that `SECOND_CALL` explains, applied by `_drive_run` and by nothing
#: else. Four of them — `linesV`, `linesH`, `path.n`, `path.ops` — happen to **agree** on every
#: specimen in this set, because the two offsets differ by a pixel and the tile count does not.
#: They are gated anyway: a cell that agrees by arithmetic accident is not a cell the port was
#: asked about, and leaving it ungated would make the reference look one pixel stronger than it
#: is. `roi.box` is in the same position for the same reason.
SECOND_CALL_FIELDS = ("xstart", "ystart", "linesV", "linesH",
                      "path.n", "path.ops", "path.md5", "path.head", "path.tail", "roi.box")

#: `[w, h, unit, pixel_width, pixel_height]`, mirrored from `tools/grid_reference.js`. The
#: pixels are never read by this row, so a specimen is a shape and a calibration; the join back
#: to the oracle is the `w`/`h`/`unit`/`pw`/`ph` columns themselves rather than a digest,
#: because there is no array to digest.
SPECIMENS: dict[str, tuple] = {
    "a": (64, 64, None, 1.0, 1.0),
    "b": (96, 64, None, 1.0, 1.0),
    "odd": (101, 51, None, 1.0, 1.0),
    "mm": (64, 64, "mm", 0.25, 0.25),
    "aniso": (64, 64, "mm", 0.25, 0.5),
    "unit": (64, 64, "mm", 1.0, 1.0),
    "tiny": (12, 12, None, 1.0, 1.0),
}

#: The sixteen option strings, mirrored from the oracle's `CASES`. `Macro.trimKey` takes the
#: first word of a label up to its colon and lower-cases it (`Macro.java:159-168`), so the six
#: widgets of `showDialog:170-175` answer to `grid`, `area`, `color`, `bold`, `center` and
#: `random`.
CASES: dict[str, str] = {
    "lines": "grid=Lines",
    "hlines": "grid=[Horizontal Lines]",
    "crosses": "grid=Crosses",
    "points": "grid=Points",
    "circles": "grid=Circles",
    "none": "grid=None",
    "bold": "grid=Lines bold",
    "center": "grid=Lines center",
    "random": "grid=Lines random",
    "both": "grid=Lines center random",
    "area64": "grid=Lines area=64",
    "carea64": "grid=Lines area=64 center",
    "ccross": "grid=Crosses area=64 center",
    "small": "grid=Lines area=1",
    "xsmall": "grid=Crosses area=20",
    "lsmall": "grid=Lines area=20",
    "bogus": "grid=Lines color=Chartreuse bold",
}

#: The four overlay entry states the `overlay` group drives, mirrored: `(count, named)`.
ENTRY_STATES: dict[str, tuple] = {
    "empty": (0, False),
    "one": (1, False),
    "two": (2, False),
    "grid": (1, True),
}

#: The eight stored preference strings the `settings` group drives, mirrored. `None` is *the
#: key is absent*, where `Prefs.get` hands back its own default.
PREF_CASES: dict[str, str | None] = {
    "default": None,
    "bold": "Crosses,Red,bold ",
    "centered": "Points,Blue,centered ",
    "random": "Circles,Yellow,random ",
    "both": "Lines,Green,bold centered random ",
    "none": "None,Orange,- ",
    "short": "Lines,Cyan",
    "empty": "",
}

#: The four field states `saveSettings` is driven from, mirrored:
#: `(type, color, bold, centered, randomOffset)`.
SAVE_CASES: dict[str, tuple] = {
    "plain": ("Lines", "Cyan", False, False, False),
    "bold": ("Crosses", "Red", True, False, False),
    "all": ("Points", "Blue", True, True, True),
    "none": ("None", "Orange", False, False, True),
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
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would go
    on to `--compare` against a truncated table and report the hole as agreement.
    `rows.threw` is the tell.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.

    **`prefs.keysBefore` and not `keysAfter`, which is this instrument's one departure from
    the shape `circular_roi_maker_survey` set.** `Grid.saveSettings` writes `.grid.options`,
    and driving it is the point of the `settings` group — so the question *"did this JVM load
    the team's IJ_Prefs.txt"* has to be asked of the table at **entry**. Each case removes the
    key it wrote in its own `finally`, and `prefs.foreign` is the check that they all did.

    `windows.open` is checked as well, because this oracle constructs a `GenericDialog` per
    case and a dialog that reached `showDialog()` would be a modal window on somebody's
    desktop. It never calls it; the assertion is what says so afterwards.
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
    if env.get("prefs.foreign") != "-":
        print(f"the oracle left {env.get('prefs.foreign')} in the preference table — the "
              f"settings group did not clean up after itself", file=sys.stderr)
        return 1
    if env.get("ij.instance") != "false" or env.get("windows.open") != "0":
        print(f"the run had an ImageJ instance ({env.get('ij.instance')}) or "
              f"{env.get('windows.open')} window(s) open — it took the desktop",
              file=sys.stderr)
        return 1
    if env.get("seed") != str(SEED):
        print(f"the oracle seeded Grid.random with {env.get('seed')} and this file mirrors "
              f"{SEED} — the random group cannot be compared", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}, "
          f"headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _image(name: str):
    """One specimen, built the way the oracle builds it — shape and calibration."""
    on_path()
    import numpy as np

    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    w, h, unit, pw, ph = SPECIMENS[name]
    imp = ImagePlus(name, np.zeros((1, 1, 1, h, w), dtype=np.uint8), GRAY8)
    if unit is not None:
        cal = Calibration()
        cal.set_unit(unit)
        cal.pixel_width = pw
        cal.pixel_height = ph
        imp.calibration = cal
    return imp


def _entry_overlay(imp, count: int, named: bool) -> None:
    """The oracle's `entryOverlay` — `count` ROIs at 4,4,8,8 and 14,4,8,8, the first of them
    named `|GRID|` when `named`."""
    on_path()
    from pyfiji.ij1 import overlay as overlay_module, roi as roi_module
    from pyfiji.ij1.grid import GRID

    if count == 0:
        return
    rois = []
    for i in range(count):
        r = roi_module.Roi(4 + i * 10, 4, 8, 8)
        if named and i == 0:
            overlay_module.add_named(rois, r, GRID)
        else:
            rois.append(r)
    imp.set_overlay(rois)


def _fresh(imp):
    on_path()
    from pyfiji.ij1 import grid as grid_module, java_random

    plugin = grid_module.Grid()
    plugin.random = java_random.Random(SEED)
    return plugin


def _overlay_cell(imp) -> str:
    """The oracle's `overlayCell` — `size;type:x,y,w,h:name` per ROI, or `null`."""
    ovl = imp.overlay
    if ovl is None:
        return "null"
    parts = []
    for r in ovl:
        x, y, w, h = r.bounds_rect()
        parts.append(f"{r.type}:{x},{y},{w},{h}:{'-' if r.name is None else r.name}")
    return f"{len(ovl)};" + ";".join(parts)


def _md5_8(text: str) -> str:
    import hashlib

    return hashlib.md5(text.encode("utf-8")).hexdigest()[:8]


def _path_cells(path) -> dict:
    """The five `path.*` cells, spelled the way `tools/grid_reference.js` spells them.

    The reference reads the path back off the `ShapeRoi` it was handed to, and
    `ShapeRoi.java:93-95` shifts it by the integer origin of its own bounds — so the
    comparable object is `path.translated(-x, -y)` and `roi.box` is the shift.
    """
    if path is None:
        return {"path.n": "absent"}
    x, y, w, h = path.bounds()
    moved = path.translated(-x, -y)
    text = moved.text()
    segs = moved.segments
    ops = "".join(s[0] for s in segs)
    return {"path.n": str(len(segs)),
            "path.ops": (ops[:20] + "..." + str(len(ops))) if len(ops) > 40 else ops,
            "path.md5": _md5_8(text),
            "path.head": "-" if not segs else _seg_text(segs[0]),
            "path.tail": "-" if not segs else _seg_text(segs[-1]),
            "roi.box": f"{x},{y},{w},{h}"}


def _seg_text(seg) -> str:
    on_path()
    from pyfiji.ij1.grid import _format_float

    return " ".join([seg[0]] + [_format_float(v) for v in seg[1:]])


def _state_cells(plugin, imp, path, refused: bool) -> dict:
    """Every number `dialogItemChanged` left behind, plus the path it built.

    `path` is `plugin.grid_path()` re-evaluated after the refusal, which is the same call
    `draw_grid` made: the instance's fields are exactly as the raise left them and `grid_path`
    reads no stream. For the drives that never reached a builder it is `None`.
    """
    names = ["tileWidth", "tileHeight", "xstart", "ystart", "linesV", "linesH",
             "pixelWidth", "pixelHeight", "units", "isMacro", "type",
             "areaPerPoint", "color", "bold", "randomOffset", "centered"]
    attrs = ["tile_width", "tile_height", "xstart", "ystart", "lines_v", "lines_h",
             "pixel_width", "pixel_height", "units", "is_macro", "type",
             "area_per_point", "color", "bold", "random_offset", "centered"]
    out: dict = {}
    for name, attr in zip(names, attrs):
        value = getattr(plugin, attr)
        out[name] = str(value).lower() if isinstance(value, bool) else value
    out["nodes"] = str(plugin.lines_v * plugin.lines_h)
    out["overlay"] = _overlay_cell(imp)
    out.update(_path_cells(path))
    if path is None:
        out["roi.box"] = "null"
    if refused:
        # `:128-144` never ran, so the six cells below `new ShapeRoi` have no answer here.
        out["_gated"] = {k: GATED[k] for k in
                         ("roi.type", "roi.float", "roi.name", "roi.stroke",
                          "roi.strokeWidth", "overlay")}
    return out


_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    return (row["group"], row["specimen"], row["door"], row["state"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends one row per observable and this would
    otherwise run the whole row once for each of them.
    """
    key = case_key(row)
    if key not in _CASES:
        _CASES[key] = _drive(row)
    return _CASES[key]


def _drive(row: dict[str, str]) -> dict:
    group = row["group"]
    if group == "statics":
        return _drive_statics()
    if group == "dialog":
        return _drive_dialog(row)
    if group == "once":
        return _drive_once(row)
    if group == "run":
        return _drive_run(row)
    if group == "overlay":
        return _drive_overlay(row)
    if group == "settings":
        return _drive_settings(row)
    if group == "random":
        return _drive_random(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _drive_statics() -> dict:
    on_path()
    from pyfiji.ij1 import grid as g

    fresh = g.Grid()
    answers = {"outcome": "OK",
               "crossSize": g.CROSS_SIZE,
               "colors": "|".join(g.COLORS),
               "colors.length": str(len(g.COLORS)),
               "types": "|".join(g.TYPES),
               "types.length": str(len(g.TYPES)),
               "saveAreaPerPoint": g.save_area_per_point,
               "LINES": str(g.LINES), "HLINES": str(g.HLINES), "CROSSES": str(g.CROSSES),
               "POINTS": str(g.POINTS), "CIRCLES": str(g.CIRCLES), "NONE": str(g.NONE),
               "OPTIONS": g.OPTIONS, "GRID": g.GRID,
               "types[CIRCLES]": g.TYPES[g.CIRCLES],
               "types[NONE]": g.TYPES[g.NONE],
               "CIRCLES==NONE": str(g.CIRCLES == g.NONE).lower(),
               "imp.initial": "null" if fresh.imp is None else "?",
               "gridOnEntry.initial": "null" if fresh.grid_on_entry is None else "?",
               "centerCheckbox.initial": "null" if fresh.center_checkbox is None else "?",
               "randomCheckbox.initial": "null" if fresh.random_checkbox is None else "?"}
    initial = {"tileWidth": fresh.tile_width, "tileHeight": fresh.tile_height,
               "xstart": fresh.xstart, "ystart": fresh.ystart,
               "linesV": fresh.lines_v, "linesH": fresh.lines_h,
               "pixelWidth": fresh.pixel_width, "pixelHeight": fresh.pixel_height,
               "units": fresh.units, "isMacro": str(fresh.is_macro).lower(),
               "type": fresh.type, "areaPerPoint": fresh.area_per_point,
               "color": fresh.color, "bold": str(fresh.bold).lower(),
               "randomOffset": str(fresh.random_offset).lower(),
               "centered": str(fresh.centered).lower()}
    for name, value in initial.items():
        answers[name + ".initial"] = value
    return answers


def _drive_prologue(row: dict[str, str]):
    """`show_dialog()` under macro options, caught at the refusal.

    One drive serves the `dialog` and `once` groups: `showDialog:152-168` is the prologue,
    `:169-176` the six widgets, and `:182` the listener call that raises. Nothing between
    them can be reached separately, and nothing between them is optional.
    """
    on_path()
    import threading

    from pyfiji.ij1 import macro
    from pyfiji.ij1.shortfall import NotTranscribed

    imp = _image(row["specimen"])
    options = CASES.get(row["state"], "pyfiji-suppresses-the-dialog")
    plugin = _fresh(imp)
    plugin.imp = imp
    saved_name = threading.current_thread().name
    threading.current_thread().name = "Run$_grid"
    macro.set_options(options)
    refused = False
    try:
        plugin.show_dialog()
    except NotTranscribed:
        refused = True
    finally:
        macro.set_options(None)
        threading.current_thread().name = saved_name
    return plugin, imp, refused


def _drive_dialog(row: dict[str, str]) -> dict:
    """`showDialog:152-168`, the four numbers the prologue computes.

    `places` is a **local** in ij1 and has no field to read back, so it is computed here as
    `2 if cal.scaled() else 0` — the ternary `:156-166` spells as a branch.
    `circular_roi_maker_survey._drive_status` does the same for `digits` and for the same
    reason: a one-line mapping of a value this table already grades separately is not a second
    transcription of the method.
    """
    plugin, imp, _refused = _drive_prologue(row)
    cal = imp.calibration
    w, h, _unit, _pw, _ph = SPECIMENS[row["specimen"]]
    return {"outcome": "OK",
            "scaled": str(cal.scaled()).lower(),
            "pixelWidth": plugin.pixel_width,
            "pixelHeight": plugin.pixel_height,
            "units": plugin.units,
            "places": "2" if cal.scaled() else "0",
            "areaPerPoint": plugin.area_per_point,
            "cal.units": cal.get_units(),
            "minArea.raw": (w * h) / 50000.0}


def _drive_once(row: dict[str, str]) -> dict:
    plugin, imp, refused = _drive_prologue(row)
    path = plugin.grid_path() if refused else None
    answers = {"outcome": "OK", "returned": "true"}
    answers.update(_state_cells(plugin, imp, path, refused))
    return answers


def _drive_run(row: dict[str, str]) -> dict:
    """`run("")` on the macro arm, with the recorded click's own precondition on the overlay.

    **The four gated cells are here.** ij1's `showDialog` reaches `gd.showDialog()`, which
    under options disposes and calls the listener a second time; PyFiji raises inside the
    first. Only `random` and `both` can tell the two apart — every other case's second call
    writes the numbers the first one did — so the gate is applied to those two states only,
    and the `once` group is the ungated reading.
    """
    on_path()
    import threading

    from pyfiji.ij1 import grid as grid_module, macro, roi as roi_module, window_manager
    from pyfiji.ij1.shortfall import NotTranscribed

    imp = _image(row["specimen"])
    imp.set_overlay([roi_module.Roi(4, 4, 8, 8)])
    options = CASES[row["state"]]
    saved_name = threading.current_thread().name
    saved_area = grid_module.save_area_per_point
    threading.current_thread().name = "Run$_grid"
    macro.set_options(options)
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = _fresh(imp)
    refused = False
    try:
        plugin.run("")
    except NotTranscribed:
        refused = True
    finally:
        window_manager.WindowManager.set_temp_current_image(None)
        macro.set_options(None)
        threading.current_thread().name = saved_name
        after_area = grid_module.save_area_per_point
        grid_module.save_area_per_point = saved_area
    path = plugin.grid_path() if refused else None
    answers = {"outcome": "OK",
               "isMacro": str(plugin.is_macro).lower(),
               "gridOnEntry": "null" if plugin.grid_on_entry is None else "?",
               "saveAreaPerPoint": after_area}
    answers.update(_state_cells(plugin, imp, path, refused))
    if row["state"] in ("random", "both"):
        gated = dict(answers.get("_gated", {}))
        for field in SECOND_CALL_FIELDS:
            gated[field] = GATED[field]
        answers["_gated"] = gated
    return answers


def _drive_overlay(row: dict[str, str]) -> dict:
    """`drawGrid(null)` alone, and then the same entry state through a whole `grid=None` run.

    **Both doors run to completion in PyFiji**, which is the point: the arm that refuses is
    the arm that draws, and the arm that deletes has no `ShapeRoi` in it.
    """
    on_path()
    import threading

    from pyfiji.ij1 import macro, window_manager

    count, named = ENTRY_STATES[row["state"]]
    imp = _image(row["specimen"])
    _entry_overlay(imp, count, named)
    plugin = _fresh(imp)
    if row["door"] == "drawGrid(null)":
        plugin.imp = imp
        plugin.draw_grid_shape(None)
        return {"outcome": "OK",
                "overlay": _overlay_cell(imp),
                "overlay.null": str(imp.overlay is None).lower(),
                "cancel.restorable": str(imp.overlay is not None).lower()}
    saved_name = threading.current_thread().name
    threading.current_thread().name = "Run$_grid"
    macro.set_options("grid=None")
    window_manager.WindowManager.set_temp_current_image(imp)
    try:
        plugin.run("")
    finally:
        window_manager.WindowManager.set_temp_current_image(None)
        macro.set_options(None)
        threading.current_thread().name = saved_name
    return {"outcome": "OK",
            "overlay": _overlay_cell(imp),
            "overlay.null": str(imp.overlay is None).lower(),
            "gridOnEntry": "null" if plugin.grid_on_entry is None else "roi",
            "cancel.restorable":
                str(imp.overlay is not None and plugin.grid_on_entry is not None).lower()}


def _drive_settings(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import grid as grid_module, prefs

    saved_session = prefs._session.pop(prefs.GRID_OPTIONS.name, None)
    saved_area = grid_module.save_area_per_point
    try:
        if row["door"] == "getSettings":
            stored = PREF_CASES[row["state"]]
            if stored is not None:
                prefs.set(prefs.GRID_OPTIONS, stored)
            grid_module.save_area_per_point = 12.5
            plugin = grid_module.Grid()
            plugin.get_settings()
            return {"outcome": "OK",
                    # The oracle's `row()` writes `-` for any empty cell, so the `empty` case's
                    # stored string comes back as a dash and not as nothing.
                    "prefs": "absent" if stored is None else (stored or "-"),
                    "type": plugin.type,
                    "areaPerPoint": plugin.area_per_point,
                    "color": plugin.color,
                    "bold": str(plugin.bold).lower(),
                    "centered": str(plugin.centered).lower(),
                    "randomOffset": str(plugin.random_offset).lower()}
        kind, color, bold, centered, random_offset = SAVE_CASES[row["state"]]
        plugin = grid_module.Grid()
        plugin.type = kind
        plugin.color = color
        plugin.bold = bold
        plugin.centered = centered
        plugin.random_offset = random_offset
        plugin.area_per_point = 37.25
        grid_module.save_area_per_point = 0.0
        plugin.save_settings()
        return {"outcome": "OK",
                "prefs": prefs.get(prefs.GRID_OPTIONS),
                "saveAreaPerPoint": grid_module.save_area_per_point}
    finally:
        grid_module.save_area_per_point = saved_area
        prefs._session.pop(prefs.GRID_OPTIONS.name, None)
        if saved_session is not None:
            prefs._session[prefs.GRID_OPTIONS.name] = saved_session


def _drive_random(row: dict[str, str]) -> dict:
    """`java.util.Random(SEED)` and the two `(int)(nextDouble()*tile)` the row makes of it.

    `ij1/java_random.Random` is `java.util.Random` transcribed; this group is what says so for
    this row's stream.
    """
    on_path()
    from pyfiji.ij1 import java_random

    tile = float(row["state"].split("=")[1])
    rnd = java_random.Random(SEED)
    d1 = rnd.next_double()
    d2 = rnd.next_double()
    d3 = rnd.next_double()
    d4 = rnd.next_double()
    return {"outcome": "OK",
            "d1": d1, "d2": d2, "d3": d3, "d4": d4,
            "xstart.first": str(int(d1 * tile)),
            "ystart.first": str(int(d2 * tile)),
            "xstart.second": str(int(d3 * tile)),
            "ystart.second": str(int(d4 * tile))}


# --------------------------------------------------------------------- the diff
def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the same
    64 bits (`1.0E7` against `10000000.0`). So a numeric cell is compared as a number and a
    string cell as a string, and which it is depends on what PyFiji put there: a path digest is
    a `str`, a tile width is a `float`.
    """
    if got is MISSING:
        return False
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
        w, h, unit, pw, ph = SPECIMENS[name]
        mine = (str(w), str(h), "-" if unit is None else unit, float(pw), float(ph))
        theirs = (row["w"], row["h"], row["unit"], float(row["pw"]), float(row["ph"]))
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
        reason = answers.get("_gated", {}).get(row["field"])
        if reason:
            gated[row["group"]] = gated.get(row["group"], 0) + 1
            reasons[reason] = reasons.get(reason, 0) + 1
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
        print(f'  {r["group"]:8s} {r["specimen"]:6s} {r["door"]:18s} {r["state"]:9s} '
              f'{r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/grid_reference.js under jjs")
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
