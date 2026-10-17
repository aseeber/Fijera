"""Grade PyFiji's `ij.gui.Plot` and `ij.gui.ProfilePlot` against ij1's own, cell by cell.

`--measure` runs `tools/plot_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath, writing `docs/wayfinder/plot-reference.tsv` and its env
table. `--compare` needs neither: it reads the committed reference and drives this port.

`glyph_pixels_survey` gave the pair and its reason holds here: an unattended session cannot
type a `jjs` command line, and the same measurement behind a tool's flag can.

**NO `--check`, AND THAT IS DELIBERATE.** A reference grader of this shape is gated by the
**suite** rather than by the sweep -- `tests/test_plot.py` re-derives every comparison this
file makes on every `pytest` run, where a `--check` would run it twice and the same
assertions would have two owners. `glyph_pixels_survey`, `circular_roi_maker_survey`,
`composite_converter_survey` and `avi_writer_survey` are the precedent, and
`background_subtracter_survey:7` writes the flag's name only to say it has none.

Written down because an absent flag is indistinguishable from an oversight, and because the
population is a *derived* number: `check_sweep` reads it off the tree and it is unmoved by
this landing, so `CLAUDE.md`'s running total needed no correction.

[#570](https://github.com/aseeber/PyFiji/issues/570). Findings in
`docs/wayfinder/plot-rows.md`.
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
ORACLE = ROOT / "tools" / "plot_reference.js"
REFERENCE = ROOT / "docs" / "wayfinder" / "plot-reference.tsv"
ENV = ROOT / "docs" / "wayfinder" / "plot-env.tsv"

#: The series the oracle plots, as the arithmetic that builds them. Written out twice -- in
#: ES5 there and in Python here -- for `surface_plotter_survey.specimen_pixels`' reason: a
#: reference taken on ij1 is only reproducible if the *input* is a recipe rather than a file.
SERIES_NAMES = ("profileA", "profileB", "flat", "endmax", "zerocross", "fractional",
                "ramp100")

#: Cases `--compare` withholds, by case key. **Empty, and kept rather than deleted** — the
#: reference was built and paid in one ticket, so nothing was ever put in escrow. It is
#: declared and printed anyway for `histogram_survey.GATED`'s reason (#569): `--compare`
#: prints both censuses, and a gate that is not printed is a gate nobody re-examines. An
#: entry here would be a case this port cannot answer *yet*, with the sentence saying why.
GATED: dict[str, str] = {}


def on_path() -> None:
    for p in (ROOT / "src",):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))


def series(name: str):
    """The oracle's `SERIES`, as `float`s. `math.sin` is the same double in both runtimes:
    Nashorn's `Math.sin` is `java.lang.Math.sin` and CPython's is the platform libm, and the
    `ramp100` row is what would catch them disagreeing."""
    import math

    if name == "profileA":
        return [159.5, 163.5, 167.5, 171.5, 175.5, 179.5, 183.5, 187.5, 191.5,
                195.5, 199.5, 187.5, 191.5, 179.5, 183.5, 171.5]
    if name == "profileB":
        return [61673.5, 61678.5, 61683.5, 61688.5, 61693.5, 61698.5, 61703.5,
                61708.5, 61713.5, 61718.5, 61723.5, 61728.5, 61733.5, 61738.5,
                61743.5, 61748.5]
    if name == "flat":
        return [7.0] * 8
    if name == "endmax":
        return [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0]
    if name == "zerocross":
        return [-4.5, -2.0, 0.5, 3.0, 1.5, -1.0, -3.5, 2.5, 0.0, -2.5]
    if name == "fractional":
        return [0.012, 0.0145, 0.0171, 0.0166, 0.0132, 0.0119, 0.0151, 0.0177]
    if name == "ramp100":
        return [math.sin(i / 9.0) * 250 + 300 for i in range(100)]
    raise KeyError(name)


def source_plane(w: int, h: int):
    """The oracle's `buildSource` -- `(x*4 + y*7 + 11) % 256` on an 8-bit plane."""
    import numpy as np
    from pyfiji.ij1.image_plus import GRAY8
    from pyfiji.ij1.image_processor import Plane

    x = np.arange(w)[None, :]
    y = np.arange(h)[:, None]
    return Plane(((x * 4 + y * 7 + 11) % 256).astype(np.uint8), GRAY8)


