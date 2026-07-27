"""SCAFFOLDING — ij/Menus.java.

The font size below is a genuine transcription. **The menu table is not.**

ij1 builds its menu bar imperatively in Menus.addMenuBar, with IJ_Props.txt
supplying only submenu contents, labels acting as primary keys in one flat table
(so trailing spaces are load-bearing disambiguators — "Install... " really does
differ from "Install..."), and uppercase letters in the shortcut column meaning
Ctrl+Shift via a keyCode+200 encoding. That is trap #11 in the UI inventory. The
bracket grammar IS reproduced now, for the rows the preferences file supplies (see
below); the *table* and its labels-as-keys mechanism are not.

What is here is a hand-written table, transcribed from the inventory's submenu
tables rather than from Menus.java, sufficient to put a plausible menu bar on
screen and to measure the menu font. Porting the real mechanism is its own piece
of work; until then, do not cite this table as ij1 behaviour.

Shortcut encoding used below: `^X` = Ctrl+X, `^^X` = Ctrl+Shift+X. That is this
module's own notation, not ij1's — ij1 puts the key in a bracket at the end of the
command string and encodes Ctrl+Shift by adding 200 to the key code
(`Menus.java:1587`, unpacked at `Menus.java:542`).

**That grammar is now transcribed, for one source of rows** (#30):
`shortcut_code` is `Menus.convertShortcutToCode` verbatim and `parse_plugin_entry`
is `addPluginItem`, because `Plugins ▸ Shortcuts` gains four rows with real
accelerators from the team's own `IJ_Prefs.txt` and a row rendered as literal
`*Tile[J]` would measure the popup wrong. So the *table* below still does not use
the grammar and its 25 shortcuts are still hand-written; what changed is that the
bracket parser exists and is asserted against Fiji's own ten-row menu.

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
# **That is no longer a hand-copied fact** (#30): `prefs.MENU_SIZE` reads the key
# and `prefs.GUI_SCALE` refuses any scale but 1.0, so a machine that disagrees
# fails loudly instead of rendering every drop-down at the wrong size. This
# constant is the default the key falls back to, which is ij1's own for Windows.
MENU_FONT_SIZE = 15


def menu_font_size(pref_size=None, scale=1.0, check_size=True):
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

    `None` reads the preference, which is what the application wants and what
    `Menus.java:93` does. Read here rather than in a module-level default, because
    a default argument is evaluated at *import* and `prefs.load` has to come first
    — see `prefs.PrefsLoadedTooLate`.
    """
    if pref_size is None:
        from pyfiji.ij1 import prefs
        pref_size = prefs.get(prefs.MENU_SIZE)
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
    # `shortcuts01`-`shortcuts06` of IJ_Props.txt, which is the file ij1 ships
    # inside ij.jar — so unlike the tables above these six rows are transcribed
    # from a source rather than from the inventory. The trailing spaces on the
    # first two are the file's, and they are load-bearing: `Menus.getMenu`
    # matches a label exactly, which is why Fiji has two `Plugins ▸ Utilities`
    # menus. `#30` needed this submenu because the team's own IJ_Prefs.txt
    # appends four more rows to it — see `hotkey_rows`.
    "Shortcuts>": ["Add Shortcut... ", "Add Shortcut by Name... ",
                   "Remove Shortcut...", "List Shortcuts", "List Commands", "-"],
}


# ---------------------------------------------------------------------------
# IJ_Prefs.txt's plugin00..plugin99 rows — TRANSCRIPTION, unlike the tables
# ---------------------------------------------------------------------------
# `Menus.installPlugins` (`Menus.java:594-660`) walks `plugin00`..`plugin99` out
# of the preferences file and inserts each into one of eight menus by a leading
# character code, then `addPluginItem` (`:517-555`) splits the row into a label, a
# keyboard shortcut and a class name. The team's file holds four, all with code
# `h` = SHORTCUTS_MENU (`:32`, and the comment there really does say `'h'=hotkey`),
# so `Plugins ▸ Shortcuts` has ten rows on their machine and six on a fresh one.
#
# This is the one part of `IJ_Prefs.txt` visible in a screenshot, which is why
# #30 built it: the rows change the popup's measured width by #26's rule, and a
# missing accelerator makes a drop-down too narrow.
#
# Java key codes, from `java.awt.event.KeyEvent`. VK_A..VK_Z and VK_0..VK_9
# coincide with the ASCII codes of the uppercase forms, which is what makes
# `convertShortcutToCode`'s arithmetic work.
VK_A, VK_Z = 65, 90
VK_0, VK_9 = 48, 57
VK_F1, VK_F9, VK_F10, VK_F12 = 112, 120, 121, 123
VK_NUMPAD0, VK_NUMPAD9 = 96, 105
VK_MULTIPLY, VK_ADD, VK_SUBTRACT, VK_DECIMAL, VK_DIVIDE = 106, 107, 109, 110, 111

#: `Menus.java:542` — a code in this range is a letter that was written in
#: UPPERCASE, meaning Shift. `convertShortcutToCode` adds 200 rather than
#: returning a modifier, so the encoding and its unpacking are 1000 lines apart.
SHIFT_ENCODED = range(265, 291)


