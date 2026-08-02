"""Compare PyFiji's `Process ▸ Image Calculator...` against ij1's own bytes.

Three commands, in this order:

    python tools/image_calculator_survey.py --write-synth
    "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/image_calculator_reference.js
    python tools/image_calculator_survey.py --compare

The middle one is **ij1 measuring itself with no Fiji running**, the instrument #85
established and `docs/agents/measuring.md` now carries as a general rule: the static
`ImageCalculator.run(img1, img2, options)` never calls `show()`, and nothing under it
reaches `WindowManager` except through `img1.getWindow()`, which is null for an image
that was never displayed. Findings in `docs/wayfinder/image-calculator.md` (#86).

WHY TEN SPECIMENS, AND WHAT EACH PAIR SEPARATES
===============================================

The command is a thin shell — an option string parsed by substring, a create-or-in-place
decision, and a type promotion — over `ImageProcessor.copyBits`, which is **four
different implementations** of fifteen operations. The arithmetic is per-type and the
types disagree in ways no single pair can show:

    a8 / b8       8-bit. `b8` holds explicit **zeros** (DIVIDE's src==0 arm returns
                  **255**, not 0, and COPY_ZERO_TRANSPARENT keeps the destination) and
                  `a8` holds 0, 1, 128, 254 and 255, so ADD's clamp at 255 and
                  SUBTRACT's at 0 both fire.
    a16 / b16     16-bit, and the pair that matters most. `ShortBlitter`'s MULTIPLY
                  computes `(src&0xffff)*(dst&0xffff)` in an **int**, and 65535² is
                  4,294,836,225 — which **overflows int32 to a negative number**, so
                  its `if (dst<0) dst = 0` guard turns two bright images **black**
                  rather than saturating them at 65535. Measured, not reasoned about:
                  65535*65535 gives 0 and 300*2 gives 600.
    a32 / b32     32-bit float. No clamping anywhere, `b32` holds zeros so DIVIDE
                  produces the `divideByZeroValue` arm or a real infinity, negatives
                  so DIFFERENCE's sign flip has something to flip, and fractions so
                  AND/OR/XOR's `(int)` truncation toward zero is visible.
    rgb / a8      24-bit RGB against 8-bit — the branch at `:256` that tests
                  `ip2 instanceof ColorProcessor` and the one at `:266` that converts
                  the *result* to float rather than the input.
    small8        5x4 against a8's 8x6, for `createNewImage`'s
                  `min(width)` x `min(height)` (`:279-280`). A result the size of
                  either input would pass every same-size test.
    stack8        a three-slice 8-bit stack, for `doStackOperation` and the `stack`
                  modifier — including the rule at `:198-201` that both stacks must
                  have the same slice count or image2 must be single.
    signed16      16-bit carrying a **signed** calibration, which forces
                  `floatResult` at `:146-147` before anything else is decided, so the
                  option string is not the only thing that chooses the output type.

    a16 / a32     and
    a16 / rgb     appended by the transcription pass (#86), because the fourteen pairs
                  above have no 16-bit **destination** against a source of another type
                  — so `TypeConverter.convertFloatToShort`, `convertToShort`'s RGB arm
                  and `ShortProcessor.copyBits`' `temporaryFloat` branch had no row
                  between them. Appended and not inserted: the first 910 rows have to
                  come back byte-identical or the re-run was a re-baselining.

Written with `tifffile` and no ImageJ header, for the reason `convert_survey.py` gives.
`signed16`'s calibration cannot travel in a plain TIFF, so the reference applies it in
Java and `specimen()` applies `Calibration.set_signed_16bit` here. **Those 65 rows are
compared like every other**, which they could not be until #86 transcribed
`Calibration.make16BitCTable`: `convertShortToFloat` indexes a 65,536-entry table rather
than evaluating the coefficients, so without the table every one of the 65 would come back
at 0 — wrong in the same direction, which is the kind of agreement that reads as correct.

**Every pixel is explicit arithmetic — no RNG**, and each specimen's digest is a column
of the reference, so a generator edited between the two runs turns the suite red rather
than silently re-baselining it.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from pyfiji.ij1 import (color_processor, image_calculator,   # noqa: E402
                        image_plus, prefs)
from pyfiji.ij1.image_plus import ImagePlus                  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
SYNTH = REPO / "build" / "image-calculator-synth"
REFERENCE = REPO / "docs" / "wayfinder" / "image-calculator-reference.tsv"

#: One entry per specimen, in the order the reference walks them.
SPECIMENS = ("a8", "b8", "a16", "b16", "a32", "b32", "rgb", "small8", "stack8",
             "signed16")


def a8():
    """8-bit, 8x6. Both of ByteBlitter's clamps have somewhere to fire."""
    v = [0, 1, 2, 100, 127, 128, 200, 254,
         255, 250, 3, 60, 130, 131, 201, 253]
    a = np.zeros((6, 8), np.uint8)
    a.flat[:16] = v
    a.flat[16:] = [(i * 13) % 256 for i in range(48 - 16)]
    return a