#: `tools/command_effects.js:482-497`'s one options string, the same literal
#: `tests/test_plot.py` uses. This row reads no key out of it.
HARNESS_OPTIONS = "path=F:/PyFiji/build/cef/w/o.tif"


def _specimen(which: str):
    """ADR 0014's specimen, with the selection and the one-pixel edit.

    `tools/surface_plotter_survey.py`'s `specimen_pixels` is the shared recipe and the
    oracle's `buildSpecimen` is the third spelling of it; the `source` cell of the `cell`
    group is what proves the three agree.
    """
    import numpy as np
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


def _stack_digest(imp) -> str:
    """`command_effects.js:1212-1218` — `bytesOf` per slice, in **flat stack order**.

    `set_slice` and not `plane(c, z, t)`, and the difference is `ImagePlus.plane`'s own
    docstring: the default is the flat index where the triple is the hyperstack position,
    and the two disagree on an image whose `pos` has not been walked. `ImageStack.getPixels(i)`
    is a flat index, so the oracle's loop is this one.

    Big-endian for the 16-bit specimen, because the oracle's `bytesOf` goes through a
    `ByteBuffer` and Java's is — the little-endian form agrees on every 8-bit image and is
    wrong on the only specimen with a multi-byte pixel, which is the defect #563 recorded in
    its own survey's digest helper.
    """
    import numpy as np

    md = hashlib.sha256()
    held = imp.current_slice
    for i in range(1, imp.stack_size() + 1):
        imp.set_slice(i)
        pixels = imp.processor().pixels
        dtype = ">u2" if pixels.dtype == np.uint16 else pixels.dtype
        md.update(np.ascontiguousarray(pixels, dtype=dtype).tobytes())
    imp.set_slice(held)
    return md.hexdigest()[:8]


def _reset_images() -> None:
    from pyfiji.ij1.window_manager import WindowManager

    WindowManager.set_temp_current_image(None)
    for imp in list(WindowManager.images):
        WindowManager.remove_image(imp)
    WindowManager.set_current_image(None)


def read_tsv(path: pathlib.Path):
    with path.open(encoding="utf-8", newline="") as fh:
        return [r for r in csv.DictReader(
            (line for line in fh if not line.startswith("#")), delimiter="\t")]


def read_env() -> dict[str, str]:
    return {r["key"]: r["value"] for r in read_tsv(ENV)}


def reference_cases() -> dict[tuple[str, str], dict[str, str]]:
    """`(group, case) -> {field: value}`."""
    out: dict[tuple[str, str], dict[str, str]] = {}
    for r in read_tsv(REFERENCE):
        out.setdefault((r["group"], r["case"]), {})[r["field"]] = r["value"]
    return out


def _run_oracle() -> int:
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"missing: {p}", file=sys.stderr)
            return 1
    cmd = [str(JRE / "bin" / "jjs.exe"), "-cp", str(IJ_JAR), str(ORACLE)]
    print(" ".join(cmd))
    # **`cwd=ROOT`, and it is load-bearing**: the oracle resolves its output paths off
    # `System.getProperty("user.dir")`.
    return subprocess.call(cmd, cwd=str(ROOT))


def measure() -> int:
    """Run the oracle, then refuse the reference if its own witness says it measured this
    desktop rather than ij1.

    **The exit status is not the instrument.** The oracle catches a failed plot into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would
    `--compare` against a truncated table and read the hole as agreement. `prefs.loaded` is
    #89's witness: a run that found an `IJ_Prefs.txt` measured a machine and not a class.
    """
    status = _run_oracle()
    if status != 0:
        return status
    if not ENV.exists():
        print(f"{ENV.name} was not written -- the oracle did not reach its writer",
              file=sys.stderr)
        return 1
    env = read_env()
    if env.get("rows.threw") != "0":
        print(f"the oracle recorded {env.get('rows.threw')} THREW plots; see the `value` "
              f"column of {REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the oracle ran with preferences already loaded, so what it measured is this "
              "desktop and not ij1 (#89)", file=sys.stderr)
        return 1
    if env.get("guiScale") != "1":
        print(f"guiScale is {env.get('guiScale')}; ADR 0001 pins it at 1.0 and every margin "
              f"in the reference is derived under it", file=sys.stderr)
        return 1
    print(f"{env.get('cases.plot')} plots, {env.get('rows')} rows")
    return 0


