"""TRANSCRIPTION — ij/gui/Toolbar.java, the tool strip under the menu bar.

The most-looked-at widget in ij1 and the one with the most ways to be subtly
wrong: asymmetric bevels, a dead gap in the middle of the strip, and twelve icons
defined as literal pen strokes.

Citations here were re-verified against the pinned commit while absorbing this
module out of the bake-off prototype; two had drifted and are corrected
(fill3DRect is 311-325, not 326-338; the geometry block is 60-65, not 57-65).
"""

import os

from pyfiji.ij1 import prefs, roi as roi_module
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
CUSTOM2, CUSTOM3, CUSTOM4 = 16, 17, 18                          # :40-42
CUSTOM5, CUSTOM6, CUSTOM7 = 19, 20, 21                          # :43-45

#: Sub-mode constants for the Rectangle and Oval tool slots — `Toolbar.java:49-50`.
RECT_ROI, ROUNDED_RECT_ROI, ROTATED_RECT_ROI = 0, 1, 2          # :49
OVAL_ROI, ELLIPSE_ROI, BRUSH_ROI = 0, 1, 2                      # :50

#: `Toolbar.java:57-59` — the slot arithmetic every custom-tool method indexes against.
#: `NUM_TOOLS` is 23 where `NUM_BUTTONS` above is 21, and the difference is not an error:
#: the button count is what is drawn (twelve built-ins, the gap, seven custom slots and
#: the More-Tools slot), the tool count is ij1's **id** space, which spends three ids on
#: the one line slot (`LINE`, `POLYLINE`, `FREELINE`) and one on `UNUSED`. So
#: `getNumTools()-1` is the More-Tools slot, id 22, and `getNumTools()-2` is `CUSTOM7`.
NUM_TOOLS = 23                                                  # :57
MAX_EXTRA_TOOLS = 8                                             # :58
MAX_TOOLS = NUM_TOOLS + MAX_EXTRA_TOOLS                         # :59

#: `Toolbar.TOOL_KEY`, `Toolbar.java:68` — the prefix of the seven `toolbar.tool0N` keys
#: `installStartupTools` reads and `setPrefs` writes.
TOOL_KEY = "toolbar.tool"

#: `Toolbar.builtInTools` / `builtInTools2`, `Toolbar.java:52-55`.
BUILT_IN_TOOLS = (
    "Arrow", "Brush", "Command Finder", "Developer Menu", "Flood Filler",
    "Label Maker", "LUT Menu", "Overlay Brush", "Pencil", "Pixel Inspector",
    "Selection Rotator", "Spray Can", "Stacks Menu", "ROI Menu",
)
BUILT_IN_TOOLS2 = ("Pixel Inspection Tool", "Paintbrush Tool", "Flood Fill Tool")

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
#: (`:1122`) — the custom slots, whose id this module **does** now get asked for, by
#: `MacroInstaller.install:180` through `get_tool_id`. See `tool_id`: that constant is
#: `index + 2` in this module's index space and was wrong here for nine slots.
_TOOL_IDS = [RECTANGLE, OVAL, POLYGON, FREEROI, LINE, ANGLE,
             POINT, WAND, TEXT, MAGNIFIER, HAND, DROPPER]


def tool_id(index):
    """`Toolbar.toolID`'s answer for a strip index — `Toolbar.java:1105-1124`.

    Takes an index (what `tool_at` returns) and gives ij1's tool id (what
    `Toolbar.getToolId()` returns).

    **THE CUSTOM ARM WAS `index + 3` AND IS `index + 2`, AND THE CONSTANT WAS NEVER THIS
    FUNCTION'S TO COPY** ([#615](https://github.com/aseeber/PyFiji/issues/615)). ij1's
    `default: return index+3` reads an index taken *after* `:1107` has subtracted the gap:

        private int toolID(int x) {
            if (x>buttonWidth*12+gapSize) x -= gapSize;
            int index = x/buttonWidth;
            switch (index) { … default: return index + 3; }
        }

    so ij1's first custom slot is index **12** and `12+3` is `CUSTOM1`. `tool_at` above
    does the gap arithmetic the other way — it adds `buttonWidth-gapSize` back, which is
    what makes a custom slot's index the *drawing* index `button_x` and `draw_toolbar`
    use — so the first custom slot is index **13** here, and `13+3` was `CUSTOM2`. Every
    custom slot answered one id high, and the More-Tools slot answered 23, which is
    `getNumTools()` and not a tool at all.

    **Nothing could see it until something asked.** The old docstring for this arm said
    *"which lands `CUSTOM1 = 15` on index 12"* — a true sentence about ij1 beside a
    function nothing ever called with 12, because `tool_at` cannot return it (12 is the
    9 px gap and the answer there is `None`). The arm's one caller was
    `ui/canvas.py`'s three `tool_id(self.win.app.toolbar.current)` reads, which matter only
    after a click on a custom slot, and no test had clicked one. It was found by
    `ui/toolbar.Toolbar.current` becoming a property over `Toolbar.current`: that round
    trip is `tool_index(tool_id(i)) == i`, and it is false for exactly these nine indices.
    `tests/test_toolbar.py::test_tool_id_agrees_with_ij1s_own_method_over_every_slot_on_the_strip`
    is the oracle, and it compares against `toolID` written out rather than against a list
    of twenty ids.

    So `tool_index` and this really are each other's inverse, which the note on
    `_TOOL_IDS` above had said they were *not* — and that note was reporting the defect
    rather than a property of ij1. The two ij1 switches disagree because they speak
    different index spaces; PyFiji has one index space, so here they agree.
    """
    if index == 4:
        return line_type                                        # :1115, case 4: return lineType
    if 0 <= index < len(_TOOL_IDS):
        return _TOOL_IDS[index]
    return index + 2                                            # :1122, in this index space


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
# Double.NaN` — **a third colour that is not a colour**, and it was NaN on every session
# PyFiji could start until [#612](https://github.com/aseeber/PyFiji/issues/612). Its only
# writer is `set_background_value` (`:992-999`), reached from the macro function
# `setBackgroundColor(r,g,b)`; `set_background_color` puts it back to NaN (`:964`).
# **Both doors exist now** — the macro built-in is `functions.set_background_color` — so
# this is an initialiser where the two above are preference reads.
# `ImageProcessor.setGlobalBackgroundColor` (`:473-479`) is the one reader in the tree and
# `image_processor.global_background_value` is it — declared here rather than inlined
# there because a reader finding the NaN test with no field behind it would have to guess
# whether the field was missing or absent on purpose.
BACKGROUND_VALUE = float("nan")

# `Toolbar.foregroundValue` (Toolbar.java:104), `private static double foregroundValue =
# Double.NaN` — the twin of the field above, declared beside it in ij1 and arriving here
# five tickets later because it had no reader until
# [#426](https://github.com/aseeber/PyFiji/issues/426) built
# `ImageProcessor.setGlobalForegroundColor`. The same two facts hold of it: the only
# writer is `set_foreground_value` (`:977-984`), reached from the macro function
# `setForegroundColor(r,g,b)`; and `set_foreground_color` puts it back to NaN (`:941`).
#
# **The asymmetry with `FOREGROUND_COLOR` above is ij1's and is worth the line.** The two
# *colours* default to white and black through `Prefs.getColor` and are therefore a
# preference read; the two *values* are `Double.NaN` literals and are not. So a machine
# whose `IJ_Prefs.txt` names a foreground colour changes what `Edit ▸ Fill` writes, and
# nothing anyone can save changes which of `setGlobalForegroundColor`'s two arms runs on
# the session's first statement.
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
MULTI_POINT_ICON = [
    ("OFF", 0, 0),
    *_point_ops(1, 3), *_point_ops(9, 0), *_point_ops(15, 5),
    *_point_ops(10, 11), *_point_ops(2, 13),
    ("TRI", 16, 16),
]

# Toolbar.java:414-420 — the single large crosshair with a 3x3 ROI-colour centre.
SINGLE_POINT_ICON = [
    ("OFF", 0, 0), ("M", 1, 8), ("D", 6, 8), ("D", 6, 6), ("D", 10, 6),
    ("D", 10, 10), ("D", 6, 10), ("D", 6, 9), ("M", 8, 1), ("D", 8, 5),
    ("M", 11, 8), ("D", 15, 8), ("M", 8, 11), ("D", 8, 15), ("M", 8, 8),
    ("D", 8, 8), ("C", "ROI"), ("M", 7, 7), ("D", 9, 7), ("M", 7, 8),
    ("D", 9, 8), ("M", 7, 9), ("D", 9, 9), ("C", TB_TOOL), ("TRI", 16, 16),
]

TOOL_ICONS[6] = MULTI_POINT_ICON        # ij1's default, and the team's

# Sub-mode icons — Toolbar.java:359-407. Kept separate from TOOL_ICONS so the
# default startup table stays unchanged (ADR 0001).
ROUNDED_RECT_ICON = [("OFF", 0, 0), ("RRECT", -1, 1, 17, 13, 8, 8), ("TRI", 16, 16)]
ROTATED_RECT_ICON = [("OFF", 0, 0), ("PL", 0, 10, 7, 0, 15, 6, 8, 16, 0, 10), ("TRI", 16, 16)]
ELLIPSE_ICON = [
    ("OFF", -1, 1),
    ("PL", 11, 0, 13, 0, 14, 1, 15, 1, 16, 2, 17, 3, 17, 7, 12, 12, 11, 12, 10, 13,
     8, 13, 7, 14, 4, 14, 3, 13, 2, 13, 1, 12, 1, 11, 0, 10, 0, 9, 1, 8, 1, 7,
     6, 2, 7, 2, 8, 1, 10, 1, 11, 0),
    ("OFF", 0, 0),
    ("TRI", 16, 16),
]
BRUSH_ICON = [
    ("OFF", 0, -1),
    ("PL", 6, 4, 8, 2, 12, 1, 15, 2, 16, 4, 15, 7, 12, 8, 9, 11, 9, 14, 6, 16,
     2, 16, 0, 13, 1, 10, 4, 9, 6, 7, 6, 4),
    ("OFF", 0, 0),
    ("TRI", 16, 16),
]
ARROW_LINE_ICON = [
    ("OFF", 0, 0), ("M", 1, 14), ("D", 14, 1), ("M", 6, 5), ("D", 14, 1),
    ("M", 10, 9), ("D", 14, 1), ("M", 6, 5), ("D", 10, 9), ("TRI", 16, 16),
]
POLYLINE_ICON = [
    ("OFF", 0, 0), ("PL", 15, 6, 11, 2, 1, 2, 1, 3, 7, 9, 2, 14), ("TRI", 14, 16),
]
FREELINE_ICON = [
    ("OFF", 0, 0), ("PL", 16, 4, 14, 6, 12, 6, 9, 3, 8, 3, 6, 7, 2, 11, 1, 11),
    ("TRI", 14, 16),
]

