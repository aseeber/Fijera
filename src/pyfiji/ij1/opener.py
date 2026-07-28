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

The other 17 formats and `HandleExtraFileTypes`; the density-calibration function
(`cf`/`c0..c4`, which needs `Calibration.setFunction` to mean something and no file
in evidence carries); `order=zct` shuffling; ROI and overlay *decoding* — the bytes
are carried onto the `ImagePlus` and `RoiDecoder` is a separate 700-line class;
`checkForCalibrationConflict`, which shows a `GenericDialog` PyFiji has not got;
and `Prefs.convertToMicrons`, whose two branches rewrite `cm` to `um` below a
threshold and cannot fire on any unit in evidence.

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

import pathlib
from dataclasses import dataclass, field

import numpy as np

from pyfiji.ij1 import image_converter, prefs
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import (BIT_DEPTH, GRAY8, GRAY16, GRAY32, COLOR_RGB,
                                   ArrayPlanes, ImagePlus)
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
#: `JAVA_OR_TEXT` is in neither set on its own: `:371-374` opens it only when the
#: name ends `.txt`, and returns null otherwise. `TEXT` and `UNKNOWN` route to
#: Bio-Formats and then `HandleExtraFileTypes` (`:375-384`), neither of which is in
#: scope (ADR 0012), and both come back null for the fixture folder's two
#: sidecars — measured, `docs/wayfinder/import-sequence.tsv`'s `no filter` row.
READER_TYPES = frozenset({TIFF, DICOM, TIFF_AND_DICOM, FITS, PGM, JPEG, GIF, PNG,
                          BMP, ZIP, AVI})

#: Of those, the two with readers here (ADR 0012). `TIFF_AND_DICOM` is *not* one:
#: its bytes are a readable TIFF but `openImage` sends it to `ij.plugin.DICOM`
#: (`:336-338`), so treating it as a TIFF would open the wrong image rather than
#: fail to open one.
TRANSCRIBED_TYPES = frozenset({TIFF, PGM})

#: CompositeImage.java:20-22 — the three display modes `mode=` can name.
COMPOSITE = 1
COLOR = 2
GRAYSCALE = 3
MODES = {"composite": COMPOSITE, "color": COLOR, "grayscale": GRAYSCALE,
         "gray": GRAYSCALE}


class NotTranscribed(image_converter.NotTranscribed):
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
# a horizontal predictor by `tools/tiff_compressed.py`.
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

#: Decoded here with no optional dependency at all.
COMPRESSION_SUPPORTED = frozenset({TIFF_NONE, TIFF_PACKBITS, TIFF_DEFLATE,
                                   TIFF_DEFLATE_ADOBE})
#: Decoded by ij1, and by tifffile only with `imagecodecs` — `pyfiji[codecs]`.
COMPRESSION_NEEDS_CODECS = frozenset({TIFF_LZW})


def refuse_compression(code: int, page: int) -> None:
    """Raise unless this page's compression is one PyFiji can honour.

    Three outcomes and each is a different sentence:

    - in `COMPRESSION_SUPPORTED`, return.
    - LZW: `CompressionNotAvailable`, naming `pyfiji[codecs]`. ij1 reads it
      (measured on real files, `tiff-reference.tsv`), so this is a gap and says
      so — it is not a claim that the file is bad.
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
            "it and tifffile cannot without `imagecodecs`: install "
            "`pyfiji[codecs]`. ADR 0012")
    raise NotTranscribed(
        f"page {page} uses TIFF compression {code}, which ij1 does not read "
        "either (ImageReader.java:946-952 handles PackBits, LZW and Deflate "
        "only)")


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

    def number(self, key: str) -> float | None:
        """FileOpener.getNumber, FileOpener.java:653-660 — None when unparseable.

        `Double.valueOf` on a `NumberFormatException` returns null, so a garbled
        `spacing=x` leaves the default rather than raising. Reproduced.
        """
        s = self.props.get(key)
        if s is None:
            return None
        try:
            return float(s)
        except ValueError:
            return None

    def double(self, key: str) -> float:
        """FileOpener.getDouble — the same, with 0.0 for absent."""
        n = self.number(key)
        return 0.0 if n is None else n

    def boolean(self, key: str) -> bool:
        """FileOpener.getBoolean, FileOpener.java:667-670.

            return s!=null&&s.equals("true")?true:false;

        `"True"` is false, as it is for every other ij1 boolean — see
        `prefs.parse_bool`.
        """
        return self.props.get(key) == "true"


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


def read_header(tf, page) -> TiffHeader:
    """Gather the header from tifffile's tags and its private-tag parse."""
    desc = page.tags.get(270)
    props, by_ij = imagej_props(None if desc is None else desc.value)
    h = TiffHeader(props=props, created_by_imagej=by_ij)

    # TiffDecoder.java:412-424 — photometric 0 is whiteIsZero.
    h.white_is_zero = int(page.photometric) == 0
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
        h.slice_labels = tuple(labels)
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
    return h


