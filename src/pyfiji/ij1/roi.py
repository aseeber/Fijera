"""TRANSCRIPTION — ij/gui/Roi.java, the selection and its outline.

Two parts: the `Roi` value object ADR 0007 settled on, and the drawing the
canvas does with it.

**A Roi holds no reference to its image or canvas**, where ij1's holds three —
`imp`, `imageID` and `ic` (`Roi.java:91-94`) — because ij1's Roi draws itself and
reads `mag` and the canvas offset off itself to do it. Here the image owns the
Roi, the canvas turns image coordinates into screen ones, and `draw_roi` is
handed the result. That keeps the eleven Roi subclasses transcribable as pure
geometry and keeps the cycle out of the object graph.

**Eleven subclasses and eleven type constants are two different elevens, and
they agree by coincidence.** The constants are the `int` a `Roi` carries,
transcribed from `Roi.java:51-52` a few lines below; the subclasses are the
class hierarchy, six extending `Roi` directly and five through `PolygonRoi` or
`Line`. Neither count implies the other, and this file already records a case
where they do not line up: `is_area` below notes that `COMPOSITE` was *"bolted
on at 9 because `ShapeRoi` arrived later"* — a constant added after its class,
which is only possible because the two are maintained apart. So do not read one
number as evidence for the other.

The subclass figure said *"~40"* here and in seven other places until
[#152](https://github.com/aseeber/PyFiji/issues/152) counted it out of the jar.
Read it off `tools/class_census.py`, which is the census that owns it; this
sentence names it only because that tool lists this file as a site quoting it,
and goes red if the number moves and this line does not.
"""
import math
from dataclasses import dataclass, replace

from pyfiji.ij1 import prefs
from pyfiji.painter import Painter

# Roi.java:51-52 — the type constants, all eleven on two lines. (This comment used
# to cite `:63-74`, which is `bounds` and `cornerDiameter`; corrected by #54.)
#
# It also used to carry only the two that are *drawn*, saying "the rest of the eleven
# arrive with the tools that make them". #54 is the other way in: `roi_decoder` reads
# a type off a TIFF tag rather than from a tool, so it needs the whole table, and the
# table belongs here rather than beside the decoder because these are the numbers
# `ovlStr` and every future canvas share.
#
# **Not the same numbering the file format uses.** `RoiDecoder` has its own, and three
# values collide with a different meaning — see `roi_decoder.STORED_RECT`.
RECTANGLE = 0
OVAL = 1
POLYGON = 2
FREEROI = 3
TRACED_ROI = 4
LINE = 5
POLYLINE = 6
FREELINE = 7
ANGLE = 8
COMPOSITE = 9
POINT = 10

# Roi.java:50 — `public static final int CONSTRUCTING=0, MOVING=1, RESIZING=2,
#                    NORMAL=3, MOVING_HANDLE=4; // States`
#
# A *different* five-value space from the eleven types above, and the two are easy to
# confuse because both are small ints on a Roi: `CONSTRUCTING` is 0 and so is
# `RECTANGLE`. Measured off the running instance rather than read
# (`docs/wayfinder/roi-popup-env.tsv`), because a transcription that swapped two of these
# would silently change which arm of `image_canvas.popup_for` a click takes.
#
# The state a Roi is *born* in depends on which constructor made it, which is the whole
# reason `image_canvas.popup_for` can distinguish a finished polygon from one still being
# clicked out: `Roi(x,y,w,h)` sets NORMAL (`:163`) and `Roi(sx,sy,imp)` — the one a drag
# uses — sets CONSTRUCTING (`:215`). Both measured, 3 and 0.
CONSTRUCTING = 0
MOVING = 1
RESIZING = 2
NORMAL = 3
MOVING_HANDLE = 4

