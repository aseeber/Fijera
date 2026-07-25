"""PROTOTYPE — the ij1 appearance spec, toolkit-agnostic.

Throwaway support code for the toolkit bake-off (PyFiji issue #4). Every number
here is transcribed from ImageJ1 1.54u at commit 4c4975d, cited inline, and
constrained to the *Windows* branch per docs/adr/0001-fidelity-target.md.

Nothing in here imports a GUI toolkit. Each run_<toolkit>.py supplies a Painter
(see PAINTER PROTOCOL below) and calls draw_toolbar() / draw_roi(), so all four
prototypes render from identical instructions and the only variable is the
toolkit adapter. Adapter awkwardness is the measurement.
"""

import numpy as np

# --------------------------------------------------------------------------
# Colours
# --------------------------------------------------------------------------
# ImageJ.java:83 — the one grey, reused for frame, status panel, progress bar.
BACKGROUND = (237, 237, 237)
# ImageWindow.java:79-82 — Windows branch: white, not the grey Linux gets.
IMAGE_WINDOW_BG = (255, 255, 255)
IMAGE_WINDOW_FG = (0, 0, 0)

# Toolbar.java:121-126. `brighter` is gray.brighter(); 228/0.7 overflows, so it
# saturates to pure white. Hard-coded per the inventory's warning that Java's
# brighter()/darker() are not portable arithmetic.
TB_GRAY = (228, 228, 228)          # raised face
TB_BRIGHTER = (255, 255, 255)      # raised top/left bevel, pressed bottom/right
TB_DARKER = (180, 180, 180)        # pressed face
TB_EVEN_DARKER = (110, 110, 110)   # raised bottom/right bevel, pressed top/left
TB_TRIANGLE = (150, 0, 0)          # "has more modes" marker
TB_TOOL = (0, 25, 45)              # icon strokes

# ProgressBar.java:24-27 — trough interior, and the two bevel colours derived
# from #EDEDED. darker() -> #A5A5A5, brighter() saturates to white.
PB_FILL = (204, 204, 255)
PB_BEVEL_DARK = (165, 165, 165)
PB_BEVEL_LIGHT = (255, 255, 255)
PB_BAR = (128, 128, 128)

ROI_COLOR = (255, 255, 0)          # Roi.java:74 — static, solid, 1 px. No ants.
HANDLE_OUTER = (0, 0, 0)           # Roi.java:1444-1486
HANDLE_INNER = (255, 255, 255)

# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------
# Toolbar.java:57-65. gapSize is never scaled; at scale 1.0 none of it matters.
BUTTON_WIDTH = 30
BUTTON_HEIGHT = 31
GAP_SIZE = 9
OFFSET = 7
NUM_BUTTONS = 21
GAP_INDEX = 12                     # position 12 is dead space, x 360-368
# Toolbar.java:163 — buttonWidth*NUM_BUTTONS - (buttonWidth-gapSize)
TOOLBAR_W = BUTTON_WIDTH * NUM_BUTTONS - (BUTTON_WIDTH - GAP_SIZE)   # 609
TOOLBAR_H = BUTTON_HEIGHT                                            # 31

PROGRESS_W, PROGRESS_H = 120, 20   # ProgressBar.java:14-15

MENU_FONT_SIZE = 15               # Menus.java:80 — the Windows default
STATUS_FONT_SIZE = 13             # ImageJ.java:179 — (int)(13*guiScale)
UI_FONT_SIZE = 12                 # ImageJ.SansSerif12
# Menus.java:1699 asks for "SanSerif" (sic) and silently gets Dialog. Issue #9
# pins the physical faces; the bake-off only records what it used.
MENU_FONT_FAMILY = "MS Sans Serif"   # closest stand-in for AWT's Dialog on Win
UI_FONT_FAMILY = "Arial"             # SansSerif -> Arial on Windows JDKs

# ImageWindow.java:18-21, 40
MIN_WIDTH, MIN_HEIGHT = 128, 32
HGAP = VGAP = 5
TEXT_GAP = 11                      # the info-line band, not a widget

