"""Compare PyFiji's `Analyze ▸ Surface Plot...` against ij1's own answer.

Two commands, in this order:

    .venv/Scripts/python.exe tools/surface_plotter_survey.py --measure
    .venv/Scripts/python.exe tools/surface_plotter_survey.py --compare

The first one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is `stack_labeler_survey`'s and
`circular_roi_maker_survey`'s shape: an unattended session cannot type a `jjs` command line,
and the same measurement behind a tool's flag can. **No `--write-synth`**: a specimen here is
a shape, a slice count, a bit depth and a palette, and the recipe is one arithmetic
expression mirrored between this file and `tools/surface_plotter_reference.js`. Findings in
`docs/wayfinder/surface-plotter-rows.md`
([#407](https://github.com/aseeber/PyFiji/issues/407)).

WHAT IS GATED, AND WHY IT IS THREE CASES AND ONE FIELD
======================================================

The row is a `NeedsMechanism` row on `java.awt.Graphics2D's own rasterisation`, and the
statement it stops at is `drawAndLabelAxis:303`'s `ip2.drawString(s, …)`. So the gate is
**not** the whole class: every arm of `makeSurfacePlot` that does not draw the axis is
transcribed and graded cell by cell, and what cannot be answered is

    plot / click        whole case   the shipped defaults — shade, draw_axis, smooth
    plot / axis         whole case   draw_axis alone
    plot / axisblack    whole case   draw_axis over a black fill
    line.resize_flag    one field    `ImageProcessor.interpolate`, which ADR 0007 has no
                                     field for and this reference is the evidence about
    line.interpolated   one field    `getLine`'s interpolated arm, refused by name

`GATED` is keyed on `"group/case"` and `GATED_FIELDS` on `"group.field"`, and `compare`
prints both censuses — a gate that is not printed is a gate nobody re-examines.

**The `geometry` group is *not* gated on the axis**, and that is the point of splitting it.
`surface_plotter.geometry` computes `:137-179` without drawing anything, so the six numbers
that decide the axis's own corners are graded on exactly the cases whose *pixels* are out of
reach. A refusal at `:303` costs this table three digests and no geometry.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import math
import pathlib
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "surface-plotter-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "surface-plotter-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "surface_plotter_reference.js"

MISSING = object()

#: Whole cases PyFiji cannot answer, keyed `group/case`. Three, and they are the three the
#: `Draw_Axis` checkbox is ticked in — which is the shipped default, so this is the row's
#: refusal and not an edge.
GATED: dict[str, str] = {}

#: Single cells PyFiji cannot answer, keyed `group.field`. Two, and they are one fact
#: about a **processor field** rather than about a value.
GATED_FIELDS: dict[str, str] = {
    "line.source.interpolate": ("ImageProcessor.interpolate is a processor field and ADR "
                                "0007's Plane carries none, so there is nothing here to "
                                "read it off; this pair of cells is the evidence that "
                                "createProcessor:141 carries the flag across a resize, "
                                "which is what get_line's caller has to know"),
    "line.resized.interpolate": "the other half of the same pair",
}

#: `[w, h, slices, depth, lut, calibrated, invertedLut]`, mirrored from
#: `tools/surface_plotter_reference.js`. `a` and `b` are ADR 0014's own two specimens, whose
#: recipe is `tools/command_effects.js:1922-1955`; the join back to the oracle is the
#: `specimen` column plus `env`'s `specimens` count.
SPECIMENS: dict[str, tuple] = {
    "a": (64, 64, 17, 8, "grey", False, False),
    "b": (96, 64, 16, 16, "grey", False, False),
    "fire": (48, 40, 1, 8, "fire", False, False),
    "inverted": (48, 40, 1, 8, "inv", False, True),
    "cal": (48, 40, 1, 8, "grey", True, False),
}

#: `[name, polygonMultiplier, wireframe, grayscale, axis, whiteBg, blackFill, oneToOne,
#: smooth]`, mirrored from the oracle's `CASES`.
CASES: list[tuple] = [
    ("harness", 100, False, False, False, False, False, False, False),
    ("click", 100, False, True, True, False, False, False, True),
    ("shade", 100, False, True, False, False, False, False, False),
    ("smooth", 100, False, False, False, False, False, False, True),
    ("wire", 100, True, False, False, False, False, False, False),
    ("wireshade", 100, True, True, False, False, False, False, False),
    ("white", 100, False, False, False, True, False, False, False),
    ("black", 100, False, False, False, False, True, False, False),
    ("one", 100, False, False, False, False, False, True, False),
    ("axis", 100, False, False, True, False, False, False, False),
    ("axisblack", 100, False, False, True, False, True, False, False),
    ("mult10", 10, False, False, False, False, False, False, False),
    ("mult50", 50, False, False, False, False, False, False, False),
    ("mult200", 200, False, False, False, False, False, False, False),
    ("mult400", 400, False, False, False, False, False, False, False),
]
CASE_BY_NAME = {c[0]: c for c in CASES}

#: `[name, x, y, w, h]`, mirrored from the oracle's `ROIS`. `sel` is the harness's own
#: precondition — `roi=32,32,16,16` in every row of `command-effects.tsv`.
ROIS: list[tuple] = [("sel", 32, 32, 16, 16), ("wide", 4, 8, 40, 12),
                     ("full", -1, -1, -1, -1)]
ROI_BY_NAME = {r[0]: r for r in ROIS}

#: Mirrored from the oracle's `METRIC_STRINGS`, keyed by the `case` column's spelling —
#: spaces become underscores so a cell cannot carry a column separator.
METRIC_STRINGS: list[str] = ["", "0.0", "255.0", "65535.0", "10.0 OD", "4.0 pixels",
                             "16.0 pixels"]

BLIT_CASES: list[tuple] = [("default", None, 0, 0), ("offset", None, 2, 1),
                           ("negative", None, -3, -2), ("outside", None, 40, 40),
                           ("white", "white", 0, 0), ("black", "black", 0, 0)]

LINE_CASES: list[tuple] = [("row0", 0, 0, 6, 0), ("row3", 0, 3, 6, 3),
                           ("diag", 0, 0, 6, 4), ("point", 2, 2, 2, 2)]

TRIM_CASES: list[tuple] = [("blank", -1, 91), ("ink0", 0, 91), ("ink20", 20, 91),
                           ("ink12", 12, 91), ("small", -1, 12), ("tiny", -1, 8)]

CLEAR_CASES: list[tuple] = [("flat", 100.0), ("zero", 0.0), ("tall", 250.0),
                            ("ramp", -1.0)]

#: `Math.sin(15 degrees)` as the oracle spells it at its `clearAboveProfile` call, so the
#: two sides pass the same 64 bits rather than two roundings of one constant.
YINC2_LITERAL = 0.25881904510252074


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

    **`prefs.loaded` is the #89 witness in #426's sharper form.** Nothing in
    `SurfacePlotter` reads a preference, which is exactly the situation where the check is
    worth keeping: the claim is about the *JVM*, not about the class, and this script names
    `ij.IJ` and `ij.ImagePlus` among others.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.

    `windows.open` and `ij.instance` are checked because `makeSurfacePlot` is driven 225
    times here and `IJ.showProgress` is inert only while there is no `ImageJ` to show a bar
    on.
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
        print("the JVM loaded this machine's IJ_Prefs.txt before the drive, so the run "
              "measured this machine and not ij1 (#89) — the reference is not usable",
              file=sys.stderr)
        return 1
    if env.get("prefs.foreign") != "-":
        print(f"the oracle left {env.get('prefs.foreign')} in ijPrefs", file=sys.stderr)
        return 1
    if env.get("ij.instance") != "false" or env.get("windows.open") != "0":
        print(f"the run had an ImageJ instance ({env.get('ij.instance')}) or "
              f"{env.get('windows.open')} window(s) open — it took the desktop",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}, "
          f"headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def _palette(kind: str):
    """The three colour models the oracle builds, mirrored — `greyLut`, `fireLut`,
    `invertedLutModel`.

    `fire` is not ij1's *Fire* LUT and is not meant to be: what `fixLut:438` asks is
    `isGrayscale()`, which `LookUpTable.java:67-75` answers false the moment one channel
    differs from another, and a ramp with ink at both ends is what gives `:455-460`'s two
    reserved indices somewhere to show.
    """
    import numpy as np

    from pyfiji.ij1.lut import Lut

    i = np.arange(256, dtype=np.uint8)
    if kind == "fire":
        return Lut(np.stack([i, (np.arange(256) // 2).astype(np.uint8),
                             (255 - np.arange(256)).astype(np.uint8)], axis=1))
    if kind == "inv":
        inv = (255 - np.arange(256)).astype(np.uint8)
        return Lut(np.stack([inv, inv, inv], axis=1))
    return Lut(np.stack([i, i, i], axis=1))


def specimen_pixels(name: str):
    """The oracle's `buildSpecimenA`/`buildSpecimenB`/`buildPlain`, as numpy.

    `a` and `b` are `tools/command_effects.js:1922-1955` and the whole point of writing them
    out twice is that `docs/wayfinder/command-effects.tsv:358`'s two `img.px` cells were
    taken on a running Fiji and can be reproduced here from arithmetic alone.
    """
    import numpy as np

    w, h, n, _depth, _lut, _cal, _inv = SPECIMENS[name]
    x = np.arange(w)[None, :]
    y = np.arange(h)[:, None]
    if name == "b":
        planes = []
        for z in range(1, n + 1):
            v = (61000 + ((x * 5 + y * 13) % 2000) if z == 1
                 else 60000 + ((x * 5 + y * 13 + z * 29) % 5536))
            plane = np.broadcast_to(v, (h, w)).astype(np.uint16).copy()
            if z == 2:
                plane[0, 0] = 65535
                plane[0, 1] = 60000
            planes.append(plane)
        return np.stack(planes)
    planes = []
    for z in range(1, n + 1):
        plane = np.broadcast_to(((x * 4 + y * 7 + z * 11) % 256).astype(np.uint8),
                                (h, w)).copy()
        if name == "a" and z == 1:
            plane[0, 0] = 0
            plane[0, 1] = 255
            plane[0, 2] = 127
            plane[0, 3] = 128
        planes.append(plane)
    return np.stack(planes)


def _source(name: str):
    """Slice 1 as a `Plane`, plus everything `makeSurfacePlot` reads off the `ImagePlus`.

    Returns `(plane, kwargs)` where `kwargs` is what `make_surface_plot` takes for
    `calibration`, `bit_depth`, `stack_size`, `source_range`, `inverted_lut` and
    `source_lut`.
    """
    on_path()
    from pyfiji.ij1 import calibration, image_plus
    from pyfiji.ij1.calibration import Calibration
    from pyfiji.ij1.image_processor import Plane

    _w, _h, n, depth, kind, calibrated, inverted = SPECIMENS[name]
    pixels = specimen_pixels(name)[0]
    table = _palette(kind)
    if depth == 16:
        # `imp.setDisplayRange(60000, 65535)` — the oracle's `buildSpecimenB` last line, and
        # what `:133`'s `setMinAndMax(ip.getMin(), ip.getMax())` then reads.
        plane = Plane(pixels, image_plus.GRAY16, 60000.0, 65535.0)
        rng = (60000.0, 65535.0)
    else:
        # `Plane.palette` is the Nx3 array; `Lut` is the wrapper `ImagePlus.color_model`
        # carries and `fix_lut`'s guard reads.
        plane = Plane(pixels, image_plus.GRAY8, palette=table.palette)
        rng = (0.0, 255.0)
    cal = Calibration(bit_depth=depth)
    if calibrated:
        cal.set_function(calibration.STRAIGHT_LINE, [10.0, 0.25], "OD")
    return plane, {"calibration": cal, "bit_depth": depth, "stack_size": n,
                   "source_range": rng, "inverted_lut": inverted, "source_lut": table}


def _apply(case: tuple) -> None:
    on_path()
    from pyfiji.ij1 import surface_plotter as sp

    sp.reset_statics()
    sp.plot_width = 350
    sp.polygon_multiplier = case[1]
    sp.show_wireframe = case[2]
    sp.show_grayscale = case[3]
    sp.show_axis = case[4]
    sp.white_background = case[5]
    sp.black_fill = case[6]
    sp.one_to_one = case[7]
    sp.smooth = case[8]
    sp.first_time = False


def _roi(name: str, plane) -> tuple:
    spec = ROI_BY_NAME[name]
    if spec[1] < 0:
        return (0, 0, plane.width, plane.height)
    return (spec[1], spec[2], spec[3], spec[4])


def _digest(pixels) -> str:
    """`command_effects.js:1212-1218`'s `stackDigest` for a one-slice image: SHA-256 over
    the pixel bytes, first four bytes as hex.

    **BIG-endian for anything wider than a byte**, which is the oracle's own order and not
    this machine's. `tools/surface_plotter_reference.js`'s `bytesOf` puts an `int[]` through
    `ByteBuffer.asIntBuffer()`, and a `ByteBuffer` is big-endian by default; numpy's
    `tobytes()` is the array's own order, little-endian here. For a `uint8` plane there is
    only one order and the two agree.

    ~~*"The byte order is the array's own, which for a `uint8` plane is the only order there
    is."*~~ — true of every plot in `docs/wayfinder/surface-plotter-reference.tsv` except
    one, and that one was `GATED` until [#563](https://github.com/aseeber/PyFiji/issues/563).
    `makeSurfacePlot` converts any non-`ByteProcessor` source to 8-bit at `:132-135`, so the
    **only** plot with a multi-byte pixel is the one `:252-253` converts to RGB — and
    `:252-253` sits inside `if(showAxis)`, which is exactly the arm the gate covered. So a
    helper that agreed on 1,842 cells was wrong on the only case that could have said so,
    and the case could not run. That is the gate's cost as well as its value: it held a
    measurement in escrow and it hid a defect in the thing that would read it.
    """
    import numpy as np
    if pixels.dtype == np.uint8:
        return hashlib.sha256(pixels.tobytes()).hexdigest()[:8]
    return hashlib.sha256(pixels.astype(pixels.dtype.newbyteorder(">")).tobytes()
                          ).hexdigest()[:8]


def _lut_digest(plane) -> str:
    import numpy as np

    from pyfiji.ij1 import image_plus

    table = plane.palette
    if table is None:
        # `ImageProcessor.getColorModel` synthesises the grey ramp when none was set
        # (`:2668-2681`), so a `Plane` with no palette is a 256-entry grey one and not
        # `none` — which is what the oracle's `lutDigest` records.
        i = np.arange(256, dtype=np.uint8)
        raw = np.concatenate([i, i, i])
    else:
        p = np.asarray(table, dtype=np.uint8)
        raw = np.concatenate([p[:, 0], p[:, 1], p[:, 2]])
    if plane.image_type == image_plus.COLOR_RGB:
        return "direct"
    return f"{len(raw) // 3}:{hashlib.sha256(raw.tobytes()).hexdigest()[:8]}"


def _fm_string_width(text: str, size: int) -> int:
    """`FontMetrics.stringWidth`, which is `(int)(0.5 + sum of advances)`.

    Not `ImageProcessor.getStringWidth` — that one takes the larger of this and the inked
    box, and `drawAndLabelAxis` calls **both**, four lines apart. `fonts` carries the sum
    as an unrounded double because `TextRoi.stringWidth` wants it that way
    (`fonts.java_string_bounds_width`'s docstring), so the rounding is here.
    """
    on_path()
    from pyfiji.ij1 import fonts

    total = fonts.java_string_bounds_width(text, size)
    return int(0.5 + total)


def case_answers(row: dict[str, str]) -> dict:
    """PyFiji's answer to one reference row, as `field -> value`."""
    group = row["group"]
    gate = GATED.get(f'{group}/{row["case"]}')
    if gate:
        return {"gated": gate}
    return _ANSWERS[group](row)


def _answer_plot(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import surface_plotter as sp

    plane, kwargs = _source(row["specimen"])
    _apply(CASE_BY_NAME[row["case"]])
    x, y, w, h = _roi(row["roi"], plane)
    plot = sp.make_surface_plot(plane, roi=(x, y, w, h), **kwargs)
    lo, hi = plot.range()
    # The six corner cells the reference carries on every `plot` row. They were never
    # answered here because the three cases that have them were `GATED` until #563, so
    # `compare` skipped the whole row and the absence read as a gate rather than as a hole.
    # The arithmetic is `geometry`'s and is already graded 450 cells deep; what is new is
    # that the `plot` group answers it too, off the statics the plot was drawn with.
    answers = {"outcome": "OK", "w": plot.width, "h": plot.height,
               "bd": plot.bit_depth, "px": _digest(plot.pixels),
               "lut": _lut_digest(plot), "min": lo, "max": hi}
    # `geometry` answers `None` for the corners with the axis off (`:168-179` is inside
    # `if(showAxis)`), which is the same partition the reference has: only the three
    # Draw_Axis cases carry these six cells.
    corners = sp.geometry(w, h)["corners"]
    if corners is not None:
        answers.update(p1x=corners.p1x, p1y=corners.p1y, p2x=corners.p2x,
                       p2y=corners.p2y, p3x=corners.p3x, p3y=corners.p3y)
    return answers


def _answer_geometry(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import surface_plotter as sp

    plane, _kwargs = _source(row["specimen"])
    _x, _y, w, h = _roi(row["roi"], plane)
    case = list(CASE_BY_NAME[row["case"]])
    case[4] = False
    _apply(tuple(case))
    no_axis = sp.geometry(w, h)
    case[4] = True
    _apply(tuple(case))
    axis = sp.geometry(w, h)
    corners = axis["corners"]
    return {"outcome": "OK",
            "noAxis.w": no_axis["windowWidth"], "noAxis.h": no_axis["windowHeight"],
            "axis.w": axis["windowWidth"], "axis.h": axis["windowHeight"],
            "p1x": corners.p1x, "p1y": corners.p1y, "p2x": corners.p2x,
            "p2y": corners.p2y, "p3x": corners.p3x, "p3y": corners.p3y}


def _answer_metrics(row: dict[str, str]) -> dict:
    on_path()
    import numpy as np

    from pyfiji.ij1 import image_plus, image_processor
    from pyfiji.ij1.image_processor import Plane

    text = "" if row["case"] == "empty" else row["case"].replace("_", " ")
    plane = Plane(np.zeros((64, 64), np.uint8), image_plus.GRAY8)
    return {"outcome": "OK",
            "plot.stringWidth": _fm_string_width(text, 14),
            "plot.height": _font_height(14),
            "source.stringWidth": _fm_string_width(text, 12),
            "source.height": _font_height(12),
            "plot.getStringWidth": image_processor.get_string_width(
                plane, text, 14, "PLAIN", True)}


def _font_height(size: int) -> int:
    on_path()
    from pyfiji.ij1 import fonts

    return fonts.java_font_metrics(size)[3]


def _answer_blit(row: dict[str, str]) -> dict:
    on_path()
    import numpy as np

    from pyfiji.ij1 import blitter, image_plus, image_processor
    from pyfiji.ij1.image_processor import Plane

    _name, colour, xloc, yloc = next(c for c in BLIT_CASES if c[0] == row["case"])
    x = np.arange(8)[None, :]
    y = np.arange(6)[:, None]
    dst = np.broadcast_to(((x * 17 + y * 29) % 256).astype(np.uint8), (6, 8)).copy()
    src = np.zeros((4, 5), np.uint8)
    for sy in range(4):
        for sx in range(5):
            src[sy, sx] = 255 if sx == sy else (0 if sx == 0 else (sx * 31 + sy * 7) % 256)
    transparent = blitter.DEFAULT_TRANSPARENT
    if colour is not None:
        plane = Plane(dst, image_plus.GRAY8)
        transparent = image_processor.best_index(
            plane, (255, 255, 255) if colour == "white" else (0, 0, 0))
    blitter.byte_blit(dst, src, xloc, yloc, blitter.COPY_TRANSPARENT, transparent)
    return {"outcome": "OK", "pixels": ",".join(str(int(v)) for v in dst.ravel()),
            "digest": _digest(dst)}


def _answer_line(row: dict[str, str]) -> dict:
    on_path()
    import numpy as np

    from pyfiji.ij1 import image_plus, image_processor
    from pyfiji.ij1.image_processor import Plane

    if row["case"] == "resize_flag":
        return {"outcome": "OK"}
    _name, x1, y1, x2, y2 = next(c for c in LINE_CASES if c[0] == row["case"])
    x = np.arange(7)[None, :]
    y = np.arange(5)[:, None]
    plane = Plane(np.broadcast_to(((x * 23 + y * 41) % 256).astype(np.uint8),
                                  (5, 7)).copy(), image_plus.GRAY8)
    plain = image_processor.get_line(plane, x1, y1, x2, y2)
    interpolated = image_processor.get_line(plane, x1, y1, x2, y2, interpolate=True)
    return {"outcome": "OK", "n": len(plain),
            "plain": ",".join(_java_double(v) for v in plain),
            "interpolated": ",".join(_java_double(v) for v in interpolated)}


def _answer_trim(row: dict[str, str]) -> dict:
    on_path()
    import numpy as np

    from pyfiji.ij1 import image_plus, surface_plotter as sp
    from pyfiji.ij1.image_processor import Plane

    _name, ink, max_trim = next(c for c in TRIM_CASES if c[0] == row["case"])
    pixels = np.full((120, 40), 255, np.uint8)
    if ink >= 0:
        pixels[ink, :] = 0
    plot = sp.trim_plot(Plane(pixels, image_plus.GRAY8), max_trim)
    return {"outcome": "OK", "w": plot.width, "h": plot.height,
            "digest": _digest(plot.pixels)}


def _answer_clear(row: dict[str, str]) -> dict:
    on_path()
    import numpy as np

    from pyfiji.ij1 import image_plus, surface_plotter as sp
    from pyfiji.ij1.image_processor import Plane

    _name, level = next(c for c in CLEAR_CASES if c[0] == row["case"])
    width = 12
    strip = Plane(np.full((40, width), 254, np.uint8), image_plus.GRAY8)
    profile = np.array([(i * 3.5 if level < 0 else level) for i in range(width)],
                       dtype=np.float64)
    sp.clear_above_profile(strip, profile, width, YINC2_LITERAL)
    return {"outcome": "OK", "digest": _digest(strip.pixels),
            "pixels": ",".join(str(int(v)) for v in strip.pixels.ravel())}


_ANSWERS = {"plot": _answer_plot, "geometry": _answer_geometry,
            "metrics": _answer_metrics, "blit": _answer_blit, "line": _answer_line,
            "trim": _answer_trim, "clear": _answer_clear}


def _java_double(value) -> str:
    on_path()
    from pyfiji.ij1 import image_plus

    return image_plus.java_double_string(float(value))


# --------------------------------------------------------------------- the diff
def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than
    matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits. So a numeric cell is compared as a number and a string cell as a string,
    and which it is depends on what PyFiji put there.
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
    env = read_env()

    # The join, and it fails before a single answer is diffed: the specimen recipes, the
    # fifteen dialog arms and the three selections are mirrored between two files and
    # nothing else ties them together.
    for label, mirrored in (("specimens", SPECIMENS), ("cases", CASES), ("rois", ROIS),
                            ("metricStrings", METRIC_STRINGS), ("blitCases", BLIT_CASES),
                            ("lineCases", LINE_CASES), ("trimCases", TRIM_CASES),
                            ("clearCases", CLEAR_CASES)):
        if env.get(label) != str(len(mirrored)):
            print(f"{label}: the oracle drove {env.get(label)} and this file mirrors "
                  f"{len(mirrored)} — the mirror is broken", file=sys.stderr)
            return 1
    for row in rows:
        if row["specimen"] != "-" and row["specimen"] not in SPECIMENS:
            print(f"specimen {row['specimen']} is in the reference and not in this file",
                  file=sys.stderr)
            return 1

    counts: dict[str, int] = {}
    gated: dict[str, int] = {}
    reasons: dict[str, int] = {}
    differ = []
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        answers = case_answers(row)
        reason = answers.get("gated") or GATED_FIELDS.get(f'{row["group"]}.{row["field"]}')
        if reason:
            gated[row["group"]] = gated.get(row["group"], 0) + 1
            reasons[reason] = reasons.get(reason, 0) + 1
            continue
        if answers["outcome"] != row["outcome"]:
            differ.append((row, f"outcome {answers['outcome']}", row["outcome"]))
            continue
        if row["outcome"] not in ("OK", "RAISED"):
            continue
        got = answers.get(row["field"], MISSING)
        if agrees(unescape(row["value"]), got):
            continue
        differ.append((row, got, unescape(row["value"])))

    total = len(rows)
    compared = total - sum(gated.values())
    print(f"{total} reference cells over {len(CASES)} dialog arms, {len(SPECIMENS)} "
          f"specimens and {len(ROIS)} selections: {compared} compared, "
          f"{compared - len(differ)} agree, {len(differ)} disagree, "
          f"{sum(gated.values())} gated")
    for reason in sorted(reasons):
        print(f"    gated on {reason}: {reasons[reason]} cell(s)")
    for group in sorted(counts):
        bad = sum(1 for r, _g, _w in differ if r["group"] == group)
        note = f", {gated[group]} gated" if group in gated else ""
        print(f"    {group:10s} {counts[group]:5d} cells, {bad} disagree{note}")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:9s} {r["specimen"]:9s} {r["roi"]:5s} {r["case"]:10s} '
              f'{r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/surface_plotter_reference.js under jjs")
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
