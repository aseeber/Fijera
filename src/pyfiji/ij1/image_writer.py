"""TRANSCRIPTION — ij/io/ImageWriter.java, the raw pixels and nothing else.

`TiffEncoder` writes the header and then hands over: `new ImageWriter(fi).write(out)`
(`TiffEncoder.java:129`) is what puts the samples on disk, and it is also the whole of
`FileSaver.saveAsRaw` and `saveAsLut`. Fourteen methods, five pixel formats, and the only
decision any of them makes is byte order.

**Nothing here rounds, scales or clips.** That is worth saying because it is the one
place in this port where the answer is a memory layout rather than an arithmetic rule:
32-bit float goes out as `Float.floatToRawIntBits` (`:166`), so a NaN keeps its payload
and a negative zero keeps its sign bit. `docs/wayfinder/tiff-writer-reference.tsv`'s
`g32` specimen puts NaN, +Infinity, -Infinity and -0.0 at pixels 0..3 for exactly that
reason — four values no arithmetic comparison can distinguish and four bit patterns the
byte-for-byte column can.

WHAT THE CHUNK LOOP IS FOR, AND WHY IT IS TRANSCRIBED
=====================================================
Every one of these methods writes in chunks of `getCount(size)` bytes rather than in one
call, and the chunking **cannot change the file**. What it changes is how often
`IJ.showProgress` fires. So it is transcribed for the progress and not for the bytes, and
`getCount`'s three clamps are all real: a floor of 65536, a ceiling of the image size,
and `(count/4)*4` so a chunk never splits a float. Its `imageSize<4L` arm returns the
whole image, which is what the reference's `tiny` (1x1) and `three` (3x1) specimens
reach.

`showProgressBar` starts true and `write` turns it **off** for anything under 25 MB
(`:277-278`), so no specimen in the reference shows a progress bar at all. The per-slice
`IJ.showStatus("Writing: i/n")` and `IJ.showProgress((i+1)/n)` in the four `*Stack`
methods are a different thing and **are** reachable — they fire on a three-slice stack —
which is why they are here rather than dropped as decoration. #86 used exactly that pair
as the witness that a single image had taken the stack path.

FIVE FORMATS, AND `RGB` IS THE ONE THAT IGNORES BYTE ORDER
==========================================================
`writeRGBImage` (`:223-242`) unpacks each `0xAARRGGBB` int into R, G, B in that order
with no `intelByteOrder` branch, because TIFF's `PhotometricInterpretation = 2` fixes the
sample order in the file. Every other format has two arms. So a little-endian and a
big-endian save of an RGB image differ **only in the header**, which the reference's two
`rgb` rows show at the same 271 bytes.

`writeRGB48Image` (`:111-151`) is the odd one: it is the only method with no stack arm
and no chunking, it interleaves three separate `short[]` planes a row at a time, and it
is reached only for a 3-channel 16-bit composite whose first slice is labelled `Red`
(`ImagePlus.java:2420-2422`). `TiffEncoder` has already divided `fi.nImages` by 3 by the
time it runs, so `write`'s stack tests are false and the single arm is the only one.

THE FOUR VIRTUAL-STACK ARMS ARE REFUSED BY NAME
===============================================
`write8BitVirtualStack` and its three siblings pull each slice through
`VirtualStack.getProcessor(i)` and flip it vertically when `fi.fileName` is the literal
`"FlipTheseImages"` (`:47`, an Analyze-format hook `FileSaver.saveAsRawStack` sets at
`:538`). PyFiji's nearest thing is `image_plus.FilePlanes`, and mapping it here without
`FileSaver.saveAsTiffStack`'s two other virtual-stack branches — the refusal to save in
place (`:191-196`) and the different slice-label loop (`:197-207`) — would be a writer
that could quietly overwrite the file it was reading from. So `fi.virtual_stack` is
refused, by name, at the one place it would be read.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import file_info as fi_mod
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `ImageWriter.write:277` — `fi.width*fi.height*fi.getBytesPerPixel()<26214400`.
#: 25 MiB, and the comparison is on **one image**, not the stack, so a 100-slice
#: stack of small planes never shows the bar either.
PROGRESS_BAR_THRESHOLD = 26214400


def get_count(image_size: int, saving_stack: bool) -> int:
    """ImageWriter.getCount, ImageWriter.java:188-199.

        if (savingStack || imageSize<4L) return (int)imageSize;
        int count = (int)(imageSize/50L);
        if (count<65536) count = 65536;
        if (count>imageSize) count = (int)imageSize;
        count = (count/4)*4;

    Four rules and each one is load-bearing for a different reason. `savingStack`
    collapses the chunking because `write8BitStack` has already turned the bar off and is
    reporting per slice instead. `imageSize<4` is the arm a 1x1 or 3x1 image takes, and
    without it the `(count/4)*4` below would round a three-byte image down to **zero**
    and the write loop would never terminate. The 65536 floor is what makes the bar move
    in perceptible steps rather than 50 times over. And the `*4` alignment stops a chunk
    splitting a float or a 16-bit sample across two writes — which matters here only
    because the per-chunk conversion below reads whole samples.

    `IJ.debugMode`'s log line (`:197`) is dropped: PyFiji has no `debugMode`, and it
    reports the same three numbers this function's arguments and result already carry.
    """
    if saving_stack or image_size < 4:                          # :189-190
        return int(image_size)
    count = image_size // 50                                     # :191
    if count < 65536:                                            # :192-193
        count = 65536
    if count > image_size:                                       # :194-195
        count = int(image_size)
    return (count // 4) * 4                                      # :196


def _chunks(total: int, count: int):
    """The `while (bytesWritten<size)` loop every writer shares, as a generator.

    ij1 spells it out five times with `if ((bytesWritten + count)>size) count = size -
    bytesWritten` in each; the shape is identical in all five and the difference between
    them is what happens to the bytes. Yielding `(offset, length)` puts that shape in one
    place without flattening the five conversions into one, which is the split
    `blitter.py` made for the same reason.

    A `count` of zero would spin forever, which is why `get_count`'s `imageSize<4` arm is
    not optional; `total == 0` yields nothing, matching a zero-area image's no-op.
    """
    written = 0
    while written < total:
        n = min(count, total - written)
        yield written, n
        written += n


class _Progress:
    """`showProgressBar`, `savingStack` and the `showProgress` wrapper, `:9-19`.

    Two mutable flags on the writer that four of the methods turn off and one turns on,
    so they travel together rather than as arguments threaded through nine calls.
    `savingStack` is set by `write8BitStack` alone (`:37`) and cleared at the very end of
    `write` (`:319`) — **not** by the other three stack methods, which is ij1's and is
    visible: a 16-bit stack's `write16BitImage` calls `get_count` with `savingStack`
    false and so chunks each slice, where an 8-bit stack's does not.
    """

    def __init__(self):
        self.show_progress_bar = True                            # :9
        self.saving_stack = False                                # :10

    def report(self, progress):
        """`:16-19` — the guard is the flag, not the value."""
        if self.show_progress_bar:
            IJ.show_progress(progress)


# ---------------------------------------------------------------------------
# the five formats
# ---------------------------------------------------------------------------
def _write_8bit_image(out, pixels, fi, prog):
    """ImageWriter.write8BitImage, ImageWriter.java:21-33 — the bytes, verbatim."""
    flat = np.ascontiguousarray(pixels, dtype=np.uint8).reshape(-1)
    size = fi.width * fi.height
    count = get_count(size, prog.saving_stack)
    for off, n in _chunks(size, count):
        out.write(flat[off:off + n].tobytes())
        prog.report((off + n) / size)


def _write_16bit_image(out, pixels, fi, prog):
    """ImageWriter.write16BitImage, ImageWriter.java:58-87.

    `size` is `2L*width*height` — **bytes, not samples** — and `j = bytesWritten/2` is
    how the loop turns a byte offset back into a sample index. The two arms differ only
    in which end of the `short` goes first, which is `dtype`'s job here.
    """
    flat = np.ascontiguousarray(pixels, dtype=np.uint16).reshape(-1)
    dtype = "<u2" if fi.intel_byte_order else ">u2"              # :69-82
    size = 2 * fi.width * fi.height
    count = get_count(size, prog.saving_stack)
    for off, n in _chunks(size, count):
        out.write(flat[off // 2:(off + n) // 2].astype(dtype).tobytes())
        prog.report((off + n) / size)


def _write_float_image(out, pixels, fi, prog):
    """ImageWriter.writeFloatImage, ImageWriter.java:153-186.

    `Float.floatToRawIntBits` (`:166`) and not `floatToIntBits`: **raw** keeps a NaN's
    payload rather than collapsing it to the canonical quiet NaN. numpy's float32 view
    does the same, so the transcription is the dtype and the finding is that there was a
    choice — see the module docstring's `g32` specimen.
    """
    flat = np.ascontiguousarray(pixels, dtype=np.float32).reshape(-1)
    dtype = "<f4" if fi.intel_byte_order else ">f4"              # :164-181
    size = 4 * fi.width * fi.height
    count = get_count(size, prog.saving_stack)
    for off, n in _chunks(size, count):
        out.write(flat[off // 4:(off + n) // 4].astype(dtype).tobytes())
        prog.report((off + n) / size)


def _write_rgb_image(out, pixels, fi, prog):
    """ImageWriter.writeRGBImage, ImageWriter.java:223-242.

    Three bytes per pixel, R then G then B, and **no byte-order branch** — see the module
    docstring. `count = fi.width*24` is eight rows' worth of bytes and is *not* passed
    through `getCount`, so this is the one format whose chunk size ignores both the 65536
    floor and `savingStack`; a one-pixel RGB image writes in one 24-byte-capped chunk
    that the `size` clamp cuts to 3.
    """
    flat = np.ascontiguousarray(pixels, dtype=np.uint32).reshape(-1)
    size = 3 * fi.width * fi.height
    count = fi.width * 24                                        # :226
    for off, n in _chunks(size, count):
        j0, j1 = off // 3, (off + n) // 3
        block = flat[j0:j1]
        rgb = np.stack([(block >> 16) & 255, (block >> 8) & 255, block & 255],
                       axis=1).astype(np.uint8)                  # :233-235
        out.write(rgb.reshape(-1).tobytes())
        prog.report((off + n) / size)


def _write_rgb48_image(out, planes, fi, prog):
    """ImageWriter.writeRGB48Image, ImageWriter.java:111-151.

    Three `short[]` planes interleaved a **row** at a time — `count = fi.width*6` and one
    `out.write` per line, with no chunk loop and no progress at all. The byte-order arms
    are the same two as 16-bit's, applied per sample rather than per plane.

    `int size = fi.width*fi.height` at `:115` is **dead**: nothing reads it. Transcribed
    as this comment rather than as an unused local, because the row loop below is what
    bounds the write.
    """
    r, g, b = (np.ascontiguousarray(p, dtype=np.uint16).reshape(fi.height, fi.width)
               for p in planes[:3])
    dtype = "<u2" if fi.intel_byte_order else ">u2"              # :122-148
    for line in range(fi.height):
        row = np.stack([r[line], g[line], b[line]], axis=1)      # :123-133
        out.write(row.reshape(-1).astype(dtype).tobytes())


#: The per-format single-image writers, keyed by the `FileInfo` type they serve.
#: `write`'s `switch` (`:279-318`) groups GRAY8 with COLOR8 and GRAY16_SIGNED with
#: GRAY16_UNSIGNED, which is why the map has five entries for four functions plus
#: RGB48's.
_SINGLE = {
    fi_mod.GRAY8: _write_8bit_image,
    fi_mod.COLOR8: _write_8bit_image,
    fi_mod.GRAY16_SIGNED: _write_16bit_image,
    fi_mod.GRAY16_UNSIGNED: _write_16bit_image,
    fi_mod.GRAY32_FLOAT: _write_float_image,
    fi_mod.RGB: _write_rgb_image,
}


def write(out, fi) -> None:
    """ImageWriter.write(OutputStream), ImageWriter.java:272-320.

        if (fi.pixels==null && fi.virtualStack==null)
            throw new IOException("ImageWriter: fi.pixels==null");
        if (fi.nImages>1 && fi.virtualStack==null && !(fi.pixels instanceof Object[]))
            throw new IOException("ImageWriter: fi.pixels not a stack");
        if (fi.width*fi.height*fi.getBytesPerPixel()<26214400)
            showProgressBar = false;

    Both guards are transcribed as `OSError`, which is what Python's `IOException` is:
    `FileSaver` catches `IOException` around the whole encode-and-write
    (`FileSaver.java:126`) and turns it into `IJ.error` plus a `false` return, so these
    two are inside that net and a caller sees the same failure a disk error gives.

    **The `default:` arm at `:317` writes nothing and does not complain.** So a
    `FileInfo` of any of the other fifteen file types produces a TIFF with a full header,
    a StripByteCount claiming pixels, and **no pixel data** — a truncated file ij1 will
    not reopen. That is ij1's behaviour and it is reachable from a plugin; PyFiji raises
    `NotTranscribed` there instead, because a silent short file is the one outcome a
    transcription should not reproduce quietly and no menu path can reach it. See ADR
    0018 on refusing rather than guessing.
    """
    if fi.pixels is None and fi.virtual_stack is None:            # :273-274
        raise OSError("ImageWriter: fi.pixels==null")
    if fi.virtual_stack is not None:
        raise NotTranscribed(
            "ImageWriter's four write*VirtualStack arms (ImageWriter.java:45-56, "
            ":98-109, :210-221, :253-264) pull each slice through "
            "VirtualStack.getProcessor and honour FileSaver's \"FlipTheseImages\" hook; "
            "PyFiji has image_plus.FilePlanes but not FileSaver.saveAsTiffStack's "
            "save-in-place refusal (:191-196) or its separate slice-label loop "
            "(:197-207), and a writer missing the first of those could overwrite the "
            "file it is reading from")
    is_stack = fi.n_images > 1
    if is_stack and not isinstance(fi.pixels, (list, tuple)):     # :275-276
        raise OSError("ImageWriter: fi.pixels not a stack")
    prog = _Progress()
    if fi.width * fi.height * fi.bytes_per_pixel() < PROGRESS_BAR_THRESHOLD:
        prog.show_progress_bar = False                            # :277-278

    if fi.file_type == fi_mod.RGB48:                              # :298-300
        _write_rgb48_image(out, fi.pixels, fi, prog)
        return
    single = _SINGLE.get(fi.file_type)
    if single is None:                                            # :317, `default:`
        raise NotTranscribed(
            f"ImageWriter.write has no arm for file type {fi.file_type} — ij1's "
            "`default:` at ImageWriter.java:317 falls through and writes NO pixels, "
            "leaving a header whose StripByteCount promises data that is not there. "
            f"The six types it does write are {sorted(_SINGLE)} plus RGB48")
    if not is_stack:
        if isinstance(fi.pixels, (list, tuple)):
            # **The single-image cast: `:287`'s `(byte[])fi.pixels` and its three siblings at
            # `:296`, `:307` and `:315`.** There is no guard above it for this direction —
            # `:275` tests only the *stack* case — so a `FileInfo` with `nImages == 1` over an
            # `Object[]` reaches the cast and ij1 throws `ClassCastException`, which
            # `FileSaver` does not catch (`:512` catches `IOException`).
            # `FileSaver.saveAsRaw:493` pins `fi.nImages = 1` as its first statement and is
            # public, so a caller who hands it a stack reaches exactly this: the file is
            # created and left **empty**, measured as
            # `docs/wayfinder/plain-writers-reference.tsv`'s `raw_st8_le`
            # ([#494](https://github.com/aseeber/PyFiji/issues/494)). Without this line numpy
            # concatenates the planes instead and writes the first `width*height` bytes of a
            # flattened stack — a plausible file where ij1 leaves a broken one, which is the
            # one outcome worse than the throw.
            #
            # **It sits here and not beside `:275-276`, which is where a first draft put it
            # and where `tiff_writer_survey`'s `rgb48` case found it.** RGB48 is the one arm
            # of the five with no `nImages` test at all: `:299` is
            # `writeRGB48Image(out, (Object[])fi.pixels)` unconditionally, so a single RGB48
            # image is *always* a list here and a guard one statement earlier refuses a file
            # ij1 writes. The cast is per-arm in ij1's switch and the guard has to be too.
            raise TypeError("ImageWriter: fi.pixels is a stack and fi.nImages is 1 — "
                            "ImageWriter.java:287's (byte[]) cast is a ClassCastException")
        single(out, fi.pixels, fi, prog)
        return

    # The four `write*Stack` methods, `:35-43`, `:89-96`, `:201-208`, `:244-251`. One
    # shape, and `savingStack` is set by the 8-bit one alone (`:36-37`) — see `_Progress`.
    prog.show_progress_bar = False                                # :36, :90, :202, :245
    if fi.file_type in (fi_mod.GRAY8, fi_mod.COLOR8):
        prog.saving_stack = True                                  # :37
    for i in range(fi.n_images):
        IJ.show_status(f"Writing: {i + 1}/{fi.n_images}")
        single(out, fi.pixels[i], fi, prog)
        IJ.show_progress((i + 1) / fi.n_images)
    prog.saving_stack = False                                     # :319
