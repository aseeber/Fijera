"""Diff PyFiji's one `ij.plugin.Orthogonal_Views` row against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/orthogonal_views_survey.py --measure
    .venv/Scripts/python.exe tools/orthogonal_views_survey.py --compare

`--measure` runs `tools/orthogonal_views_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** — `docs/agents/measuring.md` §3, and
`tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag rather
than a command line in a comment for `convolver_survey`'s reason: an unattended agent cannot
type a `jjs` command line, and the same measurement behind a tool's flag can.

WHAT IS GATED, AND WHY EACH OF THE TWO REASONS IS A DIFFERENT KIND OF ABSENCE
=============================================================================
~~The row refuses at `Orthogonal_Views.addListeners:168-177`~~ — **it runs, as of
[#614](https://github.com/aseeber/PyFiji/issues/614)**, and that refusal gated nothing in this
table either way: every method it sat above was transcribed and compared. What is gated is two
other things, and they are named per cell rather than counted:

* **`ImagePlus.getLocationAsString`** — `updateCrosses:812` ends on it and PyFiji has no
  spelling of that method, so the `status` cell is ij1's alone.
* **the boundary of the instrument** — every `views` case ends in a `RAISED`
  `NullPointerException` at `:293`, which is the oracle's own stopping point and not a
  statement about the port. Those rows carry no comparable value at all.

**~~`ij.gui.ShapeRoi`~~ WAS THE THIRD AND IT HAD BEEN PAID FOR 66 TICKETS.** The gate said the
three `*.ovl` cells were *"a selection class PyFiji has no line of"*;
[#548](https://github.com/aseeber/PyFiji/issues/548) built `ij1/shape_roi.py` for
`Analyze ▸ Tools ▸ Grid...` and nothing came back here to read it. #614 did, and the 384 cells
it covered — `xy.ovl`, `xz.ovl` and `yz.ovl` over 128 cases — now compare. They are worth more
than their count: an `*.ovl` cell is `size;type:x,y,w,h:name` per ROI, so it is the only thing
in this reference that checks `setOverlay:780-781`'s **named** add-and-remove, the idiom
`dispose:586` depends on to take the plug-in's cross off an image and leave the user's own
overlay alone. The `*.cross` cells read the same ROIs' `getShape()` back and were never gated,
which is why the gate could sit there looking harmless.

`az` IS AN INPUT COLUMN AND ITS CHECK IS A TRANSCRIPTION CHECK
===============================================================
`run:101-103` is unreachable under `jjs` — `:109` reads a canvas off a window that does not
exist — so the oracle *sets* `ax`, `ay` and `az` on the instance rather than measuring ij1
computing them. `--compare` re-derives all three from each specimen's calibration on PyFiji's
side and compares them to the columns, and that comparison is named `guard` rather than folded
into the pixel groups, because a cell whose two sides are two transcriptions of one division is
weaker evidence than a cell ij1 produced. The `aniso` specimen is why it is worth making at
all: `1.2/0.4` is `2.9999999999999996`, so a port that simplified the ratio to 3 would be
caught here and nowhere else.

NO `--check`
============
`tests/test_orthogonal_views.py` reads the committed reference and makes the same comparison,
so the ratchet is a test rather than a flag here. `lut_editor_survey`, `command_lister_survey`
and `convolver_survey` are the precedent, and the consequence is worth stating because it is
easy to get backwards: a `tools/*.py` holding the double-quoted literal for that flag would
join `check_sweep`'s population and move the running total in `CLAUDE.md`. This one does not,
and the total was read off the tool rather than off the sentence.
"""
from __future__ import annotations

import argparse
import csv
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "orthogonal-views-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "orthogonal-views-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "orthogonal_views_reference.js"

#: The two gates, each with the statement it is about. A `field` prefix, so a reason covers
#: a family and a new cell in that family cannot arrive ungated by accident. The third,
#: `ij.gui.ShapeRoi` over the three `*.ovl` cells, retired at #614 — see the docstring.
LOCATION_STRING = ("ImagePlus.getLocationAsString:2823-2842 -- updateCrosses:812 ends on it "
                   "and PyFiji has no spelling of that method")
INSTRUMENT_EDGE = ("the oracle's own boundary -- updateViews:293 throws with no window to "
                   "hang a canvas off, which is where this reference stops measuring")

GATES = {
    "status": LOCATION_STRING,
    "exception": INSTRUMENT_EDGE,
}

