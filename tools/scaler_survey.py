"""Diff PyFiji's `Image > Scale...` against ij1 1.54p's own answer, cell for cell.

    .venv/Scripts/python.exe tools/scaler_survey.py --write-synth
    .venv/Scripts/python.exe tools/scaler_survey.py --measure
    .venv/Scripts/python.exe tools/scaler_survey.py --compare

`--measure` runs `tools/scaler_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** -- `docs/agents/measuring.md` §3,
and `tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag
rather than a command line in a comment for `rank_filters_survey`'s reason: an unattended
agent cannot type a `jjs` command line, and the same measurement behind a tool's flag can.

`--write-synth` is a **listing**, not an input: nothing downstream reads the `.npy` files.
Both languages build the specimens from the `SPECIMENS` recipe below, and the `in_md5`
column is what says the two agree -- `--compare` re-derives every digest and hard-fails
before it diffs a single answer, so an edit to a fill shows up as a changed input rather
than as three hundred changed outputs.

WHY NO FILE IS OPENED
=====================
`ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89, `docs/agents/measuring.md`),
so a reference that read a TIFF would have loaded this machine's preferences before it
measured anything. Nothing here needs a file: every specimen is a `new ByteProcessor(w, h,
byte[], cm)` and its three siblings. The env table records the preference **key set** before
and after -- #426's sharpening of the size test -- and `--compare` refuses the table when a
foreign key appeared.

WHAT `--compare` COMPARES AND WHAT IT CANNOT
============================================
Nine groups. Six of them (`scale`, `roi`, `bg`, `lut`, `stackscale`, `newstack`) are pixels
and are diffed by MD5 and by a nine-point probe. `statics` and `interp` are single values.
`dialog` and `row` are `key=value` bundles, and they are diffed **key by key with a numeric
comparison**, not as strings: Nashorn prints a Java `double` as a JavaScript number
(`measuring.md` §1), so a `1.0` on ij1's side arrives as `1` and a string diff would fail on
every integral field for a formatting reason while nothing was wrong.

A row PyFiji refuses comes back as `outcome=REFUSED` with the refusal in `note`, and
`--compare` counts those under the note rather than diffing them -- the three `Bicubic`
methods are the whole of that population, and they are the same absence
`image_processor.resize` already names.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import math
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "scaler-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "scaler-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "scaler-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "scaler_reference.js"

#: ij1's four `getBitDepth()` answers and the numpy dtype each specimen is built in. 24 is
#: RGB, which occupies 32 bits -- `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: **The same fill recipe as `tools/scaler_reference.js`'s `SPECIMENS`**, and `in_md5` is
#: what says the two agree. A fill is `(y0, y1, x0, x1, value)`; a value written as
#: `("bits", n)` is a float32 **bit pattern**, which is how `f32` carries a value no decimal
#: literal spells on both sides.
SPECIMENS = {
    "plain8": (8, 16, 24, ((0, 16, 0, 24, 10), (0, 16, 8, 24, 200), (4, 5, 3, 4, 255),
                           (0, 1, 0, 1, 255), (15, 16, 23, 24, 0), (8, 12, 12, 18, 60))),
    "ramp8": (8, 16, 24, ((0, 16, 0, 24, 1), (0, 4, 0, 24, 64), (4, 8, 0, 24, 128),
                          (8, 12, 0, 24, 192), (12, 16, 0, 24, 254))),
    "cell8": (8, 64, 64, ((0, 64, 0, 64, 17), (0, 64, 32, 64, 201), (32, 48, 32, 48, 5),
                          (40, 41, 40, 41, 255), (0, 1, 63, 64, 0), (20, 30, 10, 20, 137))),
    "row8": (8, 1, 6, ((0, 1, 0, 6, 40), (0, 1, 2, 3, 210), (0, 1, 5, 6, 0))),
    "col8": (8, 6, 1, ((0, 6, 0, 1, 30), (2, 3, 0, 1, 200), (5, 6, 0, 1, 0))),
    "imp16": (16, 16, 24, ((0, 16, 0, 24, 65535), (0, 16, 12, 24, 3),
                           (2, 3, 20, 21, 65534), (9, 12, 2, 6, 0))),
    "f32": (32, 24, 16, ((0, 24, 0, 16, -1000.0), (0, 24, 8, 16, 1000000.0),
                         (5, 6, 3, 4, 0.25), (0, 1, 0, 1, -0.5), (12, 16, 4, 10, 0.1),
                         (20, 21, 1, 2, ("bits", 1078530011)))),
    "rgb": (24, 16, 24, ((0, 16, 0, 24, 0xFF0A14C8), (0, 16, 12, 24, 0xFFC81400),
                         (3, 4, 5, 6, 0xFFFFFFFF), (10, 11, 2, 3, 0x00FFFFFF))),
}

#: `tools/scaler_reference.js`'s `ROIS`, as `(x, y, w, h)`. `centre` is
#: `docs/wayfinder/command-effects.tsv:216`'s own `roi=32,32,16,16`, which only `cell8` is
#: big enough to hold.
ROIS = {
    "inner": (3, 2, 10, 8),
    "corner": (14, 9, 8, 5),
    "point": (9, 8, 1, 1),
    "centre": (32, 32, 16, 16),
}

#: The image types `Plane` needs, keyed by the reference's `bits` column.
IMAGE_TYPE = {8: 0, 16: 1, 32: 2, 24: 4}


def _fill_value(v):
    """A fill's value, with the `("bits", n)` escape decoded to the float32 it names."""
    if isinstance(v, tuple):
        return float(np.frombuffer(np.uint32(v[1]).tobytes(), dtype=np.float32)[0])
    return v


