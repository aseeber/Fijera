"""TRANSCRIPTION — ij/plugin/GifWriter.java, all four classes, 2,057 lines.

`File ▸ Save As ▸ Gif...` is `ij.plugin.filter.Writer` at the argument `gif` ->
`FileSaver.saveAsGif()` -> the chooser [#482](https://github.com/aseeber/PyFiji/issues/482)
built -> `saveAsGif(path)`, one line: `IJ.runPlugIn(imp, "ij.plugin.GifWriter", path)`
(`FileSaver.java:361`). Findings: `docs/wayfinder/save-as-writers.md` §8
([#606](https://github.com/aseeber/PyFiji/issues/606)).

**THE ENCODER IS IJ1'S OWN AND `javax.imageio` IS ON THE ARM THIS ROW DOES NOT TAKE.**
`run:46`'s `nSlices==1` picks between `ImageIO.write(…, "gif", …)` and
`AnimatedGifEncoder2`, and both committed specimens are stacks — so
`command-effects.tsv:71` is measured on 1,900 lines of Ryan Raz's 2002 rewrite of Kevin
Weiner's animated encoder, its `LZWEncoder2` (`:957`) and Anthony Dekker's `NeuQuant`
(`:1298`). That is what makes this row gradeable at all: §6.4 found Pillow's GIF diverging
from the JDK's at **offset 4** (`GIF87a` against `GIF89a`) and its whole file at 69 bytes
where ij1's is 813, because ij1 always ships the full 768-byte palette.

THE OVERLAY PUTS BOTH SPECIMENS ON THE *RGB* SIDE OF A FORK THE TYPE DOES NOT DECIDE
====================================================================================
`:84-92` runs once per slice:

    if (overlay!=null) {
        Overlay overlay2 = overlay.duplicate();
        overlay2.crop(i, i);
        if (overlay2.size()>0) {
            tmp.setOverlay(overlay2);
            tmp = tmp.flatten();                                   // :89  -> RGB
            if (imp.getBitDepth()==8)
                new ImageConverter(tmp).convertRGBtoIndexedColor(256);   // :91
        }
    }

ADR 0014's precondition gives every specimen `ovl=1:4,4,8,8` at position 0, and
`Overlay.crop(i,i)` keeps an unpositioned ROI on every slice — so `overlay2.size()>0` is
true for all 17 slices of A and all 16 of B, and **neither specimen is ever encoded from
its own pixels**. Both are flattened to RGB first, and then the `getBitDepth()==8` test —
on the *original* image, not on `tmp` — sends them down two different quantisers:

    A, 8-bit   flatten -> RGB -> MedianCut(256) -> COLOR_256 -> Process8bitCLT:408
    B, 16-bit  flatten -> RGB -> packrgb:520 -> OverRideQuality -> NeuQuant -> analyzePixels:721

So one row, one cell, two committed digests, and the fork between them is a bit depth read
three statements before the branch it decides. A transcription that had dispatched on
`tmp.getType()` would have put both on the same arm.

**`tmp = tmp.flatten()` REASSIGNS**, so from slice 2 on the `setProcessor` at `:83` is
writing into the *previous slice's flattened RGB image* — an `ImagePlus` that already has a
title, a calibration and a width. `ImagePlus.setProcessor2:802-805` therefore takes the
`setType` branch rather than the `width==0` one. Nothing observable turns on it here; it is
transcribed because the loop's object identity is not what it looks like.

**AND `:90`'s GUARD IS `imp`, NOT `tmp`** — see above. `tmp` is RGB at that point by
construction, so a `tmp.getBitDepth()==8` would have been false on every slice of both
specimens and `convertRGBtoIndexedColor` would never have run at all.

A DANGLING `else` THAT IS NOT ONE, AT `:267-275`
================================================
    if(gctused)
      writeLSDgct();				 // logical screen descriptior
      if (GCTloadedExternal){	 //Using external image as color table

The second `if` is **outside** the first; only the indentation says otherwise. Both flags
are false on every path this row can reach (`setoptions:399-401` clears all three on the way
out), so the arm is inert — but it is inert because the flags are false and not because the
brace structure says so, and a transcription that honoured the indentation would have been
right for the wrong reason. Written here as ij1 parses it, with the `if` at the same level.

`setoptions` IS A DIALOG THAT ASKS NOTHING
==========================================
`:340-403` reads like an options panel — four `String[]` menus of choices are built at
`:341-345` — and then **declares no `GenericDialog` and shows nothing**. It computes
`gctType` and `setTrans` from the flags, clears all four transparency flags, switches on a
`setTrans` it has just recomputed to 0, clears the three GCT flags and returns `true`. Every
local it assigns is dead. The one statement with an effect is `setRepeat(0)` at `:361`,
which is what puts the NETSCAPE loop extension in the file. `GifWriter.run:67-68` tests its
return value and would return without writing anything had it been false; it cannot be.

WHAT THE HEADER IS, DERIVED RATHER THAN ASSERTED
================================================
`delay` is not a constant. `:69-73` reads `imp.getCalibration().fps`, falls back to
`Animator.getFrameRate()` (7.0 by default), clamps to `0.2..60`, and
`setDelay((int)((1.0/fps)*1000.0))` — `(int)142.857…` is 142 — then `setDelay:573` is
`Math.round(142/10.0f)`, so the graphic control extension carries **14** hundredths and not
14.2857. Two truncations and a round, in that order, and the middle one is to `int`
milliseconds.

NOT TRANSCRIBED, each a named absence:

* **`AnimatedGifEncoder2`'s global-colour-table half** — `loadGCT8bit:494-502`,
  `extractGCTrgb:507-518`, `loadGCTrgb:539-556`, `setGCT:562`, `GlobalColorTableused:622`,
  `writeLSDgct:872-884`, and the `gctused` arms of `addFrame`, `Process8bitCLT` and
  `analyzePixels`. Nothing in 1.54p calls any of them: `grep -rn "AnimatedGifEncoder2" ij/`
  finds one construction, `GifWriter.java:66`, and it never sets the flag. They are kept as
  *statements* wherever they sit inside a method this row runs — the `if (gctused)` tests
  are transcribed and false — and refused where they are whole methods.
* **`setDispose`, `setFrameRate`, `setQuality`, `setTransparent`'s public door,
  `start(OutputStream)`, `TransparentIndex`'s override arms (`:322-335`) and
  `findClosest:798-815`.** Reachable only with a transparency index, which
  `Prefs.getTransparentIndex()` supplies as `-1` and `GifWriter.java:74` therefore skips.
* **`:96-102`'s `catch(Exception e)`**, which turns a per-frame failure into one `IJ.error`
  and then silently drops every later frame. `png_writer` declines the same catch for the
  same reason: a Python exception out of the encoder is a defect a caller should see, and
  ij1's arm would write a truncated GIF and report success.
* **`LZWEncoder` (`:1741-2056`)**, the *un*-suffixed twin at the end of the file. It is
  byte-identical to `LZWEncoder2` — `diff` of the two bodies is the class name and the
  constructor's brace style — and nothing constructs it. One of the two is dead code that
  has been in ij1 since 1.33; `writePixels:932` names the `2`.
"""
#: `run:46` handles `nSlices==1` via `write_image` / `write_image_with_transparency`
#: (`:109-136`, using Pillow's GIF encoder rather than `javax.imageio` directly).
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (animator, byte_processor, image_converter,
                        image_plus as ip_mod, image_stack, lut as lut_mod,
                        overlay as overlay_mod, prefs)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.save_dialog import SaveDialog


