"""Compare PyFiji's ten `ij.plugin.filter.RankFilters` rows against ij1's own answer.

Three commands, in this order:

    .venv/Scripts/python.exe tools/rank_filters_survey.py --write-synth
    .venv/Scripts/python.exe tools/rank_filters_survey.py --measure
    .venv/Scripts/python.exe tools/rank_filters_survey.py --compare

`--measure` is **ij1 measuring itself with no Fiji running** — it runs
`tools/rank_filters_reference.js` under `jjs` with `ij-1.54p.jar` on the classpath,
which is `docs/agents/measuring.md` §3's instrument. It is a flag on this tool rather
than a command line in a comment for `image_math_survey.measure`'s reason: an
unattended agent cannot type a `jjs` command line, and the same measurement behind a
tool's flag can. **This takes neither lock** — `tools/fiji_locks.py --census` puts
`tools/rank_filters_reference.js` in *neither*: nothing launches Fiji and nothing opens
a window. The two arms of `RankFilters` that *would* open one, `showMasks()` and the
`IJ.error` in `setup`'s `nan` and else arms, are the two the reference does not call;
`docs/wayfinder/rank-filters.md` §1 says what is transcribed from source instead.

NOTHING IS OPENED, BECAUSE `ij.io.Opener` LOADS THE PREFERENCES
===============================================================

#89's rule, and it bites harder here than it did for the blur. `RankFilters` reads
**two** preferences at field-initialisation time — `Prefs.getThreads()` (`:52`) and
`Prefs.get("bs.background", true)` (`:35`) — so a run that had loaded the team's
`IJ_Prefs.txt` would have measured the team's thread count and the team's background
polarity without saying so. Both sides therefore build the specimens from the same
**fill recipe** and `in_md5` is the join; the env table records `prefs.ijPrefsSize`
before and after, and `--compare` refuses a reference whose `prefs.loaded` is not
`false`.

WHAT EACH SPECIMEN SEPARATES
============================

    plain8    8-bit, 24x16 (non-square, so an x/y swap shows). A hard vertical edge at
              x=8, an interior impulse, both corners. The corner is where the
              out-of-image rule — *"set to the value of the nearest edge pixel"*
              (`RankFilters.java:370-372`) — gives one pixel the most weight in the
              kernel, so a wrong `padLeft`/`padRight` shows here first.
    tiny8     8-bit, **5x3**. Smaller than the kernel at every radius above 1: the
              cache is then almost entirely padding, `readLineToCacheOrPad`'s
              `y >= height` arm (`:615-616`) runs for most lines, and `numThreads` is
              clamped to `roi.height` = 3 (`:324`).
    flat8     8-bit, 8x8, **all one value**. The median's third arm: with every
              neighbour equal to the guess, `nAbove` and `nBelow` are both 0 and
              `getMedian` returns `guess` unchanged (`:750-751`) without ever calling
              `findNthLowestNumber`. Also the one specimen where min == max, so the
              incremental max never has to fall back.
    inv8      8-bit, 16x12, **with an inverted LUT**. The only specimen that can move
              `isInvertedLut()` (`ImageProcessor.java:299-318`), which is the whole of
              the sign for top-hat (`:257-261`) and half of it for outliers (`:255`).
              A grey ramp and its reverse are the same pixels, so `invlut` is a column
              of its own rather than something `in_md5` could carry.
    imp16     16-bit, 24x16, half of it at **65535**. `writeLineToPixels` masks with
              `&0xffff` and does **no** clamping (`:646-647, :656`), so a mean that
              rounds above the ceiling wraps to 0 rather than sticking — this is the
              specimen that says so.
    f32       32-bit float, 16x24 — plain8's shape transposed, which catches a
              width/height swap. Spans -1000 to 1e6.
    wide32    32-bit float, 16x12, with 1e7 beside 1.0. Built to be the specimen a
              *recomputing* implementation fails — `getAreaSums` runs once per line and
              `addSideSums` carries the sum along x (`:544-545, :560-561`), so the mean
              at x is a sum that has had 1e7-sized terms added and subtracted from it —
              and **it is not**: 1e7 and 1.0 are both exact and the terms cancel exactly.
              `f32` is, because it carries 0.1 and 0.25 beside 1e6 and a tenth added to a
              million does not come back. Kept, and the miss written down, in
              `docs/wayfinder/rank-filters.md` §4. Variance is where the arithmetic is
              worst either way: `sums[1] - sums[0]*sums[0]/kNPoints` (`:570`) is the
              cancelling form, and `:572`'s `if (value < 0) value = 0` exists because of
              it.
    nan32     32-bit float, 12x8, carrying `0x7fc0dead`, both infinities and a negative
              zero. Three separate arms: `sums[0]` going NaN forces a full recalculation
              for the rest of the line (`:562-563`), the median's guess is NaN-checked
              at `:533` and `:577`, and `getNaNAwareMedian` shrinks `kNPoints` per NaN
              and returns NaN only when the whole neighbourhood is (`:757-783`).
    rgb       24-bit RGB, 24x16. Three channels through the same filter, packed back
              through a `resetMask` (`:660`) — so one pixel has **alpha 0**, which must
              survive untouched, and the channel loop at `:271` must run in ij1's order.

Every pixel is explicit arithmetic — no RNG. The specimens are not committed (they live
under `build/`, which is gitignored); `--compare` rebuilds them and checks each digest
against the `in_md5` the reference recorded.

WHY THE TRANSCRIPTION IS SINGLE-THREADED AND WHAT LICENSES THAT
===============================================================

`doFiltering` runs `Prefs.getThreads()` workers over one shared cache with three atomics
and a `wait()`/`notifyAll()` monitor (`:427-516`). None of it decides a pixel: a line's
answer is read out of the cache, and the cache holds the same values for line y whoever
copied them there. That is an argument, so the `threads` group measures it instead — the
same filter at 1, 2, 3 and 8 threads has to come back byte-identical, over specimens
whose height is above and below the thread count. `docs/wayfinder/rank-filters.md` §5.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "rank-filters-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "rank-filters-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "rank-filters-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "rank_filters_reference.js"

#: ij1's four `getBitDepth()` answers and the numpy dtype each specimen is built in.
#: 24 is RGB, which occupies 32 bits — `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: `RankFilters.java:25-26`, in the order the class declares them. `DESPECKLE` is not a
#: valid argument to `rank()` — the row rewrites it to `MEDIAN` with radius 1 in
#: `showDialog:117-119` — and `OPEN`/`CLOSE` have no `IJ_Props.txt` argument at all, so
#: they are reachable only through the public `rank(...)` doors.
FILTERS = {"MEAN": 0, "MIN": 1, "MAX": 2, "VARIANCE": 3, "MEDIAN": 4,
           "OUTLIERS": 5, "DESPECKLE": 6, "REMOVE_NAN": 7,
           "OPEN": 8, "CLOSE": 9, "TOP_HAT": 10}

#: The specimens, as `(bits, height, width, invlut, fills)`. A fill is
#: `(y0, y1, x0, x1, value)` over the half-open box, applied in order, and the first fill
#: of every specimen covers the whole plane. **The same list is in
#: `tools/rank_filters_reference.js`**, and `in_md5` is what says so.
#:
#: A value written as a `("bits", n)` pair is a **float32 bit pattern**, which is the only
#: way to put a chosen NaN payload or a negative zero in a specimen and have both
#: languages agree on it.
#:
#: `invlut` is the fifth field rather than a sixth specimen shape because the pixels do
#: not change with the palette: `inv8` and a grey-ramp twin would have the same `in_md5`
#: and different answers from `rank()`, which is exactly the confusion the column stops.
SPECIMENS: dict[str, tuple[int, int, int, bool, tuple]] = {
    "plain8": (8, 16, 24, False, (
        (0, 16, 0, 24, 10),         # the flat left field
        (0, 16, 8, 24, 200),        # a hard vertical edge at x=8
        (4, 5, 3, 4, 255),          # an impulse inside the flat field
        (0, 1, 0, 1, 255),          # the corner the padding rule weights most
        (15, 16, 23, 24, 0),        # the opposite corner at the floor
        (8, 12, 12, 18, 60),        # a plateau on the bright side
    )),
    "tiny8": (8, 3, 5, False, (
        (0, 3, 0, 5, 20),
        (1, 2, 1, 2, 250),
        (0, 3, 3, 4, 90),
        (0, 1, 4, 5, 0),
    )),
    "flat8": (8, 8, 8, False, (
        (0, 8, 0, 8, 77),
    )),
    "inv8": (8, 12, 16, True, (
        (0, 12, 0, 16, 30),
        (0, 12, 8, 16, 220),
        (6, 7, 3, 4, 0),
        (2, 3, 12, 13, 255),
        (9, 11, 1, 5, 140),
    )),
    "imp16": (16, 16, 24, False, (
        (0, 16, 0, 24, 65535),
        (0, 16, 12, 24, 3),
        (2, 3, 20, 21, 65534),
        (9, 12, 2, 6, 0),
    )),
    "f32": (32, 24, 16, False, (
        (0, 24, 0, 16, -1000.0),
        (0, 24, 8, 16, 1000000.0),
        (5, 6, 3, 4, 0.25),
        (0, 1, 0, 1, -0.5),
        (12, 16, 4, 10, 0.1),
    )),
    "wide32": (32, 12, 16, False, (
        (0, 12, 0, 16, 1.0),
        (0, 12, 6, 10, 10000000.0),
        (11, 12, 15, 16, -10000000.0),
    )),
    "nan32": (32, 8, 12, False, (
        (0, 8, 0, 12, 1.0),
        (3, 4, 4, 5, ("bits", 0x7FC0DEAD)),
        (3, 4, 7, 8, ("bits", 0x7F800000)),
        (5, 6, 2, 3, ("bits", 0xFF800000)),
        (0, 1, 11, 12, ("bits", 0x80000000)),
        (6, 8, 8, 12, 4.0),
    )),
    "rgb": (24, 16, 24, False, (
        (0, 16, 0, 24, 0xFF0A14C8),
        (0, 16, 12, 24, 0xFFC81400),
        (3, 4, 5, 6, 0xFFFFFFFF),
        (10, 11, 2, 3, 0x00FFFFFF),
    )),
}

SPECIMEN_ORDER = ("plain8", "tiny8", "flat8", "inv8", "imp16", "f32", "wide32",
                  "nan32", "rgb")

#: The `findNthLowestNumber` inputs, as float32 bit patterns where the value matters bit
#: for bit and as plain numbers otherwise. Hoare's find (`:790-815`) is `public final
#: static`, so it is measurable on its own rather than only through a median — and it
#: **mutates its argument**, which is why the reference records the buffer afterwards as
#: well as the return.
NTH_BUFFERS: dict[str, tuple] = {
    "sorted": (1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0),
    "reversed": (7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0),
    "dups": (5.0, 5.0, 5.0, 1.0, 9.0, 5.0, 5.0),
    "two": (3.0, -3.0),
    "one": (42.0,),
    "signs": (-0.0, 0.0, -1.0, 1.0, -1e30, 1e30, 0.5),
    "nan": (1.0, ("bits", 0x7FC0DEAD), 3.0, ("bits", 0xFF800000), 5.0),
}

#: The result columns `--compare` diffs. `in_md5` is checked separately (it is the join,
#: not a result) and the parameter columns are the key.
#:
#: **`dmin`/`dmax` are recorded and not diffed, and that is a finding rather than a gap.**
#: `FloatProcessor`'s constructor scans once and caches (`FloatProcessor.java:106-118`),
#: `ShortProcessor`'s the same, and nothing in `rank` invalidates either — so `getMin()`
#: on a filtered image is still reporting the *input's* minimum. PyFiji's `Plane` carries
#: no such cache: `dmin`/`dmax` are `None` until something sets them and `range()` scans
#: the pixels it has (`image_processor.py:95-116`). The two disagree about the input, not
#: about the filter. `rmin`/`rmax` are the same reading after `resetMinAndMax()`, which is
#: the scan `Plane.range()` does, and those are diffed.
RESULT_COLUMNS = ("outcome", "out_md5", "qnan_md5", "payloads", "rmin", "rmax", "nan",
                  "probe", "kradius", "kheight", "npoints", "value", "khead")

#: The one exemption, and it is a rule rather than a list — `gaussian_blur_survey`'s
#: `PAYLOAD_RULE`, for the same reason and over the same columns. Which of two NaNs comes
#: out of a comparison chain is whichever operand the JIT left in the register; the
#: canonicalised `qnan_md5` is answerable for those rows and the raw digest is not.
PAYLOAD_RULE = "payloads > 1"
PAYLOAD_COLUMNS = ("out_md5", "probe", "khead", "payloads")


# --------------------------------------------------------------------- specimens
def _value(v):
    """One recipe value. `("bits", n)` is a float32 bit pattern; anything else is itself."""
    if isinstance(v, tuple):
        return struct.unpack("<f", struct.pack("<I", v[1]))[0]
    return v


def build(name: str) -> np.ndarray:
    """One specimen, from the fill recipe above."""
    bits, h, w, _invlut, fills = SPECIMENS[name]
    out = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, value in fills:
        out[y0:y1, x0:x1] = _value(value)
    return out


def build_nth(name: str) -> np.ndarray:
    """One `findNthLowestNumber` input buffer, from the recipe above."""
    return np.array([_value(v) for v in NTH_BUFFERS[name]], dtype=np.float32)


def palette_of(name: str):
    """The specimen's 256x3 palette, or `None` for `getDefaultColorModel`'s grey ramp.

    `Plane.palette` is `getColorModel()`'s table (`image_processor.py:66-69`), and the
    only thing in this file that reads it is `isInvertedLut`. The inverted one is the
    reverse ramp `ImageProcessor.invertLut` builds (`:224-247`), which is also what the
    reference hands `new ByteProcessor(w,h,pixels,cm)`.
    """
    if not SPECIMENS[name][3]:
        return None
    ramp = np.arange(255, -1, -1, dtype=np.uint8)
    return np.stack([ramp, ramp, ramp], axis=1)


# --------------------------------------------------------------------- observables
def digest(a) -> str:
    """The pixel digest both sides record — little-endian raw bytes in C order."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def qnan(a: np.ndarray, bits: int) -> tuple[str, int]:
    """The digest with every NaN rewritten to `0x7fc00000`, and how many payloads there were.

    `gaussian_blur_survey.qnan`'s rule, moved here rather than imported: the two tools
    measure different classes and a shared helper would make one file's specimen list
    depend on the other's. The finding it encodes is the same one — a NaN's payload is
    the JIT's answer, not ij1's.
    """
    if bits != 32:
        return digest(a), 0
    words = np.ascontiguousarray(a, dtype=np.float32).view(np.uint32).copy()
    is_nan = (words & 0x7FFFFFFF) > 0x7F800000
    count = len(np.unique(words[is_nan]))
    words[is_nan] = 0x7FC00000
    return hashlib.md5(words.tobytes()).hexdigest(), count


