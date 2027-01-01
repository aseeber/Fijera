"""Diff PyFiji's one `ij.plugin.filter.BackgroundSubtracter` row against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/background_subtracter_survey.py --write-synth
    .venv/Scripts/python.exe tools/background_subtracter_survey.py --measure
    .venv/Scripts/python.exe tools/background_subtracter_survey.py --compare

Three arms and no `--check`, which is `rotator_survey`'s and `gaussian_blur_3d_survey`'s
shape: `--measure` needs `jjs` and a jar, so it is not a thing a sweep can run on a checkout.
`tests/test_background_subtracter.py` is what asserts the committed table, and it imports the
comparison functions from here rather than restating them.

WHAT THIS GRADES, GROUP BY GROUP
================================

    statics     the six `private static` initialisers, `DIRECTION_PASSES`, and the
                `flags` an instance starts with                              1 case
    ball        `class RollingBall`'s four-rung shrink table and its patch, on
                both sides of every rung boundary
    filter3     `filter3x3`, both types, and the `double` shift the maximum
                arm returns
    lineslide   `lineSlideParabola` on synthetic lines, with and without the
                edge estimate `correctCorners` asks for
    resample    `makeInterpolationArrays`, `shrinkImage` and `enlargeImage`
    rollball    `rollingBallFloatBackground`, the whole ball arm
    paraboloid  `slidingParaboloidFloatBackground`, plus `filter1D` one
                direction at a time and `correctCorners` alone
    background  the public `rollingBallBackground`, all four processor types
                over all sixteen corners of the four booleans
    brightness  `rollingBallBrightnessBackground`, the arm a default RGB click takes
    hsb         `java.awt.Color`'s two HSB statics, over a 6,856-colour sweep
    row         `setup` + `showDialog` + `run` under eleven macro option strings
    npasses     `setNPasses`, sixteen corners and three slice counts

`docs/wayfinder/background-subtracter-rows.md` is the findings; the header of
`tools/background_subtracter_reference.js` is the account of what each group is for.

THE SPECIMEN RECIPES BELOW ARE THE ORACLE'S, CHARACTER FOR CHARACTER
====================================================================
Neither side reads a file — `ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89),
so opening a TIFF would have loaded this machine's preferences before anything was measured.
Both sides build from the recipe and `in_md5` is the join; `compare()` re-derives it before
it diffs a single cell, because a recipe edit would otherwise grade PyFiji against the wrong
image and report it as a transcription error.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import math
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "background-subtracter-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "background-subtracter-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "background-subtracter-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies
#: with `Illegal char`.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "background_subtracter_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The specimens, as `name: (bits, h, w, fills)`. A fill is `[y0, y1, x0, x1, value]` over
#: the half-open box, applied in order over a zero background. **The same list is in
#: `tools/background_subtracter_reference.js`**, and `in_md5` is what says so. A value
#: written as a `("bits", n)` pair is a float32 bit pattern, which is the only way to put a
#: chosen NaN payload or a negative zero in a specimen and have both languages agree.
#:
#: `g8` and `g16` are `docs/wayfinder/command-effects.tsv:346`'s own two specimens at slice
#: 1, with the recipes `tools/gaussian_blur_3d_survey.py` uses.
SPECIMENS: dict[str, tuple] = {
    "b8": (8, 18, 24, (
        (0, 18, 0, 24, 10),
        (0, 18, 4, 8, 30),
        (0, 18, 8, 12, 55),
        (0, 18, 12, 16, 85),
        (0, 18, 16, 20, 120),
        (0, 18, 20, 24, 160),
        (6, 10, 0, 24, 45),
        (3, 8, 2, 7, 255),
        (11, 14, 15, 20, 200),
        (0, 1, 0, 1, 0))),
    "inv8": (8, 18, 24, (
        (0, 18, 0, 24, 10),
        (0, 18, 4, 8, 30),
        (0, 18, 8, 12, 55),
        (0, 18, 12, 16, 85),
        (0, 18, 16, 20, 120),
        (0, 18, 20, 24, 160),
        (6, 10, 0, 24, 45),
        (3, 8, 2, 7, 255),
        (11, 14, 15, 20, 200),
        (0, 1, 0, 1, 0))),
    "s16": (16, 16, 20, (
        (0, 16, 0, 20, 1000),
        (0, 16, 5, 10, 12000),
        (0, 16, 10, 15, 30000),
        (0, 16, 15, 20, 60000),
        (2, 6, 1, 6, 65535),
        (9, 12, 13, 18, 45000),
        (0, 1, 0, 1, 0))),
    "p32": (32, 14, 18, (
        (0, 14, 0, 18, 1.0),
        (0, 14, 6, 12, 4.5),
        (0, 14, 12, 18, -2.25),
        (2, 5, 1, 5, 40.5),
        (8, 11, 13, 17, 100.0),
        (0, 1, 0, 1, 0.0))),
    "f32": (32, 14, 18, (
        (0, 14, 0, 18, 1.0),
        (0, 14, 9, 18, 4.0),
        (2, 5, 1, 5, ("bits", 0x7FC0DEAD)),
        (6, 7, 2, 3, ("bits", 0x7F800000)),
        (8, 9, 3, 4, ("bits", 0xFF800000)),
        (0, 1, 0, 1, ("bits", 0x80000000)),
        (10, 13, 12, 16, 40.5))),
    "rgb": (24, 16, 20, (
        (0, 16, 0, 20, 0xFF0A14C8),
        (0, 16, 10, 20, 0xFFC81400),
        (2, 6, 1, 6, 0xFFFFFFFF),
        (9, 12, 13, 18, 0x00FFFFFF),
        (0, 1, 0, 1, 0xFF000000))),
    "flat8": (8, 5, 6, (
        (0, 5, 0, 6, 77),)),
    "tiny8": (8, 4, 5, (
        (0, 4, 0, 5, 20),
        (1, 3, 1, 4, 200))),
    "g8": (8, 64, 64, (
        (0, 64, 0, 64, 10),
        (0, 32, 0, 32, 90),
        (32, 64, 32, 64, 200),
        (30, 34, 30, 34, 255),
        (0, 1, 0, 1, 0))),
    "g16": (16, 64, 96, (
        (0, 64, 0, 96, 61000),
        (0, 32, 0, 48, 61259),
        (32, 64, 48, 96, 62009),
        (30, 34, 40, 44, 65535),
        (0, 1, 0, 1, 0))),
}

SPECIMEN_ORDER = ("b8", "inv8", "s16", "p32", "f32", "rgb", "flat8", "tiny8", "g8", "g16")

#: The oracle's `LINES`, spelled here for the same reason the specimens are: a synthetic line
#: is an **input**, and a survey that read one back out of the reference would be testing the
#: reference against itself.
LINES = {
    "vee": (100, 80, 60, 40, 20, 10, 20, 40, 60, 80, 100),
    "plateau": (50, 50, 50, 50, 50, 50, 50, 50),
    "ramp": (0, 10, 20, 30, 40, 50, 60, 70, 80, 90),
    "spike": (10, 10, 10, 200, 10, 10, 10, 10, 10),
    "twospike": (5, 200, 5, 5, 5, 5, 200, 5, 5, 5, 5, 5),
    "edgeparticle": (255, 250, 10, 12, 11, 13, 10, 12, 11, 250, 255),
    "three": (30, 10, 30),
    "two": (7, 9),
    "huge": (1.0e30, 1.0, 2.0, 3.0, 1.0e30),
    "negative": (-5.5, -2.25, -8.0, -1.0, -3.5, -9.25, -2.0),
}

#: The oracle's `ROW_OPTIONS`, in its order.
ROW_OPTIONS = (
    "", "rolling=50", "rolling=12 light", "rolling=12 white", "rolling=12 whitewash",
    "rolling=12 create", "rolling=12 sliding", "rolling=12 disable", "rolling=12 separate",
    "rolling=0", "rolling=abc",
)

#: The oracle's `DIRECTIONS`, whose index is `filter1D`'s `direction` argument.
DIRECTIONS = ("X", "Y", "D1A", "D1B", "D2A", "D2B")

#: The oracle's `LATTICE` and the four 256-step families beside it — the `hsb` group's colours.
LATTICE = (0, 1, 2, 3, 7, 15, 16, 31, 63, 64, 100, 127, 128, 129, 170, 200, 254, 255)

#: The oracle's `SECTOR_HUES`, as raw float32 bit patterns. `belowZero` is the one that
#: reaches `HSBtoRGB`'s seventh sector — see the oracle's comment above the list.
SECTOR_HUES = {
    "zero": 0x00000000,
    "belowZero": 0x80000001,
    "justBelowOne": 0x3F7FFFFF,
    "one": 0x3F800000,
    "justBelowSix": 0x40BFFFFF,
    "minusHalf": 0xBF000000,
}

MISSING = "<absent>"


def _value(value):
    """A fill's value, with the `("bits", n)` form being a float's raw 32 bits."""
    if isinstance(value, tuple) and value and value[0] == "bits":
        return np.uint32(value[1]).view(np.float32)
    return value


def build(name: str) -> np.ndarray:
    """One specimen, from the fill recipe above — shape `(height, width)`."""
    bits, h, w, fills = SPECIMENS[name]
    out = np.zeros((h, w), dtype=DTYPE[bits])
    for y0, y1, x0, x1, value in fills:
        out[y0:y1, x0:x1] = _value(value)
    return out


with np.errstate(invalid="ignore"):
    _MINTED_NAN_U32 = int((np.float32(np.inf) - np.float32(np.inf)).view(np.uint32))
_X86_MINTED_NAN_U32 = 0xFFC00000


def _norm_minted_nan_f32(a: np.ndarray) -> np.ndarray:
    """Map non-x86 hardware-minted default quiet NaN (`0x7FC00000` on ARM64) to x86's
    `0xFFC00000` when diffing against the x86_64-measured reference TSV, leaving copied
    NaN payloads (`0x7FC0DEAD`) and all finite/Inf/-0.0 bits untouched."""
    if _MINTED_NAN_U32 == _X86_MINTED_NAN_U32 or a.dtype != np.float32:
        return a
    bits = a.view(np.uint32)
    if not np.any(bits == _MINTED_NAN_U32):
        return a
    out = bits.copy()
    out[out == _MINTED_NAN_U32] = _X86_MINTED_NAN_U32
    return out.view(np.float32)


def digest(a) -> str:
    """The pixel digest both sides record — **big-endian** raw bytes in C order.

    The oracle fills a `ByteBuffer` at `ByteOrder.BIG_ENDIAN` through `asShortBuffer` and
    friends, which is Java's own order and not this machine's. An 8-bit specimen has no order
    to get wrong and is the control that says the rest of the pipeline is right when a 16-bit
    one disagrees.
    """
    a = _norm_minted_nan_f32(np.ascontiguousarray(a))
    if a.dtype == np.uint8:
        return hashlib.md5(a.tobytes()).hexdigest()
    return hashlib.md5(a.astype(a.dtype.newbyteorder(">")).tobytes()).hexdigest()


def floats_digest(a) -> str:
    """A `float[]`'s digest and its length, which is what the oracle's `digestFloats` writes."""
    a = np.ascontiguousarray(a, dtype=np.float32)
    return f"{digest(a)}:{a.size}"


def bytes_digest(a) -> str:
    """A `byte[]`'s digest and its length — the oracle's `digestBytes`."""
    a = np.ascontiguousarray(a, dtype=np.uint8)
    return f"{hashlib.md5(a.tobytes()).hexdigest()}:{a.size}"


def f2i(v) -> str:
    """A float32's raw bits as a signed decimal, which is what the oracle's `f2i` prints.

    `Float.floatToRawIntBits` and **not** `floatToIntBits`: the raw one keeps a NaN's
    payload, and `f32` carries `0x7FC0DEAD` precisely so a copied NaN and a minted one can be
    told apart.
    """
    bits = int(np.float32(v).view(np.uint32))
    if _MINTED_NAN_U32 != _X86_MINTED_NAN_U32 and bits == _MINTED_NAN_U32:
        bits = _X86_MINTED_NAN_U32
    return str(int(np.uint32(bits).view(np.int32)))


def probes(a: np.ndarray, bits: int) -> str:
    """The five probes the oracle records — four corners and the centre."""
    h, w = a.shape
    points = ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, h // 2))
    out = []
    for x, y in points:
        v = a[y, x]
        if bits == 32:
            out.append(f2i(v))
        elif bits == 24:
            out.append(str(int(np.uint32(v).view(np.int32))))
        else:
            out.append(str(int(v)))
    return ",".join(out)


def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


def plane(name: str, pixels=None):
    """The specimen as an `image_processor.Plane`, with the decorated one decorated.

    `inv8` carries an **inverted LUT**, which is the only specimen that can separate the two
    halves of `BackgroundSubtracter.java:201`'s disjunction — the oracle's `ip.invertLut()`
    and this ramp are the same 256x3 table read from the two sides.
    """
    on_path()
    from pyfiji.ij1 import image_processor
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32

    bits = SPECIMENS[name][0]
    kind = {8: GRAY8, 16: GRAY16, 32: GRAY32, 24: COLOR_RGB}[bits]
    px = build(name) if pixels is None else pixels
    palette = None
    if name == "inv8":
        ramp = np.arange(255, -1, -1, dtype=np.uint8)
        palette = np.stack([ramp, ramp, ramp], axis=1)
    return image_processor.Plane(px, kind, palette=palette)


def float_plane(name: str):
    """`ip.toFloat(0, null)`, which is what every private door below the public one takes."""
    on_path()
    from pyfiji.ij1 import image_processor

    return image_processor.to_float(plane(name), 0, None)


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
        h, w = a.shape
        print(f"{name:6s} {w:2d}x{h:<2d} {bits:2d}-bit  {digest(a)}  "
              f"probe={probes(a, bits)}")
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
    report the hole as agreement. `rows.threw` is the tell — and this table *expects* one
    throw, `tiny8` at a shrink factor of 8, which is recorded as `outcome=RAISED`.

    **`prefs.keysAfter` is not decoration here.** `showDialog:119` writes `.bs.background`
    whenever `Macro.getOptions()` is null, and every `row` case runs under options for exactly
    that reason; a non-zero key count means a case slipped the leash and the run measured this
    machine's preferences as well as ij1.

    **`cwd=REPO`, and it is load-bearing**: the oracle resolves both output paths off
    `System.getProperty("user.dir")`.
    """
    for p in (IJ_JAR, ORACLE, JRE / "bin" / "jjs.exe"):
        if not p.exists():
            print(f"absent: {p}", file=sys.stderr)
            return 1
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
          f"{env.get('rows.raised')} raised, instance={env.get('ij.instance')}, "
          f"headless={env.get('headless')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
