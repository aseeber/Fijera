"""NOT A TRANSCRIPTION — com.sun.imageio.plugins.png.PNGImageWriter, as far as
`javax.imageio.ImageIO.write(bufferedImage, "png", file)` drives it.

`ij/plugin/PNG_Writer.java` is 107 lines and five of them are `ImageIO.write(…, "png", …)`
(`:60`, `:64`, `:77`, `:98`, `:105`). Everything else about `File ▸ Save As ▸ PNG...` was
already here — the flatten [#526](https://github.com/aseeber/PyFiji/issues/526) built, the
chooser [#482](https://github.com/aseeber/PyFiji/issues/482) built, the eleven-arm dispatcher
[#494](https://github.com/aseeber/PyFiji/issues/494) built — so what stood between that row
and its committed digest was a few hundred lines of the **JDK**. This module is that
stand-in, the second of its kind after `ij1/zip_output_stream.py`
([#546](https://github.com/aseeber/PyFiji/issues/546)).

Findings: `docs/wayfinder/save-as-writers.md` §7
([#572](https://github.com/aseeber/PyFiji/issues/572)).

EVERY CHOICE HERE WAS MEASURED, BECAUSE THE SOURCE IS NOT READABLE AT ANY PRICE
==============================================================================
`measuring.md` §2 says to **read** a rule rather than fit one, and names the network fetch
that does it. That door is shut for `com.sun.imageio`: the bundled Java is a JRE with no
`src.zip`, this package is in no ij1 tree, and the loop reaches no network. So the rule had
to be measured, over a designed matrix rather than over the six specimens that already
existed — `tools/png_reference.js`, 115 cases, seven BufferedImage shapes, four content
patterns and five sizes, graded by `tools/png_survey.py --compare`.

Four things were free for the encoder to choose and the format decides none of them:

* **The deflate level is 9**, not the 6 `java.util.zip` uses. The zlib header is `78da` where
  every entry `zip_output_stream` writes is `789c`, and the two modules are otherwise the same
  `zlib`. Measured on all 115 cases.
* **IDAT is capped at 32,768 bytes**, so a 400x400 8-bit image goes out as five chunks. This
  is the offset-36 divergence `save-as-writers.md` §6.4 saw in Pillow, named at last.
* **The per-row filter is 0 on every row of every colour type except palette.** That is the
  opposite of the advice in every PNG encoder's documentation, and it is the opposite of what
  the JDK's own `RowFilter` is documented to do — the comment quoted in every account of that
  class is *"Use type 0 for palette images"*, and the measurement says type 0 for everything
  **but** palette. 3,300 rows of grey, 16-bit grey, truecolour and truecolour-with-alpha,
  and not one filtered; 1,440 palette rows, and filter 0 chosen on none of them.
* **And a transparent palette entry is moved to index 0 with every pixel remapped after it**,
  so `tRNS` is one byte long. This one is the reason the matrix sweeps four transparent
  indices: 0 is the identity, 255 moves all 256 entries, and nothing about a specification
  predicts either.

THE FILTER BADNESS IS COMPUTED ON THE UNWRAPPED DIFFERENCE
=========================================================
The palette arm picks a filter per row, and the textbook heuristic — sum of `abs` of the
*filtered byte* read as a signed byte, which is what libpng, Pillow and every description of
PNG filtering use — reproduces **2 of 18** rows of the first probe. What reproduces all of
them, and then all 1,440 palette rows of the committed matrix, is the sum of `abs` of the
difference **before it is truncated to a byte**:

    badness(SUB) = sum over i of abs(cur[i] - left[i])        # -255..255, not (x & 255)

with `NONE` scored as the plain sum of the row's unsigned bytes — not as zero, and not as the
abs-signed sum. That one difference is the whole of why the JDK's palette PNGs look badly
filtered: on random data `NONE` scores about 128 per byte and `AVERAGE` about 64, so
`AVERAGE` wins almost every row even where `NONE` would compress better. A heuristic fitted
to the *outputs* would have got the choice right on the easy rows and silently wrong on the
rest, which is what the first probe's 2-of-18 is a picture of.

NOT TRANSCRIBED, and each is a `NotTranscribed` below rather than a silence:

* **Interlacing.** `PNGImageWriteParam` can ask for Adam7 and nothing in ij1 does; the five
  `ImageIO.write` call sites all use the no-param overload, whose metadata leaves
  `IHDR_interlaceMethod` at 0. `ij1/awt_image.py:530` refuses interlaced PNGs on the *read*
  side for the same reason, so the two ends agree about what this port has never seen.
* **Packed rasters at 1, 2 or 4 bits.** `ByteProcessor.java:110-132` takes its sample
  model from the default 8-bit ramp (`ImageProcessor.java:2657-2678`). On that raster
  bundled ImageIO writes one byte per index even with a 1-, 2- or 4-bit colour model.
  The map size determines the number of PLTE entries. See the short palette cases in
  `tests/test_png_writer.py`.
* **Grey + alpha (colour type 4).** No `BufferedImage` `PNG_Writer` constructs has it:
  `writeFourChannelsWithAlpha` builds `TYPE_INT_ARGB` (`:74`) and the transparency arm builds
  an `IndexColorModel` (`:97`).
* **Every ancillary chunk.** The measured files carry `IHDR`, `PLTE`, `tRNS`, `IDAT` and
  `IEND` and nothing else — no `gAMA`, no `sRGB`, no `pHYs`, no `tIME`, no `bKGD` — across all
  115 cases. A writer handed metadata would emit more, and no ij1 call site hands it any.
* **A palette with more than one non-opaque entry**, which would make `tRNS` longer than one
  byte and the permutation a sort rather than a rotation. `PNG_Writer`'s only palette-with-
  transparency arm passes a single index (`:92`), so the general partition is unmeasured and
  refusing is cheaper than guessing which way it ties.
"""
from __future__ import annotations

