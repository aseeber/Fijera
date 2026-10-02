"""`ij.io.ImageReader` and `ij.io.FileOpener`, the raw reader — #510.

`tests/test_import_rows.py` §7 and `tests/test_commands.py` §3 grade the two rows this
ticket landed against their committed cells. This file grades what is *under* those cells,
and it has to, because between them the two cells exercise **one** of this reader's eleven
arms: `Raw...` reads 8-bit and `Revert` reads no pixels at all through `ImageReader`
(`FileOpener.java:343-344` sends a TIFF to `IJ.openImage` instead).

So the evidence here is the third kind ADR 0014 allows — arithmetic against ij1's own
source — and it is used in two shapes:

* **round trips against `ij.io.ImageWriter`**, which is the port's transcription of the
  *writing* half of the same layouts (`ij1/image_writer.py`). A reader and a writer that
  were wrong the same way would survive this, so every round trip below is also pinned to a
  byte sequence written out here;
* **the quirks, stated as assertions**. Three of them are what makes this a transcription
  rather than a reimplementation, and each one would be invisible to a round trip over a
  file of the right length: the zero tail, the per-buffer end-of-file boundary, and the
  stack loop's one-forgiven-EOF rule.

WHAT EACH SECTION GRADES
========================
    §1  the ten uncompressed readers, round trip and by hand        ImageReader
    §2  the end of the file, which is a counter and not an error    eofError
    §3  what the six compressed arms refuse, and why they must      ADR 0012
    §4  the stream, the validator and the colour model              FileOpener
    §5  the stack loop: the offset, the gap and the short last slice openStack
    §6  `revertToSaved`'s two arms, and the five types the second drops
"""
from __future__ import annotations

import io
import pathlib
import struct
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

from pyfiji.ij1 import file_info as fi_module                     # noqa: E402
from pyfiji.ij1 import file_opener, image_reader                  # noqa: E402
from pyfiji.ij1.file_info import FileInfo                         # noqa: E402
from pyfiji.ij1.ij import IJ                                      # noqa: E402
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus  # noqa: E402
from pyfiji.ij1.image_reader import ImageReader                   # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                   # noqa: E402

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")


def read(fi, data, skip=None):
    """One `readPixels`, over bytes, through whichever of the two doors is asked for."""
    reader = ImageReader(fi)
    stream = io.BytesIO(data)
    if skip is None:
        return reader.read_pixels(stream), reader
    return reader.read_pixels_skipping(stream, skip), reader


# ===========================================================================
# 1. The ten uncompressed readers
# ===========================================================================

def test_the_8bit_reader_is_the_bytes_in_order_and_nothing_else():
    """`read8bitImage:45-63` — the one reader with no intermediate buffer.

    It reads straight into the pixel array, which is sound only because
    `byteCount == nPixels` for the two types that reach it. Asserted as the identity it is,
    because every other reader below is a transformation and this one is the control.
    """
    fi = FileInfo(width=4, height=3, file_type=fi_module.GRAY8)
    pixels, _ = read(fi, bytes(range(12)))
    assert pixels.dtype == np.uint8
    assert list(pixels) == list(range(12))
    # COLOR8 takes the same reader (`:833-838`), which is the whole of what the two types
    # share — the palette is `createColorModel`'s and arrives beside the pixels.
    fi.file_type = fi_module.COLOR8
    assert list(read(fi, bytes(range(12)))[0]) == list(range(12))


@pytest.mark.parametrize("intel", [False, True])
def test_the_16bit_reader_takes_its_byte_order_from_the_file_info(intel):
    """`read16bitImage:131-145`, the four unrolled loops, as two assertions.

    The same four bytes read big- and little-endian are two different images, and a reader
    that ignored `fi.intelByteOrder` would pass a round trip against a writer that ignored
    it too. So the bytes are written here by hand.
    """
    fi = FileInfo(width=2, height=1, file_type=fi_module.GRAY16_UNSIGNED,
                  intel_byte_order=intel)
    pixels, _ = read(fi, bytes([0x12, 0x34, 0xFF, 0x00]))
    assert pixels.dtype == np.uint16
    assert list(pixels) == ([0x3412, 0x00FF] if intel else [0x1234, 0xFF00])


def test_the_signed_16bit_arm_adds_32768_and_wraps():
    """`read16bitImage:139-141` — *"Signed pixels are converted to unsigned by adding
    32768."*

    `(short)(x+32768)` truncates and `ShortProcessor` reads the result with `&0xffff`, so
    the composition is arithmetic modulo 65536. The three values below are the ends and the
    middle of a signed short, and each one is a different half of that wrap.
    """
    fi = FileInfo(width=3, height=1, file_type=fi_module.GRAY16_SIGNED)
    pixels, _ = read(fi, bytes([0x80, 0x00,      # -32768 -> 0
                                0xFF, 0xFF,      #     -1 -> 32767
                                0x7F, 0xFF]))    #  32767 -> 65535
    assert list(pixels) == [0, 32767, 65535]
    # And the unsigned type over the same bytes is the other reading of them, which is what
    # makes the `+32768` observable rather than a convention.
    fi.file_type = fi_module.GRAY16_UNSIGNED
    assert list(read(fi, bytes([0x80, 0x00, 0xFF, 0xFF, 0x7F, 0xFF]))[0]) == [
        32768, 65535, 32767]


