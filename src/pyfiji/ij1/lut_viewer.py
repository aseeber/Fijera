"""TRANSCRIPTION — ij/plugin/filter/LutViewer.java, `Image > Color > Show LUT`.

129 lines plus a 47-line `ImageWindow` subclass, one row, and **the only row of this
submenu whose measured cell is a picture**. `command-effects.tsv:173` records a third
image appearing on both specimens — `img.title=Look-Up Table`, `img.w=326`, `img.h=188`,
`img.bd=24`, `img.px=2c623b95` — so unlike the three guard rows beside it
([#335](https://github.com/aseeber/PyFiji/issues/335)) this one has a pixel digest as its
oracle, and a transcription either reproduces that digest or is not the row.

It cannot, and the reason is one call: every pixel of that image is drawn by
`java.awt.Graphics2D` (`:49-119`), including three `drawString`s in `SansSerif` 12 with
`KEY_TEXT_ANTIALIASING` turned on (`:50-51`, `:116-118`). So the row refuses, and it is
the mechanism queue's **twenty-ninth** name.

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
PyFiji has a `java.awt.Graphics` seam and two adapters for it, and neither is the answer.
`painter.Painter` is specified in Java semantics precisely so ij1's **chrome** reproduces,
and `ui/painter.py` satisfies it through Qt — where the oracle is a screenshot compared by
eye and by `docs/wayfinder/*.png`. Here the oracle is `img.px=2c623b95`, the digest of an
image the row leaves open for measuring, and Qt's glyph rasteriser is not Java2D's. So
what is missing is not a drawing API; it is **Java2D's own rasterisation**, which is the
mechanism named below and the thing `docs/wayfinder/font-faces.md`'s measurements would
have to grow into before this row can be built.

WHAT IS NOT TRANSCRIBED
=======================
Everything from `:48` on. In order: `IJ.getInstance().createImage` (`:48`), the
`Graphics2D` and its text-antialiasing hint (`:49-51`), the white fill and black frame
(`:52-55`), the red/grayscale polyline (`:57-76`), the green and blue polylines
(`:78-108`), `LookUpTable.drawColorBar` (`:112`), the three `drawString`s (`:116-118`),
`new ImagePlus("Look-Up Table", img)` (`:121`) and the `LutWindow` with its `List...`
button (`:122`, `:131-177`).
"""
from __future__ import annotations

from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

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

#: `:20` — `setup`'s return, and the reason `tools/command_survey.py:1241` names this class
#: when it reports that a `PlugInFilter` is not the same claim as *"writes pixels"*:
#: `NO_CHANGES` says so in ij1's own vocabulary while `DOES_ALL` admits every type.
SETUP_FLAGS = plugin_filter.DOES_ALL + plugin_filter.NO_UNDO + plugin_filter.NO_CHANGES

#: The mechanism this row waits on. One sentence naming one mechanism,
#: `memory_monitor.NOT_TRANSCRIBED_SENTENCE`'s rule — the polylines, the colour bar and the
#: `LutWindow` button are named in this module's docstring and not in the refusal.
#:
#: **Phrased for the rasteriser and not for `java.awt.Graphics2D` the interface**, because
#: PyFiji has that interface: `pyfiji/painter.py` is it, specified in Java semantics, and
#: `ui/painter.py` satisfies it through Qt onto a widget. Naming the API would price a seam
#: this project built; what no adapter here produces is Java2D's *pixels*, and this row's
#: whole product is a digest of them.
NOT_TRANSCRIBED_SENTENCE = (
    "java.awt.Graphics2D's own rasterisation, which is this row's entire product: "
    "LutViewer draws a 326x188 image with drawRect, 256 drawLine steps per channel, "
    "LookUpTable.drawColorBar and three SansSerif-12 drawStrings under "
    "KEY_TEXT_ANTIALIASING (LutViewer.java:49-119), and command-effects.tsv:173 pins what "
    "came out as img.px=2c623b95 on both specimens. pyfiji/painter.py is the same API and "
    "ui/painter.py rasterises it with Qt, which is a different picture of the same drawing")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `memory_monitor._refuse`'s contract; see `thread_lister._refuse`.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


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
        """LutViewer.run, LutViewer.java:23-123 — one guard, then the drawing.

        The guard is ij1's and it is the only thing this row can answer:
        `ip.getNChannels()==3` is an RGB processor, which has no `IndexColorModel` to
        show, and the message has **no title** (`:25`) — so it is `IJ.error`'s
        one-argument overload and aborts from the wrapper rather than from the body
        (`ij.py`'s `error` has the whole account). Everything from `:28` on is the picture.
        """
        if _n_channels(ip) == 3:                                       # :24
            IJ.error("RGB images do not have LUTs.")                   # :25
            return                                                     # :26
        _refuse()                                                      # :28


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
