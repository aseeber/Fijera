"""TRANSCRIPTION — ij/gui/ImageCanvas.java.

Sole owner of the image-to-screen mapping: the zoom ladder, the source rectangle,
and the coordinate transforms. Nothing else in ij1 converts between image and
screen coordinates, and nothing else in PyFiji should either.

Every function here is pure. Correctness is asserted in tests/test_image_canvas.py
with no display involved.
"""

import numpy as np

from pyfiji.ij1 import toolbar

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

    **What this predicate is not:** the *third* door into `handlePopupMenu`. `mouseReleased`
    (`:1231-1270`) starts a `java.util.Timer` on press and raises the same popup after
    `longClickDelay` (1000 ms) when the ROI came back unchanged and the cursor never
    moved — a left-button long press. That needs a timer, a before/after ROI comparison
    and `getCursorLoc`, none of which exists here, so it is named rather than half-built.
    """
    if tool_id == toolbar.MAGNIFIER:
        return False
    return popup_trigger or (not macintosh and button3)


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