# Sub-mode popup menu labels — Toolbar.java:166-248.
RECT_POPUP_ITEMS = ("Rectangle", "Rounded Rectangle", "Rotated Rectangle")
OVAL_POPUP_ITEMS = ("Oval selections", "Elliptical selections", "Selection Brush Tool")
LINE_POPUP_ITEMS = ("Straight Line", "Segmented Line", "Freehand Line", "Arrow tool")
POINT_POPUP_ITEMS = ("Point Tool", "Multi-point Tool")
ZOOM_POPUP_ITEMS = (
    "Reset Zoom", "Zoom In", "Zoom Out", "View 100%",
    "Zoom To Selection", "Scale to Fit", "Set...", "Maximize",
)
PICKER_POPUP_ITEMS = (
    "White/Black", "Black/White", "Red", "Green", "Blue", "Yellow", "Cyan", "Magenta",
    "-", "Colors...", "Color Picker...",
)


def get_multi_point_mode():
    """`Toolbar.getMultiPointMode()`, `Toolbar.java:1050-1052`."""
    return bool(MULTI_POINT_MODE)


def set_multi_point_mode(enabled):
    """Update `multiPointMode` and `Prefs.multiPointMode` bit (`Toolbar.java:1401-1402`)."""
    global MULTI_POINT_MODE

    flag = bool(enabled)
    MULTI_POINT_MODE = flag
    word = prefs.get(prefs.OPTIONS)
    if flag:
        word = word | prefs.MULTI_POINT_MODE_BIT.mask
    else:
        word = word & ~prefs.MULTI_POINT_MODE_BIT.mask
    prefs.set(prefs.OPTIONS, word)


def icon_ops(index):
    """The op list for a built-in slot, honouring active sub-mode state.

    At default startup (`RECT_ROI`, `OVAL_ROI`, `LINE` with `arrow_mode=False`,
    `MULTI_POINT_MODE=True`), every slot returns the exact `TOOL_ICONS` entry
    pinned by ADR 0001. Returns None for a slot with no built-in icon.
    """
    if index == 0:
        if rect_type == ROUNDED_RECT_ROI:
            return ROUNDED_RECT_ICON
        if rect_type == ROTATED_RECT_ROI:
            return ROTATED_RECT_ICON
        return TOOL_ICONS[0]
    if index == 1:
        if oval_type == ELLIPSE_ROI:
            return ELLIPSE_ICON
        if oval_type == BRUSH_ROI:
            return BRUSH_ICON
        return TOOL_ICONS[1]
    if index == 4:
        if line_type == POLYLINE:
            return POLYLINE_ICON
        if line_type == FREELINE:
            return FREELINE_ICON
        if arrow_mode:
            return ARROW_LINE_ICON
        return TOOL_ICONS[4]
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


# --------------------------------------------------------------------------
# The custom tool slots — Toolbar.java:80-85, :1743-1859, :2101-2108
# --------------------------------------------------------------------------
#: ij1's four parallel arrays over the whole id space (`Toolbar.java:80-83`). Module
#: level and not an object's, because **`current` is `static` in ij1** (`:260-261` reads
#: it from a static method with no instance) and the other four are reached only through
#: the one `instance`; `repaint_listener` above already carries that reading, and
#: `window_manager`'s module-level lists are the same shape for the same reason.
#:
#: `names[i]` is the tool's declared name with its icon stripped, `icons[i]` the icon
#: string after the `-`, `tool_runners[i]` the `PlugInTool` a click dispatches to, and
#: `tool_menus[i]` the `java.awt.PopupMenu` a `… Menu Tool` drops down. Only the custom
#: range `CUSTOM1..getNumTools()-2` is ever written, except for `getNumTools()-1` — the
#: More-Tools slot, which `Toolbar.java:143-144` fills in the constructor and `add_tool`
#: shuffles along when it grows the strip.
names = [None] * MAX_TOOLS                                      # :80
icons = [None] * MAX_TOOLS                                      # :81
tool_runners = [None] * MAX_TOOLS                               # :82
tool_menus = [None] * MAX_TOOLS                                 # :83

#: `Toolbar.java:143-144`, in ij1's **constructor** — the More-Tools slot's name and icon,
#: written once per JVM at `getNumTools()-1` and never by `addTool`. Spelled at module
#: scope for the reason `_current` is: ij1 reaches this through the one `instance`.
#:
#: **It is what makes `resetTools`' bound observable.** That loop runs to
#: `getNumTools()-1` *exclusive*, so installing a macro set clears `CUSTOM1`..`CUSTOM7` and
#: leaves this one — which `docs/wayfinder/menu-census.mr.a.tsv`'s driven `tools` cell
#: records on both sides of `Magic Montage Tools`, `n7` -> `n8` with
#: `22:"More Tools" menu (switch toolsets or add tools)` present in each. Without this
#: assignment the count here would be seven and the row's committed census cell would not
#: reproduce.
names[NUM_TOOLS - 1] = '"More Tools" menu (switch toolsets or add tools)'   # :143
icons[NUM_TOOLS - 1] = MORE_TOOLS_ICON                          # :144

#: `nExtraTools`, `:84` — how far past `CUSTOM7` the strip has grown. `add_tool` is its
#: only writer and `get_num_tools` its only reader.
n_extra_tools = 0

#: `legacyMode`, written by `add_tool` alone and for exactly one toolset in the world:
#: TrakEM2's `Select and Transform Tool`, tested by name at `:1752-1753`. Kept because it
#: shifts every custom id by one in `getToolId` (`:262-267`) and `setTool` (`:855`), so a
#: reader who finds those arms has the flag they test in front of them.
legacy_mode = False

#: NOT ij1's — the tool ids whose popup is **measured present and unread**. `seed_slots`
#: is the only writer and `resetTools` the only remover, because in ij1 both of those are
#: the same statement: `menus[i]` is a real `PopupMenu` there and `removeAll()` empties it.
#: See `seed_slots` for why a seeded slot cannot have one here, and `macro_tool_icons` for
#: what it is read for.
seeded_menus = set()

#: `Toolbar.current`, `:72` — the selected tool in **id** space, not strip-index space.
#: `ui/toolbar.Toolbar.current` is a property over this, which is what makes ij1's static
#: the one copy; `tool_id`/`tool_index` above are the translation.
_current = RECTANGLE
#: `Toolbar.previousTool` (`:73`), `disableRecording` (`:100`), and sub-mode fields (`:106-112`).
_previous_tool = RECTANGLE                                      # :73
_disable_recording = False                                      # :100
do_not_save_prefs = False                                       # :88
installing_startup_tool = False                                 # :87
ps = (TOOLBAR_W, TOOLBAR_H)                                     # :70
oval_type = OVAL_ROI                                            # :106
rect_type = RECT_ROI                                            # :107
arrow_mode = False                                              # :109
line_type = LINE                                                # :112


def get_num_tools():
    """`Toolbar.getNumTools()`, `Toolbar.java:2106-2108` — `NUM_TOOLS + nExtraTools`."""
    return NUM_TOOLS + n_extra_tools


def custom_tool_at(slot):
    """The custom tool **id** drawn in strip slot `slot` — the inverse of `tool_index`'s
    `default: return tool-2` (`Toolbar.java:1101`), so slot 13 is `CUSTOM1` and slot 20 is
    the More-Tools slot.

    A name rather than a `+ 2` at three call sites, because the quantity is *which array
    cell a drawn slot is*, and that is worth being able to grep for. It agrees with
    `tool_id` — see that function for why it did not until #615 — and is kept separate
    because its domain is the slot arrays and `tool_id`'s is the whole strip.
    """
    return slot + 2                                             # inverse of :1101


def get_tool_id():
    """`Toolbar.getToolId()`, `Toolbar.java:260-269` — static, and `legacyMode`-shifted.

        int id = current;
        if (legacyMode) { if (id==CUSTOM1) id=UNUSED; else if (id>=CUSTOM2) id--; }
        return id;

    The shift is TrakEM2's: that toolset occupies `CUSTOM1` with a tool ij1 reports as
    `UNUSED` so the plugin can tell its own selection from a spare slot.
    """
    id_ = _current
    if legacy_mode:                                             # :262
        if id_ == CUSTOM1:                                      # :263
            id_ = UNUSED                                        # :264
        elif id_ >= CUSTOM2:                                    # :265
            id_ -= 1                                            # :266
    return id_


def set_current(tool):
    """`current = tool`, the assignment inside `setTool2` (`Toolbar.java:874`).

    **Not `setTool`**, and the split is deliberate. `setTool2` is twenty statements of
    `Graphics`, `Recorder` and `IJEventListener` around that one assignment, and the only
    caller PyFiji has for the id is a click on the strip, which `ui/toolbar.py` has
    already drawn by the time it gets here. `set_tool` below is ij1's guarded entry point
    and is the one a transcription calls.
    """
    global _current, _previous_tool

    if tool != _current:
        _previous_tool = _current
    _current = tool


def reset_tools():
    """`Toolbar.resetTools()`, `Toolbar.java:1851-1859` — clear the whole custom range.

        for (int i=CUSTOM1; i<getNumTools()-1; i++) {
            names[i] = null; tools[i] = null; icons[i] = null;
            if (menus[i]!=null) menus[i].removeAll();
        }

    **The bound is `getNumTools()-1` and not `-2`**, so it clears one slot further than
    `add_tool` ever fills — the More-Tools slot, id 22, whose name and icon the
    constructor wrote (`:143-144`). Installing any macro set therefore wipes the `>>`
    label, and `addTool`'s growth arm at `:1757-1760` is the only thing that ever puts it
    back. That is ij1's, it is why a toolset install can leave the last slot blank, and it
    is reproduced rather than tidied: `MORE_TOOLS_ICON` is drawn by `draw_toolbar` from
    the constant and not from `icons[22]`, so the strip here keeps the glyph ij1 loses.
    The note is the finding; the pixels are ADR 0005's target and that is Fiji's own.

    Note the menus are **emptied, not dropped**: `menus[i]` keeps its `PopupMenu`, which
    is what `install_menu`'s `else` branch below relies on.
    """
    for i in range(CUSTOM1, get_num_tools() - 1):               # :1852
        names[i] = None                                         # :1853
        tool_runners[i] = None                                  # :1854
        icons[i] = None                                         # :1855
        if tool_menus[i] is not None:                           # :1856
            tool_menus[i].remove_all()                          # :1857
        seeded_menus.discard(i)                                 # :1857, see `seed_slots`


