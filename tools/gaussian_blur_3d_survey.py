"""Diff PyFiji's one `ij.plugin.GaussianBlur3D` row against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/gaussian_blur_3d_survey.py --write-synth
    .venv/Scripts/python.exe tools/gaussian_blur_3d_survey.py --measure
    .venv/Scripts/python.exe tools/gaussian_blur_3d_survey.py --compare

`--measure` runs `tools/gaussian_blur_3d_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** — `docs/agents/measuring.md` §3,
and `tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag
rather than a command line in a comment for `convolver_survey`'s reason: an unattended
agent cannot type a `jjs` command line, and the same measurement behind a tool's flag can.

THE ROW IS ONE AND THE TABLE IS MOSTLY `ImageStack`
===================================================

`Process ▸ Filters ▸ Gaussian Blur 3D...` is two halves (`gaussian_blur_3d.blur`), and the
x/y half is `ij.plugin.filter.GaussianBlur`, which `gaussian_blur_survey` already grades
against its own reference. What this table spends its rows on is the **z** half, because
that half never asks the stack for a processor: it moves floats through
`ImageStack.getVoxels` and `ImageStack.setVoxels`, two methods this port did not have, and
their arithmetic is not `setVoxel`'s. 530 of the reference's 1,455 cells are the `voxels`
group for that reason, which `tests/test_gaussian_blur_3d.py` reads off the table rather
than off this sentence.

WHY THE `reuse` ROWS ARE ABOUT PIXELS AND NOT ABOUT SPEED
=========================================================

`blurZ` builds one `FloatProcessor` over the array its first `getVoxels` returned and never
rebuilds it (`GaussianBlur3D.java:73-74`), so every row after the first is blurred only
because `getVoxels` **refills the caller's array** rather than replacing it
(`ImageStack.java:461-462`). A `get_voxels` that allocated per call would leave the
processor on row 0's buffer and `setVoxels` would put back the slab it had just fetched,
unblurred — so a reference-identity argument decides the answer on every row but one. The
`reuse` rows record the identity at the matching length and one element off, and
`docs/wayfinder/gaussian-blur-3d-rows.md` §4 counts what deleting the property moves.

WHY NO FILE IS OPENED
=====================

`ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89, `docs/agents/measuring.md`),
so a reference that read a TIFF would have loaded this machine's preferences before it
measured anything. Both sides build the specimens from the same **fill recipe** — a list of
`(z0, z1, y0, y1, x0, x1, value)` boxes — `in_md5` is the join, and the env table records
the preference key set before and after the whole sweep.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import math
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "gaussian-blur-3d-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "gaussian-blur-3d-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "gaussian-blur-3d-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "gaussian_blur_3d_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The specimens, as `bits: (bits, d, h, w, fills)`. A fill is
#: `(z0, z1, y0, y1, x0, x1, value)` over the half-open box, applied in order over a zero
#: background. **The same list is in `tools/gaussian_blur_3d_reference.js`**, and `in_md5`
#: is what says so.
#:
#: A value written as a `("bits", n)` pair is a **float32 bit pattern**, which is the only
#: way to put a chosen NaN payload or a negative zero in a specimen and have both languages
#: agree on it.
#:
#: `g8` and `g16` are `docs/wayfinder/command-effects.tsv:334`'s own two specimens, with the
#: recipes `tools/stack_statistics_reference.js` uses, so the `row` group's first two cases
#: are the committed cell re-derived through a second instrument.
SPECIMENS: dict[str, tuple[int, int, int, int, tuple]] = {
    "g8": (8, 17, 64, 64, (
        (0, 17, 0, 64, 0, 64, 10),
        (0, 17, 0, 32, 0, 32, 90),
        (0, 9, 32, 64, 32, 64, 200),
        (0, 17, 30, 34, 30, 34, 255),
        (5, 6, 10, 50, 10, 50, 51),
        (7, 8, 10, 50, 10, 50, 199),
        (2, 3, 20, 40, 20, 40, 128),
        (0, 1, 0, 1, 0, 1, 0))),
    "g16": (16, 16, 64, 96, (
        (0, 16, 0, 64, 0, 96, 61000),
        (0, 16, 0, 32, 0, 48, 61259),
        (0, 8, 32, 64, 48, 96, 62009),
        (0, 16, 30, 34, 40, 44, 65535),
        (4, 5, 10, 50, 10, 50, 61600),
        (9, 10, 10, 50, 10, 50, 62500),
        (0, 1, 0, 1, 0, 1, 0))),
    "s8": (8, 6, 5, 7, (
        (0, 6, 0, 5, 0, 7, 10),
        (0, 6, 0, 5, 3, 7, 200),
        (2, 3, 2, 3, 1, 2, 255),
        (0, 1, 0, 5, 0, 7, 40),
        (5, 6, 0, 5, 0, 7, 250),
        (1, 4, 3, 5, 4, 6, 255))),
    "two8": (8, 2, 3, 4, (
        (0, 2, 0, 3, 0, 4, 30),
        (0, 1, 0, 3, 0, 2, 210),
        (1, 2, 2, 3, 3, 4, 255),
        (1, 2, 0, 1, 0, 1, 0))),
    "one8": (8, 1, 4, 5, (
        (0, 1, 0, 4, 0, 5, 20),
        (0, 1, 1, 2, 1, 2, 250),
        (0, 1, 0, 4, 3, 4, 90),
        (0, 1, 0, 1, 4, 5, 0))),
    "s16": (16, 5, 4, 6, (
        (0, 5, 0, 4, 0, 6, 65535),
        (0, 5, 0, 4, 3, 6, 3),
        (2, 3, 1, 2, 4, 5, 65534),
        (0, 1, 2, 4, 0, 2, 0),
        (4, 5, 0, 4, 0, 6, 1000))),
    "f32": (32, 4, 4, 5, (
        (0, 4, 0, 4, 0, 5, 1.0),
        (1, 2, 1, 2, 2, 3, ("bits", 0x7FC0DEAD)),
        (1, 2, 2, 3, 3, 4, ("bits", 0x7F800000)),
        (2, 3, 1, 2, 1, 2, ("bits", 0xFF800000)),
        (0, 1, 0, 1, 0, 1, ("bits", 0x80000000)),
        (3, 4, 2, 4, 3, 5, 4.0))),
    "rgb": (24, 4, 4, 5, (
        (0, 4, 0, 4, 0, 5, 0xFF0A14C8),
        (0, 4, 0, 4, 3, 5, 0xFFC81400),
        (1, 2, 1, 2, 1, 2, 0xFFFFFFFF),
        (2, 3, 2, 3, 2, 3, 0x00FFFFFF))),
}

SPECIMEN_ORDER = ("g8", "g16", "s8", "two8", "one8", "s16", "f32", "rgb")

#: The oracle's `RECTS`, `ROW_CASES` and `DIALOG_CASES`, spelled here for the same reason the
#: specimens are: a selection and an options string are **inputs**, and a survey that read
#: one back out of the reference would be testing the reference against itself.
RECTS = {"g8": (32, 32, 16, 16), "g16": (32, 32, 16, 16)}

DIALOG_CASES = {
    "defaults": "x=2 y=2 z=2 ",
    "nokeys": "wontmatch=1 ",
    "partial": "x=3 ",
    "zeros": "x=0 y=0 z=0 ",
    "negative": "x=-1 y=2 z=3 ",
    "fractional": "x=1.5 y=0.25 z=8.6 ",
    "big": "x=12 y=0 z=9 ",
    "badvalue": "x=abc y=2 z=2 ",
}

#: `case: (specimen, options, roi)`.
ROW_CASES = {
    "cellA": ("g8", "x=2 y=2 z=2 ", "rect"),
    "cellB": ("g16", "x=2 y=2 z=2 ", "rect"),
    "plain": ("s8", "x=2 y=2 z=2 ", None),
    "nokeys": ("s8", "wontmatch=1 ", None),
    "badvalue": ("s8", "x=abc y=2 z=2 ", None),
    "line": ("s8", "x=0 y=0 z=2 ", "line"),
    "two": ("two8", "x=1 y=1 z=1 ", None),
    "one": ("one8", "x=2 y=2 z=2 ", None),
    "s16": ("s16", "x=2 y=2 z=2 ", None),
    "f32": ("f32", "x=2 y=2 z=2 ", None),
    "rgb": ("rgb", "x=2 y=2 z=2 ", None),
}

#: The oracle's `SET_VALUES`, cycled across the slab. These sit on both `setVoxels` clamps,
#: on the `+0.5f` rounding and on the three non-finite patterns.
SET_VALUES = (0.0, 0.4, 0.5, 0.6, 127.5, 128.5, 254.49, 254.5, 255.0, 255.4, 255.5,
              256.0, 1000.0, 65534.5, 65535.4, 65536.0, -0.4, -0.5, -1.0, -1000.0,
              ("bits", 0x7FC0DEAD), ("bits", 0x7F800000), ("bits", 0xFF800000),
              ("bits", 0x80000000))

#: The oracle's `SLABS`, as `name: (x0, y0, z0, w, h, d)` with `-1` for "the specimen's own".
SLABS = {
    "zline": (0, 1, 0, -1, 1, -1),
    "plane": (0, 0, 1, -1, -1, 1),
    "whole": (0, 0, 0, -1, -1, -1),
    "corner": (1, 1, 0, 2, 2, 2),
    "oob": (-1, 0, 0, -1, -1, -1),
}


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


def digest(a) -> str:
    """The pixel digest both sides record — little-endian raw bytes in C order.

    A stack's bytes are slice 0 first, which is the order the reference's `ByteBuffer` puts
    them in, so an untouched specimen agrees and an edited builder does not.
    """
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def floats_digest(a: np.ndarray) -> str:
    """A `float[]`'s digest and its length, which is what a `getVoxels` row records."""
    a = np.ascontiguousarray(a, dtype=np.float32)
    return f"{hashlib.md5(a.tobytes()).hexdigest()}:{a.size}"


