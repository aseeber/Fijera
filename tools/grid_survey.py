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

THE ROW RAN OUT OF REFUSAL AND THE GATES WENT WITH IT
======================================================

`GATED` below carried **six** fields from [#367](https://github.com/aseeber/PyFiji/issues/367)
to [#548](https://github.com/aseeber/PyFiji/issues/548), and that was this reference's one
real asymmetry: `Grid.drawGrid:127` was `new ShapeRoi(shape)` and PyFiji had no such class, so
everything above it compared and everything the `ShapeRoi` was then *used for* (`:128-144`:
its colour, its stroke width, its name, and the overlay it is added to) could not, because
the object did not exist. `ij1/shape_roi.py` is the object; the six entries are gone and
`810` previously gated cells now compare.

**What makes that a measurement rather than a claim is that no reference row moved.** The
table was taken in #367 under `jjs`, carries ij1's answer for all six fields on every drive,
and has sat in the tree ungraded for 181 tickets. `--compare` after this landing is the first
time anything asked PyFiji for them.

**`path.*` and `roi.box` were on the compared side of that line all along, and it is worth
saying why** — because it is the reason the six could be ungated with no new measurement.
The path is ij1's data and `Path` builds it; the box is `ShapeRoi.java:92`'s
`super(s.getBounds())`, which is `java.awt.geom.Path2D`'s rule and not ij1's, and the path had
to know it anyway: what `getShape()` hands back is the path shifted by exactly that origin, so
a comparison that could not compute the box could not compare a single coordinate either. The
difference the landing makes is **where PyFiji reads them from** — `_state_cells` asked the
plugin for its path and now asks the image's overlay for its ROI, which is the oracle's own
`gridRoi(imp)` and one hop further from the code under test.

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

#: The one reason that was never about the refusal, and therefore **the only one left after
#: [#548](https://github.com/aseeber/PyFiji/issues/548)**: `GenericDialog.showDialog` disposes
#: without showing under macro options and `dispose:1948` calls the first listener a second
#: time (`generic_dialog.finalize_recording`), so a scripted click runs `dialogItemChanged`
#: twice and `Grid.java:231-232` draws a second pair of doubles off the stream. The two groups
#: are two different numbers of listener calls — `once` is one and `run` is two — so on the
#: `random` and `both` states `once`'s offsets are the first pair and `run`'s are the second.
#: `docs/wayfinder/grid-rows.md` §5 is the account.
#:
#: The sentence said *"which PyFiji's refusal is inside the first of"* until #548, which is
#: how the gate was reached rather than why it exists; the gate survives the landing unchanged
#: because the `once` door is still one call and ij1's is still two.
SECOND_CALL = ("Grid.java:231-232 through GenericDialog.dispose -- the macro arm's second "
               "listener call, which the `once` group's single call does not take")

#: **Six entries left this table at [#548](https://github.com/aseeber/PyFiji/issues/548) and
#: nothing replaced them**, which is the clearest statement this reference can make about what
#: building `ij.gui.ShapeRoi` bought. They were `roi.type`, `roi.float`, `roi.name`,
#: `roi.stroke`, `roi.strokeWidth` and `overlay`, each gated on a statement of
#: `Grid.drawGrid:126-144` that had nothing to run on — *"everything the `ShapeRoi` is then
#: **used for** cannot be compared, because the object does not exist"*. The object exists, so
#: all six compare, and `810` cells moved from the gated side of this file to the compared
#: side on one commit without a single reference row being re-measured.
#:
#: What is left is the one gate that was never about the refusal.
GATED = {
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


def _grid_roi(imp):
    """The oracle's `gridRoi(imp)` — the overlay's last ROI named `|GRID|`, or `None`.

    `Overlay.getIndex` searches **backwards** (`ij1/overlay.get_index`), which is the
    asymmetry `Grid.drawGrid:140` relies on; it matters here only in that the reader and the
    writer agree about which match they mean.
    """
    on_path()
    from pyfiji.ij1 import overlay as overlay_module
    from pyfiji.ij1.grid import GRID

    if imp.overlay is None:
        return None
    index = overlay_module.get_index(imp.overlay, GRID)
    return None if index < 0 else imp.overlay[index]


def _path_cells(roi) -> dict:
    """The five `path.*` cells, spelled the way `tools/grid_reference.js` spells them.

    **Read off the `ShapeRoi` on the image**, which is what the oracle's `pathCells(roi)` does
    (`roi.getShape().getPathIterator(null)`). `ShapeRoi.java:93-95` stores the path shifted to
    the integer origin of its own bounds, so what `shape_roi.get_shape` hands back is already
    the comparable object and `roi.box` is the shift. Until #548 this function was handed
    `plugin.grid_path()` and did the translation itself, which was the closest a port with no
    `ShapeRoi` could get to asking the same question.
    """
    if roi is None:
        return {"path.n": "absent"}
    on_path()
    from pyfiji.ij1 import shape_roi

    moved = shape_roi.get_shape(roi)
    text = moved.text()
    segs = moved.segments
    ops = "".join(s[0] for s in segs)
    x, y, w, h = roi.bounds_rect()
    return {"path.n": str(len(segs)),
            "path.ops": (ops[:20] + "..." + str(len(ops))) if len(ops) > 40 else ops,
            "path.md5": _md5_8(text),
            "path.head": "-" if not segs else _seg_text(segs[0]),
            "path.tail": "-" if not segs else _seg_text(segs[-1]),
            "roi.box": f"{x},{y},{w},{h}"}


def _seg_text(seg) -> str:
    on_path()
    from pyfiji.ij1.shape_roi import float_text

    return " ".join([seg[0], *[float_text(v) for v in seg[1:]]])


def _d2s(value) -> str:
    """`Double.toString(double)` for the values this reference reaches, which are integral.

    `roi.float` is `Roi.getFloatBounds` over a `ShapeRoi`, whose `bounds` field is `None`
    (`super(s.getBounds())` takes the integer overload), so all four components are whole
    numbers and `repr(float(n))` is Java's answer for every one of them. The two spellings
    part at `1.0E7`, which no box here comes near, and `agrees` would not rescue a string
    cell if they did — so this is a narrowing that is checked by the reference rather than
    assumed: 135 `roi.float` cells and 135 `roi.strokeWidth` cells compare as text.
    """
    return repr(float(value))


def _state_cells(plugin, imp) -> dict:
    """Every number `dialogItemChanged` left behind, plus what the draw put on the image.

    The oracle's `stateCells(plugin, imp)`, including its shape: read the sixteen fields, the
    node count and the overlay, then find the grid ROI and emit `roi.box = "null"` and nothing
    else when there is not one. **The fork is on the ROI and not on the type**, because
    `grid=None` and a gate that refused the area both leave the overlay without one.
    """
    names = ["tileWidth", "tileHeight", "xstart", "ystart", "linesV", "linesH",
             "pixelWidth", "pixelHeight", "units", "isMacro", "type",
             "areaPerPoint", "color", "bold", "randomOffset", "centered"]
    attrs = ["tile_width", "tile_height", "xstart", "ystart", "lines_v", "lines_h",
             "pixel_width", "pixel_height", "units", "is_macro", "type",
             "area_per_point", "color", "bold", "random_offset", "centered"]
    out: dict = {}
    for name, attr in zip(names, attrs, strict=False):
        value = getattr(plugin, attr)
        out[name] = str(value).lower() if isinstance(value, bool) else value
    out["nodes"] = str(plugin.lines_v * plugin.lines_h)
    out["overlay"] = _overlay_cell(imp)
    roi = _grid_roi(imp)
    out.update(_path_cells(roi))
    if roi is None:
        out["roi.box"] = "null"
        return out
    out["roi.type"] = str(roi.type)
    out["roi.float"] = ",".join(_d2s(v) for v in roi.float_bounds())
    out["roi.name"] = "null" if roi.name is None else roi.name
    out["roi.stroke"] = _colour_cell(roi.stroke_color)
    out["roi.strokeWidth"] = _d2s(roi.stroke_width)
    return out


def _colour_cell(colour) -> str:
    """The oracle's `colorCell` — `c.getRGB() & 0xffffff`, or `null`.

    A colour is an `(r, g, b)` triple in this package (ADR 0007 §6, `roi_defaults_dialog.
    AWT_COLORS`), so the packing is here and the alpha `getRGB` would carry is the byte the
    mask throws away on both sides.
    """
    if colour is None:
        return "null"
    r, g, b = colour
    return str((r << 16) | (g << 8) | b)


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


class _StopAtTheDialog(Exception):
    """`Grid.showDialog:183` deleted, for the `once` group — see `_drive_prologue`.

    Not a `NotTranscribed` and not an `AssertionError`: it is this instrument saying where it
    cut the method, and naming it is what keeps `_drive_prologue`'s `except` from swallowing a
    real failure one statement earlier.
    """


def _stop_at_the_dialog(self, *args, **kwargs):
    raise _StopAtTheDialog


def _drive_prologue(row: dict[str, str]):
    """`show_dialog()` under macro options, stopped before the dialog it would show.

    One drive serves the `dialog` and `once` groups: `showDialog:152-168` is the prologue,
    `:169-176` the six widgets, and `:182` the listener call that draws. Nothing between them
    can be reached separately, and nothing between them is optional.

    **`Grid.showDialog:183` is cut off here, and until #548 it cut itself off.** The `once`
    door is `dialogItemChanged` invoked exactly once, and `:183`'s `gd.showDialog()` is where
    the second call comes from: under macro options `GenericDialog.show_dialog` disposes at
    `:1510` and `dispose:1948` calls the first registered listener again (the module docstring
    above, and `docs/wayfinder/grid-rows.md` §5). While `:127` refused, catching the raise
    stopped the method between the two calls for free. It has to be done on purpose now, and
    the honest way to do it is to take out the statement rather than to work around it — so
    `GenericDialog.show_dialog` is replaced for the duration of this one drive by a raiser,
    and the `run` group two functions down calls the real one.

    **The replacement is on the class and not on the instance**, because `Grid.showDialog:169`
    constructs its own dialog and there is nothing for a caller to reach into. It is restored
    in the `finally`, and `tests/test_grid.py` asserts the restoration — an instrument that
    could leave `GenericDialog.show_dialog` monkeypatched would make every later test in the
    process read a dialog that never shows.
    """
    on_path()
    import threading

    from pyfiji.ij1 import generic_dialog, macro

    imp = _image(row["specimen"])
    options = CASES.get(row["state"], "pyfiji-suppresses-the-dialog")
    plugin = _fresh(imp)
    plugin.imp = imp
    saved_name = threading.current_thread().name
    threading.current_thread().name = "Run$_grid"
    macro.set_options(options)
    real_show = generic_dialog.GenericDialog.show_dialog
    generic_dialog.GenericDialog.show_dialog = _stop_at_the_dialog
    try:
        plugin.show_dialog()
    except _StopAtTheDialog:
        pass
    finally:
        generic_dialog.GenericDialog.show_dialog = real_show
        macro.set_options(None)
        threading.current_thread().name = saved_name
    return plugin, imp


def _drive_dialog(row: dict[str, str]) -> dict:
    """`showDialog:152-168`, the four numbers the prologue computes.

    `places` is a **local** in ij1 and has no field to read back, so it is computed here as
    `2 if cal.scaled() else 0` — the ternary `:156-166` spells as a branch.
    `circular_roi_maker_survey._drive_status` does the same for `digits` and for the same
    reason: a one-line mapping of a value this table already grades separately is not a second
    transcription of the method.
    """
    plugin, imp = _drive_prologue(row)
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
    plugin, imp = _drive_prologue(row)
    answers = {"outcome": "OK", "returned": "true"}
    answers.update(_state_cells(plugin, imp))
    return answers


def _drive_run(row: dict[str, str]) -> dict:
    """`run("")` on the macro arm, with the recorded click's own precondition on the overlay.

    **The ten gated cells are here and they are the only ones left in this file.** ij1's
    `showDialog` reaches `gd.showDialog()`, which under options disposes and calls the listener
    a second time, and `Grid.java:231-232` draws a second pair of doubles off the stream. Only
    `random` and `both` can tell the two apart — every other case's second call writes the
    numbers the first one did — so the gate is applied to those two states only, and the `once`
    group is the ungated reading.

    **PyFiji runs both calls now**, where until #548 it raised inside the first; what is gated
    is still exactly the same ten fields on the same two states, because the divergence was
    never the refusal. It was `_drive_once`'s door and this one being two different numbers of
    listener calls, which is ij1's arrangement and not this port's.
    """
    on_path()
    import threading

    from pyfiji.ij1 import grid as grid_module, macro, roi as roi_module, window_manager

    imp = _image(row["specimen"])
    imp.set_overlay([roi_module.Roi(4, 4, 8, 8)])
    options = CASES[row["state"]]
    saved_name = threading.current_thread().name
    saved_area = grid_module.save_area_per_point
    threading.current_thread().name = "Run$_grid"
    macro.set_options(options)
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = _fresh(imp)
    try:
        plugin.run("")
    finally:
        window_manager.WindowManager.set_temp_current_image(None)
        macro.set_options(None)
        threading.current_thread().name = saved_name
        after_area = grid_module.save_area_per_point
        grid_module.save_area_per_point = saved_area
    answers = {"outcome": "OK",
               "isMacro": str(plugin.is_macro).lower(),
               "gridOnEntry": "null" if plugin.grid_on_entry is None else "?",
               "saveAreaPerPoint": after_area}
    answers.update(_state_cells(plugin, imp))
    if row["state"] in ("random", "both"):
        answers["_gated"] = {field: GATED[field] for field in SECOND_CALL_FIELDS}
    return answers


def _drive_overlay(row: dict[str, str]) -> dict:
    """`drawGrid(null)` alone, and then the same entry state through a whole `grid=None` run.

    **Both doors ran to completion in PyFiji before this class was built**, which was the
    point the group was written to make: the arm that refused was the arm that draws, and the
    arm that deletes has no `ShapeRoi` in it. Both still run; what the group measures now is
    the arm by itself rather than the only arm available.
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