def add_tool(tool_tip, adding_single_tool=False):
    """`Toolbar.addTool(String)`, `Toolbar.java:1743-1790` — find a slot, split the name
    off the icon, and return the id or `-1`.

        int index = toolTip.indexOf('-');
        boolean hasIcon = index>=0 && (toolTip.length()-index)>4;

    **`hasIcon` is a length test and not a syntax one**, so `"Montage to Stack - x"` is a
    name with no icon and `"Montage Sync Tool - C800L07f7L707fG"` is a name with one. The
    four characters are the shortest icon ij1 will accept; a shorter tail is kept as part
    of the name by the `else` arm, which then trims a trailing `-` or `- `.

    The slot search (`:1746-1752`) takes the first **free or same-named** slot, so
    installing a toolset twice overwrites rather than appends — `toolTip.startsWith(names[i])`
    compares the full declaration against the stripped name, which is why it matches: the
    stored name is a prefix of the declaration it came from.

    `addingSingleTool` is ij1's field (`:86`) and is a parameter here, because the only
    writer is `add_macro_tool`'s single-tool overload bracketing this one call
    (`:1865-1867`) — a field whose lifetime is one statement is an argument.
    """
    global legacy_mode, n_extra_tools, ps

    index = tool_tip.find("-")                                  # :1744
    has_icon = index >= 0 and (len(tool_tip) - index) > 4       # :1745
    tool = -1                                                   # :1746
    for i in range(CUSTOM1, get_num_tools() - 1):               # :1747
        if names[i] is None or tool_tip.startswith(names[i]):   # :1748
            tool = i                                            # :1749
            break                                               # :1750
    if tool == CUSTOM1:                                         # :1753
        legacy_mode = tool_tip.startswith("Select and Transform Tool")   # :1754
    if tool == -1 and n_extra_tools < MAX_EXTRA_TOOLS:          # :1755
        n_extra_tools += 1                                      # :1756
        n = get_num_tools()
        names[n - 1] = names[n - 2]                             # :1757
        icons[n - 1] = icons[n - 2]                             # :1758
        names[n - 2] = None                                     # :1759
        icons[n - 2] = None                                     # :1760
        tool_runners[n - 2] = None
        ps = (
            BUTTON_WIDTH * NUM_BUTTONS - (BUTTON_WIDTH - GAP_SIZE)
            + n_extra_tools * BUTTON_WIDTH,
            BUTTON_HEIGHT,
        )                                                       # :1761
        tool = n - 2                                            # :1763
        repaint_toolbar()                                       # :1762 pack/repaint
    if tool == -1:                                              # :1765
        if adding_single_tool:                                  # :1766
            tool = get_num_tools() - 2                          # :1767
        else:
            return -1                                           # :1769
    if has_icon:                                                # :1771
        icons[tool] = tool_tip[index + 1:]                      # :1772
        if index > 0 and tool_tip[index - 1] == " ":            # :1773
            names[tool] = tool_tip[:index - 1]                  # :1774
        else:
            names[tool] = tool_tip[:index]                      # :1776
    else:
        if tool_tip.endswith("-"):                              # :1778-1779
            tool_tip = tool_tip[:-1]
        elif tool_tip.endswith("- "):                           # :1780-1781
            # Dead in ij1 and dead here, and kept because the reason is arithmetic rather
            # than taste: the `endsWith("-")` above has already matched every string this
            # one could, since a name ending `"- "` ends in a space and not a hyphen. ij1
            # tests the longer suffix second.
            tool_tip = tool_tip[:-2]
        names[tool] = tool_tip                                  # :1782
    if tool == _current and ("Action Tool" in names[tool]       # :1784
                             or "Unused Tool" in names[tool]):
        set_tool(RECTANGLE)                                     # :1785
    if names[tool].endswith(" Menu Tool"):                      # :1786
        install_menu(tool)                                      # :1787
    return tool                                                 # :1789


#: `Toolbar.macroInstaller`, `:85` — a field ij1 sets for the length of one `addTool`
#: call (`:1844-1846`, `:1864-1868`) so that `installMenu`, four frames down, can reach
#: the program whose `newMenu` declarations it needs. Spelled the same way here rather
#: than threaded as an argument, because the thing that makes it worth knowing about is
#: that it is **null outside those two windows** — `install_menu` called from anywhere
#: else finds no declarations and adds no popup, which is ij1's behaviour and not a guard
#: this port invented.
macro_installer = None


def install_menu(tool):
    """`Toolbar.installMenu(int)`, `Toolbar.java:1792-1822` — a `… Menu Tool`'s drop-down.

        Program pgm = macroInstaller.getProgram();
        Hashtable h = pgm.getMenus();          if (h==null) return;
        String[] commands = (String[])h.get(names[tool]);   if (commands==null) return;

    Three differences from `MacroInstaller.installPopupMenu`, which builds the *image*
    popup from the same table and which `ij1/macro_installer.py` already has:

    * the key is `names[tool]` — the **stripped** name — so a declaration must say
      `newMenu("Magic Montage Menu Tool", …)` and the macro must be
      `macro "Magic Montage Menu Tool - C800G027ff200"`, and the icon is what the two
      have to differ by;
    * a command starting `*` is added **disabled** (`:1811-1816`), which the image popup
      has no arm for;
    * a command merely *starting* with `-` is a separator here (`:1808-1809`) where the
      image popup wants the whole string to be `-`.

    `GUI.scalePopupMenu` and `add(menus[tool])` at `:1800-1802` are AWT peer work — the
    popup is added to the toolbar `Component` so `show()` can anchor it — and have no
    counterpart: holding the `PopupMenu` in `tool_menus` is the whole of the association
    here. **`menus[tool]!=null && getItemCount()>0` is what draws the triangle**
    (`:576-578`), so building this object is also what makes the slot's "more modes"
    marker appear, and `macro_tool_icons` below derives `has_menu` from it rather than
    being told.
    """
    from pyfiji.ij1 import menus as menus_module

    if macro_installer is None:                                 # :1793, the null field
        return
    # `:1793-1794` is `macroInstaller.getProgram().getMenus()`. PyFiji's installer has no
    # `Program` — `macro_installer.menu_declarations` is the stand-in for `getMenus`' whole
    # `Hashtable`, scanned rather than evaluated — so the two statements are one accessor
    # here and the divergence is that module's, declared there.
    h = macro_installer.get_menus()                             # :1793-1794
    if h is None:                                               # :1795
        return
    commands = h.get(names[tool])                               # :1796
    if commands is None:                                        # :1797-1798
        return
    if tool_menus[tool] is None:                                # :1799
        tool_menus[tool] = menus_module.PopupMenu("")           # :1800-1802
    else:
        tool_menus[tool].remove_all()                           # :1804
    for command in commands:                                    # :1805
        if command == "-":                                      # :1806-1807
            tool_menus[tool].add_separator()
        elif command.startswith("-"):                           # :1808-1809
            tool_menus[tool].add_separator()
        else:
            disable = command.startswith("*")                   # :1811
            if disable:                                         # :1813-1814
                command = command[1:]
            item = menus_module.MenuItem(command, listener=_TOOLBAR_LISTENER)  # :1815-1818
            item.enabled = not disable                          # :1816-1817
            tool_menus[tool].add(item)                          # :1819
    if tool == _current:                                        # :1822
        set_tool(RECTANGLE)


#: `mi.addActionListener(this)` at `Toolbar.java:1818` — the listener on a Menu Tool's
#: popup row is the **toolbar**, not `ij` and not the installer, and the difference is
#: where a click goes: `Toolbar.actionPerformed` (`:1634-1707`) walks `menus[]` for the
#: popup that fired and calls `tools[tool].runMenuTool(names[tool], cmd)`.
#: `macro_installer.LISTENER` is the other half of the same distinction.
_TOOLBAR_LISTENER = "ij.gui.Toolbar"


def is_valid_tool(tool):
    """`Toolbar.isValidTool`, `Toolbar.java:905-911` — in range, and a custom slot has to
    be occupied. An empty custom slot is not a tool you can select."""
    if tool < 0 or tool >= get_num_tools():                     # :906-907
        return False
    if CUSTOM1 <= tool < get_num_tools() and names[tool] is None:   # :908-909
        return False
    return True                                                 # :910


def get_name(tool):
    """`Toolbar.getName(int)`, `Toolbar.java:821-850` — lower-case built-in tool name."""
    if tool == RECTANGLE:                                       # :823
        if rect_type == RECT_ROI:                               # :825
            return "rectangle"
        if rect_type == ROUNDED_RECT_ROI:                       # :826
            return "roundrect"
        if rect_type == ROTATED_RECT_ROI:                       # :827
            return "rotrect"
    if tool == OVAL:                                            # :829
        if oval_type == OVAL_ROI:                               # :831
            return "oval"
        if oval_type == ELLIPSE_ROI:                            # :832
            return "ellipse"
        if oval_type == BRUSH_ROI:                              # :833
            return "brush"
    if tool == POLYGON:                                         # :835
        return "polygon"
    if tool == FREEROI:                                         # :836
        return "freehand"
    if tool == LINE:                                            # :837
        return "arrow" if arrow_mode else "line"
    if tool == POLYLINE:                                        # :838
        return "polyline"
    if tool == FREELINE:                                        # :839
        return "freeline"
    if tool == ANGLE:                                           # :840
        return "angle"
    if tool == POINT:                                           # :841
        return "multipoint" if get_multi_point_mode() else "point"
    if tool == WAND:                                            # :842
        return "wand"
    if tool == TEXT:                                            # :843
        return "text"
    if tool == HAND:                                            # :844
        return "hand"
    if tool == MAGNIFIER:                                       # :845
        return "zoom"
    if tool == DROPPER:                                         # :846
        return "dropper"
    return None                                                 # :847


def get_tool_name():
    """`Toolbar.getToolName()`, `Toolbar.java:813-818` — name of the active tool."""
    name = get_name(_current)                                   # :814
    if UNUSED <= _current < get_num_tools() and names[_current] is not None:  # :815
        name = names[_current]                                  # :816
    return name if name is not None else ""                     # :817


