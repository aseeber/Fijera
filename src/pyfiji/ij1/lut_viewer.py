"""TRANSCRIPTION — ij/plugin/filter/LutViewer.java, `Image > Color > Show LUT`.

129 lines plus a 47-line `ImageWindow` subclass, one row, and **the only row of this
submenu whose measured cell is a picture**. `command-effects.tsv:173` records a third
image appearing on both specimens — `img.title=Look-Up Table`, `img.w=326`, `img.h=188`,
`img.bd=24`, `img.px=2c623b95` — so unlike the three guard rows beside it
([#335](https://github.com/aseeber/PyFiji/issues/335)) this one has a pixel digest as its
oracle, and a transcription either reproduces that digest or is not the row.

It still cannot, and after
[#622](https://github.com/aseeber/PyFiji/issues/622) the reason is **three statements wide
rather than seventy-two**. `:50` sets `KEY_TEXT_ANTIALIASING` and nothing else, so
`KEY_ANTIALIASING` keeps Java2D's own `VALUE_ANTIALIAS_OFF` — and in that arm
`flatten-reference.tsv`'s `java2d` group measures every primitive this file draws at
**two colours**, the slanted lines included. The frame, the 255 polyline segments and
`LookUpTable.drawColorBar` are therefore drawn below, through `pyfiji.raster_painter`; the
row stops at `:116`, the first of three `drawString`s in `SansSerif` PLAIN 12 under the
**greyscale** `VALUE_TEXT_ANTIALIAS_ON`.

WHY THE ATLAS FIVE OTHER ROWS USE IS NOT THIS ROW'S ATLAS
=========================================================
`ij1/glyph_pixels.txt` is Java2D glyph coverage measured at SansSerif 12, which is this
row's face and size exactly — and it is the wrong table, for a reason its own header
states: its `aa=true` arm is `VALUE_TEXT_ANTIALIAS_LCD_HRGB` (`Java2.java:26`), the hint
`Java2.setAntialiasedText` sets and twenty ij1 files call. `LutViewer.java:50` is one of
the **five** sites that name the greyscale `VALUE_TEXT_ANTIALIAS_ON` literally
(`ui/painter.py:50-59` lists all five), and the two hints are two rasterisers: the LCD arm
needs a per-channel `c` mode in the atlas because its three channels disagree, and
`flatten-reference.tsv`'s 32 `drawString` colours are every one of them a grey because its
arm does not.

So the gap is not a drawing API and not a glyph atlas in general. It is **greyscale
coverage for `0`, `2` and `5` at SansSerif PLAIN 12, black on white**, and the one
greyscale size-12 reference this tree holds — `docs/wayfinder/text-java2d-grey-12.png`,
written by `tools/java_text_ref.js` — draws `512x512 pixels; 8-bit; 256K` over a 237
background and carries no `0`. A headful round that adds a `0` to that sample, or a
greyscale arm to `tools/glyph_pixels_reference.js`, is the whole remaining bill; see
`CREATED_IMAGE_PIXEL` for the second, smaller thing that is read rather than measured.

THE GEOMETRY IS DERIVABLE AND IT AGREES WITH THE MEASUREMENT
============================================================
This is the part that is arithmetic rather than rendering, and it is transcribed below
because it is the only half of the row that is not rendering:

    imageWidth  = width  + 2*xMargin = 256 + 2*35 = 326        // :30, :28, :46
    imageHeight = height + 3*yMargin = 128 + 3*20 = 188        // :31, :29, :47

`command-effects.tsv:173` measured `img.w=326; img.h=188` on both specimens. Two numbers
this file computes from four constants and a running Fiji produced independently, which is
what `IMAGE_WIDTH`/`IMAGE_HEIGHT` and `tests/test_lut_viewer.py` are for — the row is
refused and its frame is still pinned.

`guiScale` is `Prefs.getGuiScale()` (`:15`), **1 on the team's install** — `ij1/gui.py`
declines `GUI.scale` for the same reason — so every `(int)(n*guiScale)` in the file is `n`
and the multiplication is kept in the citations rather than in the code.

WHAT THE SOURCE SAYS THAT ONLY READING IT SAYS
==============================================
1. **`drawSteps` is false for every LUT this row can be given.** `:62` is
   `width > mapSize`, and `width` is 256 while an `IndexColorModel`'s map size is 256 for
   every 8-bit image — so the *"more than 1 pxl per color"* branch (`:69-71`, two lines per
   entry) is dead here and the plain `drawLine` at `:72-73` is the live one. The branch
   exists for a sub-256-entry LUT, which `ij.LookUpTable` permits and no menu row produces.
2. **The plot is drawn at half height and half a level off centre.** `:65`, `:68` and
   their green/blue twins are `yMargin + height - 1 - round(((v & 0xff) - 0.5)/2)`, so a
   255 lands 127 px above the baseline in a 128 px box and the `-0.5` biases each step
   toward the lower pixel. `scaled_x` below is the other axis and rounds `0.5 + (x+0.5)*w/n`
   (`:126`), which is why the first vertical sits at `x = -0.5`.
3. **Grayscale and colour are one loop and three.** `isGray` is read at `:44` off the
   `LookUpTable` the line above built; it picks black over red (`:57-60`) and skips the
   green and blue
   passes entirely (`:78-108`), so a grayscale LUT is drawn once and a colour LUT three
   times over the same axes.
4. **`LutWindow` is an `ImageWindow` with a button** (`:131-177`), not a plugin frame — so
   this row's window is *not* the absence `ij1/channels.py` and `ij1/color_picker.py` name,
   and folding the three rows under one mechanism would be wrong about two of them. Its
   `List...` button builds a four-column `ResultsTable` and calls `rt.show("LUT")`
   (`:158-175`) — which was `a displayed ResultsTable`, a mechanism the queue held, and is
   **built** as of [#493](https://github.com/aseeber/PyFiji/issues/493). It was reached only by
   a click on a window this row cannot open and still is, so what changed is the reason: the
   button is unreachable because the window is, and not because the table has nowhere to go.

WHY THE MECHANISM IS NOT `pyfiji.painter.Painter`
=================================================
PyFiji has a `java.awt.Graphics` seam and three adapters for it, and the Qt one is not the
answer. `painter.Painter` is specified in Java semantics precisely so ij1's **chrome**
reproduces, and `ui/painter.py` satisfies it through Qt — where the oracle is a screenshot
compared by eye and by `docs/wayfinder/*.png`. Here the oracle is `img.px=2c623b95`, the
digest of an image the row leaves open for measuring, and Qt's rasteriser is not Java2D's.
The third adapter, `pyfiji/raster_painter.py`, writes pixels instead of widgets and is
graded against Java2D's own rasters, which is why it is the one this file draws through.

WHAT IS NOT TRANSCRIBED
=======================
Three things, where it was everything from `:48` on. **The three `drawString`s** at
`:116-118`, which is the refusal; **the initial content of `:48`'s `createImage` raster**,
read off the JDK rather than measured — `CREATED_IMAGE_PIXEL` carries the reading, and the
one-pixel-left white fill at `:53` is what leaves a column of it showing; and
**`:121-122`'s `ImagePlus` and `LutWindow`**, which are unreached because `:116` raises
above them — an `ImageWindow` subclass with a `List...` button, not a plugin frame.
"""
from __future__ import annotations

