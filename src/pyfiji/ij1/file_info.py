"""TRANSCRIPTION — ij/io/FileInfo.java, the transport, both ends of it.

ij1's `FileInfo` is 40-odd public fields describing one image file, and it runs in two
directions: `TiffDecoder` fills it on the way in and `FileSaver` fills it on the way
out. This class lived in `ij1/opener.py` until #89 with **six** fields and a docstring
arguing that the transport half had no second end to serve — tifffile is the decoder
here (ADR 0012), so a reader's `FileInfo` only ever had to *survive onto the `ImagePlus`
and say where the image came from*. That argument was right, and `File ▸ Save As ▸
Tiff...` is what retired it: `TiffEncoder` and `ImageWriter` read nothing but this
object, and `FileSaver` is the code that fills it. So the class moved here and grew the
writer's fields, and there is one `FileInfo` in PyFiji as there is one in ij1.

`opener.TiffHeader` is still separate and still says *"this is not `FileInfo`"*, which
is also still true: that is what a *decoder* hands `FileOpener`, and PyFiji's decoder is
tifffile (ADR 0012). `strip_offsets`, `strip_lengths` and `rows_per_strip` are declared as
optional fields so direct `ImageReader` callers can run strip walks while `Opener` stays
on tifffile. What follows is the object the writers and `ImageReader` share with `ImagePlus`.

The field list is not everything ij1 declares. It is what the readers already needed,
plus everything `TiffEncoder`, `ImageWriter` and `FileSaver` read, plus what `toString`
prints — and each absence is named rather than left as a shorter class that looks
complete.

`nImages` IS MUTATED BY THE ENCODER, WHICH IS WHY THIS IS NOT FROZEN
===================================================================
`TiffEncoder`'s constructor does `fi.nImages /= 3` for RGB48 (`TiffEncoder.java:75`) and
sets `fi.offset` to the image offset it computed (`:103`), and `FileSaver` writes
`description`, `sliceLabels`, `info`, `roi`, `overlay`, `properties`, `displayRanges`
and `channelLuts` into the object between construction and the encoder seeing it. A
frozen value object would have to be rebuilt five times along that path, and the
mutation is observable: `docs/wayfinder/tiff-writer-reference.tsv`'s `fi_n` column reads
1 for `rgb48` on a three-slice image, and it is the encoder that made it 1.

ONE SPELLING OF "ABSENT" PER FIELD, AND FOR THE ARRAYS IT IS THE EMPTY TUPLE
===========================================================================
Every array-valued field here is `()` when ij1's would be null. That is the reader's
existing convention (`display_ranges`, `channel_luts`) and the writers agree with it,
because ij1's own tests are all *"is there anything to write"*: `getMetaDataSize` asks
`fi.sliceLabels!=null` and then immediately whether any entry is non-empty
(`TiffEncoder.java:163-172`), and `saveDisplayRangesAndLuts` always writes
`2*channels` ranges, so a zero-length array is unreachable in ij1 and cannot mean
anything different from null. `roi` and `plot` are single byte strings and stay
`None`, because there the two states really are "no ROI" and not "an empty one".

`getType()` IS BROKEN FOR 16-BIT UNSIGNED AND THE BUG IS TRANSCRIBED
===================================================================
`FileInfo.java:249` is::

    case GRAY10_UNSIGNED: case GRAY12_UNSIGNED: GRAY16_UNSIGNED: return "ushort";

Three labels, and only the first two are `case` labels. `GRAY16_UNSIGNED:` is a plain
Java **labelled statement**, so `fileType == GRAY16_UNSIGNED` — by far the commonest
16-bit file — matches no case and falls to `default: return ""`. Measured, not deduced:
every `g16*` row of the writer reference carries `type=` empty in its `fi_str` column
where the 8-bit rows carry `type=byte`. `_TYPE_NAMES` reproduces it, because `toString`
is what `TiffEncoder.write` logs for a stack over 4 GB (`:146`) and that message is the
only thing a user gets in that case.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

# ---------------------------------------------------------------------------
# File types, FileInfo.java:11-74. All 21 are named because `bytes_per_pixel`
# and `_TYPE_NAMES` both cover the whole set, and a partial list would make
# their fallbacks unreachable for the wrong reason.
#
# `opener` re-exports the four it already used under its own `TYPE_*` names, so a
# citation resolves from either side.
# ---------------------------------------------------------------------------
GRAY8 = 0
GRAY16_SIGNED = 1
GRAY16_UNSIGNED = 2
GRAY32_INT = 3
GRAY32_FLOAT = 4
COLOR8 = 5
RGB = 6
RGB_PLANAR = 7
BITMAP = 8
ARGB = 9
BGR = 10
GRAY32_UNSIGNED = 11
RGB48 = 12
GRAY12_UNSIGNED = 13
GRAY24_UNSIGNED = 14
BARG = 15
GRAY64_FLOAT = 16
RGB48_PLANAR = 17
ABGR = 18
CMYK = 19
GRAY10_UNSIGNED = 20

# File formats, FileInfo.java:77-86.
UNKNOWN = 0
RAW = 1
TIFF = 2
GIF_OR_JPG = 3
FITS = 4
BMP = 5
DICOM = 6
ZIP_ARCHIVE = 7
PGM = 8
IMAGEIO = 9

# Compression modes, FileInfo.java:89-96. Only COMPRESSION_NONE is ever written
# by the TIFF writer — `TiffEncoder.writeIFD` hard-codes tag 259 to 1 (`:292`) and
# never consults `fi.compression` — but it is the constructor's default, so the
# constant is what says the default is a choice.
COMPRESSION_UNKNOWN = 0
COMPRESSION_NONE = 1
LZW = 2
LZW_WITH_DIFFERENCING = 3
JPEG = 4
PACK_BITS = 5
ZIP = 6
ZIP_WITH_DIFFERENCING = 7

#: FileInfo.getBytesPerPixel, FileInfo.java:188-198. Read by `ImageWriter.write` to
#: decide whether to show a progress bar (`:277`) and by nothing else here — but the
#: **zero** for an unhandled type is load-bearing, because it makes that test
#: `0 < 26214400` and so silences the bar rather than raising.
_BYTES_PER_PIXEL = {
    GRAY8: 1, COLOR8: 1, BITMAP: 1,
    GRAY16_SIGNED: 2, GRAY16_UNSIGNED: 2, GRAY12_UNSIGNED: 2, GRAY10_UNSIGNED: 2,
    GRAY32_INT: 4, GRAY32_UNSIGNED: 4, GRAY32_FLOAT: 4, ARGB: 4,
    GRAY24_UNSIGNED: 4, BARG: 4, ABGR: 4, CMYK: 4,
    RGB: 3, RGB_PLANAR: 3, BGR: 3,
    RGB48: 6, RGB48_PLANAR: 6,
    GRAY64_FLOAT: 8,
}

#: `FileInfo.getType`, FileInfo.java:245-267 — and `GRAY16_UNSIGNED` is **absent on
#: purpose**. See the module docstring: ij1's `case` for it is a labelled statement,
#: so it falls through to `default` and `toString` prints an empty type for the
#: commonest 16-bit file there is.
_TYPE_NAMES = {
    GRAY8: "byte",
    GRAY16_SIGNED: "short",
    GRAY10_UNSIGNED: "ushort", GRAY12_UNSIGNED: "ushort",
    GRAY32_INT: "int",
    GRAY32_UNSIGNED: "uint",
    GRAY32_FLOAT: "float",
    COLOR8: "byte(lut)",
    RGB: "RGB",
    RGB_PLANAR: "RGB(p)",
    RGB48: "RGB48",
    BITMAP: "bitmap",
    ARGB: "ARGB",
    ABGR: "ABGR",
    BGR: "BGR",
    BARG: "BARG",
    GRAY64_FLOAT: "double",
    RGB48_PLANAR: "RGB48(p)",
}


@dataclass
class FileInfo:
    """One image file's description, with ij1's own field defaults.

    The defaults are `FileInfo`'s constructor (`FileInfo.java:156-166`) plus the field
    initialisers above it. Two of them are worth naming because a reader gets them
    wrong from the field list: `fileName` is `"Untitled"` and not empty, and
    `directory` and `url` are `""` and not null. Every one shows up in `toString`,
    which is how the writer reference asserts them.

    **`None` and `""` are different, in all three**, and that distinction is the
    reader's (`command_survey.fi_string` has a four-way branch on it):
    `ImagePlus.getOriginalFileInfo`'s lazy arm sets `directory` to null on purpose
    (`ImagePlus.java:2461-2469`), `open_zip`'s `if (parent!=null)` guard (`:1073`) means
    a file at a filesystem root leaves `directory` null where a normal one gets a
    string, and `folder_opener._finish` blanks a *name* deliberately. So these are
    `str | None` with a non-null default, and a caller that means null says so.
    """

    # -- where the bytes came from: the reader's half ------------------------
    #: `FileInfo.directory` — ends in a separator when set, because every writer
    #: puts one there (`TiffDecoder` through `IJ.addSeparator`, `open_zip` by
    #: appending the separator).
    directory: str | None = ""
    file_name: str | None = "Untitled"
    #: The URL an image was fetched from, filled by `URLOpener` at `:53-56` and left
    #: empty by every file-based path — which is why `img.fi` for a local TIFF ends
    #: in `|-`.
    url: str | None = ""
    #: File format (TIFF, GIF_OR_JPG, BMP, ...), used by `File ▸ Revert`. `open_zip`
    #: sets it (`Opener.java:1071`) and it is the only field that distinguishes the
    #: zip path's result from a plain TIFF's.
    file_format: int = UNKNOWN
    #: `FileInfo.description` — `TiffDecoder.saveImageDescription` puts tag 270 here
    #: verbatim (`TiffDecoder.java:207`). `None` for a file that has none *and* for one
    #: whose description is under seven characters, which `:206` returns before the
    #: assignment — a state ij1 tests for on both arms of the gate. On the **writing**
    #: side `FileSaver` puts `getDescriptionString()` here and `TiffEncoder` turns it
    #: into the bytes of tag 270.
    description: str | None = None
    file_type: int = GRAY8

    # -- geometry and pixels ------------------------------------------------
    width: int = 0
    height: int = 0
    #: Set by `TiffEncoder`'s constructor to the offset it computed (`:103`), which is
    #: the only value the writer ever puts here.
    offset: int = 0
    n_images: int = 1
    gap_between_images: int = 0
    #: `ImagePlus.isInvertedLut()` on the way out (`ImagePlus.java:2387`), and
    #: photometric MINISWHITE on the way in. The one thing that moves
    #: PhotometricInterpretation off 1.
    white_is_zero: bool = False
    #: **Set twice on the writing path, and the second one wins.**
    #: `ImagePlus.getFileInfo` hard-codes it false (`:2388`) and `TiffEncoder`'s
    #: constructor immediately overwrites it from `Prefs.intelByteOrder` (`:34`). So
    #: this field never carries a decision of its own — see `prefs.INTEL_BYTE_ORDER`.
    intel_byte_order: bool = False
    compression: int = COMPRESSION_NONE
    #: The pixels. A 2-D array for one image, a sequence of 2-D arrays for a stack —
    #: `ImageWriter.write` tests `fi.pixels instanceof Object[]` (`:275`) for exactly
    #: that distinction, and `write` raises if the shape and `nImages` disagree.
    pixels: Any = None
    samples_per_pixel: int = 1

    # -- palette ------------------------------------------------------------
    #: `lutSize` and the three byte arrays `reds`/`greens`/`blues` (`:117-120`). ij1
    #: keeps them apart because that is what `IndexColorModel` hands out;
    #: `writeColorMap` reads all three by index (`TiffEncoder.java:359-363`), so one
    #: `(lut_size, 3)` array serves. `lut_size` stays its own field because
    #: `TiffEncoder`'s `fi.lutSize>0` test is asked of images whose palette is absent.
    lut_size: int = 0
    palette: np.ndarray | None = None

    # -- calibration --------------------------------------------------------
    pixel_width: float = 1.0
    pixel_height: float = 1.0
    pixel_depth: float = 1.0
    unit: str | None = None
    calibration_function: int = 0
    coefficients: tuple[float, ...] = ()
    value_unit: str | None = None
    frame_interval: float = 0.0

    # -- metadata, all of it written into private tag 50839 -----------------
    slice_labels: tuple[str | None, ...] = ()
    info: str | None = None
    #: `FileInfo.java:145-146` — the saved per-channel display ranges and LUTs.
    #: **On the reading side these are read by `CompositeImage` and nothing else** in
    #: the whole of ij1 (`CompositeImage.java:79-80`, plus `FileOpener.java:143`'s
    #: guard), which is what #52 moved them here for. On the writing side
    #: `FileSaver.saveDisplayRangesAndLuts` fills both for a composite.
    display_ranges: tuple[float, ...] = ()
    channel_luts: tuple[np.ndarray, ...] = ()
    properties: tuple[str, ...] = ()
    #: `fi.metaDataTypes`/`fi.metaData` (`:143-144`), the escape hatch a plugin uses to
    #: add its own typed blocks. Transcribed because `getMetaDataSize` and
    #: `writeMetaData` both have an arm for them and the arm is reachable from outside
    #: ij1; nothing in PyFiji fills them.
    metadata_types: tuple[int, ...] = ()
    metadata: tuple[bytes, ...] = ()
    #: `fi.roi` and `fi.overlay` (`:148-149`), serialised by `ij.io.RoiEncoder`.
    #: **PyFiji has the decoder and not the encoder** (`ij1/roi_decoder.py`, #60), so
    #: `FileSaver` refuses by name rather than dropping them; these exist so the
    #: refusal is a missing *encoder* and not a missing field. The `group=gap` rows of
    #: `docs/wayfinder/tiff-writer-reference.tsv` record what ij1 writes.
    roi: bytes | None = None
    overlay: tuple[bytes, ...] = ()
    #: `fi.plot` (`:147`), a serialised `ij.gui.Plot`. Declared so `getMetaDataSize`'s
    #: arm for it is a real branch over a real field; nothing in PyFiji builds a plot.
    plot: bytes | None = None

    # -- the rest -----------------------------------------------------------
    image_saved: bool = False
    open_next_dir: str | None = None
    open_next_name: str | None = None
    #: `fi.virtualStack` (`:126`). ij1's four `write*VirtualStack` methods pull each
    #: slice through `VirtualStack.getProcessor` instead of from `fi.pixels`, and
    #: PyFiji's nearest thing is `image_plus.FilePlanes`. Declared and refused rather
    #: than mapped: `FileSaver.saveAsTiffStack` also **rejects saving a virtual stack
    #: in place** (`:191-196`) and fills `sliceLabels` from a different loop, so
    #: mapping the field without those two would be a writer that could silently
    #: overwrite its own source.
    virtual_stack: Any = None
    #: `fi.longOffset`/`longGap` (`:139-141`), the 64-bit spellings `get_offset` and
    #: `get_gap` prefer. Nothing on the writing side sets them — `TiffEncoder` writes
    #: `fi.offset` as an `int` (`:103`) — so they exist for the accessors to have the
    #: branch ij1 has.
    long_offset: int = 0
    long_gap: int = 0
    #: `fi.stripOffsets`, `fi.stripLengths`, `fi.rowsPerStrip` (`FileInfo.java:114-116`).
    #: `Opener` stays on `tifffile` (ADR 0012), while direct `ImageReader` callers
    #: (compressed strip walks and `readRGB48`) can supply strip metadata here.
    strip_offsets: list[int] | None = None
    strip_lengths: list[int] | None = None
    rows_per_strip: int = 0

    # `fi.debugInfo`, `fi.inputStream` and `fi.sliceNumber` remain absent:
    # neither writer nor `ImageReader` reads any of them (`Opener` stays on tifffile
    # under ADR 0012).

    # -- accessors ---------------------------------------------------------
    def bytes_per_pixel(self) -> int:
        """FileInfo.getBytesPerPixel, FileInfo.java:188-198."""
        return _BYTES_PER_PIXEL.get(self.file_type, 0)

    def get_offset(self) -> int:
        """FileInfo.getOffset, FileInfo.java:178-180::

            return longOffset>0L?longOffset:((long)offset)&0xffffffffL;

        The mask is what makes a 3 GB offset readable out of a signed `int` field.
        """
        if self.long_offset > 0:
            return self.long_offset
        return self.offset & 0xFFFFFFFF

    def get_gap(self) -> int:
        """FileInfo.getGap, FileInfo.java:183-185 — the same shape as `get_offset`."""
        if self.long_gap > 0:
            return self.long_gap
        return self.gap_between_images & 0xFFFFFFFF

    def file_path(self) -> str:
        """FileInfo.getFilePath, FileInfo.java:169-175 — `IJ.addSeparator(dir)+fileName`."""
        from pyfiji.ij1.ij import add_separator

        directory = self.directory if self.directory is not None else ""
        return add_separator(directory) + (self.file_name or "")

    def __str__(self) -> str:
        """FileInfo.toString, FileInfo.java:200-218.

        Reproduced verbatim, separators and all, because `TiffEncoder.write` logs it as
        the *whole* of what a user gets when a stack exceeds 4 GB (`:145-146`) — that
        line tells them how to reopen the file as raw. Three spellings to keep: the byte
        order prints `little`/`big` rather than a boolean, `whiteIsZero` prints `t`/`f`,
        and `ranges` prints **half** the array's length (pairs) or the literal `null`.
        """
        ranges = str(len(self.display_ranges) // 2) if self.display_ranges else "null"
        return (f"name={self.file_name}"
                f", dir={self.directory}"
                f", width={self.width}"
                f", height={self.height}"
                f", nImages={self.n_images}"
                f", offset={self.get_offset()}"
                f", gap={self.get_gap()}"
                f", type={_TYPE_NAMES.get(self.file_type, '')}"
                f", byteOrder={'little' if self.intel_byte_order else 'big'}"
                f", format={self.file_format}"
                f", url={self.url}"
                f", whiteIsZero={'t' if self.white_is_zero else 'f'}"
                f", lutSize={self.lut_size}"
                f", comp={self.compression}"
                f", ranges={ranges}"
                f", samples={self.samples_per_pixel}")
