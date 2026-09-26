"""TRANSCRIPTION — ij/plugin/Grid.java, and `Analyze ▸ Tools ▸ Grid...`.

Two hundred and eighty-eight lines of ij1, eleven methods, two statics — and the row stops at
a selection class, one statement *above* the dialog that is supposed to ask for it. For
[#367](https://github.com/aseeber/PyFiji/issues/367); findings in
`docs/wayfinder/grid-rows.md`.

    run(arg)                  four statements, and two of them read the overlay       :38-46
    drawCircles(size)         a Bezier per node, `Points` and `Circles` both          :49-68
    drawCrosses()             two segments per node, with a 3-pixel floor             :70-85
    drawLines()               `linesV` verticals and `linesH` horizontals             :87-102
    drawHorizontalLines()     the same loop with the first half deleted              :104-114
    drawGrid(Shape)           **two arms, and only one of them builds a ShapeRoi**   :116-146
    showDialog()              the prologue, six widgets, the listener, the cancel    :148-195
    dialogItemChanged(gd,e)   the whole of the arithmetic                            :197-243
    drawGrid()                a six-way dispatch over five method names              :245-259
    getSettings()             one `Prefs.get` and five assignments                   :261-277
    saveSettings()            one `Prefs.set` and one static                         :279-286

THE REFUSAL IS A SELECTION CLASS AND IT IS REACHED BEFORE THE DIALOG IS SHOWN
=============================================================================

`drawGrid:127` is `Roi roi = new ShapeRoi(shape)`, and PyFiji has no `ij.gui.ShapeRoi` — the
same absence `ij1/duplicator.py:706` refuses `cropRoi`'s edge clip at, and ADR 0007's
`Roi`-with-a-type carries `COMPOSITE` as a number with no class behind it. So this is a
`NeedsMechanism` row on `ij.gui.ShapeRoi`, and `NOT_TRANSCRIBED_SENTENCE` below is what a
click says.

**What makes the refusal's position unusual is that it is above the dialog.**
`showDialog:182` is a bare `dialogItemChanged(gd, null)` and `:183` is `gd.showDialog()`, so
ij1 computes the grid, builds the path and puts a `ShapeRoi` on the user's overlay *before*
the window the user would cancel it from exists. `ij.plugin.CircularRoiMaker` is the near
neighbour — `showDialog:36` draws before `:38`'s slider — and one word separates them: that
one replaces the **selection**, which `:41-46` puts back; this one replaces the **overlay**,
and `:184-192` puts it back only on one of two arms. §1 of the rows doc is that asymmetry.

THE ARM THAT NEVER BUILDS A ShapeRoi IS THE ARM THAT DELETES
=============================================================

`drawGrid(Shape)` is two arms and the null one is the whole of `Grid type: None`:

    if (shape==null) {
        Overlay overlay = imp.getOverlay();
        if (overlay!=null) {
            if (overlay.size()>1) {
                overlay.remove(GRID);
                imp.draw();
            } else
                imp.setOverlay(null);
        }
    }

**`overlay.size()>1` is a count of everybody's ROIs and the two arms are not two ways of
removing a grid**: one is `remove(GRID)`, which names the thing it is removing, and the other
is `setOverlay(null)`, which does not. So an image carrying exactly **one** overlay ROI of its
own loses it — measured, and on the very precondition
`docs/wayfinder/command-effects.tsv:374` recorded this row against: `ovl=1:4,4,8,8`.

And `showDialog:184-192`'s cancel arm cannot put it back, because its guard is
`overlay!=null && gridOnEntry!=null` and `:124` has just made the first conjunct false. The
`else` is `drawGrid(null)`, which finds a null overlay and does nothing. Measured as
`cancel.restorable` in the `overlay` group — `false` for the one-ROI entry state on both
specimens, `true` for the two-ROI one.

**This is the only arm of the row PyFiji can execute end to end**, and it is therefore the
one the refusal hides: `NeedsMechanism` answers before `Executer` builds the class, so a
PyFiji click on `Grid...` cannot destroy an overlay where ij1's does. That asymmetry is in
the user's favour and it is the second time this submenu pair has produced one —
`circular_roi_maker`'s module docstring is the first.

SIX NAMES, FIVE CONSTANTS, AND TWO OF THE CONSTANTS ARE THE SAME NUMBER
========================================================================

`:17` is `LINES=0, HLINES=1, CROSSES=2, POINTS=3, CIRCLES=4, NONE=4` and `:18` gives `types`
**six** entries. So `types[NONE]` is `"Circles"`, the sixth name has no constant, and the two
names for `4` cannot both be right. Nothing indexes by `NONE` — `drawGrid:247-258` dispatches
on five `types[...]` and lets `"None"` fall through to the `else` — so the collision changes
no answer, and the `statics` group measures it anyway: a table that carried only what the row
observes could not say that a constant is dead rather than wrong.

**`HLINES` is `"Horizontal Lines"` and `CROSSES` is `types[2]`**, so the array's order is
Lines, Horizontal Lines, Crosses, Points, Circles, None while the constants' order is Lines,
Horizontal Lines, Crosses, Points, Circles/None. The two agree for every index the row uses,
which is what makes the collision invisible rather than harmless.

THE NODE COUNT IS A COUNT OF PATH ELEMENTS AND NOT OF NODES ON THE IMAGE
========================================================================

`:237-238` are `linesV = (int)((width-xstart)/tileWidth)+1` and its twin, and `:137` is
`IJ.showStatus(linesV*linesH+" nodes")`. When `width-xstart` is an exact multiple of
`tileWidth` the `+1` puts a whole column at `x == width`, one pixel outside the image — and
`Center grid on image` is what makes that exact, because `:228` is
`xstart = (int)Math.round((width%tileWidth)/2.0)` and a tile that divides the width gives a
remainder of zero. Measured: a 64x64 image with `area=64` and `center` reports **81** nodes
where 64 are on the image, and with `Crosses` the path's box is `-3,-3,71,71` on a 64-pixel
square. The `carea64` and `ccross` cases are those two.

THE RANDOM ARM IS A ROW WITH NO REPEATABLE ANSWER, AND THE SEED IS WHERE IT IS GRADED
======================================================================================

`:19` is `private Random random = new Random(System.currentTimeMillis())`, so two clicks of
`Random offset` on the same image give two different grids and no instrument could diff them.
`random` below is therefore a field like ij1's — `ij1/java_random.py`'s `Random`, which is
`java.util.Random` bit for bit — and every case in `docs/wayfinder/grid-reference.tsv`
reseeds it with `367` before the drive. What that buys is the `random` group: the first four
doubles of that stream, and the two `(int)(nextDouble()*tile)` the row makes of them.

**The macro arm draws four and uses the last two.** `GenericDialog.showDialog:1509-1512`
disposes without showing under options and `dispose:1948` calls the first listener a second
time, so a scripted `Random offset` click consumes two pairs and keeps the second. PyFiji
stops inside the *first* call, so `docs/wayfinder/grid-rows.md` §5 is where the two readings
are named and `tools/grid_survey.py`'s `GATED` is where the four cells it costs are declined
rather than fudged.

WHAT IS MEASURED AND WHAT COULD NOT BE
=======================================

`docs/wayfinder/grid-reference.tsv` is ij1 answering under `jjs` with no Fiji running —
`tools/grid_reference.js`, driven by `tools/grid_survey.py --measure` and diffed by
`--compare`. Seven groups: the class's declared state, `showDialog`'s prologue, the listener
invoked once, the whole row on the macro arm, the four overlay entry states, `getSettings` and
`saveSettings`, and the seeded stream.

Three things it does not carry, all named in the rows doc §6:

* **the cancel arm as a statement.** `gd.wasCanceled()` is false under options and true only
  behind a shown dialog, which is the `desktop` lock. What the reference measures instead is
  the *precondition* the cancel reads — `imp.getOverlay()` and `gridOnEntry` after the arm
  above it ran — and those decide which branch a cancel takes.
* **`IJ.showStatus`'s string.** `IJ.java:462-464` hands it to the `ij.ImageJ` instance and
  keeps no copy; there is no instance without a main window. The `nodes` cell is `linesV*linesH`
  and the concatenation is graded against the Java source text.
* **the two `Checkbox` handles.** `:177-181` runs only when `!isMacro`, so a driven row never
  reaches `getCheckboxes()`, and `:208-209`'s `centerCheckbox.setState(false)` is transcribed
  under a null that is ij1's own on this arm.

NOT TRANSCRIBED
===============

`new ShapeRoi(shape)` at `:127`, and nothing else. `GeneralPath` is here as `Path` below —
the three methods this row calls on it and the two `java.awt.geom` rules a `ShapeRoi` reads
off it — because the path is ij1's **data** and `ShapeRoi` is the absent **artefact**, and
refusing at the container would have put every coordinate this row computes out of reach.
"""
from __future__ import annotations

