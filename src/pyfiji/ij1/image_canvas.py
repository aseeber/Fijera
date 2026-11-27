"""TRANSCRIPTION — ij/gui/ImageCanvas.java.

Sole owner of the image-to-screen mapping: the zoom ladder, the source rectangle,
and the coordinate transforms. Nothing else in ij1 converts between image and
screen coordinates, and nothing else in PyFiji should either.

**And of the canvas's right-click behaviour**, which is the same file's and arrived
in three tickets: `raises_popup_menu` is the gesture that opens a popup (#72),
`popup_for` is which of the four things `handlePopupMenu` does (#104), `roi_popup_menu`
is the second popup's eight rows (#104), and `long_click_outcome` is the 1000 ms press
that opens one without a button (#104). `ui/canvas.py` is the wiring and holds none of
the rules.

**And of the canvas's zoom state**, which arrived with `Image ▸ Zoom`'s eight rows
(#295) and is the one thing here that is not a function. `ImageCanvas` below holds
`magnification`, `srcRect`, the drawn size, `scaleToFit` and the zoom target, because
`zoomIn` reads all five, asks the *window* whether it may grow, and writes them back;
a function taking them as arguments would take the whole class. `ui/canvas.Canvas`
holds one and paints what it says.

Every function here is pure, and the class holds numbers rather than widgets:
correctness is asserted in tests/test_image_canvas.py and tests/test_zoom.py with no
display involved — including the two arms of `popup_for` that no PyFiji tool can yet
put an input in front of, which is why the rule takes values rather than reading a
canvas.
"""

import numpy as np

from pyfiji.ij1 import awt_listener, menus, roi, toolbar
from pyfiji.ij1.shortfall import NotTranscribed

# ImageCanvas.java:811-814 — the ladder, exactly 23 entries. Not a formula: a
# literal array. Zooming only ever lands on one of these values.
ZOOM_LEVELS = [1 / 72, 1 / 48, 1 / 32, 1 / 24, 1 / 16, 1 / 12, 1 / 8, 1 / 6,
               1 / 4, 1 / 3, 1 / 2, 0.75, 1.0, 1.5, 2, 3, 4, 6, 8, 12, 16, 24, 32]


def higher_zoom(mag):
    """ImageCanvas.getHigherZoomLevel — the next rung up, clamped at 32."""
    for z in ZOOM_LEVELS:
        if z > mag + 1e-9:
            return z
    return 32.0


def lower_zoom(mag):
    """ImageCanvas.getLowerZoomLevel, ImageCanvas.java:816 — next rung down."""
    for z in reversed(ZOOM_LEVELS):
        if z < mag - 1e-9:
            return z
    return 1 / 72


# --------------------------------------------------------------------------
# Coordinate transforms
# --------------------------------------------------------------------------
# Java's (int) cast truncates TOWARD ZERO. Python's math.floor and // do not:
# they round toward negative infinity. The two agree on positives and disagree
# on negatives, so the bug this causes only appears when the pointer goes off
# the left or top edge of the canvas while zoomed IN:
#
#   mag 2.0, sx = -1:   int(-0.5) == 0        floor(-0.5) == -1
#
# One pixel of disagreement in the readout and in ROI anchoring, right at the
# edge. Trap #3 in the UI inventory. int() on a float is the correct Python
# equivalent of the Java cast — do not "simplify" it to // or math.floor.

def off_screen_x(src_x, sx, mag):
    """ImageCanvas.offScreenX, ImageCanvas.java:678 — nearest pixel *centre*.

    Used for hit-testing and the pixel-value readout in the status bar.
    """
    return src_x + int(sx / mag)


def off_screen_x2(src_x, sx, mag):
    """ImageCanvas.offScreenX2, ImageCanvas.java:688 — nearest pixel *border*.

    Used for ROI geometry, so that a selection's edges land between pixels
    rather than on them. Java's Math.round is floor(x+0.5); Python's round() is
    banker's rounding and gives a different answer on every .5 boundary.
    """
    return src_x + int(np.floor(sx / mag + 0.5))


def screen_x(src_x, ox, mag):
    """ImageCanvas.screenX, ImageCanvas.java:709 — image back to screen."""
    return int((ox - src_x) * mag)


def adjust_source_rect(new_mag, cx, cy, dst_w, dst_h, img_w, img_h):
    """ImageCanvas.adjustSourceRect, ImageCanvas.java:872 — recentre the visible
    region on (cx, cy) at a new magnification.

    The `w += 1` correction is not defensive rounding: without it the blit falls
    one source pixel short of covering the canvas, and a 1 px strip down the
    right edge (and along the bottom) never gets painted.
    """
    w = int(np.floor(dst_w / new_mag + 0.5))
    if w * new_mag < dst_w:
        w += 1
    h = int(np.floor(dst_h / new_mag + 0.5))
    if h * new_mag < dst_h:
        h += 1
    x, y = cx - w // 2, cy - h // 2
    if w > img_w:
        w = img_w
    if h > img_h:
        h = img_h
    x = max(0, min(x, img_w - w))
    y = max(0, min(y, img_h - h))
    return x, y, w, h


# --------------------------------------------------------------------------
# The zoom commands' own state (#295)
# --------------------------------------------------------------------------
# `Image ▸ Zoom`'s eight rows are `ij.plugin.Zoom` calling `ImageCanvas` methods, and
# every one of them **reads the canvas's own state and writes it back**:
# `magnification`, `srcRect`, `dstWidth`/`dstHeight`, `scaleToFit`, the zoom target
# and the cursor. The functions above take those values as arguments because their
# callers had them in hand; `zoomIn` does not — it asks `canEnlarge`, which asks the
# *window*, and then either resizes the canvas or shrinks the source rectangle.
#
# So this section is a class where the rest of the module is functions, and the
# reason is `ij1/image_window.py`'s: **the arithmetic is ij1's and the widget is
# not.** `ui/canvas.Canvas` holds one of these and paints what it says;
# `image_window.ImageWindow` below is a second implementation of the window
# protocol that computes AWT's frame instead of Qt's, so #43's recorded
# `img.mag`/`img.win` cells can be asserted against a derivation rather than
# against a copied string. Neither implementation is the other's approximation:
# PyFiji's window is frameless and Fiji's is not, and the split is what lets both
# be true at once.

#: `MAX_MOUSEMOVE_ZOOM`, ImageCanvas.java:60 — how far the pointer may travel between
#: two zoom steps and still count as the *same* gesture. Beyond it the zoom target is
#: re-read from the cursor; inside it, repeated `+` keeps enlarging about the point the
#: first press chose. Compared as a **squared** distance (`:844`), so this is a radius.
MAX_MOUSEMOVE_ZOOM = 10

#: `lastZoomSX`, ImageCanvas.java:62-63. Not `-1`: the test at `:844` is a distance from
#: this point, and any real first press has to read as *moved*. `-1` would fail that for a
#: press within 10 px of the canvas origin.
NO_LAST_ZOOM = -9999999

#: `ImageCanvas.LIST_OFFSET`, `ImageCanvas.java:49` — offset added to overlay ROI indices
#: when dispatching `drawRoi(g, roi, i + LIST_OFFSET)` (`:349`, `:368`).
LIST_OFFSET = 100000                                           # :49

#: `ImageCanvas.smallFont` / `largeFont`, `ImageCanvas.java:382-383`.
SMALL_FONT = ("SansSerif", "PLAIN", 9)                         # :382
LARGE_FONT = ("SansSerif", "PLAIN", 12)                        # :383


def _unpack_font(font):
    """Extract `(family, style, size)` from a 3-tuple, 2-tuple, or font-like object."""
    if isinstance(font, tuple):
        if len(font) == 3:
            return font[0], font[1], font[2]
        if len(font) == 2:
            return font[0], "PLAIN", font[1]
    size = font.get_size() if hasattr(font, "get_size") else getattr(font, "size", 12)
    style = font.get_style() if hasattr(font, "get_style") else getattr(font, "style", "PLAIN")
    family = getattr(font, "family", "SansSerif")
    return family, style, size


