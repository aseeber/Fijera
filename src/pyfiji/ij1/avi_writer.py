"""TRANSCRIPTION — ij/plugin/filter/AVI_Writer.java, `File > Save As > AVI... `.

631 lines, one menu row, and the row's gap is the same chooser
`ij.plugin.filter.Writer`'s eleven rows have named since
[#449](https://github.com/aseeber/PyFiji/issues/449). `run:94-113` asks twice before it
writes anything — a `GenericDialog` for the compression and the frame rate, then
`new SaveDialog("Save as AVI...", imp.getTitle(), ".avi")` — and `getFileName()` is the
AWT file chooser. So `File ▸ Save As ▸ AVI... ` is `NeedsMechanism` on `ij.io.SaveDialog`
and everything below the chooser is measurable without it.

**And everything below the chooser is here.** `writeImage(imp, path, compression,
jpegQuality)` (`:139-439`) is `public`, takes the path the chooser would have produced and
is the whole of the file format: the RIFF nesting, the `avih`/`strh`/`strf` headers, the
palette, the AVI-2 `indx` index of indices, the frames and the `idx1` index.
`docs/wayfinder/avi-writer-reference.tsv` is 34 calls of it under `jjs`, every byte of every
file recorded in four columns that tile it, and
[#410](https://github.com/aseeber/PyFiji/issues/410) is the ticket.
`docs/wayfinder/avi-writer-rows.md` has the findings; three are worth having here.

THE `indx` CHUNK IS UNWRITTEN RATHER THAN ERASED, AND 24 BYTES OF IT SURVIVE
============================================================================
`:283-298` always writes an `indx` index-of-indices and then a `JUNK` pad out to
`endHeadPointer`. A file small enough not to need the AVI-2 index — which is every file
under about 0.9 GB — reaches `:427-432`, which seeks back, overwrites the four signature
bytes with `JUNK`, rewrites the size, and **stops**. Nothing zeroes the payload. So
`wLongsPerEntry=4`, `bIndexSubType=0`, `bIndexType=0`, `nEntriesInUse=0` and the
`00db`/`00dc` fourcc are still on disk inside what is now a padding chunk, followed by a
second `JUNK` header 16 bytes further on. The reference's `trailer` column carries them,
`_unwrite_main_index` reproduces them, and a transcription that wrote zeros there would
differ from ij1 in bytes nobody would think to look at.

THE TWO FRAME-RATE FIELDS DISAGREE BY CONSTRUCTION AT LOW RATES
===============================================================
`getFrameRate` clamps to 0.5 (`:569`), `:190` computes `dwMicroSecPerFrame` as
`round(1e6/rate)` and `:238` writes `dwRate` as `round(rate)` with `dwScale` fixed at 1. At
half a frame per second those are 2,000,000 µs and **1** — the header claims 1 fps and the
frame interval says 0.5 — and `slow8` in the reference is the specimen that says so. It is
not a rounding wobble at the edge: `dwRate` is an integer field and no clamp above
`getFrameRate`'s protects it, so every rate under 1.5 fps lands on 1 or 2.

WHAT THE 8-BIT ARM SCALES BY IS SLICE 1'S RANGE, FOR EVERY SLICE
=================================================================
`writeByteFrame:490` is `ip.convertToByte(true)`, which scales by the *processor's* display
range, and the processor came from `ImageStack.getProcessor` — which passes the stack's
`min`/`max`, written once by `addSlice` from the **first** slice (`ImageStack.java:115-119`).
So a 16- or 32-bit movie's every frame is windowed by frame 1, and `s16`/`f32` in the
reference are that measurement rather than a reading.

WHAT THIS MODULE DOES NOT BUILD, AND WHY EACH ONE IS NAMED WHERE IT IS
=======================================================================
* **The PNG and JPEG arms.** `writeCompressedFrame:530-539` is
  `ImageIO.write(bi, "png"|"jpeg", raOutputStream)`, so the frame bytes are
  `javax.imageio`'s encoders and not ij1's arithmetic — a different PNG filter heuristic or
  a different JPEG quantisation table gives a different file with nothing wrong in it. Both
  arms are **measured** in the reference (length and digest) and refused here by name, so
  the refusal stands on a recorded difference instead of an assertion. The headers above
  them are built: `biCompression`, `biSizeImage` and the `00dc` fourcc are all reproduced,
  which is why the `hdr` column agrees on a row whose `body` PyFiji never writes.
* **The composite, hyperstack and overlay arm** (`:337-351`). It is
  `imp.setPositionWithoutUpdate` and then `new ColorProcessor(imp2.getImage())` — ij1
  rendering the *drawn* image through AWT, with `imp.flatten()` in front of it when an
  overlay is showing. PyFiji has `ImagePlus.display_image` and has neither of the other two,
  and the arm decides `bytesPerPixel` a hundred and fifty statements earlier (`:180`), so it
  is refused at the top of `write_image` rather than inside the loop: a refusal raised there
  would already have written a header the refusal says cannot be finished.
* **`IJ.showProgress`/`IJ.showStatus`** (`:332-334`, `:436`) and `imp.startTiming()`
  (`:150`). No byte of the file depends on any of them.
* **`VirtualStack`** — `run:101-104` refuses to save a virtual stack in place, and that test
  is above the chooser but below the `GenericDialog`; it is read, not built, because
  `imp.getOriginalFileInfo()` on a stack PyFiji can hold is `None` and the branch is dead.

ONE BUFFER AND NOT A FILE HANDLE, WHICH IS ONE DELIBERATE DIFFERENCE
=====================================================================
ij1 writes through a `RandomAccessFile` and seeks backwards eleven times to fill in chunk
sizes it did not know when it wrote the header. `_Random` below is that access pattern over
a `bytearray`, and the whole buffer is written to `path` once at the end. The difference is
visible in exactly one situation ij1 has and this does not: an `IOException` part way
through leaves ij1 a truncated `.avi` and leaves this nothing at all. Every byte of every
complete file is the same, which is what the reference grades.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import animator, image_processor, image_stack
from pyfiji.ij1 import hyper_stack_converter
from pyfiji.ij1.image_plus import COLOR_RGB, java_round
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.save_dialog import SaveDialog
from pyfiji.ij1.shortfall import NotTranscribed

#: `AVI_Writer.java:54-56` — the three `biCompression` values `writeImage` accepts. The two
#: non-zero ones are four-character codes read as little-endian ints, so `0x47504a4d` is
#: `MJPG` and `0x20676e70` is `png ` with its trailing space.
NO_COMPRESSION = 0
JPEG_COMPRESSION = 0x47504A4D
PNG_COMPRESSION = 0x20676E70

#: `:57-58` — the chunk fourcc for an uncompressed and a compressed frame, `00db` and `00dc`.
FOURCC_00DB = 0x62643030
FOURCC_00DC = 0x63643030

#: `:59-60`. `MAX_INDX_SIZE` bounds the index of indices; `JUNK_SIZE_THRESHOLD` is where a
#: `movi` list is closed and a new `RIFF AVIX` opened — 950 MiB, so no in-memory specimen
#: this port can hold reaches it and the AVI-2 arm is transcribed unmeasured.
MAX_INDX_SIZE = 3072
JUNK_SIZE_THRESHOLD = 950 * 1024 * 1024

#: `:64-65` — the dialog's Choice and the values behind it. **The two orders are not the
#: same**: the Choice reads `None, PNG, JPEG` and `COMPRESSION_TYPES` is
#: `NO_COMPRESSION, PNG_COMPRESSION, JPEG_COMPRESSION`, so `run:107` indexes the second with
#: the first's index and the pairing is positional rather than by name.
#: `compressionIndex` defaults to 2 (`:62`), so a click's default is JPEG.
COMPRESSION_STRINGS = ("None", "PNG", "JPEG")
COMPRESSION_TYPES = (NO_COMPRESSION, PNG_COMPRESSION, JPEG_COMPRESSION)
DEFAULT_COMPRESSION_INDEX = 2

#: `:63` — `private static int jpegQuality = 90`, and ij1's own comment says *"not currently
#: used"*: `writeImage:144-146` clamps its argument into the static and no later statement
#: reads it, because `ImageIO.write(bi, "jpeg", …)` takes the writer's own default quality.
DEFAULT_JPEG_QUALITY = 90

#: Where `writeImage` puts the first `movi` list — `:195`'s
#: `4096+((nAvixChunksEstimate*16+1000)/1024)*1024`, with the estimate at 0. Named because
#: `tools/avi_writer_survey.py` slices the file at it and because the `(1000)/1024` is
#: **integer** division, so the reserved region is 4096 bytes and not 5120 for every image
#: under about 950 MiB. `_end_head_pointer` is the general form.
END_HEAD_POINTER = 4096

#: Where `writeLUT`'s `4*256` bytes land and how many there are. `strf`'s payload starts at
#: 172 and `biSize` is 40, so the BITMAPINFOHEADER ends at 212 and the palette follows it.
#: The survey reads the file back at these offsets; nothing in `write_image` does.
LUT_OFFSET = 212
LUT_LENGTH = 1024

#: **Deleted by [#482](https://github.com/aseeber/PyFiji/issues/482).** It read
#: *"ij.io.SaveDialog, which AVI_Writer.run:96 opens as SaveDialog("Save as AVI...",
#: imp.getTitle(), ".avi") one statement after the compression dialog and eleven before
#: writeImage -- and writeImage itself (:139-439) is transcribed below, so the chooser is the
#: whole of what this row waits on"*. The chooser landed and the claim held: `run` is now
#: whole and the two arms `ARM_GAPS` names are the only refusals left in the class, neither of
#: which a click on this row's specimen reaches.
#:
#: `_refuse` stays, because those two arms still use it.


def _refuse(sentence):
    """One raiser for the two `ARM_GAPS` sentences, in the wording a `MENU_GAPS` value has.

    `thread_lister._refuse`'s contract with its default gone: the row door this used to
    share a sentence with is a `MENU_ROWS` entry since #482, so there is no module-level
    sentence left to default to and an argument is now required rather than optional.
    """
    raise NotTranscribed(f"PyFiji has no {sentence} yet")


#: The two arms of `writeImage` that are not built, `name -> sentence`. Both are refusals of
#: a **statement inside a transcribed method**, which is why they are not `MENU_GAPS` values.
#: Until [#482](https://github.com/aseeber/PyFiji/issues/482) there was a second reason — *a
#: click never reaches either, because the chooser above them refuses first* — and that one
#: expired: a click on the reference's specimen now reaches `flatten`, which is what moved
#: this row into `an unbuilt arm`. See `MENU_ROWS` below.
#:
#: They are spelled here rather than inline so that `tests/test_avi_writer.py` can assert the
#: text against the reference's own `gated` column — a refusal whose wording nothing reads is
#: a refusal that can drift from what was measured.
ARM_GAPS = {
    "imageio": (
        "javax.imageio's PNG and JPEG encoders, which AVI_Writer.writeCompressedFrame"
        ":530-539 hands each frame to as ImageIO.write(bi, \"png\"|\"jpeg\", raOutputStream) "
        "-- the frame bytes are the JDK's and not ij1's, and "
        "docs/wayfinder/avi-writer-reference.tsv records their length and digest so this "
        "refusal stands on a measurement"),
    "dialog": (
        "the five statements of AVI_Writer.showDialog below gd.showDialog() at :128 -- "
        "wasCanceled, getNextChoiceIndex, getNextNumber, the second fps<=0.5 clamp at :133 "
        "and imp.getCalibration().fps = fps at :134 -- so a click, which reaches :95 with no "
        "macro options and therefore with nothing for show_dialog's :117 block to rewrite, "
        "has no compression index and no frame rate to carry to :96. A macro does: its "
        "options string is what show_dialog returns, and #482 is where that difference "
        "started mattering, because the chooser below :95 used to refuse first"),
    "flatten": (
        "ij.ImagePlus.setPositionWithoutUpdate and the ColorProcessor(imp.getImage()) "
        "beside it, which AVI_Writer.writeImage:337-351 uses to render a composite, a "
        "hyperstack or an image with a showing overlay -- and imp.flatten() in front of the "
        "third -- so every frame of those three arms is ij1's drawn image rather than its "
        "pixels"),
}


class _Random:
    """`java.io.RandomAccessFile` over a `bytearray`, to the four methods `writeImage` uses.

    `seek` past the end is allowed and writes nothing; the **next** write is what extends
    the buffer, and the gap it jumps is zero-filled. That is what
    `chunkEndWriteSize`'s `seek(((position+1)/2)*2)` relies on: on an odd position it lands
    one byte past the end, and if nothing follows, the file's length is still the odd one.
    So `length` is the furthest byte *written* and not the furthest position seeked to,
    which is the difference between a 4284-byte file and a 4285-byte one.
    """

    def __init__(self):
        self._buf = bytearray()
        self._pos = 0

    def tell(self) -> int:
        return self._pos

    def seek(self, position) -> None:
        self._pos = int(position)

    def write(self, data: bytes) -> None:
        end = self._pos + len(data)
        if end > len(self._buf):
            self._buf.extend(b"\0" * (end - len(self._buf)))
        self._buf[self._pos:end] = data
        self._pos = end

    def value(self) -> bytes:
        return bytes(self._buf)


class AVI_Writer:                                             # noqa: N801 — ij1's own name
    """AVI_Writer, AVI_Writer.java:49-631. `PlugInFilter`, and one public writer.

    The class name keeps ij1's underscore because that is what `IJ_Props.txt` names
    (`save08`) and what a citation has to be greppable as — `avi_reader.AVI_Reader` is the
    same rule one submenu over.

    The instance fields ij1 carries between `writeImage` and its private writers are carried
    here too (`_line_pad`, `_frame_data_size`, `_size_pointers`, `_stack_pointer`,
    `_end_head_pointer`, the three `indx` pointers) rather than threaded as arguments,
    because the nesting of `chunkSizeHere`/`chunkEndWriteSize` is a **stack** and a
    transcription that passed it around would have to invent an order ij1 does not have.
    """

    def __init__(self):
        #: `:64` — the dialog's Choice index, 2 for JPEG. `show_dialog` is the only writer.
        self.compression_index = DEFAULT_COMPRESSION_INDEX
        #: `:62`'s static, held per instance here because PyFiji has no second caller and a
        #: module-level mutable would outlive the call the way ij1's does. The reference
        #: records `jpegQuality.before`/`after` so the difference is on the record.
        self.jpeg_quality = DEFAULT_JPEG_QUALITY
        #: `:50` — ij1's own field, `null` until `setup` writes it. Seeded here since
        #: [#482](https://github.com/aseeber/PyFiji/issues/482) made `run` reach it: a
        #: `PlugInFilter` constructed and run without a `setup` is ij1's `NullPointer` and
        #: Python's `AttributeError`, and the second is the one that reads like a port bug.
        self.imp = None
        self._raf = None
        self._line_pad = 0
        self._frame_data_size = 0
        self._bytes_per_pixel = 1
        self._bi_compression = NO_COMPRESSION
        self._buffer_write = None
        self._size_pointers = [0] * 5
        self._stack_pointer = 0
        self._end_head_pointer = END_HEAD_POINTER
        self._pointer2indx = 0
        self._n_indx_entries = 0
        self._pointer2indx_entries_in_use = 0
        self._pointer2indx_next_entry = 0

    # -- the row -----------------------------------------------------------
    def setup(self, arg, imp):
        """AVI_Writer.setup, AVI_Writer.java:88-91 — stores the image, returns the flags.

        `DOES_ALL+NO_CHANGES` is the same pair `writer.SETUP_FLAGS` names, and nothing reads
        it until `ij.plugin.filter.PlugInFilterRunner` lands.
        """
        from pyfiji.ij1 import plugin_filter

        self.imp = imp
        return plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES

    def run(self, plane=None, *, roi=None, mask=None, snapshot=None):
        """AVI_Writer.run, AVI_Writer.java:94-113 — **whole**, since #482 built `:96`.

            if (!showDialog(imp)) return;                                      :95
            SaveDialog sd = new SaveDialog("Save as AVI...", ...);             :96

        The first statement is a `GenericDialog` PyFiji has the widgets for — one
        `addChoice` and one `addNumericField` with a unit — and `show_dialog` below is it.
        The second was the chooser, and it was the whole of what this row waited on, which
        is the claim `NOT_TRANSCRIBED_SENTENCE` made and which held.

        **`:101-104` is a refusal ij1 itself makes**, and it is the only one of the three
        arms below the chooser that is not a write: a **virtual** stack saved back over the
        file it is paged from gets `IJ.error("AVI Writer", "Virtual stacks cannot be saved
        in place.")` and no write. The test is four conjuncts and the last two compare the
        chooser's answer against the image's `FileInfo` field by field, not by joined path.

        The keyword arguments are `PlugInFilterRunner._call`'s contract and not ij1's; see
        `writer.Writer.run`.
        """
        if not self.show_dialog(self.imp):                    # :95
            return None
        sd = SaveDialog("Save as AVI...", self.imp.title, ".avi")   # :96
        file_name = sd.get_file_name()                        # :97
        if file_name is None:                                 # :98
            return None                                       # :99
        file_dir = sd.get_directory()                         # :100
        fi = self.imp.original_file_info                      # :101
        if (fi is not None and self.imp.planes.is_virtual()                   # :102
                and file_dir == fi.directory and file_name == fi.file_name):
            IJ.error("AVI Writer", "Virtual stacks cannot be saved in place.")   # :103
            return None                                       # :104
        try:
            self.write_image(self.imp, file_dir + file_name,  # :107
                             COMPRESSION_TYPES[self.compression_index],
                             self.jpeg_quality)
            IJ.show_status("")                                # :108
        except OSError as e:                                  # :109
            IJ.error("AVI Writer",                            # :110
                     f"An error occured writing the file.\n \n{e}")
        return None

    def show_dialog(self, imp):
        """AVI_Writer.showDialog, AVI_Writer.java:115-136 — the compression dialog.

            String options = Macro.getOptions();                               :116
            if (options!=null) {                                               :117
                if (!options.contains("compression="))                         :118
                    options = "compression=JPEG "+options;                     :119
                options = options.replace("compression=Uncompressed",          :120
                                          "compression=None");
                Macro.setOptions(options);                                     :121
            }
            double fps = getFrameRate(imp);                                    :123
            int decimalPlaces = (int) fps == fps?0:1;                          :124
            GenericDialog gd = new GenericDialog("Save as AVI...");            :125
            gd.addChoice("Compression:", COMPRESSION_STRINGS,                  :126
                         COMPRESSION_STRINGS[compressionIndex]);
            gd.addNumericField("Frame Rate:", fps, decimalPlaces, 3, "fps");   :127
            gd.showDialog();                                                   :128
            if (gd.wasCanceled())                                              :129
                return false;                                                  :130
            compressionIndex = gd.getNextChoiceIndex();                        :131
            fps = gd.getNextNumber();                                          :132
            if (fps<=0.5) fps = 0.5;                                           :133
            imp.getCalibration().fps = fps;                                    :134
            return true;                                                       :135
        """
        from pyfiji.ij1 import macro
        from pyfiji.ij1.generic_dialog import GenericDialog

        options = macro.get_options()                         # :116
        if options is not None:                               # :117
            if "compression=" not in options:                 # :118
                options = "compression=JPEG " + options       # :119
            options = options.replace("compression=Uncompressed",
                                      "compression=None")     # :120
            macro.set_options(options)                        # :121
        fps = self.frame_rate(imp)                            # :123
        decimal_places = 0 if int(fps) == fps else 1          # :124
        gd = GenericDialog("Save as AVI...")                  # :125
        gd.add_choice("Compression:", list(COMPRESSION_STRINGS),  # :126
                      COMPRESSION_STRINGS[self.compression_index])
        gd.add_numeric_field("Frame Rate:", fps, decimal_places, 3, "fps")  # :127
        gd.show_dialog()                                      # :128
        if gd.was_canceled:                                   # :129-130
            return False
        self.compression_index = gd.get_next_choice_index()   # :131
        fps = gd.get_next_number()                            # :132
        if fps <= 0.5:                                        # :133
            fps = 0.5
        imp.calibration.fps = fps                             # :134
        return True                                           # :135

    @staticmethod
    def decimal_places(fps):
        """`:124`'s `(int) fps == fps ? 0 : 1` — the numeric field's precision.

        A cast and not a rounding, which is `animator`'s note on the same line one class
        over: a whole rate gets no decimal point and 7.5 gets one.
        """
        return 0 if int(fps) == fps else 1

    # -- the file ----------------------------------------------------------
    def write_image(self, imp, path, compression, jpeg_quality):
        """AVI_Writer.writeImage, AVI_Writer.java:138-438 — the whole file format.

            if (compression!=NO_COMPRESSION && compression!=JPEG_COMPRESSION
                    && compression!=PNG_COMPRESSION)                            :141-142
                throw new IllegalArgumentException("Unsupported Compression 0x"+…);

        That is the one statement above the file that can refuse, and it is the reference's
        `bogus` row. `jpegQuality` is then clamped into the static and never read again.

        The method is one method in ij1 and one here, because its locals are what its ten
        private writers read and splitting it would have to invent a carrier for them.
        """
        if compression not in (NO_COMPRESSION, JPEG_COMPRESSION, PNG_COMPRESSION):
            raise ValueError(                                                   # :141-142
                f"Unsupported Compression 0x{compression & 0xFFFFFFFF:x}")
        self.imp = imp
        self._bi_compression = compression                                      # :143
        jpeg_quality = min(100, max(0, jpeg_quality))                           # :144-145
        self.jpeg_quality = jpeg_quality                                        # :146

        #  G e t   s t a c k   p r o p e r t i e s                              :152-178
        is_composite = hyper_stack_converter.is_composite(imp)                  # :153
        is_hyperstack = imp.is_hyperstack()                                     # :154
        is_overlay = imp.overlay is not None and not imp.hide_overlay           # :155
        x_dim, y_dim = imp.width, imp.height                                    # :156-157
        z_dim = imp.stack_size()                                                # :158
        if is_composite or is_hyperstack or is_overlay:                         # :166-178
            # The frame loop's other arm, `:337-351`. Refused here and not there: `:180`
            # already reads these three flags to pick `bytesPerPixel`, so a refusal inside
            # the loop would be a refusal after a header this method cannot finish.
            _refuse(ARM_GAPS["flatten"])

        if imp.image_type == COLOR_RGB or compression == JPEG_COMPRESSION:      # :180
            bytes_per_pixel = 3                                                 # :181
        else:
            bytes_per_pixel = 1                                                 # :183
        self._bytes_per_pixel = bytes_per_pixel
        write_lut = bytes_per_pixel == 1                                        # :184
        line_pad = 0                                                            # :185
        min_line_length = bytes_per_pixel * x_dim                               # :186
        if compression == NO_COMPRESSION and min_line_length % 4 != 0:          # :187
            line_pad = 4 - min_line_length % 4                                  # :188
        self._line_pad = line_pad
        self._frame_data_size = (bytes_per_pixel * x_dim + line_pad) * y_dim    # :189
        rate = self.frame_rate(imp)
        micro_sec_per_frame = java_round(1.0 / rate * 1.0e6)                    # :190
        dw_chunk_id = (FOURCC_00DB if compression == NO_COMPRESSION             # :191
                       else FOURCC_00DC)
        size_estimate = bytes_per_pixel * x_dim * y_dim * z_dim                 # :192
        n_avix_chunks_estimate = size_estimate // JUNK_SIZE_THRESHOLD           # :194
        self._end_head_pointer = 4096 + ((n_avix_chunks_estimate * 16           # :195
                                          + 1000) // 1024) * 1024

        self._raf = _Random()
        self._size_pointers = [0] * 5
        self._stack_pointer = 0
        self._n_indx_entries = 0

        #  W r i t e   A V I   f i l e   h e a d e r                            :197-224
        self._string("RIFF")                                                    # :198
        self._chunk_size_here()                                                 # :199
        self._string("AVI ")                                                    # :200
        self._string("LIST")                                                    # :201
        self._chunk_size_here()                                                 # :202
        self._string("hdrl")                                                    # :203
        self._string("avih")                                                    # :204
        self._int(0x38)                                                         # :205
        self._int(micro_sec_per_frame)                                          # :207
        self._int(0)                                                            # :208
        self._int(0)                                                            # :209
        self._int(0x10)                                                         # :210
        self._int(z_dim)                                                        # :214
        self._int(0)                                                            # :215
        self._int(1)                                                            # :217
        self._int(0)                                                            # :218
        self._int(x_dim)                                                        # :219
        self._int(y_dim)                                                        # :220
        for _ in range(4):                                                      # :221-224
            self._int(0)

        #  W r i t e   s t r e a m   i n f o r m a t i o n                      :226-278
        self._string("LIST")                                                    # :227
        self._chunk_size_here()                                                 # :228
        self._string("strl")                                                    # :229
        self._string("strh")                                                    # :230
        self._int(56)                                                           # :231
        self._string("vids")                                                    # :232
        self._string("DIB ")                                                    # :233
        self._int(0)                                                            # :234
        self._int(0)                                                            # :235
        self._int(0)                                                            # :236
        self._int(1)                                                            # :237 dwScale
        self._int(java_round(rate))                                             # :238 dwRate
        self._int(0)                                                            # :239
        self._int(z_dim)                                                        # :240
        self._int(0)                                                            # :242
        self._int(-1)                                                           # :245
        self._int(0)                                                            # :248
        for _ in range(4):                                                      # :249-252
            self._short(0)
        self._string("strf")                                                    # :254
        self._chunk_size_here()                                                 # :255
        self._int(40)                                                           # :256
        self._int(x_dim)                                                        # :259
        self._int(y_dim)                                                        # :260
        self._short(1)                                                          # :262
        self._short(8 * bytes_per_pixel)                                        # :263
        self._int(compression)                                                  # :264
        bi_size_image = (0 if compression == NO_COMPRESSION                     # :265-266
                         else x_dim * y_dim * bytes_per_pixel)
        self._int(bi_size_image)                                                # :267
        self._int(0)                                                            # :268
        self._int(0)                                                            # :269
        self._int(256 if write_lut else 0)                                      # :270
        self._int(0)                                                            # :271
        if write_lut:                                                           # :276
            self._write_lut(imp)                                                # :277
        self._chunk_end_write_size()                                            # :278

        self._string("strn")                                                    # :280
        self._int(16)                                                           # :281
        self._string("ImageJ AVI     \0")                                       # :282
        self._pointer2indx = self._raf.tell()                                   # :283
        self._string("indx")                                                    # :284
        self._chunk_size_here()                                                 # :285
        self._short(4)                                                          # :286
        self._byte(0)                                                           # :287
        self._byte(0)                                                           # :288
        self._pointer2indx_entries_in_use = self._raf.tell()                    # :289
        self._int(0)                                                            # :290
        self._int(dw_chunk_id)                                                  # :291
        self._int(0)                                                            # :292
        self._int(0)
        self._int(0)
        self._pointer2indx_next_entry = self._raf.tell()                        # :293
        self._chunk_end_write_size()                                            # :294
        self._string("JUNK")                                                    # :295
        self._chunk_size_here()                                                 # :296
        self._raf.seek(self._end_head_pointer)                                  # :297
        self._chunk_end_write_size()                                            # :298
        self._chunk_end_write_size()                                            # :299 strl
        self._chunk_end_write_size()                                            # :300 hdrl

        #  P r e p a r e   f o r   w r i t i n g   d a t a                      :302-311
        if compression == NO_COMPRESSION:                                       # :303
            self._buffer_write = bytearray(self._frame_data_size)               # :304
        data_chunk_offset = [0] * z_dim                                         # :308
        data_chunk_length = [0] * z_dim                                         # :309
        current_file_part = 0                                                   # :311

        stack = image_stack.stack_of(imp)
        #  W r i t e   f r a m e   d a t a   a n d   i n d i c e s              :313-425
        write_avi2_index = False                                                # :314
        i_frame = 0                                                             # :315
        while i_frame < z_dim:                                                  # :316
            if current_file_part > 0:                                           # :317
                self._string("RIFF")                                            # :318
                self._chunk_size_here()                                         # :319
                self._string("AVIX")                                            # :320
            self._string("LIST")                                                # :323
            self._chunk_size_here()                                             # :324
            movi_pointer = self._raf.tell()                                     # :325
            self._string("movi")                                                # :326
            first_frame_in_chunk = i_frame                                      # :328
            while i_frame < z_dim:                                              # :331
                ip = (imp.processor() if z_dim == 1                             # :352
                      else stack.get_processor(i_frame + 1))
                chunk_pointer = self._raf.tell()                                # :353
                self._int(dw_chunk_id)                                          # :354
                self._chunk_size_here()                                         # :355
                if compression == NO_COMPRESSION:                               # :356
                    if bytes_per_pixel == 1:                                    # :357
                        self._write_byte_frame(ip)                              # :358
                    else:
                        self._write_rgb_frame(ip)                               # :360
                else:
                    self._write_compressed_frame(ip)                            # :362
                data_chunk_offset[i_frame] = chunk_pointer - movi_pointer       # :363
                data_chunk_length[i_frame] = (self._raf.tell()                  # :364
                                              - chunk_pointer - 8)
                self._chunk_end_write_size()                                    # :365
                i_frame += 1                                                    # :370
                if self._raf.tell() - movi_pointer > JUNK_SIZE_THRESHOLD:       # :371
                    break                                                       # :372
            n_frames_in_chunk = i_frame - first_frame_in_chunk                  # :374

            #  W r i t e   A V I - 2   I n d e x                                :376-400
            if i_frame < z_dim:                                                 # :377
                write_avi2_index = True                                         # :378
            if write_avi2_index:                                                # :379
                ix00_pointer = self._raf.tell()                                 # :380
                self._string("ix00")                                            # :381
                self._chunk_size_here()                                         # :382
                self._short(2)                                                  # :383
                self._byte(0)                                                   # :384
                self._byte(1)                                                   # :385
                self._int(n_frames_in_chunk)                                    # :386
                self._int(dw_chunk_id)                                          # :387
                self._long(movi_pointer)                                        # :388
                self._int(0)                                                    # :389
                for z in range(first_frame_in_chunk, i_frame):                  # :390
                    self._int(data_chunk_offset[z] + 8)                         # :391
                    self._int(data_chunk_length[z])                             # :392
                self._write_main_indx_entry(                                    # :396
                    ix00_pointer, self._raf.tell() - ix00_pointer,
                    n_frames_in_chunk)
                self._chunk_end_write_size()                                    # :398
            self._chunk_end_write_size()                                        # :400 movi

            #  W r i t e   A V I - 1   I n d e x                                :402-422
            if current_file_part == 0:                                          # :403
                self._string("idx1")                                            # :404
                self._chunk_size_here()                                         # :405
                for z in range(i_frame):                                        # :406
                    self._int(dw_chunk_id)                                      # :407
                    self._int(0x10)                                             # :408
                    self._int(data_chunk_offset[z])                             # :417
                    self._int(data_chunk_length[z])                             # :419
                self._chunk_end_write_size()                                    # :421
            self._chunk_end_write_size()                                        # :423 RIFF
            current_file_part += 1                                              # :424

        if not write_avi2_index:                                                # :427
            self._unwrite_main_index()                                          # :428-432

        with open(path, "wb") as fh:                                            # :435
            fh.write(self._raf.value())
        return path

    # -- the nesting stack -------------------------------------------------
    def _chunk_size_here(self) -> None:
        """chunkSizeHere, AVI_Writer.java:445-449 — reserve four bytes and remember where.

        Five levels deep at most (`:81`'s `new long[5]`), and the deepest nesting a file
        reaches is four: RIFF, LIST hdrl, LIST strl, strf.
        """
        self._size_pointers[self._stack_pointer] = self._raf.tell()             # :446
        self._int(0)                                                            # :447
        self._stack_pointer += 1                                                # :448

    def _chunk_end_write_size(self) -> None:
        """chunkEndWriteSize, AVI_Writer.java:454-461 — fill the size in and pad to even.

        **The pad is a seek and not a write**, so a chunk ending on an odd byte leaves the
        file one byte shorter than the padded position unless something is written after it.
        `_Random`'s docstring is where that is written down.
        """
        self._stack_pointer -= 1                                                # :455
        position = self._raf.tell()                                             # :456
        self._raf.seek(self._size_pointers[self._stack_pointer])                # :457
        self._int(position - (self._size_pointers[self._stack_pointer] + 4))    # :458
        self._raf.seek(((position + 1) // 2) * 2)                               # :459

    def _write_main_indx_entry(self, ix00_pointer, dw_size, n_frames) -> None:
        """writeMainIndxEntry, AVI_Writer.java:464-485 — one `ix00` into the `indx`.

        Unreachable by any specimen this port can build — it needs a `movi` list over
        950 MiB — and transcribed anyway, because `_unwrite_main_index` is its other half
        and that one runs on every file.
        """
        if self._pointer2indx_next_entry + 16 + 8 > MAX_INDX_SIZE:              # :465
            raise RuntimeError("AVI_Writer ERROR: Index Size Overflow")         # :467
        save_position = self._raf.tell()                                        # :469
        self._raf.seek(self._pointer2indx_next_entry)                           # :470
        self._long(ix00_pointer)                                                # :471
        self._int(dw_size)                                                      # :472
        self._int(n_frames)                                                     # :473
        self._pointer2indx_next_entry += 16                                     # :474
        self._n_indx_entries += 1                                               # :475
        self._string("JUNK")                                                    # :476
        self._chunk_size_here()                                                 # :477
        self._raf.seek(self._end_head_pointer)                                  # :478
        self._chunk_end_write_size()                                            # :479
        self._raf.seek(self._pointer2indx + 4)                                  # :480
        self._int(self._pointer2indx_next_entry - self._pointer2indx - 8)       # :481
        self._raf.seek(self._pointer2indx_entries_in_use)                       # :482
        self._int(self._n_indx_entries)                                         # :483
        self._raf.seek(save_position)                                           # :484

    def _unwrite_main_index(self) -> None:
        """`:427-432` — the `indx` chunk turned back into padding, signature only.

            raFile.seek(pointer2indx);
            writeString("JUNK");            // overwrite 'indx'
            chunkSizeHere();
            raFile.seek(endHeadPointer);
            chunkEndWriteSize();

        Four bytes of signature and four of size. **The 24 bytes of payload underneath stay
        exactly where they were** — `wLongsPerEntry=4`, two zero bytes, `nEntriesInUse=0`,
        the `00db`/`00dc` fourcc and twelve reserved zeros — and then the `JUNK` header that
        `:295-298` already wrote 16 bytes further on is still there too, now inside the
        padding rather than after it. The reference's `trailer` column is the measurement.
        """
        self._raf.seek(self._pointer2indx)                                      # :428
        self._string("JUNK")                                                    # :429
        self._chunk_size_here()                                                 # :430
        self._raf.seek(self._end_head_pointer)                                  # :431
        self._chunk_end_write_size()                                            # :432

    # -- the frames --------------------------------------------------------
    def _write_byte_frame(self, ip) -> None:
        """writeByteFrame, AVI_Writer.java:489-503 — bottom row first, lines padded to 4.

        `ip.convertToByte(true)` scales by the processor's **display range**, and for a
        stack that range came off slice 1 (`ImageStack.java:115-119`), so every frame of a
        16- or 32-bit movie is windowed by the first one. See the module docstring.
        """
        plane = image_processor.convert_to_byte(ip, True)                       # :490
        pixels = np.ascontiguousarray(plane.pixels, dtype=np.uint8)             # :491
        height, width = pixels.shape                                            # :492-493
        buffer = np.zeros((height, width + self._line_pad), dtype=np.uint8)
        buffer[:, :width] = pixels[::-1]                                        # :495-501
        self._buffer_write = bytearray(buffer.tobytes())
        self._raf.write(bytes(self._buffer_write))                              # :502

    def _write_rgb_frame(self, ip) -> None:
        """writeRGBFrame, AVI_Writer.java:509-527 — blue, green, red, bottom row first.

        Windows' byte order, so the triplet is the reverse of `0xRRGGBB`, and the alpha byte
        a `ColorProcessor` carries is dropped rather than written.
        """
        plane = image_processor.convert_to_rgb(ip)                              # :510
        pixels = np.ascontiguousarray(plane.pixels, dtype=np.uint32)[::-1]      # :511
        height, width = pixels.shape                                            # :512-513
        row = width * 3
        buffer = np.zeros((height, row + self._line_pad), dtype=np.uint8)
        buffer[:, 0:row:3] = (pixels & 0xFF).astype(np.uint8)                   # :519
        buffer[:, 1:row:3] = ((pixels >> 8) & 0xFF).astype(np.uint8)            # :520
        buffer[:, 2:row:3] = ((pixels >> 16) & 0xFF).astype(np.uint8)           # :521
        self._buffer_write = bytearray(buffer.tobytes())
        self._raf.write(bytes(self._buffer_write))                              # :526

    def _write_compressed_frame(self, ip) -> None:
        """writeCompressedFrame, AVI_Writer.java:530-539 — JPEG and PNG frames via PIL."""
        import io
        from PIL import Image

        if self._bi_compression == JPEG_COMPRESSION:
            rgb = self._frame_to_rgb(ip)
            im = Image.fromarray(rgb, mode="RGB")
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=self.jpeg_quality)
            self._raf.write(buf.getvalue())
        else:  # PNG_COMPRESSION
            if self._bytes_per_pixel == 1:
                from pyfiji.ij1 import lut as lut_module
                plane = image_processor.convert_to_byte(ip, True)
                pixels = np.ascontiguousarray(plane.pixels, dtype=np.uint8)
                table = self._palette_of(self.imp)
                if plane.palette is None or lut_module.Lut(palette=table).is_default():
                    im = Image.fromarray(pixels, mode="L")
                else:
                    im = Image.fromarray(pixels, mode="P")
                    lut256 = np.zeros((256, 3), dtype=np.uint8)
                    n = min(len(table), 256)
                    lut256[:n] = table[:n, :3]
                    im.putpalette(lut256.tobytes())
            else:
                rgb = self._frame_to_rgb(ip)
                im = Image.fromarray(rgb, mode="RGB")
            buf = io.BytesIO()
            im.save(buf, format="PNG")
            self._raf.write(buf.getvalue())

    def _frame_to_rgb(self, ip):
        """Converts ip to RGB (H, W, 3) uint8 array, applying palette / display range."""
        if ip.image_type == COLOR_RGB:
            pixels = np.ascontiguousarray(ip.pixels, dtype=np.uint32)
            r = ((pixels >> 16) & 0xFF).astype(np.uint8)
            g = ((pixels >> 8) & 0xFF).astype(np.uint8)
            b = (pixels & 0xFF).astype(np.uint8)
            return np.stack([r, g, b], axis=-1)
        plane = image_processor.convert_to_byte(ip, True)
        pixels = np.ascontiguousarray(plane.pixels, dtype=np.uint8)
        table = self._palette_of(self.imp)
        lut256 = np.zeros((256, 3), dtype=np.uint8)
        n = min(len(table), 256)
        lut256[:n] = table[:n, :3]
        return lut256[pixels]

    def _write_lut(self, imp) -> None:
        """writeLUT, AVI_Writer.java:550-563 — 4*256 bytes of blue, green, red, zero.

            IndexColorModel cm = (IndexColorModel)(ip.getCurrentColorModel());

        `getCurrentColorModel` is `if (cm==null) makeDefaultColorModel(); return cm;`
        (`ImageProcessor.java:180-183`), so an image nobody gave a palette writes the grey
        ramp — which is what `s16` and `f32` in the reference do, both through a processor
        whose own pixels are not 8-bit.

        **The array is always 1024 bytes and `mapSize` is whatever the model has**, so a
        16-entry palette writes 64 bytes of colour and 960 of zero. `map8` is the specimen
        for that arm, and it is the only way to reach `:555`'s false branch.
        """
        table = self._palette_of(imp)
        map_size = table.shape[0]                                               # :552
        lut_write = bytearray(4 * 256)                                          # :553
        for i in range(min(map_size, 256)):                                     # :554-555
            lut_write[4 * i] = int(table[i, 2])                                 # :556 blue
            lut_write[4 * i + 1] = int(table[i, 1])                             # :557 green
            lut_write[4 * i + 2] = int(table[i, 0])                             # :558 red
        self._raf.write(bytes(lut_write))                                       # :562

    @staticmethod
    def _palette_of(imp):
        """`imp.getProcessor().getCurrentColorModel()`, as a table.

        `ImagePlus.processor()` carries the image's colour model, and `None` there is ij1's
        `cm==null` — the branch `makeDefaultColorModel` fills with the 256-entry grey ramp.
        """
        from pyfiji.ij1 import lut as lut_module

        plane = imp.processor()                                                 # :277
        if plane.palette is None:
            return lut_module.Lut().palette          # ImageProcessor.java:181
        return np.asarray(plane.palette, dtype=np.uint8)                        # :551

    # -- the frame rate ----------------------------------------------------
    @staticmethod
    def frame_rate(imp):
        """getFrameRate, AVI_Writer.java:565-572 — the calibration, the static, then 0.5.

            double rate = imp.getCalibration().fps;
            if (rate==0.0) rate = Animator.getFrameRate();
            if (rate<=0.5) rate = 0.5;

        **The clamp is `<=` and it is what makes 0.5 itself a fixed point**, and
        `Animator.getFrameRate()` is `Prefs.getDouble(Prefs.FPS, 7.0)` seeded once — the
        reference's `animator.frameRate` env row records 7.0 on a JVM that loaded no
        preferences, so an image with no `fps` writes a 7 fps header and the team's saved
        rate would have written something else (#89).
        """
        rate = imp.calibration.fps                                              # :566
        if rate == 0.0:                                                         # :567
            rate = animator.frame_rate()                                        # :568
        if rate <= 0.5:                                                         # :569
            rate = 0.5                                                          # :569
        return rate                                                             # :571

    # -- the four primitive writers ----------------------------------------
    def _string(self, s: str) -> None:
        """writeString, AVI_Writer.java:574-577 — `s.getBytes("UTF8")`.

        Every string this class writes is ASCII, including the `\\0` that pads
        `"ImageJ AVI     \\0"` to the 16 bytes `:281` has already declared.
        """
        self._raf.write(s.encode("utf-8"))

    def _long(self, v: int) -> None:
        """writeLong, AVI_Writer.java:581-587 — **eight** bytes, little-endian.

        `RandomAccessFile.writeLong` is big-endian, which is why this exists at all; ij1's
        own comment says so.
        """
        v &= 0xFFFFFFFFFFFFFFFF
        self._raf.write(bytes((v >> (8 * i)) & 0xFF for i in range(8)))

    def _int(self, v: int) -> None:
        """writeInt, AVI_Writer.java:591-597 — four bytes, little-endian.

        `-1` at `:245` is `dwQuality`'s *use the default* and arrives here as `0xffffffff`,
        which is the mask below rather than a sign extension.
        """
        v &= 0xFFFFFFFF
        self._raf.write(bytes(((v >> 0) & 0xFF, (v >> 8) & 0xFF,
                               (v >> 16) & 0xFF, (v >> 24) & 0xFF)))

    def _short(self, v: int) -> None:
        """writeShort, AVI_Writer.java:601-604 — two bytes, little-endian."""
        v &= 0xFFFF
        self._raf.write(bytes((v & 0xFF, (v >> 8) & 0xFF)))

    def _byte(self, v: int) -> None:
        """writeByte, AVI_Writer.java:607-609 — one byte."""
        self._raf.write(bytes((v & 0xFF,)))


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, **with its trailing space** — `IJ_Props.txt`'s `save08`
#: is `save08="AVI... ",ij.plugin.filter.AVI_Writer` and the space is in the label, not in
#: the props file's formatting. `writer.MENU_GAPS` held the other eleven rows of this
#: submenu and `stack_writer` holds `Image Sequence... `; this was the twelfth and it named
#: the same chooser they did. Eleven of those twelve left `ij.io.SaveDialog` in one commit
#: and `Image Sequence... ` was never on it — `stack_writer`'s gap is
#: `IJ.getDirectory`'s, which is a different chooser and a different queue entry.
#:
#: **`MENU_ROWS` since #482, and `BUILT_LABELS` empty — the row classifies as `an unbuilt
#: arm`.** This is the one label of the eighteen whose answer the chooser changed twice.
#:
#: The sentence #482 deleted said *"the chooser is the whole of what this row waits on"*, and
#: driving the row is what showed it was not: `run` is whole now and reaches `write_image`,
#: which refuses at `ARM_GAPS["flatten"]` because the effect reference's specimen carries an
#: **overlay** (`ovl=1:4,4,8,8`) and `AVI_Writer.writeImage:337-351` renders a showing
#: overlay through `setPositionWithoutUpdate` and `ColorProcessor(imp.getImage())` rather
#: than through its pixels. A claim about one statement, checked by running it, and wrong.
#:
#: So the row leaves the mechanism queue without becoming green: what it waits on is two
#: statements inside a method this port transcribes, which is `executer`'s `UNBUILT_ARM`
#: bucket and not a mechanism. `ARM_GAPS`' own comment above said these were not `MENU_GAPS`
#: values *"because the chooser above them refuses first"* — that half of the reason expired
#: with the chooser and the other half, that a statement-level refusal is not a mechanism,
#: did not.
MENU_ROWS = {
    "AVI... ": "",                                            # IJ_Props.txt save08
}

MENU_COMMAND = AVI_Writer

#: **Empty, deliberately.** A label in `MENU_ROWS` and not here is `an unbuilt arm`, which is
#: exactly this row: registered, reached, and refusing inside the method it reached.
BUILT_LABELS = ()