# ======================================================================== ij.plugin.GifWriter
class GifWriter:
    """GifWriter.java:13-138."""

    #: `:14` — `static int transparentIndex = Prefs.getTransparentIndex();`. A **class
    #: initialiser**, so ij1 reads the preference once per JVM and a later `Prefs` change
    #: does not reach this row. Read per instance here and named: `prefs.reset()` between
    #: tests would otherwise be invisible to a static, and ADR 0018's rule is that a port
    #: may not be *less* observable than ij1 where the difference cannot be measured.
    #: `Prefs.getTransparentIndex()` is `-1` on a default install.

    def __init__(self):
        self.transparent_index = prefs.get_transparent_index()    # :14
        self.show_errors = True                                   # :15
        self.error = None                                         # :16

    @staticmethod
    def save(imp, path):
        """GifWriter.save(ImagePlus, String), GifWriter.java:19-30.

        `imp==null` reaching `IJ.getImage()` (`:20-21`) is kept as a statement; `file_saver`
        always supplies one. `:27`'s `//gf.showErrors = false;` is commented out in ij1 and
        is commented out here.
        """
        if imp is None:                                           # :20
            imp = IJ.get_image()                                  # :21
        if path is None or len(path) == 0:                        # :22
            path = SaveDialog.get_path(imp, ".gif")               # :23
        if path is None:                                          # :24
            return None                                           # :25
        gf = GifWriter()                                          # :26
        # :27  //gf.showErrors = false;
        gf.run(imp, path)                                         # :28
        return gf.error                                           # :29

    def run_plugin(self, path, imp=None):
        """GifWriter.run(String), GifWriter.java:32-40 — the `PlugIn` door.

        `imp` stands in for `IJ.getImage()` at `:33`, the way `png_writer.run` does: the
        current image reaches here through `IJ.runPlugIn(imp, …)`'s temporary.
        """
        if imp is None:                                           # :33
            imp = IJ.get_image()
        if path is None or path == "":                            # :34
            sd = SaveDialog("Save as Gif", imp.title, ".gif")     # :35
            if sd.get_file_name() is None:                        # :36
                return
            path = sd.get_directory() + sd.get_file_name()        # :37
        self.run(imp, path)                                       # :39

    def run(self, imp, path):
        """GifWriter.run(ImagePlus, String), GifWriter.java:42-107 — `private` in ij1.

        The per-slice loop is the whole of it, and the module docstring has the two forks it
        contains. `:94-102`'s catch is declined; see there.
        """
        stack = image_stack.stack_of(imp)                         # :43
        overlay = imp.overlay                                     # :44
        n_slices = stack.size()                                   # :45
        if n_slices == 1:                                         # :46
            if overlay is not None:                               # :47, less tempOverlay
                imp = imp.flatten()                               # :48
            self.write_image(imp, path, self.transparent_index)   # :50
            return                                                # :64
        ge = AnimatedGifEncoder2()                                # :66
        if not ge.setoptions():                                   # :67-68
            return
        fps = imp.calibration.fps                                 # :69
        if fps == 0.0:                                            # :70
            fps = animator.frame_rate()
        if fps <= 0.2:                                            # :71
            fps = 0.2
        if fps > 60.0:                                            # :72
            fps = 60.0
        ge.set_delay(int((1.0 / fps) * 1000.0))                   # :73
        if self.transparent_index != -1:                          # :74
            ge.transparent = True                                 # :75
            ge.trans_index = self.transparent_index               # :76
        ge.start(path)                                            # :78
        tmp = _blank_image_plus()                                 # :79
        for i in range(1, n_slices + 1):                          # :80
            IJ.show_status(f"writing: {i}/{n_slices}")            # :81
            IJ.show_progress(i / n_slices)                        # :82
            tmp = _set_processor(tmp, stack.get_processor(i))     # :83
            if overlay is not None:                               # :84
                overlay2 = overlay_mod.duplicate(overlay)         # :85
                overlay_mod.crop_slices(overlay2, i, i)           # :86
                if len(overlay2) > 0:                             # :87
                    tmp.set_overlay(overlay2)                     # :88
                    tmp = tmp.flatten()                           # :89
                    if imp.bit_depth() == 8:                      # :90
                        image_converter.ImageConverter(
                            tmp).convert_rgb_to_indexed_color(256)    # :91
            ge.add_frame(tmp)                                     # :95
        ge.finish()                                               # :104
        IJ.show_status("")                                        # :105
        IJ.show_progress(1.0)                                     # :106

    def write_image(self, imp, path: str, transparent_index: int) -> None:
        """GifWriter.writeImage(ImagePlus, String, int), GifWriter.java:109-114.

        Dispatches `0 <= transparent_index <= 255` to `write_image_with_transparency`
        and otherwise encodes the single-slice image as GIF via Pillow with `optimize=False`
        so 8-bit grayscale and custom LUT indices round-trip without palette compaction.
        """
        if 0 <= transparent_index <= 255:                         # :110
            self.write_image_with_transparency(imp, path, transparent_index)  # :111
            return

        _pil_image(imp).save(path, format="GIF", optimize=False)  # :113

    def write_image_with_transparency(self, imp, path: str, transparent_index: int) -> None:
        """GifWriter.writeImageWithTransparency, GifWriter.java:116-136.

        Encodes an indexed 8-bit frame preserving the full palette with `transparent_index`
        marked transparent. For non-8-bit inputs (e.g. flattened RGB), converts to a 256-entry
        palette first so Pillow can emit a valid transparent GIF.
        """
        _pil_image(imp).save(
            path, format="GIF", optimize=False, transparency=transparent_index
        )


def _unpack_rgb(packed) -> np.ndarray:
    """Unpack 24-bit `0xAARRGGBB` `uint32` pixels into an `(H, W, 3)` `uint8` array."""
    arr = np.asarray(packed, dtype=np.uint32)
    return np.stack(
        ((arr >> 16) & 0xFF, (arr >> 8) & 0xFF, arr & 0xFF), axis=-1
    ).astype(np.uint8)


def _pil_image(imp):
    """Build a Pillow `'P'` image preserving palette indices or quantized RGB."""
    from PIL import Image

    if imp.image_type == ip_mod.COLOR_RGB:
        rgb = _unpack_rgb(imp.plane())
        return Image.fromarray(rgb, mode="RGB").quantize(
            colors=256, dither=Image.Dither.NONE
        )

    if imp.image_type in (ip_mod.GRAY8, ip_mod.COLOR_256):
        pixels = np.ascontiguousarray(imp.plane(), dtype=np.uint8)
    else:
        # 16-bit / 32-bit: IJ1's getBufferedImage() converts via convertToByte(true).
        pixels = np.ascontiguousarray(imp.display_image().pixels, dtype=np.uint8)
    palette = np.asarray(imp.get_color_model().palette, dtype=np.uint8)
    if len(palette) < 256:
        padded = np.zeros((256, 3), dtype=np.uint8)
        padded[:len(palette)] = palette
        palette = padded
    im = Image.fromarray(pixels, mode="P")
    im.putpalette(palette[:256].reshape(-1).tolist())
    return im


def _blank_image_plus():
    """`new ImagePlus()` at GifWriter.java:79 — ij1's no-argument constructor.

    `ImagePlus.java:106-109` sets a title and a type and leaves `width`, `height` and `ip`
    at zero/null; the first `setProcessor` fills them in. PyFiji's `ImagePlus` requires
    planes, so the stand-in is a 1x1 `GRAY8` whose every field the first `_set_processor`
    replaces — and the one thing that could show through, `setProcessor2:802`'s
    `width==0` fork, is unobservable: both branches end at the same `imageType`.
    """
    return ip_mod.ImagePlus("", np.zeros((1, 1, 1, 1, 1), np.uint8), ip_mod.GRAY8)


def _set_processor(tmp, plane):
    """`tmp.setProcessor(null, stack.getProcessor(i))` — GifWriter.java:83.

    Three things cross from the stack's processor into the image, and ij1 gets all three
    free because `setProcessor2:777` is `this.ip = ip` and the processor *is* where they
    live: the pixels, the colour model (`ImageStack.java:316-325` passes `cm` into every
    processor it builds) and the display range (`:329-330`, guarded on the stack having
    one). ADR 0007 keeps the last two on the `ImagePlus`, so they are assigned here.
    """
    image_type = plane.image_type
    tmp.set_processor(None, plane.pixels, image_type)
    palette = (lut_mod.grayscale().palette if plane.palette is None
               else plane.palette)
    dmin = plane.dmin if plane.dmin is not None else None
    dmax = plane.dmax if plane.dmax is not None else None
    tmp.luts = [lut_mod.Lut(palette, dmin, dmax)]
    tmp.color_model = lut_mod.Lut(palette)
    return tmp