from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.ij import IJ

#: `:15`, `Prefs.getGuiScale()`. **1 on the team's install**, which `ij1/gui.py` measures
#: and declines `GUI.scale` over. Every `(int)(n*guiScale)` in `LutViewer.java` is `n`
#: here, so the constants below are ij1's literals unscaled.
GUI_SCALE = 1

#: `:28-31`, `:34` — the plot box and its margins, in the order the source declares them.
X_MARGIN = 35
Y_MARGIN = 20
WIDTH = 256
HEIGHT = 128
BAR_HEIGHT = 12

#: `:46-47`, and **the two numbers the committed cell measured independently**:
#: `command-effects.tsv:173` reads `img.w=326; img.h=188` on both specimens. Written as the
#: arithmetic rather than as the literals, so a reader who changes a margin sees the frame
#: move; `tests/test_lut_viewer.py` is where the two sides are joined.
IMAGE_WIDTH = WIDTH + 2 * X_MARGIN
IMAGE_HEIGHT = HEIGHT + 3 * Y_MARGIN

#: `:121`'s `new ImagePlus("Look-Up Table", img)`. The label draws `Show LUT` and the
#: window is titled `Look-Up Table`, which is the third row of this ticket whose label and
#: window title differ — see `color_picker.WINDOW_TITLE`. `command-effects.tsv:173`'s
#: `titles=second|s.tif|Look-Up Table` is where that was measured.
IMAGE_TITLE = "Look-Up Table"

