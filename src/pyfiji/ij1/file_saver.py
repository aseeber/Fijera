"""TRANSCRIPTION — ij/io/FileSaver.java, the TIFF half of it.

`new FileSaver(imp).saveAsTiff(path)` is the call twelve of smFRETanalyzer's call sites
make ([#89](https://github.com/aseeber/PyFiji/issues/89)) and it is also **the first thing
in PyFiji that writes a file of any kind**. `File ▸ Save As ▸ Tiff...` reaches it through
`ij.plugin.filter.Writer` at the argument `tiff`, which is the no-argument arm and a
`SaveDialog`; the plugin calls the path arm directly. Findings:
`docs/wayfinder/tiff-writer.md`. The bytes themselves are `ij1/tiff_encoder.py` and
`ij1/image_writer.py`; what is here is the *gathering* — which `FileInfo` fields get
filled, and the ImageJ description string.

TWO PATH ARMS, AND EACH DISPATCHES TO THE OTHER
===============================================
`saveAsTiff(path)` opens with `if (fi.nImages>1) return saveAsTiffStack(path)` (`:99-100`)
and `saveAsTiffStack(path)` opens with `if (fi.nImages==1) {error(...); return false;}`
(`:182-185`). So the single-image door is safe on a stack and the stack door **fails** on
a single image, writing nothing and returning false — asymmetric, and both directions are
`group=dispatch` rows of the reference. A plugin that picks the wrong one gets a file
either way or no file at all, never a wrong file.

What they fill differs by more than the pixels. The single-image arm copies slice 1's
label into a one-element `sliceLabels` **only if `imp.hasImageStack()`** (`:104-108`), and
that is not a property of the image — `ImagePlus.getStack()` lazily *creates* the stack
and derives a label from the title and the `Info` property (`ImagePlus.java:1769-1786`),
so whether the saved file carries a `labl` block depends on what touched the image
earlier in the session. The reference has both states, `singlemeta` and `derivedlbl`, and
the second one exists because the reference generator's own digest column created it by
accident. The stack arm instead takes the whole `getSliceLabels()` array and, for a
composite, adds the display ranges and channel LUTs.

WHAT IS REFUSED, AND WHY EACH REFUSAL IS NARROW
===============================================
* **`ij.io.SaveDialog`** — the no-argument `saveAsTiff()` (`:86-94`) goes through
  `getPath`, which is a modal file chooser forking on `Prefs.useJFileChooser` exactly as
  `OpenDialog` does. **Built by
  [#482](https://github.com/aseeber/PyFiji/issues/482)** as `ij1/save_dialog.py`, the
  sibling of the fork `ij1/open_dialog.py` settled for
  [#61](https://github.com/aseeber/PyFiji/issues/61) — so `getPath` below is a
  transcription rather than a refusal, and `File ▸ Save As ▸ Tiff...` runs.
* **`ij.io.RoiEncoder`** — `fi.roi` (`:117`) and `fi.overlay` (`:118`). **No longer
  refused**: [#123](https://github.com/aseeber/PyFiji/issues/123) built
  `ij1/roi_encoder.py`, and the reference's two `group=gap` rows — a rectangle's 128
  bytes inside a TIFF — are now the *independent witness* that `roi_encoder_survey.py`
  checks its own table against, rather than the record of a gap. What a `Roi` PyFiji
  cannot serialise still gets a refusal, raised from `roi_encoder` and naming the ij1
  method whose payload `roi_decoder` discarded.
* **`ij.gui.Plot`** — `fi.plot` (`:110-116`). ~~Nothing in PyFiji builds a plot, so the
  branch is a field that is always None; there is nothing to refuse.~~
  [#570](https://github.com/aseeber/PyFiji/issues/570) builds one, and the conclusion
  survives the premise: the field is set by `setupPlotSave` out of
  `imp.getProperty(Plot.PROPERTY_KEY)` **serialised through `Plot.toByteArray`**
  (`Plot.java:341-352`), which is `ObjectOutputStream` over the plot's properties rather
  than anything this port draws. So the branch is still always None here and there is still
  nothing to refuse — for a different reason, and the reason is the half of `ij.gui.Plot`
  that is about serialisation rather than about pixels.
* ~~**`ij.process.FHT`**~~ — `setup_fft_save` (`:137-150`) is now transcribed,
  unwrapping the `"FHT"` property into a 32-bit `ImagePlus` when saving an `"FFT of "`
  path via TIFF or ZIP.
* **The other ten formats — the *path* arms, and since
  [#449](https://github.com/aseeber/PyFiji/issues/449) only those.** `saveAsGif(path)`,
  `saveAsJpeg(path)`, `saveAsZip(path)`, `saveAsRaw(path)`, `saveAsText(path)`,
  `saveAsLut(path)`, `saveAsBmp(path)`, `saveAsPng(path)`, `saveAsPgm(path)`,
  `saveAsFits(path)` and `save()` each raise by name. Their ten **no-argument** arms are
  transcribed, because every one of them is `getPath` and a dispatch and the class beyond
  the chooser is never reached from a click: `File ▸ Save As` is eleven rows and one
  dialog, which is what `writer.NOT_TRANSCRIBED` now says eleven times.

EVERY `getPath` IS FOLLOWED BY `if (path==null) return false`, AND ELEVEN WERE MISSING
======================================================================================
ij1 writes that guard after each of the eleven `getPath` calls — `:88-89`, `:350-352`,
`:376-378` and so on — and it is what a **cancelled** chooser does: the method returns
false and writes nothing. PyFiji had dropped all eleven, and could, because `get_path`
raised: a statement below an unconditional raise cannot be wrong.

[#482](https://github.com/aseeber/PyFiji/issues/482) built the chooser and the eleven became
reachable in one commit. The first test to substitute a cancelling dialog got a `TypeError`
out of `open(None, "wb")` — a Python-level crash where ij1 returns `False` quietly — so the
guards are here now, one per arm. **An unreachable statement is not a transcribed one**, and
the eleven were the largest single block of that in this file.

THE ELEVEN ROWS OF `File ▸ Save As` THAT ARE THIS CLASS MEET ONE GAP, AND TWO OF THEM DO NOT
============================================================================================
`saveAsFits()` guards on `okForFits` at `:455` and `saveAsLut()` on `getType()==COLOR_RGB`
at `:612`, both **before** their `getPath`. So on an RGB image those two rows are answered
completely by ij1 with no chooser in the story — an `IJ.error` and `false` — and PyFiji
answers them the same way. Every other cell of `docs/wayfinder/writer-reference.tsv`'s
`asks` group reaches the dialog, which is the measurement behind the ruling that these rows
are `NeedsMechanism` on `ij.io.SaveDialog` rather than on ten missing encoders.

THE DESCRIPTION IS A `java.util.Properties` DOCUMENT AND ITS ESCAPING IS PART OF IT
==================================================================================
`getDescriptionString` (`:715-808`) concatenates up to twenty-odd `key=value` lines and
ends with a NUL. Numbers go through Java's `Double.toString`
(`image_plus.java_double_string`) and any line that could contain a non-ASCII character
goes through `appendEscapedLine`, which turns everything outside 0x20..0x7e — and the
backslash — into `\\uXXXX` with **uppercase** hex. `docs/wayfinder/tiff-specimens/micron.tif`
is the file that made that matter to the reader (`opener.py`'s header on tifffile not
unescaping it); this is the other end of it.
"""
from __future__ import annotations

import os

import numpy as np

from pyfiji.ij1 import (analyzer, bmp_writer, composite_image, file_info as fi_mod,
                        fits_writer, gif_writer, image_writer, jpeg_writer, lut as lut_mod,
                        png_writer, pnm_writer, prefs, roi_encoder, text_encoder,
                        tiff_encoder, zip_output_stream)
from pyfiji.ij1.save_dialog import SaveDialog
from pyfiji.ij1.calibration import CUSTOM
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_stack import stack_of
from pyfiji.ij1.measurements import SCIENTIFIC_NOTATION
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32,
                                   java_double_string)

#: `FileSaver.java:22` — the `BufferedOutputStream` buffer, 32 K by default and settable
#: through `setBufferSize` (`:839-842`, floor 2048). Kept because the floor is a real
#: clamp and because a caller reading this file will look for it; the buffer size cannot
#: change the bytes, only how many `write` syscalls they take.
DEFAULT_BUFFER_SIZE = 32768
MIN_BUFFER_SIZE = 2048

#: `ij.ImageJ.VERSION`, which heads every description ij1 writes. Not a PyFiji version:
#: the string says which **ImageJ** wrote the file and `TiffDecoder.java:203` tests for
#: the `ImageJ` prefix to decide whether the header is one of its own. Writing PyFiji's
#: own name here would make every file it wrote unreadable as an ImageJ TIFF.
IJ_VERSION = "1.54p"

#: `ij.util.Tools.hexDigits` (`Tools.java:15`) — **uppercase**, which is visible in every
#: escaped description: `µ` and not `µ`.
_HEX_DIGITS = "0123456789ABCDEF"


def int2hex(value: int, digits: int) -> str:
    """ij.util.Tools.int2hex, Tools.java:17-25.

        char[] buf = new char[digits];
        int pos = buf.length - 1;
        while (digits-- > 0) { buf[pos--] = hexDigits[i&0xf]; i >>>= 4; }

    Fixed width, truncating from the top rather than raising — a value needing more than
    `digits` nibbles silently loses the high ones. Transcribed inline here rather than in
    a `tools.py`, which is what `folder_opener` does with `Tools.rank` and `text_roi` with
    `Tools.split`: ij1's `Tools` is a bag of statics with no shared state, and each caller
    needs one.
    """
    out = []
    for _ in range(digits):
        out.append(_HEX_DIGITS[value & 0xF])
        value >>= 4
    return "".join(reversed(out))


