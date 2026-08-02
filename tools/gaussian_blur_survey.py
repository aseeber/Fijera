"""Compare PyFiji's `Process ▸ Filters ▸ Gaussian Blur...` against ij1's own answer.

Three commands, in this order:

    python tools/gaussian_blur_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/gaussian_blur_reference.js
    python tools/gaussian_blur_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running** —
`docs/agents/measuring.md` §3, the instrument #85 found and #86 and #89 widened. This
file does the two Python-side halves: building the specimens, and diffing PyFiji's
blur against ij1's row by row. Findings in `docs/wayfinder/gaussian-blur.md` (#87).

NOTHING IS OPENED, BECAUSE `ij.io.Opener` LOADS THE PREFERENCES
==============================================================

Every earlier reference here that needed pixels wrote a TIFF with `tifffile` and
opened it with `ij.io.Opener`. This one does not, for two reasons #89 paid for:

* **Resolving `ij.io.Opener` loads this machine's `IJ_Prefs.txt`** — its static
  initialiser reaches `Menus.getCommands()` → `IJ.init()` → `Prefs.load`
  (`measuring.md` §3's correction). `GaussianBlur` reads exactly one preference,
  `Prefs.getThreads()` at `GaussianBlur.java:277`, and a run that had loaded the
  team's file would measure the team's thread count without saying so.
* **A file arrives with a display range**, and the display range is one of the
  things under test here: `toFloat`/`setPixels` leave a 16-bit image's range at its
  *pre-blur* value and a 32-bit image's at its *post-blur* value (§3 of the
  findings), which is only visible if the reference controls what the range was
  before the call.

So both sides build the specimens from the same **fill recipe** — a list of
`(y0, y1, x0, x1, value)` rectangles — and `in_md5` is the join, the same two-language
arrangement #89 used. A drift in either builder turns `--compare` red at the digest
instead of silently re-baselining a writer column.

WHAT EACH SPECIMEN SEPARATES
============================

    plain8    8-bit, 24x16 (non-square, so an x/y swap shows). A hard vertical edge
              at x=8 between 10 and 200, an impulse at the floor's interior, a
              corner impulse — the corner is where ij1's edge-extension rule gives a
              pixel the most weight — and a plateau. `ByteProcessor`, so the
              accuracy expression's `0.002` arm.
    tiny8     8-bit, **5x3**. The only specimen where `reduceBy` hits its second
              clamp: `Math.min((int)Math.floor(sigma/4), length)` (`:246-248`) is
              `length` here for every sigma above 20, and `maxRadius` is bumped to 50
              by `makeGaussianKernel:520` from a line that is 5 pixels long.
    imp16     16-bit, 24x16, half of it at **65535**. `ShortProcessor.setPixels`
              clamps at `65535f` after adding `0.5f`, so a region already at the
              ceiling is the only way to reach that line from here — a Gaussian
              kernel has no negative lobe, so no blur of non-negative pixels can
              undershoot 0 or overshoot the input maximum by more than float32
              rounding.
    f32       32-bit float, **16x24** — plain8's shape transposed, which is what
              catches a width/height swap in the y-direction pass. Spans -1000 to
              1e6, so the float32 accumulation in `convolveLine` loses low bits in a
              way an 8-bit specimen cannot show.
    zero32    32-bit float, 8x6, **all zeros**. `FloatProcessor.setMinAndMax(0,0)`
              is not a range, it is a call to `resetMinAndMax()` (`:120-123`), so
              this is the one specimen whose display range comes back *unset*.
    nan32     32-bit float, 12x8, carrying `0x7fc0dead`, both infinities and a
              negative zero. NaN spreads over the kernel radius and `findMinAndMax`
              skips it (`FloatProcessor.java:94-101`), so the display range is
              computed from the finite remainder; `inf - inf` inside the convolution
              makes a NaN of its own. The payload is explicit rather than `0.0/0.0`,
              which #89 found is the CPU's NaN and not a specification.
    wide32    32-bit float, 16x12, with 1e7 beside 1.0. The ulp at 1e7 is exactly 1.0,
              so what float32 loses here is not the sample but the **weighted term**:
              `result += kern[k]*v` adds a fraction of a count to an accumulator of
              1e7 and it vanishes below half an ulp. In float64 it survives, so this
              specimen is the one that fails if the transcription accumulates wide.
    rgb       24-bit RGB, 24x16. Three channels through the same `blurFloat`, and
              `ColorProcessor.setPixels` writes each back through a `resetMask` — so
              one pixel has **alpha 0**, which must survive the blur untouched.

Every pixel is explicit arithmetic — no RNG. The specimens are not committed (they
live under `build/`, which is gitignored); `--compare` rebuilds them and checks each
digest against the column the reference recorded.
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
SYNTH = REPO / "build" / "gaussian-blur-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "gaussian-blur-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "gaussian-blur-env.tsv"

#: ij1's four `getBitDepth()` answers, and the numpy dtype each specimen is built in.
#: 24 is RGB, which occupies 32 bits — `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The specimens, as `(bits, height, width, fills)`. A fill is
#: `(y0, y1, x0, x1, value)` over the half-open box, applied in order, and the first
#: fill of every specimen covers the whole plane. **The same list is in
#: `tools/gaussian_blur_reference.js`**, and `in_md5` is what says so.
#:
#: A float value written as an `int` in a `("bits", n)` pair is a **float32 bit
#: pattern**, which is the only way to put a chosen NaN payload or a negative zero in
#: a specimen and have both languages agree on it.
SPECIMENS: dict[str, tuple[int, int, int, tuple]] = {
    "plain8": (8, 16, 24, (
        (0, 16, 0, 24, 10),         # the flat left field
        (0, 16, 8, 24, 200),        # a hard vertical edge at x=8
        (4, 5, 3, 4, 255),          # an impulse inside the flat field
        (0, 1, 0, 1, 255),          # the corner, which edge extension weights most
        (15, 16, 23, 24, 0),        # the opposite corner at the floor
        (8, 12, 12, 18, 60),        # a plateau on the bright side
    )),
    "tiny8": (8, 3, 5, (
        (0, 3, 0, 5, 20),
        (1, 2, 1, 2, 250),
        (0, 3, 3, 4, 90),
        (0, 1, 4, 5, 0),
    )),
    "imp16": (16, 16, 24, (
        (0, 16, 0, 24, 65535),      # the ceiling, so setPixels' 65535f clamp is live
        (0, 16, 12, 24, 3),
        (2, 3, 20, 21, 65534),      # one count below, to separate clamp from cast
        (9, 12, 2, 6, 0),           # a hole at the floor
    )),
    "f32": (32, 24, 16, (
        (0, 24, 0, 16, -1000.0),
        (0, 24, 8, 16, 1000000.0),
        (5, 6, 3, 4, 0.25),
        (0, 1, 0, 1, -0.5),
        (12, 16, 4, 10, 0.1),       # not representable in float32; both sides round it
    )),
    "zero32": (32, 6, 8, (
        (0, 6, 0, 8, 0.0),
    )),
    "nan32": (32, 8, 12, (
        (0, 8, 0, 12, 1.0),
        (3, 4, 4, 5, ("bits", 0x7FC0DEAD)),     # an explicit NaN payload
        (3, 4, 7, 8, ("bits", 0x7F800000)),     # +Infinity
        (5, 6, 2, 3, ("bits", 0xFF800000)),     # -Infinity
        (0, 1, 11, 12, ("bits", 0x80000000)),   # -0.0
        (6, 8, 8, 12, 4.0),
    )),
    "wide32": (32, 12, 16, (
        (0, 12, 0, 16, 1.0),
        (0, 12, 6, 10, 10000000.0),             # 1e7 beside 1.0: float32 drops the 1
        (11, 12, 15, 16, -10000000.0),
    )),
    "rgb": (24, 16, 24, (
        (0, 16, 0, 24, 0xFF0A14C8),             # a=255 r=10 g=20 b=200
        (0, 16, 12, 24, 0xFFC81400),            # a=255 r=200 g=20 b=0
        (3, 4, 5, 6, 0xFFFFFFFF),
        (10, 11, 2, 3, 0x00FFFFFF),             # alpha 0, which the blur must keep
    )),
}


#: The `lines` group's four 16-point inputs, and **the same list is in the reference's
#: `LINES`**. One line each for the three private statics `blur1Direction` calls, so a
#: disagreement in the composed path can be attributed to one of them instead of to "the
#: downscaling arm". `("bits", n)` is a float32 bit pattern, as above.
#:
#: `nanline` is why this group exists: the first comparison agreed on 503 of 510 rows and
#: the seven that did not were all NaN **payloads** on the downscaling path.
LINES: dict[str, tuple] = {
    "ramp": tuple(range(16)),
    "edge": (0,) * 8 + (100,) * 8,
    "nanline": (1, 2, ("bits", 0x7FC0DEAD), 4, 5, ("bits", 0x7F800000), 7, 8,
                ("bits", 0xFF800000), 10, ("bits", 0x80000000), 12, 13, 14, 15, 16),
    "wideline": (1, 1, 1, 1, 1, 1, 10000000, 10000000, 10000000, 10000000, 1, 1, 1, 1,
                 1, -10000000),
}

#: `blur1Direction`'s own arithmetic for a 16-point line at `reduceBy == 3`, so the
#: reference and this file drive the three statics with identical arguments.
LINE_LENGTH = 16
LINE_REDUCE_BY = 3
LINE_UNSCALED0 = -9
LINE_NEW_LENGTH = (LINE_LENGTH + LINE_REDUCE_BY - 1) // LINE_REDUCE_BY + 2 * 3


def build_line(name: str) -> np.ndarray:
    """One `lines` input, from the recipe above."""
    out = np.zeros(LINE_LENGTH, dtype=np.float32)
    for i, value in enumerate(LINES[name]):
        if isinstance(value, tuple):
            value = struct.unpack("<f", struct.pack("<I", value[1]))[0]
        out[i] = value
    return out


def build(name: str) -> np.ndarray:
    """One specimen, from the fill recipe above."""
    bits, h, w, fills = SPECIMENS[name]
    out = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, value in fills:
        if isinstance(value, tuple):            # ("bits", n) — a float32 bit pattern
            value = struct.unpack("<f", struct.pack("<I", value[1]))[0]
        out[y0:y1, x0:x1] = value
    return out


def digest(a) -> str:
    """The pixel digest both sides record — little-endian raw bytes in C order.

    The same bytes `numpy.tobytes()` produces and the same ones the reference's
    `pixelDigest` writes into a `ByteBuffer`, so an untouched specimen agrees and an
    edited builder does not.
    """
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def qnan(a: np.ndarray, bits: int) -> tuple[str, int]:
    """The digest with every NaN rewritten to `0x7fc00000`, and how many payloads there
    were.

    The strongest digest that is a property of the **algorithm** rather than of the JIT:
    which of two NaNs survives an addition is whichever operand the compiler put in the
    destination register, and ij1 answers it two different ways at two indices of one
    line. So the payloads are canonicalised here and `payloads` is what tells `--compare`
    whether the raw digest is answerable for this row at all.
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

    Corners first, because the corners are where ij1's out-of-image rule
    (*"out-of-image pixels have a value equal to the nearest edge pixel"*, the class
    javadoc) gives a pixel the most weight and where an off-by-one in `readFrom` or
    `writeTo` shows up first. `md5` is what discriminates; these are so a failure can
    be read without re-running anything.
    """
    return ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1),
            (w // 2, h // 2), (1, 1), (w // 3, h // 4), (w - 2, h // 2))


def probe(a: np.ndarray, bits: int) -> str:
    """The eight probes, formatted as the reference formats them.

    Float pixels go out as their **float32 bit pattern**, not as a decimal: a NaN has
    no decimal spelling that survives a round trip, `-0.0` and `0.0` have the same
    one, and the whole point of this row is that the last bit agrees.
    """
    h, w = a.shape
    out = []
    for x, y in probe_points(w, h):
        v = a[y, x]
        if bits == 32:
            # `.view`, not `struct.pack(float(v))`: a reinterpret cannot lose a NaN
            # payload where a widen-and-narrow round trip is only guaranteed not to on
            # this platform.
            out.append(f"{np.float32(v).view(np.uint32):08x}")
        elif bits == 24:
            out.append(f"{int(v):08x}")
        else:
            out.append(str(int(v)))
    return "|".join(out)


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads these files — both sides build from the recipe — so this
    is a **listing**, and its job is to make a recipe edit visible as a changed digest
    before the jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMENS:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits = SPECIMENS[name][0]
        print(f"{name:8s} {a.shape[1]:3d}x{a.shape[0]:<3d} {bits:2d}-bit  "
              f"{digest(a)}  probe={probe(a, bits)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
    return 0


# ---------------------------------------------------------------------------
# --compare
# ---------------------------------------------------------------------------

#: What the reference records about the *outcome* of a row, and therefore what
#: `--compare` reads. Asserted against the reference's header in
#: `tests/test_gaussian_blur.py`, because a column quietly dropped from one side
#: still reports "every cell agrees".
RESULT_COLUMNS = ("outcome", "out_md5", "qnan_md5", "payloads", "dmin", "dmax", "nan",
                  "probe", "kradius", "k0_md5", "k1_md5", "khead")

#: The four columns that carry a NaN's **bits**, and the only four this comparison ever
#: excuses. See `PAYLOAD_RULE` below and `gaussian_blur`'s module docstring: which of two
#: NaNs survives `a + b` is the JIT's register allocation, and ij1 answers it differently
#: at two indices of one line.
#:
#: **`payloads` is in the list because it is a *consequence* of the same choice** — how
#: many distinct payloads an output ends up carrying depends on which one won where, and
#: ij1's sigma-100 rows come back with two where a single-payload accumulation gives one.
#: Leaving it out would have made the exemption look narrower than it is.
PAYLOAD_COLUMNS = ("out_md5", "probe", "khead", "payloads")

#: When those four are excused: **when the reference's own output carries more than one
#: distinct NaN payload.** A rule and not a list of row numbers, so a specimen added later
#: is covered by it and a row that stops being ambiguous stops being excused.
#:
#: What stays asserted on those rows is the part that is a property of the algorithm:
#: `qnan_md5` (every finite pixel, and every NaN's *position*), `nan` (how many there
#: are), the display range, and the outcome.
PAYLOAD_RULE = "payloads > 1"

#: The columns that describe the *input* — the recipe half of the join.
INPUT_COLUMNS = ("specimen", "in_md5", "w", "h", "bits")


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run the jjs step first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Run PyFiji's `gaussian_blur` for one reference row.

    Returns the same cells the reference records, or a `note` naming the branch that
    refused. Kept here rather than in the test so `--compare` and
    `tests/test_gaussian_blur.py` cannot drift apart on how a row is driven.
    """
    from pyfiji.ij1 import gaussian_blur as gb
    from pyfiji.ij1 import image_plus, image_processor

    group = row["group"]
    blank = {c: "-" for c in RESULT_COLUMNS}

    if group == "kernel":
        kernel = gb.make_gaussian_kernel(float(row["sigma"]), float(row["accuracy"]),
                                         int(row["maxradius"]))
        return dict(blank, outcome="OK", **_kernel_cells(kernel))
    if group in ("dkernel", "ukernel"):
        maker = (gb.make_downscale_kernel if group == "dkernel"
                 else gb.make_upscale_kernel)
        k = maker(int(row["unit"]))
        return dict(blank, outcome="OK", kradius=str(len(k)),
                    k0_md5=digest(k), k1_md5="-", khead=_head(k))
    if group == "lines":
        line = build_line(row["specimen"])[None, :]      # one line, shape (1, 16)
        door = row["door"]
        if door == "convolveLine":
            out = np.zeros_like(line)
            gb.convolve_lines(line, out, gb.make_gaussian_kernel(2.0, 0.0002,
                                                                 LINE_LENGTH),
                              0, LINE_LENGTH, 0, LINE_LENGTH)
        elif door == "downscaleLine":
            out = np.zeros((1, LINE_NEW_LENGTH), dtype=np.float32)
            gb.downscale_lines(line, out,
                               gb.make_downscale_kernel(LINE_REDUCE_BY),
                               LINE_REDUCE_BY, LINE_UNSCALED0, LINE_LENGTH,
                               LINE_NEW_LENGTH)
        else:                                            # upscaleLine
            # Fed the cache the downscale just produced, so the two rows compose into
            # the path `blur_1_direction` walks — the reference does the same.
            cache = np.zeros((1, LINE_NEW_LENGTH), dtype=np.float32)
            gb.downscale_lines(line, cache,
                               gb.make_downscale_kernel(LINE_REDUCE_BY),
                               LINE_REDUCE_BY, LINE_UNSCALED0, LINE_LENGTH,
                               LINE_NEW_LENGTH)
            out = np.zeros_like(line)
            gb.upscale_lines(cache, out, gb.make_upscale_kernel(LINE_REDUCE_BY),
                             LINE_REDUCE_BY, LINE_UNSCALED0, 0, LINE_LENGTH)
        flat = out[0]
        qnan_md5, payloads = qnan(flat, 32)
        return dict(blank, outcome="OK", out_md5=digest(flat), qnan_md5=qnan_md5,
                    payloads=str(payloads), kradius=str(len(flat)),
                    khead=_head(flat))

    bits = int(row["bits"])
    plane = image_processor.Plane(build(row["specimen"]).copy(),
                                 {8: image_plus.GRAY8, 16: image_plus.GRAY16,
                                  32: image_plus.GRAY32,
                                  24: image_plus.COLOR_RGB}[bits])
    if row["range"] == "fixed":
        # Through the transcribed setter and not by assigning `dmin`/`dmax`, because
        # `setMinAndMax(0, 0)` is a *rescan* on two of the four processors — which is the
        # whole of what `zero32`'s row in this group is for.
        plane = image_processor.set_min_and_max(plane, float(row["dmin_before"]),
                                               float(row["dmax_before"]))

    roi = None if row["roi"] == "-" else tuple(int(v) for v in row["roi"].split(","))
    sigma, sigma_y = float(row["sigma"]), float(row["sigmay"])
    accuracy = float(row["accuracy"])
    door = row["door"]
    # A snapshot is taken here only where the reference took one — the `run+snapshot`
    # door stands in for what `PlugInFilterRunner` would have done. **Through
    # `image_processor.snapshot`**, because on a 16- or 32-bit processor `snapshot()`
    # fixes the display range as a side effect, and five rows of the `roi` group are
    # exactly that side effect.
    snapshot = None
    if door == "run+snapshot":
        plane, snapshot = image_processor.snapshot(plane)
    try:
        if door == "ip.blurGaussian":
            out = image_processor.blur_gaussian(plane, sigma)
        elif door == "gb.blurGaussian2":
            out = gb.GaussianBlur().blur_gaussian(plane, sigma)
        elif door == "gb.blurGaussian4":
            out = gb.GaussianBlur().blur_gaussian(plane, sigma, sigma_y, accuracy,
                                                  roi=roi)
        elif door == "gb.blur":
            out = gb.GaussianBlur().blur(plane, sigma, roi=roi)
        elif door == "gb.blurFloat":
            out = gb.GaussianBlur().blur_float(plane, sigma, sigma_y, accuracy,
                                               roi=roi)
        elif door in ("run", "run+snapshot"):
            out = gb.GaussianBlur(sigma=sigma, called_as_plugin=True).run(
                plane, roi=roi, snapshot=snapshot)
        elif door == "makeGaussianKernel":
            return dict(blank, outcome="NOT RUN", note="handled above")
        else:
            return dict(blank, outcome="NOT RUN", note=f"no door {door}")
    except gb.NotTranscribed as exc:
        return dict(blank, outcome="REFUSED", note=str(exc).split(" — ")[0])
    except gb.NullSnapshot:
        # ij1's own NullPointerException out of `resetOutOfRoi`, reproduced by name
        # rather than caught generically — see `gaussian_blur.NullSnapshot`. Anything
        # *else* that raises is a bug and propagates, which is the point of not writing
        # `except Exception` here.
        return dict(blank, outcome="THREW", note="NullSnapshot")

    nan = "-"
    if bits == 32:
        nan = str(int(np.isnan(out.pixels).sum()))
    # `Plane.range()` and not `out.dmin`, because the reference records `ip.getMin()` —
    # which for a `ColorProcessor` is a field initialiser nothing on this path writes
    # (so 0/255 rather than "no range"), and for the other three is the scan-if-unset
    # rule `range()` already carries.
    lo, hi = out.range()
    qnan_md5, payloads = qnan(out.pixels, bits)
    return dict(blank, outcome="OK", out_md5=digest(out.pixels), qnan_md5=qnan_md5,
                payloads=str(payloads), dmin=_js(lo), dmax=_js(hi), nan=nan,
                probe=probe(out.pixels, bits))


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


