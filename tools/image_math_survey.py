"""PyFiji's side of the `ImageMath` reference — build the specimens, then diff every cell.

    python tools/image_math_survey.py --write-synth
    python tools/image_math_survey.py --measure     # the jjs step, and see `measure`
    python tools/image_math_survey.py --compare

The middle line was a `jjs.exe` command line a human had to paste until
[#307](https://github.com/aseeber/PyFiji/issues/307). It still is one — `measure` prints it
before it runs it — but it is now behind a flag, which is what makes the reference re-takeable
by anything that can run this file.

`tools/image_math_reference.js` is the oracle and `docs/wayfinder/image-math-reference.tsv`
is what it writes. Findings in `docs/wayfinder/image-math.md` (#95).

THE VALUE IS JOINED BY ITS BITS, NOT BY ITS SPELLING
===================================================

Every row carries a `value` label *and* a `vbits` column holding the argument's IEEE-754
double as sixteen hex digits, and **`vbits` is the join**. The labels are for grepping a
failure; the bits are what both sides parse back. Three of the eighteen arguments have no
decimal spelling that survives a round trip through a TSV in two languages — `nan`, `inf`,
`-inf` — and a fourth, `1/255`, is the one the smFRET call site actually passes, so its last
bit is the whole subject of the `pair` group.

That also makes a drifting list loud rather than silent. `VALUES` here and `VALUES` in the
reference are two hand-kept copies of one list; if they diverge, `vbits` disagrees on every
row of the group and `--compare` says so, where an index column would have quietly compared
the wrong pair.

WHY THERE IS NO ROI PARAMETER, AND WHY THERE IS STILL A `roi` GROUP
==================================================================

ij1's `process(op, value)` walks `roiX/roiY/roiWidth/roiHeight` and PyFiji's `Plane` has no
roi (ADR 0007, restated in `image_processor.Plane`'s docstring). For MULT that costs nothing
and the `roi` group is the evidence: the LUT is built from the *value* alone and every arm is
a per-pixel expression, so a roi is purely the loop's bounds and

    out[y0:y1, x0:x1] = multiply(pixels[y0:y1, x0:x1], value)

is exact. `pyfiji_row` drives the roi rows that way, which is why `multiply` takes four
arguments instead of five. It is *not* true of every op — `INVERT`, `GAMMA`, `LOG` and `EXP`
on a `ShortProcessor` read `getMin()`/`getMax()` over the whole plane and would need the
distinction — so the claim is about MULT and the docstring says so.

**`threshold` is the asymmetry the group exists to catch.** `ByteProcessor.threshold` and
`ShortProcessor.threshold` loop `i<width*height` and ignore the roi entirely, so slicing
would be a *divergence* there rather than an equivalence. Two methods on one class, one
respecting a roi and one not, is the kind of thing a transcription assumes rather than
measures — so both are measured, on the same specimen, at the same rectangle.
"""
from __future__ import annotations

import argparse
import collections
import csv
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "image-math-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "image-math-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "image-math-env.tsv"

#: The install the oracle runs against — the same jar and the same bundled JRE
#: `docs/wayfinder/reference-run.md` records, spelled the way `tools/affine_fit_survey.py`
#: spells them (`:112-115`) rather than a second time in a second shape.
FIJI = Path("C:/Utility/Fiji.app")
IJ_JAR = FIJI / "jars" / "ij-1.54p.jar"
JRE = FIJI / "java" / "win64" / "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64" / "jre"
ORACLE = REPO / "tools" / "image_math_reference.js"