def status_for_tool(tool):
    """`Toolbar.showMessage(int)`'s text for `tool`, `Toolbar.java:614-697`."""
    if UNUSED <= tool < get_num_tools() and names[tool] is not None:  # :617
        return macro_tool_status(names[tool])                   # :618-627
    hint = " (alt or long click to switch)"                     # :630
    hint2 = " (alt or long click to switch; double click to configure)"  # :631
    if tool == RECTANGLE:                                       # :633-640
        if rect_type == ROUNDED_RECT_ROI:
            return "Rectangle, *rounded rect* or rotated rect" + hint
        if rect_type == ROTATED_RECT_ROI:
            return "Rectangle, rounded rect or *rotated rect*" + hint
        return "*Rectangle*, rounded rect or rotated rect" + hint
    if tool == OVAL:                                            # :641-648
        if oval_type == BRUSH_ROI:
            return "Oval, elliptical or *brush* selections" + hint
        if oval_type == ELLIPSE_ROI:
            return "Oval, *elliptical* or brush selections" + hint
        return "*Oval*, elliptical or brush selections" + hint
    if tool == POLYGON:                                         # :649-651
        return "Polygon selections"
    if tool == FREEROI:                                         # :652-654
        return "Freehand selections"
    if tool == LINE:                                            # :655-660
        if arrow_mode:
            return "Straight, segmented or freehand lines, or *arrows*" + hint
        return "*Straight*, segmented or freehand lines, or arrows" + hint
    if tool == POLYLINE:                                        # :661-663
        return "Straight, *segmented* or freehand lines, or arrows" + hint
    if tool == FREELINE:                                        # :664-666
        return "Straight, segmented or *freehand* lines, or arrows" + hint
    if tool == POINT:                                           # :667-672
        if get_multi_point_mode():
            return "*Multi-point* or point" + hint2
        return "*Point* or multi-point" + hint2
    if tool == WAND:                                            # :673-675
        return "Wand (tracing) tool"
    if tool == TEXT:                                            # :676-678
        return "Text tool (double-click to configure)"
    if tool == MAGNIFIER:                                       # :679-681
        return 'Magnifying glass (or "+" and "-" keys; alt or long click for menu)'
    if tool == HAND:                                            # :682-684
        return "Scrolling tool (or press space bar and drag)"
    if tool == DROPPER:                                         # :685-689
        fg = f"{FOREGROUND_COLOR[0]},{FOREGROUND_COLOR[1]},{FOREGROUND_COLOR[2]}"
        bg = f"{BACKGROUND_COLOR[0]},{BACKGROUND_COLOR[1]},{BACKGROUND_COLOR[2]}"
        return f"Color picker {fg}/{bg} (alt or long click for menu)"
    if tool == ANGLE:                                           # :690-692
        return "Angle tool"
    return None


def _show_message(tool):
    """`Toolbar.showMessage(int)`, `Toolbar.java:614-697` — status bar text for `tool`."""
    from pyfiji.ij1.ij import IJ

    msg = status_for_tool(tool)
    if msg is not None:
        IJ.show_status(msg)


def set_tool_by_name(name):
    """`Toolbar.setTool(String)`, `Toolbar.java:743-810`."""
    global rect_type, oval_type, arrow_mode

    if name is None:                                            # :744
        return False
    if " Tool" in name:                                         # :745
        for i in range(UNUSED, get_num_tools()):                # :746
            if name == names[i]:                                # :747
                set_tool(i)                                     # :748
                return True                                     # :749
    lower = name.lower()                                        # :753
    ok = True                                                   # :754
    if "round" in lower:                                        # :755
        rect_type = ROUNDED_RECT_ROI                            # :756
        set_tool(RECTANGLE)                                     # :757
    elif "rot" in lower:                                        # :758
        rect_type = ROTATED_RECT_ROI                            # :759
        set_tool(RECTANGLE)                                     # :760
    elif "rect" in lower:                                       # :761
        rect_type = RECT_ROI                                    # :762
        set_tool(RECTANGLE)                                     # :763
    elif "oval" in lower:                                       # :764
        oval_type = OVAL_ROI                                    # :765
        set_tool(OVAL)                                          # :766
    elif "ellip" in lower:                                      # :767
        oval_type = ELLIPSE_ROI                                 # :768
        set_tool(OVAL)                                          # :769
    elif "brush" in lower:                                      # :770
        oval_type = BRUSH_ROI                                   # :771
        set_tool(OVAL)                                          # :772
    elif "polygon" in lower:                                    # :773
        set_tool(POLYGON)                                       # :774
    elif "polyline" in lower:                                   # :775
        set_tool(POLYLINE)                                      # :776
    elif "freeline" in lower:                                   # :777
        set_tool(FREELINE)                                      # :778
    elif "line" in lower:                                       # :779
        arrow_mode = False                                      # :780
        set_tool(LINE)                                          # :781
    elif "arrow" in lower:                                      # :782
        arrow_mode = True                                       # :783
        set_tool(LINE)                                          # :784
    elif "free" in lower:                                       # :785
        set_tool(FREEROI)                                       # :786
    elif "multi" in lower:                                      # :787
        set_multi_point_mode(True)                              # :789
        set_tool(POINT)                                         # :790
    elif "point" in lower:                                      # :791
        set_multi_point_mode(False)                             # :793
        set_tool(POINT)                                         # :794
    elif "wand" in lower:                                       # :795
        set_tool(WAND)                                          # :796
    elif "text" in lower:                                       # :797
        set_tool(TEXT)                                          # :798
    elif "hand" in lower:                                       # :799
        set_tool(HAND)                                          # :800
    elif "zoom" in lower:                                       # :801
        set_tool(MAGNIFIER)                                     # :802
    elif "dropper" in lower or "color" in lower:                # :803
        set_tool(DROPPER)                                       # :804
    elif "angle" in lower:                                      # :805
        set_tool(ANGLE)                                         # :806
    else:
        ok = False                                              # :808
    return ok                                                   # :809


def _set_tool2(tool):
    """`Toolbar.setTool2(int)`, `Toolbar.java:870-904` — update active tool, repaint,
    record `setTool`, and notify `IJEventListener.TOOL_CHANGED` when a widget is attached."""
    global _previous_tool, _current, _disable_recording

    if not is_valid_tool(tool):                                 # :871
        return
    previous_name = get_tool_name()                             # :872
    _previous_tool = _current                                   # :873
    _current = tool                                             # :874
    if get_instance() is None:                                  # :875-877 (`g == null`)
        return
    repaint_tool(_previous_tool)                                # :884
    repaint_tool(_current)                                      # :885
    _show_message(_current)                                     # :888
    from pyfiji.ij1 import recorder
    from pyfiji.ij1.event_listener import TOOL_CHANGED
    from pyfiji.ij1.ij import IJ

    if recorder.recording:                                      # :889
        name = get_name(_current)                               # :890
        if name is not None and name == "dropper":              # :891
            _disable_recording = True
        if name is not None and not _disable_recording:         # :892
            recorder.record("setTool", name)                    # :894
        if name is not None and name != "dropper":              # :896
            _disable_recording = False
    if legacy_mode:                                             # :898
        repaint_toolbar()                                       # :899
    if previous_name != get_tool_name():                        # :900
        IJ.notify_event_listeners(TOOL_CHANGED)                 # :901
        repaint_toolbar()                                       # :902


def set_tool(tool):
    """`Toolbar.setTool(int)` (`Toolbar.java:852-868`) and `setTool(String)` (`:743-810`).

        if (tool==UNUSED) tool = CUSTOM1;
        else if (legacyMode && tool>=CUSTOM1) tool++;
        if ((tool==current && !(tool==RECTANGLE||tool==OVAL||tool==POINT))
            || tool<0 || tool>=getNumTools()-1) return;
        if (tool>=CUSTOM1 && tool<=getNumTools()-2) {
            if (names[tool]==null) names[tool] = "Spare tool"; // enable tool
            if (names[tool].indexOf("Action Tool")!=-1) return;
        }
        if (isLine(tool)) lineType = tool;
        setTool2(tool);

    **Three arms are worth naming.** `UNUSED` is the blank slot ij1 replaced with a gap in
    1.48h and it silently means `CUSTOM1`. Re-selecting the current tool is a no-op
    *except* for the three that have modes behind them. And an empty custom slot is
    **written to** by its own selection — `names[tool] = "Spare tool"` — so asking for a
    blank slot creates a tool rather than failing, which is how ij1's spare slots work.

    An `Action Tool` returns before anything is selected: it fires and the selection does
    not move, which is why `MagicMontageTools.txt`'s two action tools can sit in slots
    nothing can stay on.
    """
    global line_type

    if isinstance(tool, str):                                   # :743-810 overload
        return set_tool_by_name(tool)
    if tool == UNUSED:                                          # :853-854
        tool = CUSTOM1
    elif legacy_mode and tool >= CUSTOM1:                       # :855-856
        tool += 1
    if ((tool == _current and tool not in (RECTANGLE, OVAL, POINT))  # :858-859
            or tool < 0 or tool >= get_num_tools() - 1):
        return
    if CUSTOM1 <= tool <= get_num_tools() - 2:                  # :860
        if names[tool] is None:                                 # :861-862
            names[tool] = "Spare tool"
        if "Action Tool" in names[tool]:                        # :863-864
            return
    if tool in (LINE, POLYLINE, FREELINE):                      # :866, isLine
        line_type = tool
    _set_tool2(tool)                                            # :867


def submode_menu_spec(slot):
    """Return `(items, checked_label)` for built-in strip `slot`, or `None`.

    Covers all six built-in slots with sub-mode/action popups (`Toolbar.java:166-248`).
    """
    if slot == 0:
        checked = RECT_POPUP_ITEMS[rect_type] if 0 <= rect_type < 3 else RECT_POPUP_ITEMS[0]
        return RECT_POPUP_ITEMS, checked
    if slot == 1:
        checked = OVAL_POPUP_ITEMS[oval_type] if 0 <= oval_type < 3 else OVAL_POPUP_ITEMS[0]
        return OVAL_POPUP_ITEMS, checked
    if slot == 4:
        if line_type == POLYLINE:
            checked = "Segmented Line"
        elif line_type == FREELINE:
            checked = "Freehand Line"
        elif arrow_mode:
            checked = "Arrow tool"
        else:
            checked = "Straight Line"
        return LINE_POPUP_ITEMS, checked
    if slot == 6:
        checked = "Multi-point Tool" if get_multi_point_mode() else "Point Tool"
        return POINT_POPUP_ITEMS, checked
    if slot == 9:
        return ZOOM_POPUP_ITEMS, None
    if slot == 11:
        return PICKER_POPUP_ITEMS, None
    return None


