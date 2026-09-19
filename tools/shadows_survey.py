"""Diff PyFiji's `Process > Shadows` against ij1 1.54p's own answer, cell for cell.

    .venv/Scripts/python.exe tools/shadows_survey.py --write-synth
    .venv/Scripts/python.exe tools/shadows_survey.py --measure
    .venv/Scripts/python.exe tools/shadows_survey.py --compare

`--measure` runs `tools/shadows_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** — `docs/agents/measuring.md` §3,
and `tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag
rather than a command line in a comment for `rank_filters_survey`'s reason: an unattended
agent cannot type a `jjs` command line, and the same measurement behind a tool's flag can.

`--write-synth` is a **listing**, not an input: nothing downstream reads the `.npy` files.
Both languages build the specimens from the `SPECIMENS` recipe below, and the `in_md5`
column is what says the two agree — `--compare` re-derives every digest and hard-fails
before it diffs a single answer, so an edit to a fill shows up as a changed input rather
than as 300 changed outputs.

WHY NO FILE IS OPENED
=====================
`ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89, `docs/agents/measuring.md`),
so a reference that read a TIFF would have loaded this machine's preferences before it
measured anything. Nothing here needs a file: every specimen is a `new ByteProcessor(w, h,
byte[], cm)` and its three siblings. The env table records `ijPrefs` before and after to
**say** the run stayed preference-free rather than to promise it.

WHAT IS MEASURED HERE AND WHAT IS MEASURED ELSEWHERE
====================================================
`Shadows.setup` ends in `IJ.setupDialog(imp, DOES_ALL+SUPPORTS_MASKING)`
(`Shadows.java:20`), whose ten arms already have a reference of their own —
`tools/macro_fork_arms.js` and `docs/wayfinder/the-macro-fork.md`. This oracle measures
`setup`'s own two arms (the `demo`-on-a-stack guard at `:16-19` and the fall-through) and
leaves `setupDialog` to the instrument that owns it.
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
SYNTH = REPO / "build" / "shadows-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "shadows-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "shadows-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "shadows_reference.js"

#: ij1's four `getBitDepth()` answers and the numpy dtype each specimen is built in.
#: 24 is RGB, which occupies 32 bits — `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: `(bits, h, w, fills)`, a fill being `[y0, y1, x0, x1, value]` applied in order over a
#: zero background. **Mirrored literally in `tools/shadows_reference.js`**; `in_md5` is
#: what says the two agree.
#:
#: The three shapes that are not a rectangle of comfortable size are each here for one
#: branch of `convolve3x3`'s pointer arithmetic:
#:
#:   * `column8` is one pixel wide, so `x<width-1` is false on every step and the three
#:     columns of the window collapse onto one (`ByteProcessor.java:540`).
#:   * `row8` is one pixel tall, so `y>0` and `y<height-1` are both false and the three
#:     rows collapse (`:530-532`).
#:   * `tiny8` is 3x5, small enough that the interior is one pixel and the clamped ring is
#:     everything else.
SPECIMENS = {
    "plain8": (8, 16, 24, [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]),
    "tiny8": (8, 3, 5, [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]),
    "column8": (8, 6, 1, [
        [0, 6, 0, 1, 30], [2, 3, 0, 1, 200], [5, 6, 0, 1, 0]]),
    "row8": (8, 1, 6, [
        [0, 1, 0, 6, 40], [0, 1, 2, 3, 210], [0, 1, 5, 6, 0]]),
    "flat8": (8, 8, 8, [
        [0, 8, 0, 8, 77]]),
    "imp16": (16, 16, 24, [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]),
    "f32": (32, 24, 16, [
        [0, 24, 0, 16, -1000.0], [0, 24, 8, 16, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]),
    "rgb": (24, 16, 24, [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]),
    # The four impulses. A 3x3 correlation of a lone spike is the kernel itself, rotated
    # by 180 degrees, so `impulse32` **recovers all nine coefficients exactly** — floats
    # are the only one of the four types `convolve3x3` does not clamp. The other three are
    # here for the clamp: every Shadows kernel has negative coefficients, so an 8-bit or
    # 16-bit impulse response is the kernel with its negative half flattened to zero, and
    # `impulseRGB` is that again per channel on a non-black background.
    "impulse8": (8, 7, 7, [[3, 4, 3, 4, 100]]),
    "impulse16": (16, 7, 7, [[3, 4, 3, 4, 1000]]),
    "impulse32": (32, 7, 7, [[3, 4, 3, 4, 1.0]]),
    "impulseRGB": (24, 7, 7, [[0, 7, 0, 7, 0xFF204060], [3, 4, 3, 4, 0xFF6432C8]]),
}

SPECIMEN_ORDER = ("plain8", "tiny8", "column8", "row8", "flat8", "imp16", "f32", "rgb",
                  "impulse8", "impulse16", "impulse32", "impulseRGB")

#: `Shadows.java:60-98`, the eight methods in the order the class declares them, each with
#: the `IJ_Props.txt` argument that reaches it (`shadows01`-`shadows08`, `:256-263`).
#:
#: **Every one of the eight sums to 1.** That is not decoration: `convolve3x3` computes
#: `scale` as the kernel sum and then divides by it, so on these rows the divide is by one
#: and both the `if (scale==0) scale = 1` guard (`ByteProcessor.java:524`) and the
#: `scale/2` rounding term (`:551`) are dead. The `KERNELS` group below is what reaches
#: them, through the same public door with kernels no menu row carries.
DIRECTIONS = {
    "north": (1, 2, 1, 0, 1, 0, -1, -2, -1),             # Shadows.java:61
    "south": (-1, -2, -1, 0, 1, 0, 1, 2, 1),             # :66
    "east": (-1, 0, 1, -2, 1, 2, -1, 0, 1),              # :71
    "west": (1, 0, -1, 2, 1, -2, 1, 0, -1),              # :76
    "northwest": (2, 1, 0, 1, 1, -1, 0, -1, -2),         # :81
    "southeast": (-2, -1, 0, -1, 1, 1, 0, 1, 2),         # :86
    "northeast": (0, 1, 2, -1, 1, 1, -2, -1, 0),         # :91
    "southwest": (0, -1, -2, 1, 1, -1, 2, 1, 0),         # :96
}

#: The menu order, which is `IJ_Props.txt`'s and not the class's. `shadows09` is the
#: separator and `shadows10` is `Shadows Demo`.
DIRECTION_ORDER = ("north", "northeast", "east", "southeast",
                   "south", "southwest", "west", "northwest")

#: Kernels no Shadows row carries, put through the same `convolve3x3` door to reach the
#: three branches the eight directions cannot. Each name says which.
#:
#:   * `mean9` sums to 9, so `(sum + scale/2)/scale` rounds for the first time.
#:   * `zero` sums to 0, which is the only input to `if (scale==0) scale = 1`.
#:   * `negsum` sums to -1: Java's `/` truncates toward zero and `scale/2` is `0`, so the
#:     rounding term vanishes and the sign of the quotient decides the answer.
#:   * `neg4` sums to -4, where `scale/2` is `-2` and the rounding term points the wrong
#:     way — the one kernel here whose byte answer a reimplementation gets wrong by
#:     writing `round(sum/scale)`.
#:   * `big` saturates: every coefficient positive and large, so the byte and short arms
#:     clamp at 255 and 65535 and the float arm does not clamp at all.
KERNELS = {
    "mean9": (1, 1, 1, 1, 1, 1, 1, 1, 1),
    "zero": (1, 1, 1, 0, 0, 0, -1, -1, -1),
    "negsum": (-1, 0, 0, 0, 0, 0, 0, 0, 0),
    "neg4": (-1, -1, 0, -1, -1, 0, 0, 0, 0),
    "big": (30, 30, 30, 30, 30, 30, 30, 30, 30),
}
KERNEL_ORDER = ("mean9", "zero", "negsum", "neg4", "big")

#: The rois the `roi` group drives, as `(x, y, w, h)`. `convolve3x3` reads the roi through
#: four tests — `roiX>0`, `y>0`, `y<height-1`, `x<width-1` — and these four rectangles
#: partition them: one at the origin (so `roiX>0` is false and the left column clamps), one
#: interior (every test true), one touching the right and bottom edges, and one single
#: pixel.
ROIS = {
    "origin": (0, 0, 6, 5),
    "inner": (3, 2, 7, 6),
    "corner": (17, 11, 7, 5),
    "point": (9, 8, 1, 1),
}
ROI_ORDER = ("origin", "inner", "corner", "point")

#: The reference's columns, in order. `-` is an absent cell everywhere.
#:
#: `state` is the one column whose meaning depends on the group, and it is one column
#: rather than three because every group needs at most one of them: `null`/`n1`/`n17` for
#: `setup`, `snapshot`/`nosnapshot` for `demo`, `-` for the three pixel groups.
COLUMNS = ("group", "specimen", "door", "arg", "kernel", "roi", "state",
           "w", "h", "bits", "in_md5", "outcome", "out_md5", "value", "probe", "note")

#: The cells `--compare` diffs. `in_md5` is checked separately and earlier (it is the join,
#: not an answer), and the shape columns are inputs. `note` is in here rather than excused
#: because on the `setup` rows it carries `IJ.error`'s message, which is the entire
#: observable of `Shadows Demo`'s one refusal.
RESULT_COLUMNS = ("outcome", "out_md5", "value", "probe", "note")


def _fill_value(v):
    """A fill's value, where `["bits", n]` is a float32 **bit pattern**.

    Mirrors the oracle's `fillValue`. No specimen here needs one yet — Shadows has no NaN
    question — but the two recipes have to be the same shape or the next specimen that
    does need one silently means something different on the two sides.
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


