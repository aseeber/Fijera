"""TRANSCRIPTION — ij/gui/Toolbar.java, the tool strip under the menu bar.

The most-looked-at widget in ij1 and the one with the most ways to be subtly
wrong: asymmetric bevels, a dead gap in the middle of the strip, and twelve icons
defined as literal pen strokes.

Citations here were re-verified against the pinned commit while absorbing this
module out of the bake-off prototype; two had drifted and are corrected
(fill3DRect is 311-325, not 326-338; the geometry block is 60-65, not 57-65).
"""

import os

from pyfiji.ij1 import prefs
from pyfiji.ij1 import roi as roi_module
from pyfiji.ij1.imagej import BACKGROUND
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
# This really is an icon *string*, not a special case, and it is drawn the way
# every custom slot is drawn: Toolbar.java:351-354 routes any tool from CUSTOM1
# up through `drawIcon(g, tool, x+1, y+1)`, and the More-Tools slot is
# getNumTools()-1 = 22, well past CUSTOM1 = 15. So it goes through the
# interpreter, at the same +1,+1 as Fiji's six tools.
#
# Hand-decoding it instead cost a pixel in each axis. Through the 'T' handler at
# Toolbar.java:562-570, where each v() reads one base-24 digit (see icon_digit —
# '0'-'9' then 'a'-'n', NOT hex):
#     x2 = x + v() - 2;  y2 = y + v();  size = v()*10 + v() + 1;  char = next
#   T 0 d 1 8 >  ->  x-2, y+13, size 1*10+8+1 = 19, '>'
#   T 6 d 1 8 >  ->  x+4, y+13, size 19,             '>'
# and since x,y are already (origin+1), the glyphs land at origin-1 and origin+5.
# So ">>" is two separate glyphs at 19 px, not one two-character string, and it is
# much larger than the surrounding chrome.
MORE_TOOLS_INDEX = NUM_BUTTONS - 1     # 20
MORE_TOOLS_ICON = "C900T0d18>T6d18>"
MORE_TOOLS_COLOR = (144, 0, 0)         # what C900 decodes to: (9,0,0)*16
MORE_TOOLS_FONT_SIZE = 19              # what 1,8 decodes to: 1*10+8+1

TOOL_NAMES = ["Rectangle", "Oval", "Polygon", "Freehand", "Line", "Angle",
              "Point", "Wand", "Text", "Magnifier", "Hand", "Dropper"]

# --------------------------------------------------------------------------
# Tool ids — `Toolbar.java:24-45`, and they are NOT the strip's indices
# --------------------------------------------------------------------------
# Everything in this module has spoken *index* space until now: `tool_at`,
# `TOOL_ICONS`, `TOOL_STATUS`, `draw_toolbar(current_tool=…)`. That was enough while
# the toolbar only had to be drawn and hovered, and it stops being enough the moment
# something outside the strip asks *which tool is selected* — `Toolbar.getToolId()`
# answers in **id** space, and the two differ for three of the twelve built-ins.
#
# The one that matters first is the magnifier: index 9, id 11. #72 needs it because
# `ImageCanvas.mousePressed` (`:1128`) suppresses the right-click popup for
# `Toolbar.MAGNIFIER` alone.
RECTANGLE, OVAL, POLYGON, FREEROI = 0, 1, 2, 3                  # :24-27
LINE, POLYLINE, FREELINE = 4, 5, 6                              # :28-30
POINT = CROSSHAIR = 7                                           # :31
WAND, TEXT, UNUSED, MAGNIFIER = 8, 9, 10, 11                    # :32-35
HAND, DROPPER, ANGLE, CUSTOM1 = 12, 13, 14, 15                  # :36-39

#: `Toolbar.toolID(int x)`'s switch, `Toolbar.java:1110-1123`, as a table: strip index
#: to tool id. ij1 spells it as a `switch` over `x/buttonWidth` and the inverse,
#: `toolIndex(int tool)` (`:1084-1103`), as a second switch — so the mapping exists twice
#: in ij1 and once here, with `tool_id` and the list's own index serving both directions.
#:
#: **`case 4: return lineType`** is the one arm this table cannot hold: the line slot
#: answers `LINE`, `POLYLINE` or `FREELINE` depending on a mode the slot's own alt-click
#: cycles, and PyFiji has no line mode. `LINE` is the initial value of `Toolbar.lineType`
#: (`:70`) and therefore the honest entry; the other two are named here so a reader knows
#: what is missing rather than finding a wrong id later. Same for `ANGLE` at index 5,
#: which is a plain constant and needs no note, and for `default: return index + 3`
#: (`:1122`) — the custom slots, which `fiji_toolset` fills and nothing yet asks the id of.
_TOOL_IDS = [RECTANGLE, OVAL, POLYGON, FREEROI, LINE, ANGLE,
             POINT, WAND, TEXT, MAGNIFIER, HAND, DROPPER]


