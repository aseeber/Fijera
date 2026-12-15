"""TRANSCRIPTION — ij/io/FileOpener.java, the half that turns a `FileInfo` into pixels.

682 lines in ij1 and **the other half of this class was already here**: `ij1/opener.py`'s
first line says so — *"ij/io/Opener.java, plus the header half of ij/io/FileOpener.java"* —
and ADR 0012 is why. tifffile decodes a TIFF, so what a TIFF needs from `FileOpener` is
`setCalibration`, `decodeDescriptionString` and the RGB48 channel split, and those went to
the module that had the header to read them off. What stayed behind is this: the switch on
`fi.fileType`, the stack loop, the stream, and `revertToSaved`.

Three menu rows waited on it and [#510](https://github.com/aseeber/PyFiji/issues/510) is
the ticket that paid them:

    File > Import > Raw...              ImportDialog.java:214-215   -> runs
    File > Revert                       ImagePlus.java:2317         -> runs
    File > Import > TIFF Virtual Stack  FileInfoVirtualStack:115    -> stops one class
                                                                       earlier; see that
                                                                       module

WHAT THE TWO LANDED CELLS ARE DIGESTS OF
========================================
`docs/wayfinder/command-effects.tsv:49` — `Raw...` — is **a 224-byte file read as a
512x512 plane**, because `ImportDialog`'s shipped defaults are 512 by 512 at 8 bits and
`ImageReader.read8bitImage` treats the end of the file as a counter rather than an error
(`image_reader.ImageReader.eof_error`). 261,920 of that image's pixels were never written
and `img.px=cc6a9b5d` is the digest of the result.

`:87` — `Revert` — is the **other** arm of `revertToSaved`, and it is the one a reader
expecting a raw read would miss: `:343-344` is `if (!path.endsWith(".raw")) imp2 =
IJ.openImage(path)`, so reverting a TIFF never touches `ImageReader` at all. It re-opens
the file through `ij.io.Opener` and hands the result to `ImagePlus.setImage(ImagePlus)`,
which is the wholesale replacement `commands.NOT_TRANSCRIBED['revert']` named for four
tickets. The raw `switch` below it (`:354-386`) is the fallback for a `.raw` path and for
a re-open that returned null.

THE TWO CARRIERS OF `setCalibration`, WHICH IS ONE METHOD IN ij1
================================================================
ADR 0012 split the decoder out, and the consequence lands exactly here: ij1 has one
`setCalibration(ImagePlus)` reading one `FileInfo` that `TiffDecoder` filled, where this
port has a `FileInfo` (`ij1/file_info.py`, filled by `ImportDialog` and by the writers) and
an `opener.TiffHeader` (filled by tifffile). `opener.set_calibration` is the transcription
over the second; `set_calibration` below is the first, and it delegates the description
half rather than spelling it twice — see its docstring for the one place the two carriers
can disagree.

WHAT IS NOT TRANSCRIBED, EACH FOR ITS OWN REASON
================================================
* `:52` and `:54`, `Recorder.suspendRecording()`/`resumeRecording()`. PyFiji has no macro
  Recorder; `text_reader.py`'s module docstring is where that absence is argued, and
  `Recorder.recordCall` in `ij.io.ImportDialog` is the same one.
* `:430-431`, `checkForCalibrationConflict`. A `GenericDialog` over the *global*
  calibration, which `image_properties.GLOBAL_CALIBRATION_ABSENT` is the declaration of —
  and `:203`'s `setShowConflictMessage` is already named there.
* `:402-408`, the centimetre-to-micron conversion, which is gated on
  `Prefs.convertToMicrons`. Declared: `ij1/prefs.py` has no key for it, ij1 initialises it
  `true` with no load line (`Prefs.java:76`), and `opener.set_calibration` does not have it
  either — so this is a gap in the *port* and not a difference between its two carriers.
  No committed cell carries a `cm` unit.
* `fi.inputStream` (`:520-521`), which is one of the decoder fields
  `file_info.py` leaves out on purpose.
"""
from __future__ import annotations

import gzip
import io
import os
import pathlib
import struct
import urllib.request

import numpy as np

