"""TRANSCRIPTION — ij/plugin/LutLoader.java, whole.

459 lines, fourteen menu rows: thirteen of `Image ▸ Lookup Tables` and
`File ▸ Import ▸ LUT... `, for
[#372](https://github.com/aseeber/PyFiji/issues/372). All fourteen run, the module
declares no mechanism, and no Fiji was launched to answer any of them.

Findings: `docs/wayfinder/lut-loader-rows.md`.

THIRTEEN PALETTES, THIRTEEN COMMITTED DIGESTS, AND THEY AGREED BEFORE THIS FILE EXISTED
=======================================================================================
`docs/wayfinder/command-effects.tsv:248-261` records each built-in row `OK` on both of
ADR 0014's specimens, and every cell is the same two terms::

    Fire        img.lut=256:f3a25aa9>256:ecbe72a1   img.thr=51-199>none
    Invert LUT  img.lut=256:f3a25aa9>256:6791bece   img.thr=51-199>none
    Grays       img.thr=51-199>none                 (and no `img.lut` term at all)

`command_survey.lut_string` is a **sha256 over 256 reds, then 256 greens, then 256
blues** — so each of those eight-character values pins all 768 bytes of a palette. The
builders below were written off this file's arrays and reproduced all thirteen digests on
the first run, in a scratch script with no PyFiji import in it: the arithmetic is graded
by a measurement that cannot move to fit. `Grays`' cell is the sharpest of the thirteen,
because it says the ramp this row installs is *byte-identical* to the one the specimen
already had — the reference records what moved, and only the threshold did.

`spectrum` is the one that is not ij1's arithmetic at all. It is
`Color.getHSBColor(i/255f, 1f, 1f)` (`:232`), so the palette is the **JDK's** — see
`_hsb_to_rgb`, which is written in single precision because `Color.HSBtoRGB` is, and
**not** because the precision decides a byte: measured, a double-precision wheel agrees
on all 256 entries (`test_spectrum_is_the_jdks_hue_wheel_and_double_precision_would_have
_done_too`). This paragraph said the opposite before that test was written.

WHAT `File ▸ Import ▸ LUT... ` MEASURED IS NOT A LUT READER, AND THE FILE SIZE IS WHY
====================================================================================
`command-effects.tsv:50` is the fourteenth row, and its cell is a **refusal**::

    log=LUT Reader: This is not an ImageJ or NIH Image LUT, a 768 byte  \\n
        raw LUT, or a LUT in text format. \\n   \\n <tmp>/o.tif \\n

The harness answers every file dialog with `path=<W>/o.tif`
(`command_effects.js:517`), an 8x8 8-bit TIFF that `command_effects.js:1973-1979` writes
once — **224 bytes**, measured on the committed copy at `build/cef/pristine/o.tif`. Walk
`openLut` (`:329-356`) with that number and every parse attempt is skipped:

* `length>10000` is false, so the whole-file refusal at `:336-339` does not fire;
* `length>768` is false, so the NIH Image header is never read (`:343-344`);
* `length` is not 0, 768 or 970, so the raw 768-byte arm is never read (`:345-346`);
* `length>768` is false again, so **`openTextLut` is never called** (`:347-348`);
* `size==0`, so `error(path)` runs (`:349-350`) and `openLut` returns false.

So the row's measured behaviour is four integer comparisons and an `IJ.error`, and the
mechanism the ladder's `lut` rung is named for — `Executer.loadLut`, five spellings
against `luts/` (`executer.LADDER_GAPS`) — is **not** what this row needed. Those 36
`Image ▸ Lookup Tables` file rows are still that rung's and still refuse; this row is in
`Menus.getCommands()` and is not.

Both binary arms are transcribed anyway, because a click on a real `.lut` is the row's
whole point and 224 bytes is the harness's file rather than the row's subject.

NOT TRANSCRIBED
===============
One arm, and it is the one the paragraph above says nothing measured reaches.

* **`openTextLut`** (`:395-415`). It needs `ij.plugin.TextReader.open(path)`, a
  `java.io.StreamTokenizer` walk over a tab- or comma-delimited file, which PyFiji does
  not have — that class is `File ▸ Import ▸ Text Image...`'s own row and its own ticket.
  Reached only by a file **longer than 768 bytes** whose first four bytes are not `ICOL`,
  which is where ij1 stops guessing at binary and tries text. `_open_text_lut` raises
  with the class named, so a caller gets the mechanism rather than a wrong palette.

TWO STORES FOR ONE PALETTE, AND THE DISPLAY RANGE RIDES ACROSS
==============================================================
`ip.setColorModel(cm)` (`:134`) writes one field in ij1 and two here, because ADR 0007
materialises the per-channel LUTs that ij1 derives from the front processor —
`image_processor.set_color_model` is where that is paid, and it is also where
`setColorModel`'s fifth statement lives: `minThreshold = NO_THRESHOLD`
(`ImageProcessor.java:196`), which is the `img.thr=none` in all thirteen cells.

The **range** is the trap. ij1's processor keeps `min`/`max` in fields of its own, so a
new colour model leaves the display window alone; PyFiji keeps them on the `Lut` beside
the palette, so installing a bare `Lut(palette)` would silently reset it. Specimen b is
a 16-bit image at `img.dmin=60000, img.dmax=65535` and **neither term is in any of the
thirteen cells** — that absence is the evidence, and `set_color_model` carries the range
across for it.
"""
from __future__ import annotations

import os

import numpy as np

from pyfiji.ij1 import composite_image, image_processor, image_stack, menus
from pyfiji.ij1 import ij as ij_module
from pyfiji.ij1 import lut as lut_module
from pyfiji.ij1.file_info import FileInfo
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.lut import SIZE, Lut
from pyfiji.ij1.open_dialog import OpenDialog
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.text_reader import TextReader
from pyfiji.ij1.window_manager import WindowManager

#: `private static String defaultDirectory` (`:17`) — **dead in the 1.54p tree**. Nothing
#: in this class reads or writes it; `OpenDialog` keeps the directory a user was last in
#: (`open_dialog.LAST`), which is the state this field looks like it holds. Kept so a
#: reader comparing the two files finds it rather than wondering whether it was skipped.
DEFAULT_DIRECTORY = None