def probe_points(w: int, h: int) -> tuple[tuple[int, int], ...]:
    """The eight pixels every row records in full, computed from the shape alone.

    Corners first, for the reason `gaussian_blur_survey.probe_points` gives and which is
    sharper here: the out-of-image rule replicates the nearest edge pixel, so a corner
    pixel appears in its own kernel `kRadius+1` times over and an off-by-one in
    `padLeft`/`padRight` changes a corner before it changes anything else.
    """
    return ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1),
            (w // 2, h // 2), (1, 1), (w // 3, h // 4), (w - 2, h // 2))


def probe(a: np.ndarray, bits: int) -> str:
    """The eight probes, formatted as the reference formats them."""
    h, w = a.shape
    out = []
    for x, y in probe_points(w, h):
        v = a[y, x]
        if bits == 32:
            out.append(f"{np.float32(v).view(np.uint32):08x}")
        elif bits == 24:
            out.append(f"{int(v):08x}")
        else:
            out.append(str(int(v)))
    return "|".join(out)


def nan_count(a: np.ndarray, bits: int) -> int:
    """How many NaNs the plane holds — 0 for every type that cannot carry one."""
    if bits != 32:
        return 0
    return int(np.isnan(np.ascontiguousarray(a, dtype=np.float32)).sum())


def head_of(values) -> str:
    """A float array as float32 bit patterns, in full up to 20 values.

    The same bound and the same `first six | ... | last three` elision as
    `gaussian_blur_reference.headOf`, so a failing row can be read without re-running
    anything.
    """
    vals = [f"{np.float32(v).view(np.uint32):08x}" for v in values]
    if len(vals) <= 20:
        return "|".join(vals)
    return "|".join(vals[:6]) + "|...|" + "|".join(vals[-3:])


def ints_of(values) -> str:
    """An int array, joined — `makeLineRadii`'s output and `makeCachePointers`'."""
    return "|".join(str(int(v)) for v in values)


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files: this is a **listing**, so that an edit to the
    recipe shows as a changed digest here before the `jjs` step runs and before
    `--compare` has anything to disagree with.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        bits, h, w, invlut, _fills = SPECIMENS[name]
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        print(f"{name:8s} {w}x{h} {bits:2d}-bit invlut={str(invlut).lower():5s} "
              f"{digest(a)} {probe(a, bits)}")
    for name in NTH_BUFFERS:
        a = build_nth(name)
        print(f"nth:{name:6s} n={len(a)} {digest(a)} {head_of(a)}")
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

    **The exit status is not the instrument.** `affine_fit_survey.measure`'s finding, and
    it holds here: the oracle catches a failed row into an `outcome=THREW` cell and keeps
    going, so a driver that trusted `subprocess.call` alone would go on to `--compare`
    against a truncated table and report the hole as a divergence. `rows.threw` is the
    tell.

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
          f"threads={env.get('threads.getThreads')}, "
          f"bs.background={env.get('prefs.bsBackground')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    A row PyFiji refuses comes back as `outcome=REFUSED` with the refusal in `note`;
    `--compare` counts those under the note rather than diffing them, which is how a
    named absence stays visible instead of turning into a divergence.
    """
    from pyfiji.ij1 import rank_filters as rf
    from pyfiji.ij1 import image_plus, image_processor

    door = row["door"]
    # The key columns are echoed rather than recomputed. `--compare` diffs a column
    # whenever the reference has one, so a cell PyFiji leaves empty against a cell the
    # reference filled is a divergence — which is right for a result and wrong for the
    # `value` that *selected* the measurement.
    out: dict[str, str] = {"outcome": "OK", "value": row["value"]}
    try:
        if door == "makeLineRadii":
            kernel = rf.make_line_radii(float(row["radius"]))
            out["khead"] = ints_of(kernel)
            out["kradius"] = str(rf.k_radius(kernel))
            out["kheight"] = str(rf.k_height(kernel))
            out["npoints"] = str(rf.k_n_points(kernel))
            return out
        if door == "makeCachePointers":
            kernel = rf.make_line_radii(float(row["radius"]))
            out["khead"] = ints_of(rf.make_cache_pointers(kernel, int(row["value"])))
            return out
        if door == "findNthLowestNumber":
            buf = build_nth(row["specimen"])
            value = rf.find_nth_lowest_number(buf, len(buf), int(row["value"]))
            out["probe"] = f"{np.float32(value).view(np.uint32):08x}"
            out["khead"] = head_of(buf)
            return out
        if door == "isInvertedLut":
            bits = SPECIMENS[row["specimen"]][0]
            plane = image_processor.Plane(build(row["specimen"]), _IMAGE_TYPE[bits],
                                          palette=palette_of(row["specimen"]))
            out["value"] = "true" if rf.is_inverted_lut(plane) else "false"
            return out
        if door == "setup":
            out["npoints"] = str(_setup_flags(rf, row))
            return out

        bits, h, w, invlut, _fills = SPECIMENS[row["specimen"]]
        plane = image_processor.Plane(
            build(row["specimen"]), _IMAGE_TYPE[bits], palette=palette_of(row["specimen"]))
        roi = None
        if row["roi"] not in ("", "-"):
            roi = tuple(int(v) for v in row["roi"].split(","))
        result = rf.rank(plane, float(row["radius"]), FILTERS[row["filter"]],
                         which_outliers=int(row["which"]) if row["which"] != "-" else 0,
                         threshold=np.float32(row["threshold"])
                         if row["threshold"] != "-" else np.float32(50.0),
                         light_background=row["light"] == "true",
                         dont_subtract=row["dont"] == "true",
                         roi=roi)
        pixels = result.pixels
        out["out_md5"] = digest(pixels)
        qmd5, payloads = qnan(pixels, bits)
        out["qnan_md5"] = qmd5
        out["payloads"] = str(payloads)
        lo, hi = result.range()
        out["rmin"] = _float_cell(lo)
        out["rmax"] = _float_cell(hi)
        out["nan"] = str(nan_count(pixels, bits))
        out["probe"] = probe(pixels, bits)
        return out
    except NotImplementedError as exc:
        return {"outcome": "REFUSED", "note": str(exc)}


#: `image_plus.DTYPE`'s inverse, by bit depth. Spelled here rather than imported so that
#: `--write-synth` runs without `src/` on the path.
_IMAGE_TYPE = {8: 0, 16: 1, 32: 2, 24: 4}


def _float_cell(v: float) -> str:
    """A double, spelled the way Nashorn's `String(v)` spells it.

    Java prints `1.0` where Python prints `1.0` and `1.0E7` where Python prints
    `10000000.0`, so the comparison is over a parsed float rather than over the text —
    this returns the text and `same_cell` is what knows the column is numeric.
    """
    return repr(float(v))


def _setup_flags(rf, row) -> int:
    """`setup(arg, imp)`'s return, driven the way the reference drives it."""
    from pyfiji.ij1 import image_plus, image_processor

    bits, h, w, invlut, _fills = SPECIMENS[row["specimen"]]
    imp = None
    if row["value"] != "null":
        imp = image_plus.ImagePlus("s", build(row["specimen"]), _IMAGE_TYPE[bits])
        if row["roi"] not in ("", "-"):
            x, y, rw, rh = (int(v) for v in row["roi"].split(","))
            from pyfiji.ij1 import roi as roi_module
            imp.roi = roi_module.Roi(x, y, rw, rh)
    return rf.RankFilters().setup(row["filter"], imp)


# --------------------------------------------------------------------- the diff
_NUMERIC = ("rmin", "rmax")


def same_cell(column: str, theirs: str, ours: str) -> bool:
    """One cell, compared the way the column deserves.

    `dmin`/`dmax` are doubles printed by two languages and compared as numbers;
    everything else is a digest, a bit pattern or a count and is compared as text.
    `Infinity` is Nashorn's spelling and `inf` is Python's, so the parse has to go
    through `float` on both sides rather than through a string equality.
    """
    if theirs == ours:
        return True
    if column in _NUMERIC:
        try:
            a, b = float(theirs.replace("Infinity", "inf")), float(ours)
        except ValueError:
            return False
        return a == b or (a != a and b != b)
    return False


def compare() -> int:
    sys.path.insert(0, str(REPO / "src"))
    rows = read_reference()
    env = read_env()
    if env.get("prefs.loaded") != "false":
        raise SystemExit("the reference was measured by a JVM that had loaded this "
                         "machine's preferences (#89) — re-run --measure")

    # The recipe join, first and on its own: a drift in either builder has to fail here
    # rather than downstream as a wall of divergences in a writer column.
    seen: dict[str, str] = {}
    for r in rows:
        name = r["specimen"]
        if name in SPECIMENS and r["in_md5"] not in ("", "-"):
            seen.setdefault(name, r["in_md5"])
    for name, theirs in sorted(seen.items()):
        ours = digest(build(name))
        if ours != theirs:
            raise SystemExit(f"specimen digest disagrees with the reference for {name}: "
                             f"{ours} here, {theirs} there — re-run both steps")

    bad = 0
    exempt = 0
    notes: collections.Counter = collections.Counter()
    groups: collections.Counter = collections.Counter()
    for r in rows:
        if r["outcome"] == "THREW":
            notes[f"the reference itself threw: {r['note'][:60]}"] += 1
            continue
        ours = pyfiji_row(r)
        if ours["outcome"] != "OK":
            notes[f"{ours['outcome']}: {ours.get('note', '')[:90]}"] += 1
            continue
        groups[r["group"]] += 1
        payload_row = r["payloads"] not in ("", "-") and int(r["payloads"]) > 1
        for column in RESULT_COLUMNS:
            theirs = r.get(column, "-")
            mine = ours.get(column, "-")
            if theirs in ("", "-") and mine in ("", "-", None):
                continue
            if mine is None:
                mine = "-"
            if same_cell(column, theirs, mine):
                continue
            if payload_row and column in PAYLOAD_COLUMNS:
                exempt += 1
                continue
            bad += 1
            print(f"{r['group']}/{r['specimen']}/{r['door']}/{r.get('filter')}"
                  f"/r={r.get('radius')}: {column} {theirs!r} != {mine!r}")
    for note, n in sorted(notes.items()):
        print(f"{n:4d}  {note}")
    for group, n in sorted(groups.items()):
        print(f"{n:4d}  {group} rows compared")
    if exempt:
        print(f"{exempt} cell(s) exempt under `{PAYLOAD_RULE}`")
    print(f"{len(rows)} reference rows, {bad} divergence(s)")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build every specimen under build/ and list its digest")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/rank_filters_reference.js under jjs")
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