import math
import struct
import time

from pyfiji.ij1 import java_random, macro, overlay as overlay_module, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `:13` — the preference `getSettings` reads and `saveSettings` writes, dotted, so ij1 stores
#: it under `.grid.options`. `prefs.GRID_OPTIONS` is the registry entry and carries the
#: citations; this is the bare string because ij1's field is one and `saveSettings` hands it to
#: `Prefs.set` by name.
OPTIONS = "grid.options"

#: `:14` — the overlay name every grid this row draws is added under, and the *only* handle it
#: has on its own ROI afterwards. `Overlay.add(Roi,String)` calls `roi.setName(name)`
#: (`Overlay.java:44-47`), so the name is on the selection and not in a side table — which is
#: why `overlay.remove(GRID)` can find a grid a different session drew.
GRID = "|GRID|"

#: `:15` — `private static double crossSize`, read at `:72` and written nowhere. A static that
#: is a constant, which is ij1's habit for a number somebody meant to make adjustable.
CROSS_SIZE = 0.1

#: `:16` — the nine `Color:` choices, in the dialog's order. `Colors.getColor` maps each to a
#: `java.awt.Color` and falls back to `Color.cyan` for anything else (`:128`), which is
#: reachable from a macro and from nothing else.
COLORS = ("Red", "Green", "Blue", "Magenta", "Cyan", "Yellow", "Orange", "Black", "White")

#: `:18` — the six `Grid type:` choices. **Six names and five constants**, see the module
#: docstring: `:17`'s `CIRCLES` and `NONE` are both `4`, so `TYPES[NONE]` is `"Circles"` and
#: `"None"` is reached only by the `else` at `:257-258`.
TYPES = ("Lines", "Horizontal Lines", "Crosses", "Points", "Circles", "None")

#: `:17` — `private final static int`, transcribed with the collision intact. Naming the two
#: `4`s separately is the point: a reader who saw a single `CIRCLES = 4` would have no way to
#: learn that ij1 declares a `NONE` and never indexes by it.
LINES = 0
HLINES = 1
CROSSES = 2
POINTS = 3
CIRCLES = 4
NONE = 4

#: `:31` — `private static double saveAreaPerPoint`, the class's whole memory, and a module
#: global for `circular_roi_maker.save_radius`' reason: ij1's is a static, it survives switching
#: windows, and a per-instance copy would give a second click a dialog ij1 would not have
#: opened. Read at `:269` inside `getSettings` and written at `:285` inside `saveSettings`, so
#: **both ends are behind `!isMacro`** and a scripted click can neither see nor move it.
save_area_per_point = 0.0

#: `:169` — the dialog's title, which is the row's label including the ellipsis. ij1 usually
#: drops it (`Make Circular Selection...` opens `Circular ROI`); this class does not.
DIALOG_TITLE = "Grid..."

#: The sentence a click on this row answers with, and the one `MENU_GAPS` below hands to
#: `NeedsMechanism`. One spelling, so the class door and the row door cannot drift —
#: `avi_writer.NOT_TRANSCRIBED_SENTENCE`'s contract.
#:
#: `ij.gui.ShapeRoi` is first because that is what `command_survey.MECHANISM_NAMES` matches on,
#: and a sentence that buried it would drop the row out of the mechanism queue silently. It is
#: the same absent class `duplicator.crop_roi` names, reached here by a different statement.
NOT_TRANSCRIBED_SENTENCE = (
    "ij.gui.ShapeRoi, which Grid.drawGrid:127 builds as new ShapeRoi(shape) from the "
    "GeneralPath the five draw methods fill -- reached at showDialog:182, one statement "
    "above the dialog it would be cancelled from, so ij1 has already replaced the overlay "
    "when PyFiji refuses; every number that produces the path is transcribed below and "
    "graded whole by docs/wayfinder/grid-reference.tsv")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `avi_writer._refuse`'s contract, and `xy_writer._refuse`'s after it: `MENU_GAPS` hands its
    value to `NeedsMechanism`, which wraps it in *"PyFiji has no … yet"*, and a second spelling
    inside the method body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


