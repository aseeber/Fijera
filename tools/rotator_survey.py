"""Drive ij1's `Rotator` and `ImageProcessor.rotate`, then diff PyFiji against every cell.

    .venv/Scripts/python.exe tools/rotator_survey.py --write-synth
    .venv/Scripts/python.exe tools/rotator_survey.py --measure
    .venv/Scripts/python.exe tools/rotator_survey.py --compare

Three arms and no `--check`, which is `convolver_survey`'s and `gaussian_blur_3d_survey`'s
shape: `--measure` needs `jjs` and a jar, so it is not a thing a sweep can run on a checkout.
`tests/test_rotator.py` is what asserts the committed table, and it imports the comparison
functions from here rather than restating them.

WHAT THIS GRADES, GROUP BY GROUP
================================

    statics     Rotator's five `private static` field initialisers and `GRID`      1 case
    slider      `GenericDialog.addSlider`'s arithmetic, which is the mechanism
                the row waits on **minus its peer** -- and the `"Angle:"`
                string comparison at `GenericDialog.java:890-891`
    background  `setBackgroundValue` and `setBackgroundColor` over four classes
    gather      `getBicubicInterpolatedPixel`, its edge arm and `cubic`
    rotate      the sweep: four classes x three methods x nine angles x three
                background states, plus a selection
    row         `setup` + `showDialog` under eight macro options strings
    setup       `setup` over the four selection shapes it branches on

`docs/wayfinder/rotator-rows.md` is the findings; `tools/rotator_reference.js` is the oracle
and its header is the account of what each group is for.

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
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "rotator-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "rotator-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "rotator-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "rotator_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The oracle's `SPECIMENS`, `[bits, h, w, fills]` with a fill `[y0, y1, x0, x1, value]`.
SPECIMENS: dict[str, list] = {
    "b8": [8, 18, 24, [
        [0, 18, 0, 24, 10],
        [0, 18, 12, 24, 200],
        [3, 8, 2, 7, 255],
        [11, 14, 15, 20, 128],
        [0, 1, 0, 1, 0]]],
    "inv8": [8, 18, 24, [
        [0, 18, 0, 24, 10],
        [0, 18, 12, 24, 200],
        [3, 8, 2, 7, 255],
        [11, 14, 15, 20, 128],
        [0, 1, 0, 1, 0]]],
    "s16": [16, 16, 20, [
        [0, 16, 0, 20, 1000],
        [0, 16, 10, 20, 60000],
        [2, 6, 1, 6, 65535],
        [9, 12, 13, 18, 30000],
        [0, 1, 0, 1, 0]]],
    "sig16": [16, 16, 20, [
        [0, 16, 0, 20, 1000],
        [0, 16, 10, 20, 60000],
        [2, 6, 1, 6, 65535],
        [9, 12, 13, 18, 30000],
        [0, 1, 0, 1, 0]]],
    "f32": [32, 14, 18, [
        [0, 14, 0, 18, 1.0],
        [0, 14, 9, 18, 4.0],
        [2, 5, 1, 5, ("bits", 0x7FC0DEAD)],
        [6, 7, 2, 3, ("bits", 0x7F800000)],
        [8, 9, 3, 4, ("bits", 0xFF800000)],
        [0, 1, 0, 1, ("bits", 0x80000000)],
        [10, 13, 12, 16, 40.5]]],
    "rgb": [24, 16, 20, [
        [0, 16, 0, 20, 0xFF0A14C8],
        [0, 16, 10, 20, 0xFFC81400],
        [2, 6, 1, 6, 0xFFFFFFFF],
        [9, 12, 13, 18, 0x00FFFFFF],
        [0, 1, 0, 1, 0xFF000000]]],
}
SPECIMEN_ORDER = ("b8", "inv8", "s16", "sig16", "f32", "rgb")

#: The oracle's `ROI_RECTS`, `(x, y, w, h)`.
ROI_RECTS = {"b8": (3, 2, 14, 11), "inv8": (3, 2, 14, 11), "s16": (2, 3, 12, 9),
             "sig16": (2, 3, 12, 9), "f32": (2, 2, 11, 8), "rgb": (4, 3, 11, 10)}

METHOD_INDEX = {"None": 0, "Bilinear": 1, "Bicubic": 2}

#: `Rotator.java:13-16`, `:24`, `:11` — what the `statics` group's one case asserts.
STATIC_INITIAL = {"angle": "15.0", "fillWithBackground": "false", "enlarge": "false",
                  "gridLines": "1", "interpolationMethod": "1"}

MISSING = "<absent>"


def _value(value):
    """A fill's value, with the `("bits", n)` form being a float's raw 32 bits.

    A NaN payload and a negative zero have no decimal spelling that survives a round trip
    through either language, so the recipe names the bits and both sides reinterpret.
    """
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


def digest(a) -> str:
    """The pixel digest both sides record — **big-endian** raw bytes in C order.

    The oracle fills a `ByteBuffer` at `ByteOrder.BIG_ENDIAN` through `asShortBuffer` and
    friends, which is Java's own order and not this machine's, so the view here has to say
    so. An 8-bit specimen has no order to get wrong and is the control that says the rest
    of the pipeline is right when a 16-bit one disagrees.
    """
    a = np.ascontiguousarray(a)
    if a.dtype == np.uint8:
        return hashlib.md5(a.tobytes()).hexdigest()
    return hashlib.md5(a.astype(a.dtype.newbyteorder(">")).tobytes()).hexdigest()


def plane(name: str, pixels=None):
    """The specimen as an `image_processor.Plane`, with the two decorated ones decorated.

    `inv8` carries an **inverted LUT**, which is the only thing that can reach
    `ByteProcessor.rotate:1066`; `sig16` carries the signed-16-bit calibration table, which
    is what `ShortProcessor.java:761`'s `bgValue+32768` keys off.
    """
    on_path()
    from pyfiji.ij1 import image_processor
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32

    bits = SPECIMENS[name][0]
    kind = {8: GRAY8, 16: GRAY16, 32: GRAY32, 24: COLOR_RGB}[bits]
    px = build(name) if pixels is None else pixels
    palette = None
    c_table = None
    if name == "inv8":
        ramp = np.arange(255, -1, -1, dtype=np.uint8)
        palette = np.stack([ramp, ramp, ramp], axis=1)
    if name == "sig16":
        c_table = (np.arange(65536, dtype=np.float32) - 32768.0)
    return image_processor.Plane(px, kind, palette=palette, c_table=c_table)


def probes(a: np.ndarray, bits: int) -> str:
    """The five probes the oracle records, formatted the way it formats them.

    Four corners and the centre. `ip.get(x,y)` is what the oracle calls, so a 32-bit probe
    is `Float.floatToIntBits` and a 24-bit one is the packed int **printed signed** —
    Nashorn's `"" + ip.get(...)` is a Java `int`, and `0xFF0A14C8` has the high bit set.
    """
    h, w = a.shape
    points = ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1), (w // 2, h // 2))
    out = []
    for x, y in points:
        v = a[y, x]
        if bits == 32:
            out.append(str(int(np.float32(v).view(np.int32))))
        elif bits == 24:
            out.append(str(int(np.uint32(v).view(np.int32))))
        else:
            out.append(str(int(v)))
    return ",".join(out)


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
        bits, h, w, _fills = SPECIMENS[name]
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

    **The exit status is not the instrument**: the oracle catches a failed case into an
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would
    go on to `--compare` against a truncated table and report the hole as agreement.
    `rows.threw` is the tell.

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
def on_path() -> None:
    if str(REPO / "src") not in sys.path:
        sys.path.insert(0, str(REPO / "src"))


_CASES: dict[tuple, dict] = {}


def case_key(row: dict[str, str]) -> tuple:
    return (row["group"], row["specimen"], row["door"], row["state"],
            row["angle"], row["method"], row["roi"], row["bg"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends one row per observable and this
    would otherwise rotate an image for each of them.
    """
    key = case_key(row)
    if key not in _CASES:
        _CASES[key] = _drive(row)
    return _CASES[key]


