"""TRANSCRIPTION — ij/io/Opener.java, plus the header half of ij/io/FileOpener.java.

`Opener` is 1,400 lines that sniff **19** formats and defer in four named places
(#5). Two of them are transcribed: TIFF, which milestone 1 opens, and PGM, which
is milestone 2's and lives in `pgm_reader.py` because ij1 reaches it through
`IJ.runPlugIn("ij.plugin.PGM_Reader", path)` (`Opener.java:344-345`) rather than
through a method of its own.

WHICH PACKAGE READS THE BYTES, AND WHERE THE SEAM IS
====================================================

`tifffile`, decided by [#31] and recorded in ADR 0012, and the seam is: **tifffile
supplies the structure and the tags; this module transcribes what ij1 *does with*
them.** So `TiffDecoder`'s 881 lines of IFD walking are not reproduced, and
`FileOpener.setCalibration` is.

Two facts carried that choice, both measured against files Fiji itself wrote
(`docs/wayfinder/reader-packages.md`):

- tifffile recovers the **whole** ImageJ header, private tag 50839 included, and
  hands back `series[0].axes == "TZCYX"` — which is ADR 0007's canonical plane
  order exactly, not a coincidence worth relying on but a convenience worth noting.
- Pillow **cannot open** an ij1-written 16-bit TIFF that carries an inverting LUT.
  `ImagePlus.getFileInfo` sets `fi.whiteIsZero = isInvertedLut()`
  (`ImagePlus.java:2387`), `TiffEncoder` then writes `photometric=0`
  (`TiffEncoder.java:43`), and Pillow's `OPEN_INFO` has no 16-bit MINISWHITE
  entry — so it raises `UnidentifiedImageError` on a file Fiji saved.

**`tifffile.imread()` is not used, and that is deliberate.** It returns *series 0
only*, silently — one plane of the milestone fixture's two, because each page
carries its own `ImageDescription` shape and tifffile therefore sees two series
(#5 found the hazard, #28 fired it on the team's own file). Reading `pages` is
what agrees with ij1, which has no notion of a series at all.

THE DESCRIPTION IS A PROPERTIES DOCUMENT, AND TIFFFILE DOES NOT UNESCAPE IT
==========================================================================

`decodeDescriptionString` parses the header with **`Properties.load`**
(`FileOpener.java:613`), and `FileSaver.appendEscapedLine` writes every character
outside `0x20..0x7e` as a `\\uXXXX` escape. `Calibration.sanitizeUnit` turns
`"um"` into `"µm"`, so a micron image — the commonest unit in microscopy — is
stored as::

    unit=\\u00B5m

tifffile splits the description on `=` itself and does no unescaping, so its
`imagej_metadata["unit"]` is the seven literal characters. Measured on a file Fiji
wrote: `docs/wayfinder/tiff-specimens/micron.tif`. So the description goes through
**`prefs.parse_properties`** — ADR 0011's parser, which exists because
`IJ_Prefs.txt` is a Properties file too — and only the *binary* metadata (Labels,
Ranges, LUTs, ROI, Overlays, Info) is taken from `imagej_metadata`, where there is
no escaping to get wrong.

That divergence is the reason the seam's test asserts tifffile's parse against
Fiji's own read of the same file rather than trusting it.

THE DISPLAY RANGE ON OPEN IS TWO RULES, AND WHICH ONE APPLIES IS THE HEADER'S DOING
==================================================================================

For a multi-IFD 16-bit TIFF with **no** ImageJ header it is slice 1's extent,
unconditionally (`Opener.java:905-911`)::

    if (fi.fileType==FileInfo.GRAY16_UNSIGNED||...) {
        ImageProcessor ip = stack.getProcessor(1);
        ip.resetMinAndMax();
        stack.update(ip);
    }

But both of `Opener`'s stack paths then call `setCalibration`
(`Opener.java:915`, `FileOpener.java:299`), and that **overrides the range with the
header's `min=`/`max=`** when the file has them (`FileOpener.java:453-461`). So an
ij1-written TIFF reopens at the range it was saved with and a foreign one
autoscales. Measured both ways: the team's own fixture opens at `0..10870`, which
is its plane 1's extent, and `micron.tif` opens at `3..1700` where plane 1's extent
is `0..4095`.

`FileOpener.openStack` has a *third* rule — the whole stack's extent when slice 1
is uniform (`FileOpener.java:301-303`) — and it is reproduced here as
`set_stack_display_range`, gated exactly as ij1 gates it: after the header
override, and only when min still equals max.

ESCAPE ABANDONS THE OPEN, WHERE ELSEWHERE IT TRUNCATES
======================================================

`openTiffStack`'s read loop polls `IJ.escapePressed()` and on a hit beeps, clears
the progress bar and **`return null`** (`Opener.java:849-853`) — there is no image
at all, not a short one. `FolderOpener`'s loop beeps and **`break`s**
(`FolderOpener.java:376-377`), keeping every slice already read. Both are "Escape
cancels" and they are not the same behaviour, which is why #32 decided the cancel
per site rather than once; see `IJ.escape_pressed`.

NOT TRANSCRIBED
===============

The `OJJ` (`ObjectJ_`) plugin arm; Bio-Formats (`openUsingBioFormats`, out of scope per
ADR 0012); the density-calibration function (`cf`/`c0..c4`, which no file in evidence
carries); `order=zct` shuffling; `checkForCalibrationConflict`, whose dialog nothing here
wires up; and `Prefs.convertToMicrons`, whose two branches rewrite `cm` to `um` below a
threshold and cannot fire on any unit in evidence.

**Two reasons were struck from that list by #153, both of them mechanisms that had since
been built.** ~~*"which needs `Calibration.setFunction` to mean something"*~~ — `set_function`
landed six days after this paragraph was written, so the reason left standing is the one that
is still true: no file in evidence carries the coefficients. And ~~*"shows a `GenericDialog`
PyFiji has not got"*~~ — [#37](https://github.com/aseeber/PyFiji/issues/37) built it the day
before. That is the **fifth** copy of the same false sentence about `GenericDialog`; the other
four were in `animator.py`, `calibration.py`, `ui/stack_window.py` and
`tests/test_stack_window.py`, and `tools/claim_audit.py`'s row gate found those and not this
one, because *"shows"* is not a verb it reads. Naming a class as absent is a claim; naming it
as unwired is a fact about this file.

Two ij1 defects met on the way and deliberately **not** reproduced, each for a
stated reason rather than by omission:

- `Opener.types` is one name short of `Opener`'s own twenty constants, so
  `getFileFormat` calls an `.avi` "ojj" and throws on a `.raw`
  (`slice-quirks.tsv`, #28). Nothing in PyFiji calls `getFileFormat`, so
  reproducing it would mean shipping the defect *and* the dead API to hold it.
- A JPEG-compressed TIFF narrower than 500 px is read as **raw bytes**:
  `TiffDecoder` exempts compression 7 from its error to tolerate "Spot camera
  compressed thumbnails" (`TiffDecoder.java:437-443`) and leaves
  `fi.compression` at `COMPRESSION_NONE`. Fiji opens such a file and shows
  garbage, measured. The output is undefined rather than wrong-but-fixed — it is
  whatever the JPEG stream's bytes happen to be — so there is nothing to be
  faithful *to*; `refuse_compression` raises for compression 7 at every width.

ij1's `getFileType` has its own two comments swapped — `// Big-endian TIFF ("MM")`
sits above the `II` test (`Opener.java:1331-1345`). Read the bytes, not the labels.
"""
from __future__ import annotations

import io
import json
import math
import os
import pathlib
import struct
import sys
import threading
import xml.etree.ElementTree as ET
import xml.parsers.expat as _expat
import zipfile
import zlib
from dataclasses import dataclass, field
from functools import partial
from typing import Any

import numpy as np

from pyfiji.ij1 import open_dialog, prefs, roi_decoder, shortfall
from pyfiji.ij1.calibration import (
    EXP_RECOVERY,
    NONE as CALIBRATION_NONE,
    STRAIGHT_LINE,
    UNCALIBRATED_OD,
    sanitize_unit,
)
from pyfiji.ij1.file_info import FileInfo
from pyfiji.ij1.ij import IJ, get_directory
from pyfiji.ij1.image_plus import (
    BIT_DEPTH,
    COLOR_RGB,
    GRAY8,
    GRAY16,
    GRAY32,
    ArrayPlanes,
    ImagePlus,
)
from pyfiji.ij1.lut import SIZE as LUT_SIZE, Lut, inverting

# Opener.java:30-34, all twenty. Until #41 only the four PyFiji can *act* on were
# named and everything else collapsed to `UNKNOWN`, which made two different facts
# print the same: "ij1 has no reader for this either" and "ij1 opens this and
# PyFiji has not built it". `folder_opener` has to tell them apart — a file of the
# first kind is silently skipped by the import (`FolderOpener.java:288-289`) and
# one of the second is a missing reader that should say so — so the whole switch
# is here now. See `TYPE_NAMES` and `READER_TYPES`.
UNKNOWN = 0
TIFF = 1
DICOM = 2
FITS = 3
PGM = 4
JPEG = 5
GIF = 6
LUT = 7
BMP = 8
ZIP = 9
JAVA_OR_TEXT = 10
ROI = 11
TEXT = 12
PNG = 13
TIFF_AND_DICOM = 14
CUSTOM = 15
AVI = 16
OJJ = 17
TABLE = 18
RAW = 19

#: `Opener.types`, Opener.java:33-34 — **and it is one short**. Nineteen entries
#: for twenty constants: `AVI=16` has no name, so `types[16]` is `"ojj"` and every
#: type from `AVI` on reads back as its successor, with `types[19]` for `RAW` off
#: the end. ij1 only indexes it from a debug log (`Opener.java:332`), so the bug
#: never shows in normal use. Reproduced as ij1 wrote it, with the shift named,
#: because a corrected copy would silently disagree with any log a teammate pastes.
TYPE_NAMES = ("unknown", "tif", "dcm", "fits", "pgm", "jpg", "gif", "lut", "bmp",
              "zip", "java/txt", "roi", "txt", "png", "t&d", "custom", "ojj",
              "table", "raw")

#: The types `Opener.openImage`'s switch hands to a **reader** (`:333-386`), as
#: against the ones that fall through to `return null`. A file of a reader type
#: that PyFiji has not transcribed is a missing reader and raises; anything else
#: returns `None`, which is what the import treats as "skip this file".
#:
#: `JAVA_OR_TEXT` is in neither set on its own: `:372-376` opens it only when the
#: name ends `.txt` (`open_text_image`), and returns null otherwise. `TEXT` and `UNKNOWN`
#: route past Bio-Formats (out of scope per ADR 0012) to `_try_extra_readers`
#: (`HandleExtraFileTypes`, `:377-387`), and both come back null for the fixture folder's
#: two sidecars — measured, `docs/wayfinder/import-sequence.tsv`'s `no filter` row.
READER_TYPES = frozenset({TIFF, DICOM, TIFF_AND_DICOM, FITS, PGM, JPEG, GIF, PNG,
                          BMP, ZIP, AVI})

#: Subset of `READER_TYPES` wired in `open_image`. Historically started with `TIFF` and
#: `PGM` (ADR 0012); `TIFF_AND_DICOM` routes to `dicom.open_dicom` (`Opener.java:338-340`),
#: not `open_tiff`, because ij1 dispatches both `DICOM` and `TIFF_AND_DICOM` to `DICOM`.
#:
#: `ZIP` joined them in #49 and it is a **conditional** member, which `TIFF` and `PGM`
#: are not: `open_zip` opens an archive holding a `.tif` and refuses one holding a
#: `.dcm` or a `.roi`. That is ij1's own shape — `openZip` is one method with four
#: arms — so the set stays a set of `getFileType` answers and the arm that has no
#: reader raises from inside, where it can name which entry it refused.
#:
#: **`JPEG` and `PNG` joined in #57 and are conditional in the same way**, which is worth
#: separating from the sixteen `File ▸ Open Samples` rows that ticket was about: a member
#: here is reached by `open_temp_image`, i.e. by `File ▸ Import ▸ Image Sequence...`, so a
#: folder of JPEGs now imports where it used to refuse by name. What each of the two
#: refuses from inside is in `awt_image`'s docstring — a CMYK JPEG, an interlaced PNG, a
#: colour-type/bit-depth pair no specimen measured.
#:
#: **`GIF`, `BMP`, and `FITS` joined later**, routing to `_open_gif`, `_open_bmp`, and
#: `fits_reader.run` respectively (`Opener.java:355-365`).
#:
#: **`AVI` joined at [#643](https://github.com/aseeber/PyFiji/issues/643)** and it is the
#: fourth conditional member, refusing from inside for the five arms
#: `avi_reader.ARM_GAPS` names — `imageio` (a PNG- or JPEG-compressed movie), `yuv`,
#: `avi2index`, `oversized` and `hyperstack`. What delayed it for six tickets after #637 built the
#: demuxer was not the reader: `case AVI:` is five statements and every one of them was
#: already transcribed, and the thing missing was a *reference for the five*, because
#: `avi-reader-reference.tsv` grades `makeStack` and not the `ImagePlus` `run:331-345`
#: builds on top of it. `docs/wayfinder/avi-reader-run.tsv` is that reference and
#: `tools/avi_reader_survey.py --compare-run` is what grades this door against it.
#: **`DICOM` and `TIFF_AND_DICOM` joined in B37-4**, completing all eleven `READER_TYPES`
#: via `dicom.open_dicom` (`Opener.java:338-340`).
TRANSCRIBED_TYPES = frozenset({TIFF, DICOM, TIFF_AND_DICOM, FITS, PGM, ZIP, JPEG, GIF, BMP, PNG, AVI})

#: CompositeImage.java:20-22 — the three display modes `mode=` can name.
COMPOSITE = 1
COLOR = 2
GRAYSCALE = 3
MODES = {"composite": COMPOSITE, "color": COLOR, "grayscale": GRAYSCALE,
         "gray": GRAYSCALE}


class NotTranscribed(shortfall.NotTranscribed):
    """A file PyFiji could read but has not been taught to.

    Distinct from a malformed file: the caller asked for something real.

    **A subclass rather than a namesake, as of #41.** It used to be an independent
    `NotImplementedError` "named after `image_converter.NotTranscribed`, which draws
    the same line" — and `Executer.run` catches *that* class by name to report a
    PyFiji shortfall in words rather than as an ij1 exception report
    (`executer.py:142,182`). Two unrelated classes with one name meant only one of
    them got that treatment, which cost nothing while nothing reachable from a
    command raised this one. `Image Sequence...` does: a folder holding a JPEG now
    raises from `open_temp_image` inside a running command. So the inheritance is
    what makes the message land where it was always meant to.
    """


class CompressionNotAvailable(NotTranscribed):
    """A compression ij1 decodes and tifffile cannot without `imagecodecs`.

    One member in practice: LZW. See `refuse_compression`.
    """


# --------------------------------------------------------------------------
# Which compressions this reader can honour
# --------------------------------------------------------------------------
# `ImageReader.uncompress` (`ImageReader.java:946-952`) dispatches on five
# constants and nothing else, so ij1's codec set is closed and four entries long.
# tifffile covers three of them with no help: Deflate through stdlib `zlib`,
# PackBits in pure Python, and uncompressed trivially — measured with and without
# a horizontal predictor by `tools/tiff_compressed.py`. The fourth, LZW, goes through
# Pillow's bundled libtiff when `imagecodecs` is absent (the same tool measured it exact).
#
# The values are TIFF tag 259's, not `FileInfo`'s: this dispatches on what is in
# the file, where ij1 dispatches on what `TiffDecoder` mapped it to.
TIFF_NONE = 1
TIFF_JPEG_OLD = 6
TIFF_JPEG = 7
TIFF_LZW = 5
TIFF_DEFLATE_ADOBE = 8
TIFF_DEFLATE = 32946
TIFF_PACKBITS = 32773

#: Decoded here with no optional dependency at all (Pillow's bundled libtiff
#: decodes LZW when `imagecodecs` is absent; `ImageReader.java:948-949`).
COMPRESSION_SUPPORTED = frozenset({TIFF_NONE, TIFF_PACKBITS, TIFF_LZW,
                                   TIFF_DEFLATE, TIFF_DEFLATE_ADOBE})
#: Decoded by ij1, and by tifffile only with `imagecodecs` — `pyfiji[codecs]`.
#: Empty since Pillow (baseline since #57) decodes `TIFF_LZW`.
COMPRESSION_NEEDS_CODECS = frozenset()


def refuse_compression(code: int, page: int) -> None:
    """Raise unless this page's compression is one PyFiji can honour.

    Three outcomes and each is a different sentence:

    - in `COMPRESSION_SUPPORTED`, return. LZW is there since brief P7: tifffile decodes it
      when `imagecodecs` is installed, and `read_tiff_planes` falls back to Pillow's
      bundled libtiff when it is not (`_decode_lzw_page`).
    - in `COMPRESSION_NEEDS_CODECS` (empty today): `CompressionNotAvailable`, naming
      `pyfiji[codecs]` — a gap stated as a gap, not a claim that the file is bad.
    - anything else, JPEG included: `NotTranscribed`. ij1 refuses these too
      (`TiffDecoder.java:437-443` errors with *"ImageJ cannot open TIFF files
      compressed in this fashion"*), and for JPEG that refusal is *stricter* than
      ij1's by one branch — see the module docstring on the sub-500 px exemption.

    Checked per page rather than per file, because a TIFF may mix them and the
    only page whose compression matters is one PyFiji is about to read.
    """
    if code in COMPRESSION_SUPPORTED:
        return
    if code in COMPRESSION_NEEDS_CODECS:
        raise CompressionNotAvailable(
            f"page {page} is LZW-compressed (TIFF compression {code}). ij1 reads "
            "it and tifffile cannot without `imagecodecs`: run "
            '`pip install "fijera[codecs]"` to install LZW codec support. '
            "ADR 0012")
    raise NotTranscribed(
        f"page {page} uses TIFF compression {code}, which ij1 does not read "
        "either (ImageReader.java:946-952 handles PackBits, LZW and Deflate "
        "only)")


def rgb48_channels(page_array, samples_per_pixel: int):
    """FileOpener.java:118-131 — three or four interleaved 16-bit samples become channels.

        Object[] pixelArray = (Object[])readPixels(fi);
        int nChannels = 3;
        ImageStack stack = new ImageStack(width, height);
        stack.addSlice("Red", pixelArray[0]);
        stack.addSlice("Green", pixelArray[1]);
        stack.addSlice("Blue", pixelArray[2]);
        if (fi.samplesPerPixel==4 && pixelArray.length==4) {
            stack.addSlice("Gray", pixelArray[3]);
            nChannels = 4;
        }
        imp = new ImagePlus(fi.fileName, stack);
        imp.setDimensions(nChannels, 1, 1);

    Returns `(planes, labels)`: a `(3, H, W)` or `(4, H, W)` uint16 array in channel order
    and the channel names ij1 hard-codes.
    """
    if samples_per_pixel == 4 and page_array.shape[-1] == 4:      # :126-129
        planes = np.stack([page_array[..., 0], page_array[..., 1],
                           page_array[..., 2], page_array[..., 3]])
        return planes, ["Red", "Green", "Blue", "Gray"]
    if samples_per_pixel not in (3, 4):
        raise ValueError(f"expected 3 or 4 samples per pixel, got {samples_per_pixel}")
    planes = np.stack([page_array[..., 0], page_array[..., 1], page_array[..., 2]])
    return planes, ["Red", "Green", "Blue"]                       # :123-125


# --------------------------------------------------------------------------
# FileInfo — six fields of forty, because `img.fi` is a measured cell
# --------------------------------------------------------------------------
#: `FileInfo.java:77-86` — the ten `fileFormat` values. Two are set here, and the
#: default matters as much as either: a `FileInfo` ij1 builds by hand rather than
#: through a decoder leaves this at `UNKNOWN`, which is how `File ▸ Revert` knows it
#: has nothing to revert to (`FolderOpener.java:382-384` sets it deliberately).
FORMAT_UNKNOWN = 0
FORMAT_TIFF = 2
#: `FileInfo.java:80` — `GIF_OR_JPG`, **one value for both**, set by `openJpegOrGif` at
#: `Opener.java:711`. Fifteen `File ▸ Open Samples` rows carry it and none can be told from
#: another by it, which is the point: ij1 records *how* the pixels arrived (a Toolkit
#: decode) rather than which of the two formats they arrived in.
FORMAT_GIF_OR_JPG = 3
#: `FileInfo.java:81` — `FITS`, set by `FitsDecoder.getInfo`.
FORMAT_FITS = 4
#: `FileInfo.java:82` — `BMP`, set by `BMPDecoder.getFileInfo`.
FORMAT_BMP = 5
#: `FileInfo.java:86` — `IMAGEIO`, set by `openUsingImageIO` at `:772`. One row.
FORMAT_IMAGEIO = 9
#: `FileInfo.java:83`. Set by `DicomDecoder.getFileInfo` at `:541` and then **overwritten**
#: by `openZip` at `:1071`, so no `File ▸ Open Samples` row can show it — the value only
#: survives on a `.dcm` opened directly. Named because `dicom` assigns it, not because
#: anything reads it back.
FORMAT_DICOM = 6
FORMAT_ZIP_ARCHIVE = 7

#: `FileInfo.java:11-74` — `fileType`, a **different numbering from `fileFormat`** and the
#: one that says what the *pixels* are rather than what container held them. Twenty-one
#: values, `GRAY8 = 0` through `GRAY10_UNSIGNED = 20`; the eight `_file_type` can return are
#: named here, each with the line its number is on.
#:
#: **Every number is read off the source, never inferred from the name**, which is
#: `CONTEXT.md`'s twenty-eighth caution and not a formality: `GRAY16_UNSIGNED` is **2** and
#: **1 is `GRAY16_SIGNED`**, so the obvious guess is off by one into a type that means
#: something else. This block had that exact defect until a review caught it, and the test
#: that should have caught it was comparing the module against itself — see
#: `test_the_file_type_upgrades_from_two_tags_in_ij1s_own_order`, which now asserts the
#: literals.
#:
#: **`RGB48` is the one any caller outside this module tests for.** It is 48-bit
#: interleaved RGB — three 16-bit samples per pixel — and it is the whole of
#: `URLOpener.java:42-43`'s condition. ij1 turns such a file into a three-slice 16-bit
#: stack (`FileOpener.java:116-137`) and then wraps it in a `CompositeImage`; ADR 0012's
#: reader has no branch for it, so `read_tiff_planes` refuses the file by name and
#: `url_opener`'s gate names it too. `RGB48_PLANAR` (17) shares ij1's arm and is
#: *"Import only"*, so no `File ▸ Open Samples` row can be one.
TYPE_GRAY8 = 0                  # FileInfo.java:11
TYPE_GRAY16_SIGNED = 1          # :15
TYPE_GRAY16_UNSIGNED = 2        # :18
TYPE_GRAY32_INT = 3             # :22
TYPE_GRAY32_FLOAT = 4           # :25
TYPE_RGB = 6                    # :31
TYPE_BITMAP = 8                 # :37
TYPE_GRAY12_UNSIGNED = 13       # :53
TYPE_RGB48 = 12                 # :50
TYPE_GRAY10_UNSIGNED = 20       # :74


# --------------------------------------------------------------------------
# `FileInfo` MOVED TO `ij1/file_info.py` IN #89, AND IS RE-EXPORTED HERE
# --------------------------------------------------------------------------
# It lived here with six fields and a docstring arguing that ij1's 40-field transport
# had no second end to serve, because tifffile is the decoder (ADR 0012) and what a
# reader's `FileInfo` has to do is **survive onto the `ImagePlus` and say where the
# image came from** — `getOriginalFileInfo()` is what `File ▸ Revert` re-reads and what
# #43's effect reference records as `img.fi`.
#
# `File ▸ Save As ▸ Tiff...` ([#89](https://github.com/aseeber/PyFiji/issues/89)) is the
# second end. `TiffEncoder` and `ImageWriter` read nothing but a `FileInfo`, so the full
# transport now has both ends and there is one class, in `ij1/file_info.py`, with the
# reader's fields unchanged. The name stays importable from here because every reader
# below and `ij1/dicom.py` cite `opener.FileInfo`.
#
# `TiffHeader` below is unaffected and still says "this is not `FileInfo`", which is
# still true: that is what a *decoder* hands `FileOpener`, and it has only one end.