class FileSaver:
    """`new FileSaver(imp)` — and the constructor already reads the image.

    `fi = imp.getFileInfo()` at `:36`, so every method below works on a `FileInfo`
    snapshot taken at construction. That matters twice: a caller that mutates the image
    afterwards is not writing what it thinks, and a caller that wants to *see* what was
    written has to read `saver.fi` rather than call `imp.getFileInfo()` again — which is
    the mistake the reference generator made and had to fix by reflection.
    """

    def __init__(self, imp):
        self.imp = imp
        self.fi = imp.get_file_info()                              # :36
        #: `:29-31` — set by `getPath` from the dialog, or by `updateImagePlus`. `None`
        #: through the path arms, which is what makes `updateImp` a near no-op there.
        self.name = None
        self.directory = None
        #: `:31` — `getDescriptionString` writes a `name=` line only for `serialize()`.
        self.save_name = False

    # -- the two path arms -------------------------------------------------
    def save_as_tiff(self, path=None) -> bool:
        """FileSaver.saveAsTiff, the no-argument arm at `:86-94` and the path arm at `:98-135`.

        One method here because ij1's two differ only in where the path comes from and
        the no-argument one is `getPath` plus this dispatch::

            String path = getPath("TIFF", ".tif");
            if (path==null) return false;
            if (fi.nImages>1) return saveAsTiffStack(path); else return saveAsTiff(path);

        so calling it with no path reaches `get_path`, which opened a `SaveDialog` and is
        the statement this method spent from #89 to #482 refusing at. The dispatch was kept
        here rather than behind that refusal *"so a runner that later supplies a dialog gets
        a tested branch"* — which it now does: `File ▸ Save As ▸ Tiff...` runs through this
        line and `docs/wayfinder/save-dialog.md` §4 grades the cell it produces.

        The path arm's own order is worth keeping: `fi.info`, then the slice label, then
        the description, then the plot, ROI, overlay and properties, and only then the
        encoder. `getDescriptionString` reads `fi.info` — no, it does not, and that is why
        the order looks arbitrary: what it reads is `fi.unit`, `fi.nImages`,
        `fi.calibrationFunction` and the *processor's* display range, all of which
        `getFileInfo` already set. The one real ordering constraint is that
        `fi.description` must be assigned before `TiffEncoder` is constructed, because
        the constructor turns it into bytes and sizes the IFD from it.
        """
        if path is None:                                           # :87-89
            path = self.get_path("TIFF", ".tif")
            if path is None:                                       # a cancel: ij1's own
                return False
        if self.fi.n_images > 1:                                   # :90-93, :99-100
            return self.save_as_tiff_stack(path)

        self.setup_fft_save(path)                                  # :101-102
        imp, fi = self.imp, self.fi
        fi.info = imp.info if imp.info else None                   # :103
        # `:104-108`. `hasImageStack()` is `stack!=null` (`ImagePlus.java:3509-3511`) — a
        # lazily built field, so this is a question about the session and not about the
        # image. PyFiji has no separate stack object (ADR 0007): the equivalent state is
        # "there is a label to read", which `slice_label` answers with the same derivation
        # ij1's `getStack()` applies. See that method, and `derivedlbl` in the reference.
        label = imp.slice_label(1) if imp.has_image_stack() else None
        if label is not None:
            fi.slice_labels = (label,)
        fi.description = self.get_description_string()             # :109
        self._save_roi_and_overlay()                               # :117-118
        fi.properties = imp.properties_as_array()                  # :119
        try:                                                       # :121-132
            self._encode_to(path, fi)
        except OSError as e:
            self._show_error_message("saveAsTiff", path, e)
            return False
        self._update_imp(fi, fi_mod.TIFF)                          # :133
        return True

    def save_as_tiff_stack(self, path) -> bool:
        """FileSaver.saveAsTiffStack, FileSaver.java:181-229.

        The `fi.nImages==1` guard (`:182-185`) is `IJ.error("FileSaver", "This is not a
        stack")` and `false` — **no file is created at all**, which is why the reference's
        two `g8`/`stack` rows have an empty `size` and `md5`. ij1 writes that message
        through `IJ.error`, so PyFiji's goes through the same door and lands in `IJ.logs`
        with the `<<error>> ` prefix.

        `fi.sliceLabels = imp.getStack().getSliceLabels()` (`:209`) is the **whole**
        internal array, longer than the stack — `TiffEncoder.getMetaDataSize` bounds it
        with `min(length, nImages)`. PyFiji has no over-allocated array to hand back, so
        the tuple is exactly `nImages` long and the bound is a no-op; the reference's
        `fi_labels` column records the bounded prefix for that reason rather than the
        raw length.
        """
        imp, fi = self.imp, self.fi
        if fi.n_images == 1:                                       # :182-185
            IJ.error("FileSaver", "This is not a stack")
            return False
        virtual_stack = imp.planes.is_virtual()                    # :186
        fi.info = imp.info if imp.info else None                   # :189
        fi.description = self.get_description_string()             # :190
        if virtual_stack:                                          # :191
            ofi = imp.original_file_info()                         # :192
            if path is not None and ofi is not None:               # :193
                ofi_path = (ofi.directory or "") + (ofi.file_name or "")
                same_path = (
                    bool(ofi.file_name)
                    and (path == ofi_path
                         or os.path.normcase(os.path.abspath(path))
                         == os.path.normcase(os.path.abspath(
                             os.path.join(ofi.directory or "", ofi.file_name)))))
                if same_path:
                    self._error("TIFF virtual stacks cannot be saved in place.")  # :194
                    return False                                   # :195
            fi.slice_labels = self._virtual_slice_labels(imp, fi)  # :197-207
            self._ensure_virtual_pixels(imp, fi)
        else:
            fi.slice_labels = tuple(imp.slice_label(n)             # :209
                                    for n in range(1, fi.n_images + 1))
        self._save_roi_and_overlay()                               # :210-211
        fi.properties = imp.properties_as_array()                  # :212
        if imp.composite:                                          # :213
            self.save_display_ranges_and_luts(imp, fi)
        try:                                                       # :215-226
            self._encode_to(path, fi)
        except OSError as e:
            self._show_error_message("saveAsTiffStack", path, e)
            return False
        self._update_imp(fi, fi_mod.TIFF)                          # :227
        return True

    # -- the description ---------------------------------------------------
    def get_description_string(self) -> str:
        """FileSaver.getDescriptionString, FileSaver.java:715-808.

        The ImageJ TIFF header: `key=value` lines, `ImageJ=<version>` first, a NUL last.
        `TiffDecoder` reads it back with `java.util.Properties` and
        `FileOpener.setCalibration` acts on it, so this is the file format's real
        metadata and `opener.TiffHeader.props` is the other end.

        THE ORDER IS THE FORMAT, so the twenty-odd blocks below are in ij1's order and
        each carries the line it guards. Six of the guards are worth naming:

        * **`images=` is skipped for RGB48** (`:719`). `fi.nImages` is still 3 at this
          point — `TiffEncoder` divides it later — so the only reason a 48-bit RGB file
          has no `images=3` is this explicit `fileType!=RGB48`.
        * **`cf=`/`c0=`... are skipped at 32 bits** (`:738-745`). The gate is
          `fi.valueUnit!=null && (calibrationFunction!=CUSTOM || bitDepth==32)` and then
          `if (bitDepth!=32)` inside it, so a calibrated 32-bit image writes `vunit=` and
          **not** the function — the reference's `g32vunit` row.
        * **`min=`/`max=` are conditional on the *type*** (`:780-784`). 16- and 32-bit
          always; 8-bit and COLOR_256 only when the range is not 0..255 (`enhancedLut`);
          RGB never. And they come from `imp.getProcessor()`, which on a composite is the
          **current channel's** — see the `hyper` specimen, whose position is channel 2.
        * **`yunit=`/`zunit=` only when they differ from `unit`** (`:759-762`), through
          `getYUnit()`, which returns `unit` when the field is null. So an image with no
          Y unit writes no line, and one whose Y unit equals its unit writes none either.
        * **`info=` is `cal.info` and not the Info property** (`:793-794`), and it is
          dropped unless it is at most 64 characters with no `=` and no newline. Three
          tests joined by `&&`; the reference's `calinfo` specimen fails the second and
          comes out the same size as a plain image.
        * **`finterval=` and `fps=` print as integers when they are whole**
          (`:751-756`, `:766-771`), through `(int)cal.x==cal.x`. So `2.0` is written
          `finterval=2` and `0.125` as `finterval=0.125` — two different formatters on
          one field.
        """
        imp, fi = self.imp, self.fi
        cal = imp.calibration
        sb: list[str] = []
        sb.append(f"ImageJ={IJ_VERSION}\n")                        # :718
        if fi.n_images > 1 and fi.file_type != fi_mod.RGB48:       # :719-720
            sb.append(f"images={fi.n_images}\n")
        channels = imp.n_channels                                  # :721-723
        if channels > 1:
            sb.append(f"channels={channels}\n")
        slices = imp.n_slices                                      # :724-726
        if slices > 1:
            sb.append(f"slices={slices}\n")
        frames = imp.n_frames                                      # :727-729
        if frames > 1:
            sb.append(f"frames={frames}\n")
        if imp.is_hyperstack():                                    # :730
            sb.append("hyperstack=true\n")
        if imp.composite:                                          # :731-734
            sb.append(f"mode={composite_image.mode_as_string(imp)}\n")
        if fi.unit is not None:                                    # :735-736
            _append_escaped_line(sb, f"unit={fi.unit}")
        bit_depth = imp.bit_depth()                                # :737
        if fi.value_unit is not None and (fi.calibration_function != CUSTOM
                                          or bit_depth == 32):     # :738
            if bit_depth != 32:                                    # :739-745
                sb.append(f"cf={fi.calibration_function}\n")
                for i, c in enumerate(fi.coefficients):
                    sb.append(f"c{i}={java_double_string(c)}\n")
            _append_escaped_line(sb, f"vunit={fi.value_unit}")     # :746
            if cal.zero_clip and bit_depth != 32:                  # :747-748
                sb.append("zeroclip=true\n")
        if cal.frame_interval != 0.0:                              # :751-756
            sb.append(f"finterval={_int_or_double(cal.frame_interval)}\n")
        if cal.time_unit != "sec":                                 # :757-758
            _append_escaped_line(sb, f"tunit={cal.time_unit}")
        # `getYUnit()`/`getZUnit()` (`Calibration.java:149-158`) return `unit` when the
        # field is null, so the comparison is against the resolved value and an unset
        # axis unit writes nothing. Transcribed here rather than as two accessors on
        # `Calibration`, whose fields are already called `y_unit` and `z_unit`.
        y_unit = cal.y_unit if cal.y_unit is not None else cal.unit
        z_unit = cal.z_unit if cal.z_unit is not None else cal.unit
        if y_unit != cal.unit:                                     # :759-760
            _append_escaped_line(sb, f"yunit={y_unit}")
        if z_unit != cal.unit:                                     # :761-762
            _append_escaped_line(sb, f"zunit={z_unit}")
        if fi.n_images > 1:                                        # :763-773
            if fi.pixel_depth != 1.0:
                sb.append(f"spacing={java_double_string(fi.pixel_depth)}\n")
            if cal.fps != 0.0:
                sb.append(f"fps={_int_or_double(cal.fps)}\n")
            sb.append(f"loop={'true' if cal.loop else 'false'}\n")

        # `:776-778` is `ip.getMin()`/`ip.getMax()` — **the processor's** range, not
        # `imp.getDisplayRangeMin()`. ADR 0007 collapsed ij1's three copies of the range
        # into one `Lut`, and this is the first place that is observable: a
        # `CompositeImage` whose channel ranges came out of a file has them on
        # `lut[]` and **not** on the processor, whose 8-bit `int min=0, max=255` never
        # moved — so ij1 writes no `min=`/`max=` line there and PyFiji would write the
        # channel's. Recorded rather than worked around: reversing the collapse is a
        # decision, not a transcription. `docs/wayfinder/tiff-writer.md` §7 has the
        # measurement, and `hyperluts`'s channel 1 range is 0..255 so the reference stays
        # exact either way.
        lo, hi = imp.display_range()                               # :776-778
        image_type = imp.image_type                                # :779
        enhanced_lut = (image_type in (GRAY8, COLOR_256)
                        and (lo != 0.0 or hi != 255.0))            # :780
        if enhanced_lut or image_type in (GRAY16, GRAY32):         # :781-784
            sb.append(f"min={java_double_string(lo)}\n")
            sb.append(f"max={java_double_string(hi)}\n")

        if cal.x_origin != 0.0:                                    # :787-788
            sb.append(f"xorigin={java_double_string(cal.x_origin)}\n")
        if cal.y_origin != 0.0:                                    # :789-790
            sb.append(f"yorigin={java_double_string(cal.y_origin)}\n")
        if cal.z_origin != 0.0:                                    # :791-792
            sb.append(f"zorigin={java_double_string(cal.z_origin)}\n")
        if (cal.info is not None and len(cal.info) <= 64
                and "=" not in cal.info and "\n" not in cal.info):  # :793-794
            _append_escaped_line(sb, f"info={cal.info}")
        if cal.invert_y:                                           # :797-798
            sb.append("inverty=true\n")
        if self.save_name:                                         # :800-801
            _append_escaped_line(sb, f"name={imp.title}")
        if image_type == COLOR_256:                                # :803-804
            sb.append("8bitcolor=true\n")
        sb.append("\x00")                                          # :806
        return "".join(sb)

    # -- composites --------------------------------------------------------
    def save_display_ranges_and_luts(self, imp, fi) -> None:
        """FileSaver.saveDisplayRangesAndLuts, FileSaver.java:263-282.

        Two blocks and they are gated differently: the ranges are written for **every**
        composite, `2*channels` doubles taken from the channel LUTs; the LUTs are written
        only when `ci.hasCustomLuts()` — `customLuts && mode!=GRAYSCALE`. So a composite
        whose palettes ij1 invented saves its ranges and not its palettes, which is the
        difference between the reference's `hyper` and `rgb48` rows.

        **One odd-sized palette abandons all of them.** `:277-278` is
        `if (bytes==null) {fi.channelLuts=null; break;}` — so a channel whose LUT is not
        exactly 256 entries costs every channel its LUT, not just its own. See
        `Lut.get_bytes`.

        `ci.getChannelLut(i)` reads `CompositeImage.lut[]`, which is `imp.luts` here —
        **not** `color_model`. The two are different stores and this is the one that
        travels into the file.
        """
        channels = imp.n_channels                                  # :265
        ranges: list[float] = []
        for i in range(channels):                                  # :267-271
            lut = imp.luts[i]
            lo, hi = (lut.min, lut.max) if lut.is_set else imp.display_range()
            ranges.extend((lo, hi))
        fi.display_ranges = tuple(ranges)
        if composite_image.has_custom_luts(imp):                   # :272-281
            luts = []
            for i in range(channels):
                raw = imp.luts[i].get_bytes()
                if raw is None:                                    # :277-278
                    luts = None
                    break
                luts.append(raw)
            fi.channel_luts = tuple(luts) if luts else ()

    # -- the ten other dialog arms -----------------------------------------
    # Every one of them is `getPath` and a dispatch, which is the whole of #449's finding:
    # the gap a click on any of these eleven rows meets is the chooser, and the format
    # writer behind it is never reached. Two of the ten answer *before* they ask, and only
    # on an RGB image — `save_as_fits` and `save_as_lut` below. `docs/wayfinder/writer-rows.md`
    # is the measurement; `writer.NOT_TRANSCRIBED` is the sentence each row says.
    def save_as_zip(self, path=None) -> bool:
        """FileSaver.saveAsZip, the dialog arm at `:286-292`, path arm at `:295-337`.

        The dialog's type string is `TIFF/ZIP` and its extension `.zip`, so the chooser
        this row reaches is named for **two** formats — the only one of the eleven whose
        title names a container and a payload. Behind it the path arm is the **same**
        `TiffEncoder` the two TIFF arms run, over a `ZipOutputStream` instead of a file:
        plus a name rewrite (`:298-305`) that appends `.zip` to the path and `.tif` to the
        entry, so measured, the file ij1 writes is **not** at the path the macro supplied —
        which is why `writer_reference.js` detects the ask by listing a directory rather
        than by stat-ing one name.

        **Built by [#546](https://github.com/aseeber/PyFiji/issues/546), and what it took
        was a measurement rather than a codec.** That ticket drove all six specimens through
        Fiji's own JVM twice, 2.1 s apart, and kept the bytes: the six archives differ from
        their second writes at exactly two offsets, which are the low bytes of the DOS
        timestamp in the local header and in the central record. Everything else is the
        image, Python's `zlib` reproduces the JDK's deflate stream byte for byte, and
        `ij1/zip_output_stream.py` is the framing around it. `tools/writer_survey.py
        --compare` grades all six archives against `writer-reference.tsv`'s `bytes` group,
        and `command-effects.tsv:74` is graded **whole, digest included**, by recovering the
        clock Fiji stamped into its own cell — see `_ZIP_MEASURED` below.

        **The field order is not `saveAsTiff`'s** and is transcribed in ij1's: description
        before `info` here, where the TIFF arm sets `info` first (`:103`, `:109`). Nothing
        measured turns on it — `getDescriptionString` reads neither field — but a method
        that reorders its source for tidiness is a method whose next statement cannot be
        checked against a line number.

        **`fi.sliceLabels` is set unconditionally** (`:315`), where `saveAsTiff` guards on
        `hasImageStack()` and `saveAsTiffStack` fills a loop. ij1 asks `imp.getStack()`,
        which *builds* the stack if there is none, so the array always exists here.

        NOT TRANSCRIBED: `:309-312`'s `Plot.PROPERTY_KEY` `toByteArray()` block
        (same `ObjectOutputStream` omission noted in the module docstring). Both the
        `"FFT of "` FHT unwrap (`:296-297`) and virtual-stack encoding (`:317-318`) are
        transcribed.
        """
        if path is None:                                           # :287
            path = self.get_path("TIFF/ZIP", ".zip")
            if path is None:                                       # a cancel: ij1's own
                return False
        self.setup_fft_save(path)                                  # :296-297
        imp, fi = self.imp, self.fi
        if not path.endswith(".zip"):                              # :298-299
            path = path + ".zip"
        name = self.name                                           # :300-301
        if name is None:
            name = imp.title
        if name.endswith(".zip"):                                  # :302-303
            name = name[:-4]
        if not name.endswith(".tif"):                              # :304-305
            name = name + ".tif"
        fi.description = self.get_description_string()             # :306
        fi.info = imp.info if imp.info else None                   # :307
        fi.properties = imp.properties_as_array()                  # :308
        self._save_roi_and_overlay()                               # :313-314
        if imp.planes.is_virtual():                                # :317-318
            has_get_label = hasattr(imp.planes, "get_slice_label")
            fi.slice_labels = tuple(
                (imp.planes.get_slice_label(n) if has_get_label else None)
                or imp.slice_label(n)
                for n in range(1, fi.n_images + 1))
            if fi.n_images > 1:
                self._ensure_virtual_pixels(imp, fi)
        else:
            fi.slice_labels = tuple(imp.slice_label(n)             # :315
                                    for n in range(1, fi.n_images + 1))
        if imp.composite:                                          # :316
            self.save_display_ranges_and_luts(imp, fi)
        try:                                                       # :320-334
            self._encode_zip_to(path, fi, name)
        except OSError as e:
            self._show_error_message("saveAsZip", path, e)
            return False
        self._update_imp(fi, fi_mod.TIFF)                          # :335
        return True                                                # :336

    def save_as_gif(self, path=None) -> bool:
        """FileSaver.saveAsGif, the dialog arm at `:349-355`, path arm at `:359-363`.

        **`okForGif` is not consulted here, and nothing else in 1.54p consults it either.**
        `:339-344` returns false for an RGB image; `saveAsGif()` asks for a path regardless
        and `saveAsGif(path)` hands the image straight to `ij.plugin.GifWriter`. Measured:
        an RGB image saves as a GIF and the static that says it should not is inert on this
        row. The static is transcribed anyway, as `ok_for_gif` below — it is public API and
        a caller may ask it — and the reference grades both, which is how the disagreement
        between them became a cell rather than a reading.

        `:361` is `IJ.runPlugIn(imp, "ij.plugin.GifWriter", path)` and `:363` is
        `return true` **whatever the writer did** — `GifWriter.save` has an `error` field
        and this arm reads neither it nor the plugin's return. So a GIF that failed to write
        is reported as a success here, which is `saveAsPng`'s shape too
        ([#572](https://github.com/aseeber/PyFiji/issues/572)).

        `updateImp(fi, FileInfo.GIF_OR_JPG)` at `:362` is what renames the window to the
        file's name and clears `changes` — `command-effects.tsv:71`'s `img.title`, `img.chg`
        and `img.fi` terms are all that one call.
        """
        if path is None:                                           # :350
            path = self.get_path("GIF", ".gif")
            if path is None:                                       # a cancel: ij1's own
                return False
        gif_writer.GifWriter().run_plugin(path, self.imp)          # :361
        self._update_imp(self.fi, fi_mod.GIF_OR_JPG)               # :362
        return True                                                # :363

    def save_as_jpeg(self, path=None) -> bool:
        """FileSaver.saveAsJpeg, the dialog arm at `:375-382`, path arm at `:388-392`.

        **The one arm of the eleven whose dialog argument is not a literal.** `:376` is
        `String type = "JPEG ("+getJpegQuality()+")"`, so the chooser is titled with a
        preference — `prefs.JPEG`, `FileSaver.java:24`'s static block — and a file holding
        `jpeg=40` renames a window. That is the whole of what the setting does on this
        arm: the quality itself is spent by `JpegWriter.save` at `:389`.

        **The one arm of the eleven whose `updateImp` is conditional**, and it is the whole
        of `command-effects.tsv:72`'s asymmetry. `:390` is

            if (err==null && !(imp.getType()==ImagePlus.GRAY16 || imp.getType()==GRAY32))

        so the 8-bit specimen's window is renamed to `o.tif` and its `changes` flag cleared
        while the 16-bit specimen's is not — same row, same click, two different `after`
        cells, and nothing about the JPEG says which. The `err==null` conjunct is the error
        string `JpegWriter.saveAsJpeg` returns, which is `None` on every path that does not
        throw; see that method for why the throwing path is a raise here.

        Built by [#628](https://github.com/aseeber/PyFiji/issues/628).
        """
        if path is None:                                           # :376-377
            path = self.get_path(f"JPEG ({get_jpeg_quality()})", ".jpg")
            if path is None:                                       # a cancel: ij1's own
                return False
        err = jpeg_writer.save(self.imp, path, get_jpeg_quality())  # :389
        if err is None and self.imp.image_type not in (GRAY16, GRAY32):   # :390
            self._update_imp(self.fi, fi_mod.GIF_OR_JPG)            # :391
        return True                                                 # :392

    def save_as_bmp(self, path=None) -> bool:
        """FileSaver.saveAsBmp, the dialog arm at `:397-403`, path arm at `:406-410`.

        **Built by [#494](https://github.com/aseeber/PyFiji/issues/494)**, and the path arm is
        three statements: run the plugin, `updateImp`, `return true`. The `true` is
        unconditional — `IJ.runPlugIn` returns the plugin and nobody reads it — so a
        `BMP_Writer` that caught its own `IOException` and returned silently is reported to
        the caller as a success. That is ij1's and it is why `bmp_writer.run` does not catch.
        """
        if path is None:                                           # :398
            path = self.get_path("BMP", ".bmp")
            if path is None:                                       # a cancel: ij1's own
                return False
        bmp_writer.run(self.imp, path)                             # :407
        self._update_imp(self.fi, fi_mod.BMP)                      # :408
        return True                                                # :409

    def save_as_pgm(self, path=None) -> bool:
        """FileSaver.saveAsPgm, the dialog arm at `:417-424`, path arm at `:429-433`.

        **The one arm whose *extension* is computed**, `:418`:

            String extension = imp.getBitDepth()==24?".pnm":".pgm";

        so a 24-bit image reaches a chooser defaulting to `.pnm` and everything else to
        `.pgm` — the file format's own split between a portable *pixmap* and a portable
        *graymap*, decided one statement before the dialog and by the image. The dialog's
        **type** string is `PGM` either way, which is `:419`: the title says graymap for a
        colour image whose default name says pixmap.

        **Built by [#494](https://github.com/aseeber/PyFiji/issues/494)**, and the row it
        opens is the only one of the six that changes the image it saved: `PNM_Writer`'s
        16-bit arm resets the display range — see `ij1/pnm_writer.py`.
        """
        if path is None:                                           # :418-419
            extension = ".pnm" if self.imp.bit_depth() == 24 else ".pgm"
            path = self.get_path("PGM", extension)
            if path is None:                                       # a cancel: ij1's own
                return False
        pnm_writer.run(self.imp, path)                              # :430
        self._update_imp(self.fi, fi_mod.PGM)                       # :431
        return True                                                 # :432

    def save_as_png(self, path=None) -> bool:
        """FileSaver.saveAsPng, the dialog arm at `:437-443`, path arm at `:446-450`.

        **Built by [#572](https://github.com/aseeber/PyFiji/issues/572)**, and the path arm
        is `save_as_bmp`'s three statements with the same unconditional `true`: nobody reads
        what `IJ.runPlugIn` returns, so a `PNG_Writer` that swallowed its own `IOException`
        would be reported to the caller as a success. That is ij1's, and it is why
        `png_writer.run` does not catch.

        The encoder is `ij1/png_image_writer.py`, a stand-in for
        `com.sun.imageio.plugins.png` and the second of its kind after
        `zip_output_stream` — the first arm of this class whose bytes are a **JDK's** and not
        ij1's. `FileInfo.IMAGEIO` at `:448` is the file type it records, and it is shared
        with `saveAsJpeg`, which still refuses.
        """
        if path is None:                                           # :438
            path = self.get_path("PNG", ".png")
            if path is None:                                       # a cancel: ij1's own
                return False
        png_writer.run(self.imp, path)                             # :447
        self._update_imp(self.fi, fi_mod.IMAGEIO)                  # :448
        return True                                                # :449

    def save_as_fits(self, path=None) -> bool:
        """FileSaver.saveAsFits, the dialog arm at `:454-461`, path arm at `:464-469`.

        **The first of the two rows that answer before they ask**, and it is the whole
        reason this ticket could measure anything at all: `:455` is
        `if (!okForFits(imp)) return false;` — *before* `getPath` — and `okForFits`
        (`:471-477`) puts *Grayscale image required* through `IJ.error` for a 24-bit
        image. So `File ▸ Save As ▸ FITS...` on an RGB image is a complete ij1 answer with
        no chooser in it, and PyFiji gives the same one.

        The guard is duplicated on the path arm (`:465`), so a caller passing a path gets
        the same refusal before the writer is named. Transcribed as ij1 writes it, twice.

        **Built by [#494](https://github.com/aseeber/PyFiji/issues/494)**, and building it
        made the duplicated guard matter: `FITS_Writer:32-35` refuses 24-bit a **third** time,
        under the title `ImageJ` rather than `FITS Writer`, and that third refusal is now
        statically unreachable from this method rather than merely undescribed.
        """
        if not ok_for_fits(self.imp):                              # :455, :465
            return False
        if path is None:                                           # :456
            path = self.get_path("FITS", ".fits")
            if path is None:                                       # a cancel: ij1's own
                return False
        fits_writer.FitsWriter().run(self.imp, path)               # :466
        self._update_imp(self.fi, fi_mod.FITS)                     # :467
        return True                                                # :468

    def save_as_raw(self, path=None) -> bool:
        """FileSaver.saveAsRaw, the dialog arm at `:481-489`, path arm at `:492-525`.

        The dispatch is **after** the chooser (`:485-488`), which is the shape
        `save_as_tiff` has in the other order: there `saveAsTiff(path)` re-asks
        `fi.nImages>1` at `:99`, here `saveAsRawStack(path)` re-asks `fi.nImages==1` at
        `:529` and logs *This is not a stack* rather than erroring. The fork is kept here
        so that a runner which later supplies a dialog gets a tested branch, and it turns
        on `imp.getStackSize()` where `saveAsTiff()`'s turns on `fi.nImages` — two readings
        of the same quantity through two objects.

        **Built by [#494](https://github.com/aseeber/PyFiji/issues/494)**, which is why this
        method and `save_as_raw_stack` below are now two arms of one door rather than two
        refusals with one sentence: `saveAsRaw(path)` at `:492-525` is the single-image half
        and is reachable directly, with `fi.nImages = 1` as its **first statement** — so a
        caller who hands a stack to this arm gets ij1's own `ClassCastException`, measured as
        `docs/wayfinder/plain-writers-reference.tsv`'s `raw_st8_le` and left as it is.
        """
        if path is None:                                           # :482
            path = self.get_path("Raw", ".raw")
            if path is None:                                       # a cancel: ij1's own
                return False
            if self.imp.stack_size() != 1:                         # :485-488
                return self.save_as_raw_stack(path)
        return self._write_raw(path, stack=False)                  # :492-525

    def save_as_text(self, path=None) -> bool:
        """FileSaver.saveAsText, the dialog arm at `:576-581`, path arm at `:584-607`.

        **The extension is `.csv` and the method is named for tab-delimited text**
        (`:577`), which is not a contradiction but a fork one level down: the path arm
        sets a comma delimiter only `if (path.endsWith(".csv")||path.endsWith(".CSV"))`
        (`:592-593`), so the default name the chooser offers is what decides the
        separator. `File ▸ Save As ▸ Text Image...` therefore writes CSV unless the user
        renames the file in the dialog PyFiji does not have. **The dialog is here now**, so
        the sentence above is about the default rather than about an absence.

        **Built by [#494](https://github.com/aseeber/PyFiji/issues/494)**, and it is one of
        the two of the six with **no `updateImp` call at all** (`saveAsLut` is the other), so
        `Text Image...` leaves `imp.changes` true where `Raw Data...`, `PGM...`, `BMP...` and
        `FITS...` clear it. Measured over all 62 cases of
        `docs/wayfinder/plain-writers-reference.tsv`'s `changes` column: a saved image that
        still says it is unsaved, on two rows of one submenu.

        `Analyzer.getPrecision()` and the `SCIENTIFIC_NOTATION` bit are read **here** and
        negated into one argument (`:588-592`), so the encoder never learns that scientific
        notation was asked for — it learns a negative precision, which is `IJ.d2s`' own
        signal (`IJ.java:1007`).
        """
        if path is None:                                           # :577
            path = self.get_path("Text", ".csv")
            if path is None:                                       # a cancel: ij1's own
                return False
        cal = self.imp.calibration                                 # :587
        precision = analyzer.get_precision()                       # :588
        measurements = analyzer.get_measurements()                 # :589
        if measurements & SCIENTIFIC_NOTATION:                     # :590-592
            precision = -precision
        encoder = text_encoder.TextEncoder(self.imp.processor(), cal, precision)   # :593
        if path.endswith(".csv") or path.endswith(".CSV"):         # :594
            encoder.set_delimiter(",")                             # :595
        with open(path, "wb", buffering=DEFAULT_BUFFER_SIZE) as out:   # :596
            encoder.write(out)                                     # :597
        return True                                                # :606

    def save_as_lut(self, path=None) -> bool:
        """FileSaver.saveAsLut, the dialog arm at `:611-620`, path arm at `:623-663`.

        **The second of the two rows that answer before they ask.** `:612-615` is
        `imp.getType()==ImagePlus.COLOR_RGB` into `error("RGB Images do not have a LUT.")`
        and `false`, and it is checked through a **different door** from `save_as_fits`'
        guard: this one goes through the private `error` helper (`:710-712`), which titles
        the dialog `FileSaver`, where `okForFits` calls `IJ.error` itself with the title
        `FITS Writer`. Two rows of one submenu refusing the same image for the same reason
        under two different window titles, measured in `writer-reference.tsv`'s `guard`
        group.

        The path arm repeats the test twice more, on `getMapSize()` rather than on the
        type (`:626-633`) — 0 entries is the RGB case again and fewer than 256 is a LUT
        ij1 will not write — and both are behind the chooser.

        **Built by [#494](https://github.com/aseeber/PyFiji/issues/494)**, and the path arm's
        two tests are not the dialog arm's one repeated: `getMapSize()==0` is the RGB case
        again *by a different route* — `ImagePlus.createLut` over a `DirectColorModel`, which
        `lut.create_lut` returns `None` for — and `mapSize<256` is a palette ij1 will not
        write at all. The second has no caller in this tree, because nothing here produces a
        sub-256 map through a menu, and it is transcribed because `LutLoader` can
        (`ij1/lut_viewer.py`'s docstring names the same gap from the other side).

        The `FileInfo` it builds is a **fresh** one (`:643-646`), not `self.fi`: 768 by 1,
        `GRAY8` by default, `intelByteOrder` false by default — so the 768 bytes go through
        `ImageWriter`'s 8-bit arm, in R-then-G-then-B blocks, and the one preference that
        could have reordered them is not consulted.
        """
        if self.imp.image_type == COLOR_RGB:                       # :612
            self._error("RGB Images do not have a LUT.")           # :613
            return False                                           # :614
        if path is None:                                           # :616
            path = self.get_path("LUT", ".lut")
            if path is None:                                       # a cancel: ij1's own
                return False
        table = lut_mod.create_lut(self.imp)                       # :624
        size = lut_mod.map_size(table)                             # :625
        if size == 0:                                              # :626-629
            self._error("RGB Images do not have a LUT.")
            return False
        if size < 256:                                             # :630-633
            self._error("Cannot save LUTs with less than 256 entries.")
            return False
        entries = lut_mod.palette_bytes(table)                     # :634-636
        pixels = np.concatenate([entries[:256, 0], entries[:256, 1],
                                 entries[:256, 2]])                # :637-642
        lut_fi = fi_mod.FileInfo(width=768, height=1,              # :643-646
                                 pixels=pixels.reshape(1, 768))
        with open(path, "wb") as out:                              # :651
            image_writer.write(out, lut_fi)                        # :650-652
        return True                                                # :662

    def save_as_raw_stack(self, path) -> bool:
        """FileSaver.saveAsRawStack, FileSaver.java:528-572 — **the arm with no dialog**.

        The only one of the twelve with a single overload, so it is the one method a click
        cannot reach: `saveAsRaw()`'s fork (`:485-488`) is its only caller in ij1 and it
        always has a path by then. Handed a single image it writes nothing, logs *This is not
        a stack* and returns false — `IJ.log`, not `IJ.error`, so nothing pops up and the
        caller's `false` is the whole signal. `docs/wayfinder/plain-writers-reference.tsv`'s
        `rawst_g8_le` is that cell: no file at all, and one line in the log.

        The virtual-stack block at `:535-539` is transcribed and **reachable as of**
        [#581](https://github.com/aseeber/PyFiji/issues/581), which built `ij1/virtual_stack.py`. It used to be statically
        false and the reason given was *"PyFiji has no `VirtualStack` subclass"*; what makes
        it live now is that the predicate moved — the question is asked of
        `imp.planes.is_virtual()` rather than of `image_stack.stack_of(imp)`, because
        `stack_of` builds a *resident* `Stack` view and would answer ij1's base-class
        `false` for an image whose planes are on disk.

        So a `File ▸ Save As ▸ Raw Data...` on a TIFF virtual stack now reaches
        `image_writer.write`'s `fi.virtual_stack` refusal, which is the named absence this
        line was always described as the door to.
        """
        if self.fi.n_images == 1:                                  # :529
            IJ.log("This is not a stack")                          # :530
            return False
        virtual = self.imp.stack_size() > 1 and self.imp.planes.is_virtual()     # :535
        if virtual:                                                # :536-539
            self.fi.virtual_stack = self.imp.planes
            if self.imp.get_property("AnalyzeFormat") is not None:  # :538
                self.fi.file_name = "FlipTheseImages"
        return self._write_raw(path, stack=True)                   # :541-571

    def _write_raw(self, path, stack: bool) -> bool:
        """`saveAsRaw:492-525` and `saveAsRawStack:541-571`, which are the same five statements.

        Both set `intelByteOrder` from the preference, shift a signed-16-bit image down by
        32768, hand the `FileInfo` to `ImageWriter`, shift it back and `updateImp(fi, RAW)`.
        The single-image arm additionally pins `fi.nImages = 1` **before** anything else
        (`:493`), which is what makes it throw rather than truncate when it is handed a stack.

        **ij1 shifts the image's own `short[]` and shifts it back afterwards** (`:504-505`,
        `:520-521`), and the restore is *below* the `catch` that returns false — so an
        `IOException` on a signed-16-bit raw save leaves the open image's pixels 32768 lower
        than they were. PyFiji shifts a copy on the way to the stream, so the bytes are ij1's
        and that bug is not: a transcription that reproduced it would be corrupting a user's
        image on a full disk. Named here, and in `docs/wayfinder/plain-writers-rows.md`, as
        the one divergence this pair carries.

        `Calibration.isSigned16Bit` is the test (`:500`), not the bit depth: a plain 16-bit
        image writes its samples unshifted and one carrying ij1's `-32768, 1.0` pair writes
        them shifted, which `raw_g16_le` and `raw_g16sig_le` are the same 70 bytes of.
        """
        if not stack:
            self.fi.n_images = 1                                   # :493
        self.fi.intel_byte_order = prefs.bit(prefs.INTEL_BYTE_ORDER_BIT)   # :494, :531
        signed16 = self.imp.calibration.is_signed_16bit()          # :500, :542
        pixels = self.fi.pixels
        if signed16 and self.fi.virtual_stack is None:             # :501, :543
            if stack:                                              # :546-550
                shifted = [(np.asarray(p, dtype=np.uint16) - 32768) & 0xFFFF
                           for p in pixels]
            else:                                                  # :502-505
                shifted = (np.asarray(pixels, dtype=np.uint16) - 32768) & 0xFFFF
            self.fi.pixels = shifted
        try:
            with open(path, "wb", buffering=DEFAULT_BUFFER_SIZE) as out:   # :508, :553
                image_writer.write(out, self.fi)                   # :509, :554
        finally:
            self.fi.pixels = pixels                                # :519-522, :563-568
        self._update_imp(self.fi, fi_mod.RAW)                      # :523, :570
        return True                                                # :524, :571

    # -- refusals ----------------------------------------------------------
    def _refuse_format(self, method) -> bool:
        """The path arm of one of the ten, refused by the class it needs.

        `Converter`'s pattern, and the reason it is a call rather than ten generated
        methods since [#449](https://github.com/aseeber/PyFiji/issues/449): each of the ten
        now has a **dialog** arm that is transcribed, so the refusal had to move from being
        the whole method to being its last statement. A caller who passes a path still gets
        the writer's name; a caller who passes none gets `get_path`'s, because that is the
        one a click reaches first.
        """
        ij_name, lines, needs = _OTHER_FORMATS[method]
        raise NotTranscribed(
            f"FileSaver.{ij_name} (FileSaver.java{lines}) needs {needs}. #89 built the "
            "TIFF arm alone, which is the one File ▸ Save As ▸ Tiff... and "
            "smFRETanalyzer's twelve call sites reach")

    def _error(self, msg) -> None:
        """FileSaver.error, FileSaver.java:710-712 — `IJ.error("FileSaver", msg)`.

        A private one-liner and it is worth its own method for the title: the class has two
        ways to put a message on screen and they disagree about who is speaking.
        `showErrorMessage` titles itself `FileSaver.<method>`, this one bare `FileSaver`,
        and `okForFits` bypasses both to say `FITS Writer`.
        """
        IJ.error("FileSaver", msg)                                 # :711

    def get_path(self, kind, extension):
        """FileSaver.getPath, FileSaver.java:71-81 — **built** by #482, and it writes two fields.

            name = imp.getTitle();
            SaveDialog sd = new SaveDialog("Save as "+type, name, extension);
            name = sd.getFileName();
            if (name==null) return null;
            directory = sd.getDirectory();
            imp.startTiming();
            return directory+name;

        Refused by name from #89 to
        [#482](https://github.com/aseeber/PyFiji/issues/482), which built
        `ij1/save_dialog.py`. Three things the transcription makes visible that the refusal's
        one sentence did not:

          * **`name` and `directory` here are the `FileSaver`'s own fields** (`:29-30`), not
            locals, and they are what `_update_imp` (`:676-699`) later writes into the
            image's `FileInfo`. So a chooser is what makes `File ▸ Save As ▸ Tiff...` rename
            the window: the row's committed cell moves `img.title`, `img.fi` and `titles` for
            that reason and not because the encoder touched them.
          * **The dialog's title is `"Save as "+type`** — `Save as Tiff`, not the static
            `SaveDialog.getPath`'s literal `"Save As"`. `SaveDialog.isMacro` looks the title
            up as a macro key *first* (`SaveDialog.java:61`) and trims it at the first space,
            so the two entry points differ on screen and are **one key**, `save`, to a macro.
            `tests/test_save_dialog.py` asserts that over all seven titles in the tree; this
            bullet claimed the opposite until the test asked.
          * **`imp.startTiming()` at `:79`** is on the success path only, which is why a
            cancelled save leaves the previous command's elapsed time in place. Not
            transcribed: PyFiji has no `ImagePlus.startTiming`, and the substitution
            `binner.py:288` and `convolver.py:361` both made — a `time.monotonic()` local —
            has nothing to be local to here, because the only reader is an `IJ.showTime` in a
            *later* method of a class that does not call one.
        """
        name = self.imp.title                                      # :72
        sd = SaveDialog(f"Save as {kind}", name, extension)        # :73
        self.name = sd.get_file_name()                             # :74
        if self.name is None:                                      # :75
            return None                                            # :76
        self.directory = sd.get_directory()                        # :77
        # `:79`, `imp.startTiming()`. Named in the docstring above.
        return self.directory + self.name                          # :80

    def _save_roi_and_overlay(self) -> None:
        """`fi.roi` and `fi.overlay`, FileSaver.java:117-118 — `ij.io.RoiEncoder`.

        **This method used to be `_refuse_roi_and_overlay`**, and the sentence it raised
        was right for as long as PyFiji had #60's decoder and no encoder: a TIFF written
        without its selection looks like a success and is missing something the format
        carries. [#123](https://github.com/aseeber/PyFiji/issues/123) built
        `ij1/roi_encoder.py` and the refusal is now unnecessary rather than softened —
        the two arms below are ij1's own two lines, and what a `Roi` PyFiji cannot
        serialise gets is `roi_encoder`'s refusal, raised from the arm that names it.

        `getOverlay` (`:152-177`) has five early returns before it reaches
        `RoiEncoder.saveAsByteArray`, and PyFiji satisfies four of them by construction:
        no `hideOverlay` flag, no `ImageCanvas.getShowAllList`, no `Orthogonal_Views` and
        no cursor ROIs. The fifth is `overlay.size()==0` and is transcribed, because it
        decides whether the tag exists at all.

        NOT TRANSCRIBED: `roi.setPrototypeOverlay(overlay)` on the first ROI (`:172-173`),
        which hands ij1's encoder the label-drawing flags. PyFiji models no prototype
        overlay and `roi_encoder._save_overlay_options` writes those five bits clear —
        which is what ij1 writes for the default `Overlay` the reference measures.
        """
        imp, fi = self.imp, self.fi
        fi.roi = roi_encoder.save_as_byte_array(imp.roi)            # :117
        fi.overlay = self.get_overlay(imp)                          # :118

    @staticmethod
    def get_overlay(imp):
        """`FileSaver.getOverlay`, `:152-177` — the four early returns and the loop.

        Returns a tuple of blobs or `None`, and `None` is load-bearing: `TiffEncoder`
        writes no overlay tag for it, where an empty tuple would write an empty one.
        `overlay.size()==0` (`:163-164`) is the reachable early return and the other
        four are unreachable here, each for a reason `_save_roi_and_overlay` names.
        """
        overlay = imp.overlay
        if not overlay:                                             # :156-164
            return None
        return tuple(roi_encoder.save_as_byte_array(roi) for roi in overlay)

    def setup_fft_save(self, path: str | None = None) -> None:
        """FileSaver.setupFFTSave, FileSaver.java:137-150 — unwrap FHT for saving.

        When ``path`` is provided, checks ``"FFT of " in path`` (matching the guards at
        ``:101-102`` and ``:296-297``); when omitted, runs unconditionally as ij1's private
        method does. Rebuilds ``self.imp`` and ``self.fi`` from ``imp.get_property("FHT")``
        (or ``imp.fht``).
        """
        from pyfiji.ij1 import fht as fht_mod, image_plus, lut as lut_mod

        if path is not None and "FFT of " not in path:              # :101, :296
            return
        obj = self.imp.get_property("FHT")                          # :138
        if obj is None:
            obj = getattr(self.imp, "fht", None)
        if obj is None:                                             # :139
            return
        fht = obj if isinstance(obj, fht_mod.FHT) else None         # :140
        if fht is None:                                             # :141
            return
        imp2 = image_plus.ImagePlus.from_array(                     # :144
            self.imp.title, fht.plane.pixels,
            image_type=fht.plane.image_type)
        if fht.original_color_model is not None and fht.original_bit_depth != 24:  # :142-143
            cm = fht.original_color_model
            imp2.color_model = (cm if isinstance(cm, lut_mod.Lut)
                                else lut_mod.Lut(cm))
        imp2.set_property("Info", self.imp.get_property("Info"))    # :145
        imp2.set_properties(self.imp.properties_as_array())         # :146
        imp2.set_calibration(self.imp.calibration)                  # :147
        self.imp = imp2                                             # :148
        self.fi = self.imp.get_file_info()                          # :149

    @staticmethod
    def _virtual_slice_labels(imp, fi):
        """FileSaver.java:197-207 — virtual slice labels, stopping if slice 1 is null."""
        labels = None                                               # :197
        n_slices = fi.n_images                                      # :198
        has_get_label = hasattr(imp.planes, "get_slice_label")
        for i in range(1, n_slices + 1):                            # :199
            label = (imp.planes.get_slice_label(i)
                     if has_get_label else imp.slice_label(i))      # :200
            if i == 1 and label is None:                            # :201-202
                break
            if labels is None:                                      # :203-204
                labels = [None] * n_slices
            labels[i - 1] = label                                   # :205
        return tuple(labels) if labels is not None else None        # :207

    @staticmethod
    def _ensure_virtual_pixels(imp, fi) -> None:
        """Populate ``fi.pixels`` via ``get_processor(i)`` / ``plane`` for TiffEncoder."""
        if fi.pixels is not None:
            return
        if hasattr(imp.planes, "get_processor"):
            fi.pixels = [imp.planes.get_processor(i).pixels
                         for i in range(1, fi.n_images + 1)]
        else:
            fi.pixels = [imp.plane(*imp.position_from_index(i))
                         for i in range(1, fi.n_images + 1)]

    # -- plumbing ----------------------------------------------------------
    def _encode_to(self, path, fi) -> None:
        """`:120-132` and `:214-226` — the same six lines twice in ij1.

            TiffEncoder file = new TiffEncoder(fi);
            out = new DataOutputStream(new BufferedOutputStream(new FileOutputStream(path),bsize));
            file.write(out); out.close();

        **The encoder is constructed before the file is opened**, which is why a
        `FileInfo` the encoder rejects leaves no file behind at all. Transcribed in that
        order for the same reason: the reference's dispatch rows distinguish "no file" from
        "an empty file".

        And the bytes are **streamed** rather than assembled and then written. A first
        version built the whole file in a `BytesIO` so that a mid-encode failure left
        nothing behind — which doubles the memory for a multi-gigabyte stack and is not
        ij1's behaviour either: ij1 opens the stream first and a throw inside `write`
        leaves a partial file, caught by the `IOException` handler above this call.
        `buffering` is ij1's `bsize` (`FileSaver.java:22`).
        """
        encoder = tiff_encoder.TiffEncoder(fi)
        with open(path, "wb", buffering=DEFAULT_BUFFER_SIZE) as out:
            encoder.write(out)

    def _encode_zip_to(self, path, fi, name) -> None:
        """`:320-334` — `_encode_to` with one stream between the encoder and the file.

            ZipOutputStream zos = new ZipOutputStream(new FileOutputStream(path));
            out = new DataOutputStream(new BufferedOutputStream(zos,bsize));
            zos.putNextEntry(new ZipEntry(name));
            TiffEncoder te = new TiffEncoder(fi);
            te.write(out);
            out.close();

        **ij1 constructs the stream and opens the entry *before* the encoder**, where the two
        TIFF arms construct the encoder first — so a `FileInfo` the encoder rejects leaves a
        zip behind here and no file at all there. Kept in ij1's order for that reason: it is
        a difference a reader can see on disk.

        `out.close()` is the statement that writes the central directory, through
        `ZipOutputStream.close`. A zip whose close did not run is a file every reader
        rejects, so the `with` is belt-and-braces over an explicit close rather than a
        substitute for it — and `close` is idempotent on both sides.
        """
        with open(path, "wb", buffering=DEFAULT_BUFFER_SIZE) as raw:   # :321
            zos = zip_output_stream.ZipOutputStream(raw)
            zos.put_next_entry(zip_output_stream.ZipEntry(name))        # :323
            tiff_encoder.TiffEncoder(fi).write(zos)                     # :324-325
            zos.close()                                                 # :326

    def _update_imp(self, fi, file_format) -> None:
        """FileSaver.updateImp, FileSaver.java:676-699.

        `imp.changes = false` **unconditionally**, then everything else only
        `if (name!=null)` — and `name` is null on both path arms, so through those doors
        this method's whole effect is to clear the changes flag. That is why the
        reference's `fi_off` column reads the encoder's offset rather than 0: nothing here
        resets it.

        The `if (name!=null)` block is what the dialog arm and `updateImagePlus` reach: it
        renames the image to the file, records the format, carries `openNextName`/`Dir`
        across from the original `FileInfo`, nulls the description and sets
        `imageSaved`. Transcribed because `updateImagePlus` (`:665-674`) is public and
        `IJ.saveAs` calls it, so the block is reachable without a dialog.
        """
        imp = self.imp
        imp.changes = False                                        # :677
        if self.name is None:                                      # :678
            return
        fi.file_format = file_format                               # :679
        ofi = imp.original_file_info()                             # :680
        if ofi is not None:                                        # :681-689
            if ofi.open_next_name is None:
                fi.open_next_name = ofi.file_name
                fi.open_next_dir = ofi.directory
            else:
                fi.open_next_name = ofi.open_next_name
                fi.open_next_dir = ofi.open_next_dir
        fi.file_name = self.name                                   # :690
        fi.directory = self.directory                               # :691
        fi.description = None                                      # :694
        imp.set_title(self.name)                                   # :695
        fi.image_saved = True                                      # :696
        imp.file_info = fi                                         # :697

    def update_image_plus(self, path, file_format) -> None:
        """FileSaver.updateImagePlus, FileSaver.java:665-674.

        Splits a path into the two fields the dialog would have set and then runs
        `updateImp`. `File.separator` is appended to the parent, which on Windows is a
        backslash — so the stored `directory` matches what `OpenDialog` produces and
        `FileInfo.file_path` round-trips.
        """
        if self.imp is None or self.fi is None:                    # :666-667
            return
        if self.name is None and path is not None:                 # :668-672
            self.directory = os.path.dirname(path) + os.sep
            self.name = os.path.basename(path)
        self._update_imp(self.fi, file_format)                     # :673

    def _show_error_message(self, title, path, error) -> None:
        """FileSaver.showErrorMessage, FileSaver.java:701-708.

        The message is truncated to 100 characters *before* the surrounding text, so a
        long OS error loses its tail and keeps the path. And it ends with
        `IJ.showProgress(1.0)`, which is what clears a bar a partial write left moving.
        """
        msg = str(error)
        if len(msg) > 100:                                         # :703-704
            msg = msg[:100]
        msg = f'File saving error (IOException):\n   "{msg}"'      # :705
        IJ.error(f"FileSaver.{title}", f"{msg} \n   {path}")       # :706
        IJ.show_progress(1.0)                                      # :707

    # -- the ten formats that are not built --------------------------------
    def save(self) -> bool:
        """FileSaver.save, FileSaver.java:42-69 — `File ▸ Save`, and **both gaps are gone**.

        Until [#482](https://github.com/aseeber/PyFiji/issues/482) this named a
        `GenericDialog` overwrite prompt (`:54-59`) and `ij.io.SaveDialog` beyond it. The
        chooser is built, so the reading is now narrower and stranger: `:68`'s else and
        `:65`'s single-image resave are both `saveAsTiff`, which runs, and what is left is

          * ~~**`:55`'s message**, a **two-line** string, which `GenericDialog.java:794-795`
            gives an `ij.gui.MultiLineLabel`~~ — **struck by
            [#507](https://github.com/aseeber/PyFiji/issues/507)**, which is not about the
            widget at all: `:53` is `if (!IJ.isMacro())`, `IJ.isMacro()` is
            `macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`), and
            `IJ.run` sets `macroRunning` around itself (`:324-327`). `command_effects.js`
            drives every row through `IJ.run`, so **the whole block is skipped on the only
            arm anything here has measured** — the 6 ms and 14 ms of
            `command-effects.tsv:69` are a save with no dialog in it. The message is still
            a `MultiLineLabel` and a click on an *interactive* session still meets it; the
            refusal was describing a door the evidence never opened.
          * **`:63`'s `IJ.saveAs(imp, "tif", path)`**, which every image with more than one
            slice takes instead of `:65` — a dispatcher this port has no line of, five
            statements past a chooser that now works. **This is the whole of the sentence
            now**, and `ij1/commands.py`'s `NOT_TRANSCRIBED["save"]` carries the reading:
            sixteen arms, thirteen of which re-enter the command table, and the one this row
            takes lands on `IJ.saveAsTiff` whose own body is `save_as_tiff_stack` and
            `update_image_plus` right here.

        [#517](https://github.com/aseeber/PyFiji/issues/517) built the dispatcher, so the
        method runs whole. **`validName` is four reads and every one of them matters**:
        the title has to still equal the original `FileInfo`'s file name (a `Save` after a
        rename is a `Save As`), the format has to be TIFF (a resave never re-encodes a JPEG
        as a JPEG), the directory has to be non-empty, and the `url` has to be empty — an
        image fetched over HTTP has a `FileInfo` with a plausible directory and nowhere to
        write back to.

        **`f==null || !f.exists()` at `:50-51` is the one arm that looks redundant and is
        not.** The `FileInfo` can name a file that was deleted between the open and the
        save, and then this falls to `saveAsTiff()` — the *dialog* arm — rather than
        silently recreating a file the user may have meant to be gone.

        The overwrite prompt at `:53-59` is transcribed with its `if (!IJ.isMacro())` guard
        intact, which is [#507](https://github.com/aseeber/PyFiji/issues/507)'s reading:
        `IJ.isMacro()` is `macroRunning || Interpreter.getInstance()!=null`
        (`IJ.java:440-442`) and `executer.run` sets `macroRunning` around itself, so every
        driven row skips it and a click on an interactive session meets it. The block is
        where the gap now is, and it is a `GenericDialog` with a two-line message — an
        `ij.gui.MultiLineLabel`, refused in `generic_dialog.layout` — so the clicked arm
        still raises and the macro arm does not. That is the same split
        `ij1/avi_reader.py` carries, and `:53` is the line that decides it.
        """
        from pyfiji.ij1.generic_dialog import GenericDialog

        ofi = None
        if self.imp is not None:                                   # :44
            ofi = self.imp.original_file_info()
        valid_name = ofi is not None and self.imp.title == ofi.file_name   # :45
        if (valid_name and ofi.file_format == fi_mod.TIFF          # :46
                and ofi.directory is not None and ofi.directory != ""
                and (ofi.url is None or ofi.url == "")):
            self.name = self.imp.title                             # :47
            self.directory = ofi.directory                         # :48
            path = self.directory + self.name                      # :49
            if not os.path.exists(path):                           # :50-52
                return self.save_as_tiff()
            if not IJ.is_macro():                                  # :53
                gd = GenericDialog("Save as TIFF")                 # :54
                gd.add_message(f'"{ofi.file_name}" already exists.\n'
                               "Do you want to replace it?")       # :55
                gd.ok_label = "Replace"                            # :56
                gd.show_dialog()                                   # :57
                if gd.was_canceled():                              # :58
                    return False                                   # :59
            IJ.show_status("Saving " + path)                       # :61
            if self.imp.stack_size() > 1:                          # :62
                IJ.save_as(self.imp, "tif", path)                  # :63
                return True                                        # :64
            else:
                return self.save_as_tiff(path)                     # :66
        else:
            return self.save_as_tiff()                             # :68