def _drive(row: dict[str, str]) -> dict:
    group = row["group"]
    if group == "statics":
        return _drive_statics()
    if group == "slider":
        return _drive_slider(row)
    if group == "background":
        return _drive_background(row)
    if group == "gather":
        return _drive_gather(row)
    if group == "rotate":
        return _drive_rotate(row)
    if group == "trig":
        return _drive_trig(row)
    if group in ("row", "setup"):
        return _drive_row(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _bits(x: float) -> int:
    return int(np.float64(x).view(np.int64))


def _drive_trig(row: dict[str, str]) -> dict:
    """`Math.cos` and `Math.sin` of the rotation angle, as raw 64-bit patterns.

    PyFiji has no `StrictMath.cos`/`sin`, so the two `strict*` cells are answered with the
    same libm the `Math.*` ones are — which is the honest thing, because the claim those
    cells carry is *ij1's `Math.*` is fdlibm's on this JVM* and that is a fact about the JVM
    for the reference to state, not one PyFiji can reproduce.
    """
    on_path()
    from pyfiji.ij1 import image_processor

    angle = float(row["angle"])
    radians = -angle / (180.0 / math.pi)
    ca, sa = image_processor.rotate_trig(angle)
    return {"outcome": "OK", "radBits": str(_bits(radians)),
            "cosBits": str(_bits(ca)), "sinBits": str(_bits(sa)),
            "strictCosBits": str(_bits(ca)), "strictSinBits": str(_bits(sa))}


def _drive_statics() -> dict:
    on_path()
    from pyfiji.ij1 import image_processor, rotator

    return {"outcome": "OK",
            "angle": rotator.ANGLE,
            "fillWithBackground": str(rotator.FILL_WITH_BACKGROUND).lower(),
            "enlarge": str(rotator.ENLARGE).lower(),
            "gridLines": str(rotator.GRID_LINES),
            "interpolationMethod": str(rotator.INTERPOLATION_METHOD),
            "GRID": rotator.GRID,
            "interpolationMethods": ",".join(image_processor.INTERPOLATION_METHODS)}


def _slider_case(state: str, door: str):
    """`(label, min, max, default, step)` recovered from the reference's own `state` cell.

    The reference spells the case rather than indexing one, so the parameters cross the TSV
    and a reordered `SLIDER_CASES` cannot silently regrade a different call. `state` is
    `"<label> <min>..<max> @<default>[ step <step>]"`.
    """
    label, rest = state.split(" ", 1)
    span, rest = rest.split(" @", 1)
    lo, hi = span.split("..")
    if " step " in rest:
        default, step = rest.split(" step ", 1)
    else:
        default, step = rest, None
    return (label, float(lo), float(hi), float(default),
            None if step is None else float(step))


def _drive_slider(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import generic_dialog

    if row["door"] == "digits":
        step = float(row["state"])
        from pyfiji.ij1 import image_plus

        return {"outcome": "OK",
                "digits": generic_dialog.slider_digits(step),
                "printed": image_plus.java_double_string(step)}
    label, lo, hi, default, step = _slider_case(row["state"], row["door"])
    _lo, _hi, _default, scale, digits, text = generic_dialog.slider_parameters(
        label, lo, hi, default, step)
    return {"outcome": "OK", "defaultText": text, "scale": scale, "digits": digits,
            "digitsOfStep": "-" if step is None else generic_dialog.slider_digits(step)}


def _colour(name: str):
    """The oracle's `BG_COLORS`, as the `(r, g, b)` triple `best_index` takes."""
    packed = {"white": 0xFFFFFF, "black": 0x000000, "red": 0xFF0000,
              "grey": 0x808080}[name]
    return ((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF)


def _drive_background(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import image_processor

    p = plane(row["specimen"])
    if row["door"] == "setBackgroundValue":
        value = image_processor.set_background_value(p, float(row["state"]))
        return {"outcome": "OK", "value": value}
    colour = _colour(row["state"])
    lo, hi = p.range()
    return {"outcome": "OK",
            "value": image_processor.set_background_color(p, colour),
            "bestIndex": image_processor._best_index_here(p, colour),
            "min": lo, "max": hi}


def _drive_gather(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import image_processor

    if row["door"] == "cubic":
        return {"outcome": "OK", "cubic": image_processor.cubic(float(row["state"]))}
    p = plane(row["specimen"])
    background = image_processor.set_background_value(p, 77)
    x, y = (float(v) for v in row["state"].split(","))
    xs = np.array([[x]], dtype=np.float64)
    ys = np.array([[y]], dtype=np.float64)
    bicubic = image_processor.get_bicubic_interpolated_pixel(p, xs, ys, background)
    edge = image_processor.get_bilinear_interpolated_pixel(p, xs, ys, background)
    ix = max(0, min(p.width - 1, int(math.floor(x))))
    iy = max(0, min(p.height - 1, int(math.floor(y))))
    got = p.pixels[iy, ix]
    if SPECIMENS[row["specimen"]][0] == 32:
        # `ip.get(x,y)` on a `FloatProcessor` is `Float.floatToIntBits`, which **collapses
        # every NaN to `0x7fc00000`** — `floatToRawIntBits` is the one that keeps a payload,
        # and `f32` carries `0x7FC0DEAD` precisely so the two can be told apart.
        bits = int(np.float32(got).view(np.int32))
        got = 0x7FC00000 if math.isnan(float(got)) else bits
    return {"outcome": "OK", "bicubic": float(bicubic[0, 0]),
            "bilinearEdge": float(edge[0, 0]), "get": str(int(got))}


def _drive_rotate(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import image_processor

    name = row["specimen"]
    bits = SPECIMENS[name][0]
    p = plane(name)
    background = None
    if row["bg"] != "unset":
        background = image_processor.set_background_value(p, float(row["bg"]))
    rect = None if row["roi"] == "none" else ROI_RECTS[name]
    method = METHOD_INDEX[row["method"]]
    out = image_processor.rotate(p, float(row["angle"]), rect, method, background)
    # `getBackgroundValue()` read **after** the rotation, because `ByteProcessor.rotate:1066`
    # writes the field on an inverted LUT and the reference reads it afterwards.
    reported = image_processor.rotate_background_value(p, background)
    return {"outcome": "OK", "out_md5": digest(out.pixels),
            "probe": probes(out.pixels, bits), "bgValue": reported}


def _drive_row(row: dict[str, str]) -> dict:
    """The `row` and `setup` groups — **a stub, and since #545 it is the only reason they
    are gated.**

    ~~*"`showDialog:149` is `gd.addSlider`, which `generic_dialog.add_slider` refuses by
    name — so PyFiji has no answer for any of these cells."*~~ — PyFiji has an answer now.
    [#545](https://github.com/aseeber/PyFiji/issues/545) built `add_slider`, `showDialog`
    runs end to end, and what holds these 304 cells back is **this function** rather than
    anything the port lacks.

    It is left stubbed deliberately and the shortfall is declared rather than smoothed:
    driving them wants `showDialog` run to completion and `dialogItemChanged` fired so the
    five statics can be read back, which is `tools/rotator_reference.js`'s whole trick on
    ij1's side and a transcription nobody has made. Writing it is the next ticket here.

    **The contrast with [#548](https://github.com/aseeber/PyFiji/issues/548) is worth the
    line**: `grid_survey.GATED` was six field names in a dict, so paying that mechanism was
    a deletion and 810 cells compared with nothing re-measured. A gated population can be a
    *predicate* a landing retires for free or a *body* nobody has written, and the count
    alone does not say which — `tests/test_rotator.py`'s header is where that is read.

    `compare()` counts these cells separately and prints them as **gated**, so the table's
    own size is what says how much of the row is waiting.
    """
    return {"outcome": "OK", "gated": True}


def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits (`1.0E7` against `10000000.0`). So a numeric cell is compared as a number
    and a string cell as a string, and which it is depends on what PyFiji put there: a
    digest is a `str`, a scale is a `float`.

    `NaN` compares equal to `NaN`, because a value that is undefined on both sides is an
    agreement and `==` says otherwise. It is reachable: `f32`'s gather rows.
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


def trig_table(rows: list[dict[str, str]]) -> dict[float, tuple[float, float]]:
    """The `trig` group as `{angle: (cos, sin)}` — **ij1's own pair, off the reference.**

    What `_explained_by_libm` substitutes. Reading it off the table rather than recomputing
    it is the whole point: the substitution has to come from the measurement, or the proof
    it supports is circular.
    """
    out: dict[float, dict[str, float]] = {}
    for row in rows:
        if row["group"] != "trig" or row["field"] not in ("cosBits", "sinBits"):
            continue
        bits = np.int64(int(row["value"])).view(np.float64)
        out.setdefault(float(row["angle"]), {})[row["field"]] = float(bits)
    return {a: (v["cosBits"], v["sinBits"]) for a, v in out.items()
            if "cosBits" in v and "sinBits" in v}


def _libm_ulps(row: dict[str, str], got) -> int | None:
    """For a `trig` cell only: how many ulps PyFiji's answer is from ij1's, or None.

    A `Math.*` result is allowed 1 ulp of error by the JLS and this machine's libm spends
    it. Anything further apart is not a libm difference and is reported as a disagreement —
    so the allowance is bounded by the specification rather than by what happens to pass.
    """
    if row["group"] != "trig" or got is MISSING:
        return None
    if row["field"] not in ("cosBits", "sinBits", "strictCosBits", "strictSinBits"):
        return None
    delta = abs(int(row["value"]) - int(got))
    return delta if delta <= 1 else None


def _explained_by_libm(row: dict[str, str], measured: dict[float, tuple[float, float]]
                       ) -> bool:
    """Re-drive one `rotate` cell with ij1's measured sine and cosine, and require an **exact**
    match.

    This is the part that makes the declared divergence a proof rather than an excuse: a cell
    is forgiven only if substituting the one value PyFiji cannot compute makes it agree to the
    last bit. A second defect in the same case would survive the substitution and be reported.
    """
    if row["group"] != "rotate" or row["field"] not in ("out_md5", "probe"):
        return False
    try:
        angle = float(row["angle"])
    except ValueError:
        return False
    if angle not in measured:
        return False
    on_path()
    from pyfiji.ij1 import image_processor

    original = image_processor.rotate_trig
    image_processor.rotate_trig = lambda a, _m=measured[angle]: _m
    try:
        answers = _drive_rotate(row)
    finally:
        image_processor.rotate_trig = original
    return agrees(unescape(row["value"]), answers.get(row["field"], MISSING))


def compare() -> int:
    """Diff PyFiji against every recorded cell, and say which field moved."""
    on_path()
    rows = read_reference()

    # The join, and it fails before a single answer is diffed.
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the recipe now makes {have}, the reference measured "
                  f"{'/'.join(sorted(want))} — the join is broken", file=sys.stderr)
            return 1

    measured_trig = trig_table(rows)
    counts: dict[str, int] = {}
    gated: dict[str, int] = {}
    differ = []
    libm = []
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        answers = case_answers(row)
        if answers.get("gated"):
            gated[row["group"]] = gated.get(row["group"], 0) + 1
            continue
        if answers["outcome"] != row["outcome"]:
            differ.append((row, f"outcome {answers['outcome']}", row["outcome"]))
            continue
        if row["outcome"] != "OK":
            continue
        got = answers.get(row["field"], MISSING)
        if agrees(unescape(row["value"]), got):
            continue
        ulps = _libm_ulps(row, got)
        if ulps is not None:
            libm.append((row, got, unescape(row["value"]), ulps))
            continue
        if _explained_by_libm(row, measured_trig):
            libm.append((row, got, unescape(row["value"]), None))
            continue
        differ.append((row, got, unescape(row["value"])))

    total = len(rows)
    compared = total - sum(gated.values())
    print(f"{total} reference cells over {len(_CASES)} cases: {compared} compared, "
          f"{compared - len(differ) - len(libm)} agree, {len(differ)} disagree, "
          f"{len(libm)} differ only through Math.sin, "
          f"{sum(gated.values())} gated on GenericDialog.addSlider")
    for group in sorted(counts):
        bad = sum(1 for r, _g, _w in differ if r["group"] == group)
        soft = sum(1 for r, _g, _w, _u in libm if r["group"] == group)
        note = f", {gated[group]} gated" if group in gated else ""
        note += f", {soft} libm" if soft else ""
        print(f"    {group:11s} {counts[group]:5d} cells, {bad} disagree{note}")
    if libm:
        # **DECLINED, and derived rather than listed.** `image_processor.rotate_trig`'s
        # docstring is the account: `Math.sin` is a 1-ulp method, this JVM answers fdlibm's
        # value, and this machine's libm answers one ulp away at `sin(-PI/4)`. A pixel cell
        # is excused **only** after being re-driven with the `trig` group's own measured
        # pair and agreeing exactly, so nothing else can hide behind it.
        print(f"  DECLINED libm: {len(libm)} cell(s) differ only through Math.sin's last "
              f"bit -- every pixel cell among them re-derives exactly from the trig group's "
              f"measured sine; see image_processor.rotate_trig")
        for r, got, want, ulps in libm[:8]:
            tail = f" ({ulps} ulp)" if ulps is not None else " (re-derived exactly)"
            print(f'    {r["group"]:7s} {r["specimen"]:6s} {r["state"]:20s} '
                  f'{r["field"]}: want {want!r} got {got!r}{tail}')
        if len(libm) > 8:
            print(f"    ... and {len(libm) - 8} more")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:9s} {r["specimen"]:6s} {r["door"]:24s} {r["state"]:22s} '
              f'{r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/rotator-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/rotator_reference.js under jjs")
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