def _f32(value: float) -> float:
    """One `double` through a `float`, which is what every coordinate of a `GeneralPath` is.

    `GeneralPath` is `Path2D.Float` (`GeneralPath.java`'s whole class), so `moveTo(double,
    double)` narrows on the way in and a reader of `drawLines:92` — `float xoff = (float)
    (xstart+i*tileWidth)` — is looking at the *second* narrowing of the same number. `arrow.py`
    carries the same helper for the same reason and names the pixel it costs.
    """
    return struct.unpack("f", struct.pack("f", value))[0]


class Path:
    """`java.awt.geom.GeneralPath`, reduced to the four methods this row calls on one.

    **Not a port of Java2D**, and the module docstring's last section is the ruling: the path
    is ij1's own data and `ShapeRoi` is the artefact PyFiji has not got, so refusing at
    `new GeneralPath()` would have put every coordinate `dialogItemChanged` computes out of a
    test's reach while refusing at `new ShapeRoi` puts none of them there. What this class has
    is the segment list, the float narrowing each coordinate takes, and the two rules a
    `ShapeRoi` constructor reads off a shape — `getBounds2D` and `getBounds`. It has no winding
    rule, no `contains`, no `intersects` and no rasteriser.

    Segments are `(op, *coords)` with `op` in `M`, `L`, `C`, `Z`, which is
    `PathIterator.SEG_MOVETO`, `SEG_LINETO`, `SEG_CUBICTO` and `SEG_CLOSE` — the four kinds
    `drawLines`, `drawCrosses` and `drawCircles` between them produce.
    """

    def __init__(self):
        self.segments: list[tuple] = []

    def move_to(self, x, y):
        self.segments.append(("M", _f32(x), _f32(y)))

    def line_to(self, x, y):
        self.segments.append(("L", _f32(x), _f32(y)))

    def curve_to(self, x1, y1, x2, y2, x3, y3):
        self.segments.append(("C", _f32(x1), _f32(y1), _f32(x2), _f32(y2),
                              _f32(x3), _f32(y3)))

    def close_path(self):
        self.segments.append(("Z",))

    def coordinates(self):
        """Every stored coordinate pair, control points included.

        `Path2D.Float.getBounds2D` walks the flat `floatCoords` array, so a cubic's two control
        points are inside the box whether or not the curve reaches them — which is why a
        `Circles` grid's box is the square through the control points and not the circle's."""
        for seg in self.segments:
            for i in range(1, len(seg), 2):
                yield seg[i], seg[i + 1]

    def bounds_2d(self):
        """`Path2D.Float.getBounds2D()` — min and max over the coordinate array, in `float`.

        The width and height are `float` subtractions and are widened afterwards, which is what
        `bounds` below has to reproduce: `(double)(x2f-x1f)` is not `(double)x2f-(double)x1f`.
        """
        xs = []
        ys = []
        for x, y in self.coordinates():
            xs.append(x)
            ys.append(y)
        if not xs:
            return 0.0, 0.0, 0.0, 0.0
        x1, x2 = min(xs), max(xs)
        y1, y2 = min(ys), max(ys)
        return x1, y1, _f32(x2 - x1), _f32(y2 - y1)

    def bounds(self):
        """`Rectangle2D.Float.getBounds()` — floor the origin, ceiling the far corner.

            double x1 = Math.floor(x);        double y1 = Math.floor(y);
            double x2 = Math.ceil(x + width); double y2 = Math.ceil(y + height);

        The far corner is `x + width` and **not** the maximum the walk found, so the float
        subtraction above is inside the ceiling. For the integral coordinates this row produces
        the two agree; for a `Circles` grid on a calibrated image they need not.
        """
        x, y, w, h = self.bounds_2d()
        if w < 0 or h < 0:
            return 0, 0, 0, 0
        x1 = math.floor(x)
        y1 = math.floor(y)
        x2 = math.ceil(x + w)
        y2 = math.ceil(y + h)
        return int(x1), int(y1), int(x2 - x1), int(y2 - y1)

    def translated(self, dx, dy):
        """`AffineTransform.translate(dx,dy).createTransformedShape(this)` back into a
        `GeneralPath` — `ShapeRoi.java:93-95`, which is the only transform this row's path ever
        takes.

        The shift is a whole number of pixels and the intermediate is a `Path2D.Double`, so the
        arithmetic is exact and the narrowing happens once, on the way back into the float
        path."""
        out = Path()
        for seg in self.segments:
            if seg[0] == "Z":
                out.segments.append(seg)
                continue
            coords = []
            for i in range(1, len(seg), 2):
                coords.append(_f32(seg[i] + dx))
                coords.append(_f32(seg[i + 1] + dy))
            out.segments.append((seg[0], *coords))
        return out

    def text(self) -> str:
        """The canonical spelling `tools/grid_reference.js` digests, one segment per `;`.

        `Float.toString` is Java's shortest round-tripping decimal for a `float` and
        `repr(numpy.float32)` is not, so the coordinates go out through `float_repr` in the
        survey rather than through `repr` here — this returns the segments and the survey owns
        the spelling."""
        return ";".join(" ".join([seg[0]] + [_format_float(v) for v in seg[1:]])
                        for seg in self.segments)


def _format_float(value: float) -> str:
    """`java.lang.Float.toString(float)` — the shortest decimal that round-trips **as a
    float**, which is not Python's shortest decimal for the same number as a double.

    `repr(1.0)` is `1.0` on both sides and `repr(_f32(0.1))` is `0.10000000149011612` here
    against `0.1` in Java. `numpy.float32.__repr__` gives Java's answer for every value in this
    reference, because both are the same "shortest decimal that recovers these 32 bits" rule.
    """
    import numpy as np

    text = repr(np.float32(value))
    if text.startswith("np.float32(") and text.endswith(")"):    # numpy >= 2
        text = text[len("np.float32("):-1]
    if "." not in text and "e" not in text and "E" not in text and "n" not in text:
        text += ".0"
    return text


