"""SCAFFOLDING — ij/Menus.java.

The font size below is a genuine transcription. **The menu table is not.**

ij1 builds its menu bar imperatively in Menus.addMenuBar, with IJ_Props.txt
supplying only submenu contents, labels acting as primary keys in one flat table
(so trailing spaces are load-bearing disambiguators — "Install... " really does
differ from "Install..."), and uppercase letters in the shortcut column meaning
Ctrl+Shift via a keyCode+200 encoding. That is trap #11 in the UI inventory, and
none of it is reproduced here.

What is here is a hand-written table, transcribed from the inventory's submenu
tables rather than from Menus.java, sufficient to put a plausible menu bar on
screen and to measure the menu font. Porting the real mechanism is its own piece
of work; until then, do not cite this table as ij1 behaviour.

Shortcut encoding used below: `^X` = Ctrl+X, `^^X` = Ctrl+Shift+X. That is this
module's own notation, not ij1's — ij1 puts the key in a bracket at the end of the
command string and encodes Ctrl+Shift by adding 200 to the key code
(`Menus.java:1587`, unpacked at `Menus.java:542`). Porting that grammar is part of
the same work as porting the table.

**And the `Window` table's trailing separator is now a drawn row (#27).** It is ij1's own
— `Menus.java:240` ends the menu with `addSeparator()` and the window list is inserted
after it — and Qt used to swallow it, so PyFiji drew nothing there. It does now. That
still leaves the menu 35 px shorter than Fiji's 180 px, because Fiji lists its `Console`
window after a second separator and a window list is a runtime thing rather than a table
row; Fiji's measured rows are pinned in the test suite as reference data instead of being
copied in here, so nothing in this file pretends to be the real mechanism.

**And `Image ▸ Type` has ten rows, not nine (#22).** The separator at `Menus.java:164` is
transcribed from that line — the one row of this table that is — because the check-mark
work rendered that submenu and it came out 240 px against Fiji's 269. It is not a
correction to the inventory's *tables* but to its count: it calls `Type>` ten
`CheckboxMenuItem`s where the source has nine and a separator. Nothing else here gained
a row; do not read this as the table having been checked.

**The shortcuts here are incomplete, so no drop-down's width is a measurement.** There
are 25 below; stock ij1 has roughly 50, because `IJ_Props.txt` supplies about half of
them through the bracket grammar this module does not implement, and Fiji adds more
again. Since a popup is as wide as its widest *item* and an accelerator sits inside
that width (`fiji_menubar.popup_item_width`), a missing shortcut makes a drop-down too
narrow. What #21 did assert is the *rule* — the width formula against a native popup
with a real accelerator column, and every accelerator's text against AWT's own — not
that this table is ij1's.
"""
import math

# Menus.java:80 — `private static int defaultFontSize = IJ.isWindows()?15:0;`
# 15 on Windows, and 0 (meaning "platform default") everywhere else. ADR 0001
# pins the Windows branch, so 15 — and this is a **pixel** size, per ADR 0003.
#
# Confirmed against the team's own install rather than taken as a platform
# default: ~/.imagej/IJ_Prefs.txt contains `menu.size=15`, and no `gui.scale` key.
MENU_FONT_SIZE = 15