def build(name: str) -> np.ndarray:
    """The specimen, built from the same recipe the oracle builds it from."""
    bits, h, w, fills = SPECIMENS[name]
    a = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, value in fills:
        a[y0:y1, x0:x1] = DTYPE[bits](_fill_value(value))
    return a


def digest(a) -> str:
    """MD5 of the pixel bytes, little-endian and in C order -- `pixelBytes` in the oracle."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def probe_points(w: int, h: int) -> tuple[tuple[int, int], ...]:
    """The corners, the edge midpoints and the centre, deduplicated, y outer and x inner."""
    xs = [0, w // 2, w - 1]
    ys = [0, h // 2, h - 1]
    out, seen = [], set()
    for y in ys:
        for x in xs:
            if (x, y) not in seen:
                seen.add((x, y))
                out.append((x, y))
    return tuple(out)


def _cell(value, bits: int) -> str:
    if bits == 8:
        return f"{int(value) & 0xFF:02x}"
    if bits == 16:
        return f"{int(value) & 0xFFFF:04x}"
    if bits == 32:
        return f"{int(np.float32(value).view(np.int32)) & 0xFFFFFFFF:08x}"
    return f"{int(value) & 0xFFFFFFFF:08x}"


def probe(a: np.ndarray, bits: int) -> str:
    h, w = a.shape
    return "|".join(f"{x},{y}={_cell(a[y, x], bits)}" for x, y in probe_points(w, h))


def write_synth() -> int:
    """Write each specimen as a `.npy`, so a reader can look at what the recipe produces."""
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMENS:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        print(f"{name:>8}  {a.shape[1]}x{a.shape[0]}  {SPECIMENS[name][0]}-bit  "
              f"{digest(a)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def read_reference() -> list[dict[str, str]]:
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def measure() -> int:
    """Run the oracle under `jjs`, then say whether it wrote anything.

    `subprocess.call`'s status is necessary and not sufficient: Nashorn exits 0 on a script
    that threw after `System.exit` was armed, so the two committed tables are checked for
    existence and non-emptiness afterwards. A driver that trusted the status alone would go
    on to `--compare` against a stale reference and report that everything agrees.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"missing {p}", file=sys.stderr)
            return 2
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE)]
    print(" ".join(cmd))
    status = subprocess.call(cmd, cwd=str(REPO))
    if status != 0:
        print(f"jjs exited {status}", file=sys.stderr)
        return status
    for p in (REFERENCE, ENV):
        if not p.exists() or p.stat().st_size == 0:
            print(f"{p} was not written", file=sys.stderr)
            return 2
    print(f"{len(read_reference())} rows in {REFERENCE}")
    return 0


# --------------------------------------------------------------------------- PyFiji's side

def on_path() -> None:
    src = str(REPO / "src")
    if src not in sys.path:
        sys.path.insert(0, src)


