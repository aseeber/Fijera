"""NOT A TRANSCRIPTION — `com.sun.imageio.plugins.jpeg.JPEGImageWriter` and the IJG libjpeg 6b
under it, as far as `JpegWriter.saveAsJpeg` drives them.

`JpegWriter.java:62-76` is `ImageIO.getImageWritersByFormatName("jpeg")`, an `ImageWriteParam`
in `MODE_EXPLICIT` and a compression quality, and `:124` is `writer.write(...)`. Nothing of
ij1 is left by then, so this module is not a transcription of ij1 at all: it is the **third**
JDK stand-in in this tree after `zip_output_stream` (#546) and `png_image_writer` (#572), and
the first whose subject is a lossy codec. Graded by `tools/jpeg_survey.py --compare` against
`docs/wayfinder/jpeg-reference.tsv`, 1363 rows measured under `jjs` with no Fiji running
([#628](https://github.com/aseeber/PyFiji/issues/628)).

WHAT THE MEASUREMENT SETTLED, AND WHERE IT CONTRADICTED THE READING
==================================================================
The ticket's own plan said to transcribe libjpeg 6b's `jcparam.c`, and on the one choice that
is pure arithmetic it would have been **wrong at thirty-five of the hundred and one qualities
the preference can hold, and one of those is 85, which is the quality this install writes
at**. IJG scales a quantisation table with integers:

    temp = ((long) basic_table[i] * scale_factor + 50L) / 100L;   /* jcparam.c */

where `scale_factor` is itself the integer `5000/quality` or `200-quality*2`. The JDK does not
call that function. It scales in **float**, from the `float` quality `JpegWriter.java:76` hands
over, which is `javax.imageio.plugins.jpeg.JPEGQTable.getScaledInstance`'s arithmetic:

    sv = (int) ((qTable[i] * scaleFactor) + 0.5f)

and the two disagree wherever the float's own representation error falls on the other side of
a half. `qtable` is 101 rows of DQT read off the encoder's own output, and against them the
integer rule misses 1,032 of 12,928 entries over 57 of the 202 tables, while `_scaled_table`
below misses **none**.

**At quality 85 the whole disagreement is four entries, and all four are a rounding tie.**
`2.0f - 2.0f*0.85f` is `0.29999995231628418`, a hair *below* three tenths, so a base of 35
scales to `10.9999983` and truncates to 10 where IJG's `(35*30+50)/100` is exactly 11. Three
decisions have to go the same way to get those four bytes right — the scale must come off the
**float** quality (seeding the same expression from the integer percent misses 8 of the
12,928), the arithmetic must be **float32** (in float64 the same expression is
`0.30000000000000004`, a hair *above*, and answers 11 — IJG's wrong number by a different
route), and the truncation must be a cast rather than a round. Each of the three is a test.

This is `measuring.md`'s rule arriving somewhere nobody expected it: the source was available
to read, the reading was accurate about libjpeg, and libjpeg is not the whole of what runs.

THE OTHER FIVE CHOICES, EACH READ RATHER THAN ASSUMED
=====================================================
* **The Huffman tables are the standard ones** — T.81 Annex K.3, unmodified, emitted as four
  separate DHT markers in the order DC0, AC0, DC1, AC1. The encoder does not optimise: the
  `dht` field is byte-identical across all 36 RGB cases, including `flat`, whose entire
  entropy-coded segment is six bytes, and `rand`, which is the case an optimiser would
  reshape. `_BITS_*` and `_VALS_*` below are those bytes.
* **The marker sequence is `SOI,APP0,DQT,DQT,SOF0,DHT,DHT,DHT,DHT,SOS,ECS,EOI`** for colour
  and `SOI,APP0,DQT,SOF0,DHT,DHT,SOS,ECS,EOI` for grey — libjpeg's `jcmarker.c` order, with
  one table per DQT marker rather than two tables in one, and no `DRI` at any quality.
* **The JFIF header is version 1.02**, density unit 0 at 1x1 and no thumbnail:
  `4a46494600 0102 00 0001 0001 0000`. libjpeg 6b's own default is 1.01; the JDK sets the
  minor version itself, which is a byte no reading of `jcmarker.c` would have produced.
* **The sampling factors** are the one choice `JpegWriter` reaches for. `:80`'s
  `disableSubsampling = quality>=90` picks between the default `0x22,0x11,0x11` and a metadata
  tree edited to `0x11,0x11,0x11`, and the measured `quality` group shows that edit moves
  **one byte of SOF0 and nothing else** — same markers, same two DQTs, same four DHTs.
* **Grey is one component and is untouched by that edit**, because `JpegWriter.java:106`
  requires the SOF node to have three children and a grey SOF has one. Its `quality` rows are
  the 420 arm's bytes at every quality including 100.

WHAT IS NOT BUILT, AND SAYS SO
==============================
* **Progressive, arithmetic-coded and 12-bit output.** The JDK writer can be asked for the
  first two through metadata and ij1 never does; `write` refuses a `subsampling` it was not
  measured on rather than guessing a third SOF shape.
* **Restart intervals.** `restart_interval` is 0 on every measured case, so there is no
  `RSTn` emission here and a caller that wanted one would get a refusal.
* **Every BufferedImage type but the two `JpegWriter.java:48` and `:52` can produce.**
  `TYPE_INT_RGB` and `TYPE_BYTE_GRAY` are that class's whole fork; an ARGB or a 16-bit image
  cannot reach this writer from the row, and `BufferedImage.__post_init__` says so by name.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np

from pyfiji.ij1.shortfall import NotTranscribed

try:
    import fijera_accel as _fijera_accel
except ImportError:
    _fijera_accel = None

# ---------------------------------------------------------------------------
# The two BufferedImage types JpegWriter.java:48 and :52 can produce
# ---------------------------------------------------------------------------
#: `java.awt.image.BufferedImage.TYPE_INT_RGB`. Pixels are a `(h, w)` `uint32` of `0xRRGGBB`.
TYPE_INT_RGB = 1
#: `java.awt.image.BufferedImage.TYPE_BYTE_GRAY`. Pixels are a `(h, w)` `uint8`.
TYPE_BYTE_GRAY = 10

#: `JpegWriter.java:83`'s arm — the writer's own default, `0x22,0x11,0x11` in SOF0.
YUV420 = "420"
#: `JpegWriter.java:85-123`'s arm — the metadata tree edited to `samplingmode = 17`.
YUV444 = "444"


@dataclass(frozen=True)
class BufferedImage:
    """What `JpegWriter.java:53` constructs and `:124` hands to the writer.

    A value object rather than a method on `ImagePlus` for `png_image_writer.BufferedImage`'s
    reason: ij1's `BufferedImage` is the JDK's, every one of its readers here is this module,
    and an `ImagePlus` that grew a `to_buffered_image` would be claiming a method ij1's has
    not got.
    """

    type: int
    pixels: np.ndarray

    def __post_init__(self):
        if self.type == TYPE_INT_RGB:
            want = np.uint32
        elif self.type == TYPE_BYTE_GRAY:
            want = np.uint8
        else:
            raise NotTranscribed(
                f"BufferedImage type {self.type} is not one JpegWriter.java:48 or :52 can "
                "produce — that class's whole fork is TYPE_INT_RGB and TYPE_BYTE_GRAY, and "
                "the JDK's writer was measured on neither anything else nor through "
                "ImageIO's own type conversion")
        if self.pixels.dtype != want:
            raise ValueError(f"type {self.type} wants {want.__name__}, got {self.pixels.dtype}")
        if self.pixels.ndim != 2:
            raise ValueError(f"pixels must be (h, w), got {self.pixels.shape}")

    @property
    def width(self) -> int:
        return int(self.pixels.shape[1])

    @property
    def height(self) -> int:
        return int(self.pixels.shape[0])


# ---------------------------------------------------------------------------
# Quantisation
# ---------------------------------------------------------------------------
#: `javax.imageio.plugins.jpeg.JPEGQTable.K1Luminance` — T.81 table K.1, **in zig-zag order**,
#: which is the order a DQT segment carries and therefore the order the JDK stores. Scaling is
#: elementwise so the order does not reach `_scaled_table`'s arithmetic; it reaches `dqt_body`,
#: which emits these 64 bytes in this order and is graded against the measured segment.
K1_LUMINANCE = (
    16, 11, 12, 14, 12, 10, 16, 14, 13, 14, 18, 17, 16, 19, 24, 40,
    26, 24, 22, 22, 24, 49, 35, 37, 29, 40, 58, 51, 61, 60, 57, 51,
    56, 55, 64, 72, 92, 78, 64, 68, 87, 69, 55, 56, 80, 109, 81, 87,
    95, 98, 103, 104, 103, 62, 77, 113, 121, 112, 100, 120, 92, 101, 103, 99,
)

#: `JPEGQTable.K2Chrominance` — T.81 table K.2, also in zig-zag order.
K2_CHROMINANCE = (
    17, 18, 18, 24, 21, 24, 47, 26, 26, 47, 99, 66, 56, 66, 99, 99,
    99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99,
    99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99,
    99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99, 99,
)

#: `jpeg_natural_order` — the zig-zag sequence as indices into a natural-order 8x8 block.
NATURAL_ORDER = (
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63,
)


def scale_factor(quality: int) -> np.float32:
    """`JPEGImageWriter`'s quality-to-scale, in the float the JDK does it in.

    The argument is ij1's integer percent, because that is what `FileSaver.getJpegQuality()`
    holds; the first statement is `JpegWriter.java:76`'s `quality/100f`, and **the division
    happens here rather than at the call site on purpose**. Seeding the same expression from
    the integer instead — `50.0f/quality` — reproduces 12,920 of the reference's 12,928
    measured table entries and misses eight, so this one line is the difference between a
    formula that is right and one that is nearly right.
    """
    q = np.float32(quality) / np.float32(100)
    if q < np.float32(0.5):
        if q <= np.float32(0):
            # `(int) Float.POSITIVE_INFINITY` is Integer.MAX_VALUE, which clamps to 255 for
            # every entry of both tables; measured at quality 0 and identical to quality 1.
            return np.float32(np.inf)
        return np.float32(0.5) / q
    return np.float32(2.0) - np.float32(2.0) * q


def _scaled_table(table, quality: int) -> tuple[int, ...]:
    """`JPEGQTable.getScaledInstance(scaleFactor, forceBaseline=true)`, elementwise.

    `(int)(v * scale + 0.5f)` in float32 and then clamped into 1..255 — the clamp is
    `forceBaseline`, and it is what makes every quality below 4 a table of 255s rather than
    an unwritable 16-bit one.
    """
    scale = scale_factor(quality)
    out = []
    for v in table:
        scaled = np.float32(v) * scale + np.float32(0.5)
        value = 255 if not np.isfinite(scaled) else int(scaled)
        out.append(min(255, max(1, value)))
    return tuple(out)


def quant_table(quality: int, index: int) -> tuple[int, ...]:
    """The 64 zig-zag-ordered values of DQT table `index` at `quality`."""
    base = K1_LUMINANCE if index == 0 else K2_CHROMINANCE
    return _scaled_table(base, quality)


def dqt_body(quality: int, index: int) -> bytes:
    """One DQT segment's body — `Pq/Tq` then 64 bytes, exactly what the reference records."""
    return bytes([index]) + bytes(quant_table(quality, index))