#: ij1's four `getBitDepth()` answers and the dtype each specimen is built in — 24 is RGB,
#: which occupies 32 bits and which `Plane` packs `0xAARRGGBB` into a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The specimens, as `(bits, height, width, fills)`, where a fill is
#: `(y0, y1, x0, x1, value)` over the half-open box and the fills apply in order. **The
#: same list is in `tools/image_math_reference.js`** and `in_md5` is what says so.
#:
#: Two value forms beyond a plain number:
#:
#: * `("bits", n)` is a **float32 bit pattern**, the only way to put a chosen NaN payload
#:   or a negative zero in a specimen and have two languages agree on it.
#: * `("ramp", start, step)` fills the box in C order with `start + step*index`, and
#:   `ramp8` is the whole reason it exists — see below.
#:
#: **`ramp8` is the 256-entry LUT, measured rather than reflected.** `ImageProcessor.process`
#: is `private`, so no reflection reaches it without naming a method that could be renamed;
#: but a 16x16 `ByteProcessor` holding 0,1,...,255 in order comes back from
#: `multiply(v)` holding `lut[0..255]` in order, so the *output pixels are the table*. That
#: makes `out_md5` on this one specimen a digest of the whole LUT, and `ramp16` is its
#: counterpart on the arm that has no table at all.
SPECIMENS: dict[str, tuple[int, int, int, tuple]] = {
    # The LUT probe. 16x16 is exactly 256 pixels, so nothing is left over and nothing
    # repeats — the identity map in, `process`'s table out.
    "ramp8": (8, 16, 16, (
        (0, 16, 0, 16, ("ramp", 0, 1)),
    )),
    # The same ramp in a 16-bit plane, which is what separates the two arms: `multiply(100)`
    # clamps every pixel above 2 to 255 on the byte LUT and reaches 25500 here.
    "ramp16": (16, 16, 16, (
        (0, 16, 0, 16, ("ramp", 0, 1)),
    )),
    # Eight 8-bit values chosen for the two boundaries this ticket is about: 190/191 is
    # `threshold(190)`'s edge, and 254/255 is the clamp's.
    "edge8": (8, 2, 8, (
        (0, 1, 0, 8, 0),
        (0, 1, 1, 2, 1),
        (0, 1, 2, 3, 127),
        (0, 1, 3, 4, 128),
        (0, 1, 4, 5, 189),
        (0, 1, 5, 6, 190),
        (0, 1, 6, 7, 191),
        (0, 1, 7, 8, 255),
        (1, 2, 0, 8, 254),
        (1, 2, 3, 4, 255),
        (1, 2, 6, 8, 0),
    )),
    # The 16-bit counterpart, carried past 255 so a `(short)255` write is visible as a
    # *fall* rather than as a no-op, and up to the 65535 ceiling the clamp lands on.
    "wide16": (16, 4, 8, (
        (0, 4, 0, 8, 0),
        (0, 1, 1, 2, 1),
        (0, 1, 2, 3, 189),
        (0, 1, 3, 4, 190),
        (0, 1, 4, 5, 191),
        (0, 1, 5, 6, 255),
        (0, 1, 6, 7, 256),
        (0, 1, 7, 8, 1000),
        (1, 2, 0, 8, 32767),
        (2, 3, 0, 8, 32768),
        (3, 4, 0, 4, 65534),
        (3, 4, 4, 8, 65535),
    )),
    # 32-bit. `190.0`/`191.0` are here so the `pair` group can show `threshold(190)` doing
    # **nothing** on this type, which is the one image type between the smFRET plugin and a
    # silently uniform mask.
    "f32": (32, 4, 8, (
        (0, 4, 0, 8, 0.0),
        (0, 1, 1, 2, 1.0),
        (0, 1, 2, 3, -1.0),
        (0, 1, 3, 4, 190.0),
        (0, 1, 4, 5, 191.0),
        (0, 1, 5, 6, 255.0),
        (0, 1, 6, 7, 10000000.0),
        (0, 1, 7, 8, 0.0000001),
        (1, 2, 0, 1, ("bits", 0x7FC0DEAD)),     # an explicit NaN payload
        (1, 2, 1, 2, ("bits", 0x7F800000)),     # +Infinity
        (1, 2, 2, 3, ("bits", 0xFF800000)),     # -Infinity
        (1, 2, 3, 4, ("bits", 0x80000000)),     # -0.0
        (2, 3, 0, 8, 0.1),                      # not representable; both sides round it
        (3, 4, 0, 8, -1000.5),
    )),
    # RGB, whose three channels each go through the same 256-entry LUT and whose alpha is
    # re-imposed rather than preserved (`color_processor.apply_table`).
    "rgb": (24, 4, 6, (
        (0, 4, 0, 6, 0xFF0A14C8),               # a=255 r=10 g=20 b=200
        (0, 1, 1, 2, 0xFFC81400),               # a=255 r=200 g=20 b=0
        (0, 1, 2, 3, 0xFFFFFFFF),
        (0, 1, 3, 4, 0xFF000000),
        (1, 2, 0, 6, 0xFFBEBFC0),               # 190|191|192 — threshold(190)'s edge
        (2, 3, 0, 6, 0x00FFFFFF),               # alpha 0, which the LUT does not keep
        (3, 4, 0, 6, 0xFF7F8081),
    )),
    # Small, for the `roi` group: a 3x5 plane leaves room for a rectangle with pixels
    # outside it on all four sides.
    "tiny8": (8, 3, 5, (
        (0, 3, 0, 5, 20),
        (1, 2, 1, 2, 250),
        (0, 3, 3, 4, 90),
        (0, 1, 4, 5, 0),
        (2, 3, 0, 1, 255),
    )),
}

