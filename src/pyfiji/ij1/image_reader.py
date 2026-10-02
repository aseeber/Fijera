"""TRANSCRIPTION — ij/io/ImageReader.java, the half of the raw reader that touches bytes.

1,132 lines in ij1, and the split this module makes is **not** a convenience: it is ADR
0012's seam arriving on the reading side. `ImageReader` has two kinds of method and they
want two different `FileInfo`s.

* The **uncompressed** readers want geometry — `width`, `height`, `fileType`, `offset`,
  `gapBetweenImages`, `intelByteOrder`, `whiteIsZero`. Every one of those is a field of
  `ij1/file_info.FileInfo`, which is transcribed at both ends ([#89]).
* The **compressed** readers want `stripOffsets`, `stripLengths` and `rowsPerStrip`, and
  those are the three fields `file_info.py:290-294` leaves out on purpose, because they
  are the *decoder's* and ADR 0012 gave the decoder to tifffile. There is no `FileInfo`
  in this port that could carry them, so the compressed arms raise rather than read.

So this module is complete over the fourteen types `ij.io.ImportDialog` can produce and
over every uncompressed TIFF layout, and it declines the LZW/ZIP/PackBits/JPEG strip walk
by name. `docs/wayfinder/raw-reader.md` is the reading.

THE THREE QUIRKS THAT ARE NOT INCIDENTAL
========================================
**1. End of file is not an error.** `eofError()` (`:41-43`) increments a counter and
returns; the pixels that were never read stay at whatever the freshly allocated array
holds, which is zero. That is the whole of why `File ▸ Import ▸ Raw...`'s committed cell
can read a 224-byte file as a 512x512 plane: 261,920 of its pixels were never written.
`docs/wayfinder/command-effects.tsv:49`'s `img.px=cc6a9b5d` is a digest of that.

**2. The zero-fill is per *buffer*, and the two differ for RGB.** On end of file the
16-, 32-, 64-bit and chunky-RGB readers zero the rest of the **current buffer** and then
decode it (`:120-125` and its three copies), so the pixels inside that buffer are decoded
from zeros while the pixels past it are never touched at all. For a grey reader both come
out 0 and the distinction is invisible. For `readChunkyRGB` they differ: a decoded zero is
`0xff000000 | 0` — opaque black — and an untouched `int` is `0x00000000`. So a truncated
24-bit raw file has an opaque tail and then a transparent one, and the boundary is at a
multiple of the buffer size. The loops below are transcribed buffer by buffer for that
reason and not for speed; decoding the whole plane in one numpy call would move the
boundary to the end of the image.

**3. `bufferSize` is an instance field and the readers shrink it.** `:115-116` assigns
`bufferSize = (int)(byteCount-totalRead)` on the last pass and never puts it back, and
`readRGB48Planar` (`:665-672`) calls `read16bitImage` **three times** on the same reader.
So the second and third channels run with the first channel's final, shortened buffer.
Transcribed as an attribute for that reason.

WHAT `readPixels` RETURNS HERE
==============================
ij1 returns `Object` — a `byte[]`, `short[]`, `int[]`, `float[]`, `short[][]` or
`Object[]`. ADR 0007 stores planes as numpy, so this returns the same shapes as **flat**
1-D arrays of `nPixels` elements and lets `ij1/file_opener.py` reshape them, which is what
`new ByteProcessor(width, height, pixels, cm)` does on the other side. The dtypes are
`ImageProcessor`'s own readings of ij1's arrays and not the Java element types:

    byte[]   -> uint8     `ByteProcessor` masks with 0xff
    short[]  -> uint16    `ShortProcessor` masks with 0xffff; GRAY16_SIGNED has already
                          had its +32768 applied, which is what makes the mask right
    float[]  -> float32
    int[]    -> uint32    `ColorProcessor`'s packed 0xAARRGGBB, `color_processor.pack_rgb`

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* `readCompressed8bitImage` (`:65-100`), `readCompressed16bitImage` (`:151-199`),
  `readCompressed32bitImage` (`:260-316`), `readCompressedChunkyRGB` (`:439-500`),
  `readCompressedPlanarRGBImage` (`:543-562`), `readCompressedRGB48` and the three
  decompressors `zipUncompress`/`lzwUncompress`/`packBitsUncompress` (`:957-1123`). All
  six readers index `fi.stripOffsets`; see the module docstring's second bullet.
  `COMPRESSED_SENTENCE` is the one refusal.
* `readJPEG` (`:502-506`) — `ImageIO.read` on a JPEG embedded in a TIFF strip, reached
  only from `readChunkyRGB`'s `fi.compression==JPEG` arm. Same refusal, because it is the
  same unreachable `FileInfo`.
* `readRGB48` (`:573-663`), the **chunky** 48-bit arm, which reads `fi.stripOffsets`
  directly at `:582-588` even when the file is uncompressed. Its planar twin
  `readRGB48Planar` (`:665-672`) reads no strip field and **is** transcribed.
  `opener.rgb48_channels` is where PyFiji's RGB48 TIFFs actually come out, through
  tifffile — so this absence costs no row.
* **The third of ij1's three `readPixels` overloads — the one taking a `String url` rather
  than a stream** (`:935-943`). The other two are transcribed as `read_pixels` and
  `read_pixels_skipping`, so what is absent here is an overload and not the method:
  `URLOpener` and `Opener.openURL` are its callers and both are `ij1/opener.py`'s, and
  nothing in this port hands a raw `FileInfo` a URL.
* `RandomAccessStream` (`:868-869`, `:70-71`). It exists to make a strip walk seekable, so
  it goes with the arms that walk strips.
"""
from __future__ import annotations