# --------------------------------------------------------------------------
# Reading the pages
# --------------------------------------------------------------------------
def read_tiff_planes(path, silent_mode=False):
    """Every page of a TIFF, in file order, with the header of the first.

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

    IJ.reset_escape()                                             # :844
    out = []
    with tifffile.TiffFile(str(path)) as tf:
        pages = tf.pages
        n = len(pages)
        header = read_header(tf, pages[0]) if n else TiffHeader()
        for i, page in enumerate(pages):
            if not silent_mode:
                IJ.show_status(f"Reading: {i + 1}/{n}")            # :848-849
            if IJ.escape_pressed():                               # :850-854
                IJ.beep()
                IJ.show_progress(1.0)
                return None
            refuse_compression(int(page.compression), i + 1)
            out.append(page.asarray())
            IJ.show_progress_index(i, n)                          # :889
    IJ.show_progress(1.0)                                         # :901
    return out, header


def get_file_type(path) -> int:
    """Opener.getFileType, Opener.java:1305-1428 — the whole switch.

    `IOException` is `UNKNOWN` and not a raise (`:1315-1317`), which is how a
    directory or an unreadable file reaches the import's skip rather than its
    error.
    """
    path = pathlib.Path(path)
    try:
        buf = path.read_bytes()[:132]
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
    # little-endian and "MM" big-endian respectively.
    if b0 == 73 and b1 == 73 and b2 == 42 and b3 == 0:
        return TIFF
    if b0 == 77 and b1 == 77 and b2 == 0 and b3 == 42:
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


def open_image(path, silent_mode=False):
    """Opener.openImage, Opener.java:239 — an ImagePlus, not shown.

    `Opener.openImage` returns without displaying anything, which is why a scripted
    measurement can drive it with no window (`tools/convert_reference.js` depends on
    that). Showing is the caller's job.

    **Returns `None` if the read was cancelled**, which is not an error and is not
    raised: `openTiffStack` returns null and its caller reports the file as
    unopenable (`Opener.java:851-853`, `:902-903`). A malformed file still raises —
    the difference is that the user asked for one and not the other.

    Dispatch is on the file's own bytes and never on its extension, as ij1's is:
    the team's `.tif` fixture and a `.pgm` differ in four bytes, not in a name.
    """
    from pyfiji.ij1 import pgm_reader

    path = pathlib.Path(path)
    file_type = get_file_type(path)
    if file_type == TIFF:
        return open_tiff(path, silent_mode)
    if file_type == PGM:
        return pgm_reader.run(path)
    raise NotTranscribed(
        f"{path.name}: getFileType returned {type_name(file_type)} "
        f"({file_type}); only TIFF and PGM are transcribed. `Opener.openImage` "
        "switches over twenty types (Opener.java:333-386)")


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

    **A missing reader still raises.** #41 chose this split rather than swallowing
    everything: a format ij1 *would* have opened and PyFiji has not transcribed —
    JPEG, GIF, PNG, BMP, DICOM, FITS, ZIP, AVI — is a gap in this repo and not a
    property of the file, so it says so. Swallowing it would make a folder of
    JPEGs indistinguishable from an empty one, and the message naming the absent
    reader would reach nobody. That is a **declared divergence** from ij1's
    control flow in the one direction that cannot lose data.

    `silent_mode` defaults to `True` because both of `FolderOpener`'s callers set
    it (`:198`, `:275`) and nothing else calls this.
    """
    path = pathlib.Path(directory) / name if directory else pathlib.Path(name)
    file_type = get_file_type(path)
    if file_type in TRANSCRIBED_TYPES:
        return open_image(path, silent_mode)
    if file_type in READER_TYPES:
        raise NotTranscribed(
            f"{name}: getFileType returned {type_name(file_type)} ({file_type}), "
            "which ij1 opens (Opener.java:333-386) and PyFiji has no reader for. "
            "ADR 0012 names the two that are built. Returning None here would "
            "make this file indistinguishable from a sidecar the import skips")
    return None                                            # `openImage` -> null