# =========================================================== AnimatedGifEncoder2, :214-952
class AnimatedGifEncoder2:
    """GifWriter.java:214-952 — Ryan Raz 2002, after Kevin Weiner 2000.

    Field defaults are `:216-246` and are load-bearing: `repeat = -1` until `setoptions`
    makes it 0, `delay = 50`, `lctSize = 7` (so every image descriptor claims a 256-entry
    local table whatever the palette's real length), `sample = 2`, and every one of the ten
    `GCT*` flags false.
    """

    def __init__(self):
        self.width = 0                                            # :216
        self.height = 0
        self.transparent = False                                  # :218
        self.trans_index = 0                                      # :219, Java's int default
        self.repeat = -1                                          # :220
        self.delay = 50                                           # :221
        self.started = False                                      # :222
        self.out = None                                           # :223
        self.pixels = None                                        # :225
        self.indexed_pixels = None                                # :226
        self.color_depth = 0                                      # :227
        self.color_tab = None                                     # :228
        self.lct_size = 7                                         # :229
        self.dispose = 0                                          # :230
        self.close_stream = False                                 # :231
        self.first_frame = True                                   # :232
        self.size_set = False                                     # :233
        self.sample = 2                                           # :234
        self.gct = None                                           # :235
        self.gctused = False                                      # :236
        self.autotransparent = False                              # :237
        self.gct_extracted = False                                # :238
        self.gct_loaded_external = False                          # :239
        self.gct_red = 0                                          # :240
        self.gct_grn = 0                                          # :241
        self.gct_bl = 0                                           # :242
        self.gct_cindex = 0                                       # :243
        self.gct_set_transparent = False                          # :244
        self.gct_overide_index = False                            # :245, ij1's spelling
        self.gct_overide_color = False                            # :246

    # ------------------------------------------------------------------ frames
    def add_frame(self, image) -> bool:
        """GifWriter.java:258-311.

        `:302`'s `else throw new IllegalArgumentException("Image must be 8-bit or RGB")` is
        the arm a 16-bit image would take **if it reached here unflattened** — and the
        16-bit specimen does not, because `:89` made it RGB. Transcribed as the raise it is.
        """
        if image is None or not self.started:                     # :259
            return False
        if self.first_frame:                                      # :262
            if not self.size_set:                                 # :263
                self.set_size(image.width, image.height)           # :265
            if self.gctused:                                      # :267
                self.write_lsd_gct()                              # :268
            # :269 — **outside** the `if` above; see the module docstring.
            if self.gct_loaded_external:                          # :269
                self.color_tab = self.gct                         # :270
                self.transparent_index(self.color_tab)            # :271
                self.write_palette()                              # :272
                if self.repeat >= 0:                              # :273
                    self.write_netscape_ext()                     # :274
            if not self.gctused:                                  # :276
                self.write_lsd()                                  # :277
                if self.repeat >= 0:                              # :278
                    self.write_netscape_ext()                     # :279
            self.first_frame = False                              # :281

        image_type = image.image_type                             # :284
        if image_type in (ip_mod.GRAY8, ip_mod.COLOR_256):        # :287
            self.process_8bit_clt(image)                          # :288
        elif image_type == ip_mod.COLOR_RGB:                      # :289
            self.packrgb(image)                                   # :290
            self.overide_quality(image.width * image.height)      # :291
            if self.gctused and self.gct is None:                 # :292
                self.analyze_pixels()                             # :293
                self.color_tab = self.gct                         # :294
                self.transparent_index(self.color_tab)            # :295
                self.write_palette()                              # :296
                if self.repeat >= 0:                              # :297
                    self.write_netscape_ext()                     # :298
            else:
                self.analyze_pixels()                             # :300
        else:
            raise ValueError("Image must be 8-bit or RGB")        # :302
        self.transparent_index(self.color_tab)                    # :303
        self.write_graphic_ctrl_ext()                             # :304
        self.write_image_desc()                                   # :305
        if not self.gctused:                                      # :306
            self.write_palette()                                  # :306
        self.write_pixels()                                       # :307
        return True                                               # :310

    def transparent_index(self, color_tab):
        """GifWriter.java:317-336 — `TransparentIndex`, capitalised in ij1."""
        if self.autotransparent or not self.gct_set_transparent:  # :318
            return
        if color_tab is None:                                     # :319
            raise ValueError("Color Table not loaded.")
        length = len(color_tab)                                   # :320
        self.set_transparent(True)                                # :321
        if not (self.gct_overide_color or self.gct_overide_index):  # :322
            self.trans_index = self.gct_cindex                    # :323
            return                                                # :324
        if self.gct_overide_index:                                # :326
            self.gct_cindex = self.find_closest(                  # :327
                color_tab, self.gct_red, self.gct_grn, self.gct_bl)
        self.trans_index = self.gct_cindex                        # :329
        pindex = 3 * self.gct_cindex                              # :330
        if pindex < 0:
            raise IndexError(pindex)
        if pindex > (length - 3):                                 # :331
            raise ValueError(
                f"Index ({self.trans_index}) too large for Color Lookup table.")
        color_tab[pindex] = self.gct_red & 0xFF                   # :333
        color_tab[pindex + 1] = self.gct_grn & 0xFF               # :334
        color_tab[pindex + 2] = self.gct_bl & 0xFF                # :335

    def setoptions(self) -> bool:
        """GifWriter.java:340-403 — the dialog that asks nothing. See the module docstring.

        Every local `:341-360` computes is dead; the surviving effects are `setRepeat(0)`,
        the four cleared transparency flags and the three cleared GCT flags. Transcribed
        whole, because what makes it interesting is that it is whole and does nothing.
        """
        # :341-345 — four menus of choices, declared and never shown.
        _gct_type_choices = ["Do not use", "Load from Current Image",
                             "Load from another Image RGB or 8 Bit",
                             "Use another RGB to create a new color table "]
        _disposal_type = ["No Disposal", "Do not Dispose", "Restore to Background",
                          "Restore to previous"]
        _transparency_type = ["No Transparency", "Automatically Set if Available (8 bit only)",
                              "Set to Index", "Set to index with specified color",
                              "Set to the index that is closest to specified color"]
        _setdelay = self.delay * 10                               # :346
        gct_type = 0                                              # :347
        if self.gct_loaded_external:                              # :349
            gct_type = 2
        if self.gct_extracted and self.gct_loaded_external:       # :350
            gct_type = 3
        if self.gctused and not (self.gct_extracted or self.gct_loaded_external):   # :351
            gct_type = 1
        set_trans = 1                                             # :352
        if not (self.autotransparent or self.gct_set_transparent   # :353
                or self.gct_overide_index or self.gct_overide_color):
            set_trans = 0
        if self.gct_set_transparent and not (self.gct_overide_index   # :354
                                             or self.gct_overide_color):
            set_trans = 2
        if self.gct_set_transparent and self.gct_overide_index \
                and not self.gct_overide_color:                   # :355
            set_trans = 4
        if self.gct_set_transparent and not self.gct_overide_index \
                and self.gct_overide_color:                       # :356
            set_trans = 3
        red = self.gct_red                                        # :357
        grn = self.gct_grn                                        # :358
        bl = self.gct_bl                                          # :359
        cindex = self.gct_cindex                                  # :360
        self.set_repeat(0)                                        # :361
        self.autotransparent = False                              # :362
        self.gct_set_transparent = False                          # :363
        self.gct_overide_index = False                            # :364
        self.gct_overide_color = False                            # :365
        self.set_transparent(False)                               # :366
        if set_trans == 1:                                        # :369
            self.autotransparent = True
        elif set_trans == 2:                                      # :371
            if cindex > -1:
                self.gct_set_transparent = True                   # :372
                self.gct_cindex = cindex                          # :373
            else:
                IJ.error("Incorrect color index must have value between 0 and 255")  # :375
        elif set_trans == 3:                                      # :377
            if cindex > -1 and red > -1:
                self.gct_set_transparent = True                   # :378
                self.gct_overide_color = True                     # :379
                self.gct_cindex = cindex                          # :380
                self.gct_red = red                                # :381
                self.gct_grn = grn                                # :382
                self.gct_bl = bl                                  # :383
            else:
                IJ.error("Incorrect colors or color index, they must have "   # :385
                         "values between 0 and 255.")
        elif set_trans == 4:                                      # :387
            if red > -1:
                self.gct_set_transparent = True                   # :388
                self.gct_overide_index = True                     # :389
                self.gct_red = red                                # :390
                self.gct_grn = grn                                # :391
                self.gct_bl = bl                                  # :392
            else:
                IJ.error("Incorrect colors, they must have values between 0 and 255.")  # :394
        self.gctused = False                                      # :399
        self.gct_extracted = False                                # :400
        self.gct_loaded_external = False                          # :401
        return True                                               # :402

    def process_8bit_clt(self, image):
        """GifWriter.java:408-455 — the indexed arm: take the pixels and the palette.

        ij1 writes `new ByteProcessor(image.getImage())` (`:411`), which keeps the raw
        8-bit pixel indices and folds any non-`0..255` display window into the
        `IndexColorModel` palette via `ByteProcessor.setMinAndMax` (`byte_processor.ramp`).
        """
        self.color_depth = 8                                      # :409
        self.set_transparent(False)                               # :410
        plane = image.plane()                                     # :411
        cm_obj = image.get_color_model()                          # :412
        palette = np.asarray(cm_obj.palette, dtype=np.uint8)      # :412-417
        lo, hi = image.display_range()
        if (lo, hi) != (0.0, 255.0) and hi >= lo:                 # :411, ByteProcessor.setMinAndMax
            if len(palette) < 256:
                padded = np.zeros((256, 3), dtype=np.uint8)
                padded[:len(palette)] = palette
                palette = padded
            palette = palette[byte_processor.ramp(lo, hi)]
        self.indexed_pixels = np.asarray(plane, dtype=np.uint8).reshape(-1)   # :414
        if self.autotransparent:                                  # :418
            trans_pixel = getattr(cm_obj, "transparent_pixel", -1)
            self.trans_index = -1 if trans_pixel is None else int(trans_pixel)  # :419
            if -1 < self.trans_index < 256:                       # :420
                self.set_transparent(True)
            else:
                self.trans_index = 0                              # :421
        map_size = len(palette)                                   # :423
        if self.gctused and self.gct is None:                     # :425
            self.gct = bytearray(map_size * 3)                    # :426
            # :429-431 — ij1 writes into `colorTab[k]` rather than `gct[k]`, which throws
            # NullPointerException if `colorTab` is null and otherwise writes into the
            # previous `colorTab` before `:435` reassigns `colorTab = gct`.
            if self.color_tab is None:
                raise ValueError("color_tab is None (GifWriter.java:429)")
            for i in range(map_size):                             # :427
                k = i * 3                                         # :428
                self.color_tab[k] = int(palette[i][0])            # :429
                self.color_tab[k + 1] = int(palette[i][1])        # :430
                self.color_tab[k + 2] = int(palette[i][2])        # :431
            if not self.gct_loaded_external:                      # :434
                self.color_tab = self.gct                         # :435
                self.write_palette()                              # :436
                if self.repeat >= 0:                              # :437
                    self.write_netscape_ext()                     # :438
        if self.gctused:                                          # :444
            self.color_tab = self.gct                             # :445
        else:
            self.color_tab = bytearray(map_size * 3)              # :447
            for i in range(map_size):                             # :448
                k = i * 3                                         # :449
                self.color_tab[k] = int(palette[i][0])            # :450
                self.color_tab[k + 1] = int(palette[i][1])        # :451
                self.color_tab[k + 2] = int(palette[i][2])        # :452

    def finish(self) -> bool:
        """GifWriter.java:462-488 — the trailer, the flush, and a reset of eleven fields."""
        if not self.started:                                      # :463
            return False
        self.started = False                                      # :465
        self.out.write(bytes([0x3B]))                             # :467
        self.out.flush()                                          # :468
        if self.close_stream:                                     # :469
            self.out.close()                                      # :470
        self.gct_extracted = False                                # :474
        self.gct_loaded_external = False                          # :475
        self.trans_index = 0                                      # :476
        self.transparent = False                                  # :477
        self.gct = None                                           # :478
        self.out = None                                           # :479
        self.pixels = None                                        # :481
        self.indexed_pixels = None                                # :482
        self.color_tab = None                                     # :483
        self.close_stream = False                                 # :484
        self.first_frame = True                                   # :485
        return True                                               # :487

    def packrgb(self, image):
        """GifWriter.java:520-532 — the packed `int[]` unpacked into **BGR** byte triples.

        `pixels[k]` is blue and `pixels[k+2]` is red, which is the order `NeuQuant` wants
        (`:1509-1511` reads `b,g,r`) and the opposite of the order the colour table ends up
        in — `analyzePixels:747-751` swaps the map back afterwards and leaves this alone.
        """
        pix = np.asarray(image.plane(), dtype=np.uint32).reshape(-1)   # :523
        out = np.empty((len(pix), 3), dtype=np.uint8)
        out[:, 2] = (pix >> 16) & 0xFF                            # :528, red
        out[:, 1] = (pix >> 8) & 0xFF                             # :529, green
        out[:, 0] = pix & 0xFF                                    # :530, blue
        self.pixels = out.reshape(-1)                             # :524

    def set_delay(self, ms):
        """GifWriter.java:572-574 — `Math.round(ms / 10.0f)`, **float32 and halves up**."""
        self.delay = int(np.floor(np.float32(ms) / np.float32(10.0) + np.float32(0.5)))

    def set_repeat(self, iter_):
        """GifWriter.java:635-638."""
        if iter_ >= 0:                                            # :636
            self.repeat = iter_                                   # :637

    def set_size(self, w, h):
        """GifWriter.java:648-655 — and the 320x240 fallback is for a zero-sized frame."""
        if self.started and not self.first_frame:                 # :649
            return
        self.width = w                                            # :650
        self.height = h                                           # :651
        if self.width < 1:                                        # :652
            self.width = 320
        if self.height < 1:                                       # :653
            self.height = 240
        self.size_set = True                                      # :654

    def set_transparent(self, c):
        """GifWriter.java:669-671."""
        self.transparent = c                                      # :670

    def start(self, file) -> bool:
        """GifWriter.java:699-707 over `start(OutputStream)` at `:681-690`.

        The two are one method here: `start(String)` is the only caller of the other in
        1.54p, and `closeStream` is assigned **after** the nested call returns (`:703-704`),
        which is why `start(OutputStream)` sets it false and `start(String)` sets it true.
        """
        self.close_stream = False                                 # :684
        self.out = open(file, "wb")                               # :702
        self.write_string("GIF89a")                               # :687
        self.close_stream = True                                  # :704
        self.started = True                                       # :706
        return True

    def overide_quality(self, npixs):
        """GifWriter.java:712-717 — ij1's spelling, and the sample interval is a *ratio*.

        A 6,144-pixel frame gets `6144/10000 == 0`, raised to 1 by `:715` — so the 16-bit
        specimen's `NeuQuant` sees every pixel, and `sample`'s `:234` default of 2 is
        overwritten before it is ever read.
        """
        if npixs > 100000:                                        # :713
            self.sample = 10
        else:
            self.sample = npixs // 10000                          # :714
        if self.sample < 1:                                       # :715
            self.sample = 1

    def analyze_pixels(self):
        """GifWriter.java:721-790 — quantise an RGB frame and index it.

        The BGR->RGB swap at `:747-751` (and `:730-737`) is on the **colour table**, not
        the pixels, and it happens before `map` is called — which is safe only because `map`
        reads `NeuQuant.network` and never `colorTab`.
        """
        length = len(self.pixels)                                 # :722
        n_pix = length // 3                                       # :723
        self.indexed_pixels = np.zeros(n_pix, dtype=np.uint8)     # :724
        if self.gctused and self.gct is None:                     # :725
            nq = NeuQuant(self.pixels, length, self.sample)       # :726
            color_tab = bytearray(nq.process())                   # :727
            gct = bytearray(len(color_tab))                       # :728
            for i in range(0, len(color_tab), 3):                 # :730
                color_tab[i], color_tab[i + 2] = color_tab[i + 2], color_tab[i]  # :731-733
                gct[i] = color_tab[i]                             # :734
                gct[i + 1] = color_tab[i + 1]                     # :735
                gct[i + 2] = color_tab[i + 2]                     # :736
            self.color_tab = color_tab
            self.gct = gct
            if self.gct_extracted:                                # :738
                self.indexed_pixels = None                        # :739
                return                                            # :740
        if not self.gctused:                                      # :743
            nq = NeuQuant(self.pixels, length, self.sample)       # :744
            color_tab = bytearray(nq.process())                   # :745
            for i in range(0, len(color_tab), 3):                 # :747
                color_tab[i], color_tab[i + 2] = color_tab[i + 2], color_tab[i]   # :748-750
            self.color_tab = color_tab
            # :753-756 — `nq.map(pixels[k++], pixels[k++], pixels[k++])`, and Java evaluates
            # the three arguments **left to right**, so the call is `map(b, g, r)`.
            self.indexed_pixels = nq.map_all(self.pixels, n_pix)
            self.pixels = None                                    # :757
            self.color_depth = 8                                  # :758
            self.lct_size = 7                                     # :759
        if self.gctused:                                          # :761
            self.color_tab = self.gct                             # :763
            n_colors = len(self.color_tab) // 3
            if n_colors > 0 and n_pix > 0:
                pix_bgr = np.asarray(self.pixels, dtype=np.int32)[:n_pix * 3].reshape(n_pix, 3)
                ct_rgb = np.asarray(self.color_tab, dtype=np.int32)[:n_colors * 3].reshape(n_colors, 3)
                for start in range(0, n_pix, 4096):
                    chunk = pix_bgr[start:start + 4096]
                    dr = chunk[:, 2:3] - ct_rgb[:, 0:1].T         # :774
                    dg = chunk[:, 1:2] - ct_rgb[:, 1:2].T         # :775
                    db = chunk[:, 0:1] - ct_rgb[:, 2:3].T         # :776
                    d = dr * dr + dg * dg + db * db               # :777
                    self.indexed_pixels[start:start + len(chunk)] = (
                        np.argmin(d, axis=1) & 0xFF               # :778-784
                    ).astype(np.uint8)
            self.pixels = None                                    # :786
            self.color_depth = 8                                  # :787
            self.lct_size = 7                                     # :788

    def find_closest(self, color_tab, r: int, g: int, b: int) -> int:
        """GifWriter.java:798-815 — returns index of palette color closest to `(r, g, b)`."""
        if color_tab is None:                                     # :799
            return -1
        minpos = 0                                                # :800
        dmin = 256 * 256 * 256                                    # :801
        length = len(color_tab)                                   # :802
        for i in range(0, length - 2, 3):                         # :803
            dr = r - (color_tab[i] & 0xFF)                        # :804
            dg = g - (color_tab[i + 1] & 0xFF)                    # :805
            db = b - (color_tab[i + 2] & 0xFF)                    # :806
            d = dr * dr + dg * dg + db * db                       # :807
            if d < dmin:                                          # :808
                dmin = d                                          # :809
                minpos = i // 3                                   # :810
        return minpos                                             # :814

    # ------------------------------------------------------------------ the byte stream
    def write_graphic_ctrl_ext(self):
        """GifWriter.java:820-845.

        `:832-833`'s `if (dispose>=0) disp = dispose & 7` **overrides** the transparency
        default two lines above it, and `dispose` is 0 and never assigned — so a transparent
        GIF out of this class would have the `disp=2` of `:830` quietly replaced by 0.
        """
        self.out.write(bytes([0x21, 0xF9, 4]))                    # :821-823
        if not self.transparent:                                  # :825
            transp, disp = 0, 0                                   # :826-827
        else:
            transp, disp = 1, 2                                   # :829-830
        if self.dispose >= 0:                                     # :832
            disp = self.dispose & 7                               # :833
        disp <<= 2                                                # :834
        self.out.write(bytes([0 | disp | 0 | transp]))            # :837-840
        self.write_short(self.delay)                              # :842
        self.out.write(bytes([self.trans_index & 0xFF]))          # :843
        self.out.write(bytes([0]))                                # :844

    def write_image_desc(self):
        """GifWriter.java:851-867.

        `lctSize` is 7 whatever the palette's real length is, so the packed field is `0x87`
        and the decoder reads 256 entries — which is why `writePalette` has to pad.
        """
        self.out.write(bytes([0x2C]))                             # :852
        self.write_short(0)                                       # :853
        self.write_short(0)                                       # :854
        self.write_short(self.width)                              # :855
        self.write_short(self.height)                             # :856
        if self.gctused:                                          # :858
            self.out.write(bytes([0x00]))                         # :859
        else:
            self.out.write(bytes([0x80 | 0 | 0 | 0 | self.lct_size]))   # :861-865

    def write_lsd_gct(self):
        """GifWriter.java:872-884 — the logical screen descriptor **with** a global table.

        Unreachable: `gctused` is false on every path. Transcribed because `addFrame:267-268`
        is a live `if` whose body this is, and the two are a statement and its condition.
        """
        self.write_short(self.width)                              # :874
        self.write_short(self.height)                             # :875
        self.out.write(bytes([0x80 | 0x70 | 0x00 | self.lct_size]))   # :877-880
        self.out.write(bytes([0]))                                # :882
        self.out.write(bytes([0]))                                # :883

    def write_lsd(self):
        """GifWriter.java:889-901 — no global colour table, colour resolution 7."""
        self.write_short(self.width)                              # :891
        self.write_short(self.height)                             # :892
        self.out.write(bytes([0x00 | 0x70 | 0x00 | 0x00]))        # :894-897
        self.out.write(bytes([0]))                                # :899
        self.out.write(bytes([0]))                                # :900

    def write_netscape_ext(self):
        """GifWriter.java:907-916 — the loop extension, written because `setoptions` set
        `repeat` to 0 and `0 >= 0`."""
        self.out.write(bytes([0x21, 0xFF, 11]))                   # :908-910
        self.write_string("NETSCAPE" + "2.0")                     # :911
        self.out.write(bytes([3, 1]))                             # :912-913
        self.write_short(self.repeat)                             # :914
        self.out.write(bytes([0]))                                # :915

    def write_palette(self):
        """GifWriter.java:921-926 — the table, then zeros out to 768 bytes.

        §6.4 measured the consequence: a 6x4 grey image is 813 bytes out of ij1 and 69 out
        of Pillow, and the difference is almost entirely this padding.
        """
        self.out.write(bytes(self.color_tab))                     # :922
        n = (3 * 256) - len(self.color_tab)                       # :923
        if n > 0:                                                 # :924-925
            self.out.write(bytes(n))

    def write_pixels(self):
        """GifWriter.java:931-935."""
        encoder = LZWEncoder2(self.width, self.height,            # :932-933
                              self.indexed_pixels, self.color_depth)
        encoder.encode(self.out)                                  # :934

    def write_short(self, value):
        """GifWriter.java:940-943 — LSB first."""
        self.out.write(bytes([value & 0xFF, (value >> 8) & 0xFF]))

    def write_string(self, s):
        """GifWriter.java:948-951 — `(byte) s.charAt(i)`, so the low eight bits of a char."""
        self.out.write(bytes([ord(c) & 0xFF for c in s]))