from pyfiji.ij1 import (
    composite_image,
    file_info as fi_module,
    lut as lut_module,
    opener as opener_module,
    roi_decoder,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, ImagePlus
from pyfiji.ij1.image_reader import ImageReader, RandomAccessStream
from pyfiji.ij1.shortfall import NotTranscribed

#: `FileOpener.error`'s title, `:581`. `IJ.error("FileOpener", msg2)` — the class name and
#: not the row's label, which is `FileInfoVirtualStack`'s habit too (`ERROR_TITLE` there is
#: `Virtual Stack`).
ERROR_TITLE = "FileOpener"

#: `validateFileInfo`'s free pass, `:550-551`: an offset below this is accepted without the
#: file length being consulted at all. Named because it is the reason `Raw...`'s committed
#: cell opens a 224-byte file as a 512x512 plane rather than being refused — the offset is
#: 0, so `:558-565`'s `offset+size>length` test is never reached.
TRUSTED_OFFSET = 1000

#: `:519` — the two suffixes that make a stream gzipped. A **name** test and not a sniff,
#: which is `file_info_virtual_stack.is_zip`'s asymmetry one class over.
GZIP_SUFFIXES = (".gz", ".GZ")

#: `FileOpener.showConflictMessage` (`:36`) and `silentMode` (`:38`) — two **static**
#: fields, so they outlive any one opener. `setShowConflictMessage` is `:673-675` and
#: `setSilentMode` is `:677-679`; the first is `Image ▸ Properties...`'s *Global* checkbox
#: reaching in (`image_properties.py:111`) and the second is `FolderOpener`'s.
show_conflict_message = True
silent_mode = False


def set_show_conflict_message(b):
    """setShowConflictMessage, FileOpener.java:673-675 — one assignment.

        public static void setShowConflictMessage(boolean b) { showConflictMessage = b; }

    `image_properties.py:111` is where this method is named as the door `Image ▸
    Properties...`'s *Global* checkbox would reach, and `GLOBAL_CALIBRATION_ABSENT` is why
    that row declines. The flag's other writer is `checkForCalibrationConflict`'s own
    *Disable these Messages* checkbox (`:502-505`), which is the half this port cannot
    reach — so this setter is live and the dialog that also clears it is not.
    """
    global show_conflict_message
    show_conflict_message = b


def set_silent_mode(mode):
    """setSilentMode, FileOpener.java:677-679 — `FolderOpener`'s quiet flag.

    It suppresses `IJ.showStatus`, `IJ.showProgress` and routes `error` to the Log instead
    of a dialog (`:577-581`), and `openStack` **clears it on an escape** (`:262`) rather
    than leaving the next open quiet.
    """
    global silent_mode
    silent_mode = mode


def create_color_model(fi):
    """createColorModel, FileOpener.java:508-514.

        if (fi.lutSize>0)
            return new IndexColorModel(8, fi.lutSize, fi.reds, fi.greens, fi.blues);
        else
            return LookUpTable.createGrayscaleColorModel(fi.whiteIsZero);

    A **module function** where ij1's is an instance method taking the `FileInfo` as an
    argument — which is ij1's own shape, since it never reads `this.fi`. `opener.py:1520-1532`
    transcribes the same three lines over a `TiffHeader` and its comment is the reading:
    `createGrayscaleColorModel(true)` fills `rLUT[255-i]=i`, which is `lut.inverting()`'s
    descending ramp, so a MINISWHITE file opens with an inverted *palette* and untouched
    pixels.
    """
    if fi.lut_size > 0:                                           # :510
        return lut_module.Lut(fi.palette)                         # :511
    return lut_module.inverting() if fi.white_is_zero else lut_module.grayscale()   # :513


def validate_file_info(path, fi):
    """validateFileInfo(File, FileInfo), FileOpener.java:543-567 — **four exits and a
    quarter**.

        if (fi.width<=0 || fi.height<=0) {error(...); return false;}
        if (offset>=0 && offset<1000L) return true;
        if (offset<0L) {error(...); return false;}
        if (fi.fileType==BITMAP || fi.compression!=COMPRESSION_NONE) return true;
        long size = fi.width*fi.height*fi.getBytesPerPixel();
        size = fi.nImages>1?size:size/4;
        if (fi.height==1) size = 0;
        if (offset+size>length) {error(...); return false;}

    **`size/4` for a single image is the whole of why `Raw...`'s cell opens.** The check is
    deliberately loose — a single plane is accepted if a *quarter* of it fits — and an
    offset below `TRUSTED_OFFSET` skips the file-length test entirely, which is the arm the
    cell takes with `offset=0`. A stack gets the full-size test, so `Number of images:` is
    the field that makes this method refuse.

    `fi.height==1` zeroing the size (`:561`) is ij1's own comment: *"allows plugins to read
    info of unknown length at end of file"*.
    """
    offset = fi.get_offset()                                      # :544
    length = 0
    if fi.width <= 0 or fi.height <= 0:                           # :546
        error("Width or height <= 0.", fi, offset, length)        # :547
        return False
    if 0 <= offset < TRUSTED_OFFSET:                              # :550
        return True                                               # :551
    if offset < 0:                                                # :552
        error("Offset is negative.", fi, offset, length)          # :553
        return False
    if fi.file_type == fi_module.BITMAP or \
            fi.compression != fi_module.COMPRESSION_NONE:         # :556
        return True                                               # :557
    length = os.path.getsize(path)                                # :558
    size = fi.width * fi.height * fi.bytes_per_pixel()            # :559
    size = size if fi.n_images > 1 else size // 4                 # :560
    if fi.height == 1:                                            # :561
        size = 0
    if offset + size > length:                                    # :562
        error("Offset + image size > file length.", fi, offset, length)   # :563
        return False
    return True                                                   # :566


def error(msg, fi, offset, length):
    """error(String, FileInfo, long, long), FileOpener.java:569-582.

        String msg2 = "FileInfo parameter error. \\n" + msg + "\\n \\n"
            + "  Width: " + fi.width + "\\n" ... ;
        if (silentMode) { IJ.log("Error opening "+fi.getFilePath()); IJ.log(msg2); }
        else IJ.error("FileOpener", msg2);

    The `"\\n \\n"` between the message and the table is a newline, a **space** and another
    newline — ij1's way of making `GenericDialog`'s multi-line label leave a blank row that
    is not collapsed. Reproduced verbatim because the string is what a Log line records.

    The `File length:` row is printed only when a length was read, which separates the
    three callers: the two that refuse above `TRUSTED_OFFSET` print it and the two that
    refuse on dimensions or a negative offset do not.
    """
    msg2 = ("FileInfo parameter error. \n"                        # :570
            + msg + "\n \n"                                       # :571
            + "  Width: " + str(fi.width) + "\n"                  # :572
            + "  Height: " + str(fi.height) + "\n"                # :573
            + "  Offset: " + str(offset) + "\n"                   # :574
            + "  Bytes/pixel: " + str(fi.bytes_per_pixel()) + "\n"   # :575
            + ("  File length: " + str(length) + "\n" if length > 0 else ""))   # :576
    if silent_mode:                                               # :577
        IJ.log("Error opening " + fi.file_path())                 # :578
        IJ.log(msg2)                                              # :579
    else:
        IJ.error(ERROR_TITLE, msg2)                               # :581


class _OwnedGzipStream(gzip.GzipFile):
    """`GzipFile` that closes the wrapped raw stream on `close()`."""

    def __init__(self, raw_stream):
        super().__init__(fileobj=raw_stream, mode="rb")
        self._owned_raw = raw_stream

    def close(self):
        try:
            super().close()
        finally:
            if self._owned_raw is not None:
                self._owned_raw.close()
                self._owned_raw = None


def create_input_stream(fi):
    """createInputStream(FileInfo), FileOpener.java:517-541.

        boolean gzip = fi.fileName!=null && (fi.fileName.endsWith(".gz")||...);
        ...
        if (fi.url!=null && !fi.url.equals(""))
            is = new URL(fi.url+fi.fileName).openStream();
        else {
            if (fi.directory!=null && ... !fi.directory.endsWith(separator)) fi.directory += separator;
            File f = new File(fi.getFilePath());
            if (gzip) fi.compression = FileInfo.COMPRESSION_UNKNOWN;
            if (f==null || !f.exists() || f.isDirectory() || !validateFileInfo(f, fi)) is = null;
            else is = new FileInputStream(f);
        }
        if (is!=null) {
            if (fi.compression>=FileInfo.LZW) is = new RandomAccessStream(is);
            else if (gzip) is = new GZIPInputStream(is, 50000);
        }

    **It mutates the `FileInfo` twice and both mutations outlive the call**: the separator
    is appended to `fi.directory` (`:525-526`) and a `.gz` name sets `fi.compression` to
    `COMPRESSION_UNKNOWN` (`:528`). The second is what keeps the gzip arm from then being
    wrapped as a strip walk at `:535` — `COMPRESSION_UNKNOWN` is 0, below `LZW` — so the
    order of those two statements is load-bearing and is not a tidy-up.

    Returns `None` where ij1 returns null, which every caller tests.
    """
    gzipped = fi.file_name is not None and fi.file_name.endswith(GZIP_SUFFIXES)   # :519
    if fi.url:                                                    # :522-523
        stream = urllib.request.urlopen(fi.url + (fi.file_name or ""), timeout=30)
    else:
        if fi.directory is not None and len(fi.directory) > 0 \
                and not (fi.directory.endswith(os.sep) or fi.directory.endswith("/")):
            fi.directory += os.sep                                # :525-526
        path = fi.file_path()                                     # :527
        if gzipped:                                               # :528
            fi.compression = fi_module.COMPRESSION_UNKNOWN
        p = pathlib.Path(path)
        if not p.exists() or p.is_dir() or not validate_file_info(path, fi):   # :529
            return None                                           # :530
        stream = open(path, "rb")                                 # :532
    if fi.compression >= fi_module.LZW:                           # :535-536
        return RandomAccessStream(stream)
    if gzipped:                                                   # :537-538
        return _OwnedGzipStream(stream)
    return stream                                                 # :540


class FileOpener:
    """FileOpener, FileOpener.java:32-682.

    ij1's javadoc: *"Opens or reverts an image specified by a FileInfo object. Images can
    be loaded from either a file (directory+fileName) or a URL (url+fileName)."*

    `width` and `height` are copied in the constructor and **not** re-read, so a caller
    that edits `fi.width` after constructing gets the old geometry everywhere below. That
    is ij1's, and `FileInfoVirtualStack.getProcessor:203` is the method that relies on
    constructing a fresh opener per slice because of it.
    """

    def __init__(self, fi):
        """FileOpener(FileInfo), FileOpener.java:40-47.

        The `IJ.debugMode` log at `:46` prints `"FileInfo: "+fi`, which is
        `file_info.FileInfo.__str__` — transcribed there verbatim for the writer's sake and
        read here for the first time.
        """
        self.fi = fi
        self.width = 0
        self.height = 0
        if fi is not None:                                        # :42
            self.width = fi.width                                 # :43
            self.height = fi.height                               # :44
        #: `:37` — written by `readPixels` from the reader's own fields and read by the
        #: RGB48 arm alone. Kept because `read_pixels` assigns them and a reader of that
        #: method would otherwise find two writes with no reader.
        self.min_value = 0.0
        self.max_value = 0.0

    # -- the three doors ---------------------------------------------------

    def open_image(self):
        """openImage, FileOpener.java:50-56 — `open(false)` inside a Recorder bracket.

            boolean headless = GraphicsEnvironment.isHeadless();
            if (!headless) Recorder.suspendRecording();
            ImagePlus imp = open(false);
            if (!headless) Recorder.resumeRecording();

        The bracket is the whole difference from `open(false)`, and PyFiji has no Recorder
        — so this method and `open(show=False)` are the same call here and both are kept,
        because `Raw.open` (`Raw.java:30`) deliberately calls the *second* and
        `ImportDialog.openImage:215` calls the first. A port that collapsed them would lose
        the one place ij1 records a raw open and the one place it does not.
        """
        return self.open(False)                                   # :53

    def open(self, show=True):
        """open(boolean), FileOpener.java:64-176 — the switch, and everything after it.

        `open()` with no argument is ij1's `:59-61`, which is `open(true)`; the default
        argument is that overload.

        Five groups of file types reach five processors (`:74-157`), and the grouping is
        **not** by bit depth — `GRAY24_UNSIGNED` is a 24-bit integer that lands in a
        `FloatProcessor` beside `GRAY64_FLOAT`, and `BITMAP` lands in a `ByteProcessor`
        beside `GRAY8` because `read1bitImage` has already expanded each bit to 0 or 255.

        **`fi.nImages>1` returns before the switch** (`:72-73`), so everything below runs
        for a single image only; `open_stack` has its own copies of the `Info`, roi,
        overlay and properties lines and they are in a *different order* — `imp.show()`
        happens before `setFileInfo` and `setCalibration` there and after them here
        (`:298-300` against `:158-174`).

        `imp.setFileInfo(fi)` at `:158` is unconditional and `imp` is null for a file type
        with no case, so ij1 answers an unhandled type with a `NullPointerException` rather
        than a message. The only type that can reach it here is RGB48; see
        `RGB48_SENTENCE`.
        """
        fi = self.fi
        cm = create_color_model(fi)                               # :71
        if fi.n_images > 1:                                       # :72
            return self.open_stack(cm, show)                      # :73
        if fi.file_type in (fi_module.GRAY8, fi_module.COLOR8,
                            fi_module.BITMAP):                    # :75-77
            pixels = self.read_pixels(fi)                         # :78
            if pixels is None:                                    # :79
                return None
            imp = self._image(pixels, GRAY8, cm)                  # :80-81
        elif fi.file_type in (fi_module.GRAY16_SIGNED, fi_module.GRAY16_UNSIGNED,
                              fi_module.GRAY12_UNSIGNED,
                              fi_module.GRAY10_UNSIGNED):         # :83-86
            pixels = self.read_pixels(fi)                         # :87
            if pixels is None:                                    # :88
                return None
            imp = self._image(pixels, GRAY16, cm)                 # :89-90
        elif fi.file_type in (fi_module.GRAY32_INT, fi_module.GRAY32_UNSIGNED,
                              fi_module.GRAY32_FLOAT, fi_module.GRAY24_UNSIGNED,
                              fi_module.GRAY64_FLOAT):            # :92-96
            pixels = self.read_pixels(fi)                         # :97
            if pixels is None:                                    # :98
                return None
            imp = self._image(pixels, GRAY32, cm)                 # :99-100
        elif fi.file_type in (fi_module.RGB, fi_module.BGR, fi_module.ARGB,
                              fi_module.ABGR, fi_module.BARG,
                              fi_module.RGB_PLANAR, fi_module.CMYK):   # :102-108
            pixels = self.read_pixels(fi)                         # :109
            if pixels is None:                                    # :110
                return None
            # `new ColorProcessor(width, height, (int[])pixels)` — **no colour model**,
            # which is the one switch arm that drops `cm` (`:111`). A `ColorProcessor`
            # carries a `DirectColorModel` it builds itself, so a ColorMap tag on a 24-bit
            # file is read and discarded.
            imp = self._image(_cmyk_invert(pixels, fi), COLOR_RGB, None)   # :111-114
        elif fi.file_type in (fi_module.RGB48, fi_module.RGB48_PLANAR):   # :116-117
            planar = fi.file_type == fi_module.RGB48_PLANAR        # :118
            pixel_array = self.read_pixels(fi)                     # :119
            if pixel_array is None:                                # :120
                return None
            n_channels = 3                                         # :121
            planes = [
                pixel_array[0].reshape(self.height, self.width),   # :123
                pixel_array[1].reshape(self.height, self.width),   # :124
                pixel_array[2].reshape(self.height, self.width),   # :125
            ]
            labels = ["Red", "Green", "Blue"]
            if fi.samples_per_pixel == 4 and len(pixel_array) == 4:   # :126-129
                planes.append(pixel_array[3].reshape(self.height, self.width))
                labels.append("Gray")
                n_channels = 4
            imp = ImagePlus(fi.file_name, np.stack(planes), GRAY16)   # :130
            imp.slice_labels = labels
            imp.set_dimensions(n_channels, 1, 1)                   # :131
            if planar:                                             # :132-133
                imp.reset_min_and_max()
            imp.file_info = fi                                     # :134
            mode = composite_image.COMPOSITE                       # :135
            if fi.description is not None:                         # :136-141
                if "mode=color" in fi.description:
                    mode = composite_image.COLOR
                elif "mode=gray" in fi.description:
                    mode = composite_image.GRAYSCALE
            imp = composite_image.wrap(                            # :142
                imp, mode, channels=n_channels,
                channel_luts=fi.channel_luts,
                display_ranges=fi.display_ranges,
            )
            if not planar and not fi.display_ranges:               # :143
                if n_channels == 4:                                # :144-145
                    composite_image.reset_display_ranges(imp)
                else:                                              # :146-152
                    for c in range(1, 4):
                        imp.set_position(c, 1, 1)
                        imp.set_display_range(self.min_value, self.max_value)
                    imp.set_position(1, 1, 1)
            if fi.white_is_zero:                                   # :154-155
                IJ.run(imp, "Invert", "")
        else:
            # `:74-157`'s switch has no `default`, so `imp` is still null at `:158` and
            # ij1 throws there. Raised rather than reproduced as an `AttributeError`,
            # because the name of the type is the whole of what a caller needs.
            raise ValueError(f"FileOpener: no case for fi.fileType={fi.file_type}")
        imp.file_info = fi                                        # :158
        self.set_calibration(imp)                                 # :159
        if fi.info is not None:                                   # :160
            imp.info = fi.info                                    # :161
        if fi.slice_labels and len(fi.slice_labels) == 1 \
                and fi.slice_labels[0] is not None:               # :162
            imp.slice_label_prop = fi.slice_labels[0]             # :163
        if fi.plot is not None:                                   # :164-167
            try:
                from pyfiji.ij1 import plot as plot_mod

                plot = _deserialize_plot(imp, fi.plot)
                imp.set_property(plot_mod.PROPERTY_KEY, plot)
            except Exception as exc:
                IJ.log(str(exc))
        # `:168-173` — three slots, and `roi_decoder.decode_and_set_roi` holds the first
        # two because on this side both are one `decode` and a field (see its docstring).
        roi_decoder.decode_and_set_roi(imp, fi)                   # :168-171
        if fi.properties:                                         # :172
            imp.set_properties(fi.properties)                     # :173
        if show:                                                  # :174
            imp.show()
        return imp                                                # :175

    def open_processor(self):
        """openProcessor, FileOpener.java:178-223 — the switch again, with nothing after it.

        A cut-down duplicate of `open`: no stack branch, no RGB48 case, no `setFileInfo`
        and no calibration. ij1 keeps both because `ij.plugin.DICOM` and `FolderOpener`
        want the processor alone.

        Returns the plane as a 2-D array, which is ADR 0007's `ImageProcessor`, paired with
        the colour model the caller would otherwise have to rebuild. `None` for a type with
        no case — where `open` raises, because there the null is dereferenced one line later
        and here ij1 returns it (`:181`, `:222`).
        """
        fi = self.fi
        cm = create_color_model(fi)                               # :182
        if fi.file_type in (fi_module.GRAY8, fi_module.COLOR8, fi_module.BITMAP):
            pixels = self.read_pixels(fi)                         # :187
        elif fi.file_type in (fi_module.GRAY16_SIGNED, fi_module.GRAY16_UNSIGNED,
                              fi_module.GRAY12_UNSIGNED, fi_module.GRAY10_UNSIGNED):
            pixels = self.read_pixels(fi)                         # :195
        elif fi.file_type in (fi_module.GRAY32_INT, fi_module.GRAY32_UNSIGNED,
                              fi_module.GRAY32_FLOAT, fi_module.GRAY24_UNSIGNED,
                              fi_module.GRAY64_FLOAT):
            pixels = self.read_pixels(fi)                         # :204
        elif fi.file_type in (fi_module.RGB, fi_module.BGR, fi_module.ARGB,
                              fi_module.ABGR, fi_module.BARG,
                              fi_module.RGB_PLANAR, fi_module.CMYK):
            pixels = self.read_pixels(fi)                         # :215
            if pixels is None:                                    # :216
                return None, cm
            return _cmyk_invert(pixels, fi).reshape(self.height, self.width), None
        else:
            return None, cm                                       # :222
        if pixels is None:                                        # :188, :196, :205
            return None, cm
        return pixels.reshape(self.height, self.width), cm

    # -- the stack loop ----------------------------------------------------

    def open_stack(self, cm, show):
        """openStack(ColorModel, boolean), FileOpener.java:246-306.

            long skip = fi.getOffset();
            for (int i=1; i<=fi.nImages; i++) {
                pixels = reader.readPixels(is, skip);
                if (pixels==null) break;
                stack.addSlice(null, pixels);
                skip = fi.getGap();
            }

        **One reader for the whole stack and the skip changes after the first slice**: the
        offset is consumed once and every later slice skips the gap instead. The reader is
        reused rather than rebuilt, which is what makes `image_reader`'s `imageCount==1`
        end-of-file rule mean *the first slice of this stack*.

        `IJ.escapePressed()` is polled per slice (`:259-264`) and the escape arm **clears
        `silentMode`** on its way out (`:262`), so a cancelled folder open leaves the next
        one noisy. Transcribed.

        The tail is in a different order from `open`'s: `imp.show()` at `:298` comes
        *before* `setFileInfo` and `setCalibration`, and `setStackDisplayRange` runs last
        and only when slice 1 turned out uniform (`:301-303`). `opener.set_stack_display_range`
        is that method, transcribed on the other carrier and called here rather than
        respelt.
        """
        fi = self.fi
        planes = []
        skip = fi.get_offset()                                    # :248
        try:
            reader = ImageReader(fi)                              # :251
            stream = create_input_stream(fi)                      # :252
            if stream is None:                                    # :253
                return None                                       # :254
            IJ.reset_escape()                                     # :255
            with stream:
                for i in range(1, fi.n_images + 1):               # :256
                    if not silent_mode:                           # :257
                        IJ.show_status(f"Reading: {i}/{fi.n_images}")   # :258
                    if IJ.escape_pressed():                       # :259
                        IJ.beep()                                 # :260
                        IJ.show_progress(1.0)                     # :261
                        set_silent_mode(False)                    # :262
                        return None                               # :263
                    pixels = reader.read_pixels_skipping(stream, skip)   # :265
                    if pixels is None:                            # :266
                        break                                     # :267
                    planes.append(pixels.reshape(self.height, self.width))   # :268
                    skip = fi.get_gap()                           # :269
                    if not silent_mode:                           # :270
                        IJ.show_progress_index(i, fi.n_images)    # :271
        except NotTranscribed:
            raise
        except OSError as exc:                                    # :275-277
            IJ.log(str(exc))
        if not silent_mode:                                       # :282
            IJ.show_progress(1.0)
        if not planes:                                            # :283
            return None                                           # :284
        image_type = _image_type(fi)
        imp = ImagePlus(fi.file_name, np.stack(planes), image_type,
                        luts=None if image_type == COLOR_RGB else [cm])   # :289
        if fi.slice_labels and len(fi.slice_labels) <= len(planes):   # :285
            for i, label in enumerate(fi.slice_labels):           # :286
                imp.set_slice_label(label, i + 1)                 # :287
        if fi.info is not None:                                   # :290
            imp.info = fi.info                                    # :291
        roi_decoder.decode_and_set_roi(imp, fi)                   # :292-295
        if fi.properties:                                         # :296
            imp.set_properties(fi.properties)                     # :297
        if show:                                                  # :298
            imp.show()
        imp.file_info = fi                                        # :299
        self.set_calibration(imp)                                 # :300
        lo, hi = imp.display_range()                              # :301-302
        if lo == hi:
            opener_module.set_stack_display_range(imp)            # :303
        if not silent_mode:                                       # :304
            IJ.show_progress(1.0)
        return imp                                                # :305

    # -- revert ------------------------------------------------------------

    def revert_to_saved(self, imp):
        """revertToSaved(ImagePlus), FileOpener.java:335-388 — ij1's *"Restores the
        original version of the specified image."*

        **Two arms, and the one a TIFF takes does not read a pixel here.**

            if (!path.endsWith(".raw")) imp2 = IJ.openImage(path);
            if (imp2!=null) imp.setImage(imp2);
            else { ... readPixels(fi) ... }

        So `File ▸ Revert` on anything `ij.io.Opener` can open is a **re-open plus
        `ImagePlus.setImage(ImagePlus)`**, and the raw switch below is the fallback for a
        `.raw` name and for a re-open that failed. `docs/wayfinder/command-effects.tsv:87`
        is the first arm on both specimens.

        The fallback switch is **narrower than `open`'s** and the difference is not
        cosmetic: no `GRAY32_UNSIGNED`, no `GRAY24_UNSIGNED`, no `GRAY64_FLOAT`, no `BARG`
        and no RGB48, so a `.raw` file of one of those five types silently keeps the pixels
        it had. And the four chunky-RGB types go through `MemoryImageSource` and
        `imp.setImage(Image)` (`:378-379`) rather than through a `ColorProcessor`, where
        CMYK gets a processor and an invert (`:381-385`). Both routes end in the same
        pixels; `image_plus.ImagePlus.from_awt_image` is the first one's door.

        `fi.nImages>1` returns with nothing done (`:348-349`), which is why
        `ImagePlus.revertStack` exists as a separate method.
        """
        fi = self.fi
        if fi is None:                                            # :336
            return                                                # :337
        path = fi.file_path()                                     # :338
        if fi.url and not fi.directory:                           # :339-340
            path = fi.url
        IJ.show_status("Loading: " + path)                        # :341
        imp2 = None                                               # :342
        if not path.endswith(".raw"):                             # :343
            imp2 = IJ.open_image(path)                            # :344
        if imp2 is not None:                                      # :345
            imp.set_image(imp2)                                   # :346
            return
        if fi.n_images > 1:                                       # :348
            return                                                # :349
        pixels = self.read_pixels(fi)                             # :350
        if pixels is None:                                        # :351
            return
        cm = create_color_model(fi)                               # :352
        plane = pixels.reshape(self.height, self.width)
        if fi.file_type in (fi_module.GRAY8, fi_module.COLOR8, fi_module.BITMAP):
            imp.set_processor(None, plane, GRAY8)                 # :358-359
            _set_palette(imp, cm)
        elif fi.file_type in (fi_module.GRAY16_SIGNED, fi_module.GRAY16_UNSIGNED,
                              fi_module.GRAY12_UNSIGNED, fi_module.GRAY10_UNSIGNED):
            imp.set_processor(None, plane, GRAY16)                # :365-366
            _set_palette(imp, cm)
        elif fi.file_type in (fi_module.GRAY32_INT, fi_module.GRAY32_FLOAT):
            imp.set_processor(None, plane, GRAY32)                # :370-371
            _set_palette(imp, cm)
        elif fi.file_type in (fi_module.RGB, fi_module.BGR, fi_module.ARGB,
                              fi_module.ABGR, fi_module.RGB_PLANAR):
            # `:378-379` — a `MemoryImageSource` over the packed ints, handed to
            # `imp.setImage(Image)`. `ImagePlus.from_awt_image` is the same walk on this
            # side; what it costs here is a `ColorProcessor`'s LUT, which neither route
            # keeps for a 24-bit image.
            imp.set_processor(None, plane, COLOR_RGB)
        elif fi.file_type == fi_module.CMYK:                      # :381-385
            imp.set_processor(None, _cmyk_invert(plane, fi), COLOR_RGB)

    # -- the pixels, the calibration and the header ------------------------

    def read_pixels(self, fi):
        """readPixels(FileInfo), FileOpener.java:586-603.

            InputStream is = createInputStream(fi);
            if (is==null) return null;
            ImageReader reader = new ImageReader(fi);
            pixels = reader.readPixels(is);
            minValue = reader.min; maxValue = reader.max;
            is.close();

        The two field writes at `:594-595` are the RGB48 arm's display range and nothing
        else reads them — see `__init__`.

        **The catch swallows everything but a cancelled macro** (`:598-601`): an
        `IOException` from a half-read file reaches `IJ.handleException` and the method
        answers null, so `open`'s `if (pixels==null) return null` is how a vanished file
        becomes a row that does nothing. `Macro.MACRO_CANCELED` is let through so an abort
        is not reported as a bug, which is `macro.aborted`'s contract here.
        """
        pixels = None
        try:
            stream = create_input_stream(fi)                      # :589
            if stream is None:                                    # :590
                return None                                       # :591
            with stream:
                reader = ImageReader(fi)                          # :592
                pixels = reader.read_pixels(stream)               # :593
                self.min_value = reader.min                       # :594
                self.max_value = reader.max                       # :595
        except NotTranscribed:
            raise
        except OSError as exc:                                    # :598-601
            # `IJ.handleException(e)` on ij1's side, which builds a stack trace into an
            # `Exception` text window. PyFiji has no such window — `drag_and_drop.py:480`
            # is where that absence is already recorded — so the message goes to the Log,
            # which is where `IJ.handleException` sends it under a macro anyway.
            IJ.log(str(exc))
        return pixels                                             # :602

    def set_calibration(self, imp):
        """setCalibration(ImagePlus), FileOpener.java:390-483 — **over a `FileInfo`**.

        ij1 has one of these and this port has two carriers for it; the module docstring
        has the argument and `opener.set_calibration` is the other one. What is here is the
        two statements a `FileInfo` answers that a `TiffHeader` cannot, and then a
        delegation:

        1. `:391-394`, the signed 16-bit calibration, reads `fi.fileType` — which
           `_header_for` carries across as `TiffHeader.file_type`, and which
           `opener.set_calibration` tests **first**, before any description property can
           set a function of its own. So it is delegated with the rest rather than spelt
           here as well: one call site, one order. `opener._file_type` derives
           `GRAY16_SIGNED` from SampleFormat (`TiffDecoder.java:541-549`) and
           `opener._normalize_samples` adds the 32768 (`ImageReader.java:131-145`), so a
           signed 16-bit TIFF reaches `Calibration.setSigned16BitCalibration` through
           `File ▸ Open` as well as `Raw...`'s `16-bit Signed`.
        2. `:395`, `decodeDescriptionString(fi)`, which **mutates the FileInfo** — see
           `decode_description_string` below. It touches no calibration field, so running
           it before the signed arm rather than after changes nothing.
        3. `:398-482`, which is arithmetic over the description's properties and the
           spatial tags. Delegated to `opener.set_calibration` through a `TiffHeader`
           carrying this `FileInfo`'s own fields, rather than respelt.

        **Where the two carriers can disagree, named rather than hidden.**
        `opener.set_calibration` reads the density calibration out of `props["vunit"]`
        where ij1 reads `fi.valueUnit`. `decodeDescriptionString` copies the first into the
        second (`:633-636`), so for any `FileInfo` whose description was just parsed they
        are the same string — and they differ only for a `FileInfo` given a `valueUnit` by
        hand with no description to match. `ij.plugin.DICOM` is ij1's one such caller and
        in this port it builds its image through `ij1/dicom.py` rather than through here,
        so the divergence has no door. `_header_for` is where the mapping is.

        **A raw `FileInfo` returns at `:436-437` with nothing applied but the signed
        arm.** `ImportDialog.getFileInfo` sets no description, no unit and no value unit,
        so `props` is null and `fi.pixelWidth>0.0 && fi.unit!=null` is false on the second
        conjunct. That is the whole of what `Raw...`'s cell runs through this method.
        """
        fi = self.fi
        # :391-394 run inside the delegation below, as its first statement.
        self.decode_description_string(fi)                        # :395
        # `:433-434`, and it is the **fourth** statement a `FileInfo` answers that a
        # `TiffHeader` cannot: ij1 reads `fi.frameInterval` here where
        # `opener.set_calibration` reads the description's `finterval` property. The two
        # are different routes to one number — `ImagePlus.getFileInfo` writes the field
        # (`file_info.frame_interval`) and `FileSaver` writes the property — and they can
        # both be live only for a `FileInfo` that was filled from an image *and* given a
        # description, which nothing in this port builds. Guarded on non-zero on both
        # sides, so the delegation below cannot undo this one.
        if fi.frame_interval != 0.0:                              # :433
            imp.calibration.frame_interval = fi.frame_interval    # :434
        opener_module.set_calibration(imp, _header_for(fi))       # :396-482

    def decode_description_string(self, fi):
        """decodeDescriptionString(FileInfo), FileOpener.java:605-651.

        Public on ij1's side and called from outside the class exactly once —
        `FileInfoVirtualStack.open:119` — which is why it is a method here rather than a
        module function, and why it returns the properties as well as applying them.

        **It writes back into the `FileInfo`** (`:617-650`): `unit`, `calibrationFunction`,
        `coefficients`, `valueUnit`, `nImages` (only when above 1), `pixelDepth` (the
        magnitude of `spacing`) and even `fileName`. The last is the one that surprises —
        a header carrying `name=` renames the image. `opener.imagej_props` is the parse and
        its docstring has the three guards; the coefficient loop **breaks on the first
        missing key** and keeps the array only if two or more were read, so `c0` alone is
        discarded.

        The `cm`-to-`um` fixup at `:619-621` is the *unit's* half of the conversion whose
        pixel-size half (`:402-408`) this port does not have — see the module docstring.
        Transcribed here because it needs no preference: a description saying `unit=um`
        over a tag saying `cm` multiplies the pixel sizes by 10,000 unconditionally.
        """
        props, _ = opener_module.imagej_props(fi.description)     # :612-615
        if not props:
            return None                                           # :607, :611
        unit = props.get("unit")                                  # :617-618
        if unit is not None:
            if fi.unit == "cm" and unit == "um":                  # :619
                fi.pixel_width *= 10000.0                         # :620
                fi.pixel_height *= 10000.0
            fi.unit = unit                                        # :621
        cf = opener_module.number(props, "cf")                    # :622-623
        if cf is not None:
            fi.calibration_function = int(cf)
        coefficients = []                                         # :625-631
        for i in range(5):
            c = opener_module.number(props, f"c{i}")
            if c is None:
                break
            coefficients.append(c)
        if len(coefficients) >= 2:                                # :632
            fi.coefficients = tuple(coefficients)
        value_unit = props.get("vunit")                           # :633-636
        if value_unit is not None:
            fi.value_unit = value_unit
        images = opener_module.number(props, "images")            # :638-639
        if images is not None and images > 1:
            fi.n_images = int(images)
        spacing = opener_module.number(props, "spacing")          # :640-644
        if spacing is not None:
            fi.pixel_depth = abs(spacing)
        name = props.get("name")                                  # :646-647
        if name is not None:
            fi.file_name = name
        return props                                              # :650

    # -- helpers that are not ij1's ----------------------------------------

    def _image(self, pixels, image_type, cm):
        """`new XProcessor(width, height, pixels, cm)` then `new ImagePlus(fi.fileName, ip)`.

        The four constructor pairs at `:80-81`, `:89-90`, `:99-100` and `:111-114` differ
        only in the processor class, and ADR 0007 has one plane store for all four — so
        what the class decided there is the `image_type` tag here, and what the colour
        model decided is the LUT list.

        **A `ByteProcessor` is always `GRAY8` and never `COLOR_256`**
        (`ImagePlus.setProcessor2:793-794`), whatever palette it carries. `COLOR_256` is
        reached only by `setCalibration`'s `8bitcolor=true` arm (`:465-466`), which is a
        header line, so a `COLOR8` raw import opens as an 8-bit image with a palette —
        which is what the two words mean on each side.
        """
        return ImagePlus(self.fi.file_name, pixels.reshape(self.height, self.width),
                         image_type, luts=None if cm is None else [cm])


def _set_palette(imp, cm):
    """The colour model `new XProcessor(w, h, pixels, cm)` installs, on both of ADR 0007's
    stores.

    ij1 hands the model to a *processor* and a plain image has nowhere else to keep one;
    this port has two — `luts[c]`, what a channel is blended through, and `_color_model`,
    what the front plane is drawn through — and `image_plus.ImagePlus.color_model`'s
    docstring is where the argument for keeping them apart lives. For a single-channel
    image replaced wholesale they are the same palette, so a transcription that moved only
    one would leave the pair disagreeing about an image that has one answer.

    Three call sites, all in `revertToSaved`'s raw fallback; `FileOpener._image` does the
    same thing through `ImagePlus`'s constructor, which takes both.
    """
    imp.luts = [cm]
    imp.color_model = cm


def _cmyk_invert(pixels, fi):
    """`if (fi.fileType==FileInfo.CMYK) ip.invert();` — `:112-113`, `:218-219`, `:383`.

    All three of this class's CMYK arms do it and `ImageReader.readChunkyRGB`'s own comment
    at `:417` says why: with `k==0` the read leaves `c`, `m` and `y` in the three sample
    slots and the inversion is what turns them into `r`, `g` and `b`. A `ColorProcessor`
    has no `invert` of its own, so this is `ImageProcessor.invert`'s 256-entry table
    applied to each sample with the alpha byte left alone — `color_processor.process(...,
    INVERT, 0.0)`, which is `image_processor.invert`'s RGB arm without the `Plane` wrapper
    those three call sites have nothing to build from.

    Returns `pixels` untouched for every other type, so the three call sites read as one
    statement each the way ij1's do.
    """
    if fi.file_type != fi_module.CMYK:
        return pixels
    from pyfiji.ij1 import color_processor
    from pyfiji.ij1.image_processor import INVERT

    return color_processor.process(pixels, INVERT, 0.0)


def _image_type(fi):
    """Which `ImagePlus` type `fi.fileType` lands in, by `open`'s own five groups.

    Factored out because `open_stack` needs the same grouping and ij1 gets it for free from
    `ImageStack.getProcessor`'s dispatch on the pixel array's Java class — which numpy
    cannot supply, since `uint8` backs both `GRAY8` and `COLOR_256`
    (`image_plus.py:100-110`).
    """
    if fi.file_type in (fi_module.GRAY8, fi_module.COLOR8, fi_module.BITMAP):
        return GRAY8
    if fi.file_type in (fi_module.GRAY16_SIGNED, fi_module.GRAY16_UNSIGNED,
                        fi_module.GRAY12_UNSIGNED, fi_module.GRAY10_UNSIGNED):
        return GRAY16
    if fi.file_type in (fi_module.GRAY32_INT, fi_module.GRAY32_UNSIGNED,
                        fi_module.GRAY32_FLOAT, fi_module.GRAY24_UNSIGNED,
                        fi_module.GRAY64_FLOAT):
        return GRAY32
    if fi.file_type in (fi_module.RGB, fi_module.BGR, fi_module.ARGB, fi_module.ABGR,
                        fi_module.BARG, fi_module.RGB_PLANAR, fi_module.CMYK):
        return COLOR_RGB
    raise ValueError(f"FileOpener: no case for fi.fileType={fi.file_type}")


def _header_for(fi):
    """This `FileInfo` as an `opener.TiffHeader`, so `:398-482` has one transcription.

    Not a conversion anybody needs outside `set_calibration` — it exists because ADR 0012
    gave this port two carriers for one ij1 method, and the alternative was forty lines of
    calibration arithmetic spelt twice. Every field is a rename:

        fi.description      -> description, props (through `opener.imagej_props`)
        fi.unit             -> unit
        fi.pixelWidth/...   -> pixel_width, pixel_height, pixel_depth

    `created_by_imagej` is `imagej_props`' second return and not a re-test of the prefix,
    so the two agree by construction.
    """
    props, created = opener_module.imagej_props(fi.description)
    return opener_module.TiffHeader(
        props=props, description=fi.description, file_type=fi.file_type,
        samples_per_pixel=fi.samples_per_pixel, created_by_imagej=created,
        unit=fi.unit, pixel_width=fi.pixel_width, pixel_height=fi.pixel_height,
        pixel_depth=fi.pixel_depth, white_is_zero=fi.white_is_zero,
        info=fi.info, roi=fi.roi, overlay=fi.overlay)


class _JavaObjectReader:
    """Minimal `java.io.ObjectInputStream` reader for `Plot(imp, InputStream)` (`Plot.java:271-296`)."""

    _STREAM_MAGIC = 0xACED
    _STREAM_VERSION = 5
    _TC_NULL = 0x70
    _TC_REFERENCE = 0x71
    _TC_CLASSDESC = 0x72
    _TC_OBJECT = 0x73
    _TC_STRING = 0x74
    _TC_ARRAY = 0x75
    _TC_CLASS = 0x76
    _TC_BLOCKDATA = 0x77
    _TC_ENDBLOCKDATA = 0x78
    _TC_RESET = 0x79
    _TC_BLOCKDATALONG = 0x7A
    _TC_LONGSTRING = 0x7C
    _TC_PROXYCLASSDESC = 0x7D
    _TC_ENUM = 0x7E
    _BASE_HANDLE = 0x7E0000
    _SC_WRITE_METHOD = 0x01
    _SC_SERIALIZABLE = 0x02

    def __init__(self, data: bytes):
        self._buf = io.BytesIO(data)
        magic, version = self._unpack(">HH")
        if magic != self._STREAM_MAGIC or version != self._STREAM_VERSION:
            raise ValueError(f"invalid Java serialization header: {magic:#x} v{version}")
        self._handles: list = []

    def _read_exact(self, n: int) -> bytes:
        chunk = self._buf.read(n)
        if len(chunk) < n:
            raise EOFError("unexpected end of Java object stream")
        return chunk

    def _unpack(self, fmt: str):
        size = struct.calcsize(fmt)
        return struct.unpack(fmt, self._read_exact(size))

    def _read_utf(self, long_mode: bool = False) -> str:
        (length,) = self._unpack(">Q" if long_mode else ">H")
        raw = self._read_exact(length)
        return raw.replace(b"\xc0\x80", b"\x00").decode("utf-8", errors="replace")

    def _new_handle(self, obj) -> int:
        idx = len(self._handles)
        self._handles.append(obj)
        return idx

    def _read_class_desc(self):
        tag = self._read_exact(1)[0]
        if tag == self._TC_NULL:
            return None
        if tag == self._TC_REFERENCE:
            (handle,) = self._unpack(">I")
            return self._handles[handle - self._BASE_HANDLE]
        if tag == self._TC_PROXYCLASSDESC:
            handle_idx = self._new_handle(None)
            (count,) = self._unpack(">I")
            ifaces = [self._read_utf() for _ in range(count)]
            self._skip_custom_data()
            super_desc = self._read_class_desc()
            desc = {"name": "$Proxy", "ifaces": ifaces, "flags": 0, "fields": [], "super": super_desc}
            self._handles[handle_idx] = desc
            return desc
        if tag != self._TC_CLASSDESC:
            raise ValueError(f"unexpected classDesc tag {tag:#x}")
        handle_idx = self._new_handle(None)
        name = self._read_utf()
        (suid, flags, n_fields) = self._unpack(">qBH")
        fields = []
        for _ in range(n_fields):
            tcode = chr(self._read_exact(1)[0])
            fname = self._read_utf()
            ftype = self.read_object() if tcode in ("L", "[") else tcode
            fields.append((tcode, fname, ftype))
        desc = {"name": name, "suid": suid, "flags": flags, "fields": fields, "super": None}
        self._handles[handle_idx] = desc
        self._skip_custom_data()
        desc["super"] = self._read_class_desc()
        return desc

    def _skip_custom_data(self) -> None:
        while True:
            tag = self._read_exact(1)[0]
            if tag == self._TC_ENDBLOCKDATA:
                return
            if tag == self._TC_BLOCKDATA:
                (n,) = self._unpack(">B")
                self._read_exact(n)
            elif tag == self._TC_BLOCKDATALONG:
                (n,) = self._unpack(">I")
                self._read_exact(n)
            else:
                self._buf.seek(-1, 1)
                self.read_object()

    def _read_primitive(self, tcode: str):
        fmt_map = {"B": ">b", "C": ">H", "D": ">d", "F": ">f",
                   "I": ">i", "J": ">q", "S": ">h", "Z": ">?"}
        return self._unpack(fmt_map[tcode])[0]

    def _read_array(self):
        desc = self._read_class_desc()
        handle_idx = self._new_handle(None)
        (length,) = self._unpack(">i")
        cname = desc["name"]
        elem_code = cname[1] if len(cname) > 1 else "L"
        if elem_code in ("B", "C", "D", "F", "I", "J", "S", "Z"):
            fmt_map = {"B": "b", "C": "H", "D": "d", "F": "f",
                       "I": "i", "J": "q", "S": "h", "Z": "?"}
            vals = list(self._unpack(">" + fmt_map[elem_code] * length))
        else:
            vals = [self.read_object() for _ in range(length)]
        self._handles[handle_idx] = vals
        return vals

    def _read_ordinary_object(self):
        desc = self._read_class_desc()
        obj = {"__class__": desc["name"]}
        self._new_handle(obj)
        hierarchy = []
        cur = desc
        while cur is not None:
            hierarchy.append(cur)
            cur = cur.get("super")
        hierarchy.reverse()
        for cls_desc in hierarchy:
            for tcode, fname, _ftype in cls_desc["fields"]:
                if tcode in ("L", "["):
                    obj[fname] = self.read_object()
                else:
                    obj[fname] = self._read_primitive(tcode)
            if cls_desc["flags"] & self._SC_WRITE_METHOD:
                extra = []
                while True:
                    tag = self._read_exact(1)[0]
                    if tag == self._TC_ENDBLOCKDATA:
                        break
                    if tag == self._TC_BLOCKDATA:
                        (n,) = self._unpack(">B")
                        extra.append(self._read_exact(n))
                    elif tag == self._TC_BLOCKDATALONG:
                        (n,) = self._unpack(">I")
                        extra.append(self._read_exact(n))
                    else:
                        self._buf.seek(-1, 1)
                        extra.append(self.read_object())
                obj[f"__extra_{cls_desc['name']}__"] = extra
        return obj

    def read_object(self):
        tag = self._read_exact(1)[0]
        if tag == self._TC_NULL:
            return None
        if tag == self._TC_REFERENCE:
            (handle,) = self._unpack(">I")
            return self._handles[handle - self._BASE_HANDLE]
        if tag == self._TC_STRING:
            s = self._read_utf(long_mode=False)
            self._new_handle(s)
            return s
        if tag == self._TC_LONGSTRING:
            s = self._read_utf(long_mode=True)
            self._new_handle(s)
            return s
        if tag == self._TC_CLASS:
            desc = self._read_class_desc()
            self._new_handle(desc)
            return desc
        if tag == self._TC_ARRAY:
            return self._read_array()
        if tag == self._TC_OBJECT:
            return self._read_ordinary_object()
        if tag == self._TC_ENUM:
            desc = self._read_class_desc()
            idx = self._new_handle(None)
            const_name = self.read_object()
            val = {"__enum__": desc["name"], "name": const_name}
            self._handles[idx] = val
            return val
        if tag == self._TC_RESET:
            self._handles.clear()
            return self.read_object()
        raise ValueError(f"unsupported Java OOS tag {tag:#x}")


def _color_from_java(raw):
    if raw is None:
        return None
    if isinstance(raw, dict) and "value" in raw:
        v = int(raw["value"]) & 0xFFFFFFFF
        return ((v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF)
    return raw


def _plot_object_from_java(raw, plot_mod):
    if raw is None:
        return None
    po = plot_mod.PlotObject(
        type_=int(raw.get("type", plot_mod.PlotObject.XY_DATA)),
        x_values=None if raw.get("xValues") is None else np.asarray(raw["xValues"], dtype=np.float32),
        y_values=None if raw.get("yValues") is None else np.asarray(raw["yValues"], dtype=np.float32),
        shape=int(raw.get("shape", plot_mod.LINE)),
        line_width=float(raw.get("lineWidth", 0.0)),
        color=_color_from_java(raw.get("color")),
        color2=_color_from_java(raw.get("color2")),
        label=raw.get("label"),
    )
    po.flags = int(raw.get("flags", 0))
    po.options = raw.get("options")
    po.x_e_values = (
        None if raw.get("xEValues") is None else np.asarray(raw["xEValues"], dtype=np.float32)
    )
    po.y_e_values = (
        None if raw.get("yEValues") is None else np.asarray(raw["yEValues"], dtype=np.float32)
    )
    shape_data = raw.get("shapeData")
    if isinstance(shape_data, dict) and "java.util.ArrayList" in shape_data.get("__class__", ""):
        items = shape_data.get("__extra_java.util.ArrayList__", [])
        po.shape_data = [
            np.asarray(it, dtype=np.float32) for it in items if isinstance(it, list)
        ]
    elif isinstance(shape_data, list):
        po.shape_data = [np.asarray(it, dtype=np.float32) for it in shape_data]
    po.shape_type = raw.get("shapeType")
    po.macro_code = raw.get("macroCode")
    po.x = float(raw.get("x", 0.0))
    po.y = float(raw.get("y", 0.0))
    po.x_end = float(raw.get("xEnd", 0.0))
    po.y_end = float(raw.get("yEnd", 0.0))
    po.step = int(raw.get("step", 0))
    po.justification = int(raw.get("justification", 0))
    po.font_family = raw.get("fontFamily")
    po.font_size = float(raw.get("fontSize", 0.0))
    if po.font_family is not None:
        style_name = plot_mod._STYLE_INT_TO_NAME[po.flags & plot_mod.PlotObject.FONT_STYLE_MASK & 0x3]
        po.font = (po.font_family, style_name, po.font_size)
    return po


def _deserialize_plot(imp, data: bytes):
    """`new Plot(imp, ByteArrayInputStream(fi.plot))`, `Plot.java:271-296`."""
    from pyfiji.ij1 import plot as plot_mod

    reader = _JavaObjectReader(data)
    raw_pp = reader.read_object()                                 # :273
    raw_objs = reader.read_object()                               # :274

    pp = plot_mod.PlotProperties()
    pp.frame = _plot_object_from_java(raw_pp.get("frame"), plot_mod)
    pp.x_label = _plot_object_from_java(raw_pp.get("xLabel"), plot_mod)
    pp.y_label = _plot_object_from_java(raw_pp.get("yLabel"), plot_mod)
    pp.legend = _plot_object_from_java(raw_pp.get("legend"), plot_mod)
    pp.width = int(raw_pp.get("width", 0))
    pp.height = int(raw_pp.get("height", 0))
    pp.axis_flags = int(raw_pp.get("axisFlags", plot_mod.get_default_flags()))
    pp.range_min_max = (
        None if raw_pp.get("rangeMinMax") is None else [float(v) for v in raw_pp["rangeMinMax"]]
    )
    pp.antialiased_text = bool(raw_pp.get("antialiasedText", True))
    pp.is_frozen = bool(raw_pp.get("isFrozen", False))

    if isinstance(raw_objs, dict):
        count = int(raw_objs.get("elementCount", 0))
        elems = raw_objs.get("elementData") or []
        raw_list = elems[:count]
    elif isinstance(raw_objs, list):
        raw_list = raw_objs
    else:
        raw_list = []
    all_objs = [_plot_object_from_java(item, plot_mod) for item in raw_list if item is not None]

    if pp.x_label is not None and pp.x_label.type == 8:         # :276-283
        pp.x_label.type = 1 << pp.x_label.type
        if pp.y_label is not None:
            pp.y_label.type = 1 << pp.y_label.type
        if pp.frame is not None:
            pp.frame.type = 1 << pp.frame.type
        if pp.legend is not None:
            pp.legend.type = 1 << pp.legend.type
        for obj in all_objs:
            obj.type = 1 << obj.type

    title = imp.title if imp is not None else "Untitled Plot"     # :288
    plot = plot_mod.Plot(title, "", "")
    plot.pp = pp
    plot.all_plot_objects = all_objs
    if pp.range_min_max is not None:                              # :285
        plot.default_min_max = list(pp.range_min_max)
    if pp.frame is not None and pp.frame.font is not None:        # :286
        plot.current_font = plot._non_null_font(pp.frame.font, plot.current_font)
    plot.get_processor()                                          # :287
    plot.title = title
    if imp is not None:                                           # :289-295
        plot.imp = imp
        plot.ip = imp.processor()
        imp.ignore_global_calibration = True
        plot.adjust_calibration(imp.calibration)
        imp.set_property(plot_mod.PROPERTY_KEY, plot)
    return plot