def _plane(name: str, palette=None):
    """The specimen as a `Plane`, which is what every door on PyFiji's side takes."""
    on_path()
    from pyfiji.ij1.image_processor import Plane

    bits = SPECIMENS[name][0]
    return Plane(build(name), IMAGE_TYPE[bits], palette=palette)


def _inverted_palette():
    """The 256-entry descending ramp `tools/scaler_reference.js`'s `invertedLut()` builds.

    `ImageProcessor.isInvertedLut` finds no ascending step in it (`:299-318`), which is the
    left conjunct of `ByteProcessor.scale:903`.
    """
    ramp = np.arange(255, -1, -1, dtype=np.uint8)
    return np.stack([ramp, ramp, ramp], axis=1)


def _image(name: str, slices: int, roi=None):
    """The specimen as an `ImagePlus` of `slices` identical planes, with the roi set."""
    on_path()
    from pyfiji.ij1 import image_plus, roi as roi_module

    bits = SPECIMENS[name][0]
    a = build(name)
    arr = np.repeat(a[None, None, None, ...], slices, axis=1)
    imp = image_plus.ImagePlus(name, arr, IMAGE_TYPE[bits])
    if roi is not None:
        x, y, w, h = ROIS[roi]
        imp.roi = roi_module.Roi(x, y, w, h)
    return imp


def _num(text: str):
    """A `key=value` value as a number when it reads as one, and as its text otherwise.

    This is the whole of `--compare`'s tolerance for Nashorn printing a Java `double` as a
    JavaScript number: `1.0` and `1` compare equal here and nowhere else. `NaN` is its own
    case because `float("nan") != float("nan")`, and it is reachable -- `Tools.parseDouble`
    answers `NaN` for a field a human left blank.
    """
    try:
        value = float(text)
    except (TypeError, ValueError):
        return text
    return "NaN" if math.isnan(value) else value


def _bundle(text: str) -> dict:
    """A `key=value|key=value` cell as a dict, with every value through `_num`."""
    if text in ("-", "", None):
        return {}
    out = {}
    for part in text.split("|"):
        key, _, value = part.partition("=")
        out[key] = _num(value)
    return out


def _cell_text(value) -> str:
    """One TSV cell, scrubbed the way `tools/scaler_reference.js`'s `cell()` scrubs it."""
    if value is None or value == "":
        return "-"
    return re.sub(r"[\t\r\n]", " ", str(value))