# ImageCanvas.java:811-814 — exact, 23 entries.
ZOOM_LEVELS = [1 / 72, 1 / 48, 1 / 32, 1 / 24, 1 / 16, 1 / 12, 1 / 8, 1 / 6,
               1 / 4, 1 / 3, 1 / 2, 0.75, 1.0, 1.5, 2, 3, 4, 6, 8, 12, 16, 24, 32]


def higher_zoom(mag):
    for z in ZOOM_LEVELS:
        if z > mag + 1e-9:
            return z
    return 32.0


def lower_zoom(mag):
    for z in reversed(ZOOM_LEVELS):
        if z < mag - 1e-9:
            return z
    return 1 / 72


def initial_mag(img_w, img_h, screen_w, screen_h, xbase=0, ybase=0):
    """ImageWindow.setLocationAndSize, :221-227 — step down the zoom ladder
    until the window fits the screen. Note `>=` on the height test but `>` on
    the width. A 2048^2 image on a 2560x1440 desktop therefore opens at 50%,
    not 100%, and the title bar reads " (50%)"."""
    mag = 1.0
    while xbase + img_w * mag > screen_w or ybase + img_h * mag >= screen_h:
        m2 = lower_zoom(mag)
        if m2 == mag:
            break
        mag = m2
    return mag


# --------------------------------------------------------------------------
# Coordinate transforms — ImageCanvas.java:677-726
# --------------------------------------------------------------------------
# int() truncates toward zero, matching Java's (int) cast. math.floor and // do
# NOT: at mag 1.0, off_screen_x(-1) must be srcRect.x, the same pixel as sx=0.
# Trap #3 in the inventory.

def off_screen_x(src_x, sx, mag):
    """Nearest pixel *centre* — hit-testing and pixel readout."""
    return src_x + int(sx / mag)


def off_screen_x2(src_x, sx, mag):
    """Nearest pixel *border* — ROI geometry. Java Math.round = floor(x+0.5),
    which is NOT Python's banker's round()."""
    return src_x + int(np.floor(sx / mag + 0.5))


def screen_x(src_x, ox, mag):
    return int((ox - src_x) * mag)