# --------------------------------------------------------------------------
# The header
# --------------------------------------------------------------------------
@dataclass
class TiffHeader:
    """What this module needs off a TIFF, gathered in one place.

    **This is not `FileInfo`.** ij1's is the transport between `TiffDecoder` and
    `FileOpener`, carrying 40-odd fields two classes both understand; here the
    decoder is tifffile, so a transport has only one end to serve. What survives
    is the subset `setCalibration` and `CompositeImage` read, and the names are
    ij1's so a citation still resolves.
    """
    #: `Properties`-parsed `ImageDescription`, or `{}` — the ij1 header.
    props: dict[str, str] = field(default_factory=dict)
    #: The tag-270 string itself, unparsed, or `None` — `fi.description`
    #: (`TiffDecoder.java:207`). Kept beside `props` rather than instead of it because
    #: two callers ask different questions of it: `set_calibration` wants the parsed
    #: map, and the `CompositeImage` gate wants `indexOf("mode=")` over the text.
    description: str | None = None
    #: `fi.fileType` — see `TYPE_RGB48`. Set from SamplesPerPixel and BitsPerSample by
    #: `_file_type`, the two tags `TiffDecoder` derives it from.
    file_type: int = TYPE_GRAY8
    #: `fi.samplesPerPixel` (`FileInfo.java:130`). Read by `FileOpener.java:126`'s
    #: fourth `Gray` channel; see `rgb48_channels`.
    samples_per_pixel: int = 1
    #: TIFF PlanarConfiguration tag 284 (`1` chunky, `2` planar).
    planar_config: int = 1
    #: True when the description starts with "ImageJ", which is ij1's own test
    #: for whether it wrote the file (`TiffDecoder.java:203`).
    created_by_imagej: bool = False
    #: TiffDecoder.java:480-481 — ResolutionUnit 1 (NONE) sets a single space
    #: rather than leaving ij1's default "pixel". Two files, two different units,
    #: neither calibrated (#28).
    unit: str | None = None
    pixel_width: float = 1.0
    pixel_height: float = 1.0
    #: FileInfo's default, overridden by the description's `spacing`.
    pixel_depth: float = 1.0
    #: True where photometric is MINISWHITE, which is how ij1 stores an inverting
    #: LUT (`ImagePlus.java:2387` -> `TiffEncoder.java:43`).
    white_is_zero: bool = False
    #: The 256x3 palette from a ColorMap tag, or None.
    colormap: np.ndarray | None = None
    #: Private tag 50839's contents, straight off tifffile: no escaping applies.
    slice_labels: tuple[str | None, ...] = ()
    display_ranges: tuple[float, ...] = ()
    channel_luts: tuple[np.ndarray, ...] = ()
    info: str | None = None
    roi: bytes | None = None
    overlay: tuple[bytes, ...] = ()
    #: Raw OME-XML string when `tifffile.TiffFile.is_ome` is True, else `None`.
    ome_xml: str | None = None
    #: Resolved source coordinates for an explicitly requested OME slice.
    ome_plane: OmeTiffPlane | None = None

    def number(self, key: str) -> float | None:
        """FileOpener.getNumber, FileOpener.java:653-660 — this header's properties."""
        return number(self.props, key)

    def double(self, key: str) -> float:
        """FileOpener.getDouble, FileOpener.java:662-665."""
        return double(self.props, key)

    def boolean(self, key: str) -> bool:
        """FileOpener.getBoolean, FileOpener.java:667-670."""
        return boolean(self.props, key)


# --------------------------------------------------------------------------
# FileOpener's three property readers, FileOpener.java:653-671
# --------------------------------------------------------------------------
# **Module functions with the properties as an argument, which is ij1's own shape.**
# All three take `Properties props` explicitly (`getNumber(Properties, String)`) rather
# than reading a field, because `FileOpener` passes the map `decodeDescriptionString`
# returned and `FileInfoVirtualStack.getInt:164-166` passes one it was handed. ADR 0012
# gave this port two carriers for `setCalibration` — `TiffHeader` above and
# `file_info.FileInfo`, whose reader is `ij1/file_opener.py` — and these three are what
# both read with, so the parsing rules have one spelling.


def number(props, key: str) -> float | None:
    """FileOpener.getNumber, FileOpener.java:653-660 — None when unparseable.

    `Double.valueOf` on a `NumberFormatException` returns null, so a garbled
    `spacing=x` leaves the default rather than raising. Reproduced.
    """
    s = props.get(key)
    if s is None:
        return None
    try:
        return float(s)
    except ValueError:
        return None


def double(props, key: str) -> float:
    """FileOpener.getDouble — the same, with 0.0 for absent."""
    n = number(props, key)
    return 0.0 if n is None else n


def boolean(props, key: str) -> bool:
    """FileOpener.getBoolean, FileOpener.java:667-670.

        return s!=null&&s.equals("true")?true:false;

    `"True"` is false, as it is for every other ij1 boolean — see `prefs.parse_bool`.
    """
    return props.get(key) == "true"


def imagej_props(description: str | None) -> tuple[dict[str, str], bool]:
    """FileOpener.decodeDescriptionString, FileOpener.java:605-618.

        if (fi.description==null || fi.description.length()<7) return null;
        if (!fi.description.startsWith("ImageJ")) return null;
        Properties props = new Properties();
        props.load(new ByteArrayInputStream(fi.description.getBytes()));

    Three guards in two lines, and the length test is **before** the prefix test,
    so a seven-character description that is not ij1's returns empty rather than
    reaching the parser.

    The parse is `prefs.parse_properties` and not a split on `=`; see the module
    docstring on `\\u00B5m`. `getDescriptionString` ends the string with a NUL
    (`FileSaver.java`'s `sb.append((char)0)`), which Java's `Properties` treats as
    an ordinary character on a line of its own — so it becomes a key with an empty
    value and is harmless. Stripping it would be tidier and would diverge.
    """
    if description is None or len(description) < 7:
        return {}, False
    if not description.startswith("ImageJ"):
        return {}, False
    return prefs.parse_properties(description), True


def _reciprocal(tag, default: float) -> float:
    """TiffDecoder.java:472-478 — `1.0/getRational(value)`, in that order.

        double xScale = getRational(value);
        if (xScale!=0.0) fi.pixelWidth = 1.0/xScale;

    **Two divisions, not one.** `den/num` is the same number in arithmetic and a
    different `double`: this file's 0.325 round-trips to `0.32500000812500024`
    through `1.0/(numerator/denominator)` and to `0.3250000081250002` through
    `denominator/numerator`. Fiji reports the first, so the transcription does the
    division twice — one of the few places where reproducing the *shape* of an
    expression rather than its value is the whole job.
    """
    if tag is None or not tag.value:
        return default
    num, den = tag.value
    if not den:
        return default
    scale = num / den
    return default if scale == 0.0 else 1.0 / scale


#: `TiffDecoder.java:426-440` — BitsPerSample's six arms, as a table because a `dict`
#: reads as the mapping it is where six `elif`s read as a decision. The `else` is ij1's
#: `error("Unsupported BitsPerSample: " + value)`; `_file_type` raises there instead, since
#: `TiffDecoder.error` throws an `IOException` the caller turns into a dialog.
_BITS_TO_TYPE = {8: TYPE_GRAY8,                 # :428-429
                 16: TYPE_GRAY16_UNSIGNED,      # :430-431
                 32: TYPE_GRAY32_INT,           # :432-433
                 12: TYPE_GRAY12_UNSIGNED,      # :434-435
                 10: TYPE_GRAY10_UNSIGNED,      # :436-437
                 1: TYPE_BITMAP}                # :438-439

#: tifffile's `SampleFormat` values, TIFF's own: 1 unsigned, 2 signed, 3 IEEE float.
#: ij1 names the two it tests as `SIGNED`/`FLOATING_POINT` (`TiffDecoder.java:60-61`).
_SAMPLE_FORMAT_SIGNED, _SAMPLE_FORMAT_FLOAT = 2, 3


def _file_type(page) -> int:
    """TiffDecoder's `fileType` — **three tags, in the IFD's own order**.

        case BITS_PER_SAMPLE:                                     // :425-453
            ... see `_BITS_TO_TYPE` ...
        case SAMPLES_PER_PIXEL:                                   // :454-467
            if (value==3 && fi.fileType==FileInfo.GRAY8) fi.fileType = FileInfo.RGB;
            else if (value==3 && fi.fileType==FileInfo.GRAY16_UNSIGNED)
                fi.fileType = FileInfo.RGB48;
        case SAMPLE_FORMAT:                                       // :541-550
            if (fi.fileType==FileInfo.GRAY32_INT && value==FLOATING_POINT)
                fi.fileType = FileInfo.GRAY32_FLOAT;
            if (fi.fileType==FileInfo.GRAY16_UNSIGNED) {
                if (value==SIGNED) fi.fileType = FileInfo.GRAY16_SIGNED;
                if (value==FLOATING_POINT) error("...cannot open 16-bit float TIFFs");

    **The order between them is ij1's, not a choice**, and each later tag *upgrades* what
    an earlier one decided — which is why the RGB48 test reads `fileType==GRAY16_UNSIGNED`
    rather than `bitsPerSample==16`, and why the float test reads `==GRAY32_INT` rather than
    `bitsPerSample==32`. The IFD is walked in tag order: BitsPerSample is 258,
    SamplesPerPixel 277, SampleFormat 339. Written as one function because a tifffile page
    has no tag order to rely on, and the three steps are spelled out so each citation
    resolves to the arm it names.

    **The 32-bit arms are why this is three steps and not two.** A first attempt stopped at
    16 bits and sent everything else to `GRAY8` — so a float TIFF, which ADR 0012's reader
    *does* open (`_image_type` returns `GRAY32`), recorded a `fi.file_type` that said 8-bit
    grey. Nothing in `File ▸ Open Samples` is one, which is exactly why a review rather than
    a test found it.

    NOT transcribed, and each names its own reason:

    * **spp 4** (`:460-465`) — ARGB, CMYK and a second route to RGB48. ij1's own comment is
      `//assume cmyk`, the types are *"Import only"*, and `_image_type` refuses a
      `(H, W, 4)` array on its shape. Left out rather than guessed.
    * **`RGB48_PLANAR`** (`:492-493`) — PlanarConfiguration 2, which tifffile reports and
      this does not read. Same class of file, one tag further on.
    * **the `count>1` branch** of BitsPerSample (`:441-452`), which seeks to the array and
      reads its first entry. tifffile has already resolved that to a scalar
      `bitspersample`, so the two agree by construction on every file either can open.
    """
    bits = int(page.bitspersample) if page.bitspersample else 8
    spp = int(page.samplesperpixel) if page.samplesperpixel else 1
    fmt = int(page.sampleformat) if page.sampleformat else 1
    if bits not in _BITS_TO_TYPE:                                  # :439-440
        raise OSError(f"Unsupported BitsPerSample: {bits}")
    file_type = _BITS_TO_TYPE[bits]
    if spp == 3:                                                   # :456-459
        if file_type == TYPE_GRAY16_UNSIGNED:
            file_type = TYPE_RGB48
        elif file_type == TYPE_GRAY8:
            file_type = TYPE_RGB
    elif spp == 4 and file_type == TYPE_GRAY16_UNSIGNED:           # :462-463
        file_type = TYPE_RGB48
    if file_type == TYPE_GRAY32_INT and fmt == _SAMPLE_FORMAT_FLOAT:          # :542-543
        file_type = TYPE_GRAY32_FLOAT
    elif file_type == TYPE_GRAY16_UNSIGNED and fmt == _SAMPLE_FORMAT_SIGNED:  # :540-546
        file_type = TYPE_GRAY16_SIGNED
    return file_type


def read_header(tf, page) -> TiffHeader:
    """Gather the header from tifffile's tags and its private-tag parse."""
    desc = page.tags.get(270)
    props, by_ij = imagej_props(None if desc is None else desc.value)
    h = TiffHeader(props=props, created_by_imagej=by_ij)
    # `:206-207` — the length test is **before** the assignment, so a description under
    # seven characters leaves `fi.description` null while still having been read. Same
    # bound as `imagej_props`, and for the same reason: seven is `len("ImageJ=")`.
    if desc is not None and len(desc.value) >= 7:
        h.description = desc.value
    h.file_type = _file_type(page)
    # TiffDecoder.java:454 — the tag itself, kept beside the type it helped decide.
    h.samples_per_pixel = int(page.samplesperpixel) if page.samplesperpixel else 1
    h.planar_config = int(page.planarconfig) if getattr(page, "planarconfig", None) else 1

    # TiffDecoder.java:412-424, :464-465 — photometric 0 is whiteIsZero;
    # 4-sample 16-bit with photometric 5 (CMYK) also sets whiteIsZero.
    photometric = int(page.photometric)
    h.white_is_zero = (
        photometric == 0
        or (h.file_type == TYPE_RGB48 and h.samples_per_pixel == 4 and photometric == 5)
    )
    if page.colormap is not None:
        # tifffile gives (3, 256) 16-bit; ij1's LUT is 256x3 bytes, and
        # `TiffDecoder.getColorMap` takes the high byte of each entry.
        cm = np.asarray(page.colormap)
        h.colormap = (cm.T >> 8).astype(np.uint8)[:LUT_SIZE]

    # TiffDecoder.java:472-481 — XResolution is *pixels per unit*, so the pixel
    # size is its reciprocal, and ResolutionUnit 1 means "none" rather than
    # "default". The round trip is lossy in ij1's own writer: 0.325 comes back as
    # 0.32500000812500024, because TiffEncoder stores 1/0.325 as a rational.
    h.pixel_width = _reciprocal(page.tags.get(282), 1.0)
    h.pixel_height = _reciprocal(page.tags.get(283), h.pixel_width)
    runit = page.tags.get(296)
    if runit is not None and int(runit.value) == 1:
        h.unit = " "

    md = tf.imagej_metadata or {}
    labels = md.get("Labels")
    if labels:
        # **A single label arrives as a bare string**, because tifffile unwraps a
        # one-element list — so `tuple(labels)` would explode `"Red"` into three
        # one-character labels. `hela-cells.tif` is that file and #52 found the bug on it;
        # no earlier specimen had exactly one label with more than one slice, so
        # `apply_slice_labels` had never been handed the shape.
        h.slice_labels = (labels,) if isinstance(labels, str) else tuple(labels)
    ranges = md.get("Ranges")
    if ranges:
        h.display_ranges = tuple(float(v) for v in ranges)
    luts = md.get("LUTs")
    if luts:
        # tifffile hands back (3, 256) per channel, the shape the tag holds.
        h.channel_luts = tuple(np.asarray(l).T.astype(np.uint8) for l in luts)
    h.info = md.get("Info")
    h.roi = md.get("ROI")
    overlays = md.get("Overlays")
    if overlays:
        # One ROI is handed back bare rather than in a list of one.
        h.overlay = tuple(overlays) if isinstance(overlays, list) else (overlays,)
    if getattr(tf, "is_ome", False):
        h.ome_xml = getattr(tf, "ome_metadata", None)
    return h


# --------------------------------------------------------------------------
# The decoder's *transport* — one FileInfo per IFD
# --------------------------------------------------------------------------
def _compression_of(page) -> int:
    """`case COMPRESSION` and `case PREDICTOR`, TiffDecoder.java:501-532 — together.

    The predictor arm is folded in here because it only ever *upgrades* what the
    compression arm decided (`LZW` -> `LZW_WITH_DIFFERENCING`, `ZIP` ->
    `ZIP_WITH_DIFFERENCING`) and tifffile has no tag order to walk. Predictor 3 — the
    floating-point one — is `IJ.log("TiffDecoder: unsupported predictor value of 3")` in
    ij1 and nothing else, so it leaves the compression alone here too.

    **ij1 does not raise on an unknown compression at the 500 px thumbnail exemption**
    (`:510`'s `!(value==7&&fi.width<500)`), and nothing here does either: the refusal for
    a compression this port cannot read belongs to `refuse_compression`, which
    `read_tiff_planes` calls per page, and to `ij1/image_reader.py`'s six named arms. A
    transport that refused would refuse *earlier* than ij1, which is the error
    `file_info_virtual_stack`'s docstring warns a reader of this seam against.
    """
    from pyfiji.ij1 import file_info as fi_module

    value = int(page.compression)
    if value == TIFF_LZW:                                             # :502-506
        out = fi_module.LZW
    elif value == TIFF_PACKBITS:                                      # :506-507
        out = fi_module.PACK_BITS
    elif value in (TIFF_DEFLATE, TIFF_DEFLATE_ADOBE):                 # :508-509
        out = fi_module.ZIP
    elif value in (0, TIFF_NONE) or (value == TIFF_JPEG and
                                     int(page.imagewidth) < 500):     # :510
        out = fi_module.COMPRESSION_NONE
    else:
        out = fi_module.COMPRESSION_UNKNOWN                           # :513
    predictor = page.tags.get(317)                                    # :525-532
    if predictor is not None and int(predictor.value) == 2:
        if out == fi_module.LZW:
            out = fi_module.LZW_WITH_DIFFERENCING
        elif out == fi_module.ZIP:
            out = fi_module.ZIP_WITH_DIFFERENCING
    return out


def _n_images(header, compression: int) -> int:
    """`saveImageDescription`'s `images=` arm, TiffDecoder.java:206-215.

        int index1 = id.indexOf("images=");
        if (index1>0 && createdByImageJ && id.charAt(7)!='\\n') {
            ...
            if (n>1 && fi.compression==FileInfo.COMPRESSION_NONE) fi.nImages = n;
        }

    **This is the whole reason an ij1-written stack comes back as one `FileInfo` and not
    N**, and the branch `FileInfoVirtualStack.open:101-112`'s clone loop exists to undo:
    `getTiffInfo:833-834` stops walking the IFD chain as soon as a `FileInfo` says
    `nImages>1`, so the array is length 1 over a file with N pages.

    Four conjuncts and each excludes a real file. `index1>0` is strict, so a description
    that *starts* `images=` does not count; `createdByImageJ` is the `ImageJ` prefix;
    `charAt(7)!='\\n'` rejects a header whose version field is empty, which is what a
    hand-built `ImageJ=\\n` string is; and `compression==COMPRESSION_NONE` is why a
    deflated ij1 stack is walked page by page like a foreign one.
    """
    from pyfiji.ij1 import file_info as fi_module

    text = header.description
    if text is None or len(text) < 7:                                 # :206
        return 1
    index1 = text.find("images=")                                     # :208
    if index1 <= 0 or not header.created_by_imagej or text[7] == "\n":  # :209
        return 1
    index2 = text.find("\n", index1)                                  # :210
    if index2 <= 0:                                                   # :211
        return 1
    n = int(_parse_double(text[index1 + 7:index2], 0.0))              # :212-213
    if n > 1 and compression == fi_module.COMPRESSION_NONE:           # :214
        return n                                                      # :215
    return 1


def _parse_double(text, default_value=float("nan")) -> float:
    """`Tools.parseDouble(String[, double])`, Tools.java:186-205.

    A function rather than a bare `float()` because ij1's answer to a string that is not a
    number is **the default and not an exception**, and `images=` is written by anything
    that can produce a TIFF description.

    **This is the second spelling of `ij.util.Tools.parseDouble` in the package**, and
    saying so is the point: `convolver._parse_double` is the first, module-private, and
    identical down to the underscore rule — Python's `float()` accepts `1_0` and Java does
    not, so both refuse it explicitly rather than letting it become reachable quietly.
    They are not shared because `ij.util.Tools` has no module here and neither caller is a
    reason to invent one; **a third caller is**, and whoever writes it should land
    `ij1/tools.py` and re-point both rather than adding a third copy.
    """
    if text is None:                                                  # :187-188
        return default_value
    try:
        if "_" in text:
            raise ValueError(text)
        return float(text)                                            # :190
    except ValueError:                                                # :191
        return default_value                                          # :192


def get_tiff_info(directory, name):
    """TiffDecoder.getTiffInfo, TiffDecoder.java:813-860 — **the array**, over tifffile's
    walk.

    ADR 0012 gave the IFD walk to tifffile and `read_header` above is that half. What this
    adds is the thing `ij.io.FileOpener` indexes: **one `FileInfo` per IFD**, carrying the
    offset, the file type and the geometry. The 881 lines of tag parsing are still not
    reproduced and this does not reopen that decision — the addendum at
    `docs/adr/0012-reader-packages.md:425-440` is the ruling, and
    `ij1/file_info.py:290-294` names the decoder fields deliberately left out.

    THREE RETURNS, AND TWO OF THEM ARE `null`
    =========================================
        ifdOffset = OpenImageFileHeader();                            // :818
        if (ifdOffset<0L) { in.close(); return null; }                // :819-822
        ...
        if (list.size()==0) { in.close(); return null; }              // :834-837

    `OpenImageFileHeader` returns -1 for a byte order that is neither `II` nor `MM`
    (`:130-146`), which is **not** an `IOException` — so a file that is not a TIFF comes
    back as `null` and `FileInfoVirtualStack.init:89-92` answers it with *"This does not
    appear to be a TIFF stack"*, while a file that cannot be *read* throws and goes to the
    Bio-Formats fallback instead. tifffile collapses both into exceptions, so the mapping is
    spelt out: a `TiffFileError` or a `ValueError` out of the header parse is the `null`,
    and an `OSError` is ij1's `IOException`.

    **ij1 reads the magic number and never tests it** — `:143` is
    `int magicNumber = getShort(); // 42` and the local is dead — so a file whose first two
    bytes are `II` and whose third and fourth are anything at all gets as far as the IFD
    walk, where it fails on an offset instead. tifffile *does* test it. The two therefore
    disagree about **which** of ij1's two exits a malformed file takes, and never about
    whether it opens: both answer `null` here, by different routes, and the message the row
    shows is the same.

    THE FIRST IFD IS NOT LIKE THE OTHERS, AND IT IS ij1's OWN GUARD THAT SAYS SO
    ============================================================================
    `case IMAGE_DESCRIPTION` is wrapped in `if (ifdCount==1)` (`:555-560`), so **only the
    first `FileInfo` carries a description** — and with it `nImages`, the calibration a
    header line sets, and the private-tag metadata `getTiffInfo:847-848` hangs on
    `info[0]`. Everything else is per-IFD and is read off each page: the type, the
    geometry, the byte order, the compression and the palette. A port that gave every
    `FileInfo` the first page's description would make `FileOpener.decodeDescriptionString`
    rename every slice and reset `nImages` on each one.

    `fi.gapBetweenImages` is **never written by this class** — grep the 881 lines for it —
    so a TIFF's gap is 0 and `FileInfoVirtualStack.open:109`'s `fi.getGap()` adds nothing.
    That is worth stating because the gap is one of the five fields #556 priced, and
    measuring it would have been measuring a zero.

    `fi.offset` is an `int` in ij1 and this writes `long_offset` instead. `getOffset()`
    reads the long field first and falls back to `offset & 0xffffffff` (`FileInfo.java`,
    `file_info.FileInfo.get_offset`), so the two agree for every offset below 2 GB and this
    one is *right* above it where ij1's wraps — which is the whole reason that pair of
    fields exists.

    ONE DIVERGENCE, NAMED: A PALETTE DOES NOT PROMOTE THE TYPE HERE
    ===============================================================
    `getColorMap:181-182` ends `if (sum!=0 && fi.fileType==GRAY8) fi.fileType = COLOR8;`,
    and `_file_type` above has no such arm because it reads three tags and the colour map is
    a fourth. So a palette TIFF gets `GRAY8` here where ij1 gets `COLOR8`.

    It is invisible to everything that reads the result, and that is the reason it is
    written down rather than fixed on this ticket: `file_opener._image_type` puts `GRAY8`,
    `COLOR8` and `BITMAP` in one group, `create_color_model` keys on `fi.lutSize` and not on
    the type, and `FileOpener._image` tags every `ByteProcessor` `GRAY8` whatever palette it
    carries (`ImagePlus.setProcessor2:793-794`). The divergence is also **older than this
    function** — `_open_tiff` copies `header.file_type` onto its `FileInfo` the same way —
    so fixing it here would leave the two readers disagreeing, which is worse than one
    stated gap. Whoever makes `fi.fileType` observable owns both.
    """
    import tifffile

    from pyfiji.ij1.ij import add_separator

    directory = add_separator(directory) if directory else ""         # :79-85
    try:
        handle = tifffile.TiffFile(directory + name)
    except (tifffile.TiffFileError, ValueError):                      # :819-822
        return None
    info = []
    with handle as tf:
        pages = list(tf.pages)
        if not pages:                                                 # :834-837
            return None
        for ifd_count, page in enumerate(pages, start=1):             # :824-831
            header = read_header(tf, page)
            fi = FileInfo(directory=directory, file_name=name,        # :595-598
                          file_format=FORMAT_TIFF)
            fi.file_type = header.file_type                           # :425-467
            fi.samples_per_pixel = header.samples_per_pixel           # :454
            fi.white_is_zero = header.white_is_zero                   # :421-424
            fi.intel_byte_order = tf.byteorder == "<"                 # :385
            fi.compression = _compression_of(page)                    # :501-532
            fi.width = int(page.imagewidth)                           # :383-384
            fi.height = int(page.imagelength)                         # :387-388
            fi.long_offset = int(page.dataoffsets[0])                 # :390-404
            fi.pixel_width = header.pixel_width                       # :471-478
            fi.pixel_height = header.pixel_height
            fi.unit = header.unit                                     # :479-480
            if header.colormap is not None:                           # :534-537
                fi.palette = header.colormap
                fi.lut_size = len(header.colormap)
            if ifd_count == 1:                                        # :555-560
                fi.description = header.description                   # :207
                fi.n_images = _n_images(header, fi.compression)       # :206-215
                fi.slice_labels = header.slice_labels                 # :587-600
                fi.display_ranges = header.display_ranges
                fi.channel_luts = header.channel_luts
                fi.info = header.info
                fi.roi = header.roi
                fi.overlay = header.overlay
            info.append(fi)
            if fi.n_images > 1:                                       # :833-834
                break
    fi = info[0]                                                      # :849
    if fi.file_type == TYPE_GRAY16_UNSIGNED and fi.description is None:   # :850
        # "ignore troublesome non-ImageJ 16-bit LUTs" — ij1's own comment.
        fi.lut_size = 0                                               # :851
    return info                                                       # :860


# --------------------------------------------------------------------------
# Reading the pages
# --------------------------------------------------------------------------
def _imagej_series_n_planes(series, page) -> int:
    """Return total 2-D planes described by a single-IFD ImageJ series, or 0."""
    page_ndim = len(page.shape)
    if series.ndim <= page_ndim or series.shape[-page_ndim:] != page.shape:
        return 0
    return math.prod(int(d) for d in series.shape[:-page_ndim])


