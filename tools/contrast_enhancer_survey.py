"""Compare PyFiji's `ij.plugin.ContrastEnhancer` row against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/contrast_enhancer_survey.py --write-synth
    .venv/Scripts/python.exe tools/contrast_enhancer_survey.py --measure
    .venv/Scripts/python.exe tools/contrast_enhancer_survey.py --compare

`--measure` is **ij1 measuring itself with no Fiji running** — it runs
`tools/contrast_enhancer_reference.js` under `jjs` with `ij-1.54p.jar` on the classpath,
which is `docs/agents/measuring.md` §3's instrument. It is a flag on this tool rather than
a command line in a comment for `image_math_survey.measure`'s reason: an unattended agent
cannot type a `jjs` command line, and the same measurement behind a tool's flag can.
**This takes neither lock** — nothing launches Fiji and nothing opens a window. The one arm
of the class that *would* open one, `equalize(imp)`'s 32-bit `IJ.showMessage`
(`ContrastEnhancer.java:254`), is the one arm the reference does not call;
`docs/wayfinder/contrast-enhancer-rows.md` §6 says what is transcribed from source instead.

**There is no `check()` here and that is deliberate.** `tools/check_sweep.py`'s population
is every `tools/*.py` carrying the flag as a quoted literal, and a survey whose whole job is
to diff a committed table against the port belongs to `--compare` and to
`tests/test_contrast_enhancer.py`, which asks the same question of the same file inside the
suite. `rank_filters_survey` and `find_maxima_survey` are the two precedents and neither
joins the sweep either; the running total in `CLAUDE.md:23` therefore does not move.

NOTHING IS OPENED, BECAUSE `ij.io.Opener` LOADS THE PREFERENCES
===============================================================

#89's rule. One preference would have decided cells here: `Analyzer`'s `measurements`
word, whose `LIMIT` bit is what makes all three `StackStatistics` methods restrict
themselves to a threshold (`StackStatistics.java:32`, `:164`, `:246`). Its field
initialiser is `Prefs.getInt("measurements", AREA+MEAN+MIN_MAX)`
(`Analyzer.java:40`), so a JVM that had loaded the team's `IJ_Prefs.txt` would have
measured the team's measurement word into every `stackstats` row without saying so.

So no file is opened, both sides build the specimens from the same **fill recipe**,
`in_md5` is the join, the env table records `analyzer.measurements` as a measured cell, and
`--compare` refuses a reference whose `prefs.loaded` is not `false`.

WHAT EACH SPECIMEN SEPARATES
============================

    flat8      8-bit, 8x8, all one value. `hmin == hmax`, so `if (hmax>hmin)`
               (`:135`) is false and **nothing at all happens** — not the `resetRoi`,
               not the `setMinAndMax`, not the table. The only specimen that says the
               guard is there rather than decorative.
    ramp8      8-bit, 16x16, every grey level exactly once. 256 pixels, so the
               threshold is 0 for every saturated below 0.79 and the stretch is a
               no-op — while `equalize` is at its most sensitive, because every
               `getWeightedValue` is 1 and `h<2` (`:334`) makes the square root
               unreachable.
    spike8     8-bit, 32x24 — **768 pixels, so `(int)(768*0.35/200)` is exactly 1**, and
               the specimen is built around that one. One pixel at 5, two at 9: the
               cumulative count after bin 5 is 1, which `found = count>threshold`
               (`:191`) rejects, and after bin 9 it is 3, which it accepts. `hmin` is
               **9**, and a transcription that wrote `>=` says 5.
    bimodal8   8-bit, 16x16, two levels of 128 pixels. `sqrt(128)` = 11.3137 against the
               classic 128 — the specimen that separates the square-root weighting from
               the textbook algorithm.
    narrow16   16-bit, 32x24, everything up at 60000. Two arms at once: `ShortStatistics`
               takes `getHistogram2()` (`ShortStatistics.java:37`, roi area 768 < 250000)
               whose array is `max+1` = 60041 rather than 65536, and
               `stretchHistogram`'s `histogram16!=null` arm (`:138-141`) throws the
               binning away and uses raw indices.
    wide16     16-bit, 16x16, 0 to 65535 in steps of 257. `binSize` is
               `(65535-0+1)/256` = **256** exactly, so the 256-bin `histogram` and the
               65536-bin `histogram16` disagree about every index and a transcription
               that reached for the wrong one is wrong everywhere rather than nowhere.
    f32        32-bit, 16x24, no integral values. `FloatStatistics`' `binSize` is
               `(histMax-histMin)/nBins` (`FloatStatistics.java:89`) — **no `+1`**,
               unlike every other type — so a transcription that reused the integer
               formula is out by 1/256 of the range on every row.
    nan32      32-bit, 8x12, carrying a chosen NaN payload, both infinities and a
               negative zero. NaN fails `v>=minThreshold` and both infinities fail
               `v<=maxThreshold` (`FloatStatistics.java:69`, `:101`), so three of the 96
               pixels are outside `pixelCount` *and* outside min/max, while `-0.0` is
               inside and equal to 0.
    rgb        24-bit, 16x24. `ColorStatistics` takes `ColorProcessor.getHistogram()`,
               which is the **weighted brightness** and not any one channel, and
               `getRawStatistics` then pins `histMin`/`histMax` at 0/255
               (`ImageStatistics.java:140-141`) whatever the pixels are. One pixel has
               alpha 0, which must survive a `normalize`.
    stk8       8-bit, 16x12, three slices that disagree — slice 2's minimum is above
               slice 1's maximum, so `sum8BitHistograms` and the per-slice arm cannot
               give the same answer.
    stk16      16-bit, 16x12, three slices. `sum16BitHistograms` (`:244`), the path that
               builds a 65536 `long[]`, a 256-bin `histogram` from it, and
               `histMin`/`histMax` from the **stack's** extremes rather than a slice's.
    stk32      32-bit, 16x12, three slices. `new StackStatistics(imp)` sends 32-bit
               through `doCalculations` (`:27`), a third whole method and the only one
               that reads `Analyzer.getMeasurements()`.

Every pixel is explicit arithmetic — no RNG. The specimens are not committed (they live
under `build/`, which is gitignored); `--compare` rebuilds them and checks each digest
against the `in_md5` the reference recorded.

ONE EXEMPTION, TWO COLUMNS, AND IT IS A RULE WITH A TEST
========================================================

`dmin`/`dmax`, and only where **ij1 is answering out of a cache PyFiji does not have.**

`ShortProcessor` and `FloatProcessor` scan their pixels once in the constructor and set
`minMaxSet`; `getMin()` then never rescans (`ShortProcessor.java:248-251`). `setMinAndMax`
additionally sets `fixedScale`, and `findMinAndMax` returns early on it (`:71-72`) — and
`ImageStack.getProcessor(n)` calls `setMinAndMax` with the stack's stored range on every
fresh processor. So by the time `ContrastEnhancer` writes a pixel, the range is frozen:
`applyTable`'s trailing `findMinAndMax()` (`:476`) is suppressed, and a 16-bit image
normalised into 0..65535 still reports 60000..60040.

PyFiji's `Plane` carries no such cache. `dmin`/`dmax` are `None` until something sets them
and `range()` scans the pixels it has (`image_processor.py:95-116`), so the same image
reports 0..65535. **That is a divergence in the range model and not in this class** — it is
one type wider than the one `rank_filters_survey` recorded for the same reason
(`FloatProcessor`'s cache, its `RESULT_COLUMNS` note), and it is written up in
`docs/wayfinder/contrast-enhancer-rows.md` §5.

`rank_filters_survey` answered it by not diffing the two columns at all. This one keeps
them and narrows the exemption to a **checkable** condition: it fires only where ij1's
cell equals the range a fresh processor would have cached, which `_input_range` derives
from the specimen recipe. A wrong `hmin`/`hmax` puts something else in the cell and the
exemption does not apply, so the 161 cells it covers are exactly the cells where ij1
declined to look at the pixels — and the 385 where it did look are compared exactly.

`mean` and `stdDev` are compared **exactly**, with no tolerance, and the specimens are why:
every fill value is a dyadic rational with a small exponent (steps of 0.25, 0.5, 1.5, 2.5,
257), so every partial sum is exactly representable and ij1's sequential accumulation and
numpy's pairwise one cannot diverge. That is a property of the recipe rather than of the
arithmetic, and it is the reason the steps are those numbers and not 0.1.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import math
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "contrast-enhancer-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "contrast-enhancer-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "contrast-enhancer-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "contrast_enhancer_reference.js"

#: `image_plus.DTYPE`'s inverse, by bit depth. Spelled here rather than imported so that
#: `--write-synth` runs without `src/` on the path.
_DTYPE = {8: np.uint8, 16: np.uint16, 24: np.uint32, 32: np.float32}

#: The specimens, as `{bits, h, w, slices}` where `slices` is a list of per-slice fill
#: lists — so a stack and a single plane are one shape and the stack groups need no second
#: recipe. A fill is `(y0, y1, x0, x1, value)` over the half-open box, applied in order,
#: and the first fill of every slice covers the whole plane.
#:
#: A value written as `("bits", n)` is a **float32 bit pattern**, which is the only way to
#: put a chosen NaN payload, an infinity or a negative zero in a specimen and have both
#: languages agree on it. `("ramp", a, d)` is `a + d*k` for the k-th pixel of the box in
#: row-major order.
#:
#: **The same list is in `tools/contrast_enhancer_reference.js`**, and `in_md5` is what
#: says so.
SPECIMENS: dict[str, dict] = {
    "flat8": {"bits": 8, "h": 8, "w": 8, "slices": [
        [(0, 8, 0, 8, 100)]]},
    "ramp8": {"bits": 8, "h": 16, "w": 16, "slices": [
        [(0, 16, 0, 16, ("ramp", 0, 1))]]},
    "spike8": {"bits": 8, "h": 24, "w": 32, "slices": [
        [(0, 24, 0, 32, 40), (0, 24, 16, 32, 200), (3, 4, 5, 6, 5),
         (7, 8, 5, 7, 9), (23, 24, 31, 32, 255)]]},
    "bimodal8": {"bits": 8, "h": 16, "w": 16, "slices": [
        [(0, 16, 0, 16, 20), (0, 16, 8, 16, 220)]]},
    "narrow16": {"bits": 16, "h": 24, "w": 32, "slices": [
        [(0, 24, 0, 32, 60000), (0, 24, 16, 32, 60040), (3, 4, 5, 6, 60005),
         (7, 8, 5, 7, 60009)]]},
    "wide16": {"bits": 16, "h": 16, "w": 16, "slices": [
        [(0, 16, 0, 16, ("ramp", 0, 257))]]},
    "f32": {"bits": 32, "h": 16, "w": 24, "slices": [
        [(0, 16, 0, 24, ("ramp", -12.5, 2.5)), (8, 9, 4, 5, -1000.75),
         (2, 3, 20, 21, 1000000.5)]]},
    "nan32": {"bits": 32, "h": 8, "w": 12, "slices": [
        [(0, 8, 0, 12, ("ramp", 1.0, 0.25)), (3, 4, 4, 5, ("bits", 0x7FC0DEAD)),
         (3, 4, 7, 8, ("bits", 0x7F800000)), (5, 6, 2, 3, ("bits", 0xFF800000)),
         (0, 1, 11, 12, ("bits", 0x80000000))]]},
    "rgb": {"bits": 24, "h": 16, "w": 24, "slices": [
        [(0, 16, 0, 24, 0xFF204080), (0, 16, 12, 24, 0xFFC0F010),
         (4, 5, 3, 4, 0xFFFFFFFF), (0, 1, 0, 1, 0x00000000),
         (9, 11, 1, 5, 0xFF808080)]]},
    "stk8": {"bits": 8, "h": 12, "w": 16, "slices": [
        [(0, 12, 0, 16, 30), (0, 12, 8, 16, 90), (2, 3, 1, 2, 10)],
        [(0, 12, 0, 16, 150), (0, 12, 8, 16, 200), (5, 6, 3, 4, 255)],
        [(0, 12, 0, 16, ("ramp", 0, 1))]]},
    "stk16": {"bits": 16, "h": 12, "w": 16, "slices": [
        [(0, 12, 0, 16, 1000), (0, 12, 8, 16, 1200), (2, 3, 1, 2, 40)],
        [(0, 12, 0, 16, 30000), (0, 12, 8, 16, 30500)],
        [(0, 12, 0, 16, ("ramp", 0, 300))]]},
    "stk32": {"bits": 32, "h": 12, "w": 16, "slices": [
        [(0, 12, 0, 16, ("ramp", 0.5, 0.5))],
        [(0, 12, 0, 16, ("ramp", -50.25, 1.5))],
        [(0, 12, 0, 16, 7.25), (4, 5, 4, 5, 900.125)]]},
}

SPECIMEN_ORDER = ["flat8", "ramp8", "spike8", "bimodal8", "narrow16", "wide16",
                  "f32", "nan32", "rgb", "stk8", "stk16", "stk32"]

#: The result columns `--compare` diffs. The key columns (`group`, `specimen`, `door`,
#: `sat`, `flags`, `roi`, the shape) select the measurement and are echoed rather than
#: recomputed; `in_md5` is checked separately because it is the join and not a result.
#:
#: **`sranges` is recorded and not diffed, and the reason is in the reference itself.**
#: All 24 `stack` rows report the *same* pair for every slice, so the column carries no
#: per-slice information at all — ij1's `ImageStack.getProcessor(n)` re-imposes the stack's
#: one stored range on each fresh processor, so the per-slice ranges the `processStack` loop
#: sets are discarded on the next read. PyFiji reaches the same answer by a different route
#: (`image_stack.Stack` carries one `dmin`/`dmax` taken from the image) and disagrees about
#: *when*: `stack_of` caches deliberately (`image_stack.py:632-634`), so a row that computed
#: a stack histogram built the `Stack` before the stretch and one that did not built it
#: after. That makes the cell a function of call order rather than of the row, and two of
#: the 24 rows show it. `dmin`/`dmax` off `imp.processor()` is the same reading without the
#: artefact and is diffed.
RESULT_COLUMNS = ("outcome", "out_md5", "stack_md5", "dmin", "dmax",
                  "pixelcount", "smin", "smax", "mean", "stddev", "mode", "dmode",
                  "histmin", "histmax", "binsize", "nbins", "hist_md5", "hist_nz",
                  "hist_head", "hist16_md5", "hist16_len", "hist16_nz", "hmin", "hmax",
                  "nflag", "roiafter", "statics")

#: The columns compared as numbers rather than as text, because two languages print a
#: `double` two ways: Nashorn goes through a JS number, so a Java `255.0` arrives as `255`
#: and a `1e21` as `1e+21`, while `Infinity` is its spelling of `inf`.
_NUMERIC = ("dmin", "dmax", "smin", "smax", "mean", "stddev", "dmode",
            "histmin", "histmax", "binsize")

#: The one exemption, and it is a **rule with a test** rather than a list of rows —
#: `gaussian_blur_survey`'s `PAYLOAD_RULE` shape, and the module docstring's last section
#: argues why this divergence exists at all.
#:
#: It fires only where ij1's cell is the range its processor **cached before the pixels
#: moved**, which is checkable: `_input_range` below is that value, derived from the
#: specimen recipe. So the rule cannot hide a wrong stretch — a wrong `hmin`/`hmax` would
#: put something else in the cell and the exemption would not apply — and it exempts
#: exactly the 161 cells where ij1 is answering out of a cache PyFiji's frozen `Plane` does
#: not have.
CACHE_RULE = ("dmin/dmax where ij1 is reporting the range its processor cached before the "
              "pixels moved (docs/wayfinder/contrast-enhancer-rows.md §5)")
CACHE_COLUMNS = ("dmin", "dmax")


# --------------------------------------------------------------------- specimens
def _fill_value(v):
    """One recipe value. `("bits", n)` is a float32 bit pattern; anything else is itself."""
    if isinstance(v, tuple) and v[0] == "bits":
        return struct.unpack("<f", struct.pack("<I", v[1]))[0]
    return v


def build_slice(name: str, si: int) -> np.ndarray:
    """One slice of a specimen, from the recipe. The same arithmetic as the oracle's."""
    s = SPECIMENS[name]
    a = np.zeros((s["h"], s["w"]), dtype=np.float64)
    for (y0, y1, x0, x1, v) in s["slices"][si]:
        if isinstance(v, tuple) and v[0] == "ramp":
            n = (y1 - y0) * (x1 - x0)
            box = v[1] + v[2] * np.arange(n, dtype=np.float64)
            a[y0:y1, x0:x1] = box.reshape(y1 - y0, x1 - x0)
        else:
            a[y0:y1, x0:x1] = _fill_value(v)
    return a.astype(_DTYPE[s["bits"]])


