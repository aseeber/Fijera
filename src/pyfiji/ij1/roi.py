"""TRANSCRIPTION — ij/gui/Roi.java, the selection and its outline.

Two parts: the `Roi` value object ADR 0007 settled on, and the drawing the
canvas does with it.

**A Roi holds no reference to its image or canvas**, where ij1's holds three —
`imp`, `imageID` and `ic` (`Roi.java:91-94`) — because ij1's Roi draws itself and
reads `mag` and the canvas offset off itself to do it. Here the image owns the
Roi, the canvas turns image coordinates into screen ones, and `draw_roi` is
handed the result. That keeps the ~40 Roi subclasses transcribable as pure
geometry and keeps the cycle out of the object graph.
"""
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