#: `java.awt.Color`'s four named constants, as `:52`, `:54`, `:58`, `:60`, `:79` and `:94`
#: ask for them. `Color.green` is `(0,255,0)` and not the web colour of that name, which is
#: the one of the four a reader can get wrong.
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)

#: `:48`'s `IJ.getInstance().createImage(imageWidth, imageHeight)`, as a pixel value — and
#: **a reading of the JDK rather than a measurement**, which is the second thing standing
#: between this module and `command-effects.tsv:173`'s digest.
#:
#: `Component.createImage(int,int)` on a realised peer is `WComponentPeer.createImage`,
#: which is `Win32GraphicsConfig.createAcceleratedImage`: an `OffScreenImage` over a
#: raster the opaque colour model makes, zero-filled, which is opaque black. So `:53`'s
#: `fillRect(-1, 0, imageWidth, imageHeight)` — one pixel left of the origin, and therefore
#: one pixel short on the right — leaves **column 325 of 326 at whatever that raster
#: started as**, 188 pixels nothing here has measured. The off-by-one is ij1's and is
#: visible in any `Show LUT` window; what it exposes is a JDK default this port has never
#: driven.
CREATED_IMAGE_PIXEL = 0xFF000000

#: `:20` — `setup`'s return, and the reason `tools/command_survey.py:1241` names this class
#: when it reports that a `PlugInFilter` is not the same claim as *"writes pixels"*:
#: `NO_CHANGES` says so in ij1's own vocabulary while `DOES_ALL` admits every type.
SETUP_FLAGS = plugin_filter.DOES_ALL + plugin_filter.NO_UNDO + plugin_filter.NO_CHANGES

#: The mechanism this row waits on. One sentence naming one mechanism,
#: `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule.
#:
#: **It names `Java2D's antialiased coverage` now, which is `Calibration Bar...`'s entry
#: and not this row's own.** `java.awt.Graphics2D's own rasterisation` was right while the
#: whole picture was unbuilt — it was a seventy-two line statement about a `Graphics2D` —
#: and #622 made it wrong by building every statement of that picture except three
#: `drawString`s. What is left is one table of glyph coverage, and it is the *same* table
#: `calibration_bar.NOT_TRANSCRIBED` waits on: that row reaches it through `flatten`'s
#: `KEY_ANTIALIASING` ON with the text hint left deferring, this one through `:50`'s
#: explicit greyscale `VALUE_TEXT_ANTIALIAS_ON`, and the two hints resolve to the same
#: rasteriser. So the queue loses a name without a label running, which #290's rule —
#: *a mechanism is named for what a row waits on* — reaches once the waiting gets shorter.
NOT_TRANSCRIBED_SENTENCE = (
    "Java2D's antialiased coverage of a glyph, which LutViewer.java:116-118 asks for three "
    "times and which nothing above that line still waits on. :50 sets "
    "KEY_TEXT_ANTIALIASING to the greyscale VALUE_TEXT_ANTIALIAS_ON, not the "
    "VALUE_TEXT_ANTIALIAS_LCD_HRGB of Java2.java:26 that ij1/glyph_pixels.txt measured, so "
    "the atlas five other rows rasterise text through does not cover this row at all. The "
    "strings are 0, 255 and 255 in SansSerif PLAIN 12 black on white, and the only "
    "greyscale size-12 reference in the tree, docs/wayfinder/text-java2d-grey-12.png, "
    "draws 512x512 pixels; 8-bit; 256K over a 237 background and carries no 0")