def tool_id(index):
    """`Toolbar.toolID`'s answer for a strip index — `Toolbar.java:1106-1124`.

    Takes an index (what `tool_at` returns) and gives ij1's tool id (what
    `Toolbar.getToolId()` returns). Past the twelve built-ins it is ij1's
    `default: return index + 3`, which lands `CUSTOM1 = 15` on index 12 — the first slot
    after the 9 px gap.
    """
    if 0 <= index < len(_TOOL_IDS):
        return _TOOL_IDS[index]
    return index + 3                                            # :1122


#: `Toolbar.toolIndex(int tool)`, `Toolbar.java:1084-1103` — the **other** direction, and
#: ij1 spells it as a second switch rather than inverting the first. It is not quite the
#: inverse of `_TOOL_IDS`: `LINE`, `POLYLINE` and `FREELINE` all answer 4 (one slot, three
#: modes), so the map is many-to-one going this way and `tool_id` can only ever name the
#: one `Toolbar.lineType` starts on.
_TOOL_INDICES = {RECTANGLE: 0, OVAL: 1, POLYGON: 2, FREEROI: 3,    # :1086-1089
                 LINE: 4, POLYLINE: 4, FREELINE: 4,                # :1090-1092
                 POINT: 6, WAND: 7, TEXT: 8, MAGNIFIER: 9,         # :1093-1096
                 HAND: 10, DROPPER: 11, ANGLE: 5, UNUSED: 12}      # :1097-1100


