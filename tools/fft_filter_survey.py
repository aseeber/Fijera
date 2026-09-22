"""Compare PyFiji's `Process ▸ FFT ▸ Bandpass Filter...` against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/fft_filter_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/fft_filter_reference.js
    .venv/Scripts/python.exe tools/fft_filter_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** — `docs/agents/measuring.md`
§3 — and `--measure` is the door that runs it, which is the shape `writer_survey` gave the
pair: an unattended session cannot type a `jjs` command line, and the same measurement behind
a tool's flag can. Findings in `docs/wayfinder/fft-filter-rows.md`
([#414](https://github.com/aseeber/PyFiji/issues/414)).

NOTHING IS OPENED, AND THE RECIPE IS THE JOIN
=============================================

#89's rule: resolving `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so
a reference that opened a TIFF would have measured the team's preferences before it measured
anything. Both sides therefore build every specimen from the same **fill recipe** — a list of
`(y0, y1, x0, x1, value)` rectangles over a zero background — and `in_md5` is what says the
two agree rather than a comment claiming they do.

WHAT EACH GROUP ASKS

    statics   the ten private statics, the Choice's three items, the two flag words `setup`
              can return, and **every method the class file declares**. That last one exists
              because `fft_filter.py` carried a hand-written list of untranscribed methods
              from #352 until #414 and three of its six names were not methods of this class.
    bank      `filterLargeSmall` alone, over a dyadic float array, four transform sizes and
              eight parameter sets. This is the class's whole new arithmetic; isolating it is
              what makes a `filter` disagreement readable.
    tile      `tileMirror`, which `ij1/fft_filter.py` has had since #352 with **no measured
              evidence at all** — it was written for `FFTCustomFilter`, whose own measured
              cell stops eleven statements above it.
    filter    the whole of `filter(ImageProcessor)`: pad, transform, bank, inverse, crop,
              autoscale, narrow, blit. Six specimens by eight parameter sets by up to five
              rectangles.
    scale     `ContrastEnhancer.stretchHistogram` and the two narrowings that read the range
              it leaves. It exists because `saturate` separates **nothing** in the `filter`
              group — see below.
    guard     `setup`'s one reachable refusal and the strings it passes to `IJ.error`.

WHY `scale` IS A GROUP AND NOT A COLUMN

`saturate` changes not one output digest on any of the 26 specimen-and-rectangle keys of the
`filter` group, and a table in which a parameter never separates anything cannot say whether
the parameter is reached at all. The `scale` group drives the same call on an input with an
outlier in it, where the two thresholds land on different histogram bins and the ranges
differ — so the identity in `filter` is a fact about bandpass output, which is smooth, and
not about the call.

WHAT THE `bank` GROUP'S `range` COLUMN TURNED OUT TO BE ABOUT

It was written expecting a divergence and found an agreement, which is the better outcome and
worth the paragraph.

`new FloatProcessor(w, h, pixels, null)` ends in `findMinAndMax()`, so the reading that says
ij1 *stores* a range there is the obvious one — and `filterLargeSmall` then mutates the array
without touching it, which would make `getMin()` afterwards the range of the **input**. The
first `--compare` run said otherwise on all 32 rows: ij1's max is the post-filter max, and on
the eight `tol100` rows it is `-0.0`, which no pre-filter array contains.

So `FloatProcessor.getMin()`'s guard is `fixedScale || !minMaxSet`, and the constructor's
`findMinAndMax()` sets `min`/`max` without setting `minMaxSet` — a float processor that has
never been through `setMinAndMax` **rescans on every read**. ADR 0007's `Plane`, which derives
its range from the pixels whenever `dmin` is `None`, is that behaviour exactly, and the
`bank` group is the first thing in this tree to say so. `-0.0` is also the sharper half of the
evidence: Java's `value>max` is false for `+0.0` against `-0.0`, so a scan over an array of
signed zeros keeps whichever it met first, and `float_processor.find_min_and_max` reproduces
it.

The processors that *do* store a range are the ones something called `setMinAndMax` on, and
`createProcessor` is the call that matters here — which is why the `tile` group's ranges are
the **source's** on both sides and agreed from the first run.
"""
from __future__ import annotations