class Grid:
    """Grid, Grid.java:12-288 — a `PlugIn` **and** a `DialogListener`.

    The same pair as `ij.plugin.CircularRoiMaker` one submenu over, and the same division of
    labour: `run` reads the entry state, `showDialog` builds the widgets and hands over, and
    the listener does every number. What is different is that this class's listener *draws*,
    and what it draws goes on the overlay rather than on the selection — so the state `run`
    saved at `:41-43` is the only way back.
    """

    def __init__(self):
        #: `:19` — seeded from the wall clock, so a `Random offset` grid is a different grid
        #: every click. `docs/wayfinder/grid-reference.tsv` reseeds this field for every case;
        #: see the module docstring.
        self.random = java_random.Random(int(time.time() * 1000))
        self.imp = None                                          # :20
        self.tile_width = 0.0                                    # :21
        self.tile_height = 0.0
        self.xstart = 0                                          # :22
        self.ystart = 0
        self.lines_v = 0                                         # :23
        self.lines_h = 0
        self.pixel_width = 1.0                                   # :24
        self.pixel_height = 1.0
        self.units = "pixels"                                    # :25
        self.is_macro = False                                    # :26
        self.grid_on_entry = None                                # :27
        #: `:29` — the one instance field with a non-default initialiser, and it is
        #: `types[LINES]` rather than the literal. A fresh instance that never reaches
        #: `getSettings` still draws lines.
        self.type = TYPES[LINES]                                 # :29
        self.area_per_point = 0.0                                # :30
        self.color = "Cyan"                                      # :32
        self.bold = False                                        # :33
        self.random_offset = False                               # :34
        self.centered = False                                    # :35
        #: `:36` — the two `java.awt.Checkbox` handles, taken out of the dialog at `:178-180`
        #: and only when `!isMacro`. `None` on every arm a driven row can reach, which is ij1's
        #: own value there and not PyFiji's shortfall.
        self.center_checkbox = None
        self.random_checkbox = None

    def run(self, arg):
        """run, Grid.java:38-46 — four statements, and half of them are about the overlay.

            imp = IJ.getImage();
            Overlay overlay = imp.getOverlay();
            int index = overlay!=null?overlay.getIndex(GRID):-1;
            if (index>=0) gridOnEntry = overlay.get(index);
            if (showDialog() && !isMacro) saveSettings();

        **`gridOnEntry` is the object and not a copy**, so `showDialog:188`'s `overlay.add
        (gridOnEntry)` puts the very ROI back that `:140`'s `overlay.remove(GRID)` took out —
        and it goes back at the *end* of the list, so a cancelled `Grid...` can reorder an
        overlay it otherwise left alone. `ij.plugin.XYCoordinates` is the class that has no
        such field, and `xy_coordinates.py:498` already names this one as the counter-example.

        **`getIndex` searches backwards** (`Overlay.java:114-121`), so an overlay carrying two
        ROIs named `|GRID|` hands back the last, and `remove(String)` then takes out both —
        which is how a grid drawn twice leaves one entry rather than two.

        `saveSettings()` at `:45` is guarded twice over: the dialog must not have been
        cancelled *and* the click must not be scripted. A macro therefore leaves
        `saveAreaPerPoint` exactly as it found it, measured as the `run` group's
        `saveAreaPerPoint` cell.
        """
        self.imp = IJ.get_image()                                # :39
        if self.imp is None:                                     # `get_image`'s divergence
            return
        overlay = self.imp.overlay                               # :40
        index = (overlay_module.get_index(overlay, GRID)         # :41
                 if overlay is not None else -1)
        if index >= 0:                                           # :42
            self.grid_on_entry = overlay[index]                  # :43
        if self.show_dialog() and not self.is_macro:             # :44
            self.save_settings()                                 # :45

    def draw_circles(self, size):
        """drawCircles, Grid.java:49-68 — a four-cubic circle per node, for two type names.

            double R = size*tileWidth;
            if (R<1) R = 1;
            if (bold && type.equals(types[POINTS])) R *= 1.5;
            double kappa = 0.5522847498f;

        **`kappa` is a `float` literal widened into a `double`** (`:53`), so the constant is
        `0.5522847`-and-change rather than the `0.5522847498307933` the circle approximation
        asks for. That is ij1's and it is reproduced by narrowing the literal here; the
        difference lands in the control points and therefore in the path's box.

        **`R<1` is a floor and `Points` never clears it**: `drawGrid:254` passes `0.01`, so
        `R` is one pixel unless a tile is a hundred wide. So `Points` and `Circles` differ by
        the size argument on paper and by the *bold* multiplier in practice — `:52` tests
        `type.equals(types[POINTS])`, which is the only place in the class where `bold` changes
        a coordinate rather than a stroke.

        **The loops are `h<linesV` over `x` and `v<linesH` over `y`**, which is the naming this
        class keeps everywhere: `linesV` counts *vertical* lines and therefore indexes columns.

        **The path is returned where ij1's `:67` passes it on**, which is the one structural
        change this module makes and it is made in all four builders at once — the name is
        still `drawGrid`'s snake form, because `claim_audit.transcribes` maps an ij1 method
        to a `def` by that spelling and a builder called `lines_path` would read as a
        `drawLines` this port had not built. See `grid_path` below for the ruling.
        """
        r = size * self.tile_width                               # :50
        if r < 1:                                                # :51
            r = 1
        if self.bold and self.type == TYPES[POINTS]:             # :52
            r *= 1.5
        kappa = _f32(0.5522847498)                               # :53
        path = Path()                                            # :54
        for h in range(self.lines_v):                            # :55
            for v in range(self.lines_h):                        # :56
                x = self.xstart + h * self.tile_width            # :57
                y = self.ystart + v * self.tile_height           # :58
                path.move_to(x, y - r)                           # :59
                path.curve_to(x + r * kappa, y - r, x + r, y - r * kappa, x + r, y)   # :60
                path.curve_to(x + r, y + r * kappa, x + r * kappa, y + r, x, y + r)   # :61
                path.curve_to(x - r * kappa, y + r, x - r, y + r * kappa, x - r, y)   # :62
                path.curve_to(x - r, y - r * kappa, x - r * kappa, y - r, x, y - r)   # :63
                path.close_path()                                # :64
        return path                                              # :67

    def draw_crosses(self):
        """drawCrosses, Grid.java:70-85 — two segments per node, with a floor of three.

            double arm = crossSize*tileWidth;
            if (arm<3) arm = 3;

        `crossSize` is `0.1` and never written, so the arm is a tenth of a tile until the tile
        drops below thirty pixels — which every specimen in the reference does. **So the
        measured crosses are all three pixels**, and `:212-213`'s separate 50-square minimum for
        this type is the only thing that keeps the floor from being the whole story: a `Crosses`
        grid is refused below 50 square units where every other type is refused below 16.

        **The arms are centred on the node**, so a node at `x == 0` puts the path's box at
        `-3`, outside the image on the left. `ccross` is that case and the module docstring's
        fourth section is why it is reachable from the *Center* checkbox.
        """
        path = Path()                                            # :71
        arm = CROSS_SIZE * self.tile_width                       # :72
        if arm < 3:                                              # :73
            arm = 3
        for h in range(self.lines_v):                            # :74
            for v in range(self.lines_h):                        # :75
                x = self.xstart + h * self.tile_width            # :76
                y = self.ystart + v * self.tile_height           # :77
                path.move_to(x - arm, y)                         # :78
                path.line_to(x + arm, y)                         # :79
                path.move_to(x, y - arm)                         # :80
                path.line_to(x, y + arm)                         # :81
        return path                                              # :84

    def draw_lines(self):
        """drawLines, Grid.java:87-102 — `linesV` verticals and then `linesH` horizontals.

            float xoff = (float)(xstart+i*tileWidth);
            path.moveTo(xoff, 0f);  path.lineTo(xoff, height);

        **The cast at `:92` is explicit and the one at `:94` is not**: `height` is an `int` and
        `lineTo(double,double)` widens it, then `GeneralPath` narrows it back. Both coordinates
        end as `float`, so the explicit cast changes nothing and is the author saying out loud
        what the container would have done anyway — which is worth a line here because
        `drawCrosses` and `drawCircles` next door make the same narrowing silently.

        **The lines span the whole image and start at `0`**, so the path's box is
        `0,0,width,height` for every uncentred grid: the horizontals reach `x=0` and `x=width`
        whatever `xstart` is. That is why the `roi.box` a running Fiji recorded
        (`command-effects.tsv:374`, `9:0,0,64,64`) says nothing about the tiling, and why the
        `path.md5` cell exists.
        """
        path = Path()                                            # :88
        width = self.imp.width                                   # :89
        height = self.imp.height                                 # :90
        for i in range(self.lines_v):                            # :91
            xoff = _f32(self.xstart + i * self.tile_width)       # :92
            path.move_to(xoff, 0.0)                              # :93
            path.line_to(xoff, height)                           # :94
        for i in range(self.lines_h):                            # :96
            yoff = _f32(self.ystart + i * self.tile_height)      # :97
            path.move_to(0.0, yoff)                              # :98
            path.line_to(width, yoff)                            # :99
        return path                                              # :101

    def draw_horizontal_lines(self):
        """drawHorizontalLines, Grid.java:104-114 — `drawLines` with the first loop deleted.

        `width` is read at `:106` and used at `:111`; `height` is read at `:107` and **never
        used at all**, because the loop this method kept is the one that does not need it. A
        dead local in a ten-line method, transcribed as a read so the pair of methods stays
        line-for-line comparable.

        **`linesV` is still computed** — `dialogItemChanged:237` runs whatever the type is — so
        the node count `:137` reports for a `Horizontal Lines` grid counts a vertical tiling
        that was never drawn. That is the second reading of the node-count finding and the one
        that does not need an off-image column to be wrong.
        """
        path = Path()                                            # :105
        width = self.imp.width                                   # :106
        _height = self.imp.height                                # :107 — read and never used
        for i in range(self.lines_h):                            # :108
            yoff = _f32(self.ystart + i * self.tile_height)      # :109
            path.move_to(0.0, yoff)                              # :110
            path.line_to(width, yoff)                            # :111
        return path                                              # :113

    def draw_grid_shape(self, shape):
        """drawGrid(Shape), Grid.java:116-146 — **two arms, and the refusal is in one of them.**

            if (shape==null) {
                Overlay overlay = imp.getOverlay();
                if (overlay!=null) {
                    if (overlay.size()>1) { overlay.remove(GRID); imp.draw(); }
                    else imp.setOverlay(null);
                }
            } else {
                Roi roi = new ShapeRoi(shape);
                roi.setStrokeColor(Colors.getColor(color,Color.cyan));
                if (bold && linesV*linesH<5000) { … roi.setStrokeWidth(width); }
                IJ.showStatus(linesV*linesH+" nodes");
                Overlay overlay = imp.getOverlay();
                if (overlay!=null) overlay.remove(GRID); else overlay = new Overlay();
                overlay.add(roi, GRID);
                imp.setOverlay(overlay);
            }

        **The null arm is the whole of `Grid type: None` and it runs here.** Its defect is the
        module docstring's second section: `overlay.size()>1` counts everybody's ROIs, so the
        surgical `remove(GRID)` and the total `setOverlay(null)` are chosen between on a number
        that says nothing about whether there is a grid to remove.

        **The shape arm stops at the first statement.** `new ShapeRoi(shape)` is
        `NOT_TRANSCRIBED_SENTENCE`; `:128-144` are transcribed as the docstring above and
        reached by nothing, which is why the stroke colour, the 5000-node bold ceiling and the
        `remove`-then-`add` are stated here rather than in five dead statements below.

        **`bold` is capped at 5000 nodes** (`:129`) and the width is `2.0/magnification`
        (`:131-134`) — and `imp.getCanvas()` is null without a window, so every measured bold
        grid has a stroke width of exactly `2.0`. The magnification arm is a display fact and
        is the one thing in this method a headless reference cannot separate from its default.
        """
        if shape is None:                                        # :117
            overlay = self.imp.overlay                           # :118
            if overlay is not None:                              # :119
                if len(overlay) > 1:                             # :120
                    overlay_module.remove_named(overlay, GRID)   # :121
                    self.imp.draw()                              # :122
                else:                                            # :123
                    self.imp.set_overlay(None)                   # :124
        else:                                                    # :126
            _refuse()                                            # :127 — the refusal

    def show_dialog(self) -> bool:
        """showDialog, Grid.java:148-195 — the prologue, six widgets, and a draw above them.

            isMacro = Macro.getOptions()!=null;
            if (!isMacro) getSettings();
            …
            if (cal.scaled()) { pixelWidth=cal.pixelWidth; …; places=2; }
            else              { pixelWidth=1.0; …; places=0; }
            if (areaPerPoint==0.0)
                areaPerPoint = (width*cal.pixelWidth*height*cal.pixelHeight)/81.0;

        **`:168` reads `cal` and not the two fields two lines above it**, which is a difference
        with no consequence: `scaled()` is
        `pixelWidth!=1.0 || pixelHeight!=1.0 || pixelDepth!=1.0 || !unit.equals("pixel")`
        (`Calibration.java:92-94`), so the else arm is reached only when both pixel sizes
        *are* `1.0` and the two expressions cannot part. Saying that needs the **third**
        disjunct, which is also what makes `places` answer a two-axis question with a
        three-axis test: a stack calibrated in Z alone takes the `scaled()` arm, so its
        *Area per point* field gets two decimal places and a unit of `pixels^2`
        (`getUnits` is the plural form, `Calibration.java:173-175`) while every number in
        the method stays exactly what the else arm would have given it.
        `stack_reducer`'s finding, one class over, from the other side.

        **`dialogItemChanged(gd, null)` at `:182` is where this method ends for PyFiji**, and
        `:183-194` are therefore unreachable here through a click. They are still transcribed:
        the module is the class, and a reader who found `showDialog` truncated would have to go
        to the Java to learn that the cancel arm is guarded on an overlay the statement above
        it can null.

        **`:178-181` runs only when `!isMacro`**, and it is two casts out of `getCheckboxes()`
        whose whole purpose is `:208-209`. A scripted click leaves both handles null and the
        listener's `centerCheckbox!=null` guard is what makes that safe.
        """
        from pyfiji.ij1 import generic_dialog

        self.is_macro = macro.get_options() is not None          # :149
        if not self.is_macro:                                    # :150
            self.get_settings()                                  # :151
        width = self.imp.width                                   # :152
        height = self.imp.height                                 # :153
        cal = self.imp.calibration                               # :154
        if cal.scaled():                                         # :156
            self.pixel_width = cal.pixel_width                   # :157
            self.pixel_height = cal.pixel_height                 # :158
            self.units = cal.get_units()                         # :159
            places = 2                                           # :160
        else:                                                    # :161
            self.pixel_width = 1.0                               # :162
            self.pixel_height = 1.0                              # :163
            self.units = "pixels"                                # :164
            places = 0                                           # :165
        if self.area_per_point == 0.0:                           # :167
            self.area_per_point = (width * cal.pixel_width       # :168
                                   * height * cal.pixel_height) / 81.0
        gd = generic_dialog.GenericDialog(DIALOG_TITLE)          # :169
        gd.add_choice("Grid type:", TYPES, self.type)            # :170
        gd.add_numeric_field("Area per point:", self.area_per_point,   # :171
                             places, 6, self.units + "^2")
        gd.add_choice("Color:", COLORS, self.color)              # :172
        gd.add_checkbox("Bold", self.bold)                       # :173
        gd.add_checkbox("Center grid on image", self.centered)   # :174
        gd.add_checkbox("Random offset", self.random_offset)     # :175
        gd.add_dialog_listener(self)                             # :176
        if not self.is_macro:                                    # :177
            v = gd.get_checkboxes()                              # :178
            self.center_checkbox = v[1]                          # :179
            self.random_checkbox = v[2]                          # :180
        self.dialog_item_changed(gd, None)                       # :182 — reaches the refusal
        gd.show_dialog()                                         # :183
        if gd.was_canceled:                                      # :184
            overlay = self.imp.overlay                           # :185
            if overlay is not None and self.grid_on_entry is not None:      # :186
                overlay_module.remove_named(overlay, GRID)       # :187
                overlay.append(self.grid_on_entry)               # :188
                self.imp.draw()                                  # :189
            else:                                                # :190
                self.draw_grid_shape(None)                       # :191
            return False                                         # :192
        return True                                              # :194

    def dialog_item_changed(self, gd, e) -> bool:
        """dialogItemChanged, Grid.java:197-243 — the whole of the arithmetic, in one method.

            double minArea = (width*height)/50000.0;
            if (type.equals(types[CROSSES]) && minArea<50.0) minArea = 50.0;
            else if (minArea<16) minArea = 16.0;
            if (areaPerPoint/(pixelWidth*pixelHeight) < minArea) { … return true; }
            double tileSize = Math.sqrt(areaPerPoint);
            tileWidth = tileSize/pixelWidth;  tileHeight = tileSize/pixelHeight;

        **`minArea` has three arms and the `else if` makes two of them exclusive**: a `Crosses`
        grid on a large image whose `(w*h)/50000` already exceeds 50 keeps that larger number,
        because `minArea<50.0` is false and the `else` is not taken. So the floor is
        `max((w*h)/50000, 50)` for crosses and `max((w*h)/50000, 16)` for everything else —
        and the second is *not* what the source says: it is `minArea<16` on the else arm only,
        so a `Crosses` grid whose raw minimum is between 16 and 50 gets 50 and every other type
        gets its raw value. Measured on `xsmall`.

        **The gate returns `true` after refusing**, so the dialog stays open and the listener
        reports the refusal through `IJ.error` or the status bar depending on `gd.wasOKed()` —
        and, crucially, `tileWidth` and the four counts keep whatever they last held. On the
        first call of a fresh instance that is zero, which is what the `small` case measures.

        **`:206-210` is the only writer that clears `centered`**, and it clears the field
        before it touches the widget. The widget write is guarded on `centerCheckbox!=null`,
        which is ij1's own null on every arm a driven row reaches.

        **`gd.invalidNumber()` is tested at `:239`, after the gate at `:216` has already
        divided by the number.** A blank *Area per point* field gives `NaN`, every comparison
        against it is false, so `:216` falls through, `Math.sqrt(NaN)` is `NaN`, and the two
        tile sizes are `NaN` before `:239` returns. The fields are left holding `NaN`, both
        offsets `0` and both counts `1`; the draw is what `:239` prevents.

        **Four `(int)` casts sit between the two**, which is why `_to_int` and `_round_to_int`
        exist below rather than a bare Python `int()`: `int(float("nan"))` raises, and a port
        that raised here would be refusing an input ij1 accepts two statements before the
        guard ij1 wrote for it.
        """
        width = self.imp.width                                   # :198
        height = self.imp.height                                 # :199
        self.type = gd.get_next_choice()                         # :200
        self.area_per_point = gd.get_next_number()               # :201
        self.color = gd.get_next_choice()                        # :202
        self.bold = gd.get_next_boolean()                        # :203
        self.centered = gd.get_next_boolean()                    # :204
        self.random_offset = gd.get_next_boolean()               # :205
        if self.random_offset:                                   # :206
            self.centered = False                                # :207
            if self.center_checkbox is not None:                 # :208
                self.center_checkbox.state = False               # :209
        min_area = (width * height) / 50000.0                    # :211
        if self.type == TYPES[CROSSES] and min_area < 50.0:      # :212
            min_area = 50.0                                      # :213
        elif min_area < 16:                                      # :214
            min_area = 16.0                                      # :215
        if _lt(self.area_per_point / (self.pixel_width * self.pixel_height), min_area):
            err = '"Area per Point" too small'                   # :217
            if gd.was_oked:                                      # :218
                IJ.error("Grid", err)                            # :219
            else:                                                # :220
                IJ.show_status(err)                              # :221
            return True                                          # :222
        tile_size = math.sqrt(self.area_per_point)               # :224
        self.tile_width = tile_size / self.pixel_width           # :225
        self.tile_height = tile_size / self.pixel_height         # :226
        if self.centered:                                        # :227
            self.xstart = _round_to_int(                         # :228
                math.fmod(width, self.tile_width) / 2.0)
            self.ystart = _round_to_int(                         # :229
                math.fmod(height, self.tile_height) / 2.0)
        elif self.random_offset:                                 # :230
            self.xstart = _to_int(self.random.next_double() * self.tile_width)    # :231
            self.ystart = _to_int(self.random.next_double() * self.tile_height)   # :232
        else:                                                    # :233
            self.xstart = _to_int(self.tile_width / 2.0 + 0.5)   # :234
            self.ystart = _to_int(self.tile_height / 2.0 + 0.5)  # :235
        self.lines_v = _to_int((width - self.xstart) / self.tile_width) + 1    # :237
        self.lines_h = _to_int((height - self.ystart) / self.tile_height) + 1  # :238
        if gd.invalid_number:                                    # :239
            return True                                          # :240
        self.draw_grid()                                         # :241
        return True                                              # :242

    def draw_grid(self):
        """drawGrid(), Grid.java:245-259 — a five-way dispatch with an `else` that deletes.

            if (type.equals(types[LINES]))          drawLines();
            else if (type.equals(types[HLINES]))    drawHorizontalLines();
            else if (type.equals(types[CROSSES]))   drawCrosses();
            else if (type.equals(types[POINTS]))    drawCircles(0.01);
            else if (type.equals(types[CIRCLES]))   drawCircles(0.1);
            else                                    drawGrid(null);

        **The dispatch is on the string and not on the index**, which is what makes `:17`'s
        `CIRCLES == NONE` collision invisible: `types[CIRCLES]` is `"Circles"` and the sixth
        name reaches the `else` by not matching any of the five. A dispatch on the index would
        have had to choose between the two names for `4` and would have got one of them wrong.

        **So the `else` is both `"None"` and every string that is not a type at all** — a macro
        with `grid=Squares` deletes the grid rather than refusing, because `getNextChoice`
        returns the default for an unmatched option but the *default* is whatever `type` held,
        and `Macro.getValue` hands back the literal for a choice that is present and unknown.

        **THE ONE STRUCTURAL CHANGE IN THIS MODULE, AND IT IS HERE.** Each of ij1's six arms
        ends in a call — five to a builder whose own last statement is `drawGrid(path)`, and
        one to `drawGrid(null)` directly. PyFiji's six arms each end in a *value* and this
        method makes the single call. The two are the same six branches reaching the same two
        behaviours, and nothing observable moves.

        What it buys is the whole reference. `drawGrid:127` is where this row refuses, so a
        path that never left its builder would have put every coordinate `dialogItemChanged`
        computes beyond a test's reach — the `path.*` cells of
        `docs/wayfinder/grid-reference.tsv`, which are most of it.
        `xy_writer.sub_pixel_resolution` is the precedent: the statement a row turns on is
        exposed under a name so that a survey can ask the module rather than ask around it.
        """
        self.draw_grid_shape(self.grid_path())

    def grid_path(self):
        """The six arms of `drawGrid()` above, as a value — `Grid.java:247-258`.

        Split out for the reason the method above gives, and named for what it returns rather
        than for an ij1 method, because there is no ij1 method here to name: ij1's six arms
        are the *whole* of `drawGrid()` and the call is inside each of them.

        `None` is `:257-258`'s `drawGrid(null)`, which is the arm that deletes; a `Path` is
        `:67`, `:84`, `:101` or `:113`.
        """
        if self.type == TYPES[LINES]:                            # :247
            return self.draw_lines()                             # :248
        if self.type == TYPES[HLINES]:                           # :249
            return self.draw_horizontal_lines()                  # :250
        if self.type == TYPES[CROSSES]:                          # :251
            return self.draw_crosses()                           # :252
        if self.type == TYPES[POINTS]:                           # :253
            return self.draw_circles(0.01)                       # :254
        if self.type == TYPES[CIRCLES]:                          # :255
            return self.draw_circles(0.1)                        # :256
        return None                                              # :257-258

    def get_settings(self):
        """getSettings, Grid.java:261-277 — one `Prefs.get` and a `contains` chain.

            String prefs = Prefs.get(OPTIONS, "Lines,Cyan,-");
            String[] options = Tools.split(prefs, ",");
            if (options.length>=3) {
                type = options[0];
                if ("None".equals(type)) type = types[LINES];
                areaPerPoint = saveAreaPerPoint;
                color = options[1];
                bold = options[2].contains("bold");
                centered = options[2].contains("centered");
                randomOffset = options[2].contains("random");
                if (centered) randomOffset = false;
            }

        **`"None"` is rewritten to `"Lines"` on the way in** (`:267-268`), so a session that
        ended on *None* opens the next dialog on *Lines* — the one preference this row declines
        to restore, and the reason is that restoring it would delete the overlay before the
        dialog appeared. The rewrite is a guard against this class's own `:182`.

        **`areaPerPoint` comes from the static and not from the string** (`:269`), so it is the
        one setting that does not survive a JVM. Three fields round-trip through
        `IJ_Prefs.txt`; the fourth round-trips through a `private static double` and starts at
        `0.0`, which is what `showDialog:167` tests for.

        **The three flags are `contains` over one field**, so a colour named `boldface` would
        set `bold` — except that `options[2]` is the flag field and `options[1]` is the colour.
        The substring test is still load-bearing: `"centered"` contains no `"random"` and
        `"random"` contains no `"centered"`, which is why `:274-275` needs a fourth statement
        to break the tie ij1's own writer can create.

        **`options.length>=3` guards the whole block**, so a two-field preference leaves every
        field at its constructor value — including `areaPerPoint`, which then takes the 9x9
        default. Measured as the `short` and `empty` cases.
        """
        # `ij.util.Tools.split(String,String)`, `Tools.java:250-263` — imported from
        # `ij1/duplicator.py`, where it lives for that module's stated reason (*"ij1's `Tools`
        # is a bag of statics with no shared state and each caller needs one"*). Locally so
        # that a module about a grid does not drag a duplicator in at import time.
        from pyfiji.ij1.duplicator import split

        pref = prefs.get(prefs.GRID_OPTIONS)                     # :262
        options = split(pref, ",")                               # :264
        if len(options) >= 3:                                    # :265
            self.type = options[0]                               # :266
            if options[0] == "None":                             # :267
                self.type = TYPES[LINES]                         # :268
            self.area_per_point = save_area_per_point            # :269
            self.color = options[1]                              # :270
            self.bold = "bold" in options[2]                     # :271
            self.centered = "centered" in options[2]             # :272
            self.random_offset = "random" in options[2]          # :273
            if self.centered:                                    # :274
                self.random_offset = False                       # :275

    def save_settings(self):
        """saveSettings, Grid.java:279-286 — the writer, and it writes two things.

            String options = type+","+color+",";
            String options2 = (bold?"bold ":"")+(centered?"centered ":"")
                              +(randomOffset?"random ":"");
            if (options2.length()==0) options2 = "-";
            Prefs.set(OPTIONS, options+options2);
            saveAreaPerPoint = areaPerPoint;

        **Each flag carries its own trailing space**, so a three-flag preference ends in one
        and `Tools.split` on `","` keeps it inside `options[2]` — which is why `getSettings`'
        `contains` reads it back correctly and an `equals` would not have.

        **`"-"` is a placeholder for the empty field** and not a value: `getSettings` tests it
        with three `contains` calls, all of which are false for it. Without it the preference
        would end in `","` and `Tools.split` would give a length of **2**, which fails
        `:265`'s guard — so the dash is what keeps a no-flag session's colour and type from
        being silently dropped on the next click.

        **`saveAreaPerPoint` is written here and read at `:269`**, both behind `!isMacro`, so
        the area a hand-driven click chose is invisible to every scripted one.
        """
        global save_area_per_point

        options = self.type + "," + self.color + ","             # :280
        options2 = (("bold " if self.bold else "")               # :281
                    + ("centered " if self.centered else "")
                    + ("random " if self.random_offset else ""))
        if len(options2) == 0:                                   # :282
            options2 = "-"                                       # :283
        prefs.set(prefs.GRID_OPTIONS, options + options2)        # :284
        save_area_per_point = self.area_per_point                # :285