def test_the_three_32bit_types_are_three_readings_of_one_word():
    """`read32bitImage:233-254` — `Float.intBitsToFloat`, `tmp&0xffffffffL`, and `tmp`.

    One four-byte word, three types, three answers, and the signed/unsigned pair is the
    interesting one: `0xFFFFFFFF` is -1 as `GRAY32_INT` and 4294967295 as
    `GRAY32_UNSIGNED`, and both land in the same `float[]`.
    """
    word = bytes([0xFF, 0xFF, 0xFF, 0xFF])
    fi = FileInfo(width=1, height=1, file_type=fi_module.GRAY32_INT)
    assert read(fi, word)[0][0] == -1.0
    fi.file_type = fi_module.GRAY32_UNSIGNED
    assert read(fi, word)[0][0] == np.float32(4294967295)
    fi.file_type = fi_module.GRAY32_FLOAT
    assert np.isnan(read(fi, word)[0][0]), "0xFFFFFFFF is a quiet NaN as a float"
    # And a real float, big-endian, so the dtype is doing the work rather than a cast.
    assert read(fi, struct.pack(">f", -2.5))[0][0] == -2.5


def test_the_64bit_reader_narrows_a_double_to_a_float():
    """`read64bitImage:347-356` — and `(float)Double.longBitsToDouble(tmp)` is where a
    64-bit real file loses what it loses.

    The value below is exactly representable as a double and not as a float, so the
    assertion is on the narrowing rather than on the byte order alone.
    """
    fi = FileInfo(width=2, height=1, file_type=fi_module.GRAY64_FLOAT)
    pixels, _ = read(fi, struct.pack(">dd", 1.5, 0.1))
    assert pixels.dtype == np.float32
    assert pixels[0] == 1.5
    assert float(pixels[1]) == float(np.float32(0.1)) != 0.1
    fi.intel_byte_order = True
    assert read(fi, struct.pack("<dd", 1.5, 0.1))[0][0] == 1.5


@pytest.mark.parametrize("file_type,data,want", [
    # `:425-427` then `:431-432` — three bytes, r g b.
    (fi_module.RGB, bytes([1, 2, 3]), 0xFF010203),
    # `:429-430` — the same three bytes packed backwards. **Not** a different read order.
    (fi_module.BGR, bytes([1, 2, 3]), 0xFF030201),
    # `:418-423` — four bytes, the last ignored.
    (fi_module.ARGB, bytes([1, 2, 3, 9]), 0xFF010203),
    # `:403-407` — four bytes, b g r and then the alpha.
    (fi_module.ABGR, bytes([1, 2, 3, 9]), 0xFF030201),
    # `:398-402`, MCID — b, a skipped byte, r, g.
    (fi_module.BARG, bytes([1, 9, 2, 3]), 0xFF020301),
])
def test_the_five_chunky_layouts_differ_only_in_which_byte_is_dropped(file_type, data, want):
    """`readChunkyRGB:396-432`, one pixel per layout.

    Five of the six that reach this reader; CMYK is the sixth and has arithmetic in it, so
    it gets its own test. The `0xff000000` is unconditional on every arm, which is why an
    image read here is opaque whatever the file said about alpha.
    """
    fi = FileInfo(width=1, height=1, file_type=file_type)
    pixels, _ = read(fi, data)
    assert pixels.dtype == np.uint32
    assert int(pixels[0]) == want


def test_cmyk_folds_k_into_the_three_samples_and_the_opener_inverts():
    """`readChunkyRGB:408-417` plus `FileOpener.java:112-113`, which are one answer in two
    places.

    ij1's own comment at `:417` is the key: *"else r=1-c, g=1-m and b=1-y, which IJ does by
    inverting image"*. So with `k==0` the reader leaves c, m and y where r, g and b go and
    the inversion in `FileOpener` is what makes them colours; with `k>0` the fold happens
    first and the inversion still runs.
    """
    fi = FileInfo(width=2, height=1, file_type=fi_module.CMYK)
    pixels, _ = read(fi, bytes([10, 20, 30, 0,         # k == 0, no fold
                                10, 20, 30, 128]))     # k == 128
    assert int(pixels[0]) == 0xFF0A141E
    folded = [((c * (256 - 128)) >> 8) + 128 for c in (10, 20, 30)]
    assert int(pixels[1]) == 0xFF000000 | (folded[0] << 16) | (folded[1] << 8) | folded[2]
    # And the opener's `ip.invert()` on top, which leaves the alpha byte alone
    # (`ImageProcessor.invert`'s RGB arm).
    inverted = file_opener._cmyk_invert(pixels, fi)
    assert int(inverted[0]) == 0xFF000000 | ((255 - 10) << 16) | ((255 - 20) << 8) | (255 - 30)
    # A type that is not CMYK passes through untouched, which is what lets the three call
    # sites read as one statement each.
    fi.file_type = fi_module.RGB
    assert file_opener._cmyk_invert(pixels, fi) is pixels