import binascii
import struct
import zlib
from dataclasses import dataclass

import numpy as np

from pyfiji.ij1.shortfall import NotTranscribed

#: The `java.awt.image.BufferedImage` types `PNG_Writer` constructs, and the only five this
#: module encodes. The names are Java's so a citation resolves: `TYPE_BYTE_GRAY` is
#: `ByteProcessor.getBufferedImage:127`, `TYPE_USHORT_GRAY` is
#: `ShortProcessor.get16BitBufferedImage:174`, `TYPE_INT_RGB` is `ImageProcessor:2225`,
#: `TYPE_INT_ARGB` is `PNG_Writer:74`, and `INDEX_COLOR_MODEL` is the
#: `new BufferedImage(cm, raster, false, null)` that `ByteProcessor.createBufferedImage:118`
#: and `PNG_Writer:97` both build.
TYPE_BYTE_GRAY = "TYPE_BYTE_GRAY"
TYPE_USHORT_GRAY = "TYPE_USHORT_GRAY"
TYPE_INT_RGB = "TYPE_INT_RGB"
TYPE_INT_ARGB = "TYPE_INT_ARGB"
INDEX_COLOR_MODEL = "INDEX_COLOR_MODEL"

#: `(colour type, bit depth)` per BufferedImage type, **measured** — this is the mapping
#: `ImageTypeSpecifier` and `PNGMetadata.initialize` make between an image and an `IHDR`, and
#: every row of `docs/wayfinder/png-reference.tsv` asserts one cell of it. The entry worth
#: naming is the last: a `TYPE_INT_ARGB` whose alpha is 255 everywhere still goes out as
#: colour type **6**, so the writer reads the image's *type* and never its contents. The
#: `argb_opaque` kind of the matrix exists to say so.
IHDR_FOR = {
    TYPE_BYTE_GRAY: (0, 8),
    TYPE_USHORT_GRAY: (0, 16),
    TYPE_INT_RGB: (2, 8),
    TYPE_INT_ARGB: (6, 8),
    INDEX_COLOR_MODEL: (3, 8),
}

#: The eight-byte PNG signature, RFC 2083 §3.1.
SIGNATURE = b"\x89PNG\r\n\x1a\n"

#: The IDAT cap, **measured at 32,768** on `gray8_rand_400x400` (five chunks: four of this
#: size and a 29,384-byte remainder) and on `rgb_rand_300x300` (nine). Not a round number of
#: rows and not a function of the image, which is what makes it the stream's own buffer.
IDAT_CHUNK = 32768

#: `java.util.zip.Deflater(9)` as `zlib` spells it. The level is the measured half; the
#: window, the memory level and the strategy are zlib's own defaults and are written out so
#: that the one measured argument is not hidden among three implied ones.
DEFLATE_LEVEL = 9
DEFLATE_WINDOW = 15
DEFLATE_MEMLEVEL = 8