#: `IJ.error`'s first argument at `:359`, and its second is `ERROR_BODY` below. Held as
#: constants because `tests/test_lut_loader.py` compares them against
#: `command-effects.tsv:50`, which recorded ij1's own string — the *message*, not the log
#: line: `IJ.error` here writes `<<error>> {title}: {msg}` and that marker is PyFiji's
#: own, for the reason `ij.py`'s `IJ.error` gives.
ERROR_TITLE = "LUT Reader"

#: `:359` verbatim, newlines and the trailing space included. The reference's cell reads
#: `768 byte  \n raw LUT` with two spaces, which is this string's `byte \nraw` once the
#: harness has turned each newline into ` \n ` — `command_effects.js`'s `dstr` escaping,
#: not a second space in ij1's source.
ERROR_BODY = ("This is not an ImageJ or NIH Image LUT, a 768 byte \n"
              "raw LUT, or a LUT in text format.\n \n")

#: `'ICOL'` as a big-endian `int`, `:374`. ij1 writes the decimal and its own comment is
#: the spelling; both are kept, because a reader checking the number wants the four bytes.
NIH_MAGIC = 1229147980                                    # b"ICOL"

#: The three lengths `:345` lets through to the **raw** 768-byte arm. `0` is there for a
#: URL, whose length was never read (`:333-340` is guarded by `!isURL`); `970` is an NIH
#: Image LUT with its 32-byte header and 170 trailing bytes nothing reads.
RAW_LENGTHS = (0, 768, 970)

#: `:336` — a file this long is refused without being opened at all.
MAX_LUT_BYTES = 10000


# --------------------------------------------------------------------- the JDK's palette

def _hsb_to_rgb(hue):
    """`java.awt.Color.HSBtoRGB(h, 1f, 1f)`, through `Color.getHSBColor` — **the JDK's,
    not ij1's**, and single precision because the JDK is.

        float h = (hue - (float)Math.floor(hue)) * 6.0f;
        float f = h - (float)java.lang.Math.floor(h);
        float p = brightness * (1.0f - saturation);
        float q = brightness * (1.0f - saturation * f);
        float t = brightness * (1.0f - (saturation * (1.0f - f)));
        switch ((int) h) { case 0: r=(int)(brightness*255.0f+0.5f); ... }

    With `saturation` and `brightness` both `1f` this is `p=0`, `q=1-f`, `t=f` and the
    six cases are a hue wheel. `np.float32` keeps the rounding where Java's is, and
    **that turns out to change nothing for this palette**: a double-precision wheel
    agrees on all 256 entries, measured in
    `test_spectrum_is_the_jdks_hue_wheel_and_double_precision_would_have_done_too`. So
    the precision here is faithfulness rather than a byte, and it is said that way round
    because the opposite is the plausible sentence — `(int)(x*255f+0.5f)` *is* a
    truncation and one ulp *would* move a byte, if the operands were not exact multiples
    of a 255th. The palette digest `256:a9c443c5` is what says the arithmetic is the
    JDK's: it agreed on the first run, and there is no near miss for a sha256.

    **This is not an ij1 file and the census rule says so.** `ij1/__init__.py` puts one
    module per upstream source file, and three modules already name a target that is not
    ij1's: `awt_image.py`, `java_random.py` and `strict_math.py`. A `java_color.py` for
    one function used by one caller would be a fourth holding a single expression, so it
    lives here — and the day a second caller wants `HSBtoRGB` or the rest of
    `java.awt.Color`, that is the trigger to move it rather than to copy it.
    """
    f32 = np.float32
    hue = f32(hue)
    h = f32(f32(hue - f32(np.floor(hue))) * f32(6.0))
    f = f32(h - f32(np.floor(h)))
    # `saturation == brightness == 1f`, so these are the three the switch reads.
    p = f32(0.0)                                          # brightness * (1f - 1f)
    q = f32(f32(1.0) - f)                                 # brightness * (1f - 1f*f)
    t = f
    full = int(f32(f32(1.0) * f32(255.0) + f32(0.5)))
    p8 = int(f32(p * f32(255.0) + f32(0.5)))
    q8 = int(f32(q * f32(255.0) + f32(0.5)))
    t8 = int(f32(t * f32(255.0) + f32(0.5)))
    return {                                              # `switch ((int) h)`
        0: (full, t8, p8),
        1: (q8, full, p8),
        2: (p8, full, t8),
        3: (p8, q8, full),
        4: (t8, p8, full),
        5: (full, p8, q8),
    }[int(h)]


# ------------------------------------------------------------------ the built-in palettes
#
# ij1 hands each builder three `byte[256]` arrays and gets the entry count back
# (`:80-103`). PyFiji's `FileInfo` holds **one** `(lut_size, 3)` array instead, because
# `TiffEncoder.writeColorMap` reads all three by the same index (`file_info.py:224-231`),
# so each function below writes columns of one array and returns the same count. The
# return value is load-bearing: `get_built_in_lut` interpolates when it is under 256 and
# uses `> 0` as *"this name was one of ours"*.

def fire(palette):
    """`fire`, LutLoader.java:184-194 — 32 entries, then `interpolate` stretches them."""
    r = (0, 0, 1, 25, 49, 73, 98, 122, 146, 162, 173, 184, 195, 207, 217, 229,
         240, 252, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255)
    g = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 14, 35, 57,
         79, 101, 117, 133, 147, 161, 175, 190, 205, 219, 234, 248, 255, 255, 255, 255)
    b = (0, 61, 96, 130, 165, 192, 220, 227, 210, 181, 151, 122, 93, 64, 35, 5,
         0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 35, 98, 160, 223, 255)
    palette[:len(r), 0] = r                               # :189
    palette[:len(g), 1] = g                               # :190
    palette[:len(b), 2] = b                               # :191
    return len(r)                                         # :193


def grays(palette):
    """`grays`, LutLoader.java:196-203 — the identity ramp on all three channels.

    The one row whose cell has **no** `img.lut` term: `256:f3a25aa9` is what both
    specimens already carried, so installing this palette moves nothing but the
    threshold. `lut.grayscale()` is the same 768 bytes by a different door, and it is not
    used here — this function is ij1's loop and the equality is the finding rather than
    the implementation.
    """
    palette[:, 0] = np.arange(SIZE, dtype=np.uint8)       # :198
    palette[:, 1] = np.arange(SIZE, dtype=np.uint8)       # :199
    palette[:, 2] = np.arange(SIZE, dtype=np.uint8)       # :200
    return SIZE                                           # :202