# ---------------------------------------------------------------------------
# The four standard Huffman tables, T.81 Annex K.3
# ---------------------------------------------------------------------------
# Transcribed out of the measured DHT segments rather than out of the specification, so a
# typo would have had to survive a byte comparison against the encoder's own output. The
# tables are identical on every one of the 72 cases: this writer does not optimise.
_BITS_DC0 = (0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0)
_VALS_DC0 = (0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b)

_BITS_DC1 = (0, 3, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0)
_VALS_DC1 = (0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a, 0x0b)

_BITS_AC0 = (0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 125)
_VALS_AC0 = (
    0x01, 0x02, 0x03, 0x00, 0x04, 0x11, 0x05, 0x12, 0x21, 0x31, 0x41, 0x06, 0x13, 0x51,
    0x61, 0x07, 0x22, 0x71, 0x14, 0x32, 0x81, 0x91, 0xa1, 0x08, 0x23, 0x42, 0xb1, 0xc1,
    0x15, 0x52, 0xd1, 0xf0, 0x24, 0x33, 0x62, 0x72, 0x82, 0x09, 0x0a, 0x16, 0x17, 0x18,
    0x19, 0x1a, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2a, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39,
    0x3a, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4a, 0x53, 0x54, 0x55, 0x56, 0x57,
    0x58, 0x59, 0x5a, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6a, 0x73, 0x74, 0x75,
    0x76, 0x77, 0x78, 0x79, 0x7a, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89, 0x8a, 0x92,
    0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9a, 0xa2, 0xa3, 0xa4, 0xa5, 0xa6, 0xa7,
    0xa8, 0xa9, 0xaa, 0xb2, 0xb3, 0xb4, 0xb5, 0xb6, 0xb7, 0xb8, 0xb9, 0xba, 0xc2, 0xc3,
    0xc4, 0xc5, 0xc6, 0xc7, 0xc8, 0xc9, 0xca, 0xd2, 0xd3, 0xd4, 0xd5, 0xd6, 0xd7, 0xd8,
    0xd9, 0xda, 0xe1, 0xe2, 0xe3, 0xe4, 0xe5, 0xe6, 0xe7, 0xe8, 0xe9, 0xea, 0xf1, 0xf2,
    0xf3, 0xf4, 0xf5, 0xf6, 0xf7, 0xf8, 0xf9, 0xfa,
)