#: The `FileSaver` methods that write a format PyFiji does not encode, each with the ij1
#: line and the class that would have to arrive, so that a caller gets a refusal naming its
#: own format rather than an `AttributeError` — `Converter`'s pattern for its eight
#: untranscribed types.
#:
#: **Every entry here is now a *path* arm, and that is [#449](
#: https://github.com/aseeber/PyFiji/issues/449)'s whole correction.** Until that ticket
#: these twelve names were generated straight onto the class, so `save_as_gif()` with no
#: path raised *needs ij.plugin.GifWriter* — naming a gap the click never reaches, because
#: `saveAsGif()` is `getPath` first (`FileSaver.java:350`) and the writer is one statement
#: past a chooser PyFiji does not have. Ten of the twelve are now reached through a
#: transcribed dialog arm and `FileSaver._refuse_format`; the two below that keep their
#: generated method are the two with no dialog arm at all.
#:
#: **The spans narrowed with the move**: each was the whole overload pair and is now the
#: path arm alone, because a citation naming `saveAsGif` and spanning `:349-363` points
#: into two different methods of that name. The dialog arm's own span is in the docstring
#: of the method that transcribes it.
#:
#: **Twelve fell to four with [#494](https://github.com/aseeber/PyFiji/issues/494)**, which
#: built the six whose output is plain bytes — `saveAsRaw`, `saveAsRawStack`, `saveAsLut`,
#: `saveAsText`, `saveAsBmp`, `saveAsPgm` and `saveAsFits`, seven methods over six labels.
#: What was left was called *the four with a compression codec in the way*, and
#: [#517](https://github.com/aseeber/PyFiji/issues/517) measured that description and found
#: it wrong about three of the four.
#:
#: **Three of these rows never reach a codec, because every arm of all three writers
#: flattens first.** `PNG_Writer.java:59-60` takes `ImageIO.write(imp.flatten()…)` when the
#: image has a visible overlay; `JpegWriter.java:49` sets `overlay` from the same test and
#: `:59` is `img = imp.flatten().getImage()`; `GifWriter.java:46-48` flattens on the
#: single-image arm and `:89` flattens *per slice* on the animated one. ADR 0014's fixed
#: precondition carries `ovl=1:4,4,8,8`, so **all three measured cells were taken on a
#: flattening arm**, and `ImagePlus.flatten` (`ImagePlus.java:3211-3243`) is not a codec at
#: all: it builds an `ImageCanvas`, calls `ic2.paint(g)` into a `Graphics2D` over a
#: `TYPE_INT_ARGB` `BufferedImage`, and hands the result back as a `ColorProcessor`. The
#: bytes under these three cells are a *paint* before they are an encoding, which is why
#: the names below changed and why the JDK-encoder question #517 was raised to settle turns
#: out not to be what two of them are waiting on.
#:
#: **`Gif...` keeps a writer's name because its arm is ij1's own code and not the JDK's.**
#: Both committed specimens are stacks (`GifWriter.java:45-46`'s `nSlices==1` is false), so
#: the row takes `AnimatedGifEncoder2` — ij1's own LZW, 1,900 lines of the same file — with
#: `ImageConverter.convertRGBtoIndexedColor(256)` and its median cut between the flatten and
#: the encoder. `javax.imageio` is on the arm the row does *not* take.
#:
#: **`ZIP...` was the only one of the four that was really about the container, and it left
#: this table at [#546](https://github.com/aseeber/PyFiji/issues/546)** — three entries now,
#: four counting `serialize`. `save_as_zip` above is the method; `_ZIP_MEASURED` below is the
#: measurement that stood in for it, kept as the tombstone.
#:
#: **And then `ImagePlus.flatten` was built and the two rows moved one statement on**
#: ([#526](https://github.com/aseeber/PyFiji/issues/526)). #517's reading survives intact —
#: the paint really is in front of the encoding and both measured cells really were taken
#: on a flattening arm — and what it could not say is where the rows stop *after* the paint.
#: They stop in the same place, and it is not two places: `PNG_Writer.java:60` is
#: `ImageIO.write(…, "png", …)` and `JpegWriter.java:62-76` is
#: `ImageIO.getImageWritersByFormatName("jpeg")` plus an `ImageWriteParam`, so one JDK
#: encoder subsystem serves both and the two names below are one name. That is the question
#: #517 was raised to settle arriving at last, one ticket later than it looked.
#:
#: **And `PNG...` left at [#572](https://github.com/aseeber/PyFiji/issues/572), which found
#: that the subsystem was never the difficulty** — two entries now, three counting
#: `serialize`. One JDK encoder subsystem does serve both rows, and the sentence that said so
#: was right and shallow: PNG's writer has four free choices and all four were measurable in
#: one `jjs` round over 115 designed cases, where JPEG's is a DCT and a quantisation table
#: and `:62-76` additionally spends a **quality** on its `ImageWriteParam` — a lossy
#: parameter PNG has no counterpart for. So the pair shared a package and never shared a
#: difficulty, and `save_as_png` above is the method that replaced this entry.
#:
#: **And `Gif...` left at [#606](https://github.com/aseeber/PyFiji/issues/606), which makes
#: the sentence above half right a second time.** That entry named `ij.plugin.GifWriter`, and
#: the class turned out to hold no JDK encoder on the arm this row takes at all: both
#: committed specimens are stacks, `GifWriter.java:46`'s `nSlices==1` is false, and
#: `javax.imageio` sits on the branch nobody reaches. What was missing was 1,900 lines of
#: ij1's own `AnimatedGifEncoder2`, `LZWEncoder2` and `NeuQuant` plus `ij.process.MedianCut`
#: in front of them — a transcription, not a measurement. So of the three entries this table
#: has had since #494, one was a JDK subsystem that yielded to `jjs` (#572), one was ij1's
#: own code all along, and the one left is the only true JDK encoder among them.
#:
#: **WHAT THE ENCODER IS ACTUALLY ASKED FOR, READ OFF `JpegWriter.java` FOR
#: [#623](https://github.com/aseeber/PyFiji/issues/623)** — which was raised to account for
#: this label and leaves it refusing on the name below, with the settings written down so the
#: next reader does not have to find them. Every line here is the source of record,
#: `build/ij1src/ImageJ-1.54p`, and **none of it is driven**: nothing in this repository has
#: run `javax.imageio`'s JPEG writer, so this is a reading and a drive could still contradict
#: it. Five decisions, and only one of them is a free parameter:
#:
#: * **the surface.** `:46-53` builds a `BufferedImage` of `TYPE_INT_RGB` unless the
#:   processor has a default LUT and the image is not composite, not thresholded and carries
#:   no shown overlay — then `TYPE_BYTE_GRAY`. **Both committed specimens carry `ovl=1`**
#:   (`command-effects.tsv:72`'s `pre_a`/`pre_b`), so `overlay` is true and **both take the
#:   colour arm**. That answers the question #606 asked for `Gif...` in the other direction:
#:   the file is RGB, three components, and the greyscale path is unexercised by this cell.
#: * **the flatten.** `:58-59` replaces the image with `imp.flatten()` when the overlay is
#:   shown and not temporary — built at #526, which is why this row's refusal is *one
#:   statement past* it.
#: * **quality**, the only free parameter: `FileSaver.getJpegQuality()` (`:834`), which is
#:   `get_jpeg_quality` below reading `prefs.JPEG`. **85 on this install and not
#:   `JpegWriter.DEFAULT_QUALITY`'s 75** — derived, `prefs.get(prefs.JPEG)` answers 85 and
#:   the `Key`'s own declaration says so, which is the figure a reader would get wrong by
#:   taking the constant at `JpegWriter.java:21`. It reaches the writer as
#:   `param.setCompressionQuality(quality/100f)` under `MODE_EXPLICIT` (`:75-76`).
#: * **chroma subsampling**, which is derived from quality and not set: `disableSubsampling
#:   = quality>=90` (`:80`). At 85 it is false, so the image goes through `new IIOImage(bi,
#:   null, null)` (`:84`) and the writer's own default — **YUV420** — applies. 85 is five
#:   below the branch, which is the one place this reading is sensitive to a preference: an
#:   install at 90 writes 4:4:4 and a different file, and the committed cell would not say
#:   so. The 90-and-up branch rewrites the `SOF` marker's
#:   `HsamplingFactor`/`VsamplingFactor` to 1 through the metadata tree (`:90-122`).
#:   `enhanceQuality` (`:152-155`) can override it and has no caller on this path.
#: * **`setSourceSubsampling(1, 1, 0, 0)` at quality 100 only** (`:77-78`), which is the
#:   identity and is there to stop a default being applied.
#:
#: Which fixes the **encoder** and not the bytes. What was left was IJG libjpeg 6b as compiled
#: into the JDK — `jccolor`'s RGB-to-YCbCr, `jcsample`'s 2x2 box filter, `jfdctint`'s
#: `JDCT_ISLOW` integer DCT, `jcdctmgr`'s quantisation off the baseline tables scaled by the
#: quality, `jchuff`'s standard Huffman tables and `jcmarker`'s JFIF header. That is the
#: bill, and `command-effects.tsv:72`'s `files=o.tif:<len>:<digest>` is what grades it, so
#: every stage has to be right at once and a near-miss is indistinguishable from a wrong one.
#: (The two digests are deliberately not spelled here: `tools/sampled_cells.py` forbids a file
#: asserting a value that is a *draw* on some other row, and both of these are.)
#: `png_writer`'s precedent
#: does not transfer — PNG's four free choices fell to one `jjs` round because PNG is
#: lossless and a wrong filter choice still decodes to the same pixels.
#:
#: **AND THE BILL WAS PAID AT [#628](https://github.com/aseeber/PyFiji/issues/628), BY A
#: MEASUREMENT THAT CONTRADICTED THE READING ABOVE ON ITS SECOND ITEM.** Six of the seven
#: stages named in that paragraph are IJG's and are transcribed as IJG wrote them. The
#: seventh is not: the JDK does **not** run `jcparam.c`'s integer table scaling, it runs
#: `JPEGQTable.getScaledInstance`'s float one, and against 101 measured DQT segments the IJG
#: rule misses 1,032 of 12,928 entries over 35 qualities — **85 among them**, which is the
#: one this install writes at. So a transcription that had followed the source this paragraph
#: names would have written a wrong luminance table into the very file
#: `command-effects.tsv:72` grades, by four bytes, every one of them a rounding tie that a
#: float decides one way and an integer the other. The reading was accurate about libjpeg and
#: libjpeg is not the whole of what runs; see `jpeg_image_writer`'s own docstring, and
#: `docs/wayfinder/save-as-writers.md` §9.
_OTHER_FORMATS = {
    "serialize": ("serialize", ":233-261",
                  "nothing new — but it sets saveName, so the description gains a "
                  "name= line the two path arms never write"),
}