#: `Integer.MIN_VALUE` and `Integer.MAX_VALUE`, which `_to_int` saturates at.
_INT_MIN = -2147483648
_INT_MAX = 2147483647


def _to_int(value: float) -> int:
    """Java's narrowing conversion from `double` to `int` — JLS 5.1.3, and **it saturates.**

    Python's `int()` raises on a `NaN` and grows without bound; Java's `(int)` cast answers
    `0` for `NaN`, `Integer.MAX_VALUE` for anything above it, and `Integer.MIN_VALUE` for
    anything below. `:231-238` are four such casts and the difference is reachable from one
    field: `gd.getNextNumber()` returns `NaN` for a blank *Area per point* and `:216`'s gate
    compares against it — every comparison with `NaN` is false, so the gate **falls through**
    and `Math.sqrt(NaN)` puts `NaN` into both tile sizes above these lines.

    Python would then stop with a `ValueError` where ij1 sets four fields to `0` and `1` and
    carries on to `:239`'s `invalidNumber()`, which is the statement that actually prevents
    the draw. A port that raised here would be refusing an input ij1 accepts, two statements
    before the guard ij1 wrote for it.

    `area=1e400` is the other end and is reachable from a macro: `tileWidth` is `Infinity`,
    `:234` is `(int)Infinity` = `MAX_VALUE`, and `:237` then computes **one** line.
    """
    if value != value:                                          # NaN
        return 0
    if value >= _INT_MAX:
        return _INT_MAX
    if value <= _INT_MIN:
        return _INT_MIN
    return int(value)                                           # truncates toward zero