#: The eighteen `double` arguments, as `(label, value)` and in this order. **The same list
#: is in the reference**, and `vbits` is what proves it — see the module docstring.
#:
#: Four of them are here for the cast rather than for the arithmetic. `Math.round(double)`
#: returns a **long**, and `process` writes `v = (int)Math.round(i*value)`, so:
#:
#: * `inf` sends `Math.round` to `Long.MAX_VALUE`, whose low 32 bits are `-1`, which the
#:   clamp below then lifts to **0**. So multiplying an 8- or 16-bit image by `+Infinity`
#:   zeroes every pixel except the ones that were already 0 (`0*Inf` is NaN, and
#:   `Math.round(NaN)` is 0). A float image keeps the infinity.
#: * `nan` rounds to 0 everywhere, so the whole plane goes to 0 on the integer arms and to
#:   NaN on the float one.
#: * `0.4999` and `1.5` are `floor(x+0.5)`'s two sides, since `Math.round` is not
#:   round-half-even.
#: * `-0.5` makes every positive pixel negative before the clamp, so it separates a clamp
#:   from a wrap.
VALUES: tuple[tuple[str, float], ...] = (
    ("0", 0.0),
    ("1", 1.0),
    ("-1", -1.0),
    ("0.5", 0.5),
    ("-0.5", -0.5),
    ("2", 2.0),
    ("1.25", 1.25),                     # ImageMath's own `defaultMulValue`
    ("1/255", 1.0 / 255.0),             # the smFRET call site
    ("255", 255.0),
    ("100", 100.0),
    ("0.4999", 0.4999),
    ("1.5", 1.5),
    ("3.7", 3.7),
    ("0.001", 0.001),
    ("1e6", 1000000.0),
    ("nan", float("nan")),
    ("inf", float("inf")),
    ("-inf", float("-inf")),
)

#: `threshold(int)`'s levels. `-1` and `256` are outside 0..255 on purpose: `ByteProcessor`
#: adds one and forwards to the two-argument form, so `threshold(255)` becomes
#: `threshold(256, 255)` — a window with nothing in it, which zeroes the plane. 189/190/191
#: is the smFRET edge and 65534/65535 is the 16-bit one.
LEVELS: tuple[int, ...] = (-1, 0, 1, 100, 189, 190, 191, 254, 255, 256, 65534, 65535)

#: The rectangles the `roi` group sets, as `(x, y, w, h)`. The first is interior on all four
#: sides; the second is the whole plane, which is the control that says the roi machinery is
#: not itself changing the answer; the third is one pixel.
ROIS: tuple[tuple[int, int, int, int], ...] = (
    (1, 1, 3, 2),
    (0, 0, 5, 3),
    (2, 1, 1, 1),
)

#: `ShortProcessor.isSigned16Bit()` is `cTable!=null && cTable[0]==-32768f &&
#: cTable[1]==-32767f` (`ShortProcessor.java:1264-1266`), so a signed 16-bit image is an
#: unsigned one carrying a particular calibration table. The `ctable` column is `signed`
#: when the reference installed that table and `-` otherwise.
CTABLE_SIGNED = "signed"


def build(name: str) -> np.ndarray:
    """One specimen, from the fill recipe above."""
    bits, h, w, fills = SPECIMENS[name]
    out = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, value in fills:
        if isinstance(value, tuple) and value[0] == "bits":
            value = struct.unpack("<f", struct.pack("<I", value[1]))[0]
            out[y0:y1, x0:x1] = value
        elif isinstance(value, tuple) and value[0] == "ramp":
            start, step = value[1], value[2]
            n = (y1 - y0) * (x1 - x0)
            ramp = np.arange(n, dtype=np.int64) * step + start
            out[y0:y1, x0:x1] = ramp.reshape(y1 - y0, x1 - x0)
        else:
            out[y0:y1, x0:x1] = value
    return out