def _imagej_stack_series(tf, header):
    """Resolve a single ImageJ IFD whose raw data contains multiple planes."""
    page = tf.pages[0]
    n_images = _n_images(header, _compression_of(page))
    if n_images > 1 and tf.series:
        series = tf.series[0]
        if _imagej_series_n_planes(series, page) == n_images:
            return series
    return None


def _imagej_plane(tf, page, series, index):
    """Read one raw ImageJ plane when the series describes consecutive page-sized slabs."""
    n_planes = _imagej_series_n_planes(series, page)
    if (
        int(page.compression) == TIFF_NONE
        and not page.is_tiled
        and page.is_final  # contiguous, no predictor, bit reversal or subsampling
        and page.planarconfig == 1
        and page.axes in ("YX", "YXS")
        and page.dtype is not None
        and series.kind == "imagej"
        and series.transform is None
        and series.dtype == page.dtype
        and n_planes > 0
        and len(page.dataoffsets) == 1
        and page.databytecounts == (page.nbytes,)
        and series.dataoffset == page.dataoffsets[0] > 0
        and series.dataoffset + n_planes * page.nbytes <= tf.filehandle.size
    ):
        # FileHandle.read_array reads into a writable array and swaps to native order.
        dtype = page.dtype.newbyteorder(tf.byteorder)
        tf.filehandle.seek(series.dataoffset + int(index) * page.nbytes)
        return tf.filehandle.read_array(dtype, page.size).reshape(page.shape)
    return series.asarray().reshape((n_planes, *page.shape))[int(index)].copy()


# --------------------------------------------------------------------------
# OME-TIFF page addressing and metadata shared by single slices and stacks
# --------------------------------------------------------------------------
# A slice must mean the same thing before and after installing a stack reader.
# Keep the XML parser, IFD mapping and plane metadata here so both callers can
# use the same code without an upward dependency (ADR 0023).
_OME_UNIT_ALIASES: dict[str, str] = {
    "um": "µm",
    "\u03bcm": "µm",  # Greek small letter mu + m -> micro sign + m
    "\u00b5m": "µm",
    "micron": "µm",
    "microns": "µm",
    "micrometer": "µm",
    "micrometers": "µm",
    "micrometre": "µm",
    "micrometres": "µm",
    "nanometer": "nm",
    "nanometers": "nm",
    "nanometre": "nm",
    "nanometres": "nm",
    "millimeter": "mm",
    "millimeters": "mm",
    "millimetre": "mm",
    "millimetres": "mm",
    "centimeter": "cm",
    "centimeters": "cm",
    "centimetre": "cm",
    "centimetres": "cm",
    "meter": "m",
    "meters": "m",
    "metre": "m",
    "metres": "m",
    "angstrom": "Å",
    "angstroms": "Å",
    "\u212b": "Å",
}


def _normalize_unit(unit: str | None) -> str:
    if unit is None:
        return "pixel"
    trimmed = unit.strip()
    if not trimmed:
        return "pixel"
    mapped = _OME_UNIT_ALIASES.get(trimmed.lower(), _OME_UNIT_ALIASES.get(trimmed, trimmed))
    return sanitize_unit(mapped)


