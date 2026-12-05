"""TRANSCRIPTION — ij/plugin/PGM_Reader.java, all six PxM branches.

`Opener` does not open a PGM itself: it reaches this through
`IJ.runPlugIn("ij.plugin.PGM_Reader", path)` (`Opener.java:344-345`), which is why
this is a module of its own rather than part of `opener.py`.

**No package reads these bytes.** ADR 0012 chose transcription over a dependency,
and the arithmetic is small: twenty lines of numpy already reproduced `PGM_Reader`
byte-for-byte on all 68 of the slice's files (#28). Pillow reads the same pixels
in mode `I`, which is int32 — twice ij1's `short[]` — and would cost 15.1 MB for a
format that needs nothing.

SIX BRANCHES TRANSCRIBED
========================

`openHeader` recognises six magic numbers and they pair up two ways at once
(`PGM_Reader.java:212-238`) — ASCII against raw, and three pixel kinds::

            ASCII   raw     what
    PBM     P1      P4      1 bit, `isBlackWhite`
    PGM     P2      P5      8- or 16-bit grey, by `maxval`
    PPM     P3      P6      24- or 48-bit colour, `isColor`

All six are transcribed: 24-bit P3/P6 pack through `ColorProcessor`'s
`(r*255/maxValue)<<16` (`:153-173`) and 48-bit P3/P6 produce a three-slice
`GRAY16` stack labelled `red`, `green`, `blue` (`:175-206`).

THE HEADER EATS EXACTLY ONE WHITESPACE BYTE, AND THAT IS THE FORMAT'S RULE
=========================================================================

ij1 parses the header with a `StreamTokenizer` over the same `InputStream` the
raster is then read from (`:104-112`)::

    tok.resetSyntax();
    tok.wordChars(33, 255);
    tok.whitespaceChars(0, ' ');
    tok.parseNumbers();
    tok.eolIsSignificant(true);
    tok.commentChar('#');

`StreamTokenizer` reads a byte at a time and holds the character that *ended* a
number in its own `peekc` rather than pushing it back — so when `openHeader`
returns, the stream sits exactly one byte past the last digit of `maxval`. That is
why netpbm says only a single whitespace character is allowed there, and it is
why these 68 files have a header of exactly **19** bytes:
`"P5\\n4302 2862\\n65535\\n"`. A file with two newlines after `maxval` gives ij1 a
raster one byte late, and its first sample is `0x0a` times 256.

A hard-coded 19 would pass every test that used only this slice, which is the
reason `_Tokenizer` reports its own position instead.

`#` to end-of-line is legal **between any two header tokens**, not merely on the
second line, and `getWord`/`getInt` skip any token of the wrong type — so a stray
word where a number belongs is stepped over rather than rejected.

THE MAXVAL RESCALING IS ASYMMETRIC
==================================

The 8-bit branch rescales to 0..255 by `maxval` with **integer** division
(`:146`)::

    pixels[i] = (byte)(0xff & (255*(int)(0xff&pixels[i])/maxValue));

and the 16-bit branch (`:114-125`) does not rescale at all. The slice's files are
`maxval=65535` so the question does not arise for them — which is the reason to
write it down now rather than discover it on a 12-bit camera's `maxval=4095`.

ONE DEFECT REPRODUCED, ONE NOT
==============================

**Reproduced: a raw PBM's first eight pixels are all the same.** The unpacking loop
writes into the array it is reading (`:139-145`), and for `i == 0` the `bit=7` pass
writes `pixels[0]` before the `bit=6` pass reads it — so every later bit tests
against 0x00 or 0xff and the whole byte comes out uniform, decided by bit 7 alone.
Deterministic, so ADR 0005 applies and `_expand_bitmap` does it too.

**Not reproduced: `openRawImage`'s running offset** (`:269-273`)::

    int count = 0;
    while (count < size && count >= 0)
        count = is.read(pixels, count, size - count);

`InputStream.read` returns the count for *that call*, which is assigned to the
offset rather than added to it — so the third short read writes over the second.
Whether it fires depends on how a Java `BufferedInputStream` happens to chunk a
local file, which is a property of the runtime and not of ij1; there is no
behaviour to be faithful to. A single `read` here gets the bytes ij1 gets in every
case where ij1 gets them right.

ij1 reads `width*height` bytes for a raw PBM where the file holds
`ceil(width/8)*height`, and ignores PBM's row padding entirely. Both are
transcribed as they stand: the read stops short at EOF and the tail stays zero,
which is what ij1's loop does when `read` returns -1.
"""
from __future__ import annotations

