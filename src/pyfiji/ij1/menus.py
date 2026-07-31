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
`shortcut_code` is `Menus.convertShortcutToCode` verbatim and `parse_plugin_item`
is `addPluginItem`, because `Plugins ▸ Shortcuts` gains four rows with real
accelerators from the team's own `IJ_Prefs.txt` and a row rendered as literal
`*Tile[J]` would measure the popup wrong. So the *table* below still does not use
the grammar and its 25 shortcuts are still hand-written; what changed is that the
bracket parser exists and is asserted against Fiji's own ten-row menu.

**And `Image ▸ Stacks` is now built by the mechanism rather than listed** (#39).
`IJ_PROPS` carries `IJ_Props.txt`'s `stacks01`-`stacks17` verbatim and
`addSubMenu`'s prefix derivation, loop and per-row parse are all transcribed —
`submenu_key`, `props_rows`, `parse_plugin_item` — so that submenu's rows are the
file's and not this module's. That is the first place the *prefix* is derived
instead of written down, and the measurement validates the parser rather than the
other way round: of the three rows with bracket grammar, only `Orthogonal
Views[H]` loses its bracket and gains `Ctrl+Shift+H` while `[>]` and `[/]` keep
theirs and get nothing, and the parser produces exactly that from the rule
(`:529-541`) with no special case. Fiji's own eight rows below the seventeen stay
**scaffolding**, measured from the running window, because nothing in ij1 names
the classes behind them.

**And `File ▸ Open Samples` is the widest one built this way** (#47): thirty
`open01`-`open30` rows through the same loop, ij1's own separator and
`Cache Sample Images ` from `Menus.java:115-116`, then thirteen of Fiji's. It is
also where the separator tables earned their keep — #47's ticket and #45's spec
both say this submenu has **no** separators and it has **three**, because they were
read off `docs/wayfinder/command-inventory.tsv` and `tools/command_inventory.js`
counts separators and then skips them. `docs/wayfinder/open-samples-menu.tsv` is
the measurement that settled it, and the one row of that submenu with bracket
grammar — `open04="Blobs[B]"` — is what makes `Ctrl+Shift+B` a parse rather than a
constant.

So the honest reading of this file is now mixed rather than uniform: the `MENUS`
table, `FIJI_SUBMENU_ITEMS` and `FIJI_SUBMENU_COMMANDS` are scaffolding, `IJ_PROPS`
and everything that reads it is a transcription, `CODE_ROWS` and
`CODE_ROW_COMMANDS` are transcriptions of the lines that add those rows, and the
docstring line above about not citing the table means *the table*.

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
import os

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

# -- Where the install is: Menus.java:58 and :1001-1060 -------------------------------
#
# A TRANSCRIPTION, unlike `MENUS` below. `Menus.java:58` is
# `private static String ImageJPath, pluginsPath, macrosPath;` — three static fields at
# their default `null` until `addMenuBar` runs, which is what the three module globals
# here are. ij1 reaches them through the three static getters at `:1325-1341`, so the
# read is a function call there and here too rather than a bare global.

_imagej_path: str | None = None
_plugins_path: str | None = None
_macros_path: str | None = None


def imagej_path() -> str | None:
    """`Menus.getImageJPath`, `Menus.java:1325-1327`. **Ends in a separator** when set.

    `prefs.imagej_dir`'s rung 1, and its javadoc is a pointer at that function:
    *"Use Prefs.getImageJDir() to get the path to the ImageJ directory."* `None` is
    ij1's own `null` — the plugins tree was not found — and not *"PyFiji has not built
    this"*, which is the distinction `ij.get_directory` keeps `NotTranscribed` for.
    """
    return _imagej_path


def plugins_path() -> str | None:
    """`Menus.getPlugInsPath`, `Menus.java:1329-1333` — the `plugins/` directory,
    ending in a separator, or `None` if it was not found. Note ij1's capital `I`:
    `getPlugInsPath`, against `pluginsPath`'s lowercase field."""
    return _plugins_path


def macros_path() -> str | None:
    """`Menus.getMacrosPath`, `Menus.java:1335-1339` — the `macros/` directory, ending
    in a separator, or `None`. Independently `None`-able: the first arm of
    `setup_plugins_and_macros_paths` sets a plugins path and leaves this one unset."""
    return _macros_path


def clear_paths() -> None:
    """The three fields back to their static default — **PyFiji's own, not ij1's.**

    ij1 needs no such method: the fields start `null` on a fresh JVM and
    `addMenuBar` re-nulls them at `:1002` on every rebuild. What PyFiji has that a
    JVM does not is a *process* that outlives a launch — the test suite — so
    `prefs.reset`, which already models a fresh launch by clearing the `user.dir`
    capture, has to clear these too or one test's `--ijpath` answers another test's
    `imagej_dir()`. Separate from `setup_plugins_and_macros_paths` because that method
    nulls and then **recomputes**; a caller that wanted the default state back would
    get the current directory's instead.
    """
    global _imagej_path, _plugins_path, _macros_path
    _imagej_path = _plugins_path = _macros_path = None


def setup_plugins_and_macros_paths() -> None:
    """`Menus.setupPluginsAndMacrosPaths`, `Menus.java:1001-1060` — turn *where am I
    installed* into a plugins directory, a macros directory, and a non-`None`
    `ImageJPath`.

    Called from the top of `addMenuBar` (`:109`), before a single row is added, which
    is why it lands at the head of PyFiji's menu-bar build too. **Nothing reads the two
    directories for rows yet** — the jar rows, the LUT rows and the macro rows are
    later tickets — so what this earns today is the third thing: `ImageJPath`, which is
    `prefs.imagej_dir`'s rung 1 and was structurally unreachable until now.

    THE ARMS, IN ij1's ORDER, AND WHICH OF THEM CAN FIRE HERE
    =========================================================
    `:1002` nulls all three first, so every arm below starts from nothing and a
    second call is a full recompute rather than a patch.

    1. **`currentDir.endsWith("plugins")`** (`:1006-1007`) — you launched from inside a
       plugins directory, so that *is* the tree: `ImageJPath = pluginsPath =
       currentDir + separator`, and **`macrosPath` is left `None`**. Reachable, and the
       one arm where the three do not share a parent.
    2. **the ordinary arm** (`:1008-1024`) — `<dir>/plugins/`, `<dir>/macros/`,
       `<dir>/`. `ijDir` comes from `Prefs.getPluginsDirProperty()` when that is set
       and from `currentDir` otherwise, and the `"user.home"` sub-arm (`:1015-1020`)
       hangs off the same property. **Not reachable here**: it reads the `plugins.dir`
       *system property*, which is a JVM concept with no Python equivalent — the same
       reason `prefs.imagej_dir`'s rung 3 is a comment rather than a branch. Written
       as `ij_dir = current_dir` with the property's absence named, not as a live
       `if` over a function that can only return `None`, because a branch nothing can
       take is a claim of reachability ij1 has and this does not.
    3. **the plugins fallback** (`:1025-1045`) — if `pluginsPath` is not a directory,
       retry under `currentDir`, and failing that under the `plugins.dir` property
       (`:1032-1041`, unreachable for the same reason). Then `:1043`:
       **`ImageJPath = pluginsPath = null`**, which is the branch a checkout with no
       install takes and the reason a machine with no Fiji shows the short menu rather
       than an error.
    4. **the macros fallback** (`:1046-1052`) — the same shape one field over, ending
       in `macrosPath = null`.

    A CONSEQUENCE OF (2) BEING UNREACHABLE, worth saying out loud because it makes two
    of ij1's four arms into re-checks: with no `plugins.dir` property, `ijDir` is
    always `currentDir`, so the fallback at `:1027-1028` recomputes **the identical
    strings** the ordinary arm just produced, and the macros fallback at `:1048` does
    the same. They are transcribed anyway — they are the lines that decide `None`, and
    a reader who saw only the first computation would think a missing `plugins/`
    directory left a stale path behind.

    `:1053-1058`'s debug block is `IJ.debugMode`-gated logging of the four values and
    is not transcribed; `IJ.debugMode` is `-debug`'s flag (`ImageJ.java:739-740`) and
    PyFiji has no `-debug`.
    """
    from pyfiji.ij1 import ij, prefs

    global _imagej_path, _plugins_path, _macros_path
    _imagej_path = _plugins_path = _macros_path = None             # :1002
    sep = ij.FILE_SEPARATOR
    current_dir = prefs.home_dir()                                 # :1003
    # `:1004-1005`'s `if (currentDir==null) return;` is unreachable — `prefs.home_dir`
    # captures on first ask rather than relying on `Prefs.load` having run, which is
    # that function's declared divergence and the reason `--no-prefs` does not empty
    # the menu.
    if current_dir.endswith("plugins"):                            # :1006
        _imagej_path = _plugins_path = current_dir + sep           # :1007
    else:
        # `:1009-1020` — `ijDir = Prefs.getPluginsDirProperty()`, then the `"user.home"`
        # sub-arm. Both read the `plugins.dir` system property, which Python has no
        # equivalent of, so `ijDir` is `currentDir` in every launch that can happen
        # here. See the docstring: written as the assignment rather than as a branch.
        ij_dir = current_dir                                       # :1011-1012
        _plugins_path = ij_dir + sep + "plugins" + sep             # :1021
        _macros_path = ij_dir + sep + "macros" + sep               # :1022
        _imagej_path = ij_dir + sep                                # :1023
    if _plugins_path is None or not os.path.isdir(_plugins_path):  # :1025-1026
        _imagej_path = current_dir + sep                           # :1027
        _plugins_path = _imagej_path + "plugins" + sep             # :1028
        if not os.path.isdir(_plugins_path):                       # :1030
            # `:1031-1041` — one more try under the `plugins.dir` property, and the
            # only arm in this method that would give `ImageJPath` a value **not**
            # derived from `getHomeDir()`: `:1037`'s `f.getParent()`. Unreachable, and
            # `prefs.imagej_dir` leans on that to argue its rungs 1 and 2 agree.
            _imagej_path = _plugins_path = None                    # :1043
    if _macros_path is not None and not os.path.isdir(_macros_path):   # :1046-1047
        _macros_path = current_dir + sep + "macros" + sep          # :1048
        if not os.path.isdir(_macros_path):                        # :1049-1050
            _macros_path = None                                    # :1051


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


def parse_plugin_item(s):
    """`addPluginItem`, `Menus.java:517-555` — one row, minus any menu code.

    Returns `(label, token, shift, class_name)`, or `None` for a row that adds
    nothing. `token` is ij1's own shortcut character for
    `fiji_menubar.accelerator_text`, empty when there is no accelerator.

    **Two callers, which is why this is its own function** — ij1's are
    `installPlugins` (a `plugin<NN>` row from `IJ_Prefs.txt`, `:601-618`) and
    `addSubMenu` (a `<prefix><NN>` row from `IJ_Props.txt`, `:474-485`). They
    differ only in what they strip before calling it, so the shortcut grammar and
    the class-name split are shared here exactly as they are shared there. #39
    split them apart; the body is unchanged from #30's.

    The steps are ij1's, in ij1's order:

      * `lastIndexOf(',')` splits label from class name (`:523`) — so a class
        name containing a comma would break the parse. ij1's fragility, left in.
      * `substring(1, lastComma-1)` strips the quotes around the label (`:526`).
      * a trailing `[x]` is a shortcut, and the bracket is removed from the label
        **only if the code parsed and is not a function key** (`:529-537`). A
        function key takes no menu accelerator at all: it goes into ij1's own
        `shortcuts` table and `keyCode` is reset to 0 (`:539-541`).
      * a code in `SHIFT_ENCODED` loses 200 and sets shift (`:542-545`).
    """
    if s.startswith('"-"'):                        # `:518-522`, a separator row
        return ("-", "", False, "")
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
    return (label, token, shift, class_name)


def parse_plugin_entry(value):
    """One `plugin<NN>` value, as `installPlugins` plus `addPluginItem` read it.

    Returns `(menu_code, label, token, shift, class_name)`, or `None`.
    `menuCode = value.charAt(0)` and `value.substring(2)` drop the code and its
    comma (`Menus.java:601-618`); everything after that is `parse_plugin_item`.
    """
    if len(value) < 3 or value[1] != ",":
        return None
    menu_code, s = value[0], value[2:]
    item = parse_plugin_item(s)
    if item is None:
        return None
    return (menu_code,) + item


def row_text(label, token, shift):
    """One parsed row in this module's own `^X` / `^^X` notation.

    Shared by `hotkey_rows` and `props_rows_text` so the two sources of
    transcribed rows render through one converter rather than two.
    """
    if not token:
        return label
    return f"{label} {'^^' if shift else '^'}{token.upper()}"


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
    return [row_text(label, token, shift)
            for code, label, token, shift, _class_name in hotkeys()
            if code == menu_code]


def row_command(row):
    """The command label of a table row: the row minus its accelerator suffix.

    ij1 keys its command table by the label with the bracket already stripped
    (`Menus.java:526-536`, then `:553`), so the row `*Tile ^^J` is the command
    `*Tile`. Splitting this out of the UI keeps the two branches agreeing about
    what a row's command is.
    """
    txt, _, _sc = row.rpartition(" ^")
    return txt or row


# ---------------------------------------------------------------------------
# IJ_Props.txt itself — TRANSCRIPTION, unlike the tables above
# ---------------------------------------------------------------------------
# Almost all of it is submenu rows, and one key is not: `images.location`, which
# `Prefs.load` reads on its way past (`Prefs.java:329`) and `prefs.get_images_url`
# serves. It is here rather than in `prefs.py` because this table is PyFiji's stand-in
# for `ij.jar`'s copy of the *file*, and a preference read out of that file belongs in
# the file — #46's argument for one notion of a thing, applied to a second one.
#
# `Menus.addSubMenu` (`:467-489`) reads a submenu's contents out of
# `IJ_Props.txt` under a prefix it **derives from the submenu's own name**, then
# hands each row to `addPluginItem` — the same parser the `plugin<NN>` rows go
# through. #39 needed `Image ▸ Stacks` for `Z Project...`, so these rows are
# transcribed from that file rather than hand-copied into `SUBMENU_ITEMS`, and
# `docs/wayfinder/stacks-menu.tsv` is the measurement that says the result is
# what Fiji puts on screen.
#
# `Shortcuts>` set the precedent in #30: rows from a *source* alongside a table
# that is scaffolding. What is new here is that the **prefix** is derived rather
# than written down, which is what makes it a mechanism.
#
# Values are verbatim, with Java `Properties` escapes already resolved — so
# `animation_01`'s `[\\]` is one backslash here, and the label on screen is
# `Start Animation [\]`. `prefs.parse_properties` does the same job for the
# user's file; this table stands in for `ij.jar`'s copy of `IJ_Props.txt`, which
# PyFiji does not ship.
IJ_PROPS = {
    # IJ_Props.txt:437-438 — the sample images' host, and the one key here that is not
    # a menu row. Both spellings are transcribed although only the first is reachable:
    # `Prefs.java:329` picks between them on `IJ.isJava18()`, which is
    # `javaVersion >= 8` and therefore always true, and the two values are **identical
    # in the file anyway**. So the branch is unobservable twice over, and seeing that
    # requires seeing both lines. `prefs.get_images_url` is where it is read; #48's
    # `Cache Sample Images ` is what reads it, 36 times.
    "images.location": "http://imagej.net/images/",
    "images.location2": "http://imagej.net/images/",
    # `open01`-`open30`, IJ_Props.txt:442-471 — `File ▸ Open Samples`, the widest
    # single-class surface in the tree: every one of the thirty is
    # `ij.plugin.URLOpener` at a different argument. ij1 adds a thirty-first on the
    # same class in code (`Menus.java:116`), and **Fiji adds eleven more rows, six of
    # them on that class** (#47) — the ticket credits Fiji with twelve by counting
    # `Cache Sample Images `, which is stock ij1's. Listed first because that is
    # where the submenu sits on the File menu; the props file itself declares them
    # after `import` and `stacks`, and `Prefs.getString` does not care.
    #
    # `open04` is the one row in this block with bracket grammar, and it is the
    # reason the parser is load-bearing here: `"Blobs[B]"` is an **uppercase**
    # letter, so `convertShortcutToCode` returns 66+200 and the row becomes the
    # label `Blobs` with Ctrl+Shift+B. Fiji's own `MenuShortcut` reports exactly
    # `getKey()==66, usesShiftModifier()==true`
    # (`docs/wayfinder/open-samples-menu.tsv`), which is the measurement that
    # validates the parser rather than the other way round.
    "open01": '"AuPbSn 40",ij.plugin.URLOpener("AuPbSn40.jpg")',
    "open02": '"Bat Cochlea Volume",ij.plugin.URLOpener("bat-cochlea-volume.zip")',
    "open03": '"Bat Cochlea Renderings",ij.plugin.URLOpener("bat-cochlea-renderings.zip")',
    "open04": '"Blobs[B]",ij.plugin.URLOpener("blobs.gif")',
    "open05": '"Boats",ij.plugin.URLOpener("boats.gif")',
    "open06": '"Cardio (RGB DICOM)",ij.plugin.URLOpener("cardio.dcm.zip")',
    "open07": '"Cell Colony",ij.plugin.URLOpener("Cell_Colony.jpg")',
    "open08": '"Clown",ij.plugin.URLOpener("clown.jpg")',
    "open09": '"Confocal Series",ij.plugin.URLOpener("confocal-series.zip")',
    "open10": '"CT (16-bit DICOM)",ij.plugin.URLOpener("ct.dcm.zip")',
    "open11": '"Dot Blot",ij.plugin.URLOpener("Dot_Blot.jpg")',
    "open12": '"Embryos",ij.plugin.URLOpener("embryos.jpg")',
    "open13": '"Fluorescent Cells",ij.plugin.URLOpener("FluorescentCells.zip")',
    "open14": '"Fly Brain",ij.plugin.URLOpener("flybrain.zip")',
    "open15": '"Gel",ij.plugin.URLOpener("gel.gif")',
    "open16": '"HeLa Cells (48-bit RGB)",ij.plugin.URLOpener("hela-cells.zip")',
    "open17": '"Image with Overlay",ij.plugin.URLOpener("ImageWithOverlay.zip")',
    "open18": '"Leaf",ij.plugin.URLOpener("leaf.jpg")',
    "open19": '"Line Graph",ij.plugin.URLOpener("LineGraph.jpg")',
    "open20": '"Mitosis (5D stack)",ij.plugin.URLOpener("Spindly-GFP.zip")',
    "open21": '"MRI Stack",ij.plugin.URLOpener("mri-stack.zip")',
    "open22": '"M51 Galaxy (16-bits)",ij.plugin.URLOpener("m51.zip")',
    "open23": '"Neuron (5 channels)",ij.plugin.URLOpener("Rat_Hippocampal_Neuron.zip")',
    "open24": '"Nile Bend",ij.plugin.URLOpener("NileBend.jpg")',
    "open25": '"Organ of Corti (4D stack)",ij.plugin.URLOpener("organ-of-corti.zip")',
    "open26": '"Particles",ij.plugin.URLOpener("particles.gif")',
    "open27": '"T1 Head (16-bits)",ij.plugin.URLOpener("t1-head.zip")',
    "open28": '"T1 Head Renderings",ij.plugin.URLOpener("t1-rendering.zip")',
    "open29": '"TEM Filter",ij.plugin.URLOpener("TEM_filter_sample.jpg")',
    "open30": '"Tree Rings",ij.plugin.URLOpener("Tree_Rings.jpg")',
    # `import01`-`import12`, IJ_Props.txt:59-70. Five of the twelve labels end in a
    # **trailing space** and it survives onto the screen — `LUT... `, `Text Image... `,
    # `Text File... `, `Results... `, `Table... ` and `XY Coordinates... `, six in
    # fact, measured in `docs/wayfinder/import-menu.tsv`. `addPluginItem` strips
    # nothing (`Menus.java:509-530`), so a label is whatever the quotes hold.
    "import01": '"Image Sequence...",ij.plugin.FolderOpener',
    "import02": '"Raw...",ij.plugin.Raw',
    "import03": '"LUT... ",ij.plugin.LutLoader',
    "import04": '"Text Image... ",ij.plugin.TextReader',
    "import05": '"Text File... ",ij.plugin.TextFileReader',
    "import06": '"Results... ",ij.plugin.SimpleCommands("import")',
    "import07": '"Table... ",ij.plugin.SimpleCommands("table")',
    "import08": '"URL...",ij.plugin.URLOpener',
    "import09": '"Stack From List...",ij.plugin.ListVirtualStack',
    "import10": '"TIFF Virtual Stack...",ij.plugin.FileInfoVirtualStack',
    "import11": '"AVI...",ij.plugin.AVI_Reader',
    "import12": '"XY Coordinates... ",ij.plugin.XY_Reader',
    # `stacks01`-`stacks17`, IJ_Props.txt:147-163
    "stacks01": '"Add Slice",ij.plugin.StackEditor("add")',
    "stacks02": '"Delete Slice",ij.plugin.StackEditor("delete")',
    "stacks03": '"Next Slice [>]",ij.plugin.Animator("next")',
    "stacks04": '"Previous Slice [<]",ij.plugin.Animator("previous")',
    "stacks05": '"Set Slice...",ij.plugin.Animator("set")',
    "stacks06": '-',
    "stacks07": '"Images to Stack",ij.plugin.ImagesToStack',
    "stacks08": '"Stack to Images",ij.plugin.StackEditor("toimages")',
    "stacks09": '"Make Montage...",ij.plugin.MontageMaker',
    "stacks10": '"Reslice [/]...",ij.plugin.Slicer',
    "stacks11": '"Orthogonal Views[H]",ij.plugin.Orthogonal_Views',
    "stacks12": '"Z Project...",ij.plugin.ZProjector',
    "stacks13": '"3D Project...",ij.plugin.Projector',
    "stacks14": '"Plot Z-axis Profile",ij.plugin.ZAxisProfiler',
    "stacks15": '"Measure Stack...",ij.plugin.SimpleCommands("measure")',
    "stacks16": '"Label...",ij.plugin.filter.StackLabeler',
    "stacks17": '"Statistics",ij.plugin.Stack_Statistics',
    # `animation_01`-`animation_03`, IJ_Props.txt:166-168
    "animation_01": '"Start Animation [\\]",ij.plugin.Animator("start")',
    "animation_02": '"Stop Animation",ij.plugin.Animator("stop")',
    "animation_03": '"Animation Options...",ij.plugin.Animator("options")',
    # `tools_01`-`tools_12`, IJ_Props.txt:171-182
    "tools_01": '"Combine...",ij.plugin.StackCombiner',
    "tools_02": '"Concatenate...",ij.plugin.Concatenator',
    "tools_03": '"Grouped Z Project...",ij.plugin.GroupedZProjector',
    "tools_04": '"Insert...",ij.plugin.StackInserter',
    "tools_05": '"Magic Montage Tools",ij.plugin.SimpleCommands("magic")',
    "tools_06": '"Make Substack...",ij.plugin.SubstackMaker',
    "tools_07": '"Montage to Stack...",ij.plugin.StackMaker',
    "tools_08": '"Plot XY Profile",ij.plugin.StackPlotter',
    "tools_09": '"Reduce...",ij.plugin.StackReducer',
    "tools_10": '"Remove Slice Labels",ij.plugin.SimpleCommands("remove")',
    "tools_11": '"Reverse",ij.plugin.StackReverser',
    "tools_12": '"Set Label...",ij.plugin.SimpleCommands("set")',
}

#: `Menus.java:176-178` — the three names `getMenu(path, true)` is given for the
#: `Image ▸ Stacks` tree, keyed by the row this module's tables carry. **The
#: trailing underscore is load-bearing and is the reason `submenu_key` does not
#: strip it**: `Tools_` lowercases to `tools_` and reads `tools_01`-`tools_12`,
#: while `Analyze ▸ Tools` is named `Tools` and reads `tools01`-`tools09`. Two
#: different submenus off one apparent prefix, and stripping the underscore
#: would put nine analysis rows inside `Image ▸ Stacks`.
#:
#: The displayed name is `name.replace('_', ' ')` (`:471`), so `Animation_`
#: shows as `Animation ` **with a trailing space** — which is exactly the
#: load-bearing trailing space this module's docstring warns about, arriving
#: from the mechanism rather than from a typo.
CODE_SUBMENUS = {
    "Open Samples>": "Open Samples",  # :114 — see below
    "Import>": "Import",          # :118 — see below
    "Stacks>": "Stacks",          # :176
    "Animation >": "Animation_",  # :177
    "Tools >": "Tools_",          # :178
}

#: `File ▸ Open Samples` and `File ▸ Import` reach the same mechanism by a
#: **different route**, which is why they are in the table above with a comment
#: rather than beside the other three. `Menus.java:114` and `:118` are
#: `getMenu("File>Open Samples", true)` and `getMenu("File>Import", true)`, and the
#: `readFromProps` flag is what sends `getMenu` into `addSubMenu` (`:874-875`) — so
#: the thirty `open01`-`open30` rows and the twelve `import01`-`import12` rows are
#: read by exactly the loop `Stacks` uses, without `addSubMenu` being called by
#: name anywhere near the File menu.
#:
#: **Twenty-one other submenus take this route, not three** (#51). `getMenu(path, true)`
#: appears **26 times** in `Menus.java` (`:111`-`:255`) and this table holds five of them,
#: so the props loop is how most of ij1's tree is built rather than a File-menu curiosity
#: — the count here used to say *three*, which read it the other way and named only the
#: File and Image rows nearest at hand. Twenty of the twenty-one are **not** here because
#: nothing has measured them, `File>New`, `File>Save As` and `Image>Adjust` among them.
#: The twenty-first is `Image ▸ Lookup Tables` (`:189`): its rows *are* on screen, from
#: `SUBMENU_ITEMS`' measured list rather than from this loop — same submenu, different
#: provenance, which is the distinction that table's own heading draws.
#:
#: `Open Samples` is also the one entry where the derived prefix **collides with a
#: sibling's**: `submenu_key` truncates at the first space, so both `Open Samples`
#: and `Open Recent` reduce to `open`. Harmless in ij1 and here, because
#: `Menus.java:414` builds `File>Open Recent` with `getMenu(path)` — the one-argument
#: overload, `readFromProps` false — so it never reaches the props loop. Worth
#: naming: the safety comes from the *caller*, not from the key.

#: Rows ij1 appends **in code**, after `addSubMenu`'s loop has already stopped —
#: transcribed from the lines that add them, which is what distinguishes them from
#: `FIJI_SUBMENU_ITEMS` below. Inserted between the props rows and Fiji's, because
#: that is where ij1 adds them.
#:
#:   * `Image ▸ Stacks` gains two submenus after its seventeen table rows
#:     (`Menus.java:177-178`); `IJ_Props.txt` has no `stacks18`.
#:   * `File ▸ Open Samples` gains a **separator and `Cache Sample Images `**
#:     (`Menus.java:115-116`), after `open30`. #47's ticket and #45's spec both say
#:     this submenu has no separators; it has three, and this is the first of them.
#:     The measurement cannot tell it from Fiji's other two — only the source can,
#:     which is the whole reason these rows are not filed under Fiji's.
CODE_ROWS = {
    "Stacks>": ["Animation >", "Tools >"],
    "Open Samples>": ["-", "Cache Sample Images "],
}

#: Rows **Fiji** installs — SCAFFOLDING, exactly like `MENUS` above. Measured
#: from the running Fiji (`docs/wayfinder/stacks-menu.tsv`, rows 20-27), which is
#: the only source for them: they are Fiji plugins and nothing in ij1 names their
#: classes, so unlike the seventeen above they cannot be refused by name either.
#: ADR 0005 makes Fiji's window the target, which is why 27 rows is the number.
FIJI_SUBMENU_ITEMS = {
    "Stacks>": ["-", "Radial Reslice", "Dynamic Reslice", "Series Labeler",
                "Kalman Stack Filter", "Time Stamper", "Reslice Z", "View5D>"],
    # `File ▸ Import`, rows 13-53 of `docs/wayfinder/import-menu.tsv` (#41). **Forty
    # -one rows against ij1's twelve** — the largest thing Fiji adds to any ij1 menu,
    # and the reason `File ▸ Import` is Fiji's longest at 53 rows (CONTEXT.md's
    # overflow note measured it at 1384 px).
    #
    # Three separators, and they are the shape of the submenu: ij1's twelve, then
    # every reader Fiji bundles, then the Bio-Formats block, then two rows that are
    # neither. A row with no `importNN` value in the measurement is a row ij1 does
    # not name, so all forty-one are unrefusable **by class** — the same absence
    # `Image ▸ Stacks`'s last seven have, at six times the size.
    #
    # The trailing spaces are load-bearing and measured. Two shapes of them, and the
    # first was transcribed wrong at the first attempt: `FIB-SEM ...`,
    # `MRC Leginon ...`, `PDF ...`, `DAT EMMENU ...` and `Nrrd ...` put the space
    # *before* the ellipsis, and `Image... ` puts it after — as `LUT... ` and five
    # more of ij1's own twelve do. See this module's docstring on labels as keys.
    "Import>": ["-", "Movie (FFMPEG)...", "Janelia H265 Reader", "HDF5...",
                "Analyze...", "MHD/MHA...", "Koala Binary...", "DF3...",
                "FIB-SEM ...", "MRC Leginon ...", "PDF ...",
                "Extract Images From PDF...", "DAT EMMENU ...", "DM3 Reader...",
                "TorstenRaw GZ Reader...", "Nrrd ...", "ICO...", "Icns...", "SVG...",
                "LSS16...", "IPLab Reader...", "Animated Gif...", "LSM...",
                "QuickPALM>", "Read Reconstruct Project...", "SPIM",
                "TrakEM2 XML...", "Amira as TrakEM2...", "Amira...", "Biorad...",
                "Leica SP...", "Show Amira Surface", "Vaa3d...",
                "-", "Bio-Formats", "Bio-Formats (Remote)",
                "Bio-Formats (Windowless)", "N5",
                "-", "Image... ", "BigDataViewer..."],
    # `File ▸ Open Samples`, rows 32-44 of `docs/wayfinder/open-samples-menu.tsv`
    # (#47) — thirteen rows in two blocks, each opened by a separator.
    #
    # **Two separators, where the ticket said none.** The submenu is 45 items: ij1's
    # thirty, ij1's own separator and `Cache Sample Images ` (both in `CODE_ROWS`),
    # then these thirteen. #45's spec read `command-inventory.tsv`, and at the time
    # `tools/command_inventory.js` counted separators and then `continue`d past them,
    # so a submenu's shape was unmeasured there by construction. #65 made every
    # separator a row with an `idx`, so both references now agree on the shape.
    #
    # The six URL rows are the only Fiji-added rows in this whole tree that ij1
    # **can** name a class for: their command-table entry is
    # `ij.plugin.URLOpener("<absolute url>")`, so unlike `Import`'s forty-one they
    # are refusable — see `FIJI_SUBMENU_COMMANDS`. The five `.ijm` rows have an entry
    # too and it is a **macro file**, `script:File/Open_Samples/Spirals_.ijm`, which
    # is a different kind of absence: ij1 is not silent about them, it just does not
    # name a class. #43's inventory recorded exactly that as `origin=NOT_LOADED`.
    #
    # `Spirals ` ends in a space, and it is the second of this submenu's two
    # load-bearing ones.
    "Open Samples>": ["-", "Malaria Sporozoites (9.2MB)",
                      "First-instar brain (6.3MB)", "Centipede Drawing (45KB)",
                      "Centipede Mivart (43KB)", "Sintered Alumina (2.6MB)",
                      "Tracks for TrackMate (807K)",
                      "-", "Adelsons Squares", "Comparing Lengths", "Spirals ",
                      "Straight Lines", "Striped Circles"],
}

#: The ij1 class-and-argument for a **Fiji-added** row, where the measurement found
#: one — SCAFFOLDING, like `FIJI_SUBMENU_ITEMS` beside it, and read out of the same
#: file's `entry` column (`docs/wayfinder/open-samples-menu.tsv`).
#:
#: It exists for one submenu because `File ▸ Open Samples` is the one place Fiji adds
#: rows backed by an **ij1** class rather than by a plugin of its own: six absolute
#: URLs handed to `ij.plugin.URLOpener`. Everywhere else Fiji's rows name Fiji's
#: classes, which no props value holds and this table could only invent.
#:
#: Keyed by label so `executer` can register a refusal against it. Labels are
#: duplicated with `FIJI_SUBMENU_ITEMS` above, and
#: `test_open_samples.py` asserts that every key here is a row that is on screen —
#: the alternative was widening every entry of that table for one submenu's sake.
FIJI_SUBMENU_COMMANDS = {
    "Open Samples>": {
        "Malaria Sporozoites (9.2MB)":
            'ij.plugin.URLOpener("http://samples.fiji.sc/_malaria_parasites.tif")',
        "First-instar brain (6.3MB)":
            'ij.plugin.URLOpener("http://samples.fiji.sc/first-instar-brain.zip")',
        "Centipede Drawing (45KB)":
            'ij.plugin.URLOpener("http://imagej.net/media/centipede-drawing.jpg")',
        "Centipede Mivart (43KB)":
            'ij.plugin.URLOpener("http://imagej.net/media/centipede-mivart.png")',
        "Sintered Alumina (2.6MB)":
            'ij.plugin.URLOpener("http://fiji.sc/samples/Sintered_Alumina.tif.zip")',
        "Tracks for TrackMate (807K)":
            'ij.plugin.URLOpener("http://fiji.sc/samples/FakeTracks.tif")',
    },
}

#: `Menus.java:116`, transcribed — the one `CODE_ROWS` row ij1 names a class for.
#: Separate from `FIJI_SUBMENU_COMMANDS` because this one is ij1's own source and
#: that one is a measurement of Fiji, which is the same split `CODE_ROWS` and
#: `FIJI_SUBMENU_ITEMS` make one table up.
CODE_ROW_COMMANDS = {
    "Open Samples>": {"Cache Sample Images ": 'ij.plugin.URLOpener("cache")'},
}


def submenu_key(name):
    """`addSubMenu`'s prefix derivation, `Menus.java:469-473`.

        String key = name.toLowerCase(Locale.US);
        index = key.indexOf(' ');
        if (index>0) key = key.substring(0, index);

    Lowercase, then truncate at the first **space** — and at nothing else. See
    `CODE_SUBMENUS` on why the underscore surviving is the whole point.
    """
    key = name.lower()
    index = key.find(" ")
    if index > 0:
        key = key[:index]
    return key


def props_rows(name):
    """`addSubMenu`'s loop, `Menus.java:474-485` — one submenu's parsed rows.

    Counts from 1 to 99 formatting the index as two digits and **stops at the
    first missing key** (`:477-478`), which is the same truncation
    `installPlugins` has and the reason `IJ_Props.txt` numbers its rows without
    gaps. Returns `(label, token, shift, class_name)` per row, with a separator
    as `("-", "", False, "")`.

    Note the two separator spellings, both handled: a bare `-` is caught by
    `addSubMenu` itself (`:481-482`) and a quoted `"-"` by `addPluginItem`
    (`:518-522`). `stacks06` is the bare form.
    """
    key = submenu_key(name)
    out = []
    for count in range(1, 100):
        value = IJ_PROPS.get(f"{key}{(count // 10) % 10}{count % 10}")
        if value is None:
            break                                       # :477-478
        if value == "-":                                # :481-482
            out.append(("-", "", False, ""))
            continue
        item = parse_plugin_item(value)                 # :485
        if item is not None:
            out.append(item)
    return out


def props_commands(name):
    """label -> ij1 class-and-argument, for every row of one submenu.

    What `executer` registers a **named refusal** against. The class name is the
    props row's own — `ij.plugin.StackEditor("add")` — so a click on a row PyFiji
    has not built can say which ij1 class would have answered it, with no module
    per class and nothing hand-copied.
    """
    return {label: class_name
            for label, _token, _shift, class_name in props_rows(name)
            if label != "-" and class_name}


def extra_commands(label):
    """label -> ij1 class-and-argument, for the rows a submenu gains *outside* the
    props loop — ij1's own in-code appends, then Fiji's.

    The counterpart to `props_commands` for the two tables `submenu_items` reads
    after it, so `executer` has one call per source rather than reaching into three
    dicts. Empty for every submenu but `File ▸ Open Samples`, which is the only one
    where a row outside the props loop is backed by an ij1 class — see
    `FIJI_SUBMENU_COMMANDS`.

    Keyed by the row label as it reaches the screen, trailing space included,
    because that is what `Menus.getCommands()` is keyed by.
    """
    out = dict(CODE_ROW_COMMANDS.get(label, {}))
    out.update(FIJI_SUBMENU_COMMANDS.get(label, {}))
    return out


def submenu_items(label):
    """A submenu's rows: `IJ_Props.txt`'s, then ij1's own code-added ones, then Fiji's.

    One function rather than a dict lookup because two submenus have contents
    that are not constants. `Plugins ▸ Shortcuts` was the first (#30): six rows
    from `IJ_Props.txt` and the rest from the user's own file, which is the
    two-file architecture showing up in one popup. `Image ▸ Stacks` is the second
    (#39), and it is the first whose *prefix* is derived rather than written down
    — see `submenu_key`.

    The three sources are read in **ij1's own order**, which is what puts
    `File ▸ Open Samples`' separators where Fiji draws them (#47): thirty props
    rows, then ij1's separator and `Cache Sample Images ` from `CODE_ROWS`
    (`Menus.java:115-116`), then Fiji's thirteen. Get the order wrong and the
    submenu still has 45 rows.

    `("(contents)",)` is the placeholder for an untabled submenu, which is what
    `View5D>` gets: a Fiji plugin's own submenu, with no source that names its
    rows.
    """
    if label in CODE_SUBMENUS:
        rows = [row_text(lab, token, shift)
                for lab, token, shift, _cls in props_rows(CODE_SUBMENUS[label])]
        rows += CODE_ROWS.get(label, [])
        rows += FIJI_SUBMENU_ITEMS.get(label, [])
        return rows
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