def _plot_y(value: int, y_margin: int = Y_MARGIN, height: int = HEIGHT) -> int:
    """`yMargin + height - 1 - (int)Math.round(((v&0xff)-0.5)*guiScale/2)`.

    `LutViewer.java:65` and `:68` and their green and blue twins at `:81`, `:84`, `:96` and
    `:99` — six copies of one expression, written once here because the only thing that
    varies between them is which palette column `v` comes from.

    **The plot is half height and half a level off centre**, which is the whole content of
    the expression: the `/2` puts a 255 at 127 rows above the baseline inside a 128 row box,
    and the `-0.5` biases each step toward the lower pixel so that entries 0 and 1 share a
    row rather than 1 and 2.

    `java_round_to_int` and not `round`, and here that is a **faithfulness choice with no
    pixel behind it**, which is worth saying so nobody later reads it as a repair:
    `(v-0.5)/2` is `(2v-1)/4`, an odd numerator over four is never a half-integer, so this
    expression has no ties for any `v` in `0..255` and Java's half-up and Python's
    half-to-even cannot disagree about it. `scaled_x` below is the axis where they do — its
    first call rounds an exact `0.5` and the docstring there is the one with a pixel in it.
    """
    from pyfiji.ij1.image_plus import java_round_to_int

    return y_margin + height - 1 - java_round_to_int((value - 0.5) * GUI_SCALE / 2)


def scaled_x(x: float, x_margin: int = X_MARGIN, width: int = WIDTH,
             map_size: int = 256) -> int:
    """scaledX, LutViewer.java:125-127.

        return xMargin + (int)Math.round(0.5 + (x+0.5)*width*(1.0/mapSize));

    Transcribed although its only caller is not, for the reason
    `memory_monitor.WIDTH` is declared: this is the whole horizontal geometry of the plot,
    it is arithmetic rather than rendering, and re-deriving it from a Java expression whose
    two `+0.5`s do two different jobs is work that only has to be done once.
    One centres the sample in its column; the other is `Math.round`'s own, spelled out
    because Java rounds half **up** and Python's `round` does not.

    `java_round_to_int` is `ij1/image_plus.py`'s transcription of that difference, and the
    first call the plot makes is where it shows: `scaled_x(-0.5)` is
    `x_margin + Math.round(0.5)`, which is `x_margin + 1` in Java and `x_margin` under
    Python's half-to-even. So the polyline's first vertical stands one pixel inside the
    frame `:55` drew, and a transcription using the builtin would put it on the frame.
    """
    from pyfiji.ij1.image_plus import java_round_to_int

    return x_margin + java_round_to_int(0.5 + (x + 0.5) * width * (1.0 / map_size))


