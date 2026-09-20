"""Diff PyFiji's one `ij.plugin.Stack_Statistics` row against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/stack_statistics_survey.py --write-synth
    .venv/Scripts/python.exe tools/stack_statistics_survey.py --measure
    .venv/Scripts/python.exe tools/stack_statistics_survey.py --compare

`--measure` runs `tools/stack_statistics_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** -- `docs/agents/measuring.md` §3, and
`tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag rather
than a command line in a comment for `convolver_survey`'s reason: an unattended agent cannot
type a `jjs` command line, and the same measurement behind a tool's flag can.

WHAT THE `limit` GROUP IS FOR
=============================
`Stack_Statistics.java:15` turns the `LIMIT` measurement bit on before it constructs a
`StackStatistics`, and `:17` turns it back off. All three methods behind that constructor read
the bit and spend it on a conjunction whose other half is `ip.isThreshold()`
(`StackStatistics.java:36`, `:168`, `:250`), so the bit on its own decides nothing. The group
drives all four corners of that conjunction on every specimen, which is the difference between
a table and a reading of three `if`s -- and it is the difference between PyFiji answering this
row and refusing it, because `image_statistics._limit_to_threshold` used to refuse on the bit.

NO `--check`
============
`tests/test_stack_statistics.py` reads the committed reference and makes the same comparison,
so the ratchet is a test rather than a flag here. `command_lister_survey`, `convolver_survey`
and `filters_survey` are the precedent for a survey with a `--measure` and no `check()`, and
the consequence is worth stating because it is easy to get backwards: a `tools/*.py` holding
the literal for that flag would join `check_sweep`'s population and move the running total in
`CLAUDE.md`. This one does not, and the total was read off the tool rather than off the
sentence.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent

SYNTH = REPO / "build" / "stack-statistics-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "stack-statistics-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "stack-statistics-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this tree
#: spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "stack_statistics_reference.js"

#: ij1's four `getBitDepth()` answers and the numpy dtype each specimen is built in.
#: 24 is RGB, which occupies 32 bits -- `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: `image_plus`'s type constants, by bit depth. Spelled as the numbers rather than imported
#: so that the recipe above this line can be read without the package on the path.
IMAGE_TYPE = {8: 0, 16: 1, 32: 2, 24: 4}

#: `(bits, slices, h, w, fills)`, a fill being `[z0, z1, y0, y1, x0, x1, value]` applied in
#: order over a zero background. **Mirrored literally in
#: `tools/stack_statistics_reference.js`**; `in_md5` is what says the two agree, and
#: `--compare` re-derives every digest before it diffs a single cell.
#:
#: `g8` and `g16` are the two specimens `docs/wayfinder/command-effects.tsv:192` recorded a
#: click against -- 64x64x17 8-bit and 96-wide 64-tall 16-slice 16-bit -- and the thresholds
#: below are that row's own. The rest are the arms: `f32` is the only one that reaches
#: `doCalculations`, `flat8`'s band selects nothing at all, `one8` has one slice, and `rgb`
#: cannot be thresholded because `ImageProcessor.setThreshold` returns at `:511-512` for a
#: `ColorProcessor`.
SPECIMENS = {
    "g8": (8, 17, 64, 64, [
        [0, 17, 0, 64, 0, 64, 10],
        [0, 17, 0, 32, 0, 32, 90],
        [0, 9, 32, 64, 32, 64, 200],
        [0, 17, 30, 34, 30, 34, 255],
        [5, 6, 10, 50, 10, 50, 51],
        [7, 8, 10, 50, 10, 50, 199],
        [2, 3, 20, 40, 20, 40, 128],
        [0, 1, 0, 1, 0, 1, 0]]),
    "g16": (16, 16, 64, 96, [
        [0, 16, 0, 64, 0, 96, 61000],
        [0, 16, 0, 32, 0, 48, 61259],
        [0, 8, 32, 64, 48, 96, 62009],
        [0, 16, 30, 34, 40, 44, 65535],
        [4, 5, 10, 50, 10, 50, 61600],
        [9, 10, 10, 50, 10, 50, 62500],
        [0, 1, 0, 1, 0, 1, 0]]),
    "f32": (32, 5, 16, 16, [
        [0, 5, 0, 16, 0, 16, 1.5],
        [0, 5, 0, 8, 0, 8, -1000.75],
        [0, 3, 8, 16, 8, 16, 1000000.5],
        [1, 2, 4, 5, 4, 5, 0.0],
        [2, 3, 6, 7, 6, 7, float("nan")],
        [3, 4, 6, 7, 6, 7, float("inf")]]),
    "rgb": (24, 4, 16, 16, [
        [0, 4, 0, 16, 0, 16, 0xFF204060],
        [0, 2, 0, 8, 0, 8, 0xFF80C0FF],
        [0, 4, 7, 9, 7, 9, 0xFFFFFFFF],
        [0, 1, 0, 1, 0, 1, 0xFF000000]]),
    "one8": (8, 1, 8, 8, [
        [0, 1, 0, 8, 0, 8, 30],
        [0, 1, 2, 5, 2, 5, 120],
        [0, 1, 7, 8, 7, 8, 240]]),
    "flat8": (8, 3, 8, 8, [
        [0, 3, 0, 8, 0, 8, 77]]),
    "hi16": (16, 3, 8, 8, [
        [0, 3, 0, 8, 0, 8, 60000],
        [0, 3, 2, 5, 2, 5, 60500],
        [0, 1, 7, 8, 7, 8, 61500]]),
}

SPECIMEN_ORDER = ("g8", "g16", "f32", "rgb", "one8", "flat8", "hi16")

#: `(lower, upper)` per specimen, inside that specimen's own value set.
THRESHOLDS = {
    "g8": (51, 199),
    "g16": (61259, 62009),
    "f32": (0.0, 1000.0),
    "rgb": (60, 200),
    "one8": (10, 100),
    "flat8": (0, 50),
    "hi16": (60000, 61000),
}

#: `(kind, x, y, w, h)`. `line` is the **non-area** selection `run:21-24` deletes; `oval` is
#: the non-rectangular area one that costs `run:32-37` a second whole pass over the stack.
ROIS = {
    "none": None,
    "rect": ("rect", 2, 1, 4, 5),
    "oval": ("oval", 2, 1, 4, 5),
    "line": ("line", 1, 1, 6, 6),
    "bigrect": ("rect", 32, 32, 16, 16),
    "bigoval": ("oval", 32, 32, 16, 16),
}

SMALL_ROIS = ("none", "rect", "oval", "line")
SPECIMEN_ROIS = {
    "g8": ("none", "rect", "oval", "line", "bigrect", "bigoval"),
    "g16": ("none", "rect", "oval", "line", "bigrect", "bigoval"),
    "f32": SMALL_ROIS,
    "rgb": SMALL_ROIS,
    "one8": SMALL_ROIS,
    "flat8": SMALL_ROIS,
    "hi16": SMALL_ROIS,
}


def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def build(name: str) -> np.ndarray:
    """The specimen `name`, as the `(nZ, H, W)` array `ImagePlus` takes for a z-stack."""
    bits, nz, h, w, fills = SPECIMENS[name]
    a = np.zeros((nz, h, w), dtype=DTYPE[bits])
    for z0, z1, y0, y1, x0, x1, value in fills:
        a[z0:z1, y0:y1, x0:x1] = value
    return a


def digest(a: np.ndarray) -> str:
    """MD5 of the pixel bytes, little-endian and in C order -- the oracle's `digestOf`.

    The oracle fills a `ByteBuffer` in `LITTLE_ENDIAN` slice by slice, so this is the same
    byte sequence: numpy is little-endian on this desktop and `(nZ, H, W)` in C order is
    slice-major.
    """
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def unescape(cell: str) -> str:
    """The reference writes `\\t` and `\\n` so a cell holding either stays one cell."""
    return cell.replace("\\n", "\n").replace("\\t", "\t")


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run --measure first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files: this is a **listing**, so that an edit to the recipe
    shows as a changed digest here before the `jjs` step runs.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        bits, nz, h, w, _fills = SPECIMENS[name]
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        print(f"{name:8s} {bits:2d}-bit {w}x{h}x{nz}  {digest(a)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


def measure() -> int:
    """Run the oracle under `jjs` and check the run measured ij1 rather than this machine.

    The preferences witness is #426's sharper form: a **key** that was not there before, and
    not the table's size, because a class can write its own defaults having read nothing. Any
    foreign key means the JVM found this desktop's `IJ_Prefs.txt` and the table is not usable.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.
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
    if env.get("prefs.foreign") != "-":
        print("the JVM read a preference key this run did not write, so it found this "
              f"machine's IJ_Prefs.txt (#89): {env.get('prefs.foreign')}", file=sys.stderr)
        return 1
    if env.get("ij.instance") != "false":
        print("an ImageJ instance exists, so the run was not the bare JVM this reference "
              "claims", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} cases OK, "
          f"{env.get('rows.threw')} threw, measurements={env.get('analyzer.measurements')}, "
          f"no preferences read, no ImageJ instance")
    return 0