def primary_color(color, palette):
    """`primaryColor`, LutLoader.java:205-215 — **one function for six menu rows**.

    The argument is a three-bit mask over `(red, green, blue)` = `(4, 2, 1)`, so
    `Red`=4, `Green`=2, `Blue`=1, `Cyan`=3, `Magenta`=5, `Yellow`=6 (`:90-101`) and the
    unset channels keep the zeros `getBuiltInLut` allocated. `0` and `7` are legal masks
    that no row passes — black and grey respectively — and nothing guards against them,
    which is worth knowing before reading the six digests as six different palettes.
    """
    ramp = np.arange(SIZE, dtype=np.uint8)
    if color & 4:                                         # :207-208
        palette[:, 0] = ramp
    if color & 2:                                         # :209-210
        palette[:, 1] = ramp
    if color & 1:                                         # :211-212
        palette[:, 2] = ramp
    return SIZE                                           # :214


def ice(palette):
    """`ice`, LutLoader.java:217-227 — 32 entries, `fire`'s shape and not its curve."""
    r = (0, 0, 0, 0, 0, 0, 19, 29, 50, 48, 79, 112, 134, 158, 186, 201,
         217, 229, 242, 250, 250, 250, 250, 251, 250, 250, 250, 250, 251, 251, 243, 230)
    g = (156, 165, 176, 184, 190, 196, 193, 184, 171, 162, 146, 125, 107, 93, 81, 87,
         92, 97, 95, 93, 93, 90, 85, 69, 64, 54, 47, 35, 19, 0, 4, 0)
    b = (140, 147, 158, 166, 170, 176, 209, 220, 234, 225, 236, 246, 250, 251, 250, 250,
         245, 230, 230, 222, 202, 180, 163, 142, 123, 114, 106, 94, 84, 64, 26, 27)
    palette[:len(r), 0] = r                               # :222
    palette[:len(g), 1] = g                               # :223
    palette[:len(b), 2] = b                               # :224
    return len(r)                                         # :226


def spectrum(palette):
    """`spectrum`, LutLoader.java:229-238 — the hue wheel, in the JDK's float arithmetic.

    `:240-251` is a **commented-out** second version of this method, over
    `Colors.wavelengthToColor(380 + i*(700-380)/255.0)`. It is not transcribed and not
    reachable; it is named because a reader who greps this class for `wavelength` finds
    it and needs to know which one the row runs.
    """
    for i in range(SIZE):                                 # :231
        palette[i] = _hsb_to_rgb(np.float32(i) / np.float32(255.0))    # :232-235
    return SIZE                                           # :237


def rgb332(palette):
    """`rgb332`, LutLoader.java:253-261 — the index's own bits, three, three and two.

        reds[i] = (byte)(i&0xe0); greens[i] = (byte)((i<<3)&0xe0); blues[i] = (byte)((i<<6)&0xc0);

    Every mask is applied before the `(byte)` cast and none of the three results exceeds
    255, so the cast never wraps here — unlike `redGreen` below, where it is the whole
    point. The shift is on an `int`, which is why `uint16` is the dtype the arithmetic
    runs in: `np.uint8(255) << 6` would drop the bits the mask is about to keep.
    """
    i = np.arange(SIZE, dtype=np.uint16)
    palette[:, 0] = (i & 0xE0).astype(np.uint8)           # :256
    palette[:, 1] = ((i << 3) & 0xE0).astype(np.uint8)    # :257
    palette[:, 2] = ((i << 6) & 0xC0).astype(np.uint8)    # :258
    return SIZE                                           # :260


def red_green(palette):
    """`redGreen`, LutLoader.java:263-275 — **and the top half wraps**.

        for (int i=128; i<256; i++) { reds[i]=0; greens[i]=(byte)(i*2); blues[i]=0; }

    `i*2` is an `int` from 256 to 510 and `(byte)` keeps its low eight bits, so the green
    ramp restarts at **0** for index 128 and climbs to 254 at 255 — the same 0..254 the
    red half walks over the first 128 entries, not a continuation of it. A transcription
    that clamped instead of wrapping would give the top half a solid 255 green and the
    digest would say so: `256:5866f9ce` is 128 entries of `(2i, 0, 0)` followed by 128 of
    `(0, 2i mod 256, 0)`.
    """
    low = np.arange(0, 128, dtype=np.uint16)
    high = np.arange(128, SIZE, dtype=np.uint16)
    palette[:128, 0] = (low * 2).astype(np.uint8)         # :265
    palette[128:, 1] = ((high * 2) & 0xFF).astype(np.uint8)   # :271, the `(byte)` wrap
    return SIZE                                           # :274


def interpolate(palette, n_colors):
    """`interpolate`, LutLoader.java:277-296 — `n_colors` entries stretched over 256.

        double scale = nColors/256.0;
        i1 = (int)(i*scale); i2 = i1+1; if (i2==nColors) i2 = nColors-1;
        fraction = i*scale - i1;
        reds[i] = (byte)((1.0-fraction)*(r[i1]&255) + fraction*(r[i2]&255));

    Three things a careful rewrite gets wrong and the digests catch:

    * **The arithmetic is `double`**, not float — `scale` is a `double` division and the
      blend runs in it. `float` rounding moves entries of both 32-entry palettes.
    * **`(byte)` truncates**, it does not round. `numpy`'s `astype(np.uint8)` truncates
      too, which is why there is no `+0.5` here and why one would be a bug.
    * **`i2` is clamped only at `==nColors`**, so the last block reads `r[nColors-1]`
      twice and the palette ends flat rather than extrapolating.

    ij1 copies the first `nColors` entries out before writing (`:281-283`) because it
    writes back into the same arrays; the copy is `source` below and it is not an
    optimisation to skip.
    """
    source = np.array(palette[:n_colors], dtype=np.float64)           # :278-283
    scale = n_colors / 256.0                              # :284
    for i in range(SIZE):                                 # :287
        i1 = int(i * scale)                               # :288
        i2 = i1 + 1                                       # :289
        if i2 == n_colors:                                # :290
            i2 = n_colors - 1
        fraction = i * scale - i1                         # :291
        blended = (1.0 - fraction) * source[i1] + fraction * source[i2]   # :292-294
        palette[i] = blended.astype(np.uint8)             # the three `(byte)` casts


