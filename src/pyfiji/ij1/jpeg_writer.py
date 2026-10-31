"""TRANSCRIPTION — ij/plugin/JpegWriter.java, the whole class, 162 lines.

`File ▸ Save As ▸ Jpeg...` is `ij.plugin.filter.Writer` at the argument `jpeg` ->
`FileSaver.saveAsJpeg()` -> the chooser [#482](https://github.com/aseeber/PyFiji/issues/482)
built -> `saveAsJpeg(path)` -> `JpegWriter.save` (`FileSaver.java:389`) -> `saveAsJpeg` here.
The encoder under it is `ij1/jpeg_image_writer.py`, a stand-in for
`com.sun.imageio.plugins.jpeg` built by the same ticket and graded against
`docs/wayfinder/jpeg-reference.tsv`. Findings: `docs/wayfinder/save-as-writers.md` §9
([#628](https://github.com/aseeber/PyFiji/issues/628)).

TWO ARMS, AND THE COMMITTED CELL TAKES THE SAME ONE TWICE
=========================================================
`:48-52` is the whole of this class's type fork:

    :48  TYPE_INT_RGB                                             -- unless
    :51  isDefaultLut && !isComposite && !overlay && !isThreshold -> TYPE_BYTE_GRAY

ADR 0014's precondition gives both committed specimens `ovl=1:4,4,8,8`, so `overlay` is true
on both and `command-effects.tsv:72` is measured on the **colour** arm on an 8-bit stack and
on a 16-bit one alike. The 8-bit specimen additionally carries `thr=51-199`, so it would have
failed `:51`'s fourth conjunct too — two independent reasons for one arm, and a transcription
that had read `:51` as a bit-depth test would have written a greyscale JPEG for it.

`g.drawImage` IS A COLOUR CONVERSION AND IT IS THE IDENTITY ON THE ARM THAT NEEDS IT
====================================================================================
`:53` makes the destination and `:60` draws into it, so what the encoder sees is what Java2D's
blit left. Onto `TYPE_INT_RGB` that is the identity — both surfaces are sRGB — and onto
`TYPE_BYTE_GRAY` it cannot be, because that type's colour space is `ColorSpace.CS_GRAY`. The
reference's `blit` group drove all 256 greys and 256 non-grey colours through the real
`drawImage` and the answer is

    gray = (77*r + 150*g + 29*b + 128) >> 8

which reproduces all 512 measured samples and whose three weights sum to exactly 256 — so a
grey `(v,v,v)` comes back as `v` **exactly**, with no gamma anywhere. That matters because
`:51`'s first conjunct is `isDefaultLut()`, and a default LUT is the identity ramp: the only
pixels that can reach the grey arm are the ones the blit leaves alone. A reading of
`CS_GRAY`'s linear profile would have predicted a gamma curve and been wrong by up to 70 grey
levels on an arm whose every input is a fixed point.

THE FILE IS WRITTEN TO A `.temp` AND RENAMED WHEN IT IS REPLACING ONE
=====================================================================
`:66-71` and `:127-131`. The committed cell stages `o.tif` as an existing 224-byte file
(`obs_a`'s `o.tif:224:ff14f723` before), so **the replacing branch fires on both specimens**
and neither `png_writer` nor `gif_writer` has a counterpart. `:129-130` is
`boolean ok = f2.delete(); if (ok) f.renameTo(f2);` — so a delete that fails leaves **both**
files on disk, the original untouched and a `.temp` beside it, and reports no error at all.
That is ij1's and it is reproduced: `_replace` returns rather than raising.

NOT TRANSCRIBED, and each is a `NotTranscribed` or a named divergence rather than a silence:

* **`:132-137`'s `catch (Exception e)`**, which turns a disk error into an `IJ.error` and a
  returned string while the caller at `FileSaver.java:390` reads that string to decide
  whether to rename the window. `png_writer.run`, `bmp_writer.run` and `pnm_writer.run`
  decline the same catch for the same reason: an `OSError` out of the write is the same file
  on disk and a failure a caller can see. The consequence here is sharper than theirs and is
  worth naming — ij1 reaches `updateImp` only on `err==null`, and an exception reaches it
  never, so the two agree on *not renaming* and differ on whether a dialog appeared.
* **`:58`'s `!imp.tempOverlay()`**, the flag `ij.gui.Overlay` sets for the show-all and
  ROI-manager overlays. PyFiji's `ImagePlus` has no such flag and nothing here can set one,
  so the conjunct is dropped and named — `png_writer`'s treatment of the same expression at
  `PNG_Writer.java:59`, and `clipboard.py:224-226`'s before it. An overlay this port holds is
  always a real one, so the dropped conjunct is always `true`.
* **`:77-78`'s `setSourceSubsampling(1, 1, 0, 0)` at quality 100.** It is the identity, and
  that is now a measurement rather than a reading: the reference's `quality` group encoded
  q=100 *with* that call and `jpeg_image_writer.write`, which does not model it, reproduces
  those bytes. So the statement is named and not built, and the thing that would notice if it
  ever stopped being the identity is a red cell rather than a reader.
* **`:28`'s `imp.startTiming()` and `:30`'s `IJ.showTime`**, which `run` spends on the status
  line. `run` is unreachable from this row — `FileSaver` calls the static `save` — and the
  two are named in `run`'s own docstring.
* **`:26-27`'s `WindowManager.getCurrentImage()` and its null return.** `imp` is an argument
  on every path a click takes, so there is no null to test; `bmp_writer.run`'s ruling.
"""
from __future__ import annotations