# ---------------------------------------------------------------------------
# PyFiji's side
# ---------------------------------------------------------------------------

def _imp(name: str, roi_name: str, thr_on: bool, calibrated: bool = False):
    """The specimen as a PyFiji `ImagePlus`, with the selection and threshold applied.

    `set_threshold(..., NO_LUT_UPDATE)` is `ImageProcessor.setThreshold`'s first twelve lines
    and nothing else -- the painting arms refuse, and no caller here asks for one.
    """
    on_path()
    from pyfiji.ij1 import image_plus, roi as roi_module
    from pyfiji.ij1.image_processor import NO_LUT_UPDATE

    bits = SPECIMENS[name][0]
    imp = image_plus.ImagePlus(name, build(name), IMAGE_TYPE[bits])
    spec = ROIS[roi_name]
    if spec is not None:
        kind, x, y, w, h = spec
        if kind == "rect":
            imp.roi = roi_module.Roi(x, y, w, h)
        elif kind == "oval":
            imp.roi = roi_module.Roi(x, y, w, h, roi_module.OVAL)
        else:
            imp.roi = roi_module.Roi(x, y, w, h, roi_module.LINE)
    if calibrated:
        imp.calibration.pixel_width = 0.5
        imp.calibration.pixel_height = 0.25
        imp.calibration.pixel_depth = 2.0
        imp.calibration.set_unit("micron")
    if thr_on:
        lo, hi = THRESHOLDS[name]
        imp.set_threshold(lo, hi, NO_LUT_UPDATE)
    return imp