#: The one of the twelve with **no dialog arm to transcribe**, so it stays generated.
#: `serialize` is reached from no menu row at all. Everything else in `_OTHER_FORMATS` is now
#: the last statement of a method above.
#:
#: **It was two until [#494](https://github.com/aseeber/PyFiji/issues/494).** `saveAsRawStack`
#: was the other, and it was here for the same reason — reached only from `saveAsRaw()`'s
#: post-chooser dispatch (`:487`) — but that reason was about the *door* and not about the
#: bytes: #494 built the method, and its written form is above, where `save_as_raw`'s dialog
#: arm now calls it by name.
_GENERATED = ("serialize",)


def _make_refusal(method, ij_name, lines, needs):
    def refuse(self, *args, **kwargs):
        raise NotTranscribed(
            f"FileSaver.{ij_name} (FileSaver.java{lines}) needs {needs}. #89 built the "
            "TIFF arm alone, which is the one File ▸ Save As ▸ Tiff... and "
            "smFRETanalyzer's twelve call sites reach")
    refuse.__name__ = method
    refuse.__qualname__ = f"FileSaver.{method}"
    refuse.__doc__ = (f"FileSaver.{ij_name}, FileSaver.java{lines} — refused by name; "
                      f"needs {needs}.")
    return refuse