_BITS_AC1 = (0, 2, 1, 2, 4, 4, 3, 4, 7, 5, 4, 4, 0, 1, 2, 119)
_VALS_AC1 = (
    0x00, 0x01, 0x02, 0x03, 0x11, 0x04, 0x05, 0x21, 0x31, 0x06, 0x12, 0x41, 0x51, 0x07,
    0x61, 0x71, 0x13, 0x22, 0x32, 0x81, 0x08, 0x14, 0x42, 0x91, 0xa1, 0xb1, 0xc1, 0x09,
    0x23, 0x33, 0x52, 0xf0, 0x15, 0x62, 0x72, 0xd1, 0x0a, 0x16, 0x24, 0x34, 0xe1, 0x25,
    0xf1, 0x17, 0x18, 0x19, 0x1a, 0x26, 0x27, 0x28, 0x29, 0x2a, 0x35, 0x36, 0x37, 0x38,
    0x39, 0x3a, 0x43, 0x44, 0x45, 0x46, 0x47, 0x48, 0x49, 0x4a, 0x53, 0x54, 0x55, 0x56,
    0x57, 0x58, 0x59, 0x5a, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6a, 0x73, 0x74,
    0x75, 0x76, 0x77, 0x78, 0x79, 0x7a, 0x82, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89,
    0x8a, 0x92, 0x93, 0x94, 0x95, 0x96, 0x97, 0x98, 0x99, 0x9a, 0xa2, 0xa3, 0xa4, 0xa5,
    0xa6, 0xa7, 0xa8, 0xa9, 0xaa, 0xb2, 0xb3, 0xb4, 0xb5, 0xb6, 0xb7, 0xb8, 0xb9, 0xba,
    0xc2, 0xc3, 0xc4, 0xc5, 0xc6, 0xc7, 0xc8, 0xc9, 0xca, 0xd2, 0xd3, 0xd4, 0xd5, 0xd6,
    0xd7, 0xd8, 0xd9, 0xda, 0xe2, 0xe3, 0xe4, 0xe5, 0xe6, 0xe7, 0xe8, 0xe9, 0xea, 0xf2,
    0xf3, 0xf4, 0xf5, 0xf6, 0xf7, 0xf8, 0xf9, 0xfa,
)