def _round_to_int(value: float) -> int:
    """`(int)Math.round(double)`, `:228-229` — two conversions and Python has neither.

    `Math.round` is `floor(x + 0.5)` where Python's `round` is half-to-even, so `round(0.5)`
    is `0` here and `1` there. `:228-229` feeds it `(width%tileWidth)/2.0`, which lands on a
    half whenever the remainder is odd — a 101-wide image with a tile of 8 has a remainder of
    5, and `2.5` is `3` under ij1's rule and `2` under Python's.

    **`NaN` is `0` and not an error**, which is `_to_int`'s paragraph one conversion earlier:
    `Math.round(NaN)` returns `0L` before the `(int)` narrowing sees it.
    """
    if value != value:                                          # Math.round(NaN) == 0L
        return 0
    if math.isinf(value):
        # `Math.round(±Infinity)` saturates at `Long.MAX_VALUE`/`MIN_VALUE`, and the `(int)`
        # cast keeps the low 32 bits: `-1` and `0`. Unreachable from this row — a remainder
        # is never infinite — and spelled rather than omitted, because the two conversions
        # disagree here and `_to_int` alone would have said `MAX_VALUE`.
        return -1 if value > 0 else 0
    return _to_int(math.floor(value + 0.5))


def _lt(left: float, right: float) -> bool:
    """`<` with Java's NaN semantics, which Python's `<` already has.

    Here as a name rather than as a comment because `:216`'s comparison is the one statement in
    this class a `NaN` reaches first — `gd.invalidNumber()` is not consulted until `:239` — and
    a reader checking that the gate falls through for a blank field should find the fact under
    a name rather than have to remember that both languages agree.
    """
    return left < right


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: **No `MENU_ROWS` and no `MENU_COMMAND`**, which is `ij1/circular_roi_maker.py`'s shape and
#: `executer._register_module`'s invariant requires it: *"no module declares a label in both"*.
#: A module whose row waits on a mechanism registers the gap and nothing else, and
#: `register_menu_rows` answers the label with `NeedsMechanism` off `MECHANISM_GAPS` before it
#: reaches the `NotBuilt` branch.
#:
#: The value is this module's own sentence rather than `generic_dialog`'s, because the absent
#: artefact belongs to no dialog: `ij.gui.ShapeRoi` is a selection class, and the row that
#: needs it is the row that draws. Read the number of labels on the mechanism off
#: `command_survey --pane mechanism`, never off a comment — #431's mistake and #447's
#: correction.
#:
#: **The label carries no trailing space** and there is no homonym in `IJ_Props.txt` to
#: disambiguate it from: `tools09` is the only row named `Grid...`.
MENU_GAPS = {
    # IJ_Props.txt:366, tools09
    "Grid...": NOT_TRANSCRIBED_SENTENCE,
}