_INITIAL_STATICS: dict[str, object] | None = None


def _module():
    """The module under test, with its six static initialisers captured on first import.

    Captured rather than spelled, for #195's reason: a figure is only as fresh as the thing
    that last produced it, and the `statics` group's job is to say what ij1's six are — not
    to agree with a copy of them kept here.
    """
    global _INITIAL_STATICS
    on_path()
    from pyfiji.ij1 import background_subtracter

    if _INITIAL_STATICS is None:
        _INITIAL_STATICS = {
            "staticRadius": background_subtracter.STATIC_RADIUS,
            "staticLightBackground": background_subtracter.static_light_background(),
            "staticSeparateColors": background_subtracter.STATIC_SEPARATE_COLORS,
            "staticCreateBackground": background_subtracter.STATIC_CREATE_BACKGROUND,
            "staticUseParaboloid": background_subtracter.STATIC_USE_PARABOLOID,
            "staticDoPresmooth": background_subtracter.STATIC_DO_PRESMOOTH,
        }
    return background_subtracter


def reset_statics() -> None:
    """The six statics back at their initialisers, between every case that writes them.

    `show_dialog` reads them and writes them, so case N would otherwise measure cases
    1..N-1 as much as itself — which is the reflection the oracle does on its side.
    """
    module = _module()
    module.STATIC_RADIUS = _INITIAL_STATICS["staticRadius"]
    module._set_static_light_background(_INITIAL_STATICS["staticLightBackground"])
    module.STATIC_SEPARATE_COLORS = _INITIAL_STATICS["staticSeparateColors"]
    module.STATIC_CREATE_BACKGROUND = _INITIAL_STATICS["staticCreateBackground"]
    module.STATIC_USE_PARABOLOID = _INITIAL_STATICS["staticUseParaboloid"]
    module.STATIC_DO_PRESMOOTH = _INITIAL_STATICS["staticDoPresmooth"]