#: `(Tc<<4)|Th, BITS, HUFFVAL` in the order the four DHT markers go out.
HUFFMAN_TABLES = (
    (0x00, _BITS_DC0, _VALS_DC0),
    (0x10, _BITS_AC0, _VALS_AC0),
    (0x01, _BITS_DC1, _VALS_DC1),
    (0x11, _BITS_AC1, _VALS_AC1),
)


def _derived(bits, vals) -> dict:
    """`jpeg_make_c_derived_tbl` — `{symbol: (code, length)}`, canonical and nothing else."""
    sizes = []
    for length in range(1, 17):
        sizes.extend([length] * bits[length - 1])
    codes = []
    code = 0
    si = sizes[0]
    for size in sizes:
        while size != si:
            code <<= 1
            si += 1
        codes.append(code)
        code += 1
    return {v: (codes[i], sizes[i]) for i, v in enumerate(vals)}


_DERIVED = {tc_th: _derived(bits, vals) for tc_th, bits, vals in HUFFMAN_TABLES}

_HUFF_FLAT = {}
for _tc_th, _tbl in _DERIVED.items():
    _sz = 12 if (_tc_th & 0xF0) == 0 else 256
    _codes = np.zeros(_sz, dtype=np.uint32)
    _sizes = np.zeros(_sz, dtype=np.uint8)
    for _sym, (_c, _s) in _tbl.items():
        _codes[_sym] = _c
        _sizes[_sym] = _s
    _HUFF_FLAT[_tc_th] = (_codes, _sizes)


# ---------------------------------------------------------------------------
# jccolor.c — RGB to YCbCr, in IJG's 16-bit fixed point
# ---------------------------------------------------------------------------
_SCALEBITS = 16
_ONE_HALF = 1 << (_SCALEBITS - 1)
_CBCR_OFFSET = 128 << _SCALEBITS


def _fix(x: float) -> int:
    """`FIX(x)` — `(INT32) ((x) * (1L<<SCALEBITS) + 0.5)`."""
    return int(x * (1 << _SCALEBITS) + 0.5)


#: The nine coefficients of `rgb_ycc_start`, spelled as IJG spells them. Each triple sums to
#: exactly `1<<16`, `0` and `0` respectively, which is the property that makes the fixed-point
#: conversion exact at the three greys 0, 128 and 255 — asserted rather than assumed, in
#: `tests/test_jpeg_writer.py`.
_R_Y, _G_Y, _B_Y = _fix(0.29900), _fix(0.58700), _fix(0.11400)
_R_CB, _G_CB, _B_CB = -_fix(0.16874), -_fix(0.33126), _fix(0.50000)
_R_CR, _G_CR, _B_CR = _fix(0.50000), -_fix(0.41869), -_fix(0.08131)