import argparse
import csv
import io
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "fft-filter-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "fft-filter-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "fft-filter-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this tree
#: spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "fft_filter_reference.js"

#: ij1's four `getBitDepth()` answers and the numpy dtype each specimen is built in. 24 is
#: RGB, which occupies 32 bits — `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: `(bits, w, h, fills)` — **mirrored literally in `tools/fft_filter_reference.js`**. What
#: each one separates is in that file's header, beside the recipe it has to stay equal to.
SPECIMENS = {
    "edge8": (8, 32, 24, [
        [0, 24, 0, 32, 10], [0, 24, 16, 32, 200], [5, 6, 7, 8, 255],
        [0, 1, 0, 1, 0], [23, 24, 31, 32, 255], [10, 14, 12, 20, 60]]),
    "tiny8": (8, 5, 3, [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]),
    "ramp16": (16, 40, 28, [
        [0, 28, 0, 40, 1000], [0, 28, 20, 40, 60000], [3, 4, 21, 22, 65535],
        [12, 18, 4, 12, 300], [27, 28, 0, 1, 0]]),
    "odd16": (16, 17, 9, [
        [0, 9, 0, 17, 4000], [0, 9, 9, 17, 40000], [4, 5, 8, 9, 65535],
        [0, 1, 0, 1, 0]]),
    "f32": (32, 24, 24, [
        [0, 24, 0, 24, -1000.0], [0, 24, 12, 24, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.125]]),
    "rgb": (24, 24, 16, [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]),
}
SPECIMEN_ORDER = ("edge8", "tiny8", "ramp16", "odd16", "f32", "rgb")

#: `[filterLargeDia, filterSmallDia, choiceIndex, toleranceDia, doScalingDia, saturateDia]`.
PARAMS = {
    "default": [40.0, 3.0, 0, 5.0, True, True],
    "hor": [40.0, 3.0, 1, 5.0, True, True],
    "vert": [40.0, 3.0, 2, 5.0, True, True],
    "noscale": [40.0, 3.0, 0, 5.0, False, True],
    "nosat": [40.0, 3.0, 0, 5.0, True, False],
    "narrow": [8.0, 1.0, 0, 5.0, True, True],
    "tol0": [40.0, 3.0, 1, 0.0, True, True],
    "tol100": [40.0, 3.0, 1, 100.0, True, True],
}
PARAM_ORDER = ("default", "hor", "vert", "noscale", "nosat", "narrow", "tol0", "tol100")

ROIS = {"full": None, "inner": (4, 3, 16, 12), "edge": (0, 0, 7, 5),
        "small": (1, 1, 3, 2), "mid": (2, 1, 9, 6)}

BANK_SIZES = (8, 16, 32, 64)

#: ij1's seven declared methods and the attribute that is each one here. The `statics/method`
#: rows are what make this map a claim rather than a comment: a name the class file has and
#: this map does not is a failure, and so is a mapped attribute that does not exist.
METHOD_MAP = {
    "setup": "setup",
    "run": "run",
    "filter": "filter",
    "showStatus": "_show_status",
    "tileMirror": "tile_mirror",
    "filterLargeSmall": "filter_large_small",
    "showBandpassDialog": "show_bandpass_dialog",
}

#: The reference's columns, in order. `-` is an absent cell everywhere.
COLUMNS = ("group", "specimen", "door", "arg", "params", "roi", "maxN", "w", "h",
           "bits", "in_md5", "outcome", "out_md5", "range", "probe", "value", "note")

#: The cells `--compare` diffs. `in_md5` is checked separately and earlier (it is the join,
#: not an answer); `maxN`, `params`, `roi` and `bits` are inputs; `note` is prose.
RESULT_COLUMNS = ("outcome", "out_md5", "range", "probe", "value", "w", "h")


# --------------------------------------------------------------------- specimens
def build(name: str) -> np.ndarray:
    """One specimen from its recipe, in the dtype its bit depth implies."""
    bits, w, h, fills = SPECIMENS[name]
    a = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, v in fills:
        a[y0:y1, x0:x1] = v
    return a