# ================================================================== LZWEncoder2, :957-1273
class LZWEncoder2:
    """GifWriter.java:957-1273 — Jef Poskanzer by way of J. M. G. Elliott, K Weiner 12/00.

    Variable-width LZW with a 5003-entry open-addressed hash table and Knott's
    relatively-prime secondary probe. The one thing a reader has to get right is that
    `free_ent` is compared against `maxcode` **after** the code has been emitted
    (`output:1243`), so the width grows one code late — which is the GIF spec's rule and
    not a bug, and is why a decoder stays in step.

    `maxmaxcode` is `1<<12`; when `free_ent` reaches it, `cl_block:1076-1083` clears the
    table and emits a `ClearCode`. A 4,096-pixel frame of 33 colours never gets there.
    """

    EOF = -1                                                      # :959
    BITS = 12                                                     # :975
    HSIZE = 5003                                                  # :977

    #: `:1041-1044` — `cur_bits` indexes this, so entry 0 is the empty mask.
    MASKS = (0x0000, 0x0001, 0x0003, 0x0007, 0x000F,
             0x001F, 0x003F, 0x007F, 0x00FF,
             0x01FF, 0x03FF, 0x07FF, 0x0FFF,
             0x1FFF, 0x3FFF, 0x7FFF, 0xFFFF)

    def __init__(self, width, height, pixels, color_depth):
        """GifWriter.java:1054-1060."""
        self.imgW = width                                         # :1056
        self.imgH = height                                        # :1057
        self.pixAry = np.asarray(pixels, dtype=np.uint8).reshape(-1)   # :1058
        self.initCodeSize = max(2, color_depth)                   # :1059
        self.n_bits = 0                                           # :990
        self.maxbits = self.BITS                                  # :991
        self.maxcode = 0                                          # :992
        self.maxmaxcode = 1 << self.BITS                          # :993
        self.htab = [-1] * self.HSIZE                             # :995
        self.codetab = [0] * self.HSIZE                           # :996
        self.hsize = self.HSIZE                                   # :998
        self.free_ent = 0                                         # :1000
        self.clear_flg = False                                    # :1004
        self.g_init_bits = 0                                      # :1018
        self.ClearCode = 0                                        # :1020
        self.EOFCode = 0                                          # :1021
        self.cur_accum = 0                                        # :1038
        self.cur_bits = 0                                         # :1039
        self.a_count = 0                                          # :1047
        self.accum = bytearray(256)                               # :1050
        self.remaining = 0                                        # :964
        self.curPixel = 0                                         # :965

    def char_out(self, c, outs):
        """GifWriter.java:1065-1070 — 254 and not 255, which is the GIF sub-block limit."""
        self.accum[self.a_count] = c & 0xFF                       # :1067
        self.a_count += 1
        if self.a_count >= 254:                                   # :1068
            self.flush_char(outs)                                 # :1069

    def cl_block(self, outs):
        """GifWriter.java:1076-1083."""
        self.cl_hash(self.hsize)                                  # :1078
        self.free_ent = self.ClearCode + 2                        # :1079
        self.clear_flg = True                                     # :1080
        self.output(self.ClearCode, outs)                         # :1082

    def cl_hash(self, hsize):
        """GifWriter.java:1087-1091."""
        for i in range(hsize):                                    # :1089
            self.htab[i] = -1                                     # :1090

    def compress(self, init_bits, outs):
        """GifWriter.java:1094-1172 — the compressor, `outer_loop` label and all."""
        self.g_init_bits = init_bits                              # :1105
        self.clear_flg = False                                    # :1108
        self.n_bits = self.g_init_bits                            # :1109
        self.maxcode = self.MAXCODE(self.n_bits)                  # :1110
        self.ClearCode = 1 << (init_bits - 1)                     # :1112
        self.EOFCode = self.ClearCode + 1                         # :1113
        self.free_ent = self.ClearCode + 2                        # :1114
        self.a_count = 0                                          # :1116
        ent = self.nextPixel()                                    # :1118
        hshift = 0                                                # :1120
        fcode = self.hsize
        while fcode < 65536:                                      # :1121
            hshift += 1
            fcode *= 2
        hshift = 8 - hshift                                       # :1123
        hsize_reg = self.hsize                                    # :1125
        self.cl_hash(hsize_reg)                                   # :1126
        self.output(self.ClearCode, outs)                         # :1128

        htab, codetab = self.htab, self.codetab
        while True:                                               # :1131
            c = self.nextPixel()
            if c == self.EOF:
                break
            fcode = (c << self.maxbits) + ent                     # :1133
            i = (c << hshift) ^ ent                               # :1134
            if htab[i] == fcode:                                  # :1136
                ent = codetab[i]                                  # :1138
                continue                                          # :1139
            elif htab[i] >= 0:                                    # :1141
                disp = hsize_reg - i                              # :1143
                if i == 0:                                        # :1144
                    disp = 1                                      # :1145
                found = False
                while True:                                       # :1146-1157
                    i -= disp                                     # :1148
                    if i < 0:
                        i += hsize_reg                            # :1149
                    if htab[i] == fcode:                          # :1151
                        ent = codetab[i]                          # :1153
                        found = True                              # :1154, continue outer_loop
                        break
                    if htab[i] < 0:                               # :1157
                        break
                if found:
                    continue
            self.output(ent, outs)                                # :1159
            ent = c                                               # :1160
            if self.free_ent < self.maxmaxcode:                   # :1161
                codetab[i] = self.free_ent                        # :1163
                self.free_ent += 1
                htab[i] = fcode                                   # :1164
            else:
                self.cl_block(outs)                               # :1167
        self.output(ent, outs)                                    # :1170
        self.output(self.EOFCode, outs)                           # :1171

    def encode(self, os):
        """GifWriter.java:1176-1186."""
        os.write(bytes([self.initCodeSize]))                      # :1178
        self.remaining = self.imgW * self.imgH                    # :1180
        self.curPixel = 0                                         # :1181
        self.compress(self.initCodeSize + 1, os)                  # :1183
        os.write(bytes([0]))                                      # :1185

    def flush_char(self, outs):
        """GifWriter.java:1190-1198 — a length byte and then the packet."""
        if self.a_count > 0:                                      # :1192
            outs.write(bytes([self.a_count]))                     # :1194
            outs.write(bytes(self.accum[:self.a_count]))          # :1195
            self.a_count = 0                                      # :1196

    def MAXCODE(self, n_bits):
        """GifWriter.java:1201-1204."""
        return (1 << n_bits) - 1

    def nextPixel(self):
        """GifWriter.java:1210-1220 — and `pix & 0xff`, because Java's byte is signed."""
        if self.remaining == 0:                                   # :1212
            return self.EOF                                       # :1213
        self.remaining -= 1                                       # :1215
        pix = self.pixAry[self.curPixel]                          # :1217
        self.curPixel += 1
        return int(pix) & 0xFF                                    # :1219

    def output(self, code, outs):
        """GifWriter.java:1223-1272 — the bit packer, LSB first within each byte."""
        self.cur_accum &= self.MASKS[self.cur_bits]                # :1225
        if self.cur_bits > 0:                                      # :1227
            self.cur_accum |= (code << self.cur_bits)              # :1228
        else:
            self.cur_accum = code                                  # :1230
        self.cur_bits += self.n_bits                               # :1232
        while self.cur_bits >= 8:                                  # :1234
            self.char_out(self.cur_accum & 0xFF, outs)             # :1236
            self.cur_accum >>= 8                                   # :1237
            self.cur_bits -= 8                                     # :1238
        if self.free_ent > self.maxcode or self.clear_flg:         # :1243
            if self.clear_flg:                                     # :1245
                self.n_bits = self.g_init_bits                     # :1247
                self.maxcode = self.MAXCODE(self.n_bits)
                self.clear_flg = False                             # :1248
            else:
                self.n_bits += 1                                   # :1252
                if self.n_bits == self.maxbits:                    # :1253
                    self.maxcode = self.maxmaxcode                 # :1254
                else:
                    self.maxcode = self.MAXCODE(self.n_bits)       # :1256
        if code == self.EOFCode:                                   # :1260
            while self.cur_bits > 0:                               # :1263
                self.char_out(self.cur_accum & 0xFF, outs)         # :1265
                self.cur_accum >>= 8                               # :1266
                self.cur_bits -= 8                                 # :1267
            self.flush_char(outs)                                  # :1270