class ImageCanvas(awt_listener.ListenerRegistries):
    """TRANSCRIPTION — ij/gui/ImageCanvas.java's zoom state and the methods over it.

    Holds what `ij.plugin.Zoom` reads and writes: the magnification, the source
    rectangle, the drawn size, the scale-to-fit flag, the zoom target and the cursor.
    A `window` collaborator answers the seven readings the canvas cannot make —
    `bounds()`, `insets()`, `bare_insets()`, `get_slider_height()`,
    `max_window_bounds()`, `canvas_location()` and `initial_magnification()` — and
    takes one call, `pack()`. That is exactly the set `ImageCanvas` reaches through
    `imp.getWindow()`, and `zoom.Zoom` adds three more of its own (`set_bounds`,
    `set_size`, `maximize`) which are the window's business and not this class's.
    `bare_insets()` is `getInsets(false)` and exists as a second method rather than
    as a flag because `fitToWindow` is ij1's only caller that passes false — see there.

    **`window` may be `None`**, and that is ij1's own case rather than a convenience:
    `canEnlarge` returns null when `imp.getWindow()==null` (`:894`) and `unzoom`
    would throw. An `ImagePlus` that has never been shown has a canvas in PyFiji and
    has none in ij1 (`ImagePlus.getCanvas` is `win==null?null:win.getCanvas()`), so
    `Zoom` asks the *image* for the canvas and gets `None` — see `zoom.Zoom.run`.
    The `None` here is for the tests that drive the arithmetic with no window at all.

    Every method carries its ij1 line. Nothing here imports a toolkit and nothing
    here paints: `repaint()` is the caller's, exactly as `long_click_outcome` above
    returns what to do rather than doing it.

    **Three of `java.awt.Component`'s listener registries arrive with the class it
    extends** ([#614](https://github.com/aseeber/PyFiji/issues/614)). `ImageCanvas extends
    java.awt.Canvas`, so `addMouseListener`, `addMouseMotionListener` and `addKeyListener`
    are the superclass's and `Orthogonal_Views.java:169-171` is the only caller in 1.54p
    that registers all three on one. `awt_listener.ListenerRegistries` is that half of
    `Component`, mixed in here rather than written out, and it does not break the sentence
    above either: a registry is a list and a call chain, and `AWTEventMulticaster` imports
    no toolkit to be one. What converts a `QMouseEvent` into something to dispatch is
    `ui/awt_events.py`; what calls `dispatch` is `ui/canvas.py`.

    **`paint` is the one method that draws, and it does not break that sentence**
    ([#526](https://github.com/aseeber/PyFiji/issues/526)): it draws *through* a
    `pyfiji.painter.Painter`, which is the seam `ij1/roi.py` has drawn through since #38
    and which is by construction not a toolkit -- `pyfiji.ij1` never learns what
    implements one. The caller that matters is `ImagePlus.flatten`, whose Painter writes
    into an ARGB raster and not onto anybody's screen, and the arm reached is the one
    `imageWidth==0` selects, which no displayed canvas can ever take. `ui/canvas.py`
    still paints itself and still calls nothing here.
    """

    def __init__(self, imp, window=None, dst_width=None, dst_height=None):
        self.imp = imp
        self.window = window
        #: `:100-101` — the image's size, cached at construction and refreshed by
        #: `set_source_rect` (`:139-140`), which is where ij1 re-reads it.
        self.image_width = imp.width
        self.image_height = imp.height
        self.magnification = 1.0
        #: `:102`, and a list rather than a tuple because ij1's `Rectangle` is
        #: mutable and `setSourceRect` writes its four fields in place (`:157-160`)
        #: rather than replacing it — a distinction `ui/canvas.Canvas.pan` relies on.
        self.src_rect = [0, 0, self.image_width, self.image_height]
        #: `:103` — `setSize(imageWidth, imageHeight)`, so a fresh canvas is drawn at
        #: 1:1. `ui/image_window.ImageWindow` overrides it immediately with the
        #: initial magnification's size, which is `setLocationAndSize`'s `:233`.
        self.dst_width = self.image_width if dst_width is None else dst_width
        self.dst_height = self.image_height if dst_height is None else dst_height
        self.scale_to_fit = False                                 # :85
        self.zoom_target_ox = -1                                  # :65
        self.zoom_target_oy = -1
        self.last_zoom_sx = NO_LAST_ZOOM                          # :62
        self.last_zoom_sy = NO_LAST_ZOOM
        #: `xMouse`/`yMouse` (`:57`) in **image** coordinates, and `mouseExited`
        #: (`:81`), which starts **true** — a canvas nobody has pointed at reads as
        #: not-under-the-cursor, which is what sends `Zoom.run` to the centre of the
        #: source rectangle rather than to (0,0).
        self.x_mouse = 0
        self.y_mouse = 0
        self.mouse_exited = True
        #: `showAllOverlay` (`:47`) — the ROI Manager's *Show All* list, a second overlay
        #: the canvas paints after the image's own (`:239-240`). `ImagePlus.flatten`
        #: copies it across from the displayed canvas at `ImagePlus.java:3230`, which is
        #: the one writer PyFiji has; `ij.plugin.frame.RoiManager` is the other and is a
        #: class this port has not built, so the list is `None` on every canvas today and
        #: the `flatten` statement that reads it is a transcribed statement with no live
        #: source rather than a skipped one.
        self.show_all_list = None
        #: `hideZoomIndicator` (`:45`) — whether the magnification badge in the canvas's
        #: top-left is suppressed. **Renamed with a leading underscore**, because ij1
        #: spells the field and its setter the same and Python would have the assignment
        #: shadow the method; `hide_zoom_indicator` below is the method and #597's
        #: `Recorder` pairs are the rule.
        self._hide_zoom_indicator = False
        #: `customRoi` (`:82`) — *"Allows plugins (e.g., Orthogonal_Views) to create a
        #: custom ROI using a display list"*, which is ij1's own javadoc at `:1577` and
        #: names the one class in 1.54p that sets it. Its whole effect is `:1161-1162`:
        #: `if (customRoi && imp.getOverlay()!=null) return;` at the top of
        #: `mousePressed`, so a press on a canvas whose overlay is being driven by a
        #: plug-in starts no selection and the plug-in's own listener gets the drag.
        #: `ui/canvas.py:mousePressEvent` is where that guard is, and `:1540`'s
        #: `customRoi = false` — a reset `setOverlay(null)` performs — is in
        #: `ImagePlus.set_overlay`'s caller rather than here, because the statement is
        #: `ImageCanvas.setOverlay`'s and that method is not transcribed.
        #:
        #: Spelled plainly rather than with a leading underscore: unlike
        #: `hideZoomIndicator` above, ij1's field and its setter have different names
        #: (`customRoi` against `setCustomRoi`), so there is nothing to shadow.
        self.custom_roi = False
        #: Label-drawing state initialized by `init_graphics` / `_draw_overlay`
        #: (`ImageCanvas.java:45-46, :51-54, :83, :88`).
        self.font = None                                          # :45
        self.label_rects = None                                   # :46
        self.default_color = roi.ROI_COLOR                        # :51
        self.label_color = None                                   # :52
        self.bg_color = None                                      # :52
        self.current_roi = None                                   # :54
        self.draw_names = False                                   # :83
        self.flattening = False                                   # :88

    # -- the plain accessors ----------------------------------------------
    def set_custom_roi(self, custom_roi):
        """setCustomRoi, ImageCanvas.java:1578-1580 — one assignment.

        Six callers in 1.54p and all six are `Orthogonal_Views`: `exec:766` and the four
        arms of `updateViews:296`/`:300`/`:308`/`:312` set it true, and `dispose`'s three
        (`:599`, `:610`, `:624`) set it false. There is no other writer in the tree, which
        is what the javadoc at `:1577` says and is why this method and `get_custom_roi` are
        transcribed together with the row that needs them rather than earlier.
        """
        self.custom_roi = custom_roi

    def get_custom_roi(self):
        """getCustomRoi, ImageCanvas.java:1582-1584.

        **No caller in ij1 1.54p.** `grep -rn "getCustomRoi" ij/` over the pinned tree
        answers with this declaration and nothing else; the field is read at `:1161` by
        name. Transcribed because it is half of a public pair and because `ui/canvas.py`
        reads the guard through a method rather than through the attribute, which is the
        only thing that makes the two spellings cost the same.
        """
        return self.custom_roi

    def get_magnification(self):
        """getMagnification, ImageCanvas.java:725-727."""
        return self.magnification

    def set_magnification(self, magnification):
        """setMagnification -> setMagnification2, ImageCanvas.java:729-740.

            if (magnification>32.0) magnification = 32.0;
            if (magnification<zoomLevels[0]) magnification = zoomLevels[0];
            this.magnification = magnification;
            imp.setTitle(imp.getTitle());

        **The clamp is against the ladder's ends and not against the ladder.**
        `fitToWindow` and `Zoom.setZoom` both hand this an arbitrary double, so the
        magnification is *not* always one of `ZOOM_LEVELS`' 23 values — which is why
        `higher_zoom`/`lower_zoom` above take a bare float rather than an index.

        `imp.setTitle(imp.getTitle())` is ij1 forcing the window's title bar to
        redraw with the new percentage. PyFiji's title is derived at paint time by
        `ui/image_window.refresh` out of `image_plus.title_bar(title, mag)`, so the
        refresh happens where the value is read and there is nothing to push.
        """
        if magnification > 32.0:                                  # :734-735
            magnification = 32.0
        if magnification < ZOOM_LEVELS[0]:                        # :736-737
            magnification = ZOOM_LEVELS[0]
        self.magnification = magnification                        # :738

    def get_src_rect(self):
        """getSrcRect, ImageCanvas.java:176-178, as a 4-tuple."""
        return tuple(self.src_rect)

    def set_source_rect(self, rect):
        """setSourceRect, ImageCanvas.java:135-171 — clamp a rectangle into the image.

            if (r.x<0) r.x = 0;                        ... and y
            if (r.width<1) r.width = 1;                ... and height
            if (r.width>imageWidth) r.width = imageWidth;
            if (r.x+r.width>imageWidth) r.x = imageWidth-r.width;
            ...
            magnification = (double)dstWidth/srcRect.width;

        **The magnification is recomputed from the drawn width**, which is the line a
        reading drops: `Zoom.setZoom` calls this and *then* `setMagnification`, and the
        two disagree until the second runs. Order is load-bearing.

        `:150-152`'s `srcRect==null` branch cannot be reached — the constructor sets it
        — and `:161-165`'s `dstWidth==0` branch is AWT's, where a canvas that has not
        been laid out reports zero. PyFiji's drawn size is set at construction, so both
        are transcribed as the assignments they collapse to.
        """
        x, y, w, h = rect
        self.image_width = self.imp.width                         # :139-140
        self.image_height = self.imp.height
        x = max(x, 0)                                             # :141-144
        y = max(y, 0)
        w = max(w, 1)                                             # :145-148
        h = max(h, 1)
        w = min(w, self.image_width)                              # :149-152
        h = min(h, self.image_height)
        if x + w > self.image_width:                              # :153-154
            x = self.image_width - w
        if y + h > self.image_height:                             # :155-156
            y = self.image_height - h
        self.src_rect = [x, y, w, h]                              # :157-160
        self.magnification = self.dst_width / self.src_rect[2]    # :167

    def set_size(self, width, height):
        """setSize, ImageCanvas.java:188-192 — the drawn size, `super.setSize` aside.

        The `super` call is the widget's and belongs to `ui/canvas.Canvas.fit`; the two
        fields are the arithmetic's and are here. Splitting them is what lets the whole
        zoom ladder run in a test with no display.
        """
        self.dst_width = width                                    # :190-191
        self.dst_height = height

    def update_image(self, imp):
        """updateImage, ImageCanvas.java:112-121 — the canvas re-reads the image.

            this.imp = imp;
            imageWidth = width; imageHeight = height;
            srcRect = new Rectangle(0, 0, imageWidth, imageHeight);
            setSize(imageWidth, imageHeight);
            magnification = 1.0;

        Its one caller is `ImageWindow.updateImage` (`ImageWindow.java:488`), which
        `ImagePlus.setStack` reaches whenever the new stack's slices are a different size
        (`ImagePlus.java:879-880`) — so this is the line that stops a window drawing a
        32x32 image through a 64x64 source rectangle.

        **`magnification = 1.0` is a plain assignment and not `setMagnification`**
        (`:120`), so the ladder's clamp at `:734-737` does not run and the title bar is
        not pushed. Written the same way here, because `set_magnification` also carries
        the clamp and would be a second rule where ij1 has none.
        """
        self.imp = imp                                            # :113
        self.image_width = imp.width                              # :114-117
        self.image_height = imp.height
        self.src_rect = [0, 0, self.image_width, self.image_height]   # :118
        self.set_size(self.image_width, self.image_height)         # :119
        self.magnification = 1.0                                   # :120

    def get_scale_to_fit(self):
        """getScaleToFit, ImageCanvas.java:1772-1774."""
        return self.scale_to_fit

    def set_scale_to_fit(self, scale_to_fit):
        """setScaleToFit, ImageCanvas.java:1768-1770."""
        self.scale_to_fit = scale_to_fit

    def hide_zoom_indicator(self, hide):
        """hideZoomIndicator, ImageCanvas.java:1776-1787 — **the guard, not the repaint**.

            boolean hidden = this.hideZoomIndicator;
            if (!(srcRect.width<imageWidth||srcRect.height<imageHeight))
                return hidden;                                       // :1778-1779
            this.hideZoomIndicator = hide;
            setPaintPending(true);
            repaint();
            long t0 = System.currentTimeMillis();
            while(getPaintPending() && (System.currentTimeMillis()-t0)<500L)
                IJ.wait(10);
            return hidden;

        **ij1's own early return is the arm every measured click takes**, and that is why
        this method can exist in a module whose docstring says *"nothing here paints"*.
        The zoom indicator is only drawn when the source rectangle is smaller than the
        image — a zoomed-in canvas — so on an unzoomed one `:1778`'s test fails and the
        method returns the flag without touching anything. Both committed cells of
        `Plugins ▸ Utilities ▸ Capture Image` are `mag=1` on a canvas showing the whole
        image (`command-effects.tsv:397`), so `ScreenGrabber.java:75` and `:81` are a pair
        of no-ops in ij1 too on the arm the reference drove.

        The other arm raises, and what it names is a **paint queue**: `setPaintPending`
        and the 500 ms spin on `getPaintPending` are a handshake with AWT's repaint
        manager, and this class has no `paintPending` field because `repaint()` is the
        caller's (see the module docstring). A transcription that set the flag and skipped
        the spin would return before the indicator was off the screen, which is the one
        thing the 500 ms exists to prevent — so the arm refuses rather than being
        approximated.

        **The field is renamed and the method keeps ij1's name**, which is #597's rule for
        a Java pair Python cannot carry: `hideZoomIndicator` is a field *and* a method on
        `ImageCanvas`, and an attribute assignment of that name would shadow the method on
        the instance. `Recorder`'s three pairs are the precedent;
        `tests/test_screen_grabber_rows.py` derives this one from the pinned source so a
        fourth cannot arrive unnamed.

        Returns the flag's **previous** value, which is what `:81`'s restore is given.

        [#599](https://github.com/aseeber/PyFiji/issues/599).
        """
        hidden = self._hide_zoom_indicator                           # :1777
        if not (self.src_rect[2] < self.image_width                  # :1778
                or self.src_rect[3] < self.image_height):
            return hidden                                            # :1779
        raise NotTranscribed(
            "ImageCanvas.setPaintPending and the 500 ms spin on getPaintPending "
            "(ImageCanvas.java:1781-1786), the handshake that keeps hideZoomIndicator "
            "from returning before the indicator is off the screen. This class has no "
            "paint queue -- repaint() is the caller's -- and the arm is only reachable on "
            "a zoomed canvas, which neither committed cell of Capture Image is")

    def get_cursor_loc(self):
        """getCursorLoc, ImageCanvas.java:594-597 — **image** coordinates."""
        return self.x_mouse, self.y_mouse

    def cursor_over_image(self):
        """cursorOverImage, ImageCanvas.java:599-602 — `!mouseExited`."""
        return not self.mouse_exited

    # -- the one method that paints ----------------------------------------
    def paint(self, p):
        """`ImageCanvas.paint`, ImageCanvas.java:212-247 — the `imageWidth==0` arm.

        **The flattening canvas is the only caller, and the only one it can have**, which
        is a measurement rather than a design choice
        ([#526](https://github.com/aseeber/PyFiji/issues/526)). `:217` diverts to
        `paintDoubleBuffered` whenever a selection or an overlay is present -- which is
        every flatten worth doing -- and `:539` is `createImage(w, h)` on a
        `java.awt.Canvas` that `ImagePlus.flatten` never adds to a container.
        `Component.createImage` returns **null** for a peerless heavyweight and
        `paintDoubleBuffered` catches only `OutOfMemoryError`, so that path is a
        `NullPointerException`; `docs/wayfinder/flatten-reference.tsv`'s `canvas` group
        asks ij1 directly and records `canvas.peer false`, `createImage null`,
        `paint.outcome java.lang.NullPointerException`.

        What keeps `flatten` off it is `:222`'s `if (imageWidth!=0)`, and the zero is not
        a coincidence either: `flatten` paints the canvas of `createImagePlus()`'s output
        (`ImagePlus.java:3216`), which is `new ImagePlus()` with the type, the calibration
        and the properties copied and **no processor at all** (`:2649-2665`), so
        `imp2.getWidth()` is 0 and `ImageCanvas`' constructor caches 0. The flattening
        canvas therefore carries the overlay and the selection and no pixels, and the
        pixels arrive from `flatten`'s own `g.drawImage(getImage(), 0, 0, null)` one
        statement earlier.

        Two more statements fall out of the same zero and are not transcribed because they
        cannot fire: `:231-232`'s `imp.updateImage()` is guarded on `imageUpdated`, which
        a fresh canvas has false; `:234-236`'s `drawImage` is guarded on `imp.getImage()`,
        which is null with no processor; and `:242`'s zoom indicator asks
        `srcRect.width<imageWidth`, which is `0<0`.
        """
        overlay = getattr(self.imp, "overlay", None)
        if overlay:
            self._draw_overlay(p, overlay)                     # :238
        if self.show_all_list:
            self._draw_overlay(p, self.show_all_list)          # :240
        if self.imp.roi is not None:
            self._draw_roi(p, self.imp.roi)                    # :241

    def _draw_overlay(self, p, overlay):
        """`ImageCanvas.drawOverlay(Overlay, Graphics)`, `ImageCanvas.java:294-374`.

        `:295-296`'s hidden-overlay early return is `imp.getHideOverlay()`; `:298-299`'s
        `drawLabels(false)` suppresses labels on the image overlay when `showAllOverlay` is
        also present; `:300-302` resolves `labelColor` (defaulting to white) and calls
        `init_graphics`; `:318-329` sets up `draw_names`, `label_rects`, and the optional
        scaled label font; `:332-370` walks every element on the current plane and dispatches
        `drawRoi(g, roi, drawLabels ? i + LIST_OFFSET : -1)`.

        When `overlay.get_draw_labels()` is false (the default for `Add Selection...`),
        `label_rects` stays `None` and no label is drawn, preserving every existing
        `docs/wayfinder/flatten-reference.tsv` digest byte for byte.
        """
        from pyfiji.ij1.image_plus import FLATTEN_TITLE           # noqa: PLC0415
        from pyfiji.ij1.overlay import Overlay                    # noqa: PLC0415

        if self.imp is not None and self.imp.get_hide_overlay() and overlay is not self.show_all_list:
            return                                                # :295-296
        ovl = overlay if isinstance(overlay, Overlay) else Overlay(overlay)
        self.flattening = self.imp is not None and self.imp.title == FLATTEN_TITLE  # :297
        if self.imp is not None and self.show_all_list is not None and overlay is not self.show_all_list:
            ovl.draw_labels(False)                                # :298-299
        label_color = ovl.get_label_color()                       # :300
        if label_color is None:                                   # :301
            label_color = (255, 255, 255)
        self.init_graphics(ovl, p, label_color, roi.get_color())  # :302
        n = len(overlay)                                          # :303
        stack_size = (self.imp.stack_size() if callable(self.imp.stack_size)
                      else self.imp.stack_size)                   # :306
        single = stack_size == 1                                  # :307
        current = self.imp.position
        self.draw_names = ovl.get_draw_names() and ovl.get_draw_labels()  # :318
        draw_labels = self.draw_names or ovl.get_draw_labels()    # :319
        if draw_labels:                                           # :320
            self.label_rects = [None] * n                         # :321
        else:                                                     # :322
            self.label_rects = None                               # :323
        self.font = ovl.get_label_font()                          # :324
        if ovl.scalable_labels() and self.font is not None:       # :325
            mag = self.get_magnification()                        # :326
            if mag != 1.0:                                        # :327
                fam, style, fsize = _unpack_font(self.font)
                self.font = (fam, style, float(fsize) * mag)      # :328
        for i, element in enumerate(overlay):                     # :332-335
            if element is None:
                break
            if not single and not self._on_this_plane(element, current):
                continue
            idx = i + LIST_OFFSET if draw_labels else -1          # :349, :368
            self._draw_roi(p, element, overlay=True,
                           default_color=self.default_color, index=idx)
        self.draw_names = False                                   # :372
        self.font = None                                          # :373

    def init_graphics(self, overlay, p, text_color, default_color):
        """`ImageCanvas.initGraphics(Overlay, Graphics, Color, Color)`, `ImageCanvas.java:380-408`."""
        if text_color is not None:                                # :385
            self.label_color = text_color                         # :386
            if overlay is not None and overlay.get_draw_backgrounds():  # :387
                brightness = (
                    text_color[0] + text_color[1] + text_color[2]) / 3.0  # :388
                if tuple(text_color[:3]) == (0, 255, 0):          # :389
                    brightness = 255.0
                self.bg_color = (255, 255, 255) if brightness <= 85 else (0, 0, 0)  # :390
            else:
                self.bg_color = None                              # :392
        else:                                                     # :393
            red, green, blue = default_color[0], default_color[1], default_color[2]  # :394-396
            if (red + green + blue) / 3 < 128:                    # :397
                self.label_color = (255, 255, 255)                # :398
            else:                                                 # :399
                self.label_color = (0, 0, 0)                      # :400
            self.bg_color = default_color                         # :401
        self.default_color = default_color                        # :403
        ovl_font = overlay.get_label_font() if overlay is not None else None  # :404
        if ovl_font is not None and _unpack_font(ovl_font)[2] > 12:  # :405
            if hasattr(p, "set_text_antialias"):
                p.set_text_antialias(True)                        # :406
        p.set_color(default_color)                                # :407

    @staticmethod
    def _on_this_plane(element, position):
        """`:306-351`'s position fork, narrowed to what an ij1 overlay Roi carries.

        `c`/`z`/`t` of zero means *every plane* (`Roi.java:117`), which is what a Roi made
        without a position gets and what every element of a flattened overlay has.
        """
        c, z, t = position
        return ((element.channel in (0, c))
                and (element.slice in (0, z))
                and (element.frame in (0, t)))

    def _draw_roi(self, p, element, overlay=False, default_color=None, index=-1):
        """`ImageCanvas.drawRoi(Graphics, Roi, int)` (`:410-434`) and the private
        `drawRoi(Roi, Graphics)` (`:262-284`).

        The public one is the overlay's: `:411-412` re-homes the Roi on this image, `:414-415`
        substitutes the canvas's default colour when the element carries neither,
        `:416-417` resets the stroke, `:418-421` dispatches `TextRoi` vs `drawOverlay`, and
        `:423-429` draws the overlay label when `index >= 0`.
        """
        x, y, w, h = element.bounds_rect()
        roi.draw_roi(p, self.screen_x(x), self.screen_y(y),
                     int(w * self.magnification), int(h * self.magnification),
                     self.magnification, show_handles=not overlay, roi=element,
                     default_color=default_color)
        if index >= 0:                                            # :423
            if element is self.current_roi:                       # :424
                p.set_color(roi.get_color())                      # :425
            else:                                                 # :426
                p.set_color(self.default_color if default_color is None
                            else default_color)                   # :427
            self._draw_roi_label(p, index, element)               # :428

    def _draw_roi_label(self, p, index, element):
        """`ImageCanvas.drawRoiLabel(Graphics, int, Roi)`, `ImageCanvas.java:436-502`."""
        from pyfiji.ij1 import fonts                              # noqa: PLC0415

        if getattr(element, "is_cursor", False):                  # :437-438
            return
        point_roi = element.type == roi.POINT                     # :439
        rx, ry, rw, rh = element.bounds_rect()                    # :440
        x = self.screen_x(rx)                                     # :441
        y = self.screen_y(ry)                                     # :442
        mag = self.get_magnification()                            # :443
        width = int(rw * mag)                                     # :444
        height = int(rh * mag)                                    # :445
        size = 12 if (width > 40 or height > 40) else 9           # :446
        point_size = 0                                            # :447
        cross_size = 0                                            # :448
        if point_roi:                                             # :449
            point_size = int(getattr(element, "point_size", 1))   # :450
            if point_size in (0, 1):                              # :452
                size = 9
            elif point_size in (2, 3):                            # :453
                size = 10
            elif point_size == 4:                                 # :454
                size = 12
            cross_size = point_size + 10 + 2 * point_size         # :456
        if self.font is not None:                                 # :458
            fam, style, fsize = _unpack_font(self.font)
            bold = style in ("BOLD", 1)
            size = int(fsize)                                     # :460
            p.set_font(size, bold)                                # :459
        elif size == 12:                                          # :461
            fam, style, size = LARGE_FONT
            bold = False
            p.set_font(12, False)                                 # :462
        else:                                                     # :463
            fam, style, size = SMALL_FONT
            bold = False
            p.set_font(9, False)                                  # :464
        drawing_list = index >= LIST_OFFSET                       # :465
        if drawing_list:                                          # :466
            index -= LIST_OFFSET
        label = str(index + 1)                                    # :467
        if self.draw_names:                                       # :468
            label = element.name                                  # :469
        if label is None:                                         # :470
            return                                                # :471
        style_name = "BOLD" if bold else "PLAIN"
        ascent, descent, _, _ = fonts.java_font_metrics(size, fam)  # :472
        w = fonts.font_metrics_string_width(label, size, style_name, fam)  # :473
        if w is None:
            w = max(1, int(len(label) * size * 0.6))
        x = x + int(width / 2) - int(w / 2)                       # :474
        y = y + int(height / 2) + max(int(size / 2), 6)           # :475
        h = ascent + descent                                      # :476
        xoffset = 0                                               # :477
        yoffset = 0
        if point_roi:                                             # :478
            xoffset = 6 + point_size                              # :479
            yoffset = h - 6 + point_size                          # :480
        if self.bg_color is not None:                             # :482
            h2 = h                                                # :483
            if self.font is not None and _unpack_font(self.font)[2] > 14:  # :484
                h2 = int(h2 * 0.8)                                # :485
            p.set_color(self.bg_color)                            # :486
            if hasattr(p, "fill_round_rect"):
                p.fill_round_rect(x - 1 + xoffset, y - h2 + 2 + yoffset,
                                  w + 1, h2 - 2, 5, 5)            # :487
            else:
                p.fill_rect(x - 1 + xoffset, y - h2 + 2 + yoffset,
                            w + 1, h2 - 2)                        # :487
        if self.label_rects is not None and index < len(self.label_rects):  # :489
            if point_roi:                                         # :490
                x2 = self.screen_x(rx)                            # :491
                y2 = self.screen_y(ry)                            # :492
                cross_size2 = cross_size // 2                     # :493
                self.label_rects[index] = (
                    x2 - cross_size2, y2 - cross_size2,
                    cross_size, cross_size)                       # :494
            else:                                                 # :495
                self.label_rects[index] = (x - 3, y - h + 1, w + 4, h)  # :496
        p.set_color(self.label_color)                             # :499
        p.draw_string(label, x + xoffset, y - 2 + yoffset)        # :500
        p.set_color(self.default_color)                           # :501

    # -- the coordinate transforms, bound to this canvas -------------------
    def screen_x(self, ox):
        """screenX, ImageCanvas.java:709 — `screen_x` above with `srcRect.x` filled in."""
        return screen_x(self.src_rect[0], ox, self.magnification)

    def screen_y(self, oy):
        """screenY, ImageCanvas.java:713."""
        return screen_x(self.src_rect[1], oy, self.magnification)

    def off_screen_x(self, sx):
        """offScreenX, ImageCanvas.java:678."""
        return off_screen_x(self.src_rect[0], sx, self.magnification)

    def off_screen_y(self, sy):
        """offScreenY, ImageCanvas.java:683."""
        return off_screen_x(self.src_rect[1], sy, self.magnification)

    # -- the zoom ladder ---------------------------------------------------
    def adjust_source_rect(self, new_mag, x, y):
        """adjustSourceRect, ImageCanvas.java:871-885 — recentre on image (x, y).

        `adjust_source_rect` above is the arithmetic and was already here for the
        wheel; this is the method, which additionally sets the magnification (`:883`).
        The clamp is the pure function's, so there is one spelling of it.
        """
        self.src_rect = list(adjust_source_rect(                  # :873-882
            new_mag, x, y, self.dst_width, self.dst_height,
            self.image_width, self.image_height))
        self.set_magnification(new_mag)                           # :883

    def _read_zoom_target(self, sx, sy):
        """`zoomIn`/`zoomOut`'s shared first six lines, ImageCanvas.java:844-851.

            boolean mouseMoved = sqr(sx-lastZoomSX) + sqr(sy-lastZoomSY) > MAX*MAX;
            lastZoomSX = sx; lastZoomSY = sy;
            if (mouseMoved || zoomTargetOX<0) {
                boolean cursorInside = sx>=0 && sy>=0 && sx<dstWidth && sy<dstHeight;
                zoomTargetOX = offScreenX(cursorInside ? sx : dstWidth/2);
                zoomTargetOY = offScreenY(cursorInside ? sy : dstHeight/2);
            }

        **The target is sticky, and that is the whole point of the field.** Holding `+`
        zooms about one image point however much the ladder moves it on screen; the
        target is only re-read when the pointer has actually travelled. `zoomTargetOX<0`
        is the first-time case, and it is a *coordinate* test rather than a flag — an
        image point at x=0 therefore re-reads the target on the next step, which is
        ij1's, not a slip.

        `cursorInside` falls back to the **centre of the drawn area**, not of the image,
        so a click outside the canvas zooms about what is on screen.
        """
        moved = ((sx - self.last_zoom_sx) ** 2                    # :844
                 + (sy - self.last_zoom_sy) ** 2
                 > MAX_MOUSEMOVE_ZOOM * MAX_MOUSEMOVE_ZOOM)
        self.last_zoom_sx, self.last_zoom_sy = sx, sy             # :845-846
        if moved or self.zoom_target_ox < 0:                      # :847
            inside = 0 <= sx < self.dst_width and 0 <= sy < self.dst_height  # :848
            self.zoom_target_ox = self.off_screen_x(              # :849
                sx if inside else self.dst_width // 2)
            self.zoom_target_oy = self.off_screen_y(              # :850
                sy if inside else self.dst_height // 2)

    def can_enlarge(self, new_width, new_height):
        """canEnlarge, ImageCanvas.java:890-916 — the drawn size the window can grow to.

            if (IJ.altKeyDown()) return null;
            ImageWindow win = imp.getWindow();
            if (win==null) return null;
            Rectangle r1 = win.getBounds();
            Insets insets = win.getInsets();
            Point loc = getLocation();
            if (loc.x>insets.left+5 || loc.y>insets.top+5) {
                r1.width  = newWidth +insets.left+insets.right +ImageWindow.HGAP*2;
                r1.height = newHeight+insets.top +insets.bottom+ImageWindow.VGAP*2
                            + win.getSliderHeight();
            } else {
                r1.width  = r1.width  - dstWidth  + newWidth;
                r1.height = r1.height - dstHeight + newHeight;
            }
            Rectangle max = GUI.getMaxWindowBounds(win);
            boolean fitsHorizontally = r1.x+r1.width <max.x+max.width;
            boolean fitsVertically   = r1.y+r1.height<max.y+max.height;
            if (fitsHorizontally && fitsVertically) return new Dimension(newWidth, newHeight);
            else if (fitsVertically   && newHeight<dstWidth)  return new Dimension(dstWidth, newHeight);
            else if (fitsHorizontally && newWidth <dstHeight) return new Dimension(newWidth, dstHeight);
            else return null;

        Returns `(w, h)` or `None`, where `None` is *cannot enlarge* and sends the
        caller to `adjust_source_rect` instead.

        **THE `else` IS THE LIVE ARM, AND THE `if` IS UNREACHABLE FOR A PACKED WINDOW.**
        `ImageLayout.moveComponents` puts the canvas at exactly `insets.left+HGAP,
        insets.top+VGAP` — that is `HGAP` and `VGAP` are both 5, so `loc.x` is
        `insets.left+5` and the test is `>`, not `>=`. Both arms are transcribed; the
        second is what every measured row takes, and `window.canvas_location()` is what
        would ever take the first (a canvas somebody had moved).

        **The two `else if`s compare a height against a width**, twice
        (`newHeight<dstWidth`, `newWidth<dstHeight`). Reproduced as written. They read
        as though the pairs were swapped, and on a square canvas — which every one of
        #43's specimens has a square *or* wider window than — the difference is
        invisible, so nothing measured can decide it. Named rather than corrected.

        `IJ.altKeyDown()` is false for every PyFiji gesture (`ij.IJ.alt_key_down` says
        why), so `:891-892` is a branch this side cannot enter — the same standing as
        `Commands.new`'s Alt arm.
        """
        # `HGAP`/`VGAP` are `ImageWindow.java:22-23`'s and live in `image_window`,
        # which imports `lower_zoom` from **this** module — so the import is inside the
        # function, exactly as `executer.delegated_to_fiji` reaches `fiji_hooks`. Two
        # spellings of a constant is the alternative and is what `CONTEXT.md` argues
        # against; a module-level import here would be a cycle.
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.image_window import HGAP, VGAP

        if IJ.alt_key_down():                                     # :891-892
            return None
        win = self.window
        if win is None:                                           # :893-894
            return None
        r1x, r1y, r1w, r1h = win.bounds()                         # :895
        top, left, bottom, right = win.insets()                   # :896
        loc_x, loc_y = win.canvas_location()                      # :897
        if loc_x > left + 5 or loc_y > top + 5:                   # :898
            r1w = new_width + left + right + 2 * HGAP             # :899
            r1h = (new_height + top + bottom + 2 * VGAP           # :900
                   + win.get_slider_height())
        else:
            r1w = r1w - self.dst_width + new_width                # :902
            r1h = r1h - self.dst_height + new_height              # :903
        mx, my, mw, mh = win.max_window_bounds()                  # :905
        fits_h = r1x + r1w < mx + mw                              # :906
        fits_v = r1y + r1h < my + mh                              # :907
        if fits_h and fits_v:                                     # :908-909
            return new_width, new_height
        if fits_v and new_height < self.dst_width:                # :910-911
            return self.dst_width, new_height
        if fits_h and new_width < self.dst_height:                # :912-913
            return new_width, self.dst_height
        return None                                               # :914-915

    def zoom_in(self, sx, sy):
        """zoomIn, ImageCanvas.java:841-868 — one rung up, at screen point (sx, sy).

            if (magnification>=32) return;
            scaleToFit = false;
            ... read the zoom target ...
            double newMag = getHigherZoomLevel(magnification);
            Dimension newSize = canEnlarge((int)(imageWidth*newMag), (int)(imageHeight*newMag));
            if (newSize!=null) {
                setSize(newSize.width, newSize.height);
                if (newSize.width!=newWidth || newSize.height!=newHeight)
                    adjustSourceRect(newMag, zoomTargetOX, zoomTargetOY);
                else
                    setMagnification(newMag);
                imp.getWindow().pack();
            } else
                adjustSourceRect(newMag, zoomTargetOX, zoomTargetOY);

        **Zooming in grows the window first and the source rectangle only when it
        cannot.** That is the behaviour the recorded cells show: `In [+]` on #43's
        64x64 specimen moves `img.win` from 170x146 to 154x178 — the frame *changed
        shape*, because the canvas went from 64x64 to 96x96 while the small-image
        margins shrank. A canvas that merely re-centred would have left the frame alone.

        `:866-867`'s `resetMaxBounds()` is not transcribed: it works around an AWT bug
        where a maximised frame refuses to grow past its remembered maximum
        (`:746-750` says so in a comment), and Qt has no `setMaximizedBounds`. Named
        because it is a *state* ij1 keeps, not merely a call it makes.
        """
        if self.magnification >= 32:                              # :842
            return
        self.scale_to_fit = False                                 # :843
        self._read_zoom_target(sx, sy)                            # :844-851
        new_mag = higher_zoom(self.magnification)                 # :852
        new_width = int(self.image_width * new_mag)               # :853
        new_height = int(self.image_height * new_mag)             # :854
        new_size = self.can_enlarge(new_width, new_height)        # :855
        if new_size is not None:                                  # :856
            self.set_size(*new_size)                              # :857
            if new_size != (new_width, new_height):               # :858
                self.adjust_source_rect(                          # :859
                    new_mag, self.zoom_target_ox, self.zoom_target_oy)
            else:
                self.set_magnification(new_mag)                   # :861
            self.window.pack()                                    # :862
        else:                                                     # :863
            self.adjust_source_rect(                              # :864
                new_mag, self.zoom_target_ox, self.zoom_target_oy)

    def zoom_out(self, sx, sy):
        """zoomOut, ImageCanvas.java:922-984 — one rung down, and **three** branches.

        The first is the one a reading skips. `srcRatio` is the *source rectangle*'s
        aspect and `imageRatio` is the image's; they differ by more than 0.05 only when
        a previous zoom left a rectangle the window's shape forced — which is exactly
        the state `Zoom ▸ To Selection` leaves on #43's 96x64 specimen. That branch
        scales the rectangle instead of recentring it, and shrinks the canvas only if
        the result is smaller than what is drawn now.

            if (Math.abs(srcRatio-imageRatio)>0.05) { ... return; }
            if (imageWidth*newMag>dstWidth) { ... shrink srcRect, keep the canvas ... }
            else { ... whole image, smaller canvas, pack() ... }

        `initialMag` is read at `:937` and **never used** — ij1 leaves the local in
        place. Not transcribed, and named rather than silently dropped, because a
        reader diffing this against the source will look for it.

        `setMaxBounds()` is the AWT workaround `zoom_in` names; same standing.
        """
        if self.magnification <= ZOOM_LEVELS[0]:                  # :923-924
            return
        self._read_zoom_target(sx, sy)                            # :925-932
        old_mag = self.magnification                              # :933
        new_mag = lower_zoom(self.magnification)                  # :934
        src_x, src_y, src_w, src_h = self.src_rect
        src_ratio = src_w / src_h                                 # :935
        image_ratio = self.image_width / self.image_height        # :936
        if abs(src_ratio - image_ratio) > 0.05:                   # :938
            scale = old_mag / new_mag                             # :939
            new_src_w = java_round(src_w * scale)                # :940
            new_src_h = java_round(src_h * scale)                # :941
            new_src_w = min(new_src_w, self.image_width)          # :942
            new_src_h = min(new_src_h, self.image_height)         # :943
            # `int(v / 2)` and not `v // 2`: Java truncates toward zero and `//` floors,
            # and this is the one division in the ladder whose numerator can go negative
            # — `scale` is above 1 for every rung, so `new_src_w >= src_w` today and the
            # two agree, which is exactly the state in which the wrong one is invisible.
            new_src_x = src_x - int((new_src_w - src_w) / 2)      # :944
            new_src_y = src_y - int((new_src_h - src_h) / 2)      # :945
            if new_src_x + new_src_w > self.image_width:          # :946
                new_src_x = self.image_width - new_src_w
            if new_src_y + new_src_h > self.image_height:         # :947
                new_src_y = self.image_height - new_src_h
            new_src_x = max(new_src_x, 0)                         # :948
            new_src_y = max(new_src_y, 0)                         # :949
            self.src_rect = [new_src_x, new_src_y,                # :950
                             new_src_w, new_src_h]
            new_dst_w = int(new_src_w * new_mag)                  # :952
            new_dst_h = int(new_src_h * new_mag)                  # :953
            self.set_magnification(new_mag)                       # :954
            if new_dst_w < self.dst_width or new_dst_h < self.dst_height:  # :957
                self.set_size(new_dst_w, new_dst_h)               # :958
                self.window.pack()                                # :959
            return                                                # :962
        if self.image_width * new_mag > self.dst_width:           # :964
            w = java_round(self.dst_width / new_mag)             # :965
            if w * new_mag < self.dst_width:                      # :966
                w += 1
            h = java_round(self.dst_height / new_mag)            # :967
            if h * new_mag < self.dst_height:                     # :968
                h += 1
            x = self.zoom_target_ox - w // 2                      # :969
            y = self.zoom_target_oy - h // 2
            x = max(x, 0)                                         # :970-971
            y = max(y, 0)
            if x + w > self.image_width:                          # :972
                x = self.image_width - w
            if y + h > self.image_height:                         # :973
                y = self.image_height - h
            self.src_rect = [x, y, w, h]                          # :974
            self.set_magnification(new_mag)                       # :975
        else:                                                     # :976
            self.src_rect = [0, 0, self.image_width,              # :977
                             self.image_height]
            self.set_size(int(self.image_width * new_mag),        # :978
                          int(self.image_height * new_mag))
            self.set_magnification(new_mag)                       # :979
            self.window.pack()                                    # :980

    def unzoom(self):
        """unzoom, ImageCanvas.java:990-1003 — `Image ▸ Zoom ▸ Original Scale`.

            double imag = imp.getWindow().getInitialMagnification();
            if (magnification==imag) return;
            srcRect = new Rectangle(0, 0, imageWidth, imageHeight);
            setSize((int)(imageWidth*imag), (int)(imageHeight*imag));
            setMagnification(imag);
            win.pack();

        **The early return is why the row moved nothing in #43's reference.** Both
        specimens were recorded at `mag=1` and both opened at 1, so `Original Scale`
        found itself already there. That is an *inert cell with a control*, which is
        ADR 0014's fifteenth caution answered rather than triggered: the precondition
        prints `mag=1`, so nothing-moved is a reading and not a gap.
        """
        imag = self.window.initial_magnification()                # :992
        if self.magnification == imag:                            # :993-994
            return
        self.src_rect = [0, 0, self.image_width, self.image_height]  # :995
        self.set_size(int(self.image_width * imag),               # :997
                      int(self.image_height * imag))
        self.set_magnification(imag)                              # :998
        self.window.pack()                                        # :1000

    def zoom_100_percent(self):
        """zoom100Percent, ImageCanvas.java:1006-1030 — `Image ▸ Zoom ▸ View 100%`.

            if (magnification==1.0) return;
            double imag = imp.getWindow().getInitialMagnification();
            if (magnification!=imag) unzoom();
            if (magnification==1.0) return;
            if (magnification<1.0) { while (magnification<1.0) zoomIn(imageWidth/2, imageHeight/2); }
            else if (magnification>1.0) { while (magnification>1.0) zoomOut(imageWidth/2, imageHeight/2); }
            else return;
            int x=xMouse, y=yMouse;
            if (mouseExited) { x = imageWidth/2; y = imageHeight/2; }
            adjustSourceRect(1.0, screenX(x), screenY(y));

        **The last line passes screen coordinates where the method wants image ones.**
        `adjustSourceRect(double, int, int)` centres on *offscreen* coordinates — its
        own javadoc at `:870` says so — and `:1026-1028` computes `screenX(x)`,
        `screenY(y)` and hands those over. Transcribed as written, because a
        transcription that quietly passed `x, y` would be a different program: with the
        pointer off the canvas the target becomes `screenX(imageWidth/2)`, which at any
        magnification above 1 is a *larger* number than the image coordinate and gets
        clamped by `adjust_source_rect` to the right or bottom edge.

        **And the loops feed `zoomIn`/`zoomOut` image dimensions as screen points**
        (`:1016`, `:1019`), which `_read_zoom_target` reads through `offScreenX`. Same
        shape, same treatment.

        Reachable only from this row: nothing else in ij1 calls it.
        """
        if self.magnification == 1.0:                             # :1007-1008
            return
        imag = self.window.initial_magnification()                # :1009
        if self.magnification != imag:                            # :1010-1011
            self.unzoom()
        if self.magnification == 1.0:                             # :1012-1013
            return
        if self.magnification < 1.0:                              # :1014
            while self.magnification < 1.0:                       # :1015-1016
                self.zoom_in(self.image_width // 2, self.image_height // 2)
        elif self.magnification > 1.0:                            # :1017
            while self.magnification > 1.0:                       # :1018-1019
                self.zoom_out(self.image_width // 2, self.image_height // 2)
        else:                                                     # :1020-1021
            return
        x, y = self.x_mouse, self.y_mouse                         # :1022
        if self.mouse_exited:                                     # :1023
            x = self.image_width // 2                             # :1024-1025
            y = self.image_height // 2
        self.adjust_source_rect(1.0, self.screen_x(x),            # :1026-1028
                                self.screen_y(y))

    def fit_to_window(self):
        """fitToWindow, ImageCanvas.java:773-789 — `Image ▸ Zoom ▸ Scale to Fit`'s work.

            Rectangle bounds = win.getBounds();
            Insets insets = win.getInsets(false); // do not include small window padding
            int sliderHeight = win.getSliderHeight();
            double xmag = (double)(bounds.width -(insets.left+insets.right+HGAP*2))/srcRect.width;
            double ymag = (double)(bounds.height-(VGAP*2+insets.top+insets.bottom+sliderHeight))/srcRect.height;
            setMagnification(Math.min(xmag, ymag));
            int width=(int)(imageWidth*magnification), height=(int)(imageHeight*magnification);
            if (width==dstWidth && height==dstHeight) return;
            srcRect=new Rectangle(0,0,imageWidth, imageHeight);
            setSize(width, height);

        **`getInsets(false)`, and that is the only caller in ij1 that passes false.**
        The small-image margins are excluded, so an image narrower than `MIN_WIDTH`
        scales into the padding rather than around it — which is why the window
        protocol has `insets()` *and* `bare_insets()` rather than one method with a
        flag: two call sites, two answers, and conflating them silently mis-scales
        every image under 128 px.

        `getParent().doLayout()` (`:788`) is the widget's and belongs to the caller.
        """
        from pyfiji.ij1.image_window import HGAP, VGAP   # see `can_enlarge`

        win = self.window
        if win is None:                                           # :774-775
            return
        _bx, _by, bw, bh = win.bounds()                           # :776
        top, left, bottom, right = win.bare_insets()              # :777
        slider = win.get_slider_height()                              # :778
        xmag = (bw - (left + right + 2 * HGAP)) / self.src_rect[2]      # :779
        ymag = (bh - (2 * VGAP + top + bottom + slider)) / self.src_rect[3]  # :780
        self.set_magnification(min(xmag, ymag))                   # :781
        width = int(self.image_width * self.magnification)        # :782
        height = int(self.image_height * self.magnification)      # :783
        if width == self.dst_width and height == self.dst_height:  # :784-785
            return
        self.src_rect = [0, 0, self.image_width, self.image_height]  # :786
        self.set_size(width, height)                              # :787


def java_round(x):
    """`Math.round(double)` — `floor(x + 0.5)`, and **not** Python's `round`.

    `round` is banker's rounding, so `round(0.5)` is 0 where Java's is 1, and
    `zoom_out`'s `:940` scales a source rectangle by a ratio that lands on a half
    whenever the two rungs are a factor of two apart — which is most of the ladder.
    The same trap `off_screen_x2` above names, in the one other place it can bite.
    """
    return int(np.floor(x + 0.5))


# --------------------------------------------------------------------------
# The right-click popup's trigger — ImageCanvas.java:1127-1131 (#72)
# --------------------------------------------------------------------------


def raises_popup_menu(tool_id, button3, popup_trigger=False, macintosh=False):
    """`mousePressed`'s popup test, `ImageCanvas.java:1128`, as a predicate.

        if (toolID!=Toolbar.MAGNIFIER && (e.isPopupTrigger()
                ||(!IJ.isMacintosh()&&(flags&Event.META_MASK)!=0))) {
            handlePopupMenu(e);
            return;
        }

    **On Windows it is the second clause that fires, and that is why the argument is
    spelled `button3` rather than `popup_trigger`.** `Event.META_MASK` is `4`, and so is
    `InputEvent.BUTTON3_MASK`: the two names are the same bit, which is how a *right
    button* satisfies a test that reads as a modifier key. `isPopupTrigger()` is the
    portable spelling and the JDK sets it on Windows for the **release** event only
    (`awt_Component.cpp` fires `WM_RBUTTONUP` with it), so a handler in `mousePressed`
    would never see it — the popup a teammate gets comes from the mask. Both arms are kept
    because ij1 keeps both, and `popup_trigger` defaults false because nothing on this
    platform sets it here.

    **The magnifier is excluded and nothing else is.** With the magnifier selected a right
    click zooms *out* instead (`:1145`'s `zoomOut` arm), so the tool that has its own use
    for button 3 is the one tool with no popup. `tool_id` is `Toolbar.getToolId()`'s
    answer, which is not the strip index — see `toolbar.tool_id`.

    `macintosh` is `IJ.isMacintosh()`, false on ADR 0001's target; there the mask arm is
    suppressed because a Mac right-click sets `META_MASK` for the Command key too.

    **What this predicate is not:** the *other* door into `handlePopupMenu`, which is the
    long press — `mousePressed`'s own tail schedules it, and `long_click_outcome` below is
    its rule (#104). This one is about the gesture that opens a popup *now*; that one is
    about a timer that fires 1000 ms later.

    **A correction while #104 was building the other door.** This paragraph used to say
    *"`mouseReleased` (`:1231-1270`) starts a `java.util.Timer` on press"* — a sentence at
    odds with itself, and the method is wrong. The timer is scheduled at the end of
    **`mousePressed`** (`:1243-1269`), which is why it can capture `roi1` and `cursorLoc`
    as of the press at all; `mouseReleased` is where it is *cancelled* (`:1600-1602`), and
    that cancel is what makes it a *long* click rather than one that always fires.
    """
    if tool_id == toolbar.MAGNIFIER:
        return False
    return popup_trigger or (not macintosh and button3)


# --------------------------------------------------------------------------
# The second popup — ImageCanvas.java:1801-1826 (#104)
# --------------------------------------------------------------------------
#: `addRoiPopupMenu`'s eight `addPopupItem(label, command, roiPopupMenu, ij)` calls
#: (`:1807-1814`), in ij1's order, as `(label, action command)`. `None` is the literal
#: `null` ij1 passes, which `addPopupItem` reads as *"leave the action command alone"* —
#: and AWT then answers `getActionCommand()` with the label. So five of these rows send
#: their label and three send something else, which is what the measurement's `action`
#: column records for all eight at once.
#:
#: **The trailing space on `ROI Properties... ` and on its command `Properties... ` is
#: load-bearing rather than a typo.** `Edit ▸ Selection ▸ Properties... ` carries the
#: space and `Image ▸ Properties...` does not, so the space is the only thing that picks
#: the *selection* properties dialog out of the two — a trimmed transcription here would
#: quietly open the wrong one. Same shape as the fifteen pairs
#: `tests/test_menus.py::test_the_38_trailing_spaces_survive_and_two_labels_carry_two`
#: pins on the menu bar, arriving on a surface that has no props line to blame.
#:
#: **No row here is new work.** Every one of the eight commands is already on the menu
#: bar at a path of its own (`docs/wayfinder/roi-popup.tsv`'s `at_path`), so the eight are
#: eight *leaves* and zero commands: a second door onto rows the tree already has. Which
#: is what makes the surface cheap to finish and what settled the Destination's count.
#:
#: **And none of them is dead.** The `<popup>` surface has a row naming a command Fiji has
#: nowhere (`Duplicate Image...`, ij1 renamed it and never edited `IJ_Props.txt`); the
#: measurement's `entry` column is non-`NONE` on all eight of these.
ROI_POPUP_ROWS = (
    ("ROI Properties... ", "Properties... "),
    ("Roi Defaults...", None),
    ("Add to Overlay", "Add Selection..."),
    ("Add to ROI Manager", "Add to Manager"),
    ("Duplicate...", None),
    ("Fit Spline", None),
    ("Create Mask", None),
    ("Measure", None),
)


def roi_popup_menu():
    """`ImageCanvas.addRoiPopupMenu`, `ImageCanvas.java:1801-1816`.

        void addRoiPopupMenu() {
            ImageJ ij = IJ.getInstance();
            if (ij==null) return;
            roiPopupMenu = new PopupMenu();
            GUI.scalePopupMenu(roiPopupMenu);
            addPopupItem("ROI Properties... ", "Properties... ", roiPopupMenu, ij);
            ...
            add(roiPopupMenu);
        }

    **A new `PopupMenu` per canvas, and that is the finding this surface turns on.**
    `Menus.popup` is one static object every canvas shows in turn (#72); this one is an
    instance field built lazily behind `if (roiPopupMenu==null)` at the call site
    (`:1322-1323`), so a program with three image windows has three of them. Which means
    `item.getParent()==Menus.getPopupMenu()` — `ImageJ.actionPerformed`'s test for
    *"should this command act on the canvas's image"* (`ImageJ.java:369`) — is **false**
    for every row here, so `imp` stays null and the eight rows act on the **front** image
    rather than on the canvas that was right-clicked.

    That was a source deduction until #104 measured it with a control: an
    `ij.CommandListener` reads `WindowManager.getCurrentImage()` from inside
    `Executer.run`, on the thread `new Executer(cmd, imp)` put `imp` on, and returns null
    so nothing runs. The ROI popup's `Measure` reported the front image; the *image*
    popup's `Rename...`, re-parented to the same canvas exactly as `handlePopupMenu` does,
    reported the canvas's. Same canvas, same dispatch, same thread — only the popup
    differs. `docs/wayfinder/roi-popup-witness.tsv`.

    It reads like an oversight in ij1 rather than a decision, and PyFiji reproduces
    whichever it is (ADR 0001). Note it is nearly unobservable by hand: clicking a canvas
    activates its window, which makes that image the front one, so the two answers
    coincide for everything but a scripted or focus-follows-mouse click.

    `GUI.scalePopupMenu` (`GUI.java:201-218`) is **not** transcribed as a call: on this
    install `Menus.getFontSize()` is 15, so it sets `Menus.getFont(false)` — the same font
    `getCachedFont()` gives the image popup (`Menus.java:1195`), reached by a different
    route. One font for both popups, and `ui/` applies it where it applies the image
    popup's, so a call here would set a field nothing on this side reads.
    """
    popup = menus.PopupMenu("")                                      # :1805
    for label, command in ROI_POPUP_ROWS:                            # :1807-1814
        popup.add(_popup_item(label, command))
    return popup


def _popup_item(label, command):
    """`ImageCanvas.addPopupItem`, `:1818-1824`.

        MenuItem mi=new MenuItem(label);
        if (command!=null) mi.setActionCommand(command);
        mi.addActionListener(ij);
        pm.add(mi);

    The listener is `ij` on all eight — never `MacroInstaller` — which is what puts every
    row on `ImageJ.actionPerformed`'s path and not on the macro runner's. #72 needed
    `menus.MenuItem.listener` to tell the image popup's two builders apart; this surface
    is a third builder that agrees with the first.
    """
    return menus.MenuItem(label, action_command=command,
                          listener=menus.LISTENER_IMAGEJ)


def popup_item_command(item):
    """`java.awt.MenuItem.getActionCommand()` — what a click on this row *sends*.

    AWT's own fallback: *"if the action command is `null`, the label becomes the action
    command"*. So this is one line, and it is the line that makes five of the eight rows
    send their label without anything having set it.

    Here rather than on `menus.MenuItem` because it is AWT's rule and not ij1's, and
    because the one other place that needs it — `ui/main_window._add_row`, via
    `QAction.setData` — already spells it out for the bar.
    """
    return item.label if item.action_command is None else item.action_command


# --------------------------------------------------------------------------
# Which popup a right click gets — ImageCanvas.handlePopupMenu, :1304-1334
# --------------------------------------------------------------------------
#: The four outcomes, as values rather than as a boolean pair, because two of them are
#: *"no popup"* for different reasons and one of those two has work to do.
BRUSH_TOOL = "brush tool"
FINALISE_POLYGON = "finalise polygon"
ROI_POPUP = "roi popup"
IMAGE_POPUP = "image popup"


def popup_for(selection, ox, oy, tool_id, brush_size=0, alt=False, shift=False):
    """`handlePopupMenu`'s body as a verdict, `ImageCanvas.java:1304-1334`.

        Roi roi = imp.getRoi();
        if (roi!=null && roi.getType()==Roi.COMPOSITE && Toolbar.getToolId()==Toolbar.OVAL
                && Toolbar.getBrushSize()>0)
            return;                                             // selection brush tool
        if (roi!=null && (roi.getType()==Roi.POLYGON || roi.getType()==Roi.POLYLINE
                || roi.getType()==Roi.ANGLE) && roi.getState()==roi.CONSTRUCTING) {
            roi.handleMouseUp(sx, sy);   roi.handleMouseUp(sx, sy);
            return;                                             // finalize the polygon
        }
        if (roi!=null && !(e.isAltDown()||e.isShiftDown())) {    // show ROI popup?
            if (roi.contains(ox,oy)) { ... roiPopupMenu.show(this, sx, sy); return; }
        }
        PopupMenu popup = Menus.getPopupMenu();
        if (popup!=null) { add(popup); popup.show(this, sx, sy); }

    `ox`/`oy` are **image** coordinates — `offScreenX/Y` of the click (`:1307-1308`) —
    while the popup is shown at the *screen* point. Two coordinate spaces in one method,
    and mixing them would put the popup in the right place for the wrong click.

    **Why four verdicts and not a nullable popup.** The first arm returns with nothing at
    all; the second returns having *finalised* the selection with two `handleMouseUp`
    calls, which is work the caller must do; and the last two are different popups. A
    function returning `popup or None` would collapse the two returns into one answer and
    lose the only arm that has a side effect.

    **`selection` is the whole `Roi` rather than its four numbers**, so `contains` is the
    transcription that already exists and the two type/state reads are the fields ij1
    reads. `alt`/`shift` come from the event; `tool_id` and `brush_size` are
    `Toolbar.getToolId()` and `Toolbar.getBrushSize()`, both measured
    (`docs/wayfinder/roi-popup-env.tsv`: the oval tool is 1 and the brush is 0 until its
    own option turns it on).

    NOT TRANSCRIBED, and each for its own reason:

      * `if (disablePopupMenu) return;` (`:1305`), an instance field whose **only writer
        in all of ij1** is `Functions.java:4717`'s `setOption("DisablePopupMenu", …)`
        macro function — measured `false`, and a field PyFiji could never set is a guard
        that cannot change an answer (`CONTEXT.md`'s twelfth caution).
      * `if (IJ.debugMode) IJ.log(...)` (`:1306`), a log line.
      * `if (IJ.isMacOSX()) IJ.wait(10)` twice, a platform workaround for a toolkit this
        project does not target.

    **What the wiring can and cannot reach.** `ui/canvas.py` builds its selection from a
    finished rectangle drag, so it can supply `ROI_POPUP` and `IMAGE_POPUP` and the
    modifiers, and it cannot supply a `COMPOSITE` roi, a brush size or a `CONSTRUCTING`
    polygon — there is no tool for any of the three. Those two arms are reachable through
    this function's own parameters, which is why they are transcribed and asserted here
    rather than named as absences: the rule is complete, the *doorway* to two of its arms
    is what is missing, and that is a tool ticket rather than a rule one.
    """
    if (selection is not None and selection.type == roi.COMPOSITE
            and tool_id == toolbar.OVAL and brush_size > 0):          # :1315-1316
        return BRUSH_TOOL
    if (selection is not None
            and selection.type in (roi.POLYGON, roi.POLYLINE, roi.ANGLE)
            and selection.state == roi.CONSTRUCTING):                 # :1317-1318
        return FINALISE_POLYGON
    if selection is not None and not (alt or shift):                  # :1320
        if selection.contains(ox, oy):                                # :1321
            return ROI_POPUP
    return IMAGE_POPUP                                                # :1329-1334


# --------------------------------------------------------------------------
# The other door: the long press — ImageCanvas.java:1243-1269 (#104)
# --------------------------------------------------------------------------
#: `private static int longClickDelay = 1000; //ms` (`:91`), measured off the running
#: instance rather than read, because `ImageCanvas.setLongClickDelay` is public and Fiji
#: could have moved it. It has not: 1000.
#:
#: `setLongClickDelay(0)` disables the whole thing (`:1243`'s `if (longClickDelay>0)`),
#: and its only callers in ij1 are macro functions — so the *zero* case is ij1's own
#: opt-out and not a state this side can enter.
LONG_CLICK_DELAY_MS = 1000


def long_click_outcome(before, after, cursor_moved, tool_id):
    """`mousePressed`'s `TimerTask`, `ImageCanvas.java:1247-1269` — the fourth way into
    `handlePopupMenu` and the only one that is not a gesture with a button in it.

        Roi roi2 = imp.getRoi();
        int size2 = roi2!=null?roi2.size():0;
        Rectangle r2 = roi2!=null?roi2.getBounds():null;
        boolean empty = r2!=null&&r2.width==0&&r2.height==0;
        int state = roi2!=null?roi2.getState():-1;
        boolean unchanged = state!=Roi.MOVING_HANDLE && r1!=null && r2!=null
            && r2.x==r1.x && r2.y==r1.y && r2.width==r1.width && r2.height==r1.height
            && size2==size1 && !(size2>1&&state==Roi.CONSTRUCTING);
        boolean cursorMoved = !getCursorLoc().equals(cursorLoc);
        if ((roi1==null && (size2<=1||empty)) || unchanged) {
            if (roi1==null) imp.deleteRoi();
            if (!cursorMoved && Toolbar.getToolId()!=Toolbar.HAND)
                handlePopupMenu(e);
        }

    Returns `(delete_selection, raise_popup)` — **two answers, decided by two different
    tests**, which is the part a single boolean would lose: a press that made a stray
    degenerate ROI tidies it away whether or not the cursor moved, and only the popup
    depends on the cursor and the tool.

    `before` and `after` are the selection at the press and at the moment the timer
    fires, either of them `None`. ij1 needs `r1` and `size1` as *copies* taken at the
    press because its `Roi` mutates in place; PyFiji's is a value object (ADR 0007), so
    `before` **is** the snapshot and no copying step exists to get wrong.

    `cursor_moved` is `!getCursorLoc().equals(cursorLoc)`, and `getCursorLoc` returns
    **image** coordinates (`:595-597`) — so a mouse that wandered inside one image pixel
    has not moved for this purpose. That is the caller's comparison because `xMouse`
    /`yMouse` are the canvas's own state.

    Two clauses of `unchanged` look like one and are not. `size2==size1` catches a
    polygon that gained a vertex *outside* the old bounds, where the box moved as well;
    `!(size2>1 && state==CONSTRUCTING)` catches one still being clicked out *inside*
    them, where the box did not. Drop either and a half-finished polygon gets a popup
    over the top of it.

    The **hand** tool is excluded here, where `raises_popup_menu` excludes the
    **magnifier** — two different tools, two different reasons, and neither list is the
    other's. A hand drag that ends where it began is a pan of no distance, not a request
    for a menu.

    NOT TRANSCRIBED: `imp.deleteRoi()`'s own side effects and the two `handleMouseUp`
    calls the popup's second arm makes — this returns *what to do*, and the caller is
    where doing it belongs.
    """
    size_before = before.size() if before is not None else 0
    size_after = after.size() if after is not None else 0
    state = after.state if after is not None else -1                  # :1258
    empty = after is not None and after.width == 0 and after.height == 0
    unchanged = (state != roi.MOVING_HANDLE and before is not None
                 and after is not None
                 and (after.x, after.y, after.width, after.height)
                 == (before.x, before.y, before.width, before.height)
                 and size_after == size_before
                 and not (size_after > 1 and state == roi.CONSTRUCTING))  # :1259-1262
    if not ((before is None and (size_after <= 1 or empty)) or unchanged):  # :1264
        return False, False
    delete = before is None                                           # :1265
    raise_popup = not cursor_moved and tool_id != toolbar.HAND         # :1266
    return delete, raise_popup


# ImageCanvas.java:249-259 — the rendering hints, and note there are three
# cases, not two:
#   mag < 1.0   KEY_RENDERING       = VALUE_RENDER_QUALITY       (smooth)
#   mag > 1.0   KEY_INTERPOLATION   = VALUE_INTERPOLATION_NEAREST_NEIGHBOR
#   mag == 1.0  no hint set at all
# Smoothing while zoomed IN would blur the pixels a microscopist is inspecting,
# which is the opposite of what is wanted; smoothing while zoomed OUT is what
# stops a 2048^2 image aliasing into noise.
SMOOTH_BELOW_1X = True
NEAREST_ABOVE_1X = True