def open_tiff(path, silent_mode=False):
    """Opener.openTiffStack + FileOpener.openStack, reduced to their header work.

    ij1 splits here on whether the file says `images=N`: with it, one `FileInfo`
    with `nImages>1` goes to `FileOpener.openStack` and reads a **contiguous**
    block; without it, `openTiffStack` reads page by page
    (`Opener.java:821-822`). The split is invisible above this line — both paths
    end in `setCalibration` — and it is why an ij1-written stack and a foreign one
    open at different display ranges.
    """
    result = read_tiff_planes(path, silent_mode)
    if result is None:
        return None                              # Escape; Opener.java:851-853
    pages, header = result
    if not pages:
        raise ValueError(f"{path.name}: no pages")
    solid = [p.ndim for p in pages if p.ndim > 2 and not (p.ndim == 3
                                                         and p.shape[-1] == 3)]
    if solid:
        # tifffile writes a 3-D array as **one** page carrying every plane, with
        # `{"shape": [...]}` in the description, unless it is asked not to — and
        # that is a tifffile convention rather than a TIFF one. ij1 would see a
        # single IFD whose ImageLength describes one plane and read the first
        # plane only, which is a guess: nothing here has measured it. So the file
        # is refused by name rather than opened as something plausible.
        #
        # The team's own fixture is the *other* tifffile layout — two IFDs, each
        # with its own `{"shape": [2048, 2048]}` — which is why #28 never met this.
        raise NotTranscribed(
            f"{path.name}: page 1 holds {solid[0]} dimensions, so this is "
            "tifffile's single-page 'shaped' layout rather than one IFD per "
            "plane. What ij1 makes of it is unmeasured")
    shapes = {p.shape for p in pages}
    if len(shapes) != 1:
        # Opener.allSameSizeAndType, Opener.java:818-819 — returns null, and the
        # caller reports the file as unopenable rather than opening part of it.
        raise ValueError(f"{path.name}: pages differ in size: {sorted(shapes)}")

    arr = np.stack(pages)                    # (nZ, H, W); ArrayPlanes adds t and c
    image_type = _image_type(arr, path.name)
    if image_type == COLOR_RGB:
        # A chunky RGB page is (H, W, 3); ij1 packs it into one int per pixel
        # (`ColorProcessor`), which is what `type_for_dtype` expects.
        arr = _pack_rgb(arr)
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
    imp = ImagePlus(path.name, ArrayPlanes(arr), image_type=image_type, luts=luts)

    # Opener.java:905-911 / FileOpener.java:133 — slice 1's extent, before the
    # header gets its say.
    if image_type in (GRAY16, GRAY32):
        set_open_display_range(imp)

    apply_slice_labels(imp, header)
    if header.info is not None:
        imp.info = header.info                       # FileOpener.java:290-291

    # `fi.roi` and `fi.overlay` are read (they are on the header) and **dropped**:
    # `decodeAndSetRoi` needs `RoiDecoder`, 700 lines transcribing ij1's own ROI
    # serialisation, and nothing yet draws an overlay. So a TIFF saved with a
    # selection reopens without one, which is a visible gap rather than a silent
    # one — the bytes are in `TiffHeader.roi` for whoever transcribes the decoder.

    set_calibration(imp, header)
    apply_channel_luts(imp, header)

    # FileOpener.java:301-303 — the blank-first-slice fallback, after everything
    # else has had its say. #29 refuted the documented version of this rule for
    # the *other* path; here it is the real one, and it fires only when slice 1 is
    # uniform.
    lo, hi = imp.display_range()
    if lo == hi and imp.stack_size() > 1:
        set_stack_display_range(imp)
    return imp


