"""TRANSCRIPTION — ij/plugin/filter/LutViewer.java, `Image > Color > Show LUT`.

129 lines plus a 47-line `ImageWindow` subclass, one row, and **the only row of this
submenu whose measured cell is a picture**. `command-effects.tsv:173` records a third
image appearing on both specimens — `img.title=Look-Up Table`, `img.w=326`, `img.h=188`,
`img.bd=24`, `img.px=2c623b95` — so unlike the three guard rows beside it
([#335](https://github.com/aseeber/PyFiji/issues/335)) this one has a pixel digest as its
oracle, and a transcription either reproduces that digest or is not the row.

**It does, as of [#629](https://github.com/aseeber/PyFiji/issues/629).** The row draws all
61,288 pixels, opens the window and hashes to `2c623b95` on both specimens.

WHAT THE LAST TWO STATEMENTS COST, AND WHY NEITHER WAS A DRAWING API
====================================================================
`:49-51` takes a `Graphics2D` and sets exactly one rendering hint,
`KEY_TEXT_ANTIALIASING`, so `KEY_ANTIALIASING` keeps Java2D's own `VALUE_ANTIALIAS_OFF` —
and in that arm `flatten-reference.tsv`'s `java2d` group measures every shape this file
draws at **two colours**, the slanted lines included. #622 built all of those. What was
left was the three `drawString`s and one column, and both turned out to be a table rather
than an algorithm:

1. **The glyphs.** `ij1/glyph_pixels.txt` is Java2D glyph coverage at SansSerif 12, this
   row's face and size exactly, and it is the wrong table: its `aa=true` arm is
   `VALUE_TEXT_ANTIALIAS_LCD_HRGB` (`Java2.java:26`), the hint `Java2.setAntialiasedText`
   sets and twenty ij1 files call. `:50` names the greyscale `VALUE_TEXT_ANTIALIAS_ON`
   instead. `ij1/glyph_pixels_grey.txt` is the sibling atlas #629 measured, and
   `pyfiji/raster_painter.py` rasterises through it.
2. **Column 325**, which `:53`'s `fillRect(-1, 0, 326, 188)` never paints — see
   `CREATED_IMAGE_PIXEL`, where the old reading of *opaque black* turned out to be wrong
   and the right answer is the `ij.ImageJ` frame's own background.

`tools/lut_picture_reference.js` draws this whole picture in a JVM with no Fiji in it and
hashes it to `2c623b95` as well, so the cell and the reference agree from two instruments
and `docs/wayfinder/lut-viewer-picture.png` is the image a reader can look at.

THE GEOMETRY IS DERIVABLE AND IT AGREES WITH THE MEASUREMENT
============================================================
This is the part that is arithmetic rather than rendering, and it is transcribed below
because it is the only half of the row that is not rendering:

    imageWidth  = width  + 2*xMargin = 256 + 2*35 = 326        // :30, :28, :46
    imageHeight = height + 3*yMargin = 128 + 3*20 = 188        // :31, :29, :47

`command-effects.tsv:173` measured `img.w=326; img.h=188` on both specimens. Two numbers
this file computes from four constants and a running Fiji produced independently, which is
what `IMAGE_WIDTH`/`IMAGE_HEIGHT` and `tests/test_image_color_rows.py` §5 are for. They
were worth pinning while the row refused and they still are: the digest below them would
move if either were wrong, and these two say *which* of the two went.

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
   **built** as of [#493](https://github.com/aseeber/PyFiji/issues/493). It was then
   unreachable because the window was, and both halves are built now: `ij1/lut_window.py`
   and `ui/lut_window.py`.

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
**Nothing on `run`'s path.** The two statements that are read rather than driven are named
where they are: `GUI_SCALE`, which is `Prefs.getGuiScale()` and 1 on the team's install,
and `CREATED_IMAGE_PIXEL`, which is the surface `:48` hands back — and that one is now
graded by the committed digest rather than merely stated, because the 188 pixels it decides
are inside `img.px`.

`:122`'s window is `ij1/lut_window.py` and `ui/lut_window.py`. Its `List...` button runs:
`LutWindow.list` builds the four-column `ResultsTable` and shows it, which was the mechanism
`a displayed ResultsTable` until [#493](https://github.com/aseeber/PyFiji/issues/493).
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
#: **grey 237 rather than the opaque black this file read off the JDK until
#: [#629](https://github.com/aseeber/PyFiji/issues/629)**.
#:
#: `Component.createImage(int,int)` on a realised peer is `WComponentPeer.createImage`,
#: which is `Win32GraphicsConfig.createAcceleratedImage`: an `OffScreenImage` over a raster
#: the opaque colour model makes. The old reading stopped there and called the raster
#: zero-filled. **`OffScreenImage`'s constructor ends in `initBackground()`, which fills it
#: with the component's background colour**, and the component here is the `ij.ImageJ`
#: frame, whose background is a public static of that class: `ij.ImageJ.backgroundColor`,
#: measured `java.awt.Color[r=237,g=237,b=237]` by `tools/lut_picture_reference.js` off the
#: pinned jar with no Fiji running.
#:
#: So `:53`'s `fillRect(-1, 0, imageWidth, imageHeight)` — one pixel left of the origin, and
#: therefore one pixel short on the right — leaves **column 325 of 326 at grey 237**, 188
#: pixels of chrome inside a picture that is otherwise white. The off-by-one is ij1's and is
#: visible in any `Show LUT` window.
#:
#: **Three independent things agree on 237 and none of them is this constant.** The jjs
#: reference's digest is `2c623b95`, which is `command-effects.tsv:173`'s own; a brute-force
#: search over all 256 greys for the one that turns this port's picture into that digest
#: returns exactly one, `0xFFEDEDED`; and `tools/java_text_ref.js:44` is
#: `var BG = new Color(237, 237, 237);   // ImageJ.backgroundColor`.
#:
#: **That third one is this tree's own answer, written down and unread for the whole time
#: the wrong sentence stood.** A reference script written for a different ticket had both
#: the number and the field it comes from, in a comment, on one line. The old reading did
#: not look for an answer the repo might already hold; it walked the JDK from
#: `Component.createImage` and stopped at the allocation, one method above the one that
#: fills. `glyph_pixels_reference.js`'s own note about the evidence being *"already on the
#: bench and unread"* is the same shape one asset over.
CREATED_IMAGE_PIXEL = 0xFFEDEDED

#: `:20` — `setup`'s return, and the reason `tools/command_survey.py:1241` names this class
#: when it reports that a `PlugInFilter` is not the same claim as *"writes pixels"*:
#: `NO_CHANGES` says so in ij1's own vocabulary while `DOES_ALL` admits every type.
SETUP_FLAGS = plugin_filter.DOES_ALL + plugin_filter.NO_UNDO + plugin_filter.NO_CHANGES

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

    def run(self, ip, *, roi=None, mask=None, snapshot=None):
        """LutViewer.run, LutViewer.java:23-123 — one guard, then the picture.

        `roi`, `mask` and `snapshot` are `PlugInFilterRunner`'s keyword contract and are
        unread here, which is `SETUP_FLAGS`' `NO_CHANGES` seen from the other side: this
        filter writes no pixel into the image it was given, so the three things the runner
        hands a filter for editing in place have nothing to do. The `ImagePlus` it returns
        is a *new* image and reaches the screen through `:122` rather than through the
        runner's write-back.

        The guard is ij1's: `ip.getNChannels()==3` is an RGB processor, which has no
        `IndexColorModel` to show, and the message has **no title** (`:25`) — so it is
        `IJ.error`'s one-argument overload and aborts from the wrapper rather than from the
        body (`ij.py`'s `error` has the whole account).

        Everything from `:28` to `:112` is drawn. `:116` is where it stops, and the module
        docstring says what is on the other side of that statement.
        """
        from pyfiji.ij1 import (
            composite_image,
            image_plus as image_plus_module,
            lut as lut_module,
            lut_window,
        )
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
        if (
            self.imp.composite
            and self.imp.display_mode != composite_image.GRAYSCALE
            and self.imp.luts
        ):
            lut = self.imp.luts[self.imp.position[0] - 1]
        else:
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
        painter.draw_string("0", x - int(4 * GUI_SCALE), y)            # :116
        painter.draw_string(str(map_size - 1),                         # :117
                            x + width - int(10 * GUI_SCALE), y)
        painter.draw_string("255", int(7 * GUI_SCALE),                 # :118
                            y_margin + int(4 * GUI_SCALE))
        # `:119`'s `g.dispose()` releases a `Graphics2D` this port does not allocate.
        imp2 = image_plus_module.ImagePlus(                            # :121
            IMAGE_TITLE,
            painter.buffer.reshape(1, 1, 1, IMAGE_HEIGHT, IMAGE_WIDTH).copy(),
            image_plus_module.COLOR_RGB)
        lut_window.open_window(imp2, ip)                               # :122
        return imp2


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
#:
#: **`MENU_ROWS` and no `MENU_GAPS` as of
#: [#629](https://github.com/aseeber/PyFiji/issues/629)**, where it had been the other way
#: round since this module existed. A click now draws all 61,288 pixels, opens the window
#: and leaves the picture `command-effects.tsv:173` measured, so
#: `command_survey.classify_row` answers **runs** — which it may, because `LutViewer.run`
#: has no `raise` left on its path.
MENU_ROWS = {
    "Show LUT": "",                                   # IJ_Props.txt color09
}

#: `_register_module` refuses a `MENU_ROWS` with no `MENU_COMMAND` by name.
MENU_COMMAND = LutViewer
