"""TRANSCRIPTION — ij/io/ImageReader.java, raw and compressed strip/planar readers.

1,132 lines in ij1, and both the **uncompressed** readers and the **compressed**
strip-walking readers (`readCompressed*`, `readRGB48`, `uncompress` over PackBits, LZW,
and ZIP/Deflate with optional horizontal differencing) are transcribed here along with
`RandomAccessStream` and `BitBuffer`. `Opener` stays on tifffile for TIFF files
(ADR 0012), while direct `ImageReader` callers can supply `fi.strip_offsets`,
`fi.strip_lengths`, and `fi.rows_per_strip`. `docs/wayfinder/raw-reader.md` is the
reading for the raw layouts.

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

WHAT REMAINS ABSENT
===================
* **The third of ij1's three `readPixels` overloads — the one taking a `String url` rather
  than a stream** (`:935-943`). The other two are transcribed as `read_pixels` and
  `read_pixels_skipping`, so what is absent here is an overload and not the method:
  `URLOpener` and `Opener.openURL` are its callers and both are `ij1/opener.py`'s.
"""
from __future__ import annotations

import time
import zlib

import numpy as np

from pyfiji.ij1 import file_info as fi_module
from pyfiji.ij1.ij import IJ

#: `ImageReader.java:16-17`.
CLEAR_CODE = 256
EOI_CODE = 257

#: `skip`'s floor and quantum, `:817-820`. The buffer is `byteCount/25` rounded **down** to
#: a multiple of 8192, with 8192 as the floor — so every plane smaller than 200 KB is read
#: in one pass and the per-buffer zero-fill of the module docstring's second quirk cannot
#: be seen below that size.
MIN_BUFFER_SIZE = 8192

#: `showProgress`'s gate, `:565` — the bar is silent for the first half second of a read.
PROGRESS_DELAY_MS = 500