def b8():
    """8-bit, 8x6, carrying explicit zeros and ones.

    DIVIDE's `src==0` arm returns **255** rather than 0 (`ByteBlitter.java:125-126`),
    and COPY_ZERO_TRANSPARENT keeps the *destination* where the source is 0 — two
    behaviours that need a zero in `img2` and nowhere else.
    """
    v = [0, 1, 2, 0, 3, 255, 128, 1,
         0, 7, 255, 2, 0, 64, 5, 1]
    a = np.zeros((6, 8), np.uint8)
    a.flat[:16] = v
    a.flat[16:] = [(i * 7 + 1) % 256 for i in range(48 - 16)]
    return a


def a16():
    """16-bit, 8x6, with values at both ends of the range."""
    v = [0, 1, 300, 32767, 32768, 65534, 65535, 60000,
         65535, 2, 40000, 100, 65535, 12345, 54321, 7]
    a = np.zeros((6, 8), np.uint16)
    a.flat[:16] = v
    a.flat[16:] = [(i * 4099) % 65536 for i in range(48 - 16)]
    return a


def b16():
    """16-bit, 8x6. Zeros for DIVIDE, and 65535s so MULTIPLY overflows int32."""
    v = [0, 1, 2, 65535, 65535, 65535, 65535, 3,
         0, 65535, 2, 0, 1, 65535, 4, 0]
    a = np.zeros((6, 8), np.uint16)
    a.flat[:16] = v
    a.flat[16:] = [(i * 2053) % 65536 for i in range(48 - 16)]
    return a


def a32():
    """32-bit float, 8x6: negatives, fractions, and a large value."""
    v = [-1000.5, -1.0, -0.5, 0.0, 0.25, 0.5, 1.0, 2.5,
         1e6, -1e6, 3.75, 100.125, 0.0, 65535.5, -0.125, 1e-6]
    a = np.zeros((6, 8), np.float32)
    a.flat[:16] = v
    a.flat[16:] = [(i * 3.5 - 20.0) for i in range(48 - 16)]
    return a


def b32():
    """32-bit float, 8x6, with zeros so DIVIDE has to choose an arm."""
    v = [0.0, 2.0, -0.5, 0.0, 4.0, 0.5, 0.0, -2.5,
         0.0, 1.0, 1.5, 0.0, 3.0, 0.0, 8.0, 0.25]
    a = np.zeros((6, 8), np.float32)
    a.flat[:16] = v
    a.flat[16:] = [(i % 5) * 0.5 for i in range(48 - 16)]
    return a


def rgb():
    """24-bit RGB, 8x6. Written as three channels; the reference packs it."""
    r = np.array([[(x * 31 + y * 7) % 256 for x in range(8)] for y in range(6)],
                 np.uint8)
    g = np.array([[(x * 13 + y * 41) % 256 for x in range(8)] for y in range(6)],
                 np.uint8)
    b = np.array([[(x * 5 + y * 97) % 256 for x in range(8)] for y in range(6)],
                 np.uint8)
    return np.dstack([r, g, b])