def _plot_case(name: str, size: int, no_ticks: bool, no_grid: bool, labels):
    """One `plot` row of the reference, out of this port."""
    import numpy as np
    from pyfiji.ij1 import plot as plot_module
    from pyfiji.ij1 import plot_window

    plot_window.no_ticks = no_ticks
    plot_window.no_grid_lines = no_grid
    plot_window.set_default_font_size(size)
    values = series(name)
    y = np.asarray(values, dtype=np.float32)
    x = np.arange(len(values), dtype=np.float32)
    p = plot_module.Plot("Plot of s", labels[0], labels[1], x, y)
    ip = p.get_processor()
    lim = p.get_limits()
    frame = p.get_drawing_frame()
    return {
        "outcome": "OK",
        "width": str(ip.width),
        "height": str(ip.height),
        "type": "ColorProcessor" if ip.bit_depth == 24 else "ByteProcessor",
        "xmin": _num(lim[0]),
        "xmax": _num(lim[1]),
        "ymin": _num(lim[2]),
        "ymax": _num(lim[3]),
        "frame.x": str(frame[0]),
        "frame.y": str(frame[1]),
        "frame.w": str(frame[2]),
        "frame.h": str(frame[3]),
        "pixels": hashlib.sha256(ip.pixels.tobytes()).hexdigest()[:8],
    }


def _num(v) -> str:
    """Nashorn's `String(double)` -- an integral double prints without a decimal point.

    `String(15.0)` is `"15"` there and `"15.0"` here, which is the one formatting difference
    between the two runtimes this reference can trip over; every other value in it is an
    integer or a string.
    """
    f = float(v)
    if f == int(f) and abs(f) < 1e16:
        return str(int(f))
    return repr(f)


LABELS = (("Distance (pixels)", "Gray Value"), ("", ""), ("x", "mean"))
SIZES = (9, 12, 14, 15, 18)