def get_built_in_lut(name):
    """`getBuiltInLut`, LutLoader.java:68-110 — a name to a `FileInfo`, or a null one.

    **`fi.fileName` is the answer channel** (`:74`, `:107`): it stays `None` for a name
    this class does not know, and `run` reads that to decide whether to open a file
    dialog instead. So a `FileInfo` comes back either way and the palette in it is 768
    zero bytes when the name missed.

    The two rewrites at `:77-78` are for callers rather than for rows. `Menus`' arguments
    are `3-3-2 RGB` and `redgreen` already (`IJ_Props.txt`, and `MENU_ROWS` below is the
    list), so a click never needs them; `get_lut` lower-cases its argument first
    (`:28`) and that is what turns `3-3-2 RGB` into `3-3-2 rgb` and back.
    """
    fi = FileInfo()                                       # :69
    fi.palette = np.zeros((SIZE, 3), dtype=np.uint8)      # :70-72
    fi.lut_size = SIZE                                    # :73
    fi.file_name = None                                   # :74
    if name is None:                                      # :75-76
        return fi
    if name == "3-3-2 rgb":                               # :77
        name = "3-3-2 RGB"
    if name == "red/green":                               # :78
        name = "redgreen"
    n_colors = 0                                          # :79
    if name == "fire":                                    # :80-81
        n_colors = fire(fi.palette)
    elif name == "grays":                                 # :82-83
        n_colors = grays(fi.palette)
    elif name == "ice":                                   # :84-85
        n_colors = ice(fi.palette)
    elif name == "spectrum":                              # :86-87
        n_colors = spectrum(fi.palette)
    elif name == "3-3-2 RGB":                             # :88-89
        n_colors = rgb332(fi.palette)
    elif name == "red":                                   # :90-91
        n_colors = primary_color(4, fi.palette)
    elif name == "green":                                 # :92-93
        n_colors = primary_color(2, fi.palette)
    elif name == "blue":                                  # :94-95
        n_colors = primary_color(1, fi.palette)
    elif name == "cyan":                                  # :96-97
        n_colors = primary_color(3, fi.palette)
    elif name == "magenta":                               # :98-99
        n_colors = primary_color(5, fi.palette)
    elif name == "yellow":                                # :100-101
        n_colors = primary_color(6, fi.palette)
    elif name == "redgreen":                              # :102-103
        n_colors = red_green(fi.palette)
    if n_colors > 0:                                      # :104
        if n_colors < SIZE:                               # :105
            interpolate(fi.palette, n_colors)             # :106
        fi.file_name = name                               # :107
    return fi                                             # :109


# ------------------------------------------------------------------------- the statics

def get_lut(name):
    """`LutLoader.getLut(String)`, LutLoader.java:25-38 — public, and `IJ.getLuts`' door.

        FileInfo fi = ll.getBuiltInLut(name.toLowerCase());
        if (fi.fileName!=null) return new IndexColorModel(8, 256, fi.reds, ...);
        String path = IJ.getDir("luts")+name+".lut";
        IndexColorModel lut = LutLoader.openLut("noerror:"+path);
        if (lut==null) { path = ...name.replaceAll(" ","_")+".lut"; lut = ...; }

    Two spellings of the file name and `noerror:` on both, so a miss is silent. The
    lower-casing is why `getBuiltInLut` carries the `3-3-2 rgb` rewrite.

    **No PyFiji caller yet, and one wanted it.** `roi.get_group_color` names this method
    as the absence behind `Roi.getGroupColor`'s Glasbey lookup (`roi.py:257-263`); that
    row is refused above the call and the sentence there now names what is left rather
    than this whole class. See `docs/wayfinder/lut-loader-rows.md` §6.
    """
    if name is None:                                      # :26
        return None
    fi = get_built_in_lut(name.lower())                   # :27-28
    if fi.file_name is not None:                          # :29
        return Lut(fi.palette)                            # :30
    # `IJ.getDir("luts")` answers `null` for an install PyFiji cannot find
    # (`ij.get_directory`'s `luts` arm, `IJ.java:1874`), and Java concatenates a null
    # reference as the four characters `null` — so ij1 goes on to look for a file called
    # `nullFire.lut` rather than throwing. Reproduced, because the observable is which
    # path the *LUT Reader* line in the log names.
    luts = ij_module.get_directory("luts")                # :31, IJ.getDir
    luts = "null" if luts is None else luts
    result = open_lut("noerror:" + luts + name + ".lut")  # :31-32
    if result is None:                                    # :33
        result = open_lut(                                # :34-35
            "noerror:" + luts + name.replace(" ", "_") + ".lut")
    return result                                         # :37


def open_lut(path_or_url):
    """`LutLoader.openLut(String)` static, LutLoader.java:299-326 — path in, `Lut` out.

    Named apart from `LutLoader._open_lut` below, which is ij1's `boolean
    openLut(FileInfo)`: Python has no overloading and the two are not one method with a
    default. This one **builds** the `FileInfo`, forks on `://` for a URL, and asks the
    dialog for anything else — so a caller who passes a path that does not exist still
    gets a dialog's answer rather than an error, which is `OpenDialog`'s decode arm
    (`open_dialog.OpenDialog.decode_path`).

    `noerror:` is stripped here and becomes the instance's `suppress_errors`, which
    silences only the `IOException` arm at `:351-353` — the three `error(path)` calls are
    **not** gated by it, which is worth reading twice because the prefix reads like it
    covers them. `get_lut` above depends on that: a missing `luts/Glasbey.lut` still puts
    a *LUT Reader* line in the log.
    """
    no_error = path_or_url.startswith("noerror:")         # :300
    if no_error:                                          # :301-302
        path_or_url = path_or_url[len("noerror:"):]
    fi = FileInfo()                                       # :303
    fi.palette = np.zeros((SIZE, 3), dtype=np.uint8)      # :304-306
    fi.lut_size = SIZE                                    # :307
    if "://" in path_or_url:                              # :309
        fi.url = path_or_url                              # :310
        fi.file_name = ""                                 # :311
    else:
        od = OpenDialog("Open LUT...", path_or_url)       # :313
        fi.directory = od.dir                             # :314
        fi.file_name = od.name                            # :315
        if fi.file_name is None:                          # :316-317
            return None
    loader = LutLoader()                                  # :319
    loader.suppress_errors = no_error                     # :320
    if loader._open_lut(fi):                              # :321-323
        return Lut(fi.palette)
    return None                                           # :325