import time

import numpy as np

from pyfiji.ij1 import file_info as fi_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `ImageReader.java:16-17`. Declared because `lzwUncompress` is the only reader of either
#: and that method is refused — so a later reader finding them absent could not tell a
#: reading from an oversight, which is `thread_lister.WINDOW_TITLE`'s rule.
CLEAR_CODE = 256
EOI_CODE = 257

#: `skip`'s floor and quantum, `:817-820`. The buffer is `byteCount/25` rounded **down** to
#: a multiple of 8192, with 8192 as the floor — so every plane smaller than 200 KB is read
#: in one pass and the per-buffer zero-fill of the module docstring's second quirk cannot
#: be seen below that size.
MIN_BUFFER_SIZE = 8192

#: `showProgress`'s gate, `:565` — the bar is silent for the first half second of a read.
PROGRESS_DELAY_MS = 500

#: The one sentence every strip-walking arm raises. One raiser for the same reason
#: `thread_lister._refuse` gives: a second spelling is how two drift.
#:
#: **Not phrased as a menu-row mechanism**, because no row reaches it: `ImportDialog`
#: never sets `fi.compression` (`ImportDialog.getFileInfo:236-289` leaves the
#: constructor's `COMPRESSION_NONE`) and the compressed TIFF path belongs to tifffile.
#: `opener.refuse_compression` is the sentence a *user* meets for a compressed TIFF.
COMPRESSED_SENTENCE = (
    "ij.io.ImageReader's strip walk -- the six readCompressed* methods and readRGB48 "
    "index fi.stripOffsets, fi.stripLengths and fi.rowsPerStrip, which are the decoder's "
    "fields and the three ij1/file_info.py:290-294 leaves out on purpose because ADR 0012 "
    "gave the decoder to tifffile")


def _refuse_strips(method: str) -> None:
    """One raiser, so every strip-walking arm says the same sentence."""
    raise NotTranscribed(f"{method}: PyFiji has no {COMPRESSED_SENTENCE} yet")


def _skip_bytes(stream, count: int) -> int:
    """One `InputStream.skip(long)`, as `skip` below calls it (`:803`).

    Java's contract is *"skips over and discards up to n bytes"* and returns how many it
    managed. A `FileInputStream` seeks; a `GZIPInputStream` reads and throws the bytes
    away. Python's `seek(n, 1)` on a seekable stream is the first and a sized `read` is the
    second, and the two answers differ in exactly the way the two Java classes differ — so
    this is the overload and not a convenience.
    """
    if stream.seekable():
        before = stream.tell()
        stream.seek(count, 1)
        return stream.tell() - before
    return len(stream.read(count))