# Roi.java:72 — `protected static Color ROIColor =
#                    Prefs.getColor(Prefs.ROICOLOR, Color.yellow);`
# A *preference* with yellow as its default, and one that genuinely persists:
# live load through Prefs.getColor (Prefs.java:809) and live save at
# Prefs.java:499. Read through the registry rather than hard-coded, so the seam
# is where it will be needed; `prefs` reads no file yet, so the value is still
# the default — which the team's own install keeps (roicolor=#FFFF00).
#
# Note ij1 reads it in a *static initialiser*, so a mid-session change does not
# reach ROIs already made. That is ij1's behaviour, not an accident to fix.
#
# Static, solid, 1 px. ij1 has NO "marching ants": there is no dash pattern and
# no timer anywhere in Roi's drawing path, so animating the outline would itself
# be the fidelity bug. This is trap #1 in the UI inventory.
ROI_COLOR = prefs.get(prefs.ROICOLOR)


@dataclass
class Roi:
    """A selection: geometry, appearance, and which plane it belongs to.

    **Coordinates are integer image pixels, never calibrated** — calibration is
    applied at measurement time only. `Roi.java:30-45` pins two *different*
    conventions in the one class, and they are half a pixel apart:

      * **area ROIs** — an integer coordinate is the **top-left corner** of that
        pixel, so pixel (0,0) is the rectangle spanned by (0,0) and (1,1);
      * **line and point ROIs** — an integer coordinate is the **pixel centre**,
        so a line from (0,0) to (1,0) runs through the middle of both pixels.

    `bounds` carries subpixel resolution where a type supports it; rectangles
    and non-rotated ovals do not support it at all (`Roi.java:45-46`). One dead
    preference sits here: `Prefs.subpixelResolution` "has no effect any more"
    since 1.52t, so a PyFiji that read it would be reproducing a setting ij1
    ignores — `CONTEXT.md`'s tenth caution.

    `channel`/`slice`/`frame` are ij1's (`Roi.java:117`), one-based, and are how
    an *overlay* Roi knows which plane to appear on. Zero means "every plane",
    which is what a Roi made without a position gets.

    `xs`/`ys` are the polygon family's vertices, absolute image pixels, and empty
    for every other type — #54, which is what first needed them. For those types
    `x`/`y`/`width`/`height` are **derived** from these rather than stored beside
    them: `PolygonRoi` builds a `java.awt.Polygon` and takes its bounds
    (`PolygonRoi.java:570-575`), so the vertices are the truth and the box is a
    summary of them.
    """
    x: int = 0
    y: int = 0
    width: int = 0
    height: int = 0
    type: int = RECTANGLE
    bounds: tuple[float, float, float, float] | None = None
    channel: int = 0
    slice: int = 0
    frame: int = 0
    name: str | None = None
    stroke_color: tuple[int, int, int] | None = None
    fill_color: tuple[int, int, int] | None = None
    xs: tuple[int, ...] = ()
    ys: tuple[int, ...] = ()
    #: `Roi.state` (`Roi.java:50`), one of the five constants above. **Not a type** — see
    #: the comment on them.
    #:
    #: Here because two of `handlePopupMenu`'s four arms read it (#104), and it is the
    #: field that says whether a selection is *finished*. What PyFiji's canvas can put in
    #: it is `NORMAL` and nothing else: `ui/canvas.py` builds its selection from a
    #: finished drag, so `CONSTRUCTING` and `MOVING_HANDLE` are reachable through
    #: `image_canvas.popup_for`'s and `long_click_outcome`'s own parameters and not from a
    #: gesture. That is a narrower claim than *"the arm is dead"* — the rule is asserted
    #: over every state, the wiring can only supply one — and saying which half is which
    #: is the point (`CONTEXT.md`'s twelfth caution).
    state: int = NORMAL
    #: `Roi.java:116`'s `private int position` — a **flat stack index**, and it is a
    #: *fourth* position field beside `channel`/`slice`/`frame` above.
    #:
    #: **ADR 0007 §6's account of this is incomplete and #94 is where it showed.** It says
    #: an overlay Roi "carries its own one-based `channel`/`slice`/`frame`, zero meaning
    #: every plane", which is three of the four. `Overlay.crop(int,int)` reads **only**
    #: `getPosition()` and `Overlay.crop(c,z,t)` reads **only** the triple
    #: (`Overlay.java:246-289`), so an overlay whose ROIs use different kinds is the one
    #: input that tells the two overloads apart — and with three fields the flat overload
    #: had nothing to read.
    #:
    #: **The two kinds are mutually exclusive**, enforced by the setters rather than by the
    #: type: `setPosition(n)` zeroes the triple (`:2200-2205`) and `setPosition(c,z,t)`
    #: zeroes this (`:2221-2230`). `set_position` below is both.
    position: int = 0
    #: `Roi.java:118`'s `protected boolean hyperstackPosition`, set by `setPosition(c,z,t)`
    #: and cleared by `setPosition(n)`. It is not decoration: `z_position()` reads
    #: `position` **only** when `slice == 0` **and** this is false, so a ROI given
    #: `setPosition(0,0,0)` reports Z as 0 where an untouched one reports its flat index.
    hyperstack_position: bool = False

    # -- what the file format carries and #60 had no writer for (#123) ---------
    #
    # These five arrived with `roi_encoder`, and every one of them is a field the
    # *decoder* was already reading past. A writer cannot round-trip what the reader
    # discarded, so #123's "round-trip against the decoder" is what turned each of
    # them from a byte in a blob into a field here.

    #: `Roi.java:120`'s `private int cornerDiameter`, the rounded rectangle's arc size
    #: — written at `RoiEncoder.java:202-206`, read back at `RoiDecoder.java:242-244`.
    #:
    #: **#96 §3 said no such field was needed and the bytes disagree.** Its table
    #: records `roundedRectArcSize: 0` for all 199 of `_spotf_qc_image.tif`'s ROIs;
    #: `smFRETSpotFinder.getSpotOverlay` calls `Roi.<init>(DDDDI)` with `(int)(2*size)`
    #: as the fifth argument, so the value is **8**, and the `spotbox` row of
    #: `roi-encoder-reference.tsv` is ij1's own answer. See `docs/wayfinder/roi-encoder.md`.
    corner_diameter: int = 0
    #: `Roi.getStrokeWidth`, `:2112-2114` — and **zero means no stroke at all**, not a
    #: zero-width one: `getStroke()` returns null (`:2124-2129`) and `RoiEncoder` then
    #: writes 0.0 into header2 rather than the width. So this one field is both of
    #: ij1's two questions, which is why `roi_encoder` never asks a second one.
    stroke_width: float = 0.0
    #: `Roi.java:132`'s `private boolean scaleStrokeWidth`. Not decoration either:
    #: `setStrokeWidth(w)` sets it for any `w>0` (`:2076-2078`) and it becomes options
    #: bit 8192, so a blob written without it differs from ij1's in the options word
    #: while agreeing on the width.
    scale_stroke_width: bool = False
    #: `Roi.getGroup`, `:1818` — one **byte** at the end of header2, and ij1 gates
    #: reading it on `version>=228` (`RoiDecoder.java:388-389`).
    group: int = 0
    #: `Roi.getProperties`, `:2559` — header2's second variable-length tail, a
    #: `Properties`-style string (`"kind: spot\n"`). Written at
    #: `RoiEncoder.putProps` and read back at `RoiDecoder.java:530-531`.
    properties: str | None = None
    #: `Roi.java:121`'s `protected boolean subPixel`, reported by `subPixelResolution()`
    #: (`:2366-2368`) — **a separate field from `bounds`, exactly as ij1 has them.**
    #:
    #: It was implicit until #123 and could not stay so. `bounds` carries two different
    #: meanings keyed by type (the sub-pixel box for a rect or an oval, the endpoints for
    #: a line), and a **polygon** can be sub-pixel with no `bounds` at all — its float
    #: copy lives in a second coordinate array. So `bounds is not None` answers the
    #: question for two of the three families and silently says "no" for the third, which
    #: is how a spline-fitted polygon would have been re-encoded 32 bytes short.
    #:
    #: `Line` sets it in its own constructor, so every line reports `True` and no byte
    #: depends on it: `RoiEncoder.java:162`'s gate is `subPixelResolution() && (type==rect
    #: || type==oval)`, and a line fails the second half.
    sub_pixel: bool = False
    #: `RoiDecoder`'s subtype (`:93-98`), kept because two subtypes decode to an
    #: **inherited** runtime type and are otherwise indistinguishable from plain
    #: geometry — an `Arrow` reports `LINE` and a `TextRoi` reports `RECTANGLE`.
    #:
    #: Without it `roi_encoder` would re-encode a decoded arrow as a plain line and a
    #: decoded text ROI as a plain rectangle: a confident wrong answer of exactly the
    #: kind `roi_decoder`'s own docstring refuses to give. With it, both refuse by name.
    subtype: int = 0

    def set_stroke_width(self, width):
        """`Roi.setStrokeWidth(float)`, Roi.java:2071-2084 — the two fields it moves.

        Transcribed for the one thing a plain assignment would miss: any width above
        zero also sets `scaleStrokeWidth`, which is options bit 8192 in the blob. ij1's
        `setUnscalableStrokeWidth` (`:2105-2108`) is the same call followed by clearing
        it, and is not transcribed because nothing here calls it.

        NOT TRANSCRIBED: the `usingDefaultStroke` early return (`:2073-2074`), the
        `wideLine` cap/join choice and `notifyListeners` — PyFiji has no default stroke,
        no `BasicStroke` and no Roi listeners.
        """
        width = max(float(width), 0.0)
        if width > 0.0:                                       # :2076-2078
            self.scale_stroke_width = True
        self.stroke_width = width

    def color(self):
        """Roi.getStrokeColor falling back to Roi.getColor — the per-Roi colour
        when one is set, otherwise the preference."""
        return self.stroke_color if self.stroke_color is not None else ROI_COLOR

    def on_plane(self, c, z, t):
        """Whether this Roi shows on plane (c, z, t). Zero means every plane."""
        return ((self.channel in (0, c)) and (self.slice in (0, z))
                and (self.frame in (0, t)))

    def contains(self, x, y):
        """`Roi.contains(int,int)`, Roi.java:1525-1532 — the **bounding box**.

        ij1's body is `new Rectangle(x, y, width, height).contains(x, y)`, so for
        every type but a rounded rectangle this is a box test and *not* a test
        against the shape: a `PolygonRoi` inherits it and answers for its bounds.
        The subclasses that mean something narrower override it.

        `java.awt.Rectangle.contains` is false whenever the width or height is
        `<= 0`, which is not what the four comparisons alone would give — a
        zero-width box would otherwise contain nothing anyway, but a *negative*
        one would contain a range.

        NOT TRANSCRIBED: `cornerDiameter`'s `RoundRectangle2D` refinement
        (`:1528-1531`), tested at `x+0.4999, y+0.4999`. PyFiji has no rounded
        rectangle and no field to set, so the branch has no way to be reached.

        First needed by `maximum_finder`, which filters its coordinate list on
        `roi.contains(x, y)` (`MaximumFinder.java:764`); it is also the gate on
        `handlePopupMenu`'s ROI-popup arm (#104), where the half-open box means a right
        click on the outline's *right or bottom* edge gets the image popup and one on the
        left or top edge gets the ROI popup. Measured at all eight neighbours of a
        `Roi(8,8,20,16)` in `docs/wayfinder/roi-popup-env.tsv`.
        """
        if self.width <= 0 or self.height <= 0:
            return False
        return (self.x <= x < self.x + self.width
                and self.y <= y < self.y + self.height)

    def is_line_or_point(self):
        """`Roi.isLineOrPoint`, Roi.java:2317-2319 — `isLine() || type==POINT`.

        `isLine()` is `LINE || POLYLINE || FREELINE` plus `ANGLE`, and the union is the
        set that reads an integer coordinate as a **pixel centre** rather than as a
        pixel's top-left corner. That is the half-pixel this class's docstring names, and
        `int_bounds` is where it costs a whole pixel of width.
        """
        return self.type in (LINE, POLYLINE, FREELINE, ANGLE, POINT)

    def is_line(self):
        """`Roi.isLine`, Roi.java:2311-2313 — `type>=LINE && type<=ANGLE`.

            return type>=LINE && type<=ANGLE;

        `is_line_or_point` above already spelled this union out in prose and then folded
        `POINT` in, so the four types were reachable here and the predicate ij1 actually
        names was not. A **range and not a set**, `is_area`'s shape one family over: the
        four constants are contiguous (`LINE` 5 to `ANGLE` 8) and `POINT` at 10 is
        deliberately outside it.

        One caller so far and it decides a refusal rather than a pixel:
        `Profiler.getPlot:33` admits a line, a rectangle or a `RotatedRectRoi`, and
        anything else gets *Line or rectangular selection required*
        ([#325](https://github.com/aseeber/PyFiji/issues/325)). `ANGLE` being inside the
        range is what makes an angle tool selection a plottable profile in ij1, which is
        not obvious from the menu and is why this is transcribed as the range rather than
        as the three line types a reader would guess.
        """
        return LINE <= self.type <= ANGLE

    def size(self):
        """`Roi.size()`, Roi.java:2697-2699 — `getFloatPolygon().npoints`.

        The **vertex** count, not an area and not a byte size. Its one caller here is the
        long click's `unchanged` test (`ImageCanvas.java:1260-1262`), which uses it to
        tell a polygon that gained a point in place from one that did not move at all.

        Three answers, because `getFloatPolygon` is overridden per family and PyFiji's one
        class carries a `type` where ij1 has subclasses:

          * the polygon family returns its own `nPoints`, which is `xs` here;
          * `Line.getFloatPolygon` returns the **two** endpoints;
          * the base `Roi` — rectangle, oval — returns the box's four corners, which is
            the `4` measured for `new Roi(8,8,20,16)`.

        A `POINT` roi is in the polygon family (`PointRoi extends PolygonRoi`), so a
        one-point selection answers 1 through the first arm — which is what makes
        `size2<=1` at `:1264` mean *"a click, not a drag"*.
        """
        if self.xs:
            return len(self.xs)
        if self.type == LINE:
            return 2
        return 4

    # -- geometry and position, as Duplicator uses them (#94) ---------------
    def is_area(self):
        """`Roi.isArea`, Roi.java:2306-2308.

            return (type>=RECTANGLE && type<=TRACED_ROI) || type==COMPOSITE;

        A **range plus one**, not a set, so the five area types are the first five constants
        and `COMPOSITE` is bolted on at 9 because `ShapeRoi` arrived later. Everything
        between — `LINE`, `POLYLINE`, `FREELINE`, `ANGLE` — is not an area, and neither is
        `POINT` at 10.

        `Duplicator` asks it three times and each time to decide whether a **crop rectangle**
        exists at all (`:236`, `:353`, `:405`): a line selection duplicates the whole plane.
        `run(String)` asks a fourth time for a different purpose (`:103`) — whether to put
        the shape on the *output* — and there the answer is combined with
        `getType()!=RECTANGLE`, so only the three non-rectangular area types reach it.
        """
        return (RECTANGLE <= self.type <= TRACED_ROI) or self.type == COMPOSITE

    def bounds_rect(self):
        """`Roi.getBounds()` as `(x, y, width, height)` — the tuple `image_processor.set_roi`
        and `overlay` take.

        A method rather than four attribute reads because ij1's is a method whose subclasses
        override it, and because the polygon family's box is **derived** from `xs`/`ys`
        rather than stored beside them (see the class docstring). Nothing here derives it
        yet: `roi_decoder` writes both, so the two agree by construction, and a `bounds_rect`
        that recomputed would be a second spelling of one rule."""
        return self.x, self.y, self.width, self.height

    def set_location(self, x, y):
        """`Roi.setLocation(int,int)`, Roi.java:1017-1035 — the part that moves the box.

        `Duplicator` calls it once, at `:108` and `:580`, to put a cropped non-rectangular
        selection on the output **at the origin** — because the output's pixels start where
        the selection's bounds did, so the shape has to move by the same amount.

        NOT TRANSCRIBED: the `bounds` translate for a subpixel ROI (`:1024-1029`), the
        `cachedMask` invalidation, and the `notifyListeners(RoiListener.MOVED)` — PyFiji has
        no mask cache and no Roi listeners. The `xs`/`ys` vertices **are** moved, because
        they are the truth for the polygon family and leaving them behind would put the box
        in one place and the outline in another.
        """
        dx, dy = x - self.x, y - self.y
        self.x, self.y = x, y
        if self.xs:
            self.xs = tuple(v + dx for v in self.xs)
            self.ys = tuple(v + dy for v in self.ys)

    def set_position(self, *args):
        """`Roi.setPosition(int)` (`:2200-2205`) and `setPosition(int,int,int)`
        (`:2221-2230`) — **two methods, and each one erases what the other set.**

            setPosition(int n)                setPosition(int c, int z, int t)
              if (n<0) n=0;                     if (channel<0) channel=0;   (× 3)
              position = n;                     this.channel = channel;     (× 3)
              channel = slice = frame = 0;       position = 0;
              hyperstackPosition = false;       hyperstackPosition = true;

        One Python method, because ij1's two differ only in arity and a caller that had to
        pick `set_position_n` or `set_position_czt` would be choosing on ij1's behalf.

        Both clamp negatives to zero and neither has an upper bound, so a position past the
        end of the stack is legal — which is what `Overlay.crop(int,int)` removes rather than
        rejects."""
        if len(args) == 1:
            n = args[0]
            self.position = max(int(n), 0)                    # :2201-2202
            self.channel = self.slice = self.frame = 0        # :2203
            self.hyperstack_position = False                  # :2204
        elif len(args) == 3:
            c, z, t = args
            self.channel = max(int(c), 0)                     # :2222-2223
            self.slice = max(int(z), 0)                       # :2224-2225
            self.frame = max(int(t), 0)                       # :2226-2227
            self.position = 0                                 # :2228
            self.hyperstack_position = True                   # :2229
        else:
            raise TypeError("Roi.setPosition takes 1 or 3 arguments, "
                            f"not {len(args)} (Roi.java:2200, :2221)")

    def c_position(self):
        """`Roi.getCPosition`, Roi.java:2253-2255 — the field, plainly."""
        return self.channel

    def z_position(self):
        """`Roi.getZPosition`, Roi.java:2259-2261 — **and it is not the field.**

            return slice==0 && !hyperstackPosition ? position : slice;

        The flat stack index doubles as the Z position for a ROI that was never given a
        (c,z,t) triple, which is how a plain stack's overlay works at all — and it means a
        ROI put at `setPosition(0,0,0)` answers **0** where an untouched one at
        `setPosition(4)` answers **4**. `Overlay.crop(c,z,t)` reads this getter and then
        writes back through `setPosition(c,z,t)`, so one pass through it converts a flat
        position into a triple; a second pass sees the triple. Measured both ways in the
        `ovl` group.
        """
        return self.position if (self.slice == 0
                                 and not self.hyperstack_position) else self.slice

    def t_position(self):
        """`Roi.getTPosition`, Roi.java:2265-2267 — the field, plainly."""
        return self.frame

    def clone(self):
        """`(Roi)roi.clone()` — a shallow field copy, which is what `Object.clone` gives.

        `Roi.clone()` (`:2549-2560`) also nulls the cached mask, the clipboard and the
        listener list on the copy; PyFiji's Roi has none of those, so `replace` with no
        changes is the whole of it. The tuples in `xs`/`ys` are immutable, so the copy shares
        them safely where ij1's would share the arrays unsafely.

        `Duplicator` clones in three places (`:94`, `:107`, `:579`) and `Overlay.crop`
        (`:233`) in a fourth, every one of them so that moving the copy to the origin does
        not move the selection the user can still see."""
        return replace(self)