def tool_index(tool):
    """`Toolbar.toolIndex`'s answer for a tool id — `Toolbar.java:1084-1103`.

    The inverse journey to `tool_id`: takes ij1's id (what `Toolbar.POINT` is) and gives
    the strip index everything else in this module speaks (what `button_x` takes).
    `default: return tool - 2` (`:1101`) lands `CUSTOM1 = 15` on index 13, which is the
    first slot after the 9 px gap and the x `drawButton` computes for it (`:336-339`).

    **The two switches are not each other's inverse and that is ij1's**: `toolID` reads an
    *x* it has already subtracted the gap from, so its `default: return index+3` counts
    from a slot numbering this one does not use. The two meet on the fifteen cases they
    both spell out — which includes `POINT` and `WAND`, the only ids anything here passes
    — and part company only on the custom slots, where nothing in PyFiji asks either.
    """
    if tool in _TOOL_INDICES:
        return _TOOL_INDICES[tool]
    return tool - 2                                             # :1101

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
#   ('C', rgb | None | 'FG' | 'ROI')
#                                 setColor; None = background, 'FG' = foreground,
#                                 'ROI' = Roi.getColor() — all three resolved by
#                                 `_icon` at *draw* time, which is what makes
#                                 `repaint_tool` able to show a colour the strip was
#                                 not built with ([#539](https://github.com/aseeber/PyFiji/issues/539))
TOOL_ICONS = {
    0: [("OFF", 0, 0), ("RECT", -1, 1, 17, 13), ("TRI", 16, 16)],
    1: [("OFF", 0, 0), ("OVAL", 0, 1, 17, 13), ("TRI", 16, 16)],
    2: [("OFF", 1, 2), ("PL", 4, 0, 15, 0, 15, 1, 11, 5, 11, 6, 14, 11, 14, 12,
                        0, 12, 0, 4, 4, 0)],
    3: [("OFF", 0, 3), ("PL", 2, 0, 5, 0, 7, 3, 10, 3, 12, 0, 15, 0, 17, 2, 17, 5,
                        16, 8, 13, 10, 11, 11, 6, 11, 4, 10, 1, 8, 0, 6, 0, 2, 2, 0)],
    # No 'OFF' reset before the triangle, and that is not an omission. ij1 sets
    # xOffset/yOffset to (x-1, y-1) for this icon and then calls drawTriangle(16,16)
    # *outside* the if/else (Toolbar.java:392-399), so the triangle inherits the -1
    # and lands at x+15,y+15 — one pixel up and left of every other tool's. An
    # earlier transcription reset the offset here; the error was caught by
    # comparing against Fiji's own pixels, which put this triangle at y=22 where
    # PyFiji drew y=23.
    4: [("OFF", -1, -1), ("M", 1, 17), ("D", 18, 0), ("DDOT", 0, 16),
        ("DDOT", 17, 0), ("TRI", 16, 16)],
    5: [("OFF", 0, 3), ("M", 0, 11), ("D", 13, -1), ("M", 0, 11), ("D", 16, 11),
        ("M", 10, 11), ("D", 10, 8), ("M", 9, 7), ("D", 9, 6), ("DOT", 8, 5),
        ("DDOT", 13, -2), ("DDOT", 16, 10)],
    # POINT and WAND switch to Roi.getColor() mid-icon — ij1's own dependency
    # (Toolbar.java:417 and :428), which is why this module names the ROI colour
    # rather than defining a yellow of its own. **The name is the `'ROI'` sentinel
    # and not the value**: ij1 calls `Roi.getColor()` inside `drawButton`, so an icon
    # built once and repainted later shows whatever the colour is *now*, which is the
    # whole reason `RoiDefaultsDialog.java:50-51` can repaint these two slots and get a
    # different picture. Resolving the value in here instead (`("C", ROI_COLOR)`, which
    # is what #302 found and #539 corrected) binds it at import and makes those two
    # lines of ij1 unhonourable.
    #
    # POINT is the one slot whose icon depends on a *preference*, so both of its forms
    # live further down and this entry is filled in from MULTI_POINT_MODE.
    6: None,
    7: [("OFF", 2, 1), ("DOT", 4, 0), ("M", 2, 0), ("D", 3, 1), ("D", 4, 2),
        ("M", 0, 0), ("D", 1, 1), ("M", 0, 2), ("D", 1, 3), ("D", 2, 4),
        ("DOT", 0, 4), ("M", 3, 3), ("D", 15, 15), ("C", "ROI"),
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
# The Point tool's two icons — Toolbar.java:408-423
# --------------------------------------------------------------------------
# Five of the toolbar's icons depend on tool sub-state, not just on which slot
# they occupy: rectType (3 ways), ovalType (3), arrowMode (2), which of
# LINE/POLYLINE/FREELINE occupies slot 4 (Toolbar.java:296 draws `lineType`), and
# multiPointMode (2). That is 108 combinations of the strip.
#
# Only ONE of them persists. `rectType`, `ovalType` and `lineType` are private
# statics with fixed initialisers (Toolbar.java:106-112) and `arrowMode` is only
# ever assigned at run time, so all four are back at their defaults every launch —
# which is what TOOL_ICONS already draws. `multiPointMode` is different: it is
# `Prefs.multiPointMode`, a bit in `prefs.options`, and MULTI_POINT_MODE is in
# ij1's own `defaultOptions` (Prefs.java:552). So multi-point is what a fresh ij1
# shows, and the team's own file has bit 23 set too. Reproducing the single-point
# icon at startup was a bug against both.
#
# Since #30 that is **read rather than copied**: `prefs.bit` masks the loaded word,
# and it consults the file only for a bit ij1 itself loads. Read at import, which
# is the transcription — `Prefs.multiPointMode` is a static, so ij1 fixes it at
# class load too.
#
# The other four are deliberately not modelled: they cannot be wrong until
# something can switch them, which needs the alt/long-click interaction PyFiji
# does not have yet.
MULTI_POINT_MODE = prefs.bit(prefs.MULTI_POINT_MODE_BIT)   # Prefs.multiPointMode

# `Toolbar.foregroundColor` and `backgroundColor` (Toolbar.java:102-103), which are
# the two colours the dropper icon in slot 19 shows. Static initialisers there and
# module constants here, which is the same timing. Not to be confused with
# `BACKGROUND` above, which is the panel's own grey and not a preference at all.
FOREGROUND_COLOR = prefs.get(prefs.FCOLOR)
BACKGROUND_COLOR = prefs.get(prefs.BCOLOR)

# `Toolbar.backgroundValue` (Toolbar.java:105), `private static double backgroundValue =
# Double.NaN` — **a third colour that is not a colour**, and it is NaN on every session
# PyFiji can start. Its only writer is `setBackgroundValue` (`:997-999`), reached from the
# macro function `setBackgroundColor(r,g,b)`; `Toolbar.setBackgroundColor` puts it back to
# NaN (`:964`). Neither door exists here, so this is a constant where the two above are
# preference reads. `ImageProcessor.setGlobalBackgroundColor` (`:473-479`) is the one
# reader in the tree and `image_processor.global_background_value` is it — declared here
# rather than inlined there because a reader finding the NaN test with no field behind it
# would have to guess whether the field was missing or absent on purpose.
BACKGROUND_VALUE = float("nan")

# `Toolbar.foregroundValue` (Toolbar.java:104), `private static double foregroundValue =
# Double.NaN` — the twin of the field above, declared beside it in ij1 and arriving here
# five tickets later because it had no reader until
# [#426](https://github.com/aseeber/PyFiji/issues/426) built
# `ImageProcessor.setGlobalForegroundColor`. The same three facts hold of it: the only
# writer is `setForegroundValue` (`:982-984`), reached from the macro function
# `setForegroundColor(r,g,b)`; `Toolbar.setForegroundColor` puts it back to NaN (`:941`);
# and PyFiji has neither door, so it is a constant here.
#
# **The asymmetry with `FOREGROUND_COLOR` above is ij1's and is worth the line.** The two
# *colours* default to white and black through `Prefs.getColor` and are therefore a
# preference read; the two *values* are `Double.NaN` literals and are not. So a machine
# whose `IJ_Prefs.txt` names a foreground colour changes what `Edit ▸ Fill` writes, and
# nothing anyone can save changes which of `setGlobalForegroundColor`'s two arms runs.
FOREGROUND_VALUE = float("nan")


def _point_ops(cx, cy):
    """Toolbar.drawPoint, Toolbar.java:488-494, verbatim:

        g.setColor(toolColor);
        m(x-3,y); d(x+3,y);
        m(x,y-3); d(x,y+3);
        g.setColor(Roi.getColor());
        dot(x,y); dot(x-1,y-1);

    The argument is the **centre**, so the cross spans x-3..x+3 — which means
    drawPoint(9,0) reaches three pixels *above* the icon origin. And there are two
    ROI-colour dots, not one. Get either wrong and the whole cluster moves.
    """
    return [("C", TB_TOOL),
            ("M", cx - 3, cy), ("D", cx + 3, cy),
            ("M", cx, cy - 3), ("D", cx, cy + 3),
            ("C", "ROI"), ("DOT", cx, cy), ("DOT", cx - 1, cy - 1)]


# Toolbar.java:411-412 — drawPoint(1,3) (9,0) (15,5) (10,11) (2,13). No colour
# reset before the triangle: drawTriangle sets triangleColor itself.
MULTI_POINT_ICON = (
    [("OFF", 0, 0)]
    + _point_ops(1, 3) + _point_ops(9, 0) + _point_ops(15, 5)
    + _point_ops(10, 11) + _point_ops(2, 13)
    + [("TRI", 16, 16)]
)

# Toolbar.java:414-420 — the single large crosshair with a 3x3 ROI-colour centre.
SINGLE_POINT_ICON = [
    ("OFF", 0, 0), ("M", 1, 8), ("D", 6, 8), ("D", 6, 6), ("D", 10, 6),
    ("D", 10, 10), ("D", 6, 10), ("D", 6, 9), ("M", 8, 1), ("D", 8, 5),
    ("M", 11, 8), ("D", 15, 8), ("M", 8, 11), ("D", 8, 15), ("M", 8, 8),
    ("D", 8, 8), ("C", "ROI"), ("M", 7, 7), ("D", 9, 7), ("M", 7, 8),
    ("D", 9, 8), ("M", 7, 9), ("D", 9, 9), ("C", TB_TOOL), ("TRI", 16, 16),
]

TOOL_ICONS[6] = MULTI_POINT_ICON        # ij1's default, and the team's


def icon_ops(index):
    """The op list for a built-in slot, honouring the one piece of tool state that
    can differ at startup. Returns None for a slot with no built-in icon."""
    if index == 6:
        return MULTI_POINT_ICON if MULTI_POINT_MODE else SINGLE_POINT_ICON
    return TOOL_ICONS.get(index)


# --------------------------------------------------------------------------
# Hit-testing
# --------------------------------------------------------------------------
def macro_tool_status(name):
    """Toolbar.showMessage, Toolbar.java:617-627 — the status text for a *named*
    (custom-slot) tool, which is the tool's own name with its suffix trimmed:

        "Developer Menu Tool"  -> "Developer Menu"     ("Menu Tool" -> "Menu")
        "Abort ... Action Tool" -> "Abort ... Tool"    ("Action Tool" -> "Tool")
        "Pencil Tool"          -> "Pencil Tool"        (neither: kept whole)

    Note the two branches are exclusive and "Action Tool" is tested first.
    """
    if "Action Tool" in name:
        return name.replace("Action Tool", "Tool")
    i = name.find("Menu Tool")
    if i != -1:
        return name[:i + 4]
    return name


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


# --------------------------------------------------------------------------
# Repainting one tool — Toolbar.java:1069-1081
# --------------------------------------------------------------------------
#: `Toolbar.getInstance()`'s far end, installed by `ui/toolbar.Toolbar.__init__` where ij1
#: assigns `instance = this` in its own constructor (`Toolbar.java:142`). The seam shape is
#: `imagej.to_front_listener`'s and the reason is the same: `ij1/` holds no toolkit, so the
#: only thing it can do with a widget is ask the application to repaint part of it.
#:
#: It takes the button's rectangle `(x, y, w, h)` rather than a tool id, because the
#: rectangle is the part of `drawButton` that is arithmetic and the rest is painting.
repaint_listener = None


def get_instance():
    """`Toolbar.getInstance()`, `Toolbar.java:285` — `return instance`, nullable.

    Collapsed into the listener for `imagej.to_front`'s reason: ij1 reaches the singleton
    for a dozen things and `ij1/` reaches it for one. **The null arm is not decorative** —
    ij1's `instance` is null before `new Toolbar()` and under `--headless`, and PyFiji's
    equivalent is a `ij1/` driven by the test suite with no `MainWindow`. `repaintTool`'s
    `if (tb!=null)` (`:1071`) is the guard both need.
    """
    return repaint_listener


def repaint_tool(tool):
    """`Toolbar.repaintTool(int)`, `Toolbar.java:1069-1081`.

        Toolbar tb = getInstance();
        if (tb!=null) {
            Graphics g = tb.getGraphics();
            if (IJ.debugMode) IJ.log("Toolbar.repaintTool: "+tool+" "+g);
            if (g==null) return;
            if (dscale>1.0) tb.setStrokeWidth((Graphics2D)g);
            ((Graphics2D)g).setRenderingHint(KEY_ANTIALIASING, VALUE_ANTIALIAS_ON);
            tb.drawButton(g, tool);
            if (g!=null) g.dispose();
        }

    **ij1 paints here and this asks for a paint, and that is the divergence.** AWT hands
    out a `Graphics` for a live component at any moment, so `repaintTool` draws one button
    immediately and outside the paint cycle; Qt has no such handle — a `QPainter` on a
    widget is only valid inside `paintEvent` — so what crosses the seam is the button's
    rectangle and Qt schedules the repaint. The *pixels* are the same ones either way:
    `drawButton(g, tool)` covers exactly `fill3DRect(x, 1, buttonWidth, buttonHeight-1)`
    plus the icon inside it (`:336-340`), which is this rectangle, and Qt clips
    `ui/toolbar.paintEvent` to the region it was given — so the strip's `draw_toolbar` call
    writes one button's worth of pixels even though it walks all twenty-one slots.

    What is **not** transcribed, and neither is reachable here: `:1073`'s `IJ.debugMode`
    log, and `:1075`'s `dscale>1.0` stroke width, which is `Prefs.getGuiScale()` above 1
    and ADR 0001 pins this port to the 1.0 install `docs/wayfinder/` measured.

    The `tool` argument is an **id** and not a strip index — its two callers outside this
    class are `RoiDefaultsDialog.java:50-51`, which pass `Toolbar.POINT` and `Toolbar.WAND`
    — so it goes through `tool_index` exactly as `drawButton`'s first statement does.
    """
    tb = get_instance()                                         # :1070
    if tb is None:                                              # :1071
        return
    index = tool_index(tool)                                    # :336 (drawButton)
    # `:337-339`'s x, and `fill3DRect(g, x, 1, buttonWidth, buttonHeight-1, ...)` at `:340`
    # is where the other three come from. `button_x` is already that arithmetic.
    tb(button_x(index), 1, BUTTON_WIDTH, BUTTON_HEIGHT - 1)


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
def draw_toolbar(p: Painter, current_tool=0, fg=None, bg=None,
                 macro_tools=None):
    """Paint the whole strip.

    The antialiasing is toggled mid-pass on purpose: bevels crisp, icons
    smoothed. See Painter.set_antialias for why that is what ij1 actually does.

    fg/bg are the foreground and background colours the dropper icon shows.
    `None` takes `FOREGROUND_COLOR` / `BACKGROUND_COLOR`, which since #30 are read
    from the preferences file rather than assumed — the team's own values are
    ij1's defaults (`fcolor=#FFFFFF`, `bcolor=#000000`), measured back through
    `Toolbar.getForegroundColor`, so nothing about the strip moves today. Read
    here and not in the signature: a default argument is evaluated at import and
    `prefs.load` has to come first.

    `macro_tools` fills the custom slots: {slot: (icon_string, has_menu)}. Pass
    `pyfiji.fiji_toolset.MACRO_TOOLS` for the toolset a teammate actually sees.
    Omitted, slots 13-19 draw empty — which is nobody's real configuration, since
    even stock ij1 ships four built-in macro tools.
    """
    if fg is None:
        fg = FOREGROUND_COLOR
    if bg is None:
        bg = BACKGROUND_COLOR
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
            # Not a special case in ij1 and no longer one here: Toolbar.java:351-354
            # sends every tool from CUSTOM1 up through drawIcon at x+1, y+1, and
            # this slot is tool 22. Drawing it by hand at ox,oy put both glyphs a
            # pixel up and left of Fiji's.
            draw_icon_string(p, MORE_TOOLS_ICON, ox + 1, oy + 1, fg, False)
        elif icon_ops(index) is not None:
            _icon(p, icon_ops(index), ox, oy, fg, bg)
        elif macro_tools and index in macro_tools:
            # Toolbar.java:351-354 — custom slots enter drawIcon at x+1, y+1,
            # one pixel in from where the built-in icons are drawn. Easy to miss
            # and it shifts the whole icon.
            icon, has_menu = macro_tools[index]
            draw_icon_string(p, icon, ox + 1, oy + 1, fg, has_menu)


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
            # Three sentinels, all resolved here rather than in the table, because all
            # three are things ij1 calls a *getter* for inside `drawButton`:
            # `getBackgroundColor()` (`:435`), `getForegroundColor()` (`:437`) and
            # `Roi.getColor()` (`:417`, `:428`, `:493`). `fg`/`bg` arrive as arguments
            # because `draw_toolbar` has to read the preferences after `prefs.load`;
            # `ROI` is read straight off `ij1/roi.py`'s global, which is the module ij1
            # reads it from too.
            p.set_color(bg if c is None else fg if c == "FG"
                        else roi_module.get_color() if c == "ROI" else c)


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


# --------------------------------------------------------------------------
# Macro-tool icon strings — Toolbar.drawIcon, Toolbar.java:496-583
# --------------------------------------------------------------------------
# ij1 draws the twelve built-in tools from Java code (drawButton's switch, above)
# but the custom slots from a *string* mini-language, parsed at run time. Both
# mechanisms are ij1's; this is the second one, and it is what fills slots 13-19
# for any toolset — Fiji's `StartupMacros.fiji.ijm`, ij1's own bundled
# `DeveloperMenuTool.txt`, or a user's own. See `pyfiji.fiji_toolset`.
#
# One trap up front: `v()` is **base-24**, not hexadecimal. Digits run '0'-'9'
# then 'a'-'n' for 10-23, so 'n' is 23 and there is no 'o'. Fiji's own Abort
# tool contains `Cboo`, whose two 'o's fall through to 0 — a typo in Fiji that
# renders as (176,0,0) rather than erroring.
_ICON_DIGITS = {c: i for i, c in enumerate("0123456789abcdefghijklmn")}


def icon_digit(c):
    """Toolbar.v(), Toolbar.java:584-612. Unknown characters return 0, which is
    ij1's `default:` and the reason malformed icon strings degrade instead of
    failing. Values are `*scale`, which ADR 0001 pins at 1."""
    return _ICON_DIGITS.get(c, 0)


class _IconReader:
    """ij1 holds `icon` and `pc` as Toolbar instance fields and `v()` advances
    `pc` as a side effect. Mirroring that keeps the transcription readable
    against the source; threading an index through every call would not."""

    def __init__(self, icon):
        self.icon = icon
        self.pc = 0

    def v(self):
        if self.pc >= len(self.icon):
            return 0
        c = self.icon[self.pc]
        self.pc += 1
        return icon_digit(c)

    def at_end(self):
        return self.pc >= len(self.icon)


def draw_icon_string(p: Painter, icon, x, y, fg=(255, 255, 255), has_menu=False):
    """Draw one macro-tool icon. Verbatim Toolbar.drawIcon, Toolbar.java:496-583.

    `x`/`y` are the icon origin and are **mutated** by the 'B' and 'N' commands,
    cumulatively, for every command that follows — unlike the built-in icons'
    'OFF' op, which re-bases from the origin each time. Getting that wrong shifts
    everything after the first 'B'.

    Argument evaluation order is load-bearing. ij1 writes

        case 'L': g.drawLine(x+v(), y+v(), x+v(), y+v()); break;

    and relies on Java evaluating those four `v()` calls left to right. Python
    evaluates arguments left to right too, so the transcription is faithful as
    written — but hoisting any of them into temporaries in a different order
    silently reorders the digit stream. Don't.

    Returns False if nothing was drawn, which happens only for the `icon:`
    form — an external PNG under `macros/toolsets/icons/` (Toolbar.java:502-517).
    That needs a toolsets tree PyFiji does not have, so it is skipped rather than
    guessed at.
    """
    if not icon:
        return False
    if icon.strip().startswith("icon:"):
        return False

    # drawButton sets toolColor before dispatching (Toolbar.java:342), so an
    # icon string with no leading 'C' still draws in the tool colour.
    p.set_color(TB_TOOL)
    r = _IconReader(icon)
    while True:
        command = r.icon[r.pc]
        r.pc += 1
        # Toolbar.java:520 — the length check sits BEFORE the switch, so a
        # command in the final character is read and then never executed.
        if r.at_end():
            break
        if command == "B":                       # adjust base
            x += r.v()
            y += r.v()
        elif command == "N":                     # adjust base negatively
            x -= r.v()
            y -= r.v()
        elif command == "R":
            p.draw_rect(x + r.v(), y + r.v(), r.v(), r.v())
        elif command == "F":
            p.fill_rect(x + r.v(), y + r.v(), r.v(), r.v())
        elif command == "O":
            p.draw_oval(x + r.v(), y + r.v(), r.v(), r.v())
        elif command in ("V", "o"):
            p.fill_oval(x + r.v(), y + r.v(), r.v(), r.v())
        elif command == "C":
            # Toolbar.java:526-536. Three digits, each *16, clamped at 255 — so
            # 'C037' is (0,48,112), and the nibbles are read with scale forced to
            # 1 so a scaled UI does not scale the colour. `C123` is a magic
            # value meaning the foreground colour, NOT rgb(16,32,48).
            v1, v2, v3 = r.v(), r.v(), r.v()
            if (v1, v2, v3) == (1, 2, 3):
                p.set_color(fg)
            else:
                p.set_color((min(v1 * 16, 255), min(v2 * 16, 255),
                             min(v3 * 16, 255)))
        elif command == "L":
            p.draw_line(x + r.v(), y + r.v(), x + r.v(), y + r.v())
        elif command == "D":
            # fillRect(x+v(), y+v(), scale, scale) — 1x1 at scale 1.
            p.fill_rect(x + r.v(), y + r.v(), 1, 1)
        elif command == "P":
            # Polyline. Terminated by a zero in EITHER coordinate, which is why
            # no point after the first may sit on x=0 or y=0 (Toolbar.java:540-550).
            pts = [(x + r.v(), y + r.v())]
            while True:
                x2 = r.v()
                if x2 == 0:
                    break
                y2 = r.v()
                if y2 == 0:
                    break
                pts.append((x + x2, y + y2))
            p.draw_polyline(pts)
        elif command in ("G", "H"):
            # Polygon, outline or filled. Different terminator from 'P': BOTH
            # coordinates zero, and only once past two points, so (0,0) is a
            # legal vertex early on (Toolbar.java:551-562).
            pts = [(x + r.v(), y + r.v())]
            while True:
                x2, y2 = r.v(), r.v()
                if x2 == 0 and y2 == 0 and len(pts) > 2:
                    break
                pts.append((x + x2, y + y2))
            (p.draw_polygon if command == "G" else p.fill_polygon)(pts)
        elif command == "T":
            # One character of text. The -2 on x and the +1 on size are ij1's,
            # and the size digits are decimal-ish: v()*10 + v() + 1.
            x2 = x + r.v() - 2
            y2 = y + r.v()
            size = r.v() * 10 + r.v() + 1
            c = r.icon[r.pc] if r.pc < len(r.icon) else "e"
            r.pc += 1
            p.set_font(size)
            p.draw_string(c, x2, y2)
        # Anything else is ij1's `default: break` — a no-op. Five of Fiji's six
        # icon strings begin with a space, which lands here.
        if r.at_end():
            break

    # Toolbar.java:580-583 — a tool with a populated popup menu gets the same
    # "more modes" triangle the built-ins use, positioned from the *current*
    # (B/N-adjusted) origin.
    if has_menu:
        _triangle(p, x + 15, y + 16)
    return True


# --------------------------------------------------------------------------
# The startup macro set — Toolbar.java:1597-1620
# --------------------------------------------------------------------------
# TWO LADDERS FOR ONE FILE, AND ONLY THIS ONE FINDS FIJI'S.
#
# `Menus.installStartupMacroSet` (`Menus.java:1595-1621`) looks for
# `StartupMacros.txt` then `StartupMacros.ijm` and gives up; its
# `StartupMacros.fiji.ijm` test at `:1610` is unreachable, because the `File` it
# asks is always the `.txt` one. This ladder has the same first two rungs and a
# **third that works**, so it is what puts Fiji's five items in
# `Plugins ▸ Macros` — see `menus.install_startup_macro_set` for the whole
# argument and `docs/wayfinder/fiji-vs-imagej1.md` for the divergence.
#
# `Commands.openStartupMacros` (`Commands.java:149-166`) is a third copy of the
# same three rungs, for `Plugins ▸ Macros ▸ Startup Macros...`. Three ladders,
# two of them complete, and the incomplete one is the one that runs at startup.


def startup_macros_path():
    """The startup macro file, by `Toolbar.installStartupMacros`' three rungs
    (`Toolbar.java:1608-1620`), or `None` with `IJ.error`'s condition met.

        String path = IJ.getDir("macros")+"StartupMacros.txt";
        File f = new File(path);
        if (!f.exists()) { path = ...+"StartupMacros.ijm"; f = new File(path); }
        if (!f.exists()) { path = ...+"StartupMacros.fiji.ijm"; f = new File(path); }
        if (!f.exists()) { IJ.error("StartupMacros not found in\n \n"+...); return; }

    **The rungs are sequential `if`s, not nested ones**, which is the difference
    from `Menus`': each rung reassigns `f` before the next tests it, so the third
    is reachable. Split out as a function because three ij1 methods spell the
    same ladder and only the path differs between them.
    """
    from pyfiji.ij1 import ij
    macros = ij.get_directory("macros")                     # :1608, IJ.getDir
    if macros is None:
        return None
    for name in ("StartupMacros.txt",                       # :1608
                 "StartupMacros.ijm",                       # :1611
                 "StartupMacros.fiji.ijm"):                 # :1615
        if os.path.exists(macros + name):
            return macros + name
    # `:1619` — `IJ.error("StartupMacros not found in\n \n"+IJ.getDir("macros"))`.
    # Not raised here: a missing macro file is not a broken PyFiji, and ij1's own
    # dialog is a startup-time complaint about the *install*. The caller treats
    # `None` as "no rows", which is what ij1's `return` does.
    return None


def restore_tools():
    """`Toolbar.restoreTools`, `Toolbar.java:1597-1604` — **ij1 code with no ij1
    caller**, and the reason Fiji's macro rows exist.

        Toolbar tb = Toolbar.getInstance();
        if (tb!=null) {
            if (tb.getToolId()>=UNUSED) tb.setTool(RECTANGLE);
            tb.installStartupMacros();
        }

    Grepped over all of `ij/`: nothing calls it. It is public and static, Fiji's
    legacy layer calls it during startup, and `installStartupMacros` is the only
    ladder that finds `StartupMacros.fiji.ijm` — so the five items measured in
    `Plugins ▸ Macros` are produced by **ij1's own code on Fiji's trigger**. That
    makes them a read of the install (ADR 0017) rather than a measured table,
    which is why they are generated here and not listed in `tests/fiji_rows.py`.

    `resetTools` (`:1657-1665`) and `installStartupTools` are the toolbar's half:
    the custom tool slots are not on map #64, and a tool declaration adds no menu
    row, so nothing here touches them.
    """
    from pyfiji.ij1 import macro_installer, menus
    path = startup_macros_path()                            # :1602 → :1608-1620
    if path is None:
        return []
    with open(path, encoding="latin-1") as f:               # MacroInstaller:246
        text = f.read()
    rows, _ = macro_installer.install(text)                 # MacroInstaller:250
    menus.bump_macro_count(len(menus.macro_names()))
    return rows
