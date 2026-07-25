"""TRANSCRIPTION — ij/gui/Toolbar.java, the tool strip under the menu bar.

The most-looked-at widget in ij1 and the one with the most ways to be subtly
wrong: asymmetric bevels, a dead gap in the middle of the strip, and twelve icons
defined as literal pen strokes.

Citations here were re-verified against the pinned commit while absorbing this
module out of the bake-off prototype; two had drifted and are corrected
(fill3DRect is 311-325, not 326-338; the geometry block is 60-65, not 57-65).
"""

from pyfiji.ij1.imagej import BACKGROUND
from pyfiji.ij1.roi import ROI_COLOR
from pyfiji.painter import Painter

# --------------------------------------------------------------------------
# Colours — Toolbar.java:121-126
# --------------------------------------------------------------------------
# All six are explicit literals in the source. `brighter` really is
# gray.brighter(), and 228/0.7 overflows, so it saturates to pure white; ij1
# hard-codes the result. `darker` is a literal (180,180,180) and is NOT
# gray.darker(). Java's brighter()/darker() are not portable arithmetic, so
# nothing here should ever be recomputed from TB_GRAY.
TB_GRAY = (228, 228, 228)          # raised face
TB_BRIGHTER = (255, 255, 255)      # raised top/left bevel, pressed bottom/right
TB_DARKER = (180, 180, 180)        # pressed face
TB_EVEN_DARKER = (110, 110, 110)   # raised bottom/right bevel, pressed top/left
TB_TRIANGLE = (150, 0, 0)          # "has more modes" marker
TB_TOOL = (0, 25, 45)              # icon strokes

# --------------------------------------------------------------------------
# Geometry — Toolbar.java:60-65
# --------------------------------------------------------------------------
NUM_BUTTONS = 21
BUTTON_WIDTH = 30
BUTTON_HEIGHT = 31
GAP_SIZE = 9                       # never scaled; irrelevant at gui.scale 1.0
OFFSET = 7
GAP_INDEX = 12                     # dead space, x 360-368 (Toolbar.java:1084)

# Toolbar.java:163 — buttonWidth*NUM_BUTTONS - (buttonWidth-gapSize)
TOOLBAR_W = BUTTON_WIDTH * NUM_BUTTONS - (BUTTON_WIDTH - GAP_SIZE)   # 609
TOOLBAR_H = BUTTON_HEIGHT                                            # 31

# Toolbar.java:144 — icons[getNumTools()-1] = "C900T0d18>T6d18>"
#
# Decoded through the 'T' handler at Toolbar.java:563-568, where each v() reads one
# base-16 digit:
#     x2 = x + v() - 2;  y2 = y + v();  size = v()*10 + v() + 1;  char = next
#   T 0 d 1 8 >  ->  x-2, y+13, size 1*10+8+1 = 19, '>'
#   T 6 d 1 8 >  ->  x+4, y+13, size 19,             '>'
# So ">>" is two separate glyphs at 19 px, not one two-character string, and it is
# much larger than the surrounding chrome.
MORE_TOOLS_INDEX = NUM_BUTTONS - 1     # 20
MORE_TOOLS_COLOR = (144, 0, 0)         # C900 -> (9,0,0)*16
MORE_TOOLS_FONT_SIZE = 19
MORE_TOOLS_GLYPHS = ((-2, 13), (4, 13))

TOOL_NAMES = ["Rectangle", "Oval", "Polygon", "Freehand", "Line", "Angle",
              "Point", "Wand", "Text", "Magnifier", "Hand", "Dropper"]

# Toolbar.showMessage, Toolbar.java:614-697 — verbatim, including the "alt or
# long click" hints that no longer match any Alt check in 1.54u.
TOOL_STATUS = [
    "*Rectangle*, rounded rect or rotated rect (alt or long click to switch)",
    "*Oval*, elliptical or brush selections (alt or long click to switch)",
    "Polygon selections",
    "Freehand selections",
    "*Straight*, segmented or freehand lines, or arrows (alt or long click to switch)",
    "Angle tool",
    "*Point* or multi-point (alt or long click to switch; double click to configure)",
    "Wand (tracing) tool",
    "Text tool (double click to configure)",
    "Magnifying glass (or use \"+\" and \"-\" keys)",
    "Scrolling tool (or hold down space bar and drag)",
    "Set foreground and background colors / Color Picker (double click)",
]