def of_doubles(x, y, width, height, corner_diameter=0):
    """`Roi(double, double, double, double, int)`, Roi.java:183-188 — and its int parent.

        public Roi(double x, double y, double width, double height, int cornerDiameter) {
            this((int)x, (int)y, (int)Math.ceil(width), (int)Math.ceil(height),
                 cornerDiameter);
            bounds = new Rectangle2D.Double(x, y, width, height);
            subPixel = true;
        }

    A **function rather than a second `Roi` signature**, because the dataclass takes the
    integer box and this is the ij1 constructor that derives one — truncating the origin,
    ceilinging the size, keeping the exact rectangle in `bounds` and setting `subPixel`.
    `roi_decoder`'s sub-pixel rect arm open-codes the same four lines against the file's
    floats; this is the door a *caller* uses.

    **It is not a convenience.** The difference between this and `Roi(int,…)` is nine bytes
    of the ROI blob, across three fields — four float32s at 18..33, the options word and
    the arc size, most of each float being zero — and
    `smFRETSpotFinder.getSpotOverlay` calls exactly this constructor, which is what makes
    `_spotf_qc_image.tif` reproducible at all. See `roi_encoder`'s docstring.

    The parent's **width and height floor at 1** (`:147-148`) comes with it, and is
    reachable: a zero-width box is what `Roi(x, y, 0, 0)` asks for and 1x1 is what ij1
    makes of it.

    NOT TRANSCRIBED: the same constructor's `xMax`/`yMax` ceilings (`:149-150`). Those
    statics (`Roi.java:88-89`) are set by `setImage` and left at `Integer.MAX_VALUE` for a
    ROI made with no image — which is every ROI PyFiji builds, since ADR 0007's `Roi` holds
    no reference to one. So the clamp cannot fire, and a parameter for it would be a hook
    with no caller.
    """
    ix, iy = int(x), int(y)                                      # :184
    iw, ih = math.ceil(width), math.ceil(height)                 # :184-185
    iw = max(iw, 1)                                              # :147-148
    ih = max(ih, 1)
    return Roi(ix, iy, iw, ih, type=RECTANGLE,
               corner_diameter=corner_diameter,                  # :152
               bounds=(float(x), float(y), float(width), float(height)),   # :186
               sub_pixel=True)                                   # :187