def _rgb_to_ycc(pixels: np.ndarray):
    """`rgb_ycc_convert` — `(Y, Cb, Cr)` as `(h, w)` int64 arrays in 0..255.

    The `+ ONE_HALF - 1` on the two chroma rows is IJG's and not a typo: `rgb_ycc_start` folds
    `CBCR_OFFSET + ONE_HALF - 1` into the blue and red tables so that the rounding is
    *downward* on an exact half, where luma's `+ ONE_HALF` rounds upward. One ULP, on every
    chroma sample of every image this writer has ever produced.
    """
    p = pixels.astype(np.int64)
    r = (p >> 16) & 255
    g = (p >> 8) & 255
    b = p & 255
    y = (_R_Y * r + _G_Y * g + _B_Y * b + _ONE_HALF) >> _SCALEBITS
    cb = (_R_CB * r + _G_CB * g + _B_CB * b + _CBCR_OFFSET + _ONE_HALF - 1) >> _SCALEBITS
    cr = (_R_CR * r + _G_CR * g + _B_CR * b + _CBCR_OFFSET + _ONE_HALF - 1) >> _SCALEBITS
    return y, cb, cr


# ---------------------------------------------------------------------------
# jcsample.c — the edges, and then the 2x2 box filter with its alternating bias
# ---------------------------------------------------------------------------
def _expand_right(rows: np.ndarray, width: int) -> np.ndarray:
    """`expand_right_edge` — replicate the last real column out to `width`."""
    if rows.shape[1] >= width:
        return rows[:, :width]
    pad = np.repeat(rows[:, -1:], width - rows.shape[1], axis=1)
    return np.concatenate((rows, pad), axis=1)


def _expand_bottom(rows: np.ndarray, height: int) -> np.ndarray:
    """`expand_bottom_edge` — replicate the last real row down to `height`."""
    if rows.shape[0] >= height:
        return rows[:height]
    pad = np.repeat(rows[-1:], height - rows.shape[0], axis=0)
    return np.concatenate((rows, pad), axis=0)


def _h2v2_downsample(rows: np.ndarray, out_cols: int) -> np.ndarray:
    """`h2v2_downsample` — a 2x2 box filter whose rounding bias alternates 1,2 along the row.

    `bias ^= 3` is the whole of IJG's dithering here, and it is why a flat grey of 1 does not
    come back as a flat grey of 1: half the columns round up and half round down. A plain
    `(a+b+c+d+2)>>2` reproduces every even column and is wrong on every odd one, which on a
    `bands` specimen is a visible vertical stripe and on a digest is simply red.
    """
    wide = _expand_right(rows, out_cols * 2)
    a = wide[0::2, 0::2] + wide[0::2, 1::2] + wide[1::2, 0::2] + wide[1::2, 1::2]
    bias = np.where(np.arange(out_cols) % 2 == 0, 1, 2)
    return (a + bias) >> 2


# ---------------------------------------------------------------------------
# jfdctint.c — the JDCT_ISLOW integer forward DCT, outputs scaled up by 8
# ---------------------------------------------------------------------------
_CONST_BITS = 13
_PASS1_BITS = 2

_FIX_0_298631336 = 2446
_FIX_0_390180644 = 3196
_FIX_0_541196100 = 4433
_FIX_0_765366865 = 6270
_FIX_0_899976223 = 7373
_FIX_1_175875602 = 9633
_FIX_1_501321110 = 12299
_FIX_1_847759065 = 15137
_FIX_1_961570560 = 16069
_FIX_2_053119869 = 16819
_FIX_2_562915447 = 20995
_FIX_3_072711026 = 25172


def _descale(x, n):
    """`DESCALE(x, n)` — `(x + (1 << (n-1))) >> n`, an *arithmetic* shift on a signed value.

    numpy's `>>` on a signed integer array floors toward negative infinity, which is what C's
    `RIGHT_SHIFT` does on every compiler IJG has ever been built with and what
    `jfdctint.c`'s own comment assumes.
    """
    return (x + (1 << (n - 1))) >> n