def _ints_digest(arr) -> str:
    """The oracle's `intsDigest`: MD5 of the bins as little-endian `int32`, then `:length`.

    `int32` and not `int64`, because ij1's `histogram` and `histogram16` are `int[]` -- the
    `long[]` accumulator is narrowed into them by `copyHistogram` and it is the narrowed
    array both sides digest.
    """
    if arr is None:
        return "null"
    a = np.asarray(arr)
    return (hashlib.md5(a.astype("<i4").tobytes()).hexdigest() + ":" + str(a.size))


def _stat_fields(st) -> dict[str, str]:
    """The scalars `statFields` records, as PyFiji spells them."""
    return {
        "longPixelCount": str(int(st.long_pixel_count)),
        "pixelCount": str(int(st.pixel_count)),
        "min": st.min,
        "max": st.max,
        "mean": st.mean,
        "stdDev": st.std_dev,
        "median": st.median,
        "mode": str(int(st.mode)),
        "dmode": st.dmode,
        "histMin": st.hist_min,
        "histMax": st.hist_max,
        "binSize": st.bin_size,
        "nBins": str(int(st.n_bins)),
        "maxCount": str(int(st.max_count)),
        "area": st.area,
        "stackStatistics": str(bool(st.stack_statistics)).lower(),
        "histogram.md5": _ints_digest(st.histogram),
        "histogram16.md5": _ints_digest(st.histogram16),
    }