def apply_submode_choice(slot, label):
    """Apply a sub-mode popup choice for built-in strip `slot` (`Toolbar.java:1371-1425, 1634-1695`)."""
    global rect_type, oval_type, line_type, arrow_mode

    from pyfiji.ij1 import recorder
    from pyfiji.ij1.event_listener import TOOL_CHANGED
    from pyfiji.ij1.ij import IJ

    previous_name = get_tool_name()
    if slot == 0:
        if label == "Rounded Rectangle":
            rect_type = ROUNDED_RECT_ROI
        elif label == "Rotated Rectangle":
            rect_type = ROTATED_RECT_ROI
        else:
            rect_type = RECT_ROI
        set_current(RECTANGLE)
        repaint_tool(RECTANGLE)
        _show_message(RECTANGLE)
        if previous_name != get_tool_name():
            IJ.notify_event_listeners(TOOL_CHANGED)
        return True
    if slot == 1:
        if label == "Selection Brush Tool":
            oval_type = BRUSH_ROI
        elif label == "Elliptical selections":
            oval_type = ELLIPSE_ROI
        else:
            oval_type = OVAL_ROI
        set_current(OVAL)
        repaint_tool(OVAL)
        _show_message(OVAL)
        if previous_name != get_tool_name():
            IJ.notify_event_listeners(TOOL_CHANGED)
        return True
    if slot == 4:
        if label == "Segmented Line":
            line_type = POLYLINE
            arrow_mode = False
            _set_tool2(POLYLINE)
            _show_message(POLYLINE)
        elif label == "Freehand Line":
            line_type = FREELINE
            arrow_mode = False
            _set_tool2(FREELINE)
            _show_message(FREELINE)
        elif label == "Arrow tool":
            line_type = LINE
            arrow_mode = True
            _set_tool2(LINE)
            _show_message(LINE)
        else:
            line_type = LINE
            arrow_mode = False
            _set_tool2(LINE)
            _show_message(LINE)
        repaint_tool(line_type)
        return True
    if slot == 6:
        set_multi_point_mode(label == "Multi-point Tool")
        set_current(POINT)
        repaint_tool(POINT)
        _show_message(POINT)
        if previous_name != get_tool_name():
            IJ.notify_event_listeners(TOOL_CHANGED)
        return True
    if slot == 9:
        zoom_args = {
            "Zoom In": "in",
            "Zoom Out": "out",
            "Reset Zoom": "orig",
            "View 100%": "100%",
            "Zoom To Selection": "to",
            "Scale to Fit": "scale",
            "Set...": "set",
            "Maximize": "max",
        }
        arg = zoom_args.get(label)
        if arg is not None:
            IJ.run_plug_in("ij.plugin.Zoom", arg)
            return True
        return False
    if slot == 11:
        presets = {
            "White/Black": ((255, 255, 255), (0, 0, 0)),
            "Black/White": ((0, 0, 0), (255, 255, 255)),
            "Red": ((255, 0, 0), None),
            "Green": ((0, 255, 0), None),
            "Blue": ((0, 0, 255), None),
            "Yellow": ((255, 255, 0), None),
            "Cyan": ((0, 255, 255), None),
            "Magenta": ((255, 0, 255), None),
        }
        if label in presets:
            fg, bg = presets[label]
            set_foreground_color(fg)
            if IJ.recording():
                recorder.set_foreground_color(fg)
            if bg is not None:
                set_background_color(bg)
                if IJ.recording():
                    recorder.set_background_color(bg)
            return True
        if label in ("Colors...", "Color Picker..."):
            from pyfiji.ij1 import executer
            executer.do_command(label)
            return True
        return False
    return False


def double_click_command(tool):
    """Options command label for double-clicking `tool`, `Toolbar.java:1221-1255`."""
    if tool == RECTANGLE:
        return "Rounded Rect Tool..." if rect_type == ROUNDED_RECT_ROI else "Roi Defaults..."
    if tool == OVAL:
        return "Roi Defaults..."
    if tool in (LINE, POLYLINE, FREELINE):
        return "Arrow Tool..." if (tool == LINE and arrow_mode) else "Line Width..."
    if tool == POINT:
        return "Point Tool..."
    if tool == WAND:
        return "Wand Tool..."
    if tool == TEXT:
        return "Fonts..."
    if tool == DROPPER:
        return "Color Picker..."
    return None


def more_tools_menu_items():
    """Build `(kind, label)` items for the `>>` More Tools menu (`Toolbar.java:1278-1365`)."""
    from pyfiji.ij1 import ij

    items = []
    macros_dir = ij.get_directory("macros")
    if macros_dir:
        toolsets_dir = os.path.join(macros_dir, "toolsets")
        if os.path.isdir(toolsets_dir):
            for fname in sorted(os.listdir(toolsets_dir)):
                if fname.startswith(".") or fname.endswith(" Tool"):
                    continue
                if fname.endswith(".txt"):
                    items.append(("toolset", fname[:-4]))
                elif fname.endswith(".ijm"):
                    items.append(("toolset", fname[:-4] + " "))
    if items:
        items.append(("separator", "-"))
    for name in BUILT_IN_TOOLS:
        items.append(("builtin_tool", name))
    items.append(("separator", "-"))
    items.append(("action", "Restore Startup Tools"))
    items.append(("action", "Remove Custom Tools"))
    items.append(("action", "Help..."))
    return items


def run_more_tools_item(label, *, kind="action"):
    """Execute one item from the `>>` More Tools popup (`Toolbar.java:1426-1485`)."""
    from pyfiji.ij1 import ij, macro_installer
    from pyfiji.ij1.ij import IJ

    if kind == "builtin_tool" or label in BUILT_IN_TOOLS:
        ok = install_builtin_tool(label)
        repaint_toolbar()
        return ok
    if label == "Remove Custom Tools":
        reset_tools()
        set_tool(RECTANGLE)
        repaint_toolbar()
        return True
    if label == "Restore Startup Tools":
        reset_tools()
        path = startup_macros_path()
        if path is not None:
            restore_tools()
        else:
            from pyfiji import fiji_toolset
            seed_slots(fiji_toolset.MACRO_TOOLS)
        repaint_toolbar()
        return True
    if label == "Help...":
        IJ.show_message(
            "Tool Switcher and Loader",
            "Use this drop down menu to switch to alternative\n"
            "macro toolsets or to load additional plugin tools.\n"
            "The toolsets listed in the menu are located\n"
            "in the ImageJ/macros/toolsets folder and the\n"
            "plugin tools are the ones installed in the\n"
            "Plugins>Tools submenu.",
        )
        return True
    if kind == "toolset":
        macros_dir = ij.get_directory("macros")
        if macros_dir:
            if label.endswith(" "):
                path = os.path.join(macros_dir, "toolsets", label[:-1] + ".ijm")
            else:
                path = os.path.join(macros_dir, "toolsets", label + ".txt")
            if os.path.isfile(path):
                macro_installer.MacroInstaller().install_file(path)
                repaint_toolbar()
                return True
    return False


def macro_tool_icons():
    """The `{slot: (icon, has_menu)}` `draw_toolbar` takes, read off the slot arrays.

    **`has_menu` has two provenances now and the split is the honest part.**
    `Toolbar.java:576-578` — `if (menus[tool]!=null && menus[tool].getItemCount()>0)
    drawTriangle(15,16)` — is the only thing that puts the "more modes" marker on a custom
    slot, so a slot has a triangle exactly when something built it a popup. For a tool a
    **macro set installed**, that something is `install_menu` and this is a derivation. For
    a tool `seed_slots` put there, the popup cannot be built — see that function — and the
    answer is `pyfiji.fiji_toolset.MACRO_TOOLS`' third field, measured off the pixels of a
    running Fiji.

    The derivation and the measurement agree where both exist, which is worth stating
    because it is the only check either has: the three seeded tools `MACRO_TOOLS` records
    as `True` are exactly the three whose names end `Menu Tool`, and `install_menu` builds
    a popup for exactly the names that end `Menu Tool` (`add_tool:1786`).

    Keyed by **strip index**, which is `tool_index` of the id — `fiji_toolset`'s own
    warning, and the reason this function exists rather than the caller indexing `icons`.
    """
    out = {}
    for tool in range(CUSTOM1, get_num_tools() - 1):
        if icons[tool] is None:
            continue
        menu = tool_menus[tool]
        has_menu = ((menu is not None and menu.item_count > 0)    # :576
                    or tool in seeded_menus)
        out[tool_index(tool)] = (icons[tool], has_menu)
    return out


def name_at(slot):
    """The declared name in a **strip slot**, or `None` — `Toolbar.showMessage`'s
    `names[tool]!=null` test (`:617`) from the drawing side's index space.

    `fiji_toolset.name_at` is the same accessor over the measured constant, and
    `ui/toolbar.py` has stopped reading that one: a slot's name is now whatever the last
    macro set put there.
    """
    tool = custom_tool_at(slot)
    if not CUSTOM1 <= tool < get_num_tools() - 1:
        return None
    return names[tool]


def seed_slots(toolset):
    """NOT ij1's — fill the slot arrays from a measured `{slot: (name, icon, has_menu)}`.

    `Toolbar.installStartupTools()` (`:1986-2006`) is what fills these slots in a running
    Fiji: it reads seven `toolbar.tool0N` preferences and re-installs each tool by name
    out of `macros/toolsets/`, `ij.plugin.tool.*` or the plugins tree. PyFiji writes no
    preferences (ADR 0011) and has no toolsets tree, so the *output* of that method is
    what `pyfiji.fiji_toolset.MACRO_TOOLS` measured off the live arrays and this is how it
    is installed.

    It is spelled as a seed rather than as a constant the painter reads because the point
    of `add_macro_tool` is that these slots are **state**: `Magic Montage Tools` calls
    `reset_tools` and overwrites all seven, exactly as it does in Fiji, and a painter
    reading a constant could not show that.

    **`has_menu` is kept as a measurement and the route that would derive it is priced.**
    A seeded tool has no `newMenu` declaration behind it, so `install_menu` cannot build
    its popup and `tool_menus` stays empty — which would take the "more modes" triangle
    off the three Menu tools and make
    `tests/test_toolbar_vs_fiji.py::test_menu_tool_ink_extents_match_fiji_on_every_edge_but_the_left`
    disagree with the captured strip by five pixels of right extent and eight of bottom.
    So the third field goes into `seeded_menus` and `macro_tool_icons` reads it.

    What it would take to derive it instead, measured rather than guessed: ij1 reaches
    those three through `installStartupTools:1993` -> `installBuiltinTool:2054-2058` ->
    `installMacroFromJar("/macros/DeveloperMenuTool.txt")` and its two siblings, which are
    634, 663 and 554 bytes in `build/ij1src/ImageJ-1.54p/macros/` and each declare the
    `newMenu` their popup is. Shipping those three the way `MagicMontageTools.txt` is
    shipped would make all three triangles derivations — and would not finish the job,
    because `Pencil Tool` and `Paintbrush Tool` are `ij.plugin.tool.BrushTool`, a Java
    class with no macro file, and `installStartupTools` reads seven preferences this port
    does not write. A declared debt with a price on it, which is #324's arrangement.
    """
    reset_tools()
    for slot, (name, icon, has_menu) in toolset.items():
        tool = custom_tool_at(slot)
        names[tool] = name
        icons[tool] = icon
        if has_menu:
            seeded_menus.add(tool)