def _fdct_pass(a: np.ndarray, pass2: bool) -> np.ndarray:
    """One of `jpeg_fdct_islow`'s two passes, over the last axis of an `(..., 8)` array.

    The two passes differ in exactly three places — `PASS1_BITS` is a left shift in pass 1 and
    a `DESCALE` in pass 2, and the odd-part descale is by `CONST_BITS-PASS1_BITS` then by
    `CONST_BITS+PASS1_BITS` — so they are one function with a flag rather than two bodies that
    could drift.
    """
    tmp0 = a[..., 0] + a[..., 7]
    tmp7 = a[..., 0] - a[..., 7]
    tmp1 = a[..., 1] + a[..., 6]
    tmp6 = a[..., 1] - a[..., 6]
    tmp2 = a[..., 2] + a[..., 5]
    tmp5 = a[..., 2] - a[..., 5]
    tmp3 = a[..., 3] + a[..., 4]
    tmp4 = a[..., 3] - a[..., 4]

    tmp10 = tmp0 + tmp3
    tmp13 = tmp0 - tmp3
    tmp11 = tmp1 + tmp2
    tmp12 = tmp1 - tmp2

    out = np.empty_like(a)
    if pass2:
        out[..., 0] = _descale(tmp10 + tmp11, _PASS1_BITS)
        out[..., 4] = _descale(tmp10 - tmp11, _PASS1_BITS)
        odd = _CONST_BITS + _PASS1_BITS
    else:
        out[..., 0] = (tmp10 + tmp11) << _PASS1_BITS
        out[..., 4] = (tmp10 - tmp11) << _PASS1_BITS
        odd = _CONST_BITS - _PASS1_BITS

    z1 = (tmp12 + tmp13) * _FIX_0_541196100
    out[..., 2] = _descale(z1 + tmp13 * _FIX_0_765366865, odd)
    out[..., 6] = _descale(z1 + tmp12 * -_FIX_1_847759065, odd)

    z1 = tmp4 + tmp7
    z2 = tmp5 + tmp6
    z3 = tmp4 + tmp6
    z4 = tmp5 + tmp7
    z5 = (z3 + z4) * _FIX_1_175875602

    tmp4 = tmp4 * _FIX_0_298631336
    tmp5 = tmp5 * _FIX_2_053119869
    tmp6 = tmp6 * _FIX_3_072711026
    tmp7 = tmp7 * _FIX_1_501321110
    z1 = z1 * -_FIX_0_899976223
    z2 = z2 * -_FIX_2_562915447
    z3 = z3 * -_FIX_1_961570560
    z4 = z4 * -_FIX_0_390180644

    z3 = z3 + z5
    z4 = z4 + z5

    out[..., 7] = _descale(tmp4 + z1 + z3, odd)
    out[..., 5] = _descale(tmp5 + z2 + z4, odd)
    out[..., 3] = _descale(tmp6 + z2 + z3, odd)
    out[..., 1] = _descale(tmp7 + z1 + z4, odd)
    return out


def _forward_dct(blocks: np.ndarray, table) -> np.ndarray:
    """`jcdctmgr.c`'s `forward_DCT` — level-shift, DCT, quantise. `(n, 8, 8)` in and out.

    Two IJG details no description of "divide by the quantisation table" carries:

    * `divisors[i]` is `quantval[i] << 3`, because `jpeg_fdct_islow` returns its outputs
      scaled up by eight and the divisor is what un-scales them. A transcription that divided
      by `quantval` would be out by a factor of eight on every coefficient of every block.
    * the rounding is **toward zero on the magnitude**: `temp += qval>>1; temp /= qval` with
      the sign taken off first and put back after, which is not Python's `//` on a negative
      numerator and not `round()` either.
    """
    work = blocks.astype(np.int64) - 128
    work = _fdct_pass(work, pass2=False)
    work = np.swapaxes(_fdct_pass(np.swapaxes(work, -1, -2), pass2=True), -1, -2)

    divisors = np.empty(64, dtype=np.int64)
    for zz in range(64):
        divisors[NATURAL_ORDER[zz]] = table[zz] << 3
    divisors = divisors.reshape(8, 8)

    magnitude = np.abs(work)
    quantised = (magnitude + (divisors >> 1)) // divisors
    return np.where(work < 0, -quantised, quantised)


# ---------------------------------------------------------------------------
# jchuff.c — the bit writer, with byte stuffing and a final pad of 1-bits
# ---------------------------------------------------------------------------
class _BitWriter:
    """`emit_bits` and `flush_bits`.

    The stuffing rule is the one thing a JPEG writer cannot get away with approximating: every
    `0xFF` byte that leaves the entropy coder is followed by a `0x00`, so that no marker can
    be forged inside the scan. `flush` pads the last partial byte with 1-bits — `emit_bits(
    state, 0x7F, 7)` — which is IJG's choice and not the only legal one; a pad of zeroes
    produces a decodable file with different bytes.
    """

    def __init__(self):
        self.out = bytearray()
        self._buffer = 0
        self._bits = 0

    def emit(self, code: int, size: int) -> None:
        if size == 0:
            return
        self._buffer = (self._buffer << size) | (code & ((1 << size) - 1))
        self._bits += size
        while self._bits >= 8:
            self._bits -= 8
            byte = (self._buffer >> self._bits) & 0xFF
            self.out.append(byte)
            if byte == 0xFF:
                self.out.append(0x00)
        self._buffer &= (1 << self._bits) - 1

    def flush(self) -> None:
        if self._bits:
            self.emit(0x7F, 7)
        self._bits = 0
        self._buffer = 0


def _category(value: int) -> int:
    """The number of bits `value`'s magnitude needs — `jchuff.c`'s `while (temp) nbits++`."""
    return (-value if value < 0 else value).bit_length()


_NATURAL_ORDER_ARR = np.array(NATURAL_ORDER, dtype=np.intp)