def open_stream(stream):
    """`LutLoader.open(InputStream)` static, LutLoader.java:433-443 — 768 bytes, no header.

    *"Since 1.43t"*, and it is not `openBinaryLut`'s raw arm: there is no length test, no
    `interpolate` and no error path, so a short stream leaves the tail of each channel at
    zero exactly as `DataInputStream.read(b, 0, 256)` would. Transcribed with the same
    silence, because a caller that wanted the checks has `open_lut` for them.
    """
    reds = stream.read(SIZE)                              # :438
    greens = stream.read(SIZE)                            # :439
    blues = stream.read(SIZE)                             # :440
    palette = np.zeros((SIZE, 3), dtype=np.uint8)
    for channel, raw in enumerate((reds, greens, blues)):
        palette[:len(raw), channel] = np.frombuffer(raw, dtype=np.uint8)
    return Lut(palette)                                   # :442


def open_path(path):
    """`LutLoader.open(String)` static, LutLoader.java:427-429 — `open(new FileInputStream)`."""
    with open(path, "rb") as stream:                      # :428
        return open_stream(stream)


def create_image(cm):
    """`LutLoader.createImage(IndexColorModel)` static, LutLoader.java:446-457 — the ramp.

        byte[] pixels = new byte[256*32];
        ByteProcessor bp = new ByteProcessor(width, height, pixels, cm);
        int[] ramp = new int[width]; for (i) ramp[i] = i;
        for (int y=0; y<height; y++) bp.putRow(0, y, ramp, width);

    256 wide, 32 tall, every row the identity ramp — so the image *is* the palette drawn
    once per row. `Image ▸ Color ▸ Display LUTs` builds its 1032x600 sheet out of these
    (`command-effects.tsv:174`, `img.clip=256x32:8:dc404a61`), which is where the
    dimensions show up in a committed cell even though this method has no row of its own.
    """
    ramp = np.arange(256, dtype=np.uint8)                 # :451-453
    return Plane(np.tile(ramp, (32, 1)), GRAY8, palette=cm.palette)    # :449-455


# ----------------------------------------------------------------------------- the class