def compare(verbose: bool = False) -> int:
    """Drive this port over every case in the reference and diff it cell for cell."""
    on_path()
    from pyfiji.ij1 import prefs
    try:
        prefs.load()
    except Exception:                                         # already loaded, or too late
        pass
    from pyfiji.ij1 import fonts, image_processor, plot_window, profile_plot
    from pyfiji.ij1.shortfall import NotTranscribed

    ref = reference_cases()
    compared = agree = differ = gated = 0
    report: list[str] = []

    def cell(group, case, field, mine, theirs):
        nonlocal compared, agree, differ
        compared += 1
        if str(mine) == str(theirs):
            agree += 1
        else:
            differ += 1
            report.append(f"{group} {case} {field}: ours={mine!r} ij1={theirs!r}")

    # ---- the plots -------------------------------------------------------
    for (group, case), fields in sorted(ref.items()):
        if group != "plot":
            continue
        name, s, t, g, ell = case.split("|")
        try:
            mine = _plot_case(name, int(s[1:]), t == "t1", g == "g1",
                              LABELS[int(ell[1:])])
        except NotTranscribed as exc:
            gated += len(fields)
            if verbose:
                report.append(f"GATED {case}: {exc}")
            continue
        for field, theirs in sorted(fields.items()):
            cell(group, case, field, mine.get(field), theirs)
    plot_window.reset()

    # ---- the two font spellings -----------------------------------------
    from pyfiji.ij1.image_plus import GRAY8
    from pyfiji.ij1.image_processor import Plane
    import numpy as np
    probe = Plane(np.zeros((8, 8), np.uint8), GRAY8)
    for (group, case), fields in sorted(ref.items()):
        if group == "family":
            family, s = case.split("|")
            size = int(s[1:])
            ascent, descent, _leading, height = fonts.java_font_metrics(size, family)
            # `resolved` is `Font.getFamily()`, which answers the *logical* name for a
            # logical family and the face's name for a physical one; `fonts.resolve_family`
            # is the same rule and is what `SanSerif` was added for at #378.
            cell(group, case, "resolved", fonts.resolve_family(family), fields["resolved"])
            cell(group, case, "fm.ascent", ascent, fields["fm.ascent"])
            cell(group, case, "fm.descent", descent, fields["fm.descent"])
            cell(group, case, "fm.height", height, fields["fm.height"])
        elif group == "bounds":
            family, s, _k = case.split("|")
            size = int(s[1:])
            text = fields["text"]
            rect = image_processor.get_string_rect(probe, text, size, "PLAIN", True,
                                                   family)
            cell(group, case, "x", rect[0], fields["x"])
            cell(group, case, "y", rect[1], fields["y"])
            cell(group, case, "w", rect[2], fields["w"])
            cell(group, case, "h", rect[3], fields["h"])
            cell(group, case, "stringWidth",
                 image_processor.get_string_width(probe, text, size, "PLAIN", True),
                 fields["stringWidth"])

    # ---- ProfilePlot -----------------------------------------------------
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1 import roi as roi_module
    plane = source_plane(24, 24)
    for (group, case), fields in sorted(ref.items()):
        if group != "profile":
            continue
        rect = [int(v) for v in fields["rect"].split(",")]
        vertical = case.endswith("v1")
        imp = image_plus.ImagePlus("s.tif", plane.pixels[None, None, None, :, :], GRAY8)
        imp.roi = roi_module.Roi(*rect)
        pp = profile_plot.ProfilePlot(imp, vertical)
        values = pp.get_profile()
        cell(group, case, "n", len(values), fields["n"])
        cell(group, case, "values", ",".join(_num(v) for v in values), fields["values"])
        cell(group, case, "min", _num(pp.get_min()), fields["min"])
        cell(group, case, "max", _num(pp.get_max()), fields["max"])
        cell(group, case, "xInc", _num(pp.x_inc), fields["xInc"])
        cell(group, case, "units", pp.units, fields["units"])
        cell(group, case, "valueUnit", pp.y_label, fields["valueUnit"])
        built = pp.get_plot()
        cell(group, case, "shortTitle",
             "-" if built is None else built.title, fields["shortTitle"])

    # ---- the committed cell, driven end to end --------------------------
    # The one group whose *source* is ADR 0014's specimen rather than a series, and the one
    # that grades `Profiler` rather than `Plot`. `source` is compared first and on purpose:
    # it is the oracle's own rebuild of `command-effects.tsv`'s `pre` digest, so a mismatch
    # there says the two runtimes built different pixels and every other cell below it is
    # meaningless.
    from pyfiji.ij1 import executer
    from pyfiji.ij1.window_manager import WindowManager
    for (group, case), fields in sorted(ref.items()):
        if group != "cell":
            continue
        which, ticks = case.split("|")
        plot_window.reset()
        plot_window.no_ticks = ticks == "noTicks1"
        plot_window.interpolate = ticks != "noTicks1"
        imp = _specimen(which)
        cell(group, case, "source", _stack_digest(imp), fields["source"])
        WindowManager.add_image(imp)
        WindowManager.set_current_image(imp)
        previous = image_plus.show_listener
        shown = []

        def _show(target, _shown=shown):
            _shown.append(target)
            return object()

        image_plus.show_listener = _show
        try:
            executer.run_with_options("Plot Profile", HARNESS_OPTIONS)
        finally:
            image_plus.show_listener = previous
        made = shown[-1] if shown else None
        cell(group, case, "title", "-" if made is None else made.title, fields["title"])
        if made is not None:
            cell(group, case, "width", made.width, fields["width"])
            cell(group, case, "height", made.height, fields["height"])
            cell(group, case, "bitDepth", made.bit_depth(), fields["bitDepth"])
            cell(group, case, "pixels", _stack_digest(made), fields["pixels"])
            cell(group, case, "pixelWidth", _num(made.calibration.pixel_width),
                 fields["pixelWidth"])
            cell(group, case, "pixelHeight", _num(made.calibration.pixel_height),
                 fields["pixelHeight"])
            cell(group, case, "label", made.get_property("Label"), fields["label"])
        _reset_images()
    plot_window.reset()

    for line in report:
        print(line)
    print(f"{compared} compared, {agree} agree, {differ} differ, {gated} gated "
          f"({len(GATED)} gate entries)")
    return 1 if differ else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--measure", action="store_true",
                    help="run tools/plot_reference.js under jjs and rewrite the reference")
    ap.add_argument("--compare", action="store_true",
                    help="drive this port over the committed reference and diff it")
    ap.add_argument("--verbose", action="store_true", help="print gated cases too")
    args = ap.parse_args(argv)
    if args.measure:
        return measure()
    if args.compare:
        return compare(args.verbose)
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