def _encode_block(bw: _BitWriter, block, last_dc: int, dc_tbl, ac_tbl) -> int:
    """`encode_one_block`, returning the new DC predictor."""
    zz = block if isinstance(block, list) else block.reshape(64)[_NATURAL_ORDER_ARR].tolist()
    dc = zz[0]
    diff = dc - last_dc
    nbits = (-diff if diff < 0 else diff).bit_length()
    code, size = dc_tbl[nbits]
    buf = (bw._buffer << size) | code
    bits = bw._bits + size
    if nbits:
        val_bits = (diff - 1) if diff < 0 else diff
        buf = (buf << nbits) | (val_bits & ((1 << nbits) - 1))
        bits += nbits

    out = bw.out
    out_append = out.append
    while bits >= 8:
        bits -= 8
        byte = (buf >> bits) & 0xFF
        out_append(byte)
        if byte == 0xFF:
            out_append(0x00)
    buf &= (1 << bits) - 1

    zrl_code, zrl_size = ac_tbl[0xF0]
    run = 0
    for k in range(1, 64):
        value = zz[k]
        if value == 0:
            run += 1
            continue
        while run > 15:
            buf = (buf << zrl_size) | zrl_code
            bits += zrl_size
            while bits >= 8:
                bits -= 8
                byte = (buf >> bits) & 0xFF
                out_append(byte)
                if byte == 0xFF:
                    out_append(0x00)
            buf &= (1 << bits) - 1
            run -= 16
        nbits = (-value if value < 0 else value).bit_length()
        code, size = ac_tbl[(run << 4) + nbits]
        val_bits = (value - 1) if value < 0 else value
        buf = (((buf << size) | code) << nbits) | (val_bits & ((1 << nbits) - 1))
        bits += size + nbits
        while bits >= 8:
            bits -= 8
            byte = (buf >> bits) & 0xFF
            out_append(byte)
            if byte == 0xFF:
                out_append(0x00)
        buf &= (1 << bits) - 1
        run = 0

    if run > 0:
        code, size = ac_tbl[0x00]
        buf = (buf << size) | code
        bits += size
        while bits >= 8:
            bits -= 8
            byte = (buf >> bits) & 0xFF
            out_append(byte)
            if byte == 0xFF:
                out_append(0x00)
        buf &= (1 << bits) - 1

    bw._buffer = buf
    bw._bits = bits
    return dc


# ---------------------------------------------------------------------------
# jcmarker.c — the markers, in the order and the spelling the JDK writes them
# ---------------------------------------------------------------------------
def _segment(marker: int, body: bytes) -> bytes:
    return bytes((0xFF, marker)) + (len(body) + 2).to_bytes(2, "big") + body


#: `4a46494600 0102 00 0001 0001 0000` — "JFIF\0", version **1.02**, density unit 0 at 1x1,
#: no thumbnail. Identical on all 72 cases, grey and colour alike.
APP0_JFIF = bytes.fromhex("4a46494600010200000100010000")


