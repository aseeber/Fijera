"""TRANSCRIPTION — ij/plugin/BMP_Writer.java, the whole class, 247 lines.

`File ▸ Save As ▸ BMP...` is `ij.plugin.filter.Writer` at the argument `bmp` ->
`FileSaver.saveAsBmp()` -> the chooser [#482](https://github.com/aseeber/PyFiji/issues/482)
built -> `saveAsBmp(path)`, one line: `IJ.runPlugIn(imp, "ij.plugin.BMP_Writer", path)`
(`FileSaver.java:407`). Findings: `docs/wayfinder/plain-writers-rows.md`
([#494](https://github.com/aseeber/PyFiji/issues/494)).

TWO DEPTHS AND THE SECOND ONE CARRIES A PALETTE
===============================================
`writeImage:64-71` forks once: 24-bit stays 24-bit, and **everything else becomes 8-bit with
a palette**, including 16- and 32-bit images, which go through `convertToByte(true)` at `:132`
and are therefore scaled by the **current display range**. `biClrUsed` is the palette's own
size and `bfOffBits` grows by four bytes an entry (`:69-70`), so the header's data offset is
a function of the LUT and not of the format.

THE FILE IS WRITTEN THROUGH TWO STREAMS AND THE ORDER IS LOAD-BEARING
====================================================================
`saveBitmap:84-90` opens a `FileOutputStream` **and** a `BufferedOutputStream` over it, and
then `save:100-107` writes the two headers to the *unbuffered* one (`:191-197`, `:207-217`)
and the palette and the pixels to the *buffered* one (`:115-118`, `:174-180`). That works only
because the unbuffered writes all happen first: a class that wrote one header after any
buffered byte would interleave them wrongly on flush. Transcribed as a single ordered stream,
with this paragraph as the reason it is safe to.

`convertImage` IS CALLED FOR ITS SIDE EFFECTS AND ONE OF THEM IS THE FILE SIZE
=============================================================================
`save:101` calls it before either header, and what it leaves behind is `biWidth`, `biHeight`
and `padWidth` — and `bfSize = bfOffBits + padWidth*biHeight` (`:193`) is read out of the
last of those. Its return value is `true` and nobody looks at it.

The pad is computed **twice**, identically, at `:136-140` and `:158-162`, and the two
`// <==== Bug correction` comments are ij1's own: `4 - (n % 4)` is 4 when `n` is a multiple of
4, and the correction is what turns that back into 0. A 7-pixel-wide image pads 3 bytes at 24
bits and 1 byte at 8, which is why the reference's specimens are 7 wide.

`biSizeImage` IS ZERO AND THE ROWS ARE BOTTOM-UP
================================================
`:33` leaves `biSizeImage` at 0 and nothing sets it — legal for an uncompressed bitmap and
what every reader falls back to `bfSize` for. And `:165`'s `for(int row = biHeight; row>0; row--)`
with `(row-1)*biWidth + col` is the format's own bottom-up scan order, so the first bytes in
the file are the **last** row of the image.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_processor, lut as lut_mod
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.save_dialog import SaveDialog

#: `:14-15` — the two fixed header sizes, and `bfOffBits` starts as their sum (`:23`).
BITMAPFILEHEADER_SIZE = 14
BITMAPINFOHEADER_SIZE = 40


def _word(value: int) -> bytes:
    """BMP_Writer.intToWord, BMP_Writer.java:226-231 — two bytes, little end first."""
    return bytes(((value & 0xFF), ((value >> 8) & 0xFF)))


def _dword(value: int) -> bytes:
    """BMP_Writer.intToDWord, BMP_Writer.java:239-245 — four bytes, little end first."""
    return bytes(((value & 0xFF), ((value >> 8) & 0xFF),
                  ((value >> 16) & 0xFF), ((value >> 24) & 0xFF)))


def run(imp, path=None) -> None:
    """BMP_Writer.run(String), BMP_Writer.java:46-61.

    `imp` stands in for `WindowManager.getCurrentImage()` at `:48`, which `FileSaver` supplies
    through `IJ.runPlugIn(imp, ...)`'s temporary current image (`IJ.java:186-195`) — note that
    this class reads the *window manager* where `PNM_Writer` and `FITS_Writer` read
    `IJ.getImage()`, which is the same slot with a different `null` story.

    `:47` and `:59` bracket the whole run with `IJ.showProgress(0)` and `(1)`, and `:60`
    clears the status bar this class never wrote to.

    **The `catch (Exception e)` at `:53-58` is not transcribed**, for the reason
    `pnm_writer.run` gives: it turns a disk error into an `IJ.error` and a return, and
    `saveAsBmp` reports `true` regardless (`FileSaver.java:409`). An `OSError` out of the
    `with` is the same file on disk and a failure a caller can see.
    """
    IJ.show_progress(0)                                            # :47
    _write_image(imp, path)                                        # :52
    IJ.show_progress(1)                                            # :59
    IJ.show_status("")                                             # :60


def _write_image(imp, path):
    """BMP_Writer.writeImage, BMP_Writer.java:63-81.

    The palette is read **here**, before the chooser, because `biClrUsed` is part of the
    dialog's own title: `"Save as " + biBitCount + " bit BMP"` (`:73`) names the depth this
    method just decided. `imp.startTiming()` at `:79` is not transcribed — `file_saver.get_path`
    names the same absence for the same reason, that PyFiji has no `ImagePlus.startTiming` and
    the only reader is an `IJ.showTime` no caller here makes.
    """
    palette = None
    if imp.bit_depth() == 24:                                      # :64-65
        bit_count = 24
        clr_used = 0
        off_bits = BITMAPFILEHEADER_SIZE + BITMAPINFOHEADER_SIZE   # :23
    else:
        bit_count = 8                                              # :67
        palette = lut_mod.create_lut(imp)                          # :68
        clr_used = lut_mod.map_size(palette)                       # :69
        off_bits = BITMAPFILEHEADER_SIZE + BITMAPINFOHEADER_SIZE + clr_used * 4   # :70

    if path is None or path == "":                                 # :72
        prompt = f"Save as {bit_count} bit BMP"                    # :73
        sd = SaveDialog(prompt, imp.title, ".bmp")                 # :74
        if sd.get_file_name() is None:                             # :75-76
            return
        path = sd.get_directory() + sd.get_file_name()             # :77

    _save_bitmap(imp, path, imp.width, imp.height,                 # :80
                 bit_count, clr_used, off_bits, palette)


def _save_bitmap(imp, path, width, height, bit_count, clr_used, off_bits, palette):
    """BMP_Writer.saveBitmap + save + the four writers, BMP_Writer.java:84-218.

    Collapsed into one function because ij1's split is across two streams over one file and
    the order is the only thing holding it together — see the module docstring. Each of ij1's
    five methods is one block below, in the order `save:100-107` calls them.
    """
    # -- convertImage, `:127-143`. Called first, for `padWidth`.
    plane = imp.processor()
    if bit_count == 24:                                            # :129-130
        samples = np.ascontiguousarray(plane.pixels, dtype=np.uint32)
    else:                                                          # :131-132
        samples = np.ascontiguousarray(
            image_processor.convert_to_byte(plane, True).pixels, dtype=np.uint8)
    pad = 4 - ((width * 3) % 4) if bit_count == 24 else 4 - (width % 4)   # :135-138
    if pad == 4:                                                   # :139-140
        pad = 0
    pad_width = width * (3 if bit_count == 24 else 1) + pad        # :141

    with open(path, "wb") as out:
        # -- writeBitmapFileHeader, `:190-198`
        out.write(b"BM")                                           # :19, :191
        out.write(_dword(off_bits + pad_width * height))           # :193-194, bfSize
        out.write(_word(0))                                        # :195, bfReserved1
        out.write(_word(0))                                        # :196, bfReserved2
        out.write(_dword(off_bits))                                # :197

        # -- writeBitmapInfoHeader, `:206-218`. Eleven fields, and four of them are zero
        # because nothing in this class ever sets them: biCompression, biSizeImage and the
        # two pixels-per-metre resolutions (`:32-35`).
        out.write(_dword(BITMAPINFOHEADER_SIZE))                   # :207
        out.write(_dword(width))                                   # :208
        out.write(_dword(height))                                  # :209
        out.write(_word(1))                                        # :210, biPlanes
        out.write(_word(bit_count))                                # :211
        out.write(_dword(0))                                       # :212, biCompression
        out.write(_dword(0))                                       # :213, biSizeImage
        out.write(_dword(0))                                       # :214, biXPelsPerMeter
        out.write(_dword(0))                                       # :215, biYPelsPerMeter
        out.write(_dword(clr_used))                                # :216
        out.write(_dword(0))                                       # :217, biClrImportant

        # -- writeBitmapPalette, `:109-120`. **B, G, R, 0** — the order the format wants and
        # the reverse of the one `FileSaver.saveAsLut` writes the same three arrays in.
        if bit_count == 8:                                         # :104-105
            entries = lut_mod.palette_bytes(palette)
            quads = np.zeros((len(entries), 4), dtype=np.uint8)
            quads[:, 0] = entries[:, 2]                            # :115, blue
            quads[:, 1] = entries[:, 1]                            # :116, green
            quads[:, 2] = entries[:, 0]                            # :117, red
            out.write(quads.reshape(-1).tobytes())                 # :118, the 0x00

        # -- writeBitmap, `:152-183`. Bottom-up, `pad` zero bytes after each row.
        rows = samples[::-1]                                       # :165, `row = biHeight..1`
        if bit_count == 24:
            flat = rows.reshape(-1)
            body = np.stack([flat & 255, (flat >> 8) & 255, (flat >> 16) & 255],
                            axis=1).astype(np.uint8)               # :171-173, B G R
            body = body.reshape(height, width * 3)
        else:
            body = rows                                            # :176
        if pad:                                                    # :179-180
            body = np.concatenate(
                [body, np.zeros((height, pad), dtype=np.uint8)], axis=1)
        out.write(np.ascontiguousarray(body, dtype=np.uint8).reshape(-1).tobytes())
        # `:166-167`'s `if (row%20==0) IJ.showProgress(...)` counts **down** from biHeight, so
        # it fires for every twentieth row and never for the last one.
        for row in range(height, 0, -1):
            if row % 20 == 0:
                IJ.show_progress((height - row) / height)