class LutViewer:
    """LutViewer, LutViewer.java:14-129. A `PlugInFilter`: `setup` then `run(ip)`."""

    def __init__(self):
        self.imp = None

    def setup(self, arg, imp):
        """LutViewer.setup, LutViewer.java:18-21 — the image, then the flags.

        Transcribed rather than refused, because it is two statements and because
        `SETUP_FLAGS` is a claim `tools/command_survey.py` already cites: a row whose
        `PlugInFilter` returns `NO_CHANGES` is a row whose invariant tier is not the
        surprise ADR 0014 read it as.
        """
        self.imp = imp                                                 # :19
        return SETUP_FLAGS                                             # :20

    def run(self, ip):
        """LutViewer.run, LutViewer.java:23-123 — one guard, then the picture.

        The guard is ij1's: `ip.getNChannels()==3` is an RGB processor, which has no
        `IndexColorModel` to show, and the message has **no title** (`:25`) — so it is
        `IJ.error`'s one-argument overload and aborts from the wrapper rather than from the
        body (`ij.py`'s `error` has the whole account).

        Everything from `:28` to `:112` is drawn. `:116` is where it stops, and the module
        docstring says what is on the other side of that statement.
        """
        from pyfiji.ij1 import lut as lut_module
        from pyfiji.ij1.image_plus import java_round_to_int
        from pyfiji.raster_painter import RasterPainter

        if _n_channels(ip) == 3:                                       # :24
            IJ.error("RGB images do not have LUTs.")                   # :25
            return                                                     # :26

        x_margin, y_margin = X_MARGIN, Y_MARGIN                        # :28-29
        width, height = WIDTH, HEIGHT                                  # :30-31
        bar_height = BAR_HEIGHT                                        # :34

        # `:37-39`. ij1 re-points `ip` at `imp.getChannelProcessor()` and builds a
        # `LookUpTable` from *that* processor's colour model, which is the current
        # channel's for a composite and `getProcessor()`'s for everything else.
        # `ImagePlus.color_model` is that store here — `lut.create_lut` is the sibling
        # that asks `getProcessor()` instead, and the two differ on one image kind.
        lut = self.imp.color_model
        map_size = lut_module.map_size(lut)                            # :40
        palette = lut_module.palette_bytes(lut)                        # :41-43
        is_gray = lut.is_grayscale()                                   # :44

        painter = RasterPainter(IMAGE_WIDTH, IMAGE_HEIGHT)             # :46-48
        painter.buffer[:] = CREATED_IMAGE_PIXEL
        painter.set_text_antialias(True)                               # :49-50
        painter.set_font(12 * GUI_SCALE)                               # :51
        painter.set_color(WHITE)                                       # :52
        painter.fill_rect(-1, 0, IMAGE_WIDTH, IMAGE_HEIGHT)            # :53
        painter.set_color(BLACK)                                       # :54
        painter.draw_rect(x_margin, y_margin - 1, width + 1, height + 1)   # :55

        painter.set_color(BLACK if is_gray else RED)                   # :57-60

        draw_steps = width > map_size                                  # :62
        x_shift = 0.5 if draw_steps else 0.0                           # :63
        for channel in (0, 1, 2):                                      # :66, :82, :97
            if channel and is_gray:                                    # :78
                break
            if channel == 1:
                painter.set_color(GREEN)                               # :79
            elif channel == 2:
                painter.set_color(BLUE)                                # :94
            x1 = scaled_x(-0.5, x_margin, width, map_size)             # :64, :80, :95
            y1 = _plot_y(int(palette[0][channel]), y_margin, height)   # :65, :81, :96
            for i in range(map_size):
                x2 = scaled_x(i + x_shift, x_margin, width, map_size)  # :67, :83, :98
                y2 = _plot_y(int(palette[i][channel]), y_margin, height)   # :68, :84, :99
                if draw_steps:                                         # :69
                    if i > 0:
                        painter.draw_line(x1, y1, x1, y2)              # :70
                    painter.draw_line(x1, y2, x2, y2)                  # :71
                elif i > 0:                                            # :72
                    painter.draw_line(x1, y1, x2, y2)                  # :73
                x1, y1 = x2, y2                                        # :74-75

        x = x_margin                                                   # :110
        y = y_margin + height + java_round_to_int(2 * GUI_SCALE)       # :111
        lut_module.draw_color_bar(lut, painter, x, y, width, bar_height)   # :112

        y += bar_height + int(15 * GUI_SCALE)                          # :114
        painter.set_color(BLACK)                                       # :115
        # `:116-118`, and the first of the three is where the row stops. The statements
        # after it are written out rather than elided because the raise is `RasterPainter`'s
        # and not this module's: it comes from the statement Java2D would have drawn at,
        # which is the rule `raster_painter.py` states and `flatten` already relies on.
        painter.draw_string("0", x - int(4 * GUI_SCALE), y)            # :116
        painter.draw_string(str(map_size - 1),                         # :117
                            x + width - int(10 * GUI_SCALE), y)
        painter.draw_string("255", int(7 * GUI_SCALE),                 # :118
                            y_margin + int(4 * GUI_SCALE))
        # `:121-122` — `new ImagePlus("Look-Up Table", img)` over `painter.buffer`, then
        # the `LutWindow`. Unreached, and `WINDOW_NOT_BUILT` is what it would cost.
        raise AssertionError("unreachable: :116 raises")               # pragma: no cover


def _n_channels(plane) -> int:
    """`ImageProcessor.getNChannels`, as `LutViewer.run:24` asks it.

    ij1's is 3 for a `ColorProcessor` and 1 for every other processor
    (`ColorProcessor.java:1419-1421` returns 3; `ImageProcessor.java:2696-2698` returns 1
    and says *"superseded by ColorProcessor"* in the body), which ADR 0007 makes a
    question about the plane's own `image_type` rather than about a class: there is one
    `Plane` where ij1 has six processors, and `COLOR_RGB` is the packed one.
    """
    from pyfiji.ij1.image_plus import COLOR_RGB

    return 3 if plane.image_type == COLOR_RGB else 1


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `IJ_Props.txt` `color09="Show LUT"`, and the label is
#: also the fifth item of `Image > Color > Channels Tool...`'s *More »* popup
#: (`channels.MORE_ITEMS`) — a second door that opens no second row, because that popup is
#: inside a window `ij1/channels.py` refuses.
MENU_GAPS = {
    "Show LUT": NOT_TRANSCRIBED_SENTENCE,             # IJ_Props.txt color09
}