def _local_tag(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _parse_positive_float(value: Any) -> float | None:
    if value is None or isinstance(value, (bool, np.bool_)):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if (math.isfinite(parsed) and parsed > 0.0) else None


def _parse_positive_int(value: str | None, default: int = 1) -> int:
    if value is None:
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return parsed if parsed > 0 else default


def _parse_finite_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _parse_ome_color_int(value: Any) -> tuple[int, int, int] | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    if parsed < -0x80000000 or parsed > 0xFFFFFFFF:
        return None
    uval = parsed & 0xFFFFFFFF
    return ((uval >> 24) & 0xFF, (uval >> 16) & 0xFF, (uval >> 8) & 0xFF)


def _apply_channel_names(imp: ImagePlus, channel_names: list[str | None] | tuple[str | None, ...]) -> None:
    cleaned = [name.strip() if isinstance(name, str) and name.strip() else None for name in channel_names]
    if not any(cleaned):
        return
    n_c = imp.n_channels
    if len(cleaned) != n_c:
        return
    resolved = [name if name is not None else f"C{i + 1}" for i, name in enumerate(cleaned)]
    imp.set_prop("OME.ChannelNames", "\n".join(resolved))
    if imp.slice_labels is None or not any(imp.slice_labels):
        if imp.stack_size() == 1:
            imp.slice_labels = [resolved[0]]
            imp.slice_label_prop = resolved[0]
        else:
            imp.slice_labels = [
                resolved[c]
                for _t in range(imp.n_frames)
                for _z in range(imp.n_slices)
                for c in range(n_c)
            ]


# --------------------------------------------------------------------------
# Safe stdlib XML parser (forbids DOCTYPE / ENTITY expansion & size bombs)
# --------------------------------------------------------------------------
_MAX_XML_BYTES = 64 * 1024 * 1024  # 64 MiB safety ceiling for untrusted XML


def _safe_parse_xml(
    xml_source: str | bytes,
    *,
    max_bytes: int = _MAX_XML_BYTES,
) -> ET.Element:
    """Parse XML text or bytes while rejecting DOCTYPE/ENTITY declarations and oversized inputs."""
    raw = xml_source.encode("utf-8") if isinstance(xml_source, str) else bytes(xml_source)
    if len(raw) > max_bytes:
        raise ValueError(f"XML payload size ({len(raw)} bytes) exceeds {max_bytes}-byte limit")

    builder = ET.TreeBuilder()
    parser = _expat.ParserCreate(None, "}")
    parser.buffer_text = True
    parser.ordered_attributes = True
    names: dict[str, str] = {}

    def _fixname(key: str) -> str:
        cached = names.get(key)
        if cached is None:
            cached = f"{{{key}" if "}" in key else key
            names[key] = cached
        return cached

    def _forbid_dtd(*_args: Any, **_kwargs: Any) -> None:
        raise ValueError("XML DOCTYPE/ENTITY declarations are forbidden for security")

    def _start(tag: str, attrib_in: list[str]) -> None:
        tag = _fixname(tag)
        attrib: dict[str, str] = {}
        if attrib_in:
            for i in range(0, len(attrib_in), 2):
                attrib[_fixname(attrib_in[i])] = attrib_in[i + 1]
        builder.start(tag, attrib)

    def _end(tag: str) -> None:
        builder.end(_fixname(tag))

    def _forbid_ext_entity(*_args: Any, **_kwargs: Any) -> int:
        _forbid_dtd()
        return 0

    parser.StartDoctypeDeclHandler = _forbid_dtd
    parser.EntityDeclHandler = _forbid_dtd
    parser.UnparsedEntityDeclHandler = _forbid_dtd
    parser.ExternalEntityRefHandler = _forbid_ext_entity
    parser.StartElementHandler = _start
    parser.EndElementHandler = _end
    parser.CharacterDataHandler = builder.data

    try:
        parser.Parse(raw, True)
    except _expat.ExpatError as exc:
        err = ET.ParseError(str(exc))
        err.code = exc.code
        err.position = (exc.lineno, exc.offset)
        raise err from exc

    root = builder.close()
    if root is None:
        raise ET.ParseError("XML document is empty")
    return root


_OME_CHANNEL_STR_ATTRS: tuple[str, ...] = (
    "Name",
    "AcquisitionMode",
    "ContrastMethod",
    "EmissionWavelengthUnit",
    "ExcitationWavelengthUnit",
    "Fluor",
    "IlluminationType",
    "PinholeSizeUnit",
)
_OME_CHANNEL_FLOAT_ATTRS: tuple[str, ...] = (
    "EmissionWavelength",
    "ExcitationWavelength",
    "NDFilter",
    "PinholeSize",
)
_OME_CHANNEL_INT_ATTRS: tuple[str, ...] = (
    "Color",
    "PockelCellSetting",
    "SamplesPerPixel",
)
_OME_PLANE_INT_ATTRS: tuple[str, ...] = ("TheC", "TheZ", "TheT")
_OME_PLANE_FLOAT_ATTRS: tuple[str, ...] = (
    "DeltaT",
    "ExposureTime",
    "PositionX",
    "PositionY",
    "PositionZ",
)
_OME_PLANE_UNIT_ATTRS: tuple[str, ...] = (
    "DeltaTUnit",
    "ExposureTimeUnit",
    "PositionXUnit",
    "PositionYUnit",
    "PositionZUnit",
)
_OME_OBJECTIVE_STR_ATTRS: tuple[str, ...] = (
    "ID",
    "Model",
    "Manufacturer",
    "Immersion",
    "Correction",
    "WorkingDistanceUnit",
    "SerialNumber",
    "LotNumber",
)
_OME_OBJECTIVE_FLOAT_ATTRS: tuple[str, ...] = (
    "NominalMagnification",
    "CalibratedMagnification",
    "LensNA",
    "WorkingDistance",
)


def _extract_ome_rich_metadata(
    root: ET.Element | None,
    image_el: ET.Element | None,
    pixels_el: ET.Element,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]:
    """Extract rich `<Channel>`, `<Plane>`, and `<Instrument>/<Objective>` metadata from OME-XML."""
    channels: list[dict[str, Any]] = []
    for child in pixels_el:
        if _local_tag(child.tag) != "Channel":
            continue
        attr = child.attrib
        entry: dict[str, Any] = {}
        for k in _OME_CHANNEL_STR_ATTRS:
            val = attr.get(k)
            if val is not None and val != "":
                entry[k] = val
        for k in _OME_CHANNEL_FLOAT_ATTRS:
            fval = _parse_finite_float(attr.get(k))
            if fval is not None:
                entry[k] = fval
        for k in _OME_CHANNEL_INT_ATTRS:
            raw = attr.get(k)
            if raw is not None:
                try:
                    entry[k] = int(raw.strip())
                except ValueError:
                    pass
        channels.append(entry)

    planes: list[dict[str, Any]] = []
    for child in pixels_el:
        if _local_tag(child.tag) != "Plane":
            continue
        attr = child.attrib
        p_entry: dict[str, Any] = {}
        for k in _OME_PLANE_INT_ATTRS:
            raw = attr.get(k)
            if raw is not None:
                try:
                    p_entry[k] = int(raw.strip())
                except ValueError:
                    pass
        for k in _OME_PLANE_FLOAT_ATTRS:
            fval = _parse_finite_float(attr.get(k))
            if fval is not None:
                p_entry[k] = fval
        for k in _OME_PLANE_UNIT_ATTRS:
            val = attr.get(k)
            if val is not None and val != "":
                p_entry[k] = val
        if p_entry:
            planes.append(p_entry)

    objective: dict[str, Any] | None = None
    if root is not None:
        img_target = image_el
        if img_target is None:
            for elem in root.iter():
                if _local_tag(elem.tag) == "Image":
                    img_target = elem
                    break
        obj_settings: ET.Element | None = None
        if img_target is not None:
            obj_settings = next(
                (el for el in img_target if _local_tag(el.tag) == "ObjectiveSettings"),
                None,
            )
        target_obj_id = obj_settings.attrib.get("ID") if obj_settings is not None else None
        all_objectives = [el for el in root.iter() if _local_tag(el.tag) == "Objective"]
        chosen_obj: ET.Element | None = None
        if target_obj_id:
            chosen_obj = next(
                (el for el in all_objectives if el.attrib.get("ID") == target_obj_id),
                None,
            )
        if chosen_obj is None and all_objectives:
            chosen_obj = all_objectives[0]
        if chosen_obj is not None or obj_settings is not None:
            obj_dict: dict[str, Any] = {}
            if chosen_obj is not None:
                oattr = chosen_obj.attrib
                for k in _OME_OBJECTIVE_STR_ATTRS:
                    val = oattr.get(k)
                    if val is not None and val != "":
                        obj_dict[k] = val
                for k in _OME_OBJECTIVE_FLOAT_ATTRS:
                    fval = _parse_finite_float(oattr.get(k))
                    if fval is not None:
                        obj_dict[k] = fval
                raw_iris = oattr.get("Iris")
                if isinstance(raw_iris, str) and raw_iris.strip().lower() in ("true", "false"):
                    obj_dict["Iris"] = raw_iris.strip().lower() == "true"
            if obj_settings is not None:
                ri = _parse_finite_float(obj_settings.attrib.get("RefractiveIndex"))
                if ri is not None:
                    obj_dict["RefractiveIndex"] = ri
                med = obj_settings.attrib.get("Medium")
                if med:
                    obj_dict["Medium"] = med
            if obj_dict:
                objective = obj_dict

    return channels, planes, objective


def _ome_is_external_uuid(
    uuid_el: ET.Element,
    root_uuid: str | None,
    file_name: str | None,
) -> bool:
    """Return True if an OME `<TiffData><UUID>` child points to an external TIFF file."""
    ref_name = uuid_el.get("FileName")
    ref_uuid = (uuid_el.text or "").strip() or None
    if not ref_name and not ref_uuid:
        return False
    if ref_uuid is not None and root_uuid is not None and ref_uuid != root_uuid:
        return True
    if ref_name is not None:
        if file_name is None:
            return not (ref_uuid is not None and root_uuid is not None and ref_uuid == root_uuid)
        norm_ref = ref_name.replace("\\", "/")
        if norm_ref.startswith("./"):
            norm_ref = norm_ref[2:]
        if norm_ref != file_name:
            return True
    return False


def _ome_pixels_packed_rgb(tif: Any, pixels: ET.Element) -> bool:
    """Return True when the first TIFF page referenced by `pixels` is packed 8-bit RGB/RGBA."""
    pages = getattr(tif, "pages", None)
    if not pages:
        return False
    n_pages = len(pages)
    ref_ifd = 0
    for el in pixels:
        if _local_tag(el.tag) == "TiffData":
            try:
                cand = int(el.get("IFD", "0"))
            except ValueError:
                cand = 0
            if 0 <= cand < n_pages:
                ref_ifd = cand
            break
    page = pages[ref_ifd]
    kf = getattr(page, "keyframe", page)
    bits = int(getattr(kf, "bitspersample", 8) or 8)
    spp = int(getattr(kf, "samplesperpixel", 1) or 1)
    return bits == 8 and spp in (3, 4)


def _ome_ifd_indexes(
    pixels: ET.Element,
    sizes: dict[str, int],
    *,
    n_ifds: int | None = None,
    root_uuid: str | None = None,
    file_name: str | None = None,
) -> np.ndarray:
    """Map physical TIFF IFD indices into canonical `(T, Z, C)` order."""
    order = (pixels.attrib.get("DimensionOrder") or "XYZCT").upper()
    axes = [a for a in reversed(order) if a in ("T", "Z", "C")]
    if sorted(axes) != ["C", "T", "Z"]:
        axes = ["T", "Z", "C"]
    shape = tuple(sizes[axis] for axis in axes)
    total = math.prod(shape)
    n_pages = total if n_ifds is None else int(n_ifds)
    runs = [el for el in pixels if _local_tag(el.tag) == "TiffData"]
    if any(
        _local_tag(child.tag) == "UUID"
        and _ome_is_external_uuid(child, root_uuid, file_name)
        for run in runs
        for child in run
    ):
        raise ValueError("OME TiffData references an external TIFF file")
    if total > n_pages:
        raise ValueError("OME TiffData requires more planes than available TIFF pages")
    # Expand runs in DimensionOrder (fastest axis last in a C-order array).
    if not runs:
        ifds = np.arange(total, dtype=np.intp)
    else:
        ifds = np.full(total, -1, dtype=np.intp)
        for run in runs:
            ifd = int(run.get("IFD", "0"))
            first = tuple(int(run.get(f"First{axis}", "0")) for axis in axes)
            if any(i < 0 or i >= dim for i, dim in zip(first, shape, strict=True)):
                raise ValueError("OME TiffData starts outside the logical plane range")
            start = int(np.ravel_multi_index(first, shape))
            default_count = 1 if "IFD" in run.attrib else n_pages
            count = int(run.get("PlaneCount", str(default_count)))
            if ifd < 0 or count < 0 or ifd + count > n_pages or start + count > total:
                raise ValueError("OME TiffData runs do not match the TIFF page range")
            if np.any(ifds[start : start + count] != -1):
                raise ValueError("OME TiffData assigns multiple IFDs to the same plane")
            if count:
                ifds[start : start + count] = np.arange(ifd, ifd + count, dtype=np.intp)
        if np.any(ifds == -1):
            raise ValueError("OME TiffData does not cover all planes")
        if np.unique(ifds).size != total:
            raise ValueError("OME TiffData reuses a physical IFD for multiple planes")
    return ifds.reshape(shape).transpose(tuple(axes.index(a) for a in "TZC")).ravel()


def _ome_image_is_metadata_only(image_el: ET.Element) -> bool:
    """Return True if an OME `<Image>` has no pixel data (`<MetadataOnly/>` or missing `<Pixels>`)."""
    for child in image_el:
        if _local_tag(child.tag) == "Pixels":
            return any(_local_tag(sub.tag) == "MetadataOnly" for sub in child)
    return True


def _ome_tiff_elements(ome_xml: str | None) -> tuple[ET.Element, ET.Element | None, ET.Element] | None:
    """Locate the first readable image and its Pixels element without consulting TIFF series."""
    if not ome_xml:
        return None
    try:
        root = _safe_parse_xml(ome_xml)
    except ET.ParseError:
        return None
    for elem in root.iter():
        if _local_tag(elem.tag) == "Image" and not _ome_image_is_metadata_only(elem):
            pixels = next((ch for ch in elem if _local_tag(ch.tag) == "Pixels"), None)
            if pixels is not None:
                return root, elem, pixels
    return None


def _ome_channel_samples(pixels: ET.Element) -> int:
    """Return the number of samples stored together in each channel's IFD."""
    samples = [
        _parse_positive_int(ch.get("SamplesPerPixel"), 1)
        for ch in pixels if _local_tag(ch.tag) == "Channel"
    ]
    if not samples or max(samples) == 1:
        return 1
    if len(set(samples)) != 1 or sum(samples) != _parse_positive_int(pixels.get("SizeC")):
        raise ValueError("OME channel SamplesPerPixel must be uniform and sum to SizeC")
    return samples[0]


def _ome_tiff_ifds(
    pixels: ET.Element,
    n_ifds: int,
    *,
    packed_rgb: bool = False,
    root_uuid: str | None = None,
    file_name: str | None = None,
) -> np.ndarray | None:
    """Resolve physical pages in TZC order, with one C per biological channel."""
    size_c = _parse_positive_int(pixels.get("SizeC"))
    size_z = _parse_positive_int(pixels.get("SizeZ"))
    size_t = _parse_positive_int(pixels.get("SizeT"))
    spp = _ome_channel_samples(pixels)
    if packed_rgb and spp == 1:
        # Some RGB writers omit SamplesPerPixel but include the samples in SizeC.
        for count in (3, 4):
            if size_c % count == 0 and size_c * size_z * size_t == n_ifds * count:
                spp = count
                break
    size_c //= spp
    if size_c * size_z * size_t != n_ifds and not any(
        _local_tag(el.tag) == "TiffData" for el in pixels
    ):
        return None
    indexes = _ome_ifd_indexes(
        pixels,
        {"T": size_t, "Z": size_z, "C": size_c},
        n_ifds=n_ifds,
        root_uuid=root_uuid,
        file_name=file_name,
    )
    return indexes.reshape(size_t, size_z, size_c)


@dataclass(frozen=True)
class OmeTiffSelection:
    ifds: np.ndarray
    elements: tuple[ET.Element, ET.Element | None, ET.Element]


@dataclass(frozen=True)
class OmeTiffPlane:
    ifd: int
    tzc: tuple[int, int, int]
    sample: int | None
    elements: tuple[ET.Element, ET.Element | None, ET.Element]


def select_ome_tiff_pages(tif: Any, name: str | None) -> OmeTiffSelection | None:
    """Resolve TiffData against the original file before decoding any pixels."""
    if not tif.is_ome or tif.is_imagej:
        return None
    elements = _ome_tiff_elements(tif.ome_metadata)
    if elements is None:
        return None
    root, _, pixels = elements
    ifds = _ome_tiff_ifds(
        pixels, len(tif.pages),
        packed_rgb=_ome_pixels_packed_rgb(tif, pixels),
        root_uuid=root.get("UUID"), file_name=name,
    )
    return OmeTiffSelection(ifds, elements) if ifds is not None else None


def _ome_tiff_plane(tf, name, slice_index):
    """Index the same C-fastest logical stack that a full OME open presents."""
    selection = select_ome_tiff_pages(tf, name)
    if selection is None:
        return None
    ifds = selection.ifds
    # RGB8 stays packed. Each RGB48 sample is a scalar ImagePlus channel.
    first = tf.pages[int(ifds.flat[0])]
    spp = _ome_channel_samples(selection.elements[2]) if _file_type(first) == TYPE_RGB48 else 1
    count = ifds.size * spp
    if not 1 <= slice_index <= count:
        raise ValueError(f"N out of 1-{count} range")
    index, sample = divmod(slice_index - 1, spp)
    t, z, c = np.unravel_index(index, ifds.shape)
    return OmeTiffPlane(int(ifds.flat[index]), (int(t), int(z), int(c)),
                        sample if spp > 1 else None, selection.elements)


def _apply_ome_tiff_metadata(
    imp: ImagePlus,
    root: ET.Element | None,
    image_el: ET.Element | None,
    pixels: ET.Element,
    *,
    base_series: Any = None,
    plane_tzc: tuple[int, int, int] | None = None,
) -> ImagePlus:
    """Apply calibration and channel metadata after resolving the logical planes."""
    from pyfiji.ij1 import composite_image

    attrib = pixels.attrib
    fi = imp.file_info
    px = _parse_positive_float(attrib.get("PhysicalSizeX"))
    py = _parse_positive_float(attrib.get("PhysicalSizeY"))
    pz = _parse_positive_float(attrib.get("PhysicalSizeZ"))
    x_unit_raw = attrib.get("PhysicalSizeXUnit")
    y_unit_raw = attrib.get("PhysicalSizeYUnit")
    z_unit_raw = attrib.get("PhysicalSizeZUnit")

    cal = imp.get_local_calibration()
    if px is not None or py is not None or pz is not None:
        x_unit = _normalize_unit(x_unit_raw or y_unit_raw or z_unit_raw or "µm")
        if px is not None:
            cal.pixel_width = px
        if py is not None:
            cal.pixel_height = py
        elif px is not None:
            cal.pixel_height = px
        if base_series is not None:
            axes = base_series.axes.upper()
            if px is not None and "X" in axes:
                cal.pixel_width *= base_series.shape[axes.index("X")] / imp.width
            if (py is not None or px is not None) and "Y" in axes:
                cal.pixel_height *= base_series.shape[axes.index("Y")] / imp.height
        if pz is not None:
            cal.pixel_depth = pz
        cal.set_unit(x_unit)
        if y_unit_raw:
            y_unit = _normalize_unit(y_unit_raw)
            if y_unit != cal.unit:
                cal.set_y_unit(y_unit)
        if z_unit_raw:
            z_unit = _normalize_unit(z_unit_raw)
            if z_unit != cal.unit:
                cal.set_z_unit(z_unit)

    time_inc = _parse_positive_float(attrib.get("TimeIncrement"))
    if time_inc is not None:
        cal.frame_interval = time_inc
        time_unit = attrib.get("TimeIncrementUnit")
        if time_unit:
            cal.set_time_unit(time_unit)

    channels, planes, objective = _extract_ome_rich_metadata(root, image_el, pixels)
    spp = _ome_channel_samples(pixels)
    if plane_tzc is not None:
        # TiffData and Plane.TheC refer to biological channels, including RGB48.
        # The extracted plane is the sole T, Z and C in the returned image.
        t, z, c = plane_tzc
        channels = channels[c : c + 1]
        if imp.image_type == GRAY16 and spp > 1 and channels:
            channels[0]["SamplesPerPixel"] = 1
        planes = [
            {**plane, "TheT": 0, "TheZ": 0, "TheC": 0}
            for plane in planes
            if (plane.get("TheT", 0), plane.get("TheZ", 0), plane.get("TheC", 0)) == (t, z, c)
        ]
    elif imp.image_type == GRAY16 and spp > 1 and len(channels) * spp == imp.n_channels:
        # Plane.TheC indexes biological channels. Each sample becomes a scalar
        # channel with its own index and a copy of the parent's acquisition data.
        scalar_channels = [range(c * spp, (c + 1) * spp) for c in range(len(channels))]
        channels = [
            {**channel, "SamplesPerPixel": 1}
            for channel, indices in zip(channels, scalar_channels, strict=True)
            for _ in indices
        ]
        planes = [
            {**plane, "TheC": c}
            for plane in planes
            if 0 <= (parent := plane.get("TheC", 0)) < len(scalar_channels)
            for c in scalar_channels[parent]
        ]
    _apply_channel_names(imp, [ch.get("Name") for ch in channels])
    channel_rgbs = [_parse_ome_color_int(ch.get("Color")) for ch in channels]

    n_c = max(1, int(imp.n_channels))
    if (
        imp.image_type != COLOR_RGB
        and not (fi is not None and fi.channel_luts)
        and any(rgb is not None for rgb in channel_rgbs[:n_c])
    ):
        existing_ranges = [(lut.min, lut.max) for lut in imp.luts]
        if n_c == 1:
            rgb0 = channel_rgbs[0]
            if rgb0 is not None:
                lut = composite_image.lut_from_color(rgb0)
                if existing_ranges:
                    lut.min, lut.max = existing_ranges[0]
                imp.luts = [lut]
                imp._color_model = Lut(lut.palette.copy(), min=lut.min, max=lut.max)
        else:
            if not imp.composite:
                imp = composite_image.wrap(imp, composite_image.COMPOSITE)
            for c in range(n_c):
                rgb = channel_rgbs[c] if c < len(channel_rgbs) else None
                lut = (
                    composite_image.lut_from_color(rgb)
                    if rgb is not None
                    else imp.luts[c].copy()
                )
                if (
                    c < len(existing_ranges)
                    and existing_ranges[c][0] is not None
                    and existing_ranges[c][1] is not None
                ):
                    lut.min, lut.max = existing_ranges[c]
                imp.luts[c] = lut
            imp.custom_luts = True

    if any(channels):
        imp.set_prop("OME.Channels", json.dumps(channels, ensure_ascii=False))
    if planes:
        imp.set_prop("OME.Planes", json.dumps(planes, ensure_ascii=False))
    if objective:
        imp.set_prop("OME.Objective", json.dumps(objective, ensure_ascii=False))
    return imp


def read_tiff_planes(source, silent_mode=False, slice_index=None, *, page_selector=None, name=None):
    """Every page of a TIFF (or a single 1-based `slice_index`), with the header of the first.

    `source` is a path **or an open binary stream**, which is ij1's own split: it has
    `openTiff(String directory, String name)` and `openTiff(InputStream in, String
    name)`, and both build a `TiffDecoder` and funnel into `openTiff2`
    (`Opener.java:935`, `:1000`, meeting at `:1138`). The stream form is how a TIFF
    inside a zip is read (`openZip`, `:1049`), so it is not a convenience — it is the
    only door that path has.

    When `slice_index` is given (`Opener.openTiff(String, int)`, `Opener.java:953-984`),
    only that 1-based slice is decoded (raising `ValueError` if out of `1..N` range) and
    `header` still comes from page 1 (`info[0]`) for ordinary TIFFs. OME slices
    use the mapped page's header in logical C-fastest order. A page selector can
    supply the physical IFDs in stack order, with the first selected IFD
    supplying the tags and the original TIFF supplying the OME description.

    Returns `(pages, header)` where pages is a list of 2-D arrays rather than a
    stacked one, because pages of different shapes are a real TIFF and the caller
    should be the thing that rejects them. **Returns `None` — not a pair of them —
    if Escape was pressed**, because ij1 returns `null` there and a caller that
    unpacks before testing should fail loudly rather than carry two Nones forward.

    The loop is `Opener.openTiffStack`'s (`Opener.java:844-890`), and three of its
    lines are the reason this is a loop at all rather than one call into `tifffile`:

        IJ.resetEscape();                                          // :844
        for (...) {
            if (!silentMode) IJ.showStatus("Reading: "+(i+1)+"/"+n);  // :848-849
            if (IJ.escapePressed()) {IJ.beep(); IJ.showProgress(1.0); return null;}
            ...
            IJ.showProgress(i, info.length);                       // :889
        }
        IJ.showProgress(1.0);                                      // :901

    `resetEscape` here is not redundant with `Executer`'s: a file can be opened by
    something that is not a menu command, and a stale flag would abandon the read
    before it started. `silentMode` is ij1's own field (`Opener.java:57`), set when a
    scripted open should not narrate.
    """
    import tifffile

    if slice_index is None:
        IJ.reset_escape()                                         # :844
    out = []
    # `str()` on a path and the object itself on a stream. tifffile takes either, and
    # the `read` test is how a `pathlib.Path` is told from a `BytesIO` without
    # importing `io` to isinstance against.
    target = source if hasattr(source, "read") else str(source)
    try:
        tf_ctx = tifffile.TiffFile(target)
    except OSError as e:
        if slice_index is not None:
            msg = str(e) or type(e).__name__
            IJ.error("Open TIFF", msg)                            # :959-963
            return None
        raise
    except tifffile.TiffFileError:
        if slice_index is not None:
            return None                                           # :965
        raise
    with tf_ctx as tf:
        pages = tf.pages
        try:
            indexes = page_selector(tf) if pages and page_selector is not None else None
            first = int(indexes[0]) if indexes is not None else 0
            plane_info = None
            if pages and slice_index is not None and tf.is_ome:
                if name is None and isinstance(source, (str, os.PathLike)):
                    name = pathlib.Path(source).name
                plane_info = _ome_tiff_plane(tf, name, slice_index)
                if plane_info is not None:
                    first = plane_info.ifd
            header = read_header(tf, pages[first]) if pages else TiffHeader()
            header.ome_plane = plane_info
            if (indexes is not None or plane_info is not None) and header.ome_xml:
                header.description = header.ome_xml
        except OSError as e:
            if slice_index is not None:
                msg = str(e) or type(e).__name__
                IJ.error("Open TIFF", msg)                        # :959-963
                return None
            raise
        if slice_index is not None:
            if not pages:
                return None                                       # :965
            # len(pages) walks the whole IFD chain. For a valid index only
            # follow links as far as the requested page.
            series = None
            if header.created_by_imagej and plane_info is None:
                multiple = getattr(pages, "is_multipage", None)
                if multiple is None:  # Older tifffile
                    multiple = len(pages) > 1
                elif multiple:
                    # A truncated ImageJ stack can have a dangling next-IFD link;
                    # probe page 1 and fall back to len(pages) only on corruption
                    # so tifffile cleans its page cache before tf.series runs.
                    try:
                        _ = pages[1]
                    except (IndexError, tifffile.TiffFileError):
                        multiple = len(pages) > 1
                if not multiple:
                    series = _imagej_stack_series(tf, header)
            if series is not None:
                n_images = _imagej_series_n_planes(series, pages[0])
                if slice_index < 1 or slice_index > n_images:     # :968-969
                    raise ValueError(f"N out of 1-{n_images} range")
                comp = int(pages[0].compression)
                refuse_compression(comp, slice_index)
                return [_imagej_plane(tf, pages[0], series, slice_index - 1)], header
            if slice_index < 1:                                   # :975-976
                raise ValueError(f"N out of 1-{len(pages)} range")
            idx = plane_info.ifd if plane_info is not None else slice_index - 1
            try:
                page = pages[idx]
            except IndexError:
                raise ValueError(f"N out of 1-{len(pages)} range") from None
            comp = int(page.compression)
            refuse_compression(comp, slice_index)
            try:
                plane = page.asarray()
            except ValueError:
                if comp != TIFF_LZW:
                    raise
                try:
                    plane = _decode_lzw_page(source, idx)
                except Exception as exc:
                    raise CompressionNotAvailable(
                        f"page {slice_index} is LZW-compressed (TIFF compression {comp}) and "
                        "could not be decoded without `imagecodecs`: run "
                        '`pip install "fijera[codecs]"` to install LZW codec support. '
                        f"ADR 0012 ({exc})"
                    ) from exc
            return [plane], header
        # #52 removed a `refuse_file_type(header.file_type)` here, whose one arm was
        # RGB48. It is now read (`rgb48_channels`), and there is no second type ADR 0012's
        # reader has to stop on the header alone — `_image_type` refuses on the array's
        # own dtype and shape, which is where the remaining gaps are.
        native_bo = "<" if sys.byteorder == "little" else ">"
        # tifffile's `out=` path double-byteswaps foreign-endian samples on
        # seekable streams without `readinto` (e.g. mmap.mmap / custom streams).
        stream_ok_for_swap = not hasattr(source, "read") or callable(getattr(source, "readinto", None))
        n = len(indexes) if indexes is not None else len(pages)
        if indexes is None and n == 1 and header.created_by_imagej:
            series = _imagej_stack_series(tf, header)
            if series is not None:
                n_images = _imagej_series_n_planes(series, pages[0])
                if not silent_mode:
                    IJ.show_status(f"Reading: 1/{n_images}")
                if IJ.escape_pressed():
                    IJ.beep()
                    IJ.show_progress(1.0)
                    return None
                refuse_compression(int(pages[0].compression), 1)
                planes = list(series.asarray().reshape((n_images, *pages[0].shape)))
                IJ.show_progress(1.0)
                return planes, header
        if (
            silent_mode
            and n > 1
            and IJ.progress_listener is None
            and not IJ.escape_pressed()
            # A series may already be reordered or omit some physical IFDs.
            and indexes is None
            and not header.ome_xml
            and tf.series
            and len(tf.series) == 1
        ):
            s0 = tf.series[0]
            p0 = pages[0]
            comp0 = int(p0.compression)
            if (
                s0.ndim >= 3
                and s0.shape[0] == n
                and s0.shape[1:] == p0.shape
                and s0.dtype == p0.dtype
                and comp0 != TIFF_LZW
                and all(int(pg.compression) == comp0 for pg in pages)
            ):
                refuse_compression(comp0, 1)
                can_out = (
                    s0.dtype.itemsize == 1
                    or tf.byteorder == native_bo
                    or stream_ok_for_swap
                )
                arr = s0.asarray(out=np.zeros(s0.shape, dtype=s0.dtype)) if can_out else s0.asarray()
                IJ.show_progress(1.0)
                return list(arr), header
        stack = None
        selected = (pages[int(idx)] for idx in indexes) if indexes is not None else pages
        for i, page in enumerate(selected):
            if not silent_mode:
                IJ.show_status(f"Reading: {i + 1}/{n}")            # :848-849
            if IJ.escape_pressed():                               # :850-854
                IJ.beep()
                IJ.show_progress(1.0)
                return None
            comp = int(page.compression)
            refuse_compression(comp, i + 1)
            # Keep progress, cancellation and selected page order, but decode
            # matching pages straight into the eventual ImagePlus storage.
            # Bound speculative allocation for files with unlike pages.
            if (
                i == 0
                and n > 1
                and page.dtype is not None
                and (page.dtype.itemsize == 1 or tf.byteorder == native_bo or stream_ok_for_swap)
                and n * page.nbytes <= tf.filehandle.size
            ):
                stack = np.zeros((n, *page.shape), dtype=page.dtype)
            try:
                if stack is not None and page.shape == stack.shape[1:] and page.dtype == stack.dtype:
                    plane = page.asarray(out=stack[i])
                else:
                    plane = page.asarray()
            except ValueError:
                if comp != TIFF_LZW:
                    raise
                try:
                    plane = _decode_lzw_page(source, int(page.index))  # ImageReader.java:948-949
                except Exception as exc:
                    raise CompressionNotAvailable(
                        f"page {i + 1} is LZW-compressed (TIFF compression {comp}) and "
                        "could not be decoded without `imagecodecs`: run "
                        '`pip install "fijera[codecs]"` to install LZW codec support. '
                        f"ADR 0012 ({exc})"
                    ) from exc
            out.append(plane)
            IJ.show_progress_index(i, n)                          # :889
    IJ.show_progress(1.0)                                         # :901
    return out, header


def _decode_lzw_page(source, index: int) -> np.ndarray:
    """Decode LZW-compressed TIFF frame `index` via Pillow (`ImageReader.java:948-949`).

    `tifffile` raises `ValueError` on `TIFF_LZW` when `imagecodecs` is absent;
    `Pillow>=10` (a baseline dependency since #57) bundles `libtiff` and decodes
    both plain LZW and horizontal differencing (`predictor=2`) to the same pixels
    Fiji does (`tools/tiff_compressed.py`).
    """
    from PIL import Image

    def frame(im):
        im.seek(index)
        arr = np.asarray(im)
        # A big-endian file comes back as `>u2`; tifffile hands back native order, so match it.
        return arr.astype(arr.dtype.newbyteorder("="), copy=True)

    if hasattr(source, "read"):
        pos = source.tell()
        try:
            source.seek(0)
            with Image.open(source) as im:
                return frame(im)
        finally:
            source.seek(pos)
    with Image.open(source) as im:
        return frame(im)


def get_file_type(path) -> int:
    """Opener.getFileType, Opener.java:1305-1428 — the whole switch.

    `IOException` is `UNKNOWN` and not a raise (`:1315-1317`), which is how a
    directory or an unreadable file reaches the import's skip rather than its
    error.
    """
    path = pathlib.Path(path)
    try:
        with path.open("rb") as fh:
            buf = fh.read(132)
    except OSError:
        return UNKNOWN                                    # :1315-1317
    return get_file_type_bytes(buf, path.name)


def get_file_type_bytes(buf: bytes, name: str = "") -> int:
    """The sniff itself, on the 132 bytes ij1 reads plus the file's own name.

    Split out from the file access so it can be tested without one — ij1 has no
    such split, and the byte order of the tests below is why it is worth having.
    `name` defaults to empty rather than being required: every branch that reads it
    is a suffix test, and an empty name matches none of them, so a caller with only
    bytes still gets every byte-decided answer.

    **The order is the rule.** ij1 sniffs in one fixed sequence and several
    branches only ever fire because an earlier one did not: the combined
    TIFF-and-DICOM test precedes the TIFF one, `.msr` returns `UNKNOWN` before any
    byte is looked at, and the printable-prefix `TEXT` test at `:1408-1416` sits
    *below* every suffix test — so a `.csv` is a `TABLE` and a `.json` holding the
    same characters is `TEXT`. Both come back null from `openImage` and the import
    skips them either way, which is why the fixture folder's two sidecars behave
    identically for two different reasons.

    Four flags are **not** transcribed, and each would only ever *widen*
    `UNKNOWN`: `openUsingPlugins` (`:1305-1306`), `bioformats` and
    `doNotUseBioFormats` (`:1334-1341`) and `Prefs.skipRawDialog` (`:1425`). With
    Bio-Formats out of scope (ADR 0012) the `.ome.tif` and `.flex` arms would
    misroute a file PyFiji can read to a reader it does not have, so they are left
    off and named here instead.

    `is.read(buf, 0, 132)` ignores its return value, so a file shorter than 132
    bytes leaves the tail zero-filled — which is the only reason the DICOM test at
    `buf[128]` does not throw. Reproduced by padding.
    """
    buf = buf[:132] + b"\0" * max(0, 132 - len(buf))
    b0, b1, b2, b3 = buf[0], buf[1], buf[2], buf[3]

    # Opener.java:1323-1324 — by name, before any byte.
    if name.endswith(".msr") or name.endswith(".MSR"):
        return UNKNOWN
    # Opener.java:1327-1329 — GE Senographe's TIFF+DICOM, tested first.
    if (buf[128:132] == b"DICM"
            and ((b0 == 73 and b1 == 73) or (b0 == 77 and b1 == 77))):
        return TIFF_AND_DICOM
    if name.endswith(".lsm"):                             # :1332-1333
        return UNKNOWN
    # Opener.java:1340-1345. ij1's two comments here are swapped; these are "II"
    # little-endian and "MM" big-endian respectively. BigTIFF uses magic 43
    # (`II+\0` / `MM\0+`) in place of classic TIFF's 42.
    if b0 == 73 and b1 == 73 and b2 in (42, 43) and b3 == 0:
        return TIFF
    if b0 == 77 and b1 == 77 and b2 == 0 and b3 in (42, 43):
        return TIFF
    if b0 == 255 and b1 == 216 and b2 == 255:             # :1348-1349
        return JPEG
    if b0 == 71 and b1 == 73 and b2 == 70 and b3 == 56:   # :1352-1353 — "GIF8"
        return GIF

    # :1355 — and everything below it tests the **lowercased** name. So a `.CSV`
    # is a TABLE from here on but a `.MSR` had to be spelled both ways above.
    lower = name.lower()

    if buf[128:132] == b"DICM" or lower.endswith(".dcm"):  # :1358-1360
        return DICOM
    # :1363-1364 — ACR/NEMA by its first tag, with two name exceptions.
    if ((b0 == 8 or b0 == 2) and b1 == 0 and b3 == 0
            and not lower.endswith(".spe") and lower != "fid"):
        return DICOM
    # Opener.java:1366-1368 — "P1", "P4", "P2", "P5", "P3" or "P6" followed by
    # one of four whitespace bytes.
    if b0 == 80 and b1 in (49, 52, 50, 53, 51, 54) and b2 in (10, 13, 32, 9):
        return PGM
    if lower.endswith(".lut"):                            # :1371-1372
        return LUT
    if b0 == 137 and b1 == 80 and b2 == 78 and b3 == 71:  # :1375-1376
        return PNG
    if lower.endswith(".zip"):                            # :1379-1380
        return ZIP
    # :1383-1384 — "SIMP", or a gzipped FITS by name only.
    if ((b0 == 83 and b1 == 73 and b2 == 77 and b3 == 80)
            or lower.endswith(".fts.gz") or lower.endswith(".fits.gz")):
        return FITS
    if lower.endswith((".java", ".txt", ".ijm", ".js", ".bsh", ".py",
                       ".html")):                         # :1387-1389
        return JAVA_OR_TEXT
    if b0 == 73 and b1 == 111:                            # :1392-1393 — "Io"
        return ROI
    # :1396-1397 — "ojj\0", or the suffix. ij1's comment says ObjectJ project.
    if (b0 == 111 and b1 == 106 and b2 == 106 and b3 == 0) or lower.endswith(".ojj"):
        return OJJ
    if lower.endswith((".xls", ".csv", ".tsv")):          # :1400-1401
        return TABLE
    if lower.endswith(".avi"):                            # :1404-1405
        return AVI
    # :1408-1416 — printable-prefix TEXT, over the **first ten bytes** and not the
    # whole 132. Tab, LF and CR are allowed; the padding a short file gets is not,
    # so `b""` is UNKNOWN rather than TEXT.
    if all(c == 9 or c == 10 or c == 13 or 32 <= c <= 126 for c in buf[:10]):
        return TEXT
    if (b0 == 66 and b1 == 77) or lower.endswith(".dib"):  # :1419-1420 — "BM"
        return BMP
    if lower.endswith(".raw"):                            # :1423-1424
        return RAW
    return UNKNOWN


# --------------------------------------------------------------------------
# HandleExtraFileTypes & TIFF postprocessor callback registries (Layer-A seam)
# --------------------------------------------------------------------------
# One-way import boundary: `opener` never imports `pyfiji.ext`. Layer B
# registers callbacks here via `register_extra_reader` /
# `register_tiff_postprocessor`, keeping `ij1/` free of extension imports.
_REGISTRY_LOCK = threading.RLock()
_EXTRA_READERS: list = []
_TIFF_POSTPROCESSORS: list = []


def register_extra_reader(fn):
    """Register a `HandleExtraFileTypes` callback `(path: Path) -> ImagePlus | None`.

    Idempotent: registering the same callable twice keeps a single entry.
    Callbacks run in registration order; the first non-`None` return wins.
    """
    with _REGISTRY_LOCK:
        if fn not in _EXTRA_READERS:
            _EXTRA_READERS.append(fn)
    return fn


def unregister_extra_reader(fn) -> bool:
    """Remove a previously registered extra reader; returns whether it was present."""
    with _REGISTRY_LOCK:
        try:
            _EXTRA_READERS.remove(fn)
            return True
        except ValueError:
            return False


def clear_extra_readers() -> None:
    """Remove all registered extra readers (primarily for test isolation)."""
    with _REGISTRY_LOCK:
        _EXTRA_READERS.clear()


def with_tiff_page_selector(selector):
    """Pair a stack postprocessor with its pre-decode `selector(tf, name)`.

    The first selector returning a selection supplies its `ifds` in logical
    stack order and receives the selection back as `selection=` on its own
    postprocessor. Registering or removing the callback controls both steps.
    """
    def decorate(fn):
        fn.tiff_page_selector = selector
        return fn

    return decorate


def register_tiff_postprocessor(fn):
    """Register a post-TIFF callback `(imp, path, ome_xml) -> ImagePlus | None`.

    Idempotent. Called after `_open_tiff` attaches `file_info`. Returning a
    non-`None` value replaces `imp`; returning `None` keeps `imp` (in-place).

    Use `@with_tiff_page_selector(...)` to select pages before stack decoding.
    """
    with _REGISTRY_LOCK:
        if fn not in _TIFF_POSTPROCESSORS:
            _TIFF_POSTPROCESSORS.append(fn)
    return fn


def unregister_tiff_postprocessor(fn) -> bool:
    """Remove a previously registered TIFF postprocessor; returns whether present."""
    with _REGISTRY_LOCK:
        try:
            _TIFF_POSTPROCESSORS.remove(fn)
            return True
        except ValueError:
            return False


def clear_tiff_postprocessors() -> None:
    """Remove all registered TIFF postprocessors (primarily for test isolation)."""
    with _REGISTRY_LOCK:
        _TIFF_POSTPROCESSORS.clear()


def _try_extra_readers(path: pathlib.Path):
    with _REGISTRY_LOCK:
        readers = tuple(_EXTRA_READERS)
    for reader in readers:
        imp = reader(path)
        if imp is not None:
            return imp
    return None


def _run_tiff_postprocessors(imp, source, ome_xml: str | None, postprocessors):
    path = pathlib.Path(source) if isinstance(source, (str, os.PathLike)) else None
    for fn in postprocessors:
        updated = fn(imp, path, ome_xml)
        if updated is not None:
            imp = updated
    return imp


def get_path():
    """Opener.getPath, Opener.java:417-425 — file dialog returning full path or None."""
    od = open_dialog.OpenDialog("Open", "")               # :418
    directory = od.get_directory()                        # :419
    name = od.get_file_name()                             # :420
    if name is None:                                      # :421
        return None                                       # :422
    return directory + name                               # :424


def open_text_image(directory, name):
    """Opener.openTextImage, Opener.java:427-433 — open a text file as a float ImagePlus."""
    from pyfiji.ij1.text_reader import TextReader

    path = _with_separator(str(directory)) + name if directory else str(name)
    tr = TextReader()                                     # :430
    ip = tr.open_path(path)                               # :431
    return ImagePlus(name, ip, GRAY32) if ip is not None else None   # :432


def _open_roi(path):
    """`RoiReader.openRoi` (`RoiReader.java:23-45`), reached by `Opener.open` (`:122-124`)."""
    from pyfiji.ij1.window_manager import WindowManager

    p = pathlib.Path(path)
    try:
        roi = roi_decoder.decode(p.read_bytes(), name=p.name)
    except (OSError, ValueError) as exc:
        msg = str(exc) or type(exc).__name__
        IJ.error("ROI Reader", msg)
        return None
    rx, ry, rw, rh = roi.bounds_rect()
    img = WindowManager.current_image
    if img is None or img.width < (rx + rw) or img.height < (ry + rh):
        w = max(1, int(rx + rw + 10))
        h = max(1, int(ry + rh + 10))
        img = ImagePlus(p.name, np.zeros((h, w), dtype=np.uint8), GRAY8)
        img.show()
    img.set_roi(roi)
    return img


def open_image(path, n=None, silent_mode=False):
    """Opener.openImage, Opener.java:234-258 — an ImagePlus, not shown.

    `Opener.openImage` returns without displaying anything, which is why a scripted
    measurement can drive it with no window (`tools/convert_reference.js` depends on
    that). Showing is the caller's job.

    When `n` is given (`Opener.openImage(String, int)`, `Opener.java:250-258`), opens
    only the 1-based `n`-th slice of a TIFF stack (raising `ValueError` if `path` is not
    a TIFF or `n` is out of range).

    **Returns `None` if the read was cancelled**, which is not an error and is not
    raised: `openTiffStack` returns null and its caller reports the file as
    unopenable (`Opener.java:851-853`, `:902-903`). A malformed file still raises —
    the difference is that the user asked for one and not the other.

    Dispatch is on the file's own bytes and never on its extension, as ij1's is:
    the team's `.tif` fixture and a `.pgm` differ in four bytes, not in a name.
    """
    from pyfiji.ij1 import avi_reader, pgm_reader

    if n is not None:                                     # Opener.java:250-258
        if path is None or path == "":                    # :251
            path = get_path()                             # :252
        if path is None:                                  # :253
            return None
        file_type = get_file_type(path)                   # :254
        if file_type != TIFF:                             # :255
            raise ValueError("Opener: TIFF file required")  # :256
        return open_tiff(path, n=n, silent_mode=silent_mode)  # :257

    if isinstance(path, str) and ("://" in path or "file:/" in path):  # :239-240
        return open_url(path)

    path = pathlib.Path(path)
    file_type = get_file_type(path)
    if file_type == TIFF:
        return open_tiff(path, silent_mode=silent_mode)
    if file_type in (DICOM, TIFF_AND_DICOM):     # Opener.java:338-340
        from pyfiji.ij1 import dicom

        imp = dicom.open_dicom(path.read_bytes(), path.name)
        if imp is not None and imp.width != 0:
            if imp.file_info is not None and imp.file_info.directory is None:
                imp.file_info.directory = _with_separator(str(path.resolve().parent))
            return imp
        return None
    if file_type == PGM:
        return pgm_reader.run(path)
    if file_type == ZIP:                         # Opener.java:365-366
        return open_zip(path, silent_mode)
    if file_type == JPEG:                        # Opener.java:353-354
        return open_jpeg_or_gif(_with_separator(str(path.parent)), path.name)
    if file_type == PNG:                         # Opener.java:359-360
        return open_using_image_io(path)
    if file_type == AVI:                         # Opener.java:367-371
        # **Five statements, and the fourth is where this door differs from the menu row's.**
        # `displayDialog(!IJ.macroRunning())` is `macroRunning` and *not* `isMacro`, which is
        # the distinction `ij.macro_running`'s own docstring is about: the flag is true only
        # inside `IJ.run`, `IJ.open`, `IJ.openImage` and `IJ.newImage`, so a click on
        # `File ▸ Open...` arrives with it **false** and ij1 shows `AVI_Reader`'s own
        # parameters dialog on top of the file the user already chose. A macro's
        # `open("x.avi")` arrives with it true and takes the silent arm.
        #
        # `run(path)` with a non-empty `arg` is what makes `:343`'s `arg.equals("")` false,
        # so this door builds the image and does **not** show it — which is `openImage`'s
        # whole contract and why `Opener.open` is the one that calls `imp.show()`.
        #
        # Graded against `docs/wayfinder/avi-reader-run.tsv` over 54 of its 128 rows; the
        # other 74 are `avi_reader.ARM_GAPS`' two priced arms and the 14 specimens ij1's own
        # `run:318` stops on. `getImagePlus()` is `None` on every path `run` returns early
        # from, and ij1's `case AVI:` returns that null unexamined — unlike `case BMP:` two
        # cases above it (`:361-363`), which dereferences `imp.getWidth()` with no null test
        # where `case GIF:` and `case PNG:` both have one.
        reader = avi_reader.AVI_Reader()         # :367
        reader.set_virtual(True)                 # :368
        reader.display_dialog_(not IJ.macro_running())        # :369
        reader.run(str(path))                    # :370
        return reader.get_image_plus()           # :371
    if file_type == GIF:                         # Opener.java:355-356
        return _open_gif(path)
    if file_type == BMP:                         # Opener.java:361-363
        imp = _try_extra_readers(path)
        if imp is not None:
            return imp
        return _open_bmp(path)
    if file_type == FITS:                        # Opener.java:364-365
        from pyfiji.ij1 import fits_reader
        return fits_reader.run(path)
    if file_type == JAVA_OR_TEXT:                # Opener.java:372-376
        if path.name.endswith(".txt"):
            return open_text_image(_with_separator(str(path.parent)), path.name)
        return None
    if file_type in (UNKNOWN, TEXT):             # Opener.java:377-387
        if not path.exists():                    # Opener.java:403-405
            return None
        return _try_extra_readers(path)
    return None                                  # Opener.java:388-389


def is_full_path(path) -> bool:
    """Opener.isFullPath, Opener.java:287-292 — five tests, all substring or prefix.

        return path.startsWith("/") || path.startsWith("\\")
            || path.contains(":\\") || path.contains(":/") || path.contains("://");

    **Not `os.path.isabs`.** `C:x` is absolute to Windows and not to this rule, and
    `//host/share` is absolute to this rule on every platform including the Unix ij1
    ran on. So it is transcribed rather than delegated: a caller reaching this from
    `make_full_path` is asking *"would ij1 prepend the default directory"*, which is a
    question about ij1's five tests and not about the filesystem.
    """
    if path is None:
        return False                                      # :288-289
    return (path.startswith("/") or path.startswith("\\")
            or ":\\" in path or ":/" in path or "://" in path)      # :291


def make_full_path(path):
    """Opener.makeFullPath, Opener.java:274-285 — a relative path against the dialog's.

    Two fallbacks and the order matters: the **default directory** first, and only if
    that is null the working directory. So on a fresh launch with no `dir.image` a
    relative path resolves against the process's cwd, and on any later one against
    wherever the user last opened something. Both arms are live in PyFiji because
    `open_dialog.get_default_directory` can return `None`.

    The concatenation is bare (`:279`) — no separator is inserted — which is why
    `set_default_directory` runs its argument through `IJ.add_separator` first.
    """
    if path is None:
        return path                                       # :275-276
    if not is_full_path(path):                            # :277
        default_dir = open_dialog.get_default_directory()  # :278
        if default_dir is not None:                       # :279
            path = default_dir + path                     # :280
        else:
            path = str(pathlib.Path(path).absolute())     # :282
    return path


def get_name(path):
    """Opener.getName, Opener.java:1118-1126 — the name half of a path split.

    An instance method in ij1 that reads and writes no field, so it is a module
    function here. `SaveDialog.isMacro` (`SaveDialog.java:72-74`) is the caller that
    matters: it makes a whole `new Opener()` to call this and `get_dir` once each,
    which is why the pair is transcribed together rather than folded into one.

    **`i>0` and not `i>=0`** (`:1122`), the same one character
    `open_dialog.decode_path` turns on: `/f.tif` has its separator at index 0 and
    comes back whole, name `/f.tif`, directory `""`.
    """
    i = path.rfind("/")                                   # :1119
    if i == -1:                                           # :1120
        i = path.rfind("\\")                              # :1121
    if i > 0:                                             # :1122
        return path[i + 1:]                               # :1123
    return path                                           # :1125


def get_dir(path):
    """Opener.getDir, Opener.java:1128-1136 — the directory half, **including the separator**.

    `OpenDialog.decodePath` (`OpenDialog.java:190-201`) is the same six lines writing
    two fields instead of returning one, and the duplication is ij1's: a caller that
    wants both halves splits the path twice. `SaveDialog.isMacro` is such a caller.
    """
    i = path.rfind("/")                                   # :1129
    if i == -1:                                           # :1130
        i = path.rfind("\\")                              # :1131
    if i > 0:                                             # :1132
        return path[:i + 1]                               # :1133
    return ""                                             # :1135


def open_results_table(path):
    """`Opener.openResultsTable(String)`, `Opener.java:1256-1266` — static, void, and
    `File ▸ Import ▸ Results... `'s whole arm (`SimpleCommands.java:24` passes `""`).

    Three statements under a `catch`, and the two in the middle are what separate this from
    `open_table` below:

        rt.showRowNumbers(true);                                       :1260
        rt.show("Results");                                            :1261

    **The title is forced and so is the row-number column**, so this door always lands on
    `ResultsTable.show`'s *Results* arm — the singleton panel `IJ.getTextPanel` opens — and
    always grows the leading `" ,"` in the rendered headings. `open_table` forces neither,
    which is why the two statics are two and not one with an argument.

    `showRowNumbers(true)` here is **not** redundant with `show`'s own `:1074-1075`: that one
    is guarded on `showRowNumbersSet`, and `ResultsTable.open` has already set the flag at
    `:1277` from whether the *path* contains `"Results"`. So a table opened from
    `o.tif` arrives with the flag set and row numbers *off*, and this line is the only thing
    that turns them back on.

    **The catch is `IOException` and the message is the exception's**, `:1263-1264`.
    `IJ.error` records and logs here and aborts a running macro, which is ij1's behaviour
    for this call and not a substitution — `ij1/results_table.open2` is the same catch one
    class down and the two do not share it, because ij1's do not.
    """
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.results_table import ResultsTable

    try:
        rt = ResultsTable.open(path)                      # :1258
        if rt is not None:                                # :1259
            rt.show_row_numbers(True)                     # :1260
            rt.show("Results")                            # :1261
    except OSError as e:                                  # :1263-1264
        IJ.error("Open Results", str(e))


def open_table(path):
    """`Opener.openTable(String)`, `Opener.java:1269-1290` — `File ▸ Import ▸ Table... `.

    The same two reads as `open_results_table` with a different name on the window, and the
    name is the whole of the difference a user sees: `show(name)` with anything but
    `"Results"` takes `ResultsTable.show`'s *other* arm, which looks the title up on the
    window registry and builds a `TextWindow` itself rather than appending into the
    singleton panel. That is why `command-effects.tsv:52` moves `wins` and nothing else
    while `:51` moves `rtn`, `rthead` and `rt` and not `wins`: one row makes a window and
    the other writes into one that is already there.

    **`Results.` folds back to `Results` and nothing else does** (`:1280-1282`). The test is
    `startsWith`, not an equality against `"Results.csv"`, so `Results.anything` opens into
    the system panel — and a file called `MyResults.csv` does not, because `getName` has
    already stripped the directory and the prefix test is anchored.

    **This static shows its own `OpenDialog` and `ResultsTable.open` shows another one**
    (`:1272`, against `ResultsTable.java:1204`). They are two different dialogs with two
    different titles, and only one of them can be reached on a given call: an empty path
    takes this one and then passes a non-empty path down. `open_results_table` above has no
    dialog of its own and therefore always reaches the other.
    """
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.open_dialog import OpenDialog
    from pyfiji.ij1.results_table import ResultsTable

    name = ""                                             # :1270
    if path is None or str(path) == "":                   # :1271-1278
        od = OpenDialog("Open Table...")                  # :1272
        directory = od.get_directory()                    # :1273
        name = od.get_file_name()                         # :1274
        if name is None:                                  # :1275-1276
            return
        path = directory + name                           # :1278
    else:
        name = get_name(str(path))                        # :1280
        if name.startswith("Results."):                   # :1281-1282
            name = "Results"
    try:
        rt = ResultsTable.open(path)                      # :1285
        if rt is not None:                                # :1286
            rt.show(name)                                 # :1287
    except OSError as e:                                  # :1288-1289
        IJ.error("Open Table", str(e))


def looks_extensionless(s: str) -> bool:
    """*"no extension"* by the last dot — **six lines that appear twice in ij1**.

        int lastSlash = s.lastIndexOf("/");
        if (lastSlash==-1) lastSlash = 0;
        int lastDot = s.lastIndexOf(".");
        if (lastDot==-1 || lastDot<lastSlash || (s.length()-lastDot)>6)
            return true;  // no extension
        else
            return false;

    Byte for byte the tail of **`URLOpener.noExtension`** (`URLOpener.java:115-121`) and
    of **`Opener.isText`** (`Opener.java:299-305`), with a different extension list in
    front of each. #56 transcribed the first without noticing the second; this is the
    shared half, cited to both sites, so the rule has one home and the two callers differ
    only in their prefix.

    Three clauses, and `url_opener.no_extension`'s docstring holds the discrimination
    work: which specimen separates the directory clause from the length rule, why `>6`
    counts the dot so `.tiff` at five is an extension and `.tiffff` at seven is not, and
    the **proof** that resetting `lastSlash` from -1 to 0 cannot change any answer.
    """
    last_slash = s.rfind("/")                             # :299 / URLOpener.java:115
    if last_slash == -1:                                  # :300 / :116 — inert, see above
        last_slash = 0
    last_dot = s.rfind(".")                               # :301 / :117
    return (last_dot == -1 or last_dot < last_slash       # :302 / :118
            or (len(s) - last_dot) > 6)


def is_text(path: str) -> bool:
    """Opener.isText, Opener.java:294-306 — *"open this in an editor, not a window"*.

    Eight extensions and a trailing slash (`:295-298`), then `looks_extensionless`. Only
    ever consulted for a **URL** (`open`'s `:88`), which is why the trailing-slash test
    looks necessary: `http://host/dir/` is a page and not a file.

    **The trailing-slash test is inert, and here is the proof.** `looks_extensionless`
    returns `True` for *every* string ending in `/`. If the string ends in `/` then a slash
    exists, so `last_slash` is `len(s)-1`; a dot can only be at an index below that, so
    either `last_dot == -1` (the first clause returns) or `last_dot < last_slash` (the
    second does). No input can distinguish `endsWith("/") || looks_extensionless(s)` from
    `looks_extensionless(s)` alone. Transcribed because it is ij1's line, and recorded as
    inert with the proof rather than as a claim — the same shape `no_extension`'s
    `lastSlash` reset carries, and the second such line the two duplicated halves have
    between them. A mutation sweep found it by deleting the test and surviving;
    `test_the_trailing_slash_test_is_inert_and_here_is_the_sweep` is the proof as an
    assertion.

    `.htm` is in this list and **not** in `getFileType`'s (`:1387-1389`), which has
    `.html` alone — so a local `page.htm` sniffs as `TEXT` by the printable-prefix test
    at `:1408-1416` while a `page.html` is `JAVA_OR_TEXT` by name. Both come back null
    from `openImage`; the difference is which `case` of `open`'s switch reports them.
    """
    if path.endswith((".txt", ".ijm", ".java", ".js", ".html", ".htm", ".bsh",
                      ".py", "/")):                       # :295-298
        return True
    return looks_extensionless(path)                      # :299-305


#: `Opener.java:132` — `int maxSize = 250000`, the size ceiling below which
#: `open(String)` sends a `JAVA_OR_TEXT` or `TEXT` file to `Editor` rather than
#: `TextWindow` (the `:134-138` Windows 95/98/Me `60000` ceiling is omitted under
#: ADR 0001).
MAX_EDITOR_SIZE = 250000


def open_text_url(url: str) -> None:
    """Opener.openTextURL, Opener.java:542-562 — open a text URL in an Editor."""
    from pyfiji.ij1 import editor

    if url.endswith((".pdf", ".zip")):                         # :543
        return                                                 # :544
    text = IJ.open_url_as_string(url)                          # :545
    if text is not None and text.startswith("<Error: "):       # :546
        IJ.error("Open Text URL", text)                        # :547
        return                                                 # :548
    name = url[7:]                                             # :550
    index = name.rfind("/")                                    # :551
    length = len(name)                                         # :552
    if index == length - 1:                                    # :553
        name = name[:length - 1]                               # :554
    elif index != -1 and index < length - 1:                   # :555
        name = name[index + 1:]                                # :556
    name = name.replace("%20", " ")                            # :557
    ed = editor.open_editor(options=editor.get_options(name))  # :558
    if ed is not None:
        ed.set_size(600, 300)                                  # :559
        ed.create(name, "" if text is None else text)          # :560
    IJ.show_status("")                                         # :561


def open(path=None):
    """Opener.open — **both overloads**, and ij1's own File ▸ Open... entry point.

    ij1 has two methods called `open`, and Python has one name, so the argument's
    absence selects the body. `prefs.set` already carries the same `noqa` for the same
    reason: a transcription is worth more than avoiding a shadow, and this module calls
    the builtin `open` nowhere.

    `open()` — **Opener.open, Opener.java:67-77.** Its javadoc calls it *"the method
    that ImageJ's File/Open command uses to open files"*, and that is exactly what it
    is: four lines of dialog and one call into the overload below.

        OpenDialog od = new OpenDialog("Open", "");
        String directory = od.getDirectory();
        String name = od.getFileName();
        if (name!=null) { ... open(path); if (!error) Menus.addOpenRecentItem(path); }

    The `""` second argument is not the same as `null` and it matters: `OpenDialog(title,
    path)` treats blank and null alike (`:46`), so both show the dialog — but the blank
    is what lets a **macro** supply `path=` instead, which is how #43's effect sweep
    measured this row with no dialog at all. `command-effects.tsv`'s row for
    `File ▸ Open...` is that branch.

    **`name==null` is the cancel** (`:71`), and it is the only thing a cancel does here:
    no message, no status change, no log line. `open_dialog.OpenDialog.get_file_name`
    returns `None` for exactly the two ij1 cases — the user dismissed the dialog, or
    `getFile()` came back null — so the guard transcribes to `is not None`.

    NOT TRANSCRIBED, and named because each is a decision rather than an omission:

    * **`:75`, `Menus.addOpenRecentItem(path)`.** `File ▸ Open Recent` is #61's declared
      out-of-scope, and with it goes `Opener.error` (`:73`, `:169`) — the field's only
      reader is this guard and `openAndAddToRecent`'s return. So the flag would be a
      field nothing consults, which is a worse lie than an absence: this returns the
      `ImagePlus` it showed instead, and the caller that wants Open Recent will need the
      flag and the menu together.

    `open(path)` — **Opener.open(String), Opener.java:86-173.** Five things before the
    read and a nine-case switch after it. For `.txt` (`Opener.java:101-102`) and files
    whose `getFileType` is `JAVA_OR_TEXT` or `TEXT` (`Opener.java:103-106, 125-144`),
    it opens `TextWindow` when Alt is held (`:126-130`) or file size reaches
    `MAX_EDITOR_SIZE` (`:131-139, 142-143`), and otherwise opens `Editor`
    (`:139-141`). For image types, `open_image` reads and `imp.show()` displays; the
    switch handles the remaining non-image cases (`LUT`, `ROI`, `JAVA_OR_TEXT`, `TEXT`,
    `OJJ`, `TABLE`, `RAW`, and `UNKNOWN`).
    """
    if path is None:
        # ---- Opener.open(), :67-77
        od = open_dialog.OpenDialog("Open", "")           # :68
        directory = od.get_directory()                    # :69
        name = od.get_file_name()                         # :70
        if name is None:                                  # :71 — the cancel, silently
            return None
        return open(directory + name)                     # :72-74

    # ---- Opener.open(String), :86-173
    is_url = "://" in path or "file:/" in path            # :87
    if is_url and is_text(path):                          # :88
        open_text_url(path)                               # :89
        return None                                       # :90
    if path.endswith((".jar", ".class")):                 # :92
        # **This was a hand-written sentence until
        # [#339](https://github.com/aseeber/PyFiji/issues/339), and it named the wrong gap
        # for two of the three shapes it covers.** It said the arm *"copies it into the
        # plugins folder and calls Menus.updateImageJMenus"*, and
        # `PluginInstaller.install`'s destination fork (`PluginInstaller.java:61-91`) sends
        # a `.class`, and a `.jar` whose name carries an underscore, to an
        # `ij.io.SaveDialog` at `:86` — eleven lines above that call. Only a library jar,
        # a `.jar` with no underscore, takes an arm that reaches it.
        #
        # So the call ij1 makes is the honest form of the sentence: `plugin_installer` is
        # the one place the three arms are separated, and a reader gets the gap their own
        # path actually meets. `NotTranscribed` still comes out of this statement; what
        # changed is that it is raised by the class `Opener.java:93` names.
        from pyfiji.ij1.plugin_installer import PluginInstaller

        PluginInstaller().install(path)                   # :93
        return None                                       # :94
    path = make_full_path(path)                           # :96
    # `:97-98`, and the guard is ij1's own `silentMode` field. PyFiji has no Opener
    # instance to carry it, and every caller of this function is a click.
    IJ.show_status("Opening: " + path)                    # :98
    imp = None                                            # :100
    if is_url:                                            # :105 -> :239-240
        file_type = UNKNOWN
        imp = open_url(path)
    elif path.endswith(".txt"):                           # :101-102
        file_type = JAVA_OR_TEXT
    else:
        file_type = get_file_type(path)                   # :104-105
        imp = open_image(path)
    if imp is None and is_url:                            # :107-108
        return None
    if imp is not None:                                   # :109
        imp.show()                                        # :114
        return imp
    if file_type == LUT:                                  # :117
        from pyfiji.ij1 import lut_loader

        loader = lut_loader.LutLoader()
        loader.run(path)                                  # :118
        if loader.image is not None and loader.image.width != 0:   # :119
            loader.image.show()                           # :120
            return loader.image
        return None
    if file_type == ROI:                                  # :122
        _open_roi(path)                                   # :123
        return None
    if file_type in (JAVA_OR_TEXT, TEXT):                 # :125-144
        from pyfiji.ij1 import editor, text_window

        if IJ.alt_key_down():                             # :126
            text_window.open_file_window(path, 400, 450)  # :127
            # `:128` — IJ.setKeyUp(KeyEvent.VK_ALT); PyFiji holds no modifier state.
            return None                                   # :129
        p = pathlib.Path(path)                            # :131
        size = p.stat().st_size if p.exists() else 0      # :133
        # `:134-138` — Windows 95/98/Me `60000` ceiling is omitted under ADR 0001.
        if size < MAX_EDITOR_SIZE:                        # :139
            ed = editor.open_editor(                      # :140, Editor(path)
                options=editor.get_options(path))
            if ed is not None:                            # :141
                ed.open(get_dir(path), get_name(path))
        else:                                             # :142
            text_window.open_file_window(path, 400, 450)  # :143
        return None                                       # :144
    if file_type == OJJ:                                  # :145
        raise NotTranscribed(
            f"{path}: ObjectJ_ plugin for .ojj projects is not transcribed "
            "(Opener.java:145-147)")
    if file_type == TABLE:                                # :148
        open_table(path)                                  # :149
        return None
    if file_type == RAW:                                  # :151
        from pyfiji.ij1 import raw

        raw.Raw().run(path)                               # :152
        return None
    if file_type == UNKNOWN:                              # :154-170
        # `IJ.wait(...)` at `:167` is an OS X thread-deadlock workaround and is omitted;
        # so is the `openUsingPlugins` note (`:165-166`), a field this module does not
        # carry; `error = true` (`:169`) is the field `open()`'s docstring already declines.
        p = pathlib.Path(path)                            # :155
        msg = (                                           # :156-158
            "Format not supported or reader plugin not found:"
            if p.exists() else "File not found:"
        )
        display_path = p.name if len(path) > 64 else path  # :160-161
        if len(display_path) <= 64:                       # :162
            msg += " \n" + display_path                   # :163
        IJ.error("Opener", msg)                           # :168
        return None
    return None


def convert_gray_jpeg_to_8_bits(imp):
    """Opener.convertGrayJpegTo8Bits, Opener.java:786-790 — the whole method.

        ImageProcessor ip = imp.getProcessor();
        if (!Prefs.openGrayscaleJpegsAsRGB && ip.getBitDepth()==24 && ip.isGrayscale()) {
            IJ.showStatus("Converting to 8-bit grayscale");
            new ImageConverter(imp).convertToGray8();
        }

    **Three conjuncts, and each one excludes a different group of the eleven JPEG rows.**
    Findings §7.1 measured the split and it is not the one #53's parent ticket implied:

    * `openGrayscaleJpegsAsRGB` reads **false** on the measured JVM (`Prefs.java`'s default),
      so the preference is load-bearing for three rows by being off.
    * `getBitDepth()==24` excludes the four `Nf1` files outright. A one-component JPEG
      arrives from AWT as an `IndexColorModel` image, so ij1 already calls it GRAY8 and
      this cannot run — `bd=8` there is the **decoder's** doing, not this call's.
    * `isGrayscale()` is a full `r==g==b` scan (`color_processor.is_grayscale`) and
      declines the four real-colour rows.

    So it fires on exactly **three of the eleven**: `Dot Blot`, `TEM Filter` and
    `Centipede Drawing (45KB)`. A reader that implemented *"collapse every grey JPEG"*
    would be right on those three and right by a **different route** on the four `Nf1`
    ones — indistinguishable until a `Nf1` JPEG carries a palette that is not the identity
    ramp, which the JDK does not produce. Written as the three-conjunct guard rather than
    as the rule that happens to agree with it.

    `IJ.showStatus` at `:789` is transcribed: it is one of the four seams `executer`
    marshals, and the string is ij1's.
    """
    from pyfiji.ij1 import color_processor, prefs
    from pyfiji.ij1.image_converter import ImageConverter

    if prefs.get(prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB):        # :788
        return
    if imp.bit_depth() != 24:                               # :788
        return
    if not color_processor.is_grayscale(imp.plane()):       # :788
        return
    IJ.show_status("Converting to 8-bit grayscale")         # :789
    ImageConverter(imp).convert_to_gray8()                  # :790


def open_jpeg_or_gif(directory, name):
    """Opener.openJpegOrGif, Opener.java:698-746 — the Toolkit route, fifteen rows.

    `Toolkit.getDefaultToolkit().createImage(dir+name)` (`:700`) reaches
    `sun.awt.image.JPEGImageDecoder` or `GifImageDecoder`, and `awt_image.create_image`
    stands in for both — see that module for why it is not a transcription and what
    evidence ADR 0015 asks of it instead.

    **Package-private in ij1** (`:698`, no modifier), which is why `tools/jdk_decoders.js`
    reaches it by reflection rather than calling it: the probe drives ij1's *real* method
    so that this postlude runs for real instead of being reconstructed.

    THREE THINGS ARE TRANSCRIBED AND ONE OF THEM CANNOT FIRE
    =======================================================
    * **The CMYK catch** (`:703-707`). ij1 wraps `new ImagePlus(name, img)` and turns any
      exception into an `IJ.error` naming CMYK. `awt_image` refuses a `Nf` that is neither
      1 nor 3 with that same citation, so the message survives; what does not survive is
      ij1 returning **null** afterwards, because a refusal here is a gap in this repo and
      not a property of the file (ADR 0012's split, `open_temp_image`'s docstring).
    * **The grey collapse** (`:708-709`) — `convert_gray_jpeg_to_8_bits`, three rows.
    * **The EXIF rotation** (`:716-745`). Measured **not taken on all sixteen rows**:
      `ij.exif` reads `none` for every one, i.e. `ImageInfo.getExifData`
      (`ImageInfo.java:91`) returns null and the rotation cannot run. Worth measuring
      rather than inferring from the dimensions, because a 180-degree rotation would not
      swap them. Refused by name rather than dropped, so a JPEG that *does* carry an
      orientation tag says what is missing instead of opening un-rotated.
    """
    from pyfiji.ij1 import awt_image
    from pyfiji.ij1.image_plus import ImagePlus

    path = pathlib.Path(directory) / name
    raw = path.read_bytes()
    awt = awt_image.create_image(path, raw)                  # :700
    imp = ImagePlus.from_awt_image(name, awt)                # :703
    if imp.image_type == COLOR_RGB:                          # :708
        convert_gray_jpeg_to_8_bits(imp)                     # :709
    imp.file_info = FileInfo(                                # :710-714
        directory=_with_separator(str(directory)), file_name=name,
        file_format=FORMAT_GIF_OR_JPG)
    _apply_exif_orientation(imp, raw)                        # :716-745
    return imp


def _exif_orientation(raw: bytes) -> int | None:
    """Read TIFF IFD0 tag 0x0112 (Orientation, 1..8) from a JPEG APP1/Exif segment."""
    from pyfiji.ij1.awt_image import jpeg_segments

    if raw[:3] != b"\xff\xd8\xff":
        return None
    for marker, payload in jpeg_segments(raw):
        if marker == 0xE1 and payload[:6] == b"Exif\x00\x00":
            tiff = payload[6:]
            if len(tiff) < 8:
                return None
            if tiff[:2] == b"II":
                endian = "<"
            elif tiff[:2] == b"MM":
                endian = ">"
            else:
                return None
            magic, ifd0_offset = struct.unpack(endian + "HI", tiff[2:8])
            if magic != 42 or ifd0_offset + 2 > len(tiff):
                return None
            n_entries = struct.unpack(endian + "H", tiff[ifd0_offset:ifd0_offset + 2])[0]
            for i in range(n_entries):
                pos = ifd0_offset + 2 + i * 12
                if pos + 12 > len(tiff):
                    break
                tag, typ, count = struct.unpack(endian + "HHI", tiff[pos:pos + 8])
                if tag == 0x0112 and typ == 3 and count >= 1:
                    return struct.unpack(endian + "H", tiff[pos + 8:pos + 10])[0]
            return None
    return None


def _apply_exif_orientation(imp, raw: bytes) -> None:
    """Apply JPEG Exif orientation 2..8 (`Opener.java:716-745`, plus flips)."""
    orientation = _exif_orientation(raw)
    if orientation is None or orientation not in range(2, 9):
        return
    from pyfiji.ij1 import image_processor

    ip = imp.processor().like(imp.plane().copy())
    if orientation == 2:
        ip2 = image_processor.flip_horizontal(ip)
    elif orientation == 3:
        ip2 = image_processor.rotate_right(image_processor.rotate_right(ip))
    elif orientation == 4:
        ip2 = image_processor.flip_vertical(ip)
    elif orientation == 5:
        ip2 = image_processor.flip_vertical(image_processor.rotate_left(ip))
    elif orientation == 6:
        ip2 = image_processor.rotate_right(ip)
    elif orientation == 7:
        ip2 = image_processor.flip_horizontal(image_processor.rotate_left(ip))
    elif orientation == 8:
        ip2 = image_processor.rotate_left(ip)
    else:
        return
    imp.set_processor(None, ip2.pixels, image_type=imp.image_type)


def open_using_image_io(path):
    """Opener.openUsingImageIO, Opener.java:749-780 — the ImageIO route, one row.

    Reached only by `getFileType`'s `case PNG` (`:359-360`). `ImageIO.read` returns a
    **`BufferedImage`**, which is what makes this route different from the Toolkit one in a
    way that reaches pixels: `ImagePlus.from_awt_image`'s prelude keeps a 16-bit PNG at
    sixteen bits where `sun.awt.image.PNGImageDecoder` would have truncated it.

    **The white composite is the finding, and its gate has two arms.**

        boolean custom8Bit = img.getType()==0 && img.getSampleModel().getDataType()==0;
        if (img.getColorModel().hasAlpha() || custom8Bit) { ...fill white, draw over... }

    `hasAlpha()` is the **ColorModel's**, so it is true of an *indexed* model carrying a
    transparent entry — which is why an indexed PNG with `tRNS` comes out 24-bit RGB while
    the same palette in a GIF stays 8-bit indexed. Not a decoder difference at all. The
    `custom8Bit` arm is inert on every measured specimen and is kept as a named property
    (`awt_image.AwtImage.custom_8bit`) so that its inertness is a statement.

    TWO LINES BELOW THE COMPOSITE, BOTH INERT AND BOTH KEPT
    ======================================================
    `:770-771` wraps a 16-bit result in a `CompositeImage` when `getStackSize()>1`, and a
    PNG `ImageIO` reads here is always one image, so the count cannot pass. `:775-777`'s
    `if (parent!=null)` is the same guard `openZip` has, and it is what leaves `directory`
    null for a file at a filesystem root — a state `command_survey.fi_string`'s four-way
    branch reads.
    """
    from pyfiji.ij1 import awt_image
    from pyfiji.ij1.image_plus import ImagePlus

    path = pathlib.Path(path)
    awt = awt_image.read(path)                               # :754
    if awt.has_alpha or awt.custom_8bit:                     # :760-761
        awt = awt_image.composite_onto_white(awt)            # :762-768
    imp = ImagePlus.from_awt_image(path.name, awt)           # :769
    if imp.bit_depth() == 16 and imp.stack_size() > 1:       # :770-771
        from pyfiji.ij1 import composite_image

        imp = composite_image.wrap(imp, COMPOSITE)
    # **`:775-776`'s `if (parent!=null)` has no counterpart, and that is a divergence rather
    # than an omission.** `File.getParent()` returns **null** for a bare filename;
    # `pathlib.Path("x.png").parent` returns `Path(".")`, which is never null and never
    # empty. So the guard is unreachable here whatever it is written as — a first version
    # tested `path.parent is not None` and was dead code with a docstring claiming it was
    # what leaves `fi.directory` null. The honest form is `resolve()`, which gives an
    # absolute parent for a relative path and so agrees with ij1 on every path a caller can
    # actually take: `openUsingImageIO` is reached only from `open_image`, whose argument is
    # a real file. A caller who somehow arrives with a bare name gets the working directory
    # where ij1 would get `null` — stated here rather than guarded against, because a guard
    # that cannot fire is what this replaced.
    imp.file_info = FileInfo(                                # :775-781
        directory=_with_separator(str(path.resolve().parent)),
        file_name=path.name, file_format=FORMAT_IMAGEIO)
    return imp


def _pil_single_frame_to_image_plus(title: str, im):
    """Convert one loaded Pillow image into a PyFiji `ImagePlus`."""
    from pyfiji.ij1.color_processor import pack_rgb
    from pyfiji.ij1.image_plus import ImagePlus
    from pyfiji.ij1.lut import Lut

    if im.mode == "P":
        arr = np.asarray(im, dtype=np.uint8)
        raw_pal = im.getpalette()
        if raw_pal:
            n_entries = min(len(raw_pal) // 3, 256)
            pal = np.asarray(raw_pal[:n_entries * 3], dtype=np.uint8).reshape(
                n_entries, 3
            )
            return ImagePlus.from_array(
                title, arr, image_type=GRAY8, luts=[Lut(pal)]
            )
        return ImagePlus.from_array(title, arr, image_type=GRAY8)
    if im.mode == "L":
        return ImagePlus.from_array(
            title, np.asarray(im, dtype=np.uint8), image_type=GRAY8
        )
    if im.mode == "1":
        arr = np.where(np.asarray(im, dtype=bool), np.uint8(255), np.uint8(0))
        return ImagePlus.from_array(title, arr, image_type=GRAY8)
    rgb = np.asarray(im.convert("RGB"), dtype=np.uint8)
    return ImagePlus.from_array(title, pack_rgb(rgb), image_type=COLOR_RGB)


def _open_gif(path):
    """Open a GIF file (`Opener.java:355-356` / `ij.plugin.GIF_Reader` conventions).

    Single-frame GIFs keep indexed/grayscale `GRAY8` (with palette `Lut` when present)
    or `COLOR_RGB`; multi-frame GIFs decode every frame as `COLOR_RGB` and collapse
    to `GRAY8` when all frames are grayscale and `OPEN_GRAYSCALE_JPEGS_AS_RGB` is false
    (`GIF_Reader.java:39-40`).
    """
    from PIL import Image, ImageSequence

    from pyfiji.ij1 import prefs
    from pyfiji.ij1.color_processor import pack_rgb
    from pyfiji.ij1.image_plus import ImagePlus

    path = pathlib.Path(path)
    with Image.open(path) as im:
        n_frames = getattr(im, "n_frames", 1)
        if n_frames <= 1:
            im.load()
            imp = _pil_single_frame_to_image_plus(path.name, im)
        else:
            rgb_frames = [
                np.asarray(frame.convert("RGB"), dtype=np.uint8)
                for frame in ImageSequence.Iterator(im)
            ]
            all_gray = (
                not prefs.get(prefs.OPEN_GRAYSCALE_JPEGS_AS_RGB)
                and all(
                    np.array_equal(f[..., 0], f[..., 1])
                    and np.array_equal(f[..., 1], f[..., 2])
                    for f in rgb_frames
                )
            )
            if all_gray:
                imp = ImagePlus.from_array(
                    path.name,
                    np.stack([f[..., 0] for f in rgb_frames], axis=0),
                    image_type=GRAY8,
                )
            else:
                imp = ImagePlus.from_array(
                    path.name,
                    np.stack([pack_rgb(f) for f in rgb_frames], axis=0),
                    image_type=COLOR_RGB,
                )
    imp.file_info = FileInfo(
        directory=_with_separator(str(path.resolve().parent)),
        file_name=path.name,
        file_format=FORMAT_GIF_OR_JPG,
    )
    return imp


def _open_bmp(path):
    """Open a BMP file (`Opener.java:361-363` / `ij.plugin.BMP_Reader` conventions)."""
    from PIL import Image

    path = pathlib.Path(path)
    with Image.open(path) as im:
        im.load()
        imp = _pil_single_frame_to_image_plus(path.name, im)
    imp.file_info = FileInfo(
        directory=_with_separator(str(path.resolve().parent)),
        file_name=path.name,
        file_format=FORMAT_BMP,
    )
    return imp


def _with_separator(directory: str) -> str:
    """`dir + File.separator` — one trailing separator, never two.

    `openJpegOrGif` is handed a directory that already ends in one (`openCachedImage`
    builds it that way at `:533`) while `openUsingImageIO` appends one to `getParent()`
    (`:776`). Both end up in `fi.directory`, whose contract is *"ends in a separator when
    set"* — see `FileInfo.directory` — and `img.fi` prints it verbatim, so a doubled
    separator would be a visible wrong answer rather than a tidiness question.
    """
    return directory if directory.endswith(os.sep) else directory + os.sep


def type_name(file_type: int) -> str:
    """`Opener.types[fileType]`, with the off-by-one it has (see `TYPE_NAMES`).

    Returns `"?"` where ij1 would throw, so a refusal message can name the type it
    refused without the naming being the thing that fails.
    """
    if 0 <= file_type < len(TYPE_NAMES):
        return TYPE_NAMES[file_type]
    return "?"


def open_temp_image(directory, name, silent_mode=True):
    """Opener.openTempImage, Opener.java:393-398 — `openImage` plus `setTemporary`.

    ij1's two lines are `openImage(directory,name)` and `imp.setTemporary()`, and
    the flag only tells `ImagePlus.close` not to prompt about unsaved changes — no
    window is ever made from one of these, so PyFiji has nothing to set. What is
    worth having is the *return contract*, which is the whole reason
    `FolderOpener` calls this and not `open_image`.

    **`None` means "not an image", and it is not an error.** `openImage`'s switch
    falls through to `return null` for `LUT`, `ROI`, `OJJ`, `TABLE`, a
    `JAVA_OR_TEXT` that is not a `.txt`, and — after Bio-Formats and
    `HandleExtraFileTypes` both decline — `TEXT` and `UNKNOWN`. The import's loops
    treat that null as "skip this file" (`FolderOpener.java:288-289`,
    `:210-212`), which is what lets a folder with sidecars import at all: the
    fixture folder's `run_args.json` (`TEXT`) and `zstack_index.csv` (`TABLE`)
    both arrive here and both come back `None`.

    **All eleven `READER_TYPES` are now in `TRANSCRIBED_TYPES`** (DICOM and
    TIFF_AND_DICOM joined in B37-4). Any unrecognised or non-image file (`LUT`, `ROI`,
    `OJJ`, `TABLE`, `TEXT`, `UNKNOWN`, non-`.txt` `JAVA_OR_TEXT`) returns `None` after
    checking registered `_EXTRA_READERS`.

    `silent_mode` defaults to `True` because both of `FolderOpener`'s callers set
    it (`:198`, `:281`) and nothing else calls this.
    """
    path = pathlib.Path(directory) / name if directory else pathlib.Path(name)
    file_type = get_file_type(path)
    if file_type in TRANSCRIBED_TYPES:
        return open_image(path, silent_mode=silent_mode)
    if file_type == JAVA_OR_TEXT:
        if path.name.endswith(".txt"):
            return open_image(path, silent_mode=silent_mode)
        return None
    imp = _try_extra_readers(path)
    if imp is not None:
        return imp
    return None                                            # `openImage` -> null


def _open_using_handle_extra_file_types(path: pathlib.Path):
    """`Opener.openUsingHandleExtraFileTypes`, `Opener.java:402-415`."""
    if not path.exists():                                          # :403-405
        return None
    imp = _try_extra_readers(path)                                 # :408
    if imp is not None and imp.n_channels > 1 and not imp.composite:  # :409-410
        from pyfiji.ij1 import composite_image

        imp = composite_image.wrap(imp, composite_image.COLOR)
    if imp is None:                                                # :412-413
        IJ.error("Opener", f"Unsupported format or file not found:\n{path}")
    return imp                                                     # :414


def open_tiff(path, n=None, silent_mode=False):
    """Opener.openTiff(String, String) and openTiff(String, int), Opener.java:935-984.

    ij1 splits below this on whether the file says `images=N`: with it, one
    `FileInfo` with `nImages>1` goes to `FileOpener.openStack` and reads a
    **contiguous** block; without it, `openTiffStack` reads page by page
    (`openTiff2`, `Opener.java:1141-1152`). The split is invisible above this line — both paths
    end in `setCalibration` — and it is why an ij1-written stack and a foreign one
    open at different display ranges.

    When `n` is given (`Opener.openTiff(String, int)`, `Opener.java:953-984`), only the
    1-based `n`-th slice is decoded (logical C-fastest order for OME-TIFF), raising
    `ValueError("N out of 1-N range")` when `n` is out of bounds.

    The `FileInfo` is `TiffDecoder`'s (`TiffDecoder.java:595-597`): the format, the
    directory with its separator, and the name. No `url`, which is what makes a
    local TIFF's `img.fi` end in `|-`.
    """
    path = pathlib.Path(path)
    slice_index = None if n is None else int(n)
    try:
        return _open_tiff(
            path, path.name, silent_mode,
            FileInfo(directory=str(path.parent) + os.sep, file_name=path.name,
                     file_format=FORMAT_TIFF),
            slice_index=slice_index)
    except OSError:
        if slice_index is not None:
            raise
        # `Opener.openTiff(String, String)` (`Opener.java:940-946`) catches
        # `IOException` from `TiffDecoder.getTiffInfo()` and falls back to
        # `openUsingHandleExtraFileTypes`.
        return _open_using_handle_extra_file_types(path)


def open_tiff_stream(stream, name, silent_mode=False):
    """Opener.openTiff(InputStream, String), Opener.java:1000-1027.

    The overload `openZip` uses (`:1047`). `TiffDecoder(InputStream, String)` sets
    **`directory = ""` and `url = ""`** rather than leaving them null
    (`TiffDecoder.java:87-92`), which is why a zipped TIFF's `img.fi` would read
    `bat-cochlea-volume.tif|-` if `openZip` did not then overwrite both.

    Not transcribed: `:1013-1024`'s re-open of the stream when `this.url` is set and
    the decoder returned a single `FileInfo` holding one. That is the *cold* path's
    repair — `openURL` sets `this.url` at `:456` before calling this — and every
    measured `File ▸ Open Samples` row comes back from the cache before a socket
    opens (#45). A ticket that builds the cold path owns it.
    """
    try:
        return _open_tiff(stream, name, silent_mode,
                          FileInfo(directory="", file_name=name, url="",
                                   file_format=FORMAT_TIFF))
    except OSError as e:                                           # :1009-1011
        IJ.error("Open TIFF", str(e) or type(e).__name__)
        return None


def _normalize_planar_page(page_arr: np.ndarray, header: TiffHeader) -> np.ndarray:
    """Convert planar-configuration=2 sample axis to chunky channel-last when applicable."""
    if header.planar_config == 2 and page_arr.ndim == 3:
        return np.moveaxis(page_arr, 0, -1)
    if header.planar_config == 2 and page_arr.ndim == 4:
        return np.moveaxis(page_arr, 1, -1)
    return page_arr


def _normalize_samples(page_arr: np.ndarray) -> np.ndarray:
    """The three sample types `ImageReader` converts on the way in, as tifffile hands them.

    tifffile returns the TIFF's own sample type; ij1's readers return the processor's.
    Each arm is the `ImageReader` method `FileOpener.readPixels` dispatches to for the
    `fileType` `_file_type` derives from the same tags, and matches the raw-file port in
    `image_reader.py` statement for statement:

    * **`int16`** (`GRAY16_SIGNED`) — `read16bitImage`'s `+32768`
      (`ImageReader.java:131-145`), arithmetic modulo 65536 into a `short[]` that
      `ShortProcessor` reads as unsigned; `ImageReader.read_16bit_image`'s
      `values + np.uint16(32768)`. The calibration that maps it back is
      `set_calibration`'s first arm (`FileOpener.java:391-394`).
    * **`int32` and `uint32`** (`GRAY32_INT`) — `read32bitImage`'s `else pixels[i] = tmp`
      (`:240-241`), where `tmp` is a Java `int`. TiffDecoder never produces
      `GRAY32_UNSIGNED` (`TiffDecoder.java:432-433`, `:541-543`), so an unsigned 32-bit
      TIFF is read **signed**: `0x80000001` opens as `-2147483647`. Hence the view.
    * **`bool`** (`BITMAP`) — `read1bitImage`'s `? 255 : 0` (`:772-794`). tifffile has
      already unpacked high bit first and dropped each row's padding bits, which is
      `scan = ceil(width/8)` and the `index<pixels.length` guard. The value is the *bit*,
      not the photometric reading of it: MINISWHITE is the inverting LUT `_open_tiff`
      attaches, never a second inversion of the pixels.
    """
    if page_arr.dtype.byteorder not in ("=", "|"):
        # A big-endian `>i2` compares unequal to `np.int16`; native first, or no arm fires.
        page_arr = page_arr.astype(page_arr.dtype.newbyteorder("="), copy=False)
    if page_arr.dtype == np.int8:
        # TiffDecoder.java:541-550 ignores SAMPLE_FORMAT=SIGNED on 8-bit TIFFs and reads
        # raw bytes into ByteProcessor (0..255, unsigned, no +128 offset).
        return page_arr.view(np.uint8)
    if page_arr.dtype == np.int16:
        return page_arr.view(np.uint16) + np.uint16(32768)
    if page_arr.dtype in (np.int32, np.uint32):
        return page_arr.view(np.int32).astype(np.float32)
    if page_arr.dtype == np.bool_:
        return page_arr.astype(np.uint8) * np.uint8(255)
    return page_arr


def _stack_tiff_pages(pages):
    """Reuse the decoder's stack only if normalization preserved every slice in order."""
    first = pages[0]
    if len(pages) == 1:
        return first[None, ...]
    base = first.base
    if (isinstance(base, np.ndarray) and base.flags.c_contiguous
            and base.shape == (len(pages), *first.shape) and base.flags.writeable):
        start = base.ctypes.data
        if all(p.base is base and p.dtype == base.dtype and p.flags.writeable
               and p.strides == base.strides[1:]
               and p.ctypes.data == start + i * base.strides[0]
               for i, p in enumerate(pages)):
            return base
    return np.stack(pages)


def _open_tiff(source, name, silent_mode, file_info, slice_index=None):
    """The shared body — ij1's `openTiff2` plus `FileOpener`'s header work.

    Split out because ij1 splits: two `openTiff` overloads differ only in how the
    `TiffDecoder` is built and in what `FileInfo` comes out of it, and they meet at
    `openTiff2` (`Opener.java:1138`).
    """
    # Keep the selector and its postprocessor paired even if the registry
    # changes while the file is open. Only this read sees the bound selection.
    with _REGISTRY_LOCK:
        postprocessors = list(_TIFF_POSTPROCESSORS)

    def select_pages(tf):
        for i, fn in enumerate(postprocessors):
            selector = getattr(fn, "tiff_page_selector", None)
            if selector is not None:
                selection = selector(tf, name)
                if selection is not None:
                    postprocessors[i] = partial(fn, selection=selection)
                    return selection.ifds.ravel()
        return None

    result = read_tiff_planes(source, silent_mode, slice_index=slice_index, name=name,
                              page_selector=select_pages if slice_index is None else None)
    if result is None:
        return None                              # Escape; Opener.java:851-853
    pages, header = result
    del result  # Let raw pages go as soon as normalization replaces them.
    if not pages:
        raise ValueError(f"{name}: no pages")
    pages = [_normalize_samples(_normalize_planar_page(p, header)) for p in pages]
    if any(p.ndim > 5 for p in pages):
        max_ndim = max(p.ndim for p in pages)
        raise NotTranscribed(
            f"{name}: page 1 holds {max_ndim} dimensions; PyFiji supports up to 5")
    if len(pages) > 1 and any(p.ndim > 3 or (p.ndim == 3 and p.shape[-1] not in (3, 4))
                              for p in pages):
        bad_ndim = next(p.ndim for p in pages if p.ndim > 3 or (p.ndim == 3 and p.shape[-1] not in (3, 4)))
        raise NotTranscribed(
            f"{name}: multi-page TIFF holds {bad_ndim}-D pages")
    shapes = {p.shape for p in pages}
    if len(shapes) != 1:
        # Opener.allSameSizeAndType, Opener.java:818-819 — returns null, and the
        # caller reports the file as unopenable rather than opening part of it.
        raise ValueError(f"{name}: pages differ in size: {sorted(shapes)}")

    # `FileOpener.java:116-137` (single-page) and `Opener.java:877-927` (multi-page).
    rgb48_labels = None
    is_multipage_rgb48 = False
    if header.ome_plane is not None and header.ome_plane.sample is not None:
        arr = pages[0][..., header.ome_plane.sample]
    elif header.file_type == TYPE_RGB48:
        if len(pages) == 1 and pages[0].ndim == 3:
            arr, rgb48_labels = rgb48_channels(pages[0], header.samples_per_pixel)
        elif len(pages) == 1 and pages[0].ndim == 4:
            per_page = [rgb48_channels(sl, header.samples_per_pixel)[0] for sl in pages[0]]
            arr = np.stack(per_page, axis=0)[None, ...]
            is_multipage_rgb48 = True
        else:
            per_page = [rgb48_channels(p, header.samples_per_pixel)[0] for p in pages]
            arr = np.stack(per_page, axis=0)[None, ...]
            is_multipage_rgb48 = True
    elif len(pages) == 1 and pages[0].ndim > 2:
        p = pages[0]
        if p.ndim == 3:
            if p.shape[-1] in (3, 4) and p.dtype == np.uint8:
                arr = p[None, ...]
            else:
                arr = p
        elif p.ndim == 4:
            if p.shape[-1] in (3, 4) and p.dtype == np.uint8:
                arr = p
            else:
                arr = p[:, :, None, :, :]
        else:  # p.ndim == 5
            if p.shape[-1] in (3, 4) and p.dtype == np.uint8:
                from pyfiji.ij1.color_processor import pack_rgb

                if header.white_is_zero and p.shape[-1] == 4:
                    p = p.copy()
                    p[..., :3] = 255 - p[..., :3]
                arr = pack_rgb(p)[:, :, None, :, :]
            else:
                arr = p
    else:
        arr = _stack_tiff_pages(pages)       # (nZ, H, W); ArrayPlanes adds t and c
    if not arr.flags.writeable:
        arr = arr.copy()
    image_type = _image_type(arr, name)
    if image_type == COLOR_RGB and arr.dtype == np.uint8:
        from pyfiji.ij1.color_processor import pack_rgb

        if header.white_is_zero and arr.shape[-1] == 4:
            arr = arr.copy()
            arr[..., :3] = 255 - arr[..., :3]
        arr = pack_rgb(arr)
    # FileOpener.createColorModel, FileOpener.java:508-514 — the ColorMap tag if
    # there is one, otherwise a grayscale ramp built *from `whiteIsZero`*:
    #
    #     if (fi.lutSize>0)
    #         return new IndexColorModel(8, fi.lutSize, fi.reds, ...);
    #     else
    #         return LookUpTable.createGrayscaleColorModel(fi.whiteIsZero);
    #
    # `createGrayscaleColorModel(true)` fills `rLUT[255-i]=i` (`LookUpTable.java`),
    # which is `lut.inverting()`'s descending ramp. So a MINISWHITE TIFF with no
    # ColorMap opens inverted — the *palette* only, the pixels untouched. The order
    # matters and `single.tif` cannot show it: that file has both, and the ColorMap
    # wins.
    luts = None
    if header.colormap is not None:
        luts = [Lut(header.colormap)]
    elif header.white_is_zero:
        luts = [inverting()]
    # Opener.java:1093 — the title is the file name, not the path.
    imp = ImagePlus(name, ArrayPlanes(arr), image_type=image_type, luts=luts)

    # Opener.java:905-911 / FileOpener.java:133 — slice 1's extent, before the
    # header gets its say.
    if image_type in (GRAY16, GRAY32):
        set_open_display_range(imp)

    if rgb48_labels is not None:
        # `FileOpener.java:123-125` versus `:285-288`, and the fork is real. The RGB48 arm
        # lives in `FileOpener.open` and names its three slices itself; `apply_slice_labels`
        # is `openStack`'s, which the arm never enters — so the header's own `sliceLabels`
        # are **not** applied here. `hela-cells.tif` carries exactly one (`"Red"`), so the
        # path taken decides between `|Red|Green|Blue` and `|Red|null|null`.
        imp.slice_labels = list(rgb48_labels)
        imp.set_dimensions(len(rgb48_labels), 1, 1)              # :131
    # `:162-163` versus `:285-288` — see `apply_slice_labels`, which holds both arms and the
    # `fi.nImages` early return that separates them. `n_images` is 1 for the RGB48 arm even
    # though the stack is three deep, so it takes the prop branch there too — and `img.prop`
    # cannot see a prop (`getProperties()` returns ij1's other map), which is why the whole
    # distinction was invisible until a row's `img.labels` depended on it.
    apply_slice_labels(imp, header, 1 if rgb48_labels is not None else imp.stack_size())
    if header.info is not None:
        imp.info = header.info                       # FileOpener.java:290-291

    # `FileOpener.java:293-299` — `fi.roi` and `fi.overlay` reach the image. Until #54
    # they were read onto the header and **dropped**, with `RoiDecoder`'s size as the
    # reason ("700 lines", which was itself wrong: it is 603). What replaced that is
    # `roi_decoder`, which decodes every stored type and refuses five subtypes by name
    # rather than returning the plain shape underneath them — a `TextRoi`'s bounds come
    # from AWT font metrics, not from the file, so the shape underneath is the wrong
    # answer rather than a partial one.
    roi_decoder.decode_and_set_roi(imp, header)

    set_calibration(imp, header)

    # FileOpener.java:301-303 — the blank-first-slice fallback, after everything
    # else has had its say. #29 refuted the documented version of this rule for
    # the *other* path; here it is the real one, and it fires only when slice 1 is
    # uniform.
    #
    # **Before the wrap, which is where ij1 has it and #52 moved it to.** The fallback is
    # `openStack`'s and the wrap is the caller's (`Opener.java:922-927`), so `setupLuts`
    # sees the range this chose and then overwrites it per channel from the file's own
    # `Ranges`. `apply_channel_luts` used to run *above* here, which suppressed the
    # fallback for any file carrying ranges — the opposite order from ij1's.
    lo, hi = imp.display_range()
    if lo == hi and imp.stack_size() > 1:
        set_stack_display_range(imp)
    # The four fields the decoder fills that outlive the read — `TiffDecoder` sets them all
    # on the same `FileInfo` it hands `FileOpener` (`:207`, `:454-459`, `:733-735`), and
    # PyFiji's split means they have to be copied across. `description` and `file_type`
    # exist for the `CompositeImage` gates; the other two are what `setupLuts` reads.
    file_info.description = header.description
    file_info.file_type = header.file_type
    file_info.white_is_zero = header.white_is_zero
    file_info.channel_luts = header.channel_luts
    file_info.display_ranges = header.display_ranges
    if header.ome_xml:
        # Retain the biological page's original TIFF values separately from
        # the XML overrides applied to the ImagePlus calibration below.
        file_info.width, file_info.height = imp.width, imp.height
        file_info.samples_per_pixel = header.samples_per_pixel
        file_info.pixel_width = header.pixel_width
        file_info.pixel_height = header.pixel_height
        file_info.pixel_depth = header.pixel_depth
        file_info.unit = header.unit
    imp = make_composite(imp, file_info, rgb48=rgb48_labels is not None,
                         multipage_rgb48=is_multipage_rgb48)
    # `imp.setFileInfo(fi)` — `Opener.java:916` on the page-by-page path and
    # `FileOpener.java:158`/`:299` on the contiguous one. **Last**, after everything
    # that reads the header, because it is the only line whose effect outlives this
    # function: `getOriginalFileInfo()` is what `File ▸ Revert` re-reads and what
    # #43's reference records as `img.fi`.
    imp.file_info = file_info
    if header.ome_plane is not None:
        plane = header.ome_plane
        imp = _apply_ome_tiff_metadata(imp, *plane.elements, plane_tzc=plane.tzc)
        # The file-wide mapping has already been validated against the source.
        # Other postprocessors still receive the unmodified OME description.
        postprocessors = [
            fn for fn in postprocessors
            if getattr(fn, "tiff_page_selector", None) is not select_ome_tiff_pages
        ]
    imp = _run_tiff_postprocessors(imp, source, header.ome_xml, postprocessors)
    return imp


def _zip_read(stream, size):
    """Read a complete field after the first local signature."""
    data = stream.read(size)
    if len(data) != size:
        raise zipfile.BadZipFile("Truncated ZIP entry")
    return data


def _zip64_extra(extra):
    # Streaming writers can leave both local sizes zero and mark a 64-bit
    # descriptor only by including the ZIP64 extra field (tag 1).
    pos = 0
    while pos + 4 <= len(extra):
        tag, length = struct.unpack_from("<HH", extra, pos)
        pos += 4
        if pos + length > len(extra):
            raise zipfile.BadZipFile("Truncated ZIP extra field")
        if tag == 1:
            return extra[pos:pos + length]
        pos += length
    return None


def _inflate_zip_entry(stream):
    # Bit 3 allows the writer to defer both sizes until after the deflate
    # stream. Only the inflater knows where the descriptor begins.
    inflater = zlib.decompressobj(-zlib.MAX_WBITS)
    data = io.BytesIO()
    while not inflater.eof:
        block = stream.read(65536)
        if not block:
            raise zipfile.BadZipFile("Truncated deflated ZIP entry")
        try:
            data.write(inflater.decompress(block))
        except zlib.error as exc:
            raise zipfile.BadZipFile(str(exc)) from exc
    stream.seek(-len(inflater.unused_data), io.SEEK_CUR)
    return data.getvalue()


def _first_zip_entry(stream):
    # Opener.java:1029-1066 calls ZipInputStream.getNextEntry() once at
    # offset zero. ZipFile would require a central directory and accept
    # arbitrary prefixes. Only an absent local signature is a silent miss.
    if stream.read(4) != b"PK\x03\x04":
        return None
    flags, method, crc, compressed, size, name_len, extra_len = struct.unpack(
        "<2xHH4xIIIHH", _zip_read(stream, 26)
    )
    try:
        name = _zip_read(stream, name_len).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise zipfile.BadZipFile("Invalid ZIP entry name") from exc
    extra = _zip_read(stream, extra_len)
    if flags & 1:
        raise zipfile.BadZipFile("Encrypted ZIP entry")
    descriptor = flags & 8
    if descriptor and method != zipfile.ZIP_DEFLATED:
        raise zipfile.BadZipFile("Only deflated entries can have a data descriptor")
    if not name.endswith((".tif", ".dcm")):
        # ROI sets reopen the path via RoiManager. No other arm reads pixels.
        return name, None

    zip64 = _zip64_extra(extra)
    if not descriptor and 0xffffffff in (size, compressed):
        # ZIP64 replaces each sentinel in order, uncompressed first.
        fields = io.BytesIO(zip64 or b"")
        if size == 0xffffffff:
            size, = struct.unpack("<Q", _zip_read(fields, 8))
        if compressed == 0xffffffff:
            compressed, = struct.unpack("<Q", _zip_read(fields, 8))
    start = stream.tell()
    if method == zipfile.ZIP_STORED:
        # Avoid allocating an unchecked (possibly 64-bit) size on a short file.
        if size != compressed or size > os.fstat(stream.fileno()).st_size - start:
            raise zipfile.BadZipFile("Invalid stored ZIP entry size")
        data = _zip_read(stream, size)
    elif method == zipfile.ZIP_DEFLATED:
        data = _inflate_zip_entry(stream)
    else:
        raise zipfile.BadZipFile(f"Invalid compression method: {method}")

    consumed = stream.tell() - start
    if descriptor:
        raw_crc = _zip_read(stream, 4)
        if raw_crc == b"PK\x07\x08":  # optional descriptor signature
            raw_crc = _zip_read(stream, 4)
        crc, = struct.unpack("<I", raw_crc)
        sizes = struct.Struct("<QQ" if zip64 is not None else "<II")
        compressed, size = sizes.unpack(_zip_read(stream, sizes.size))
    if consumed != compressed or len(data) != size or zlib.crc32(data) != crc:
        raise zipfile.BadZipFile("Invalid ZIP entry size or CRC")
    return name, data


def open_zip(path, silent_mode=False):
    """Opener.openZip, Opener.java:1028-1077 — the first entry, and only the first.

    **It reads `zis.getNextEntry()` once.** A zip holding ten TIFFs opens as one
    image and the other nine are never looked at, which is not a limitation ij1
    documents anywhere — the javadoc says *"Opens a single TIFF or DICOM contained in
    a ZIP archive"* and the singular is the whole specification. **Eighteen** of
    `File ▸ Open Samples`' 36 samples are zip archives (`open-samples-digests.tsv`),
    sixteen holding a TIFF and two a DICOM, and every one of the eighteen holds exactly
    one entry — so the rule is invisible on the evidence and asserted directly instead
    (`test_open_zip_reads_only_the_first_entry`).

    **Then it overwrites the name with the zip's** (`:1069-1076`), which is the reason
    a sample's two identities differ:

        img.title = bat-cochlea-volume.tif     the entry, from `openTiff(zis, name)`
        img.fi    = …/bat-cochlea-volume.zip   the archive, from these four lines

    Both are in the effect reference's cell for the row, one field apart, so this is
    measured rather than reasoned about.

    THREE ARMS BESIDES `.tif`, all transcribed:

    * **`.roi`** (`:1039-1047`) does not open an image at all — when not `silent_mode`,
      if called inside a batch-mode macro with no `RoiManager` instance it logs ij1's
      hint (`"Use roiManager(\"Open\", path) instead of open(path)\nto open ROI sets in "
      "batch mode macros."`), otherwise it hands the path to `roiManager("Open", …)`
      through `IJ.run_macro`, and returns `None`.
    * **`.dcm`** (`:1050-1053`) is **built as of #55** and reaches `dicom.open_dicom`.
      It used to be refused for needing *"ij.plugin.DICOM, 6,118 lines"*, and both
      numbers in that sentence were doing more work than they earned: 5140 of the 6118
      are `class DicomDictionary` (`:979-6118`), a data table, and only **one** of the two `.dcm.zip`
      rows is a DICOM at all — `ct.dcm.zip` holds a big-endian TIFF and comes through
      the `.tif` arm above (#51).
    * **anything else** (`:1054-1061`) is ij1's own error, and *that* is transcribed —
      it is a real answer to a real file rather than a gap.

    DECLARED DIVERGENCE, and it is about seeking rather than about behaviour. ij1
    hands `TiffDecoder` a `ZipInputStream` wrapped in a `RandomAccessStream`, which
    buffers as it goes; tifffile needs a seekable source, so the entry is read into
    memory first. For these files that is at most 2.1 MB and the bytes handed to the
    decoder are identical. What it changes is *when* a truncated archive fails —
    during the read here rather than mid-decode — and nothing asserts the difference.
    """
    # Deferred, and the cycle is ij1's own shape rather than an accident: `DICOM` reads
    # pixels through a `FileOpener` and `Opener.openZip` constructs a `DICOM`, so the two
    # classes reference each other. `dicom` imports this module at the top because it needs
    # the FileInfo constants; this end is the one that gives way.
    from pyfiji.ij1 import dicom

    path = pathlib.Path(path)
    roi_set = False
    try:
        with path.open("rb") as stream:
            entry = _first_zip_entry(stream)              # :1032-1033
        if entry is None:                                 # :1034-1037
            return None
        name, data = entry                                # :1038
        if name.endswith(".roi"):                         # :1039
            roi_set = True
        elif name.endswith(".tif"):                       # :1048-1049
            imp = open_tiff_stream(io.BytesIO(data), name)
        elif name.endswith(".dcm"):                       # :1050-1053
            imp = dicom.open_dicom(data, name)
        else:                                             # :1054-1061
            msg = ("This ZIP archive does not contain a TIFF or "
                   f"DICOM file, or ROIs:\n   {path}")
            if silent_mode:                               # :1057-1058
                IJ.log(msg)
            else:                                         # :1059-1060
                IJ.error("Opener", msg)
            return None
    except (zipfile.BadZipFile, OSError) as e:             # :1064-1066
        # Narrowed from ij1's `Exception` on purpose: the two arms above raise
        # `NotTranscribed` to name a reader PyFiji has not got, and ij1's catch would
        # turn each of them into an *"Opener"* dialog about a corrupt archive. So the
        # narrowing is what keeps a PyFiji gap distinguishable from a broken file.
        IJ.error("Opener", f"{type(e).__name__}: {e}")
        return None
    if roi_set:                                           # :1039-1047
        if not silent_mode:                               # :1041
            from pyfiji.ij1 import macro, roi_manager

            if (IJ.is_macro() and macro.is_batch_mode()
                    and roi_manager.get_instance() is None):  # :1042
                IJ.log('Use roiManager("Open", path) instead of open(path)\n'
                       'to open ROI sets in batch mode macros.')  # :1043
            else:                                         # :1044
                IJ.run_macro('roiManager("Open", getArgument());', str(path))  # :1045
        return None                                       # :1046
    if imp is None:
        return None                          # Escape, through `open_tiff_stream`
    fi = imp.original_file_info()                          # :1069
    # `:1070` is **inert here and kept**, for the reason `cache_sample_images` keeps
    # `:155`: it is ij1's own first statement about the value.
    #
    # > **The prediction attached to this line was wrong, and #55 settled it.** It said the
    # > guard *"can be False in ij1 — `DICOM` builds its image without one — so a DICOM
    # > reader landing makes this live"*. A DICOM reader has landed and the guard is still
    # > inert: `DICOM.run` ends with `setFileInfo(fi)` at `DICOM.java:162`, commented
    # > *"needed for revert"*, so both arms that reach this line attach one. What would make
    # > it live is an arm that does not, and neither of ij1's two does.
    #
    # Contrast `:1073` below, which is dropped: that guard tests a value Python cannot
    # make null at all, so keeping it would be a test with no possible subject rather
    # than one with no subject yet.
    if fi is not None:                                     # :1070 — inert, see above
        fi.file_format = FORMAT_ZIP_ARCHIVE                # :1071
        fi.file_name = path.name                           # :1072
        # `:1073`'s `if (parent!=null)` has **no Python counterpart and is not
        # transcribed**: `File.getParent()` returns null for a path with no parent
        # directory, where `pathlib.Path("C:/x.zip").parent` is `C:/`. Writing the
        # guard anyway would be a test that cannot be false, which is the shape three
        # mutation survivors here have had.
        fi.directory = str(path.parent) + os.sep           # :1075
    return imp


def update_url(url):
    """Opener.updateUrl, Opener.java:513-524 — the `nih.gov` redirect.

        if (url==null || !url.contains("nih.gov")) return url;
        if (IJ.isJava18())
            url = url.replace("http:", "https:");
        else {
            url = url.replace("imagej.nih.gov/ij", "imagej.net");
            ...

    ij1's comment says why: *"Can't open imagej.nih.gov URLs due to encryption so
    redirect to imagej.net mirror."*

    **The `else` is dead**, twice over. `IJ.isJava18()` is `javaVersion >= 8`
    (`IJ.java:1210-1212`), so on any JVM ij1 still runs it is true — which means the
    three-way host rewrite below it has been unreachable since Java 8, and the branch
    that *is* live only upgrades the scheme. Transcribed with the dead arm named
    rather than dropped, because the dead arm is the one whose intent the comment
    describes.

    **None of the 36 samples is affected.** They are `imagej.net` already (all 30
    relative names resolve through `images.location`, and the six absolute ones name
    `imagej.net` too), so this returns its argument for every measured row. It is here
    because `open_url` calls it and the two paths look interchangeable until you need
    one of them to be — `cache_sample_images` calls `download` directly and never
    reaches this.
    """
    if url is None or "nih.gov" not in url:                # :514-515
        return url
    return url.replace("http:", "https:")                  # :516-517


def url_bytes(url):
    """`u.openStream()` read whole — **the only socket in this module**.

    ij1 has no such function: each of `openURL`'s arms gets its own stream — four directly
    (`Opener.java:457`, `:468`, `:601`, `:684`) and one by handing the `URL` to a decoder
    that opens its own (`Toolkit.createImage(URL)`, `:671`). PyFiji reads the bytes once and passes the buffer,
    which is why `awt_image.create_image` and `read` both take a `raw`.

    **One difference that is visible, and it is a repair rather than a divergence.**
    `openTiff(InputStream, name)` has to **reopen** the stream after `TiffDecoder` has
    consumed the header (`:1013-1022`, guarded by the `this.url` field `:456` sets) because
    a socket cannot be rewound. A `BytesIO` over the whole response can, so the reopen has
    nothing to do here — the field, the guard and the second `openStream()` are all named in
    `open_url` and none of them is reproduced.

    NOT `plugin_installer.download`, WHICH IS A DIFFERENT ij1 METHOD
    ==============================================================
    `PluginInstaller.download` reports failure through `IJ.error` and returns `None`, drives
    the progress bar, and is what `cacheSampleImages` calls (`URLOpener.java:169`). This is
    `openURL`'s own stream, whose failure ij1 turns into a *different* dialog
    (`Opener.java:479-485`). Two ij1 methods, two error surfaces; sharing one function here
    would merge them.
    """
    import urllib.request

    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


_REAL_URL_BYTES = url_bytes


def _sniff_content_type(raw: bytes) -> str | None:
    """Infer MIME type from magic bytes when a URL stream/stub gives none."""
    if raw[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff"
    if raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if raw[:4] == b"GIF8":
        return "image/gif"
    if raw[:4] == b"\x89PNG":
        return "image/png"
    if raw and all(c in (9, 10, 13) or 32 <= c <= 126 for c in raw[:10]):
        return "text/plain"
    return None


def url_content_type(url: str) -> str | None:
    """`URLConnection.getContentType()`, Opener.java:468-469."""
    import urllib.request

    if url_bytes is not _REAL_URL_BYTES:
        return _sniff_content_type(url_bytes(url))
    with urllib.request.urlopen(url, timeout=120) as response:
        ctype = response.headers.get_content_type()
        if not ctype or ctype == "application/octet-stream":
            head = response.read(16)
            return _sniff_content_type(head) or ctype
        return ctype


def get_url_name(url):
    """Opener.getUrlName, Opener.java:489-510 — the last path segment, query stripped.

        int ndx = url.lastIndexOf(".jpeg?");
        if (ndx>0) url = url.substring(0, ndx+5);
        else { ndx = url.lastIndexOf(".jpg?");
               if (ndx==-1) ndx = url.lastIndexOf(".png?");
               if (ndx>0) url = url.substring(0, ndx+4); }

    **The three offsets are the extension's own length**, so the truncation keeps
    `…/x.jpeg` from `…/x.jpeg?w=1` and `…/x.png` from `…/x.png?w=1`. That is the whole
    reason the arm exists: `getUrlName` is what titles the window, and without it a
    thumbnail URL would name the image `x.png?w=1`.

    **`.jpg?` and `.png?` share one `ndx+4` and cannot be told apart afterwards** — the
    second `lastIndexOf` overwrites the first only when the first found nothing, so a URL
    holding both takes the `.jpg?` position. Faithful, and worth naming because it looks
    like a bug and is not one: both extensions are four characters.

    Three more things a reading drops:

    * **`String origUrl = url` (`:490`) is dead.** Assigned and never read; not
      transcribed, because a variable nothing reads is `CONTEXT.md`'s twelfth caution.
    * **`ndx>0` and not `>=0`** (`:493`, `:499`), so a URL *beginning* `.jpg?` keeps its
      query. The same off-by-one as `url_opener.image_url`'s, and unreachable for the same
      reason: nothing that gets here can start with a dot.
    * **A backslash is tried after a forward slash** (`:503-504`), which is how a Windows
      path handed to `new ImagePlus(String)` still gets a name — and `index>0` again, so a
      name at position 0 raises rather than returning the whole string.

    The raise (`:507-508`) is an `IllegalArgumentException`, which `openURL`'s catch turns
    into an `IJ.error("Open URL", …)`. It is transcribed as `ValueError` so that
    `open_url`'s own handler can tell it from a refusal — see there.
    """
    ndx = url.rfind(".jpeg?")                              # :492
    if ndx > 0:                                            # :493
        url = url[:ndx + 5]                                # :494
    else:
        ndx = url.rfind(".jpg?")                           # :496
        if ndx == -1:                                      # :497
            ndx = url.rfind(".png?")                       # :498
        if ndx > 0:                                        # :499
            url = url[:ndx + 4]                            # :500
    index = url.rfind("/")                                 # :502
    if index == -1:                                        # :503
        index = url.rfind("\\")                            # :504
    if index > 0:                                          # :505
        return url[index + 1:]                             # :506
    raise ValueError(f"Invalid URL: {url}")                # :508


def open_jpeg_or_gif_using_url(title, url):
    """Opener.openJpegOrGifUsingURL, Opener.java:668-677 — and it is **not**
    `openJpegOrGif`.

        Image img = Toolkit.getDefaultToolkit().createImage(url);
        if (img!=null) { ImagePlus imp = new ImagePlus(title, img); return imp; }
        else return null;

    Two lines against `openJpegOrGif`'s forty (`:698-746`), and the four things it does
    **not** do are what make `File ▸ Import ▸ URL...`'s cell a different shape from every
    `File ▸ Open Samples` cell:

    | `openJpegOrGif` (`:698-746`) | here |
    | --- | --- |
    | the CMYK catch (`:703-707`) | nothing; a bad decode is `openURL`'s catch |
    | `convertGrayJpegTo8Bits` (`:708-709`) | **not called** — a grey JPEG by URL stays RGB |
    | `fi.directory`/`fileName`/`fileFormat` (`:710-714`) | **no `FileInfo` at all** |
    | the EXIF rotation (`:716-745`) | **not applied** |

    The third is the measured one. With no reader-supplied `FileInfo`, the `ImagePlus`
    `URLOpener` builds gets its own from the **lazy** branch of `getOriginalFileInfo`
    (`ImagePlus.java:2461-2469`), whose `fileName` is `FileInfo`'s default `"Untitled"`
    (`FileInfo.java:160`) and whose `directory` is explicitly null. That is exactly the
    `img.fi=Untitled|<url>` the reference records — the *only* cell in it that is not a
    reader's `FileInfo`, and the reason `FileInfo.file_name` defaults to `"Untitled"` here.

    The second is a *divergence in ij1 itself* worth naming: the same grey JPEG opens
    8-bit through `File ▸ Open Samples` and 24-bit RGB through this row, because only one of
    the two call sites collapses it. Nothing measured takes it — the one cell is a GIF.
    """
    from pyfiji.ij1 import awt_image
    from pyfiji.ij1.image_plus import ImagePlus

    awt = awt_image.create_image(title, url_bytes(url))     # :671
    return ImagePlus.from_awt_image(title, awt)             # :673


class _BytesSource:
    """In-memory `read_bytes()` carrier so `awt_image.read` decodes URL bytes."""

    def __init__(self, name: str, data: bytes) -> None:
        self.name = name
        self._data = data

    def read_bytes(self) -> bytes:
        return self._data


def open_png_using_url(title, url):
    """Opener.openPngUsingURL, Opener.java:679-696 — `ImageIO.read` over a URL stream."""
    from pyfiji.ij1 import awt_image
    from pyfiji.ij1.image_plus import ImagePlus

    if url is None:                                        # :680-681
        return None
    try:
        raw = url_bytes(url)                               # :684
    except FileNotFoundError as e:                         # :686
        IJ.error("Open PNG Using URL", str(e))             # :687
        return None
    except OSError as e:                                   # :688
        IJ.handle_exception(e)                             # :689
        return None
    awt = awt_image.read(_BytesSource(title, raw))         # :685
    return ImagePlus.from_awt_image(title, awt)            # :691-693


def open_zip_using_url(url):
    """Opener.openZipUsingUrl, Opener.java:600-616 — ZIP stream in archive order."""
    raw = url_bytes(url)                                   # :601-602
    with zipfile.ZipFile(io.BytesIO(raw)) as zf:           # :603
        entries = sorted(zf.infolist(), key=lambda e: e.header_offset)
        if not entries:                                    # :605-607
            return None
        name = entries[0].filename                         # :609
        if not (name.endswith(".tif") or name.endswith(".dcm")):  # :610
            raise OSError(
                f"This ZIP archive does not appear to contain a .tif or .dcm file\n{name}")
        if name.endswith(".dcm"):                          # :612
            return open_dicom_stack(zf, entries)           # :613
        return open_tiff_stream(io.BytesIO(zf.read(entries[0])), name)  # :615


def open_dicom_stack(zf, entries):
    """Opener.openDicomStack, Opener.java:618-666 — multi-entry DICOM series from a ZIP stream."""
    from pyfiji.ij1 import dicom, image_stack

    imp = None
    count = 0
    stack = None
    for entry in entries:                                  # :622-624
        name = entry.filename                              # :625
        imp2 = None
        if name.endswith(".dcm"):                          # :627
            imp2 = dicom.open_dicom(zf.read(entry), name)  # :628-644
        if imp2 is None:                                   # :647
            continue
        count += 1                                         # :648
        label = imp2.title                                 # :649
        info = imp2.get_property("Info")                   # :650
        if info is not None:                               # :651
            label += "\n" + str(info)
        if count == 1:                                     # :652
            imp = imp2                                     # :653
            imp.set_slice_label(label, 1)                  # :654
            imp.set_has_stack()
        else:                                              # :655
            if stack is None:
                stack = image_stack.stack_of(imp)          # :656
            stack.add_slice(imp2.plane(), label)           # :657
    if stack is not None:
        image_stack.set_stack(imp, stack)                  # :658
    IJ.show_progress(1.0)                                  # :662
    if count == 0:                                         # :663
        raise OSError("This ZIP archive does not appear to contain any .dcm files")
    return imp                                             # :665


def _open_url_with_handle_extra_file_types(url: str):
    """Opener.openWithHandleExtraFileTypes fallback for URLs (`Opener.java:475, :565-597`)."""
    import shutil
    import tempfile
    import urllib.request
    from urllib.parse import unquote, urlparse

    if url.endswith(".db"):                                # :567-571
        return None
    if url.startswith("file:/"):
        local_path = pathlib.Path(urllib.request.url2pathname(urlparse(url).path))
        imp = _try_extra_readers(local_path)
        if imp is not None and imp.width > 0 and imp.height > 0:
            return imp
        return None

    raw = url_bytes(url)
    parsed_path = unquote(urlparse(url).path)
    filename = pathlib.PurePosixPath(parsed_path).name.replace("\\", "_")
    if not filename:
        filename = "extra_file"
    tmp_dir = tempfile.mkdtemp(prefix="pyfiji_url_extra_")
    try:
        tmp_path = pathlib.Path(tmp_dir) / filename
        tmp_path.write_bytes(raw)
        imp = _try_extra_readers(tmp_path)
        if imp is not None and imp.width > 0 and imp.height > 0:
            if imp.file_info is None:
                imp.file_info = FileInfo(
                    width=imp.width,
                    height=imp.height,
                    directory="",
                    file_name=filename,
                    url=url,
                )
            return imp
        return None
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def open_url(url):
    """Opener.openURL, Opener.java:442-486 — the warm return, then the cold chain.

        url = updateUrl(url);                              // :443
        ImagePlus imp = openCachedImage(url);              // :445
        if (imp!=null) return imp;                         // :446-447

    **The warm half is what all 36 `File ▸ Open Samples` rows take** and the cold half is
    what `File ▸ Import ▸ URL...` takes, because `clown.gif` is not one of the 36 (the
    menu's `Clown` row is `clown.jpg`, and the cached GIFs are `blobs`, `boats`, `gel` and
    `particles`). #45 recorded that the whole submenu therefore says nothing about the
    fetch; the one cell that does is on a different row, and #56 is where the chain below
    was built against it.

    THE ARM THE MEASURED CELL TAKES IS THE ONE #56's TICKET DID NOT EXPECT
    ====================================================================
    `.gif` goes to `openJpegOrGifUsingURL` (`:460-461`), which is
    `Toolkit.createImage(URL)` — **`ij.plugin.GIF_Reader` is not on this path at all.**
    That is the same route `awt_image` already stands in for, so the cell was reproducible
    the day #57 landed; the ticket's *"needs the GIF decoder"* named `getFileType`'s
    `case GIF` (`:355-356`), which is `File ▸ Open...`'s dispatch and not this one. Three
    ways into a GIF, two of which avoid `GIF_Reader`, and only the third is blocked.

    ORDER IS THE TRANSCRIPTION, AND TWO PAIRS ARE ASYMMETRIC
    ======================================================
    `.tif` is tested and `.tiff` is not, so `x.tiff` falls past four arms to the
    content-type sniff (`:467-475`); `.jpg`/`.jpeg` both are. `.jpg?`/`.jpeg?` are matched
    with `contains` where the extensions use `endsWith` (`:460`), and `.png?` likewise
    (`:465`) — but there is **no `.gif?`**, so a GIF with a query string reaches the sniff
    while a JPEG with one does not.

    THE CASE FOLD IS ON A COPY, WHICH DECIDES WHAT THE TITLE IS
    =========================================================
    `lurl` (`:454`) is only ever tested; `name` came from the **unfolded** url at `:449`
    and `fi.url` is the unfolded one too. So `…/CLOWN.GIF` dispatches as a GIF and is
    titled `CLOWN.GIF`. `Locale.US` is explicit in ij1, which matters for a Turkish locale's
    dotless *ı*; Python's `str.lower()` is not locale-sensitive, so the two agree here and
    the reason is written down rather than the call.

    THREE ARMS THAT USED TO REFUSE ARE NOW TRANSCRIBED
    ==================================================
    `openZipUsingUrl` (`:458-459`), the DICOM plugin (`:462-464`), and the content-type
    sniff with `_open_url_with_handle_extra_file_types` (`:467-475`) are all wired.
    `openZipUsingUrl` reads a `ZipInputStream` in *archive* order where `zipfile` gives
    central-directory order — usually the same and not always — and also handles a
    multi-entry DICOM stack (`openDicomStack`, `:618-666`).

    THE CATCH IS TRANSCRIBED, AND IT MUST NOT SWALLOW A REFUSAL
    =========================================================
    `:479-485` turns **any** `Exception` into `IJ.error("Open URL", msg + "\\n" + url)` and
    returns null. Reproduced for what ij1 means by it — a socket that failed, a URL that
    would not parse — and `NotTranscribed` is re-raised first, because a gap in this repo
    reaching an `IJ.error` dialog would report PyFiji's own absence as the file's fault.
    That is a declared divergence, not a shortcut: ij1 has nothing this could hide.

    **And the status line is cleared inside the `try`, not in a `finally`** (`:477`), which
    is a difference a tidier shape would erase: a failed fetch leaves the URL in the status
    bar, because ij1 never reaches `:477`. The first version here used `finally` and would
    have cleaned up after a failure ij1 leaves on screen.
    """
    url = update_url(url)                                  # :443
    imp = open_cached_image(url)                            # :445
    if imp is not None:                                    # :446-447
        return imp
    try:                                                   # :448
        name = get_url_name(url)                           # :449
        if " " in url:                                     # :450
            url = url.replace(" ", "%20")                  # :451
        IJ.show_status(url)                                # :453
        lurl = url.lower()                                 # :454 — see the case-fold note
        if lurl.endswith(".tif"):                          # :455
            # `:456`'s `this.url = url` and the stream reopen it arms (`:1013-1022`) are
            # named in `url_bytes` and not reproduced: a `BytesIO` rewinds.
            imp = open_tiff_stream(io.BytesIO(url_bytes(url)), name)       # :457
        elif lurl.endswith(".zip"):                        # :458
            imp = open_zip_using_url(url)                  # :459
        elif (lurl.endswith((".jpg", ".jpeg", ".gif"))      # :460
                or ".jpg?" in lurl or ".jpeg?" in lurl):
            imp = open_jpeg_or_gif_using_url(name, url)    # :461
        elif lurl.endswith((".dcm", ".ima")):              # :462
            from pyfiji.ij1 import dicom

            imp = dicom.open_dicom(url_bytes(url), name)   # :463
            if imp is not None and imp.width == 0:         # :464
                imp = None
        elif lurl.endswith(".png") or ".png?" in lurl:     # :465
            imp = open_png_using_url(name, url)            # :466
        else:                                              # :467-475
            ctype = url_content_type(url)                  # :468-469
            if ctype in ("image/jpeg", "image/gif"):       # :470
                imp = open_jpeg_or_gif_using_url(name, url)  # :471
            elif ctype == "image/png":                     # :472
                imp = open_png_using_url(name, url)        # :473
            elif ctype in ("image/tiff", "image/tif"):
                imp = open_tiff_stream(io.BytesIO(url_bytes(url)), name)
            elif ctype is not None and ctype.startswith("text/"):
                open_text_url(url)
                imp = None
            else:
                imp = _open_url_with_handle_extra_file_types(url)  # :475
        IJ.show_status("")                                 # :477
        return imp                                         # :478
    except shortfall.NotTranscribed:
        # Re-raised **before** the catch below, so PyFiji's own gaps (both
        # `opener.NotTranscribed` and `shortfall.NotTranscribed` from delegates like
        # `awt_image`) stay refusals rather than becoming an `IJ.error` dialog.
        raise
    except Exception as e:                                 # :479
        msg = str(e) or type(e).__name__                   # :480-482
        IJ.error("Open URL", f"{msg}\n{url}")              # :483-484
        return None                                        # :485


def open_cached_image(url):
    """Opener.openCachedImage, Opener.java:526-538 — the sample cache, before a socket.

    **This is why every `File ▸ Open Samples` row PyFiji can measure needs no
    network.** `openURL` calls this first (`:445-447`) and returns whatever it gets,
    so a cached sample is opened from disk and the URL never resolves. #45 found the
    consequence in the effect reference: all 36 rows came back warm, which is why the
    cold path's extension chain (`:455-473`) is cited nowhere in this repo as the
    dispatch a sample takes.

    **A miss returns `None`, as ij1's does, and #56 is what changed that.** It used to
    refuse by name, on the ground that nothing had measured what the fetch produces. That
    reason was wrong in one word: one cell measures it, on a different row —
    `File ▸ Import ▸ URL...` reaches `clown.gif`, which is not one of the 36, so its
    recorded `img.fi=Untitled|<url>` *is* the cold shape. The refusal cited an absence of
    evidence that was in the reference all along: the sample rows it was written from are
    lines 11-47 of `command-effects.tsv` and the counter-example is **line 55** of the same
    file.
    So the fall-through is now real and `open_url` carries the chain.

    The refusal's *other* half is still true and now lives where it belongs: a **cold
    sample row** reaches the network, so `test_cache_samples.py`'s fixture and the digest
    table are what keep the suite from silently depending on a socket. What ij1 does when
    the fetch fails is `openURL`'s `IJ.error`, not a refusal here.

    Two of the six statements in ij1's body (`:527-538`) are guards on state PyFiji
    cannot produce: `url==null` (`:527-528`) and `ijDir==null` (`:530-531`). #46 made
    `IJ.getDirectory("imagej")` a four-rung ladder ending in `user.dir`, which is
    never null, so the second cannot fire; kept, cited, inert.

    The `.gif` arm (`:535-536`) carries ij1's own reason verbatim — *"ij.plugin.
    GIF_Reader does not correctly handle inverting LUTs"* — so a cached GIF goes to the
    JPEG path instead. **Four rows reach it and #57 built all four**; the sentence here
    said they were in `executer.OPEN_SAMPLES_GAPS`, which was true when written and has
    been empty since #60.

    **`openURL`'s `.gif` arm avoids `GIF_Reader` too**, by a different route
    (`Toolkit.createImage(URL)`, `:460-461`), so of ij1's three ways into a GIF only
    `File ▸ Open...`'s `case GIF` (`:355-356`) reaches the reader nothing here has read.
    """
    if url is None:                                        # :527-528
        return None
    ij_dir = get_directory("imagej")                       # :529
    if ij_dir is None:                                     # :530-531
        return None
    slash = url.rfind("/")                                 # :532
    name = url[slash + 1:]                                 # :533
    path = pathlib.Path(ij_dir + "samples") / name         # :533
    if not path.exists():                                  # :534-535
        return None
    if url.endswith(".gif"):                               # :536-537
        # ij1's own reason, on the line above, verbatim: *"ij.plugin.GIF_Reader does not
        # correctly handle inverting LUTs"*. `Blobs` and `Particles` both record
        # `img.lut=256:6791bece`, an inverting LUT, which is exactly the class of file the
        # comment names — and `Boats` and `Gel` carry the plain grey ramp, so the two
        # pairs are their own control. The branch is also what makes this a *different*
        # path from the same file through `File ▸ Open...`, where `getFileType`'s
        # `case GIF` really does reach `GIF_Reader` (`:355-356`).
        return open_jpeg_or_gif(_with_separator(str(path.parent)), path.name)
    return open_image(path)                                # :538 — IJ.openImage


def _image_type(arr, name):
    """Which ij1 type these pages are, refusing what is not transcribed."""
    if arr.ndim == 4 and arr.shape[-1] in (3, 4) and arr.dtype == np.uint8:
        return COLOR_RGB
    if arr.dtype == np.uint16:
        return GRAY16
    if arr.dtype == np.uint8:
        return GRAY8
    if arr.dtype == np.float32:
        return GRAY32
    raise NotTranscribed(
        f"{name} is {arr.dtype}{'' if arr.ndim == 3 else f' shape {arr.shape}'}; "
        f"transcribed types are {sorted(BIT_DEPTH)} by ij1's numbering")


def set_open_display_range(imp):
    """Opener.java:905-911 — slice 1's extent, copied onto the stack.

    `stack.update(ip)` is the second half and it is observable: it puts slice 1's
    range on the `ImageStack`, so a plane extracted later inherits *that* rather
    than autoscaling to its own extent. PyFiji stores the range once per channel
    (ADR 0007), so the broadcast is what the store already does and `update` needs
    no counterpart — the absence is the transcription, not an omission.
    """
    slice1 = imp.planes.plane(0, 0, 0)
    imp.set_display_range(float(slice1.min()), float(slice1.max()))


def set_stack_display_range(imp):
    """FileOpener.setStackDisplayRange, FileOpener.java:314-332.

    Every slice's own extent, min of the mins and max of the maxes. ij1 narrates
    it — `IJ.showStatus("Calculating stack min and max: i/n")` — because on a
    large stack it is the slowest thing an open does, and it only ever runs when
    slice 1 turned out to be uniform.
    """
    n = imp.stack_size()
    lo, hi = np.inf, -np.inf
    for i in range(1, n + 1):
        IJ.show_status(f"Calculating stack min and max: {i}/{n}")
        c, z, t = imp.position_from_index(i)
        plane = imp.planes.plane(t - 1, z - 1, c - 1)
        lo = min(lo, float(plane.min()))
        hi = max(hi, float(plane.max()))
    imp.set_display_range(lo, hi)


def set_calibration(imp, header):
    """FileOpener.setCalibration, FileOpener.java:390-483.

    Order is load-bearing three times over:

    1. `decodeDescriptionString` runs **first** and mutates the FileInfo — it
       overwrites `unit` with the description's and `pixelDepth` with `spacing`
       (`:617-645`). So the tag-derived unit is only ever a fallback, which is why
       `micron.tif` reports `fi.unit=" "` and a calibration of `µm`.
    2. the spatial calibration is applied only `if (fi.pixelWidth>0.0 &&
       fi.unit!=null)` (`:398`) — an uncalibrated file keeps ij1's defaults rather
       than being given 1/1/1 explicitly, and the distinction shows up in
       `Calibration.scaled`.
    3. `min=`/`max=` are applied **after** the caller's autoscale, and only when
       they are not both zero (`:453-461`).
    """
    cal = imp.calibration
    props = header.props

    # :391-394 — the signed 16-bit calibration, **before** anything the description says,
    # so a `vunit`/`cf` pair below still overrides it exactly as ij1's `setFunction` would.
    # `_normalize_samples` added the 32768 this subtracts back out. Guarded on GRAY16 as
    # `Calibration.setImage` guards on `bitDepth==16`: a virtual open hands this a GRAY32
    # image of the *unshifted* int16 values, which a -32768 offset would corrupt.
    if header.file_type == TYPE_GRAY16_SIGNED and imp.image_type == GRAY16:
        cal.set_signed_16bit()

    # -- decodeDescriptionString's mutations, FileOpener.java:617-645 ----------
    unit = header.unit
    if header.created_by_imagej:
        # `props.getProperty("unit","")` — an ij1 header with no unit line yields
        # the empty string, not the tag's value, which is a real difference: it
        # makes `fi.unit != null` true and so *enables* the calibration branch.
        unit = props.get("unit", "")
    pixel_width = header.pixel_width
    pixel_height = header.pixel_height
    pixel_depth = header.pixel_depth
    spacing = header.number("spacing")
    if spacing is not None:
        # :640-644 — a negative spacing is stored as its magnitude. ij1 writes a
        # negative one for a stack acquired top-down.
        pixel_depth = abs(spacing)

    if pixel_width > 0.0 and unit is not None:
        cal.pixel_width = pixel_width
        cal.pixel_height = pixel_height
        cal.pixel_depth = pixel_depth
        cal.unit = _sanitize_unit(unit)

    # :415-427 — the **density** calibration, which maps raw pixel values to physical
    # ones. Built by #55 for `CT (16-bit DICOM)`, the only row in PyFiji's whole evidence
    # that carries one::
    #
    #     if (fi.valueUnit!=null) {
    #         if (imp.getBitDepth()==32) cal.setValueUnit(fi.valueUnit);
    #         else {
    #             int f = fi.calibrationFunction;
    #             if ((f>=STRAIGHT_LINE && f<=EXP_RECOVERY && fi.coefficients!=null)
    #                     || f==UNCALIBRATED_OD)
    #                 cal.setFunction(f, fi.coefficients, fi.valueUnit, zeroClip);
    #         }
    #     }
    #
    # **A 32-bit image gets the unit and no function** (`:417-418`), which is not a
    # simplification: a float image's samples already *are* the physical values, so a
    # function would apply the mapping twice. The `||` arm matters too —
    # `UNCALIBRATED_OD` (21) is outside the `0..13` range and needs no coefficients.
    #
    # `vunit`, `cf` and `c0..c4` come from `decodeDescriptionString` (`:622-637`), where
    # the coefficient loop **breaks on the first missing key** and then keeps the array
    # only if at least two were read — so `c0` alone is discarded and `c0`+`c2` yields
    # just `c0`, because the break fires at `c1`.
    value_unit = props.get("vunit")
    if value_unit is not None:
        if imp.bit_depth() == 32:
            cal.value_unit = value_unit                   # :417-418
        else:
            coefficients = []
            for i in range(5):                            # :625-631
                c = header.number(f"c{i}")
                if c is None:
                    break
                coefficients.append(c)
            coefficients = tuple(coefficients) if len(coefficients) >= 2 else None
            cf = header.number("cf")                      # :622-623
            function = CALIBRATION_NONE if cf is None else int(cf)
            if ((STRAIGHT_LINE <= function <= EXP_RECOVERY and coefficients is not None)
                    or function == UNCALIBRATED_OD):      # :421-422
                cal.function = function                   # :424 — setFunction
                cal.coefficients = coefficients
                cal.value_unit = value_unit
                # `zeroclip` is read (`:423`) and PyFiji's `Calibration` has no field for
                # it: ij1 uses it only inside `getCTable`, which nothing here builds.
                # No sample carries the key.

    # :429-430 — the frame interval, guarded on non-zero so a file without one
    # keeps the default rather than being set to it.
    finterval = header.double("finterval")
    if finterval != 0.0:
        cal.frame_interval = finterval

    if not props:
        return

    cal.x_origin = header.double("xorigin")           # :438-440
    cal.y_origin = header.double("yorigin")
    cal.z_origin = header.double("zorigin")
    cal.info = props.get("info")                      # :442
    cal.fps = header.double("fps")                    # :444
    cal.time_unit = props.get("tunit", "sec")         # :447
    cal.y_unit = props.get("yunit")                   # :448-449
    cal.z_unit = props.get("zunit")

    # :453-461 — the saved display range wins over the autoscale. The pair is
    # read together and the guard is on *both* being zero, so a legitimate 0..0
    # image cannot be told from an absent header and keeps the autoscale.
    display_min = header.double("min")
    display_max = header.double("max")
    if not (display_min == 0.0 and display_max == 0.0):
        imp.set_display_range(display_min, display_max)

    # :467-482 — the dimensions, and the product test that guards them. ij1's own
    # `if (channels==0) channels = 1` reads as defensive and is not: `getDouble`
    # returns 0.0 for an absent key, so this is how a header naming only `slices=`
    # gets the other two.
    if imp.stack_size() > 1:
        channels = int(header.double("channels")) or 1
        slices = int(header.double("slices")) or 1
        frames = int(header.double("frames")) or 1
        if channels * slices * frames == imp.stack_size():
            imp.set_dimensions(channels, slices, frames)
            # FileOpener.java:479-481 — `hyperstack=true`, and **inside** the product
            # test: a header whose triple does not multiply out gets neither the
            # dimensions nor the flag. Read by `StackWindow.addScrollbars` alone
            # (`image_window.scrollbar_axes`), and by `Opener.makeComposite`'s gate.
            #
            # **It does not survive the samples path**, which is worth knowing before
            # believing a selector count came from here: `ImagePlus(String)`'s copy list
            # (`ImagePlus.java:143-156`) carries the calibration, properties, FileInfo,
            # dimensions, overlay and ROI — and not this. So for every
            # `File ▸ Open Samples` row the flag that decides the band is
            # `CompositeImage.java:96-97`'s, set by the wrap in `url_opener`.
            if header.boolean("hyperstack"):
                imp.open_as_hyperstack = True
        # `imp.composite = True` used to be here, for any multi-channel image, citing
        # `Opener.java:923-928`. That is not this method — `setCalibration` does not wrap —
        # and the rule was not ij1's either. #52 replaced it with `opener.make_composite`,
        # the transcription of `Opener.makeComposite`'s four-conjunct gate, called from
        # `_open_tiff` where both of ij1's call sites meet.


def _sanitize_unit(unit: str) -> str:
    """Calibration.sanitizeUnit — "" becomes "pixel" and "um" becomes "µm".

    Called on the way *in* because ij1's `Calibration.setUnit` is, and the
    consequence is asymmetric: a file whose header says `unit=um` opens calibrated
    in `µm`, so the string on disk and the string on screen differ. `"A"` becomes
    ij1's angstrom symbol, which needs `IJ.angstromSymbol` and is not transcribed.
    """
    if unit is None or unit == "":
        return "pixel"
    if unit == "um":
        return "µm"
    return unit


def apply_slice_labels(imp, header, n_images):
    """The label fork, which is **two mutually exclusive sites** and used to be one.

    `FileOpener.open` opens with `if (fi.nImages>1) return openStack(cm, show);`
    (`FileOpener.java:72-73`) — an **early return**. So:

    * a **stack** reaches `openStack`'s `:285-288`, which sets labels on the stack::

          if (fi.sliceLabels!=null && fi.sliceLabels.length<=stack.size()) {
              for (int i=0; i<fi.sliceLabels.length; i++)
                  stack.setSliceLabel(fi.sliceLabels[i], i+1);
          }

    * a **single image** reaches `open`'s own `:162-163` instead, which puts a lone label
      into the `Slice_Label` **prop**::

          if (fi.sliceLabels!=null&&fi.sliceLabels.length==1&&fi.sliceLabels[0]!=null)
              imp.setProp("Slice_Label", fi.sliceLabels[0]);

    **This function applied the stack rule to both, and #55 is where that showed.**
    `ct.dcm.tif` is a one-page TIFF carrying one label, so PyFiji gave it a stack label
    where ij1 gives it a prop — and since `ImagePlus(String)`'s copy list drops
    `imageProperties` but keeps `slice_labels` (`ImagePlus.java:135-158`), the two answers
    differ by a whole key. `img.labels` for that row is `getStack()`'s **fallback**,
    `title + "\\n" + Info`, and it can only be reached with the prop absent.

    `<=` and not `==` in the stack arm: **fewer** labels than slices is allowed and leaves
    the tail unlabelled, while **more** discards every one. So a header that disagrees with
    the page count in one direction is partially honoured and in the other is ignored — the
    same all-or-nothing/partial split as `apply_channel_luts`, and the two guards land on
    opposite sides of it.

    `n_images` is ij1's `fi.nImages` and **not** `imp.stack_size()`, because the RGB48 arm
    reaches `:162-163` with `nImages==1` after `setDimensions(3,1,1)` has made the stack
    three deep (`FileOpener.java:117-131`). Passing the stack size would send that arm down
    the wrong branch.
    """
    if n_images > 1:                                                  # :72-73
        if header.slice_labels and len(header.slice_labels) <= imp.stack_size():
            imp.slice_labels = list(header.slice_labels)              # :285-288
    elif len(header.slice_labels) == 1 and header.slice_labels[0] is not None:
        imp.slice_label_prop = header.slice_labels[0]                 # :162-163


def make_composite(imp, fi, rgb48=False, multipage_rgb48=False):
    """Opener.makeComposite, `Opener.java:1101-1115` — the third wrap site, and the gate.

        int c = imp.getNChannels();
        boolean composite = c>1 && fi.description!=null
                            && fi.description.indexOf("mode=")!=-1;
        if (c>1 && (imp.getOpenAsHyperStack()||composite) && !imp.isComposite()
                && imp.getType()!=ImagePlus.COLOR_RGB) {
            int mode = IJ.COLOR;
            ... mode=composite -> COMPOSITE, mode=gray -> GRAYSCALE ...
            imp = new CompositeImage(imp, mode);
        }
    """
    from pyfiji.ij1 import composite_image

    if rgb48:
        # `FileOpener.java:135-142`. No gate: the arm builds a 3- or 4-channel stack and
        # wraps it unconditionally. `:143-155`'s display-range and whiteIsZero arms follow.
        mode = composite_image.rgb48_mode_for(fi.description)
        imp = composite_image.wrap(imp, mode, channel_luts=fi.channel_luts,
                                   display_ranges=fi.display_ranges)
        if not fi.display_ranges:
            if imp.n_channels == 4:                                    # FileOpener.java:144-145
                composite_image.reset_display_ranges(imp)
            else:
                lo, hi = float(imp.planes.array.min()), float(imp.planes.array.max())
                for c in range(imp.n_channels):
                    imp.luts[c].min, imp.luts[c].max = lo, hi
        if fi.white_is_zero:                                           # FileOpener.java:154-155
            arg = "" if imp.display_mode == composite_image.COMPOSITE else "stack "
            IJ.run(imp, "Invert", arg)
        return imp
    if multipage_rgb48:
        mode = composite_image.rgb48_mode_for(fi.description)
        imp = composite_image.wrap(imp, mode, channel_luts=fi.channel_luts,
                                   display_ranges=fi.display_ranges)
        if not fi.display_ranges and imp.n_channels == 4:
            composite_image.reset_display_ranges(imp)
        return imp
    channels = imp.n_channels                                          # :1102
    named = (channels > 1 and fi.description is not None               # :1103
             and "mode=" in fi.description)
    if (channels > 1 and (imp.open_as_hyperstack or named)             # :1104
            and not imp.composite and imp.image_type != COLOR_RGB):
        imp = composite_image.wrap(
            imp, composite_image.mode_for(fi.description),             # :1105-1111
            channel_luts=fi.channel_luts, display_ranges=fi.display_ranges)
    return imp