def _stats_case(name: str, roi_name: str, thr_on: bool, limit_on: bool) -> dict[str, object]:
    """`new StackStatistics(imp)` under one measurement word, or the exception it raised."""
    on_path()
    from pyfiji.ij1 import analyzer, image_statistics
    from pyfiji.ij1.measurements import LIMIT

    imp = _imp(name, roi_name, thr_on)
    base = analyzer.get_measurements()
    analyzer.set_measurements((base | LIMIT) if limit_on else (base & ~LIMIT))
    try:
        st = image_statistics.stack_statistics(imp)
    except Exception as exc:                                  # noqa: BLE001
        return {"outcome": "THREW", "exception": f"{type(exc).__name__}: {exc}"}
    finally:
        analyzer.set_measurements(base)
    out: dict[str, object] = {"outcome": "OK"}
    out.update(_stat_fields(st))
    return out


def _row_case(name: str, roi_name: str, thr_on: bool, calibrated: bool) -> dict[str, object]:
    """`Stack_Statistics().run("")` end to end, and the columns it wrote."""
    on_path()
    from pyfiji.ij1 import analyzer, stack_statistics, window_manager

    imp = _imp(name, roi_name, thr_on, calibrated)
    base = analyzer.get_measurements()
    analyzer.set_measurements(base)
    analyzer.set_results_table(None)
    wm = window_manager.WindowManager
    wm.set_temp_current_image(imp)
    try:
        stack_statistics.Stack_Statistics().run("")
    except Exception as exc:                                  # noqa: BLE001
        return {"outcome": "THREW", "exception": f"{type(exc).__name__}: {exc}"}
    finally:
        wm.set_temp_current_image(None)
        analyzer.set_measurements(base)
    rt = analyzer.get_results_table()
    headings = rt.get_column_headings()
    out: dict[str, object] = {
        "outcome": "OK",
        "headings": headings,
        "counter": str(int(rt.size())),
        "roi.after": "null" if imp.roi is None else str(int(imp.roi.type)),
        "measurements.after": str(int(analyzer.get_measurements())),
    }
    for heading in headings.split("\t"):
        if heading in ("", " "):
            continue
        out["col." + heading] = rt.get_value(heading, 0)
    return out


def _voxels_case(name: str, roi_name: str) -> dict[str, object]:
    """`run:27-37`'s three denominators, as the arm and its terms."""
    on_path()
    from pyfiji.ij1 import analyzer, image_statistics
    from pyfiji.ij1.measurements import LIMIT
    from pyfiji.ij1.roi import RECTANGLE

    imp = _imp(name, roi_name, False)
    roi = imp.roi
    if roi is not None and not roi.is_area():
        arm = "deleted"
    elif roi is None:
        arm = "whole"
    elif roi.type == RECTANGLE:
        arm = "bounds"
    else:
        arm = "second-pass"
    out: dict[str, object] = {"outcome": "OK", "arm": arm,
                              "images": str(int(imp.stack_size()))}
    if arm == "second-pass":
        base = analyzer.get_measurements()
        analyzer.set_measurements(base & ~LIMIT)
        try:
            st2 = image_statistics.stack_statistics(imp)
        finally:
            analyzer.set_measurements(base)
        out["stackVoxels"] = float(st2.long_pixel_count)
    return out