def menu_font_size(pref_size=MENU_FONT_SIZE, scale=1.0, check_size=True):
    """Menus.getFont, Menus.java:1688-1700 — the size the menu bar actually uses.

        int size = fontSize==0?13:fontSize;
        if (size<7) size = 7;
        if (scale>1.0 && !checkSize) size = 13;
        size = (int)Math.round(size*scale);
        if (checkSize && IJ.isWindows() && size>17)
            size = 17; // On Windows, the menu bar font size is set 12 if you set it to >17

    Two clamps that only show up off the default. The Windows-only ceiling of 17
    is a workaround for a native menu bar that silently drops to 12 above it —
    PyFiji's menu bar is drawn by Qt, so the underlying misbehaviour does not
    apply, but the *size* it produces is what ij1 renders and so is reproduced.

    `pref_size` is the `menu.size` preference; 0 means "platform default", which
    ij1 turns into 13. Callers should also honour setFontSize's clamp of any
    user-supplied value into [9, 24] (Menus.java:1672-1676).
    """
    size = 13 if pref_size == 0 else pref_size
    if size < 7:
        size = 7
    if scale > 1.0 and not check_size:
        size = 13
    # Java's Math.round is floor(x+0.5); Python's round() is banker's rounding
    # and differs on every .5 boundary. Same trap as image_canvas.off_screen_x2.
    size = int(math.floor(size * scale + 0.5))
    if check_size and size > 17:
        size = 17
    return size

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
    # The separator is `Menus.java:164` — `imageType.add(new MenuItem("-"))`, between
    # the four grey types plus RGB Color and the four stack types. Transcribed from
    # that line rather than from the inventory's table, which counts the nine
    # `CheckboxMenuItem`s as ten and so loses it; #8's dump of the running Fiji reads
    # ten rows with `SEP` in exactly this position. Missing it made this submenu 240 px
    # against Fiji's 269 (#22).
    #
    # The nine items either side of it are the only `CheckboxMenuItem`s in ij1's menu
    # bar apart from `Help ▸ Examples ▸ Autorun Examples` — 10 of Fiji's 1053 rows, and
    # `Menus.updateMenus` checks exactly one of these nine from the current image's
    # type, or none at all when no image is open. Which one is checked therefore waits
    # on an image model; the *glyph* does not, and is pinned.
    "Type>": ["8-bit", "16-bit", "32-bit", "8-bit Color", "RGB Color", "-",
              "RGB Stack", "HSB Stack", "HSB (32-bit)", "Lab Stack"],
    "Lookup Tables>": ["Fire", "Grays", "Ice", "Spectrum", "3-3-2 RGB", "Red",
                       "Green", "Blue", "Cyan", "Magenta", "Yellow", "Red/Green"],
}


# ---------------------------------------------------------------------------
# updateMenus — TRANSCRIPTION, unlike the table above
# ---------------------------------------------------------------------------
# `Menus.updateMenus` is genuine ij1 behaviour read from `Menus.java:1234-1280`,
# and it is the one thing in this module besides the font size and `Type>`'s
# separator that may be cited. It is here rather than in its own module because
# ij1 puts it here.

#: Menus.java:1236-1244, 1260-1280 — the nine `CheckboxMenuItem`s of `Image ▸ Type`
#: keyed by the type they answer to. `ImagePlus`'s five image types plus four
#: **stack** pseudo-types that are not `ImagePlus` types at all: ij1 derives them
#: from the stack (`:1249-1259`) and they have no `ImagePlus` constant, which is
#: why this maps labels rather than being indexed by `image_type`.
TYPE_ITEMS = ("8-bit", "16-bit", "32-bit", "8-bit Color", "RGB Color",
              "RGB Stack", "HSB Stack", "Lab Stack", "HSB (32-bit)")

#: Set by the UI to a callable taking the checked label, or `None` for none.
#: ij1 reaches its nine menu items through static fields; this is the seam.
update_menus_listener = None


def checked_type_label():
    """Which row of `Image ▸ Type` carries the check mark, or None.

    Menus.java:1234-1280. Three details:

      * **All nine are cleared first, and no image leaves them all clear**
        (`:1236-1247`). So "nothing open" is a real state with no check mark, not
        a fallback to 8-bit.
      * **A stack can report a type `ImagePlus` does not have** (`:1249-1259`):
        an RGB, HSB, Lab or 32-bit-HSB *stack* checks its own row instead of the
        pixel type's. A 16-bit stack is none of those, so milestone 1's fixture
        checks `16-bit` before the conversion and `8-bit` after.
      * `imp.getType()` and not `getBitDepth()` — GRAY8 and COLOR_256 share a bit
        depth and check different rows.

    The stack pseudo-types need `ImageStack.isRGB`/`isHSB`/`isLab`/`isHSB32`,
    which read slice labels PyFiji's `PlaneSource` does not carry; none is
    reachable until a command creates one, and each raises there rather than here.
    """
    from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8, GRAY16,
                                       GRAY32)
    from pyfiji.ij1.window_manager import WindowManager

    imp = WindowManager.current_image
    if imp is None:
        return None
    return {GRAY8: "8-bit", GRAY16: "16-bit", GRAY32: "32-bit",
            COLOR_256: "8-bit Color", COLOR_RGB: "RGB Color"}.get(imp.image_type)


def update_menus():
    """Menus.updateMenus, Menus.java:1234.

    Takes no argument, as ij1's does: it asks `WindowManager` which image is
    current rather than being told. A command that converted the wrong image would
    otherwise still tick the right row.
    """
    label = checked_type_label()
    if update_menus_listener is not None:
        update_menus_listener(label)
    return label