def f2b(v) -> str:
    """A float32's raw bits, as the reference writes a float pixel.

    A NaN has no decimal spelling that survives a round trip and `-0.0` and `0.0` share
    one, so every float cell in this table is eight hex digits.
    """
    return f"{np.float32(v).view(np.uint32):08x}"


def qnan(a: np.ndarray, bits: int) -> tuple[str, str, str]:
    """The digest with every NaN rewritten to `0x7fc00000`, the payload count, the NaN count.

    #87's instrument. A row whose payloads survive is **copying** a NaN and one that
    canonicalises to `0x7fc00000` is **minting** one, and the z pass can do either: a
    `setVoxels` 32-bit write copies whatever the kernel produced, while the kernel itself
    mints when it multiplies an infinity by a zero weight.
    """
    if bits != 32:
        return "-", "-", "-"
    words = np.ascontiguousarray(a, dtype=np.float32).view(np.uint32).copy()
    is_nan = (words & 0x7FFFFFFF) > 0x7F800000
    payloads = len(np.unique(words[is_nan]))
    words[is_nan] = 0x7FC00000
    return (hashlib.md5(words.tobytes()).hexdigest(), str(payloads),
            str(int(is_nan.sum())))


def probe_points(w: int, h: int, d: int) -> tuple[tuple[int, int, int], ...]:
    """The nine voxels every stack row records in full, from the shape alone.

    The two z-extreme slices first, because that is where a z kernel's shrinking
    neighbourhood shows up before anywhere else; `md5` is what discriminates, these are so
    a failure can be read without re-running anything.
    """
    return ((0, 0, 0), (w - 1, h - 1, 0), (0, 0, d - 1), (w - 1, h - 1, d - 1),
            (w // 2, h // 2, d // 2), (1 % w, 1 % h, 1 % d),
            (w // 3, h // 4, 0), (w - 1, 0, d // 2), (0, h - 1, d - 1))


def probe(volume: np.ndarray, bits: int) -> str:
    """The nine probes, formatted as the reference formats them.

    **A 24-bit voxel is printed signed**, because the reference's `"" + (v|0)` is Nashorn
    narrowing a Java `double` to an `int` and `0xFF0A14C8` has the high bit set. PyFiji
    stores the packed pixel in a `uint32`, so the view is where the sign comes back.
    """
    d, h, w = volume.shape
    out = []
    for x, y, z in probe_points(w, h, d):
        v = volume[z, y, x]
        if bits == 32:
            out.append(f2b(v))
        elif bits == 24:
            out.append(str(int(np.uint32(v).view(np.int32))))
        else:
            out.append(str(int(v)))
    return "|".join(out)


def write_synth() -> int:
    """Write every specimen under `build/` and print its digest.

    Nothing downstream reads the files — both sides build from the recipe — so this is a
    **listing**, and its job is to make a recipe edit visible as a changed digest before the
    jjs step runs rather than after it.
    """
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMEN_ORDER:
        a = build(name)
        np.save(SYNTH / f"{name}.npy", a)
        bits = SPECIMENS[name][0]
        d, h, w = a.shape
        print(f"{name:5s} {w:2d}x{h:<2d}x{d:<2d} {bits:2d}-bit  {digest(a)}  "
              f"probe={probe(a, bits)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")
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
    oracle catches a failed case into an `outcome` cell and keeps going, so a driver that
    trusted `subprocess.call` alone would go on to `--compare` against a truncated table and
    report the hole as agreement. `rows.threw` is the tell — and this table *expects*
    throws, because an out-of-bounds `getVoxels` raises on purpose; those are recorded as
    `outcome=RAISED`, which is a different cell from the `THREW` an unpredicted failure
    produces.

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
    if env.get("rows.threw") != "0":
        print(f"the oracle recorded {env.get('rows.threw')} THREW rows; see the `value` "
              f"column of {REFERENCE.name}", file=sys.stderr)
        return 1
    if env.get("prefs.loaded") != "false":
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this "
              "machine and not ij1 (#89) — the reference is not usable", file=sys.stderr)
        return 1
    print(f"{env.get('rows')} rows, {env.get('rows.ok')} OK, "
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


_INITIAL_SIGMA: tuple[float, float, float] | None = None


def _module():
    """The module under test, with its three static initialisers captured on first import.

    Captured rather than spelled, for `#195`'s reason: a figure is only as fresh as the
    thing that last produced it, and the `statics` group's job is to say what ij1's three
    are — not to agree with a copy of them kept here.
    """
    global _INITIAL_SIGMA
    on_path()
    from pyfiji.ij1 import gaussian_blur_3d

    if _INITIAL_SIGMA is None:
        _INITIAL_SIGMA = tuple(gaussian_blur_3d._sigma)
    return gaussian_blur_3d


def reset_statics() -> None:
    """The three statics back at their initialisers, between every case that writes them.

    `show_dialog` both reads and writes them, so case N would otherwise measure cases
    1..N-1 as much as itself — which is the reflection the oracle does on its side.
    """
    module = _module()
    module._sigma[:] = _INITIAL_SIGMA


def image_type_for(bits: int) -> int:
    on_path()
    from pyfiji.ij1 import image_plus

    return {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
            24: image_plus.COLOR_RGB}[bits]


def _stack(name: str):
    """One specimen as a PyFiji `Stack`, built the way the oracle builds an `ImageStack`.

    `new ImageStack(w, h)` and one `addSlice(String, ImageProcessor)` per plane, which is
    `add_slice_processor` — and it matters rather than being ceremony: that method copies
    slice 1's colour model and display range onto the stack (`ImageStack.java:115-119`),
    and the `blur` group's `display` cell reads the other end of it.
    """
    on_path()
    from pyfiji.ij1 import image_stack
    from pyfiji.ij1.image_processor import Plane

    bits, _d, h, w = SPECIMENS[name][:4]
    volume = build(name)
    stack = image_stack.Stack(w, h, None)
    for z in range(volume.shape[0]):
        stack.add_slice_processor(Plane(volume[z], image_type_for(bits)), f"s{z + 1}")
    return stack


def _image(name: str, roi_name=None, channels: int = 1, slices: int | None = None,
           frames: int = 1, composite: bool = False):
    """The specimen as an `ImagePlus`, optionally re-cut into a hyperstack.

    The oracle's `new ImagePlus(name, stack)` then `setDimensions(c, z, t)`, so the plane at
    stack index `n` has to land where `getStackIndex(c, z, t)` puts it — **channel fastest,
    then z, then t** (`ImagePlus.java`'s own order, which `stack_of` inverts).
    """
    on_path()
    from pyfiji.ij1 import composite_image, image_plus, roi as roi_module

    bits, d, h, w = SPECIMENS[name][:4]
    volume = build(name)
    if slices is None:
        slices = d
    planes = np.zeros((frames, slices, channels, h, w), dtype=DTYPE[bits])
    for n in range(1, d + 1):
        c = (n - 1) % channels
        z = ((n - 1) // channels) % slices
        t = (n - 1) // (channels * slices)
        planes[t, z, c] = volume[n - 1]
    imp = image_plus.ImagePlus(name, planes, image_type_for(bits))
    # `new ImagePlus(String, ImageStack)` takes the display range **off the stack**
    # (`ImagePlus.java:129-135`), and the stack took it off slice 1 in `addSlice`
    # (`ImageStack.java:115-119`). So a 16-bit image's window is the first slice's scan and
    # stays there — the reference's `blur` group records `0.0/65535.0` for `s16` whatever
    # the blur did to the pixels, and PyFiji's lazy `None` would have rescanned. The range
    # is set here, where ij1's constructor sets it.
    imp.set_display_range(*_stack(name).get_processor(1).range())
    if composite:
        imp = composite_image.wrap(imp, composite_image.COMPOSITE)
    if roi_name == "line":
        # `new Line(0, 0, 2, 2)`, whose **bounds are 3x3 and not 2x2**: an open line takes
        # the subpixel convention `floor(x + width + 1.5) - x` (`Roi.setIntBounds:531-543`),
        # which encloses both endpoints. PyFiji has no `Line` subclass, so the shape is a
        # `Roi` of the LINE type, which is `stack_statistics_survey`'s spelling. Nothing in
        # this table reads the bounds -- `blur:39` deletes the selection before it looks at
        # it -- and the type is what `roi.after` would have carried had it survived.
        imp.roi = roi_module.Roi(0, 0, 3, 3, roi_module.LINE)
    elif roi_name == "rect":
        x, y, rw, rh = RECTS.get(name, (1, 1, 2, 2))
        imp.roi = roi_module.Roi(x, y, rw, rh)
    return imp


def _stack_cells(volume: np.ndarray, bits: int, size: int, bit_depth: int) -> dict:
    qnan_md5, payloads, nan = qnan(volume, bits)
    return {"out_md5": digest(volume), "qnan_md5": qnan_md5, "payloads": payloads,
            "nan": nan, "probe": probe(volume, bits), "size": str(size),
            "bitdepth": str(bit_depth)}


def _java_bool(value) -> str:
    return "true" if value else "false"


def _slab(name: str, slab: str) -> tuple[int, int, int, int, int, int]:
    _bits, d, h, w = SPECIMENS[name][:4]
    x0, y0, z0, sw, sh, sd = SLABS[slab]
    return (x0, y0, z0, w if sw == -1 else sw, h if sh == -1 else sh,
            d if sd == -1 else sd)


# ---------------------------------------------------------------- the cases
#: What a case answers when PyFiji has no value for a field the reference recorded.
MISSING = "<absent>"

_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    return (row["group"], row["specimen"], row["door"], row["state"],
            row["sigx"], row["sigy"], row["sigz"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends one row per observable and this
    would otherwise re-blur a stack for each of them.
    """
    key = case_key(row)
    if key in _CASES:
        return _CASES[key]
    answers = _drive(row)
    _CASES[key] = answers
    return answers


def _drive(row: dict[str, str]) -> dict:
    group = row["group"]
    if group == "statics":
        return _drive_statics()
    if group == "voxels":
        return _drive_voxels(row)
    if group == "blurz":
        return _drive_blurz(row)
    if group == "blur":
        return _drive_blur(row)
    if group == "dialog":
        return _drive_dialog(row)
    if group == "row":
        return _drive_row(row)
    if group == "composite":
        return _drive_composite(row)
    if group == "hyper":
        return _drive_hyper(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _drive_statics() -> dict:
    module = _module()
    return {"outcome": "OK", "xsigma": _INITIAL_SIGMA[0], "ysigma": _INITIAL_SIGMA[1],
            "zsigma": _INITIAL_SIGMA[2], "_module": module}


def _drive_voxels(row: dict[str, str]) -> dict:
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    state = row["state"]
    stack = _stack(name)
    if row["door"] == "getVoxels":
        if state == "reuse":
            return _drive_reuse(name)
        slab, channel = state.split(":c")
        x0, y0, z0, w, h, d = _slab(name, slab)
        try:
            got = stack.get_voxels(x0, y0, z0, w, h, d, None,
                                   None if int(channel) < 0 else int(channel))
        except IndexError:
            return {"outcome": "RAISED"}
        return {"outcome": "OK", "md5": floats_digest(got), "first": f2b(got[0]),
                "last": f2b(got[-1])}

    _bits, d, h, w = SPECIMENS[name][:4]
    if state.startswith("values:c"):
        channel = int(state.split(":c")[1])
        values = np.array([_value(SET_VALUES[i % len(SET_VALUES)])
                           for i in range(w * d)], dtype=np.float32)
        stack.set_voxels(0, 0, 0, w, 1, d, values,
                         None if channel < 0 else channel)
        cells = _stack_cells(stack.volume(), bits, stack.size(), stack.bit_depth)
        cells["n"] = str(min(len(SET_VALUES), w * d))
        cells["outcome"] = "OK"
        return cells
    if state == "oob":
        values = np.full((w + 2) * (d + 2), 7.0, dtype=np.float32)
        try:
            stack.set_voxels(-1, 0, -1, w + 2, 1, d + 2, values, 0)
        except IndexError:
            return {"outcome": "RAISED"}
        return dict(_stack_cells(stack.volume(), bits, stack.size(), stack.bit_depth),
                    outcome="OK")
    if state == "roundtrip":
        got = stack.get_voxels(0, 0, 0, w, h, d, None, 0)
        stack.set_voxels(0, 0, 0, w, h, d, got, 0)
        return dict(_stack_cells(stack.volume(), bits, stack.size(), stack.bit_depth),
                    outcome="OK")
    raise SystemExit(f"unknown voxels state {state!r}")


def _drive_reuse(name: str) -> dict:
    """The one case whose cells are about **identity** rather than about a value.

    `fp` is the `FloatProcessor` `blurZ` builds once — here a `Plane` over a `(d, w)` view
    of the slab — and `fp.aliased` is the property the whole z pass rests on: a write
    through the array reaches the processor, so `blur_1_direction` and `set_voxels` see the
    same buffer.
    """
    on_path()
    from pyfiji.ij1.image_plus import GRAY32
    from pyfiji.ij1.image_processor import Plane

    _bits, d, h, w = SPECIMENS[name][:4]
    stack = _stack(name)
    buf = stack.get_voxels(0, 0, 0, w, 1, d, None, 0)
    again = stack.get_voxels(0, h - 1, 0, w, 1, d, buf, 0)
    wrong = stack.get_voxels(0, 0, 0, w, 1, d,
                             np.zeros(w * d + 1, dtype=np.float32), 0)
    fp = Plane(buf.reshape(d, w), GRAY32)
    before = f2b(fp.pixels[0, 0])
    buf[0] = 42.5
    after = f2b(fp.pixels[0, 0])
    return {"outcome": "OK", "same": _java_bool(again is buf),
            "refilled": floats_digest(again),
            "wronglength.same": _java_bool(wrong is buf),
            "fp.width": str(fp.width), "fp.height": str(fp.height),
            "fp.aliased": _java_bool(before != after),
            "fp.after": f2b(fp.pixels[0, 0])}


def _drive_blurz(row: dict[str, str]) -> dict:
    module = _module()
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    stack = _stack(name)
    module.blur_z(stack, float(row["sigz"]))
    return dict(_stack_cells(stack.volume(), bits, stack.size(), stack.bit_depth),
                outcome="OK")


def _roi_type(imp) -> str:
    return "null" if imp.roi is None else str(imp.roi.type)


def _display(imp) -> str:
    lo, hi = imp.display_range()
    return f"{lo}/{hi}"


def _drive_blur(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import image_stack

    module = _module()
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    state = row["state"]
    imp = _image(name, None if state == "-" else state)
    module.blur(imp, float(row["sigx"]), float(row["sigy"]), float(row["sigz"]))
    stack = image_stack.stack_of(imp)
    cells = _stack_cells(stack.volume(), bits, stack.size(), stack.bit_depth)
    cells["roi.after"] = _roi_type(imp)
    cells["display"] = _display(imp)
    cells["outcome"] = "OK"
    return cells


def _drive_dialog(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import macro

    module = _module()
    reset_statics()
    macro.set_options(DIALOG_CASES[row["state"]])
    try:
        returned = module.GaussianBlur3D().show_dialog()
    finally:
        macro.set_options(None)
    answers = {"outcome": "OK", "returned": _java_bool(returned),
               "xsigma": module._sigma[0], "ysigma": module._sigma[1],
               "zsigma": module._sigma[2]}
    reset_statics()
    return answers


def _drive_row(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import image_stack, macro
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    module = _module()
    name, options, roi_name = ROW_CASES[row["state"]]
    bits = SPECIMENS[name][0]
    reset_statics()
    imp = _image(name, roi_name)
    IJ.get_error_message()                                  # drain, IJ.java:868-872
    macro.set_options(options)
    WindowManager.set_temp_current_image(imp)
    try:
        module.GaussianBlur3D().run("")
    finally:
        WindowManager.set_temp_current_image(None)
        macro.set_options(None)
    stack = image_stack.stack_of(imp)
    cells = _stack_cells(stack.volume(), bits, stack.size(), stack.bit_depth)
    cells["roi.after"] = _roi_type(imp)
    cells["xsigma"] = module._sigma[0]
    cells["ysigma"] = module._sigma[1]
    cells["zsigma"] = module._sigma[2]
    message = IJ.get_error_message()
    cells["error"] = "null" if message is None else str(message)
    cells["outcome"] = "OK"
    reset_statics()
    return cells


def _drive_composite(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import image_stack, macro
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    module = _module()
    name = row["specimen"]
    _bits = SPECIMENS[name][0]
    channels, slices = (int(n) for n in row["state"].replace("z", "").split("c"))
    reset_statics()
    imp = _image(name, None, channels=channels, slices=slices, composite=True)
    IJ.get_error_message()
    macro.set_options("x=2 y=2 z=2 ")
    WindowManager.set_temp_current_image(imp)
    try:
        module.GaussianBlur3D().run("")
    finally:
        WindowManager.set_temp_current_image(None)
        macro.set_options(None)
    message = IJ.get_error_message()
    stack = image_stack.stack_of(imp)
    answers = {"outcome": "OK", "isComposite": _java_bool(imp.composite),
               "nChannels": str(imp.n_channels), "stackSize": str(imp.stack_size()),
               "out_md5": digest(stack.volume()),
               "error": "null" if message is None else str(message)}
    reset_statics()
    return answers


def _drive_hyper(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import image_stack

    module = _module()
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    state = row["state"]
    channels, rest = state.split("c")
    slices, frames = rest.replace("t", "").split("z")
    imp = _image(name, None, channels=int(channels), slices=int(slices),
                 frames=int(frames))
    volume = module.get_volume(imp, 1, 1)
    parent = image_stack.stack_of(imp)
    same = volume.get_pixels(1) is parent.get_pixels(imp.stack_index(1, 1, 1))
    answers = {"outcome": "OK", "volume.size": str(volume.size()),
               "volume.md5": digest(volume.volume()),
               "volume.same": _java_bool(same),
               "isHyperStack": _java_bool(imp.is_hyperstack())}
    module.blur_hyper_stack_z(imp, float(row["sigz"]))
    stack = image_stack.stack_of(imp)
    answers.update(_stack_cells(stack.volume(), bits, stack.size(), stack.bit_depth))
    return answers


# ---------------------------------------------------------------- --compare
def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits (`1.0E7` against `10000000.0`). So a numeric cell is compared as a number
    and a string cell as a string, and which it is depends on what PyFiji put there: a
    digest is a `str`, a sigma is a `float`.

    `NaN` compares equal to `NaN`, because a sigma that is undefined on both sides is an
    agreement and `==` says otherwise. It is reachable: `badvalue`.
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
    """Diff PyFiji against every recorded cell, and say which field moved."""
    on_path()
    rows = read_reference()

    # The join, and it fails before a single answer is diffed: a recipe that no longer makes
    # the pixels the oracle measured would otherwise grade PyFiji against the wrong image
    # and report it as a transcription error.
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the recipe now makes {have}, the reference measured "
                  f"{'/'.join(sorted(want))} — the join is broken", file=sys.stderr)
            return 1

    counts: dict[str, int] = {}
    differ = []
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        answers = case_answers(row)
        if answers["outcome"] != row["outcome"]:
            differ.append((row, f"outcome {answers['outcome']}", row["outcome"]))
            continue
        if row["outcome"] != "OK":
            # A `RAISED` case has one cell, the exception's class name, and it is recorded
            # rather than compared: ij1 raises `IndexOutOfBoundsException` from `getVoxel`
            # and `ArrayIndexOutOfBoundsException` from `setVoxels`' `stack[z]`, and Python
            # has one `IndexError` for both. What the comparison asks of those rows is the
            # thing that matters and is answerable — **that PyFiji raises where ij1 raises**
            # — and the two arms are the whole reach: `docs/wayfinder/gaussian-blur-3d-rows.md`
            # §2 names them.
            continue
        got = answers.get(row["field"], MISSING)
        if not agrees(unescape(row["value"]), got):
            differ.append((row, got, unescape(row["value"])))

    total = len(rows)
    print(f"{total} reference cells over {len(_CASES)} cases: {total - len(differ)} agree, "
          f"{len(differ)} disagree")
    for group in sorted(counts):
        bad = sum(1 for r, _g, _w in differ if r["group"] == group)
        print(f"    {group:10s} {counts[group]:5d} cells, {bad} disagree")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:9s} {r["specimen"]:5s} {r["door"]:14s} {r["state"]:14s} '
              f'{r["sigx"]}/{r["sigy"]}/{r["sigz"]:5s} {r["field"]}: '
              f'want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/gaussian-blur-3d-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/gaussian_blur_3d_reference.js under jjs")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, cell by cell")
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