# --------------------------------------------------------------------------
# Tool icons — Toolbar.drawButton's switch, Toolbar.java:355-475
# --------------------------------------------------------------------------
# The op vocabulary mirrors ij1's own drawing helpers (Toolbar.java:478-492 and
# 699-733) so the transcription stays checkable line against line:
#
#   ('OFF', dx, dy)               xOffset/yOffset, relative to the icon origin
#   ('M', x, y) ('D', x, y)       pen move / line-to, offset-relative (m()/d())
#   ('PL', *pts)                  polyline(), offset-relative
#   ('PG', *pts)                  polygon(), offset-relative
#   ('DOT', x, y)                 dot()      -> fillRect(x, y, 1, 1)
#   ('DDOT', x, y)                drawDot()  -> fillRect(x, y, 2, 2)
#   ('RECT'|'OVAL', x, y, w, h)   origin-relative; spans w+1 px like java.awt
#   ('FILL', x, y, w, h)          fillRect, origin-relative
#   ('TRI', x, y)                 drawTriangle() (Toolbar.java:478-482)
#   ('C', rgb | None | 'FG')      setColor; None = background, 'FG' = foreground
TOOL_ICONS = {
    0: [("OFF", 0, 0), ("RECT", -1, 1, 17, 13), ("TRI", 16, 16)],
    1: [("OFF", 0, 0), ("OVAL", 0, 1, 17, 13), ("TRI", 16, 16)],
    2: [("OFF", 1, 2), ("PL", 4, 0, 15, 0, 15, 1, 11, 5, 11, 6, 14, 11, 14, 12,
                        0, 12, 0, 4, 4, 0)],
    3: [("OFF", 0, 3), ("PL", 2, 0, 5, 0, 7, 3, 10, 3, 12, 0, 15, 0, 17, 2, 17, 5,
                        16, 8, 13, 10, 11, 11, 6, 11, 4, 10, 1, 8, 0, 6, 0, 2, 2, 0)],
    4: [("OFF", -1, -1), ("M", 1, 17), ("D", 18, 0), ("DDOT", 0, 16),
        ("DDOT", 17, 0), ("OFF", 0, 0), ("TRI", 16, 16)],
    5: [("OFF", 0, 3), ("M", 0, 11), ("D", 13, -1), ("M", 0, 11), ("D", 16, 11),
        ("M", 10, 11), ("D", 10, 8), ("M", 9, 7), ("D", 9, 6), ("DOT", 8, 5),
        ("DDOT", 13, -2), ("DDOT", 16, 10)],
    # POINT and WAND switch to Roi.getColor() mid-icon — ij1's own dependency
    # (Toolbar.java:417 and :428), which is why this module imports ROI_COLOR
    # rather than defining a yellow of its own.
    6: [("OFF", 0, 0), ("M", 1, 8), ("D", 6, 8), ("D", 6, 6), ("D", 10, 6),
        ("D", 10, 10), ("D", 6, 10), ("D", 6, 9), ("M", 8, 1), ("D", 8, 5),
        ("M", 11, 8), ("D", 15, 8), ("M", 8, 11), ("D", 8, 15), ("M", 8, 8),
        ("D", 8, 8), ("C", ROI_COLOR), ("M", 7, 7), ("D", 9, 7), ("M", 7, 8),
        ("D", 9, 8), ("M", 7, 9), ("D", 9, 9), ("C", TB_TOOL), ("TRI", 16, 16)],
    7: [("OFF", 2, 1), ("DOT", 4, 0), ("M", 2, 0), ("D", 3, 1), ("D", 4, 2),
        ("M", 0, 0), ("D", 1, 1), ("M", 0, 2), ("D", 1, 3), ("D", 2, 4),
        ("DOT", 0, 4), ("M", 3, 3), ("D", 15, 15), ("C", ROI_COLOR),
        ("M", 1, 2), ("D", 3, 2), ("M", 2, 1), ("D", 2, 3), ("C", TB_TOOL)],
    8: [("OFF", 0, 0), ("M", 1, 16), ("D", 9, 0), ("D", 16, 16), ("M", 0, 16),
        ("D", 2, 16), ("M", 15, 16), ("D", 17, 16), ("M", 4, 10), ("D", 13, 10)],
    9: [("OFF", 0, 0), ("OVAL", 3, 0, 13, 13), ("M", 5, 12), ("D", -1, 18),
        ("TRI", 15, 17)],
    10: [("OFF", 0, 0), ("PL", 5, 17, 5, 16, 0, 11, 0, 8, 1, 8, 5, 11, 5, 2, 8, 2,
                         8, 8, 8, 0, 11, 0, 11, 8, 11, 1, 14, 1, 14, 9, 14, 3,
                         17, 3, 17, 12, 16, 13, 16, 17)],
    # DROPPER: the fg/bg swatch is drawn first, in absolute icon coordinates,
    # then the dropper glyph over it. Draw order matters.
    11: [("C", None), ("FILL", 2, 3, 15, 16),
         ("C", None), ("RECT", 0, 2, 13, 13),
         ("C", "FG"), ("FILL", 0, 2, 13, 13),
         ("C", TB_TOOL), ("OFF", 3, -4),
         ("M", 12, 2), ("D", 14, 2), ("M", 11, 3), ("D", 15, 3),
         ("M", 11, 4), ("D", 15, 4), ("M", 8, 5), ("D", 15, 5),
         ("M", 9, 6), ("D", 14, 6), ("PL", 10, 7, 12, 7, 12, 9),
         ("PL", 9, 6, 2, 13, 2, 15, 4, 15, 11, 8),
         ("C", TB_GRAY), ("PG", 9, 6, 2, 13, 2, 15, 4, 15, 11, 8),
         ("C", TB_TOOL), ("TRI", 12, 21)],
}