#: The specimens, mirrored from `tools/orthogonal_views_reference.js`' own table. A mirror and
#: not an import, because the oracle runs under Nashorn and there is no third home for the
#: pair; `tests/test_orthogonal_views.py` asserts the two agree on every column the reference
#: carries (`kind`, `w`, `h`, `n`, `az`), so a drift is a red test rather than a silent
#: re-baselining.
SPECIMENS = {
    "a":     ("byte", 64, 64, 17, 1.0, 1.0, 1.0, None),
    "b":     ("short", 96, 64, 16, 1.0, 1.0, 1.0, None),
    "f32":   ("float", 48, 32, 9, 1.0, 1.0, 1.0, None),
    "rgb":   ("color", 40, 24, 7, 1.0, 1.0, 1.0, None),
    "calz":  ("byte", 32, 24, 11, 0.5, 0.5, 2.5, "micron"),
    "aniso": ("byte", 28, 20, 13, 0.4, 0.8, 1.2, "mm"),
    "thin":  ("byte", 24, 16, 11, 1.0, 1.0, 0.02, "mm"),
    "deep":  ("byte", 20, 12, 5, 0.1, 0.1, 10.0, "mm"),
}

#: `ij.process`'s four class names, keyed by `image_plus`' type constant — the cell ij1 writes
#: as `getClass().getSimpleName()`. `COLOR_256` shares `ByteProcessor`, which is why this is a
#: map and not a list.
PROCESSOR_NAMES = {0: "ByteProcessor", 1: "ShortProcessor", 2: "FloatProcessor",
                   3: "ByteProcessor", 4: "ColorProcessor"}

MISSING = "<absent>"


def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


# --------------------------------------------------------------------- the reference
def read_env() -> dict:
    if not ENV.exists():
        raise SystemExit(f"no env table at {ENV} — run --measure first")
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def read_reference() -> list:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    **The exit status is not the instrument**: the oracle catches a failed case into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would go
    on to `--compare` against a truncated table and report the hole as agreement.
    `rows.threw` is the tell, and `rows.raised` is deliberately *not* — every `views` case
    ends in one by construction.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.

    `ij.macroRunning.after` is checked because the oracle sets that private static **true**
    for the length of the sweep, to make `ImagePlus.show` take ij1's own no-window arm
    (`ImagePlus.java:496`). A run that ended with it still set would have left the JVM in a
    state its next measurement would inherit; there is no next measurement in this process,
    which is exactly why the restore has to be asserted rather than trusted.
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
    if env.get("ij.macroRunning.after") != env.get("ij.macroRunning.before"):
        print("the oracle did not put IJ.macroRunning back", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}, "
          f"headless={env.get('headless')}, prefs.foreign={env.get('prefs.foreign')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def build(name: str):
    """The specimen, in PyFiji's own classes — `tools/orthogonal_views_reference.js`' mirror.

    `a` and `b` are `command_effects.js:1922-1955`' two, built from the same
    `(x, y, z)` arithmetic rather than opened from a file. `docs/agents/measuring.md`'s rule
    (#87): where the input is part of what is under test, build it in both languages, because
    a TIFF arrives carrying a display range and this row reads one at `:93-94`.
    """
    on_path()
    from pyfiji.ij1 import calibration as calibration_mod, image_plus

    kind, w, h, n, pw, ph, pd, unit = SPECIMENS[name]
    z = np.arange(1, n + 1)[:, None, None]
    y = np.arange(h)[None, :, None]
    x = np.arange(w)[None, None, :]
    if name == "a":
        vol = ((x * 4 + y * 7 + z * 11) % 256).astype(np.uint8)
        vol[0, 0, 0:4] = [0, 255, 127, 128]
        image_type = image_plus.GRAY8
    elif name == "b":
        first = (61000 + ((x * 5 + y * 13) % 2000)).astype(np.uint16)
        rest = (60000 + ((x * 5 + y * 13 + z * 29) % 5536)).astype(np.uint16)
        vol = np.where(z == 1, first, rest).astype(np.uint16)
        vol[1, 0, 0:2] = [65535, 60000]
        image_type = image_plus.GRAY16
    elif kind == "float":
        vol = (x * 0.25 + y * 1.5 + z * 7.125).astype(np.float32)
        image_type = image_plus.GRAY32
    elif kind == "color":
        r = (x * 6 + z * 11) % 256
        g = (y * 9 + z * 3) % 256
        b = (x * 2 + y * 5 + z * 17) % 256
        vol = (((r << 16) | (g << 8) | b) + np.zeros((n, h, w), dtype=np.int64))
        vol = vol.astype(np.uint32)
        image_type = image_plus.COLOR_RGB
    else:
        vol = ((x * 4 + y * 7 + z * 11) % 256).astype(np.uint8)
        vol = vol + np.zeros((n, h, w), dtype=vol.dtype)
        image_type = image_plus.GRAY8
    vol = np.broadcast_to(vol, (n, h, w)).astype(vol.dtype)
    imp = image_plus.ImagePlus.from_array("s", vol, image_type=image_type)
    if name == "b":
        imp.set_display_range(60000, 65535)
    if unit is not None:
        cal = calibration_mod.Calibration()
        cal.set_unit(unit)
        cal.pixel_width = pw
        cal.pixel_height = ph
        cal.pixel_depth = pd
        imp.set_calibration(cal)
    return imp