def _head(k) -> str:
    """A float array as float32 bit patterns — in full to 20 values, then 6 + 3.

    Bit patterns and not decimals, for the reason `probe` gives: a NaN has no decimal
    spelling that survives a round trip, and this ticket's last seven rows were about
    exactly which NaN.

    A `.view` and not a `struct.pack(float(v))`: reinterpreting the bytes cannot lose a
    payload, where widening a float32 to a double and narrowing it back is only
    guaranteed not to on this platform. The bound is 20 because the `kernel` group
    reaches 414 values at sigma 100.
    """
    vals = [f"{v:08x}"
            for v in np.ascontiguousarray(k, dtype=np.float32).view(np.uint32)]
    if len(vals) <= 20:
        return "|".join(vals)
    return "|".join(vals[:6]) + "|...|" + "|".join(vals[-3:])


def _kernel_cells(kernel) -> dict[str, str]:
    k0, k1 = kernel
    return {"kradius": str(len(k0)), "k0_md5": digest(k0), "k1_md5": digest(k1),
            "khead": _head(k0)}


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say what it refused."""
    sys.path.insert(0, str(REPO / "src"))
    rows = read_reference()

    # **Both recipes, not just the images.** The `lines` group's four inputs are joined by
    # `in_md5` for the same reason the specimens are, and leaving them out of this check
    # is how a recipe edit becomes a silent re-baselining of twelve rows.
    seen = {name: digest(build(name)) for name in SPECIMENS}
    seen.update({name: digest(build_line(name)) for name in LINES})
    stale = {r["specimen"] for r in rows
             if r["specimen"] != "-" and seen.get(r["specimen"]) != r["in_md5"]}
    if stale:
        raise SystemExit(
            f"specimen digest disagrees with the reference for {sorted(stale)} — the "
            f"recipe changed since the reference ran; re-run both steps")

    bad, skipped, cells, excused = [], collections.Counter(), 0, 0
    for r in rows:
        got = pyfiji_row(r)
        if got["outcome"] in ("REFUSED", "NOT RUN"):
            skipped[f'{got["outcome"]}: {got.get("note")}'] += 1
            continue
        columns = RESULT_COLUMNS
        if r["payloads"].isdigit() and int(r["payloads"]) > 1:
            columns = tuple(c for c in RESULT_COLUMNS if c not in PAYLOAD_COLUMNS)
            excused += 1
        diff = [c for c in columns if str(r[c]) != str(got.get(c))]
        cells += len(columns)
        if diff:
            bad.append((r, got, diff))

    ok = len(rows) - sum(skipped.values()) - len(bad)
    print(f"{len(rows)} reference rows, {cells} cells: {ok} rows agree, "
          f"{len(bad)} disagree, {sum(skipped.values())} not answerable")
    if excused:
        # Named and counted, never silent: a row whose own output holds two NaN payloads
        # is asserted on everything except the two columns that carry a NaN's bits.
        print(f"    {excused:4d}  rows with {PAYLOAD_RULE}: "
              f"{', '.join(PAYLOAD_COLUMNS)} not answerable (the JIT's register "
              f"allocation, not the algorithm)")
    for reason, n in skipped.most_common():
        print(f"    {n:4d}  {reason}")
    for r, got, diff in bad[:25]:
        where = " ".join(f'{c}={r[c]!r}->{got.get(c)!r}' for c in diff)
        print(f'  {r["group"]:8s} {r["specimen"]:7s} {r["door"]:18s} '
              f'sig={r["sigma"]:>6}/{r["sigmay"]:<6} acc={r["accuracy"]:<7} '
              f'rng={r["range"]:<7} roi={r["roi"]:<12}  {where}')
    if len(bad) > 25:
        print(f"  ... and {len(bad) - 25} more")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/gaussian-blur-synth")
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
