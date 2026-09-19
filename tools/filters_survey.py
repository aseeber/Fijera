"""Diff PyFiji's six `ij.plugin.filter.Filters` rows against ij1 1.54p, cell for cell.

    .venv/Scripts/python.exe tools/filters_survey.py --write-synth
    .venv/Scripts/python.exe tools/filters_survey.py --measure
    .venv/Scripts/python.exe tools/filters_survey.py --compare

`--measure` runs `tools/filters_reference.js` under the bundled JRE's `jjs` with
`ij-1.54p.jar` on the classpath and **no Fiji anywhere** — `docs/agents/measuring.md` §3,
and `tools/fiji_locks.py --census` puts the oracle in the *neither* bucket. It is a flag
rather than a command line in a comment for `shadows_survey`'s reason: an unattended agent
cannot type a `jjs` command line, and the same measurement behind a tool's flag can.

`--write-synth` is a **listing**, not an input: nothing downstream reads the `.npy` files.
Both languages build the specimens from the `SPECIMENS` recipe below, and the `in_md5`
column is what says the two agree — `--compare` re-derives every digest and hard-fails
before it diffs a single answer.

WHY THE MACRO OPTIONS ARE ON FOR THE WHOLE RUN AND NOT FOR ONE GROUP
====================================================================
`tools/shadows_reference.js` installed an options string around its `setup` group alone,
because the only modal it had to suppress was `IJ.setupDialog`'s `Process Stack?`. This
class has a **second** dialog and it is inside `run`: `Add Specified Noise...` builds a
`GenericDialog` at `Filters.java:74` on the first slice of every click. So the string is in
force from the first row to the last, the thread is renamed once, and `filters-env.tsv`
records it — which makes every `setup` return in this table the `macroOptions!=null` arm of
`IJ.java:1262`, exactly as the whole of `command-effects.tsv` is.

THE ONE ARM THIS ORACLE CANNOT REACH
====================================
**`gd.wasCanceled()` is false under macro options and there is no way to make it true.**
`GenericDialog.showDialog` returns at `:1509-1512` having shown nothing, and the flag is
written only by the Cancel button's action listener. So `Filters.java:77-80` — the arm that
sets `canceled` and stops the rest of a stack — is transcribed from source and measured
nowhere, which is `Shadows`' `IJ.escapePressed` arm one class over. It is a *condition*
rather than a gap: `tests/test_filters.py` drives it by setting the flag on PyFiji's own
dialog, which is an assertion about PyFiji and not a reading of ij1, and says so.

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
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "filters-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "filters-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "filters-env.tsv"

#: The JRE and the jar `--measure` drives, spelled the way every `.js` reference in this
#: tree spells them. `docs/agents/measuring.md` §3.
JRE = Path("C:/Utility/Fiji.app/java/win64/"
           "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "filters_reference.js"

#: ij1's four `getBitDepth()` answers and the numpy dtype each specimen is built in.
#: 24 is RGB, which occupies 32 bits — `Plane` packs it `0xAARRGGBB` in a `uint32`.
DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: `(bits, h, w, fills)`, a fill being `[y0, y1, x0, x1, value]` applied in order over a
#: zero background. **Mirrored literally in `tools/filters_reference.js`**; `in_md5` is what
#: says the two agree.
#:
#: Four shapes are here for one branch each, and between them they are why this table is
#: fifteen specimens rather than six:
#:
#:   * **`column8` is one pixel wide**, which is `ImageProcessor.smooth`/`sharpen`/
#:     `findEdges`' `if (width>1)` guard (`:1634`, `:1640`, `:1649`) and, one level down,
#:     `ByteProcessor.filter`'s `width==1` short circuit into `filterEdge` (`:571-574`).
#:   * **`columnRGB` is the same shape in colour**, and it is the specimen that **overturned
#:     a reading**. `ColorProcessor` overrides `findEdges` (`:820-822`) without the guard,
#:     which the transcription took to mean a 1-wide RGB image finds edges where every other
#:     type does not; this row said the answer is the untouched specimen, because the arm
#:     the override reaches calls `r.findEdges()` — the *guarded* inherited method — on each
#:     of three `ByteProcessor`s. `column16` and `column32` are the controls that make that a
#:     comparison rather than a claim.
#:   * **`row8` is one pixel tall**, where the guard does *not* fire and the interior loop's
#:     bounds collapse instead — `yMax < yMin`, so every pixel is written by `filterEdge`.
#:   * **`alphaRGB` carries a transparent pixel**, which is the only way to see that
#:     `Find Edges` and `Add Noise` lose the alpha byte (through `getRGB`/`setRGB`) while
#:     `Invert` and `Smooth` also write `0xff000000` but by two other lines. Four rows, one
#:     answer, four different reasons — and a specimen that is opaque everywhere cannot tell
#:     any of them from a fifth reason that does not exist.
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
    "impulse8": (8, 7, 7, [[3, 4, 3, 4, 100]]),
    "imp16": (16, 16, 24, [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]),
    "column16": (16, 6, 1, [
        [0, 6, 0, 1, 900], [2, 3, 0, 1, 40000], [5, 6, 0, 1, 0]]),
    "impulse16": (16, 7, 7, [[3, 4, 3, 4, 1000]]),
    "f32": (32, 24, 16, [
        [0, 24, 0, 16, -1000.0], [0, 24, 8, 16, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]),
    "column32": (32, 6, 1, [
        [0, 6, 0, 1, -2.5], [2, 3, 0, 1, 1000.0], [5, 6, 0, 1, 0.0]]),
    "impulse32": (32, 7, 7, [[3, 4, 3, 4, 1.0]]),
    "rgb": (24, 16, 24, [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]),
    "columnRGB": (24, 6, 1, [
        [0, 6, 0, 1, 0xFF204060], [2, 3, 0, 1, 0xFFC0A080], [5, 6, 0, 1, 0xFF000000]]),
    "alphaRGB": (24, 7, 7, [
        [0, 7, 0, 7, 0xFF204060], [3, 4, 3, 4, 0x006432C8], [0, 1, 6, 7, 0x80FFFFFF]]),
}

SPECIMEN_ORDER = ("plain8", "tiny8", "column8", "row8", "flat8", "impulse8",
                  "imp16", "column16", "impulse16",
                  "f32", "column32", "impulse32",
                  "rgb", "columnRGB", "alphaRGB")

#: The six arguments `Filters.run` dispatches on (`:35`, `:43`, `:50`, `:57`, `:64`, `:69`),
#: in the order the class writes them — which is **not** the menu's order and not the order
#: `IJ_Props.txt` lists the two noise rows in. `filters.MENU_ROWS` carries the label each one
#: draws; this tuple is the class's own dispatch order and is what the table's rows follow.
ARGUMENTS = ("invert", "smooth", "sharpen", "edge", "add", "noise")

#: A seventh, and it names nothing: `run` has no `else`, so `Filters` with a misspelled
#: argument runs, touches nothing and reports success — exactly as `Shadows` does
#: ([#433](https://github.com/aseeber/PyFiji/issues/433)). Driven in the `row` and `setup`
#: groups so that *"reports success"* is a cell rather than a reading of the source.
UNKNOWN_ARGUMENT = "notanarg"

#: The five `ImageProcessor` methods the six rows reach, driven in the `door` group without
#: `Filters` in front of them. Each is abstract or overridden, so these rows are where the
#: four-way divergence lives; the `row` group is where the class's own four contributions do.
DOORS = ("invert", "smooth", "sharpen", "findEdges", "noise")

#: The rois the `roi` group drives, as `(x, y, w, h)`. Every one of them fits inside the
#: four specimens that group uses, whose smallest bound is 16 in both axes.
#:
#:   * `origin` starts at the image's corner, so `roiX>0` is false and the left column of
#:     the 3x3 window clamps.
#:   * `inner` touches no edge, so `byte_processor._roi_bounds` leaves `filterEdge` unused.
#:   * `corner` ends on the right and bottom edges, which is the pair of `filter`'s four
#:     edge-walk guards a roi at the origin cannot reach.
#:   * `point` is one pixel, where the interior is empty and the answer is entirely
#:     `filterEdge`'s — or, on the two `filter3x3` classes, entirely the clamped window's.
ROIS = {
    "origin": (0, 0, 6, 5),
    "inner": (3, 2, 7, 6),
    "corner": (9, 11, 7, 5),
    "point": (9, 8, 1, 1),
}
ROI_ORDER = ("origin", "inner", "corner", "point")

#: The four specimens the `roi` and `noroi` groups drive — one of each pixel type, because
#: what a rectangle means is decided by the override and not by the row.
ROI_SPECIMENS = ("plain8", "imp16", "f32", "rgb")

#: `setup`'s third argument, as the `state` column spells it: no image at all, one plane, or
#: seventeen. Seventeen because `Shadows`' reference used it and the two tables are then
#: comparable on the one thing they share — `IJ.setupDialog`'s stack fork.
STATE_SLICES = {"null": 0, "n1": 1, "n17": 17}
STATE_ORDER = ("null", "n1", "n17")

#: The options string in force for the whole run. **It names `standard` nowhere**, which is
#: the point: `GenericDialog.getNextNumber`'s macro branch falls back to the field's own text
#: when the key is absent (`GenericDialog.java`, the `theText.equals(originalText)` arm), so
#: every `noise` row outside the `sd` group uses the static as it stands. The `sd` group
#: installs a different string for exactly that reason.
#:
#: The trailing space is `Macro.getOptions`' convention and is reproduced exactly;
#: `shadows_survey.MACRO_OPTIONS` has the same shape and the same reason.
MACRO_OPTIONS = "filtersreference=1 "

#: The standard deviations the `sd` group types into the dialog, as the `state` column
#: spells them. `40` moves the static away from the default; `0` is a noise call that draws
#: a gaussian per pixel and rounds every one of them to zero — so the pixels do not move and
#: the **stream does**, which no digest can see and the `value` cell can; `none` installs an
#: options string naming no key at all, which is the fall-back arm.
SD_STATES = ("40", "0", "none")

#: The `invert16` group's `state`, spelled `<fullRange>/<default16bitRange>/<window>`.
#:
#: The first two are `Prefs.fullRange16bitInversions` (the arm `ShortProcessor.java:583`
#: selects on) and `ImagePlus.getDefault16bitRange()` (the `range` its `if` arm computes;
#: `12` and `8` are two of the six spellings `setDefault16bitRange` validates at `:3193-3197`,
#: and `0` is unset). Neither reaches a 32-bit image, which is why the 32-bit specimens are
#: in the group anyway: they are the control that says so.
#:
#: The third is a **display range set before the call**, and it is the whole reason this
#: group exists rather than four more `door` rows. `ShortProcessor.invert`'s `else` arm
#: calls `resetMinAndMax()` *before* `process(INVERT)` (`:594-595`) and puts the old window
#: back at `:596`, so a windowed 16-bit image is inverted about its **pixels** and left
#: displaying through its **window** — two different pairs of numbers in one call.
#: `FloatProcessor.invert` does no such thing: it reads the window as it stands (`:450-451`)
#: and writes it back nowhere, so on 32-bit the window *is* the arithmetic. Same menu row,
#: opposite relationship between what is shown and what is computed.
INVERT_STATES = ("false/0/-", "true/0/-", "true/12/-", "true/8/-",
                 "false/0/100-40000", "true/0/100-40000")

#: The four specimens the `invert16` group drives — two 16-bit, where the two preferences
#: bite, and two 32-bit, where they cannot and the window does.
INVERT_SPECIMENS = ("imp16", "impulse16", "f32", "impulse32")

#: The `stack` group's two specimens and the `state` values it drives, one per slice reached.
#: `impulse8` is the control: `Filters.java:38`'s first term is `getBitDepth()==16`, so an
#: 8-bit stack never reaches the reset however many slices it has.
STACK_SPECIMENS = ("impulse16", "impulse8")
STACK_STATES = ("1", "2", "3")

#: The reference's columns, in order. `-` is an absent cell everywhere.
#:
#: `range` is **not** in `shadows-reference.tsv` and is the column this ticket needed:
#: `invert` and `noise` move the display range on two of the four pixel types and not on the
#: other two, so a table with only `out_md5` in it would grade four of the six rows blind.
#: It is a pair of IEEE bit patterns rather than printed doubles, because Nashorn prints a
#: Java `double` as a JavaScript number — `docs/agents/measuring.md` §1.
COLUMNS = ("group", "specimen", "door", "arg", "state", "roi",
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

    The `range` column's unit. A display range is a pair of `double`s that came out of a
    `findMinAndMax` over `float`s or `short`s, so its last bits are exactly what a
    transcription gets wrong, and printing it as a decimal would hide that behind two
    languages' formatters.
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
    and report the hole as a divergence. `rows.threw` is the tell.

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
          f"instance={env.get('ij.instance')}")
    return 0


# --------------------------------------------------------------------- PyFiji's side
#: The seed armed before every row that draws a gaussian. One number for the whole table,
#: because `ImageProcessor.seed` is **one-shot** — each `noise` sets it back to NaN
#: (`ByteProcessor.java:877`) — so arming it per row is the only way a row's answer is a
#: property of the row rather than of everything that ran before it.
RANDOM_SEED = 1234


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


def _range_cell(plane) -> str:
    """The `range` column for a `Plane` — `getMin()`/`getMax()` as two bit patterns.

    `Plane.range()` **is** `getMin()`/`getMax()`, including the scan-when-unset rule that
    differs per pixel type, which is why this reads through it rather than off `dmin`/`dmax`:
    a `ByteProcessor`'s range is 0..255 whatever its pixels are, and a `FloatProcessor`'s is
    a `findMinAndMax` that skips NaN.
    """
    lo, hi = plane.range()
    return f"{hex64(lo)}/{hex64(hi)}"


def _line_roi():
    """A selection whose `isArea()` is false — what `Filters.setup:23` tests for.

    A `LINE`, which is the first of the four non-area types `is_area` excludes. The `noroi`
    group's whole subject is that this makes `run` throw the rectangle away at `:33`, so the
    *type* is what matters and the coordinates do not — the oracle builds a real
    `ij.gui.Line` and this builds the `Roi` whose `type` field says the same thing.
    """
    from pyfiji.ij1 import roi as roi_module

    return roi_module.Roi(x=2, y=3, width=7, height=4, type=roi_module.LINE)


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """Drive PyFiji through whatever door the reference row names, and read the same cells.

    **Shared with `tests/test_filters.py` on purpose** — `shadows_survey.pyfiji_row`'s
    arrangement. Two spellings of *"what PyFiji answers"* is how the survey and the suite
    drift, and a drift here reads as ij1 changing its mind.

    A row PyFiji refuses comes back as `outcome=REFUSED` with the refusal in `note`;
    `--compare` counts those under the note rather than diffing them.
    """
    from pyfiji.ij1 import filters, image_processor, macro, prefs
    from pyfiji.ij1.shortfall import NotTranscribed

    group, name = row["group"], row["specimen"]
    bits = SPECIMENS[name][0]
    out = {"outcome": "OK", "out_md5": "-", "range": "-", "value": "-", "probe": "-",
           "note": "-"}
    roi = None if row["roi"] == "-" else ROIS[row["roi"]]
    macro.set_options(MACRO_OPTIONS if group != "sd" else _sd_options(row["state"]))
    try:
        if group in ("row", "roi", "noroi"):
            result = _drive_row(filters, image_processor, name, row["arg"], roi,
                                line_roi=(group == "noroi"))
        elif group == "door":
            result = _drive_door(image_processor, name, row["door"], roi)
        elif group == "setup":
            out["value"] = str(_drive_setup(filters, name, row["arg"], row["state"]))
            return out
        elif group == "sd":
            result, out["value"] = _drive_sd(filters, image_processor, name, row["arg"],
                                             row["state"])
        elif group == "invert16":
            result = _drive_invert16(image_processor, name, row["state"], prefs)
        elif group == "stack":
            result, out["value"] = _drive_stack(filters, name, row["state"])
        else:                                                # pragma: no cover
            raise AssertionError(f"unknown group {group!r}")
        out["out_md5"] = digest(result.pixels)
        out["range"] = _range_cell(result)
        out["probe"] = probe(result.pixels, bits)
    except NotTranscribed as exc:
        return {"outcome": "REFUSED", "out_md5": "-", "range": "-", "value": "-",
                "probe": "-", "note": str(exc)}
    finally:
        macro.set_options(None)
    return out


def _sd_options(state: str) -> str:
    """The `sd` group's options string — `standard=<v> `, or the keyless one for `none`.

    `Macro.trimKey` (`Macro.java:159-168`) takes the first word of the label, lowercased and
    stripped of a colon, so `"Standard Deviation:"` is looked up as **`standard`**. That
    derivation is ij1's and is written out here because a reader would otherwise guess
    `standarddeviation` and get the fall-back arm without noticing.
    """
    if state == "none":
        return MACRO_OPTIONS
    return f"standard={state} "


def _drive_row(filters, image_processor, name, arg, roi, line_roi=False):
    """The `row`, `roi` and `noroi` groups: `Filters.setup` then `Filters.run`."""
    imp = _image(name, 1)
    if line_roi:
        imp.roi = _line_roi()
    f = filters.Filters()
    f.setup(arg, imp)
    image_processor.set_random_seed(RANDOM_SEED)
    return f.run(_plane(name), roi=roi, mask=None, snapshot=None)


def _drive_door(image_processor, name, door, roi):
    """The `door` group: the five `ImageProcessor` methods, with no `Filters` in front."""
    from pyfiji.ij1 import filters

    plane = _plane(name)
    image_processor.set_random_seed(RANDOM_SEED)
    if door == "invert":
        return image_processor.invert(plane, roi)
    if door == "smooth":
        return image_processor.smooth(plane, roi)
    if door == "sharpen":
        return image_processor.sharpen(plane, roi)
    if door == "findEdges":
        return image_processor.find_edges(plane, roi)
    return image_processor.noise(plane, filters.ADD_NOISE_SD, roi)


def _drive_setup(filters, name, arg, state):
    """The `setup` group: the flags `setup` returns, per argument and image state."""
    return filters.Filters().setup(arg, _image(name, STATE_SLICES[state]))


def _drive_sd(filters, image_processor, name, arg, state):
    """The `sd` group: what the dialog leaves in the static, and which row reads it.

    **Nothing is reset between these rows, and that is the measurement rather than a
    weakness of it.** `Filters.sd` is a `private static` with no setter (`getSD` at `:91-93`
    is a getter), so the only thing in ij1 that can move it is the dialog — which means the
    group is *order dependent by construction* and each row reports what the rows before it
    left behind. A first draft of this function called `set_sd(None)` first, to make every
    row independent; four cells disagreed with the oracle, all of them `value`, and the
    disagreement was the reset. It is gone.

    The `value` cell is `get_sd()` **after** the row, so `Add Noise`'s three rows are the
    ones that carry the finding: the literal at `Filters.java:65` cannot move the static, and
    those rows still report 40, then 0, then 0 — the numbers the `noise` row before each one
    typed.
    """
    imp = _image(name, 1)
    f = filters.Filters()
    f.setup(arg, imp)
    image_processor.set_random_seed(RANDOM_SEED)
    result = f.run(_plane(name), roi=None, mask=None, snapshot=None)
    return result, hex64(filters.get_sd())


def _drive_invert16(image_processor, name, state, prefs):
    """The `invert16` group: `invert`'s arms, the two preferences and the window.

    `state` is `<full_range>/<default_range>/<window>`, spelled as `INVERT_STATES` writes
    it. Both preferences are session state in PyFiji exactly as they are statics in ij1 —
    the first is never loaded and never saved (`prefs.FULL_RANGE_16BIT_INVERSIONS`) and the
    second is `ContrastAdjuster`'s — so setting them here is the same act the oracle
    performs, and both are restored afterwards so a row cannot reach the next one.
    """
    full, default_range, window = state.split("/")
    plane = _plane(name)
    if window != "-":
        lo, hi = window.split("-")
        plane = plane.like(plane.pixels, dmin=float(lo), dmax=float(hi))
    before_full = prefs.get(prefs.FULL_RANGE_16BIT_INVERSIONS)
    before_range = prefs.get(prefs.DEFAULT_16BIT_RANGE)
    try:
        prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, full == "true")
        prefs.set(prefs.DEFAULT_16BIT_RANGE, int(default_range))
        return image_processor.invert(plane, None)
    finally:
        prefs.set(prefs.FULL_RANGE_16BIT_INVERSIONS, before_full)
        prefs.set(prefs.DEFAULT_16BIT_RANGE, before_range)


#: The window the `stack` group sets on its image before inverting, and **without it the
#: group would measure nothing**: `imp.resetDisplayRange()` at `Filters.java:39` ends in
#: `ip.resetMinAndMax()`, and a never-windowed image's range already *is* its extremes — so
#: the call fires and changes no number. Inverting about the extremes preserves them too, so
#: only a window that disagrees with the pixels can show that the reset happened at all.
STACK_WINDOW = (100.0, 40000.0)

#: How many slices the `stack` group's image has. `Filters.java:38` tests
#: `slice==imp.getStackSize()`, so this is the number the counter has to reach.
STACK_SLICES = 3


def _drive_stack(filters, name, state):
    """The `stack` group: the `invert` arm's slice counter, one slice at a time.

    `state` is the one-based slice number reached so far. The `value` cell is the **image's**
    display range after that slice, which is what `Filters.java:38-39` moves — so the group's
    whole finding is that the cell is `STACK_WINDOW` for every slice but the last and the
    image's own extremes after it.

    One `Filters` instance across the slices, because that is what `PlugInFilterRunner` does
    and the counter is per instance; a fresh one per slice would never reach the condition.

    **The plane handed to `run` is fresh each time and is not the image's own**, which is a
    simplification of what the runner does and is chosen so the two languages can be
    arranged identically: ij1's runner re-points one `ImageProcessor` at each slice's pixel
    array, and neither side here needs that to answer the question, because the cell being
    read is the *image's* range and the condition being tested is a counter. What is given
    up is the ability to see `resetDisplayRange` rescan inverted pixels; what is kept is
    exactly when it is called, which is the arm this group is about.
    """
    imp = _image(name, STACK_SLICES)
    imp.set_display_range(*STACK_WINDOW)
    f = filters.Filters()
    f.setup("invert", imp)
    result = None
    for _ in range(int(state)):
        result = f.run(_plane(name), roi=None, mask=None, snapshot=None)
    lo, hi = imp.display_range()
    return result, f"{hex64(lo)}/{hex64(hi)}"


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
            if row[column] == ours[column]:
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
                    help="run tools/filters_reference.js under jjs")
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
