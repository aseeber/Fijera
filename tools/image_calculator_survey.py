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

Written with `tifffile` and no ImageJ header, for the reason `convert_survey.py` gives.
`signed16`'s calibration cannot travel in a plain TIFF, so the reference applies it
in Java — and `--compare` skips those rows by name rather than pretending to build one,
since PyFiji's `Calibration` carries the coefficients and never builds a table.

**Every pixel is explicit arithmetic — no RNG**, and each specimen's digest is a column
of the reference, so a generator edited between the two runs turns the suite red rather
than silently re-baselining it.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import sys
from pathlib import Path

import numpy as np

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
        raise SystemExit(
            "nothing to compare against yet: `ij1/image_calculator.py` and the four "
            "blitters are not built (#86). The reference is complete and committed — "
            "see docs/wayfinder/image-calculator.md for what it already settled and "
            "what a transcription owes.")
    ap.print_help()


if __name__ == "__main__":
    sys.exit(main())