import pathlib
from dataclasses import dataclass

import numpy as np

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, ArrayPlanes, ImagePlus

#: PGM_Reader.java:212-238 — (rawBits, isColor, isBlackWhite) per magic number.
MAGIC = {
    "P1": (False, False, True),
    "P4": (True, False, True),
    "P2": (False, False, False),
    "P5": (True, False, False),
    "P3": (False, True, False),
    "P6": (True, True, False),
}


@dataclass
class PgmHeader:
    """`PGM_Reader`'s six header fields, plus where the raster starts.

    ij1 keeps these as instance fields on the plugin and the raster position
    implicitly, as the stream's own. Here the position is explicit because it is
    the one part a hard-coded constant would get right for this slice and wrong
    for everything else.
    """
    magic: str
    raw_bits: bool
    is_color: bool
    is_black_white: bool
    sixteen_bits: bool
    width: int
    height: int
    max_value: int
    #: Byte offset of the first raster byte — one past `maxval`'s last digit.
    data_offset: int


class _Tokenizer:
    """`java.io.StreamTokenizer` under `PGM_Reader`'s six settings, and no more.

    Only what those settings produce is implemented — a word, a number, a comment
    and end-of-file — so this is not a `StreamTokenizer` and does not pretend to
    be. The two behaviours that matter:

    - **the terminating byte of a number is consumed**, held as `peekc` in Java
      and simply passed here, which is what fixes the raster's offset;
    - `parseNumbers()` is called *after* `wordChars(33, 255)`, so digits, `.` and
      `-` are numeric characters — but a word that has already started keeps
      absorbing them (`nextToken`'s word loop tests `CT_ALPHA | CT_DIGIT`), which
      is why `"P5"` is one token and not two.
    """

    WHITESPACE = set(range(0, 33))          # whitespaceChars(0, ' ')
    NUMERIC = set(b"0123456789.-")          # parseNumbers()
    COMMENT = ord("#")                      # commentChar('#')

    def __init__(self, data: bytes):
        self._data = data
        self.pos = 0

    def _skip(self):
        """Whitespace and comments, in a loop because either can follow either.

        **Consuming the comment here is what guarantees `word` advances.** `word`'s
        scan stops at a comment character, so if one were still at the cursor it
        would return an empty string having moved nothing, and `number`'s
        skip-the-wrong-token loop would spin forever. A mutation that turned this
        branch off hung the suite instead of failing it, which is the cheapest
        possible demonstration that the two methods share an invariant.
        """
        while self.pos < len(self._data):
            b = self._data[self.pos]
            if b in self.WHITESPACE:
                self.pos += 1
            elif b == self.COMMENT:
                # `#` to end of line. `eolIsSignificant(true)` makes the newline a
                # token, and both callers skip tokens they did not ask for, so
                # swallowing it here is the same behaviour with one fewer state.
                while (self.pos < len(self._data)
                       and self._data[self.pos] not in (10, 13)):
                    self.pos += 1
            else:
                return

    def word(self) -> str | None:
        """PGM_Reader.getWord, :304-310 — the next TT_WORD, or None at EOF."""
        while True:
            self._skip()
            if self.pos >= len(self._data):
                return None
            start = self.pos
            b = self._data[self.pos]
            if b in self.NUMERIC:
                self.number()               # a token of the wrong type: skipped
                continue
            while (self.pos < len(self._data)
                   and self._data[self.pos] not in self.WHITESPACE
                   and self._data[self.pos] != self.COMMENT):
                self.pos += 1
            return self._data[start:self.pos].decode("latin-1")

    def number(self) -> int | None:
        """PGM_Reader.getInt, :312-318 — the next TT_NUMBER, or None at EOF.

        ij1 returns **-1** at EOF and `openHeader` tests for it; None is that
        sentinel made unmistakable, and the caller turns it into ij1's message.

        The terminating byte is consumed. `(int) tok.nval` truncates toward zero,
        so `4302.9` is 4302 and `-1.5` is -1.
        """
        while True:
            self._skip()
            if self.pos >= len(self._data):
                return None
            start = self.pos
            if self._data[self.pos] not in self.NUMERIC:
                self.word()                 # a token of the wrong type: skipped
                continue
            while (self.pos < len(self._data)
                   and self._data[self.pos] in self.NUMERIC):
                self.pos += 1
            text = self._data[start:self.pos].decode("latin-1")
            if self.pos < len(self._data):
                self.pos += 1               # Java's peekc: the ender is consumed
            try:
                return int(float(text))
            except ValueError:
                # `parseNumbers` would have produced 0.0 from a lone "-" or ".".
                return 0