@dataclass(frozen=True)
class BufferedImage:
    """What `PNG_Writer` hands `ImageIO.write`, with nothing in it the encoder cannot read.

    `pixels` is `(h, w)`: `uint8` for `TYPE_BYTE_GRAY` and `INDEX_COLOR_MODEL`, `uint16` for
    `TYPE_USHORT_GRAY`, and `uint32` packed `0xAARRGGBB` for the two int types — the port's
    own `COLOR_RGB` layout (`image_plus.DTYPE`), so a `ColorProcessor`'s plane goes in
    without a copy.

    `palette` is `(n, 3)` `uint8` for 1..256 entries and `transparent` is the transparent index
    — `-1` for none, which is also `Prefs.transparentIndex`'s default (`Prefs.java:214`).
    """

    kind: str
    pixels: np.ndarray
    palette: np.ndarray | None = None
    transparent: int = -1

    @property
    def width(self) -> int:
        return int(self.pixels.shape[1])

    @property
    def height(self) -> int:
        return int(self.pixels.shape[0])


def write(image: BufferedImage, path) -> None:
    """`ImageIO.write(RenderedImage, String, File)` for `"png"`.

    ij1 reads the `boolean` this returns at none of its five call sites, and ij1's own
    `PNG_Writer.run:37-46` would turn an `IOException` into an `IJ.error` — so the `OSError`
    out of this `open` is left to propagate, which is `bmp_writer.run` and `pnm_writer.run`'s
    ruling for the same shape.

    **This name costs `tools/port_barrier.py` four verdicts and it was kept anyway.** `write`
    is `ImageIO`'s word and `PNGImageWriter`'s, and seven other `def`s in this package already
    carry it; this is the first of them that can raise, so every `out.write(...)` that walk
    resolves in its `by-name` bucket now unions in a refusal it cannot reach.
    `MaximumFinder._sorted_max_points`, `NextImageOpener.get_next` and two `TiffEncoder`
    methods read `refuses` for that reason and are complete. The ledger entry beside
    `port_barrier.MODULES` argues it; shaping a transcription's names to an instrument's
    resolver is the direction that was rejected.
    """
    with open(path, "wb") as out:
        out.write(encode(image))


def encode(image: BufferedImage) -> bytes:
    """The whole file, as one `bytes`.

    Separate from `write` because every grading in this port happens on bytes and not on a
    path: `tools/png_survey.py --compare` calls this one and never touches the disk, which is
    what lets 115 cases be graded in under a second.
    """
    if image.kind not in IHDR_FOR:
        raise NotTranscribed(
            f"PyFiji has no PNG encoding for the BufferedImage type {image.kind!r} — "
            f"measured are {', '.join(sorted(IHDR_FOR))} (docs/wayfinder/png-reference.tsv), "
            f"which is every type ij.plugin.PNG_Writer constructs")
    colour_type, bit_depth = IHDR_FOR[image.kind]
    if colour_type == 3 and _is_opaque_identity_ramp(image):
        # Measured on bundled JDK 8u322: an opaque `palette[i] == (i, i, i)` map of any length
        # is written as 8-bit greyscale (colour type 0, no PLTE) with the raw indices as samples.
        colour_type = 0
    height, width = int(image.pixels.shape[0]), int(image.pixels.shape[1])

    chunks = [_ihdr(width, height, bit_depth, colour_type)]
    samples = _samples(image, colour_type, bit_depth)
    if colour_type == 3:
        samples, palette, transparent = _palette_chunks(image, samples)
        chunks.append(_chunk(b"PLTE", palette))
        if transparent is not None:
            chunks.append(_chunk(b"tRNS", transparent))
    raw = _filtered(samples, colour_type, bit_depth)
    deflated = zlib.compressobj(DEFLATE_LEVEL, zlib.DEFLATED, DEFLATE_WINDOW,
                                DEFLATE_MEMLEVEL, zlib.Z_DEFAULT_STRATEGY)
    stream = deflated.compress(raw) + deflated.flush()
    for start in range(0, len(stream), IDAT_CHUNK):
        chunks.append(_chunk(b"IDAT", stream[start:start + IDAT_CHUNK]))
    chunks.append(_chunk(b"IEND", b""))
    return SIGNATURE + b"".join(chunks)