# --------------------------------------------------------------------------
# Hit-testing
# --------------------------------------------------------------------------
def button_x(index):
    """Toolbar.java:336-339 — custom slots shift left by buttonWidth-gapSize.

        int index = toolIndex(tool);
        int x = index*buttonWidth + 1*scale;
        if (tool>=CUSTOM1)
            x -= buttonWidth-gapSize;
    """
    x = index * BUTTON_WIDTH + 1
    if index > GAP_INDEX:
        x -= BUTTON_WIDTH - GAP_SIZE
    return x


def tool_at(x):
    """Which tool sits under screen x, or None inside the 9 px dead gap.

    The gap runs x 360-368: a click there hits no tool at all rather than the
    nearest one, which is easy to miss and easy to get wrong.
    """
    if BUTTON_WIDTH * GAP_INDEX <= x < BUTTON_WIDTH * GAP_INDEX + GAP_SIZE:
        return None
    index = x // BUTTON_WIDTH if x < BUTTON_WIDTH * GAP_INDEX else \
        (x + (BUTTON_WIDTH - GAP_SIZE)) // BUTTON_WIDTH
    return int(index)


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------
def draw_toolbar(p: Painter, current_tool=0, fg=(255, 255, 255), bg=(0, 0, 0)):
    """Paint the whole strip.

    The antialiasing is toggled mid-pass on purpose: bevels crisp, icons
    smoothed. See Painter.set_antialias for why that is what ij1 actually does.

    fg/bg are the foreground and background colours the dropper icon shows. The
    defaults match the team's real install (IJ_Prefs.txt: fcolor=#FFFFFF,
    bcolor=#000000).
    """
    p.set_antialias(False)
    p.set_color(BACKGROUND)
    p.fill_rect(0, 0, TOOLBAR_W, TOOLBAR_H)
    for index in range(NUM_BUTTONS):
        if index == GAP_INDEX:
            continue
        _bevel(p, button_x(index), 1, BUTTON_WIDTH, BUTTON_HEIGHT - 1,
               raised=(index != current_tool))
    p.set_antialias(True)
    for index in range(NUM_BUTTONS):
        if index == GAP_INDEX:
            continue
        ox = (index * BUTTON_WIDTH + OFFSET
              - (BUTTON_WIDTH - GAP_SIZE if index > GAP_INDEX else 0))
        oy = OFFSET
        if index == current_tool:          # Toolbar.java:349 — if (down[tool]) { x++; y++;}
            ox += 1
            oy += 1
        if index == MORE_TOOLS_INDEX:
            p.set_color(MORE_TOOLS_COLOR)
            p.set_font(MORE_TOOLS_FONT_SIZE)
            for dx, dy in MORE_TOOLS_GLYPHS:
                p.draw_string(">", ox + dx, oy + dy)
        elif index in TOOL_ICONS:
            _icon(p, TOOL_ICONS[index], ox, oy, fg, bg)