def open_header(data: bytes) -> PgmHeader:
    """PGM_Reader.openHeader, PGM_Reader.java:212-252.

    `sixteenBits` is decided by `maxValue > 255` and **only for the non-bitmap
    branches** — a P1 or P4 takes `maxValue = 255` and never reads a third number,
    because a PBM header has none. So the check two lines later, `if (sixteenBits
    && maxValue > 65535)`, cannot fire for a bitmap; it is the graymap guard.
    """
    tok = _Tokenizer(data)
    magic = tok.word()
    if magic not in MAGIC:
        raise ValueError('PxM files must start with "P1" or "P2" or "P3" or '
                         '"P4" or "P5" or "P6"')
    raw_bits, is_color, is_black_white = MAGIC[magic]
    width = tok.number()
    height = tok.number()
    if width is None or height is None:
        raise ValueError("Error opening PxM header..")
    sixteen_bits = False
    if not is_black_white:
        max_value = tok.number()
        if max_value is None:
            raise ValueError("Error opening PxM header..")
        sixteen_bits = max_value > 255
    else:
        max_value = 255
    if sixteen_bits and max_value > 65535:
        raise ValueError("The maximum gray value is larger than 65535.")
    return PgmHeader(magic, raw_bits, is_color, is_black_white, sixteen_bits,
                     width, height, max_value, tok.pos)


def _ascii_samples(data: bytes, offset: int, size: int, mask: int) -> np.ndarray:
    """PGM_Reader.openAsciiImage / open16bitAsciiImage, :254-268 and :288-302.

    Both loops run to **EOF** rather than to `size`, so a file with more numbers
    than pixels walks off the end of the array — `ArrayIndexOutOfBoundsException`
    in ij1, which `run`'s `catch (IOException)` does not catch, so Fiji shows an
    exception window. Fewer numbers leaves the tail at zero.

    `mask` is the branch's own: `& 255` for the byte path, `& 65535` for the
    16-bit one. Both are applied to `(int) tok.nval`, so a sample of 300 in an
    8-bit file becomes 44 rather than being clipped to 255.
    """
    tok = _Tokenizer(data)
    tok.pos = offset
    out = np.zeros(size, dtype=np.int64)
    i = 0
    inc = size // 20 or 1
    while True:
        # ij1 asks the tokenizer for every token and acts only on numbers; here
        # `number()` already skips the others, and its None is that same EOF.
        v = tok.number()
        if v is None:
            break
        if i >= size:
            raise IndexError(
                f"{i + 1} samples for a {size}-pixel image — ij1 throws "
                "ArrayIndexOutOfBoundsException here (PGM_Reader.java:259)")
        out[i] = v & mask
        i += 1
        if i % inc == 0:
            IJ.show_progress(0.5 + (i / size) / 2.0)
    IJ.show_progress(1.0)
    return out