for _method in _GENERATED:
    _ij_name, _lines, _needs = _OTHER_FORMATS[_method]
    setattr(FileSaver, _method, _make_refusal(_method, _ij_name, _lines, _needs))
del _method, _ij_name, _lines, _needs


#: What [#517](https://github.com/aseeber/PyFiji/issues/517) measured about `ZIP...`, kept
#: here because it is the one of the four refusals whose sentence states a *result* rather
#: than a missing class, and a result with no derivation beside it goes stale silently.
#:
#: `FileSaver.saveAsZip` (`:295-337`) sets the same seven `FileInfo` fields `saveAsTiffStack`
#: sets and runs the **same** `TiffEncoder` — over a `ZipOutputStream` instead of a
#: `FileOutputStream`. PyFiji's `TiffEncoder` is byte-exact with ij1's: `o.tif` is 224 bytes
#: digesting `ff14f723` from either side, and both ADR 0014 specimens round-trip to the
#: sweep's own `s.tif` lengths and digests. So the entry's *content* is already here, and
#: what `ZIP...` waits on is the container.
#:
#: **The container's length is reproduced on both specimens and its digest is not.** Python's
#: `zlib` at `Z_DEFAULT_COMPRESSION` over the 72,503- and 199,355-byte entries deflates to
#: 2,206 and 9,645 bytes, and `java.util.zip.ZipOutputStream`'s own framing for one DEFLATED
#: entry of unknown size — a 30-byte local header plus the name, a 16-byte data descriptor,
#: a 46-byte central record plus the name, and a 22-byte end record — puts 124 bytes around
#: each. 2,330 and 9,769: `command-effects.tsv:74`'s two lengths, to the byte, from two
#: independent inputs. Java's `Deflater` is zlib, so that agreement is expected rather than
#: lucky, and it is the measurement that says so.
#:
#: **The digest is a clock reading.** `:323` is `zos.putNextEntry(new ZipEntry(name))` and
#: never calls `setTime`, so `ZipOutputStream.putNextEntry` stamps the entry from
#: `System.currentTimeMillis()` and the DOS date and time land in both the local header and
#: the central record. A search over every two-second slot of 75 days against twelve
#: spellings of the surrounding fields — 59 million candidates — reproduced neither
#: specimen's digest, so at least one byte beyond the clock is still unaccounted for and the
#: row is **not** claimed to be one timestamp away.
#:
#: **Every sentence above is true and the last one was the expensive one**, and
#: [#546](https://github.com/aseeber/PyFiji/issues/546) settled it by asking Fiji's JVM for
#: an archive instead of deriving one. `docs/wayfinder/writer-reference.tsv`'s `bytes` group
#: is six of them in full hex, and the unaccounted byte is in the first thirty: the JDK's
#: general-purpose flag is **`0x808`**, not the `0x008` the format's documentation implies,
#: because `ZipOutputStream` carries a UTF-8 coder and sets bit 11 on every name whether it
#: needs to or not. Twelve spellings of the surrounding fields did not include that one.
#:
#: With the flag right, the search closes: enumerating 2026 at two-second resolution gives
#: **exactly one** stamp per specimen that reproduces the committed digest — 2026-08-20
#: 10:57:24 and 11:12:46 local, fifteen minutes apart. `tests/test_zip_output_stream.py`
#: grades the whole cell against them, and `ij1/zip_output_stream.py` is the container. The
#: three readings below are #517's and all three held; they are kept as the tombstone because
#: what they could not do was say which *byte* was missing, and nothing derived from a
#: specification can.
_ZIP_MEASURED = {
    "entry_bytes": (72503, 199355),
    "deflated": (2206, 9645),
    "framing": 30 + 16 + 46 + 22 + 2 * len("o.tif"),
    "cell_lengths": (2330, 9769),
}