class LutLoader:
    """TRANSCRIPTION — ij.plugin.LutLoader, the whole class but `openTextLut`.

    **`LutLoader extends ImagePlus`**, which is the one structural thing that does not
    carry across: `createImage` calls `setProcessor(fi.fileName, bp)` and `show()` **on
    itself** (`:417-423`), so in ij1 the command object *is* the image the row opens when
    nothing is in front. ADR 0008 makes a command a class with `run(arg)` and ADR 0007
    makes an `ImagePlus` a value with a plane source in it, so the two cannot be one
    object here without a command that is also an image. `_create_image` builds an
    `ImagePlus` and keeps it in `self.image` instead, which is the same state under a
    field name — and the field is what a caller reads where ij1's caller would have read
    the instance.
    """

    def __init__(self):
        #: `private boolean suppressErrors` (`:18`) — set only by the static `open_lut`,
        #: and it gates one arm of `_open_lut`. See that function on why it is narrower
        #: than the `noerror:` prefix looks.
        self.suppress_errors = False
        #: Stands in for `extends ImagePlus`; see the class docstring. `None` until
        #: `_create_image` runs, which is the no-image-in-front arm alone.
        self.image = None

    def run(self, arg):
        """LutLoader.run, LutLoader.java:43-66 — three doors, decided by `arg`.

            if (arg.equals("invert")) { invertLut(); return; }
            FileInfo fi = getBuiltInLut(arg);
            if (fi.fileName!=null) { showLut(fi, true); Menus.updateMenus(); return; }
            OpenDialog od = new OpenDialog("Open LUT...", arg);
            ...
            if (openLut(fi)) showLut(fi, arg.equals(""));
            IJ.showStatus("");

        **`Menus.updateMenus()` is on the built-in door and not the file one** (`:53`),
        which is not symmetry the row asks for: that method ticks the `Image ▸ Type`
        checkbox for the current image (`menus.update_menus`), and a palette change does
        not move it. It runs because the built-in arm returns early and the shared tail
        below never reaches it — ij1's shape, transcribed, and neither cell can see it.

        **`showLut(fi, arg.equals(""))`** at `:64` is the second asymmetry: the built-in
        arm always passes `true`, so a click on `Fire` with no image in front opens a
        256x32 sheet, while a click on `File ▸ Import ▸ LUT... ` opens one only because
        that row's argument really is the empty string. A `.lut` opened **by path** shows
        nothing at all: `Executer.loadLut` (`Executer.java:211-237`) hands its path to
        `IJ.open`, `Opener.openImage` sends a `.lut` to
        `IJ.runPlugIn("ij.plugin.LutLoader", path)` (`Opener.java:117-118`), and that path
        is this `arg` — so the test at `:64` is false and the palette lands on whatever is
        in front, or on nothing.
        """
        if arg == "invert":                               # :44
            self._invert_lut()                            # :45
            return                                       # :46
        fi = get_built_in_lut(arg)                        # :50
        if fi.file_name is not None:                      # :51
            self._show_lut(fi, True)                      # :52
            menus.update_menus()                          # :53
            return                                       # :54
        od = OpenDialog("Open LUT...", arg)               # :58
        fi.directory = od.dir                             # :59
        fi.file_name = od.name                            # :60
        if fi.file_name is None:                          # :61-62
            return
        if self._open_lut(fi):                            # :63
            self._show_lut(fi, arg == "")                 # :64
        IJ.show_status("")                                # :65

    def _show_lut(self, fi, show_image):
        """LutLoader.showLut, LutLoader.java:112-148 — install a palette on what is in front.

        Four arms and the reference drove one of them. `WindowManager.getCurrentImage()`
        rather than `IJ.getImage()` (`:113`), so no image is not an error: it is the
        `createImage` door at `:147`.

        * **RGB refuses** (`:115-116`). `getProcessor().getNChannels()` is 3 for a
          `ColorProcessor` and 1 for every other (`ColorProcessor.java:1419`,
          `ImageProcessor.java:2696`), so this is *"is the image RGB"* written as a
          channel count. ij1's message has a typo — *assiged* — and it is copied rather
          than fixed: `IJ.error` writes it to `IJ.logs` here, and a corrected spelling
          would make a future cell comparison fail for the right reason and the wrong
          one at once.
        * **A GRAYSCALE composite is switched to COLOR and every channel gets the same
          palette** (`:117-127`). That is the one arm where a palette lands on more than
          one channel, and `imp.setC` walks them because `setChannelColorModel` writes
          whichever is current.
        * **A COLOR or COMPOSITE composite gets it on the current channel alone**
          (`:131-132`).
        * **Anything else** — both specimens — writes the front processor's colour model
          (`:134`) and the stack's (`:139-140`).

        `:135` is a **commented-out** `ip.setMinAndMax(ip.getMin(), ip.getMax())` and the
        comment is ij1's. It matters to a reader here because PyFiji's palette store
        carries the range: `image_processor.set_color_model` reproduces the *absence* of
        that line, and specimen b's untouched `img.dmin=60000` is what says the absence
        is right.

        `:136-137` — `if (imp.getWindow()==null) imp.setProcessor(ip)` — has no
        counterpart. It puts the mutated processor back on an image that has no window to
        hold it, and ADR 0007's one store means the write above already landed.
        """
        imp = WindowManager.current_image                 # :113
        if imp is not None:                               # :114
            if (3 if imp.image_type == COLOR_RGB else 1) != 1:            # :115
                IJ.error("LUTs cannot be assiged to RGB Images.")         # :116, ij1's typo
            elif imp.composite and imp.display_mode == composite_image.GRAYSCALE:   # :117
                composite_image.set_mode(imp, composite_image.COLOR)      # :119
                save_c = imp.position[0]                  # :120
                cm = Lut(fi.palette)                      # :121
                for c in range(1, imp.n_channels + 1):    # :122
                    imp.set_position(c, imp.position[1], imp.position[2])   # :123, setC
                    composite_image.set_channel_color_model(imp, cm)        # :124
                imp.set_position(save_c, imp.position[1], imp.position[2])  # :126
                imp.repaint_window()                      # :127
            else:
                cm = Lut(fi.palette)                      # :130
                if imp.composite:                         # :131
                    composite_image.set_channel_color_model(imp, cm)      # :132
                else:                                     # :133
                    image_processor.set_color_model(imp, cm)              # :134
                if imp.stack_size() > 1:                  # :139
                    image_stack.stack_of(imp).palette = cm.palette        # :140
                imp.repaint_window()                      # :141
                if IJ.is_macro() and imp.win is not None:                 # :142
                    IJ.wait(25)                           # :143
            self._save_lut_name(imp, fi)                  # :145
        else:
            self._create_image(fi, show_image)            # :147

    def _save_lut_name(self, imp, fi):
        """LutLoader.saveLUTName, LutLoader.java:150-160 — the name, in `imageProperties`.

            if (name.endsWith(".lut")) name = name.substring(0,name.length()-4);
            if (name.equals("grays")) imp.setProp(LUT.nameKey, null);
            else imp.setProp(LUT.nameKey, name);

        **`grays` clears the key rather than storing "grays"**, because the grey ramp is
        the absence of a LUT rather than one of them — and `ImagePlus.setProp` with a
        null value *removes* the entry (`ImagePlus.java:1530-1531`), so the two branches
        are one call with different arguments.

        **No committed cell can see this.** `command_survey.prop_string` digests
        `ImagePlus.getProperties()`, the `Properties` map `setProperty` fills, and
        `setProp` writes `imageProperties` — a different store, which `prop_string`'s own
        docstring is about. So `img.prop` is absent from all thirteen cells and this
        method is graded by the source alone. It is transcribed because the key is what a
        saved TIFF carries and what `Image ▸ Color ▸ Display LUTs` would read.
        """
        from pyfiji.ij1.lut import NAME_KEY

        if imp is not None and fi is not None and fi.file_name is not None:   # :151
            name = fi.file_name                           # :152
            if name.endswith(".lut"):                     # :153
                name = name[:-4]                          # :154
            if name == "grays":                           # :155
                imp.set_prop(NAME_KEY, None)              # :156
            else:
                imp.set_prop(NAME_KEY, name)              # :158

    def _invert_lut(self):
        """LutLoader.invertLut, LutLoader.java:162-182 — `Image ▸ Lookup Tables ▸ Invert LUT`.

            if (imp==null) {IJ.noImage(); return;}
            if (imp.getProcessor().getNChannels()==3) {IJ.error("RGB images do not use LUTs"); return;}
            if (imp.isComposite()) { ... ci.setChannelLut(lut.createInvertedLut()); }
            else { ip.invertLut(); if (imp.getStackSize()>1) imp.getStack().setColorModel(...); }
            imp.updateAndRepaintWindow();

        **The RGB test is spelled the other way round from `showLut`'s** — `==3` here,
        `!=1` there — and both are the same question about the same four processors. Two
        spellings of one predicate is ij1's, and a reader who tidies one has to know the
        other exists.

        **The two arms invert different objects and only one keeps the range.** The
        composite arm builds a fresh `LUT` with no range (`lut.Lut.create_inverted_lut`,
        `LUT.java:63-80`) and `setChannelLut` puts the old min/max back
        (`CompositeImage.java:645-649`); the plain arm goes through
        `ImageProcessor.invertLut`, which reads the range *before* installing and writes
        it *after* (`ImageProcessor.java:242-244`). Same outcome, two mechanisms, and
        `image_processor.invert_lut` already carries the second.

        `imp.updateAndRepaintWindow()` (`:181`) is reached on both inverting arms and on
        **neither** refusal, because each of those ends in a `return`. Worth saying,
        because the method's shape invites the other reading: the repaint sits at the
        bottom past two guards, which is where a line that ran unconditionally would be.
        """
        imp = WindowManager.current_image                 # :163
        if imp is None:                                   # :164
            IJ.no_image()                                 # :165
            return
        if (3 if imp.image_type == COLOR_RGB else 1) == 3:            # :166
            IJ.error("RGB images do not use LUTs")        # :167
            return                                       # :168
        if imp.composite:                                 # :170
            channel_lut = composite_image.get_channel_lut(imp)        # :172
            if channel_lut is not None:                   # :173
                # `setChannelLut(LUT)`, the **no-channel** overload — it puts the
                # channel's own range back over the table, which is what makes the
                # missing range on `create_inverted_lut`'s answer invisible here.
                composite_image.set_current_channel_lut(   # :174
                    imp, channel_lut.create_inverted_lut())
        else:
            # `ip.invertLut()` (`:177`) is the palette reversal *and* the range put back;
            # `image_processor.invert_lut` returns the new `Lut` and this is the install.
            # **The processor's colour model and not `luts[c]`**, because that is the
            # store ij1's method reads — `getColorModel()` materialises the grey ramp on
            # demand when there is none (`ImageProcessor.java:159-166`), which is the
            # `None` arm.
            current = imp.color_model                                 # :176
            if current is None:
                current = lut_module.grayscale()
            inverted = image_processor.invert_lut(current)             # :177
            image_processor.set_color_model(imp, inverted)
            if imp.stack_size() > 1:                      # :178
                image_stack.stack_of(imp).palette = inverted.palette  # :179
        imp.repaint_window()                              # :181

    def _open_lut(self, fi):
        """`boolean openLut(FileInfo)`, LutLoader.java:329-356 — **the size gates**.

            if (!isURL) { length = (int)f.length(); if (length>10000) { error(path); return false; } }
            if (length>768) size = openBinaryLut(fi, isURL, false);   // NIH Image LUT
            if (size==0 && (length==0||length==768||length==970))
                size = openBinaryLut(fi, isURL, true);                // raw LUT
            if (size==0 && length>768) size = openTextLut(fi);
            if (size==0) error(path);

        Read the four conditions as a partition on `length` and the module docstring's
        finding falls out: a file **between 1 and 767 bytes** enters no arm at all and is
        refused by the last line without being opened. The harness's 224-byte TIFF is
        exactly there, which is why the fourteenth row's committed cell is a log line and
        why `openTextLut` — the one arm PyFiji does not have — is not on its path.

        `length` stays 0 for a URL, which is what puts a URL through the **raw** arm:
        `0` is in the first `if`'s set and no other arm can fire for it.

        The `IOException` catch (`:351-353`) is `IJ.error("LUT Loader", ""+e)` under
        `!suppressErrors` — a **different title** from `error()`'s *LUT Reader*, and the
        only thing `noerror:` silences. `OSError` is Python's shape of the same failure.
        """
        is_url = fi.url is not None and fi.url != ""      # :330
        length = 0                                        # :331
        path = fi.url if is_url else fi.file_path()       # :332
        if not is_url:                                    # :333
            try:
                length = _file_length(path)               # :334-335
            except OSError:
                length = 0
            if length > MAX_LUT_BYTES:                    # :336
                self._error(path)                         # :337
                return False                              # :338
        size = 0                                          # :341
        try:
            if length > 768:                              # :343
                size = self._open_binary_lut(fi, is_url, False)        # :344
            if size == 0 and length in RAW_LENGTHS:       # :345
                size = self._open_binary_lut(fi, is_url, True)         # :346
            if size == 0 and length > 768:                # :347
                size = self._open_text_lut(fi)            # :348
            if size == 0:                                 # :349
                self._error(path)                         # :350
        except OSError as failure:                        # :351
            if not self.suppress_errors:                  # :352
                IJ.error("LUT Loader", str(failure))      # :353
        return size == SIZE                               # :355

    def _error(self, path):
        """`error`, LutLoader.java:358-360 — the sentence `command-effects.tsv:50` recorded.

        `IJ.error(title, msg)` with a title, so `IJ.error`'s abort fires
        (`ij.py`'s `IJ.error` on why the one-argument overload is the other shape) and a
        macro running this row is cancelled after the log line lands.
        """
        IJ.error(ERROR_TITLE, ERROR_BODY + path)          # :359

    def _open_binary_lut(self, fi, is_url, raw):
        """`openBinaryLut`, LutLoader.java:363-393 — an NIH Image LUT or a raw 768.

            if (!raw) {
                int id = f.readInt();
                if (id!=1229147980) { f.close(); return 0; }   // 'ICOL'
                int version = f.readShort(); nColors = f.readShort();
                int start = f.readShort(); int end = f.readShort();
                long fill1 = f.readLong(); long fill2 = f.readLong(); int filler = f.readInt();
            }
            f.read(fi.reds, 0, nColors); ... f.read(fi.blues, 0, nColors);
            if (nColors<256) interpolate(...);
            return 256;

        **The 32-byte header is read and five of its six fields are dropped.** Only
        `nColors` is used; `version`, `start`, `end` and the three fillers are read to
        advance the stream, which is what `_HEADER_TAIL` below stands for. `start` and
        `end` are the sub-range NIH Image drew the LUT over and ij1 ignores them, so an
        NIH LUT with a partial range loads as though it covered the whole.

        **It returns 256 whatever it read**, so a truncated file leaves the tail of each
        channel at whatever `getBuiltInLut`/`openLut` allocated — zero — and the caller's
        `size==256` test passes. That is ij1's and it is why a 300-byte file that happens
        to start with `ICOL` becomes a LUT with a black tail rather than an error.

        `f.read(b, 0, n)` is `DataInputStream.read`, which may return short and ij1 does
        not check; Python's `read(n)` has the same freedom, so the slice assignment is
        written against what came back rather than against `n_colors`.
        """
        if is_url:                                        # :365-366
            raise NotTranscribed(
                "LutLoader.openBinaryLut:366 reads an NIH Image or raw LUT from "
                "new URL(fi.url+fi.fileName).openStream(), which needs "
                "ij.io.Opener's URL arm for a non-image resource -- PyFiji has "
                "opener.open_url for images only. Reached by LutLoader.openLut(String) "
                "on a path containing '://', which no menu row passes")
        n_colors = SIZE                                   # :370
        with open(fi.file_path(), "rb") as stream:        # :368-369
            if not raw:                                   # :371
                header = stream.read(4)                   # :373
                if len(header) < 4 or int.from_bytes(header, "big") != NIH_MAGIC:   # :374
                    return 0                              # :375-376
                stream.read(2)                            # :378, version
                count = stream.read(2)                    # :379, nColors
                if len(count) < 2:
                    return 0
                n_colors = int.from_bytes(count, "big")
                stream.read(_HEADER_TAIL)                 # :380-384
            for channel in range(3):                      # :386-388
                raw_bytes = stream.read(n_colors)
                fi.palette[:len(raw_bytes), channel] = np.frombuffer(
                    raw_bytes, dtype=np.uint8)
        if n_colors < SIZE:                               # :389
            interpolate(fi.palette, n_colors)             # :390
        return SIZE                                       # :392

    def _open_text_lut(self, fi):
        """`openTextLut`, LutLoader.java:395-415 — a tab- or comma-delimited palette.

        **This arm refused until [#331](https://github.com/aseeber/PyFiji/issues/331)**, on
        the stated reason that `TextReader.open` is *"a java.io.StreamTokenizer walk PyFiji
        does not have"* and that the class is `File ▸ Import ▸ Text Image...`'s own row.
        That ticket built the row, so the reason went false — and a refusal whose stated
        reason is no longer true is worse than either building the arm or leaving it
        (`ij.get_directory`'s own rule, applied to the arm it was written about).

        Reached only from `_open_lut`'s `size==0 && length>768`, which is a file longer
        than 768 bytes whose first four bytes are not `ICOL`. The module docstring is why
        no committed cell is on that path, and `tests/test_import_rows.py` is what grades
        it: a 256-row three-column text palette, and the 4-column/258-row header variants
        the crop below is for.

        **The shape gate is a window and not a minimum** (`:403-404`): 3 or 4 columns by
        256 to 258 rows, and anything else answers 0 — which `_open_lut` reads as *no
        palette* and reports through `_error`. So a 512-row text file is refused by width
        and never truncated.

        `x = width==4?1:0` and `y = height>256?1:0` (`:405-406`) are the row-label column
        and the header row: a four-column file is assumed to carry indices in column 0 and
        a 257- or 258-row file a heading, both dropped by the crop. Note the asymmetry —
        width is tested for *exactly* 4 and height for *more than* 256, so a 258-row file
        loses only its first row and its last row is read.

        `(byte)ip.getPixelValue(0,i)` (`:410-412`) is Java's float-to-byte narrowing:
        truncate toward zero to an `int`, then keep the low eight bits. So `255.7` is 255,
        `-1` is 255 and `256` is 0 — a wrap rather than a clamp, and the reason this reads
        the value through `int()` and a mask rather than through numpy's cast, which
        saturates.
        """
        tr = TextReader()                                 # :396
        tr.hide_errors()                                  # :397
        ip = tr.open_path(fi.file_path())                 # :398
        if ip is None:                                    # :399
            return 0                                      # :400
        height, width = ip.shape                          # :401-402
        if width < 3 or width > 4 or height < 256 or height > 258:      # :403
            return 0                                      # :404
        x = 1 if width == 4 else 0                        # :405
        y = 1 if height > 256 else 0                      # :406
        ip = ip[y:y + SIZE, x:x + 3]                      # :407-408
        for i in range(SIZE):                             # :409
            for channel in range(3):                      # :410-412
                fi.palette[i, channel] = int(ip[i, channel]) & 0xFF
        return SIZE                                       # :414

    def _create_image(self, fi, show):
        """`createImage(FileInfo, boolean)`, LutLoader.java:417-423 — the no-image door.

            IndexColorModel cm = new IndexColorModel(8, 256, fi.reds, fi.greens, fi.blues);
            ByteProcessor bp = createImage(cm);
            setProcessor(fi.fileName, bp);
            saveLUTName(this, fi);
            if (show) show();

        `setProcessor` and `show` are on `this`, because the class extends `ImagePlus` —
        see the class docstring for what stands in for that here. The title is
        `fi.fileName`, so clicking `Fire` with nothing open leaves a window called
        **fire**, lower case, the argument rather than the menu label.

        `show` is false only for a `.lut` opened by path (`run`'s `arg.equals("")`), and
        then this arm builds an image nothing displays and nothing keeps — ij1 leaves it
        on the loader instance and drops it with the instance.
        """
        cm = Lut(fi.palette)                              # :418
        bp = create_image(cm)                             # :419
        imp = ImagePlus(fi.file_name, bp.pixels, GRAY8, luts=[cm])    # :420
        imp.color_model = cm
        self.image = imp
        self._save_lut_name(imp, fi)                      # :421
        if show:                                          # :422
            imp.show()


