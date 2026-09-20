"""Grade PyFiji's `ij.plugin.filter.Transformer` against ij1 1.54p, cell for cell.

Three arms and no `--check`, which is `rotator_survey`'s and `background_subtracter_survey`'s
shape and for their reason: the comparison is against a *committed* table, so the question
`--check` asks — *"does this tool still do what it says?"* — is already asked by
`tests/test_transformer.py`, which reads the same table back and drives the same doors. A
fourth arm would be a second spelling of one assertion, and `check_sweep`'s population would
grow for a tool that added no new question.

    --write-synth   build every specimen under `build/transformer-synth` and print its digest
    --measure       run `tools/transformer_reference.js` under `jjs` and check the run
    --compare       drive PyFiji over the reference's cases and diff every one

`--measure` holds **neither** lock (`docs/wayfinder/fiji-locks.md` §3): the oracle is a `jjs`
script with `ij-1.54p.jar` on the classpath and no Fiji anywhere — `docs/agents/measuring.md`
§3 — and every group that would otherwise raise a `YesNoCancelDialog` renames its thread and
installs macro options first, which is `Transformer.setup:22`'s other arm and not a
suppression bolted on from outside.

WHAT THE EIGHT GROUPS ASK
=========================

    rotate    the four doors over six specimens, no ROI, no range set
    roi       the same four with a rectangle on the source — two of them ignore it
    nan       the 32-bit specimen's saturated-exponent bit patterns, in and out
    range     `createProcessor`'s three rules, with the source's range set and unset
    setup     five arguments by four image states — the flag words, and `IJ.setupDialog`
    origin    the calibration reflection at one to four slices — the parity is the answer
    units     the unit swap, and the z unit that follows the x one
    stack     `StackProcessor.rotate90Degrees` at the class, so the source's fate is a cell

The `case_key` is `(group, specimen, door, state, arg, slices)` and it is asserted unique by
`tests/test_transformer.py`, which is #444's lesson: a key that is not unique is a hole with
no symptom, because one drive answers two cases and they agree for the wrong reason.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "transformer-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "transformer-reference.tsv"
ENV = REPO / "docs" / "wayfinder" / "transformer-env.tsv"
#: Spelled the way every `.js` reference in this tree spells them —
#: `docs/agents/measuring.md` §3. One jar, because `jjs -cp "a;b"` dies with `Illegal char`.
JRE = pathlib.Path("C:/Utility/Fiji.app/java/win64/"
                   "zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre")
IJ_JAR = pathlib.Path("C:/Utility/Fiji.app/jars/ij-1.54p.jar")
ORACLE = REPO / "tools" / "transformer_reference.js"

DTYPE = {8: np.uint8, 16: np.uint16, 32: np.float32, 24: np.uint32}

#: The oracle's `SPECIMENS`, `[bits, h, w, fills]` with a fill `[y0, y1, x0, x1, value]`.
#: Every one is non-square and asymmetric on both axes — see the oracle's own note on why a
#: square specimen cannot grade a transpose.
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
    so. An 8-bit specimen has no order to get wrong and is the control that says the rest of
    the pipeline is right when a 16-bit one disagrees.
    """
    a = np.ascontiguousarray(a)
    if a.dtype == np.uint8:
        return hashlib.md5(a.tobytes()).hexdigest()
    return hashlib.md5(a.astype(a.dtype.newbyteorder(">")).tobytes()).hexdigest()


def plane(name: str, pixels=None):
    """The specimen as an `image_processor.Plane`, with the two decorated ones decorated.

    `inv8` carries an **inverted LUT**, which is what `isInvertedLut` reads and what
    `createProcessor` carries across; `sig16` carries the signed-16-bit calibration table.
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


def odd_bits(a: np.ndarray) -> str:
    """The oracle's `oddBits` — every saturated-exponent or zero pattern, sorted, as hex.

    `Float.floatToRawIntBits` is the raw read, so a NaN's payload survives it; the group's
    finding is that the *doors* do not. The two zeroes are in the set because a sign bit can
    hide in one and a transpose that reconstructed rather than moved would lose it.
    """
    raw = np.ascontiguousarray(a, dtype=np.float32).view(np.uint32).ravel()
    exponent = (raw >> np.uint32(23)) & np.uint32(0xFF)
    odd = raw[(exponent == 0xFF) | ((raw & np.uint32(0x7FFFFFFF)) == 0)]
    return ",".join(sorted({f"{int(v):08x}" for v in odd}))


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
    return (row["group"], row["specimen"], row["door"], row["state"], row["arg"],
            row["slices"])


def case_answers(row: dict[str, str]) -> dict:
    """Every field of one case, driven once and memoised.

    One drive per case rather than per cell, because a case's cells are one call's answers —
    and because `origin` and `units` *mutate* an image, so re-driving per field would apply
    the reflection again and answer the next field from a different state.
    """
    key = case_key(row)
    if key not in _CASES:
        _CASES[key] = _DRIVERS[row["group"]](row)
    return _CASES[key]


def _door(plane_in, door: str, rect=None):
    """The oracle's `applyDoor` on this side — two return a new plane, two mutate."""
    from pyfiji.ij1 import image_processor

    if door == "rotateRight":
        return image_processor.rotate_right(plane_in)
    if door == "rotateLeft":
        return image_processor.rotate_left(plane_in)
    if door == "flipHorizontal":
        return image_processor.flip_horizontal(plane_in, rect)
    return image_processor.flip_vertical(plane_in, rect)