def _is_opaque_identity_ramp(image: BufferedImage) -> bool:
    """True for an untransparent palette whose entry `i` is `(i, i, i)` — the JDK's grey case.

    A transparent entry (`transparent >= 0`) is left on the palette path, and so is every
    non-identity grey ramp; both measured as colour type 3 or 4 and neither is promoted here.
    """
    palette = image.palette
    if palette is None or int(image.transparent) >= 0:
        return False
    palette = np.asarray(palette)
    if palette.ndim != 2 or palette.shape[1] != 3 or not 1 <= len(palette) <= 256:
        return False
    ramp = np.arange(len(palette))
    return bool(np.array_equal(palette[:, 0], ramp) and np.array_equal(palette[:, 1], ramp)
                and np.array_equal(palette[:, 2], ramp))


def _chunk(kind: bytes, data: bytes) -> bytes:
    """Length, type, data, CRC-32 of type+data — RFC 2083 §3.2, big-endian throughout."""
    return (struct.pack(">I", len(data)) + kind + data
            + struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF))


def _ihdr(width: int, height: int, bit_depth: int, colour_type: int) -> bytes:
    """IHDR: the five trailing bytes are depth, colour, 0, 0, 0.

    Compression method and filter method have one legal value each, and the interlace method
    is the one the five `ImageIO.write` call sites never change — see the module's refusals.
    """
    return _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, bit_depth,
                                       colour_type, 0, 0, 0))


def _samples(image: BufferedImage, colour_type: int, bit_depth: int) -> np.ndarray:
    """The image as `(h, w, channels)` of whole bytes, in PNG's own channel order.

    A 16-bit grey plane comes out as two bytes per sample, high byte first, because PNG is
    big-endian and `TiffEncoder`'s own `intelByteOrder` question does not arise here: the
    format has no little end to choose.
    """
    pixels = image.pixels
    if colour_type == 0 and bit_depth == 8:
        return np.ascontiguousarray(pixels, dtype=np.uint8)[:, :, None]
    if colour_type == 0 and bit_depth == 16:
        words = np.ascontiguousarray(pixels, dtype=np.uint16)
        return np.stack([(words >> 8).astype(np.uint8),
                         (words & 0xFF).astype(np.uint8)], axis=2)
    if colour_type == 3:
        return np.ascontiguousarray(pixels, dtype=np.uint8)[:, :, None]
    packed = np.ascontiguousarray(pixels, dtype=np.uint32)
    planes = [((packed >> 16) & 0xFF).astype(np.uint8),
              ((packed >> 8) & 0xFF).astype(np.uint8),
              (packed & 0xFF).astype(np.uint8)]
    if colour_type == 6:
        planes.append(((packed >> 24) & 0xFF).astype(np.uint8))
    return np.stack(planes, axis=2)


def _palette_chunks(image: BufferedImage, samples: np.ndarray):
    """PLTE, `tRNS`, and the index remapping the transparent entry forces.

    **The JDK moves the non-opaque entry to index 0 and rewrites every pixel to follow it.**
    Measured on the 16 `palt` cases, whose transparent indices are 0, 3, 200 and 255: the
    written palette is the source palette with entry `t` lifted to the front and `0..t-1`
    shifted up by one, the written pixel at every position is the source index put through
    that same map, and `tRNS` is the single byte `00`. The colours a decoder recovers are
    therefore unchanged, which is the only reason this is a re-ordering and not a defect.

    With one non-opaque entry a stable partition and a rotation of `0..t` are the same
    permutation, so what is measured does not say which one the JDK computes — see the
    module's last refusal.
    """
    if image.palette is None:
        raise NotTranscribed(
            "PyFiji has no PNG encoding for an INDEX_COLOR_MODEL image with no palette — "
            "ByteProcessor.createBufferedImage:117 substitutes getDefaultColorModel() before "
            "it builds the BufferedImage, so a null here is this port's own and not ij1's")
    palette = np.ascontiguousarray(image.palette, dtype=np.uint8)
    if palette.ndim != 2 or palette.shape[1] != 3 or not 1 <= len(palette) <= 256:
        raise NotTranscribed(
            f"PyFiji needs 1..256 RGB entries for an 8-bit indexed PNG, got {palette.shape}")
    size = len(palette)
    transparent = int(image.transparent)
    if transparent > 255:
        raise NotTranscribed(
            f"PyFiji has no PNG encoding for transparent index {transparent} in a {size}-entry "
            f"palette — unreachable through ij1, whose only writer of this field turns an "
            f"out-of-band value into -1 rather than clamping it (Prefs.java:709), so a "
            f"caller that got here built the IndexColorModel itself")
    # IndexColorModel ignores an index outside its map. PNG_Writer.java:86-92
    # has already extended the map to 256 for ImageJ's transparency arm.
    if not 0 <= transparent < size:
        return samples, palette.tobytes(), None
    order = np.concatenate(([transparent], np.arange(transparent),
                            np.arange(transparent + 1, size)))
    # `order[new] = old`, so its inverse is what a pixel needs.
    forward = np.empty(size, dtype=np.uint8)
    forward[order] = np.arange(size, dtype=np.uint8)
    return forward[samples], palette[order].tobytes(), b"\x00"


