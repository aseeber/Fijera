"""Diff PyFiji's one `ij.plugin.filter.Convolver` row against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/convolver_survey.py --write-synth
    .venv/Scripts/python.exe tools/convolver_survey.py --measure
    .venv/Scripts/python.exe tools/convolver_survey.py --compare

`--measure` runs `tools/convolver_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** — `docs/agents/measuring.md` §3,
and `tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag
rather than a command line in a comment for `filters_survey`'s reason: an unattended agent
cannot type a `jjs` command line, and the same measurement behind a tool's flag can.

THE ROW IS ONE AND THE DOORS ARE SEVEN, WHICH IS WHY THIS TABLE IS MOSTLY DOORS
==============================================================================
`Process ▸ Filters ▸ Convolve...` stops in PyFiji at `GenericDialog.addTextAreas`
([#413](https://github.com/aseeber/PyFiji/issues/413)), so the *click* is one refusal and
one cell. Everything underneath it — `convolve`, `convolveFloat`, `convolveFloat1D`,
`getScale`, `getPixel` and the two kernel decoders — is reachable from `jjs` directly, and
that is where this reference spends its rows. The `row` group drives the click anyway,
because a refusal that was never driven against ij1 is a reading and not a measurement.

WHY EVERY KERNEL'S SUM IS IN THE TABLE
======================================
`Convolver.getScale` (`:355-363`) is `1.0/sum` **guarded by `sum!=0.0`**, and the kernel
ImageJ ships in the dialog (`:33`, twenty-four `-1`s around a `24`) sums to exactly zero.
So the `Normalize Kernel` checkbox that is on by default is a no-op on the default kernel,
and the guard that makes it a no-op rather than a division by zero is reached by that
default and — among the kernels a menu can draw — by nothing else. The `scale` group is
one row per kernel and its `value` cell is the scale as an IEEE bit pattern, so the claim
is a number ij1 produced rather than a sum this file did.

WHY NO FILE IS OPENED
=====================
`ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89, `docs/agents/measuring.md`),
so a reference that read a TIFF would have loaded this machine's preferences before it
measured anything. Every specimen is a `new FloatProcessor(w, h, float[], cm)` or one of
its three siblings. The env table records `ijPrefs` before and after to **say** the run
stayed preference-free rather than to promise it.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "convolver-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "convolver-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "convolver-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "convolver_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: `name: (bits, h, w, fills)`, a fill being `[y0, y1, x0, x1, value]` over a zero
#: background — `filters_survey.SPECIMENS`' format, and four of these are its specimens
#: unchanged so that the two tables can be read against each other where they overlap.
#:
#: The 32-bit ones carry the weight here. `Convolver.setup` declares `CONVERT_TO_FLOAT`, so
#: `PlugInFilterRunner.java:247-254` hands `run` a `FloatProcessor` for **every** pixel type
#: and the byte, short and RGB specimens exist to drive the *other* entry point — the public
#: `convolve(ip, kernel, kw, kh)` that eleven other ij1 classes call directly.
#:
#:   * `impulse32` is the specimen a kernel is legible in: one non-zero pixel, so the output
#:     is the kernel itself, scaled, and a transposed or reversed kernel is visible rather
#:     than merely a different digest.
#:   * `column32` and `row32` are one pixel wide and one pixel tall. `convolveFloat` has no
#:     `width>1` guard at all — unlike the three `ImageProcessor` doors #427 measured — so
#:     these say what a 5-wide kernel does to a 1-wide image, which is entirely `getPixel`'s
#:     clamp.
#:   * `ramp32` has no two pixels alike, so a normalisation that is off by a factor moves
#:     every cell rather than a symmetric few.
#:   * `neg32` holds negatives and a NaN-free set of large magnitudes, because the byte and
#:     short round trips clamp at both ends and a specimen that never goes below zero would
#:     measure one of the two clamps.
SPECIMENS = {
    "impulse32": (32, 7, 7, [[3, 4, 3, 4, 1.0]]),
    "ramp32": (32, 6, 8, [
        [0, 6, 0, 8, 1.0], [0, 1, 0, 8, 2.0], [1, 2, 0, 8, 3.0], [2, 3, 0, 8, 5.0],
        [3, 4, 0, 8, 8.0], [4, 5, 0, 8, 13.0], [5, 6, 0, 8, 21.0], [2, 3, 5, 6, 0.5]]),
    "neg32": (32, 5, 9, [
        [0, 5, 0, 9, -1000.0], [0, 5, 4, 9, 1000000.0], [2, 3, 2, 3, 0.25],
        [0, 1, 0, 1, -0.5], [4, 5, 8, 9, 0.0]]),
    "column32": (32, 6, 1, [
        [0, 6, 0, 1, -2.5], [2, 3, 0, 1, 1000.0], [5, 6, 0, 1, 0.0]]),
    "row32": (32, 1, 6, [
        [0, 1, 0, 6, 4.0], [0, 1, 2, 3, 210.0], [0, 1, 5, 6, 0.0]]),
    "plain8": (8, 16, 24, [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]),
    "impulse8": (8, 7, 7, [[3, 4, 3, 4, 100]]),
    "imp16": (16, 16, 24, [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]),
    "impulse16": (16, 7, 7, [[3, 4, 3, 4, 1000]]),
    "rgb": (24, 16, 24, [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]),
}
SPECIMEN_ORDER = ("impulse32", "ramp32", "neg32", "column32", "row32",
                  "plain8", "impulse8", "imp16", "impulse16", "rgb")

#: `name: (kw, kh, coefficients in row-major order)`.
#:
#: The sums are the reason this table has a `scale` group, and they are deliberately spread
#: over the four cases `getScale` and `convolve` can be in:
#:
#:   * `default5` is the string at `Convolver.java:33`, the kernel the dialog opens with.
#:     **It sums to 0** — twenty-four `-1`s and a `24` — so `getScale` takes its `sum!=0.0`
#:     guard and returns 1.0, and `Normalize Kernel` does nothing to the kernel ImageJ ships.
#:   * `sobel3` sums to 0 as well and is not the default, which is what makes `default5`'s
#:     zero a property of the class rather than of this table.
#:   * `sharpen3` is `ImageProcessor.sharpen`'s nine integers, the kernel #427 found summing
#:     to 4 — here it goes through a *different* convolver, in double, with no `scale/2`
#:     rounding term anywhere, so the two tables answer the same kernel two ways.
#:   * `mean3` sums to 9 and `identity3` to 1, the ordinary arms.
#:   * `neg3` sums to **-1**, so normalising *negates* the image. `getScale` has no sign
#:     test and the javadoc at `:221-223` says the division preserves brightness; this is the
#:     kernel that says what it does instead.
#:   * `frac3` has no exactly-representable coefficient, so the float32 store at `:291` is
#:     reached with a residue rather than with a number that was already a float.
#:   * `row1x3`, `col3x1` and `one1x1` are the three shapes `convolve:207` diverts to
#:     `convolveFloat1D`, and `one1x1` is the degenerate one where `vertical = kw==1` is true
#:     and the loop runs once.
#:   * `wide5x3` is not square, which the newline decoder allows and the square decoder
#:     cannot express — see `DECODE_TEXTS`.
KERNELS = {
    "default5": (5, 5, [-1, -1, -1, -1, -1,
                        -1, -1, -1, -1, -1,
                        -1, -1, 24, -1, -1,
                        -1, -1, -1, -1, -1,
                        -1, -1, -1, -1, -1]),
    "sobel3": (3, 3, [1, 2, 1, 0, 0, 0, -1, -2, -1]),
    "sharpen3": (3, 3, [-1, -1, -1, -1, 12, -1, -1, -1, -1]),
    "mean3": (3, 3, [1, 1, 1, 1, 1, 1, 1, 1, 1]),
    "identity3": (3, 3, [0, 0, 0, 0, 1, 0, 0, 0, 0]),
    "neg3": (3, 3, [0, 0, 0, 0, -1, 0, 0, 0, 0]),
    "frac3": (3, 3, [0.1, 0.2, 0.1, 0.2, 0.3, 0.2, 0.1, 0.2, 0.1]),
    "row1x3": (3, 1, [1, 2, 1]),
    "col3x1": (1, 3, [1, 2, 1]),
    "one1x1": (1, 1, [3]),
    "wide5x3": (5, 3, [1, 1, 1, 1, 1,
                       1, 2, 4, 2, 1,
                       1, 1, 1, 1, 1]),
    # The two `guard` kernels, which exist to be refused. `even2x2` reaches the
    # `IllegalArgumentException` at `:198-199`; `mismatch3` declares a 3x3 and carries eight
    # coefficients, so `kw*kh!=kernel.length` at `:196` makes `convolve` return **false**
    # without touching a pixel. Two adjacent guards, two different answers — one throws and
    # one reports failure quietly — and only the second is a value a caller can miss.
    "even2x2": (2, 2, [1, 1, 1, 1]),
    "mismatch3": (3, 3, [1, 1, 1, 1, 1, 1, 1, 1]),
}
KERNEL_ORDER = ("default5", "sobel3", "sharpen3", "mean3", "identity3", "neg3",
                "frac3", "row1x3", "col3x1", "one1x1", "wide5x3",
                "even2x2", "mismatch3")

#: The kernels the `guard` group drives, over one specimen each — see their note above.
GUARD_KERNELS = ("even2x2", "mismatch3")

#: The kernels the `convolve` and `nonorm` groups drive over every specimen. The 1-D three
#: and `wide5x3` get their own group (`float1d`) over the shape specimens, because what they
#: are for is the branch at `:207` and not another pixel arithmetic.
CONVOLVE_KERNELS = ("default5", "sobel3", "sharpen3", "mean3", "identity3", "neg3", "frac3")

#: The kernels the `float1d` group drives, and the specimens it drives them over — the two
#: one-pixel-wide shapes plus one square, so the vertical and horizontal arms of
#: `convolveFloat1D` are each measured against a specimen that has an edge in that axis.
ONED_KERNELS = ("row1x3", "col3x1", "one1x1", "wide5x3")
ONED_SPECIMENS = ("impulse32", "column32", "row32", "ramp32")

#: The rois the `roi` group drives, as `(x, y, width, height)`, all inside `ramp32`'s 8x6.
#:
#: `convolveFloat`'s `edgePixel` test (`:279`) is computed from the **image's** bounds and
#: not the roi's, so `inner` is the row that says a convolution inside a selection reads
#: pixels outside it — every source read there is an ordinary `pixels2[offset+u]` into the
#: snapshot, with no clamp and no mask. `origin` and `corner` put the roi against two
#: different pairs of image edges, where the clamp does fire inside a selection.
ROIS = {
    "origin": (0, 0, 4, 3),
    "inner": (2, 2, 4, 3),
    "corner": (4, 3, 4, 3),
    "point": (5, 4, 1, 1),
}
ROI_ORDER = ("origin", "inner", "corner", "point")

#: `setup`'s third argument, as the `state` column spells it: no image at all, one plane, or
#: seventeen. `null` reaches `IJ.noImage(); return DONE` at `:44-45`; `n17` is the stack arm
#: of `IJ.setupDialog`. Seventeen because `filters-reference.tsv` and `shadows-reference.tsv`
#: both used it and the three tables are then comparable on the one thing they share.
STATE_SLICES = {"null": 0, "n1": 1, "n17": 17}
STATE_ORDER = ("null", "n1", "n17")

#: `setup`'s first argument. `""` is what `IJ_Props.txt:323` passes for the menu row and
#: `"final"` is the `FINAL_PROCESSING` callback at `:46-50`, which `PlugInFilterRunner` makes
#: after the last slice — the arm that resets the display range, **and only when there is no
#: roi**. A convolution inside a selection therefore leaves the window where it was, which is
#: a difference between two clicks that no pixel cell can show and the `setup` group's
#: `value` can.
SETUP_ARGS = ("", "final")

#: The options string in force for the whole run. **It names neither `text1` nor
#: `normalize`**, which is the point: a group that wants a particular kernel installs its own
#: string and restores this one in a `finally`. The trailing space is `Macro.getOptions`'
#: convention and is reproduced exactly; `filters_survey.MACRO_OPTIONS` has the same shape.
MACRO_OPTIONS = "convolverreference=1 "

#: The `decode` group's inputs, as `state -> (macro options, what it is for)`.
#:
#: **`decodeKernel:112` forks on whether the text contains a newline**, and the two decoders
#: it forks between do not agree about anything that matters:
#:
#:   * the newline decoder (`:114-142`) takes the row count as the height and the *first*
#:     row's token count as the width, requires both to be odd, and parses with
#:     `Tools.parseDouble(s, 0.0)` — so an unparsable token is **0.0**;
#:   * the square decoder (`:152-178`) takes `kw = (int)Math.sqrt(n)` and then **truncates**
#:     `n` to `kw*kh`, requires `kw>=3` and odd, and parses with the one-argument
#:     `Tools.parseDouble(s)` — so an unparsable token is **NaN** (`Tools.java:203-205`).
#:
#: So the same nine numbers mean one thing with a trailing newline and another without one,
#: and `ij.gui.GenericDialog` knows this: `getNextText:1494-1498` carries a literal
#: `cmd.equals("Convolve...")` that appends a newline before recording, which is the whole of
#: what keeps a replayed macro on the decoder it was recorded from. `nonewline_ragged` and
#: `newline_ragged` are the same ten tokens either side of that fork.
DECODE_TEXTS = {
    "newline_3x3": ("text1=[1 2 1\n2 4 2\n1 2 1\n] normalize ", "the ordinary arm"),
    "newline_5x3": ("text1=[1 1 1 1 1\n1 2 4 2 1\n1 1 1 1 1\n] normalize ",
                    "non-square, which only this decoder can express"),
    "newline_1x3": ("text1=[1 2 1\n] normalize ", "kh==1, the horizontal 1-D arm"),
    "newline_3x1": ("text1=[1\n2\n1\n] normalize ", "kw==1, the vertical 1-D arm"),
    "newline_even": ("text1=[1 1\n1 1\n] normalize ",
                     "even in both axes, the err at :131-132"),
    "newline_ragged": ("text1=[1 2 1\n2 4\n1 2 1\n] normalize ",
                       "a short second row, the err at :125-126"),
    "newline_garbage": ("text1=[1 x 1\n2 4 2\n1 2 1\n] normalize ",
                        "an unparsable token, which this decoder makes 0.0"),
    "nonewline_9": ("text1=[1 2 1 2 4 2 1 2 1] normalize ", "the square arm"),
    "nonewline_10": ("text1=[1 2 1 2 4 2 1 2 1 99] normalize ",
                     "ten tokens, of which the tenth is dropped by the truncation at :157"),
    "nonewline_4": ("text1=[1 1 1 1] normalize ", "kw==2, refused by :161 for kw<3"),
    "nonewline_garbage": ("text1=[1 x 1 2 4 2 1 2 1] normalize ",
                          "the same token, which this decoder makes NaN"),
    "nonewline_nonorm": ("text1=[1 2 1 2 4 2 1 2 1] ",
                         "the checkbox absent, so getNextBoolean is false"),
}
DECODE_ORDER = ("newline_3x3", "newline_5x3", "newline_1x3", "newline_3x1",
                "newline_even", "newline_ragged", "newline_garbage",
                "nonewline_9", "nonewline_10", "nonewline_4", "nonewline_garbage",
                "nonewline_nonorm")

#: The reference's columns, in order. `-` is an absent cell everywhere.
#:
#: `kernel` is where `shadows-reference.tsv` puts its own and `filters-reference.tsv` puts
#: `range`; this table has both, because a convolution moves the pixels *and* — through the
#: byte and short round trips at `:211-217` — the display range, and by two different
#: routes that produce the same pixels.
COLUMNS = ("group", "specimen", "kernel", "door", "state", "roi",
           "w", "h", "bits", "in_md5", "outcome", "out_md5", "range", "value",
           "probe", "note")

#: The cells `--compare` diffs. `in_md5` is checked separately and earlier (it is the join,
#: not an answer), and the shape columns are inputs.
RESULT_COLUMNS = ("outcome", "out_md5", "range", "value", "probe", "note")


def _fill_value(v):
    """A fill's value, where `["bits", n]` is a float32 **bit pattern**.

    Mirrors the oracle's `fillValue`. No specimen here needs one — the 32-bit fills are all
    ordinary decimals — and the shape is kept because the two recipes have to agree about it
    or the next specimen that does need one means two different things.
    """
    if isinstance(v, (list, tuple)):
        return float(np.float32(np.uint32(v[1]).view(np.float32)))
    return v


def build(name: str) -> np.ndarray:
    """The specimen `name`, as the 2-D array `Plane.pixels` wants."""
    bits, h, w, fills = SPECIMENS[name]
    a = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, value in fills:
        a[y0:y1, x0:x1] = _fill_value(value)
    return a


def digest(a) -> str:
    """MD5 of the pixel bytes, little-endian and in C order — the oracle's `pixelDigest`."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def hex64(value: float) -> str:
    """One `double` as its sixteen-hex-digit IEEE bit pattern — `Double.doubleToLongBits`.

    The `range` and `value` columns' unit. `getScale` returns a `double` that is `1.0/sum`,
    so its last bits are exactly what a transcription that divided in the wrong order gets
    wrong, and printing it as a decimal would hide that behind two languages' formatters.
    """
    return f"{struct.unpack('>Q', struct.pack('>d', float(value)))[0]:016x}"


