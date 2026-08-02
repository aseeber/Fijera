"""Compare PyFiji's `Process ▸ Filters ▸ Mean 3D...` against ij1's own answer.

Three commands, in this order:

    python tools/filters3d_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/filters3d_reference.js
    python tools/filters3d_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** —
`docs/agents/measuring.md` §3, the instrument #85 found and #86, #89 and #87 widened.
This file does the two Python-side halves: building the specimens, and diffing PyFiji's
three-dimensional filters against ij1's row by row. Findings in
`docs/wayfinder/filters3d.md` (#88).

NOTHING IS OPENED, FOR #87'S REASON AND ONE MORE
================================================

`Filters3D.filter` reads exactly one preference — `Prefs.getThreads()` at
`Filters3D.java:99` — and that value is not decoration here the way it was for the
blur: it is the **divisor** that sets the chunk boundaries at `:102`
(`dec = ceil(depth/n_cpus)`), so a run that had loaded the team's `IJ_Prefs.txt` would
have chunked this machine's way and said nothing about it. Resolving `ij.io.Opener`
loads that file (`measuring.md` §3's correction, #89), so no file is opened: both sides
build the specimens from the same **fill recipe** — a list of
`(z0, z1, y0, y1, x0, x1, value)` boxes — `in_md5` is the join, and the env table
records `ijPrefs` as empty **before and after** the whole sweep.

The extra reason is `ImageStack.create` (`ImageStack.java:653-660`), which goes through
`IJ.createImage` → `NewImage.createImage`. `NewImage`'s five static field initialisers
are `Prefs.getInt` calls, so a specimen that arrived through `Opener` would have taken
those from the file too — measured: resolving `ij.gui.NewImage`, `ij.ImageStack`,
`ij.plugin.Filters3D`, `ij.process.StackProcessor`, `ij.util.ArrayUtil`,
`ij.util.ThreadUtil`, `ij.plugin.ChannelSplitter` and `ij.plugin.RGBStackMerge` leaves
`Prefs.ijPrefs` at size 0.

WHAT EACH SPECIMEN SEPARATES
============================

A three-dimensional filter's specimens have to separate the **z** axis from the other
two, because that is where every one of this class's surprises lives.

    plain8    8-bit, 7x5x6. A hard vertical edge at x=3, an impulse in the flat field,
              both z-extreme slices different from the interior, and a plateau at
              **255** so `setVoxel`'s `value>255.0` clamp is live (`:436-438`).
    thin8     8-bit, 5x4x**1**. One slice, so every kernel with `vz>0` clips its whole
              z-extent away and `getNeighborhood`'s `k<sizez` test does all the work.
              Also the specimen where `dec = ceil(1/n_cpus) = 1` and 23 of 24 threads
              have nothing to do.
    two8      8-bit, 4x3x**2**. The smallest stack where a z-neighbourhood spans a
              boundary and neither slice is interior — so *every* voxel is an edge
              voxel in z, which is `getMean`'s divide-by-a-smaller-`size` arm.
    imp16     16-bit, 6x4x5, half of it at **65535** with one voxel at 65534, so
              `setVoxel`'s 16-bit clamp separates from its `(short)(value+0.5)` cast.
    f32       32-bit float, 4x5x6, spanning -1000 to 1e6 with a 0.1 in it. The one
              specimen where `setVoxel` does **no** clamping at all (`:447-449` is a
              bare `(float)value`), so a negative variance can reach a pixel.
    nan32     32-bit float, 5x4x4, carrying `0x7FC0DEAD`, both infinities and a
              negative zero. Every one of `ArrayUtil`'s six statistics answers NaN
              differently, and three of them answer it **by position**:
              `getMinimum`/`getMaximum` seed from `values[0]` and then use `<`/`>`,
              which NaN fails, so a NaN at index 0 wins and a NaN anywhere else is
              skipped; `isMaximum` stops at the first element that is not `<= val`.
    wide32    32-bit float, 5x3x4: every voxel 1e7 except one at 1e7+1. **This is the
              variance specimen**, and the finding is sharper than "unstable formula".
              `getVariance` accumulates `total2 += values[i] * values[i]`
              (`ArrayUtil.java:135`) where `values[i]` is a **float**, so the square is
              a *float32* multiply before it reaches the float64 accumulator: 1e14
              needs 47 bits and float32 has 24, so each term is wrong by about 1e7
              while `total*total/size` is computed exactly in double. Measured: the
              variance of three voxels whose true variance is 1/3 comes back as
              **-1046224**, negative and six orders of magnitude out. A transcription
              that squared in float64 would be more accurate and wrong.
    infs32    32-bit float, 4x3x3: +Infinity and -Infinity **adjacent in x**, with a
              `0x7FC0DEAD` beside both. `inf + -inf` mints this platform's own NaN
              (`0xfff8000000000000`, so `0xffc00000` once narrowed), while a payload
              NaN already in the accumulator survives — so one specimen holds both a
              minted and a copied payload, and `payloads` counts them.
    deep8     8-bit, 3x3x9. Nine slices, so the chunking has a different shape at
              every thread count in the `threads` group: `dec` is 9, 5, 3, 2, 1 at 1,
              2, 3, 5 and 9+ threads and only the last covers exactly.
    rgb       24-bit RGB, 5x4x4, with one **alpha-0** voxel. The RGB arm splits into
              three byte stacks and merges through `ColorProcessor.setRGB`, which
              forces `0xff000000` (`ColorProcessor.java:578`) — so the alpha byte does
              **not** survive, unlike the blur's, where `resetMask` writes one channel
              at a time. And `splitRGB(stack, false)` **empties the stack it was
              given**, which is why every row of that group records `insize`.

Every voxel is explicit arithmetic — no RNG. The specimens are not committed (they live
under `build/`, which is gitignored); `--compare` rebuilds them and checks each digest
against the column the reference recorded.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import struct
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "filters3d-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "filters3d-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "filters3d-env.tsv"

#: ij1's four `getBitDepth()` answers, and the numpy dtype each specimen is built in.
#: 24 is RGB, which occupies 32 bits — `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The specimens, as `(bits, depth, height, width, fills)`. A fill is
#: `(z0, z1, y0, y1, x0, x1, value)` over the half-open box, applied in order, and the
#: first fill of every specimen covers the whole volume. **The same list is in
#: `tools/filters3d_reference.js`**, and `in_md5` is what says so.
#:
#: A value written as a `("bits", n)` pair is a **float32 bit pattern**, which is the
#: only way to put a chosen NaN payload or a negative zero in a specimen and have both
#: languages agree on it.
SPECIMENS: dict[str, tuple[int, int, int, int, tuple]] = {
    "plain8": (8, 6, 5, 7, (
        (0, 6, 0, 5, 0, 7, 10),         # the flat field
        (0, 6, 0, 5, 3, 7, 200),        # a hard vertical edge at x=3
        (2, 3, 2, 3, 1, 2, 255),        # an impulse inside the flat field, mid-stack
        (0, 1, 0, 5, 0, 7, 40),         # the first slice, all of it different
        (5, 6, 0, 5, 0, 7, 250),        # and the last, near the 255 clamp
        (1, 4, 3, 5, 4, 6, 255),        # a plateau at the ceiling
    )),
    "thin8": (8, 1, 4, 5, (
        (0, 1, 0, 4, 0, 5, 20),
        (0, 1, 1, 2, 1, 2, 250),
        (0, 1, 0, 4, 3, 4, 90),
        (0, 1, 0, 1, 4, 5, 0),
    )),
    "two8": (8, 2, 3, 4, (
        (0, 2, 0, 3, 0, 4, 30),
        (0, 1, 0, 3, 0, 2, 210),
        (1, 2, 2, 3, 3, 4, 255),
        (1, 2, 0, 1, 0, 1, 0),
    )),
    "imp16": (16, 5, 4, 6, (
        (0, 5, 0, 4, 0, 6, 65535),      # the ceiling, so setVoxel's clamp is live
        (0, 5, 0, 4, 3, 6, 3),
        (2, 3, 1, 2, 4, 5, 65534),      # one count below, to separate clamp from cast
        (0, 1, 2, 4, 0, 2, 0),          # a hole at the floor on the first slice
        (4, 5, 0, 4, 0, 6, 1000),
    )),
    "f32": (32, 6, 5, 4, (
        (0, 6, 0, 5, 0, 4, -1000.0),
        (0, 6, 0, 5, 2, 4, 1000000.0),
        (3, 4, 2, 3, 1, 2, 0.25),
        (0, 1, 0, 1, 0, 1, -0.5),
        (4, 6, 1, 4, 0, 2, 0.1),        # not representable in float32; both sides round
    )),
    "nan32": (32, 4, 4, 5, (
        (0, 4, 0, 4, 0, 5, 1.0),
        (1, 2, 1, 2, 2, 3, ("bits", 0x7FC0DEAD)),   # an explicit NaN payload
        (1, 2, 2, 3, 3, 4, ("bits", 0x7F800000)),   # +Infinity
        (2, 3, 1, 2, 1, 2, ("bits", 0xFF800000)),   # -Infinity
        (0, 1, 0, 1, 0, 1, ("bits", 0x80000000)),   # -0.0, at index 0 of every scan
        (3, 4, 2, 4, 3, 5, 4.0),
    )),
    "wide32": (32, 4, 3, 5, (
        (0, 4, 0, 3, 0, 5, 10000000.0),
        (2, 3, 1, 2, 2, 3, 10000001.0),  # +1 ulp: the variance's cancellation specimen
    )),
    "infs32": (32, 3, 3, 4, (
        (0, 3, 0, 3, 0, 4, 1.0),
        (1, 2, 1, 2, 1, 2, ("bits", 0x7F800000)),   # +Infinity
        (1, 2, 1, 2, 2, 3, ("bits", 0xFF800000)),   # -Infinity, adjacent in x
        (1, 2, 0, 1, 1, 2, ("bits", 0x7FC0DEAD)),   # and a payload NaN beside both
    )),
    "deep8": (8, 9, 3, 3, (
        (0, 9, 0, 3, 0, 3, 50),
        (0, 1, 0, 3, 0, 3, 0),          # every slice distinguishable, so a chunk
        (1, 2, 0, 3, 0, 3, 20),         # boundary that moved would show
        (2, 3, 0, 3, 0, 3, 40),
        (3, 4, 0, 3, 0, 3, 60),
        (4, 5, 0, 3, 0, 3, 80),
        (5, 6, 0, 3, 0, 3, 100),
        (6, 7, 0, 3, 0, 3, 120),
        (7, 8, 0, 3, 0, 3, 140),
        (8, 9, 0, 3, 0, 3, 255),
    )),
    "rgb": (24, 4, 4, 5, (
        (0, 4, 0, 4, 0, 5, 0xFF0A14C8),             # a=255 r=10 g=20 b=200
        (0, 4, 0, 4, 3, 5, 0xFFC81400),             # a=255 r=200 g=20 b=0
        (1, 2, 1, 2, 1, 2, 0xFFFFFFFF),
        (2, 3, 2, 3, 2, 3, 0x00FFFFFF),             # alpha 0, which the merge destroys
    )),
}

SPECIMEN_ORDER = ("plain8", "thin8", "two8", "imp16", "f32", "nan32", "wide32",
                  "infs32", "deep8", "rgb")

#: `Filters3D`'s six constants (`Filters3D.java:16`). `MAXLOCAL` is in the table because
#: `StackProcessor.filter3D` has a case for it and `Filters3D.filter` **does not** — the
#: `if` at `:90` lists five, so `filter(stack, MAXLOCAL, ...)` falls past the `if` and
#: returns `null`. Measured, not read.
MEAN, MEDIAN, MIN, MAX, VAR, MAXLOCAL = 10, 11, 12, 13, 14, 15

FILTER_NAMES = {MEAN: "mean", MEDIAN: "median", MIN: "min", MAX: "max", VAR: "var",
                MAXLOCAL: "maxlocal"}

#: The `(vx, vy, vz)` triples the sweep drives, and **the same list is in the
#: reference**. Each one is here for a reason the kernel's shape gives it:
#:
#:   (0,0,0)      `rx2` is set to 0 rather than `1/0` (`StackProcessor.java:231-245`),
#:                so `dist` is 0 everywhere and the 1-cell kernel is the identity.
#:   (0.5,0.5,0.5) `vx = ceil(0.5) = 1` so the kernel is 3x3x3, but `rx2 = 1/0.25 = 4`
#:                so `dist = 4(i²+j²+k²) <= 1` admits only the centre. **A 0.5 radius
#:                is the identity**, which is the plugin's own FIXME answered.
#:   (1,1,1)      the 3-D six-neighbour plus: 7 cells of 27.
#:   (1,1,30)     smFRETanalyzer's call. 3x3x61 = 549 cells, **65** of them set: the
#:                61-voxel z line, plus the four in-plane arms at k=0 only, because
#:                `1 - k²/900 < 1` for every other k.
#:   (2,2,2)      33 of 125 — the first radius where the ellipsoid is not a plus.
#:   (1.5,1.5,0)  a fractional radius with a zero beside it: `vz=0` makes the kernel one
#:                slice deep, so this is a purely in-plane filter through a 3-D door.
#:   (2,1,0.5)    anisotropic in all three axes, and `vz=1` with `rz2=4`.
#:   (0,0,3)      **z only** — 1x1x7, which is what the ticket called the smFRET call
#:                and is a different filter from it.
#:   (3,3,0)      a wide in-plane disc, so `nb` is large where the stack is thin.
RADII = ((0.0, 0.0, 0.0), (0.5, 0.5, 0.5), (1.0, 1.0, 1.0), (1.0, 1.0, 30.0),
         (2.0, 2.0, 2.0), (1.5, 1.5, 0.0), (2.0, 1.0, 0.5), (0.0, 0.0, 3.0),
         (3.0, 3.0, 0.0))

#: The `stats` group's inputs to `ij.util.ArrayUtil`, as `(size, values)`.
#:
#: **`size` is separate from the array's length on purpose**, because `ArrayUtil` keeps
#: them separate and `getNeighborhood` is what makes them differ: it allocates
#: `new ArrayUtil(nbval)` for the *whole* kernel and then `setSize(index)` down to
#: however many voxels were in bounds (`StackProcessor.java:345,365`). Every statistic
#: reads `size` and ignores the tail — and `sort()` takes a **different branch** when
#: `size < values.length` (`ArrayUtil.java:76-83`), copying the head out, sorting it and
#: copying it back, which leaves the tail where it was.
STATS: dict[str, tuple[int, tuple]] = {
    "one": (1, (7.0,)),                         # size==1: getVariance returns 0 flat
    "pair": (2, (3.0, 4.0)),                    # even, so medianSort averages
    "triple": (3, (5.0, 1.0, 9.0)),             # odd
    "sorted": (5, (1.0, 2.0, 3.0, 4.0, 5.0)),
    "reversed": (5, (5.0, 4.0, 3.0, 2.0, 1.0)),
    "dupes": (6, (2.0, 2.0, 2.0, 2.0, 2.0, 2.0)),
    "tail": (3, (10.0, 20.0, 30.0, 999.0, -999.0)),     # size < length: the sort branch
    "tail4": (4, (4.0, 3.0, 2.0, 1.0, 99.0)),           # size < length AND even
    "negs": (4, (-5.0, -1.0, -9.0, -3.0)),
    "wide": (3, (10000000.0, 10000001.0, 10000000.0)),  # the cancellation case
    "nanfirst": (4, (("bits", 0x7FC0DEAD), 1.0, 2.0, 3.0)),
    "nanmid": (4, (1.0, ("bits", 0x7FC0DEAD), 2.0, 3.0)),
    "infs": (4, (("bits", 0x7F800000), 1.0, ("bits", 0xFF800000), 2.0)),
    "zeros": (3, (("bits", 0x80000000), 0.0, ("bits", 0x80000000))),
    "frac": (4, (0.1, 0.2, 0.3, 0.4)),          # none representable in float32
}

STATS_ORDER = tuple(STATS)

#: `isMaximum(val)`'s argument, swept per `stats` row. `ArrayUtil.java:86-95` walks
#: while `values[i] <= val` and returns true only if it reached the end, so a NaN
#: anywhere stops the walk and the answer is false.
IS_MAXIMUM_ARGS = (0.0, 3.0, 1e7 + 1.0, float("inf"))

#: The values the `voxel` group pushes through `ImageStack.setVoxel` and reads back.
#: `("bits", n)` is a float32 bit pattern; everything else is a Java `double` literal.
#:
#: The 8- and 16-bit arms clamp and then do `(byte)(value+0.5)` — a **double** add
#: followed by a truncating narrowing cast, so `254.5` goes to 255 and `254.49` to 254,
#: and NaN takes neither clamp (`NaN>255.0` and `NaN<0.0` are both false) so
#: `(byte)(NaN+0.5)` is **0**. The 32-bit arm is a bare `(float)value` with no clamp at
#: all, and the 24-bit arm an `(int)value`, which truncates toward zero.
VOXEL_VALUES = (0.0, 1.0, 0.4, 0.5, 0.6, 127.5, 128.5, 254.49, 254.5, 255.0, 255.4,
                255.5, 256.0, 65534.5, 65535.4, 65536.0, -0.4, -0.5, -1.0, -1000.0,
                1e7, 0.1, ("bits", 0x7FC0DEAD), ("bits", 0x7F800000),
                ("bits", 0xFF800000), ("bits", 0x80000000))


def _value(v):
    """A recipe value: `("bits", n)` is a float32 bit pattern, anything else itself."""
    if isinstance(v, tuple):
        return struct.unpack("<f", struct.pack("<I", v[1]))[0]
    return v


def build(name: str) -> np.ndarray:
    """One specimen, from the fill recipe above — shape `(depth, height, width)`."""
    bits, d, h, w, fills = SPECIMENS[name]
    out = np.zeros((d, h, w), dtype=DTYPE[bits])
    for z0, z1, y0, y1, x0, x1, value in fills:
        out[z0:z1, y0:y1, x0:x1] = _value(value)
    return out


def build_stats(name: str) -> tuple[int, np.ndarray]:
    """One `stats` input as `(size, float32 values)` — the array is the full length."""
    size, values = STATS[name]
    return size, np.array([_value(v) for v in values], dtype=np.float32)


def digest(a) -> str:
    """The pixel digest both sides record — little-endian raw bytes in C order.

    A stack's bytes are slice 0 first, which is the order the reference's
    `ByteBuffer` puts them in, so an untouched specimen agrees and an edited builder
    does not.
    """
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def qnan(a: np.ndarray, bits: int) -> tuple[str, int]:
    """The digest with every NaN rewritten to `0x7fc00000`, and how many payloads.

    #87's instrument, and this ticket needs it for a different reason. There, the
    payload was the JIT's register allocation and could not be reproduced at all. Here
    every NaN a filter emits is either **copied** from a sample (min/max/median) or
    **minted** by an arithmetic operation on doubles that then narrows to float — and
    `0.0/0.0` and `inf-inf` mint the platform's NaN, not a specified one. So the two
    columns exist to say which of those a row is doing rather than to excuse it: a row
    whose payloads survive is copying, a row that canonicalises to `0x7fc00000` is
    minting.
    """
    if bits != 32:
        return digest(a), 0
    words = np.ascontiguousarray(a, dtype=np.float32).view(np.uint32).copy()
    is_nan = (words & 0x7FFFFFFF) > 0x7F800000
    count = len(np.unique(words[is_nan]))
    words[is_nan] = 0x7FC00000
    return hashlib.md5(words.tobytes()).hexdigest(), count


def probe_points(w: int, h: int, d: int) -> tuple[tuple[int, int, int], ...]:
    """The nine voxels every stack row records in full, from the shape alone.

    The two z-extreme slices first, because that is the ticket's own question — ij1
    shrinks the neighbourhood at a boundary rather than padding it, so the first and
    last slices of a movie are averaged over fewer frames than the middle, and an
    off-by-one in `getNeighborhood`'s `k>=0 && k<sizez` shows up here before anywhere
    else. `md5` is what discriminates; these are so a failure can be read without
    re-running anything.
    """
    return ((0, 0, 0), (w - 1, h - 1, 0), (0, 0, d - 1), (w - 1, h - 1, d - 1),
            (w // 2, h // 2, d // 2), (1 % w, 1 % h, 1 % d),
            (w // 3, h // 4, 0), (w - 1, 0, d // 2), (0, h - 1, d - 1))


def probe(a: np.ndarray, bits: int) -> str:
    """The nine probes, formatted as the reference formats them.

    Float voxels go out as their **float32 bit pattern**, not as a decimal: a NaN has no
    decimal spelling that survives a round trip, `-0.0` and `0.0` have the same one, and
    the whole point of a variance row is that the last bit agrees.
    """
    d, h, w = a.shape
    out = []
    for x, y, z in probe_points(w, h, d):
        v = a[z, y, x]
        if bits == 32:
            out.append(f"{np.float32(v).view(np.uint32):08x}")
        elif bits == 24:
            out.append(f"{int(v):08x}")
        else:
            out.append(str(int(v)))
    return "|".join(out)


def bits64(x: float) -> str:
    """A Java `double`'s raw bits, which is how the `stats` group records an answer.

    `_js` below reproduces Nashorn's *printing* and is what a human reads; this is what
    is asserted. `getMean` divides a float64 accumulation by an `int` and `getVariance`
    subtracts two numbers of the same magnitude, so the answers differ from a stable
    formulation in the last few bits and a decimal column would round the difference
    away.
    """
    return f"{np.float64(x).view(np.uint64):016x}"


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads these files — both sides build from the recipe — so this is
    a **listing**, and its job is to make a recipe edit visible as a changed digest
    before the jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits = SPECIMENS[name][0]
        d, h, w = a.shape
        print(f"{name:8s} {w:2d}x{h:<2d}x{d:<2d} {bits:2d}-bit  {digest(a)}  "
              f"probe={probe(a, bits)}")
    for name in STATS_ORDER:
        size, values = build_stats(name)
        print(f"{name:9s} size={size} of {len(values):<2d}  {digest(values)}")
    print(f"\n{len(SPECIMENS)} specimens and {len(STATS)} stats inputs under {SYNTH}")
    return 0


# ---------------------------------------------------------------------------
# --compare
# ---------------------------------------------------------------------------

#: What the reference records about the *outcome* of a row, and therefore what
#: `--compare` reads. Asserted against the reference's header in
#: `tests/test_filters3d.py`, because a column quietly dropped from one side still
#: reports "every cell agrees".
RESULT_COLUMNS = ("outcome", "out_md5", "qnan_md5", "payloads", "nan", "probe",
                  "outbits", "outdepth", "insize", "range", "klen", "knb", "k_md5",
                  "mean", "median", "min", "max", "var", "ismax")

#: The columns that describe the *input* — the recipe half of the join.
INPUT_COLUMNS = ("specimen", "in_md5", "w", "h", "d", "bits")


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run the jjs step first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def _stack(name: str):
    """One specimen as a PyFiji `Stack`, freshly built.

    Fresh per row, because `filter3D` writes into its output and the RGB arm **empties
    its input** — a shared specimen would make the second row of that group measure the
    first row's leftovers.
    """
    from pyfiji.ij1 import image_plus, image_stack
    bits = SPECIMENS[name][0]
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
                  24: image_plus.COLOR_RGB}[bits]
    return image_stack.Stack.of(build(name), image_type)


def _stack_cells(out, bits: int) -> dict[str, str]:
    """The observables a stack row records."""
    volume = out.volume()
    qnan_md5, payloads = qnan(volume, bits)
    return {"out_md5": digest(volume), "qnan_md5": qnan_md5,
            "payloads": str(payloads),
            "nan": str(int(np.isnan(volume).sum())) if bits == 32 else "-",
            "probe": probe(volume, bits), "outbits": str(out.bit_depth),
            "outdepth": str(out.size())}


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Run PyFiji's `Filters3D` for one reference row.

    Returns the same cells the reference records, or a `note` naming the branch that
    refused. Kept here rather than in the test so `--compare` and
    `tests/test_filters3d.py` cannot drift apart on how a row is driven.
    """
    from pyfiji.ij1 import array_util, filters3d, image_stack, stack_processor

    group = row["group"]
    blank = {c: "-" for c in RESULT_COLUMNS}

    if group == "kernel":
        ker = stack_processor.create_kernel_ellipsoid(
            np.float32(row["radx"]), np.float32(row["rady"]), np.float32(row["radz"]))
        return dict(blank, outcome="OK", klen=str(ker.size), knb=str(int(ker.sum())),
                    k_md5=digest(ker.astype(np.int32)))

    if group == "stats":
        size, values = build_stats(row["specimen"])
        tab = array_util.ArrayUtil(values.copy())
        tab.set_size(size)
        cells = {"mean": bits64(tab.get_mean()), "min": bits64(tab.get_minimum()),
                 "max": bits64(tab.get_maximum()),
                 "var": bits64(tab.get_variance()),
                 "ismax": "true" if tab.is_maximum(float(row["value"])) else "false"}
        # `medianSort` **sorts in place**, so it goes last: on a `size < length` row it
        # rewrites the head of the array and leaves the tail, which is the branch
        # `tail` and `tail4` are for. Reading the other five first is what ij1's own
        # caller order does too — `filter3D` calls exactly one of them per voxel.
        cells["median"] = bits64(tab.median_sort())
        return dict(blank, outcome="OK", **cells)

    if group == "voxel":
        bits = int(row["bits"])
        st = image_stack.create(int(row["w"]), int(row["h"]), int(row["d"]), bits)
        value = float(row["value"]) if row["value"] != "-" else 0.0
        if row["valuebits"] != "-":
            value = struct.unpack("<f", struct.pack("<I", int(row["valuebits"], 16)))[0]
        st.set_voxel(1, 0, 0, value)
        return dict(blank, outcome="OK", **_stack_cells(st, bits))

    if group == "create":
        bits = int(row["bits"])
        st = image_stack.create(int(row["w"]), int(row["h"]), int(row["d"]), bits)
        return dict(blank, outcome="OK", insize=str(st.size()),
                    range=f"{_js(st.dmin)}/{_js(st.dmax)}",
                    **_stack_cells(st, bits))

    bits = int(row["bits"])
    st = _stack(row["specimen"])
    radx, rady, radz = (np.float32(row[k]) for k in ("radx", "rady", "radz"))
    which = int(row["filter"])
    try:
        if group in ("sweep", "threads", "rgb"):
            out = filters3d.filter(st, which, radx, rady, radz,
                                   threads=int(row["threads"]))
        elif group == "chunk":
            out = image_stack.create(st.width, st.height, st.size(),
                                     32 if which == VAR else bits)
            stack_processor.StackProcessor(st).filter3D(
                out, radx, rady, radz, int(row["zmin"]), int(row["zmax"]), which)
        else:
            return dict(blank, outcome="NOT RUN", note=f"no group {group}")
    except filters3d.NotTranscribed as exc:
        return dict(blank, outcome="REFUSED", note=str(exc).split(" — ")[0])

    if out is None:                             # `Filters3D.filter` at MAXLOCAL
        return dict(blank, outcome="NULL", insize=str(st.size()))
    outbits = out.bit_depth
    return dict(blank, outcome="OK", insize=str(st.size()),
                **_stack_cells(out, outbits))