def signed_c_table() -> np.ndarray:
    """The 65536-entry table `ImagePlus.setCalibrationTable` installs for signed 16-bit.

    `cTable[i] = i - 32768`, which is the only shape `isSigned16Bit()` accepts: it tests
    entries 0 and 1 against `-32768f` and `-32767f`. Built here rather than taken from
    `calibration.get_c_table` so that the `signed` rows are a statement about
    `ShortProcessor`'s own test and not about `Calibration`'s — the two spellings of
    "signed 16-bit" are different predicates over different fields, which
    `docs/wayfinder/image-math.md` §3 is about.
    """
    return (np.arange(65536, dtype=np.float32) - 32768.0).astype(np.float32)


def digest(a) -> str:
    """The pixel digest both sides record — little-endian raw bytes in C order.

    The same bytes `numpy.tobytes()` produces and the same ones the reference writes into
    a `ByteBuffer`, so an untouched specimen agrees and a one-bit change does not.
    """
    import hashlib

    a = np.ascontiguousarray(a)
    return hashlib.md5(a.tobytes()).hexdigest()


def probe_points(w: int, h: int) -> tuple[tuple[int, int], ...]:
    """The eight pixels every row records in full, computed from the shape alone.

    `md5` is what discriminates; these are so a failing row can be read without re-running
    anything. Corners first, then the centre, then three interior points — and `(1, 1)` is
    deliberately inside every `roi` rectangle in `ROIS` while `(0, 0)` is outside the first
    and the third, so a roi row's probe shows the boundary rather than only the digest.
    """
    return ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1),
            (w // 2, h // 2), (1, 1), (w // 3, h // 4), (w - 2, h // 2))


def probe(a: np.ndarray, bits: int) -> str:
    """The eight probes, formatted as the reference formats them.

    Float pixels go out as their **float32 bit pattern** and not as a decimal: a NaN has no
    decimal spelling that survives a round trip, `-0.0` and `0.0` share theirs, and the
    `f32` rows are precisely about the last bit.
    """
    h, w = a.shape
    out = []
    for x, y in probe_points(w, h):
        v = a[y, x]
        if bits == 32:
            # `.view` and not `struct.pack(float(v))`: a reinterpret cannot lose a NaN
            # payload, where a widen-and-narrow round trip is only guaranteed not to on
            # this platform.
            out.append(f"{np.float32(v).view(np.uint32):08x}")
        elif bits == 24:
            out.append(f"{int(v):08x}")
        else:
            out.append(str(int(v)))
    return "|".join(out)


def nan_count(a: np.ndarray, bits: int) -> str:
    """How many pixels are NaN, or `-` on the three types that cannot hold one."""
    if bits != 32:
        return "-"
    return str(int(np.count_nonzero(np.isnan(a))))


def value_bits(v: float) -> str:
    """A `double` as sixteen hex digits — the `vbits` join. See the module docstring."""
    return f"{struct.unpack('<Q', struct.pack('<d', float(v)))[0]:016x}"


def bits_value(h: str) -> float:
    """`value_bits` backwards, so the reference's own bits are what PyFiji multiplies by."""
    return struct.unpack("<d", struct.pack("<Q", int(h, 16)))[0]


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads these files — both sides build from the recipe — so this is a
    **listing**, and its job is to make a recipe edit visible as a changed digest before
    the jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMENS:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits = SPECIMENS[name][0]
        print(f"{name:8s} {a.shape[1]:3d}x{a.shape[0]:<3d} {bits:2d}-bit  "
              f"{digest(a)}  probe={probe(a, bits)}")
    print()
    for label, value in VALUES:
        print(f"value {label:8s} {value_bits(value)}  {value!r}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}, {len(VALUES)} values")
    return 0


# ---------------------------------------------------------------------------
# --measure
# ---------------------------------------------------------------------------

def measure() -> int:
    """Run the oracle under the bundled JRE's Nashorn, which is the other half of this file.

    **The middle line of the module docstring was a command a human had to paste, and that
    is why this exists** ([#307](https://github.com/aseeber/PyFiji/issues/307)). Ten of the
    twenty reference drivers in `tools/` document the `jjs.exe` invocation in a header and
    none of them runs it; `tools/affine_fit_survey.py:896-925` is the one that does, and
    `--measure` here is that method applied to this reference rather than a new idea. What
    it buys is not convenience: an unattended session's allowlist is a list of
    *interpreters* — `.venv/Scripts/python.exe` is on it and `jjs.exe` is not — so a
    reference whose only door is a pasted command line cannot be re-taken by anything
    except a human at a keyboard, while the same measurement behind a tool's flag can.
    `.claude/ralph/deny_desktop.py` is the half that decides what may run, and it names
    three `.js` files by name in its `DESKTOP_TOOLS` list — files only a `jjs` command line
    could ever carry — so a `jjs` reference was expected to be reachable all along.

    **This takes neither lock.** `tools/fiji_locks.py --census` puts
    `tools/image_math_reference.js` in *neither — runs beside anything*: nothing here
    launches Fiji, nothing opens a window, and the `-env.tsv` the run writes carries its own
    evidence in `prefs.ijPrefsSize*`, which are 0 before and after.

    **The exit status is not the instrument**, which is `affine_fit_survey.measure`'s
    finding and holds here for the same reason: the oracle catches a failed row into an
    `outcome=THREW` cell and keeps going, so a driver that trusted `subprocess.call` alone
    would go on to `--compare` against a truncated table and report the hole as a
    divergence. `rows.threw` in the env table is the tell, and it is the cell
    `test_the_environment_table_records_the_run_as_preference_free` already asserts.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")` (`image_math_reference.js:99-101`), so run from
    anywhere else it writes two files into that directory and leaves the committed
    reference untouched — a success that measured nothing.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
    # One jar, because `jjs -cp "a;b"` dies with `Illegal char <:>` — Nashorn hands the
    # whole string to `Paths.get` rather than splitting on `File.pathSeparator`, and a
    # repeated `-cp` silently keeps only the last. `docs/agents/measuring.md:572-582`.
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
        # #89's hazard, and the one thing a re-run can quietly get wrong: a JVM that loaded
        # this machine's preferences has measured this machine rather than ij1.
        print(f"the run read preferences (prefs.loaded={env.get('prefs.loaded')}); "
              f"the reference is not preference-free and must not be committed",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, 0 threw; "
          f"ijPrefs {env.get('prefs.ijPrefsSizeBefore')} -> "
          f"{env.get('prefs.ijPrefsSizeAfter')} entries")
    return 0


def read_env() -> dict[str, str]:
    """`docs/wayfinder/image-math-env.tsv` as a mapping, for `measure` and for the test."""
    if not ENV.exists():
        raise SystemExit(f"no environment table at {ENV} — run --measure first")
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


# ---------------------------------------------------------------------------
# --compare
# ---------------------------------------------------------------------------

#: What the reference records about the *outcome* of a row, and therefore what
#: `--compare` reads. Asserted against the reference's header in
#: `tests/test_image_math.py`, because a column quietly dropped from one side still
#: reports "every cell agrees".
RESULT_COLUMNS = ("outcome", "out_md5", "dmin", "dmax", "nan", "probe")

#: The columns that describe the *input* — the recipe half of the join, plus `vbits`,
#: which is the argument's half. See the module docstring for why the value is joined by
#: its bits.
INPUT_COLUMNS = ("specimen", "in_md5", "w", "h", "bits", "vbits")


def read_reference() -> list[dict[str, str]]:
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run the jjs step first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def _plane(name: str, row: dict[str, str]):
    """One reference row's input, as the `Plane` PyFiji's dispatch takes.

    The three fields the reference can install are installed the same way here: the signed
    calibration table (`ctable`), the display range (`dmin_before`/`dmax_before`) and
    nothing else. `Plane` has no roi, which is `pyfiji_row`'s business rather than this
    function's — see the module docstring.
    """
    from pyfiji.ij1 import image_plus, image_processor

    bits = int(row["bits"])
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
                  24: image_plus.COLOR_RGB}[bits]
    plane = image_processor.Plane(build(name).copy(), image_type)
    if row["ctable"] == CTABLE_SIGNED:
        plane = plane.like(plane.pixels, c_table=signed_c_table())
    if row["dmin_before"] != "-":
        # Through the transcribed setter, because `setMinAndMax` is four different methods
        # and two of them round — see `image_processor.set_min_and_max`.
        plane = image_processor.set_min_and_max(plane, float(row["dmin_before"]),
                                               float(row["dmax_before"]))
    return plane


def _nashorn_number(v: float) -> str:
    """A number as Nashorn's `String(x)` writes it — `2` and not `2.0`.

    The reference's `dmin`/`dmax` cells come out of `String(ip.getMin())`, and a Java `double`
    that happens to be integral prints without a fraction on that path. Named for the thing it
    is imitating, because "format a number" would not have told a reader why `2.0` is wrong.
    """
    f = float(v)
    if f != f:
        return "NaN"
    if f == float("inf"):
        return "Infinity"
    if f == float("-inf"):
        return "-Infinity"
    if f == int(f) and abs(f) < 1e18:
        return str(int(f))
    return repr(f)


def _cells(plane, bits: int) -> dict[str, str]:
    """The six result columns, off a finished `Plane`.

    `range()` is called **last** and on the returned plane, because on two of the four
    processors it is a scan rather than a read — and the reference reads `getMin()` last
    for the same reason.
    """
    lo, hi = plane.range()
    return {"outcome": "OK", "out_md5": digest(plane.pixels),
            "dmin": _nashorn_number(lo), "dmax": _nashorn_number(hi),
            "nan": nan_count(plane.pixels, bits), "probe": probe(plane.pixels, bits)}


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Run PyFiji for one reference row.

    Returns the same six cells the reference records, or a `note` naming what refused.
    Kept here rather than in the test so `--compare` and `tests/test_image_math.py` cannot
    drift apart on how a row is driven.
    """
    from pyfiji.ij1 import image_math, image_processor
    from pyfiji.ij1.shortfall import NotTranscribed

    group, door = row["group"], row["door"]
    bits = int(row["bits"])
    blank = {c: "-" for c in RESULT_COLUMNS}
    value = bits_value(row["vbits"]) if row["vbits"] != "-" else None

    try:
        plane = _plane(row["specimen"], row)

        if group == "roi":
            rect = tuple(int(v) for v in row["roi"].split(","))
            # Through the transcribed clipper rather than by trusting the recipe: `setRoi`
            # clips, and two of this group's four specimens are narrower than `ROIS`'
            # whole-plane entry.
            x, y, w, h = image_processor.set_roi(plane, rect)
            if door == "ip.threshold":
                # **No slice.** `ByteProcessor.threshold` and `ShortProcessor.threshold`
                # loop `i<width*height`; the roi is set and then ignored, which is the
                # whole point of this group.
                out = image_processor.threshold(plane, int(row["level"]))
            else:
                done = image_processor.multiply(plane.like(plane.pixels[y:y + h,
                                                                        x:x + w]), value)
                pixels = plane.pixels.copy()
                pixels[y:y + h, x:x + w] = done.pixels
                # The range is the *plane's*, not the slice's: ij1's `process` read
                # `getMin()`/`getMax()` over the whole pixel array before the switch. So
                # the roi decides which pixels change and nothing else, which is exactly
                # the claim the module docstring makes for MULT.
                out = image_processor.multiply(plane, value).like(pixels)
        elif group == "pair":
            out = image_processor.threshold(plane, int(row["level"]))
            out = image_processor.multiply(out, value)
        elif door == "ip.threshold":
            # `thr` and the `range` group's threshold rows — the second exist because a
            # processor whose range was *set* does not have it moved, and with no such row a
            # transcription that carried the scan unconditionally survived a mutant.
            out = image_processor.threshold(plane, int(row["level"]))
        elif group == "arms":
            from pyfiji.ij1 import image_plus

            # `ImageMath.run(add)`, `ImageMath.run(abs) signed-cal`, `ImageMath.run(min)
            # ranged` — the arg is always the parenthesis and the rest is the row's label.
            arg = door.split("(")[1].split(")")[0]
            math = image_math.ImageMath()
            imp = image_plus.ImagePlus("arms", [plane.pixels], plane.image_type)
            if row["ctable"] == "signed-cal":
                # **The `Calibration` predicate, not the processor's table.** `abs` is the
                # one arm that asks `imp.getCalibration().isSigned16Bit()`, and the
                # reference installs it on the image for exactly that arm — see
                # `image_processor.is_signed_16_bit` for the other spelling of "signed".
                imp.calibration.set_signed_16bit()
            math.setup(arg, imp)
            if row["value"] == "default":
                # **The five rows that set nothing**, so each measures `defaultAddValue` and
                # its three neighbours rather than measuring the survey. Tested on the
                # `value` cell and not on `vbits`, because the bitwise arms have no `vbits`
                # at all and their default row would otherwise be indistinguishable from
                # their ordinary ones. Same rule as the `row` group's `mulValue unset`.
                pass
            elif arg in image_math.BITWISE:
                # A **string**, straight off the row: `run` is what parses it in base 2, and
                # the `bad` row's `2` is what proves the parse is reached rather than
                # bypassed by a survey that pre-converted it.
                math.and_value = row["value"]
            elif arg in image_math.NUMERIC_FIELDS:
                setattr(math, image_math.NUMERIC_FIELDS[arg], value)
            # `log`, `exp`, `sqr`, `sqrt`, `abs` and `reciprocal` fall through with nothing
            # set, because they take no argument — the same six that reach `showDialog`'s end
            # with `gd` still `None`.
            out = math.run(plane)
        elif group == "row":
            from pyfiji.ij1 import image_plus

            math = image_math.ImageMath()
            # The reference hands `run` an `ImagePlus` built round the same processor, because
            # the `div` arm dereferences `imp.getBitDepth()` on one of its two zero paths.
            math.setup(door.split("(")[1].split(")")[0],
                       image_plus.ImagePlus("row", [plane.pixels], plane.image_type))
            if value is not None:
                # `mulValue unset` is the one row that does not: it measures
                # `defaultMulValue`, so setting anything here would measure the survey.
                math.mul_value = value
            math.canceled = row["note"] == "canceled=true"
            out = math.run(plane)
        else:                                            # mult, signed, range
            out = image_processor.multiply(plane, value)
    except NotTranscribed as exc:
        return dict(blank, outcome="REFUSED", note=str(exc))

    return dict(blank, **_cells(out, bits))


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say what it refused."""
    sys.path.insert(0, str(REPO / "src"))
    rows = read_reference()

    seen = {name: digest(build(name)) for name in SPECIMENS}
    stale = {r["specimen"] for r in rows
             if r["specimen"] != "-" and seen.get(r["specimen"]) != r["in_md5"]}
    if stale:
        raise SystemExit(
            f"specimen digest disagrees with the reference for {sorted(stale)} — the "
            f"recipe changed since the reference ran; re-run both steps")

    # **The value list too.** `vbits` is the argument's half of the join, so a `VALUES`
    # edit the reference has not seen is caught here rather than showing up later as
    # arithmetic that disagrees for no visible reason.
    ours = {value_bits(v) for _, v in VALUES}
    unknown = {r["vbits"] for r in rows if r["vbits"] != "-"} - ours
    if unknown:
        raise SystemExit(
            f"the reference multiplies by {sorted(unknown)}, which is not in VALUES — the "
            f"two copies of that list have drifted; re-run both steps")

    bad, skipped, cells = [], collections.Counter(), 0
    for r in rows:
        got = pyfiji_row(r)
        if got["outcome"] == "REFUSED":
            skipped[str(got.get("note"))] += 1
            continue
        diff = [c for c in RESULT_COLUMNS if str(r[c]) != str(got.get(c))]
        cells += len(RESULT_COLUMNS)
        if diff:
            bad.append((r, got, diff))

    ok = len(rows) - sum(skipped.values()) - len(bad)
    print(f"{len(rows)} reference rows, {cells} cells: {ok} rows agree, "
          f"{len(bad)} disagree, {sum(skipped.values())} refused by name")
    for reason, n in skipped.most_common():
        print(f"    {n:4d}  {reason}")
    for r, got, diff in bad[:25]:
        where = " ".join(f"{c}={r[c]!r}->{got.get(c)!r}" for c in diff)
        print("  {:7s} {:7s} {:28s} val={:<7} lvl={:<6} roi={:<10} ct={:<7} "
              "rng={}/{:<7} {}".format(
                  r["group"], r["specimen"], r["door"], r["value"], r["level"],
                  r["roi"], r["ctable"], r["dmin_before"], r["dmax_before"], where))
    if len(bad) > 25:
        print(f"  ... and {len(bad) - 25} more")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/image-math-synth")
    ap.add_argument("--measure", action="store_true",
                    help="re-run tools/image_math_reference.js under the bundled JRE's "
                         "jjs, rewriting the committed reference and env tables")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, row by row")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.measure:
        return measure()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