def small8():
    """8-bit, **5x4** — smaller than every other specimen, on both axes."""
    return np.array([[(x * 17 + y * 3) % 256 for x in range(5)] for y in range(4)],
                    np.uint8)


def stack8():
    """A three-slice 8-bit stack, 8x6, each slice distinct."""
    return np.stack([np.full((6, 8), 10, np.uint8) + (i * 40)
                     + np.arange(48, dtype=np.uint8).reshape(6, 8) for i in range(3)])


def signed16():
    """16-bit whose *calibration* is signed; the reference applies the function."""
    return (a16() // 2).astype(np.uint16)


BUILDERS = {"a8": a8, "b8": b8, "a16": a16, "b16": b16, "a32": a32, "b32": b32,
            "rgb": rgb, "small8": small8, "stack8": stack8, "signed16": signed16}


def digest(a):
    """Little-endian raw bytes in C order — what `tifffile` writes and what ij1's
    `getPixels()` hands back, so the two sides agree on an untouched specimen."""
    return hashlib.md5(np.ascontiguousarray(a).tobytes()).hexdigest()


def write_synth():
    import tifffile
    SYNTH.mkdir(parents=True, exist_ok=True)
    for name in SPECIMENS:
        a = BUILDERS[name]()
        path = SYNTH / f"{name}.tif"
        with tifffile.TiffWriter(path) as tw:
            if name == "rgb":
                tw.write(a, photometric="rgb")
            else:
                tw.write(a, photometric="minisblack")
        print(f"{path.name:12s} {a.shape} {a.dtype}  {digest(a)}")
    print(f"\n{len(SPECIMENS)} specimens under {SYNTH}")


def read_reference():
    if not REFERENCE.exists():
        raise SystemExit(f"no reference at {REFERENCE} — run the jjs step first")
    with REFERENCE.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


# ---------------------------------------------------------------------------
# The comparison. `tests/test_image_calculator.py` imports `compare` and asserts
# it finds nothing; `--compare` prints what it finds.
# ---------------------------------------------------------------------------

#: `image_calculator_reference.js`'s `PROBES` (`:144`), in its order. Four coordinates
#: readable by hand so a failure can be diagnosed without re-running anything, and
#: `(6,0)` is where `a16` and `b16` are **both** 65535 — so `ShortBlitter`'s int32
#: MULTIPLY overflow is visible in a column rather than only inside a digest.
PROBES = ((0, 0), (1, 0), (3, 0), (6, 0), (0, 1))

#: The columns the reference records about a *result*, and therefore the columns a
#: transcription has to agree on. `dbz` and the two input digests are checked separately
#: (see `compare`), and `note` is only ever `-` on an `OK` row.
RESULT_COLUMNS = ("outcome", "returned", "title", "bits", "w", "h", "slices",
                  "out_md5", "after1_md5", "probes")


def specimen(name):
    """One specimen as an `ImagePlus`, in the state `Opener().openImage` leaves it.

    Built from `BUILDERS` rather than read back from the TIFF, on purpose: the generator
    is what both sides agree on, and the reference records each specimen's digest in
    `in1_md5`/`in2_md5` — so `compare` checks the build against ij1's own read of the
    file, and an edited generator turns red instead of silently re-baselining.

    Two things are applied here that the file cannot carry:

    * **RGB is packed.** ij1's `ColorProcessor` is an `int[]` of `0xFFrrggbb`
      (`color_processor.pack_rgb`), where `tifffile` wrote three planar samples.
    * **`signed16`'s calibration**, which a plain TIFF has no tag for — the reference
      applies `setSigned16BitCalibration` in Java and this applies
      `Calibration.set_signed_16bit`. It is what makes `convertShortToFloat` read a table
      and the 65 `signed16 / b16` rows start at -32768.

    The title is the file name, because that is what `Opener` sets and what the reference's
    `title` column reads back as `Result of a8.tif`.
    """
    a = BUILDERS[name]()
    if name == "rgb":
        imp = ImagePlus.from_array(f"{name}.tif", color_processor.pack_rgb(a),
                                   image_type=image_plus.COLOR_RGB)
    else:
        imp = ImagePlus.from_array(f"{name}.tif", a)
    if name == "signed16":
        imp.calibration.set_signed_16bit()
    return imp


def _plane_bytes(imp, c, z, t):
    """One plane as `image_calculator_reference.js`'s `planeDigest` sees it (`:110-128`).

    Little-endian, C order, and **RGB digested as packed int32** — which is what
    `ColorProcessor.getPixels()` is. An `(h, w, 3)` byte digest would differ and the
    mismatch would look like an arithmetic error rather than a packing one; the reference's
    own comment says so at `:106-109`.
    """
    p = np.ascontiguousarray(imp.plane(c, z, t))
    dtype = {image_plus.COLOR_RGB: "<u4", image_plus.GRAY16: "<u2",
             image_plus.GRAY32: "<f4"}.get(imp.image_type, "<u1")
    return p.astype(dtype).tobytes()


def _stack_digest(imp):
    """`stackDigest` (`:131-137`) — every slice, so a stack cannot pass on slice 1 alone.

    The two arms are not one: a single-plane image digests its pixels, and a stack digests
    the **UTF-8 concatenation of its slices' hex digests**. Reproducing the second wrongly
    (say by concatenating the pixel bytes) would agree on nothing and look like an
    arithmetic failure on every stack row.
    """
    n = imp.stack_size()
    if n == 1:
        return hashlib.md5(_plane_bytes(imp, *imp.position)).hexdigest()
    parts = ""
    for i in range(1, n + 1):
        c, z, t = imp.position_from_index(i)
        parts += hashlib.md5(_plane_bytes(imp, c, z, t)).hexdigest()
    return hashlib.md5(parts.encode("utf-8")).hexdigest()


def _probes(imp):
    """`probesOf` (`:146-160`) — five fixed coordinates of the **current slice**.

    Returned as a tuple of numbers (or `None` for out of range) rather than as the
    reference's string, because the string is Nashorn's: `String(ip.getPixelValue(x,y))`
    widens a `float` to a JS double and prints its shortest round-trip decimal, which is
    neither Java's `Float.toString` nor Python's `repr`. Reproducing that formatter would
    be testing a printer; `compare` parses the reference's numbers instead and compares
    exactly, and the *bits* are already pinned by `out_md5`.
    """
    out = []
    for x, y in PROBES:
        if x >= imp.width or y >= imp.height:
            out.append(None)                                  # the reference's `-`
            continue
        v = imp.plane()[y, x]
        if imp.image_type == image_plus.COLOR_RGB:
            out.append(int(v) & 0xFFFFFF)                     # `ip.get(x,y)&0xffffff`
        elif imp.image_type == image_plus.GRAY32:
            out.append(float(v))                              # `ip.getPixelValue(x,y)`
        else:
            out.append(int(v))                                # `ip.get(x,y)`
    return tuple(out)


def _parse_probes(cell):
    """The reference's `probes` cell back into the tuple `_probes` returns.

    `x,y:value` per probe, space separated, `-` for out of range. `Infinity`,
    `-Infinity` and `NaN` are Nashorn's spellings and Python's `float()` accepts all
    three, which is the only reason this is three lines.
    """
    out = []
    for token in cell.split(" "):
        if token == "-":
            out.append(None)
            continue
        value = token.split(":", 1)[1]
        out.append(float(value) if ("." in value or "e" in value or "E" in value
                                    or value in ("Infinity", "-Infinity", "NaN"))
                   else int(value))
    return tuple(out)


def _same_probe(ours, theirs):
    """Exact equality, with `NaN == NaN` — which IEEE says is false and a digest says is
    true. The reference has real NaNs in it (`a32 / b32` DIVIDE at `(3,0)`), so a plain
    `==` would report every one of them as a divergence."""
    if ours is None or theirs is None:
        return ours is theirs
    if isinstance(ours, float) and isinstance(theirs, float):
        if math.isnan(ours) and math.isnan(theirs):
            return True
    return float(ours) == float(theirs)


def _result_cells(res, img1):
    """The reference's result columns, computed from what PyFiji handed back.

    `returned` is the column that separates *operated in place* from *did nothing*:
    `doOperation` returns null on the in-place path and `calculate:157-158` then hands back
    `img1` itself, so the object identity is the evidence and `after1_md5` is the pixels.
    """
    cells = {"outcome": "OK"}
    if res is None:
        cells["returned"] = "null"
    elif res is img1:
        cells["returned"] = "same-as-img1"
    else:
        cells["returned"] = "new"
    if res is None:
        for column in ("title", "bits", "w", "h", "slices", "out_md5", "probes"):
            cells[column] = "-"
    else:
        cells["title"] = res.title
        cells["bits"] = str(res.bit_depth())
        cells["w"] = str(res.width)
        cells["h"] = str(res.height)
        cells["slices"] = str(res.stack_size())
        cells["out_md5"] = _stack_digest(res)
        cells["probes"] = _probes(res)
    cells["after1_md5"] = _stack_digest(img1)
    return cells


def compare(rows=None):
    """Every reference row against PyFiji, cell for cell. Returns a list of findings.

    A finding is `(row_index, img1, img2, options, column, theirs, ours)`. An empty list is
    the assertion `tests/test_image_calculator.py` makes.

    **The input digests are checked too**, and first. `in1_md5`/`in2_md5` are ij1's own
    read of the specimen files, so agreeing on them is what makes the rest a comparison of
    *arithmetic* rather than of two different images — and it is what turns an edited
    generator red instead of quietly re-baselining every row beneath it.

    `prefs.reset()` before the sweep, because the `jjs` run loaded no preferences file at
    all: `FloatBlitter.divideByZeroValue` held its `POSITIVE_INFINITY` default there, and a
    session that had read the team's `IJ_Prefs.txt` would agree only by coincidence — see
    `prefs.DIV_BY_ZERO_VALUE`.
    """
    prefs.reset()
    if rows is None:
        rows = read_reference()
    findings = []
    digests = {}
    for i, row in enumerate(rows):
        for which, name in (("in1_md5", row["img1"]), ("in2_md5", row["img2"])):
            if name not in digests:
                digests[name] = _stack_digest(specimen(name))
            if digests[name] != row[which]:
                findings.append((i, row["img1"], row["img2"], row["options"],
                                 which, row[which], digests[name]))
        img1, img2 = specimen(row["img1"]), specimen(row["img2"])
        try:
            res = image_calculator.run(img1, img2, row["options"])
            cells = _result_cells(res, img1)
        except Exception as exc:                                # noqa: BLE001
            cells = {"outcome": "THREW", "note": f"{type(exc).__name__}: {exc}"}
        for column in RESULT_COLUMNS:
            theirs = row[column]
            ours = cells.get(column, "-")
            if column == "probes" and theirs != "-" and ours != "-":
                pairs = zip(_parse_probes(theirs), ours)
                if all(_same_probe(o, t) for t, o in pairs):
                    continue
                ours = " ".join(
                    "-" if v is None else f"{x},{y}:{v}"
                    for (x, y), v in zip(PROBES, ours))
            elif theirs == ours:
                continue
            findings.append((i, row["img1"], row["img2"], row["options"], column,
                             theirs, ours))
    return findings


def report(findings, total):
    """Print what `compare` found, grouped so a systematic failure reads as one thing."""
    if not findings:
        print(f"{total} rows, every cell agrees with ij1 1.54p")
        return 0
    by_column = collections.Counter(f[4] for f in findings)
    print(f"{len(findings)} divergence(s) over {total} rows\n")
    for column, n in by_column.most_common():
        print(f"  {column:12s} {n}")
    print()
    for i, img1, img2, options, column, theirs, ours in findings[:40]:
        print(f"row {i + 1:4d}  {img1} / {img2}  {options!r}  {column}")
        print(f"           ij1:    {theirs}")
        print(f"           PyFiji: {ours}")
    if len(findings) > 40:
        print(f"\n... {len(findings) - 40} more")
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="write the specimens under build/image-calculator-synth")
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the recorded reference, row by row")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.compare:
        rows = read_reference()
        return report(compare(rows), len(rows))
    ap.print_help()


if __name__ == "__main__":
    sys.exit(main())
