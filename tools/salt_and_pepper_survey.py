"""Diff PyFiji's `ij.plugin.filter.SaltAndPepper` row against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/salt_and_pepper_survey.py --write-synth
    .venv/Scripts/python.exe tools/salt_and_pepper_survey.py --measure
    .venv/Scripts/python.exe tools/salt_and_pepper_survey.py --compare

`--measure` runs `tools/salt_and_pepper_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** — `docs/agents/measuring.md` §3,
and `tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag
rather than a command line in a comment for `shadows_survey`'s reason: an unattended agent
cannot type a `jjs` command line, and the same measurement behind a tool's flag can.

`--write-synth` is a **listing**, not an input: nothing downstream reads the `.npy` files.
Both languages build the specimens from the `SPECIMENS` recipe below, and the `in_md5`
column is what says the two agree — `--compare` re-derives every digest and hard-fails
before it diffs a single answer.

THE COLUMN THIS TABLE HAS THAT ITS THREE PREDECESSORS DO NOT
============================================================
`rng` is the generator's 48-bit state after the row, read out of `java.util.Random.seed` by
reflection. It exists because this class's answer is a **stream position** as much as a
picture: `add` draws four times per turn whatever it writes, the same coordinate can be
drawn twice with no trace in the pixels, and `nextInt`'s retry loop consumes a draw that
nothing else can see. So `out_md5` and `rng` fail independently — a transcription with the
draws in the wrong *order* moves the first, and one with the wrong *count* moves the second.

`filters-reference.tsv` needed no such column because `ImageProcessor.noise` is seeded
through a public static and its caller can reset the stream between rows. This class cannot
be seeded at all through any door a user has; see `src/pyfiji/ij1/salt_and_pepper.py`.

WHY THE MACRO OPTIONS ARE ON FOR THE WHOLE RUN
==============================================
`SaltAndPepper.setup:13` ends in `IJ.setupDialog(imp, DOES_8G+DOES_8C+SUPPORTS_MASKING)`,
whose stack arm is a modal `YesNoCancelDialog` (`IJ.java:1271`). The string is in force from
the first row to the last, the thread is renamed once, and `salt-and-pepper-env.tsv` records
it — which makes every `setup` return in this table the `macroOptions!=null` arm of
`IJ.java:1262`, exactly as the whole of `command-effects.tsv` is.

WHY NO FILE IS OPENED
=====================
`ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89, `docs/agents/measuring.md`),
so a reference that read a TIFF would have loaded this machine's preferences before it
measured anything. Every specimen is a `new ByteProcessor(w, h, byte[], cm)` or one of its
three siblings. The env table records `ijPrefs` before and after to **say** the run stayed
preference-free rather than to promise it.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "salt-and-pepper-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "salt-and-pepper-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "salt-and-pepper-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "salt_and_pepper_reference.js"

#: ij1's four `getBitDepth()` answers and the numpy dtype each specimen is built in.
#: 24 is RGB, which occupies 32 bits — `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: `(bits, h, w, fills)`, a fill being `[y0, y1, x0, x1, value]` applied in order over a
#: zero background. **Mirrored literally in `tools/salt_and_pepper_reference.js`**; `in_md5`
#: is what says the two agree.
#:
#: The dimensions are the experiment. `rand(min,max)` is `min + r.nextInt(max-min)`, so a
#: selection's **width and height are the bounds** `nextInt` is asked for, and `nextInt` has
#: two arms chosen by whether its bound is a power of two:
#:
#:   * **`pow8` is 16x16**, so both bounds take the multiply-and-shift arm.
#:   * **`plain8` is 24x16**, so x takes the modulo arm and y the multiply arm inside one
#:     turn of the loop — the specimen that makes the two arms a comparison.
#:   * **`thin8` and `wide8` have a bound of 1**, which is a power of two and always answers
#:     0. The degenerate arm, and the only draw in the class that carries no information.
#:   * **`small8` is exactly 40 pixels**, the smallest selection this row writes to at all:
#:     `n = (int)(0.05*w*h)` has to reach 2 before `n/2` reaches 1.
#:   * **`under8` is 32 and `tiny8` is 15**, both of which write nothing and leave the
#:     generator where they found it.
#:   * **`odd8` is 70 pixels**, so `n` is 3, `n/2` is 1, and one of the three is dropped by
#:     the integer division.
#:   * **`big8` is 1200**, thirty turns, which is enough for a coordinate to come up twice.
#:
#: `s16`, `f32` and `rgb` exist for the `type` group only: `add` casts `ip.getPixels()` to
#: `byte[]`, so they are where `DOES_8G+DOES_8C` stops being a number.
#:
#: Every 8-bit background is something other than 0 and 255, because a salted pixel on a
#: white background and a peppered one on a black background are writes no count can see.
SPECIMENS = {
    "plain8": (8, 16, 24, [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]),
    "pow8": (8, 16, 16, [
        [0, 16, 0, 16, 128], [0, 8, 0, 8, 33], [8, 16, 8, 16, 222],
        [7, 8, 7, 8, 0], [0, 1, 15, 16, 255]]),
    "odd8": (8, 10, 7, [
        [0, 10, 0, 7, 44], [3, 6, 2, 5, 180], [9, 10, 6, 7, 255]]),
    "small8": (8, 8, 5, [
        [0, 8, 0, 5, 90], [2, 3, 2, 3, 7]]),
    "under8": (8, 4, 8, [
        [0, 4, 0, 8, 150], [1, 2, 3, 4, 20]]),
    "tiny8": (8, 5, 3, [
        [0, 5, 0, 3, 20], [1, 2, 1, 2, 250]]),
    "thin8": (8, 64, 1, [
        [0, 64, 0, 1, 66], [10, 20, 0, 1, 199], [63, 64, 0, 1, 0]]),
    # The two fills are at 30..40 where `thin8`'s are at 10..20, **so the two specimens have
    # different digests**. With the same recipe transposed they do not: 64 bytes in C order
    # are the same bytes whether the shape is 1x64 or 64x1, and a transcription that swapped
    # the two bounds would have agreed on both rows.
    "wide8": (8, 1, 64, [
        [0, 1, 0, 64, 66], [0, 1, 30, 40, 199], [0, 1, 63, 64, 0]]),
    "big8": (8, 30, 40, [
        [0, 30, 0, 40, 12], [0, 15, 0, 20, 240], [10, 20, 15, 25, 77],
        [29, 30, 39, 40, 255], [0, 1, 0, 1, 0]]),
    "s16": (16, 12, 12, [[0, 12, 0, 12, 1000], [5, 6, 5, 6, 65535]]),
    "f32": (32, 12, 12, [[0, 12, 0, 12, 1.5], [5, 6, 5, 6, -2.25]]),
    "rgb": (24, 12, 12, [[0, 12, 0, 12, 0xFF204060], [5, 6, 5, 6, 0xFFFFFFFF]]),
}

SPECIMEN_ORDER = ("plain8", "pow8", "odd8", "small8", "under8", "tiny8",
                  "thin8", "wide8", "big8", "s16", "f32", "rgb")

#: The nine the `add`, `row` and `unseeded` groups walk, and the three the `type` group does.
BYTE_SPECIMENS = ("plain8", "pow8", "odd8", "small8", "under8", "tiny8",
                  "thin8", "wide8", "big8")
TYPE_SPECIMENS = ("s16", "f32", "rgb")

#: The fractions the `add` group asks `add`'s public door for. `0.05` is
#: `SaltAndPepper.run:17`'s literal and the only one a click produces; the rest are arms no
#: menu row reaches, including a negative, where `n/2` is negative and the loop never enters.
PERCENTS = ("0.05", "0", "0.25", "1", "2", "-0.1")

#: The rectangles the `roi` group sets, as `(x, y, w, h)`. **`set_roi` intersects rather than
#: refusing** (`ImageProcessor.java:844-882`), so `spill` is committed as the clipped
#: rectangle it becomes and is here for exactly that.
#:
#:   * `inner` starts at x=5, which is the only way to see that `add` indexes with
#:     `ip.getWidth()` and not with `roi.width` (`SaltAndPepper.java:37`).
#:   * `pow` is 16 wide and 8 tall against a 24-wide image, so the two bounds take different
#:     `nextInt` arms inside one turn.
#:   * `unit` is one pixel, where `n` is 0 and nothing is written however long the loop would
#:     have run.
ROIS = {
    "inner": (5, 3, 16, 8),
    "pow": (2, 4, 16, 8),
    "spill": (16, 10, 40, 40),
    "unit": (3, 2, 1, 1),
}
ROI_ORDER = ("inner", "pow", "spill", "unit")
ROI_SPECIMENS = ("plain8", "pow8", "big8")

#: `setup`'s third argument, as the `state` column spells it: no image at all, one plane, or
#: seventeen. Seventeen because `Shadows`' and `Filters`' references used it and the three
#: tables are then comparable on the one thing they share — `IJ.setupDialog`'s stack fork.
STATE_SLICES = {"null": 0, "n1": 1, "n17": 17}
STATE_ORDER = ("null", "n1", "n17")

#: **`SaltAndPepper` has no `arg` field.** `setup` ignores its first parameter entirely
#: (`:12-14`), so these two spellings have to produce identical rows — a cell rather than a
#: reading. The reference's `arg` column writes the empty string as `empty`.
ARGUMENTS = ("", "notanarg")

#: The bounds the `nextint` group asks `Random.nextInt(int)` for, and every one of them is a
#: branch. 1, 2, 16, 256, 1024 and 2**30 are powers of two — no loop. 3, 5, 24, 255 and 1000
#: are the modulo arm with a retry region too small for any run of this length to enter.
#: 1073741825 (2**30+1) leaves `2**31 % bound` at 1073741823, so about **half** its draws are
#: rejected; 1610612736 (3*2**29) rejects about a quarter; and 2147483647
#: (`Integer.MAX_VALUE`) is the modulo arm with a retry region of exactly **one** value — the
#: control that says a non-power-of-two bound does not imply a reachable loop.
BOUNDS = (1, 2, 3, 5, 16, 24, 255, 256, 1000, 1024,
          1073741824, 1073741825, 1610612736, 2147483647)

#: The two bounds `nextInt` refuses, and no selection can produce either — see
#: `salt_and_pepper.SaltAndPepper.rand`.
BAD_BOUNDS = (0, -5)

#: Five seeds, all under 2**53 so Nashorn's JS number carries them exactly into
#: `new Random(long)`.
SEEDS = (0, 1, 1234, 987654321, 1099511627776)

#: How many draws each `nextint` and `rand` row records. Sixteen is enough that the 2**30+1
#: bound rejects inside almost every row and short enough that a cell stays one line.
DRAWS = 16

#: `rand(min,max)`'s pairs, chosen by what `max-min` is: 24 and 16 are the two arms, 1 is the
#: degenerate bound, and the last two are the refusals — reachable only through this public
#: door, because `ip.getRoi()` never returns a zero or negative width.
RAND_PAIRS = ((0, 24), (0, 16), (3, 27), (5, 6), (0, 1), (10, 10), (7, 3))
RAND_SEEDS = (1234, 7)

#: The `bulk` group's four bounds, and **the reason the group exists**: `nextint` proves the
#: retry loop is transcribed by driving it at `2**30+1`, where half the draws are rejected,
#: and no image is that wide. 65535 is a legal image width with a retry region of 32768 out
#: of `2**31`; 65536 (a power of two, no loop at all), 1000 and 24 are the controls, and
#: reject none over the same length.
BULK_BOUNDS = (65535, 65536, 1000, 24)

#: 300,000, **and the first measurement is the reason it is not 200,000.** 65535's region
#: gives an *expected* 3.05 rejections in 200,000 draws, and at this seed the first one lands
#: at draw **226,535** — so the group ran once with all four bounds ending at the same state
#: and read exactly like a subject with no loop in it. A rate is not a schedule: where the
#: finding is that something rare happened, the length is chosen against the seed the group
#: will be driven at, not against the average.
BULK_DRAWS = 300000
BULK_SEED = 1234

#: The seed installed in `SaltAndPepper.r` for every row of the `add`, `roi` and `row`
#: groups. ij1's oracle installs it by reflection into a package-private field; PyFiji's side
#: assigns the attribute, which is the same act through a language that needed no permission.
#: **Neither is something a click can do** — `salt_and_pepper`'s module docstring is the
#: account, and the `unseeded` group is the control.
ROW_SEED = 1234

#: The two specimens the `unseeded` group runs twice through the shipped field initialiser.
UNSEEDED_SPECIMENS = ("plain8", "big8")

#: The options string in force for the whole run. It names no key, because nothing this class
#: reaches reads one — `IJ.setupDialog` tests only for the substring `stack ` and the string
#: has to be non-null rather than useful. The trailing space is `Macro.getOptions`'
#: convention and is reproduced exactly.
MACRO_OPTIONS = "saltandpepperreference=1 "

#: The reference's columns, in order. `-` is an absent cell everywhere.
COLUMNS = ("group", "specimen", "door", "arg", "state", "roi",
           "w", "h", "bits", "in_md5", "seed", "outcome", "out_md5", "rng",
           "value", "probe", "note")

#: The cells `--compare` diffs. `in_md5` is checked separately and earlier (it is the join,
#: not an answer), and the shape columns are inputs.
RESULT_COLUMNS = ("outcome", "out_md5", "rng", "value", "probe", "note")


def build(name: str) -> np.ndarray:
    """The specimen `name`, as the 2-D array `Plane.pixels` wants."""
    bits, h, w, fills = SPECIMENS[name]
    a = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, value in fills:
        a[y0:y1, x0:x1] = value
    return a


def digest(a) -> str:
    """MD5 of the pixel bytes, little-endian and in C order — the oracle's `pixelDigest`."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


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


