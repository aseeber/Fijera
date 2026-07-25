"""TRANSCRIPTION — ij/gui/Roi.java, the selection outline and its handles."""

from pyfiji.painter import Painter

# Roi.java:72 — `protected static Color ROIColor =
#                    Prefs.getColor(Prefs.ROICOLOR, Color.yellow);`
# so yellow is the *default*, read from prefs at startup and settable by the
# user. The team's own install keeps the default (IJ_Prefs.txt: roicolor=#FFFF00),
# which is why hard-coding it here is safe for now — but this is a preference,
# not a constant, and will need to become one when prefs are read.
#
# Static, solid, 1 px. ij1 has NO "marching ants": there is no dash pattern and
# no timer anywhere in Roi's drawing path, so animating the outline would itself
# be the fidelity bug. This is trap #1 in the UI inventory.
ROI_COLOR = (255, 255, 0)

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