# ===================================================================== NeuQuant, :1298-1733
class NeuQuant:
    """GifWriter.java:1298-1733 — Anthony Dekker 1994, ported to Java by K Weiner 12/00.

    A one-dimensional Kohonen net of 256 neurons in BGR space, trained on a strided walk of
    the image and then sorted on green so a lookup can start near the answer. Every
    arithmetic step is fixed-point integer, so the result is portable to the bit — which is
    the only reason the 16-bit specimen's digest can be reproduced here at all.

    **The strided walk is why the primes are there.** `learn:1494-1505` picks a step of
    `3*499`, `3*491`, `3*487` or `3*503` — the first of the four that does not divide the
    image — so the walk visits every pixel rather than cycling through a subset. All four
    are in `minpicturebytes`' comment: *"assume no image has a length so large that it is
    divisible by all four primes"*.

    WHAT IS VECTORISED AND WHY IT IS STILL IJ1'S ARITHMETIC
    ======================================================
    `contest:1687-1732` and `alterneigh:1634-1668` are inner loops over all 256 neurons,
    and `learn` calls them once per sampled pixel — 98,304 times for the 16-bit specimen.
    Both are rewritten as numpy over the same `int32` network, and both are exact:

    * `contest`'s per-neuron reads of `freq`/`bias` all happen **before** its writes to the
      same index, so the loop has no carried dependency and a vector form computes the same
      numbers. `np.argmin` returns the first minimum, which is `if (dist < bestd)`'s strict
      comparison.
    * `alterneigh`'s `m` advances once per *iteration* and is used for both the `j` and the
      `k` side, so neuron `i±d` is moved by `radpower[d]` — and `radpower[0]` is never read,
      because `m` starts at 1. Both sides are slice updates with the same `radpower` run.

    `int32` is kept throughout rather than widened, because `bias[i]` grows without bound in
    ij1 too and a 32-bit wrap is part of the specification of this code.

    Java's `/` truncates toward zero and numpy's `//` floors, and every division here can
    have a negative numerator — `_java_div` is the difference and it is used at all five
    sites (`:1654-1656`, `:1662-1664`, `:1678-1680`).
    """

    netsize = 256                                                 # :1300
    prime1, prime2, prime3, prime4 = 499, 491, 487, 503            # :1304-1307
    minpicturebytes = 3 * 503                                     # :1309
    maxnetpos = netsize - 1                                       # :1327
    netbiasshift = 4                                              # :1328
    ncycles = 100                                                 # :1329
    intbiasshift = 16                                             # :1332
    intbias = 1 << 16                                             # :1333
    gammashift = 10                                               # :1334
    gamma = 1 << 10                                               # :1335
    betashift = 10                                                # :1336
    beta = intbias >> betashift                                   # :1337
    betagamma = intbias << (gammashift - betashift)               # :1338
    initrad = netsize >> 3                                        # :1341
    radiusbiasshift = 6                                           # :1342
    radiusbias = 1 << 6                                           # :1343
    initradius = initrad * radiusbias                             # :1344
    radiusdec = 30                                                # :1345
    alphabiasshift = 10                                           # :1348
    initalpha = 1 << 10                                           # :1349
    radbiasshift = 8                                              # :1354
    radbias = 1 << 8                                              # :1355
    alpharadbshift = alphabiasshift + radbiasshift                # :1356
    alpharadbias = 1 << alpharadbshift                            # :1357

    def __init__(self, thepic, length, sample):
        """GifWriter.java:1380-1397 — the net starts as the grey diagonal.

        `p[0]=p[1]=p[2]=(i<<12)/256` puts neuron `i` at `(i*16, i*16, i*16)` in the biased
        space, which is the 8-bit grey ramp scaled by `1<<netbiasshift`.
        """
        self.thepicture = np.asarray(thepic, dtype=np.uint8)      # :1385
        self.lengthcount = int(length)                            # :1386
        self.samplefac = int(sample)                              # :1387
        self.network = np.zeros((self.netsize, 4), dtype=np.int32)   # :1389
        start = (np.arange(self.netsize, dtype=np.int64)
                 << (self.netbiasshift + 8)) // self.netsize      # :1393
        self.network[:, 0] = start
        self.network[:, 1] = start
        self.network[:, 2] = start
        self.freq = np.full(self.netsize, self.intbias // self.netsize,
                            dtype=np.int32)                       # :1394
        self.bias = np.zeros(self.netsize, dtype=np.int32)        # :1395
        self.netindex = np.zeros(256, dtype=np.int64)             # :1370
        self.radpower = np.zeros(self.initrad, dtype=np.int64)    # :1374
        self.alphadec = 0                                         # :1351

    # ------------------------------------------------------------------ the public three
    def process(self):
        """GifWriter.java:1607-1612."""
        self.learn()                                              # :1608
        self.unbiasnet()                                          # :1609
        self.inxbuild()                                           # :1610
        return self.colorMap()                                    # :1611

    def colorMap(self):
        """GifWriter.java:1400-1413 — the palette, in the order `inxbuild` sorted the net into.

        `index[network[i][3]] = i` inverts the permutation `unbiasnet` recorded, so entry
        `j` of the map is the neuron whose *original* number was `j`. The bytes come out
        BGR; `analyzePixels:747-751` swaps them.
        """
        index = np.zeros(self.netsize, dtype=np.int64)            # :1402
        for i in range(self.netsize):                             # :1403
            index[int(self.network[i][3])] = i                    # :1404
        out = bytearray(3 * self.netsize)                         # :1401
        k = 0
        for i in range(self.netsize):                             # :1406
            j = int(index[i])                                     # :1407
            out[k] = int(self.network[j][0]) & 0xFF               # :1408
            out[k + 1] = int(self.network[j][1]) & 0xFF           # :1409
            out[k + 2] = int(self.network[j][2]) & 0xFF           # :1410
            k += 3
        return out

    def inxbuild(self):
        """GifWriter.java:1419-1460 — selection sort on green, then the green index.

        A **selection** sort and not a general one: `netindex[g]` has to be the position a
        search on green should start from, and the swap at `:1442-1447` moves all four
        fields so `network[i][3]` keeps the original neuron number.
        """
        net = self.network
        previouscol = 0                                           # :1426
        startpos = 0                                              # :1427
        for i in range(self.netsize):                             # :1428
            smallpos = i                                          # :1430
            smallval = int(net[i][1])                             # :1431
            for j in range(i + 1, self.netsize):                  # :1433
                if int(net[j][1]) < smallval:                     # :1435
                    smallpos = j                                  # :1436
                    smallval = int(net[j][1])                     # :1437
            if i != smallpos:                                     # :1442
                tmp = net[i].copy()                               # :1443-1446
                net[i] = net[smallpos]
                net[smallpos] = tmp
            if smallval != previouscol:                           # :1449
                self.netindex[previouscol] = (startpos + i) >> 1   # :1450
                for j in range(previouscol + 1, smallval):        # :1451
                    self.netindex[j] = i                          # :1452
                previouscol = smallval                            # :1453
                startpos = i                                      # :1454
        self.netindex[previouscol] = (startpos + self.maxnetpos) >> 1   # :1457
        for j in range(previouscol + 1, 256):                     # :1458
            self.netindex[j] = self.maxnetpos                     # :1459

    def unbiasnet(self):
        """GifWriter.java:1618-1628 — drop four bits and record each neuron's number."""
        self.network[:, 0] >>= self.netbiasshift                  # :1623
        self.network[:, 1] >>= self.netbiasshift                  # :1624
        self.network[:, 2] >>= self.netbiasshift                  # :1625
        self.network[:, 3] = np.arange(self.netsize, dtype=np.int32)   # :1626

    def learn(self):
        """GifWriter.java:1466-1534 — the main loop."""
        if self.lengthcount < self.minpicturebytes:               # :1473
            self.samplefac = 1                                    # :1474
        self.alphadec = 30 + (self.samplefac - 1) // 3            # :1475
        p = self.thepicture                                       # :1476
        pix = 0                                                   # :1477
        lim = self.lengthcount                                    # :1478
        samplepixels = self.lengthcount // (3 * self.samplefac)   # :1479
        delta = samplepixels // self.ncycles                      # :1480
        alpha = self.initalpha                                    # :1481
        radius = self.initradius                                  # :1482
        rad = radius >> self.radiusbiasshift                      # :1484
        if rad <= 1:                                              # :1485
            rad = 0                                               # :1486
        self._radpower(rad, alpha)                                # :1487-1488
        if self.lengthcount < self.minpicturebytes:               # :1492
            step = 3                                              # :1493
        elif self.lengthcount % self.prime1 != 0:                 # :1494
            step = 3 * self.prime1                                # :1495
        elif self.lengthcount % self.prime2 != 0:                 # :1497
            step = 3 * self.prime2                                # :1498
        elif self.lengthcount % self.prime3 != 0:                 # :1500
            step = 3 * self.prime3                                # :1501
        else:
            step = 3 * self.prime4                                # :1503
        i = 0                                                     # :1507
        while i < samplepixels:                                   # :1508
            b = int(p[pix + 0]) << self.netbiasshift              # :1509
            g = int(p[pix + 1]) << self.netbiasshift              # :1510
            r = int(p[pix + 2]) << self.netbiasshift              # :1511
            j = self.contest(b, g, r)                             # :1512
            self.altersingle(alpha, j, b, g, r)                   # :1514
            if rad != 0:                                          # :1515
                self.alterneigh(rad, j, b, g, r)                  # :1516
            pix += step                                           # :1518
            if pix >= lim:                                        # :1519
                pix -= self.lengthcount                           # :1520
            i += 1                                                # :1522
            if i % delta == 0:                                    # :1523
                alpha -= alpha // self.alphadec                   # :1524
                radius -= radius // self.radiusdec                # :1525
                rad = radius >> self.radiusbiasshift              # :1526
                if rad <= 1:                                      # :1527
                    rad = 0                                       # :1528
                self._radpower(rad, alpha)                        # :1529-1530

    def _radpower(self, rad, alpha):
        """GifWriter.java:1487-1488 and :1529-1530, the same two lines twice.

        `alpha * (((rad*rad - i*i) * radbias) / (rad*rad))` — the inner division is integer
        and truncates, and only then is it scaled by alpha.
        """
        if rad <= 0:
            return
        idx = np.arange(rad, dtype=np.int64)
        self.radpower[:rad] = alpha * (((rad * rad - idx * idx) * self.radbias)
                                       // (rad * rad))

    @staticmethod
    def _java_div(num, den):
        """Java's `/` on ints — truncation toward zero, where numpy's `//` floors."""
        return np.where(num < 0, -((-num) // den), num // den)

    def altersingle(self, alpha, i, b, g, r):
        """GifWriter.java:1674-1681 — move the winner toward the sample."""
        n = self.network[i]
        for c, v in ((0, b), (1, g), (2, r)):                     # :1678-1680
            d = alpha * (int(n[c]) - v)
            n[c] = int(n[c]) - (-((-d) // self.initalpha) if d < 0 else d // self.initalpha)

    def alterneigh(self, rad, i, b, g, r):
        """GifWriter.java:1634-1668 — move the winner's neighbours by `radpower[|i-j|]`.

        `lo` and `hi` are **exclusive** on both sides (`j < hi`, `k > lo`), and the clamps
        are to `-1` and `netsize` rather than to `0` and `netsize-1` — which is the same
        thing written so the loop conditions stay simple.
        """
        lo = i - rad                                              # :1639
        if lo < -1:                                               # :1640
            lo = -1
        hi = i + rad                                              # :1642
        if hi > self.netsize:                                     # :1643
            hi = self.netsize
        net = self.network
        v = np.array([b, g, r], dtype=np.int64)
        if i + 1 < hi:                                            # the `j` side, :1651-1658
            d = np.arange(1, hi - i, dtype=np.int64)
            a = self.radpower[d][:, None]
            p = net[i + 1:hi, 0:3].astype(np.int64)
            net[i + 1:hi, 0:3] = p - self._java_div(a * (p - v[None, :]),
                                                    self.alpharadbias)
        if i - 1 > lo:                                            # the `k` side, :1659-1666
            # Rows `lo+1 .. i-1`, whose offsets from `i` run **downwards**, so `radpower`
            # is indexed by `i - row` rather than by position. Taken ascending because a
            # `lo` of `-1` is a real bound and not a Python end-relative index.
            rows = np.arange(lo + 1, i, dtype=np.int64)
            a = self.radpower[i - rows][:, None]
            p = net[lo + 1:i, 0:3].astype(np.int64)
            net[lo + 1:i, 0:3] = p - self._java_div(a * (p - v[None, :]),
                                                    self.alpharadbias)

    def contest(self, b, g, r):
        """GifWriter.java:1687-1732 — nearest neuron by biased Manhattan distance.

        Two winners come out of one pass: `bestpos` by raw distance, which is the one whose
        frequency and bias are updated, and `bestbiaspos` by distance minus the bias, which
        is the one returned. That is the whole of Dekker's frequency term — a neuron that
        keeps winning accumulates a positive `freq` and a negative `bias`, and its biased
        distance grows until something else gets a turn.
        """
        net = self.network
        dist = (np.abs(net[:, 0].astype(np.int64) - b)            # :1705-1715
                + np.abs(net[:, 1].astype(np.int64) - g)
                + np.abs(net[:, 2].astype(np.int64) - r))
        bestpos = int(np.argmin(dist))                            # :1716-1719
        biasdist = dist - (self.bias >> (self.intbiasshift - self.netbiasshift))   # :1720
        bestbiaspos = int(np.argmin(biasdist))                    # :1721-1724
        betafreq = self.freq >> self.betashift                    # :1725
        self.freq -= betafreq                                     # :1726
        self.bias += (betafreq << self.gammashift)                # :1727
        self.freq[bestpos] += self.beta                           # :1729
        self.bias[bestpos] -= self.betagamma                      # :1730
        return bestbiaspos                                        # :1731

    def map(self, b, g, r):
        """GifWriter.java:1540-1604 — the inverse lookup, outwards from `netindex[g]`.

        `bestd = 1000` and the comment says *"biggest possible dist is 256*3"*, so the
        sentinel is loose on purpose. The two halves walk up and down from the green index
        and each stops as soon as the green difference alone exceeds the best found.
        """
        net = self.network
        bestd = 1000                                              # :1546
        best = -1                                                 # :1547
        i = int(self.netindex[g])                                 # :1548
        j = i - 1                                                 # :1549
        while i < self.netsize or j >= 0:                         # :1551
            if i < self.netsize:                                  # :1552
                p = net[i]                                        # :1553
                dist = int(p[1]) - g                              # :1554
                if dist >= bestd:                                 # :1555
                    i = self.netsize                              # :1556
                else:
                    i += 1                                        # :1558
                    if dist < 0:                                  # :1559
                        dist = -dist
                    a = int(p[0]) - b                             # :1561
                    if a < 0:
                        a = -a
                    dist += a                                     # :1564
                    if dist < bestd:                              # :1565
                        a = int(p[2]) - r                         # :1566
                        if a < 0:
                            a = -a
                        dist += a                                 # :1569
                        if dist < bestd:                          # :1570
                            bestd = dist                          # :1571
                            best = int(p[3])                      # :1572
            if j >= 0:                                            # :1577
                p = net[j]                                        # :1578
                dist = g - int(p[1])                              # :1579
                if dist >= bestd:                                 # :1580
                    j = -1                                        # :1581
                else:
                    j -= 1                                        # :1583
                    if dist < 0:
                        dist = -dist
                    a = int(p[0]) - b                             # :1586
                    if a < 0:
                        a = -a
                    dist += a                                     # :1589
                    if dist < bestd:                              # :1590
                        a = int(p[2]) - r                         # :1591
                        if a < 0:
                            a = -a
                        dist += a                                 # :1594
                        if dist < bestd:                          # :1595
                            bestd = dist
                            best = int(p[3])                      # :1597
        return best                                               # :1603

    def map_all(self, pixels, n_pix):
        """GifWriter.java:753-756's loop, hoisted so the per-pixel call stays `map`.

        ij1 spells it `indexedPixels[i] = (byte) nq.map(pixels[k++]&0xff, pixels[k++]&0xff,
        pixels[k++]&0xff)`; the three `k++` are evaluated left to right, so the arguments
        are blue, green, red in that order. Identical colours are memoised — `map` is a pure
        function of its three arguments once `process()` has run, and a 6,144-pixel frame of
        a flattened grey stack holds a few hundred distinct ones.
        """
        triples = np.asarray(pixels, dtype=np.uint8)[:n_pix * 3].reshape(n_pix, 3)
        unique, inverse = np.unique(triples, axis=0, return_inverse=True)
        table = np.array([self.map(int(t[0]), int(t[1]), int(t[2])) for t in unique],
                         dtype=np.uint8)
        return table[inverse.reshape(-1)]