def count_cell(after: np.ndarray, before: np.ndarray) -> str:
    """`salt=<n>|pepper=<n>|changed=<n>` — the oracle's `countCell`.

    **Three counts and not one**, because the row's own arithmetic makes them disagree: the
    same coordinate can be drawn twice, so `salt` is at most `n/2` and usually less; a pixel
    that was already 255 is salted invisibly, so `changed` is not `salt+pepper`. `n` itself
    is **not** a column — it is the subject's arithmetic, and an instrument that computed it
    would be grading a copy of the thing under test. `rng` is what pins it instead.
    """
    return (f"salt={int((after == 255).sum())}"
            f"|pepper={int((after == 0).sum())}"
            f"|changed={int((after != before).sum())}")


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
        print(f"{name:8s} {w:2d}x{h:<2d} {bits:2d}-bit {w * h:5d}px "
              f"{digest(a)} {probe(a, bits)}")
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
    and report the hole as a divergence. `rows.threw` is the tell — and here it is **not**
    expected to be zero, because five rows of this table *are* refusals ij1 makes, so the
    check is against the number the reference's own groups predict rather than against 0.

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
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this "
              "machine and not ij1 (#89) — the reference is not usable", file=sys.stderr)
        return 1
    threw = [r for r in read_reference() if r["outcome"] == "THREW"]
    expected = EXPECTED_THREW_GROUPS
    got = sorted({r["group"] for r in threw})
    if got != sorted(expected):
        print(f"THREW rows appeared in {got} and the table's refusals live in "
              f"{sorted(expected)} — see the `note` column of {REFERENCE.name}",
              file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.threw')} threw, instance={env.get('ij.instance')}")
    return 0


#: The three groups whose rows are **allowed** to be `THREW`, because ij1 refuses there and
#: the refusal is the measurement: `nextint` and `rand` reach
#: `IllegalArgumentException("bound must be positive")`, and `type` reaches the
#: `ClassCastException` at `SaltAndPepper.java:27`. A `THREW` anywhere else is the oracle
#: having broken rather than the subject having refused, which is the distinction
#: `rows.threw != 0` on its own cannot make.
EXPECTED_THREW_GROUPS = ("nextint", "rand", "type")


# --------------------------------------------------------------------- PyFiji's side
def _plane(name: str):
    from pyfiji.ij1 import image_plus
    from pyfiji.ij1.image_processor import Plane

    bits = SPECIMENS[name][0]
    image_type = {8: image_plus.GRAY8, 16: image_plus.GRAY16,
                  32: image_plus.GRAY32, 24: image_plus.COLOR_RGB}[bits]
    return Plane(pixels=build(name), image_type=image_type)


def _image(name: str, slices: int):
    """An `ImagePlus` of `slices` copies of the specimen, or `None` for zero."""
    from pyfiji.ij1 import image_plus

    if slices == 0:
        return None
    arr = np.repeat(build(name)[None, :, :], slices, axis=0)
    return image_plus.ImagePlus(name, arr if slices > 1 else arr[0])


def _seeded(seed: int):
    """A `SaltAndPepper` whose generator is at a known point, and the generator.

    ij1's oracle does this with `Field.setAccessible(true)` on a package-private field; here
    it is an assignment. **That is the whole asymmetry and it is not a divergence**: the
    field is private to the instance in both languages as far as a *click* is concerned, and
    an instrument reaching it is an instrument, not a user. `salt_and_pepper`'s module
    docstring is the account.
    """
    from pyfiji.ij1 import java_random, salt_and_pepper

    sp = salt_and_pepper.SaltAndPepper()
    sp.r = java_random.Random(seed)
    return sp, sp.r


def _rng_cell(rnd) -> str:
    """`java_random.raw_state` as twelve hex digits — the oracle's `rngState`."""
    from pyfiji.ij1 import java_random

    return f"{java_random.raw_state(rnd):012x}"


def _java_name(exc: BaseException) -> str:
    """The exception's Java class name, so a `THREW` row's `note` matches ij1's.

    `tools/duplicator_survey._java_name`'s table, narrowed to the two this class can raise.
    """
    return {"ValueError": "java.lang.IllegalArgumentException",
            "TypeError": "java.lang.ClassCastException"}.get(
        type(exc).__name__, type(exc).__name__)


def _note(exc: BaseException) -> str:
    message = str(exc)
    return f"{_java_name(exc)}: {message}" if message else _java_name(exc)


def _blank() -> dict[str, str]:
    return {"outcome": "OK", "out_md5": "-", "rng": "-", "value": "-", "probe": "-",
            "note": "-"}


def _drive_nextint(row):
    from pyfiji.ij1 import java_random

    bound = int(row["state"])
    rnd = java_random.Random(int(row["seed"]))
    draws = DRAWS if bound > 0 else 1
    values = [rnd.next_int_bound(bound) for _ in range(draws)]
    return {"rng": _rng_cell(rnd), "value": ",".join(str(v) for v in values)}


def _drive_bulk(row):
    """200,000 draws at one bound, with only the sum and the end state recorded.

    The sum moves if any draw does; `rng` moves if the *count* does. That is the same
    independence the `add` group's `out_md5` and `rng` have, and here it is the whole point:
    a rejected draw changes the count without changing a value.
    """
    from pyfiji.ij1 import java_random

    bound = int(row["state"])
    rnd = java_random.Random(int(row["seed"]))
    total = 0
    for _ in range(BULK_DRAWS):
        total = (total + rnd.next_int_bound(bound)) & 0xFFFFFFFF
    return {"rng": _rng_cell(rnd), "value": f"draws={BULK_DRAWS}|sum={total}"}


def retries(bound: int, seed: int, draws: int) -> int:
    """How many draws `bound` rejected over `draws` calls, by counting the LCG's steps.

    **The reference cannot record this and PyFiji can derive it**: a rejected draw is
    invisible in the values and visible only as an extra step of the generator, so the count
    is `steps - draws` where `steps` is how many times the state advanced. Used by
    `tests/test_salt_and_pepper.py` to say that the retry loop fires at an image-sized bound
    rather than only at the contrived one the `nextint` group needs.
    """
    from pyfiji.ij1 import java_random

    counter = java_random.Random(seed)
    steps = 0
    for _ in range(draws):
        before = java_random.raw_state(counter)
        counter.next_int_bound(bound)
        after = java_random.raw_state(counter)
        walk = before
        taken = 0
        while walk != after:
            walk = (walk * java_random.MULTIPLIER + java_random.ADDEND) & java_random.MASK
            taken += 1
            if taken > 64:                                   # pragma: no cover
                raise AssertionError("the state did not come back in 64 steps")
        steps += taken
    return steps - draws


def _drive_rand(row):
    lo, hi = (int(v) for v in row["arg"].split(","))
    sp, rnd = _seeded(int(row["seed"]))
    values = [sp.rand(lo, hi) for _ in range(DRAWS)]
    return {"rng": _rng_cell(rnd), "value": ",".join(str(v) for v in values)}


def _drive_pixels(row):
    """The `add`, `roi`, `row` and `type` groups — one `Plane` in, the same cells out."""
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    plane = _plane(name)
    roi = None if row["roi"] == "-" else ROIS[row["roi"]]
    sp, rnd = _seeded(ROW_SEED)
    if row["group"] == "row":
        sp.setup("" if row["arg"] == "empty" else row["arg"], _image(name, 1))
        result = sp.run(plane, roi=roi, mask=None, snapshot=None)
    else:
        result = sp.add(plane, float(row["arg"]), roi=roi)
    cells = {"out_md5": digest(result.pixels), "rng": _rng_cell(rnd),
             "probe": probe(result.pixels, bits)}
    if bits == 8:
        cells["value"] = count_cell(result.pixels, plane.pixels)
    return cells


def _drive_setup(row):
    from pyfiji.ij1 import salt_and_pepper

    sp = salt_and_pepper.SaltAndPepper()
    arg = "" if row["arg"] == "empty" else row["arg"]
    return {"value": str(sp.setup(arg, _image(row["specimen"], STATE_SLICES[row["state"]])))}


def _drive_unseeded(row):
    """The control: two `add` calls through the **constructor's** generator, not a seeded one.

    The committed cell is whether the two digests agreed, never the digests — a re-run has to
    reproduce the *answer*, and the answer is that it does not reproduce the pixels.
    """
    from pyfiji.ij1 import salt_and_pepper

    name = row["specimen"]
    a = salt_and_pepper.SaltAndPepper().add(_plane(name), 0.05)
    b = salt_and_pepper.SaltAndPepper().add(_plane(name), 0.05)
    return {"value": "same" if digest(a.pixels) == digest(b.pixels) else "differ",
            "note": "two add calls through the shipped field initialiser"}


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    **Shared with `tests/test_salt_and_pepper.py` on purpose** — `shadows_survey.pyfiji_row`'s
    arrangement. Two spellings of *"what PyFiji answers"* is how the survey and the suite
    drift, and a drift here reads as ij1 changing its mind.

    A row PyFiji refuses comes back as `outcome=REFUSED` with the refusal in `note`;
    `--compare` counts those under the note rather than diffing them. A row that *throws* is
    `outcome=THREW`, which is an answer this table expects in three of its groups.
    """
    from pyfiji.ij1 import macro
    from pyfiji.ij1.shortfall import NotTranscribed

    group = row["group"]
    out = _blank()
    macro.set_options(MACRO_OPTIONS)
    try:
        if group == "nextint":
            out.update(_drive_nextint(row))
        elif group == "bulk":
            out.update(_drive_bulk(row))
        elif group == "rand":
            out.update(_drive_rand(row))
        elif group in ("add", "roi", "row", "type"):
            out.update(_drive_pixels(row))
        elif group == "setup":
            out.update(_drive_setup(row))
        elif group == "unseeded":
            out.update(_drive_unseeded(row))
        else:                                                # pragma: no cover
            raise AssertionError(f"unknown group {group!r}")
    except NotTranscribed as exc:
        return dict(_blank(), outcome="REFUSED", note=str(exc))
    except (TypeError, ValueError) as exc:
        return dict(_blank(), outcome="THREW", note=_note(exc))
    finally:
        macro.set_options(None)
    return out


#: The one exception class whose **message** the two languages cannot be expected to share.
#: ij1's JDK spells it `[S cannot be cast to [B` — a JVM descriptor for an array of `short` —
#: and PyFiji has no `short[]` to name, so `salt_and_pepper.add` says `uint16 cannot be cast
#: to uint8` instead. The class name is the claim and the message is the JVM's prose, so
#: `--compare` diffs the first and not the second, here and nowhere else.
MESSAGE_FREE = "java.lang.ClassCastException"


def note_agrees(reference: str, ours: str) -> bool:
    if reference.startswith(MESSAGE_FREE):
        return ours.startswith(MESSAGE_FREE)
    return reference == ours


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
        if ours["outcome"] == "REFUSED":
            refused += 1
            print(f"REFUSED {row['group']}/{row['specimen']}/{row['door']}"
                  f"/{row['arg']}/{row['state']}/{row['roi']}: {ours['note']}")
            continue
        for column in RESULT_COLUMNS:
            same = (note_agrees(row[column], ours[column]) if column == "note"
                    else row[column] == ours[column])
            if same:
                agree += 1
            else:
                disagree += 1
                print(f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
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
                    help="run tools/salt_and_pepper_reference.js under jjs")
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