def _image_type(arr, name):
    """Which ij1 type these pages are, refusing what is not transcribed."""
    if arr.ndim == 4 and arr.shape[-1] == 3 and arr.dtype == np.uint8:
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


def _pack_rgb(arr):
    """(nZ, H, W, 3) uint8 -> (nZ, H, W) int32, ij1's packed 0xFFrrggbb.

    `ColorProcessor` holds one `int` per pixel with alpha forced opaque
    (`FileOpener.java:120`'s `0xFF000000 | r | g | b` is the same packing on the
    read side).
    """
    r = arr[..., 0].astype(np.uint32) << 16
    g = arr[..., 1].astype(np.uint32) << 8
    b = arr[..., 2].astype(np.uint32)
    return np.uint32(0xFF000000) | r | g | b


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
        # Opener.java:923-928 and FileOpener.java:479-481 — ij1 wraps the image in
        # a `CompositeImage` whenever there is more than one channel, and
        # `hyperstack=`/`mode=` only choose how it *renders*. ADR 0007 collapsed
        # that into one flag whose meaning is "per-channel ranges are independent",
        # which all three of ij1's modes share — so this sets the flag and drops
        # the mode. What is lost is real: `mode=color` and `mode=grayscale` look
        # different on screen from `mode=composite`, and nothing here can yet show
        # any of the three. `MODES` names them so the gap has a shape.
        if imp.n_channels > 1:
            imp.composite = True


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


def apply_slice_labels(imp, header):
    """FileOpener.java:285-288 — all of them or none.

        if (fi.sliceLabels!=null && fi.sliceLabels.length<=stack.size()) {
            for (int i=0; i<fi.sliceLabels.length; i++)
                stack.setSliceLabel(fi.sliceLabels[i], i+1);
        }

    `<=` and not `==`: **fewer** labels than slices is allowed and leaves the tail
    unlabelled, while **more** discards every one. So a header that disagrees with
    the page count in one direction is partially honoured and in the other is
    ignored — the same all-or-nothing/partial split as `apply_channel_luts`, and
    the two guards land on opposite sides of it.
    """
    if header.slice_labels and len(header.slice_labels) <= imp.stack_size():
        imp.slice_labels = list(header.slice_labels)


def apply_channel_luts(imp, header):
    """CompositeImage's constructor, CompositeImage.java:79-80 and :151-167.

    Two guards, and the first is the interesting one::

        if (displayRanges!=null && channels!=displayRanges.length/2)
            displayRanges = null;

    A header claiming a different channel count from the file's is **discarded
    entirely** rather than applied to the channels it does cover — so a truncated
    stack loses its ranges rather than getting the wrong ones. The LUT loop has no
    such test and is bounded by `i<channelLuts.length` instead (`:158`), so LUTs
    *are* applied partially. The asymmetry is ij1's.
    """
    nC = imp.n_channels
    ranges = header.display_ranges
    if ranges and nC != len(ranges) // 2:
        ranges = ()
    for c in range(nC):
        lut = imp.luts[c]
        if c < len(header.channel_luts):
            lut = Lut(header.channel_luts[c], lut.min, lut.max)
            imp.luts[c] = lut
        if ranges:
            lut.min = ranges[c * 2]
            lut.max = ranges[c * 2 + 1]
