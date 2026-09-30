"""TRANSCRIPTION — ij/plugin/PNM_Writer.java, the whole class, 107 lines.

`File ▸ Save As ▸ PGM...` is `ij.plugin.filter.Writer` at the argument `pgm` ->
`FileSaver.saveAsPgm()` -> the chooser [#482](https://github.com/aseeber/PyFiji/issues/482)
built -> `saveAsPgm(path)`, which is one line: `IJ.runPlugIn(imp, "ij.plugin.PNM_Writer", path)`
(`FileSaver.java:430`). Findings: `docs/wayfinder/plain-writers-rows.md`
([#494](https://github.com/aseeber/PyFiji/issues/494)).

ONE ROW, TWO FORMATS, AND THE DIALOG DISAGREES WITH BOTH
=======================================================
`P5` is a portable **gray**map and `P6` a portable **pix**map, chosen at `:63` off `isGray`;
the chooser one class up offers `.pnm` for a 24-bit image and `.pgm` otherwise
(`FileSaver.java:418`) while titling itself `PGM` either way, and *this* class, reached with
no path, offers the same two extensions under the title `PNM Writer` (`:47`). Three names for
two formats on one row.

THE FOUR ARMS ARE NOT FOUR BIT DEPTHS
=====================================
`:27-38` forks three ways and `:55-58` a fourth time:

  * **24-bit** — `P6`, three bytes a pixel, no conversion.
  * **16-bit** — `P5` through `save16BitImage`, big-endian shorts and a `maxval` that is not
    255. This arm never reaches the `convertToByte` below it.
  * **8-bit with an inverting LUT** — the processor is **duplicated and inverted** (`:30-33`),
    so the file holds what the screen showed rather than what the samples were, and the image
    is left alone. The only arm with a duplicate in it.
  * **everything else, 8-bit included** — `convertToByte(true)` at `:35`, which for an 8-bit
    image is a no-op and for a 32-bit one is a scale through the **current display range**.

`docs/wayfinder/plain-writers-reference.tsv` has a case on each: `pgm_rgb`, `pgm_g16`,
`pgm_g8inv` (77 bytes that differ from `pgm_g8`'s 77 in every sample) and `pgm_g32`.

`save16BitImage` MOVES THE IMAGE IT IS SAVING
=============================================
`:92` is `ip.resetMinAndMax()` on `img.getProcessor()` itself — not on a copy, because the
16-bit arm is the one that never replaced `ip`. So `File ▸ Save As ▸ PGM...` on a 16-bit image
whose display range had been narrowed **widens it back to the data range**, and the file's
`maxval` is the data maximum rather than the displayed one. Measured: the reference's
`pgm_g16disp` specimen is set to `1000..2000` before the save and reads `0.0..61200.0` after
it, with `61200` in the header. Transcribed, because a row that silently changes its image is
a row a user can see change.

`max<256 -> 256` (`:94`) is the other half of that header, and it is a floor rather than a
clamp: a 16-bit image whose samples are all under 256 still writes `255`-era `maxval` 256, so
the file is two bytes a sample and says so.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import image_processor
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.save_dialog import SaveDialog

#: `:64` and `:97` — the same comment line in both arms, and it is the only thing in the file
#: that names the writer. A reader looking for provenance finds this and not a version.
COMMENT = "# Written by ImageJ PNM Writer"


def _default_name(title: str) -> str:
    """`:39-45` — the chooser's default name, and the loop is not `lastIndexOf('.')`.

        for (int i=2;i<5;i++)
            if (length>i+1 && title.charAt(length-i)=='.') {title=title.substring(0,length-i); break;}

    It looks for a dot **2, 3 or 4 characters from the end**, so it strips `.tif` and `.gif`
    and `.b` is too short to look at — `length>i+1` wants at least two characters before the
    dot. A title of `a.tif` is 5 and `i=4` needs `5>5`, so it keeps its extension; `ab.tif`
    loses it. Reached only when this class opens its own chooser, which the menu row never
    does: `FileSaver.saveAsPgm` always arrives with a path.
    """
    length = len(title)
    for i in (2, 3, 4):                                            # :41
        if length > i + 1 and title[length - i] == ".":            # :42
            return title[:length - i]                              # :43-44
    return title


def run(imp, path=None) -> None:
    """PNM_Writer.run(String), PNM_Writer.java:22-89.

    `imp` stands in for `IJ.getImage()` at `:23`, which `FileSaver` supplies through
    `IJ.runPlugIn(imp, ...)`'s temporary current image (`IJ.java:186-195`). PyFiji has no
    `runPlugIn` and no temp-current-image slot, so the argument is the transcription of both.

    **`IJ.handleException` at `:86` is not transcribed and nothing is lost.** ij1 catches
    `IOException` around the whole write and turns it into a stack trace in the Log window
    plus a *silent return*: the row reports success either way, because `saveAsPgm` returns
    `true` unconditionally (`FileSaver.java:432`). Python's `OSError` propagates out of the
    `with` instead, which is the same file on disk and a louder failure — recorded as a
    divergence in `docs/wayfinder/plain-writers-rows.md` rather than reproduced, because a
    writer that swallows a full disk is the one behaviour a transcription should not copy
    quietly.
    """
    plane = imp.processor()                                        # :26
    is_gray = False                                                # :24
    bit_depth = imp.bit_depth()
    if bit_depth == 24:                                            # :27-28
        extension = ".pnm"
    else:
        if bit_depth == 8 and imp.is_inverted_lut():               # :30
            # `:31`'s `ip.duplicate()` exists so that `:32`'s in-place `invert` cannot reach
            # the image's own samples. `image_processor.invert` returns a new `Plane`, so the
            # duplicate is already there and a copy here would be a second one.
            plane = image_processor.invert(plane)                  # :31-32
        if bit_depth != 16:                                        # :34
            plane = image_processor.convert_to_byte(plane, True)   # :35
        is_gray = True                                             # :36
        extension = ".pgm"                                         # :37

    if path is None or path == "":                                 # :46
        sd = SaveDialog("PNM Writer", _default_name(imp.title), extension)   # :47
        name = sd.get_file_name()                                  # :49
        if name is None:                                           # :50-51
            return
        path = sd.get_directory() + name                           # :52

    IJ.show_status(f"Writing PNM {path}...")                       # :54
    if bit_depth == 16:                                            # :55-58
        _save_16bit_image(imp, plane, path)
        return

    width, height = imp.width, imp.height                          # :62
    with open(path, "wb") as out:                                  # :60-61
        header = f"{'P5' if is_gray else 'P6'}\n{COMMENT}\n{width} {height}\n255\n"
        out.write(header.encode("ascii"))                          # :63-65
        if is_gray:                                                # :66-67
            out.write(np.ascontiguousarray(plane.pixels, dtype=np.uint8).tobytes())
        else:
            # `:69-82` — `proc.getPixel(i,j)` masked into three bytes, R then G then B, over
            # `pixels[3*(i + w*j) + k]`. That index is row-major and so is the loop, so the
            # interleave is the whole of it.
            flat = np.ascontiguousarray(plane.pixels, dtype=np.uint32).reshape(-1)
            rgb = np.stack([(flat >> 16) & 255, (flat >> 8) & 255, flat & 255],
                           axis=1).astype(np.uint8)                # :75-80
            out.write(rgb.reshape(-1).tobytes())                   # :82
    IJ.show_status("")                                             # :88


def _save_16bit_image(imp, plane, path) -> None:
    """PNM_Writer.save16BitImage, PNM_Writer.java:91-104.

    `ip.resetMinAndMax()` (`:92`) is on the image's own processor — see the module docstring.
    `(int)ip.getMax()` (`:93`) truncates toward zero, which for a 16-bit maximum is exact, and
    the `<256` floor at `:94` is what stops a dark image writing a `maxval` a reader would
    treat as one byte a sample.

    `output.writeShort(ip.get(i))` (`:99`) is **big-endian, always** — `DataOutputStream`'s
    contract and not a preference, so this is the one of the six formats that ignores
    `Prefs.intelByteOrder` by writing through a class that has no opinion to ignore.
    """
    imp.reset_min_and_max()                                        # :92
    maximum = int(imp.display_range()[1])                          # :93
    if maximum < 256:                                              # :94
        maximum = 256
    width, height = plane.width, plane.height                      # :97
    with open(path, "wb") as out:                                  # :96
        header = f"P5\n{COMMENT}\n{width} {height}\n{maximum}\n"
        out.write(header.encode("ascii"))                          # :97
        samples = np.ascontiguousarray(plane.pixels, dtype=np.uint16).reshape(-1)
        out.write(samples.astype(">u2").tobytes())                 # :98-99
