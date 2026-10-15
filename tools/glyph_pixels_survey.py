"""Grade PyFiji's `ImageProcessor.drawString` against ij1's own, cell by cell.

`--measure` runs `tools/glyph_pixels_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath, which writes the glyph atlas, the blend table and the
grading set. `--measure-axis` runs `tools/surface_plot_axis_reference.js`, which measures
the arm of `Analyze > Surface Plot...` that draws text. `--compare` needs neither: it reads
the committed assets and drives this port.

`stack_combiner_survey` gave the pair, and its reason holds here: an unattended session
cannot type a `jjs` command line, and the same measurement behind a tool's flag can.

**NO `--check`, AND THAT IS DELIBERATE.** A reference grader of this shape is gated by the
**suite** rather than by the sweep: `tests/test_drawstring.py` re-derives every comparison
this file makes, on every `pytest` run, where a `--check` would run it twice a day and the
same assertions would have two owners.

It is the established arrangement rather than a new one. `circular_roi_maker_survey`,
`composite_converter_survey` and `avi_writer_survey` expose `--measure`/`--compare` and no
`--check` at all; `background_subtracter_survey:7` and `command_lister_survey:25` write the
flag's name **only to say they do not have one**, naming `rotator_survey` and
`gaussian_blur_3d_survey` as the precedent -- so a `grep` for the literal finds it in two of
the five and in neither as a flag, which is worth knowing before anyone counts.

Written down because an absent flag is indistinguishable from an oversight, and because the
population is a *derived* number: `check_sweep` reads it off the tree, and it stayed at 60
across this landing. `CLAUDE.md`'s running total needed no correction.

[#563](https://github.com/aseeber/PyFiji/issues/563). Findings in
`docs/wayfinder/drawstring-rows.md`.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: Spelled the way every `.js` reference in this tree spells them --
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
GLYPH_ORACLE = ROOT / "tools" / "glyph_pixels_reference.js"
AXIS_ORACLE = ROOT / "tools" / "surface_plot_axis_reference.js"

ATLAS = ROOT / "src" / "pyfiji" / "ij1" / "glyph_pixels.txt"
BLEND = ROOT / "src" / "pyfiji" / "ij1" / "text_blend.txt"
GRADE = ROOT / "docs" / "wayfinder" / "drawstring-reference.tsv"
AXIS = ROOT / "docs" / "wayfinder" / "surface-plot-axis.tsv"
ENV = ROOT / "docs" / "wayfinder" / "glyph-pixels-env.tsv"

#: The staging both reference groups share, and it is a **two-tone** background on purpose.
#: A white one would have graded the antialiased arm on the only background that cannot see
#: the faintest coverage level -- see `fonts.text_blend_key_background`. The seam at row 24
#: is what caught it.
STAGE_W, STAGE_H, PEN_X, PEN_Y = 180, 60, 60, 40
STAGE_SEAM, STAGE_TOP, STAGE_BOTTOM = 24, 200, 255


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
    return _run_oracle(GLYPH_ORACLE, "glyph atlas")


def measure_axis() -> int:
    return _run_oracle(AXIS_ORACLE, "surface plot axis")


def read_env() -> dict[str, str]:
    out = {}
    with ENV.open(encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("key\t"):
                continue
            k, v = line.rstrip("\n").split("\t", 1)
            out[k] = v
    return out


def _rows(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        lines = [l for l in fh if not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def _digest(pixels) -> str:
    """The reference's own digest: each pixel as a 4-byte big-endian **signed** int.

    Signed because `ImageProcessor.getPixels()` hands Nashorn a Java `byte[]` or `int[]`
    and the reference writes `px[i] | 0` -- so a white byte is -1 there and must be -1 here.
    Getting this wrong makes every row disagree for a reason that is about neither side.
    """
    import numpy as np
    md = hashlib.sha256()
    if pixels.dtype == np.uint8:
        vals = pixels.astype(np.int8).ravel()
    else:
        vals = pixels.astype(np.uint32).view(np.int32).ravel()
    for v in vals.tolist():
        md.update(int(v).to_bytes(4, "big", signed=True))
    return md.hexdigest()[:8]


def stage(kind: str):
    """The processor each grading row is drawn onto, built here and in the reference."""
    import numpy as np
    from pyfiji.ij1 import image_processor as ip_mod
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8
    if kind == "byte":
        px = np.full((STAGE_H, STAGE_W), STAGE_BOTTOM, dtype=np.uint8)
        px[:STAGE_SEAM, :] = STAGE_TOP
        return ip_mod.Plane(px, GRAY8, 0.0, 255.0, None)
    px = np.full((STAGE_H, STAGE_W), 0xFF000000 | (STAGE_BOTTOM * 0x010101),
                 dtype=np.uint32)
    px[:STAGE_SEAM, :] = 0xFF000000 | (STAGE_TOP * 0x010101)
    return ip_mod.Plane(px, COLOR_RGB, None, None, None)


def specimen(w: int, h: int):
    """`surface_plot_axis_reference.js`'s own recipe, mirrored.

    #87's rule: the input is built on both sides rather than opened, because a TIFF
    arrives carrying a display range and this row's z-axis labels *are* a display range.
    The mirror is the join, so it is asserted rather than assumed -- `compare` fails on
    the dimensions before it looks at a pixel.
    """
    import numpy as np
    from pyfiji.ij1 import image_processor as ip_mod
    from pyfiji.ij1.image_plus import GRAY8
    y, x = np.mgrid[0:h, 0:w]
    v = ((x * 3 + y * 2) % 256).astype(np.int64)
    dx, dy = x - w / 3, y - h / 2
    v = np.where(dx * dx + dy * dy < 80, 250, v)
    dx, dy = x - 2 * w / 3, y - h / 3
    v = np.where(dx * dx + dy * dy < 40, 10, v)
    return ip_mod.Plane(v.astype(np.uint8), GRAY8, 0.0, 255.0, None)


def drawstring_disagreements() -> list[str]:
    """Every row of `drawstring-reference.tsv` this port does not reproduce."""
    on_path()
    from pyfiji.ij1 import image_processor as ip_mod
    just = {"left": ip_mod.LEFT_JUSTIFY, "center": ip_mod.CENTER_JUSTIFY,
            "right": ip_mod.RIGHT_JUSTIFY}
    bad = []
    for row in _rows(GRADE):
        if row["aa_got"] == "THREW":
            bad.append(f"{row['string']!r}: the reference itself threw")
            continue
        plane = stage(row["processor"])
        where = (f"{row['processor']} {row['style']} {row['size']}px "
                 f"aa={row['aa_got']} {row['justify']} {row['string']!r}")
        try:
            out, _cy = ip_mod.draw_string(
                plane, row["string"], int(row["x"]), int(row["y"]), int(row["size"]),
                row["style"], row["aa_got"] == "true", (0, 0, 0), just[row["justify"]])
        except Exception as exc:                                  # noqa: BLE001
            bad.append(f"{where}: raised {type(exc).__name__}: {exc}")
            continue
        width = ip_mod.get_string_width(plane, row["string"], int(row["size"]),
                                        row["style"], row["aa_got"] == "true")
        if width != int(row["stringWidth"]):
            bad.append(f"{where}: getStringWidth {width} != {row['stringWidth']}")
        got = _digest(out.pixels)
        if got != row["px"]:
            bad.append(f"{where}: px {got} != {row['px']}")
    return bad


def axis_disagreements() -> list[str]:
    """Every row of `surface-plot-axis.tsv` this port does not reproduce."""
    on_path()
    from pyfiji.ij1 import calibration as cal_mod
    from pyfiji.ij1 import surface_plotter as sp
    bad = []
    for row in _rows(AXIS):
        if not row["px"]:
            bad.append(f"{row['case']}: the reference itself threw")
            continue
        sp.reset_statics()
        sp.show_axis = row["showAxis"] == "true"
        sp.show_wireframe = row["wireframe"] == "true"
        sp.show_grayscale = row["grayscale"] == "true"
        sp.white_background = row["whiteBackground"] == "true"
        sp.black_fill = row["blackFill"] == "true"
        sp.smooth = row["smooth"] == "true"
        sp.one_to_one = row["oneToOne"] == "true"
        sp.first_time = False
        w, h = int(row["w"]), int(row["h"])
        roi = (tuple(int(v) for v in row["roi"].split(","))
               if row["roi"] != "-" else (0, 0, w, h))
        cal = None
        if row["unit"] != "-":
            cal = cal_mod.Calibration()
            cal.set_unit(row["unit"])
            cal.pixel_width = float(row["pixelWidth"])
            cal.pixel_height = float(row["pixelHeight"])
        try:
            plot = sp.make_surface_plot(specimen(w, h), roi=roi, calibration=cal,
                                        bit_depth=8, stack_size=1,
                                        source_range=(0.0, 255.0), inverted_lut=False)
        except Exception as exc:                                  # noqa: BLE001
            bad.append(f"{row['case']}: raised {type(exc).__name__}: {exc}")
            continue
        if (plot.width, plot.height) != (int(row["plotW"]), int(row["plotH"])):
            bad.append(f"{row['case']}: {plot.width}x{plot.height} != "
                       f"{row['plotW']}x{row['plotH']}")
            continue
        got = _digest(plot.pixels)
        if got != row["px"]:
            bad.append(f"{row['case']}: px {got} != {row['px']}")
    return bad


def asset_complaints() -> list[str]:
    """What the two run-time assets must say about themselves before anything is graded.

    These are the measurements the reference took *about its own run*, re-read here rather
    than restated: a decomposition that failed, a glyph clipped by the probe canvas or a
    level the atlas could not name would each make the table wrong in a way no single
    grading row has to expose.
    """
    on_path()
    from pyfiji.ij1 import fonts
    env = read_env()
    out = []
    if env.get("decompose.failed") != "0":
        out.append(f"the atlas does not decompose: {env.get('decompose.failed')} of "
                   f"{env.get('decompose.tested')} strings differ")
    if env.get("atlas.unknownLevel") != "0":
        out.append(f"{env['atlas.unknownLevel']} subpixels had no level in the blend table")
    if env.get("atlas.clipped") != "0":
        out.append(f"{env['atlas.clipped']} glyphs touched the probe canvas edge")
    if env.get("blend.conflicts") != "0":
        out.append(f"{env['blend.conflicts']} subpixel classes disagreed between glyphs")
    if env.get("blend.levelsFitBase36") != "true":
        out.append("the levels do not fit the one-digit encoding, or no separating "
                   "background was found")
    if env.get("prefs.foreign") != "-":
        out.append(f"the run loaded this machine's preferences: {env['prefs.foreign']}")
    if env.get("grade.threw") != "0":
        out.append(f"{env['grade.threw']} grading rows threw inside ij1")
    for aa, key in ((False, "blend.levels.aaoff"), (True, "blend.levels.aaon")):
        for fg in (0, 0xFFFFFF):
            table = fonts.text_blend(aa, fg)
            if table is None or len(table) != int(env[key]):
                out.append(f"text_blend({aa}, {fg:#08x}) has "
                           f"{0 if table is None else len(table)} levels and the run "
                           f"measured {env[key]}")
            elif fg == 0 and bytes(table[0]) != bytes(range(256)):
                out.append(f"text_blend({aa}, black)'s level 0 is not the identity")
    if env.get("blend.foregrounds") != "2":
        out.append(f"the blend measured {env.get('blend.foregrounds')} foregrounds, not 2")
    sizes = [int(v) for v in env["sizes"].split(",")]
    for size in sizes:
        for style in ("PLAIN", "BOLD"):
            for aa in (False, True):
                if fonts.glyph_pixels(size, style, aa) is None:
                    out.append(f"glyph_pixels({size}, {style}, {aa}) is missing")
    return out


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say which one moved."""
    complaints = asset_complaints()
    for line in complaints:
        print(f"asset: {line}", file=sys.stderr)

    ds = drawstring_disagreements()
    total_ds = len(_rows(GRADE))
    print(f"drawString: {total_ds - len(ds)}/{total_ds} rows agree")
    for line in ds[:20]:
        print(f"  {line}", file=sys.stderr)
    if len(ds) > 20:
        print(f"  ... and {len(ds) - 20} more", file=sys.stderr)

    ax = axis_disagreements()
    total_ax = len(_rows(AXIS))
    print(f"Surface Plot...: {total_ax - len(ax)}/{total_ax} cases agree")
    for line in ax:
        print(f"  {line}", file=sys.stderr)

    return 1 if (complaints or ds or ax) else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--measure", action="store_true",
                    help="run tools/glyph_pixels_reference.js under jjs")
    ap.add_argument("--measure-axis", action="store_true",
                    help="run tools/surface_plot_axis_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded references, cell by cell")
    args = ap.parse_args(argv)
    if args.measure:
        return measure()
    if args.measure_axis:
        return measure_axis()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