def _fmt(value) -> str:
    """A number the way Nashorn prints a Java `double`: `1.0` is `1` and `0.5` is `0.5`.

    Used only for the columns the oracle writes from a JS number -- `xscale` and `yscale` --
    where the reference carries the JS spelling and the Python side has a float.
    """
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return str(value)


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    **Shared with `tests/test_scaler.py` on purpose** -- `filters_survey.pyfiji_row`'s
    arrangement. Two spellings of *"what PyFiji answers"* is how the survey and the suite
    drift, and a drift here reads as ij1 changing its mind.
    """
    on_path()
    from pyfiji.ij1 import image_processor, macro, scaler as scaler_module
    from pyfiji.ij1.shortfall import NotTranscribed

    group = row["group"]
    out = {"outcome": "OK", "out_md5": "-", "value": "-", "probe": "-", "note": "-"}
    try:
        if group == "statics":
            out["value"] = _statics_cell(scaler_module, row["state"])
        elif group == "interp":
            out["value"], out["note"] = _interp_cell(row["method"])
        elif group in ("scale", "roi", "bg", "lut"):
            out = _drive_scale(image_processor, row, out)
        elif group == "stackscale":
            out = _drive_stack_scale(row, out)
        elif group == "dialog":
            out = _drive_dialog(scaler_module, macro, row, out)
        elif group == "row":
            out = _drive_run(scaler_module, macro, row, out)
        elif group == "newstack":
            out = _drive_new_stack(scaler_module, row, out)
        else:
            raise AssertionError(f"no PyFiji door for group {group!r}")
    except NotTranscribed as exc:
        return {"outcome": "REFUSED", "out_md5": "-", "value": "-", "probe": "-",
                "note": _cell_text(exc)}
    except Exception as exc:                         # noqa: BLE001 -- see the docstring
        # **`THREW` is a cell, not a crash, and on 28 rows it is the measurement.**
        # `ImageProcessor.scale` has no `resizeLinearly` and no guard, so a 1xN or Nx1
        # image with any interpolation but None reads off the end of the pixel array;
        # ij1 answers `ArrayIndexOutOfBoundsException` and numpy answers `IndexError`.
        # `note` is deliberately outside `COMPARED` because those are two vocabularies
        # for one fact; `tests/test_scaler.py` asserts the two **sets** of throwing rows
        # are the same rows, which is the claim that has content.
        return {"outcome": "THREW", "out_md5": "-", "value": "-", "probe": "-",
                "note": _cell_text(f"{type(exc).__name__}: {exc}")}
    return {k: _cell_text(v) for k, v in out.items()}


def _statics_cell(scaler_module, name: str) -> str:
    """One of the nine class statics at its field initialiser, spelled as Java prints it."""
    java = {"xstr": "xstr", "ystr": "ystr", "newWidth": "newWidth",
            "newHeight": "newHeight", "averageWhenDownsizing": "averageWhenDownsizing",
            "newWindow": "newWindow",
            "staticInterpolationMethod": "staticInterpolationMethod",
            "fillWithBackground": "fillWithBackground", "processStack": "processStack"}
    scaler_module._reset_statics()
    value = scaler_module._statics()[java[name]]
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _interp_cell(method_name: str) -> tuple[str, str]:
    """`setInterpolationMethod(m)` -> `getInterpolate()` -> `setInterpolate(flag)`.

    PyFiji has no processor field to set, so the pair is the rule rather than two calls:
    `getInterpolate` is `method != NONE` (`ImageProcessor.java:1004`) and `setInterpolate`
    is `useBicubic ? BICUBIC : BILINEAR` for true and `NONE` for false (`:990-996`), with
    `useBicubic` false because its only writer is the macro function `setOption`
    (`Functions.java:4757`). `stack_processor.StackProcessor.scale` is the caller that
    depends on it.
    """
    on_path()
    from pyfiji.ij1 import image_processor

    names = list(image_processor.INTERPOLATION_METHODS)
    method = names.index(method_name)
    flag = method != image_processor.NONE
    after = image_processor.BILINEAR if flag else image_processor.NONE
    return f"{after}:{names[after]}", "kept" if after == method else "downgraded"


def _method_of(row: dict[str, str]) -> int:
    on_path()
    from pyfiji.ij1 import image_processor

    return list(image_processor.INTERPOLATION_METHODS).index(row["method"])


def _drive_scale(image_processor, row, out):
    """The four pixel groups that go straight at `image_processor.scale`."""
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    palette = _inverted_palette() if row.get("state") == "invertedLut" else None
    plane = _plane(name, palette)
    if row.get("state") == "setMinAndMax":
        plane = plane.like(plane.pixels, dmin=4.0, dmax=9.0)
    rect = None if row["roi"] == "-" else ROIS[row["roi"]]
    background = None if row["bg"] in ("unset", "-") else float(row["bg"])
    scaled = image_processor.scale(plane, float(row["xscale"]), float(row["yscale"]),
                                   rect, _method_of(row), background)
    out["out_md5"] = digest(scaled.pixels)
    out["probe"] = probe(scaled.pixels, bits)
    return out


def _drive_stack_scale(row, out):
    """`StackProcessor.scale`, whose three slices are identical and stay so."""
    on_path()
    from pyfiji.ij1 import image_stack
    from pyfiji.ij1.stack_processor import StackProcessor

    name = row["specimen"]
    bits = SPECIMENS[name][0]
    imp = _image(name, 3, None if row["roi"] == "-" else row["roi"])
    rect = None if row["roi"] == "-" else ROIS[row["roi"]]
    stack = image_stack.stack_of(imp)
    StackProcessor(stack, imp.processor()).scale(
        float(row["xscale"]), float(row["yscale"]), float(row["bg"]), rect,
        _method_of(row))
    planes = [stack.get_processor(i) for i in (1, 2, 3)]
    out["out_md5"] = digest(planes[0].pixels)
    out["value"] = "|".join(digest(p.pixels) for p in planes)
    out["probe"] = probe(planes[0].pixels, bits)
    return out


#: The `dialog` group's `key=value` bundle, in the oracle's own order: `returned`, then the
#: ten instance fields, then the nine statics. Spelled here so `--compare` can say *which*
#: key disagreed rather than that a 20-field string did.
DIALOG_KEYS = ("returned",
               "zstr", "newDepth", "doZScaling", "interpolationMethod",
               "xscale", "yscale", "zscale", "title", "bgValue", "oldDepth",
               "xstr", "ystr", "newWidth", "newHeight", "averageWhenDownsizing",
               "newWindow", "staticInterpolationMethod", "fillWithBackground",
               "processStack")


def _java_bool(value) -> str:
    return "true" if value else "false"


def _drive_dialog(scaler_module, macro, row, out):
    """`Scaler._show_dialog` under the case's options string, with the statics reset first.

    The reference resets nine private statics by reflection between cases; this calls
    `scaler._reset_statics`, which is the same nine and exists for this. Without it the
    Python side would carry state the Java side had thrown away, and the disagreement would
    land on whichever case happened to run after a `width=` one.
    """
    case = _dialog_case(row["state"])
    scaler_module._reset_statics()
    imp = _image(row["specimen"], case["slices"])
    scaler = scaler_module.Scaler()
    scaler.imp = imp
    macro.set_options(case["options"])
    try:
        returned = scaler._show_dialog(imp.processor(), None)
    finally:
        macro.set_options(None)
    statics = scaler_module._statics()
    values = {
        "returned": _java_bool(returned),
        "zstr": scaler.zstr,
        "newDepth": scaler.new_depth,
        "doZScaling": _java_bool(scaler.do_z_scaling),
        "interpolationMethod": scaler.interpolation_method,
        "xscale": scaler.xscale, "yscale": scaler.yscale, "zscale": scaler.zscale,
        "title": scaler.title, "bgValue": scaler.bg_value,
        "oldDepth": scaler.old_depth,
        "xstr": statics["xstr"], "ystr": statics["ystr"],
        "newWidth": statics["newWidth"], "newHeight": statics["newHeight"],
        "averageWhenDownsizing": _java_bool(statics["averageWhenDownsizing"]),
        "newWindow": _java_bool(statics["newWindow"]),
        "staticInterpolationMethod": statics["staticInterpolationMethod"],
        "fillWithBackground": _java_bool(statics["fillWithBackground"]),
        "processStack": _java_bool(statics["processStack"]),
    }
    out["value"] = "|".join(f"{k}={_fmt(values[k])}" for k in DIALOG_KEYS)
    return out


#: The oracle's `DIALOG_CASES`, keyed by the `state` column. Spelled on both sides for the
#: same reason the specimens are: the options string is an **input**, and a survey that read
#: it back out of the reference would be testing the reference against itself.
DIALOG_CASES = {
    "empty": {"options": "wontmatch=1 ", "slices": 1},
    "effect": {"options": "path=x/o.tif ", "slices": 17},
    "interpolate": {"options": "wontmatch=1 interpolate ", "slices": 1},
    "bicubic": {"options": "interpolation=Bicubic ", "slices": 1},
    "bilinear": {"options": "interpolation=Bilinear ", "slices": 1},
    "wh": {"options": "width=10 height=7 ", "slices": 1},
    "whd": {"options": "width=10 height=7 depth=4 ", "slices": 5},
    "xy": {"options": "x=3 y=0.25 ", "slices": 1},
    "xyz": {"options": "x=3 y=0.25 z=2 ", "slices": 5},
    "zeroheight": {"options": "width=10 height=0 ", "slices": 1},
    "dashwidth": {"options": "width=- height=7 ", "slices": 1},
    "boxes": {"options": "average process create ", "slices": 5},
    "title": {"options": "title=Renamed ", "slices": 1},
    "stack": {"options": "wontmatch=1 ", "slices": 5},
    "rgbfill": {"options": "fill ", "slices": 1},
    "f32": {"options": "wontmatch=1 ", "slices": 1},
}

#: The oracle's `ROW_CASES`, likewise.
ROW_CASES = {
    "effect": {"options": "path=x/o.tif ", "slices": 17, "roi": "centre"},
    "single": {"options": "wontmatch=1 ", "slices": 1, "roi": None},
    "roi": {"options": "wontmatch=1 ", "slices": 1, "roi": "inner"},
    "bilinear": {"options": "interpolation=Bilinear ", "slices": 1, "roi": None},
    "up": {"options": "x=2 y=2 ", "slices": 1, "roi": "inner"},
    "rgb": {"options": "wontmatch=1 ", "slices": 1, "roi": None},
    "f32": {"options": "wontmatch=1 ", "slices": 1, "roi": None},
    "stack": {"options": "wontmatch=1 ", "slices": 3, "roi": None},
}

#: The oracle's `NEW_CASES`, likewise.
NEW_CASES = {
    "half": {"specimen": "plain8", "slices": 1, "w": 12, "h": 8, "d": 1, "options": ""},
    "none": {"specimen": "plain8", "slices": 1, "w": 12, "h": 8, "d": 1, "options": "none"},
    "bicubic": {"specimen": "plain8", "slices": 1, "w": 12, "h": 8, "d": 1,
                "options": "bicubic"},
    "up": {"specimen": "plain8", "slices": 1, "w": 48, "h": 32, "d": 1, "options": ""},
    "stack": {"specimen": "plain8", "slices": 4, "w": 12, "h": 8, "d": 1, "options": ""},
    "zscale": {"specimen": "plain8", "slices": 4, "w": 12, "h": 8, "d": 2, "options": ""},
    "short": {"specimen": "imp16", "slices": 1, "w": 12, "h": 8, "d": 1, "options": ""},
    "float": {"specimen": "f32", "slices": 1, "w": 8, "h": 12, "d": 1, "options": ""},
    "rgb": {"specimen": "rgb", "slices": 1, "w": 12, "h": 8, "d": 1, "options": ""},
    "roi": {"specimen": "plain8", "slices": 1, "w": 5, "h": 4, "d": 1, "options": "",
            "roi": "inner"},
}


def _dialog_case(state: str) -> dict:
    return DIALOG_CASES[state]


def _drive_run(scaler_module, macro, row, out):
    """`Scaler.run("")` end to end, against the same specimen through `WindowManager`."""
    on_path()
    from pyfiji.ij1 import image_stack
    from pyfiji.ij1.window_manager import WindowManager

    case = ROW_CASES[row["state"]]
    scaler_module._reset_statics()
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    imp = _image(name, case["slices"], case["roi"])
    # **After the temp image is installed, as the oracle samples it** -- so both ends of
    # the `windows` cell are `getImageCount`'s `count==0 && getCurrentImage()!=null` arm
    # and the cell says whether the row opened a window, which is the `create` fork.
    WindowManager.set_temp_current_image(imp)
    before = _image_count(WindowManager)
    macro.set_options(case["options"])
    try:
        scaler_module.Scaler().run("")
        plane = image_stack.stack_of(imp).get_processor(1)
        out["out_md5"] = digest(plane.pixels)
        out["probe"] = probe(plane.pixels, bits)
        # The second `windows` sample is taken **before** the temp image is cleared, as the
        # oracle takes it; clearing first would make every row read `1>0` and the cell would
        # be measuring this survey's own teardown.
        out["value"] = "|".join([
            f"w={imp.width}", f"h={imp.height}", f"n={imp.stack_size()}",
            f"roi={'none' if imp.roi is None else _roi_text(imp.roi)}",
            f"changes={_java_bool(imp.changes)}",
            f"windows={before}>{_image_count(WindowManager)}",
        ])
    finally:
        macro.set_options(None)
        WindowManager.set_temp_current_image(None)
    return out


def _image_count(window_manager) -> int:
    """`WindowManager.getImageCount()`, `WindowManager.java:133-139`.

        int count = imageList.size();
        count += Interpreter.getBatchModeImageCount();
        if (count==0 && getCurrentImage()!=null) count = 1;

    **The last line is why both ends of the reference's `windows` cell read `1`**: this
    oracle shows nothing, so `imageList` is empty at both samples and the count is the
    temp current image being non-null. Spelled here rather than added to
    `WindowManager` because PyFiji's own callers want the list, and
    `window_manager.get_id_list` is the one that already answers `None` for empty.
    """
    ids = window_manager.get_id_list()
    if ids:
        return len(ids)
    return 1 if window_manager.current_image is not None else 0


def _roi_text(roi) -> str:
    """ij1's `Roi.toString()`, which the reference's `value` cell carries verbatim.

    `Roi.java:2374-2377` is
    `getClass().getName()+"[type="+TYPES[type]+", x="+x+", y="+y+", width="+width+
    ", height="+height+"]"`, and the class name is the whole prefix -- so a rectangle reads
    `ij.gui.Roi[type=rectangle, x=…]`. Spelled here rather than added to `roi.Roi.__repr__`,
    because PyFiji's repr is its own shape and #377 already recorded that divergence for
    `Resizer`'s locked-image message.
    """
    x, y, w, h = roi.bounds_rect()
    return f"ij.gui.Roi[type=rectangle, x={x}, y={y}, width={w}, height={h}]"


def _drive_new_stack(scaler_module, row, out):
    """`Scaler.resize(imp, w, h, d, options)`, the static door into `createNewStack`."""
    on_path()
    from pyfiji.ij1 import image_stack

    case = NEW_CASES[row["state"]]
    scaler_module._reset_statics()
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    imp = _image(name, case["slices"], case.get("roi"))
    imp2 = scaler_module.Scaler.resize(imp, case["w"], case["h"], case["d"],
                                       case["options"])
    plane = image_stack.stack_of(imp2).get_processor(1)
    cal = imp2.calibration
    out["out_md5"] = digest(plane.pixels)
    out["probe"] = probe(plane.pixels, bits)
    out["value"] = "|".join([
        f"w={imp2.width}", f"h={imp2.height}", f"n={imp2.stack_size()}",
        f"title={imp2.title}", f"pw={_fmt(cal.pixel_width)}",
        f"xo={_fmt(cal.x_origin)}",
    ])
    return out


# --------------------------------------------------------------------------- the diff

#: `tools/scaler_reference.js`'s `COLUMNS`, in its order -- the committed header.
#: `tests/test_scaler.py` asserts the file's first line against this, because a reference
#: that has quietly lost a column still reports that every cell agrees.
COLUMNS = ("group", "specimen", "door", "method", "xscale", "yscale", "roi", "bg",
           "state", "w", "h", "bits", "in_md5", "outcome", "out_md5", "value", "probe",
           "note")

#: The cells `--compare` diffs, in the order it reports them. `note` is excluded: the
#: reference carries ij1's own error text and PyFiji's refusals are its own sentences, so a
#: diff there would be a diff of two vocabularies.
COMPARED = RESULT_COLUMNS = ("outcome", "out_md5", "value", "probe")


def compare() -> int:
    """Re-derive every cell and say where the two disagree.

    The input digests go first and hard-fail: if a fill moved, every output cell below is
    wrong for one reason and reporting three hundred of them buries it.
    """
    env = read_env()
    if env.get("prefs.foreign", "-") != "-":
        print(f"the oracle run loaded this machine's preferences: "
              f"{env['prefs.foreign']}", file=sys.stderr)
        return 2
    rows = read_reference()
    for name in SPECIMENS:
        # `-` is a row that carries no specimen digest at all -- the `statics` and `interp`
        # groups, whose subject is a field rather than an image.
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        got = digest(build(name))
        if want - {got}:
            print(f"specimen {name}: reference says {sorted(want)}, this tree builds {got}",
                  file=sys.stderr)
            return 2
    cells = disagreements = refused = 0
    for r in rows:
        mine = pyfiji_row(r)
        if mine["outcome"] == "REFUSED":
            refused += 1
            continue
        for key in COMPARED:
            theirs = r.get(key, "-")
            cells += 1
            if mine[key] != theirs:
                disagreements += 1
                print(f"{r['group']:>11} {r['specimen']:>6} {r.get('state', '-'):>12} "
                      f"{r.get('method', '-'):>8} {key}:")
                _report(key, theirs, mine[key])
    print(f"\n{len(rows)} rows, {cells} cells compared, {refused} refused, "
          f"{disagreements} disagreeing")
    return 1 if disagreements else 0


def _report(key: str, theirs: str, mine: str) -> None:
    """Print one disagreement, key by key for the two bundle columns."""
    if key == "value" and "=" in theirs:
        a, b = _bundle(theirs), _bundle(mine)
        for k in sorted(set(a) | set(b)):
            if a.get(k) != b.get(k):
                print(f"                 {k}: ij1={a.get(k)!r} pyfiji={b.get(k)!r}")
        return
    print(f"                 ij1={theirs}")
    print(f"                 pyfiji={mine}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="write each specimen as a .npy under build/scaler-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/scaler_reference.js under jjs (no Fiji, no locks)")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the committed reference, cell for cell")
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
    raise SystemExit(main())
