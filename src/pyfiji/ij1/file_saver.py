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
  `OpenDialog` does. `ij1/open_dialog.py` refuses the same fork by name for
  [#61](https://github.com/aseeber/PyFiji/issues/61); this is its sibling. The *dispatch*
  the dialog feeds is transcribed, so only the chooser is missing.
* **`ij.io.RoiEncoder`** — `fi.roi` (`:117`) and `fi.overlay` (`:118`). PyFiji has the
  decoder from [#60](https://github.com/aseeber/PyFiji/issues/60) and not the encoder, so
  an image carrying a selection or an overlay is refused rather than saved without it: a
  TIFF that silently lost its ROI is the failure a writer must not have. The `group=gap`
  rows of the reference record the 128 bytes ij1 writes for a rectangle.
* **`ij.gui.Plot`** — `fi.plot` (`:110-116`). Nothing in PyFiji builds a plot, so the
  branch is a field that is always None; there is nothing to refuse.
* **`ij.process.FHT`** — `setupFFTSave` (`:137-150`), reached only when the image has an
  `FHT` property *and* the path contains `"FFT of "`. Both conditions are unreachable
  without an FFT.
* **The other ten formats.** `saveAsGif`, `saveAsJpeg`, `saveAsZip`, `saveAsRaw`,
  `saveAsText`, `saveAsLut`, `saveAsBmp`, `saveAsPng`, `saveAsPgm`, `saveAsFits` and
  `save()` each raise by name. `Writer` is registered under one argument for that reason
  and `executer.py` says so.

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

from pyfiji.ij1 import composite_image, file_info as fi_mod, tiff_encoder
from pyfiji.ij1.calibration import CUSTOM
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import NotTranscribed
from pyfiji.ij1.image_plus import (COLOR_256, GRAY8, GRAY16, GRAY32,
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

        so calling it with no path reaches `get_path`, which refuses at `SaveDialog`. The
        dispatch itself is here rather than behind that refusal, so a runner that later
        supplies a dialog gets a tested branch.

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
        if self.fi.n_images > 1:                                   # :90-93, :99-100
            return self.save_as_tiff_stack(path)

        imp, fi = self.imp, self.fi
        self._refuse_fft(path)                                     # :101-102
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
        self._refuse_roi_and_overlay()                             # :117-118
        fi.properties = _properties_as_array(imp)                  # :119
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
        if imp.planes.__class__.__name__ == "FilePlanes":          # :186-188
            raise NotTranscribed(
                "FileSaver.saveAsTiffStack on a virtual stack (FileSaver.java:186-207): "
                "ij1 sets fi.virtualStack, refuses to save in place (:193-196) and fills "
                "the slice labels from a separate loop that stops at the first null "
                "(:199-206). PyFiji's image_plus.FilePlanes is the nearest thing and "
                "ij1/image_writer.py refuses the four write*VirtualStack arms; building "
                "either half without the save-in-place refusal could overwrite the file "
                "being read")
        fi.info = imp.info if imp.info else None                   # :189
        fi.description = self.get_description_string()             # :190
        fi.slice_labels = tuple(imp.slice_label(n)                 # :209
                                for n in range(1, fi.n_images + 1))
        self._refuse_roi_and_overlay()                             # :210-211
        fi.properties = _properties_as_array(imp)                  # :212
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

    # -- refusals ----------------------------------------------------------
    def get_path(self, kind, extension):
        """FileSaver.getPath, FileSaver.java:71-81 — the `SaveDialog`, refused by name.

            name = imp.getTitle();
            SaveDialog sd = new SaveDialog("Save as "+type, name, extension);
            name = sd.getFileName();
            if (name==null) return null;
            directory = sd.getDirectory();
            imp.startTiming();
            return directory+name;

        Everything except the middle three lines is transcribable and none of it is worth
        having without them, so this raises rather than half-existing. `SaveDialog` forks
        on `Prefs.useJFileChooser` (`SaveDialog.java:33`, `:51`) exactly as `OpenDialog`
        does — the same bit, measured **clear** on this install
        (`prefs.JFILE_CHOOSER_BIT`), so the arm somebody eventually builds is the AWT
        one. `ij1/open_dialog.py` refuses the reading half for #61 and this is the pair.
        """
        raise NotTranscribed(
            f"FileSaver.getPath(\"{kind}\", \"{extension}\") needs ij.io.SaveDialog "
            "(FileSaver.java:71-81), a modal file chooser forking on "
            "Prefs.useJFileChooser at SaveDialog.java:33 and :51 — the sibling of the "
            "OpenDialog fork ij1/open_dialog.py refuses for #61. Pass a path: every one "
            "of smFRETanalyzer's twelve call sites does, and saveAsTiff(path) is built")

    def _refuse_roi_and_overlay(self) -> None:
        """`fi.roi` and `fi.overlay`, FileSaver.java:117-118 — `ij.io.RoiEncoder`.

        Refused rather than dropped. A TIFF written without its selection looks like a
        success and is missing something the file format carries, and #60 built the
        *decoder* — so PyFiji can read an ROI out of a file it cannot put one into, which
        is exactly the asymmetry worth saying out loud instead of silently resolving in
        the easy direction.

        `getOverlay` (`:152-177`) has five early returns before it reaches
        `RoiEncoder.saveAsByteArray`, and PyFiji satisfies four of them by construction:
        no `hideOverlay` flag, no `ImageCanvas.getShowAllList`, no `Orthogonal_Views` and
        no cursor ROIs. The fifth is `overlay.size()==0`. So an image with an empty or
        absent overlay passes here and only a real one refuses.
        """
        imp = self.imp
        if imp.roi is not None:
            raise NotTranscribed(
                "FileSaver.java:117 serialises imp.getRoi() with ij.io.RoiEncoder, which "
                "PyFiji does not have — ij1/roi_decoder.py is the reading half (#60). "
                "Saving this image would silently drop its selection, so the write is "
                "refused instead; the group=gap rows of "
                "docs/wayfinder/tiff-writer-reference.tsv record the 128 bytes ij1 "
                "writes for a rectangle")
        if imp.overlay:
            raise NotTranscribed(
                "FileSaver.java:118 serialises every Roi of the overlay with "
                "ij.io.RoiEncoder (FileSaver.getOverlay, :152-177), which PyFiji does "
                f"not have; this image has {len(imp.overlay)}")

    def _refuse_fft(self, path) -> None:
        """`:101-102` — `setupFFTSave` when the image is an FHT and the path says so.

            if (imp.getProperty("FHT")!=null && path.contains("FFT of "))
                setupFFTSave();

        Both conditions, so a path containing `FFT of ` on an ordinary image does
        nothing. PyFiji has no `ij.process.FHT` and no property map to hold one, so this
        can only fire the day one arrives — which is what the check is for, rather than
        an unreachable branch nobody notices going live.
        """
        if getattr(self.imp, "fht", None) is not None and "FFT of " in path:
            raise NotTranscribed(
                "FileSaver.setupFFTSave (FileSaver.java:137-150) rebuilds the ImagePlus "
                "from its FHT property before writing; ij.process.FHT is not transcribed")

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
        """FileSaver.save, FileSaver.java:42-69 — `File ▸ Save`, and it needs two dialogs.

        A `GenericDialog` to confirm an overwrite (`:54-59`) and, on every other path,
        `saveAsTiff()`'s `SaveDialog`. The *decision* it makes is transcribable and
        useless alone, so it is refused whole: `Commands("save")`'s row is not this
        ticket's.
        """
        raise NotTranscribed(
            "FileSaver.save (FileSaver.java:42-69) is File ▸ Save's own logic: it "
            "resaves in place when the title still matches the original FileInfo and "
            "otherwise falls back to saveAsTiff(), and both arms need a dialog — a "
            "GenericDialog to confirm the overwrite at :54-59 and ij.io.SaveDialog "
            "beyond it. Use save_as_tiff(path)")


#: The ten `FileSaver` methods a `Writer` argument other than `tiff` reaches, each with
#: the ij1 line and the class that would have to arrive. Generated into methods below so
#: that a caller gets a refusal naming its own format rather than an `AttributeError`,
#: which is `Converter`'s pattern for its eight untranscribed types.
_OTHER_FORMATS = {
    "save_as_gif": ("saveAsGif", ":349-363", "ij.plugin.GifWriter"),
    "save_as_jpeg": ("saveAsJpeg", ":375-393", "ij.plugin.JpegWriter"),
    "save_as_bmp": ("saveAsBmp", ":397-410", "ij.plugin.BMP_Writer"),
    "save_as_png": ("saveAsPng", ":437-450", "ij.plugin.PNG_Writer"),
    "save_as_pgm": ("saveAsPgm", ":417-433", "ij.plugin.PNM_Writer"),
    "save_as_fits": ("saveAsFits", ":454-469", "ij.plugin.FITS_Writer"),
    "save_as_zip": ("saveAsZip", ":286-337", "java.util.zip.ZipOutputStream"),
    "save_as_raw": ("saveAsRaw", ":481-525", "ij.io.ImageWriter without a TIFF header"),
    "save_as_raw_stack": ("saveAsRawStack", ":528-572",
                          "ij.io.ImageWriter without a TIFF header"),
    "save_as_text": ("saveAsText", ":576-607", "ij.io.TextEncoder"),
    "save_as_lut": ("saveAsLut", ":611-663", "ij.io.ImageWriter over a 768-byte palette"),
    "serialize": ("serialize", ":233-261",
                  "nothing new — but it sets saveName, so the description gains a "
                  "name= line the two path arms never write"),
}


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


for _method, (_ij_name, _lines, _needs) in _OTHER_FORMATS.items():
    setattr(FileSaver, _method, _make_refusal(_method, _ij_name, _lines, _needs))
del _method, _ij_name, _lines, _needs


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


def _properties_as_array(imp):
    """ImagePlus.getPropertiesAsArray, ImagePlus.java:1580-1592 — `{k, v, k, v, ...}`.

        if (imageProperties==null || imageProperties.size()==0) return null;
        for (Enumeration en=imageProperties.keys(); ...) { props[i++]=key; props[i++]=value; }

    A flat array of alternating keys and values, in the `Properties` object's own
    enumeration order — **which is a `Hashtable`'s, and it reaches the file.** The `prop`
    entries of an ImageJ TIFF's private tag 50839 come out in exactly this order, so
    "unspecified" is not a licence to use insertion order: the reference's `stack8lbl`
    specimen sets `alpha` then `beta` and ij1 writes `beta|two|alpha|one`.

    So `_hashtable_order` reproduces it, and PyFiji's dict is the *insertion* record the
    enumeration is computed from. See that function for the three things it depends on.
    """
    if not imp.props:                                              # :1581-1582
        return ()
    out = []
    for key in _hashtable_order(list(imp.props)):                  # :1585-1590
        out.append(key)
        out.append(imp.props[key])
    return tuple(out)


#: `Hashtable`'s no-argument capacity, which is what `new Properties()` builds
#: (`Properties extends Hashtable` and its constructor is `super()`), and the load factor
#: that decides when it grows. A property map has to exceed 8 entries before the capacity
#: moves, which no PyFiji image comes near.
_HASHTABLE_CAPACITY = 11
_HASHTABLE_LOAD_FACTOR = 0.75


def _java_string_hash(s: str) -> int:
    """`java.lang.String.hashCode` — `s[0]*31^(n-1) + s[1]*31^(n-2) + ... + s[n-1]`.

    Over UTF-16 code **units** and wrapping at 32 bits, signed. Specified in the Javadoc
    rather than merely implemented, so it is stable across JVMs — which is what makes the
    enumeration order below reproducible at all.

    `s.encode("utf-16-be")` is what makes "code units" exact for a character above the
    BMP, where Python's iteration gives one code point and Java's gives two surrogates.
    """
    h = 0
    raw = s.encode("utf-16-be")
    for i in range(0, len(raw), 2):
        h = (h * 31 + (raw[i] << 8) + raw[i + 1]) & 0xFFFFFFFF
    return h - (1 << 32) if h >= (1 << 31) else h


def _hashtable_order(keys):
    """The order `Hashtable.keys()` enumerates in, for a table built by insertion.

    Three things decide it and all three are specified, not incidental:

    * **the bucket**, `(hash & 0x7FFFFFFF) % capacity` (`Hashtable.put`);
    * **the direction**, which is buckets from the **top of the table downward** —
      `Hashtable.Enumerator` starts at `index = table.length` and decrements;
    * **within a bucket, newest first**, because `put` prepends to the chain.

    Capacity starts at 11 and doubles-plus-one when `count > capacity*0.75`, rehashing
    every entry — so the order changes shape at nine properties. Reproduced rather than
    approximated because it is what an ImageJ TIFF's `prop` block is ordered by; see
    `_properties_as_array`.

    This is a *derivation from insertion order*, so it needs `keys` in the order they were
    put. A dict gives that; ij1's own `Hashtable` does not, which is the one direction
    this cannot be checked in.
    """
    capacity = _HASHTABLE_CAPACITY
    while len(keys) > capacity * _HASHTABLE_LOAD_FACTOR:
        capacity = capacity * 2 + 1
    buckets: dict[int, list[str]] = {}
    for key in keys:
        index = (_java_string_hash(key) & 0x7FFFFFFF) % capacity
        buckets.setdefault(index, []).insert(0, key)               # prepend
    out = []
    for index in range(capacity - 1, -1, -1):                      # top downward
        out.extend(buckets.get(index, ()))
    return out