def jpeg_writer_save(imp, path, quality):
    """`JpegWriter.save(ImagePlus, String, int)` — now `jpeg_writer.save`, and a repair.

    **This function used to be the transcription and it was routed to the wrong method.** It
    stood here rather than in a `jpeg_writer` module on the stated ground that its whole body
    was three guards and a call into `saveAsJpeg` — *the method that refuses* — so that one
    sentence served both doors. The last statement was `FileSaver(imp).save_as_jpeg(path)`,
    and that is not what `JpegWriter.java:41` calls: ij1 calls `JpegWriter.saveAsJpeg`, which
    does **not** rename the window, where `FileSaver.saveAsJpeg` does it at `:391` for any
    image that is not GRAY16 or GRAY32. While both ends refused, the two were the same
    refusal and the difference could not be observed. The moment
    [#628](https://github.com/aseeber/PyFiji/issues/628) built the method, the detour became
    an `IJ.saveAs("jpeg", …)` that renames a window ij1 leaves alone — so it is now a
    forward to `jpeg_writer.save`, which is the real static with the real three guards.

    What is left here is the forward and this paragraph. An argument for where a
    pass-through lives expires when the thing it passes through to stops refusing, and
    nothing in the tree says so on its own.
    """
    return jpeg_writer.save(imp, path, quality)                   # :34-43