def shortcut_code(shortcut):
    """`Menus.convertShortcutToCode`, `Menus.java:1553-1594`, verbatim.

    Returns a Java key code, or **0** for anything it cannot read — which is not
    an error but a decision: `addPluginItem` leaves the bracket in the label when
    the code is 0, so `Foo[ctrl]` becomes a menu row literally called `Foo[ctrl]`.

    Four grammars. `F1`-`F9`, `F10`-`F12`, `N0`-`N9` plus five keypad symbols,
    and a single character: lowercase letters and digits map to their key code,
    **uppercase letters map to the code plus 200**.
    """
    n = len(shortcut)
    if n == 2 and shortcut[0] == "F":
        code = VK_F1 + ord(shortcut[1]) - 49
        return code if VK_F1 <= code <= VK_F9 else 0
    if n == 3 and shortcut[0] == "F":
        code = VK_F10 + ord(shortcut[2]) - 48
        return code if VK_F10 <= code <= VK_F12 else 0
    if n == 2 and shortcut[0] == "N":              # numeric keypad
        code = VK_NUMPAD0 + ord(shortcut[1]) - 48
        if VK_NUMPAD0 <= code <= VK_NUMPAD9:
            return code
        return {"/": VK_DIVIDE, "*": VK_MULTIPLY, "-": VK_SUBTRACT,
                "+": VK_ADD, ".": VK_DECIMAL}.get(shortcut[1], 0)
    if n != 1:
        return 0
    c = ord(shortcut[0])
    if VK_A <= c <= VK_Z:                          # A-Z
        return VK_A + c - 65 + 200
    if 97 <= c <= 122:                             # a-z
        return VK_A + c - 97
    if VK_0 <= c <= VK_9:                          # 0-9
        return VK_0 + c - 48
    return 0


def parse_plugin_entry(value):
    """One `plugin<NN>` value, as `installPlugins` plus `addPluginItem` read it.

    Returns `(menu_code, label, token, shift, class_name)`, or `None` for a row
    that adds nothing. `token` is ij1's own shortcut character for
    `fiji_menubar.accelerator_text`, empty when there is no accelerator.

    The steps are ij1's, in ij1's order:

      * `menuCode = value.charAt(0)` and `value.substring(2)` drop the code and
        its comma (`Menus.java:601-618`).
      * `lastIndexOf(',')` splits label from class name (`:523`) — so a class
        name containing a comma would break the parse. ij1's fragility, left in.
      * `substring(1, lastComma-1)` strips the quotes around the label (`:526`).
      * a trailing `[x]` is a shortcut, and the bracket is removed from the label
        **only if the code parsed and is not a function key** (`:529-537`). A
        function key takes no menu accelerator at all: it goes into ij1's own
        `shortcuts` table and `keyCode` is reset to 0 (`:539-541`).
      * a code in `SHIFT_ENCODED` loses 200 and sets shift (`:542-545`).
    """
    if len(value) < 3 or value[1] != ",":
        return None
    menu_code, s = value[0], value[2:]
    if s.startswith('"-"'):                        # `:518-522`, a separator row
        return (menu_code, "-", "", False, "")
    last_comma = s.rfind(",")
    if last_comma <= 0:
        return None
    label = s[1:last_comma - 1]
    token, code, shift = "", 0, False
    if label.endswith("]"):
        open_bracket = label.rfind("[")
        if open_bracket > 0:
            token = label[open_bracket + 1:-1]
            code = shortcut_code(token)
            function_key = VK_F1 <= code <= VK_F12
            if code > 0 and not function_key:
                label = label[:open_bracket]
    if VK_F1 <= code <= VK_F12:
        code, token = 0, ""                        # `:539-541`
    elif code in SHIFT_ENCODED:
        code -= 200
        shift = True
    if code == 0:
        token = ""
    class_name = s[last_comma + 1:].lstrip(" ")    # `:547-549`
    return (menu_code, label, token, shift, class_name)


def hotkeys():
    """Every `plugin<NN>` row of the preferences file, parsed, in file order.

    `installPlugins` stops at the first missing index (`Menus.java:604-605`), so
    a gap truncates the list — reproduced, because a file with `plugin00` and
    `plugin02` really does lose the second row in Fiji.
    """
    from pyfiji.ij1 import prefs
    out = []
    for index in range(100):
        raw = prefs.file_value(f"plugin{index // 10 % 10}{index % 10}")
        if raw is None:
            break
        entry = parse_plugin_entry(raw)
        if entry is not None:
            out.append(entry)
    return out


def hotkey_rows(menu_code="h"):
    """The rows one menu gains from the preferences file, in this module's own
    `^X` / `^^X` notation so the existing table machinery renders them.

    `h` is `SHORTCUTS_MENU` (`Menus.java:32`). The other seven codes reach menus
    PyFiji's table has, so they would work; nothing has produced one to test
    against, which is why the argument exists rather than a hardcoded `h`.
    """
    rows = []
    for code, label, token, shift, _class_name in hotkeys():
        if code != menu_code:
            continue
        if not token:
            rows.append(label)
            continue
        rows.append(f"{label} {'^^' if shift else '^'}{token.upper()}")
    return rows


def row_command(row):
    """The command label of a table row: the row minus its accelerator suffix.

    ij1 keys its command table by the label with the bracket already stripped
    (`Menus.java:526-536`, then `:553`), so the row `*Tile ^^J` is the command
    `*Tile`. Splitting this out of the UI keeps the two branches agreeing about
    what a row's command is.
    """
    txt, _, _sc = row.rpartition(" ^")
    return txt or row


def submenu_items(label):
    """`SUBMENU_ITEMS` plus whatever the preferences file adds to that submenu.

    One function rather than a dict lookup because `Plugins ▸ Shortcuts` is the
    first submenu whose contents are not a constant: six rows come from
    `IJ_Props.txt` and the rest from the user's own file, which is the two-file
    architecture showing up in one popup. `("(contents)",)` is the placeholder
    the UI used before, kept so an untabled submenu still renders.
    """
    items = list(SUBMENU_ITEMS.get(label, ["(contents)"]))
    if label == "Shortcuts>":
        items += hotkey_rows()
    return items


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