def reset_slots():
    """NOT ij1's — `reset_tools` plus the scalars, for a test that must not decide
    the next one's outcome. `macro_installer.reset` carries the same note for the same
    reason: a JVM is one session and a pytest process is not.
    """
    global n_extra_tools, legacy_mode, _current, _previous_tool, _disable_recording
    global do_not_save_prefs, installing_startup_tool, ps
    global oval_type, rect_type, arrow_mode, line_type, MULTI_POINT_MODE

    n_extra_tools = 0
    legacy_mode = False
    _current = RECTANGLE
    _previous_tool = RECTANGLE
    _disable_recording = False
    do_not_save_prefs = False
    installing_startup_tool = False
    ps = (TOOLBAR_W, TOOLBAR_H)
    oval_type = OVAL_ROI
    rect_type = RECT_ROI
    arrow_mode = False
    line_type = LINE
    MULTI_POINT_MODE = prefs.bit(prefs.MULTI_POINT_MODE_BIT)
    seeded_menus.clear()
    for i in range(MAX_TOOLS):
        names[i] = None
        icons[i] = None
        tool_runners[i] = None
        tool_menus[i] = None
    # `Toolbar.java:143-144` again: those two are the constructor's and a fresh `Toolbar`
    # has them, so a helper standing in for "a fresh JVM" must leave them set.
    names[NUM_TOOLS - 1] = '"More Tools" menu (switch toolsets or add tools)'   # :143
    icons[NUM_TOOLS - 1] = MORE_TOOLS_ICON                      # :144


def add_macro_tool(name, installer, id=None):
    """`Toolbar.addMacroTool`, both overloads — `Toolbar.java:1825-1849` (a **set**, with
    the tool's index in it) and `:1861-1882` (a **single** tool).
    """
    global macro_installer, do_not_save_prefs

    custom1_name = names[CUSTOM1]                               # :1863
    if id == 0:                                                 # :1827
        reset_tools()                                           # :1828
        if name.startswith("Unused"):                           # :1829-1830
            return
    if name.endswith(" Built-in Tool"):                         # :1832
        short_name = name[:-14]                                 # :1833
        do_not_save_prefs = True                                # :1834
        try:
            ok = install_builtin_tool(short_name)               # :1835
            if not ok:                                          # :1836
                from pyfiji.ij1 import menus
                commands = menus.get_commands()                 # :1837
                if commands is not None and short_name in commands:  # :1838
                    from pyfiji.ij1.ij import IJ
                    IJ.run(short_name)                          # :1839
        finally:
            do_not_save_prefs = False                           # :1841
        return                                                  # :1842
    macro_installer = installer                                 # :1844, :1864
    try:
        tool = add_tool(name, adding_single_tool=id is None)    # :1845, :1866
    finally:
        macro_installer = None                                  # :1846, :1868
    if tool == -1:                                              # :1847, :1869
        return
    from pyfiji.ij1 import macro_tool_runner

    tool_runners[tool] = macro_tool_runner.MacroToolRunner(installer)   # :1848, :1870
    if id is not None:
        return
    if " Menu Tool" not in name:                                # :1871
        if tool_menus[tool] is not None:                        # :1872-1873
            tool_menus[tool].remove_all()
        if not installing_startup_tool:                         # :1874
            set_tool(tool)                                      # :1875
    if (tool - CUSTOM1) > 0 or custom1_name is None:            # :1879
        set_prefs(tool)                                         # :1880


def set_prefs(tool_id):
    """`Toolbar.setPrefs(int)`, `Toolbar.java:1884-1900` — persist tool name to `toolbar.tool0N`."""
    if do_not_save_prefs:                                       # :1885
        return
    name = names[tool_id]
    ok = is_built_in_tool(name)                                 # :1887
    prefs_name = name                                           # :1888
    if not ok and name is not None:                             # :1889
        i = name.find(" (")                                     # :1891
        if i > 0:                                               # :1892
            prefs_name = name[:i]                               # :1893-1894
    index = tool_id - CUSTOM1                                   # :1897
    key = f"{TOOL_KEY}{(index // 10) % 10}{index % 10}"         # :1898
    prefs.set_string(key, prefs_name)                           # :1899


def is_built_in_tool(name):
    """`Toolbar.isBuiltInTool(String)`, `Toolbar.java:1902-1912`."""
    if name is None:
        return False
    for tool in BUILT_IN_TOOLS2:                                # :1903-1906
        if name == tool:
            return True
    for tool in BUILT_IN_TOOLS:                                 # :1907-1910
        if name.startswith(tool):
            return True
    return False                                                # :1911


class PlugInTool:
    """`ij.plugin.tool.PlugInTool`, `PlugInTool.java:8-56`."""

    def run(self, arg=""):                                      # :10-12
        add_plug_in_tool(self)

    def get_tool_name(self):                                    # :31-33
        return type(self).__name__.replace("_", " ")

    def get_tool_icon(self):                                    # :39-46
        letter = self.get_tool_name()
        ch = letter[0] if letter else "P"
        return "C037T5f16" + ch

    def show_options_dialog(self):                              # :48-49
        pass

    def run_macro_tool(self, name):                             # :52
        pass

    def run_menu_tool(self, name, command):                     # :53
        pass

    def get_macro_program(self):                                # :54
        return None


class ArrowTool(PlugInTool):
    """`ij.plugin.tool.ArrowTool`, `ArrowTool.java:55-66`."""

    def show_options_dialog(self):
        from pyfiji.ij1 import executer
        executer.do_command("Arrow Tool...")

    def get_tool_icon(self):
        return "C037L0ff0L74f0Lb8f0L74b8"

    def get_tool_name(self):
        return "Arrow Tool"


class OverlayBrushTool(PlugInTool):
    """`ij.plugin.tool.OverlayBrushTool`, `OverlayBrushTool.java:152-158`."""

    def get_tool_name(self):
        return "Overlay Brush Tool"

    def get_tool_icon(self):
        return "C037La077Ld098L6859L4a2fL2f4fL3f99L5e9bL9b98L6888L5e8dL888cC123P2f7f9ebdcaf70"


class PixelInspectionTool(PlugInTool):
    """`ij.plugin.tool.PixelInspectionTool`, `PixelInspectionTool.java:99-105`."""

    def get_tool_name(self):
        return "Pixel Inspection Tool"

    def get_tool_icon(self):
        return "Cb00T3b09PT8b09xC037L2e0cL0c02L0220L20d0Pd0f2fcde2e0BccP125665210"


class BrushTool(PlugInTool):
    """`ij.plugin.tool.BrushTool`, `BrushTool.java:38-46,223-236`."""

    def __init__(self):
        self.is_pencil = False

    def run(self, arg=""):
        self.is_pencil = (arg == "pencil")
        add_plug_in_tool(self)

    def get_tool_name(self):
        return "Pencil Tool" if self.is_pencil else "Paintbrush Tool"

    def get_tool_icon(self):
        if self.is_pencil:
            return "C037L4990L90b0Lc1c3L82a4Lb58bL7c4fDb4L494fC123L5a5dL6b6cD7b"
        return "N02 C123H2i2g3e5c6b9b9e8g6h4i2i0 C037Lc07aLf09b P2i3e5c6b9b9e8g6h4i2i0"


class RoiRotationTool(PlugInTool):
    """`ij.plugin.tool.RoiRotationTool`, `RoiRotationTool.java:80-90`."""

    def show_options_dialog(self):
        from pyfiji.ij1.ij import IJ
        IJ.log("PlugInTool MouseRoiRotator Peter Haub dipsystems.de 10'2015")

    def get_tool_name(self):
        return "Selection Rotator (press alt or shift to move)"

    def get_tool_icon(self):
        return (
            "C037D06D15D16D24D25D26D27D28D29D2aD33D34D35D36D37D3bD3cD42D43D44D45D46"
            "D47D48D4cD4dDb1Db2Db6Db7Db8Db9DbaDbbDbcDc2Dc3Dc7Dc8Dc9DcaDcbDd4Dd5Dd6"
            "Dd7Dd8Dd9DdaDe8De9Df8CabcD05D14D17D18D19D1aD23D2bD2cD32D3dD41D51D52D53"
            "D54D55D56D57D58Da6Da7Da8Da9DaaDabDacDadDbdDc1DccDd2Dd3DdbDe4De5De6De7"
            "DeaDf9"
        )