import os

import numpy as np

from pyfiji.ij1 import jpeg_image_writer, png_writer
from pyfiji.ij1.hyper_stack_converter import is_composite
from pyfiji.ij1.save_dialog import SaveDialog

#: `JpegWriter.DEFAULT_QUALITY`, `:21`. **Not the quality this install writes at** — that is
#: `FileSaver.getJpegQuality()` reading `prefs.JPEG`, which answers 85 here. The constant is
#: public API and the default `Prefs.getInt` falls back to, so it is transcribed and is not
#: what anything on this row reads; `file_saver.DEFAULT_JPEG_QUALITY` is the one that is.
DEFAULT_QUALITY = 75

#: `:22-23`, the two statics `enhanceQuality` sets. Module globals because ij1's are `static`,
#: and they are the only state this class has. Nothing on the menu path writes them; they are
#: here because `:81-82` reads them and a transcription that dropped them would make `:80`'s
#: `quality>=90` unconditional.
_disable_chroma_subsampling = False
_chroma_subsampling_set = False


def reset_statics() -> None:
    """Put `:22-23` back to their class-initialisation values. Not ij1's — a test's."""
    global _disable_chroma_subsampling, _chroma_subsampling_set
    _disable_chroma_subsampling = False
    _chroma_subsampling_set = False


def run(imp, arg=None) -> None:
    """JpegWriter.run(String), JpegWriter.java:25-31.

    Unreachable from `File ▸ Save As ▸ Jpeg...`, which goes through `FileSaver.saveAsJpeg`
    and the static `save`; it is here because `JpegWriter implements PlugIn` and a macro's
    `run("Jpeg...", path)` would arrive at it. `imp` stands in for
    `WindowManager.getCurrentImage()` at `:26`.

    `:28`'s `imp.startTiming()` and `:30`'s `IJ.showTime(imp, …, "JpegWriter: ")` are the
    status-line pair, and they are not transcribed: `ImagePlus.startTiming` has no reader in
    this port and `IJ.showTime` writes a duration no cell records.
    """
    from pyfiji.ij1.file_saver import get_jpeg_quality

    if imp is None:                                                # :26-27
        return
    save_as_jpeg(imp, arg, get_jpeg_quality())                     # :29


def save(imp, path, quality):
    """JpegWriter.save(ImagePlus, String, int), JpegWriter.java:34-43 — the thread-safe static.

    **The three guards are transcribed and the third is the one that matters**: a null path
    reaches `SaveDialog.getPath`, and a cancelled chooser returns `None` — so this door
    *returns rather than writing*, which `IJ.saveAs`'s jpeg arm has no other way to learn.
    """
    from pyfiji.ij1.ij import IJ

    if imp is None:                                                # :35-36
        imp = IJ.get_image()
    if path is None or len(path) == 0:                             # :37-38
        path = SaveDialog.get_path(imp, ".jpg")
    if path is None:                                               # :39-40
        return None
    return save_as_jpeg(imp, path, quality)                        # :41-42


def save_as_jpeg(imp, path, quality):
    """JpegWriter.saveAsJpeg, JpegWriter.java:45-139. Returns ij1's `error`, which is `None`.

    Package-private in ij1 and called from exactly two places — `save` above and
    `JpegWriter.run` — both of which are here.
    """
    overlay = imp.overlay is not None and not imp.get_hide_overlay()   # :49, less tempOverlay
    plane = imp.processor()                                        # :50
    bi_type = jpeg_image_writer.TYPE_INT_RGB                       # :48
    if (png_writer._is_default_lut(plane) and not is_composite(imp)   # :51
            and not overlay and not imp.is_threshold()):
        bi_type = jpeg_image_writer.TYPE_BYTE_GRAY                 # :52

    argb = imp.display_argb()                                      # :57
    if overlay:                                                    # :58
        argb = imp.flatten().display_argb()                        # :59
    bi = _draw_image(argb, bi_type)                                # :53, :60

    data = jpeg_image_writer.write(bi, quality, subsampling=_sampling(quality))   # :124

    replacing = os.path.exists(path)                               # :66
    target = path + ".temp" if replacing else path                 # :67-71
    with open(target, "wb") as fh:                                 # :72-73
        fh.write(data)
    if replacing:                                                  # :127-131
        _replace(target, path)
    return None                                                    # :138, error is never set


