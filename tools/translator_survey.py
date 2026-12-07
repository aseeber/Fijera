"""Drive ij1's `Translator`, `ImageProcessor.translate` and `getPixelInterpolated`, then diff.

    .venv/Scripts/python.exe tools/translator_survey.py --write-synth
    .venv/Scripts/python.exe tools/translator_survey.py --measure
    .venv/Scripts/python.exe tools/translator_survey.py --compare

Three arms and no `--check`, which is `rotator_survey`'s and `convolver_survey`'s shape:
`--measure` needs `jjs` and a jar, so it is not a thing a sweep can run on a checkout.
`tests/test_translator.py` is what asserts the committed table, and it imports the comparison
functions from here rather than restating them.

WHAT THIS GRADES, GROUP BY GROUP
================================

    statics     Translator's three `private static` initialisers, its two
                instance fields and its flags word                          1 case
    slider      `GenericDialog.addSlider`'s arithmetic for **this row's two
                calls** -- the mechanism the row waits on, minus its peer --
                and the negative that `:890-891`'s `"Angle:"` comparison is
                Rotator's alone
    interp      `getPixelInterpolated` over four classes and three methods,
                and `getPixel` off every edge
    translate   the sweep: four classes x three methods x nine offsets x
                three background states, plus three selections and the
                deprecated three-argument overload
    overlay     `Overlay.translate`, both overloads, over a plain and a
                subpixel selection
    row         `setup` + `showDialog` under six macro options strings and
                **both arms of `IJ.isMacro()`**
    setup       `setup` with and without an overlay

`docs/wayfinder/translator-rows.md` is the findings; `tools/translator_reference.js` is the
oracle and its header is the account of what each group is for.

TWO GATES AND THEY ARE DIFFERENT ABSENCES
=========================================
`rotator_survey` had one: every cell PyFiji could not answer was waiting on this file's own
unwritten driver. (It was `GenericDialog.addSlider` until #545 built that widget; the gate
survived the mechanism, which is why it is named for the stub now.) This one has two, so
`compare` counts them by **name** rather than only by group -- the `row` and `setup` groups
wait on that driver, and six cells of the
`overlay` group wait on `Roi.setLocation(double,double)`, which no mechanism queue entry
covers and `ij1/roi.py` refuses inline. A single `gated` total would have let one absence hide
inside the other's number.

THE SPECIMEN RECIPES BELOW ARE THE ORACLE'S, CHARACTER FOR CHARACTER
====================================================================
Neither side reads a file -- `ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89),
so opening a TIFF would have loaded this machine's preferences before anything was measured.
Both sides build from the recipe and `in_md5` is the join; `compare()` re-derives it before it
diffs a single cell, because a recipe edit would otherwise grade PyFiji against the wrong
image and report it as a transcription error.

They are also `rotator_survey`'s recipes character for character, on purpose: the two doors
are the two halves of `Image > Transform`'s arithmetic, and a difference between the two
tables should be the door and never the picture.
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
SYNTH = REPO / "build" / "translator-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "translator-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "translator-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "translator_reference.js"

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

#: The oracle's `ROI_RECTS`, `(x, y, w, h)` — `set_roi`'s tuple.
ROI_RECTS = {"b8": (3, 2, 14, 11), "inv8": (3, 2, 14, 11), "s16": (2, 3, 12, 9),
             "sig16": (2, 3, 12, 9), "f32": (2, 2, 11, 8), "rgb": (4, 3, 11, 10)}

METHOD_INDEX = {"None": 0, "Bilinear": 1, "Bicubic": 2}

#: What `Translator`'s three statics start at, for the `statics` group's own join.
STATIC_INITIAL = {"xOffset": 15.0, "yOffset": 15.0, "interpolationMethod": 0}

#: The two gates, by the name the refusal gives itself. `compare` reports them separately —
#: see the module docstring.
SLIDER_GATE = "GenericDialog.addSlider"
SET_LOCATION_GATE = "Roi.setLocation(double,double)"

MISSING = "<absent>"

#: `Float.floatToIntBits` collapses **every** NaN to this, where `floatToRawIntBits` keeps the
#: payload — and `f32` carries `0x7FC0DEAD` precisely so the two can be told apart. Every door
#: this survey drives on a 32-bit specimen goes through the collapsing one.
QUIET_NAN_BITS = 0x7FC00000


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
    friends, which is Java's own order and not this machine's, so the view here has to say so.
    An 8-bit specimen has no order to get wrong and is the control that says the rest of the
    pipeline is right when a 16-bit one disagrees.
    """
    a = np.ascontiguousarray(a)
    if a.dtype == np.uint8:
        return hashlib.md5(a.tobytes()).hexdigest()
    return hashlib.md5(a.astype(a.dtype.newbyteorder(">")).tobytes()).hexdigest()