def az_of(name: str) -> float:
    _kind, _w, _h, _n, pw, _ph, pd, _unit = SPECIMENS[name]
    return pd / pw


def ay_of(name: str) -> float:
    _kind, _w, _h, _n, pw, ph, _pd, _unit = SPECIMENS[name]
    return ph / pw


def points_for(name: str):
    _kind, w, h, _n, _pw, _ph, _pd, _unit = SPECIMENS[name]
    return {"mid": (w // 2, h // 2), "corner": (w - 1, 0)}


def _instance(name: str, rotate_yz: bool, flip_xz: bool):
    """One `Orthogonal_Views` with the fields `run:82-119` would have set.

    **The same door `tools/orthogonal_views_reference.js` uses on ij1's side**, where it is
    spelled with `setAccessible(true)`: the oracle cannot call `run` either, because `:109`
    reads a canvas off a window that does not exist. So both sides of every cell below are
    reached by setting the fields and invoking the method by name, and the two lists of
    fields are the same list.
    """
    on_path()
    from pyfiji.ij1 import image_stack, orthogonal_views

    imp = build(name)
    ov = orthogonal_views.Orthogonal_Views()
    ov.rotate_yz = rotate_yz                                     # :39
    ov.flip_xz = flip_xz                                         # :40
    ov.hyperstack = False                                        # :62
    ov.rgb = imp.bit_depth() == 24                               # :83
    ov.minimum, ov.maximum = imp.processor().range()             # :93-94
    ov.cal = imp.calibration                                     # :95
    ov.cal_xz = imp.calibration.copy()                           # :96
    ov.cal_yz = imp.calibration.copy()                           # :97
    ov.ax = 1.0                                                  # :101
    ov.ay = ay_of(name)                                          # :102
    ov.az = az_of(name)                                          # :103
    # `:86` and `:89` — the two carriers, which the oracle sets by the same two calls
    # (`orthogonal_views_reference.js:551-552`). They were absent on this side while
    # `createImagePlus` named its `FileInfo` clone untranscribed and `calibrate` named its
    # two `setCalibration` calls the same way; #614 built both, so the two field lists are
    # the same list again.
    ov.yz_image = imp.create_image_plus()                        # :86
    ov.xz_image = imp.create_image_plus()                        # :89
    return imp, image_stack.stack_of(imp), ov


def _prepared(name: str, rotate_yz: bool, flip_xz: bool):
    """`_instance` with `createProcessors` already run — every pixel group's first three lines."""
    imp, stack, ov = _instance(name, rotate_yz, flip_xz)
    made = ov.create_processors(stack)                           # :120
    return imp, stack, ov, made


def _plane_cells(prefix: str, plane) -> dict:
    """The ten cells `pixCells` writes on the oracle's side, in PyFiji's own vocabulary."""
    on_path()
    from pyfiji.ij1 import image_plus

    pix = plane.pixels
    bits = plane.bit_depth
    if bits == 32:
        samples = pix.astype(np.float32).view(np.int32)
        total = float(pix.astype(np.float64).sum())
    elif bits == 24:
        samples = (pix.astype(np.int64) & 0xFFFFFF)
        total = float(samples.sum())
    else:
        samples = pix.astype(np.int64)
        total = float(samples.sum())
    text = ",".join(str(int(v)) for v in samples.reshape(-1))
    lo, hi = plane.range()
    import hashlib

    return {
        f"{prefix}.class": PROCESSOR_NAMES[plane.image_type],
        f"{prefix}.w": str(plane.width),
        f"{prefix}.h": str(plane.height),
        f"{prefix}.bits": str(image_plus.BIT_DEPTH[plane.image_type]),
        f"{prefix}.md5": hashlib.md5(text.encode("utf-8")).hexdigest()[:8],
        f"{prefix}.first": str(int(samples.reshape(-1)[0])),
        f"{prefix}.last": str(int(samples.reshape(-1)[-1])),
        f"{prefix}.sum": repr(total),
        f"{prefix}.dmin": repr(float(lo)),
        f"{prefix}.dmax": repr(float(hi)),
    }


def _overlay_cells(prefix: str, imp) -> dict:
    """The oracle's `overlayCell` spelling: `size;type:x,y,w,h:name` per ROI, or `null`.

    384 cells that were gated until [#614](https://github.com/aseeber/PyFiji/issues/614) on
    a `ShapeRoi` this port had built 66 tickets earlier — see the module docstring. The
    *name* is what makes them worth having: it is `CROSS`, and `setOverlay:780-781` is a
    remove-then-add under that name, which is the only idiom in this row that `dispose:586`
    depends on and the only one the `*.cross` cells cannot see.

    `getType()` is `Roi.COMPOSITE`, 9, because `shape_roi.new` assigns it after the `super`
    call (`ShapeRoi.java:164`); the box is `(0,0,w,h)` on every case, because `drawCross`
    spans the whole image both ways.
    """
    marks = imp.overlay
    if marks is None:
        return {f"{prefix}.ovl": "null"}
    parts = [f"{r.type}:{r.x},{r.y},{r.width},{r.height}:"
             f"{'-' if r.name is None else r.name}" for r in marks]
    return {f"{prefix}.ovl": ";".join([str(len(marks)), *parts])}


def _cal_cells(prefix: str, cal, imp) -> dict:
    """The nine cells `calCells` writes. `menuBar` is `setIJMenuBar(false)`, which both
    `calibrate:201` and `:210` set and neither reads — a flag on the output image.

    ~~*"carried as a constant here because PyFiji's `Calibration` has no image behind it"*~~
    — the flag was never the calibration's and the two output images exist here as of
    [#614](https://github.com/aseeber/PyFiji/issues/614), so the cell is read off the image
    the oracle reads it off. It still answers `false` on every case; what changed is that it
    is now a read of `ImagePlus._set_ij_menu_bar` after `calibrate:201`/`:210` wrote it,
    where before it was this line.
    """
    return {
        f"{prefix}.pixelWidth": repr(float(cal.pixel_width)),
        f"{prefix}.pixelHeight": repr(float(cal.pixel_height)),
        f"{prefix}.pixelDepth": repr(float(cal.pixel_depth)),
        f"{prefix}.xUnit": cal.get_x_unit(),
        f"{prefix}.yUnit": cal.get_y_unit(),
        f"{prefix}.zUnit": cal.get_z_unit(),
        f"{prefix}.invertY": "true" if cal.get_invert_y() else "false",
        f"{prefix}.scaled": "true" if cal.scaled() else "false",
        f"{prefix}.menuBar": "true" if imp._set_ij_menu_bar else "false",
    }


def _path_cell(path) -> str:
    """The oracle's `pathCell` spelling: `M0.0,32.0 L17.0,32.0 …`, space separated."""
    return " ".join(f"{op}{float(np.float32(px))!r},{float(np.float32(py))!r}"
                    for op, px, py in path)


def pyfiji_cells(row: dict) -> dict:
    """Every comparable cell of one reference row, keyed exactly as the oracle keyed it.

    One function over the whole table rather than one per group, because the six groups share
    four lines of setup and the thing that differs is a single call. Returns a dict; a field
    the port cannot produce is simply absent from it, and `compare` reads that absence against
    `GATES`.
    """
    on_path()

    group = row["group"]
    name = row["specimen"]
    rotate_yz = row["rotateYZ"] == "true"
    flip_xz = row["flipXZ"] == "true"
    az = az_of(name)

    if group == "guard":
        return {"az": repr(az), "ay": repr(ay_of(name)),
                "refuses": "true" if az > 100 else "false",
                "message": f"Z spacing ({int(az)}) is too large."}

    if group == "create":
        imp, stack, ov, made = _prepared(name, rotate_yz, flip_xz)
        if not made:
            return {"returned": "false"}
        return {"returned": "true",
                "fp1.class": PROCESSOR_NAMES[ov.fp1.image_type],
                "fp1.w": str(ov.fp1.width), "fp1.h": str(ov.fp1.height),
                "fp2.class": PROCESSOR_NAMES[ov.fp2.image_type],
                "fp2.w": str(ov.fp2.width), "fp2.h": str(ov.fp2.height)}

    if group == "calibrate":
        imp, stack, ov = _instance(name, rotate_yz, flip_xz)
        cal_yz, cal_xz = ov.calibrate()
        cells = _cal_cells("yz", cal_yz, ov.yz_image)
        cells.update(_cal_cells("xz", cal_xz, ov.xz_image))
        return cells

    # Every group below is per point, and `calibrate` and `create` above are not -- their
    # rows carry `-` in the two coordinate columns.
    point = (int(row["px"]), int(row["py"]))

    if group == "xz":
        imp, stack, ov, made = _prepared(name, rotate_yz, flip_xz)
        ov.update_xz_view(point, stack)
        return _plane_cells("fp1", ov.fp1)
    if group == "zy":
        imp, stack, ov, made = _prepared(name, rotate_yz, flip_xz)
        ov.update_zy_view(point, stack)
        return _plane_cells("fp2", ov.fp2)
    if group == "yz":
        imp, stack, ov, made = _prepared(name, rotate_yz, flip_xz)
        ov.update_yz_view(point, stack)
        return _plane_cells("fp2", ov.fp2)

    if group == "views":
        imp, stack, ov, made = _prepared(name, rotate_yz, flip_xz)
        views = ov.update_views(point, stack)
        cells = {"xz.title": views.xz_title, "yz.title": views.yz_title}
        cells.update(_plane_cells("xz", views.xz))
        cells.update(_plane_cells("yz", views.yz))
        cells.update(_cal_cells("yz", views.cal_yz, ov.yz_image))
        cells.update(_cal_cells("xz", views.cal_xz, ov.xz_image))
        return cells

    if group == "crosses":
        imp, stack, ov, made = _prepared(name, rotate_yz, flip_xz)
        views = ov.update_views(point, stack)
        _install_as_the_oracle_does(ov, views)
        slice_no = int(row["slice"])
        ov.cross_loc = [point[0], point[1]]                      # oracle `:799`
        # `exec:751-752` — `arat = az/ax` and `brat = az/ay`, computed where `updateCrosses`
        # is called rather than inside it, which is why they are arguments on both sides.
        arat = ov.az / ov.ax
        brat = ov.az / ov.ay
        # `exec:759-764`'s own order, which is the oracle's at `:807-810`: the XY path is
        # built, the overlay is created if absent, and `setOverlay` puts a named `ShapeRoi`
        # on it. Then `updateCrosses` does the same for the two derived images.
        xy_path = ov.draw_cross(imp.width, imp.height, point)    # :759-760
        imp.set_overlay([])                                      # :762-763
        ov.set_overlay(imp, xy_path)                             # :764
        xz_point, yz_point = ov.update_crosses(point[0], point[1], arat, brat,
                                               n_slices=stack.size(), slice_no=slice_no)
        cells = {
            "xy.path": _path_cell(xy_path),
            "xz.cross": _path_cell(
                ov.draw_cross(views.xz.width, views.xz.height, xz_point)),
            "yz.cross": _path_cell(
                ov.draw_cross(views.yz.width, views.yz.height, yz_point)),
            "arat": repr(arat), "brat": repr(brat), "zlice": str(slice_no - 1),
        }
        cells.update(_overlay_cells("xy", imp))
        cells.update(_overlay_cells("xz", ov.xz_image))
        cells.update(_overlay_cells("yz", ov.yz_image))
        return cells
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _install_as_the_oracle_does(ov, views) -> None:
    """`install_views`, driven into the same statement the oracle stops on.

    `updateViews:258`/`:283` is what gives the two carriers their size, and
    `update_crosses` needs both — `drawCross(xz_image, …)` reads `getWidth()`/`getHeight()`
    off them. On ij1's side that happened inside `M_VIEWS.invoke`, which then **raised** at
    `:293`: the oracle sets `IJ.macroRunning` true under `jjs` with no `ij` instance, so
    `:291`'s `show()` takes `ImagePlus.show:496-502`'s early return, `win` stays null and
    `getCanvas()` at `:292` answers null. `orthogonal_views_reference.js:781` swallows that
    with `catch (ignore7)`.

    This is the same arm reached the same way. `macro.batch_mode` is PyFiji's spelling of
    the one disjunct of `:496` this port can reach (`ImagePlus.show`'s own docstring says
    why the other cannot be), so `show()` returns with `win` unset, `get_canvas()` answers
    the null `flattening_canvas`, and `install_views:293` raises an `AttributeError` where
    ij1 raises a `NullPointerException`. Caught by class rather than by `Exception`, so a
    `NotTranscribed` or a wiring error still ends the run.
    """
    on_path()
    from pyfiji.ij1 import macro
    from pyfiji.ij1.window_manager import WindowManager

    was_batch = macro.batch_mode
    macro.batch_mode = True
    try:
        ov.install_views(views)
    except AttributeError:
        pass                                   # the oracle's `catch (ignore7)`
    finally:
        macro.batch_mode = was_batch
        WindowManager.set_temp_current_image(None)        # oracle `:782`


# --------------------------------------------------------------------- the comparison
def _same(field: str, ours: str, theirs: str) -> bool:
    """Two cells, compared as numbers where both parse as one and as text otherwise.

    **Numerically, and on purpose**: Java 8's `Double.toString` and Python's `repr` are two
    different shortest-decimal algorithms, so `1.0E-5` and `1e-05` are one number spelled two
    ways and a string comparison would report a disagreement about a formatter.
    `docs/agents/measuring.md`'s note about Nashorn printing a Java double as a JavaScript
    number is the same hazard one rung down.

    The path cells go through this too, term by term, because every coordinate in them is a
    `float` printed by `Float.toString` on one side and by `repr` on the other.
    """
    if ours == theirs:
        return True
    if field.endswith((".path", ".cross")):
        a, b = ours.split(), theirs.split()
        if len(a) != len(b):
            return False
        return all(x[0] == y[0]
                   and all(_num(u) == _num(v)
                           for u, v in zip(x[1:].split(","), y[1:].split(","), strict=False))
                   for x, y in zip(a, b, strict=False))
    na, nb = _num(ours), _num(theirs)
    return na is not None and nb is not None and na == nb


def _num(text: str):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def compare(verbose: bool = False) -> int:
    rows = read_reference()
    env = read_env()
    keyed = {}
    for row in rows:
        key = (row["group"], row["specimen"], row["arm"], row["point"], row["slice"])
        keyed.setdefault(key, []).append(row)

    agree = differ = gated = 0
    per_group = {}
    failures = []
    for key, group_rows in keyed.items():
        cells = pyfiji_cells(group_rows[0])
        for row in group_rows:
            field, theirs = row["field"], row["value"]
            bucket = per_group.setdefault(row["group"], [0, 0, 0])
            gate = GATES.get(field)
            if gate is not None:
                gated += 1
                bucket[2] += 1
                continue
            ours = cells.get(field, MISSING)
            if _same(field, ours, theirs):
                agree += 1
                bucket[0] += 1
            else:
                differ += 1
                bucket[1] += 1
                failures.append((key, field, ours, theirs))

    print(f"{REFERENCE.name}: {len(rows)} cells over {len(keyed)} cases, "
          f"{env.get('specimens')} specimens x {env.get('arms')} arms")
    print(f"{'group':<12}{'agree':>8}{'differ':>8}{'gated':>8}")
    for name in sorted(per_group):
        a, d, g = per_group[name]
        print(f"{name:<12}{a:>8}{d:>8}{g:>8}")
    print(f"{'total':<12}{agree:>8}{differ:>8}{gated:>8}")
    for reason in sorted(set(GATES.values())):
        fields = sorted(f for f, r in GATES.items() if r == reason)
        print(f"  gated: {', '.join(fields)} -- {reason}")
    if failures:
        for key, field, ours, theirs in failures[:40 if not verbose else len(failures)]:
            print(f"  DIFFER {key} {field}: pyfiji={ours!r} ij1={theirs!r}")
        if not verbose and len(failures) > 40:
            print(f"  ... and {len(failures) - 40} more (-v)")
        return 1
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--measure", action="store_true",
                       help="run tools/orthogonal_views_reference.js under jjs")
    parser.add_argument("--compare", action="store_true",
                       help="diff PyFiji against the committed reference, cell for cell")
    parser.add_argument("-v", "--verbose", action="store_true",
                       help="print every disagreement rather than the first forty")
    args = parser.parse_args(argv)
    if args.measure:
        status = measure()
        if status or not args.compare:
            return status
    if args.compare:
        return compare(args.verbose)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
