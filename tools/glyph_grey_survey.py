"""Measure Java2D's **greyscale** glyph coverage, and grade PyFiji's raster `drawString`.

`--measure` runs `tools/glyph_grey_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath; `--measure-lut` runs `tools/lut_picture_reference.js`
beside it, which draws `Image > Color > Show LUT`'s whole picture; `--compare` needs no JVM
at all, reads the committed assets and drives this port's
`pyfiji.raster_painter.RasterPainter`.

**Two oracles under one survey**, which is `glyph_pixels_survey`'s own shape (`--measure`
for the atlas and `--measure-axis` for `Analyze > Surface Plot...`'s text arm): the second
is a *row's* reference rather than a table's, and it is here because the row is where the
table's first caller ends up. A digest over 61,288 pixels is a strong oracle and a useless
debugger — the PNG that flag writes is what says which column a miss is in.

**Why a second atlas rather than a second arm on `glyph_pixels_survey`.**
`src/pyfiji/ij1/glyph_pixels.txt` is the atlas `ImageProcessor.drawString` rasterises
through, and its `aa=true` arm is `VALUE_TEXT_ANTIALIAS_LCD_HRGB` -- the hint
`ij.util.Java2.setAntialiasedText` sets (`Java2.java:26`) and twenty ij1 files call. The two
rows [#629](https://github.com/aseeber/PyFiji/issues/629) is about never reach that hint:
`LutViewer.java:50` names the greyscale `VALUE_TEXT_ANTIALIAS_ON` literally, and
`ImagePlus.flatten` leaves `KEY_TEXT_ANTIALIASING` deferring under a `KEY_ANTIALIASING` it
sets ON, which resolves to the same greyscale rasteriser. Sub-pixel coverage and greyscale
coverage are two tables, so this is a sibling asset and not an edit of that one --
#629's own instruction, and ADR 0012's rule that a reference is committed beside the one it
does not replace.

**NO `--check`, AND THAT IS DELIBERATE**, for exactly `glyph_pixels_survey`'s reason: a
reference grader of this shape is gated by the **suite** rather than by the sweep.
`tests/test_glyph_grey.py` re-derives every comparison this file makes on every `pytest`
run, where a `--check` would run it twice a day with the same assertions under two owners.
`circular_roi_maker_survey`, `composite_converter_survey` and `avi_writer_survey` are the
established shape. `check_sweep`'s population is derived off the tree and this file adds
nothing to it; `CLAUDE.md`'s running total needs no correction.

[#629](https://github.com/aseeber/PyFiji/issues/629). Findings in
`docs/wayfinder/drawstring-rows.md`.
"""
from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: Spelled the way every `.js` reference in this tree spells them --
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = ROOT / "tools" / "glyph_grey_reference.js"

#: The second oracle, and it is a **row's** rather than a table's — `glyph_pixels_survey`'s
#: own `--measure-axis` is the precedent, where one survey runs the glyph reference and
#: `surface_plot_axis_reference.js` beside it. `Show LUT`'s picture is where this table's
#: first caller ends up, and a digest alone says *not this* and nothing else.
LUT_ORACLE = ROOT / "tools" / "lut_picture_reference.js"

ATLAS = ROOT / "src" / "pyfiji" / "ij1" / "glyph_pixels_grey.txt"
GRADE = ROOT / "docs" / "wayfinder" / "drawstring-grey-reference.tsv"
ENV = ROOT / "docs" / "wayfinder" / "glyph-grey-env.tsv"
LUT_PNG = ROOT / "docs" / "wayfinder" / "lut-viewer-picture.png"
LUT_TSV = ROOT / "docs" / "wayfinder" / "lut-viewer-picture.tsv"


def on_path() -> None:
    for p in (ROOT / "src",):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))


def _run_oracle(oracle: pathlib.Path, what: str) -> int:
    """Run one reference under `jjs`, and refuse before it if the JVM is not where it was."""
    for p in (IJ_JAR, oracle, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"missing: {p}", file=sys.stderr)
            return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(oracle)]
    print(" ".join(cmd))
    proc = subprocess.run(cmd, cwd=ROOT, text=True)
    if proc.returncode != 0:
        print(f"{what}: jjs exited {proc.returncode}", file=sys.stderr)
    return proc.returncode


def measure() -> int:
    return _run_oracle(ORACLE, "greyscale glyph atlas")


def measure_lut() -> int:
    return _run_oracle(LUT_ORACLE, "Show LUT picture")


def read_env() -> dict[str, str]:
    out = {}
    with ENV.open(encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("key\t"):
                continue
            k, v = line.rstrip("\n").split("\t", 1)
            out[k] = v
    return out


def raster_digest(buffer) -> str:
    """The reference's own digest: each pixel as four big-endian bytes of packed ARGB.

    `sha256OfInts` writes `v | 0`, so Nashorn hands Java an **int** and the top byte of an
    opaque pixel is `0xff` rather than a sign. The alpha is therefore inside the answer, and
    a `RasterPainter` buffer that forgot `OPAQUE` would be caught here rather than in a
    picture nobody looks at.
    """
    import hashlib

    import numpy as np
    md = hashlib.sha256()
    md.update(np.ascontiguousarray(buffer, dtype=">u4").tobytes())
    return md.hexdigest()[:8]


def compare() -> int:
    """Drive this port's `RasterPainter` over every row of the committed grading set."""
    on_path()
    import csv

    from pyfiji.raster_painter import RasterPainter

    with GRADE.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))

    bad = 0
    for row in rows:
        w, h = int(row["w"]), int(row["h"])
        painter = RasterPainter(w, h)
        painter.set_antialias(row["shape_aa"] == "true")
        if row["text_aa"] != "default":
            painter.set_text_antialias(row["text_aa"] == "true")
        painter.set_color(tuple(int(v) for v in row["bg"].split(",")))
        painter.fill_rect(0, 0, w, h)
        painter.set_font(int(row["size"]), row["style"] == "BOLD")
        painter.set_color(tuple(int(v) for v in row["fg"].split(",")))
        try:
            painter.draw_string(row["string"], int(row["x"]), int(row["y"]))
        except Exception as exc:                                   # noqa: BLE001
            print(f"FAIL {row['string']!r} {row['style']} {row['size']}: {exc}")
            bad += 1
            continue
        got = raster_digest(painter.buffer)
        if got != row["px"]:
            print(f"FAIL {row['string']!r} {row['style']} {row['size']} "
                  f"aa={row['shape_aa']}/{row['text_aa']}: {got} != {row['px']}")
            bad += 1
    print(f"{len(rows) - bad}/{len(rows)} rows reproduce")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run the jjs glyph reference and rewrite the committed assets")
    ap.add_argument("--measure-lut", action="store_true",
                    help="run the jjs Show LUT picture reference")
    ap.add_argument("--compare", action="store_true",
                    help="drive this port against the committed grading set")
    args = ap.parse_args(argv)
    if args.measure:
        return measure()
    if args.measure_lut:
        return measure_lut()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