def int_bounds(x, y, width, height, line_convention):
    """`Roi.setIntBounds`, Roi.java:531-542 — the integer box under a float one.

        if (useLineSubpixelConvention()) {
            x = (int)Math.floor(bounds.x + 0.5);
            y = (int)Math.floor(bounds.y + 0.5);
            width  = (int)Math.floor(bounds.x + bounds.width + 1.5)  - x;
            height = (int)Math.floor(bounds.y + bounds.height + 1.5) - y;
        } else {
            x = (int)Math.floor(bounds.x);
            y = (int)Math.floor(bounds.y);
            width  = (int)Math.ceil(bounds.x + bounds.width)  - x;
            height = (int)Math.ceil(bounds.y + bounds.height) - y;
        }

    **The two arms are not the same rule with an offset.** The area arm *encloses* the
    float rectangle — floor the origin, ceiling the far edge. The line arm *rounds* the
    origin and then reaches one pixel further, because for a line an integer coordinate is
    the centre of the pixel it names, so the pixels `draw` touches run half a pixel past
    each end. A line from (2,3) to (20,30) is therefore **19×28** and not 18×27, which is
    the pixel `roi_decoder` was short of until #123's round trip found it.

    Takes four numbers rather than a rectangle object because PyFiji has no
    `Rectangle2D`, and takes the convention as a parameter rather than a `Roi` because the
    polygon family reaches it with coordinates it has already reduced — see
    `roi_decoder`'s polygon arm, which applies `PolygonRoi.java:580-582`'s `width++`
    instead and agrees with this on every integer input.
    """
    if line_convention:                                          # :532-537
        ix = math.floor(x + 0.5)
        iy = math.floor(y + 0.5)
        return (ix, iy,
                math.floor(x + width + 1.5) - ix,
                math.floor(y + height + 1.5) - iy)
    ix = math.floor(x)                                           # :538-542
    iy = math.floor(y)
    return ix, iy, math.ceil(x + width) - ix, math.ceil(y + height) - iy