def test_planar_rgb_reads_three_whole_planes_and_raises_on_a_short_one():
    """`readPlanarRGB:508-541` — and it is the one raw layout where EOF is an exception.

    `DataInputStream.readFully` throws `EOFException` where every other reader here counts
    and continues, so a truncated planar file is an empty window rather than a green tail.
    Both halves asserted, because the asymmetry is the finding.
    """
    fi = FileInfo(width=2, height=1, file_type=fi_module.RGB_PLANAR)
    pixels, _ = read(fi, bytes([1, 2]) + bytes([3, 4]) + bytes([5, 6]))
    assert [int(v) for v in pixels] == [0xFF010305, 0xFF020406]
    # One byte short: `readPixels` catches the IOException, logs it and answers null
    # (`:910-913`), which is how the row shows nothing rather than half an image.
    IJ.logs.clear()
    assert read(fi, bytes([1, 2, 3, 4, 5]))[0] is None
    assert len(IJ.logs) == 1 and "EOFException" in IJ.logs[0]


def test_the_1bit_reader_pads_each_scanline_to_a_whole_byte():
    """`read1bitImage:772-795` — high bit first, and `scan = ceil(width/8.0)`.

    A width of 9 needs two bytes per line and leaves seven padding bits, which the
    `if (index<pixels.length)` guard at `:789` discards. Asserted on a width that is not a
    multiple of eight, because a width that is cannot tell the guard from its absence.
    """
    fi = FileInfo(width=9, height=2, file_type=fi_module.BITMAP)
    pixels, reader = read(fi, bytes([0b10000001, 0b10000000,
                                     0b00000000, 0b00000000]))
    assert list(pixels[:9]) == [255, 0, 0, 0, 0, 0, 0, 255, 255]
    assert not pixels[9:].any()
    # `skip`'s own BITMAP arm computes the same scanline the long way (`:810-813`), so the
    # byte count is the padded one and not `width*height`.
    assert reader.byte_count == 2 * 2 != fi.width * fi.height
    # ij1's own refusal, which is a message rather than a gap (`:773-774`).
    fi.compression = fi_module.LZW
    with pytest.raises(OSError, match="1-bit LZW"):
        ImageReader(fi).read_1bit_image(io.BytesIO(b""))


def test_the_12bit_reader_shares_a_byte_between_two_pixels():
    """`read12bitImage:744-747` — three bytes, two pixels, the middle one split.

    `0xAB 0xCD 0xEF` is `0xABC` and `0xDEF`, which is the whole packing. The odd-width case
    is the second assertion: `bytesPerLine` is `width*1.5` rounded up by one, the `break` at
    `:746` leaves the second half of the shared byte unread, and the next row starts at the
    stride rather than where this one stopped.
    """
    fi = FileInfo(width=2, height=1, file_type=fi_module.GRAY12_UNSIGNED)
    assert list(read(fi, bytes([0xAB, 0xCD, 0xEF]))[0]) == [0xABC, 0xDEF]
    fi.width, fi.height = 1, 2
    # bytesPerLine = int(1*1.5) + 1 = 2, so row 1 starts at byte 2 and not at byte 1.
    assert list(read(fi, bytes([0xAB, 0xC0, 0x12, 0x30]))[0]) == [0xABC, 0x123]


def test_the_10bit_reader_drops_a_whole_group_at_a_width_that_is_not_a_multiple_of_four():
    """`read10bitImage:683-684` and `:694` read together, which is where the quirk is.

    Five bytes make four pixels, so a line needs `ceil(width*1.25)` bytes — and
    `bytesPerLine` is `(int)(width*1.25)`, a **truncation**, bumped by one only for an odd
    width. The two disagree for every width that is 2 or 6 modulo 8, and `:694`'s
    `if (index1 + 4 < buffer.length)` is what turns the shortfall into a dropped group of
    four rather than an exception.

    A width of 4 is exact and reads whole; a width of 6 asks for 7 bytes where it needs 7.5,
    so the second group has nowhere to start and two of its six pixels stay zero. Asserted
    on both, because a reader that allocated honestly would pass the first and fail the
    second — and would disagree with ij1 on every 10-bit file of such a width.
    """
    exact = FileInfo(width=4, height=1, file_type=fi_module.GRAY10_UNSIGNED)
    assert list(read(exact, bytes([0xFF] * 5))[0]) == [1023] * 4
    short = FileInfo(width=6, height=1, file_type=fi_module.GRAY10_UNSIGNED)
    pixels, _ = read(short, bytes([0xFF] * 8))
    assert list(pixels[:4]) == [1023] * 4
    assert not pixels[4:].any(), "the second group never started"


def test_the_24bit_reader_is_little_endian_whatever_the_file_info_says():
    """`read24bitImage:766` — `(b3<<16) | (b2<<8) | b1`, with no `fi.intelByteOrder` in it.

    A big-endian 24-bit file reads back byte-reversed on both sides, which is worth an
    assertion precisely because it looks like a bug: the test is that the flag changes
    nothing.
    """
    fi = FileInfo(width=1, height=1, file_type=fi_module.GRAY24_UNSIGNED)
    assert read(fi, bytes([0x01, 0x02, 0x03]))[0][0] == 0x030201
    fi.intel_byte_order = True
    assert read(fi, bytes([0x01, 0x02, 0x03]))[0][0] == 0x030201