#: Built-in `/macros/*Tool.txt` texts from `build/ij1src/ImageJ-1.54p/macros/`
#: for `Toolbar.installMacroFromJar` (`:2050-2065`, `:2078-2083`).
_BUILTIN_TOOL_MACROS = {
    "/macros/FloodFillTool.txt": (
        'var floodType = call("ij.Prefs.get", "tool.flood", "8-connected");\n'
        'var alt = 8;\n'
        'macro "Flood Fill Tool -C037B21P085373b75d0L4d1aL3135L4050L6166D57D77D68D09D94Da7C123Da5La9abLb6bc" {\n'
        '    setupUndo();\n'
        '    getCursorLoc(x, y, z, flags);\n'
        '    if (flags&alt!=0) setColor(getValue("color.background"));\n'
        '    floodFill(x, y, floodType);\n'
        '}\n'
    ),
    "/macros/SprayCanTool.txt": (
        'var width=100, dotSize=1, rate=6;\n'
        "macro 'Spray Can Tool - C123D20D22D24D41D43D62D82Da2C037L93b3D84Dc4L75d5L757f Ld5dfLa7d7LabdbLa9d9LacdcLa7ac' {\n"
        '    setLineWidth(dotSize);\n'
        '}\n'
    ),
    "/macros/DeveloperMenuTool.txt": (
        'var dCmds = newMenu("Developer Menu Tool",\n'
        '   newArray("Record...", "Capture Screen ", "Monitor Memory...", "Find Commands...",\n'
        '   "Search...", "ImageJ Properties", "List Elements", "Debug Mode", "ImageJ Website...",\n'
        '   "-", "Image...", "Hyperstack...", "Macro", "Open...",\n'
        '   "-", "Blobs", "Fly Brain", "HeLa Cells (48-bit RGB)", "Image with Overlay",\n'
        '   "Mitosis (5D stack)", "T1 Head (16-bits)"));\n'
        'macro "Developer Menu Tool - C037T0b14DT9b12eTfb12v" {\n'
        '    cmd = getArgument();\n'
        '    if (cmd=="Debug Mode") setOption("DebugMode", true);\n'
        '    else if (cmd!="-") run(cmd);\n'
        '}\n'
    ),
    "/macros/StacksMenuTool.txt": (
        'var sCmds = newMenu("Stacks Menu Tool",\n'
        '  newArray("Add Slice", "Delete Slice", "Set Slice...",\n'
        '  "-", "3D Project...", "Grouped Z Project...", "Z Project...", "Orthogonal Views", "Plot Z-axis Profile", "Reslice [/]...",\n'
        '  "-", "Images to Stack", "Stack to Images", "Make Montage...",\n'
        '  "-", "Make Substack...", "Stack to Hyperstack...",\n'
        '  "-", "Combine...", "Concatenate...", "Flip Z", "Label...", "Animation Options...",\n'
        '  "-", "T1 Head (2.4M, 16-bits)"));\n'
        'macro "Stacks Menu Tool - C037T0b11ST8b09tTcb09k" {\n'
        '    cmd = getArgument();\n'
        '    if (cmd=="Images to Stack") run(cmd, " ");\n'
        '    else if (cmd!="-") run(cmd);\n'
        '}\n'
    ),
    "/macros/LUTMenuTool.txt": (
        'var lutdir = getDirectory("startup")+"luts"+File.separator;\n'
        'var luts = getLutMenu();\n'
        'var lCmds = newMenu("LUT Menu Tool", luts);\n'
        'macro "LUT Menu Tool - C037T0b10LT6b10UTeb10T" {\n'
        '    cmd = getArgument();\n'
        '    if (cmd!="-") run(cmd);\n'
        '}\n'
        'function getLutMenu() {\n'
        '    list = getList("LUTs");\n'
        '    menu = newArray(3+list.length);\n'
        '    menu[0] = "Invert LUT";\n'
        '    menu[1] = "Apply LUT";\n'
        '    menu[2] = "-";\n'
        '    for (i=0; i<list.length; i++) menu[i+3] = list[i];\n'
        '    return menu;\n'
        '}\n'
    ),
    "/macros/CommandFinderTool.txt": (
        'macro "Command Finder Action Tool - C037T0e17CTce17F" {\n'
        '    run("Find Commands...");\n'
        '}\n'
    ),
    "/macros/RoiMenuTool.txt": (
        'var rCmds = newMenu("ROI Menu Tool",\n'
        '    newArray("Set Default Group...", "Set Default Stroke Width...", "-",\n'
        '    "Set Group of Selected ROIs", "Select Group", "-", "Properties...", "Install Keypad Shortcuts"));\n'
        'macro "ROI Menu Tool - C037T0d15RT8c12oTfc12i" {\n'
        '    cmd = getArgument();\n'
        '    if (cmd=="Properties...") run("Properties... ");\n'
        '}\n'
    ),
    "/macros/Label_Tool.txt": (
        'macro "Label Tool (double click for options) - C037o0d55L3d65L65f5T830ca" {\n'
        '    run("Select None");\n'
        '}\n'
    ),
}


def add_plug_in_tool(tool):
    """`Toolbar.addPlugInTool(PlugInTool)`, `Toolbar.java:1925-1942`."""
    global installing_startup_tool

    name_and_icon = f"{tool.get_tool_name()} - {tool.get_tool_icon()}"  # :1927
    id_ = add_tool(name_and_icon, adding_single_tool=True)      # :1928-1930
    if id_ != -1:                                               # :1931
        tool_runners[id_] = tool                                # :1932
        if tool_menus[id_] is not None:                         # :1933
            tool_menus[id_].remove_all()                        # :1934
        repaint_tool(id_)                                       # :1935
        if not installing_startup_tool:                         # :1936
            set_tool(id_)                                       # :1937
        else:
            installing_startup_tool = False                     # :1939
        set_prefs(id_)                                          # :1940
    return id_


def get_plug_in_tool():
    """`Toolbar.getPlugInTool()`, `Toolbar.java:1944-1953`."""
    from pyfiji.ij1 import macro_tool_runner

    tool = None
    if _current < len(tool_runners):
        tool = tool_runners[_current]
    if tool is not None and isinstance(tool, macro_tool_runner.MacroToolRunner):
        tool = None
    return tool


def show_source(name):
    """`Toolbar.showSource(String)`, `Toolbar.java:2071-2076`."""
    from pyfiji.ij1.ij import IJ

    if IJ.shift_key_down():                                     # :2072
        IJ.run_plug_in(
            "ij.plugin.BrowserLauncher",
            f"{IJ.URL2}/source/ij/plugin/tool/{name}Tool.java",
        )                                                       # :2073
        IJ.set_key_up(IJ.VK_SHIFT)                              # :2074


def show_code(title, code):
    """`Toolbar.showCode(String, String)`, `Toolbar.java:2085-2090`."""
    from pyfiji.ij1 import editor
    from pyfiji.ij1.ij import IJ

    ed = editor.Editor()                                        # :2086
    ed.set_size(550, 450)                                       # :2087
    ed.create(title, code)                                      # :2088
    IJ.set_key_up(IJ.VK_SHIFT)                                  # :2089


def install_macro_from_jar(path):
    """`Toolbar.installMacroFromJar(String)`, `Toolbar.java:2078-2083`."""
    from pyfiji.ij1 import macro_installer
    from pyfiji.ij1.ij import IJ

    mi = macro_installer.MacroInstaller()
    if IJ.shift_key_down():                                     # :2079
        text = mi.open_from_ij_jar(path) or _BUILTIN_TOOL_MACROS.get(path)
        if text is not None:
            show_code(path, text)                               # :2080
        return
    if mi.open_from_ij_jar(path) is not None:
        mi.install_from_ij_jar(path)                            # :2082
    elif path in _BUILTIN_TOOL_MACROS:
        text = _BUILTIN_TOOL_MACROS[path]
        if "Tools" in path or path.endswith("MenuTool.txt+"):
            mi.install(text)
        else:
            mi.install_single_tool(text)


def install_builtin_tool(label):
    """`Toolbar.installBuiltinTool(String)`, `Toolbar.java:2022-2069`."""
    ok = True                                                   # :2024
    if label.startswith("Arrow"):                               # :2026
        tool = ArrowTool()                                      # :2027
        tool.run("")                                            # :2028
        show_source("Arrow")                                    # :2029
    elif label.startswith("Overlay Brush"):                     # :2030
        tool = OverlayBrushTool()                               # :2031
        tool.run("")                                            # :2032
        show_source("OverlayBrush")                             # :2033
    elif label.startswith("Pixel Inspect"):                     # :2034
        tool = PixelInspectionTool()                            # :2035
        tool.run("")                                            # :2036
        show_source("PixelInspection")                          # :2037
    elif label.startswith("Brush") or label.startswith("Paintbrush"):  # :2038
        tool = BrushTool()                                      # :2039
        tool.run("")                                            # :2040
        show_source("Brush")                                    # :2041
    elif label.startswith("Pencil"):                            # :2042
        tool = BrushTool()                                      # :2043
        tool.run("pencil")                                      # :2044
        show_source("Brush")                                    # :2045
    elif label.startswith("Selection Rotator"):                 # :2046
        tool = RoiRotationTool()                                # :2047
        tool.run("")                                            # :2048
        show_source("RoiRotation")                              # :2049
    elif label.startswith("Flood Fill"):                        # :2050
        install_macro_from_jar("/macros/FloodFillTool.txt")     # :2051
    elif label.startswith("Spray Can"):                         # :2052
        install_macro_from_jar("/macros/SprayCanTool.txt")      # :2053
    elif label.startswith("Developer Menu"):                    # :2054
        install_macro_from_jar("/macros/DeveloperMenuTool.txt") # :2055
    elif label.startswith("Stacks Menu"):                       # :2056
        install_macro_from_jar("/macros/StacksMenuTool.txt")    # :2057
    elif label.startswith("LUT Menu"):                          # :2058
        install_macro_from_jar("/macros/LUTMenuTool.txt")       # :2059
    elif label.startswith("Command Finder"):                    # :2060
        install_macro_from_jar("/macros/CommandFinderTool.txt") # :2061
    elif label.startswith("ROI"):                               # :2062
        install_macro_from_jar("/macros/RoiMenuTool.txt")       # :2063
    elif label.startswith("Label"):                             # :2064
        install_macro_from_jar("/macros/Label_Tool.txt")        # :2065
    else:
        ok = False                                              # :2067
    return ok                                                   # :2068


def repaint_toolbar():
    """`Toolbar.repaint()`, as `MacroInstaller.install:181` calls it — the whole strip
    rather than `repaint_tool`'s one button, because an install has rewritten seven.

    Null-safe for `get_instance`'s reason: `ij1/` driven by the test suite has no
    `MainWindow` and ij1 under `--headless` has no `instance`.
    """
    if repaint_listener is not None:
        repaint_listener(0, 0, TOOLBAR_W, TOOLBAR_H)


def install_startup_macros_tools():
    """`Toolbar.installStartupMacrosTools()`, `Toolbar.java:2101-2104`.

        String customTool0 = Prefs.get(Toolbar.TOOL_KEY+"00", "");
        return customTool0.equals("") || Character.isDigit(customTool0.charAt(0));

    **This is why Fiji's toolbar is not `StartupMacros.fiji.ijm`'s four built-in tools.**
    `MacroInstaller.installFile` consults it before letting the startup macro set take the
    slots (`:249-250`), and it answers *false* on any install whose `toolbar.tool00`
    preference names a tool — which the measured install's does, since
    `fiji_toolset.MACRO_TOOLS` records `Developer Menu Tool` in slot 13. So the startup
    set installs its **menu rows** and not its tools, and `installStartupTools` puts the
    preferences' tools in afterwards.

    The digit test is a version string: ij1 wrote a number into that key before 1.43, and
    a key holding one is treated as empty.
    """
    # `Prefs.get(String,String)` is `getString` plus a null check (`Prefs.java:753-759`),
    # and `prefs.get_string` is that method's other half — so the default lives here.
    custom_tool_0 = prefs.get_string(TOOL_KEY + "00") or ""     # :2102
    return custom_tool_0 == "" or custom_tool_0[0].isdigit()    # :2103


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


# --------------------------------------------------------------------------
# The two colours a macro can write — Toolbar.java:933-999
# --------------------------------------------------------------------------
def get_foreground_color():
    """`Toolbar.getForegroundColor()`, `Toolbar.java:933-935` — `return foregroundColor`.

    A function over the module constant rather than the constant itself, because
    `set_foreground_color` below rebinds it and a caller holding the old binding would
    read a stale colour. Every reader in `ij1/` that was written before
    [#612](https://github.com/aseeber/PyFiji/issues/612) reads `FOREGROUND_COLOR`
    directly and is correct *only* while nothing writes it, which is the shape #612 broke.
    """
    return FOREGROUND_COLOR                                     # :934