def plane(name: str, pixels=None):
    """The specimen as an `image_processor.Plane`, with the two decorated ones decorated.

    `inv8` carries an **inverted LUT** and `sig16` the signed-16-bit calibration table.
    Neither decoration can change a `translate` answer — that is what those two specimens are
    here to say, and `rotator-reference.tsv` is where both of them do change one.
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

    Four corners and the centre. `ip.get(x,y)` is what the oracle calls, so a 32-bit probe is
    `Float.floatToIntBits` and a 24-bit one is the packed int **printed signed** — Nashorn's
    `"" + ip.get(...)` is a Java `int`, and `0xFF0A14C8` has the high bit set.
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


def as_java_int(value, bits: int) -> str:
    """One pixel as the **int** ij1's `getPixel`/`getPixelInterpolated` hand back.

    Three currencies in one method family, and this is where they meet:

    * 8- and 16-bit are the pixel value, masked, and the value *is* the int;
    * 32-bit is `Float.floatToIntBits`, which collapses every NaN to `QUIET_NAN_BITS`;
    * 24-bit is the packed `0xAARRGGBB`, printed **signed** because a Java `int` is.

    This is the conversion `image_processor.get_pixel_interpolated`'s docstring argues away
    inside `translate` — the bit pattern round-trips through `putPixel` — and cannot be argued
    away here, because the `interp` group reads the accessor's answer directly.
    """
    if bits == 32:
        f = float(value)
        if math.isnan(f):
            return str(int(np.uint32(QUIET_NAN_BITS).view(np.int32)))
        return str(int(np.float32(f).view(np.int32)))
    if bits == 24:
        return str(int(np.uint32(int(value)).view(np.int32)))
    return str(int(value))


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
    `outcome` cell and keeps going, so a driver that trusted `subprocess.call` alone would go
    on to `--compare` against a truncated table and report the hole as agreement.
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
        print("the JVM loaded this machine's IJ_Prefs.txt, so the run measured this machine "
              "and not ij1 (#89) — the reference is not usable", file=sys.stderr)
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
            row["dx"], row["dy"], row["method"], row["roi"], row["bg"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field PyFiji answers for one reference case, computed once and cached.

    A case is a drive, not a cell: the reference spends one row per observable and this would
    otherwise translate an image for each of them.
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
    if group == "interp":
        return _drive_interp(row)
    if group == "translate":
        return _drive_translate(row)
    if group == "overlay":
        return _drive_overlay(row)
    if group in ("row", "setup"):
        return _drive_row(row)
    raise SystemExit(f"unknown group {group!r} in {REFERENCE.name}")


def _drive_statics() -> dict:
    on_path()
    from pyfiji.ij1 import image_processor, translator

    fresh = translator.Translator()
    return {"outcome": "OK",
            "xOffset": translator.X_OFFSET,
            "yOffset": translator.Y_OFFSET,
            "interpolationMethod": str(translator.INTERPOLATION_METHOD),
            "previewing": str(fresh.previewing).lower(),
            "overlayOnly": str(fresh.overlay_only).lower(),
            "flags": str(fresh.flags),
            "interpolationMethods": ",".join(image_processor.INTERPOLATION_METHODS),
            "NONE": str(image_processor.NONE)}


def _slider_case(state: str):
    """`(label, min, max, default, step)` recovered from the reference's own `state` cell.

    The reference spells the case rather than indexing one, so the parameters cross the TSV
    and a reordered `SLIDER_CASES` cannot silently regrade a different call. `state` is
    `"<label>|<min>|<max>|<default>|<step>"` — **pipe-separated**, because this row's labels
    contain a space where `Rotator`'s `"Angle:"` does not.
    """
    label, lo, hi, default, step = state.split("|")
    return label, float(lo), float(hi), float(default), float(step)


def _drive_slider(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import generic_dialog

    label, lo, hi, default, step = _slider_case(row["state"])
    _lo, _hi, _default, scale, digits, text = generic_dialog.slider_parameters(
        label, lo, hi, default, step)
    return {"outcome": "OK", "defaultText": text, "scale": scale, "digits": digits,
            "digitsOfStep": generic_dialog.slider_digits(step)}


def _drive_interp(row: dict[str, str]) -> dict:
    on_path()
    from pyfiji.ij1 import image_processor

    name = row["specimen"]
    bits = SPECIMENS[name][0]
    p = plane(name)
    background = image_processor.set_background_value(p, 77)
    if row["door"] == "getPixel":
        x, y = (int(v) for v in row["state"].split(","))
        got = image_processor._translate_get_pixel(
            p, np.array([[x]], dtype=np.int64), np.array([[y]], dtype=np.int64))
        return {"outcome": "OK", "value": as_java_int(got[0, 0], bits)}
    x, y = (float(v) for v in row["state"].split(","))
    method = METHOD_INDEX[row["method"]]
    got = image_processor.get_pixel_interpolated(
        p, np.array([[x]], dtype=np.float64), np.array([[y]], dtype=np.float64),
        method, background)
    return {"outcome": "OK", "value": as_java_int(got[0, 0], bits),
            "bgValue": background}


def _drive_translate(row: dict[str, str]) -> dict:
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
    # **The background is read and not passed.** `translate` takes no background parameter,
    # because `ImageProcessor.java:2402` overwrites the duplicate's before any read consults
    # it — so the three rows of every `bg` triple are graded against one answer, and that
    # equality is the claim. `background` above exists only for the `bgValue` cell.
    out = image_processor.translate(p, float(row["dx"]), float(row["dy"]), rect, method)
    return {"outcome": "OK", "out_md5": digest(out.pixels),
            "probe": probes(out.pixels, bits),
            # `getBackgroundValue()` read after the translate, which is the same number it
            # was before: this door writes the field on nothing, where
            # `ByteProcessor.rotate:1066` writes it on an inverted LUT.
            "bgValue": image_processor.background_value(p, background)}


def _drive_overlay(row: dict[str, str]) -> dict:
    """The `overlay` group — and **six of its cells are a gate of their own.**

    `Roi.translate:295-298` sends a subpixel selection, or any fractional offset, through
    `Roi.setLocation(double,double)`, which `ij1/roi.py` refuses by name. So this driver
    answers the int arm and reports the float arm as gated on a *different* absence from the
    row's — see the module docstring on why `compare` counts the two separately.
    """
    on_path()
    from pyfiji.ij1 import overlay as overlay_module
    from pyfiji.ij1 import roi as roi_module
    from pyfiji.ij1 import shortfall
    from pyfiji.ij1.java_math import double_string

    kind = row["state"].split(" @")[0].split("|")[0].strip()
    dx, dy = float(row["dx"]), float(row["dy"])
    if kind == "sub":
        item = roi_module.of_doubles(4.25, 4.5, 8.0, 6.0)
    else:
        item = roi_module.Roi(x=4, y=4, width=8, height=6, type=roi_module.RECTANGLE)
    before = item.sub_pixel
    items = [item]
    try:
        if row["door"] == "Overlay.translate/int":
            overlay_module.translate(items, int(dx), int(dy))
        else:
            overlay_module.translate_double(items, dx, dy)
    except shortfall.NotTranscribed:
        return {"gated": SET_LOCATION_GATE}
    bx, by, bw, bh = item.bounds_rect()
    fx, fy, fw, fh = item.float_bounds()
    return {"outcome": "OK",
            "subPixelBefore": str(before).lower(),
            "subPixelAfter": str(item.sub_pixel).lower(),
            "bounds": f"{bx},{by},{bw},{bh}",
            "floatBounds": ",".join(double_string(v) for v in (fx, fy, fw, fh))}


def _drive_row(row: dict[str, str]) -> dict:
    """The `row` and `setup` groups, and **both of them stop at the same statement.**

    `showDialog:49` is `gd.addSlider`, which `generic_dialog.add_slider` refuses by name — so
    PyFiji has no answer for any of these cells and the comparison says so rather than
    inventing one. What the reference recorded is what the mechanism would turn green.

    `setup` is here too although `Translator.setup:23-30` runs perfectly well: the reference
    reads `origOverlay` and `flags` off the *instance* by reflection, and the cell PyFiji
    could answer is one field of four. Gating the group rather than half of it keeps the
    number honest — `tests/test_translator.py` drives `setup` directly instead, which is
    where an assertion about it belongs.
    """
    return {"gated": SLIDER_GATE}


def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """Whether PyFiji's answer is ij1's, with `Double.toString` **parsed** rather than matched.

    The reference writes every `double` through `Double.toString`, which is the shortest
    decimal that round-trips — and Python's `repr` is a different shortest decimal for the
    same 64 bits (`1.0E7` against `10000000.0`). So a numeric cell is compared as a number and
    a string cell as a string, and which it is depends on what PyFiji put there: a digest is a
    `str`, a scale is a `float`.

    `NaN` compares equal to `NaN`, because a value that is undefined on both sides is an
    agreement and `==` says otherwise. It is reachable: `f32`'s interpolated rows.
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

    # The join, and it fails before a single answer is diffed.
    for name in SPECIMEN_ORDER:
        want = {r["in_md5"] for r in rows if r["specimen"] == name} - {"-"}
        have = digest(build(name))
        if want and want != {have}:
            print(f"specimen {name}: the recipe now makes {have}, the reference measured "
                  f"{'/'.join(sorted(want))} — the join is broken", file=sys.stderr)
            return 1

    counts: dict[str, int] = {}
    gated: dict[str, int] = {}
    reasons: dict[str, int] = {}
    differ = []
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        answers = case_answers(row)
        if answers.get("gated"):
            gated[row["group"]] = gated.get(row["group"], 0) + 1
            reasons[answers["gated"]] = reasons.get(answers["gated"], 0) + 1
            continue
        if answers["outcome"] != row["outcome"]:
            differ.append((row, f"outcome {answers['outcome']}", row["outcome"]))
            continue
        if row["outcome"] != "OK":
            continue
        got = answers.get(row["field"], MISSING)
        if agrees(unescape(row["value"]), got):
            continue
        differ.append((row, got, unescape(row["value"])))

    total = len(rows)
    compared = total - sum(gated.values())
    print(f"{total} reference cells over {len(_CASES)} cases: {compared} compared, "
          f"{compared - len(differ)} agree, {len(differ)} disagree, "
          f"{sum(gated.values())} gated")
    for reason in sorted(reasons):
        print(f"    gated on {reason}: {reasons[reason]} cell(s)")
    for group in sorted(counts):
        bad = sum(1 for r, _g, _w in differ if r["group"] == group)
        note = f", {gated[group]} gated" if group in gated else ""
        print(f"    {group:11s} {counts[group]:5d} cells, {bad} disagree{note}")
    for r, got, want in differ[:30]:
        print(f'  {r["group"]:9s} {r["specimen"]:6s} {r["door"]:26s} {r["state"]:26s} '
              f'{r["field"]}: want {want!r} got {got!r}')
    if len(differ) > 30:
        print(f"  ... and {len(differ) - 30} more")
    return 1 if differ else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build the specimens under build/translator-synth")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/translator_reference.js under jjs")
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