def test_planar_48bit_reads_one_channel_per_pass_on_one_reader():
    """`readRGB48Planar:665-672` — three `read16bitImage` calls, and the `samplesPerPixel`
    fallback.

    `channels = fi.samplesPerPixel; if (channels==1) channels=3` is the whole of its
    geometry, so a file that says one sample gets three channels and one that says four gets
    four — which is what `FileOpener.java:126-129`'s `"Gray"` slice is for.
    """
    fi = FileInfo(width=2, height=1, file_type=fi_module.RGB48_PLANAR)
    channels, _ = read(fi, bytes([0, 1, 0, 2,  0, 3, 0, 4,  0, 5, 0, 6]))
    assert len(channels) == 3
    assert [list(c) for c in channels] == [[1, 2], [3, 4], [5, 6]]
    fi.samples_per_pixel = 4
    assert len(read(fi, bytes(16))[0]) == 4


def test_the_writer_and_the_reader_agree_over_every_type_the_dialog_can_choose(tmp_path):
    """A round trip against `ij1/image_writer.py`, which is the same layouts written.

    The round trip is **not** the evidence on its own — a reader and a writer wrong the same
    way would survive it — which is why every arm above pins a byte sequence by hand. What
    this adds is the join: the two halves of `ij.io` agree, over the four types
    `ij.io.ImageWriter` can emit, in both byte orders.
    """
    from pyfiji.ij1 import image_writer

    cases = [
        (fi_module.GRAY8, np.arange(12, dtype=np.uint8).reshape(3, 4)),
        (fi_module.GRAY16_UNSIGNED,
         (np.arange(12, dtype=np.int64) * 5000 % 65536).astype(np.uint16).reshape(3, 4)),
        (fi_module.GRAY32_FLOAT,
         (np.arange(12, dtype=np.float32) - 5.5).reshape(3, 4)),
        (fi_module.RGB,
         (0xFF000000 | np.arange(12, dtype=np.uint32) * 0x010203).reshape(3, 4)),
    ]
    for file_type, plane in cases:
        for intel in (False, True):
            fi = FileInfo(width=4, height=3, file_type=file_type, pixels=plane,
                          intel_byte_order=intel)
            buffer = io.BytesIO()
            image_writer.write(buffer, fi)
            back, _ = read(fi, buffer.getvalue())
            assert np.array_equal(back.reshape(3, 4), plane), (file_type, intel)


# ===========================================================================
# 2. The end of the file, which is a counter and not an error
# ===========================================================================

def test_a_short_file_leaves_a_zero_tail_and_counts_one_error():
    """`eofError:41-43` — the whole of why `Raw...`'s cell can exist.

    No exception, no log line, no partial-read repair. The pixels that were never read stay
    at the freshly allocated array's zero, and the count is what the stack loop reads.
    """
    fi = FileInfo(width=4, height=4, file_type=fi_module.GRAY8)
    pixels, reader = read(fi, bytes([7, 7, 7]))
    assert list(pixels[:3]) == [7, 7, 7] and not pixels[3:].any()
    assert reader.eof_error_count == 1


def test_the_zero_fill_is_per_buffer_and_rgb_is_where_it_shows():
    """The module docstring's **second** quirk, asserted on the one type that can see it.

    `readChunkyRGB` sets `bufferSize = 24*width` (`:368`), so a tall enough image is read in
    more than one pass. On end of file the current buffer is zero-filled and **decoded** —
    producing `0xff000000`, opaque black — and the buffers after it are never touched, so
    those pixels stay at `0x00000000`. A reader that padded the whole plane and decoded once
    would make every trailing pixel opaque, which is the same image to the eye and a
    different `img.px`.
    """
    fi = FileInfo(width=1, height=48, file_type=fi_module.RGB)
    # `bufferSize = 24*width` is **bytes**, so a 3-byte pixel gives eight pixels a buffer and
    # the 48-row image takes six of them. Supply one pixel: buffer 1 is decoded short and the
    # five after it never run.
    pixels, _ = read(fi, bytes([1, 2, 3]))
    assert int(pixels[0]) == 0xFF010203
    assert set(int(v) for v in pixels[1:8]) == {0xFF000000}, "decoded from the zero fill"
    assert set(int(v) for v in pixels[8:]) == {0x00000000}, "never decoded at all"


def test_the_stack_overload_forgives_one_eof_on_the_first_slice_and_none_after():
    """`readPixels(InputStream, long):925-926` — `eofErrorCount > (imageCount==1 ? 1 : 0)`.

    This is the whole of how `openStack` knows where a file ended, and the asymmetry is
    deliberate: a single short image comes back with a zero tail, where the same shortfall on
    slice two ends the stack. `imageCount` is incremented by `readPixels` before the test, so
    `imageCount==1` means *this was the first*.
    """
    fi = FileInfo(width=4, height=4, file_type=fi_module.GRAY8)
    reader = ImageReader(fi)
    stream = io.BytesIO(bytes(16) + bytes(3))
    assert reader.read_pixels_skipping(stream, 0) is not None, "slice 1, whole"
    assert reader.read_pixels_skipping(stream, 0) is None, "slice 2, three bytes short"
    # And the forgiveness really is on the first: a short slice 1 still returns pixels.
    short = ImageReader(FileInfo(width=4, height=4, file_type=fi_module.GRAY8))
    assert short.read_pixels_skipping(io.BytesIO(bytes(3)), 0) is not None


