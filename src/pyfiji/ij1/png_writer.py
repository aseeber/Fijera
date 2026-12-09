"""TRANSCRIPTION — ij/plugin/PNG_Writer.java, the whole class, 107 lines.

`File ▸ Save As ▸ PNG...` is `ij.plugin.filter.Writer` at the argument `png` ->
`FileSaver.saveAsPng()` -> the chooser [#482](https://github.com/aseeber/PyFiji/issues/482)
built -> `saveAsPng(path)`, one line: `IJ.runPlugIn(imp, "ij.plugin.PNG_Writer", path)`
(`FileSaver.java:447`). The encoder under it is `ij1/png_image_writer.py`, a stand-in for
`com.sun.imageio.plugins.png` built by the same ticket. Findings:
`docs/wayfinder/save-as-writers.md` §7
([#572](https://github.com/aseeber/PyFiji/issues/572)).

FIVE ARMS, AND THE ONE THE COMMITTED CELL TAKES IS THE THIRD
============================================================
`writeImage:50-65` is one `if`/`else if` chain and every arm ends in `ImageIO.write`:

    :55  a four-slice 8-bit stack whose fourth label is "alpha"  -> TYPE_INT_ARGB
    :57  Prefs.getTransparentIndex() in 0..255 and 8-bit         -> an IndexColorModel
    :59  a visible overlay                                       -> flatten(), TYPE_INT_RGB
    :61  16-bit, not composite, default LUT                      -> TYPE_USHORT_GRAY
    :64  anything else                                           -> getBufferedImage()

ADR 0014's precondition gives both committed specimens `ovl=1:4,4,8,8`, so
`command-effects.tsv:79` is measured on `:59` — the flatten arm — on an 8-bit stack and on a
16-bit one alike, and `:61`'s 16-bit branch is **shadowed** on specimen b by an overlay three
lines above it. A transcription that had read the chain as a type dispatch would have written
a 16-bit PNG where ij1 wrote a 24-bit one, and the digest is the only thing that says so.

THE COLOUR TYPE IS DECIDED BY `getBufferedImage` AND NOT BY THIS CLASS
=====================================================================
`:64` is the arm with the most in it, because `ImagePlus.getBufferedImage:606-611` hands the
question to the processor and the four processors answer differently:

* `ByteProcessor:125-133` forks on `isDefaultLut()` — the identity ramp becomes
  `TYPE_BYTE_GRAY` and **any other LUT becomes an `IndexColorModel` image**, which the JDK
  writes as a palette PNG with a `PLTE` chunk. So *Fire* and *Grays* leave the same row by
  different colour types.
* `ShortProcessor:168-170` and `FloatProcessor:231-233` are both
  `convertToByte(true).getBufferedImage()`, so a 16- or 32-bit image that did not qualify for
  `:61` is scaled by its **display range** and then asks the fork above all over again.
* `ColorProcessor` does not override, so `ImageProcessor:2224-2229`'s `TYPE_INT_RGB` is what
  an RGB image gets.

COLOR_256 IS CONVERTED FIRST, AND THE GUARD IS READ BEFORE THE STATEMENT THAT ERASES IT
=======================================================================================
`:51-54` is `imp = imp.duplicate(); new ImageConverter(imp).convertToRGB();` for a
`COLOR_256` image, and **the duplicate is not `COLOR_256` any more — in ij1 either.**
`ImagePlus.setProcessor2`'s four-way `instanceof` (`ImagePlus.java:794-805`) answers `GRAY8`
for every `ByteProcessor` whatever colour model it carries, and `setTypeToColor256` is a
separate call `Duplicator` does not make; `duplicator.py:1344-1348` transcribes exactly that
collapse and cites the same lines. So `:51`'s guard reads the one place the distinction still
exists, which is the image it was handed, and a transcription that tested the *copy* would
have found `GRAY8` and taken a different arm.

The conversion itself does not care: `ImageConverter.convertToRGB` (`:192-202`) tests
`getBitDepth()==24` and otherwise runs `TypeConverter.convertToRGB`, which maps an 8-bit
plane **through its palette**. The duplicate carries the palette, so the RGB pixels are the
same either way — which is what `writer-reference.tsv`'s `c256` specimen grades, byte for
byte, through this whole chain.

`tempOverlay` IS NAMED HERE RATHER THAN STORED
==============================================
`:59`'s third conjunct is `!imp.tempOverlay()`, the flag `ij.gui.Overlay` sets for the
show-all and ROI-manager overlays. PyFiji's `ImagePlus` has no such flag and nothing here
can set one, so the conjunct is dropped and named — `clipboard.py:224-226`'s treatment of
the same expression, and `duplicator._is_virtual`'s before it. An overlay this port holds is
always a real one, so the dropped conjunct is always `true`.

NOT TRANSCRIBED, and each is a `NotTranscribed` or a named divergence rather than a silence:

* **`:37-46`'s `catch (Exception e)`**, which turns a disk error into an `IJ.error` and a
  return while `FileSaver.saveAsPng:449` reports `true` regardless. `bmp_writer.run` and
  `pnm_writer.run` decline the same catch for the same reason: an `OSError` out of the write
  is the same file on disk and a failure a caller can see.
* **`:23-26`'s `IJ.noImage()`**, reached when `WindowManager.getCurrentImage()` is null.
  `imp` is an argument here — `FileSaver` supplies it through `IJ.runPlugIn(imp, …)`'s
  temporary current image — so there is no null to test, which is `bmp_writer.run`'s ruling.
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (
    image_converter,
    image_plus as image_plus_mod,
    image_processor,
    lut as lut_mod,
    png_image_writer,
    prefs,
)
from pyfiji.ij1.hyper_stack_converter import is_composite
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.save_dialog import SaveDialog
from pyfiji.ij1.shortfall import NotTranscribed


def run(imp, path=None) -> None:
    """PNG_Writer.run(String), PNG_Writer.java:21-48.

    `imp` stands in for `WindowManager.getCurrentImage()` at `:22`; see the module's last
    refusal for why its null arm is not here.
    """
    if path is None or path == "":                                 # :27
        sd = SaveDialog("Save as PNG...", imp.title, ".png")       # :28
        name = sd.get_file_name()                                  # :29
        if name is None:                                           # :30-31
            return
        path = sd.get_directory() + name                           # :32-33
    write_image(imp, path, prefs.get_transparent_index())          # :36
    IJ.show_status("")                                             # :47


def write_image(imp, path, transparent_index) -> None:
    """PNG_Writer.writeImage, PNG_Writer.java:50-65 — the five-arm chain.

    `public`, and it is ij1's only public entry besides `run`: `GifWriter` has a method of
    the same name and the same shape and the two are not related by inheritance.
    """
    if imp.image_type == image_plus_mod.COLOR_256:                 # :51
        imp = imp.duplicate()                                      # :52
        image_converter.ImageConverter(imp).convert_to_rgb()       # :53
    if (imp.stack_size() == 4 and imp.bit_depth() == 8             # :55
            and _is_alpha(imp.slice_label(4))):
        _write_four_channels_with_alpha(imp, path)                 # :56
    elif 0 <= transparent_index <= 255 and imp.bit_depth() == 8:   # :57
        _write_image_with_transparency(imp, path, transparent_index)   # :58
    elif imp.overlay is not None and not imp.get_hide_overlay():   # :59, less tempOverlay
        png_image_writer.write(buffered_image(imp.flatten()), path)    # :60
    elif (imp.bit_depth() == 16 and not is_composite(imp)          # :61
            and _is_default_lut(imp.processor())):
        _write_16gs(imp, path)                                     # :62
    else:
        png_image_writer.write(buffered_image(imp), path)          # :64


def _is_alpha(label) -> bool:
    """`"alpha".equalsIgnoreCase(sliceLabel)`, `:55`.

    The literal is the **receiver**, so a null label answers `false` rather than throwing —
    which is the whole of why ij1 wrote it round that way and why this is not
    `label.lower() == "alpha"`. `ImagePlus.slice_label` returns `None` for a stack whose
    slices were never labelled, which is most of them.
    """
    return label is not None and str(label).lower() == "alpha"


def buffered_image(imp):
    """`ImagePlus.getBufferedImage`, ImagePlus.java:606-611.

    Lives here rather than on `ImagePlus` because this is its first and only caller in the
    port, and because what it returns is a `png_image_writer.BufferedImage` — a value object
    that exists for the encoder's sake. A method on `ImagePlus` returning one of those would
    be the facade knowing about a JDK stand-in.
    """
    if is_composite(imp):                                          # :607
        # `new ColorProcessor(getImage())` — a pixel grab off the display image, which is
        # already composited, and then `ImageProcessor.getBufferedImage`'s TYPE_INT_RGB.
        # `display_argb` is this port's `getImage()`; the alpha bits it carries are dropped
        # by the colour type, exactly as `g.drawImage` into a TYPE_INT_RGB drops them.
        return png_image_writer.BufferedImage(
            png_image_writer.TYPE_INT_RGB, imp.display_argb())     # :608
    return _processor_buffered_image(imp.processor())              # :610


def _processor_buffered_image(plane):
    """The four `ImageProcessor.getBufferedImage` overrides, as one dispatch on the plane.

    ADR 0007 folded the processor hierarchy into one `Plane`, so ij1's four methods are four
    arms here. The order is ij1's own class hierarchy read from the leaves: RGB has no
    override to take, 16- and 32-bit convert to 8-bit first, and the 8-bit fork is the one
    that decides between a grey PNG and a palette one.
    """
    if plane.image_type == image_plus_mod.COLOR_RGB:               # ImageProcessor:2224-2229
        return png_image_writer.BufferedImage(png_image_writer.TYPE_INT_RGB, plane.pixels)
    if plane.bit_depth != 8:                                       # ShortProcessor:169,
        plane = image_processor.convert_to_byte(plane, True)       # FloatProcessor:232
    if _is_default_lut(plane):                                     # ByteProcessor:126
        return png_image_writer.BufferedImage(
            png_image_writer.TYPE_BYTE_GRAY,
            np.ascontiguousarray(plane.pixels, dtype=np.uint8))    # :127-130
    return png_image_writer.BufferedImage(                         # :132
        png_image_writer.INDEX_COLOR_MODEL,
        np.ascontiguousarray(plane.pixels, dtype=np.uint8),
        _palette(plane))


def _is_default_lut(plane) -> bool:
    """`ImageProcessor.isDefaultLut()` on a `Plane` — `lut.Lut.is_default`'s rule, reused.

    The rule is not restated: a second spelling of *the identity ramp* is how the two would
    drift. What is here is the carrier — `Plane.palette` is the `(n, 3)` array and
    `Lut.is_default` wants a `Lut` — and the `None` arm, which is ij1's
    `makeDefaultColorModel()` at `ImageProcessor.java:388-389` and answers **true**.

    **An RGB plane answers `false`, and that arm was missing until
    [#628](https://github.com/aseeber/PyFiji/issues/628).** `:390-392` is
    `IndexColorModel icm = getIndexColorModel(); if (icm==null) return false;`, and
    `ColorProcessor.createColorModel` (`ColorProcessor.java:61`) sets
    `new DirectColorModel(24, 0xff0000, 0xff00, 0xff)` — so `makeDefaultColorModel` never
    runs for an RGB processor and the method **returns false before it looks at a ramp**.

    ADR 0007 folds the four processors into one `Plane`, and that `Plane` hands an RGB
    processor the *identity ramp* as its palette — so the fall-through below found a default
    LUT and said so, which is a true statement about the array and a false one about ij1.
    The `None` arm was not the defect; the arm that reads the array was, and no amount of
    care about `None` would have found it.

    It was inert in `PNG_Writer` and that is why it survived. Both of this module's callers
    reach it only after `COLOR_RGB` has been decided elsewhere —
    `_processor_buffered_image` forks on it one statement earlier, and `write_image`'s `:61`
    arm requires `bit_depth()==16` — so no PNG byte moves either way, which
    `tests/test_png_writer.py` now asserts. `JpegWriter.java:51` has no such guard in front
    of it, and an RGB image with no overlay went down the `TYPE_BYTE_GRAY` arm and came out
    as a one-component JPEG where Fiji wrote three.
    """
    if plane.image_type == image_plus_mod.COLOR_RGB:               # :390-392
        return False
    if plane.palette is None:
        return True
    return lut_mod.Lut(plane.palette).is_default()


def _palette(plane) -> np.ndarray:
    """The processor's `IndexColorModel` as `(256, 3)`, or a refusal naming the map size."""
    palette = np.ascontiguousarray(plane.palette, dtype=np.uint8)
    if palette.shape != (256, 3):
        raise NotTranscribed(
            f"PyFiji has no PNG encoding for an 8-bit image whose LUT has "
            f"{palette.shape[0]} entries — the JDK writes a PLTE of exactly the map size and "
            f"takes the IHDR bit depth from the colour model rather than from the entry "
            f"count, and docs/wayfinder/png-reference.tsv measures only 256 at 8; ij1's own "
            f"LUTs are 256 and a shorter one arrives only from a file "
            f"(see lut.Lut.__post_init__)")
    return palette


def _write_four_channels_with_alpha(imp, path) -> None:
    """PNG_Writer.writeFourChannelsWithAlpha, PNG_Writer.java:67-78.

    Four 8-bit slices become one `TYPE_INT_ARGB`, and `cp.setChannel(channel, bp)` at `:73`
    is the one place in ij1 that writes the **alpha** byte of a `ColorProcessor`'s packed
    int: `ColorProcessor.setChannel` masks one byte and leaves the other three, and channel
    4 is the top one. `raster.setDataElements` at `:76` then stores those ints into the
    ARGB raster unchanged, so the alpha the user painted into slice 4 is the alpha in the
    file.

    **The guard at `:55` reads the fourth slice's label and this method reads all four
    slices in stack order**, so a four-slice *hyperstack* arranged as 2 channels x 2 frames
    takes the same arm as a plain four-slice stack. `position_from_index` is how one linear
    index becomes the triple `processor` wants, which is `ImageStack.getProcessor(n)`'s own
    indexing.
    """
    from pyfiji.ij1 import color_processor

    packed = np.zeros((imp.height, imp.width), dtype=np.uint32)    # :70-71
    for channel in range(1, 5):                                    # :72
        plane = imp.processor(*imp.position_from_index(channel))   # :73
        packed = color_processor.set_channel(
            packed, channel, np.ascontiguousarray(plane.pixels, dtype=np.uint8))
    png_image_writer.write(                                        # :74-77
        png_image_writer.BufferedImage(png_image_writer.TYPE_INT_ARGB, packed), path)


def _write_image_with_transparency(imp, path, transparent_index) -> None:
    """PNG_Writer.writeImageWithTransparency, PNG_Writer.java:80-99.

    Eighteen statements that amount to one: take the processor's palette, hand it back with
    one index marked transparent, and put the same pixels under it. `:86-91` reads the three
    channels into arrays of **256** whatever the map size is, so a shorter LUT is zero-padded
    rather than refused — which is a difference from `_palette` above and is ij1's, though
    `:96`'s `System.arraycopy` over `biPixels.length` is what would actually decide a short
    palette's fate and nothing here can produce one.

    The transparency is spent entirely inside the encoder: `png_image_writer` moves the
    marked entry to index 0, remaps every pixel after it and writes a one-byte `tRNS`. That
    is the JDK's doing and not ij1's, and it is measured across four transparent indices in
    `docs/wayfinder/png-reference.tsv`'s `palt` cases.
    """
    plane = imp.processor()                                        # :83
    png_image_writer.write(                                        # :92-98
        png_image_writer.BufferedImage(
            png_image_writer.INDEX_COLOR_MODEL,
            np.ascontiguousarray(plane.pixels, dtype=np.uint8),    # :96
            _palette(plane), int(transparent_index)),
        path)


def _write_16gs(imp, path) -> None:
    """PNG_Writer.write16gs, PNG_Writer.java:101-106.

    `ShortProcessor.get16BitBufferedImage:173-180` is an `arraycopy` of the **raw** 16-bit
    pixels into a `TYPE_USHORT_GRAY` raster — no display range, no scaling, no LUT. So this
    arm is the only one of the five that writes what is in the array rather than what is on
    the screen, and `:61`'s `isDefaultLut()` guard is what keeps a false-colour 16-bit image
    off it: that image goes to `:64` instead and comes out scaled to 8 bits with a palette.
    """
    plane = imp.processor()                                        # :102
    png_image_writer.write(                                        # :103-105
        png_image_writer.BufferedImage(
            png_image_writer.TYPE_USHORT_GRAY,
            np.ascontiguousarray(plane.pixels, dtype=np.uint16)),
        path)