def build(name: str) -> np.ndarray:
    """Every slice of a specimen, stacked — shape `(slices, h, w)`."""
    s = SPECIMENS[name]
    return np.stack([build_slice(name, si) for si in range(len(s["slices"]))])


def digest(a) -> str:
    """MD5 over the little-endian C-order bytes, which is what the oracle digests."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def in_digest(name: str) -> str:
    """The `in_md5` the reference recorded: the whole stack for a stack, slice 1 alone
    for a single plane. The oracle's `base()` makes the same choice."""
    stack = build(name)
    return digest(stack if stack.shape[0] > 1 else stack[0])


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files: this is a **listing**, so that an edit to the
    recipe shows as a changed digest here before the `jjs` step runs and before
    `--compare` has anything to disagree with.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        s = SPECIMENS[name]
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        print(f"{name:9s} {s['w']}x{s['h']}x{a.shape[0]} {s['bits']:2d}-bit "
              f"{in_digest(name)}")
    print(f"wrote {len(SPECIMEN_ORDER)} specimens to {SYNTH}")
    return 0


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

    **The exit status is not the instrument.** `rank_filters_survey.measure`'s finding, and
    it holds here: the oracle catches a failed row into an `outcome=THREW` cell and keeps
    going, so a driver that trusted `subprocess.call` alone would go on to `--compare`
    against a truncated table and report the hole as a divergence. `rows.threw` is the tell.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`, so run from anywhere else it writes two files into
    that directory and leaves the committed reference untouched — a success that measured
    nothing.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    # One jar, because `jjs -cp "a;b"` dies with `Illegal char <:>` — Nashorn hands the
    # whole string to `Paths.get` rather than splitting on `File.pathSeparator`.
    # `docs/agents/measuring.md:572-582`.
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
        print(f"the oracle recorded {env.get('rows.threw')} THREW rows; "
              f"see the `note` column of {REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this "
              "machine and not ij1 (#89) — the reference is not usable", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"measurements={env.get('analyzer.measurements')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def _js(x) -> str:
    """A number, spelled the way Nashorn spelled it — **JavaScript's** way, not Java's.

    `tests/test_readers.py`'s `_js`, and `measuring.md:107-112` is why it exists: a Java
    `double` concatenated into a JS string goes through a JS number first, so an integral
    value prints with no decimal point at all. `same_cell` parses both sides through
    `float` for the numeric columns, so this only has to be *a* faithful spelling; it
    matters for the columns compared as text.
    """
    if x is None:
        return "-"
    if isinstance(x, (bool, np.bool_)):
        return "true" if x else "false"
    x = float(x)
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    return str(int(x)) if x == int(x) else repr(x)


def _int(x) -> str:
    return "-" if x is None else str(int(x))


def _hist_cells(out: dict, st) -> None:
    """The statistics cells, in the oracle's own spelling. Mirrors `statCells`."""
    out["pixelcount"] = _int(st.pixel_count)
    out["smin"] = _js(st.min)
    out["smax"] = _js(st.max)
    out["mean"] = _js(st.mean)
    out["stddev"] = _js(st.std_dev)
    out["mode"] = _int(st.mode)
    out["dmode"] = _js(st.dmode)
    out["histmin"] = _js(st.hist_min)
    out["histmax"] = _js(st.hist_max)
    out["binsize"] = _js(st.bin_size)
    out["nbins"] = _int(st.n_bins)
    out["hist_md5"] = _hist_digest(st.histogram)
    out["hist_nz"] = _hist_nonzero(st.histogram)
    out["hist_head"] = _hist_head(st.histogram)
    out["hist16_md5"] = _hist_digest(st.histogram16)
    out["hist16_len"] = "-" if st.histogram16 is None else str(len(st.histogram16))
    out["hist16_nz"] = _hist_nonzero(st.histogram16)


def _hist_digest(h) -> str:
    return "-" if h is None else digest(np.asarray(h, dtype=np.int32))


def _hist_nonzero(h) -> str:
    return "-" if h is None else str(int(np.count_nonzero(np.asarray(h))))


def _hist_head(h) -> str:
    if h is None:
        return "-"
    h = np.asarray(h)
    nz = np.nonzero(h)[0][:8]
    return "|".join(f"{int(i)}:{int(h[i])}" for i in nz) if nz.size else "-"


def _image(name: str):
    """A fresh `ImagePlus` over a fresh copy of the specimen, one slice or three.

    `ImagePlus.from_array` on a `(slices, h, w)` array is PyFiji's `new ImagePlus(title,
    stack)`; the copy matters because every door here mutates the pixels or the range.
    """
    from pyfiji.ij1 import image_plus

    return image_plus.ImagePlus.from_array(name, np.array(build(name), copy=True))


def _plane_of(name: str):
    """Slice 1 of a specimen as a detached `Plane` — the processor doors' argument."""
    return _image(name).processor()


def _stack_digest(imp, bits: int) -> str:
    from pyfiji.ij1 import image_stack

    stack = image_stack.stack_of(imp)
    h = hashlib.md5()
    for i in range(1, stack.size() + 1):
        h.update(np.ascontiguousarray(stack.get_pixels(i)).tobytes())
    return h.hexdigest()


def _slice_ranges(imp) -> str:
    from pyfiji.ij1 import image_stack

    stack = image_stack.stack_of(imp)
    out = []
    for i in range(1, stack.size() + 1):
        lo, hi = stack.get_processor(i).range()
        out.append(f"{_js(lo)},{_js(hi)}")
    return "|".join(out)


def _roi_of(row: dict):
    """The reference's `roi` cell as `(x, y, w, h)`, or `None`."""
    cell = row.get("roi", "-")
    if cell in ("", "-"):
        return None
    return tuple(int(v) for v in cell.split(","))


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    A row PyFiji refuses comes back as `outcome=REFUSED` with the refusal in `note`;
    `--compare` counts those under the note rather than diffing them, which is how a named
    absence stays visible instead of turning into a divergence.
    """
    from pyfiji.ij1 import contrast_enhancer as ce
    from pyfiji.ij1 import image_statistics, measurements

    door = row["door"]
    name = row["specimen"]
    out: dict[str, str] = {"outcome": "OK"}
    try:
        if door == "statics":
            # One string, compared as text — so the two class statics, the constant and
            # every field initialiser of a fresh instance are one assertion, and a
            # transcription that invented a different default fails it by name.
            enhancer = ce.ContrastEnhancer()
            out["statics"] = (
                f"defaultSaturated={_js(ce.DEFAULT_SATURATED)}"
                f" gSaturated={_js(ce.g_saturated())}"
                f" gEqualize={_js(ce.g_equalize())}"
                f" saturated={_js(enhancer.saturated)}"
                f" stackSize={enhancer.stack_size}"
                f" updateSelectionOnly={_js(enhancer.update_selection_only)}"
                f" classic={_js(enhancer.classic_equalization)}"
                f" processStack={_js(enhancer.process_stack)}"
                f" useStackHistogram={_js(enhancer.use_stack_histogram)}"
                f" equalize={_js(enhancer.equalize_flag)}")
            return out

        rect = _roi_of(row)
        bits = SPECIMENS[name]["bits"]

        if door == "getStatistics":
            plane = _plane_of(name)
            st = image_statistics.get_statistics(plane, measurements.MIN_MAX, None,
                                                 rect=rect)
            _hist_cells(out, st)
            return out

        if door == "getMinAndMax":
            plane = _plane_of(name)
            st = image_statistics.get_statistics(plane, measurements.MIN_MAX, None)
            _hist_cells(out, st)
            hmin, hmax = ce.ContrastEnhancer().get_min_and_max(
                plane, float(row["sat"]), st)
            out["hmin"] = str(hmin)
            out["hmax"] = str(hmax)
            return out

        if door == "StackStatistics":
            imp = _image(name)
            st = image_statistics.stack_statistics(imp)
            _hist_cells(out, st)
            return out

        if door == "stretchHistogram":
            imp = _image(name)
            enhancer = ce.ContrastEnhancer()
            flags = row.get("flags", "-")
            if "normalize" in flags and "processStack" not in flags:
                enhancer.set_normalize(True)
            if "processStack" in flags:
                enhancer.set_process_stack(True)
            if "useStackHistogram" in flags:
                enhancer.set_use_stack_histogram(True)
            if row["group"] == "stack":
                # `setProcessStack` writes `normalize` as well, which is the finding this
                # cell carries — not an echo of the flags that selected the row.
                out["nflag"] = _js(enhancer.normalize)
            enhancer.stretch_histogram(imp, float(row["sat"]))
            lo, hi = imp.processor().range()
            out["out_md5"] = digest(imp.plane())
            out["stack_md5"] = _stack_digest(imp, bits)
            out["dmin"] = _js(lo)
            out["dmax"] = _js(hi)
            out["sranges"] = _slice_ranges(imp)
            return out

        if door == "stretchHistogramIp":
            plane = _plane_of(name)
            plane = ce.ContrastEnhancer().stretch_histogram_ip(plane, float(row["sat"]))
            lo, hi = plane.range()
            out["out_md5"] = digest(plane.pixels)
            out["dmin"] = _js(lo)
            out["dmax"] = _js(hi)
            return out

        if door == "stretchHistogram3":
            plane = _plane_of(name)
            st = image_statistics.get_statistics(plane, measurements.MIN_MAX, None,
                                                 rect=rect)
            _hist_cells(out, st)
            enhancer = ce.ContrastEnhancer()
            enhancer.update_selection_only = "updateSelectionOnly" in row["flags"]
            enhancer.normalize = "normalize" in row["flags"]
            plane, roi_after = enhancer.stretch_histogram_stats(
                plane, float(row["sat"]), st, rect=rect)
            lo, hi = plane.range()
            out["out_md5"] = digest(plane.pixels)
            out["dmin"] = _js(lo)
            out["dmax"] = _js(hi)
            out["roiafter"] = ",".join(str(v) for v in roi_after)
            return out

        if door in ("normalize", "normalizeFloat"):
            plane = _plane_of(name)
            lo_hi = row["flags"].split("..")
            minimum, maximum = float(lo_hi[0]), float(lo_hi[1])
            enhancer = ce.ContrastEnhancer()
            if door == "normalize":
                plane = enhancer.normalize_plane(plane, minimum, maximum)
            else:
                plane = enhancer.normalize_float(plane, minimum, maximum)
            lo, hi = plane.range()
            out["out_md5"] = digest(plane.pixels)
            out["dmin"] = _js(lo)
            out["dmax"] = _js(hi)
            return out

        if door == "equalizeImp":
            imp = _image(name)
            enhancer = ce.ContrastEnhancer()
            flags = row.get("flags", "-")
            if "processStack" in flags:
                enhancer.set_process_stack(True)
            if "useStackHistogram" in flags:
                enhancer.set_use_stack_histogram(True)
            enhancer.equalize(imp)
            lo, hi = imp.processor().range()
            out["out_md5"] = digest(imp.plane())
            out["stack_md5"] = _stack_digest(imp, bits)
            out["dmin"] = _js(lo)
            out["dmax"] = _js(hi)
            out["sranges"] = _slice_ranges(imp)
            return out

        if door == "equalizeIp":
            plane = _plane_of(name)
            plane = ce.ContrastEnhancer().equalize_ip(plane)
            lo, hi = plane.range()
            out["out_md5"] = digest(plane.pixels)
            out["dmin"] = _js(lo)
            out["dmax"] = _js(hi)
            return out

        if door == "equalizeHist":
            plane = _plane_of(name)
            enhancer = ce.ContrastEnhancer()
            enhancer.classic_equalization = row["flags"] == "classic"
            hist = image_statistics.get_histogram(plane)
            plane = enhancer.equalize_histogram(plane, hist)
            lo, hi = plane.range()
            out["out_md5"] = digest(plane.pixels)
            out["dmin"] = _js(lo)
            out["dmax"] = _js(hi)
            return out

        return {"outcome": "NO DOOR", "note": f"the survey has no door for {door!r}"}
    except NotImplementedError as exc:
        return {"outcome": "REFUSED", "note": str(exc)}


# --------------------------------------------------------------------- comparison
def _floats(cell: str):
    """One numeric cell as a float, in either language's spelling, or `None`."""
    try:
        return float(cell.replace("Infinity", "inf"))
    except ValueError:
        return None


def _input_range(name: str) -> tuple[float, float]:
    """The range a fresh ij1 processor caches at construction — its own pixel extremes.

    Three rules, one per pixel type, and they are the four `getMin()`/`getMax()` overrides
    `image_processor.Plane.range` already carries:

      * 8-bit and RGB: `int min=0, max=255` field initialisers with no scan behind them
        (`ByteProcessor.java:20`, `ColorProcessor.java:18`), so the cache and the derived
        answer are the same pair and `CACHE_RULE` never has to fire.
      * 16-bit: `findMinAndMax` over the raw pixels (`ShortProcessor.java:70-87`), called
        from the constructor.
      * 32-bit: the same, **skipping NaN and keeping both infinities**
        (`FloatProcessor.java:92-115`) — which is why `nan32` after a normalize reports
        `-Infinity`/`Infinity` rather than 0 and 1.

    Slice 1 only, because that is the plane a fresh `ImagePlus`'s processor holds.
    """
    bits = SPECIMENS[name]["bits"]
    if bits in (8, 24):
        return 0.0, 255.0
    a = build(name)[0]
    if bits == 16:
        return float(a.min()), float(a.max())
    finite = a[~np.isnan(a)]
    return float(finite.min()), float(finite.max())


def same_cell(column: str, theirs: str, ours: str, row=None) -> bool:
    """One cell, compared the way the column deserves.

    The numeric columns are doubles printed by two languages and compared as numbers, with
    NaN equal to NaN; everything else is a digest, a count or a label and is compared as
    text. `dmin`/`dmax` get `CACHE_RULE` when `row` is given, and only where ij1's value is
    the pre-write cached range `_input_range` derives.
    """
    if theirs == ours:
        return True
    if column in _NUMERIC:
        a, b = _floats(theirs), _floats(ours)
        if a is None or b is None:
            return False
        if a != a and b != b:                       # NaN == NaN, for this purpose
            return True
        if a == b:
            return True
        if (row is not None and column in CACHE_COLUMNS
                and row["specimen"] in SPECIMENS):
            lo, hi = _input_range(row["specimen"])
            return a == (lo if column == "dmin" else hi)
        return False
    return False


def divergences(rows) -> list[str]:
    """Every cell where PyFiji and the reference disagree, as printable text.

    The same walk `--compare` makes, minus the printing — so `tests/test_contrast_enhancer.py`
    and this tool cannot drift into asking different questions of the same table.
    """
    bad: list[str] = []
    for r in rows:
        if r["outcome"] == "THREW":
            continue
        ours = pyfiji_row(r)
        if ours["outcome"] != "OK":
            continue
        for column in RESULT_COLUMNS:
            theirs = r.get(column, "-")
            mine = ours.get(column, "-")
            if theirs in ("", "-") and mine in ("", "-", None):
                continue
            if mine is None:
                mine = "-"
            if same_cell(column, theirs, mine, r):
                continue
            bad.append(f"{r['group']}/{r['specimen']}/{r['door']}"
                       f"/sat={r.get('sat')}/flags={r.get('flags')}: "
                       f"{column} {theirs!r} != {mine!r}")
    return bad


def refusals(rows) -> collections.Counter:
    """What PyFiji refused, counted by the sentence it refused with."""
    notes: collections.Counter = collections.Counter()
    for r in rows:
        if r["outcome"] == "THREW":
            notes[f"the reference itself threw: {r['note'][:70]}"] += 1
            continue
        ours = pyfiji_row(r)
        if ours["outcome"] != "OK":
            notes[f"{ours['outcome']}: {ours.get('note', '')[:100]}"] += 1
    return notes


def compare() -> int:
    sys.path.insert(0, str(REPO / "src"))
    rows = read_reference()
    env = read_env()
    if env.get("prefs.loaded") != "false":
        raise SystemExit("the reference was measured by a JVM that had loaded this "
                         "machine's preferences (#89) — re-run --measure")

    # The recipe join, first and on its own: a drift in either builder has to fail here
    # rather than downstream as a wall of divergences in a digest column.
    seen: dict[str, str] = {}
    for r in rows:
        if r["specimen"] in SPECIMENS and r["in_md5"] not in ("", "-"):
            seen.setdefault(r["specimen"], r["in_md5"])
    for name, theirs in sorted(seen.items()):
        ours = in_digest(name)
        if ours != theirs:
            raise SystemExit(f"specimen digest disagrees with the reference for {name}: "
                             f"{ours} here, {theirs} there — re-run both steps")

    bad = divergences(rows)
    notes = refusals(rows)
    groups: collections.Counter = collections.Counter()
    for r in rows:
        groups[r["group"]] += 1
    for line in bad[:40]:
        print(line)
    for note, n in sorted(notes.items()):
        print(f"{n:4d}  {note}")
    for group, n in sorted(groups.items()):
        print(f"{n:4d}  {group} reference rows")
    print(f"{len(rows)} reference rows, {len(bad)} divergence(s), "
          f"exemption `{CACHE_RULE}`")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build every specimen under build/ and list its digest")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/contrast_enhancer_reference.js under jjs")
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
    raise SystemExit(main())