def probe_points(w: int, h: int) -> tuple[tuple[int, int], ...]:
    """Nine coordinates: the four corners, the four edge midpoints and the centre.

    Deduplicated and in a fixed order, so a 1-wide or 1-tall specimen yields fewer points
    rather than a repeated one. The digest is what catches a wrong pixel; this is what says
    *which* pixel.
    """
    xs = (0, w // 2, w - 1)
    ys = (0, h // 2, h - 1)
    seen, out = set(), []
    for y in ys:
        for x in xs:
            if (x, y) not in seen:
                seen.add((x, y))
                out.append((x, y))
    return tuple(out)


def _cell(value, bits: int) -> str:
    """One pixel, hex and exact: 2 digits for 8-bit, 4 for 16, 8 for a float32 bit pattern
    and 8 for a packed RGB int."""
    if bits == 8:
        return f"{int(value) & 0xFF:02x}"
    if bits == 16:
        return f"{int(value) & 0xFFFF:04x}"
    if bits == 32:
        return f"{np.float32(value).view(np.uint32):08x}"
    return f"{int(value) & 0xFFFFFFFF:08x}"


def probe(a: np.ndarray, bits: int) -> str:
    """`x,y=<hex>` for each of `probe_points`, joined by `|`."""
    h, w = a.shape
    return "|".join(f"{x},{y}={_cell(a[y, x], bits)}" for x, y in probe_points(w, h))


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files: this is a **listing**, so that an edit to the recipe
    shows as a changed digest here before the `jjs` step runs.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        bits, h, w, _fills = SPECIMENS[name]
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        print(f"{name:11s} {w:2d}x{h:<2d} {bits:2d}-bit {digest(a)} {probe(a, bits)}")
    for name in KERNEL_ORDER:
        kw, kh, values = KERNELS[name]
        print(f"{name:11s} {kw}x{kh} sum={sum(values):g} "
              f"scale={hex64(1.0 / sum(values) if sum(values) != 0 else 1.0)}")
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

    **The exit status is not the instrument** (`rank_filters_survey.measure`'s finding): the
    oracle catches a failed row into an `outcome=THREW` cell and keeps going, so a driver
    that trusted `subprocess.call` alone would go on to `--compare` against a truncated table
    and report the hole as a divergence. `rows.threw` is the tell — and note that this table
    *expects* throws, because `convolve:199` and `:204` both throw on purpose; those are
    recorded as `outcome=RAISED` by the oracle's own `throwRow`, which is a different cell
    from the `THREW` a row nobody predicted produces.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    # One jar, because `jjs -cp "a;b"` dies with `Illegal char <:>` — Nashorn hands the whole
    # string to `Paths.get` rather than splitting on `File.pathSeparator`.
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
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def _plane(name: str):
    """The specimen as a `Plane`, **with the range its ij1 constructor would have cached.**

    This is the one place this survey differs from `filters_survey._plane`, and the reason is
    `convolve`'s write-back. `new FloatProcessor(w, h, px, cm)` calls `findMinAndMax` once
    and stores the answer; `convolveFloat` never resets it and `ip.setPixels(Object)` at
    `:216` does not invalidate it, so a convolved image reports the range of the pixels it
    held **before** the convolution. PyFiji spells "unset" as `dmin=None` and rescans lazily,
    which would report the range of the pixels it holds now — the same number for ij1's four
    constructors and a different one for every row in this table.

    So the scan is done here, where ij1 does it. `Plane.range()`'s four arms are ij1's four
    getters, so pinning its own answer reproduces each constructor exactly: 0..255 for byte
    and RGB with no scan, and a real scan for 16- and 32-bit.
    """
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1.image_processor import Plane

    bits = SPECIMENS[name][0]
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16,
                  32: image_plus.GRAY32, 24: image_plus.COLOR_RGB}[bits]
    plane = Plane(pixels=build(name), image_type=image_type)
    lo, hi = plane.range()
    return plane.like(plane.pixels, dmin=lo, dmax=hi)


def _image(name: str, slices: int):
    """An `ImagePlus` of `slices` copies of the specimen, or `None` for zero.

    `filters_survey._image`'s shape: PyFiji's `ImagePlus` takes the pixels, because ADR 0007
    put a numpy core under it rather than a processor object, so a stack is a 3-D array and
    not a list of planes.
    """
    from pyfiji.ij1 import image_plus

    if slices == 0:
        return None
    arr = build(name)
    if slices == 1:
        return image_plus.ImagePlus(name, arr)
    return image_plus.ImagePlus(name, np.stack([arr] * slices))


def _range_cell(plane) -> str:
    """The plane's display range as two IEEE bit patterns, `filters_survey`'s `range` cell."""
    lo, hi = plane.range()
    return f"{hex64(lo)}/{hex64(hi)}"


def _kernel(name: str):
    """One kernel as `(values, kw, kh)`, the argument order `convolve` takes."""
    kw, kh, values = KERNELS[name]
    return [float(v) for v in values], kw, kh


def _float32_sum(values) -> float:
    """The `scale` group's `note` cell — `getScale`'s running total, and **not** the recipe's.

    The oracle sums the `float[]` it handed `getScale`, one element at a time into a
    `double`, and so does this. Summing the decimals above instead gives 1.5 for `frac3`
    where the float32s give `3ff8000008000000`, and the scale beside it is the reciprocal of
    the second. The two differ for exactly one kernel in this table, which is the one that is
    in it for that reason.
    """
    total = 0.0
    for value in np.asarray(values, dtype=np.float32):
        total += float(value)
    return total


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    **Shared with `tests/test_convolver.py` on purpose** — `filters_survey.pyfiji_row`'s
    arrangement. Two spellings of *"what PyFiji answers"* is how the survey and the suite
    drift, and a drift here reads as ij1 changing its mind.

    A row PyFiji refuses comes back as `outcome=REFUSED` with the refusal in `note`;
    `--compare` counts those under the note rather than diffing them.
    """
    from pyfiji.ij1 import convolver, image_processor, macro
    from pyfiji.ij1.shortfall import NotTranscribed

    group, name = row["group"], row["specimen"]
    bits = SPECIMENS[name][0] if name != "-" else 32
    out = {"outcome": "OK", "out_md5": "-", "range": "-", "value": "-", "probe": "-",
           "note": "-"}
    # Every cell goes through `_cell_text` on the way out, because the oracle's `cell()`
    # scrubs tabs and newlines out of a TSV cell and a note carrying `\n` would otherwise
    # be diffed against one that had had it replaced by a space.
    roi = None if row["roi"] == "-" else ROIS[row["roi"]]
    macro.set_options(MACRO_OPTIONS)
    try:
        if group == "scale":
            values, _kw, _kh = _kernel(row["kernel"])
            out["value"] = hex64(convolver.get_scale(values))
            out["note"] = f"sum={hex64(_float32_sum(values))}"
        elif group == "decode":
            out = _drive_decode(convolver, row["state"], out)
        elif group == "setup":
            out = _drive_setup(convolver, name, row["state"], row["door"], out)
        elif group == "row":
            out = _drive_row(convolver, name, row["state"], out)
        else:
            result, raised = _drive_convolve(convolver, image_processor, group, name,
                                             row["kernel"], roi, row["state"])
            if raised is not None:
                out["outcome"] = "RAISED"
                out["note"] = raised
            else:
                plane, returned = result
                out["out_md5"] = digest(plane.pixels)
                out["range"] = _range_cell(plane)
                out["probe"] = probe(plane.pixels, bits)
                out["value"] = "true" if returned else "false"
    except NotTranscribed as exc:
        return {"outcome": "REFUSED", "out_md5": "-", "range": "-", "value": "-",
                "probe": "-", "note": _cell_text(exc)}
    finally:
        macro.set_options(None)
    return {k: _cell_text(v) for k, v in out.items()}


def _cell_text(value) -> str:
    """One TSV cell, scrubbed the way `tools/convolver_reference.js`'s `cell()` scrubs it.

    Tabs and both line endings become a space and an empty value becomes `-`. Spelled here
    as well as there because the two sides of a diff have to agree about what a cell *is*
    before they can disagree about what is in it — `decodeKernel`'s two error messages both
    carry a `\\n` and neither survives a TSV.
    """
    if value is None or value == "":
        return "-"
    text = str(value)
    for ch in ("\t", "\r", "\n"):
        text = text.replace(ch, " ")
    return text


def _drive_convolve(convolver, image_processor, group, name, kernel_name, roi, state):
    """The `convolve`, `nonorm`, `float1d`, `roi` and `guard` groups — one public call each.

    ij1's `convolve` mutates its argument and returns a boolean; PyFiji's returns
    `(plane, ok)` because `Plane` is frozen. The boolean is the `value` cell either way, so
    the two shapes are graded on the same two observables.

    **`normalize` is carried two ways and that is deliberate.** Four groups take it from the
    group's name, because the group *is* the arm; `float1d` takes it from `state`, because
    what that group varies is the kernel's shape and the flag has to move independently of
    it — `wide5x3` is in the group as the control that is not 1-D, and a group-named flag
    would have graded it against the wrong scale.
    """
    values, kw, kh = _kernel(kernel_name)
    c = convolver.Convolver()
    c.set_normalize(state != "raw" if group == "float1d" else group != "nonorm")
    plane = _plane(name)
    snapshot = plane.pixels.copy()
    try:
        return c.convolve(plane, values, kw, kh, roi=roi, snapshot=snapshot), None
    except ValueError as exc:                    # :199 and :204, ij1's own two throws
        return None, str(exc)


def _drive_decode(convolver, state, out):
    """The `decode` group — `dialogItemChanged` under one macro options string.

    ij1 reaches this through `GenericDialog.dispose` (`:1948`) calling `finalizeRecording`
    (`:1573-1589`), which calls the **first** dialog listener once.

    ~~*"PyFiji's `show_dialog` stops before that at `addTextAreas`, so the survey calls
    `dialog_item_changed` itself — which is an assertion about the decoder and not about
    the click"*~~ — **the caveat is retired by
    [#562](https://github.com/aseeber/PyFiji/issues/562)** and so is the method it needed.
    `Convolver.decode_from_options` was a non-ij1 stand-in that re-implemented
    `GenericDialog`'s two macro branches inline because there was no text area to read;
    with `addTextAreas` and `getNextText` built, this group assembles the dialog the way
    `showDialog:76-86` does and calls `show_dialog()`, so the listener is reached through
    `dispose` exactly as ij1 reaches it. The reference rows do not move — the same options
    string decodes to the same kernel — and what moves is how much of the chain produced
    them.

    The dialog is built here rather than by calling `Convolver.show_dialog` because that
    method wants an `ImagePlus` and a `PlugInFilterRunner` and this group has neither: the
    subject is the decoder, and the `row` group is where the click is graded.
    """
    from pyfiji.ij1 import generic_dialog, macro

    options, _why = DECODE_TEXTS[state]
    macro.set_options(options)
    c = convolver.Convolver()
    gd = generic_dialog.GenericDialog(convolver.DIALOG_TITLE)
    gd.add_text_areas(c.kernel_text, None,                      # Convolver.java:81
                      convolver.TEXT_AREA_ROWS, convolver.TEXT_AREA_COLUMNS)
    gd.add_checkbox(convolver.NORMALIZE_LABEL, c.normalize_flag)          # :84
    gd.add_dialog_listener(c)                                   # :86
    c.gd = gd
    gd.show_dialog()                                            # :87 -> dispose -> :99
    ok, note = not c.kernel_error, c._error
    out["value"] = (f"{c.kw}x{c.kh}/{'ok' if ok else 'err'}/"
                    f"{'norm' if c.normalize else 'raw'}")
    out["probe"] = _kernel_cells(c.kernel)
    out["note"] = note if note else "-"
    return out


def _kernel_cells(kernel) -> str:
    """A decoded kernel as `i=<float32 bit pattern>`, joined by `|`.

    Bit patterns rather than decimals for `hex64`'s reason and one more: the square decoder
    parses an unparsable token to **NaN**, and every printed form of a NaN is a formatter's
    choice while its bits are ij1's.
    """
    if kernel is None:
        return "-"
    return "|".join(f"{i}={np.float32(v).view(np.uint32):08x}"
                    for i, v in enumerate(kernel))


def _drive_setup(convolver, name, state, door, out):
    """The `setup` group — the flags, the message box, and the display range afterwards.

    `out_md5` is the range **after** the call, because `setup("final", imp)` is the only
    method in the class that touches it (`:47`) and only when there is no roi. The image is
    given a window of 100-400 first so that the reset is visible as a change rather than as
    a number that happened to be right: `impulse16` holds 0..1000, so a `final` call comes
    back `0/1000` and a `(none)` call comes back `100/400`.
    """
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.shortfall import NotTranscribed

    arg = "" if door == "(none)" else door
    imp = _image(name, STATE_SLICES[state])
    if imp is not None:
        imp.set_display_range(100.0, 400.0)
    c = convolver.Convolver()
    IJ.get_error_message()
    try:
        out["value"] = str(c.setup(arg, imp))
    except NotTranscribed as exc:
        return {"outcome": "REFUSED", "out_md5": "-", "range": "-", "value": "-",
                "probe": "-", "note": _cell_text(exc)}
    out["out_md5"] = "-" if imp is None else _range_cell(imp.processor())
    out["note"] = _cell_text(IJ.get_error_message())
    return out


def _drive_row(convolver, name, state, out):
    """The `row` group — the click, which is `showDialog` and therefore one refusal."""
    from pyfiji.ij1.shortfall import NotTranscribed

    imp = _image(name, 1)
    c = convolver.Convolver()
    c.setup("", imp)
    try:
        c.show_dialog(imp, "Convolve...", None)
    except NotTranscribed as exc:
        return {"outcome": "REFUSED", "out_md5": "-", "range": "-", "value": "-",
                "probe": "-", "note": str(exc)}
    out["value"] = "reached"
    return out


def compare() -> int:
    """Diff every reference row against PyFiji and print a one-line score."""
    rows = read_reference()
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the recipe now makes {have}, the reference "
                  f"measured {'/'.join(sorted(want))} — the join is broken and the "
                  f"answers below would be diffed against the wrong pixels",
                  file=sys.stderr)
            return 1
    agree = disagree = refused = 0
    for row in rows:
        ours = pyfiji_row(row)
        if ours["outcome"] == "REFUSED" and row["outcome"] != "REFUSED":
            refused += 1
            print(f"REFUSED {row['group']}/{row['specimen']}/{row['kernel']}"
                  f"/{row['door']}/{row['state']}/{row['roi']}: {ours['note']}")
            continue
        for column in RESULT_COLUMNS:
            if row[column] == ours[column]:
                agree += 1
            else:
                disagree += 1
                print(f"{row['group']}/{row['specimen']}/{row['kernel']}/{row['door']}"
                      f"/{row['state']}/{row['roi']} {column}: "
                      f"ij1 {row[column]!r} != PyFiji {ours[column]!r}")
    cells = agree + disagree
    print(f"{len(rows)} rows, {cells} cells: {agree} agree, {disagree} disagree, "
          f"{refused} rows refused")
    return 1 if disagree or refused else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build every specimen under build/ and list its digest")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/convolver_reference.js under jjs")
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
