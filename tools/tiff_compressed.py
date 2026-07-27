"""Write compressed TIFF specimens, then say which Python reader decodes each.

    python tools/tiff_compressed.py --write     # specimens for Fiji to open
    python tools/tiff_compressed.py             # the reader table

Asset for #31. Two questions this answers and one it does not.

WHAT IJ1 DECODES IS A CLOSED LIST, AND IT IS FOUR ENTRIES LONG
--------------------------------------------------------------
`ImageReader.uncompress` (`ImageReader.java:946-952`) dispatches on
`fi.compression` and handles exactly PackBits, LZW, LZW-with-differencing, ZIP
(Deflate) and ZIP-with-differencing, with JPEG going out to `ImageIO` at `:363`.
There is no other branch, so every codec outside that list is outside the
fidelity target by construction rather than by choice -- Bio-Formats is out of
scope, and it is Bio-Formats that reads the rest.

`TiffEncoder` writes `COMPRESSION = 1` unconditionally (`TiffEncoder.java:292`,
commented `//No Compression`), so **a TIFF Fiji wrote is never compressed**. A
codec is only ever needed for a file some other program produced.

WHAT THE PACKAGES DECODE IS MEASURED HERE, NOT READ OFF A FEATURE MATRIX
-----------------------------------------------------------------------
`tifffile` names `imagecodecs` an optional dependency, which reads as "some
codecs need it". Which ones is the whole question, because `imagecodecs` is
68.1 MB against `tifffile`'s 1.2 MB (#5). Run it and see: Deflate goes through
stdlib `zlib` and PackBits is pure Python inside tifffile, so **only LZW and
JPEG actually fail** -- and Pillow decodes both, at zero marginal cost, because
its wheel bundles libtiff.

WHAT THIS DOES NOT SAY
----------------------
Nothing about codecs ij1 cannot read either (JPEG-2000, ZSTD, WebP, LERC,
JPEG-XL, ...). Those are the bulk of what `imagecodecs` exists for, and they are
out of scope for the same reason Bio-Formats is.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

OUT = Path("build/tiff-reference/compr")
#: The committed copy, which is what `tests/test_readers.py` reads and what a
#: fresh clone has instead of a `build/` tree.
COMMITTED = Path("docs/wayfinder/tiff-specimens/compr")

# (name, Pillow compression, extra tiffinfo). `317` is PREDICTOR; 2 is the
# horizontal differencing ij1 calls LZW_WITH_DIFFERENCING / ZIP_WITH_DIFFERENCING
# and real microscope TIFFs routinely use.
SPECIMENS = [
    ("none", None, {}),
    ("packbits", "packbits", {}),
    ("lzw", "tiff_lzw", {}),
    ("lzw_pred", "tiff_lzw", {317: 2}),
    ("deflate", "tiff_adobe_deflate", {}),
    ("deflate_pred", "tiff_adobe_deflate", {317: 2}),
]


def source():
    """A 64x64 uint16 ramp plus noise: compressible, but not trivially so."""
    rng = np.random.default_rng(31)
    y, x = np.mgrid[0:64, 0:64]
    return ((x * 500 + y * 3) + rng.integers(0, 400, (64, 64))).astype(np.uint16)


def write():
    from PIL import Image

    OUT.mkdir(parents=True, exist_ok=True)
    a = source()
    np.save(OUT / "source.npy", a)
    for name, comp, extra in SPECIMENS:
        path = OUT / f"{name}.tif"
        kw = {"compression": comp} if comp else {}
        if extra:
            kw["tiffinfo"] = extra
        Image.fromarray(a).save(path, **kw)
        print(f"  wrote {path.name:16} {path.stat().st_size:8} bytes")
    # 8-bit, because JPEG-in-TIFF is not defined for 16-bit samples. Lossy by
    # nature, so it is scored on "decoded at all" rather than on exactness.
    Image.fromarray((a >> 8).astype(np.uint8)).save(OUT / "jpeg.tif",
                                                    compression="jpeg")
    print(f"  wrote jpeg.tif        {(OUT / 'jpeg.tif').stat().st_size:8} bytes"
          "  (8-bit, lossy)")


def table(where: Path):
    import tifffile
    from PIL import Image, features

    a = np.load(where / "source.npy")
    print(f"tifffile {tifffile.__version__}   Pillow {Image.__version__} "
          f"(libtiff {features.version('libtiff')})")
    try:
        import imagecodecs
        print(f"imagecodecs {imagecodecs.__version__} IS installed - the "
              "tifffile column below is not the no-imagecodecs answer")
    except ImportError:
        print("imagecodecs not installed - which is the case under test")
    print()
    print(f"{'specimen':14} {'tag':26} {'tifffile':46} pillow")
    print(f"specimens: {where}")
    rows = [n for n, _, _ in SPECIMENS] + ["jpeg"]
    for name in rows:
        path = where / f"{name}.tif"
        ref = (a >> 8).astype(np.uint8) if name == "jpeg" else a
        with tifffile.TiffFile(path) as tf:
            page = tf.pages[0]
            # `predictor` is an enum where the tag is present and a plain 1 where
            # it is not, so it is read through `int` rather than `.value`.
            tag = f"{page.compression.name} pred={int(page.predictor)}"
            try:
                got = page.asarray()
                tff = "exact" if (got == ref).all() else "decoded, values differ"
            except Exception as e:                       # noqa: BLE001
                tff = f"{type(e).__name__}: {str(e)[:34]}"
        try:
            got = np.asarray(Image.open(path))
            pil = ("exact" if (got.astype(ref.dtype) == ref).all()
                   else "decoded, values differ")
        except Exception as e:                           # noqa: BLE001
            pil = f"{type(e).__name__}: {str(e)[:30]}"
        print(f"{name:14} {tag:26} {tff:46} {pil}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true",
                    help="write the specimens for tools/tiff_reference.js")
    args = ap.parse_args(argv)
    if args.write:
        write()
        return 0
    for where in (OUT, COMMITTED):
        if (where / "source.npy").exists():
            table(where)
            return 0
    print(f"no specimens in {OUT} or {COMMITTED}; run with --write first",
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