def test_a_file_type_with_no_case_answers_null_rather_than_raising():
    """`readPixels`' switch has a `default` and `FileOpener.open`'s has none (`:903-904`).

    So the reader is the forgiving one and the opener is not, which is the opposite of what a
    reader would guess. `FileOpener.open` dereferences the null at `:158` and throws; here the
    answer is simply `None`.
    """
    fi = FileInfo(width=2, height=2, file_type=99)
    assert read(fi, bytes(16))[0] is None
    with pytest.raises(ValueError, match="fi.fileType=99"):
        file_opener.FileOpener(fi).open(False)


# ===========================================================================
# 3. The six compressed arms, and the decision that makes them refusals
# ===========================================================================

def test_every_compressed_arm_refuses_by_one_sentence_and_names_adr_0012():
    """The arms that index `fi.stripOffsets`, which `file_info.py:290-294` leaves out.

    This is **not** a shortfall of effort: `FileInfo` deliberately carries no
    `stripOffsets`/`stripLengths`/`rowsPerStrip`, because ADR 0012 gave the decoder to
    tifffile, so there is no object in this port that could feed these six readers. The
    assertion is that all of them say so through one sentence and that the sentence names the
    decision.
    """
    assert "stripOffsets" in image_reader.COMPRESSED_SENTENCE
    assert "ADR 0012" in image_reader.COMPRESSED_SENTENCE
    fi = FileInfo(width=2, height=2, file_type=fi_module.GRAY8,
                  compression=fi_module.LZW)
    for method in ("read_8bit_image", "read_16bit_image", "read_32bit_image",
                   "read_chunky_rgb", "read_planar_rgb"):
        reader = ImageReader(fi)
        reader.bytes_per_pixel = 1
        with pytest.raises(NotTranscribed) as raised:
            getattr(reader, method)(io.BytesIO(b""))
        assert image_reader.COMPRESSED_SENTENCE in str(raised.value)
    # The chunky 48-bit arm is the sixth and it refuses on an **uncompressed** file too,
    # because `readRGB48:582-588` reads `fi.stripOffsets` unconditionally.
    rgb48 = FileInfo(width=2, height=2, file_type=fi_module.RGB48)
    with pytest.raises(NotTranscribed):
        read(rgb48, bytes(24))


def test_the_rgb48_arm_of_the_opener_points_at_the_other_carrier():
    """`FileOpener.java:116-156`, declared rather than silently absent.

    Every RGB48 image in this port comes out of `opener.rgb48_channels`, which is
    `FileOpener.java:118-131` transcribed on the TIFF side — so the absence costs no row and
    the sentence has to say where the work went instead.
    """
    assert "opener.rgb48_channels" in file_opener.RGB48_SENTENCE
    fi = FileInfo(width=1, height=1, file_type=fi_module.RGB48)
    with pytest.raises(NotTranscribed) as raised:
        file_opener.FileOpener(fi).open(False)
    assert file_opener.RGB48_SENTENCE in str(raised.value)


# ===========================================================================
# 4. The stream, the validator and the colour model
# ===========================================================================

def test_the_validator_accepts_a_quarter_of_a_single_image_and_all_of_a_stack(tmp_path):
    """`validateFileInfo:543-567` — `size = fi.nImages>1 ? size : size/4`.

    The loose arm is what lets `Raw...`'s committed cell open a 224-byte file as a 512x512
    plane — though not by this route, because an offset below `TRUSTED_OFFSET` skips the
    length test entirely (`:550-551`). Both arms are asserted here with an offset that does
    reach the test, because the committed cell can only exercise the first.
    """
    path = tmp_path / "small.raw"
    path.write_bytes(bytes(8192))
    base = dict(directory=str(tmp_path) + "/", file_name="small.raw",
                file_type=fi_module.GRAY8, offset=file_opener.TRUSTED_OFFSET)
    # 160*160/4 = 6400, plus the offset, fits in 8192.
    assert file_opener.validate_file_info(str(path), FileInfo(width=160, height=160, **base))
    # 200*200/4 = 10000 does not.
    IJ.logs.clear()
    assert not file_opener.validate_file_info(
        str(path), FileInfo(width=200, height=200, **base))
    # The same geometry as a two-slice stack is refused at a quarter of the size, because
    # `nImages>1` stops the division: 160*160 = 25600.
    assert not file_opener.validate_file_info(
        str(path), FileInfo(width=160, height=160, n_images=2, **base))
    # And an offset below 1000 is accepted without the file being measured at all.
    trusted = dict(base, offset=file_opener.TRUSTED_OFFSET - 1)
    assert file_opener.validate_file_info(
        str(path), FileInfo(width=4096, height=4096, **trusted))


def test_the_validators_error_text_is_ij1s_own_table():
    """`error:569-582` — the message a refusal writes, verbatim.

    The `"\\n \\n"` between the sentence and the table is a newline, a space and another
    newline; ij1 writes it that way so a multi-line label leaves a blank row. The
    `File length:` row appears only when a length was read, which separates the two kinds of
    refusal.
    """
    fi = FileInfo(width=0, height=4, file_type=fi_module.GRAY8)
    IJ.logs.clear()
    file_opener.error("Width or height <= 0.", fi, 0, 0)
    assert len(IJ.logs) == 1
    body = IJ.logs[0]
    assert body.startswith("<<error>> " + file_opener.ERROR_TITLE + ": ")
    assert "FileInfo parameter error. \n" in body
    assert "\n \n" in body
    assert "  Width: 0\n" in body and "  Bytes/pixel: 1\n" in body
    assert "File length:" not in body, "no length was read on this arm"
    IJ.logs.clear()
    file_opener.error("Offset + image size > file length.", fi, 2000, 4096)
    assert "  File length: 4096\n" in IJ.logs[0]