def _bevel(p: Painter, x, y, w, h, raised):
    """Toolbar.fill3DRect, Toolbar.java:311-325, verbatim:

        g.fillRect(x+1, y+1, width-2, height-2);
        g.setColor(raised ? brighter : evenDarker);
        g.drawLine(x, y, x, y + height - 1);
        g.drawLine(x + 1, y, x + width - 2, y);
        g.setColor(raised ? evenDarker : brighter);
        g.drawLine(x + 1, y + height - 1, x + width - 1, y + height - 1);
        g.drawLine(x + width - 1, y, x + width - 1, y + height - 2);

    Read the four edge lines carefully — they are deliberately asymmetric. Left
    spans the full height; top is inset at both ends; bottom reaches one pixel
    further right than the top does; right stops one short of the bottom. A tidy
    symmetric rectangle is visibly wrong at the corners, and it is the first
    thing to check if the toolbar looks *almost* right.
    """
    p.set_color(TB_GRAY if raised else TB_DARKER)
    p.fill_rect(x + 1, y + 1, w - 2, h - 2)
    p.set_color(TB_BRIGHTER if raised else TB_EVEN_DARKER)
    p.draw_line(x, y, x, y + h - 1)
    p.draw_line(x + 1, y, x + w - 2, y)
    p.set_color(TB_EVEN_DARKER if raised else TB_BRIGHTER)
    p.draw_line(x + 1, y + h - 1, x + w - 1, y + h - 1)
    p.draw_line(x + w - 1, y, x + w - 1, y + h - 2)


def _icon(p: Painter, ops, ix, iy, fg, bg):
    """Walk one icon's op list. Mirrors Toolbar's m()/d() pen state exactly:
    'OFF' resets the offset origin, 'M'/'D' move and draw relative to it, while
    'RECT'/'OVAL'/'FILL' are relative to the icon origin instead."""
    ox, oy = ix, iy
    px = py = 0
    p.set_color(TB_TOOL)
    for op in ops:
        k = op[0]
        if k == "OFF":
            ox, oy = ix + op[1], iy + op[2]
        elif k == "M":
            px, py = ox + op[1], oy + op[2]
        elif k == "D":
            nx, ny = ox + op[1], oy + op[2]
            p.draw_line(px, py, nx, ny)
            px, py = nx, ny
        elif k == "PL":
            p.draw_polyline(_pts(op, ox, oy))
        elif k == "PG":
            p.fill_polygon(_pts(op, ox, oy))
        elif k == "DOT":
            p.fill_rect(ox + op[1], oy + op[2], 1, 1)
        elif k == "DDOT":
            p.fill_rect(ox + op[1], oy + op[2], 2, 2)
        elif k == "RECT":
            p.draw_rect(ix + op[1], iy + op[2], op[3], op[4])
        elif k == "FILL":
            p.fill_rect(ix + op[1], iy + op[2], op[3], op[4])
        elif k == "OVAL":
            p.draw_oval(ix + op[1], iy + op[2], op[3], op[4])
        elif k == "TRI":
            _triangle(p, ox + op[1], oy + op[2])
        elif k == "C":
            c = op[1]
            p.set_color(bg if c is None else fg if c == "FG" else c)


def _pts(op, ox, oy):
    return [(ox + op[1 + 2 * i], oy + op[2 + 2 * i])
            for i in range((len(op) - 1) // 2)]


def _triangle(p: Painter, tx, ty):
    """Toolbar.drawTriangle, Toolbar.java:478-482 — the "this tool has more
    modes" marker: three rows, 5 px then 3 px then 1 px.

        m(0,0); d(4,0); m(1,1); d(3,1); m(2,2); d(2,2);
    """
    p.set_color(TB_TRIANGLE)
    p.draw_line(tx, ty, tx + 4, ty)
    p.draw_line(tx + 1, ty + 1, tx + 3, ty + 1)
    p.draw_line(tx + 2, ty + 2, tx + 2, ty + 2)