def _ceil_div(a: int, b: int) -> int:
    return -(-a // b)


def write(bi: BufferedImage, quality: int, subsampling: str = YUV420) -> bytes:
    """What `writer.write(null, iioImage, param)` puts on the stream — `JpegWriter.java:124`.

    `quality` is ij1's integer percent and `subsampling` is `JpegWriter.java:80`'s own fork,
    which the caller evaluates because this writer is not the thing that reads a preference.
    """
    if subsampling not in (YUV420, YUV444):
        raise NotTranscribed(
            f"sampling {subsampling!r} is neither of the two JpegWriter.java:80 can ask for: "
            "the default 2x2 luma and the YUV444 the metadata arm at :111 sets. No other "
            "sampling was measured, and a SOF this writer has not seen is a guess")
    if bi.type == TYPE_BYTE_GRAY:
        planes = [bi.pixels.astype(np.int64)]
        sampling = [(1, 1)]
        quant_of = [0]
        huff_of = [(0x00, 0x10)]
        component_ids = [1]
    else:
        y, cb, cr = _rgb_to_ycc(bi.pixels)
        planes = [y, cb, cr]
        sampling = ([(2, 2), (1, 1), (1, 1)] if subsampling == YUV420
                    else [(1, 1), (1, 1), (1, 1)])
        quant_of = [0, 1, 1]
        huff_of = [(0x00, 0x10), (0x01, 0x11), (0x01, 0x11)]
        component_ids = [1, 2, 3]

    width, height = bi.width, bi.height
    max_h = max(h for h, _ in sampling)
    max_v = max(v for _, v in sampling)
    mcus_across = _ceil_div(width, max_h * 8)
    mcu_rows = _ceil_div(height, max_v * 8)

    # `pre_process_data`'s first bottom pad: the colour-converted rows are filled out to a
    # whole row group of `max_v` rows before anything is downsampled, so the last chroma row
    # of an odd-height image averages the final image row with itself.
    group_rows = _ceil_div(height, max_v) * max_v

    use_accel = _fijera_accel is not None and os.environ.get("FIJERA_NO_ACCEL") != "1"
    tables = [quant_table(quality, q) for q in quant_of]
    coefficients = []
    blocks_across = []
    blocks_down = []
    for ci, (h_samp, v_samp) in enumerate(sampling):
        bw_ = _ceil_div(width * h_samp, max_h * 8)
        bh_ = _ceil_div(height * v_samp, max_v * 8)
        blocks_across.append(bw_)
        blocks_down.append(bh_)

        rows = _expand_bottom(planes[ci], group_rows)
        if (h_samp, v_samp) == (max_h, max_v):
            samples = _expand_right(rows, bw_ * 8)          # fullsize_downsample
        elif (max_h // h_samp, max_v // v_samp) == (2, 2):
            samples = _h2v2_downsample(rows, bw_ * 8)
        else:
            raise NotTranscribed(
                f"a {max_h // h_samp}x{max_v // v_samp} downsampling ratio is not one "
                "JpegWriter can ask for: its two arms are 1x1 and 2x2, and jcsample.c's "
                "h2v1 and general-ratio methods were measured on neither")

        # `pre_process_data`'s second bottom pad, in the *downsampled* domain: whole row
        # groups past the end of the image copy the last downsampled row rather than being
        # re-derived from replicated source rows. The two are not the same whenever the last
        # real row group was complete, which is every image whose height is an exact multiple
        # of `max_v` and not of `max_v * 8`.
        samples = _expand_bottom(samples, bh_ * 8)

        grid = samples.reshape(bh_, 8, bw_, 8).swapaxes(1, 2).reshape(bh_ * bw_, 8, 8)
        dct_blocks = _forward_dct(grid, tables[ci]).reshape(bh_, bw_, 64)
        if use_accel:
            coefficients.append(np.ascontiguousarray(dct_blocks, dtype=np.int64))
        else:
            coefficients.append(dct_blocks[:, :, _NATURAL_ORDER_ARR].tolist())

    if use_accel:
        huff_args = tuple(
            (_HUFF_FLAT[dc_id][0], _HUFF_FLAT[dc_id][1],
             _HUFF_FLAT[ac_id][0], _HUFF_FLAT[ac_id][1])
            for dc_id, ac_id in huff_of
        )
        scan_bytes = _fijera_accel.jpeg_encode_scan(
            coefficients, sampling, huff_args, mcu_rows, mcus_across
        )
    else:
        bw = _BitWriter()
        last_dc = [0] * len(planes)
        zero_block = [0] * 64
        for my in range(mcu_rows):
            for mx in range(mcus_across):
                for ci, (h_samp, v_samp) in enumerate(sampling):
                    dc_tbl = _DERIVED[huff_of[ci][0]]
                    ac_tbl = _DERIVED[huff_of[ci][1]]
                    comp_rows = coefficients[ci]
                    bd = blocks_down[ci]
                    ba = blocks_across[ci]
                    for by in range(v_samp):
                        row = my * v_samp + by
                        if row >= bd:
                            for _ in range(h_samp):
                                _encode_block(bw, zero_block, 0, dc_tbl, ac_tbl)
                            continue
                        comp_row = comp_rows[row]
                        for bx in range(h_samp):
                            col = mx * h_samp + bx
                            if col < ba:
                                last_dc[ci] = _encode_block(bw, comp_row[col], last_dc[ci],
                                                            dc_tbl, ac_tbl)
                            else:
                                # `compress_data`'s dummy blocks: all-zero AC with the DC copied
                                # from the block before, so the difference emitted is zero and the
                                # predictor does not move.
                                _encode_block(bw, zero_block, 0, dc_tbl, ac_tbl)
        bw.flush()
        scan_bytes = bw.out

    sof = bytes([8]) + height.to_bytes(2, "big") + width.to_bytes(2, "big")
    sof += bytes([len(planes)])
    for ci, (h_samp, v_samp) in enumerate(sampling):
        sof += bytes((component_ids[ci], (h_samp << 4) | v_samp, quant_of[ci]))

    sos = bytes([len(planes)])
    for ci in range(len(planes)):
        dc, ac = huff_of[ci]
        sos += bytes((component_ids[ci], ((dc & 0x0F) << 4) | (ac & 0x0F)))
    sos += bytes((0, 63, 0))

    out = bytearray(b"\xff\xd8")                                   # SOI
    out += _segment(0xE0, APP0_JFIF)                               # APP0
    for index in sorted(set(quant_of)):                            # one DQT per table
        out += _segment(0xDB, dqt_body(quality, index))
    out += _segment(0xC0, sof)                                     # SOF0
    for tc_th, bits, vals in HUFFMAN_TABLES:
        if any(tc_th in pair for pair in huff_of):                 # one DHT per table
            out += _segment(0xC4, bytes([tc_th]) + bytes(bits) + bytes(vals))
    out += _segment(0xDA, sos)                                     # SOS
    out += scan_bytes
    out += b"\xff\xd9"                                             # EOI
    return bytes(out)