def gif_writer_save(imp, path):
    """`GifWriter.save(ImagePlus, String)`, GifWriter.java:19-30 — `IJ.saveAs`'s gif arm.

    `jpeg_writer_save`'s arrangement, its reason and its three guards; ij1's two statics
    differ only in the extension and in `quality`. The refusal that comes back names
    `ij.plugin.GifWriter` because the arm both committed specimens take is
    `AnimatedGifEncoder2` and not `ImageIO` — see `_OTHER_FORMATS`.
    """
    if imp is None:                                               # :20-21
        imp = IJ.get_image()
    if path is None or len(path) == 0:                            # :22-23
        path = SaveDialog.get_path(imp, ".gif")
    if path is None:                                              # :24-25
        return None
    return FileSaver(imp).save_as_gif(path)                       # :26-29


# ---------------------------------------------------------------------------
# the statics
# ---------------------------------------------------------------------------
#: `FileSaver.jpegQuality` (`:21`), whose initial value is the static **block** at `:24`:
#: `setJpegQuality(Prefs.getInt(Prefs.JPEG, DEFAULT_JPEG_QUALITY))`. Held as a module global
#: because ij1's is `static` — one slot per application — and read through
#: `get_jpeg_quality` so the import-time read is recorded by `prefs.get` exactly once.
DEFAULT_JPEG_QUALITY = 85                                          # :20
_jpeg_quality = None