def _filtered(samples: np.ndarray, colour_type: int, bit_depth: int) -> bytes:
    """Every scanline, each preceded by its filter byte — the input to the deflater.

    `bpp` is PNG's `bytesPerPixel`, `max(1, channels*depth/8)`, and it is the stride at which
    `Sub`, `Average` and `Paeth` look left. The byte before the start of a row is zero, which
    is the zero padding `PNGImageWriter` keeps in front of its own `currRow`.
    """
    if bit_depth not in (8, 16):
        raise NotTranscribed(
            f"PyFiji has no PNG encoding at bit depth {bit_depth} — 8 and 16 are what "
            f"docs/wayfinder/png-reference.tsv measures and what PNG_Writer's five "
            f"BufferedImages carry")
    height, width, channels = samples.shape
    rows = samples.reshape(height, width * channels)
    bpp = max(1, channels * bit_depth // 8)
    if colour_type != 3:
        # **Filter 0 on every row**, measured over 3,300 rows of colour types 0, 2 and 6.
        out = bytearray()
        zero = b"\x00"
        for r in range(height):
            out += zero
            out += rows[r].tobytes()
        return bytes(out)
    return _adaptive(rows, bpp)


def _adaptive(rows: np.ndarray, bpp: int) -> bytes:
    """`RowFilter.filterRow`, the palette arm, over the whole image at once.

    Rows are independent: PNG filters read the **unfiltered** previous row, so no choice
    depends on any other choice and the five candidates can be computed for every row in one
    pass. That is what keeps a 400x400 palette image to milliseconds rather than to the
    800,000 Python comparisons a row-at-a-time loop would take.
    """
    height, stride = rows.shape
    cur = rows.astype(np.int32)
    left = np.zeros_like(cur)
    left[:, bpp:] = cur[:, :-bpp]
    up = np.zeros_like(cur)
    up[1:, :] = cur[:-1, :]
    upleft = np.zeros_like(cur)
    upleft[1:, bpp:] = cur[:-1, :-bpp]

    diffs = np.empty((5, height, stride), dtype=np.int32)
    diffs[0] = cur
    diffs[1] = cur - left
    diffs[2] = cur - up
    diffs[3] = cur - ((left + up) >> 1)
    diffs[4] = cur - _paeth(left, up, upleft)

    # The badness is the sum of `abs` of the UNWRAPPED difference, and `NONE`'s is the plain
    # sum of the row — see this module's second section. `argmin` takes the first minimum,
    # which is the `<` of the JDK's own loop and so breaks a tie toward the lower type.
    badness = np.abs(diffs).sum(axis=2)
    chosen = np.argmin(badness, axis=0)

    out = bytearray()
    wrapped = (diffs & 0xFF).astype(np.uint8)
    for r in range(height):
        t = int(chosen[r])
        out.append(t)
        out += wrapped[t, r].tobytes()
    return bytes(out)


def _paeth(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """RFC 2083 §6.6's PaethPredictor, vectorised.

    `pa = abs(p-a)` is `abs(b-c)` and `pb` is `abs(a-c)`, which is why this needs no `p`.
    """
    pa = np.abs(b - c)
    pb = np.abs(a - c)
    pc = np.abs(a + b - 2 * c)
    out = np.where((pa <= pb) & (pa <= pc), a, np.where(pb <= pc, b, c))
    return out.astype(np.int32)