def _lut(out) -> str:
    """The oracle's `lutDigest` — 768 bytes of `IndexColorModel`, or a name.

    `Plane.palette` is `None` for the default grey ramp, which `ImageProcessor.getColorModel`
    *materialises* on demand (`:159-166`) — so `None` here and a grey ramp there are the same
    processor, and the ramp's own digest is what a cell holds. RGB has no table at all.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    if out.image_type == COLOR_RGB:
        return "direct"
    palette = out.palette
    if palette is None:
        ramp = np.arange(256, dtype=np.uint8)
        palette = np.stack([ramp, ramp, ramp], axis=1)
    table = np.asarray(palette, dtype=np.uint8)
    flat = np.concatenate([table[:, 0], table[:, 1], table[:, 2]])
    return hashlib.md5(flat.tobytes()).hexdigest()[:12]


def _inverted(out) -> str:
    """`isInvertedLut()`, ImageProcessor.java:230-236 — `reds[0]>reds[255]` and nothing else."""
    if out.palette is None:
        return "false"
    table = np.asarray(out.palette, dtype=np.uint8)
    return "true" if int(table[0, 0]) > int(table[255, 0]) else "false"


def _drive_rotate(row: dict[str, str]) -> dict:
    name = row["specimen"]
    bits = SPECIMENS[name][0]
    out = _door(plane(name), row["door"])
    lo, hi = out.range()
    return {"out_md5": digest(out.pixels), "out_w": str(out.width),
            "out_h": str(out.height), "probe": probes(out.pixels, bits),
            "min": lo, "max": hi, "lut": _lut(out), "invertedLut": _inverted(out)}


def _drive_roi(row: dict[str, str]) -> dict:
    from pyfiji.ij1 import image_processor

    name = row["specimen"]
    bits = SPECIMENS[name][0]
    rect = ROI_RECTS[name]
    src = plane(name)
    out = _door(src, row["door"], rect)
    # `qout.getRoi()` on the oracle's side. A rotation returns a **fresh** processor, whose
    # rectangle is the whole of it; a flip returns the one it was given, which still carries
    # the rectangle that was set on it. ADR 0007's `Plane` has no ROI field, so the answer is
    # the rule rather than a stored value — which is why the two arms are spelled apart here.
    if row["door"].startswith("rotate"):
        after = (0, 0, out.width, out.height)
    else:
        after = image_processor.set_roi(src, rect)
    return {"out_md5": digest(out.pixels), "out_w": str(out.width),
            "out_h": str(out.height), "probe": probes(out.pixels, bits),
            "roiAfter": _java_rectangle(after)}


def _java_rectangle(rect) -> str:
    """`java.awt.Rectangle.toString`, which is what the oracle's `"" + ip.getRoi()` prints."""
    x, y, w, h = rect
    return (f"java.awt.Rectangle[x={int(x)},y={int(y)},"
            f"width={int(w)},height={int(h)}]")


def _drive_nan(row: dict[str, str]) -> dict:
    src = plane("f32")
    bits_in = odd_bits(src.pixels)
    out = _door(src, row["door"])
    return {"bits_in": bits_in, "bits_out": odd_bits(out.pixels),
            "out_md5": digest(out.pixels)}