def set_jpeg_quality(quality: int) -> None:
    """FileSaver.setJpegQuality, FileSaver.java:827-832 — assign, then clamp **both ways**.

        jpegQuality = quality;
        if (jpegQuality<0) jpegQuality = 0;
        if (jpegQuality>100) jpegQuality = 100;

    The field is written before either test, so this is a clamp and not a validation: no
    caller is ever told its number was out of range. Measured on a bare JVM — `set(-5)`
    reads back 0 and `set(150)` reads back 100 — which is `writer-reference.tsv`'s `jpegq`
    group, and it is what makes `prefs.JPEG` a *clamped* preference: a file holding
    `jpeg=150` gives a dialog titled `JPEG (100)`.
    """
    global _jpeg_quality
    _jpeg_quality = quality                                        # :828
    if _jpeg_quality < 0:                                          # :829
        _jpeg_quality = 0
    if _jpeg_quality > 100:                                        # :830
        _jpeg_quality = 100


def get_jpeg_quality() -> int:
    """FileSaver.getJpegQuality, FileSaver.java:834-836.

    The static block at `:24` is run lazily here rather than at import, which is the shape
    `prefs.py`'s `PrefsLoadedTooLate` exists to protect: a module body that reads a
    preference at import decides the value before `prefs.load()` can arrive. ij1 gets the
    same ordering for free from `ImageJ.java:160`.
    """
    if _jpeg_quality is None:
        set_jpeg_quality(prefs.get(prefs.JPEG))                    # :24
    return _jpeg_quality


def reset_jpeg_quality() -> None:
    """NOT ij1's — a JVM is one session, so there is nothing to clear there.

    `open_dialog.reset`'s shape and its reason: one module-level slot that survives between
    tests is one way for a test to decide another's outcome.
    """
    global _jpeg_quality
    _jpeg_quality = None


def ok_for_gif(imp) -> bool:
    """FileSaver.okForGif, FileSaver.java:339-344 — false for RGB, and **nobody asks**.

    Grepped over the whole of 1.54p: the only appearances are this declaration and
    `ij/plugin/Converter.java`'s unrelated name. `saveAsGif()` does not consult it and
    `GifWriter` quantises an RGB image happily, which the reference measures rather than
    assumes — `writer-reference.tsv`'s `okfor` group says *false* here beside an `asks`
    row saying the same image reaches the chooser.

    Transcribed because it is `public static` API and its disagreement with the arm beside
    it is a fact about ij1 worth being able to state.
    """
    return imp.image_type != COLOR_RGB                             # :340-343


def ok_for_jpeg(imp) -> bool:
    """FileSaver.okForJpeg, FileSaver.java:366-368 — *"Always returns true."*

    ij1's own javadoc is the whole method. Kept rather than dropped for the reason
    `open_dialog.lookup_path_variable` is kept as the identity: a constant predicate is a
    fact about the class, and a deleted one is a fact nobody can look up.
    """
    return True                                                    # :367


def ok_for_fits(imp) -> bool:
    """FileSaver.okForFits, FileSaver.java:471-477 — **and it is not a predicate**.

        if (imp.getBitDepth()==24) {
            IJ.error("FITS Writer", "Grayscale image required");
            return false;
        } else
            return true;

    It puts a message on screen on the way to answering, so calling it twice shows two
    dialogs — which `saveAsFits` does on the path arm (`:465` after `:455`) for any caller
    that reaches both. The title is `FITS Writer` and not `FileSaver`, so this row and
    `LUT...`'s guard one submenu-row apart refuse the same image under two names.

    `getBitDepth()==24` and not `getType()==COLOR_RGB`: the same set of images on this
    tree, by `image_plus.BIT_DEPTH`, and the other spelling — `save_as_lut`'s.
    """
    if imp.bit_depth() == 24:                                      # :472
        IJ.error("FITS Writer", "Grayscale image required")        # :473
        return False                                               # :474
    return True                                                    # :476


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _append_escaped_line(sb, text) -> None:
    """FileSaver.appendEscapedLine, FileSaver.java:812-823.

        for (int i=0; i<str.length(); i++) {
            char c = str.charAt(i);
            if (c>=0x20 && c<0x7f && c!='\\\\') sb.append(c);
            else if (c<=0xffff) { sb.append("\\\\u"); sb.append(Tools.int2hex(c, 4)); }
        }
        sb.append('\\n');

    Why it exists: `TiffDecoder` reads the description back through
    `java.util.Properties`, whose format has its own escapes — so a `unit` of `µm` has to
    arrive as `\\u00B5m` or the parse is wrong. **Uppercase hex**, from
    `Tools.hexDigits`.

    `0x7f` is excluded (`c<0x7f`, not `<=`) so DEL escapes, and the backslash escapes
    itself. And the `else if (c<=0xffff)` has **no else**: a supplementary character
    arrives as two surrogates in Java, each `<=0xffff`, so both are escaped separately —
    while Python's `str` holds one code point above 0xFFFF that this would emit as a
    five-digit `\\uXXXXX`. Encoded as the surrogate pair, which is what ij1 writes.

    ij1 applies it to seven lines only — `unit`, `vunit`, `tunit`, `yunit`, `zunit`,
    `info` and `name` — and not to the numeric ones, which cannot contain anything it
    would escape.
    """
    out = []
    for ch in text:
        code = ord(ch)
        if 0x20 <= code < 0x7F and ch != "\\":                     # :815-816
            out.append(ch)
        elif code <= 0xFFFF:                                       # :817-820
            out.append("\\u" + int2hex(code, 4))
        else:
            # Java holds this as a surrogate pair and escapes each half; Python holds one
            # code point, so the pair is reconstructed rather than emitting five digits.
            code -= 0x10000
            out.append("\\u" + int2hex(0xD800 + (code >> 10), 4))
            out.append("\\u" + int2hex(0xDC00 + (code & 0x3FF), 4))
    sb.append("".join(out) + "\n")                                 # :822


def _int_or_double(value: float) -> str:
    """`(int)cal.x==cal.x ? ""+(int)cal.x : ""+cal.x` — FileSaver.java:751-756, :766-771.

    Two formatters on one field, and the test is a Java `(int)` cast on a `double`, which
    **truncates toward zero and saturates** rather than wrapping (JLS §5.1.3). So `2.0`
    writes `2`, `2.5` writes `2.5`, and a value beyond `int` range saturates to
    `Integer.MAX_VALUE`, compares unequal and takes the double arm — the right answer, by
    a route worth knowing about.

    NaN casts to 0 in Java, and `0 == NaN` is false, so a NaN frame interval takes the
    double arm and writes `finterval=NaN`. Reachable only from a macro.
    """
    v = float(value)
    if v != v:                                                     # NaN: (int)NaN == 0
        return java_double_string(v)
    truncated = int(min(max(v, -2147483648.0), 2147483647.0))
    if float(truncated) == v:
        return str(truncated)
    return java_double_string(v)