def probe_points(w: int, h: int) -> tuple[tuple[int, int], ...]:
    """Nine coordinates: the four corners, the four edge midpoints and the centre.

    Deduplicated and in a fixed order, so a 1-wide or 1-tall specimen yields fewer points
    rather than a repeated one. The digest is what catches a wrong pixel; this is what
    says *which* pixel, which is the difference between a red test and a diagnosable one.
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
    and 8 for a packed RGB int. Decimal would be a formatting question on the float rows
    and Nashorn prints a Java `double` as a JavaScript number — `measuring.md` §1."""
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

    Nothing downstream reads the files: this is a **listing**, so that an edit to the
    recipe shows as a changed digest here before the `jjs` step runs and before
    `--compare` has anything to disagree with.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        bits, h, w, _fills = SPECIMENS[name]
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        print(f"{name:11s} {w:2d}x{h:<2d} {bits:2d}-bit {digest(a)} {probe(a, bits)}")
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

    **The exit status is not the instrument** (`rank_filters_survey.measure`'s finding):
    the oracle catches a failed row into an `outcome=THREW` cell and keeps going, so a
    driver that trusted `subprocess.call` alone would go on to `--compare` against a
    truncated table and report the hole as a divergence. `rows.threw` is the tell.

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
          f"instance={env.get('ij.instance')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
#: `setup`'s third argument, as the `state` column spells it: no image at all, one plane,
#: or seventeen. Seventeen because `command-effects.a.tsv:281` measured this row on a
#: 17-slice stack, and `Shadows.java:16` tests `getStackSize()>1` and nothing else.
STATE_SLICES = {"null": 0, "n1": 1, "n17": 17}

#: The options string the oracle installed before its `setup` group, recorded in
#: `shadows-env.tsv` under `macro.options` and repeated here so the two sides take the same
#: arm of `IJ.setupDialog`. It names no key on purpose — a key called `stack ` is the one
#: token that would change the answer.
MACRO_OPTIONS = "shadowsreference=1 "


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


def _kernel_of(row: dict[str, str]) -> tuple[int, ...]:
    if row["kernel"] in KERNELS:
        return KERNELS[row["kernel"]]
    return DIRECTIONS[row["kernel"]]


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    **Shared with `tests/test_shadows.py` on purpose** — `gaussian_blur_survey.pyfiji_row`'s
    arrangement. Two spellings of *"what PyFiji answers"* is how the survey and the suite
    drift, and a drift here reads as ij1 changing its mind.

    A row PyFiji refuses comes back as `outcome=REFUSED` with the refusal in `note`;
    `--compare` counts those under the note rather than diffing them, which is how a named
    absence stays visible instead of turning into a divergence.
    """
    from pyfiji.ij1 import image_processor, shadows
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.shortfall import NotTranscribed

    group, name = row["group"], row["specimen"]
    bits = SPECIMENS[name][0]
    out = {"outcome": "OK", "out_md5": "-", "value": "-", "probe": "-", "note": "-"}
    roi = None if row["roi"] == "-" else ROIS[row["roi"]]
    try:
        if group in ("direction", "roi", "kernels"):
            plane = _plane(name)
            if group == "kernels":
                result = image_processor.convolve3x3(plane, _kernel_of(row), roi=roi)
            else:
                result = getattr(shadows, row["arg"])(plane, roi=roi)
            out["out_md5"] = digest(result.pixels)
            out["probe"] = probe(result.pixels, bits)
        elif group == "setup":
            # **The same suppression the oracle used**, and for the same reason: with no
            # options in force a stack in front of `IJ.setupDialog` reaches a modal
            # `YesNoCancelDialog` (`IJ.java:1271`), which `ij.setup_dialog` refuses by name
            # and the oracle could not have shown on somebody's desktop. The string names
            # no key, so `"stack " in options` is false and `IJ.java:1266`'s bare
            # `return flags` is the arm — `docs/wayfinder/the-macro-fork.md`, and the
            # `macro.options` row of `shadows-env.tsv` is where the reference records it.
            from pyfiji.ij1 import macro

            imp = _image(name, STATE_SLICES[row["state"]])
            macro.set_options(MACRO_OPTIONS)
            try:
                IJ.get_error_message()                       # drain, IJ.java:868-872
                out["value"] = str(shadows.Shadows().setup(row["arg"], imp))
                out["note"] = IJ.get_error_message() or "-"
            finally:
                macro.set_options(None)
        elif group == "demo":
            imp = _image(name, 1)
            sh = shadows.Shadows()
            sh.setup("demo", imp)
            plane = _plane(name)
            snapshot = (plane.pixels.copy() if row["state"] == "snapshot" else None)
            result = sh.run(plane, snapshot=snapshot)
            out["out_md5"] = digest(result.pixels)
            out["probe"] = probe(result.pixels, bits)
        else:                                                # pragma: no cover
            raise AssertionError(f"unknown group {group!r}")
    except NotTranscribed as exc:
        return {"outcome": "REFUSED", "out_md5": "-", "value": "-", "probe": "-",
                "note": str(exc)}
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
        if ours["outcome"] == "REFUSED":
            refused += 1
            print(f"REFUSED {row['group']}/{row['specimen']}/{row['door']}"
                  f"/{row['arg']}/{row['kernel']}/{row['roi']}: {ours['note']}")
            continue
        for column in RESULT_COLUMNS:
            if row[column] == ours[column]:
                agree += 1
            else:
                disagree += 1
                print(f"{row['group']}/{row['specimen']}/{row['door']}/{row['arg']}"
                      f"/{row['kernel']}/{row['roi']} {column}: "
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
                    help="run tools/shadows_reference.js under jjs")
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