class RandomAccessStream:
    """`ij/io/RandomAccessStream.java:12-192` — seekable memory-cache wrapper over a stream."""

    _BLOCK_SIZE = 1024
    _BLOCK_MASK = 1023
    _BLOCK_SHIFT = 10

    def __init__(self, src):
        self._src = src
        self._pointer = 0
        self._data: list[bytearray] = []
        self._length = 0
        self._found_eos = False

    def _read_until(self, target: int) -> int:
        if target < self._length:
            return target
        if self._found_eos:
            return self._length
        end_block = target >> self._BLOCK_SHIFT
        start_block = self._length >> self._BLOCK_SHIFT
        for _ in range(start_block, end_block + 1):
            block = bytearray(self._BLOCK_SIZE)
            self._data.append(block)
            remaining = self._BLOCK_SIZE
            offset = 0
            while remaining > 0:
                chunk = self._src.read(remaining)
                if not chunk:
                    self._found_eos = True
                    return self._length
                n = len(chunk)
                block[offset:offset + n] = chunk
                offset += n
                remaining -= n
                self._length += n
        return self._length

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            chunks = []
            while True:
                part = self.read(self._BLOCK_SIZE)
                if not part:
                    break
                chunks.append(part)
            return b"".join(chunks)
        if size == 0:
            return b""
        avail = self._read_until(self._pointer + size)
        if avail <= self._pointer:
            return b""
        to_read = min(size, avail - self._pointer)
        out = bytearray(to_read)
        written = 0
        while written < to_read:
            blk = self._data[self._pointer >> self._BLOCK_SHIFT]
            off = self._pointer & self._BLOCK_MASK
            take = min(to_read - written, self._BLOCK_SIZE - off)
            out[written:written + take] = blk[off:off + take]
            self._pointer += take
            written += take
        return bytes(out)

    def seek(self, offset: int, whence: int = 0) -> int:
        if whence == 0:
            pos = offset
        elif whence == 1:
            pos = self._pointer + offset
        elif whence == 2:
            while not self._found_eos:
                self._read_until(self._length + self._BLOCK_SIZE)
            pos = self._length + offset
        else:
            raise ValueError(f"unsupported whence: {whence}")
        self._pointer = 0 if pos < 0 else int(pos)
        return self._pointer

    def tell(self) -> int:
        return self._pointer

    def seekable(self) -> bool:
        return True

    def close(self) -> None:
        self._data.clear()
        if hasattr(self._src, "close"):
            self._src.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class BitBuffer:
    """`ij/io/BitBuffer.java:7-65` — MSB-first arbitrary-width bit reader for TIFF LZW."""

    _BACK_MASK = (0x0000, 0x0001, 0x0003, 0x0007, 0x000F, 0x001F, 0x003F, 0x007F)
    _FRONT_MASK = (0x0000, 0x0080, 0x00C0, 0x00E0, 0x00F0, 0x00F8, 0x00FC, 0x00FE)

    def __init__(self, byte_buffer: bytes | bytearray):
        self._buf = byte_buffer
        self._current_byte = 0
        self._current_bit = 0
        self._eof_byte = len(byte_buffer)
        self._eof_flag = self._eof_byte == 0

    def get_bits(self, bits_to_read: int) -> int:
        if bits_to_read == 0:
            return 0
        if self._eof_flag:
            return -1
        to_store = 0
        while bits_to_read != 0 and not self._eof_flag:
            if bits_to_read >= 8 - self._current_bit:
                if self._current_bit == 0:
                    to_store = (to_store << 8) + (self._buf[self._current_byte] & 0xFF)
                    bits_to_read -= 8
                    self._current_byte += 1
                else:
                    to_store = (to_store << (8 - self._current_bit)) + (
                        self._buf[self._current_byte] & self._BACK_MASK[8 - self._current_bit]
                    )
                    bits_to_read -= 8 - self._current_bit
                    self._current_bit = 0
                    self._current_byte += 1
            else:
                to_store = (to_store << bits_to_read) + (
                    ((self._buf[self._current_byte] & 0xFF)
                     & (0x00FF - self._FRONT_MASK[self._current_bit]))
                    >> (8 - (self._current_bit + bits_to_read))
                )
                self._current_bit += bits_to_read
                bits_to_read = 0
            if self._current_byte == self._eof_byte:
                self._eof_flag = True
                return to_store
        return to_store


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
            return self.read_compressed_8bit_image(stream)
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

    def _read_strip(self, stream, index: int) -> bytes:
        """Seek/skip to strip `index` and read `strip_lengths[index]` bytes."""
        offsets = self.fi.strip_offsets
        lengths = self.fi.strip_lengths
        if isinstance(stream, RandomAccessStream):
            stream.seek(offsets[index] & 0xFFFFFFFF)
        elif index > 0:
            skip = ((offsets[index] & 0xFFFFFFFF)
                    - (offsets[index - 1] & 0xFFFFFFFF)
                    - lengths[index - 1])
            if skip > 0:
                _skip_bytes(stream, skip)
        buf = bytearray(lengths[index])
        read = 0
        left = len(buf)
        while left > 0:
            chunk = stream.read(left)
            if not chunk:
                self.eof_error()
                break
            buf[read:read + len(chunk)] = chunk
            read += len(chunk)
            left -= len(chunk)
        return bytes(buf)

    def read_compressed_8bit_image(self, stream):
        """readCompressed8bitImage, ImageReader.java:65-100."""
        pixels = np.zeros(self.n_pixels, np.uint8)                 # :66
        current = 0                                                # :67
        offsets = self.fi.strip_offsets
        diff = self.fi.compression in (
            fi_module.LZW_WITH_DIFFERENCING,
            fi_module.ZIP_WITH_DIFFERENCING,
        )
        for i in range(len(offsets)):                              # :69
            raw = self._read_strip(stream, i)                      # :70-83
            uncompressed = self.uncompress(raw)                    # :84
            length = len(uncompressed)                             # :85
            if self.fi.width > 0:
                length -= length % self.fi.width                   # :86
            arr = np.frombuffer(uncompressed, np.uint8, count=length).copy()
            if diff and length > 0 and self.fi.width > 0:          # :87-92
                rows = arr.reshape(-1, self.fi.width)
                arr = (np.cumsum(rows, axis=1, dtype=np.uint16) & 0xFF).astype(
                    np.uint8
                ).reshape(-1)
            if current + length > len(pixels):                     # :93-94
                length = len(pixels) - current
            if length > 0:
                pixels[current:current + length] = arr[:length]    # :95
            current += length                                      # :96
            self._show_progress(i + 1, len(offsets))               # :97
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
        if (self.fi.compression > fi_module.COMPRESSION_NONE
                or (self.fi.strip_offsets is not None
                    and len(self.fi.strip_offsets) > 1
                    and self.fi.file_type != fi_module.RGB48_PLANAR)):   # :104-105
            return self.read_compressed_16bit_image(stream)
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

    def read_compressed_16bit_image(self, stream):
        """readCompressed16bitImage, ImageReader.java:151-199."""
        pixels = np.zeros(self.n_pixels, np.uint16)                # :153
        base = 0                                                   # :154
        offsets = self.fi.strip_offsets
        dtype = self._dtype("u2")
        diff = self.fi.compression in (
            fi_module.LZW_WITH_DIFFERENCING,
            fi_module.ZIP_WITH_DIFFERENCING,
        )
        w = self.fi.width
        for k in range(len(offsets)):                              # :156
            raw = self._read_strip(stream, k)                      # :158-171
            uncompressed = self.uncompress(raw)                    # :172
            pixels_read = len(uncompressed) // self.bytes_per_pixel   # :173
            if w > 0:
                pixels_read -= pixels_read % w                     # :174
            pmax = min(base + pixels_read, self.n_pixels)          # :175-176
            count = pmax - base
            if count > 0:
                vals = np.frombuffer(uncompressed, dtype, count=count).copy()   # :177-183
                if diff and w > 0:                                 # :184-189
                    full_rows = count // w
                    if full_rows > 0:
                        rows = vals[:full_rows * w].reshape(full_rows, w)
                        vals[:full_rows * w] = np.cumsum(
                            rows, axis=1, dtype=np.uint16
                        ).reshape(-1)
                    last = np.uint16(0)
                    for idx in range(full_rows * w, count):
                        vals[idx] = np.uint16(int(vals[idx]) + int(last))
                        last = np.uint16(0) if (idx % w == w - 1) else vals[idx]
                pixels[base:pmax] = vals
            base += pixels_read                                    # :190
            self._show_progress(k + 1, len(offsets))               # :191
        if self.fi.file_type == fi_module.GRAY16_SIGNED:           # :193-197
            pixels = (pixels + np.uint16(32768)).astype(np.uint16)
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
        if (self.fi.compression > fi_module.COMPRESSION_NONE
                or (self.fi.strip_offsets is not None
                    and len(self.fi.strip_offsets) > 1)):          # :202-203
            return self.read_compressed_32bit_image(stream)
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

    def read_compressed_32bit_image(self, stream):
        """readCompressed32bitImage, ImageReader.java:260-316."""
        pixels = np.zeros(self.n_pixels, np.float32)               # :261
        base = 0                                                   # :262
        if self.fi.file_type == fi_module.GRAY32_FLOAT:            # :288-289
            dtype = self._dtype("f4")
        elif self.fi.file_type == fi_module.GRAY32_UNSIGNED:       # :290-291
            dtype = self._dtype("u4")
        else:                                                      # :292-293
            dtype = self._dtype("i4")
        offsets = self.fi.strip_offsets
        diff = self.fi.compression in (
            fi_module.LZW_WITH_DIFFERENCING,
            fi_module.ZIP_WITH_DIFFERENCING,
        )
        w = self.fi.width
        for k in range(len(offsets)):                              # :264
            raw = self._read_strip(stream, k)                      # :265-278
            uncompressed = self.uncompress(raw)                    # :279
            pixels_read = len(uncompressed) // self.bytes_per_pixel   # :280
            if w > 0:
                pixels_read -= pixels_read % w                     # :281
            pmax = min(base + pixels_read, self.n_pixels)          # :282-283
            count = pmax - base
            if count > 0:
                vals = np.frombuffer(uncompressed, dtype, count=count).astype(np.float32)
                if diff and w > 0:                                 # :306-311
                    full_rows = count // w
                    if full_rows > 0:
                        rows = vals[:full_rows * w].reshape(full_rows, w)
                        vals[:full_rows * w] = np.cumsum(
                            rows, axis=1, dtype=np.float32
                        ).reshape(-1)
                    last = np.float32(0.0)
                    for idx in range(full_rows * w, count):
                        vals[idx] = np.float32(vals[idx] + last)
                        last = np.float32(0.0) if (idx % w == w - 1) else vals[idx]
                pixels[base:pmax] = vals
            base += pixels_read                                    # :312
            self._show_progress(k + 1, len(offsets))               # :313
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
            return self.read_jpeg(stream)
        if (self.fi.compression > fi_module.COMPRESSION_NONE
                or (self.fi.strip_offsets is not None
                    and len(self.fi.strip_offsets) > 1)):          # :365-366
            return self.read_compressed_chunky_rgb(stream)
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

    def read_compressed_chunky_rgb(self, stream):
        """readCompressedChunkyRGB, ImageReader.java:439-500."""
        pixels = np.zeros(self.n_pixels, np.uint32)                # :440
        base = 0                                                   # :441
        bgr = self.fi.file_type == fi_module.BGR                   # :445
        cmyk = self.fi.file_type == fi_module.CMYK                 # :446
        diff = self.fi.compression in (
            fi_module.LZW_WITH_DIFFERENCING,
            fi_module.ZIP_WITH_DIFFERENCING,
        )                                                          # :447
        offsets = self.fi.strip_offsets
        bpp = self.bytes_per_pixel
        w = self.fi.width
        for i in range(len(offsets)):                              # :448
            raw = self._read_strip(stream, i)                      # :449-462
            uncompressed = self.uncompress(raw)                    # :463
            raw_arr = np.frombuffer(uncompressed, np.uint8).copy()
            if diff and w > 0:                                     # :464-469
                stride = w * bpp
                full_rows = len(raw_arr) // stride
                if full_rows > 0:
                    block = raw_arr[:full_rows * stride].reshape(full_rows, w, bpp)
                    raw_arr[:full_rows * stride] = (
                        np.cumsum(block, axis=1, dtype=np.uint16) & 0xFF
                    ).astype(np.uint8).reshape(-1)
                for b in range(full_rows * stride, len(raw_arr)):
                    if (b // bpp) % w != 0:
                        raw_arr[b] = (int(raw_arr[b]) + int(raw_arr[b - bpp])) & 0xFF
            pixels_read = len(raw_arr) // bpp                      # :471
            if w > 0:
                pixels_read -= pixels_read % w                     # :472
            pmax = min(base + pixels_read, self.n_pixels)          # :473-474
            count = pmax - base
            if count > 0:
                samples = raw_arr[:count * bpp].reshape(count, bpp).astype(np.uint32)
                red, green, blue = samples[:, 0], samples[:, 1], samples[:, 2]
                if bpp == 4 and cmyk:                              # :481-485
                    alpha = samples[:, 3]
                    folded = alpha > 0
                    red = np.where(folded, ((red * (256 - alpha)) >> 8) + alpha, red).astype(np.uint32)
                    green = np.where(folded, ((green * (256 - alpha)) >> 8) + alpha, green).astype(np.uint32)
                    blue = np.where(folded, ((blue * (256 - alpha)) >> 8) + alpha, blue).astype(np.uint32)
                if bgr:                                            # :491-492
                    packed = np.uint32(0xFF000000) | (blue << 16) | (green << 8) | red
                else:                                              # :493-494
                    packed = np.uint32(0xFF000000) | (red << 16) | (green << 8) | blue
                pixels[base:pmax] = packed
            base += pixels_read                                    # :496
            self._show_progress(i + 1, len(offsets))               # :497
        return pixels

    def read_jpeg(self, stream):
        """readJPEG, ImageReader.java:502-506."""
        from PIL import Image
        from pyfiji.ij1 import color_processor

        img = Image.open(stream).convert("RGB")
        return color_processor.pack_rgb(np.asarray(img, dtype=np.uint8)).reshape(-1)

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
        if (self.fi.compression > fi_module.COMPRESSION_NONE
                or (self.fi.strip_offsets is not None
                    and len(self.fi.strip_offsets) > 1)):          # :509-510
            return self.read_compressed_planar_rgb(stream)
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

    def read_compressed_planar_rgb(self, stream):
        """readCompressedPlanarRGBImage, ImageReader.java:543-562."""
        self.n_pixels *= 3                                         # :546
        buffer = self.read_compressed_8bit_image(stream)           # :547
        self.n_pixels //= 3                                        # :548
        r = buffer[:self.n_pixels].astype(np.uint32)               # :549-552
        g = buffer[self.n_pixels:2 * self.n_pixels].astype(np.uint32)       # :553-556
        b = buffer[2 * self.n_pixels:3 * self.n_pixels].astype(np.uint32)   # :557-560
        return np.uint32(0xFF000000) | (r << 16) | (g << 8) | b

    read_compressed_planar_rgb_image = read_compressed_planar_rgb

    def _unpack_rgb48_strip(self, buffer: bytes, stack: list[np.ndarray],
                            pixel: int, channels: int,
                            min_val: int, max_val: int) -> tuple[int, int, int]:
        """Interleave one decoded RGB48 strip into `stack`, updating min/max."""
        n_samples = len(buffer) // 2
        if n_samples == 0:
            return pixel, min_val, max_val
        vals = np.frombuffer(buffer, self._dtype("u2"), count=n_samples)
        max_samples = (self.n_pixels - pixel) * channels
        if len(vals) > max_samples:
            vals = vals[:max_samples]
        if len(vals) == 0:
            return pixel, min_val, max_val
        min_val = min(min_val, int(vals.min()))
        max_val = max(max_val, int(vals.max()))
        full_pixels = len(vals) // channels
        if full_pixels > 0:
            block = vals[:full_pixels * channels].reshape(full_pixels, channels)
            for c in range(channels):
                stack[c][pixel:pixel + full_pixels] = block[:, c]
            pixel += full_pixels
        rem = len(vals) - full_pixels * channels
        for c in range(rem):
            stack[c][pixel] = vals[full_pixels * channels + c]
        return pixel, min_val, max_val

    def read_rgb48(self, stream):
        """readRGB48, ImageReader.java:573-619."""
        if self.fi.compression > fi_module.COMPRESSION_NONE:       # :574-575
            return self.read_compressed_rgb48(stream)
        if self.fi.strip_offsets is None:
            raise ValueError("ImageReader.readRGB48 requires fi.strip_offsets")
        channels = self.fi.samples_per_pixel                       # :576
        if channels == 1:                                          # :577
            channels = 3
        stack = [np.zeros(self.n_pixels, np.uint16) for _ in range(channels)]   # :578
        pixel = 0                                                  # :580
        min_val, max_val = 65535, 0                                # :581
        offsets = self.fi.strip_offsets
        if self.fi.strip_lengths is None:                          # :582-585
            self.fi.strip_lengths = [0] * len(offsets)
            self.fi.strip_lengths[0] = self.width * self.height * self.bytes_per_pixel
        lengths = self.fi.strip_lengths
        for i in range(len(offsets)):                              # :586
            if i > 0:                                              # :587-590
                skip = ((offsets[i] & 0xFFFFFFFF)
                        - (offsets[i - 1] & 0xFFFFFFFF)
                        - lengths[i - 1])
                if skip > 0:
                    _skip_bytes(stream, skip)
            length = lengths[i]                                    # :591
            bytes_to_go = (self.n_pixels - pixel) * channels * 2   # :592
            if length > bytes_to_go:                               # :593
                length = bytes_to_go
            buffer = _read_fully_bytes(stream, length)             # :594-595
            pixel, min_val, max_val = self._unpack_rgb48_strip(
                buffer, stack, pixel, channels, min_val, max_val
            )
            self._show_progress(i + 1, len(offsets))               # :615
        self.min = float(min_val)                                  # :617
        self.max = float(max_val)
        return tuple(stack)                                        # :618

    def read_compressed_rgb48(self, stream):
        """readCompressedRGB48, ImageReader.java:621-663."""
        if self.fi.compression in (
            fi_module.LZW_WITH_DIFFERENCING,
            fi_module.ZIP_WITH_DIFFERENCING,
        ):                                                         # :622-623
            raise OSError("ImageJ cannot open 48-bit compressed TIFFs with predictors")
        channels = 3                                               # :624
        stack = [np.zeros(self.n_pixels, np.uint16) for _ in range(channels)]   # :625
        pixel = 0                                                  # :627
        min_val, max_val = 65535, 0                                # :628
        offsets = self.fi.strip_offsets
        lengths = self.fi.strip_lengths
        for i in range(len(offsets)):                              # :629
            if i > 0:                                              # :630-633
                skip = ((offsets[i] & 0xFFFFFFFF)
                        - (offsets[i - 1] & 0xFFFFFFFF)
                        - lengths[i - 1])
                if skip > 0:
                    _skip_bytes(stream, skip)
            buffer = _read_fully_bytes(stream, lengths[i])         # :634-636
            buffer = self.uncompress(buffer)                       # :637
            if len(buffer) % 2 != 0:                               # :639
                buffer = buffer[:-1]
            pixel, min_val, max_val = self._unpack_rgb48_strip(
                buffer, stack, pixel, channels, min_val, max_val
            )
            self._show_progress(i + 1, len(offsets))               # :659
        self.min = float(min_val)                                  # :661
        self.max = float(max_val)
        return tuple(stack)                                        # :662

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
                if (file_type == fi_module.RGB_PLANAR
                        and not isinstance(stream, RandomAccessStream)
                        and self.fi.strip_offsets is not None
                        and len(self.fi.strip_offsets) > 1):       # :868-869
                    stream = RandomAccessStream(stream)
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

    def uncompress(self, data: bytes) -> bytes:
        """uncompress, ImageReader.java:945-954."""
        comp = self.fi.compression
        if comp == fi_module.PACK_BITS:                            # :946-947
            return self.pack_bits_uncompress(
                data, self.fi.rows_per_strip * self.fi.width * self.fi.bytes_per_pixel()
            )
        if comp in (fi_module.LZW, fi_module.LZW_WITH_DIFFERENCING):   # :948-949
            return self.lzw_uncompress(data)
        if comp in (fi_module.ZIP, fi_module.ZIP_WITH_DIFFERENCING):   # :950-951
            return self.zip_uncompress(data)
        return data                                                # :953

    def zip_uncompress(self, data: bytes) -> bytes:
        """zipUncompress, ImageReader.java:957-972."""
        decompressor = zlib.decompressobj()                        # :960
        out = bytearray()
        try:
            out.extend(decompressor.decompress(data))              # :963-966
            out.extend(decompressor.flush())
        except zlib.error as exc:                                  # :967-969
            IJ.log(str(exc))
        return bytes(out)                                          # :971

    def lzw_uncompress(self, data: bytes) -> bytes:
        """lzwUncompress, ImageReader.java:980-1037."""
        if not data:                                               # :981-982
            return data
        symbol_table: list[bytes] = [b""] * 16384                  # :983
        bits_to_read = 9                                           # :984
        next_symbol = 258                                          # :985
        old_code = -1                                              # :987
        out = bytearray()                                          # :988
        bb = BitBuffer(data)                                       # :989

        while len(out) < self.byte_count:                          # :993
            code = bb.get_bits(bits_to_read)                       # :994
            if code == EOI_CODE or code == -1:                     # :995-996
                break
            if code == CLEAR_CODE:                                 # :997
                for i in range(256):                               # :999-1000
                    symbol_table[i] = bytes((i,))
                next_symbol = 258                                  # :1001
                bits_to_read = 9                                   # :1002
                code = bb.get_bits(bits_to_read)                   # :1003
                if code == EOI_CODE or code == -1:                 # :1004-1005
                    break
                out.extend(symbol_table[code])                     # :1006
                old_code = code                                    # :1007
            else:
                if old_code == -1:                                 # :1009
                    old_code = 0
                if code < next_symbol:                             # :1010
                    entry = symbol_table[code]
                    out.extend(entry)                              # :1012
                    symbol_table[next_symbol] = symbol_table[old_code] + entry[:1]   # :1014-1017
                    old_code = code                                # :1018
                    next_symbol += 1                               # :1019
                else:
                    prev = symbol_table[old_code]
                    out_string = prev + prev[:1]                   # :1022-1025
                    out.extend(out_string)                         # :1026
                    symbol_table[next_symbol] = out_string         # :1027
                    old_code = code                                # :1028
                    next_symbol += 1                               # :1029
                if next_symbol == 511:                             # :1031
                    bits_to_read = 10
                if next_symbol == 1023:                            # :1032
                    bits_to_read = 11
                if next_symbol == 2047:                            # :1033
                    bits_to_read = 12
        return bytes(out)                                          # :1036

    def pack_bits_uncompress(self, data: bytes, expected: int) -> bytes:
        """packBitsUncompress, ImageReader.java:1040-1059."""
        if expected == 0:                                          # :1041
            expected = 0x7FFFFFFF
        output = bytearray()                                       # :1042
        index = 0                                                  # :1043
        length = len(data)
        while len(output) < expected and index < length:           # :1044
            n = data[index]                                        # :1045
            if n >= 128:
                n -= 256
            index += 1
            if n >= 0:                                             # :1046
                count = n + 1
                output.extend(data[index:index + count])           # :1047-1050
                index += count
            elif n != -128:                                        # :1052
                run_len = -n + 1                                   # :1053
                inp = data[index]                                  # :1054
                index += 1
                output.extend(bytes((inp,)) * run_len)             # :1055
        return bytes(output)                                       # :1058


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
    fi_module.RGB48: ImageReader.read_rgb48,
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