def set_foreground_color(c):
    """`Toolbar.setForegroundColor(Color)`, `Toolbar.java:937-955`.

        if (c==null) return;
        foregroundColor = c;
        foregroundValue = Double.NaN;
        IJ.notifyEventListeners(IJEventListener.FOREGROUND_COLOR_CHANGED);
        if (instance==null) return;
        repaintTool(DROPPER);
        for (int i=CUSTOM1; i<=instance.getNumTools()-2; i++) {
            if (instance.icons[i]!=null && instance.icons[i].contains("C123"))
                repaintTool(i);
        }
        ColorPicker.update();
        if (!IJ.isMacro()) setRoiColor(c);
        ImagePlus imp = WindowManager.getCurrentImage();
        if (imp!=null) imp.getProcessor().fillColorSet(false);

    **FOUR OF THE FIVE THINGS `ij1/color_picker.py` PRICED ON THIS METHOD SIT BELOW AN
    EARLY RETURN.** That module's `NOT_TRANSCRIBED` sentence (`color_picker.py:49-57`)
    named *"a toolbar repaint over every icon whose string contains `C123`, a
    `ColorPicker.update()` call back into this window, `setRoiColor` and two
    `IJEventListener` notifications"* as the reason the setter could not be half-built —
    and `:943-944`'s `if (instance==null) return` is **above all of them except the
    notify**. So a port with no toolbar widget runs exactly three statements of this
    method, and the sentence was pricing an arm its own caller cannot enter. The
    `C123` loop, `ColorPicker.update`, `setRoiColor` and `fillColorSet` are transcribed
    here anyway, because `ui/toolbar.Toolbar.__init__` installs `repaint_listener` and a
    PyFiji with a window *does* have an instance.

    **`setRoiColor` is `!IJ.isMacro()`-guarded (`:951`)**, so the one door this port
    opened to the method — the macro built-in `setForegroundColor(r,g,b)` — can never
    reach it. It is the second statement in this file whose guard makes it unreachable
    from the caller that pays for it, and it is written out rather than skipped so that a
    future non-macro caller finds it.

    NOT TRANSCRIBED: `:954`'s `ImageProcessor.fillColorSet(false)`. ADR 0007 has no
    processor object to carry the flag, and `image_processor` is module functions over a
    frozen `Plane`; `fillColorSet` exists in ij1 to tell `ImageProcessor.fill` whether the
    drawing colour was set explicitly or inherited, which is a *latch*, and
    `functions.Functions` holds this port's only latch of that kind.
    """
    global FOREGROUND_COLOR, FOREGROUND_VALUE

    from pyfiji.ij1 import color_picker
    from pyfiji.ij1.event_listener import FOREGROUND_COLOR_CHANGED
    from pyfiji.ij1.ij import IJ

    if c is None:                                               # :938-939
        return
    FOREGROUND_COLOR = c                                        # :940
    FOREGROUND_VALUE = float("nan")                             # :941
    IJ.notify_event_listeners(FOREGROUND_COLOR_CHANGED)         # :942
    if get_instance() is None:                                  # :943-944
        return
    repaint_tool(DROPPER)                                       # :945
    # `:946`'s bound is `getNumTools()-2` **inclusive**, which is `get_num_tools()-1`
    # exclusive — one slot short of `reset_tools`' own `get_num_tools()-1`, because that
    # one is already exclusive. Two loops over the custom range with bounds that look
    # alike and are not; the More-Tools slot is outside both.
    for i in range(CUSTOM1, get_num_tools() - 1):               # :946
        if icons[i] is not None and "C123" in icons[i]:          # :947
            repaint_tool(i)                                     # :948
    color_picker.update()                                       # :950
    if not IJ.is_macro():                                       # :951
        set_roi_color(c)
    # `:952-954` — see the docstring; `fillColorSet` has no field to write here.


def get_background_color():
    """`Toolbar.getBackgroundColor()`, `Toolbar.java:957-959`."""
    return BACKGROUND_COLOR                                     # :958


def set_background_color(c):
    """`Toolbar.setBackgroundColor(Color)`, `Toolbar.java:961-969`.

        if (c!=null) {
            backgroundColor = c;
            backgroundValue = Double.NaN;
            repaintTool(DROPPER);
            ColorPicker.update();
            IJ.notifyEventListeners(IJEventListener.BACKGROUND_COLOR_CHANGED);
        }

    **The twin is not symmetric and three of the differences matter.** This one has no
    `instance==null` guard at all, so `repaintTool` and `ColorPicker.update` run on every
    call and each carries its own null test; it notifies *after* painting where the
    foreground setter notifies *before*; and it has no `C123` loop, no `setRoiColor` and
    no `fillColorSet`. A reader who assumed the pair were one method written twice would
    get the event order wrong, which is the one of the three an `IJEventListener` can see.
    """
    global BACKGROUND_COLOR, BACKGROUND_VALUE

    from pyfiji.ij1 import color_picker
    from pyfiji.ij1.event_listener import BACKGROUND_COLOR_CHANGED
    from pyfiji.ij1.ij import IJ

    if c is not None:                                           # :962
        BACKGROUND_COLOR = c                                    # :963
        BACKGROUND_VALUE = float("nan")                         # :964
        repaint_tool(DROPPER)                                   # :965
        color_picker.update()                                   # :966
        IJ.notify_event_listeners(BACKGROUND_COLOR_CHANGED)     # :967


def set_foreground_value(value):
    """`Toolbar.setForegroundValue(double)`, `Toolbar.java:977-984`.

        if (value>=0) {
            int v = (int)value;
            if (v>255) v=255;
            setForegroundColor(new Color(v,v,v));
        }
        foregroundValue = value;

    **The last line is outside the `if`**, so `setForegroundValue(-1)` sets the *value* to
    -1 without touching the colour, and the colour setter it would have called is the one
    statement that puts the value back to NaN. That is how ij1 spells *"grayscale fill is
    off"*: a negative value is a sentinel `ImageProcessor.setGlobalForegroundColor:466`
    reads, not an error.

    **`(int)value` truncates toward zero and the clamp is only at the top** (`:979-980`),
    so 255.9 is 255 twice over and 1e10 is 255, while a value between 0 and 1 is 0.
    """
    global FOREGROUND_VALUE

    if value >= 0:                                              # :978
        v = int(value)                                          # :979
        if v > 255:                                             # :980
            v = 255
        set_foreground_color((v, v, v))                         # :981
    FOREGROUND_VALUE = value                                    # :983


def set_background_value(value):
    """`Toolbar.setBackgroundValue(double)`, `Toolbar.java:992-999` — the twin, and this
    pair *is* symmetric where the colour setters above are not."""
    global BACKGROUND_VALUE

    if value >= 0:                                              # :993
        v = int(value)                                          # :994
        if v > 255:                                             # :995
            v = 255
        set_background_color((v, v, v))                         # :996
    BACKGROUND_VALUE = value                                    # :998


def set_roi_color(c):
    """`Toolbar.setRoiColor(Color)`, `Toolbar.java:1001-1009` — private, and its only
    caller is `set_foreground_color`'s `!IJ.isMacro()` arm.

        ImagePlus imp = WindowManager.getCurrentImage();
        if (imp==null) return;
        Roi roi = imp.getRoi();
        if (roi!=null && (roi.isDrawingTool()))
            { roi.setStrokeColor(c); imp.draw(); }

    `Roi.isDrawingTool()` is `:2654-2657` — true for an arrow, a brush-made ROI or a text
    ROI and false for every selection a drag makes, so changing the foreground colour
    recolours a *drawing* and leaves a selection alone.

    NOT TRANSCRIBED: `:1007`'s `imp.draw()`, which is `ImagePlus.draw` — the same name
    `image_plus.set_roi`'s own sentence declares absent, and for the same reason.
    """
    from pyfiji.ij1.window_manager import WindowManager

    imp = WindowManager.current_image                           # :1002
    if imp is None:                                             # :1003
        return
    roi = imp.roi                                               # :1004
    if roi is not None and roi.is_drawing_tool():               # :1005
        roi.stroke_color = c                                    # :1006
        # `:1007`'s `imp.draw()` — see the docstring.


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
    width = TOOLBAR_W + n_extra_tools * BUTTON_WIDTH
    num_buttons = NUM_BUTTONS + n_extra_tools
    more_idx = MORE_TOOLS_INDEX + n_extra_tools
    p.set_antialias(False)
    p.set_color(BACKGROUND)
    p.fill_rect(0, 0, width, TOOLBAR_H)
    for index in range(num_buttons):
        if index == GAP_INDEX:
            continue
        _bevel(p, button_x(index), 1, BUTTON_WIDTH, BUTTON_HEIGHT - 1,
               raised=(index != current_tool))
    p.set_antialias(True)
    for index in range(num_buttons):
        if index == GAP_INDEX:
            continue
        ox = (index * BUTTON_WIDTH + OFFSET
              - (BUTTON_WIDTH - GAP_SIZE if index > GAP_INDEX else 0))
        oy = OFFSET
        if index == current_tool:          # Toolbar.java:349 — if (down[tool]) { x++; y++;}
            ox += 1
            oy += 1
        if index == more_idx:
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
        elif k == "RRECT":
            if hasattr(p, "draw_round_rect"):
                p.draw_round_rect(ix + op[1], iy + op[2], op[3], op[4], op[5], op[6])
            else:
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

    **It goes through `installFile` now, which is what `installStartupMacros:1628` calls**
    — [#615](https://github.com/aseeber/PyFiji/issues/615). For 550 tickets this read the
    file itself and called `install` directly, which was indistinguishable while the
    toolbar block was unwritten and is not any more: `installFile:249-250` clears
    `installTools` when `Toolbar.installStartupMacrosTools()` says the preferences have
    already claimed the slots, and the measured install's `toolbar.tool00` does say so.
    Without that statement, installing Fiji's startup set would have sent its four
    `… Built-in Tool` macros into `add_macro_tool`'s `installBuiltinTool` refusal, and the
    row that revealed it is one in another submenu entirely.

    `resetTools` (`:1607`, called by `installStartupMacros` before the ladder) and
    `installStartupTools` are the toolbar's half: the first is now built and the second is
    `seed_slots`, which `ui/toolbar.py` calls at construction. Neither is called from
    here, because this function is `restoreTools`' half of the pair and the measured
    toolset is already in the slots by the time any row runs.
    """
    from pyfiji.ij1 import macro_installer, menus
    path = startup_macros_path()                            # :1602 → :1608-1620
    if path is None:
        return []
    rows = macro_installer.MacroInstaller().install_file(path)   # :1628
    menus.bump_macro_count(len(menus.macro_names()))
    return rows