def _roi_case(roi_name: str) -> dict[str, object]:
    """The selection itself, because it is an **input** to every other group.

    ij1 builds the line one from `Line(1, 1, 6, 6)`, whose coordinates span 5 pixels, and
    PyFiji builds it from a `Roi` given a 6x6 box — so the two recipes are different
    sentences that have to produce the same rectangle, and this group is the only thing that
    says they do. `Roi.setIntBounds:532-536` is the reason the span and the box differ:
    an open line takes the subpixel convention `floor(x + width + 1.5) - x`, which encloses
    both endpoints.

    `mask.on` grades `oval_mask.get_mask` against `OvalRoi.getMask()` at the same time, which
    is a second oracle for a function `image_statistics` now depends on.
    """
    on_path()
    from pyfiji.ij1 import plugin_filter_runner

    if ROIS[roi_name] is None:
        return {"outcome": "OK", "bounds": "null"}
    imp = _imp("g8", roi_name, False)
    roi = imp.roi
    x, y, w, h = roi.bounds_rect()
    mask = plugin_filter_runner.mask_of(imp)
    if mask is None:
        mask_cell = "null"
    else:
        a = np.asarray(mask)
        mask_cell = f"{int((a != 0).sum())}/{int(a.size)}"
    return {
        "outcome": "OK",
        "bounds": f"{x},{y},{w},{h}",
        "type": str(int(roi.type)),
        "isArea": str(bool(roi.is_area())).lower(),
        "mask.on": mask_cell,
    }


_CASES: dict[tuple, dict[str, object]] = {}


def case_answers(row: dict[str, str]) -> dict[str, object]:
    """PyFiji's whole answer for the case a reference row belongs to, computed once.

    Keyed by the five columns that identify a case, so the eighteen field rows of one
    `stats` case cost one `StackStatistics` rather than eighteen -- and, more importantly,
    so every field row of a case is read off **one** object. A per-row recomputation would
    let two fields of one case come from two different runs.
    """
    key = (row["group"], row["specimen"], row["roi"], row["thr"], row["limit"])
    if key in _CASES:
        return _CASES[key]
    group, name, roi_name = row["group"], row["specimen"], row["roi"]
    thr_on = row["thr"] == "band"
    if group == "limit" or group == "stats":
        answers = _stats_case(name, roi_name, thr_on, row["limit"] == "on")
    elif group == "row" or group == "calib":
        answers = _row_case(name, roi_name, thr_on, row["limit"] == "calibrated")
    elif group == "voxels":
        answers = _voxels_case(name, roi_name)
    elif group == "roi":
        answers = _roi_case(roi_name)
    else:
        raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")
    _CASES[key] = answers
    return answers


#: What a cell reads when PyFiji has no answer for a field the reference recorded.
MISSING = "<absent>"


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` parsed rather than matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips -- so the comparison is between 64-bit values and not between
    two languages' formatting. `NaN` compares equal to `NaN` here, because a statistic that
    is undefined on both sides is an agreement and `==` says otherwise.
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
    rows = read_reference()

    # The join, and it fails before a single answer is diffed: a recipe that no longer makes
    # the pixels the oracle measured would otherwise grade PyFiji against the wrong image and
    # report it as a transcription error.
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the recipe now makes {have}, the reference measured "
                  f"{'/'.join(sorted(want))} — the join is broken and the answers below "
                  f"would be diffed against the wrong pixels", file=sys.stderr)
            return 1

    counts: dict[str, int] = {}
    differ = []
    refused = 0
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        answers = case_answers(row)
        if answers["outcome"] != row["outcome"]:
            differ.append((row, f"outcome {answers['outcome']}"))
            if answers["outcome"] == "THREW":
                refused += 1
            continue
        got = answers.get(row["field"], MISSING)
        if not agrees(unescape(row["value"]), got):
            differ.append((row, got))
    print(f"{len(rows)} cells in {len(counts)} groups: "
          + ", ".join(f"{g} {n}" for g, n in sorted(counts.items())))
    for row, got in differ[:40]:
        print(f"  {row['group']}/{row['specimen']}/{row['roi']}/thr={row['thr']}"
              f"/limit={row['limit']}/{row['field']}: "
              f"ij1 {unescape(row['value'])!r} != pyfiji {got!r}")
    if len(differ) > 40:
        print(f"  ... and {len(differ) - 40} more")
    print(f"{len(differ)} differ ({refused} of them a refusal)" if differ else "all agreeing")
    return 1 if differ else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build every specimen under build/ and list its digest")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/stack_statistics_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the committed reference, cell by cell")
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
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    raise SystemExit(main())