def _sampling(quality: int) -> str:
    """`:79-123` reduced to what it decides — `JpegWriter.java:80-82`.

    Thirty-eight lines of ij1 build a metadata tree, find the `sof` node, and set two
    attributes to 1; the reference measured the result against the default arm and it is
    **one byte of SOF0**. So the arm is a sampling argument to the encoder, and the metadata
    tree is a named divergence rather than a structure this port has to grow — `:90-122`
    resolves `ImageTypeSpecifier`, `IIOMetadata` and three `org.w3c.dom` interfaces to write
    a nibble pair.

    `:81-82` is the part that is not a derivation: once `enhanceQuality` has been called the
    statics override `quality>=90` in both directions.
    """
    disable_subsampling = quality >= 90                            # :80
    if _chroma_subsampling_set:                                    # :81-82
        disable_subsampling = _disable_chroma_subsampling
    return jpeg_image_writer.YUV444 if disable_subsampling else jpeg_image_writer.YUV420


def _draw_image(argb: np.ndarray, bi_type: int):
    """`new BufferedImage(w, h, biType)` then `g.drawImage(img, 0, 0, null)` — `:53`, `:60`.

    The source is always opaque (`ImagePlus.flatten` fills its whole `TYPE_INT_ARGB` canvas
    before painting chrome, and `getImage()` has no alpha at all), so the blend is a copy and
    the only thing left is the colour conversion the two destinations imply. Measured, not
    derived: `jpeg-reference.tsv`'s `blit` group.
    """
    pixels = np.asarray(argb, dtype=np.uint32)
    if bi_type == jpeg_image_writer.TYPE_INT_RGB:
        return jpeg_image_writer.BufferedImage(
            jpeg_image_writer.TYPE_INT_RGB, (pixels & 0x00FFFFFF).astype(np.uint32))
    wide = pixels.astype(np.int64)
    r = (wide >> 16) & 255
    g = (wide >> 8) & 255
    b = wide & 255
    grey = (77 * r + 150 * g + 29 * b + 128) >> 8
    return jpeg_image_writer.BufferedImage(
        jpeg_image_writer.TYPE_BYTE_GRAY, grey.astype(np.uint8))


def _replace(temp_path: str, original_path: str) -> None:
    """`:127-131` — delete the original, and rename only if the delete answered true.

    `File.delete()` returns a boolean ij1 reads, so a locked original leaves the `.temp`
    beside it and the method still returns no error. `os.replace` would be the obvious
    Python spelling and is the wrong one: it is atomic and it cannot fail the way ij1's
    two statements can, so it would hide the one branch this pair has.
    """
    try:
        os.remove(original_path)                                   # :129
    except OSError:
        return                                                     # `ok` is false: no rename
    os.rename(temp_path, original_path)                            # :130


def set_quality(jpeg_quality: int) -> None:
    """JpegWriter.setQuality, JpegWriter.java:141-143 — `FileSaver.setJpegQuality`."""
    from pyfiji.ij1.file_saver import set_jpeg_quality

    set_jpeg_quality(jpeg_quality)                                 # :142


def get_quality() -> int:
    """JpegWriter.getQuality, JpegWriter.java:145-147 — `FileSaver.getJpegQuality`."""
    from pyfiji.ij1.file_saver import get_jpeg_quality

    return get_jpeg_quality()                                      # :146


def enhance_quality(enhance: bool) -> None:
    """JpegWriter.enhanceQuality, JpegWriter.java:152-155.

    The only writer of `:22-23`, and it is what makes `:80`'s `quality>=90` a *default*
    rather than a rule: once this has been called, `:81-82` overrides the derivation in both
    directions and a quality of 95 can be written with chroma subsampling on.
    """
    global _disable_chroma_subsampling, _chroma_subsampling_set

    _disable_chroma_subsampling = enhance                          # :153
    _chroma_subsampling_set = True                                 # :154


def disable_chroma_subsampling(disable: bool) -> None:
    """JpegWriter.disableChromaSubsampling, JpegWriter.java:157-159 — `enhanceQuality`."""
    enhance_quality(disable)                                       # :158