def bank_input(max_n: int) -> np.ndarray:
    """The `bank` group's input, dyadic so that neither side rounds.

    Every term is a quarter, a half or a whole, so the array is bit-identical in Java and in
    numpy — a recipe with a `/7` in it would have made `in_md5` a test of two libraries'
    division rather than a join. Mirrored in `tools/fft_filter_reference.js`'s
    `bankProcessor`.
    """
    k = np.arange(max_n * max_n, dtype=np.int64)
    vals = ((k % 7) - 3) * 0.25 + ((k % 13) - 6) * 4.0 + (k // max_n) * 0.5
    return vals.astype(np.float32).reshape(max_n, max_n)


def digest(a: np.ndarray) -> str:
    import hashlib

    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def probe_points(w: int, h: int):
    """The corners, the edge midpoints and the centre, deduplicated, y outer and x inner —
    `fft_filter_reference.probePoints`."""
    xs = [0, w // 2, w - 1]
    ys = [0, h // 2, h - 1]
    seen, out = set(), []
    for y in ys:
        for x in xs:
            if (x, y) not in seen:
                seen.add((x, y))
                out.append((x, y))
    return out


def probe(a: np.ndarray, bits: int) -> str:
    """`x,y=<hex>` per probe point, off the same little-endian bytes the digest is taken
    from. Float pixels go out as **bits**: a filtered float has no decimal spelling that
    survives a round trip."""
    h, w = a.shape
    raw = np.ascontiguousarray(a).tobytes()
    width = 1 if bits == 8 else 2 if bits == 16 else 4
    cells = []
    for x, y in probe_points(w, h):
        p = (y * w + x) * width
        v = int.from_bytes(raw[p:p + width], "little")
        cells.append(f"{x},{y}={v:0{width * 2}x}")
    return "|".join(cells)


def double_bits(v: float) -> str:
    """`Long.toHexString(Double.doubleToRawLongBits(v))` — unsigned, lowercase, no padding."""
    return format(struct.unpack("<Q", struct.pack("<d", float(v)))[0], "x")


def range_cell(plane) -> str:
    lo, hi = plane.range()
    return double_bits(lo) + "|" + double_bits(hi)


# --------------------------------------------------------------------- the doors
def _plane(name: str):
    from pyfiji.ij1 import image_processor
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32

    bits = SPECIMENS[name][0]
    kind = {8: GRAY8, 16: GRAY16, 32: GRAY32, 24: COLOR_RGB}[bits]
    return image_processor.Plane(build(name), kind)


def _image(name: str, plane):
    from pyfiji.ij1 import image_plus

    return image_plus.ImagePlus.from_array(name, plane.pixels,
                                           image_type=plane.image_type)


def pyfiji_statics(row: dict) -> dict:
    from pyfiji.ij1 import fft_filter, plugin_filter

    door, arg = row["door"], row["arg"]
    if door == "field":
        names = {
            "filterIndex": ("int", lambda: fft_filter.FILTER_INDEX),
            "filterLargeDia": ("double", lambda: fft_filter.FILTER_LARGE_DIA),
            "filterSmallDia": ("double", lambda: fft_filter.FILTER_SMALL_DIA),
            "choiceIndex": ("int", lambda: fft_filter.CHOICE_INDEX),
            "choiceDia": ("str", lambda: fft_filter.CHOICE_DIA),
            "toleranceDia": ("double", lambda: fft_filter.TOLERANCE_DIA),
            "doScalingDia": ("bool", lambda: fft_filter.DO_SCALING_DIA),
            "saturateDia": ("bool", lambda: fft_filter.SATURATE_DIA),
            "displayFilter": ("bool", lambda: fft_filter.DISPLAY_FILTER),
            "processStack": ("bool", lambda: fft_filter.PROCESS_STACK),
        }
        kind, get = names[arg]
        v = get()
        if kind == "double":
            return {"value": double_bits(v)}
        if kind == "bool":
            return {"value": "true" if v else "false"}
        return {"value": str(v)}
    if door == "choice":
        return {"value": fft_filter.CHOICES[int(arg)]}
    if door == "method":
        attr = METHOD_MAP.get(arg)
        have = attr is not None and hasattr(fft_filter.FFTFilter, attr)
        return {"value": arg if have else f"missing ({arg})"}
    if door == "flags":
        if arg == "processStack=false":
            return {"value": str(plugin_filter.DOES_ALL)}
        return {"value": str(plugin_filter.DOES_ALL + plugin_filter.DOES_STACKS
                             + plugin_filter.PARALLELIZE_STACKS)}
    raise AssertionError(door)


def pyfiji_bank(row: dict) -> dict:
    from pyfiji.ij1 import fft_filter, image_processor
    from pyfiji.ij1.image_plus import GRAY32

    max_n = int(row["maxN"])
    p = PARAMS[row["params"]]
    a = bank_input(max_n)
    # `dmin`/`dmax` unset, which is `new FloatProcessor(w, h, pixels, null)` — the module
    # docstring is where the evidence for that is.
    plane = image_processor.Plane(a, GRAY32)
    large = 2.0 * p[0] / max_n
    small = 2.0 * p[1] / max_n
    sharpness = (100.0 - p[3]) / 100.0
    fft_filter.FFTFilter().filter_large_small(plane, large, small, p[2], sharpness)
    return _pixel_cells(plane, 32)


def pyfiji_tile(row: dict) -> dict:
    from pyfiji.ij1 import fft_filter

    name = row["specimen"]
    size = int(row["maxN"])
    x, y = _tile_place(row)
    out = fft_filter.FFTFilter().tile_mirror(_plane(name), size, size, x, y)
    return _pixel_cells(out, SPECIMENS[name][0])


def _tile_place(row: dict):
    """The insertion point the reference's `note` cell records, parsed back rather than
    recomputed — a second derivation of `Math.round((size-w)/2.0)` here would be the very
    thing the `filter` group is trying to test."""
    parts = dict(p.split("=") for p in row["note"].split())
    return int(parts["x"]), int(parts["y"])


def pyfiji_filter(row: dict) -> dict:
    from pyfiji.ij1 import fft_filter, shortfall

    name = row["specimen"]
    p = PARAMS[row["params"]]
    rect = tuple(int(v) for v in row["roi"].split(","))
    plane = _plane(name)
    imp = _image(name, plane)
    fft_filter.reset()
    fft_filter.FILTER_LARGE_DIA = p[0]
    fft_filter.FILTER_SMALL_DIA = p[1]
    fft_filter.CHOICE_INDEX = p[2]
    fft_filter.CHOICE_DIA = fft_filter.CHOICES[p[2]]
    fft_filter.TOLERANCE_DIA = p[3]
    fft_filter.DO_SCALING_DIA = p[4]
    fft_filter.SATURATE_DIA = p[5]
    f = fft_filter.FFTFilter()
    f.imp = imp
    f.slice = 1
    f.stack_size = 1
    try:
        out = f.filter(plane, roi=rect)
    except shortfall.NotTranscribed as e:
        return {"outcome": "REFUSED", "note": str(e)}
    finally:
        fft_filter.reset()
    return _pixel_cells(out, SPECIMENS[name][0])


def pyfiji_scale(row: dict) -> dict:
    from pyfiji.ij1 import contrast_enhancer, image_plus, image_processor
    from pyfiji.ij1.image_plus import GRAY32

    max_n = int(row["maxN"])
    a = bank_input(max_n).copy()
    a[0, 0] = np.float32(1.0e6)
    a[max_n - 1, max_n - 1] = np.float32(-1.0e6)
    imp = image_plus.ImagePlus.from_array("scale-filtered", a, image_type=GRAY32)
    saturated = 1.0 if row["arg"] == "saturate" else 0.0
    contrast_enhancer.ContrastEnhancer().stretch_histogram(imp, saturated)
    out = imp.processor()
    cells = _pixel_cells(out, 32)
    cells["value"] = (digest(image_processor.convert_to_byte(out, True).pixels) + "|"
                      + digest(image_processor.convert_to_short(out, True).pixels))
    return cells


def pyfiji_guard(row: dict) -> dict:
    from pyfiji.ij1 import fht, image_processor
    from pyfiji.ij1.image_plus import GRAY32
    from pyfiji.ij1 import plugin_filter

    door, arg = row["door"], row["arg"]
    if door == "getProperty":
        plane = _plane("edge8")
        imp = _image("edge8", plane)
        if arg == "after":
            imp.set_property("FHT", fht.FHT(image_processor.Plane(
                np.zeros((8, 8), np.float32), GRAY32)))
        return {"value": "null" if imp.get_property("FHT") is None else "set"}
    if door == "error":
        return {"value": "FFT Filter" if arg == "title"
                else "Spatial domain image required"}
    return {"value": str(plugin_filter.DONE)}


def _pixel_cells(plane, bits: int) -> dict:
    return {"outcome": "OK", "out_md5": digest(plane.pixels),
            "range": range_cell(plane), "probe": probe(plane.pixels, bits),
            "w": str(plane.width), "h": str(plane.height)}


DOORS = {"statics": pyfiji_statics, "bank": pyfiji_bank, "tile": pyfiji_tile,
         "filter": pyfiji_filter, "scale": pyfiji_scale, "guard": pyfiji_guard}


# --------------------------------------------------------------------- the drivers
def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads these files — both sides build from the recipe — so this is a
    **listing**, and its job is to make a recipe edit visible as a changed digest before the
    jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits = SPECIMENS[name][0]
        print(f"{name:8s} {a.shape[1]:3d}x{a.shape[0]:<3d} {bits:2d}-bit  "
              f"{digest(a)}  probe={probe(a, bits)}")
    for n in BANK_SIZES:
        a = bank_input(n)
        np.save(SYNTH / f"bank{n}.npy", a)
        print(f"bank{n:<4d} {n:3d}x{n:<3d} 32-bit  {digest(a)}")
    print(f"\n{len(SPECIMEN_ORDER)} specimens and {len(BANK_SIZES)} bank inputs "
          f"under {SYNTH}")
    return 0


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

    **The exit status is not the instrument** (`rank_filters_survey.measure`'s finding): the
    oracle catches a failed row into an `outcome=THREW` cell and keeps going, so a driver that
    trusted `subprocess.call` alone would go on to `--compare` against a truncated table and
    report the hole as a divergence. Every row of this table is `OK`, so `rows.threw` is
    required to be **zero** here — there is no arm of this class that throws on purpose.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`, so run from anywhere else it writes two files into that
    directory and leaves the committed reference untouched — a success that measured nothing.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    # One jar, because `jjs -cp "a;b"` dies with `Illegal char <:>` — Nashorn hands the whole
    # string to `Paths.get` rather than splitting on `File.pathSeparator`.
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
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this "
              "machine and not ij1 (#89) — the reference is not usable", file=sys.stderr)
        return 1
    if env.get("ij.instance") != "null":
        print("an ij.ImageJ was constructed, so this run is not the headless one the "
              "no-window claim rests on", file=sys.stderr)
        return 1
    if env.get("displayFilter.set") != "false":
        print("displayFilter was left set, so the run could have shown a window — the "
              "instrument's place in fiji-locks.md's *neither* bucket depends on it never "
              "being true", file=sys.stderr)
        return 1
    if env.get("rows.threw") != "0":
        print(f"{env.get('rows.threw')} rows threw; no arm of this class throws on purpose",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, all OK")
    return 0


def compare() -> int:
    """Diff PyFiji against the committed reference, row by row."""
    sys.path.insert(0, str(REPO / "src"))
    rows = read_reference()
    agree = disagree = refused = 0
    for row in rows:
        ours = DOORS[row["group"]](row)
        if ours.get("outcome") == "REFUSED":
            refused += 1
            print(f"{row['group']}/{row['specimen']}/{row['params']}/{row['arg']} "
                  f"REFUSED: {ours['note'][:110]}")
            continue
        for column in RESULT_COLUMNS:
            if column not in ours:
                continue
            if row[column] == str(ours[column]):
                agree += 1
            else:
                disagree += 1
                print(f"{row['group']}/{row['specimen']}/{row['params']}/{row['arg']}"
                      f"/{row['maxN']} {column}: ij1 {row[column]!r} != "
                      f"PyFiji {ours[column]!r}")
    cells = agree + disagree
    print(f"{len(rows)} rows, {cells} cells: {agree} agree, {disagree} disagree, "
          f"{refused} rows refused")
    return 1 if disagree else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build every specimen under build/ and list its digest")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/fft_filter_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the committed reference, row by row")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.path.insert(0, str(REPO / "src"))
    raise SystemExit(main())