class ImageReader:
    """ImageReader, ImageReader.java:14-1132.

    `min` and `max` are public fields on ij1's side too (`:28`), written by `readRGB48`
    alone and read by `FileOpener.readPixels:594-595`. They keep ij1's initial `0.0`
    here because the one writer is refused — and `FileOpener.open`'s RGB48 arm, which is
    their only consumer, is `opener.rgb48_channels`' in this port.
    """

    def __init__(self, fi):
        """ImageReader(FileInfo), ImageReader.java:34-39."""
        self.fi = fi
        self.width = fi.width                                     # :36
        self.height = fi.height                                   # :37
        self.skip_count = fi.get_offset()                         # :38
        #: `:22-23`, set by `skip` and read by every reader below.
        self.bytes_per_pixel = 0
        self.buffer_size = 0
        self.n_pixels = 0
        self.byte_count = 0
        self.show_progress_bar = True                             # :24
        self.eof_error_count = 0                                  # :25
        self.image_count = 0                                      # :26
        self.start_time = 0.0                                     # :27
        self.min = 0.0                                            # :28
        self.max = 0.0

    # -- the two counters --------------------------------------------------

    def eof_error(self):
        """eofError, ImageReader.java:41-43 — a counter and nothing else.

        No exception, no log line, no partial-read repair. `readPixels(in, skipCount)`
        is the only reader of the count and `openStack`'s loop is the only reader of
        *that* — which is why a truncated single image opens with a zero tail and a
        truncated stack stops at the slice that ran out.
        """
        self.eof_error_count += 1

    def _show_progress(self, current, last):
        """showProgress(int,int), ImageReader.java:564-567.

            if (showProgressBar && (System.currentTimeMillis()-startTime)>500L)
                IJ.showProgress(current, last);

        **The gate is a wall clock**, so a read that finishes inside half a second
        reports nothing at all. Every read in this suite is one of those; the one caller
        that defeats it is `readPlanarRGB`, which sets `startTime = 0` first (`:517`) and
        therefore always reports. That asymmetry is ij1's.
        """
        if self.show_progress_bar and (time.monotonic() * 1000.0
                                       - self.start_time) > PROGRESS_DELAY_MS:
            IJ.show_progress_index(int(current), int(last))

    def _show_progress_long(self, current, last):
        """showProgress(long,long), ImageReader.java:569-571.

            showProgress((int)(current/10L), (int)(last/10L));

        A second method and not a default argument, because the division is the whole of
        what distinguishes it: Java needs the `long` overload to avoid an implicit
        narrowing at every byte-count call site, and the `/10` keeps the result inside an
        `int` for a plane larger than 2 GB. The fraction it reports is the same one, with
        the last digit of each side thrown away — so a byte count under ten reports
        `0/0`, which `IJ.showProgress(int,int)` answers by erasing the bar
        (`progress_bar.show`, and `ij.show_progress_index`'s docstring has the reading).
        """
        self._show_progress(int(current // 10), int(last // 10))

    # -- the buffer ---------------------------------------------------------

    def _fill(self, stream, size):
        """One pass of the `while (bufferCount<bufferSize)` fill, `:118-127`.

            count = in.read(buffer, bufferCount, bufferSize-bufferCount);
            if (count==-1) {
                for (int i=bufferCount; i<bufferSize; i++) buffer[i] = 0;
                totalRead = byteCount;
                eofError();
                break;
            }

        Returns `(buffer, hit_eof)` with the buffer zero-filled to `size` either way, so
        the caller decodes the same bytes ij1 decodes. The `totalRead = byteCount`
        assignment is the caller's — it is what ends the outer loop, and three of the four
        readers that share this shape spell it one statement apart.

        **`read` answering 0 is Java's -1 here.** Python returns an empty bytes at end of
        stream where Java returns -1; a short read that is not the end returns what it
        got, and both languages then go round again.
        """
        buffer = bytearray(size)
        count = 0
        hit_eof = False
        while count < size:
            chunk = stream.read(size - count)
            if not chunk:
                self.eof_error()                                  # :123
                hit_eof = True
                break
            buffer[count:count + len(chunk)] = chunk
            count += len(chunk)
        return bytes(buffer), hit_eof

    def _dtype(self, code):
        """numpy's spelling of one of ij1's hand-written shift expressions.

        `:131-145`, `:233-254` and `:348-354` are four, eight and two unrolled loops over
        `buffer[j]&0xff`, and every one of them is a big- or little-endian integer load of
        a fixed width. `fi.intelByteOrder` picks the prefix; the width and signedness are
        the reader's own. Written once here because four copies of a byte order is how two
        of them end up disagreeing — the shifts are quoted in each reader's docstring so a
        citation still resolves.
        """
        return np.dtype(("<" if self.fi.intel_byte_order else ">") + code)

    # -- the ten uncompressed readers --------------------------------------

    def read_8bit_image(self, stream):
        """read8bitImage, ImageReader.java:45-63.

            byte[] pixels = new byte[nPixels];
            while (totalRead<byteCount) {
                count = totalRead+bufferSize>byteCount ? (int)(byteCount-totalRead) : bufferSize;
                actuallyRead = in.read(pixels, totalRead, count);
                if (actuallyRead==-1) {eofError(); break;}
                totalRead += actuallyRead;
            }

        The one reader with no intermediate buffer: it reads **straight into the pixel
        array**, so there is no zero-fill to do and the tail is simply never written.
        `totalRead` indexes both the file and the array, which is sound only because
        `byteCount == nPixels` for GRAY8 and COLOR8 — the two types that reach here.
        """
        if self.fi.compression > fi_module.COMPRESSION_NONE:       # :46-47
            _refuse_strips("readCompressed8bitImage")
        pixels = np.zeros(self.n_pixels, np.uint8)                 # :48
        total_read = 0
        while total_read < self.byte_count:                        # :52
            if total_read + self.buffer_size > self.byte_count:    # :53-54
                count = int(self.byte_count - total_read)
            else:                                                  # :55-56
                count = self.buffer_size
            chunk = stream.read(count)                             # :57
            if not chunk:                                          # :58
                self.eof_error()
                break
            pixels[total_read:total_read + len(chunk)] = np.frombuffer(chunk, np.uint8)
            total_read += len(chunk)                               # :59
            self._show_progress_long(total_read, self.byte_count)       # :60
        return pixels

    def read_16bit_image(self, stream):
        """read16bitImage, ImageReader.java:103-149 — *"Signed pixels are converted to
        unsigned by adding 32768."*

        The four unrolled loops at `:131-145` are one big- or little-endian 16-bit load
        plus, for `GRAY16_SIGNED`, a constant:

            pixels[i] = (short)((((buffer[j+1]&0xff)<<8) | (buffer[j]&0xff))+32768);

        `(short)` truncates and `ShortProcessor` reads the result back with `&0xffff`, so
        the composition is arithmetic modulo 65536 — which is `uint16` addition here, and
        why the array is unsigned on this side rather than signed with a mask downstream.

        **`bufferSize` is shrunk at `:115-116` and left shrunk**; see the module
        docstring's third quirk and `read_rgb48_planar`, which is the method that can see
        it.
        """
        if (self.fi.compression > fi_module.COMPRESSION_NONE):     # :104-105
            _refuse_strips("readCompressed16bitImage")
        pixels = np.zeros(self.n_pixels, np.uint16)                # :108
        dtype = self._dtype("u2")
        total_read = 0
        base = 0
        while total_read < self.byte_count:                        # :114
            if total_read + self.buffer_size > self.byte_count:    # :115-116
                self.buffer_size = int(self.byte_count - total_read)
            buffer, hit_eof = self._fill(stream, self.buffer_size)
            total_read += self.buffer_size                         # :128
            if hit_eof:
                total_read = self.byte_count + self.buffer_size    # :122, then :128
            self._show_progress_long(total_read, self.byte_count)       # :129
            pixels_read = self.buffer_size // self.bytes_per_pixel  # :130
            values = np.frombuffer(buffer, dtype, count=pixels_read)
            if self.fi.file_type == fi_module.GRAY16_SIGNED:       # :132, :139
                values = values + np.uint16(32768)
            pixels[base:base + pixels_read] = values
            base += pixels_read                                    # :146
        return pixels

    def read_32bit_image(self, stream):
        """read32bitImage, ImageReader.java:201-258 — and **three types, one loop**.

            tmp = (int)(((buffer[j]&0xff)<<24) | ... | (buffer[j+3]&0xff));
            if (fi.fileType==FileInfo.GRAY32_FLOAT)  pixels[i] = Float.intBitsToFloat(tmp);
            else if (fi.fileType==FileInfo.GRAY32_UNSIGNED) pixels[i] = (float)(tmp&0xffffffffL);
            else pixels[i] = tmp;

        All three end in a `float[]`, which is `FloatProcessor`'s store — so a 32-bit
        *integer* raw file loses precision above 2^24 on the way in, on both sides, and
        that is the file format's cost rather than this transcription's. The three casts
        are `float32(view as float32)`, `float32(uint32)` and `float32(int32)` here.

        `pmax` (`:230-231`) clamps the write to `nPixels`, which the 16-bit reader has no
        equivalent of. It cannot fire for a `byteCount` that is `width*height*4`.
        """
        if self.fi.compression > fi_module.COMPRESSION_NONE:       # :202-203
            _refuse_strips("readCompressed32bitImage")
        pixels = np.zeros(self.n_pixels, np.float32)               # :206
        if self.fi.file_type == fi_module.GRAY32_FLOAT:            # :236-237
            dtype = self._dtype("f4")
        elif self.fi.file_type == fi_module.GRAY32_UNSIGNED:       # :238-239
            dtype = self._dtype("u4")
        else:                                                      # :240-241
            dtype = self._dtype("i4")
        total_read = 0
        base = 0
        while total_read < self.byte_count:                        # :213
            if total_read + self.buffer_size > self.byte_count:    # :214-215
                self.buffer_size = int(self.byte_count - total_read)
            buffer, hit_eof = self._fill(stream, self.buffer_size)
            total_read += self.buffer_size                         # :227
            if hit_eof:
                total_read = self.byte_count + self.buffer_size    # :221, then :227
            self._show_progress_long(total_read, self.byte_count)       # :228
            pixels_read = self.buffer_size // self.bytes_per_pixel  # :229
            pmax = min(base + pixels_read, self.n_pixels)          # :230-231
            values = np.frombuffer(buffer, dtype, count=pmax - base)
            pixels[base:pmax] = values.astype(np.float32)
            base += pixels_read                                    # :255
        return pixels

    def read_64bit_image(self, stream):
        """read64bitImage, ImageReader.java:318-360 — eight named bytes, assembled twice.

            b1 = buffer[j+7]&0xff; ... b8 = buffer[j]&0xff;
            if (fi.intelByteOrder) tmp = (b1<<56)|(b2<<48)|...|b8;
            else                   tmp = (b8<<56)|(b7<<48)|...|b1;
            pixels[i] = (float)Double.longBitsToDouble(tmp);

        **The names run backwards**, which is worth reading twice: `b1` is the *last*
        byte of the pixel. Compose the two and the little-endian arm puts `buffer[j]` in
        the low byte and the big-endian arm puts it in the high one, which is the ordinary
        meaning of both words — so the inversion is in the naming and not in the result.

        The `(float)` narrowing of a `double` is `float32(float64)`, and it is where a
        64-bit real file loses what it loses: `FloatProcessor` has nowhere else to put it.

        No `pmax` clamp here and no compressed arm — there is no 64-bit TIFF to walk
        strips of, and the type reaches this reader only from `Raw...`'s `64-bit Real`.
        """
        pixels = np.zeros(self.n_pixels, np.float32)               # :321
        dtype = self._dtype("f8")
        total_read = 0
        base = 0
        while total_read < self.byte_count:                        # :329
            if total_read + self.buffer_size > self.byte_count:    # :330-331
                self.buffer_size = int(self.byte_count - total_read)
            buffer, hit_eof = self._fill(stream, self.buffer_size)
            total_read += self.buffer_size                         # :343
            if hit_eof:
                total_read = self.byte_count + self.buffer_size    # :337, then :343
            self._show_progress_long(total_read, self.byte_count)       # :344
            pixels_read = self.buffer_size // self.bytes_per_pixel  # :345
            values = np.frombuffer(buffer, dtype, count=pixels_read)
            pixels[base:base + pixels_read] = values.astype(np.float32)
            base += pixels_read                                    # :357
        return pixels

    def read_chunky_rgb(self, stream):
        """readChunkyRGB, ImageReader.java:362-437 — five interleaved layouts in one loop.

        `bufferSize = 24*width` (`:368`) is set **here and not in `skip`**, so this reader
        runs on 24 scanlines at a time whatever the plane size — which is the one place the
        module docstring's second quirk has a boundary a small image can show.

        The five four-byte arms differ only in which byte is dropped and where (`:398-423`),
        and the three-byte arm is `r,g,b` in file order (`:425-427`). `fi.fileType==BGR`
        then swaps red and blue at the pack (`:429-432`), which is **after** the read — so
        `BGR` is a three-byte layout read as RGB and packed backwards, not a fourth
        ordering of the bytes.

            pixels[i] = 0xff000000 | (r<<16) | (g<<8) | b;

        CMYK's `k` fold (`:413-416`) is integer arithmetic on the way in and is followed by
        `ip.invert()` in `FileOpener.open:112-113`, which is where the `else` comment at
        `:417` says the uninverted case is handled.
        """
        if self.fi.compression == fi_module.JPEG:                  # :363-364
            _refuse_strips("readJPEG")
        if self.fi.compression > fi_module.COMPRESSION_NONE:       # :365-366
            _refuse_strips("readCompressedChunkyRGB")
        pixels = np.zeros(self.n_pixels, np.uint32)                # :370
        self.buffer_size = 24 * self.width                         # :368
        file_type = self.fi.file_type
        bgr = file_type == fi_module.BGR                           # :394
        total_read = 0
        base = 0
        while total_read < self.byte_count:                        # :377
            if total_read + self.buffer_size > self.byte_count:    # :378-379
                self.buffer_size = int(self.byte_count - total_read)
            buffer, hit_eof = self._fill(stream, self.buffer_size)
            total_read += self.buffer_size                         # :391
            if hit_eof:
                total_read = self.byte_count + self.buffer_size    # :385, then :391
            self._show_progress_long(total_read, self.byte_count)       # :392
            pixels_read = self.buffer_size // self.bytes_per_pixel  # :393
            raw = np.frombuffer(buffer, np.uint8,
                                count=pixels_read * self.bytes_per_pixel)
            raw = raw.reshape(pixels_read, self.bytes_per_pixel).astype(np.uint32)
            if self.bytes_per_pixel == 4:                          # :397
                if file_type == fi_module.BARG:                    # :398-402, MCID
                    b, r, g = raw[:, 0], raw[:, 2], raw[:, 3]
                elif file_type == fi_module.ABGR:                  # :403-408
                    b, g, r = raw[:, 0], raw[:, 1], raw[:, 2]
                elif file_type == fi_module.CMYK:                  # :408-417
                    r, g, b, a = raw[:, 0], raw[:, 1], raw[:, 2], raw[:, 3]
                    # `if (a>0)`, per pixel — `k==0` leaves c, m and y alone, and
                    # `FileOpener`'s `ip.invert()` is what turns those into r, g and b.
                    folded = a > 0
                    r = np.where(folded, ((r * (256 - a)) >> 8) + a, r).astype(np.uint32)
                    g = np.where(folded, ((g * (256 - a)) >> 8) + a, g).astype(np.uint32)
                    b = np.where(folded, ((b * (256 - a)) >> 8) + a, b).astype(np.uint32)
                else:                                              # :418-423, ARGB
                    r, g, b = raw[:, 0], raw[:, 1], raw[:, 2]
            else:                                                  # :424-428
                r, g, b = raw[:, 0], raw[:, 1], raw[:, 2]
            if bgr:                                                # :429-430
                packed = np.uint32(0xFF000000) | (b << 16) | (g << 8) | r
            else:                                                  # :431-432
                packed = np.uint32(0xFF000000) | (r << 16) | (g << 8) | b
            pixels[base:base + pixels_read] = packed
            base += pixels_read                                    # :434
        return pixels

    def read_planar_rgb(self, stream):
        """readPlanarRGB, ImageReader.java:508-541 — three whole planes, one after another.

            dis.readFully(buffer);  for (i) pixels[i] = 0xff000000 | (r<<16);
            dis.readFully(buffer);  for (i) pixels[i] |= g<<8;
            dis.readFully(buffer);  for (i) pixels[i] |= b;

        `DataInputStream.readFully` **throws** `EOFException` where every other reader here
        counts and continues, so a truncated planar file is the one raw layout that fails
        loudly. Transcribed: a short read raises.

        `startTime = 0L` at `:517` defeats `showProgress`'s half-second gate for the whole
        of this method — see `_show_progress`.
        """
        if self.fi.compression > fi_module.COMPRESSION_NONE:       # :509-510
            _refuse_strips("readCompressedPlanarRGBImage")
        plane_size = self.n_pixels                                 # :512
        pixels = np.zeros(self.n_pixels, np.uint32)                # :514
        self.start_time = 0.0                                      # :517
        self._show_progress(10, 100)                               # :518
        pixels[:] = np.uint32(0xFF000000) | (_read_plane(stream, plane_size) << 16)
        self._show_progress(40, 100)                               # :525
        pixels |= _read_plane(stream, plane_size) << 8             # :526-530
        self._show_progress(70, 100)                               # :532
        pixels |= _read_plane(stream, plane_size)                  # :533-537
        self._show_progress(90, 100)                               # :539
        return pixels

    def read_rgb48_planar(self, stream):
        """readRGB48Planar, ImageReader.java:665-672 — three 16-bit reads on one reader.

            int channels = fi.samplesPerPixel;
            if (channels==1) channels=3;
            for (int i=0; i<channels; i++) stack[i] = read16bitImage(in);

        The `samplesPerPixel==1` fallback to three (`:666-667`) is the whole of its
        geometry; a four-sample planar file gets a fourth channel, which is what
        `FileOpener.java:126-129`'s `"Gray"` slice is for.

        **This is the method the shrunken `bufferSize` reaches.** `read16bitImage` leaves
        it at the last pass's size (`:115-116`), so channels two and three read in
        correspondingly smaller bites. Nothing observable follows from that — the bites
        tile the same plane — and it is recorded because a reader who assumed the field
        was reset per call would write a different loop.

        Returns a tuple where ij1 returns `Object[]`, because `FileOpener.open:119-129`
        indexes it three or four times and never mutates it.
        """
        channels = self.fi.samples_per_pixel                       # :666
        if channels == 1:                                          # :667
            channels = 3
        return tuple(self.read_16bit_image(stream) for _ in range(channels))   # :669-670

    def read_10bit_image(self, stream):
        """read10bitImage, ImageReader.java:682-730 — *"5 bytes ... produces 4 pixels"*.

            bytesPerLine = (int)(width*1.25);
            if ((width&1)==1) bytesPerLine++;

        A scanline reader rather than a buffer reader, and the two lines above are where its
        one quirk is. A line of `width` pixels needs `ceil(width*1.25)` bytes;
        `bytesPerLine` is a **truncation** bumped by one only for an odd width, so the two
        disagree for every width that is 2 or 6 modulo 8 — a width of 6 asks for 7 bytes
        where it needs 7.5.

        `if (index1 + 4 < buffer.length)` (`:694`) is what turns that shortfall into a
        **dropped group of four** rather than an exception: the guard needs five bytes to
        be available before it reads any of them, so the last group of a short line never
        starts and its pixels stay at zero. Transcribed rather than repaired, because the
        alternative is a reader that disagrees with ij1 on the right-hand edge of every
        10-bit file of such a width.
        """
        bytes_per_line = int(self.width * 1.25)                    # :683
        if self.width & 1:                                         # :684
            bytes_per_line += 1
        buffer = _read_fully_bytes(stream, bytes_per_line * self.height)   # :685-688
        pixels = np.zeros(self.n_pixels, np.uint16)                # :686
        for y in range(self.height):                               # :689
            index1 = y * bytes_per_line                            # :690
            index2 = y * self.width                                # :691
            count = 0                                              # :692
            while count < self.width:                              # :693
                if index1 + 4 >= len(buffer):                      # :694, :725-726
                    break
                b0, b1, b2, b3, b4 = buffer[index1:index1 + 5]     # :695-699
                pixels[index2 + count] = ((b0 << 2) | (b1 >> 6)) & 0xFFFF      # :703-705
                count += 1
                pixels[index2 + count] = (((b1 & 0x3F) << 4) | (b2 >> 4)) & 0xFFFF   # :709-711
                count += 1
                pixels[index2 + count] = (((b2 & 0x0F) << 6) | (b3 >> 2)) & 0xFFFF   # :715-717
                count += 1
                pixels[index2 + count] = (((b3 & 0x03) << 8) | b4) & 0xFFFF    # :721-722
                count += 1
                index1 += 5                                        # :724
        return pixels

    def read_12bit_image(self, stream):
        """read12bitImage, ImageReader.java:732-752 — three bytes, two pixels.

            pixels[c]   = (short)(((buffer[i]&0xff)*16) + ((buffer[i+1]>>4)&0xf));
            pixels[c+1] = (short)(((buffer[i+1]&0xf)*256) + (buffer[i+2]&0xff));

        `buffer[i+1]>>4` is an **arithmetic** shift of a signed Java byte and the `&0xf`
        that follows is what repairs it, so the pair is the top nibble either way — a
        reader translating it as an unsigned shift gets the same answer and should not be
        surprised. The second pixel's `buffer[i+1]&0xf` is the bottom nibble of the same
        byte, which is where the two pixels share.

        `if (count==width) break` (`:746`) is **inside** the pair, so an odd width ends on
        a half-used byte and the next line starts at `index1 = y*bytesPerLine` — the row
        stride, not where the last row stopped. That is what the `+1` for an odd width at
        `:734` pays for.
        """
        bytes_per_line = int(self.width * 1.5)                     # :733
        if self.width & 1:                                         # :734
            bytes_per_line += 1
        buffer = _read_fully_bytes(stream, bytes_per_line * self.height)   # :735-738
        pixels = np.zeros(self.n_pixels, np.uint16)                # :736
        for y in range(self.height):                               # :739
            index1 = y * bytes_per_line                            # :740
            index2 = y * self.width                                # :741
            count = 0                                              # :742
            while count < self.width:                              # :743
                pixels[index2 + count] = (buffer[index1] * 16
                                          + ((buffer[index1 + 1] >> 4) & 0xF))   # :744
                count += 1
                if count == self.width:                            # :746
                    break
                pixels[index2 + count] = ((buffer[index1 + 1] & 0xF) * 256
                                          + buffer[index1 + 2])    # :747
                count += 1
                index1 += 3                                        # :748
        return pixels

    def read_24bit_image(self, stream):
        """read24bitImage, ImageReader.java:754-770 — 24-bit *integers*, not colour.

            pixels[x+y*width] = (b3<<16) | (b2<<8) | b1;

        Little-endian **unconditionally**: `fi.intelByteOrder` is not consulted, so a
        big-endian 24-bit file reads back byte-reversed on both sides. `FileOpener` puts
        the result in a `FloatProcessor` (`:95`, `:99`), which is why a type with no
        24-bit processor to go to is readable at all.

        `readFully` per scanline, so a truncated file raises here as it does in
        `read_planar_rgb`.
        """
        pixels = np.zeros(self.n_pixels, np.float32)               # :756
        for y in range(self.height):                               # :759
            row = _read_fully_bytes(stream, self.width * 3)        # :755, :760
            raw = np.frombuffer(row, np.uint8).reshape(self.width, 3).astype(np.uint32)
            pixels[y * self.width:(y + 1) * self.width] = (
                (raw[:, 2] << 16) | (raw[:, 1] << 8) | raw[:, 0]).astype(np.float32)
        return pixels

    def read_1bit_image(self, stream):
        """read1bitImage, ImageReader.java:772-795 — one bit becomes 0 or 255.

            int scan = (int)Math.ceil(width/8.0);
            value2 = (value1&(1<<i))!=0 ? 255 : 0;

        High bit first within each byte (`for (int i=7; i>=0; i--)`), and the
        `if (index<pixels.length)` guard at `:789` is what discards the padding bits of a
        width that is not a multiple of eight. `scan` here rounds **up**; `skip`'s own
        `byteCount` for BITMAP computes the same number the long way at `:811-813`.

        The LZW guard at `:773-774` is ij1's own refusal — *"ImageJ cannot open 1-bit LZW
        compressed TIFFs"* — and it is a real `IOException` with that text, not a gap, so
        it is transcribed as the message rather than as this module's strip refusal.
        """
        if self.fi.compression == fi_module.LZW:                   # :773-774
            raise OSError("ImageJ cannot open 1-bit LZW compressed TIFFs")
        scan = -(-self.width // 8)                                 # :775, ceil
        buffer = _read_fully_bytes(stream, scan * self.height)     # :776-780
        pixels = np.zeros(self.n_pixels, np.uint8)                 # :778
        bits = np.unpackbits(np.frombuffer(buffer, np.uint8).reshape(self.height, scan),
                             axis=1)                               # :785-788, high bit first
        wide = bits[:, :self.width] * np.uint8(255)
        pixels[:self.height * self.width] = wide.reshape(-1)       # :789-790
        return pixels

    # -- the geometry, and the two public doors ----------------------------

    def skip(self, stream):
        """skip(InputStream), ImageReader.java:797-821 — the offset, then every size.

            while (bytesRead<skipCount) {
                count = in.skip(skipCount-bytesRead);
                skipAttempts++;
                if (count==-1 || skipAttempts>5) break;
                bytesRead += count;
            }

        **Five attempts and then it gives up silently**, which is a real outcome rather
        than a defensive loop: a stream that answers short six times leaves the read
        starting early and every pixel shifted. Transcribed with the counter.

        Everything below the loop is geometry and is read by all ten readers:
        `byteCount` is `width*height*bytesPerPixel` except for BITMAP, whose scanline is
        padded to a whole byte (`:810-814`); `bufferSize` is `byteCount/25` floored to a
        multiple of 8192 with 8192 as the minimum.

        `bytesPerPixel` is **not** set here — `readPixels` sets it per type before
        calling, and for the three sub-byte types it does not set it at all, which leaves
        `byteCount` at 0. Those three readers never consult it.
        """
        if self.skip_count > 0:                                    # :798
            bytes_read = 0
            skip_attempts = 0
            while bytes_read < self.skip_count:                    # :802
                count = _skip_bytes(stream, self.skip_count - bytes_read)   # :803
                skip_attempts += 1                                 # :804
                if count <= 0 or skip_attempts > 5:                # :805
                    break
                bytes_read += count                                # :806
        self.byte_count = self.width * self.height * self.bytes_per_pixel   # :809
        if self.fi.file_type == fi_module.BITMAP:                  # :810
            scan, pad = self.width // 8, self.width % 8            # :811
            if pad > 0:                                            # :812
                scan += 1
            self.byte_count = scan * self.height                   # :813
        self.n_pixels = self.width * self.height                   # :815
        self.buffer_size = int(self.byte_count // 25)              # :816
        if self.buffer_size < MIN_BUFFER_SIZE:                     # :817-818
            self.buffer_size = MIN_BUFFER_SIZE
        else:                                                      # :819-820
            self.buffer_size = (self.buffer_size // MIN_BUFFER_SIZE) * MIN_BUFFER_SIZE

    #: `readPixels`' switch, `:832-905` — the file type against `(bytesPerPixel, reader)`.
    #: A table rather than a chain because ij1's is a `switch` over a dense `int` and the
    #: three types with **no** `bytesPerPixel` assignment (`:889-902`) are the finding it
    #: makes visible: `skip` then computes a `byteCount` of zero for them, which none of
    #: their three readers consults.
    _BYTES_PER_PIXEL = {
        fi_module.GRAY8: 1, fi_module.COLOR8: 1,                   # :833-838
        fi_module.GRAY16_SIGNED: 2, fi_module.GRAY16_UNSIGNED: 2,  # :839-844
        fi_module.GRAY32_INT: 4, fi_module.GRAY32_UNSIGNED: 4,     # :845-851
        fi_module.GRAY32_FLOAT: 4,
        fi_module.GRAY64_FLOAT: 8,                                 # :852-856
        fi_module.RGB_PLANAR: 3,                                   # :867-873
        fi_module.BITMAP: 1,                                       # :874-878
        fi_module.RGB48: 6,                                        # :879-883
        fi_module.RGB48_PLANAR: 2,                                 # :884-888
    }

    def read_pixels(self, stream):
        """readPixels(InputStream), ImageReader.java:828-914.

        The switch sets `bytesPerPixel`, calls `skip` and dispatches. Three things it
        does that a reader skimming it would miss:

        * the five chunky-RGB types take their width from `fi.getBytesPerPixel()`
          (`:863`) rather than from a literal, so a three-byte layout and a four-byte one
          read different numbers of bytes per pixel off **one** branch —
          `file_info._BYTES_PER_PIXEL` is the table and is the only place either number
          is written;
        * `GRAY12_UNSIGNED`, `GRAY10_UNSIGNED` and `GRAY24_UNSIGNED` call `skip` without
          setting `bytesPerPixel` (`:889-902`) — see `skip`;
        * `imageCount++` is at `:907`, **after** the read and before the return, which is
          what makes `read_pixels_skipping`'s end-of-file rule read `imageCount==1` for
          the first slice of a stack.

        An `IOException` is logged and answered with null (`:910-913`), which is how a
        file that vanished mid-read reaches `FileOpener.open`'s `if (pixels==null)`.
        """
        self.start_time = time.monotonic() * 1000.0                # :830
        file_type = self.fi.file_type
        try:
            if file_type in (fi_module.RGB, fi_module.BGR, fi_module.ARGB,
                             fi_module.ABGR, fi_module.BARG, fi_module.CMYK):   # :857-862
                self.bytes_per_pixel = self.fi.bytes_per_pixel()   # :863
                self.skip(stream)                                  # :864
                pixels = self.read_chunky_rgb(stream)              # :865
            elif file_type in self._BYTES_PER_PIXEL:
                self.bytes_per_pixel = self._BYTES_PER_PIXEL[file_type]
                self.skip(stream)
                pixels = self._READERS[file_type](self, stream)
            elif file_type == fi_module.GRAY12_UNSIGNED:           # :889-893
                self.skip(stream)
                pixels = self.read_12bit_image(stream)
            elif file_type == fi_module.GRAY10_UNSIGNED:           # :894-898
                self.skip(stream)
                pixels = self.read_10bit_image(stream)
            elif file_type == fi_module.GRAY24_UNSIGNED:           # :899-902
                self.skip(stream)
                pixels = self.read_24bit_image(stream)
            else:                                                  # :903-904
                pixels = None
            self._show_progress(1, 1)                              # :906
            self.image_count += 1                                  # :907
            return pixels                                          # :908
        except OSError as exc:                                     # :910-913
            IJ.log(str(exc))
            return None

    def read_pixels_skipping(self, stream, skip_count):
        """readPixels(InputStream, long), ImageReader.java:921-929 — the stack overload.

            this.skipCount = skipCount;
            showProgressBar = false;
            Object pixels = readPixels(in);
            if (eofErrorCount>(imageCount==1?1:0)) return null; else return pixels;

        **The whole of how `FileOpener.openStack` knows where the file ended.** One
        end-of-file is forgiven on the first slice and none afterwards, so a stack whose
        last plane is short comes back one slice lighter where a single image comes back
        with a zero tail. `imageCount` was incremented by `readPixels` two lines above, so
        `imageCount==1` means *this* was the first.

        Python has no overloading, so this is a second name rather than a second arity —
        and the two really are different methods: this one also turns the progress bar off
        permanently, which `readPixels` alone never does.
        """
        self.skip_count = skip_count                               # :922
        self.show_progress_bar = False                             # :923
        pixels = self.read_pixels(stream)                          # :924
        if self.eof_error_count > (1 if self.image_count == 1 else 0):   # :925-926
            return None
        return pixels                                              # :928


#: `readPixels`' switch, continued — the reader each type dispatches to. Separate from
#: `_BYTES_PER_PIXEL` because the chunky-RGB arm shares one reader across six types with a
#: computed width, and a single table would have to repeat it.
ImageReader._READERS = {
    fi_module.GRAY8: ImageReader.read_8bit_image,
    fi_module.COLOR8: ImageReader.read_8bit_image,
    fi_module.GRAY16_SIGNED: ImageReader.read_16bit_image,
    fi_module.GRAY16_UNSIGNED: ImageReader.read_16bit_image,
    fi_module.GRAY32_INT: ImageReader.read_32bit_image,
    fi_module.GRAY32_UNSIGNED: ImageReader.read_32bit_image,
    fi_module.GRAY32_FLOAT: ImageReader.read_32bit_image,
    fi_module.GRAY64_FLOAT: ImageReader.read_64bit_image,
    fi_module.RGB_PLANAR: ImageReader.read_planar_rgb,
    fi_module.BITMAP: ImageReader.read_1bit_image,
    fi_module.RGB48: lambda self, stream: _refuse_strips("readRGB48"),
    fi_module.RGB48_PLANAR: ImageReader.read_rgb48_planar,
}


def _read_fully_bytes(stream, count):
    """`DataInputStream.readFully(byte[])` — all of it, or `EOFException`.

    Four readers use it (`:519`, `:688`, `:738`, `:760`) and it is the one place in this
    class where running out of file is an exception rather than a counter. ij1's
    `EOFException` is an `IOException`, so `readPixels`' catch at `:910-913` logs it and
    answers null — which is what makes a short 12-bit file an *empty window* there and a
    zero tail everywhere else. `OSError` is Python's `IOException` and is what
    `read_pixels` catches, so both halves of that behaviour carry over.
    """
    buffer = stream.read(count)
    if len(buffer) < count:
        raise OSError(f"java.io.EOFException: {len(buffer)} bytes of {count}")
    return buffer


def _read_plane(stream, count):
    """One plane of `readPlanarRGB` (`:519`, `:526`, `:533`), widened for the shifts.

    `uint32` rather than `uint8` because `r<<16` on a byte array would wrap to zero in
    numpy where Java promotes to `int` before shifting.
    """
    return np.frombuffer(_read_fully_bytes(stream, count), np.uint8).astype(np.uint32)