def _js(x: float) -> str:
    """Nashorn prints a Java `double` as a **JavaScript** number.

    `measuring.md` §1's rule, and the two-line version `tests/test_readers.py` calls
    `_js`: a `1.0` written into a TSV comes out `1`, a `-0.0` comes out `0`.
    """
    x = float(x)
    if x != x:
        return "NaN"
    if x in (float("inf"), float("-inf")):
        return "Infinity" if x > 0 else "-Infinity"
    if x == int(x) and abs(x) < 1e21:
        return str(int(x))
    return repr(x)


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say what it refused."""
    sys.path.insert(0, str(REPO / "src"))
    rows = read_reference()

    # **Both recipes, not just the volumes.** The `stats` group's fifteen inputs are
    # joined by `in_md5` for the same reason the specimens are, and leaving them out is
    # how a recipe edit becomes a silent re-baselining of sixty rows.
    seen = {name: digest(build(name)) for name in SPECIMENS}
    seen.update({name: digest(build_stats(name)[1]) for name in STATS})
    stale = {r["specimen"] for r in rows
             if r["specimen"] != "-" and seen.get(r["specimen"]) != r["in_md5"]}
    if stale:
        raise SystemExit(
            f"specimen digest disagrees with the reference for {sorted(stale)} — the "
            f"recipe changed since the reference ran; re-run both steps")

    bad, skipped, cells = [], collections.Counter(), 0
    for r in rows:
        got = pyfiji_row(r)
        if got["outcome"] in ("REFUSED", "NOT RUN"):
            skipped[f'{got["outcome"]}: {got.get("note")}'] += 1
            continue
        diff = [c for c in RESULT_COLUMNS if str(r[c]) != str(got.get(c))]
        cells += len(RESULT_COLUMNS)
        if diff:
            bad.append((r, got, diff))

    ok = len(rows) - sum(skipped.values()) - len(bad)
    print(f"{len(rows)} reference rows, {cells} cells: {ok} rows agree, "
          f"{len(bad)} disagree, {sum(skipped.values())} not answerable")
    for reason, n in skipped.most_common():
        print(f"    {n:4d}  {reason}")
    for r, got, diff in bad[:25]:
        where = " ".join(f'{c}={r[c]!r}->{got.get(c)!r}' for c in diff)
        print(f'  {r["group"]:8s} {r["specimen"]:7s} {r["door"]:16s} '
              f'f={r["filter"]:<3} r={r["radx"]}/{r["rady"]}/{r["radz"]:<5} '
              f'thr={r["threads"]:<3} z={r["zmin"]}:{r["zmax"]:<4}  {where}')
    if len(bad) > 25:
        print(f"  ... and {len(bad) - 25} more")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/filters3d-synth")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, row by row")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