def _drive_range(row: dict[str, str]) -> dict:
    from pyfiji.ij1 import image_processor
    from pyfiji.ij1.image_plus import COLOR_RGB

    name = row["specimen"]
    src = plane(name)
    if row["state"] == "set":
        if src.image_type == COLOR_RGB:
            # **`ColorProcessor.setMinAndMax:161-186` is not a range assignment at all** — it
            # builds a 256-entry ramp and runs the pixels through it, forcing the alpha byte
            # opaque on the way (`:638`). `image_processor.set_min_and_max` refuses the type
            # by name for that reason and points here, and this is the method ij1 dispatches
            # to. So the rgb rows of this group grade a rotation of a *rescaled* image, which
            # is a different question from the other five and the only one ij1 asks.
            src = _rescaled_rgb(name)
        else:
            # `setMinAndMax(3, 7)` — on a `Plane` that is the pair of fields, which is also
            # what sets `ByteProcessor.baseCM` in ij1 and therefore the whole of the byte
            # conditional at `ByteProcessor.java:139-140`.
            src = image_processor.set_min_and_max(src, 3.0, 7.0)
    out = image_processor.rotate_right(src)
    lo, hi = out.range()
    src_lo, src_hi = src.range()
    return {"min": lo, "max": hi, "srcMin": src_lo, "srcMax": src_hi,
            "lut": _lut(out), "out_md5": digest(out.pixels)}


def _rescaled_rgb(name: str):
    """The rgb specimen after `ColorProcessor.setMinAndMax(3, 7)`, as a `Plane`.

    `color_processor.set_min_and_max` takes an `ImagePlus` because ij1's method writes the
    *image's* display range and then the front plane's pixels — one method, two stores — so
    the specimen goes through an image to reach it and comes back out as the processor the
    rotation is given.
    """
    from pyfiji.ij1 import color_processor

    imp = _stack_image(name, 1)
    color_processor.set_min_and_max(imp, 3.0, 7.0)
    return imp.processor()


def _stack_image(name: str, n_slices: int, labels=None):
    """An `ImagePlus` of `n_slices` copies of a specimen, the way the oracle builds one."""
    on_path()
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus

    bits = SPECIMENS[name][0]
    kind = {8: GRAY8, 16: GRAY16, 32: GRAY32, 24: COLOR_RGB}[bits]
    volume = np.stack([build(name) for _ in range(n_slices)])
    imp = ImagePlus(name, volume.reshape(1, n_slices, 1, *volume.shape[1:]), kind)
    if labels is not None:
        imp.slice_labels = list(labels)
    return imp


def _drive_setup(row: dict[str, str]) -> dict:
    from pyfiji.ij1 import macro, transformer

    state = row["state"]
    thread_options = None
    if state == "null":
        imp = None
    elif state == "single":
        imp = _stack_image("b8", 1)
    else:
        imp = _stack_image("b8", 3, ["one", "two", "three"])
        thread_options = "stack " if state == "stack/opts-stack" else "quiet "
    macro.set_options(thread_options)
    try:
        flags = transformer.Transformer().setup(row["arg"], imp)
        options = macro.get_options()
    finally:
        macro.set_options(None)
    return {"flags": str(flags),
            "stackSize": "-" if imp is None else str(imp.stack_size()),
            "macroOptions": "null" if options is None else options}


def _drive_origin(row: dict[str, str]) -> dict:
    from pyfiji.ij1 import macro, plugin_filter, transformer

    n = int(row["slices"])
    imp = _stack_image("b8", n, [f"s{i + 1}" for i in range(n)])
    imp.calibration.x_origin = 5.0
    imp.calibration.y_origin = 3.0
    macro.set_options("stack ")
    try:
        plugin = transformer.Transformer()
        flags = plugin.setup(row["arg"], imp)
        per_slice = bool(flags & plugin_filter.DOES_STACKS)
        calls = n if per_slice else 1
        for call in range(1, calls + 1):
            imp.set_slice(call if per_slice else 1)
            # The returned plane is discarded on purpose, and it is not a shortcut:
            # `imp.processor()` hands back a **view** into the image's own plane store, and
            # `flip_horizontal`/`flip_vertical` mutate it, so the write-back the runner would
            # do has already happened. ij1's `run(ip)` is `void` for exactly this reason.
            plugin.run(imp.processor())
    finally:
        macro.set_options(None)
    return {"flags": str(flags), "calls": str(calls),
            "xOrigin": imp.calibration.x_origin, "yOrigin": imp.calibration.y_origin,
            "w": str(imp.width), "h": str(imp.height),
            "stackSize": str(imp.stack_size()),
            "slice1_md5": digest(imp.plane(1, 1, 1))}


def _drive_units(row: dict[str, str]) -> dict:
    from pyfiji.ij1 import macro, transformer

    x_unit, y_unit, z_unit = _unit_case(row["state"])
    imp = _stack_image("b8", 1)
    cal = imp.calibration
    cal.set_x_unit(x_unit)
    if y_unit is not None:
        cal.set_y_unit(y_unit)
    if z_unit is not None:
        cal.set_z_unit(z_unit)
    cal.pixel_width = 0.25
    cal.pixel_height = 4.0
    cal.pixel_depth = 2.0
    macro.set_options(None)
    plugin = transformer.Transformer()
    plugin.setup(row["arg"], imp)
    plugin.run(imp.processor())
    return {"xUnit": cal.get_x_unit(), "yUnit": cal.get_y_unit(),
            "zUnit": cal.get_z_unit(), "unit": cal.unit,
            "pixelWidth": cal.pixel_width, "pixelHeight": cal.pixel_height,
            "pixelDepth": cal.pixel_depth}