def _expand_bitmap(pixels: np.ndarray) -> np.ndarray:
    """PGM_Reader.java:139-145 — the raw PBM unpack, defect included.

        for (int i = pixels.length-1; i >= 0; i--) {
            if (i < (pixels.length / 8)) {
                for (int bit = 7; bit >= 0; bit--) {
                    pixels[8*i + 7-bit] =
                        (byte)((pixels[i] & (int)Math.pow(2,bit))==0 ? 255 : 0);
                }
            }
        }

    Two things follow that a rewrite would tidy away.

    **Bytes at or above `length/8` are left exactly as read.** They are the tail of
    the over-long read and nothing expands them, so a raw PBM's last seven eighths
    are raw file bytes shown as grey values.

    **`i == 0` reads what it has just written.** `8*0 + 7-7` is 0, so the `bit=7`
    pass overwrites `pixels[0]`, and the seven passes after it test 0x00 or 0xff.
    The first eight pixels therefore come out uniform — all black if bit 7 was
    clear, all white if it was set. Reproduced rather than fixed (ADR 0005), which
    is why this walks the same descending index and mutates in place.
    """
    out = pixels.astype(np.uint8).copy()
    n = out.size
    for i in range(n - 1, -1, -1):
        if i < n // 8:
            for bit in range(7, -1, -1):
                out[8 * i + 7 - bit] = 255 if (int(out[i]) & (1 << bit)) == 0 else 0
    return out