#: `:378-384`'s five reads after `nColors`: `start`, `end` (2 bytes each), `fill1`,
#: `fill2` (8 each) and `filler` (4) — 24 bytes advanced and not one of them read back.
_HEADER_TAIL = 2 + 2 + 8 + 8 + 4


def _file_length(path):
    """`(int)new File(path).length()`, LutLoader.java:334-335.

    A function so the size gate has one seam a test can move: `_open_lut`'s partition is
    the module docstring's whole finding, and driving it needs 224, 768 and 970 byte
    files. ij1 answers **0** for a file that does not exist (`File.length`'s contract),
    which is `RAW_LENGTHS`' first entry — so a missing path takes the raw arm, reads
    nothing, and is refused by `size==0`. Python raises instead, and `_open_lut` catches
    it back to 0.
    """
    return int(os.path.getsize(path))


#: The fourteen rows, from `IJ_Props.txt` and `Menus.java`. Thirteen are
#: `Image ▸ Lookup Tables`' built-in palettes at the argument `getBuiltInLut` matches, and
#: the fourteenth is `File ▸ Import ▸ LUT... ` — **trailing space included**, which is
#: `IJ_Props.txt`'s own spelling of that entry and the key `executer.COMMANDS` holds.
#:
#: `Invert LUT` is `invert`, the one argument `run` answers before it looks a palette up.
#: `Apply LUT` is **not** here: it is `lut_applier`'s row and a different class.
#:
#: The 36 `.lut` **file** rows this submenu also draws are in no table at all — `Menus`'
#: `addLuts` adds a `MenuItem` and nothing else — so they arrive through
#: `executer.else_branch`'s `lut` rung and go on refusing there. This module does not
#: claim them; `executer.LADDER_GAPS` is where they are named.
MENU_ROWS = {
    "LUT... ": "",                                        # IJ_Props.txt, import
    "Fire": "fire",
    "Grays": "grays",
    "Ice": "ice",
    "Spectrum": "spectrum",
    "3-3-2 RGB": "3-3-2 RGB",
    "Red": "red",
    "Green": "green",
    "Blue": "blue",
    "Cyan": "cyan",
    "Magenta": "magenta",
    "Yellow": "yellow",
    "Red/Green": "redgreen",
    "Invert LUT": "invert",
}
MENU_COMMAND = LutLoader

#: All fourteen, because every one of them runs. A label in `MENU_ROWS` and not here
#: classifies as `an unbuilt arm` and stays in the backlog
#: (`command_survey.classify_row`), which is what this tuple is for — and
#: `executer.is_built` reads it because a class registered under many labels cannot say
#: with its name alone which of them work (#141).
BUILT_LABELS = tuple(MENU_ROWS)