def test_the_input_stream_appends_a_separator_and_answers_none_for_a_missing_file(tmp_path):
    """`createInputStream:517-541`, and **it mutates the `FileInfo` twice**.

    The separator is appended to `fi.directory` (`:525-526`) and a `.gz` name sets
    `fi.compression` to `COMPRESSION_UNKNOWN` (`:528`) — and the second is what keeps the
    gzip arm from then being wrapped as a strip walk at `:535`, because `COMPRESSION_UNKNOWN`
    is 0 and below `LZW`. So the order of those two statements is load-bearing.
    """
    import gzip as gzip_module

    (tmp_path / "x.raw").write_bytes(bytes([1, 2, 3, 4]))
    fi = FileInfo(directory=str(tmp_path), file_name="x.raw", file_type=fi_module.GRAY8,
                  width=2, height=2)
    stream = file_opener.create_input_stream(fi)
    assert stream is not None
    with stream:
        assert stream.read() == bytes([1, 2, 3, 4])
    assert fi.directory.endswith(("/", "\\")), "the separator was appended to the FileInfo"
    # A name that is not there at all.
    assert file_opener.create_input_stream(
        FileInfo(directory=str(tmp_path) + "/", file_name="nothing.raw",
                 file_type=fi_module.GRAY8, width=2, height=2)) is None
    # The gzip arm, and the compression field it rewrites on the way.
    (tmp_path / "y.raw.gz").write_bytes(gzip_module.compress(bytes([9, 8, 7, 6])))
    gz = FileInfo(directory=str(tmp_path) + "/", file_name="y.raw.gz",
                  file_type=fi_module.GRAY8, width=2, height=2)
    with file_opener.create_input_stream(gz) as stream:
        assert stream.read() == bytes([9, 8, 7, 6])
    assert gz.compression == fi_module.COMPRESSION_UNKNOWN
    # And a compressed FileInfo asks for the seekable wrap this port declines.
    lzw = FileInfo(directory=str(tmp_path) + "/", file_name="x.raw",
                   file_type=fi_module.GRAY8, width=2, height=2,
                   compression=fi_module.LZW)
    with pytest.raises(NotTranscribed, match="RandomAccessStream"):
        file_opener.create_input_stream(lzw)


def test_the_colour_model_is_the_palette_or_a_ramp_chosen_by_white_is_zero():
    """`createColorModel:508-514` — three lines and two of them are a fork on one flag.

    `createGrayscaleColorModel(true)` fills `rLUT[255-i]=i`, so a MINISWHITE file opens with
    an **inverted palette and untouched pixels**. `opener.py:1520-1532` transcribes the same
    three lines on the TIFF carrier and its comment is the reading; this is the `FileInfo`
    one, and the two are asserted to agree.
    """
    plain = file_opener.create_color_model(FileInfo())
    assert plain.palette[0][0] == 0 and plain.palette[255][0] == 255
    inverted = file_opener.create_color_model(FileInfo(white_is_zero=True))
    assert inverted.palette[0][0] == 255 and inverted.palette[255][0] == 0
    # A ColorMap wins over both, which is the `fi.lutSize>0` arm.
    ramp = np.stack([np.arange(256, dtype=np.uint8)] * 3, axis=1)[::-1].copy()
    chosen = file_opener.create_color_model(FileInfo(lut_size=256, palette=ramp))
    assert np.array_equal(chosen.palette, ramp)


def test_an_eight_bit_read_with_a_palette_is_gray8_and_not_color_256():
    """`ImagePlus.setProcessor2:793-794` — a `ByteProcessor` is always `GRAY8`.

    Whatever palette it carries. `COLOR_256` is reached only through `setCalibration`'s
    `8bitcolor=true` arm (`:465-466`), which is a header line a raw import cannot have — so
    a `COLOR8` raw file opens as an 8-bit image **with** a palette, which is what the two
    words mean on each side.
    """
    fi = FileInfo(width=2, height=2, file_type=fi_module.COLOR8, lut_size=256,
                  palette=np.stack([np.arange(256, dtype=np.uint8)] * 3, axis=1)[::-1].copy())
    fi.pixels = None
    opener = file_opener.FileOpener(fi)
    imp = opener._image(np.zeros(4, np.uint8), GRAY8,
                        file_opener.create_color_model(fi))
    assert imp.image_type == GRAY8
    assert imp.luts[0].palette[0][0] == 255, "and the palette came along"


# ===========================================================================
# 5. The stack loop
# ===========================================================================