def open_file(path) -> tuple[np.ndarray, int, PgmHeader]:
    """PGM_Reader.openFile, PGM_Reader.java:99-210 — pixels, ij1 type, header.

    Returns a 2-D `(H, W)` array for PBM/PGM/24-bit PPM or a 3-D `(3, H, W)`
    array for a 48-bit PPM (`red`, `green`, `blue` slices).

    The whole file is read into memory. ij1 streams it, and the difference is
    invisible at these sizes — the slice's largest is 24.6 MB and a whole-stack
    pass over 1.6 GB took 26 s (#28).
    """
    data = pathlib.Path(path).read_bytes()
    h = open_header(data)
    n = h.width * h.height

    if h.is_color:                                           # :153-206
        if not h.sixteen_bits:                               # :153-173, 24-bit
            if h.raw_bits:                                   # :157-158
                raw = data[h.data_offset:h.data_offset + 3 * n]
                byte_pixels = np.zeros(3 * n, dtype=np.uint8)
                byte_pixels[:len(raw)] = np.frombuffer(raw, dtype=np.uint8)
            else:                                            # :159-160
                byte_pixels = _ascii_samples(
                    data, h.data_offset, 3 * n, 0xFF
                ).astype(np.uint8)
            rgb = byte_pixels.reshape(n, 3).astype(np.int64)
            r = ((rgb[:, 0] * 255) // h.max_value) << 16     # :165
            g = ((rgb[:, 1] * 255) // h.max_value) << 8      # :166
            b = (rgb[:, 2] * 255) // h.max_value             # :167
            packed = (0xFF000000 | r | g | b).astype(np.uint32)  # :168
            return packed.reshape(h.height, h.width), COLOR_RGB, h

        # 16-bit colour (48-bit PPM), :175-206
        if h.raw_bits:                                       # :179-192
            raw = data[h.data_offset:h.data_offset + 6 * n]
            byte_pixels = np.zeros(6 * n, dtype=np.uint8)
            byte_pixels[:len(raw)] = np.frombuffer(raw, dtype=np.uint8)
            pairs = byte_pixels.reshape(n, 6).astype(np.uint16)
            red = (pairs[:, 0] * 256 + pairs[:, 1]).reshape(h.height, h.width)
            green = (pairs[:, 2] * 256 + pairs[:, 3]).reshape(h.height, h.width)
            blue = (pairs[:, 4] * 256 + pairs[:, 5]).reshape(h.height, h.width)
        else:                                                # :193-201
            samples = _ascii_samples(
                data, h.data_offset, 3 * n, 0xFFFF
            ).astype(np.uint16)
            triplets = samples.reshape(n, 3)
            red = triplets[:, 0].reshape(h.height, h.width)
            green = triplets[:, 1].reshape(h.height, h.width)
            blue = triplets[:, 2].reshape(h.height, h.width)
        return np.stack([red, green, blue]), GRAY16, h

    if h.sixteen_bits:
        if h.raw_bits:
            # :226-232 — big-endian samples, and ij1 says so in a comment. Read
            # little-endian and nothing crashes: 254 becomes 65024, which is a
            # plausible 16-bit value (#28).
            raw = data[h.data_offset:h.data_offset + n * 2]
            samples = np.zeros(n, dtype=np.uint16)
            got = len(raw) // 2
            samples[:got] = np.frombuffer(raw[:got * 2], dtype=">u2")
            return samples.reshape(h.height, h.width), GRAY16, h
        samples = _ascii_samples(data, h.data_offset, n, 0xFFFF)
        return (samples.astype(np.uint16).reshape(h.height, h.width), GRAY16, h)

    # -- 8-bit, PGM_Reader.java:128-152 --------------------------------------
    if h.raw_bits:
        raw = data[h.data_offset:h.data_offset + n]
        pixels = np.zeros(n, dtype=np.uint8)
        pixels[:len(raw)] = np.frombuffer(raw, dtype=np.uint8)
    else:
        pixels = _ascii_samples(data, h.data_offset, n, 0xFF).astype(np.uint8)

    if h.is_black_white:
        if h.raw_bits:
            pixels = _expand_bitmap(pixels)
        else:
            # :143 — an ASCII PBM is one token per pixel, 0 or 1, and the sense
            # inverts: PBM's 1 is black.
            pixels = np.where(pixels == 0, 255, 0).astype(np.uint8)
    else:
        # :146 — integer division by maxValue, then masked to a byte. With
        # maxValue 255 this is the identity, which is why it is easy to drop.
        pixels = ((255 * pixels.astype(np.int64)) // h.max_value & 0xFF
                  ).astype(np.uint8)
    return pixels.reshape(h.height, h.width), GRAY8, h


def run(path):
    """PGM_Reader.run, PGM_Reader.java:70-97 — the ImagePlus, not shown.

    ij1 calls `show()` only when its `arg` is empty (`:96`), which is the case
    exactly when a *user* ran the plugin from the menu; `Opener` passes the path,
    so an opened file is returned rather than displayed. Same split as
    `Opener.openImage` — see ADR 0008 on why nothing in `ij1/` shows a window.

    `getOriginalFileInfo()` on the result is a stub in ij1: `PGM_Reader.java:91-95`
    builds a bare `FileInfo` with only the format, directory and name set, so
    anything reading dimensions back out of it gets **zeros** for a 4302x2862
    image (#28). #49 gave PyFiji an `opener.FileInfo` and **this still attaches
    none**, deliberately: ij1's three fields are the three PyFiji's has, so a
    faithful copy would reproduce the stub exactly — and the zeros that make it a stub
    are `width` and `height`, two fields PyFiji's `FileInfo` does not carry because
    nothing measured reads them. A copy would therefore be a stub of a stub, with the
    part that surprises anyone left out. `None` says the same thing and cannot mislead;
    a ticket that needs `File ▸ Save` on a PGM owns the rest.

    **The slice label is the empty string, and that is load-bearing.** All four
    greyscale branches build their stack with `stack.addSlice("", ip)`
    (`:117-118,122-123,148-149,170-171`) — not `null`, and not the file's name. It
    looks inert, because `ImageWindow`'s subtitle skips a zero-length label, and it
    is not: `FolderOpener` asks `useInfo(getSliceLabel(1))` before deciding whether
    to keep the file name as a slice label, `useInfo("")` is **true**
    (`FolderOpener.java:521-522`), and so every slice of an imported PGM folder ends
    up unlabelled. Measured — `import-labels.tsv` records the chain link by link,
    and #35's 17 source rows have the blank column it produces. A folder of TIFFs
    does *not* behave this way, which is how the difference was found.
    """
    path = pathlib.Path(path)
    pixels, image_type, h = open_file(path)
    imp = ImagePlus(path.name, ArrayPlanes(pixels), image_type=image_type)
    if h.is_color and h.sixteen_bits:                        # :203-205
        imp.slice_labels = ["red", "green", "blue"]
    else:                                                    # :118, :123, :149, :171
        imp.slice_labels = [""] * imp.stack_size()
    return imp