def _java_bool(value) -> str:
    return "true" if value else "false"


def _pixel_cells(pixels: np.ndarray, bits: int, plane_obj) -> dict:
    """The five cells the oracle's `pixelCells` writes."""
    lo, hi = plane_obj.range()
    return {"out_md5": digest(pixels), "probe": probes(pixels, bits),
            "min": lo, "max": hi, "bitdepth": str(plane_obj.bit_depth)}


# ---------------------------------------------------------------- the cases
_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    return (row["group"], row["specimen"], row["door"], row["state"], row["radius"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends one row per observable and this would
    otherwise re-roll a ball for each of them.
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
    if group == "ball":
        return _drive_ball(row)
    if group == "filter3":
        return _drive_filter3(row)
    if group == "lineslide":
        return _drive_lineslide(row)
    if group == "resample":
        return _drive_resample(row)
    if group == "rollball":
        return _drive_rollball(row)
    if group == "paraboloid":
        return _drive_paraboloid(row)
    if group == "background":
        return _drive_background(row)
    if group == "brightness":
        return _drive_brightness(row)
    if group == "hsb":
        return _drive_hsb(row)
    if group == "row":
        return _drive_row(row)
    if group == "npasses":
        return _drive_npasses(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _drive_statics() -> dict:
    module = _module()
    answers = {"outcome": "OK", "DIRECTION_PASSES": str(module.DIRECTION_PASSES),
               "flags": str(module.SETUP_FLAGS),
               "nPasses": str(module.DIRECTION_PASSES),
               "calledAsPlugin": _java_bool(False),
               "prefsBsBackground": _java_bool(_INITIAL_STATICS["staticLightBackground"])}
    for name, value in _INITIAL_STATICS.items():
        answers[name] = value if isinstance(value, float) else _java_bool(value)
    # `staticRadius` is a `double` and the others are `boolean`s; the loop above would have
    # printed `50.0` as `true`.
    answers["staticRadius"] = _INITIAL_STATICS["staticRadius"]
    return answers


def _drive_ball(row: dict[str, str]) -> dict:
    module = _module()
    ball = module.RollingBall(float(row["radius"]))
    data = ball.data.reshape(-1)
    return {"outcome": "OK", "shrinkFactor": str(ball.shrink_factor),
            "width": str(ball.width), "data_md5": floats_digest(data),
            "first": f2i(data[0]),
            "centre": f2i(data[(ball.width * ball.width) // 2]),
            "last": f2i(data[-1])}


def _drive_filter3(row: dict[str, str]) -> dict:
    module = _module()
    fp = float_plane(row["specimen"])
    flat = np.array(fp.pixels, dtype=np.float32, copy=True).reshape(-1)
    kind = module.MAXIMUM if row["state"] == "MAXIMUM" else module.MEAN
    shift = module.filter3x3(flat, fp.width, fp.height, kind)
    out = flat.reshape(fp.height, fp.width)
    return {"outcome": "OK", "out_md5": digest(out), "probe": probes(out, 32),
            "shiftBy": shift}


def _drive_lineslide(row: dict[str, str]) -> dict:
    module = _module()
    name, kind = row["state"].split(" ")
    source = LINES[name]
    n = len(source)
    pixels = np.array(source, dtype=np.float32)
    cache = np.zeros(n, dtype=np.float32)
    next_point = np.zeros(n, dtype=np.int64)
    edges = [np.float32(0.0), np.float32(0.0)] if kind == "edges" else None
    module.line_slide_parabola(pixels, 0, 1, n, float(row["radius"]),
                               cache, next_point, edges)
    answers = {"outcome": "OK", "out_md5": floats_digest(pixels),
               "first": f2i(pixels[0]), "last": f2i(pixels[-1])}
    if edges is not None:
        answers["edge0"] = f2i(edges[0])
        answers["edge1"] = f2i(edges[1])
    return answers


def _drive_resample(row: dict[str, str]) -> dict:
    module = _module()
    if row["door"] == "makeInterpolationArrays":
        length, shrink = (int(n) for n in row["state"].split("/"))
        small_length = (length + shrink - 1) // shrink
        indices, weights = module.make_interpolation_arrays(length, small_length, shrink)
        return {"outcome": "OK", "smallLength": str(small_length),
                "indices": ",".join(str(int(i)) for i in indices),
                "weights": ",".join(f2i(w) for w in weights)}
    shrink = int(row["state"][1:])
    fp = float_plane(row["specimen"])
    width, height = fp.width, fp.height
    flat = np.array(fp.pixels, dtype=np.float32, copy=True).reshape(-1)
    small, s_width, s_height = module.shrink_image(flat, width, height, shrink)
    answers = {"outcome": "OK", "small_w": str(s_width), "small_h": str(s_height),
               "small_md5": digest(small.reshape(s_height, s_width)),
               "small_probe": probes(small.reshape(s_height, s_width), 32)}
    try:
        module.enlarge_image(small, s_width, s_height, flat, width, height, shrink)
    except IndexError:
        return {"outcome": "RAISED"}
    answers["out_md5"] = digest(flat.reshape(height, width))
    answers["probe"] = probes(flat.reshape(height, width), 32)
    return answers


def _drive_rollball(row: dict[str, str]) -> dict:
    module = _module()
    state = row["state"]
    invert, smooth = state[1] == "1", state[3] == "1"
    radius = float(row["radius"])
    fp = float_plane(row["specimen"])
    flat = np.array(fp.pixels, dtype=np.float32, copy=True).reshape(-1)
    module.rolling_ball_float_background(flat, fp.width, fp.height, radius, invert,
                                         smooth, module.RollingBall(radius))
    out = flat.reshape(fp.height, fp.width)
    return {"outcome": "OK", "out_md5": digest(out), "probe": probes(out, 32)}


def _drive_paraboloid(row: dict[str, str]) -> dict:
    module = _module()
    fp = float_plane(row["specimen"])
    width, height = fp.width, fp.height
    flat = np.array(fp.pixels, dtype=np.float32, copy=True).reshape(-1)
    if row["door"] == "filter1D":
        direction = DIRECTIONS.index(row["state"])
        work = max(width, height)
        module.filter_1d(flat, width, height, direction, 0.5 / 50.0,
                         np.zeros(work, dtype=np.float32),
                         np.zeros(work, dtype=np.int64))
    elif row["door"] == "correctCorners":
        work = max(width, height)
        module.correct_corners(flat, width, height, np.float32(0.5 / 50.0),
                               np.zeros(work, dtype=np.float32),
                               np.zeros(work, dtype=np.int64))
    else:
        state = row["state"]
        module.sliding_paraboloid_float_background(
            flat, width, height, float(row["radius"]),
            state[1] == "1", state[3] == "1", state[5] == "1")
    out = flat.reshape(height, width)
    return {"outcome": "OK", "out_md5": digest(out), "probe": probes(out, 32)}


def _corner(state: str) -> tuple[bool, bool, bool, bool]:
    """`c<0|1>l<0|1>p<0|1>s<0|1>` back into the four booleans the oracle spelled it from."""
    return state[1] == "1", state[3] == "1", state[5] == "1", state[7] == "1"


def _drive_background(row: dict[str, str]) -> dict:
    module = _module()
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    create, light, parab, smooth = _corner(row["state"])
    source = plane(name)
    try:
        out = module.rolling_ball_background(source, float(row["radius"]), create, light,
                                             parab, smooth, True)
    except IndexError:
        # `enlargeImage`'s `sPixels[-1]`, which ij1 answers with an
        # ArrayIndexOutOfBoundsException — see `make_interpolation_arrays`.
        return {"outcome": "RAISED"}
    return dict(_pixel_cells(out.pixels, bits, out), outcome="OK")


def _drive_brightness(row: dict[str, str]) -> dict:
    module = _module()
    create, light, parab, smooth = _corner(row["state"])
    out = module.rolling_ball_brightness_background(
        plane("rgb"), float(row["radius"]), create, light, parab, smooth, True)
    return dict(_pixel_cells(out.pixels, 24, out), outcome="OK")


def _hsb_sweep() -> np.ndarray:
    """The oracle's `sweep`, built in its order: the lattice, then four 256-step families."""
    colours = []
    for red in LATTICE:
        for green in LATTICE:
            for blue in LATTICE:
                colours.append(0xFF000000 | (red << 16) | (green << 8) | blue)
    for value in range(256):
        colours.append(0xFF000000 | (value << 16) | (value << 8) | value)
        colours.append(0xFF000000 | (value << 16))
        colours.append(0xFF000000 | (value << 8))
        colours.append(0xFF000000 | value)
    return np.array(colours, dtype=np.uint32).reshape(1, -1)


def _drive_hsb(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import color_processor, java_color
    from pyfiji.ij1.image_plus import COLOR_RGB
    from pyfiji.ij1.image_processor import Plane

    if row["door"] == "HSBtoRGB":
        hue = np.uint32(SECTOR_HUES[row["state"]]).view(np.float32)

        def _packed(saturation, brightness):
            answer = java_color.hsb_to_rgb(hue, np.float32(saturation),
                                           np.float32(brightness))
            return str(int(np.uint32(answer).view(np.int32)))

        return {"outcome": "OK", "hueBits": f2i(hue),
                "packed": _packed(1.0, 1.0), "grey": _packed(0.0, 0.5)}
    if row["door"] == "RGBtoHSB":
        red, green, blue = (int(n) for n in row["state"].split(","))
        hue, saturation, brightness = java_color.rgb_to_hsb(red, green, blue)
        back = java_color.hsb_to_rgb(hue, saturation, brightness)
        return {"outcome": "OK", "hue": f2i(hue), "saturation": f2i(saturation),
                "brightness": f2i(brightness),
                "back": str(int(np.uint32(back).view(np.int32)))}
    sweep = _hsb_sweep()
    source = Plane(sweep, COLOR_RGB)
    hue, saturation, brightness = color_processor.get_hsb(source)
    back = color_processor.set_hsb(hue, saturation, brightness)
    return {"outcome": "OK", "n": str(sweep.size), "sweep_md5": digest(sweep),
            "h_md5": bytes_digest(hue), "s_md5": bytes_digest(saturation),
            "b_md5": bytes_digest(brightness), "round_md5": digest(back)}


def _drive_row(row: dict[str, str]) -> dict:
    """The row itself: `setup`, `show_dialog` under macro options, then `run`.

    The snapshot is taken here and not inside the filter, because `showDialog:110-111` adds
    `SNAPSHOT` to the flags and it is `PlugInFilterRunner` that acts on it — the oracle does
    the same, at the same test, for the same reason.
    """
    on_path()
    from pyfiji.ij1 import macro, plugin_filter
    from pyfiji.ij1.ij import IJ

    module = _module()
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    options = "" if row["state"] == "(empty)" else row["state"]
    reset_statics()
    source = plane(name)
    imp = _image(name, source)
    IJ.get_error_message()                                  # drain, IJ.java:868-872
    # The **two-argument** `Macro.setOptions`, which is what the oracle calls and which
    # stores an empty string where the one-argument form removes it (`Macro.java:105-112`
    # against `:97-103`). The `(empty)` case is the whole reason that distinction is here.
    macro.set_options(options, threading.current_thread())
    try:
        subtracter = module.BackgroundSubtracter()
        setup_flags = subtracter.setup("", imp)
        shown = subtracter.show_dialog(imp, "Subtract Background...", None)
        answers = {"outcome": "OK", "setupFlags": str(setup_flags),
                   "showDialogFlags": str(shown),
                   "options": str(macro.get_options()),
                   "radius": subtracter.radius,
                   "lightBackground": _java_bool(subtracter.light_background),
                   "separateColors": _java_bool(subtracter.separate_colors),
                   "createBackground": _java_bool(subtracter.create_background),
                   "useParaboloid": _java_bool(subtracter.use_paraboloid),
                   "doPresmooth": _java_bool(subtracter.do_presmooth),
                   "isRGB": _java_bool(subtracter.is_rgb)}
        snapshot = None
        if shown & plugin_filter.SNAPSHOT:
            snapshot = np.array(source.pixels, copy=True)
        try:
            out = subtracter.run(source, snapshot=snapshot)
        except IndexError:
            return {"outcome": "RAISED"}
    finally:
        macro.set_options(None, threading.current_thread())
    answers.update(_pixel_cells(out.pixels, bits, out))
    message = IJ.get_error_message()
    answers["error"] = "null" if message is None else str(message)
    reset_statics()
    return answers


def _image(name: str, source):
    """`new ImagePlus(name, ip)` — one slice, and the display range the constructor takes.

    Only `show_dialog` reads it, and only for `imp.processor().image_type` and
    `IJ.setupDialog`'s stack size, so the wrapper is as thin as those two calls allow.
    """
    on_path()
    from pyfiji.ij1 import image_plus

    bits, h, w = SPECIMENS[name][:3]
    planes = source.pixels.reshape(1, 1, 1, h, w)
    kind = {8: image_plus.GRAY8, 16: image_plus.GRAY16, 32: image_plus.GRAY32,
            24: image_plus.COLOR_RGB}[bits]
    return image_plus.ImagePlus(name, planes, kind)


def _drive_npasses(row: dict[str, str]) -> dict:
    module = _module()
    count, corner = row["state"].split(" ")
    subtracter = module.BackgroundSubtracter()
    subtracter.is_rgb = corner[1] == "1"
    subtracter.separate_colors = corner[3] == "1"
    subtracter.use_paraboloid = corner[5] == "1"
    subtracter.do_presmooth = corner[7] == "1"
    subtracter.set_n_passes(int(count))
    return {"outcome": "OK", "nPasses": str(subtracter.n_passes),
            "pass": str(subtracter.pass_)}


# ---------------------------------------------------------------- --compare
def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits (`1.0E7` against `10000000.0`). So a numeric cell is compared as a number
    and a string cell as a string, and which it is depends on what PyFiji put there: a digest
    is a `str`, a radius is a `float`.

    `NaN` compares equal to `NaN`, because a radius that is undefined on both sides is an
    agreement and `==` says otherwise. It is reachable: `rolling=abc`.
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
    # the pixels the oracle measured would otherwise grade PyFiji against the wrong image and
    # report it as a transcription error.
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
            # rather than compared: ij1 raises `ArrayIndexOutOfBoundsException` from
            # `enlargeImage`'s `sPixels[-1]` and Python raises `IndexError`. What the
            # comparison asks of that row is the thing that matters and is answerable —
            # **that PyFiji raises where ij1 raises**.
            continue
        got = answers.get(row["field"], MISSING)
        if not agrees(unescape(row["value"]), got):
            differ.append((row, got, unescape(row["value"])))

    total = len(rows)
    print(f"{total} reference cells over {len(_CASES)} cases: {total - len(differ)} agree, "
          f"{len(differ)} disagree")
    for group in sorted(counts):
        bad = sum(1 for r, _g, _w in differ if r["group"] == group)
        print(f"    {group:11s} {counts[group]:5d} cells, {bad} disagree")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:11s} {r["specimen"]:6s} {r["door"]:28s} {r["state"]:22s} '
              f'{r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/background-subtracter-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/background_subtracter_reference.js under jjs")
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