def adjust_source_rect(new_mag, cx, cy, dst_w, dst_h, img_w, img_h):
    """ImageCanvas.java:872-884. The w++ correction guarantees the blit covers
    the whole canvas; dropping it leaves a 1 px unpainted seam."""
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
# Tool icons — transcribed verbatim from Toolbar.drawButton, Toolbar.java:355-475
# --------------------------------------------------------------------------
# Op vocabulary mirrors ij1's own drawing helpers so the transcription stays
# checkable against source:
#   ('OFF', dx, dy)          xOffset/yOffset, relative to the icon origin
#   ('M', x, y) ('D', x, y)  pen move / line-to, offset-relative (m()/d())
#   ('PL', *pts)             drawPolyline, offset-relative
#   ('PG', *pts)             fillPolygon, offset-relative
#   ('DOT', x, y)            fillRect(x, y, 1, 1)
#   ('DDOT', x, y)           fillRect(x, y, 2, 2)   (drawDot)
#   ('RECT'|'OVAL', x, y, w, h)   origin-relative; span w+1 px like Java
#   ('TRI', x, y)            the 3-row red triangle, offset-relative
#   ('C', (r, g, b))         setColor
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
    # DROPPER: the fg/bg swatch is drawn first in absolute icon coords, then the
    # dropper glyph over it. Toolbar.java:448-468.
    11: [("C", None), ("FILL", 2, 3, 15, 16),          # None = background colour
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
# Toolbar.java:144 — the ">>" More Tools button, icon string "C900T0d18>T6d18>"
MORE_TOOLS_INDEX = NUM_BUTTONS - 1     # 20
MORE_TOOLS_COLOR = (144, 0, 0)         # C900 -> (9,0,0)*16

TOOL_NAMES = ["Rectangle", "Oval", "Polygon", "Freehand", "Line", "Angle",
              "Point", "Wand", "Text", "Magnifier", "Hand", "Dropper"]
# Toolbar.showMessage, Toolbar.java:598-612 — kept verbatim, including the
# "alt or long click" hints that no longer match any Alt check in 1.54u.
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


def button_x(index):
    """Toolbar.java:338-345 — custom slots shift left by buttonWidth-gapSize."""
    x = index * BUTTON_WIDTH + 1
    if index > GAP_INDEX:
        x -= BUTTON_WIDTH - GAP_SIZE
    return x


def tool_at(x):
    """Toolbar.tool_at — returns None inside the 9 px dead gap at 360-368."""
    if BUTTON_WIDTH * GAP_INDEX <= x < BUTTON_WIDTH * GAP_INDEX + GAP_SIZE:
        return None
    index = x // BUTTON_WIDTH if x < BUTTON_WIDTH * GAP_INDEX else \
        (x + (BUTTON_WIDTH - GAP_SIZE)) // BUTTON_WIDTH
    return int(index)


# --------------------------------------------------------------------------
# PAINTER PROTOCOL
# --------------------------------------------------------------------------
# Each adapter implements, in *Java* semantics — this is where toolkits diverge:
#   set_color(rgb)
#   fill_rect(x, y, w, h)        exactly w x h device pixels
#   draw_line(x1, y1, x2, y2)    inclusive of both endpoints
#   draw_rect(x, y, w, h)        spans w+1 x h+1 px, like java.awt drawRect
#   draw_oval(x, y, w, h)        ditto
#   draw_polyline(pts)           open path, 1 px
#   fill_polygon(pts)
#   draw_string(s, x, y)         x = left, y = BASELINE (Java convention)

def _aa(p, on):
    """Optional: ij1 draws the toolbar with KEY_ANTIALIASING ON, but Java2D's
    default KEY_STROKE_CONTROL is STROKE_NORMALIZE, which snaps thin
    axis-aligned strokes to pixel centres. The net effect is *crisp bevels and
    smoothed diagonals* in the same pass. A toolkit that cannot separate the two
    gets one of them wrong. Adapters that can't honour this simply omit the
    method, and which ones omit it is the measurement."""
    fn = getattr(p, "set_antialias", None)
    if fn:
        fn(on)


def draw_toolbar(p, current_tool=0, fg=(255, 255, 255), bg=(0, 0, 0)):
    """Shared toolbar painter. Identical instruction stream for every toolkit."""
    _aa(p, False)
    p.set_color(BACKGROUND)
    p.fill_rect(0, 0, TOOLBAR_W, TOOLBAR_H)
    for index in range(NUM_BUTTONS):
        if index == GAP_INDEX:
            continue                      # the dead 9 px
        _bevel(p, button_x(index), 1, BUTTON_WIDTH, BUTTON_HEIGHT - 1,
               raised=(index != current_tool))
    _aa(p, True)
    for index in range(NUM_BUTTONS):
        if index == GAP_INDEX:
            continue
        down = index == current_tool
        ox = (index * BUTTON_WIDTH + OFFSET
              - (BUTTON_WIDTH - GAP_SIZE if index > GAP_INDEX else 0))
        oy = OFFSET
        if down:                          # Toolbar.java:349 — icon nudges +1,+1
            ox += 1
            oy += 1
        if index == MORE_TOOLS_INDEX:
            p.set_color(MORE_TOOLS_COLOR)
            p.draw_string(">>", ox - 3, oy + 13)
        elif index in TOOL_ICONS:
            _icon(p, TOOL_ICONS[index], ox, oy, fg, bg)


def _bevel(p, x, y, w, h, raised):
    """Toolbar.fill3DRect, Toolbar.java:326-338. The four edge lines are
    deliberately asymmetric: left spans the full height, top is inset both
    ends, bottom reaches one further right than top, right stops one short of
    the bottom. Reproduce the asymmetry, not a tidy rectangle."""
    p.set_color(TB_GRAY if raised else TB_DARKER)
    p.fill_rect(x + 1, y + 1, w - 2, h - 2)
    p.set_color(TB_BRIGHTER if raised else TB_EVEN_DARKER)
    p.draw_line(x, y, x, y + h - 1)
    p.draw_line(x + 1, y, x + w - 2, y)
    p.set_color(TB_EVEN_DARKER if raised else TB_BRIGHTER)
    p.draw_line(x + 1, y + h - 1, x + w - 1, y + h - 1)
    p.draw_line(x + w - 1, y, x + w - 1, y + h - 2)


def _icon(p, ops, ix, iy, fg, bg):
    ox, oy = ix, iy
    px = py = 0
    p.set_color(TB_TOOL)
    pending_bg = True                     # dropper: first two Cs are bg, then fg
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
            pts = [(ox + op[1 + 2 * i], oy + op[2 + 2 * i])
                   for i in range((len(op) - 1) // 2)]
            p.draw_polyline(pts)
        elif k == "PG":
            pts = [(ox + op[1 + 2 * i], oy + op[2 + 2 * i])
                   for i in range((len(op) - 1) // 2)]
            p.fill_polygon(pts)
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
            p.set_color(TB_TRIANGLE)
            tx, ty = ox + op[1], oy + op[2]
            p.draw_line(tx, ty, tx + 4, ty)
            p.draw_line(tx + 1, ty + 1, tx + 3, ty + 1)
            p.draw_line(tx + 2, ty + 2, tx + 2, ty + 2)
        elif k == "C":
            c = op[1]
            if c is None:
                p.set_color(bg)
                pending_bg = False
            elif c == "FG":
                p.set_color(fg)
            else:
                p.set_color(c)
    del pending_bg


def draw_progress_bar(p, progress=None):
    """ProgressBar.java:39-57, 134-148. The empty state is a flat #EDEDED fill,
    so the status text has the row to itself — not an empty trough."""
    if progress is None:
        p.set_color(BACKGROUND)
        p.fill_rect(0, 0, PROGRESS_W, PROGRESS_H)
        return
    p.set_color(PB_FILL)
    p.fill_rect(3, 5, 113 - 2, 14 - 2)
    p.set_color(PB_BEVEL_DARK)
    p.draw_line(2, 4, 2, 4 + 13)
    p.draw_line(3, 4, 2 + 111, 4)
    p.set_color(PB_BEVEL_LIGHT)
    p.draw_line(3, 17, 114, 17)
    p.draw_line(114, 4, 114, 16)
    p.set_color(PB_BAR)
    p.fill_rect(3, 5, int(112 * progress), 13)


# --------------------------------------------------------------------------
# ROI + handles — Roi.java:1444-1486
# --------------------------------------------------------------------------
def handle_size_for(w, h, mag):
    """The *drawn* handle size keys off apparent on-screen area, not zoom.
    Thresholds 7500 / 1500 screen px^2. Trap #10."""
    size = w * h * mag * mag
    if size > 7500:
        return 7, 5
    if size > 1500:
        return 5, 3
    return 3, 1


def draw_roi(p, sx, sy, sw, sh, mag, show_handles=True):
    """Static solid 1 px yellow outline plus 8 handles. No dash, no timer —
    animating this would itself be the fidelity bug (trap #1)."""
    p.set_color(ROI_COLOR)
    p.draw_rect(sx, sy, sw, sh)
    if not show_handles:
        return
    outer, inner = handle_size_for(sw / mag, sh / mag, mag)
    for hx, hy in ((sx, sy), (sx + sw // 2, sy), (sx + sw, sy),
                   (sx + sw, sy + sh // 2), (sx + sw, sy + sh),
                   (sx + sw // 2, sy + sh), (sx, sy + sh), (sx, sy + sh // 2)):
        _handle(p, hx, hy, outer, inner)


def _handle(p, x, y, outer, inner):
    x -= outer // 2
    y -= outer // 2
    p.set_color(HANDLE_OUTER)
    p.fill_rect(x, y, outer, outer)
    p.set_color(HANDLE_INNER)
    off = (outer - inner) // 2
    p.fill_rect(x + off, y + off, inner, inner)


# --------------------------------------------------------------------------
# Menus — Menus.addMenuBar, transcribed from the inventory's submenu table
# --------------------------------------------------------------------------
# Labels are primary keys in one flat table, so trailing spaces are load-bearing
# disambiguators ("Install... ", "Text Image... "). Trap #11. Uppercase in the
# shortcut column means Ctrl+Shift.
MENUS = [
    ("File", ["New>", "Open... ^O", "Open Next ^^O", "Open Samples>",
              "Open Recent>", "Import>", "Show Folder>", "-", "Close ^W",
              "Close All ^^W", "Save ^S", "Save As>", "Revert ^^R", "-",
              "Page Setup...", "Print... ^P", "-", "Quit"]),
    ("Edit", ["Undo ^Z", "-", "Cut ^X", "Copy ^C", "Copy to System", "Paste ^V",
              "Paste Control...", "-", "Clear", "Clear Outside", "Fill ^F",
              "Draw ^D", "Invert ^^I", "-", "Selection>", "Options>"]),
    ("Image", ["Type>", "-", "Adjust>", "Show Info... ^I", "Properties... ^^P",
               "Color>", "Stacks>", "Hyperstacks>", "-", "Crop ^^X",
               "Duplicate... ^^D", "Rename...", "Scale... ^E", "Transform>",
               "Zoom>", "Overlay>", "-", "Lookup Tables>"]),
    ("Process", ["Smooth ^^S", "Sharpen", "Find Edges", "Find Maxima...",
                 "Enhance Contrast...", "Noise>", "Shadows>", "Binary>", "Math>",
                 "FFT>", "Filters>", "-", "Batch>", "Image Calculator...",
                 "Subtract Background...", "Repeat Command ^R"]),
    ("Analyze", ["Measure ^M", "Analyze Particles...", "Summarize",
                 "Distribution...", "Label", "Clear Results",
                 "Set Measurements...", "-", "Set Scale...", "Calibrate...",
                 "Histogram ^H", "Plot Profile ^K", "Surface Plot...", "Gels>",
                 "Tools>"]),
    ("Plugins", ["Macros>", "Shortcuts>", "Utilities>", "New>",
                 "Compile and Run...", "Install...  ^^M"]),
    ("Window", ["Show All ^]", "Main Window [enter]", "Put Behind [tab]",
                "Cascade", "Tile", "-"]),
    ("Help", ["ImageJ Website...", "-", "Dev. Resources...", "Macro Functions...",
              "Examples>", "-", "Update ImageJ...", "Release Notes...",
              "Refresh Menus", "-", "About Plugins>", "About ImageJ..."]),
]

SUBMENU_ITEMS = {           # one level down, enough to judge native rendering
    "Type>": ["8-bit", "16-bit", "32-bit", "8-bit Color", "RGB Color",
              "RGB Stack", "HSB Stack", "HSB (32-bit)", "Lab Stack"],
    "Lookup Tables>": ["Fire", "Grays", "Ice", "Spectrum", "3-3-2 RGB", "Red",
                       "Green", "Blue", "Cyan", "Magenta", "Yellow", "Red/Green"],
}


# --------------------------------------------------------------------------
# Test image
# --------------------------------------------------------------------------
def make_test_image(w=2048, h=2048, seed=7):
    """A 16-bit stand-in for the team's real data: cam0/cam1 two-colour z-stacks
    of diffraction-limited spots (IJ_Prefs.txt recent files). 2048^2 is the
    realistic size the canvas has to stay interactive at."""
    rng = np.random.default_rng(seed)
    img = rng.normal(400, 45, (h, w)).astype(np.float32)
    yy, xx = np.mgrid[0:h, 0:w]
    img += 900 * np.exp(-(((xx - w * 0.5) / (w * 0.42)) ** 2
                          + ((yy - h * 0.5) / (h * 0.42)) ** 2))
    n = 1200
    cx = rng.integers(6, w - 6, n)
    cy = rng.integers(6, h - 6, n)
    amp = rng.uniform(1500, 18000, n)
    sig = rng.uniform(1.1, 2.4, n)
    for i in range(n):
        x0, x1 = cx[i] - 6, cx[i] + 7
        y0, y1 = cy[i] - 6, cy[i] + 7
        ly, lx = np.mgrid[y0:y1, x0:x1]
        img[y0:y1, x0:x1] += amp[i] * np.exp(
            -(((lx - cx[i]) ** 2 + (ly - cy[i]) ** 2) / (2 * sig[i] ** 2)))
    return np.clip(img, 0, 65535).astype(np.uint16)


def to_display(img16, dmin, dmax):
    """ShortProcessor.create8BitImage, ShortProcessor.java:125-145.

    scale = 256.0/(max-min+1), NOT 255/range; value*scale+0.5 then clamp to 255.
    Display range is a LUT rewrite, never a pixel change (trap #2), and the
    three types use three different formulas. Getting this wrong shifts every
    grey level by up to one step — visible on a gradient.
    """
    scale = 256.0 / (dmax - dmin + 1)
    v = img16.astype(np.int32) - int(dmin)
    np.clip(v, 0, None, out=v)
    v = (v * scale + 0.5).astype(np.int32)
    return np.clip(v, 0, 255).astype(np.uint8)


def auto_range(img16):
    """ContrastAdjuster.autoAdjust — a 256-bin histogram walked in from both
    ends, ignoring bins under pixelCount/5000 and bins over pixelCount/10.
    Without this the display is near-black: a few bright spots stretch min..max
    across the whole 16-bit range."""
    lo, hi = int(img16.min()), int(img16.max())
    if hi <= lo:
        return lo, lo + 1
    hist, edges = np.histogram(img16, bins=256, range=(lo, hi + 1))
    n = img16.size
    threshold, limit = n / 5000, n / 10
    counts = np.where(hist > limit, 0, hist)
    above = np.nonzero(counts > threshold)[0]
    if above.size == 0:
        return lo, hi
    return int(edges[above[0]]), int(edges[above[-1] + 1])


def image_size_string(w, h, stack_size, bytes_per_px):
    """ImageWindow.getImageSize, :381-396. Note the asymmetric suffixes: K with
    no B, but MB and GB."""
    size = w * h * stack_size * bytes_per_px / 1024.0
    if size < 1024:
        s, unit = f"{size:.0f}", "K"
    elif size < 10000:
        s, unit = f"{size / 1024:.1f}", "MB"
    elif size < 1048576:
        s, unit = f"{round(size / 1024):.0f}", "MB"
    else:
        s, unit = f"{size / 1048576:.1f}", "GB"
    return (s[:-2] if s.endswith(".0") else s) + unit


def subtitle(w, h, bit_depth, stack_size=1, slice_no=1):
    """ImageWindow.createSubtitle, :309-379 — the info line's text."""
    parts = []
    if stack_size > 1:
        parts.append(f"{slice_no}/{stack_size}; ")
    parts.append(f"{w}x{h} pixels; ")
    parts.append({8: "8-bit", 16: "16-bit", 24: "RGB", 32: "32-bit"}[bit_depth])
    parts.append("; " + image_size_string(w, h, stack_size, bit_depth // 8))
    return "".join(parts)


def title_bar(name, mag):
    """ImagePlus.setTitle, :1192-1207. digits = 0 if percent>100 or integral."""
    if mag == 1.0:
        return name
    pct = mag * 100
    digits = 0 if (pct > 100 or pct == int(pct)) else 1
    return f"{name} ({pct:.{digits}f}%)"