def test_the_stack_loop_skips_the_offset_once_and_the_gap_every_time(tmp_path):
    """`openStack:248-269` — `skip = fi.getOffset()` before the loop and
    `skip = fi.getGap()` inside it.

    One reader for the whole stack, so the first slice consumes the offset and every later
    one consumes the gap. A reader rebuilt per slice would consume the offset three times,
    and the three slices below are laid out so that it would read the wrong bytes if it did.
    """
    plane = lambda v: bytes([v] * 4)                                   # noqa: E731
    path = tmp_path / "s.raw"
    path.write_bytes(bytes(5) + plane(1) + bytes(2) + plane(2) + bytes(2) + plane(3))
    fi = FileInfo(directory=str(tmp_path) + "/", file_name="s.raw",
                  file_type=fi_module.GRAY8, width=2, height=2, n_images=3,
                  offset=5, gap_between_images=2)
    imp = file_opener.FileOpener(fi).open(False)
    assert imp.stack_size() == 3
    assert [int(imp.planes.plane(0, z, 0)[0, 0]) for z in range(3)] == [1, 2, 3]


def test_a_stack_whose_last_slice_is_short_comes_back_one_slice_lighter(tmp_path):
    """`openStack:265-267` — `if (pixels==null) break`, over
    `readPixels(InputStream, long)`'s end-of-file rule.

    So a file that promises four slices and holds two and a half opens as **two**, where a
    single short image opens with a zero tail. The two behaviours are one rule read twice;
    §2 asserts the rule and this asserts what it does to a stack.
    """
    path = tmp_path / "t.raw"
    path.write_bytes(bytes([1] * 4 + [2] * 4 + [3, 3]))
    fi = FileInfo(directory=str(tmp_path) + "/", file_name="t.raw",
                  file_type=fi_module.GRAY8, width=2, height=2, n_images=4)
    imp = file_opener.FileOpener(fi).open(False)
    assert imp.stack_size() == 2


def test_the_stack_loop_applies_slice_labels_only_when_there_are_not_too_many(tmp_path):
    """`openStack:285-288` — `fi.sliceLabels.length <= stack.size()`.

    A guard and not a zip: more labels than slices applies **none** of them rather than the
    first few, which is a real outcome for a stack truncated by the rule above.
    """
    path = tmp_path / "u.raw"
    path.write_bytes(bytes([1] * 4 + [2] * 4))
    base = dict(directory=str(tmp_path) + "/", file_name="u.raw",
                file_type=fi_module.GRAY8, width=2, height=2, n_images=2)
    labelled = file_opener.FileOpener(
        FileInfo(slice_labels=("one", "two"), **base)).open(False)
    assert [labelled.slice_label(n) for n in (1, 2)] == ["one", "two"]
    too_many = file_opener.FileOpener(
        FileInfo(slice_labels=("one", "two", "three"), **base)).open(False)
    assert [too_many.slice_label(n) for n in (1, 2)] == [None, None]


def test_a_uniform_first_slice_sends_the_stack_to_the_whole_stacks_extent(tmp_path):
    """`openStack:301-303` — `if (ip.getMin()==ip.getMax()) setStackDisplayRange(imp)`.

    The fallback fires only when slice 1 is uniform, which is why it is the *last* thing the
    method does and why a stack whose first plane has any contrast keeps that plane's range.
    `opener.set_stack_display_range` is the transcription and is called rather than respelt.
    """
    path = tmp_path / "v.raw"
    path.write_bytes(bytes([7] * 4) + bytes([0, 99, 50, 25]))
    fi = FileInfo(directory=str(tmp_path) + "/", file_name="v.raw",
                  file_type=fi_module.GRAY16_UNSIGNED, width=1, height=2, n_images=2)
    imp = file_opener.FileOpener(fi).open(False)
    # 0x0707 twice is a uniform slice 1, so the fallback runs and reports the extent over
    # **both** slices: min(1799, 99) and max(1799, 12825).
    assert imp.display_range() == (99.0, 12825.0)
    # And a first slice with contrast keeps its own range, slice 2's 99..25 unseen.
    path.write_bytes(bytes([0, 1, 0, 9]) + bytes([0, 99, 0, 25]))
    assert file_opener.FileOpener(fi).open(False).display_range() == (1.0, 9.0)


# ===========================================================================
# 6. `revertToSaved`, and the five types its fallback drops
# ===========================================================================

def test_revert_to_saved_re_opens_anything_that_is_not_a_dot_raw(tmp_path):
    """`revertToSaved:343-346` — `if (!path.endsWith(".raw")) imp2 = IJ.openImage(path)`.

    **The arm `File ▸ Revert`'s committed cell takes**, and the one a reader expecting a raw
    read would miss: reverting a TIFF never touches `ImageReader` at all. The assertion is
    that the pixels come back *and* that they came back through the opener, which is shown by
    giving the image a different size — a raw read of this `FileInfo` would produce the
    original geometry and not the file's.
    """
    from pyfiji.ij1.file_saver import FileSaver

    plane = np.arange(12, dtype=np.uint8).reshape(3, 4)
    path = tmp_path / "w.tif"
    assert FileSaver(ImagePlus("w", plane)).save_as_tiff(str(path))
    live = ImagePlus("w", np.zeros((9, 9), np.uint8))
    live.file_info = FileInfo(directory=str(tmp_path) + "/", file_name="w.tif",
                              file_format=fi_module.TIFF, width=9, height=9,
                              file_type=fi_module.GRAY8)
    file_opener.FileOpener(live.file_info).revert_to_saved(live)
    assert (live.width, live.height) == (4, 3), "the file's geometry, not the FileInfo's"
    assert np.array_equal(live.plane(), plane)