# Roi.java:1444-1486 (drawHandle) — a black square with a white square inside.
HANDLE_OUTER = (0, 0, 0)             # Roi.java:1473 — g.setColor(Color.black)
HANDLE_INNER = (255, 255, 255)       # Roi.java:105 — handleColor = Color.white


def handle_size_for(w, h, mag):
    """Roi.drawHandle, Roi.java:1444-1486 — the *drawn* handle size, as
    (outer, inner). Takes the ROI's dimensions in IMAGE pixels.

    Keys off apparent on-screen area, not zoom level (Roi.java:1445-1447):

        int threshold1 = 7500;
        int threshold2 = 1500;
        double size = (this.width*this.height)*this.mag*this.mag;

    So the same selection grows its handles as you zoom in, which reads as a bug
    until you see the source. Trap #10.

    The inner square is always `outer - 2`, centred, which is why the pairs are
    (7,5), (5,3), (3,1) and never anything else.

    KNOWN GAPS, both in the source and not yet transcribed:
      - Line ROIs use length*mag with thresholds 150/50 (Roi.java:1448-1451).
      - A ROI still being dragged out (state==CONSTRUCTING) that is neither a
        rectangle nor an oval forces the largest size (Roi.java:1453-1454).
    Neither is reachable from the rectangle selections currently drawn.

    Distinct from Roi.getDefaultHandleSize() (Roi.java:1421), which scales with
    guiScale and is pinned to 7 px by ADR 0001's gui.scale 1.0.
    """
    size = w * h * mag * mag
    if size > 7500:
        return 7, 5
    if size > 1500:
        return 5, 3
    return 3, 1


def draw_roi(p: Painter, sx, sy, sw, sh, mag, show_handles=True):
    """Outline plus eight handles, all in screen coordinates.

    The caller must ensure antialiasing is OFF. A 1 px axis-aligned line on
    integer coordinates gets spread over two pixel rows at 50% each, and #FFFF00
    at 50% coverage reads as olive, not yellow.
    """
    p.set_color(ROI_COLOR)
    p.draw_rect(sx, sy, sw, sh)
    if not show_handles:
        return
    outer, inner = handle_size_for(sw / mag, sh / mag, mag)
    for hx, hy in ((sx, sy), (sx + sw // 2, sy), (sx + sw, sy),
                   (sx + sw, sy + sh // 2), (sx + sw, sy + sh),
                   (sx + sw // 2, sy + sh), (sx, sy + sh), (sx, sy + sh // 2)):
        _handle(p, hx, hy, outer, inner)


def _handle(p: Painter, x, y, outer, inner):
    x -= outer // 2
    y -= outer // 2
    p.set_color(HANDLE_OUTER)
    p.fill_rect(x, y, outer, outer)
    p.set_color(HANDLE_INNER)
    off = (outer - inner) // 2
    p.fill_rect(x + off, y + off, inner, inner)