def _unit_case(state: str):
    """The oracle's `UNIT_CASES` row, back out of the `state` cell it spelled it into."""
    x, y, z = state.split("/")
    return (x,
            None if y == "-" else ("" if y == "empty" else y),
            None if z == "-" else z)


def _drive_stack(row: dict[str, str]) -> dict:
    from pyfiji.ij1 import image_stack, stack_processor

    name = row["specimen"]
    labels = ["alpha", "beta", "gamma"]
    imp = _stack_image(name, 3, labels)
    source = image_stack.stack_of(imp)
    sp = stack_processor.StackProcessor(source, plane(name))
    out = (sp.rotate_right() if row["door"] == "rotateRight" else sp.rotate_left())
    return {"outSize": str(out.size()), "out_w": str(out.width),
            "out_h": str(out.height),
            "labels": ",".join("null" if v is None else v for v in out.labels),
            "srcSizeAfter": str(source.size()),
            "slice1_md5": digest(out.get_pixels(1)),
            "slice3_md5": digest(out.get_pixels(3))}


_DRIVERS = {"rotate": _drive_rotate, "roi": _drive_roi, "nan": _drive_nan,
            "range": _drive_range, "setup": _drive_setup, "origin": _drive_origin,
            "units": _drive_units, "stack": _drive_stack}


def unescape(value: str) -> str:
    return value.replace("\\t", "\t").replace("\\n", "\n")


def agrees(want: str, got) -> bool:
    """One cell, compared the way its own spelling asks to be.

    A number the oracle wrote with `Double.toString` is compared as a float, so `5.0` and `5`
    agree and `NaN` agrees with `NaN` — which `==` in Python does not. Everything else is a
    string, exactly.
    """
    if got is None:
        got = MISSING
    if isinstance(got, (bool, np.bool_)):
        got = "true" if got else "false"
    if isinstance(got, (int, float, np.integer, np.floating)) and not isinstance(got, bool):
        try:
            wanted = float(want)
        except ValueError:
            return False
        value = float(got)
        if wanted != wanted and value != value:                  # NaN, both sides
            return True
        return wanted == value
    return unescape(want) == str(got)


def compare() -> int:
    """Drive PyFiji over every cell of the reference and report the disagreements.

    A `RAISED` row is a case the oracle recorded ij1 throwing on; PyFiji has to throw too,
    and the class name is the cell. A `THREW` row cannot reach here — `--measure` refuses the
    reference before it is committed.
    """
    on_path()
    rows = read_reference()
    _CASES.clear()
    agreed = 0
    disagreed = []
    raised = 0
    groups: dict[str, int] = {}
    # Counted off the reference and **not** off `_CASES`, which holds only the cases that
    # returned: a case whose drive raised is never memoised, so reporting `len(_CASES)` would
    # quietly shrink the denominator exactly when something is wrong with it.
    seen_cases = {case_key(row) for row in rows}
    for row in rows:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
        want = row["value"]
        if row["outcome"] == "RAISED":
            raised += 1
        try:
            got = case_answers(row).get(row["field"], MISSING)
        except Exception as exc:                        # noqa: BLE001 — the cell is the report
            got = f"{type(exc).__name__}"
        if agrees(want, got):
            agreed += 1
        else:
            disagreed.append((row, got))
    for row, got in disagreed[:40]:
        print(f"{row['group']:7s} {row['specimen']:6s} {row['door']:15s} "
              f"{row['state']:18s} {row['arg']:9s} {row['field']:13s} "
              f"want={row['value']!r} got={got!r}")
    if len(disagreed) > 40:
        print(f"... and {len(disagreed) - 40} more")
    print(f"\n{len(rows)} cells over {len(seen_cases)} cases in {len(groups)} group(s): "
          f"{agreed} agreeing, {len(disagreed)} disagreeing, {raised} recorded as RAISED")
    for name in sorted(groups):
        print(f"  {name:8s} {groups[name]:4d} cell(s)")
    return 1 if disagreed else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="build every specimen under build/ and print its digest")
    ap.add_argument("--measure", action="store_true",
                    help="run tools/transformer_reference.js under jjs — neither lock")
    ap.add_argument("--compare", action="store_true",
                    help="drive PyFiji over the reference's cases and diff every one")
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
    raise SystemExit(main())