def test_revert_to_saved_falls_back_to_a_raw_read_for_a_dot_raw_path(tmp_path):
    """`revertToSaved:350-386` — the `switch` under the re-open.

    Reached for a `.raw` name and for a re-open that returned null. It replaces the
    *processor* rather than the image, so the title, the calibration and the overlay stay
    where `setImage` would have replaced them — which is the whole difference between the
    two arms.
    """
    path = tmp_path / "x.raw"
    path.write_bytes(bytes([5, 6, 7, 8]))
    live = ImagePlus("keep-this-title", np.zeros((2, 2), np.uint8))
    fi = FileInfo(directory=str(tmp_path) + "/", file_name="x.raw",
                  file_format=fi_module.RAW, width=2, height=2,
                  file_type=fi_module.GRAY8)
    file_opener.FileOpener(fi).revert_to_saved(live)
    assert list(live.plane().reshape(-1)) == [5, 6, 7, 8]
    assert live.title == "keep-this-title", "the raw arm replaces a processor, not an image"


def test_the_fallback_switch_is_narrower_than_opens_and_the_five_gaps_are_ij1s(tmp_path):
    """`revertToSaved:354-386` against `open:74-157`, read out of ij1's own source.

    Five types have a case in `open` and none in `revertToSaved`: `GRAY32_UNSIGNED`,
    `GRAY24_UNSIGNED`, `GRAY64_FLOAT`, `BARG` and the two RGB48s. So a `.raw` file of one of
    those types reverts to **nothing at all** — the method falls off the end of the switch
    and the image keeps the pixels it had. That is ij1's and it is asserted against the Java
    rather than restated, so an upgrade that closes one of the gaps fails here.
    """
    import re

    java = (IJ1 / "io" / "FileOpener.java").read_text(encoding="utf-8")
    body = java.split("public void revertToSaved(ImagePlus imp) {")[1].split("\n\t}")[0]
    in_revert = set(re.findall(r"case FileInfo\.(\w+):", body))
    open_body = java.split("public ImagePlus open(boolean show) {")[1].split(
        "public ImageProcessor openProcessor()")[0]
    in_open = set(re.findall(r"case FileInfo\.(\w+):", open_body))
    assert in_open - in_revert == {"GRAY32_UNSIGNED", "GRAY24_UNSIGNED", "GRAY64_FLOAT",
                                   "BARG", "RGB48", "RGB48_PLANAR"}
    # And this port's switch has exactly ij1's cases, which is what makes the gap a
    # transcription rather than an omission: a 64-bit `.raw` revert leaves the image alone.
    path = tmp_path / "y.raw"
    path.write_bytes(struct.pack(">dd", 1.0, 2.0))
    live = ImagePlus("y", np.ones((1, 2), np.float32))
    fi = FileInfo(directory=str(tmp_path) + "/", file_name="y.raw",
                  file_format=fi_module.RAW, width=2, height=1,
                  file_type=fi_module.GRAY64_FLOAT)
    file_opener.FileOpener(fi).revert_to_saved(live)
    assert list(live.plane().reshape(-1)) == [1.0, 1.0], "no case, so nothing moved"


def test_a_multi_image_file_info_declines_the_raw_fallback_entirely():
    """`revertToSaved:348-349` — `if (fi.nImages>1) return`.

    Which is why `ImagePlus.revertStack` exists as a separate method: a stack that cannot be
    re-opened by `IJ.openImage` is not reverted at all by this one.
    """
    live = ImagePlus("z", np.ones((2, 2), np.uint8))
    fi = FileInfo(directory="/nowhere/", file_name="z.raw", file_format=fi_module.RAW,
                  width=2, height=2, n_images=4, file_type=fi_module.GRAY8)
    file_opener.FileOpener(fi).revert_to_saved(live)
    assert list(live.plane().reshape(-1)) == [1, 1, 1, 1]


def test_set_image_replaces_the_stack_and_leaves_a_non_null_empty_property_map():
    """`ImagePlus.setImage:701-742`, the half of `Revert` that is not a read.

    The property map is the key the committed cell records and the one a reader would miss:
    `setProperty("Info", null)` at `:740` allocates before it tests for null
    (`setProperty:1665-1668`), so an image reverted to a file with no `Info` ends with a
    **non-null empty** map where it had null. Everything else here is the wholesale
    replacement `commands.NOT_TRANSCRIBED['revert']` named for seven tickets.
    """
    from pyfiji.ij1.roi import Roi

    target = ImagePlus("old", np.zeros((2, 2), np.uint8))
    target.overlay = [Roi(0, 0, 1, 1)]
    target.set_property("Info", "something")
    target.set_prop("a", "1")
    source = ImagePlus("new", np.arange(6, dtype=np.uint16).reshape(2, 3))
    source.file_info = FileInfo(file_name="new.tif", file_format=fi_module.TIFF)
    target.set_image(source)
    assert target.title == "new"
    assert (target.width, target.height) == (3, 2) and target.bit_depth() == 16
    assert target.overlay is None, "the source's overlay, which is nothing"
    assert target.get_properties() == {}, "allocated and empty, not None"
    assert target.properties_as_array() == (), "and the other map was wiped too"
    assert target.file_info is source.file_info
