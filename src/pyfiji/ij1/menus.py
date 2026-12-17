"""TRANSCRIPTION — ij/Menus.java. **The scaffolding table is gone** (#68).

For nine tickets this file opened with the word SCAFFOLDING and said of its own
`MENUS` table *"do not cite this table as ij1 behaviour"* and *"porting the real
mechanism is its own piece of work"*. That sentence was map #64's spine and this is
the ticket it named: the menu bar is now **built**, by `add_menu_bar` below, out of
`IJ_Props.txt` and the imperative rows of `Menus.addMenuBar` (`Menus.java:96-283`).
Nothing here is a list of what somebody saw on screen.

WHAT THE MECHANISM IS
=====================
ij1 builds the bar imperatively and reaches the preferences and properties files for
most of it. Four ingredients, and they interleave:

  * **`getMenu(path)`** (`:850-889`) creates a `Menu` per path segment, caches it in a
    `Properties` keyed by the *full path*, and hangs it off its parent. The whole tree
    is that one function plus a cache.
  * **`getMenu(path, true)`** routes the new submenu through **`addSubMenu`**
    (`:467-489`), which derives a props-file prefix **from the submenu's own name** and
    reads `<prefix>01`, `<prefix>02`, … until one is missing. That is **26 call sites**
    and **346 of the tree's 1065 leaves** — a third of the menu, from one loop.
  * **`addPlugInItem`/`addItem`/`addCheckboxItem`** (`:415-461`) add the rows ij1 writes
    out longhand: `File ▸ Open...`, the ten `Image ▸ Type` rows, `Show Folder`'s seven.
  * **`installPlugins`** (`:594-652`) reads `plugin00`-`plugin99` out of the *user's*
    `IJ_Prefs.txt` and routes each into one of **eight** menus by a leading character
    code — the only ingredient that varies per teammate.

LABELS ARE PRIMARY KEYS, AND THAT IS NOW LOAD-BEARING
=====================================================
Every row registers itself in one flat `Hashtable` keyed by its exact menu text
(`pluginsTable`, reached as `Menus.getCommands()`), which is why a **trailing space** is
not cosmetic: **37 of the 1065 labels end in one and two end in two** —
`File ▸ Export ▸ Image...  ` and `Table...  `, because `Image...` and `Image... ` are
already taken by `File ▸ New` and `File ▸ Import`. Three *submenu titles* carry one as
well, and all three arrive from the mechanism rather than from a typo: `addSubMenu` shows
a submenu as `name.replace('_', ' ')` (`:470`), so `Animation_`, `Tools_` and `New_`
become `Animation `, `Tools ` and `New `. A parser that trimmed would merge five distinct
commands into two and rename three submenus. `parse_plugin_item` strips nothing.

THE SHORTCUT GRAMMAR
====================
ij1 puts the key in a bracket at the end of the command string and encodes Ctrl+Shift by
adding **200** to the key code (`convertShortcutToCode`, `:1553-1594`, unpacked at
`:542`). `shortcut_code` is that function verbatim and `parse_plugin_item` is
`addPluginItem`'s split. Of `Image ▸ Stacks`' three bracketed rows only
`Orthogonal Views[H]` loses its bracket and gains `Ctrl+Shift+H`, while `[>]` and `[/]`
keep theirs and get nothing — the parser produces exactly that from the rule with no
special case, and the measurement validated the parser rather than the other way round.

**The shortcut table is complete now**, which it was not while 25 accelerators were
hand-written: `shortcuts()` is `Menus.getShortcuts()`, filled by `add_item` from every
source at once. That is what makes a drop-down's width a measurement rather than an
underestimate for the first time — a popup is as wide as its widest *item* and an
accelerator sits inside that width (`fiji_menubar.popup_item_width`), so a missing
shortcut drew a drop-down too narrow. Asserting the widths is
[#73](https://github.com/aseeber/PyFiji/issues/73)'s.

WHAT IS DELIBERATELY NOT HERE, AND WHOSE TICKET IT IS
=====================================================
Each of these is a **named seam** with a call in ij1's own position, not an omission:

  * the **99 plugin jars'** own `plugins.config` — `install_jar_plugins`, 383 rows,
    [#69](https://github.com/aseeber/PyFiji/issues/69)
  * the **`luts/` scan** (`addLuts`, `:491-514`), the **`macros/` scan**,
    **`File ▸ Open Recent`** and **`Help ▸ Examples`**' 85 hard-coded rows —
    [#70](https://github.com/aseeber/PyFiji/issues/70)
  * the **103 SciJava rows** Fiji's legacy bridge injects, which no ij1 mechanism
    generates — [#71](https://github.com/aseeber/PyFiji/issues/71)
  * the **right-click popup**. `IJ_Props.txt`'s `popup01`-`popup11` are read by nothing:
    `MacroInstaller` throws ij1's props-built popup away and rebuilds it from
    `macros/StartupMacros.fiji.ijm`, so those eleven entries are **dead data** in the
    file and porting `Menus` does not supply that surface —
    [#72](https://github.com/aseeber/PyFiji/issues/72)

**And Fiji's own measured rows are gone from this file rather than kept.** The old
`FIJI_SUBMENU_ITEMS` listed 62 rows read off the running window — 41 in `File ▸ Import`,
13 in `File ▸ Open Samples`, 8 in `Image ▸ Stacks`. Every one of them comes from a jar or
a script in an install, so with no install ij1 does not show them either: ADR 0017 §4
makes the bare menu **537 rows** and calls that ij1's behaviour rather than a shortfall.
Keeping a hand-listed 62 inside a file whose new claim is *"the tree is generated"* would
reintroduce exactly the lie this ticket closes. They live where the `Window` menu's
`Console` row already lived — pinned in the test suite as reference data — which is the
precedent this file set for itself at #27. **And `Console` has since gone the same way
the 62 did**: it is a row of Fiji's legacy bridge (`fiji_bridge_rows.tsv` 145, with 144's
separator ahead of it) rather than the runtime window-list entry three files here called
it, so #71 built it and only the bare tree is without it. The runtime list is `Menus`'
own and still unbuilt — `Menus.java:1362-1440`, off `WINDOW_MENU_ITEMS`.

The one thing that did **not** move out is the six `File ▸ Open Samples` rows PyFiji has
*built*: their `ij.plugin.URLOpener("<absolute url>")` arguments are command-table
entries rather than menu rows, so they sit in `executer` beside ij1's own two rowless
registrations (`Menus.java:276-277`, transcribed in `add_menu_bar`).

THE FONT SIZE
=============
`menu_font_size` was the one genuine transcription in this file before #30. It still is
one, and it no longer stands alone.
"""
import math
import os
import zipfile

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
    is why it lands at the head of PyFiji's menu-bar build too. When this was written
    **nothing read the two directories for rows**, and the third thing — `ImageJPath`,
    `prefs.imagej_dir`'s rung 1 — was all it earned. Two of those three have since
    landed: the jar rows through `install_jar_plugins` (#69, called at the foot of
    `add_menu_bar`) and the LUT rows through `add_luts` (#70). The **macro** rows are
    the one that is still absent, and not as a later ticket — `install_macros` is
    transcribed and deliberately not called, for the measured reason given at its own
    call site below.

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
    from pyfiji.ij1 import prefs

    global _imagej_path, _plugins_path, _macros_path
    _imagej_path = _plugins_path = _macros_path = None             # :1002
    sep = os.sep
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


# -- the tree itself: java.awt.Menu / MenuItem / MenuBar, minus AWT ------------------
#
# ij1 builds `java.awt.MenuBar` directly, so the tree it produces IS the AWT object
# graph and there is no intermediate model to transcribe. These three classes are the
# smallest stand-in that lets `add_menu_bar` read like `addMenuBar`: `ui/main_window`
# walks the result and makes one `QAction`/`QMenu` per node, which is where Qt enters.
#
# PyFiji's OWN, therefore — not a transcription of a class, but of the *shape* ij1's
# calls assume. Each field is here because a line of `Menus.java` sets it, and nothing
# is here for the UI's convenience.


class MenuItem:
    """One row. `label` is the primary key — see this module's docstring.

    `shortcut` is a Java key code with **0 meaning none**, which is `addItem`'s own
    sentinel (`Menus.java:417-419`), and `shift` is what `MenuShortcut(code, true)`
    carries. `checkbox` marks a `CheckboxMenuItem`; there are exactly ten in the tree.

    `action_command` is `MenuItem.setActionCommand` — used by `addExample` alone
    (`:406-411`), which is why every `Help ▸ Examples` row's action is a *filename*
    rather than its label.

    `state` is `CheckboxMenuItem.setState`, and it has **two writers in ij1 and only
    one of them is a constant**: `addCheckboxItem` sets it false (`:463`) while
    `getExamplesMenu` sets it from a preference (`:401`,
    `Prefs.autoRunExamples`). So the field is not nine-false-and-one-more — it is what
    `updateMenus` writes to keep the type check mark on the current image's row, and what
    `options2`'s bit 6 decides for `Autorun Examples`. All ten measure **off** on this
    install, which is why nothing before #70 needed to hold it.

    `listener` is `MenuItem.addActionListener`, and it was omissible until #72. Every
    row on the bar gets `item.addActionListener(ij)` — `addPlugInItem`'s `:1184`, and
    eight other sites — so one listener served the whole tree and the label alone said
    where a click went. **The popup has two.** `Menus.installPopupMenu` gives its
    props-built rows `ij`, whose `actionPerformed` builds an `Executer`;
    `MacroInstaller.installPopupMenu` gives its macro-built rows the *installer*, whose
    `actionPerformed` starts a `MacroRunner` instead (`MacroInstaller.java:549-563`). Two
    listeners, two click paths, one label — so the field is what decides, exactly as it
    does in ij1. It is also the **witness the measurement used**: every one of the 13 rows
    on screen reported `ij.plugin.MacroInstaller`, which is how #65 established that the
    props family is dead data (`docs/wayfinder/command-inventory.md`).

    `None` means the bar's, i.e. `ij` — not recorded there because nothing reads it.

    `enabled` is `java.awt.MenuItem.setEnabled(boolean)`, and it has exactly **one**
    writer in ij1's whole menu tree: `Toolbar.installMenu:1810-1816`, which adds a
    `… Menu Tool`'s popup row disabled when the macro file's `newMenu` array spells the
    command with a leading `*`. Nothing on the menu bar ever writes it — `Menus` builds
    every row enabled and greys nothing — so the field is `True` for every row this port
    has drawn, and it is here so that the toolbar's popups can say otherwise.
    """
    __slots__ = (
        "action_command",
        "checkbox",
        "enabled",
        "label",
        "listener",
        "parent",
        "shift",
        "shortcut",
        "state",
    )

    def __init__(self, label, shortcut=0, shift=False, checkbox=False,
                 action_command=None, state=False, listener=None, enabled=True):
        self.label = label
        self.shortcut = shortcut
        self.shift = shift
        self.checkbox = checkbox
        self.action_command = action_command
        self.state = state
        self.listener = listener
        self.enabled = enabled
        #: `MenuComponent.parent`. Here for one reason and it is load-bearing — see
        #: `Menu.add`, which has to know whether this item already belongs somewhere.
        self.parent = None

    @property
    def separator(self) -> bool:
        """A separator row. **Two spellings reach here and both are ij1's**:
        `Menu.addSeparator()`, and `new MenuItem("-")` at `Menus.java:164` — the one
        line of `Image ▸ Type` that adds a row rather than a checkbox. AWT renders them
        identically, so they are one thing here and `add_separator` makes the first."""
        return self.label == "-"

    def delete_shortcut(self):
        """`java.awt.MenuItem.deleteShortcut()` — drop the whole `MenuShortcut`.

        The **whole** shortcut, which is why both fields are written: AWT's field is one
        `MenuShortcut` object holding a key code and a `usesShiftModifier` flag, and setting
        it to null takes the flag with it. `shortcut = 0` alone would be
        `setShortcut(new MenuShortcut(0, shift))`, which is not a method AWT has.

        **It does not touch `Menus.getShortcuts()`**, ij1's own code-to-label table — that
        is not AWT's business, and the one caller here relies on the separation. In AWT this
        also does not repaint a realised row, which is why
        `fiji_hooks.null_shortcut` removes the item and re-inserts it around the call.

        No ij1 path calls this: it exists because Fiji's does
        ([#109](https://github.com/aseeber/PyFiji/issues/109)), and it lives here rather
        than in the caller because every other `java.awt.Menu`/`MenuItem` method does.
        """
        self.shortcut = 0
        self.shift = False

    def __repr__(self):
        return f"MenuItem({self.label!r})"


class Menu(MenuItem):
    """A submenu, or a top-level drop-down. `items` is AWT's own ordering: whatever
    order `add`, `insert` and `addSeparator` were called in."""
    __slots__ = ("items",)

    def __init__(self, label):
        super().__init__(label)
        self.items = []

    def add(self, item):
        """`java.awt.Menu.add(MenuItem)` — and it **moves** rather than copies.

        AWT's javadoc: *"Adds the specified menu item to this menu. If the menu item has
        been part of another menu, removes it from that menu."* Reproduced because
        `addMenuBar` relies on it, once, and a reading that appended would put ten rows in
        the tree twice: `getMenu("Image>Type")` (`:159`) already attaches the submenu to
        `Image` at `:879`, and then `:170` says `image.add(imageType)` again.

        In ij1 the second add is invisible — `Image` holds nothing else yet, so the
        remove-and-append leaves `Type` at index 0, which is where
        `docs/wayfinder/command-inventory.tsv` measures it. That it is invisible is
        exactly why an appending version passes a casual read and then shows `Image ▸ Type`
        twice.
        """
        if item.parent is not None:
            removed_from = item.parent
            at = removed_from.items.index(item)
            removed_from.items.remove(item)
            _item_removed(removed_from, item, at)
        item.parent = self
        self.items.append(item)
        _item_added(self, item, len(self.items) - 1)
        return item

    def insert(self, item, index):
        """`Menu.insert(item, index)` — what `addItemSorted` and `addOrdered` use."""
        item.parent = self
        self.items.insert(index, item)
        _item_added(self, item, index)
        return item

    def add_separator(self):
        """`Menu.addSeparator()`."""
        return self.add(MenuItem("-"))

    def remove(self, index):
        """`java.awt.Menu.remove(int)`. Clears the item's `parent`, which matters for the
        same reason `add`'s move does: a removed item re-added elsewhere must not still
        claim membership here. `MacroInstaller.resetMenu` is the only caller."""
        item = self.items.pop(index)
        item.parent = None
        _item_removed(self, item, index)
        return item

    @property
    def item_count(self) -> int:
        """`Menu.getItemCount()`. **Counts separators**, which is what makes
        `addPluginSeparatorIfNeeded`'s `getItemCount() > 0` test mean what it means."""
        return len(self.items)

    def __repr__(self):
        return f"Menu({self.label!r}, {len(self.items)} items)"


class PopupMenu(Menu):
    """`java.awt.PopupMenu` — the image canvas's right-click menu, and **not a fifth
    drop-down** (#72).

    A `PopupMenu` *is* a `Menu` in AWT (it extends it), which is why this subclasses
    rather than copies: `installPopupMenu` calls `add` and `addSeparator` on it exactly as
    `addSubMenu` does on a submenu, and `Ij1MenuStyle` measured it as the same renderer
    (`fiji_menubar`'s whole `POPUP_*` block came off a real `java.awt.PopupMenu`). What
    makes it a different class here is that it hangs off **nothing**: it is not in
    `MenuBar.menus`, so it is not in `leaves()`, which is what keeps every count in this
    repo — the 519 floor, the 1053 menu-bar leaves — measuring what it has always
    measured. `Menus.getPopupMenu()` is how the two callers reach it instead.

    `remove_all` is `java.awt.Menu.removeAll()`, and it exists for one caller:
    `MacroInstaller.installPopupMenu` (`:312`) throws ij1's props-built rows away and
    rebuilds the popup from the macro file. That call is why `IJ_Props.txt`'s `popup`
    family is dead data on any install shipping a `StartupMacros` that declares a
    `Popup Menu` — Fiji's does.
    """
    __slots__ = ()

    def remove_all(self):
        """`java.awt.Menu.removeAll()`. Clears each item's `parent` for the reason
        `remove` does: AWT's `add` *moves*, so an item that still claimed membership here
        would be removed from this popup when it was added elsewhere."""
        emptied = list(enumerate(self.items))
        for item in self.items:
            item.parent = None
        self.items.clear()
        # `removeAll` on a realised menu deletes every peer, which AWT does by index from
        # the end — the order matters to a reader that takes the index as live. ij1's one
        # caller is `MacroInstaller.installPopupMenu`, and a `PopupMenu` is not on the bar,
        # so nothing has ever been peered when this runs; it is spelled anyway, because an
        # unpeered path that silently did nothing would hide the day one is.
        for at, item in reversed(emptied):
            _item_removed(self, item, at)


class MenuBar:
    """`java.awt.MenuBar`. `menus` is bar order; `help_menu` is `setHelpMenu`'s.

    **Help is both**, and that is AWT's doing rather than a convenience. `getMenu`
    calls `mbar.setHelpMenu(result)` for `"Help"` and `mbar.add(result)` for every
    other top-level name (`Menus.java:860-863`) — so on a platform that draws a help
    menu specially it would not be in `menus` at all. On Windows AWT draws it last and
    in place, which is what `docs/wayfinder/command-inventory.tsv` measures (File,
    Edit, Image, Process, Analyze, Plugins, Window, Help), and ij1 asks for `"Help"`
    last anyway (`:242`, after `Window` at `:233`). So appending it reproduces the
    measured order, and keeping the separate reference is what says *why* it is last.
    """
    __slots__ = ("help_menu", "menus")

    def __init__(self):
        self.menus = []
        self.help_menu = None

    def add(self, menu):
        self.menus.append(menu)
        return menu

    def set_help_menu(self, menu):
        self.help_menu = menu
        return self.menus.append(menu)

    def leaves(self):
        """Every row that is not a submenu title, depth-first, separators included.

        PyFiji's own, for the survey and the tests: the reference this tree is asserted
        against (`docs/wayfinder/command-inventory.tsv`) is one row per line in exactly
        this order, so walking it here is what makes a per-row comparison possible.
        Yields `(path, item)` with `path` the `A > B > C` spelling that file uses.
        """
        def walk(menu, prefix):
            for item in menu.items:
                path = f"{prefix} > {item.label}"
                if isinstance(item, Menu):
                    yield path, item
                    yield from walk(item, path)
                else:
                    yield path, item
        for menu in self.menus:
            yield menu.label, menu
            yield from walk(menu, menu.label)


# -- Menus' static state: :58, :63-71, :104-107 ---------------------------------------
#
# ij1 keeps all of this on `Menus` as statics that `addMenuBar` re-initialises at
# `:99-107`. `reset_menu_bar` below is that block; nothing here is a Python convenience
# and nothing is cached across a build.

#: `Menus.MAX_OPEN_RECENT_ITEMS`, `:47`. A **cap**, not a count: the team's file happens
#: to hold exactly 15 `recentNN` keys, so `File ▸ Open Recent`'s 15 rows are this machine
#: having filled the list rather than the file having chosen the number.
MAX_OPEN_RECENT_ITEMS = 15

_mbar: MenuBar | None = None
_menus: dict[str, Menu] = {}            # :104 — `menus = new Properties()`
_plugins_table: dict[str, str] = {}     # :105 — the command table, keyed by label
_shortcuts: dict[int, str] = {}         # :106 — code -> label
_menu_separators: dict | None = None    # :257 — non-null only during installPlugins

#: `Menus.pluginsPrefs`, `:68` — *"commands saved in IJ_Prefs"*, and a `Vector<String>`
#: where every other table here is a `Hashtable`. The order is the whole reason: it decides
#: the `plugin00`, `plugin01`, … key a receipt is written under
#: (`savePreferences:1690`) and therefore the order `installPlugins` reads them back in on
#: the next launch, and `uninstallPlugin` removes the **first** element whose text contains
#: the command (`:1534`) rather than a keyed entry.
#:
#: **Kept as of [#655](https://github.com/aseeber/PyFiji/issues/655)**, on R3
#: ([#646](https://github.com/aseeber/PyFiji/issues/646), written down as
#: [ADR 0022](../../../docs/adr/0022-what-pyfiji-writes.md) §3). It was named and not kept
#: from [#76](https://github.com/aseeber/PyFiji/issues/76) to here, because PyFiji wrote no
#: preferences and a list nothing persisted would have reproduced `Remove Shortcut...`'s
#: cell while misrepresenting what the row is for — `live-menu-bar.md` §4 is where both
#: sides of that were stated. ADR 0022 §3 answered it, so the list exists *and* reaches a
#: file: `save_preferences` below is `Prefs.savePreferences`' `:515` statement.
_plugins_prefs: list[str] = []          # :107 — `pluginsPrefs = new Vector()`
_add_sorted = False                     # :100
_n_plugins = 0
_n_macros = 0
_user_plugins_index = 0

#: The named menus ij1 keeps a field for, because a later method needs to reach one
#: without a path: `installPlugins`' eight-way switch (`:606-616`) uses four of them.
_plugins_menu: Menu | None = None
_shortcuts_menu: Menu | None = None
_utilities_menu: Menu | None = None
_macros_menu: Menu | None = None
_window: Menu | None = None
_open_recent_menu: Menu | None = None

#: `gray8Item` … `HSB32Item`, `Menus.java:79-80` — the nine `Image ▸ Type` checkboxes ij1
#: keeps a field each for, keyed by label rather than held as nine names because
#: `updateMenus`' only use of them is *"clear all nine, set the one matching this type"*.
#: Empty until `add_menu_bar` fills it.
_type_items: dict[str, MenuItem] = {}

#: `Menus.macroShortcuts`, `:67`. **`None` until something asks**, which is
#: `getMacroShortcuts`' own laziness (`:1356-1359`) and not a convenience: no macro file
#: is read during `addMenuBar`, so the difference between *"nothing has been installed"*
#: and *"a file was installed and declared no one-character shortcut"* is a real one.
_macro_shortcuts: dict[int, str] | None = None

#: `MacroInstaller.macroNames`, `MacroInstaller.java:33`. Held on this module rather than
#: on the installer because `Menus.nMacros` is `+= mi.getMacroCount()` (`:1620`), i.e.
#: `macroNames.size()` — see `install_startup_macro_set` on why that is 17 against five
#: new rows.
_macro_names: list[str] = []

#: `Menus.jarFiles` and `Menus.macroFiles`, `:69-70`. **`None` until `get_plugins` runs**,
#: and that is load-bearing rather than tidy: `installJarPlugins` and `installMacros` both
#: open with `if (x==null) return`, so *"the scan has not run"* and *"the scan found none"*
#: are the same answer to those two and a different answer to a reader. `get_plugins`
#: assigns `null` to both at `:1071-1072` before it fills them, so a second scan does not
#: accumulate.
_jar_files: list[str] | None = None
_macro_files: list[str] | None = None

#: `Menus.menuEntry2jarFile`, `:71` — filled by `installJarPlugin` at `:821` as each
#: `plugins.config` line is installed, and read back by `getJarFileForMenuEntry`. This is
#: the table `docs/wayfinder/command-inventory.tsv`'s `jar` column was measured *through*,
#: which is why that column is `generator_by == oracle` for 383 rows: the running instance
#: was asked this dictionary rather than having its answer inferred.
#:
#: **It holds 384 keys on the team's install and only 383 name a row**, because `"-"` is a
#: `menuEntry` like any other and fourteen config lines declare one. See
#: `install_jar_plugins`.
_menu_entry_to_jar_file: dict[str, str] = {}

#: `Menus.popup`, `:53` — `private static PopupMenu popup`. **`None` until
#: `install_popup_menu` runs**, which is `ImageJ.java:164` and not `addMenuBar`: ij1 builds
#: the bar, *then* the popup, as two statements of the same constructor. So a build with no
#: popup is a real state (every test that only calls `add_menu_bar` is in it), and
#: `MacroInstaller.installPopupMenu`'s own `if (popup==null) return` (`:311-312`) is what
#: makes it harmless.
_popup: PopupMenu | None = None

#: The listener `Menus` attaches to a props-built popup row: `mi.addActionListener(ij)`
#: (`Menus.java:1204`), the same one every menu-bar row gets. Spelled as the ij1 class name
#: because that is what the measurement reported per row — see `MenuItem.listener`.
LISTENER_IMAGEJ = "ij.ImageJ"

#: `Menus.installingJars` (`:58`) and `Menus.duplicateCommand` (`:59`). Both are set by
#: `installJarPlugin`/`addPluginItem` and read only to build `jarError`, which is a dialog
#: ij1 puts up after the bar is built. PyFiji keeps the flags because the *duplicate* one
#: decides whether `menuEntry2jarFile` is written (`:811-821`) and that changes the answer
#: `getJarFileForMenuEntry` gives — the error text does not, and is not built.
_installing_jars = False
_duplicate_command = False

# -- `java.awt.MenuComponent.peer`, and the one thing ij1 gets from AWT for free ------
#
# [#515](https://github.com/aseeber/PyFiji/issues/515). In AWT a `Menu` is both the model
# and the widget: `Menu.add(MenuItem)` writes the list **and**, if the menu has a peer,
# calls `item.addNotify()` and `peer.addItem(item)`, so the row draws and binds its
# accelerator the moment it is added. A `Menu` with no peer — one that has not been handed
# to a showing `Frame` — only writes the list. That is the whole difference between
# `Menus.addMenuBar`, where every `add` is model-only, and `Menus.installPlugin`, where the
# identical statement puts a row on screen.
#
# PyFiji's `ui/main_window` walks the tree once and builds `QAction`s from it, so it was the
# *reader* of a model rather than the peer **of** one, and a row added afterwards drew
# nothing. These three names are that peer: `ui/main_window.MainWindow` installs itself
# through `set_menu_bar_peer` once it has drawn the tree, and `Menu.add`, `Menu.insert`,
# `Menu.remove` and `PopupMenu.remove_all` call it from the same statements AWT would.
#
# **The peer belongs to a particular `MenuBar` object, which is what makes a rebuild safe.**
# `Menus.updateImageJMenus` builds a *second* bar (`:1707-1708`) out of fresh `Menu`
# objects, and in AWT those have no peers until `ij.setMenuBar(mbar)` adopts them. So
# `showing` asks whether a menu's root is the bar the peer was installed over, and every
# `add` inside a rebuild is silently model-only — the same answer AWT gives, reached the
# same way, and the reason this does not have to know what a rebuild is.
_menu_bar_peer = None
_peered_bar: MenuBar | None = None


def set_menu_bar_peer(peer, bar=None) -> None:
    """`java.awt.Frame.setMenuBar(mbar)`, as far as the tree is concerned.

    `peer` is an object with `add_item(menu, item, index)` and
    `remove_item(menu, item, index)`, or `None` for *nothing is showing this tree*.
    `bar` defaults to the built bar, which is what `ui/main_window._build_menus` has just
    walked; it is a parameter so a test can peer a bar it holds without going through
    `menu_bar()`.

    **`None` is a real state and the suite spends most of its time in it.** ij1 has the
    same one — `IJ.init()` builds a bar on a JVM with no `ImageJ` frame — and
    `tests/conftest.py` restores it after every test for `_fresh_menu_bar`'s reason: a peer
    is a reference to a `MainWindow` that the next test has no business reaching.
    """
    global _menu_bar_peer, _peered_bar
    _menu_bar_peer = peer
    _peered_bar = None if peer is None else (menu_bar() if bar is None else bar)


def menu_bar_peer():
    """The installed peer, or `None`. `java.awt.MenuComponent.getPeer()`."""
    return _menu_bar_peer


def showing(menu) -> bool:
    """Is this `Menu` part of the tree the peer was installed over?

    AWT asks `peer != null` of the component itself. PyFiji's `MenuItem` has no peer field
    — adding one would put a `__slots__` entry on every row in the tree for a question
    three statements ask — so the same answer is derived from the `parent` chain: walk up to the
    root `Menu` and ask whether the peered bar holds it. A top-level menu's `parent` is
    `None` because `MenuBar.add` does not set one, which is AWT's own arrangement
    (`MenuBar` is a `MenuComponent`, not a `MenuContainer` of `Menu.parent`'s kind).

    Identity and not equality: two `Menu`s with the same label are two menus, and a rebuild
    produces exactly that pair.
    """
    if _peered_bar is None:
        return False
    root = menu
    while root.parent is not None:
        root = root.parent
    return any(m is root for m in _peered_bar.menus)


def _item_added(menu, item, index) -> None:
    """`MenuPeer.addItem` / `insertItem`, reached from `Menu.add` and `Menu.insert`."""
    if _menu_bar_peer is not None and showing(menu):
        _menu_bar_peer.add_item(menu, item, index)


def _item_removed(menu, item, index) -> None:
    """`MenuPeer.delItem`, reached from `Menu.remove`, `Menu.add`'s move and
    `PopupMenu.remove_all`."""
    if _menu_bar_peer is not None and showing(menu):
        _menu_bar_peer.remove_item(menu, item, index)


def menu_bar() -> MenuBar:
    """The built bar, building it on first ask. `Menus.getMenuBar`, `:1301-1303`.

    **The lazy build is ij1's own**, and `get_commands` below is where ij1 spells it out:
    `if (pluginsTable==null && !isHeadless()) IJ.init()` (`:1342-1343`). ij1 needs it
    because a macro can ask for the command table before the window exists; PyFiji needs
    it because a test can, and because `ui/main_window` is not the only caller. So the
    guard is on the same state ij1 guards on — an empty table means nothing has been
    built — rather than on a flag of this module's own.
    """
    if _mbar is None:
        add_menu_bar()
    return _mbar


def get_commands() -> dict[str, str]:
    """`Menus.getCommands()`, `Menus.java:1341-1345` — *"the hashtable that associates
    commands with plugins"*, keyed by the exact menu label.

        if (pluginsTable==null && !GraphicsEnvironment.isHeadless()) IJ.init();
        return pluginsTable;

    This is the table `Executer` looks a clicked label up in, so it is the whole reason
    labels are primary keys. PyFiji's `executer.COMMANDS` is the *other* table — what
    PyFiji can actually run — and the two are deliberately separate: this one says what
    ij1 would answer with, which is what a refusal names.

    The headless test is not transcribed: it exists so a command-line ImageJ does not try
    to construct a `MenuBar` with no display, and this module's `Menu` is plain Python
    with no peer to fail on. Reproducing it would mean a *headless* PyFiji answered every
    label with nothing, which is a failure ij1 does not have either — its own
    `getCommands` returns null there and the caller crashes.
    """
    if _mbar is None:
        add_menu_bar()                                               # :1342-1343
    return _plugins_table


def get_imagej_menu(menu_path):
    """`Menus.getImageJMenu(String)`, `Menus.java:835-844` — **the cache lookup that does
    not build.**

        if (menus==null && !GraphicsEnvironment.isHeadless()) IJ.init();
        if (menus==null) return null;
        if (menus.get(menuPath)!=null) return getMenu(menuPath, false);
        else return null;

    **`getMenu` creates a menu that is not there and this one answers `null`**, which is
    the whole reason ij1 has both: `getMenu("Image>Nonesuch")` would attach an empty
    drop-down to the menu bar as a side effect of being asked. The `menus.get(...)!=null`
    test ahead of it is what makes this safe to call with a path from a plugin.

    One caller here: `IJ.get_luts`, which asks for `Image>Lookup Tables` and must be able
    to hear *no such menu* on an install that has none.

    The headless test is not transcribed, for `get_commands`' reason one function up.
    """
    if _mbar is None:
        add_menu_bar()                                               # :836-837
    if _menus.get(menu_path) is not None:                            # :840
        return get_menu(menu_path, False)                            # :841
    return None                                                      # :843


def find_menu(path):
    """The `Menu` at `path`, walking the built tree by the **titles on screen**.

    PyFiji's own, and the distinction from `_menus` is the reason it exists rather than
    being a lookup: ij1's cache is keyed by the path it was *asked* for, which keeps the
    underscore — `Image>Stacks>Animation_` — while the submenu's title is
    `name.replace('_',' ')`, so `Animation `. And four submenus are never in that cache at
    all, because `addPluginsMenu` calls `addSubMenu` directly (`:577`) and
    `addMenuBar` builds `Show Folder` and `Examples` with `new Menu`.

    So this walks, spelling a path the way `docs/wayfinder/command-inventory.tsv` does:
    `" > "` between segments, which is also what `MenuBar.leaves` yields. **Not ij1's
    `">"`**, deliberately — three submenu titles end in a space and a bare `">"` join
    would make `Plugins>New ` ambiguous with a label that happened to end in `>`.
    """
    node = None
    for want in path.split(" > "):
        items = menu_bar().menus if node is None else node.items
        node = next((i for i in items
                     if isinstance(i, Menu) and i.label == want), None)
        if node is None:
            return None
    return node


def menu_rows(path):
    """Every row label of one menu, in order, separators as `"-"`. `None` if no such menu.

    PyFiji's own, for the survey, the tests and the two tools that used to read
    `SUBMENU_ITEMS`. A *label* list rather than the rows-with-accelerators strings that
    table held: the accelerator is `MenuItem.shortcut` now, so a row's label is only ever
    its label — which is what makes a comparison against a measured `label` column
    direct rather than a parse.
    """
    menu = find_menu(path)
    return None if menu is None else [item.label for item in menu.items]


def shortcuts() -> dict[int, str]:
    """`Menus.getShortcuts()`, `:1347-1349` — key code to label, with Ctrl+Shift
    encoded as **code + 200** (`add_item`'s `:422`, and `Menus.java:1587`'s encoding
    read back at `:542`). Fiji reports 57 entries against 54 from the vendored file alone;
    hotkey *dispatch* is out of scope on map #64, so this is data a later ticket consumes
    rather than something wired.

    Builds on first ask, for the reason `get_commands` gives: an empty table means nothing
    has been built, and ij1 guards on exactly that state."""
    if _mbar is None:
        add_menu_bar()
    return _shortcuts


def plugin_count() -> int:
    """`Menus.getPluginCount()`, `:1351`. Counts every row that registered a class —
    not rows on screen, which is why it disagrees with a leaf count."""
    return _n_plugins


def macro_count() -> int:
    """`Menus.getMacroCount()`, `:1224`. **Not a row count** — `install_startup_macro_set`
    adds `macroNames.size()`, which counts tool and `AutoRun` declarations that never
    become rows, so on the team's install it is 17 where `Plugins ▸ Macros` gains five
    items. The startup line prints this number."""
    return _n_macros


def bump_macro_count(n) -> None:
    """`nMacros += n`, `Menus.java:1620`'s one statement, callable from outside.

    Needed because the statement's two reachable callers live in different ij1 classes:
    `installStartupMacroSet` here, and `Toolbar.restoreTools` through
    `installStartupMacros` — which is the one that lands on Fiji's install, since this
    module's ladder returns before reaching `:1620`. Exactly one of the two adds anything
    per launch on ADR 0001's target; a stock ij1 install, where rung 1 exists *and* Fiji's
    trigger fires, would count the same file twice. That is ij1's own arithmetic and not
    worth diverging from for a platform this project does not target — recorded so nobody
    reads the number as a row count on an install PyFiji has never been run against.
    """
    global _n_macros
    _n_macros += n


def macro_shortcuts() -> dict[int, str]:
    """`Menus.getMacroShortcuts()`, `:1356-1359` — **a second shortcut table**, made on
    first ask.

        if (macroShortcuts==null) macroShortcuts = new Hashtable();
        return macroShortcuts;

    ij1 keeps macro accelerators apart from menu ones *"to avoid conflicts with ImageJ menu
    shortcuts"* (`MacroInstaller.java:369-370`): a one-character shortcut declared by a
    macro lands here and never in `shortcuts()`, so `[j]` on `Save As JPEG... [j]` and
    `Ctrl+J` on `Plugins ▸ Macros ▸ Interactive Interpreter...` both work and neither
    displaces the other. Every entry is `^` plus the macro's name, bracket included.
    """
    global _macro_shortcuts
    if _macro_shortcuts is None:                                     # :1357
        _macro_shortcuts = {}                                        # :1358
    return _macro_shortcuts                                          # :1359


def macro_names() -> list[str]:
    """`MacroInstaller.macroNames`, reached through `getMacroCount()` — every name a macro
    file declared, tools and `AutoRun` included. PyFiji's accessor, because the list
    outlives the installer that filled it and `reset_menu_bar` has to clear it."""
    return _macro_names


def macros_menu() -> Menu | None:
    """`Menus.getMacrosMenu()`, `:1361-1363` — `Plugins ▸ Macros`, or `None` before the
    tree is built. `addPluginsMenu` assigns it (`:582-583`) when the `plug-in<NN>` family
    names that submenu, so it exists only because `IJ_Props.txt` says
    `plug-in06=">Macros[m]"`."""
    return _macros_menu


def install_popup_menu() -> PopupMenu:
    """`Menus.installPopupMenu(ImageJ)`, `Menus.java:1189-1208` — the image canvas's
    popup, built from `IJ_Props.txt`'s `popup` family.

        popup = new PopupMenu("");
        if (fontSize!=0 || scale>1.0) popup.setFont(getCachedFont());
        while (true) {
            count++;
            s = Prefs.getString("popup" + (count/10)%10 + count%10);
            if (s==null) break;
            if (s.equals("-")) popup.addSeparator();
            else if (!s.equals("")) { mi = new MenuItem(s); mi.addActionListener(ij); popup.add(mi); }
        }

    **This family is read by a method of its own, and that changes what #68 established.**
    `props_rows` is `addSubMenu`'s grammar — `"Label[k]", ij.plugin.Class("arg")` — and
    under it ten of the eleven `popup` entries are unparseable, which is what
    `test_the_props_families_are_the_submenus_and_the_popups_eleven_are_dead` asserts and
    what the map records. That assertion is right about `props_rows` and **must not be read
    as a statement about ij1's popup**: the loop above never reaches `addPluginItem`. It
    takes `Prefs.getString`'s value as the label *whole*, so `popup01=Show Info...` is a row
    called `Show Info...`, and all eleven entries produce rows — ten items and one
    separator. The popup families' shape is right for its own reader. Generalised as
    `CONTEXT.md`'s forty-third caution, because the same trap is available to any family a
    second method reads.

    So this is the one arm of the popup PyFiji can build **whole**, listener and all: a
    props row's `ij` listener means `ImageJ.actionPerformed` and therefore an ordinary
    `Executer` (`ImageJ.java:369-373`, with the image taken off the canvas the popup hangs
    on). It is also the arm nobody on ADR 0001's target ever sees, because
    `install_startup_macro_set` reaches `MacroInstaller.installPopupMenu` four statements
    later and that method calls `removeAll()`. Both facts are worth having in code rather
    than in prose: with no install (ADR 0017's floor) these eleven rows *are* PyFiji's
    popup, and with the team's install they are the eleven the macro file replaces.

    **One of the eleven names a command Fiji does not have.** `popup06=Duplicate Image...`
    — the label ij1 renamed to `Duplicate...` at some point without editing the props
    file, so `command-inventory.tsv` has no such row anywhere in the tree. It is a dead row
    inside dead data, it answers with ij1's own *"Unrecognized command"* rung, and it is
    left exactly as the file spells it: correcting it here would be PyFiji inventing a
    menu Fiji has not got.

    `fontSize`/`scale` are `Menus.getFontSize()` and `Prefs.getGuiScale()`, both at their
    defaults on this install (`menu_font_size` is where that is measured), so
    `setFont(getCachedFont())` is not reached and no font is set here.
    """
    from pyfiji.ij1 import prefs

    global _popup
    _popup = PopupMenu("")                                           # :1192
    count = 0
    while True:                                                      # :1195
        count += 1                                                   # :1196
        # `"popup" + (count/10)%10 + count%10` — integer division, so `popup01` … `popup11`
        # and then `popup12`, which the team's file does not have.
        s = prefs.get_string(f"popup{(count // 10) % 10}{count % 10}")   # :1197
        if s is None:
            break                                                    # :1198-1199
        if s == "-":
            _popup.add_separator()                                   # :1200-1201
        elif s != "":
            _popup.add(MenuItem(s, listener=LISTENER_IMAGEJ))        # :1202-1206
    return _popup


def popup_menu() -> PopupMenu | None:
    """`Menus.getPopupMenu()`, `:1462-1464` — the popup, or `None` before
    `install_popup_menu` has run.

    **Not built on first ask**, unlike `menu_bar` and `get_commands`. Those two are lazy
    because ij1's own `getCommands` is (`:1342-1343`'s `if (pluginsTable==null) IJ.init()`);
    `getPopupMenu` is a bare field read, and its two callers both test for null and do
    nothing — `MacroInstaller.installPopupMenu` (`:311-312`) and
    `ImageCanvas.handlePopupMenu` (`:1330`). Reproducing the laziness would give a
    right-click a popup in a PyFiji that had never installed one, which is a surface ij1
    does not have.
    """
    return _popup


def open_recent_menu() -> Menu | None:
    """`Menus.getOpenRecentMenu()`, `:1465-1467` — `File ▸ Open Recent`, or `None` before
    the tree is built. `Executer.openRecent` asks *this* rather than the preferences file,
    which is why a path `addOpenRecentItem` inserted since startup opens and a `recentNN`
    key that has since been overwritten does not."""
    return _open_recent_menu


def example_commands() -> set[str]:
    """The 85 `Help ▸ Examples` **action commands** — filenames, not labels.

    PyFiji's own accessor, and **not** on the click path: `executer.is_example` asks the five
    extensions and nothing else, because that is all `Editor.openExample` asks
    (`Editor.java:960-966`). A membership check there looked like an improvement and made
    the extension test dead; mutation testing found it and it is gone.

    What is left is a *test* seam — the 85 filenames, read off the tree so they cannot drift
    from `get_examples_menu`, for the assertion that every one of those rows carries a
    filename its label is not."""
    menu = find_menu("Help > Examples")
    if menu is None:
        return set()
    out = set()
    stack = [menu]
    while stack:
        current = stack.pop()
        for item in current.items:
            if isinstance(item, Menu):
                stack.append(item)
            elif item.action_command is not None:
                out.add(item.action_command)
    return out


def type_items() -> dict[str, MenuItem]:
    """The nine `Image ▸ Type` checkboxes, keyed by label — ij1's `gray8Item` through
    `HSB32Item` (`:79-80`).

    **The point of this accessor is what it leaves out.** `updateMenus` (`:1234-1290`)
    clears these nine and sets the one matching the current image's type; the tenth
    checkbox in the tree, `Help ▸ Examples ▸ Autorun Examples`, is not among them and must
    not be swept by that update. Before #70 built the tenth, *"every checkbox"* and
    *"the nine type rows"* named the same set, so `ui/` could read `item.checkbox` and be
    accidentally right."""
    if _mbar is None:
        add_menu_bar()
    return _type_items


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

#: The letters `addMenuBar` names by constant — `KeyEvent.VK_O` and the rest — which are
#: the ASCII codes of their uppercase forms, the same coincidence `convertShortcutToCode`
#: relies on. Spelled out one per name rather than derived with `ord`, because a citation
#: reads `KeyEvent.VK_O` and a reader should be able to find that name here.
VK_C, VK_D, VK_E, VK_F, VK_H, VK_I = 67, 68, 69, 70, 72, 73
VK_K, VK_M, VK_O, VK_P, VK_R, VK_S = 75, 77, 79, 80, 82, 83
VK_V, VK_W, VK_X = 86, 87, 88

#: `KeyEvent.VK_CLOSE_BRACKET`, and **the one punctuation accelerator in the whole
#: tree** — `Menus.java:236` gives it to `Window ▸ Show All`. `getKeyText` renders it
#: *"Close Bracket"*, so Fiji draws `Ctrl+Close Bracket` at 124 px where Qt would draw
#: `Ctrl+]` at 36; `fiji_menubar.ACCEL_KEY_TEXT` is where that is pinned. Nothing else
#: can reach a punctuation key, because `convertShortcutToCode` returns 0 for one.
VK_CLOSE_BRACKET = 93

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
    return (menu_code, *item)


def shortcut_token(code):
    """The text `MenuShortcut.toString()` names a key code by, as a token.

    **PyFiji's own bridge, not a transcription** — and it exists because the two ends
    were measured in different currencies. AWT's rule is
    `KeyEvent.getKeyText(code)`, but `fiji_menubar.ACCEL_KEY_TEXT` is keyed by *ij1's
    bracket token* (`]`, `N0`, …) because that is the form #21 measured against
    `MenuShortcut.toString()` in Fiji's own JVM. `add_item` records the code, as ij1
    does, so something has to turn one into the other.

    Exhaustive over what can reach the column, which is the reason it is safe:
    `convertShortcutToCode` accepts only letters, digits, `F1`-`F12` and the keypad, and
    the F-keys are zeroed at `Menus.java:539-541` before a `MenuShortcut` exists. So the
    reachable codes are letters and digits — where the code *is* the ASCII of the
    uppercase form, which is what makes that function's arithmetic work — the eighteen
    keypad codes, and `VK_CLOSE_BRACKET`, ij1's one punctuation accelerator
    (`Menus.java:234`).
    """
    if VK_NUMPAD0 <= code <= VK_NUMPAD9:
        return f"N{code - VK_NUMPAD0}"
    keypad = {VK_DIVIDE: "N/", VK_MULTIPLY: "N*", VK_SUBTRACT: "N-",
              VK_ADD: "N+", VK_DECIMAL: "N."}
    if code in keypad:
        return keypad[code]
    return chr(code)


def hotkeys():
    """Every `plugin<NN>` row of the preferences file, parsed, in file order.

    `installPlugins` stops at the first missing index (`Menus.java:604-605`), so
    a gap truncates the list — reproduced, because a file with `plugin00` and
    `plugin02` really does lose the second row in Fiji.

    **`prefs.get_string` and not `prefs.file_value`, as of #68.** ij1 reads these with
    `Prefs.getString` (`:603`), which is the *chained* lookup: `IJ_Props.txt` first, the
    user's file second. Neither file on this install holds a `plugin<NN>` key in the
    other's namespace, so the answer does not move — but reading one file where ij1 reads
    two was a divergence with no reason behind it, and `install_plugins` needs the same
    lookup for the eight-way routing.
    """
    from pyfiji.ij1 import prefs
    out = []
    for index in range(100):
        raw = prefs.get_string(f"plugin{index // 10 % 10}{index % 10}")
        if raw is None:
            break
        entry = parse_plugin_entry(raw)
        if entry is not None:
            out.append(entry)
    return out


# ---------------------------------------------------------------------------
# IJ_Props.txt's rows — read from the file, through Prefs
# ---------------------------------------------------------------------------
# **The table that used to be here is gone.** `IJ_PROPS` was 76 keys of the file
# hand-copied into a Python literal, five families of it, and this module's docstring
# called it a transcription while `prefs.get_images_url` reached *back* into it for a
# preference — a read crossing the wrong way, which that function's docstring declared as
# a divergence. ADR 0017 §2 settles both: the file is vendored whole as
# `src/pyfiji/ij1/IJ_Props.txt`, `prefs.load_props` reads it through ij1's own two rungs,
# and every row below arrives through `Prefs.getString`.
#
# What the copy cost, concretely: `docs/wayfinder/command-inventory-props.tsv` is the
# committed dump of all 378 entries and **one of its values is wrong**. `animation_01` is
# `"Start Animation [\]"` in the file and reads `[/]` in the TSV, because
# `command_inventory.js`' `path()` normalises backslashes for redaction and was applied to
# the value column. The same file's `label` column has it right, so one row of one
# reference contradicts itself — and the hand-copied literal happened to be right, which
# is luck rather than method. Reading the file is what removes the question.


def submenu_key(name):
    """`addSubMenu`'s prefix derivation, `Menus.java:469-473`.

        String key = name.toLowerCase(Locale.US);
        index = key.indexOf(' ');
        if (index>0) key = key.substring(0, index);

    Lowercase, then truncate at the first **space** — and at nothing else. **The
    trailing underscore surviving is the whole point**: `Tools_` lowercases to `tools_`
    and reads `tools_01`-`tools_12`, while `Analyze ▸ Tools` is named `Tools` and reads
    `tools01`-`tools09`. Two different submenus off one apparent prefix, and stripping
    the underscore would put nine analysis rows inside `Image ▸ Stacks`. `New_`/`New` is
    the same pair — ten rows against five.

    **And one derived prefix collides with a sibling's.** Both `Open Samples` and
    `Open Recent` truncate to `open`. Harmless in ij1 and here, because
    `addOpenRecentSubMenu` builds `File>Open Recent` with the one-argument `getMenu`
    overload (`:414`) and so never reaches the props loop. Worth naming: the safety comes
    from the *caller*, not from the key.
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

    A pure read, kept beside `add_sub_menu` rather than folded into it, because the
    survey and the tests want a submenu's rows without building a tree.
    """
    from pyfiji.ij1 import prefs

    key = submenu_key(name)
    out = []
    for count in range(1, 100):
        value = prefs.get_string(f"{key}{(count // 10) % 10}{count % 10}")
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

    Kept although `get_commands()` now holds the same mapping for the whole tree: this
    answers *one submenu*, which is what a per-submenu test asserts, and it answers
    without a menu bar having been built.
    """
    return {label: class_name
            for label, _token, _shift, class_name in props_rows(name)
            if label != "-" and class_name}


# ---------------------------------------------------------------------------
# addMenuBar and everything it calls — the port
# ---------------------------------------------------------------------------


def reset_menu_bar():
    """`addMenuBar`'s opening block, `Menus.java:100-108`.

        nPlugins = nMacros = userPluginsIndex = 0;
        addSorted = installingJars = duplicateCommand = false;
        error = null;  mbar = null;
        menus = new Properties();
        pluginsTable = new Hashtable();
        shortcuts = new Hashtable();
        pluginsPrefs = new Vector();
        macroShortcuts = null;

    Every one of these is re-initialised, which is what makes `Help ▸ Refresh Menus` a
    rebuild rather than a patch — and what makes a *second* `add_menu_bar` in one
    process safe, which PyFiji needs and a JVM gets for free.

    `installingJars`, `duplicateCommand` and `error` have no counterpart yet — all three
    belong to `installJarPlugins` ([#69](https://github.com/aseeber/PyFiji/issues/69)).
    Named rather than stubbed, so a reader can see the block is complete for what exists.

    **`pluginsPrefs` was the fourth of those and is `_plugins_prefs` as of
    [#655](https://github.com/aseeber/PyFiji/issues/655)**, cleared here at `:107` like the
    two tables above it. The clear is what stops `Help ▸ Refresh Menus` doubling every
    receipt: `install_plugins` appends one per `pluginNN` key it installs, and a rebuild
    runs that loop again over the same file.

    **`macroShortcuts` is `_macro_shortcuts` as of #70** and it is `None` here rather than
    empty, because `getMacroShortcuts` (`:1356-1359`) makes the table lazily and the
    difference between *"no macro file has been read"* and *"one was read and declared no
    shortcut"* is observable: `installStartupMacroSet` runs after `addMenuBar` returns.

    `_type_items` and `_macro_menu_base` are PyFiji's own, and both are cleared here for
    the same reason the rest of the block exists — a pytest process outlives a launch
    where a JVM does not.
    """
    global _mbar, _add_sorted, _n_plugins, _n_macros, _user_plugins_index
    global _menu_separators, _plugins_menu, _shortcuts_menu, _utilities_menu
    global _macros_menu, _window, _open_recent_menu, _macro_shortcuts
    _n_plugins = _n_macros = _user_plugins_index = 0                # :99
    _add_sorted = False                                             # :100
    _mbar = None                                                    # :102
    _menus.clear()                                                  # :104
    _plugins_table.clear()                                          # :105
    _shortcuts.clear()                                              # :106
    _plugins_prefs.clear()                                          # :107
    _macro_shortcuts = None
    # #69's scan outputs. `get_plugins` nulls `jarFiles`/`macroFiles` itself at
    # `:1071-1072`, so clearing them here is about a *reset with no scan following it* —
    # a test that resets and then reads must not see the previous build's jars.
    global _jar_files, _macro_files, _installing_jars, _duplicate_command
    _jar_files = _macro_files = None
    _installing_jars = _duplicate_command = False
    _menu_entry_to_jar_file.clear()                                         # :108
    _menu_separators = None                                         # see :257
    _plugins_menu = _shortcuts_menu = _utilities_menu = None
    _macros_menu = _window = _open_recent_menu = None
    _type_items.clear()
    _macro_names.clear()
    # **`popup` is not in ij1's block** (`:99-107` does not mention it) **and is not cleared
    # here either, as of [#529](https://github.com/aseeber/PyFiji/issues/529)**. It was, with
    # a reason that read *"in ij1 that cannot be observed — `addMenuBar` is called again only
    # by `Help ▸ Refresh Menus`, which is `ImageJ_Updater` and then does install the popup
    # again"*. **The second half of that sentence is false and the row that made it checkable
    # is the row that was waiting on this file.** `Menus.installPopupMenu` (`:1189`) is the
    # only writer of `popup` and it has exactly one caller in the tree, `ImageJ.java:164`;
    # `updateImageJMenus` does not call it. What refills the popup across a rebuild is
    # `installStartupMacroSet` → `MacroInstaller.installPopupMenu` (`MacroInstaller.java:306`),
    # which opens with `if (popup==null) return` (`:311-312`) — so nulling it here would have
    # made a PyFiji rebuild destroy the popup where Fiji's keeps the object and refills it,
    # and `docs/wayfinder/menu-census.mr.a.tsv` is the reading: `popup` 25 rows → 13 on the
    # specimen whose toolset had replaced it.
    #
    # The process-hygiene half of the old reason is real and has moved to
    # `reset_popup_menu` below, which `tests/conftest.py` calls. A reset that models *a fresh
    # JVM* and a reset that models *ij1's own `:99-107`* are two resets, and this is the one
    # ij1 wrote.


def reset_popup_menu():
    """`Menus.popup` back to `null` — **PyFiji's own, and the one thing a JVM gets for free
    that `reset_menu_bar` must not pretend to do.**

    `clear_paths`' shape and `clear_paths`' argument, one field over. ij1 needs no such
    method: `popup` starts `null` on a fresh JVM and `Menus.installPopupMenu`
    (`ImageJ.java:164`) is the only thing that ever writes it, once per launch. What PyFiji
    has that a JVM does not is a *process* that outlives a launch, so a test that built a
    window leaves a `PopupMenu` the next test never asked for.

    **Separate from `reset_menu_bar` since
    [#529](https://github.com/aseeber/PyFiji/issues/529)**, because that function is
    `addMenuBar`'s `:99-107` and `Help ▸ Refresh Menus` calls it — see the note at the end of
    that block for what a nulled popup would have cost the rebuild. `tests/conftest.py` is the
    caller; nothing in `src/` calls it, which is what says the two resets really were two.
    """
    global _popup
    _popup = None


def add_separator(menu):
    """`Menus.addSeparator`, `Menus.java:928-930` — `menu.addSeparator()` and nothing
    else. A one-line wrapper in ij1 too; kept because `addPluginItem` calls *this* and
    `addMenuBar` calls the method directly, and a reader following either citation
    should land where ij1 lands."""
    menu.add_separator()


def add_item(menu, label, shortcut=0, shift=False):
    """`Menus.addItem`, `Menus.java:425-448` — the one place a row is created.

        if (shortcut==0) item = new MenuItem(label);
        else {
            if (shift) { item = new MenuItem(label, new MenuShortcut(shortcut, true));
                         shortcuts.put(shortcut+200, label); }
            else       { item = new MenuItem(label, new MenuShortcut(shortcut));
                         shortcuts.put(shortcut, label); }
        }
        if (addSorted) { ... } else menu.add(item);

    **`shortcut+200` is the encoding, not a second table**: `Menus.getShortcuts()` is
    keyed by code for a plain accelerator and by code+200 for a shifted one, which is the
    same +200 `convertShortcutToCode` produces at `:1587` and `addPluginItem` unpacks at
    `:542`. So the offset survives the round trip and the table has one key space.

    **`if (menu==null) return` (`:426-427`) is reachable and is transcribed.** It is not
    defensive padding: `installPlugins` routes a `plugin<NN>` row by a character code
    into `shortcutsMenu` or `utilitiesMenu`, and those fields are `null` unless the props
    file declared the submenu — so a `plugin00=h,…` line against an `IJ_Props.txt` with
    no `plug-in02` really does reach here with nothing to add to. ij1 then registers the
    *command* and draws no row, because `addPluginItem`'s `pluginsTable.put` is after the
    `addItem` call and does not depend on it.

    **`addSorted` is live as of [#69](https://github.com/aseeber/PyFiji/issues/69)**, and
    it is true for exactly one shape: `installJarPlugin`'s middle arm, a `plugins.config`
    line with no menu path in it. Four of the install's 397 lines take it. The flag is set
    immediately before `addPluginItem` and cleared immediately after (`:782`, `:800`), so
    it is live for one `addItem` call and cannot leak into the next line's — see
    `install_jar_plugin`.

    The two arms are **not** interchangeable. `addItemSorted` into the Plugins menu starts
    at `userPluginsIndex`, so a jar row sorts among the user's plugins rather than among
    `Plugins`' own props rows; `addOrdered` asks `addPluginSeparatorIfNeeded` for its start
    instead, which both adds the separator and reports where the sorted region begins.
    """
    if menu is None:                                                 # :426-427
        return None
    item = MenuItem(label, shortcut, shift)                          # :428-438
    if shortcut != 0:
        _shortcuts[shortcut + (200 if shift else 0)] = label         # :434, :437
    if _add_sorted:                                                  # :440
        if menu is _plugins_menu:
            add_item_sorted(menu, item, _user_plugins_index)         # :441-442
        else:
            add_ordered(menu, item)                                  # :444
    else:
        menu.add(item)                                               # :446
    return item


def add_plug_in_item(menu, label, class_name, shortcut=0, shift=False):
    """`Menus.addPlugInItem`, `Menus.java:443-447` — a row **and** its command.

        pluginsTable.put(label, className);
        nPlugins++;
        addItem(menu, label, shortcut, shift);

    **Note ij1's capitalisation**: this is `addPlugInItem` with a capital I, and
    `add_plugin_item` below is `addPluginItem` without one. Two different methods whose
    names differ by one letter — the same hazard `getPlugInsPath` against the
    `pluginsPath` field already has a note about. This one takes a label and a class
    name; that one takes a raw `IJ_Props.txt` line and parses it.
    """
    global _n_plugins
    _plugins_table[label] = class_name                               # :444
    _n_plugins += 1                                                  # :445
    return add_item(menu, label, shortcut, shift)                     # :446


def add_checkbox_item(menu, label, class_name):
    """`Menus.addCheckboxItem`, `Menus.java:449-456` — the ten checkable rows.

        pluginsTable.put(label, className); nPlugins++;
        CheckboxMenuItem item = new CheckboxMenuItem(label);
        menu.add(item); item.addItemListener(ij); item.setState(false);

    **It does not go through `addItem`**, which is why a `CheckboxMenuItem` can never
    carry an accelerator and why `addSorted` cannot reach it. `setState(false)` is the
    initial glyph: `Menus.updateMenus` decides which one is ticked, and with no image
    open the answer is none — see `checked_type_label`.
    """
    global _n_plugins
    _plugins_table[label] = class_name                               # :450
    _n_plugins += 1                                                  # :451
    return menu.add(MenuItem(label, checkbox=True))                   # :452-455


def decoded_code(token):
    """The key code `addPluginItem` hands `addItem` at `:546`.

    `parse_plugin_item` returns the *token* and the shift flag but not the code, because
    the two callers that had it only ever wanted the character for the accelerator
    column. `addPluginItem` keeps both: `convertShortcutToCode`'s answer with the +200
    shift encoding taken back off (`:542-545`), which `add_item` then puts back on for
    the shortcut table. So the offset survives one round trip and the table has one key
    space — see `add_item`.

    Empty token means the row has no accelerator, which includes every function key:
    `parse_plugin_item` zeroes both at `:539-541` because `[F1]` stays in the label.
    """
    if not token:
        return 0
    code = shortcut_code(token)
    return code - 200 if code in SHIFT_ENCODED else code


def add_plugin_item(menu, s):
    """`Menus.addPluginItem`, `Menus.java:517-555` — one raw line, parsed and added.

    The other half of `parse_plugin_item`, which is the same lines read for their
    *result*; this is the version that mutates the tree. Two callers in ij1 and both are
    here: `addSubMenu` (a `<prefix><NN>` line of `IJ_Props.txt`) and `installPlugins` (a
    `plugin<NN>` line of the user's `IJ_Prefs.txt`, with the menu code already stripped).

    `installingJars` and `duplicateCommand` (`:550-551`) are #69's and are not read.
    """
    global _n_plugins
    item = parse_plugin_item(s)
    if item is None:                                                 # :524-525
        return None
    label, token, shift, class_name = item
    if label == "-":                                                 # :518-522
        add_separator(menu)
        return None
    added = add_item(menu, label, decoded_code(token), shift)          # :546
    _plugins_table[label] = class_name                               # :553
    _n_plugins += 1                                                  # :554
    return added


def add_sub_menu(menu, name):
    """`Menus.addSubMenu`, `Menus.java:467-489` — a submenu filled from the props file.

        Menu submenu = new Menu(name.replace('_', ' '));
        ... key derivation ...
        for (int count=1; count<100; count++) {
            value = Prefs.getString(key + (count/10)%10 + count%10);
            if (value==null) break;
            if (count==1) menu.add(submenu);
            if (value.equals("-")) submenu.addSeparator();
            else addPluginItem(submenu, value);
        }
        if (name.equals("Lookup Tables") && applet==null) addLuts(submenu);

    **A submenu whose first props key is missing is never attached to its parent**, so a
    props file without a family leaves no empty row behind — which is what makes the
    vendored file's coverage decide how many submenus the bare menu has, rather than the 26
    call sites deciding it.

    **The line that does that is the `break`, not `if (count==1)`.** Mutation testing said
    so: removing the `count==1` guard changes nothing, because the `break` at `:477-478`
    fires before it on the missing-first-key path, and on every other path `Menu.add`
    *moves* rather than copies — so adding the submenu once per row leaves it exactly where
    adding it once did. The guard is defensive in ij1 too. Worth writing down because the
    obvious reading gets it the other way round, and a test that credited the guard would
    have been asserting the break.

    `name.replace('_', ' ')` is where three of the tree's trailing spaces come from; see
    `submenu_key`.
    """
    submenu = Menu(name.replace("_", " "))                           # :471
    key = submenu_key(name)                                          # :469-474
    for count in range(1, 100):                                      # :475
        from pyfiji.ij1 import prefs

        value = prefs.get_string(f"{key}{(count // 10) % 10}{count % 10}")   # :476
        if value is None:
            break                                                    # :477-478
        if count == 1:
            menu.add(submenu)                                        # :479-480
        if value == "-":
            submenu.add_separator()                                  # :481-482
        else:
            add_plugin_item(submenu, value)                          # :484
    if name == "Lookup Tables":                                      # :486
        add_luts(submenu)
    return submenu


def add_luts(submenu):
    """`Menus.addLuts`, `Menus.java:492-515` — one row per `.lut` file in `luts/`,
    **36 on the team's install**.

        String path = IJ.getDirectory("luts");
        if (path==null) return;
        File f = new File(path);
        String[] list = null;
        if (applet==null && f.exists() && f.isDirectory()) list = f.list();
        if (list==null) return;
        if (IJ.isLinux() || IJ.isMacOSX()) Arrays.sort(list);
        submenu.addSeparator();
        for (int i=0; i<list.length; i++) {
            String name = list[i];
            if (name.endsWith(".lut")) {
                name = name.substring(0,name.length()-4);
                if (name.contains("_") && !name.contains(" "))
                    name = name.replace("_", " ");
                ... submenu.add(new MenuItem(name)); nPlugins++; } }

    FOUR THINGS THE ROWS TURN ON
    ============================
    **ij1 does not sort on Windows** (`:500-501`) — `Arrays.sort` is guarded by
    `IJ.isLinux() || IJ.isMacOSX()`, so on ADR 0001's branch the order is whatever
    `File.list()` returns, i.e. the filesystem's. `os.listdir` is the same call and on
    NTFS both come back case-insensitively collated, which is why
    `docs/wayfinder/luts-listing.tsv`'s order *looks* sorted while the code below has no
    sort in it. Committing that listing is what makes the distinction assertable: a
    reading that sorted would agree with the measurement on this directory and disagree
    on the first one holding `a.lut` and `B.lut`.

    **The separator at `:502` is unconditional and outside the loop**, so an install with
    a `luts/` directory holding no `.lut` file still gains a separator row — and
    `docs/wayfinder/command-inventory.tsv` counts separators as rows with an `idx`, so
    that one is measured (`Image ▸ Lookup Tables` idx 15) rather than inferred. It is also
    *after* the two early returns, so no directory means no separator either.

    **`_` becomes a space only when the name has no space already** (`:507-508`), after
    the `.lut` is stripped. One filename cannot be on both sides of that `&&`, which is
    why the fixture holds a pair: `Fixture_Ramp.lut` becomes `Fixture Ramp` and
    `fixture invert.lut` keeps its space. Both are `.replace` over the *whole* name, so a
    name with two underscores loses both.

    **`nPlugins++` at `:512` but no `pluginsTable.put`** — a LUT row is a menu item and
    nothing else, which is the whole reason these rows need
    [ADR 0018](../../../docs/adr/0018-refusal-classes.md)'s `NeedsMechanism`:
    `Executer.runCommand`'s `loadLut` rung answers them off the label
    (`Executer.java:211-237`, which spells the label back into a filename four different
    ways before giving up).

    Called from `add_sub_menu` rather than from `add_menu_bar`, because that is ij1's own
    call site (`:486-487`) and *where* decides which side of the separator the props rows
    land on.
    """
    from pyfiji.ij1 import ij

    path = ij.get_directory("luts")                                  # :493
    if path is None:
        return                                                       # :494
    if not (os.path.exists(path) and os.path.isdir(path)):           # :495, :497
        return                                                       # :499, list stays None
    listing = os.listdir(path)                                       # :498, File.list()
    # `:500-501` — `Arrays.sort(list)` on Linux and macOS only. ADR 0001 pins Windows,
    # so the sort is deliberately absent rather than forgotten; see the docstring.
    submenu.add_separator()                                          # :502
    for name in listing:                                             # :503-504
        if name.endswith(".lut"):                                    # :505
            name = name[:-4]                                         # :506
            if "_" in name and " " not in name:                      # :507
                name = name.replace("_", " ")                        # :508
            submenu.add(MenuItem(name))                              # :509-510
            global _n_plugins
            _n_plugins += 1                                          # :512


def add_open_recent_sub_menu(menu):
    """`Menus.addOpenRecentSubMenu`, `Menus.java:413-423` — **the second seam
    [#70](https://github.com/aseeber/PyFiji/issues/70) fills.**

        openRecentMenu = getMenu("File>Open Recent");
        for (int i=0; i<MAX_OPEN_RECENT_ITEMS; i++) {
            String path = Prefs.getString("recent" + (i/10)%10 + i%10);
            if (path==null) break;
            ... openRecentMenu.add(new MenuItem(path)); }
        menu.add(openRecentMenu);

    **The submenu is created and attached whether or not it has rows**, which is the
    opposite of `addSubMenu`'s behaviour — so `File ▸ Open Recent` is an *empty* submenu on
    a fresh install and a row on the File menu regardless. That is why the row exists here
    today with nothing under it rather than not existing at all.

    **And `menu.add(openRecentMenu)` at `:422` is redundant**, which mutation testing found
    and which is the same shape as `addSubMenu`'s `count==1`: `getMenu` has already attached
    the new submenu to its parent at `:879`, and `Menu.add` moves rather than copies, so
    deleting the line changes nothing. Transcribed because ij1 has it; named as redundant
    because a reader who thought it was what put the row on the File menu would draw the
    wrong conclusion about `getMenu`.

    **The one-argument `getMenu` is what is load-bearing here**, and it is the line the
    prefix collision turns on: `submenu_key("Open Recent")` is `open`, the same key
    `File ▸ Open Samples` derives, so `getMenu(path, True)` would read `open01`-`open30`
    into this submenu. The safety comes from the *caller* passing `false`, not from the key.

    **The loop's key is `"recent" + (i/10)%10 + i%10`**, so it is `recent00`-`recent14`
    with a two-digit tail and never `recent0`. `MAX_OPEN_RECENT_ITEMS` is 15 and the
    team's file holds exactly 15 keys, so the count on screen is a **cap this machine
    happens to have reached** rather than a number the file chose — `addOpenRecentItem`
    (`:1444-1460`) is the other half, dropping index 14 to insert at 0.

    **Every row's label is an absolute path, and that is this map's one redaction
    hazard.** ij1 shows the last fifteen files a user opened; on this machine those
    include a company drive with project and colleague names in it. PyFiji showing them at
    run time is correct — it is the same file ij1 reads — but `docs/wayfinder`'s reference
    writes them `<recent N>` and `docs/wayfinder/ij-prefs-fixture.txt` holds synthetic
    `C:\\fixture\\fileNNN.tif` paths, so no test ever sees a real one.
    `tools/redaction_sweep.py --check` is what keeps that true.
    """
    from pyfiji.ij1 import prefs

    global _open_recent_menu
    _open_recent_menu = get_menu("File>Open Recent")                 # :414
    for i in range(MAX_OPEN_RECENT_ITEMS):                           # :415
        path = prefs.get_string(f"recent{(i // 10) % 10}{i % 10}")   # :416
        if path is None:
            break                                                    # :417
        _open_recent_menu.add(MenuItem(path))                        # :418-419
    menu.add(_open_recent_menu)                                      # :422
    return _open_recent_menu


def get_examples_menu():
    """`Menus.getExamplesMenu`, `Menus.java:286-404` — **85 rows written out longhand**,
    in seven submenus, and the one generator on map #64 that reads nothing at all.

    THE ROWS ARE SOURCE, AND THE INVENTORY READ THEM AS FILES
    =========================================================
    `docs/wayfinder/command-inventory.tsv` files these 85 as file-driven, one per bundled
    script, and they are not: every one is an `addExample` call in this method. What made
    them look file-driven is `addExample` itself (`:406-411`):

        MenuItem item = new MenuItem(label);
        menu.add(item);
        item.setActionCommand(command);

    — the item's **action command is a filename** where its label is a title, so a probe
    reading action commands out of a running instance sees `Example_Plot_.ijm` and
    concludes a folder was scanned. It is the only place in the tree where label and
    action diverge, which is why `MenuItem.action_command` exists on this module's item
    class. The consequence for PyFiji is that these rows survive with **no install**: they
    are part of ADR 0017's install-independent floor, and the files they name are
    `Editor.openExample`'s problem rather than this method's.

    **Nothing here is conditional.** The measured per-submenu counts match the source
    exactly — Plots 14, Tools 6, Macro 19, JavaScript 30, BeanShell 5, Python 4, Java 7 —
    so the *85 against ~81 on screen* discrepancy map #64 was charted with was a miscount
    and not a filter. `grep -c 'addExample('` counted the method's own declaration.

    **Six of the 85 are not `Editor.openExample`'s, and the entry column says which.**
    Four name an ij1 class — `Plugin`, `Plugin Filter`, `Plugin Frame` and `Plugin Tool`
    are `ij.plugin.NewPlugin("plugin"/"filter"/"frame"/"plugin-tool")` — and two are
    `script:Examples/Plasma_Cloud.rb`, a Ruby path belonging with
    [#71](https://github.com/aseeber/PyFiji/issues/71)'s half. So `executer` branches on
    the entry rather than treating the 85 as uniform, and 79 have no entry at all.

    TWO ROWS THAT ARE NOT AMONG THE 85
    ==================================
    `Autorun Examples` is a `CheckboxMenuItem` (`:398-401`) whose state is
    `Prefs.autoRunExamples` — `options2` bit 6, absent from the team's file and from the
    fixture, so ij1's non-Mac default leaves it **off** and the measurement agrees. It is
    the tenth checkbox in the tree.

    `Open as Panel` is **not this method's**: `addMenuBar` adds it at `:250`, after this
    returns and before `help.add(examplesMenu)` at `:251`, which is why it is the last row
    of the submenu and the only one here with a command-table entry.

    The 85 calls below are **generated from ij1's source rather than retyped**, for the
    reason `tests/fiji_rows.py` gives about the measured TSVs. `submenu.addActionListener`
    (`:303` and its six siblings) has no line here: ij1 binds the listener per submenu
    because AWT dispatches to the *menu*, where `ui/main_window` makes one `QAction` per
    item — a divergence in the toolkit's event model, not in the rows.
    """
    from pyfiji.ij1 import prefs

    menu = Menu("Examples")                                          # :287
    submenu = Menu("Plots")                                     # :288
    add_example(submenu, "Example Plot", "Example_Plot_.ijm")   # :289
    add_example(submenu, "Semi-log Plot", "Semi-log_Plot_.ijm") # :290
    add_example(submenu, "Arrow Plot", "Arrow_Plot_.ijm")       # :291
    add_example(submenu, "Damped Wave Plot", "Damped_Wave_Plot_.ijm") # :292
    add_example(submenu, "Dynamic Plot", "Dynamic_Plot_.ijm")   # :293
    add_example(submenu, "Dynamic Plot 2D", "Dynamic_Plot_2D_.ijm") # :294
    add_example(submenu, "Custom Plot Symbols", "Custom_Plot_Symbols_.ijm") # :295
    add_example(submenu, "Histograms", "Histograms_.ijm")       # :296
    add_example(submenu, "Bar Charts", "Bar_Charts_.ijm")       # :297
    add_example(submenu, "Shapes", "Plot_Shapes_.ijm")          # :298
    add_example(submenu, "Plot Styles", "Plot_Styles_.ijm")     # :299
    add_example(submenu, "Random Data", "Random_Data_.ijm")     # :300
    add_example(submenu, "Plot Results", "Plot_Results_.ijm")   # :301
    add_example(submenu, "Plot With Spectrum", "Plot_With_Spectrum_.ijm") # :302
    menu.add(submenu)                                           # :304
    submenu = Menu("Tools")                                     # :306
    add_example(submenu, "Annular Selection", "Annular_Selection_Tool.ijm") # :307
    add_example(submenu, "Big Cursor", "Big_Cursor_Tool.ijm")   # :308
    add_example(submenu, "Circle Tool", "Circle_Tool.ijm")      # :309
    add_example(submenu, "Point Picker", "Point_Picker_Tool.ijm") # :310
    add_example(submenu, "Star Tool", "Star_Tool.ijm")          # :311
    add_example(submenu, "Animated Icon Tool", "Animated_Icon_Tool.ijm") # :312
    menu.add(submenu)                                           # :314
    submenu = Menu("Macro")                                     # :316
    add_example(submenu, "Sphere", "Sphere.ijm")                # :317
    add_example(submenu, "Dialog Box", "Dialog_Box.ijm")        # :318
    add_example(submenu, "Process Folder", "Batch_Process_Folder.ijm") # :319
    add_example(submenu, "OpenDialog Demo", "OpenDialog_Demo.ijm") # :320
    add_example(submenu, "Save All Images", "Save_All_Images.ijm") # :321
    add_example(submenu, "Sine/Cosine Table", "Sine_Cosine_Table.ijm") # :322
    add_example(submenu, "Non-numeric Table", "Non-numeric_Table.ijm") # :323
    add_example(submenu, "Overlay", "Overlay.ijm")              # :324
    add_example(submenu, "Stack Overlay", "Stack_Overlay.ijm")  # :325
    add_example(submenu, "Array Functions", "Array_Functions.ijm") # :326
    add_example(submenu, "Dual Progress Bars", "Dual_Progress_Bars.ijm") # :327
    add_example(submenu, "Grab Viridis Colormap", "Grab_Viridis_Colormap.ijm") # :328
    add_example(submenu, "Custom Measurement", "Custom_Measurement.ijm") # :329
    add_example(submenu, "Synthetic Images", "Synthetic_Images.ijm") # :330
    add_example(submenu, "Spiral Rotation", "Spiral_Rotation.ijm") # :331
    add_example(submenu, "Curve Fitting", "Curve_Fitting.ijm")  # :332
    add_example(submenu, "Colors of 2021", "Colors_of_2021.ijm") # :333
    add_example(submenu, "Turtle Graphics", "Turtle_Graphics.ijm") # :334
    add_example(submenu, "Easter Eggs", "Easter_Eggs.ijm")      # :335
    menu.add(submenu)                                           # :337
    submenu = Menu("JavaScript")                                # :339
    add_example(submenu, "Sphere", "Sphere.js")                 # :340
    add_example(submenu, "Plasma Cloud", "Plasma_Cloud.js")     # :341
    add_example(submenu, "Cloud Debugger", "Cloud_Debugger.js") # :342
    add_example(submenu, "Synthetic Images", "Synthetic_Images.js") # :343
    add_example(submenu, "Points", "Points.js")                 # :344
    add_example(submenu, "Spiral Rotation", "Spiral_Rotation.js") # :345
    add_example(submenu, "Example Plot", "Example_Plot.js")     # :346
    add_example(submenu, "Semi-log Plot", "Semi-log_Plot.js")   # :347
    add_example(submenu, "Arrow Plot", "Arrow_Plot.js")         # :348
    add_example(submenu, "Dynamic Plot", "Dynamic_Plot.js")     # :349
    add_example(submenu, "Plot Styles", "Plot_Styles.js")       # :350
    add_example(submenu, "Plot Random Data", "Plot_Random_Data.js") # :351
    add_example(submenu, "Histogram Plots", "Histogram_Plots.js") # :352
    add_example(submenu, "JPEG Quality Plot", "JPEG_Quality_Plot.js") # :353
    add_example(submenu, "Process Folder", "Batch_Process_Folder.js") # :354
    add_example(submenu, "Sine/Cosine Table", "Sine_Cosine_Table.js") # :355
    add_example(submenu, "Non-numeric Table", "Non-numeric_Table.js") # :356
    add_example(submenu, "Overlay", "Overlay.js")               # :357
    add_example(submenu, "Stack Overlay", "Stack_Overlay.js")   # :358
    add_example(submenu, "Dual Progress Bars", "Dual_Progress_Bars.js") # :359
    add_example(submenu, "Gamma Adjuster", "Gamma_Adjuster.js") # :360
    add_example(submenu, "Custom Measurement", "Custom_Measurement.js") # :361
    add_example(submenu, "Terabyte VirtualStack", "Terabyte_VirtualStack.js") # :362
    add_example(submenu, "Event Listener", "Event_Listener.js") # :363
    add_example(submenu, "FFT Filter", "FFT_Filter.js")         # :364
    add_example(submenu, "Curve Fitting", "Curve_Fitting.js")   # :365
    add_example(submenu, "Overlay Text", "Overlay_Text.js")     # :366
    add_example(submenu, "Crop Multiple Rois", "Crop_Multiple_Rois.js") # :367
    add_example(submenu, "Show all LUTs", "Show_all_LUTs.js")   # :368
    add_example(submenu, "Dialog Demo", "Dialog_Demo.js")       # :369
    menu.add(submenu)                                           # :371
    submenu = Menu("BeanShell")                                 # :372
    add_example(submenu, "Sphere", "Sphere.bsh")                # :373
    add_example(submenu, "Example Plot", "Example_Plot.bsh")    # :374
    add_example(submenu, "Semi-log Plot", "Semi-log_Plot.bsh")  # :375
    add_example(submenu, "Arrow Plot", "Arrow_Plot.bsh")        # :376
    add_example(submenu, "Sine/Cosine Table", "Sine_Cosine_Table.bsh") # :377
    menu.add(submenu)                                           # :379
    submenu = Menu("Python")                                    # :380
    add_example(submenu, "Sphere", "Sphere.py")                 # :381
    add_example(submenu, "Animated Gaussian Blur", "Animated_Gaussian_Blur.py") # :382
    add_example(submenu, "Spiral Rotation", "Spiral_Rotation.py") # :383
    add_example(submenu, "Overlay", "Overlay.py")               # :384
    menu.add(submenu)                                           # :386
    submenu = Menu("Java")                                      # :387
    add_example(submenu, "Sphere", "Sphere_.java")              # :388
    add_example(submenu, "Plasma Cloud", "Plasma_Cloud.java")   # :389
    add_example(submenu, "Gamma Adjuster", "Gamma_Adjuster.java") # :390
    add_example(submenu, "Plugin", "My_Plugin.java")            # :391
    add_example(submenu, "Plugin Filter", "Filter_Plugin.java") # :392
    add_example(submenu, "Plugin Frame", "Plugin_Frame.java")   # :393
    add_example(submenu, "Plugin Tool", "Prototype_Tool.java")  # :394
    menu.add(submenu)                                           # :396
    menu.add_separator()                                        # :397
    item = MenuItem("Autorun Examples", checkbox=True)               # :398
    menu.add(item)                                                   # :399
    item.state = prefs.auto_run_examples()                           # :401
    return menu                                                      # :403


def add_example(menu, label, command):
    """`Menus.addExample`, `Menus.java:406-411` — the three lines that make a
    `Help ▸ Examples` row a different kind of row.

        MenuItem item = new MenuItem(label);
        menu.add(item);
        item.setActionCommand(command);

    **No `pluginsTable.put` and no `nPlugins++`.** `addPlugInItem` does both and
    `addExample` does neither, so these 85 rows are outside `Menus.getCommands()` entirely
    — which is why `Executer.runCommand`'s `else` branch has an `Editor.openExample(cmd)`
    rung (`Executer.java:163-166`) and why the label alone is not enough to answer one.

    `command` is a **filename**, and the divergence from the label is the whole point: a
    reader of the running instance's action commands sees `Sphere.js` and concludes a
    folder was scanned. Six of the 85 do have a table entry, put there by Fiji's bridge
    rather than by this method — see the caller.
    """
    item = MenuItem(label, action_command=command)                   # :407, :409
    menu.add(item)                                                   # :408


def get_menu(menu_name, read_from_props=False):
    """`Menus.getMenu`, `Menus.java:850-889` — the whole tree, in one function.

        if (menuName.endsWith(">")) menuName = menuName.substring(0, len-1);
        Menu result = (Menu)menus.get(menuName);
        if (result==null) {
            int offset = menuName.lastIndexOf('>');
            if (offset < 0) {
                result = new Menu(menuName);
                if (mbar == null) mbar = new MenuBar();
                if (menuName.equals("Help")) mbar.setHelpMenu(result);
                else mbar.add(result);
                if (menuName.equals("Window")) window = result;
                else if (menuName.equals("Plugins")) pluginsMenu = result;
            } else {
                String parentName = menuName.substring(0, offset);
                String menuItemName = menuName.substring(offset + 1);
                Menu parentMenu = getMenu(parentName);
                result = new Menu(menuItemName);
                addPluginSeparatorIfNeeded(parentMenu);
                if (readFromProps) result = addSubMenu(parentMenu, menuItemName);
                else if (parentName.startsWith("Plugins") && menuSeparators != null)
                    addItemSorted(...);
                else parentMenu.add(result);
                if (menuName.equals("File>Open Recent")) openRecentMenu = result;
            }
            menus.put(menuName, result);
        }

    THREE THINGS WORTH READING TWICE
    ================================
    **The cache is keyed by the full path**, so `getMenu("Image>Stacks>Tools_")` and
    `getMenu("Analyze>Tools")` are different entries — which is what lets two submenus
    called `Tools` exist, and is the other half of `submenu_key`'s underscore.

    **`result = new Menu(menuItemName)` happens before the `readFromProps` test and is
    then thrown away** (`:869`, reassigned at `:872`). A faithful reading has to notice
    that, because the object that lands in the cache is `addSubMenu`'s and not that one —
    and `addSubMenu`'s is titled `name.replace('_',' ')` where this one is titled `name`.
    So `menus` holds `Animation ` under the key `Image>Stacks>Animation_`: the key keeps
    the underscore and the title does not.

    **The parent is fetched with the ONE-argument overload** (`:868`), so a parent created
    on the way to a child never reads the props file. Nothing in the tree relies on it —
    every parent path is asked for explicitly first — but it means the order of the 26
    `getMenu(path, true)` calls decides the order of the *bar*, not just of the rows.

    `addPluginSeparatorIfNeeded` is a no-op *while the props tree is being built*:
    `menuSeparators` is null until `installPlugins` (`:257`), and the method returns 0
    without adding when it is (`:698-700`). **Both change during `installPlugins`**, which
    is when the `addItemSorted` arm below and the trailing-`>` strip above finally have a
    caller — `getPluginsSubmenu`, reached from `installJarPlugin` and `installMacro`. #68
    exercised both directly and said so; #69 gave them the caller they were waiting for.
    """
    global _mbar, _window, _plugins_menu, _open_recent_menu
    if menu_name.endswith(">"):                                      # :851-852
        menu_name = menu_name[:-1]
    result = _menus.get(menu_name)                                   # :853
    if result is None:                                               # :854
        offset = menu_name.rfind(">")                                # :855
        if offset < 0:                                                # :856
            result = Menu(menu_name)                                 # :857
            if _mbar is None:
                _mbar = MenuBar()                                    # :858-859
            if menu_name == "Help":
                _mbar.set_help_menu(result)                          # :860-861
            else:
                _mbar.add(result)                                    # :863
            if menu_name == "Window":
                _window = result                                     # :864-865
            elif menu_name == "Plugins":
                _plugins_menu = result                               # :866-867
        else:
            parent_name = menu_name[:offset]                         # :869
            menu_item_name = menu_name[offset + 1:]                  # :870
            parent_menu = get_menu(parent_name)                      # :871
            result = Menu(menu_item_name)                            # :872
            add_plugin_separator_if_needed(parent_menu)              # :873
            if read_from_props:
                result = add_sub_menu(parent_menu, menu_item_name)   # :874-875
            elif parent_name.startswith("Plugins") and _menu_separators is not None:
                # `:876-877` — **live as of #69**, and `getPluginsSubmenu` is its only
                # caller: both conditions need a `Plugins`-prefixed parent asked for
                # while `menuSeparators` exists, which is during `installPlugins` only.
                # The start index is `userPluginsIndex` for a direct child of `Plugins`
                # and **0** for a deeper one — so `Plugins ▸ A ▸ B` sorts among all of
                # `A`'s items where `Plugins ▸ A` sorts only below the user's plugins.
                add_item_sorted(parent_menu, result,
                                _user_plugins_index if parent_name == "Plugins" else 0)
            else:
                parent_menu.add(result)                              # :879
            if menu_name == "File>Open Recent":
                _open_recent_menu = result                           # :880-881
        _menus[menu_name] = result                                    # :883
    return result


def add_plugin_separator_if_needed(menu):
    """`Menus.addPluginSeparatorIfNeeded`, `Menus.java:697-708`.

        if (menuSeparators == null) return 0;
        Integer i = menuSeparators.get(menu);
        if (i == null) {
            if (menu.getItemCount() > 0) addSeparator(menu);
            i = menu.getItemCount();
            menuSeparators.put(menu, i);
        }
        return i;

    **Inert throughout `addMenuBar`** — `menuSeparators` is created one line before
    `installPlugins` (`:257`) and is null for every call above it — which is why the
    props-built tree has no separator anybody would struggle to account for. It is
    transcribed rather than skipped because `get_menu` calls it unconditionally and a
    reader following that line needs to arrive somewhere true.

    The `getItemCount() > 0` test is what stops a separator landing at the top of an
    empty menu, and it counts separators as items — see `Menu.item_count`.
    """
    if _menu_separators is None:
        return 0
    key = id(menu)
    if key not in _menu_separators:
        if menu.item_count > 0:
            add_separator(menu)
        _menu_separators[key] = menu.item_count
    return _menu_separators[key]


#: `Menus.java:24-33` — the eight menu codes `installPlugins` routes a `plugin<NN>` row
#: by, as its own switch spells them. The comment at `:32` really does say `'h'=hotkey`.
PLUGINS_MENU = "p"
IMPORT_MENU = "i"
SAVE_AS_MENU = "s"
SHORTCUTS_MENU = "h"
ABOUT_MENU = "a"
FILTERS_MENU = "f"
TOOLS_MENU = "t"
UTILITIES_MENU = "u"

#: `Menus.java:40-45` — `installPlugin`'s return codes. Only the first four are reachable
#: from it; `NOT_INSTALLED` and `COMMAND_NOT_FOUND` are `uninstallPlugin`'s and
#: `Executer`'s, spelled here because ij1 declares the set together.
NORMAL_RETURN = 0
COMMAND_IN_USE = -1
INVALID_SHORTCUT = -2
SHORTCUT_IN_USE = -3
NOT_INSTALLED = -4
COMMAND_NOT_FOUND = -5


def command_in_use(command) -> bool:
    """`Menus.commandInUse`, `Menus.java:1543-1548` — `pluginsTable.get(command)!=null`.

    **`pluginsTable` is `get_commands()`** here: ij1 has one label-keyed table and this
    module's docstring says why PyFiji keeps that shape rather than splitting it.
    """
    return command in _plugins_table                                  # :1544


def valid_shortcut(shortcut) -> bool:
    """`Menus.validShortcut`, `Menus.java:1550-1560` — the *name*, checked before the code.

        if (shortcut.equals("")) return true;
        else if (len==1) return true;
        else if (shortcut.startsWith("F") && (len==2 || len==3)) return true;

    So `""`, any single character, and `F1`-`F99` are valid and nothing else is — which
    means `"zz"` is rejected here and never reaches `convertShortcutToCode`. `F99` passes
    the *name* test and then `convertShortcutToCode` returns 0 for it, so it installs with
    no accelerator: ij1 validates the spelling and not the key.
    """
    if shortcut == "":                                                # :1552-1553
        return True
    if len(shortcut) == 1:                                            # :1554-1555
        return True
    return shortcut.startswith("F") and len(shortcut) in (2, 3)       # :1556-1557


def shortcut_in_use(shortcut) -> bool:
    """`Menus.shortcutInUse`, `Menus.java:1562-1568` — is the *code* already a key?

    Reads the same `shortcuts` table `add_item` writes, so a `+200` shifted key collides
    with a shifted request and not with the plain one.
    """
    return shortcut_code(shortcut) in _shortcuts                      # :1563-1564


def bump_plugin_count(n) -> None:
    """`nPlugins += n`, callable from outside — the same shape `bump_macro_count` has.

    Needed because Fiji's bridge does this statement by reflection from another class:
    `net.imagej.legacy.IJ1Helper.addCommand` takes `Menus.nPlugins`, adds one and sets it
    back, immediately before calling `Menus.addItem`. `add_plug_in_item` does its own
    increment inline because ij1 spells it there; this is the out-of-class writer, and
    `pyfiji.fiji_hooks` is the only caller.
    """
    global _n_plugins
    _n_plugins += n


def install_plugin(plugin, menu_code, command, shortcut, ij=None) -> int:
    """`Menus.installPlugin`, `Menus.java:1479-1526` — *"adds a plugin based command to the
    end of a specified menu"*, ij1's own public API for a row added after the build.

        if (command.equals("")) return NORMAL_RETURN;          // uninstall
        if (commandInUse(command)) return COMMAND_IN_USE;
        if (!validShortcut(shortcut)) return INVALID_SHORTCUT;
        if (shortcutInUse(shortcut)) return SHORTCUT_IN_USE;
        switch (menuCode) { ... default: return 0; }
        int code = convertShortcutToCode(shortcut);
        ... functionKey ? command += " [F"+n+"]" : shortcuts.put(code, command) ...
        menu.add(item); item.addActionListener(ij);
        pluginsTable.put(command, plugin);
        pluginsPrefs.addElement(menuCode+",\\""+command+shortcut+"\\","+plugin);

    **Transcribed for #76, and its one caller on this install is Fiji's.**
    `Plugins ▸ Shortcuts ▸ *recent commands` is here — `fiji.util.Recent_Commands.run
    ("install")` calls this with `('fiji.util.Recent_Commands', 'h', '*recent commands',
    '9', IJ.getInstance())`, read off `plugins/Fiji_Plugins-3.1.3.jar`'s bytecode. ij1's
    own callers are `Plugins ▸ Shortcuts ▸ Add Shortcut...` and the macro function
    `Menus.installPlugin`, neither of which runs at startup.

    **`pluginsPrefs.addElement` at `:1524` is the line that explains the team's
    `IJ_Prefs.txt`.** Its `plugin03` reads `h,"*recent commands[9]",fiji.util.Recent_Commands`
    — which is *this* statement's output, saved by `Menus.savePreferences` at shutdown. So
    the preferences row is the **record of a previous launch's install**, not the reason the
    row exists: `installPlugins` reading it back cannot produce the row, because `:621`'s
    `found` test fails for a non-`ij.` class that lives in a jar rather than as a loose
    `.class` file. Three tickets read the prefs line as the row's source; it is its receipt.

    **The receipt is kept as of [#655](https://github.com/aseeber/PyFiji/issues/655)** —
    `_plugins_prefs` above — and `:1523` is the statement that makes it a *different string
    from the label*: the bracketed shortcut goes back on for a plain key and not for a
    function key, because `:1507` has already spelled `" [F5]"` into `command` itself. The
    measured specimens are `options-census.pristine.a.tsv`'s four, every one written by this
    statement in a previous session —
    `h,"*PNG...[0]",ij.plugin.Hotkeys("PNG...")` and its three siblings.

    `item.addActionListener(ij)` is the bar's listener, so `ij` is accepted and unused for
    the reason `MenuItem.listener` gives: `None` means the bar's.
    """
    if command == "":                                                 # :1480-1481
        return NORMAL_RETURN
    if command_in_use(command):                                       # :1482-1483
        return COMMAND_IN_USE
    if not valid_shortcut(shortcut):                                  # :1484-1485
        return INVALID_SHORTCUT
    if shortcut_in_use(shortcut):                                     # :1486-1487
        return SHORTCUT_IN_USE
    menu = {                                                          # :1490-1500
        PLUGINS_MENU: lambda: _plugins_menu,
        IMPORT_MENU: lambda: get_menu("File>Import"),
        SAVE_AS_MENU: lambda: get_menu("File>Save As"),
        SHORTCUTS_MENU: lambda: _shortcuts_menu,
        ABOUT_MENU: lambda: get_menu("Help>About Plugins"),
        FILTERS_MENU: lambda: get_menu("Process>Filters"),
        TOOLS_MENU: lambda: get_menu("Analyze>Tools"),
        UTILITIES_MENU: lambda: _utilities_menu,
    }.get(menu_code)
    if menu is None:
        return 0                                                      # :1499, `default:`
    menu = menu()
    code = shortcut_code(shortcut)                                    # :1501
    # `:1503` — `VK_F1` is 112 and `VK_F12` is 123. A function key spells itself into the
    # label and takes **no** `MenuShortcut`, which is why the row draws no accelerator
    # column and reads `Zebra [F5]` instead.
    function_key = 112 <= code <= 123                                 # :1503
    shift = False
    if code == 0:                                                     # :1504-1505
        item = MenuItem(command)
    elif function_key:                                                # :1506-1509
        command += f" [F{code - 112 + 1}]"                            # :1507
        _shortcuts[code] = command                                    # :1508
        item = MenuItem(command)                                      # :1509
    else:
        _shortcuts[code] = command                                    # :1511
        key_code = code                                               # :1512
        if 265 <= key_code <= 290:                                    # :1514
            key_code -= 200                                          # :1515
            shift = True                                             # :1516
        item = MenuItem(command, key_code, shift)                     # :1518
    menu.add(item)                                                    # :1520
    _plugins_table[command] = plugin                                  # :1522, pluginsTable
    # `:1523` — ij1 reassigns the parameter, and the condition is `code>0 && !functionKey`
    # rather than `code!=0`: `convertShortcutToCode` returns 0 for a name it does not know,
    # so an unrecognised shortcut leaves the receipt bare exactly as an empty one does.
    shortcut = f"[{shortcut}]" if code > 0 and not function_key else ""   # :1523
    _plugins_prefs.append(f'{menu_code},"{command}{shortcut}",{plugin}')  # :1524
    return NORMAL_RETURN                                              # :1525


def plugins_prefs() -> tuple[str, ...]:
    """`Menus.pluginsPrefs`' elements in order. **PyFiji's own accessor.**

    ij1 has none: the field is private and its two readers — `savePreferences` (`:1689`)
    and `uninstallPlugin` (`:1531`) — are methods of the same class. A reader is needed
    here because the thing the measured reference watches *is* this list
    (`docs/wayfinder/the-options-census.md` §1's `shortcuts` term is
    `Menus.pluginsPrefs` itself), so a test that graded the row through the written file
    alone would be grading `Prefs.savePreferences` and calling it `Remove Shortcut...`.

    A tuple rather than the list, for `menus.shortcuts()`' reason one table over: a caller
    that could append would be a second `installPlugin` with no menu row behind it.
    """
    return tuple(_plugins_prefs)


def uninstall_plugin(command) -> int:
    """`Menus.uninstallPlugin`, `Menus.java:1529-1544` — *"deletes a command installed by
    Plugins/Shortcuts/Add Shortcut"*, and it deletes no command.

        boolean found = false;
        for (Enumeration en=pluginsPrefs.elements(); en.hasMoreElements();) {
            String cmd = (String)en.nextElement();
            if (cmd.contains(command)) {
                boolean ok = pluginsPrefs.removeElement((Object)cmd);
                found = true;
                break;
            }
        }
        if (found) return NORMAL_RETURN; else return COMMAND_NOT_FOUND;

    **It touches only `pluginsPrefs`** — no menu, no `pluginsTable`, no accelerator — which
    is why `Hotkeys.removeHotkey`'s own dialog reads *"Shortcuts are not removed\\nuntil
    ImageJ is restarted"* (`Hotkeys.java:98`). So this is not `installPlugin`'s other half
    (`docs/wayfinder/shortcuts-rows.md` §2): install writes four places and uninstall
    unwrites one of them, and the row only becomes visible at the next `installPlugins`.

    **`:1534`'s test is `contains` and the receipt is not the label**, which is the whole
    of what makes this method worth transcribing rather than inlining. The caller passes
    `*PNG...` and the element is `h,"*PNG...[0]",ij.plugin.Hotkeys("PNG...")`, so a
    substring test is what matches them — and it matches **more** than the caller means:
    `*Tile` is a substring of a receipt for `*Tiles`, and the `break` then makes the first
    such element the one that goes. Transcribed as ij1 spells it.

    **`boolean ok` at `:1534` is assigned and never read.** `Vector.removeElement` returns
    whether it removed anything and ij1 drops the answer, setting `found` from the test
    above instead; the local is named here and not kept, because a Python name nothing
    reads is a lint error where a Java one is a warning. It cannot differ: the element came
    out of the enumeration being walked.

    Returns `COMMAND_NOT_FOUND` (`-5`) for a command no receipt mentions — the one return
    code of the six that is this method's own, and `Hotkeys.removeHotkey:118` counts the
    rows it did remove by testing for `NORMAL_RETURN` rather than by trusting its list.
    """
    found = False                                                     # :1530
    for cmd in list(_plugins_prefs):                                  # :1531-1532
        if command in cmd:                                            # :1533
            _plugins_prefs.remove(cmd)                                # :1534
            found = True                                              # :1535
            break                                                     # :1536
    if found:                                                         # :1539
        return NORMAL_RETURN                                          # :1540
    return COMMAND_NOT_FOUND                                          # :1542


def save_preferences(props: dict[str, str]) -> None:
    """`Menus.savePreferences(Properties)`, `Menus.java:1684-1703` — *"called once when
    ImageJ quits"*, and `Prefs.savePreferences`' `:515` statement.

        if (pluginsPrefs==null) return;
        int index = 0;
        for (Enumeration en=pluginsPrefs.elements(); en.hasMoreElements();) {
            String key = "plugin" + (index/10)%10 + index%10;
            prefs.put(key, (String)en.nextElement());
            index++;
        }
        int n = openRecentMenu.getItemCount();
        for (int i=0; i<n; i++) { ... prefs.put("recent"+key, ...); }
        prefs.put(Prefs.MENU_SIZE, Integer.toString(fontSize));

    **The first loop is built and the other two statements are not**, and the partition is
    `prefs.SAVE_GAPS`' rather than this module's: `recent00` and `menu.size` keep their
    entries there, because the test that grades *every key ij1's save writes* reads one
    table and reading two would let a key fall between them.

    `(index/10)%10` and `index%10` are integer arithmetic on a two-digit field, so the
    hundredth receipt would be written as `plugin00` again — ij1's own wrap, and unreachable
    from the other side: `installPlugins` stops at 100 (`:602`). Transcribed as the two
    digits ij1 computes rather than as a `%02d`, because they are not the same function.

    **The `pluginsPrefs==null` guard at `:1686` has no counterpart**: `_plugins_prefs` is a
    list from import and `reset_menu_bar` clears it rather than replacing it, so the state
    ij1 guards against — `savePreferences` on a JVM where `addMenuBar` never ran — is an
    empty list here and writes nothing, which is the same outcome by a different route.
    """
    index = 0                                                         # :1688
    for value in _plugins_prefs:                                      # :1689-1691
        props[f"plugin{(index // 10) % 10}{index % 10}"] = value      # :1690, :1692
        index += 1                                                    # :1693
    # `:1695-1701` — the `recent<NN>` rows, read off `openRecentMenu`'s live items, and
    # `:1702`'s `menu.size`. Both are `prefs.SAVE_GAPS` entries; see the docstring.


def install_plugins():
    """`Menus.installPlugins`, `Menus.java:594-652` — the **user's** rows, plus two seams.

    Its javadoc is *"Install plugins using `pluginxx=` keys in IJ_Prefs.txt. Plugins not
    listed in IJ_Prefs are added to the end of the Plugins menu."* The first sentence is
    this ticket's and the second is #69's.

    THE EIGHT-WAY ROUTE, AND THE ONE GUARD THAT DECIDES ANYTHING HERE
    ================================================================
    `value.charAt(0)` picks a menu (`:606-616`). Then `:621`:

        boolean found = className.startsWith("ij.");

    and if that is false ij1 looks the class up in the `plugins/` folder listing
    (`:622-631`) — which is #69's `getPlugins()`. So a row naming a **non-`ij.` class is
    dropped here** with no install to confirm it, and that is ij1's own behaviour under
    `pluginsPath == null` rather than a shortfall: `getPlugins()` returns null and the
    loop that would have found it never runs.

    **That guard costs a row that used to be on screen, and it should.** The team's
    `plugin03` is `*recent commands[9]` on `fiji.util.Recent_Commands`, which is not an
    `ij.` class — so `Plugins ▸ Shortcuts` has **nine** rows with no install where #30's
    `hotkey_rows` drew ten by filtering on the menu code alone and believing every row.
    ij1 launched from a directory with no `plugins/` shows nine too. The tenth comes back
    with #69, from the folder listing, which is the whole point of the check.

    Then `:632`:

        if (found && menu!=pluginsMenu) addPluginItem(menu, value);

    **A row destined for the Plugins menu itself is not added here at all** — the folder
    scan adds it, so it lands in alphabetical order with the rest. The team's four rows
    are code `h`, `SHORTCUTS_MENU`, and every one names `ij.plugin.Hotkeys`, so all four
    are added and `Plugins ▸ Shortcuts` has ten rows on their machine against six on a
    fresh one. That was #30's finding and it is now reached through ij1's own routing
    rather than through a `menu_code == "h"` filter.

    `skipList`, `installUserPlugin`, the `/private` "Why are Plugins Missing?" arm
    (`:648-651`), `installJarPlugins` (`:652`) and `installMacros` (`:653`) are all
    [#69](https://github.com/aseeber/PyFiji/issues/69)'s and
    [#70](https://github.com/aseeber/PyFiji/issues/70)'s — named below where ij1 calls
    them.
    """
    from pyfiji.ij1 import prefs

    plugin_list = get_plugins()                                       # :597, the scan
    plugins_list2 = None                                             # :600
    skip_list = {}                                                   # :601
    for index in range(100):                                         # :602
        value = prefs.get_string(f"plugin{(index // 10) % 10}{index % 10}")   # :603
        if value is None:
            break                                                    # :604-605
        menu_code = value[0]                                         # :606
        menu = {                                                     # :607-617
            IMPORT_MENU: lambda: get_menu("File>Import"),
            SAVE_AS_MENU: lambda: get_menu("File>Save As"),
            SHORTCUTS_MENU: lambda: _shortcuts_menu,
            ABOUT_MENU: lambda: get_menu("Help>About Plugins"),
            FILTERS_MENU: lambda: get_menu("Process>Filters"),
            TOOLS_MENU: lambda: get_menu("Analyze>Tools"),
            UTILITIES_MENU: lambda: _utilities_menu,
        }.get(menu_code, lambda: _plugins_menu)()                     # `case PLUGINS_MENU: default:`
        prefs_value = value                                          # :617
        value = value[2:]                                            # :619, drop code+comma
        # `:620` — `lastIndexOf(',')+1`, which is **not** `parse_plugin_item`'s split:
        # that one strips leading spaces off the class name (`:547-549`) and this one
        # does not. The difference decides `found` below, so it is transcribed as ij1
        # has it rather than routed through the parser.
        class_name = value[value.rfind(",") + 1:]                     # :620
        found = class_name.startswith("ij.")                          # :620
        if not found and plugin_list is not None:                      # :621
            if plugins_list2 is None:
                plugins_list2 = get_stripped_plugins(plugin_list)      # :622-623
            for stripped in plugins_list2:                             # :624
                if class_name.startswith(stripped):                    # :625
                    found = True                                       # :626
                    break                                              # :627
        # `:632` — **a row destined for the Plugins menu itself is not added here.** The
        # folder scan adds it, alphabetically, with the rest of the user's plugins.
        if found and menu is not _plugins_menu:                        # :631
            add_plugin_item(menu, value)                               # :632
            # `:633` — the receipt is `prefsValue`, the **whole** line including the menu
            # code, captured at `:617` before `:619` strips the first two characters off
            # `value`. So a row read back from the file is re-saved byte for byte, which is
            # what makes a launch that installs nothing leave the four `pluginNN` keys
            # exactly as it found them.
            _plugins_prefs.append(prefs_value)                         # :633
            if class_name.endswith('")'):                              # :634
                arg_start = class_name.rfind('("')                     # :635
                if arg_start > 0:
                    class_name = class_name[:arg_start]                # :636-637
            skip_list[class_name] = ""                                 # :639
    if plugin_list is not None:                                        # :642
        for name in plugin_list:                                       # :643
            if name not in skip_list:                                  # :644
                install_user_plugin(name)                              # :645
    # `:648-651` — the `/private` *"Why are Plugins Missing?"* arm, a macOS quarantine
    # diagnostic: `IJ.getDir("imagej").startsWith("/private")` cannot be true on the
    # platform ADR 0001 pins, so the row is named here and not built.
    install_jar_plugins()                                             # :652
    # `:653` — **`installMacros()` is transcribed below and deliberately NOT called**, and
    # this is the one line of `addMenuBar` PyFiji declines to run. The measurement is what
    # decides it, in both directions:
    #
    #   * ij1's scan finds **32** files in the team's `plugins/` that pass
    #     `validMacroName`, so a faithful call adds 32 rows.
    #   * `docs/wayfinder/command-inventory.tsv` has **no `ij.plugin.Macro_Runner` entry
    #     anywhere** — so not one row on Fiji's bar was installed by `installMacro`.
    #   * **22** of the 32 labels are on Fiji's bar at the path `installMacro` would use,
    #     and every one of them is a `script:` row from Fiji's own bridge — the same file,
    #     the same label, a different command. Those 22 are
    #     [#71](https://github.com/aseeber/PyFiji/issues/71)'s.
    #   * the other **8** are on Fiji's bar nowhere at all, and all eight are `.txt` — a
    #     macro extension to ij1 and not a scripting language to SciJava.
    #     **This read 10 until [#71](https://github.com/aseeber/PyFiji/issues/71) and the
    #     two it wrongly excluded are `Examples/chess_.py` and `Examples/downsample_.js`**:
    #     both *are* on the bar, as `chess ` and `downsample `, and #69 could not see them
    #     because it looked for the label `installMacro` computes and SciJava does not
    #     `.trim()`. So the count is 24 present and 8 absent.
    #
    # So calling it would be wrong twice over: 22 rows with the wrong command, and 10 rows
    # Fiji does not have — which `tools/command_survey.py --check` fails on by design, and
    # rightly, because ADR 0017's fidelity target is the *running* Fiji.
    #
    # **What suppresses them is `Menus.validMacroName`, patched to `return false`** — #69
    # left this open and [#71](https://github.com/aseeber/PyFiji/issues/71) closed it by the
    # technique #69 established. `LegacyExtensions.suppressIJ1ScriptDiscovery` does
    # `insertAtTopOfMethod(ij.Menus, "private static boolean validMacroName(...)",
    # "return false;")`, so under Fiji this method's own gate is unconditionally false and
    # ij1's macro scan contributes **nothing**. Not being called is therefore not a
    # divergence PyFiji justifies on the four facts above — it is what the patch does, and
    # the four facts are how it was found before the patch was.
    #
    # #69 looked for the strings `installMacros`, `macroFiles` and `Macro_Runner` and found
    # none, which was true and the wrong search: the patch names `validMacroName`. The
    # residue that looked
    # like an answer does not survive either: `Menus.nMacros` is 17 and
    # `installStartupMacroSet` contributes `mi.getMacroCount()`, and **whether that is the
    # 14 #70 measured is unverified** — `MacroInstaller.getMacroCount` is not transcribed in
    # `ij1/macro_installer.py` and its value was inferred rather than read. So `17 - 14 = 3`
    # is a subtraction with an unchecked operand, and no count here rests on it.
    #
    # `test_menus.py` asserts all four measured facts above, so the day #71 lands and the
    # 22 arrive as `script:` rows, this comment's premise is under test rather than in prose.


def valid_macro_name(name, has_underscore):
    """`Menus.validMacroName`, `Menus.java:1151-1154`.

        return (hasUnderscore&&name.endsWith(".txt")) || name.endsWith(".ijm")
            || name.endsWith(".js") || name.endsWith(".bsh") || name.endsWith(".py");

    **The underscore is required for `.txt` and for nothing else.** A `.txt` in the
    plugins folder is far more likely to be a readme than a macro, so ij1 asks for the
    same marker it asks of a class file; the four script extensions are unambiguous and
    are taken as they come. The team's install has **32** files that pass, and every one
    of them is in a subdirectory rather than in `plugins/` itself.
    """
    return (has_underscore and name.endswith(".txt")) or name.endswith(".ijm") \
        or name.endswith(".js") or name.endswith(".bsh") or name.endswith(".py")


def _listing(path):
    """`File.list()` — **and Fiji's sort, which ij1 does not have.**

    This is the one line of this ticket that is not a transcription of ij1, and it is
    not a PyFiji invention either: `ij1-patcher` rewrites the call site.

        net.imagej.patcher.LegacyExtensions.addExtraPlugins:
          replaceCallInMethod(ij.Menus,
            "public static synchronized java.lang.String[] getPlugins()",
            java.io.File, "list",
            "$_ = $proceed($$); if ($_ != null) java.util.Arrays.sort($_);")

    read off the bytecode of `jars/ij1-patcher-1.2.6.jar`. So under Fiji the array that
    `get_plugins` walks is sorted by `String.compareTo` — case-sensitive, uppercase before
    lowercase — and `jarFiles`, `macroFiles` and the class list are all filled from it in
    that order.

    **The ticket asked whether ij1 sorts or the filesystem does, and the answer is
    neither.** `File.list()` on this NTFS volume returns case-*insensitive* collated order
    (`bigdataviewer_fiji-6.2.4.jar` comes back tenth, between `BalloonSegmentation_` and
    `bigwarp_fiji`), and unpatched ij1 appends in exactly that order. Under
    `String.compareTo` the same jar comes 74th, after every capitalised name. The two
    orders are distinguishable on the measurement and the sorted one is what Fiji shows:
    **31 of the 32 menus that jar rows land in match `String.compareTo` order and 4 of
    them are wrong under the filesystem's**, `File ▸ Import` most visibly — Bio-Formats'
    three rows are last there, not first. `docs/wayfinder/jar-plugins.tsv` is the
    measurement and `tests/test_menus.py` asserts both directions.

    So this is a **Fiji divergence declared where it happens**, the second one this map
    has found after `Toolbar.restoreTools` — see `docs/wayfinder/fiji-vs-imagej1.md`.
    And it is the *opposite* resolution to `add_luts`, which reads the same kind of
    listing three hundred lines above: there ij1's own `Arrays.sort` is guarded off on
    Windows and the filesystem's collation only *looks* sorted. Two folder scans, one
    sorted by a patch and one not sorted at all — which is why neither could be inferred
    from the other, and why `CONTEXT.md`'s sixteenth caution wants both.
    """
    listing = os.listdir(path)                                       # :1067, File.list()
    listing.sort()                                                    # the patched line
    return listing


def get_plugins():
    """`Menus.getPlugins`, `Menus.java:1063-1095` — the `plugins/` scan, all three
    outputs of it.

        String[] list = f.list();
        if (list==null) return null;
        Vector v = new Vector();
        jarFiles = null; macroFiles = null;
        for (...) {
            boolean isClassFile = name.endsWith(".class");
            boolean hasUnderscore = name.indexOf('_')>=0;
            if (hasUnderscore && isClassFile && name.indexOf('$')<0) { v.add(name-".class"); }
            else if (hasUnderscore && (.jar || .zip)) jarFiles.add(pluginsPath+name);
            else if (validMacroName(name,hasUnderscore)) macroFiles.add(name);
            else if (!isClassFile) checkSubdirectory(pluginsPath, name, v);
        }
        StringSorter.sort(list); return list;

    **One walk, three destinations, and the return value is only the first of them.**
    `jarFiles` feeds `installJarPlugins`, `macroFiles` feeds `installMacros`, and the
    returned array of class names feeds `installPlugins`' `found` test and
    `installUserPlugin`. A reader who takes this for "list the plugins" — which is what
    its javadoc says — will miss that the other two are side effects on statics.

    **The `else if (!isClassFile)` at `:1087` is why a class file with no underscore is
    silently dropped**: it fails the first arm on the underscore and is then excluded from
    the recursion, so ij1 never looks at it again. That is the rule that makes `_` the
    plugin marker.

    **`StringSorter.sort(list)` at `:1093` is redundant under Fiji** and is transcribed as
    that: `_listing` already returned the array sorted, `v` is filled from it in order, and
    a sort of an already-sorted list cannot change an answer. It is spelled here because
    `CONTEXT.md`'s thirty-ninth caution is exactly this shape — transcribe the redundant
    line, name it redundant, and never assert it.

    Returns the class-name list, or `None` when there is no `plugins/` directory — ij1's
    own null, which `installPlugins` reads as *"do not check whether a preferences row's
    class exists"* and both installers below read as *"install nothing"*.
    """
    global _jar_files, _macro_files
    path = plugins_path()
    if path is None or not os.path.isdir(path):                      # :1064-1066
        return None
    try:
        listing = _listing(path)                                     # :1067
    except OSError:
        return None                                                  # :1068-1069
    v = []                                                           # :1070
    _jar_files = None                                                # :1071
    _macro_files = None                                              # :1072
    for name in listing:                                             # :1073-1074
        is_class_file = name.endswith(".class")                      # :1075
        has_underscore = "_" in name                                 # :1076
        if has_underscore and is_class_file and "$" not in name:     # :1077
            v.append(name[:-6])                                      # :1078-1079
        elif has_underscore and (name.endswith(".jar") or name.endswith(".zip")):  # :1080
            if _jar_files is None:
                _jar_files = []                                      # :1081
            _jar_files.append(path + name)                            # :1082
        elif valid_macro_name(name, has_underscore):                 # :1083
            if _macro_files is None:
                _macro_files = []                                    # :1084
            _macro_files.append(name)                                 # :1085
        else:
            if not is_class_file:                                    # :1087
                check_subdirectory(path, name, v)                    # :1088
    v.sort()                                                         # :1093, redundant
    return v                                                        # :1094


def get_stripped_plugins(plugins):
    """`Menus.getStrippedPlugins`, `Menus.java:989-999` — *"a list of the plugins with
    directory names removed"*.

        slashPos = plugins2[i].lastIndexOf('/');
        if (slashPos>=0) plugins2[i] = plugins[i].substring(slashPos+1, plugins2[i].length());

    Built once, lazily, by `installPlugins` (`:622-623`) and used only for the `found`
    test: a preferences row naming `Foo_` should match `Bar/Foo_` in the folder, because a
    user who moved a plugin into a subdirectory did not mean to lose their hotkey.

    **The test it feeds is `startsWith`, not equality** (`:625`), so `Foo` matches `Foo_`
    and `FooBar_` alike. That is loose enough to be a bug and it is ij1's, and it can only
    make `found` more often true, so it never drops a row a stricter test would keep.
    """
    out = []
    for name in plugins:                                             # :992
        slash_pos = name.rfind("/")                                  # :994
        out.append(name[slash_pos + 1:] if slash_pos >= 0 else name)   # :995-996
    return out                                                       # :998


def check_subdirectory(path, dir_, v):
    """`Menus.checkSubdirectory`, `Menus.java:1098-1134` — one level down.

        if (dir.endsWith(".java")) return;
        File f = new File(path, dir); if (!f.isDirectory()) return;
        String[] list = f.list(); if (list==null) return;
        dir += "/";
        ... the same four arms, plus:
        else { File f2 = new File(f, name); if (f2.isDirectory()) installSubdirectorMacros(f2, dir+name); }
        if (Prefs.moveToMisc && classCount==1 && otherCount==0 && dir.indexOf("_")==-1)
            v.setElementAt("Miscellaneous/" + className, v.size()-1);

    **`f.list()` here is NOT the patched call.** `ij1-patcher` names the enclosing method
    (`getPlugins`) and this is a different one, so a jar found in a *subdirectory* arrives
    in the filesystem's order rather than sorted. That costs nothing on this install —
    all 99 jars are in `plugins/` itself — and it is left as ij1 and Fiji have it rather
    than made consistent, because making it consistent would be inventing a third
    behaviour.

    **`Prefs.moveToMisc` (`:1131-1133`) is not read and the arm is not built.** It
    rewrites the *last element added*, which is only the right element when the single
    class file was the last thing this directory yielded — ij1's own fragility. PyFiji
    has no `moveToMisc` preference, and `Prefs.java` defaults it false, so the arm is
    named here and left out rather than transcribed against a flag nothing sets.

    `classCount`/`otherCount` exist only to gate that arm, so they are not counted.
    """

    global _jar_files, _macro_files
    if dir_.endswith(".java"):                                       # :1099-1100
        return
    f = os.path.join(path, dir_)
    if not os.path.isdir(f):                                         # :1102-1103
        return
    try:
        listing = os.listdir(f)                                      # :1104
    except OSError:
        return                                                       # :1105-1106
    dir_ = dir_ + "/"                                                # :1107
    for name in listing:                                             # :1110-1111
        has_underscore = "_" in name                                 # :1112
        if has_underscore and name.endswith(".class") and "$" not in name:   # :1113
            v.append(dir_ + name[:-6])                                # :1114-1115
        elif has_underscore and (name.endswith(".jar") or name.endswith(".zip")):  # :1118
            if _jar_files is None:
                _jar_files = []                                      # :1119
            _jar_files.append(f + os.sep + name)                      # :1120
        elif valid_macro_name(name, has_underscore):                 # :1122
            if _macro_files is None:
                _macro_files = []                                    # :1123
            _macro_files.append(dir_ + name)                          # :1124
        else:
            f2 = os.path.join(f, name)                               # :1127
            if os.path.isdir(f2):
                install_subdirector_macros(f2, dir_ + name)          # :1128


def install_subdirector_macros(f2, dir_):
    """`Menus.installSubdirectorMacros`, `Menus.java:1137-1149` — two levels down, and
    macros only.

        if (dir.endsWith("Launchers")) return;
        ... if (validMacroName(name,hasUnderscore)) macroFiles.add(dir+"/"+name);

    **The recursion stops here.** No jar and no class file is collected at this depth and
    there is no third level, so a `plugins/A/B/C/x_.jar` is invisible to ij1. And the
    method name really is `installSubdirectorMacros` — ij1's typo, kept, because a reader
    grepping the source for the correct spelling would find nothing.

    `endsWith("Launchers")` is ij1 excluding Fiji's own `plugins/Scripts/.../Launchers`
    trees by name. The team's install has one such directory and skipping it is what keeps
    its contents out of the 32.
    """
    global _macro_files
    if dir_.endswith("Launchers"):                                   # :1138
        return
    try:
        listing = os.listdir(f2)                                     # :1139
    except OSError:
        return                                                       # :1140
    for name in listing:                                             # :1141-1142
        has_underscore = "_" in name                                 # :1143
        if valid_macro_name(name, has_underscore):                   # :1144
            if _macro_files is None:
                _macro_files = []                                    # :1145
            _macro_files.append(dir_ + "/" + name)                    # :1146


_JAR_CONFIG_CACHE: dict = {}
_JAR_CONFIG_NONE = object()


def get_configuration_file(jar):
    """`Menus.getConfigurationFile`, `Menus.java:933-948` — the jar's own `plugins.config`,
    or a synthesised one.

        ZipFile jarFile = new ZipFile(jar);
        ... if (entry.getName().endsWith("plugins.config")) return jarFile.getInputStream(entry);
        catch (Throwable e) { IJ.log(jar+": "+e); }
        return autoGenerateConfigFile(jar);

    **The fall-through at `:947` is the answer to this ticket's "6 jars with no
    `plugins.config`" question, and it was in ij1's source all along.** A jar without one
    does not contribute nothing — ij1 *manufactures* a config from the jar's own class
    names. On the team's install there are **5** such jars, not 6, and
    `auto_generate_config_file` yields nothing for every one of them, so all five reach
    `installJarPlugins`' `if (is==null) continue`. That is a measurement rather than a
    reading: four are `-STUB` jars and the fifth is `bigdataviewer_fiji`, whose classes all
    fail the underscore rule.

    **`endsWith("plugins.config")` is not `equals`**, so an entry at any depth counts —
    `foo/plugins.config` is found. First match wins, in zip-entry order.

    **Memoised per jar, keyed on `(path, mtime_ns, size)`.** Every `add_menu_bar` re-runs
    `install_jar_plugins`, which would otherwise reopen all the jars each time. A jar that
    could not be opened is never stored, so a corrupt or half-written one heals as soon as
    it is replaced. The values are immutable (a `str`, or `_JAR_CONFIG_NONE` for `None`).

    Returns the config's text, or `None`.
    """
    global _JAR_CONFIG_CACHE
    try:
        st = os.stat(jar)
        key = (os.fspath(jar), st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    if key is not None and key in _JAR_CONFIG_CACHE:
        cached = _JAR_CONFIG_CACHE[key]
        return None if cached is _JAR_CONFIG_NONE else cached
    text = None
    try:
        with zipfile.ZipFile(jar) as z:                              # :935
            for name in z.namelist():                                # :936-938
                if name.endswith("plugins.config"):                  # :939
                    text = z.read(name).decode("utf-8", "replace")   # :940
                    break
    except Exception:                                                # :944-946
        # `IJ.log(jar+": "+e)` — a broken jar is reported and skipped, not raised.
        return None
    if text is None:
        text = auto_generate_config_file(jar)                        # :947
    if key is not None:
        try:
            st = os.stat(jar)
            unchanged = key == (os.fspath(jar), st.st_mtime_ns, st.st_size)
        except OSError:
            unchanged = False
        if unchanged:
            if len(_JAR_CONFIG_CACHE) >= 4096:
                _JAR_CONFIG_CACHE = {}
            _JAR_CONFIG_CACHE[key] = _JAR_CONFIG_NONE if text is None else text
    return text


def auto_generate_config_file(jar):
    """`Menus.autoGenerateConfigFile`, `Menus.java:951-986` — a config written from the
    class names of a jar that ships none.

        if (name.endsWith(".class") && name.indexOf("_")>0 && name.indexOf("$")==-1
        && name.indexOf("/_")==-1 && !name.startsWith("_")) {
            if (Character.isLowerCase(name.charAt(0))&&name.indexOf("/")!=-1) continue;
            ... plugins += ">" + dir.replace('/','>').replace('_',' ');
            sb.append(plugins + ", \\""+name+"\\", "+className+"\\n");
        }
        if (sb==null) return null; else return new ByteArrayInputStream(...);

    **Four underscore tests, and two of them cannot be told apart.** `indexOf("_")>0` wants
    an underscore but not in position 0; `indexOf("/_")==-1` rejects one at the start of any
    path segment; `!startsWith("_")` rejects one in position 0 — which is the *same*
    rejection the first test already makes, since a name starting with `_` has
    `indexOf("_") == 0`. **A mutant that relaxes `>0` to `>=0` survives**, and it survives
    because `!startsWith("_")` catches every input that would tell them apart. So this is
    ij1's second redundant line in this ticket and it is named as one rather than asserted,
    the same way `install_jar_plugin`'s third `addSorted = false` is. All four are
    transcribed as ij1 spells them, because folding two of them would need the reader to
    reconstruct this argument from the code.

    **The lowercase test is a package-name filter**: `Character.isLowerCase(charAt(0))`
    with a `/` in the name means a conventionally-packaged class, which ij1 declines to
    guess a menu entry for. A lowercase class in the *default* package is still taken.

    **Fiji patches this method too**, in the same `addExtraPlugins` that sorts the
    listing: `ZipEntry.getName()` is rewritten so `IJ_Props.txt` in the jar aborts the
    whole synthesis (`return null`). That keeps ij1's own jar from having a menu invented
    for it. It cannot change an answer on this install — the five config-less jars yield
    nothing either way — so it is named and not built, which is the honest position for a
    patch with no observable effect here.

    Returns the manufactured text, or `None` when no class qualified — and `None` is what
    sends the jar to `installJarPlugins`' `continue`.
    """
    out = []
    try:
        with zipfile.ZipFile(jar) as z:                              # :954
            for name in z.namelist():                                # :955-958
                if not (name.endswith(".class") and name.find("_") > 0
                        and "$" not in name and "/_" not in name
                        and not name.startswith("_")):               # :959-960
                    continue
                if name[0].islower() and "/" in name:                # :961-962
                    continue
                class_name = name[:-6]                               # :964
                slash_index = class_name.rfind("/")                  # :965
                plugins = "Plugins"                                  # :966
                if slash_index >= 0:                                 # :967
                    plugins += ">" + class_name[:slash_index].replace("/", ">").replace("_", " ")
                    name = class_name[slash_index + 1:]              # :969
                else:
                    name = class_name                                # :971
                name = name.replace("_", " ")                        # :972
                class_name = class_name.replace("/", ".")            # :973
                out.append(f'{plugins}, "{name}", {class_name}')      # :974
    except Exception:                                                # :979-981
        return None
    if not out:
        return None                                                  # :982-983
    return "\n".join(out) + "\n"                                     # :985


def install_jar_plugins():
    """`Menus.installJarPlugins`, `Menus.java:734-761` — **the biggest single block of rows
    on map #64, and none of them is Fiji's doing.**

        if (jarFiles==null) return;
        installingJars = true;
        for each jar:
            isJarErrorHeading = false;
            InputStream is = getConfigurationFile(jar);
            if (is==null) continue;
            while ((s = lnr.readLine()) != null)
                if (s.length()>=3 && !s.startsWith("#")) entries.add(s);
            for each entry: installJarPlugin(jar, entry);

    **383 rows, from 93 jars, out of 397 config lines.** Those three numbers reconcile
    exactly and `docs/wayfinder/jar-plugins.tsv` is where they are measured:

      * **99 jars** pass `getPlugins`' `_`-and-`.jar` test, matching `Menus.jarFiles`.
      * **94** yield a `plugins.config`; the other 5 synthesise nothing and hit `:742`.
      * **397 lines** survive `s.length()>=3 && !s.startsWith("#")`.
      * **14 of those declare `"-"`**, a separator rather than a named row.
      * so **383 named rows**, which is `command-inventory.tsv`'s jar-row count to the row,
        and every one of its 383 labels is produced with nothing left over.

    **And 94 configs give 93 jars, because a jar can carry a `plugins.config` and still
    contribute nothing.** `TrakEM2_Archipelago-2.0.4.jar`'s is a GPL header: every line
    starts with `#` bar the blank ones, which are shorter than three characters. So it
    passes `:742` — the stream is not null — and the filter drops all of it. *"94 jars
    carry a config"* and *"94 jars contribute rows"* were never the same claim, and the
    oracle counted the second.

    **The three-character floor at `:749` is not a blank-line test.** It drops `# `, and it
    drops any real two-character line; the shortest line that could mean anything is
    `"-"`, which is exactly three. Nothing on this install sits in the gap, so the rule is
    transcribed and asserted against the fixture rather than against the install.

    `installingJars`, `isJarErrorHeading` and the `jarError` dialog are set and not shown —
    see the module state above for why the duplicate flag still matters.
    """
    global _installing_jars
    if _jar_files is None:                                           # :735-736
        return
    _installing_jars = True                                          # :737
    for jar in _jar_files:                                           # :738-740
        text = get_configuration_file(jar)                           # :741
        if text is None:
            continue                                                 # :742
        entries = []                                                 # :743
        for s in text.split("\n"):                                   # :746-748
            s = s.rstrip("\r")                                       # readLine drops \r\n
            if len(s) >= 3 and not s.startswith("#"):                # :749
                entries.append(s)                                    # :750
        for s in entries:                                            # :758-759
            install_jar_plugin(jar, s)


def install_jar_plugin(jar, s):
    """`Menus.installJarPlugin`, `Menus.java:764-823` — one `plugins.config` line.

        addSorted = false; s = s.trim();
        if (s.startsWith("Plugins>")) { ...getPluginsSubmenu(name)... }
        else if (s.startsWith("\\"") || s.startsWith("Plugins")) { ...getSubmenuName(jar)...; addSorted = true; }
        else { ...getMenu(name)... }
        int firstQuote = s.indexOf('"');
        if (firstQuote==-1) return;
        s = s.substring(firstQuote);
        if (menu!=null) { addPluginSeparatorIfNeeded(menu); addPluginItem(menu, s); addSorted = false; }
        ... menuEntry ...
        if (duplicateCommand) { jarError ... } else menuEntry2jarFile.put(menuEntry, jar);

    THREE ARMS, AND ONLY THE MIDDLE ONE SORTS
    =========================================
    The routing is decided by the line's *first characters*, and the three arms take
    215, 4 and 178 of the install's 397 lines:

      * **`Plugins>Name, "Label", class` (`:768-775`)** — the submenu is named in the
        line. `firstComma<=8` means the name is empty, and then `menu = null`: the row is
        registered and drawn nowhere, which is the same shape `add_item`'s null guard
        already documents. No line on this install takes it.
      * **`"Label", class` or a bare `Plugins…` (`:776-782`)** — no path at all, so the
        submenu is named after the **jar's own parent directory** (`getSubmenuName`), or
        the Plugins menu itself. **This is the only arm that sets `addSorted`**, so these
        four rows are the only jar rows inserted alphabetically rather than appended.
      * **anything else (`:783-792`)** — the text before the first quote is a menu path,
        `Help>About` is rewritten to `Help>About Plugins` for backward compatibility, and
        `getMenu` creates whatever is missing. This is where `File ▸ Import`'s 35 Fiji rows
        and `File ▸ Save As`' 22 come from.

    **`addSorted = false` is assigned three times and the third one does nothing.** Set
    false at `:765`, set true by the middle arm, set false again at `:800` after
    `addPluginItem`. The flag is live for exactly one `addItem` call — but `:765` runs at the
    top of *every* call, so `:800` cannot change an answer: nothing reads the flag between
    the two. **A mutant that deletes `:800` survives the whole suite**, and that is the
    finding rather than a gap: it joins `addSubMenu`'s `count==1` and
    `addOpenRecentSubMenu`'s re-attach as a line ij1 spells and does not need
    (`CONTEXT.md`'s thirty-ninth caution — transcribe it, name it redundant, never assert
    it). It would start mattering the moment anything called `addPluginItem` twice per
    line, which is why removing it would be a divergence rather than a simplification.

    **The menu path is parsed twice, differently.** `:785-788` takes the text before the
    first quote and then cuts at a comma; `:793-796` re-finds the first quote to strip the
    menu off. And `menuEntry` at `:802-810` parses the *remainder* a third way — the quoted
    label if it is quoted, the text before the first comma if not. Three parses of one
    line, kept as three, because the second and third disagree for an unquoted label and
    that difference is what `getJarFileForMenuEntry` is keyed on.

    **`firstQuote==-1 → return` (`:794-795`) is before any row is added but after the menu
    may have been created**, so a malformed line can leave an empty submenu on the bar.
    No line on this install does; the fixture has none either, and the arm is transcribed
    rather than asserted for that reason.
    """
    global _add_sorted, _duplicate_command
    _add_sorted = False                                              # :765
    s = s.strip()                                                    # :767
    if s.startswith("Plugins>"):                                     # :768
        first_comma = s.find(",")                                    # :769
        if first_comma == -1 or first_comma <= 8:                    # :770
            menu = None                                              # :771
        else:
            name = s[8:first_comma]                                  # :773
            menu = get_plugins_submenu(name)                         # :774
    elif s.startswith('"') or s.startswith("Plugins"):               # :776
        name = get_submenu_name(jar)                                 # :777
        if name is not None:
            menu = get_plugins_submenu(name)                         # :778-779
        else:
            menu = _plugins_menu                                     # :781
        _add_sorted = True                                           # :782
    else:
        first_quote = s.find('"')                                    # :784
        name = s if first_quote < 0 else s[:first_quote].strip()     # :785
        comma = name.find(",")                                       # :786
        if comma >= 0:
            name = name[:comma]                                      # :787-788
        if name.startswith("Help>About"):                            # :789
            name = "Help>About Plugins"                              # :790
        menu = get_menu(name)                                        # :791
    first_quote = s.find('"')                                        # :793
    if first_quote == -1:
        return                                                       # :794-795
    s = s[first_quote:]                                              # :796, remove menu
    if menu is not None:                                             # :797
        add_plugin_separator_if_needed(menu)                         # :798
        add_plugin_item(menu, s)                                     # :799
        _add_sorted = False                                          # :800
    menu_entry = s                                                   # :802
    if s.startswith('"'):                                            # :803
        quote = s.find('"', 1)                                       # :804
        menu_entry = s[1:] if quote < 0 else s[1:quote]              # :805
    else:
        comma = s.find(",")                                          # :807
        if comma > 0:
            menu_entry = s[:comma]                                   # :808-809
    if _duplicate_command:                                           # :811
        # `:812-819` build `jarError`'s *"Duplicate command: … (already in …)"* text and
        # deliberately do **not** write `menuEntry2jarFile`, so the first jar to claim an
        # entry keeps it. The text is a dialog ij1 shows after the build; not building it
        # loses no answer, but skipping the write would change one.
        pass
    else:
        _menu_entry_to_jar_file[menu_entry] = jar                     # :821
    _duplicate_command = False                                       # :822


def get_plugins_submenu(submenu_name):
    """`Menus.getPluginsSubmenu`, `Menus.java:891-893` — `getMenu("Plugins>" + name)`.

    Three lines, and **it is the only caller that can reach two of `get_menu`'s**:
    a config line `Plugins>, "x", y` would make this ask for `"Plugins>"`, which is the
    trailing-`>` strip at `:851-852`; and any name here gives `get_menu` a parent whose
    path starts with `Plugins`, which is the `addItemSorted` arm at `:876-877`. #68 built
    both and said neither had a real caller. This is that caller.
    """
    return get_menu("Plugins>" + submenu_name)                       # :892


def get_submenu_name(jar_path):
    """`Menus.getSubmenuName`, `Menus.java:895-909` — the submenu a pathless config line
    lands in, named after the jar's **grandparent-relative directory**.

        if (pluginsPath == null) return null;
        if (jarPath.startsWith(pluginsPath)) jarPath = jarPath.substring(pluginsPath.length() - 1);
        int index = jarPath.lastIndexOf(File.separatorChar);
        if (index<0) return null;
        String name = jarPath.substring(0, index);
        index = name.lastIndexOf(File.separatorChar);
        if (index<0) return null;
        name = name.substring(index+1);
        if (name.equals("plugins")) return null;
        return name;

    **`length() - 1` keeps the leading separator**, which is what makes the two
    `lastIndexOf` steps work on a jar directly inside `plugins/`: the path becomes
    `\\Foo_.jar`, the first index finds that separator, `name` becomes `""`, the second
    index is -1 and the method returns `None` — *"no submenu, use the Plugins menu"*. Strip
    one character more and it would return `None` for a different reason on the same input,
    which is the kind of coincidence a transcription has to keep rather than tidy.

    The `equals("plugins")` guard is the same answer reached the other way, for a jar
    whose path did not start with `pluginsPath`.

    All four of the install's lines that ask arrive from jars in `plugins/` itself, so all
    four get `None` and land in `Plugins` — which is why `_add_sorted`'s only live arm is
    `addItemSorted` into the Plugins menu and not `addOrdered`.
    """
    plugins = plugins_path()
    if plugins is None:                                              # :897-898
        return None
    if jar_path.startswith(plugins):                                 # :899
        jar_path = jar_path[len(plugins) - 1:]                       # :900
    index = max(jar_path.rfind("/"), jar_path.rfind("\\"))           # :901
    if index < 0:
        return None                                                  # :902
    name = jar_path[:index]                                          # :903
    index = max(name.rfind("/"), name.rfind("\\"))                   # :904
    if index < 0:
        return None                                                  # :905
    name = name[index + 1:]                                          # :906
    if name == "plugins":
        return None                                                  # :907
    return name                                                      # :908


def add_ordered(menu, item):
    """`Menus.addOrdered`, `Menus.java:715-725` — *"Inserts 'item' into 'menu' in
    alphanumeric order."*

        String label = item.getLabel();
        int start = addPluginSeparatorIfNeeded(menu);
        for (int i=start; i<menu.getItemCount(); i++)
            if (label.compareTo(menu.getItem(i).getLabel())<0) { menu.insert(item, i); return; }
        menu.add(item);

    **It starts at the separator's index, not at 0**, which is the whole reason
    `addPluginSeparatorIfNeeded` returns a number at all: everything the props file put
    in this menu is above that line and must not be sorted into. So the same call both
    *adds* the separator the first time and *reports* where the sorted region begins on
    every later one.

    `compareTo` is `String`'s — case-sensitive, uppercase before lowercase — the same
    comparison Fiji's patched listing sort uses, which is a coincidence of Java rather
    than a shared rule.
    """
    label = item.label                                               # :716
    start = add_plugin_separator_if_needed(menu)                     # :717
    for i in range(start, menu.item_count):                          # :718
        if label < menu.items[i].label:                              # :719
            menu.insert(item, i)                                     # :720
            return                                                   # :721
    menu.add(item)                                                   # :724


def add_item_sorted(menu, item, starting_index):
    """`Menus.addItemSorted`, `Menus.java:911-926` — the same insert with the index
    passed in.

        for (int i=startingIndex; i<count; i++)
            if (itemLabel.compareTo(menu.getItem(i).getLabel())<0) { menu.insert(item, i); inserted = true; break; }
        if (!inserted) menu.add(item);

    **Two methods for one job, and the difference is where the sorted region starts.**
    `addOrdered` asks `addPluginSeparatorIfNeeded`; this one is told, so it can be used
    before any separator exists — `get_menu` passes `userPluginsIndex` for a `Plugins`
    child and 0 for a deeper one (`:877`), and `installUserPlugin`'s `force` arm passes 0.

    `count` is read **once**, before the loop (`:913`), where `addOrdered` re-reads
    `getItemCount()` each iteration. Neither menu changes size inside the loop, so the
    difference is unobservable — a redundant divergence in ij1's own two copies of one
    algorithm, transcribed as it stands.
    """
    item_label = item.label                                          # :912
    count = menu.item_count                                          # :913
    inserted = False                                                 # :914
    for i in range(starting_index, count):                           # :915-917
        if item_label < menu.items[i].label:                         # :919
            menu.insert(item, i)                                     # :920
            inserted = True                                          # :921
            break                                                     # :922
    if not inserted:
        menu.add(item)                                               # :925


def get_jar_file_for_menu_entry(menu_entry):
    """`Menus.getJarFileForMenuEntry`, `Menus.java:727-731` — which jar installed a row.

        if (instance == null) return null;
        return (String)instance.menuEntry2jarFile.get(menuEntry);

    **This is the oracle `docs/wayfinder/command-inventory.tsv` was measured through**, so
    asking it here is asking the same question of PyFiji's own build. `executer` uses it to
    decide a refusal's wording: a row a jar installed is refused by naming the class *and
    that jar's file name*.

    Returns the full path, as ij1 stores it. A refusal must name only the base name —
    `--ijpath` can put the install anywhere and a refusal gets pasted into issues.
    """
    return _menu_entry_to_jar_file.get(menu_entry)                    # :730


def install_macros():
    """`Menus.installMacros`, `Menus.java:657-663` — **the seam
    [#69](https://github.com/aseeber/PyFiji/issues/69) fills, not #70's.**

    Its javadoc is the whole correction: *"Installs macros and scripts located in the
    **plugins** folder."* `macroFiles` is filled by `getPlugins()` (`:1084`, `:1124`,
    `:1146`), so this is the folder scan's other half and it is empty until that scan
    exists — which makes it #69's by the same rule as `install_jar_plugins`.

    **#68's seam table mapped #70's "4 macros" here and that was wrong.** Those four rows
    are in `Plugins ▸ Macros`, and nothing in this method can put a row there: `installMacro`
    (`:667-694`) sends every file to `pluginsMenu` or a `Plugins ▸ <dir>` submenu named after
    the folder it sat in. The four come from `StartupMacros.fiji.ijm` by way of
    `install_startup_macro_set` below — a different method, a different directory and a call
    site outside `addMenuBar` altogether. Enumerating the team's `plugins/` tree the way
    `getPlugins` does finds **32** files matching `validMacroName`, so the count was not
    four either.

    **32 candidate files, and the measurement says none of them reaches Fiji's bar through
    here.** `installMacro` puts `ij.plugin.Macro_Runner("<path>")` into `pluginsTable` for
    every file it installs and `docs/wayfinder/command-inventory.tsv` holds no such entry
    anywhere, so `install_plugins` does not call this — see the block at its `:653`, which
    is where the four measured facts and the one open question live.

    It is transcribed in full regardless, for two reasons. `install_macro` below is the
    label rule [#71](https://github.com/aseeber/PyFiji/issues/71) has to *differ* from —
    22 of these 32 files are on Fiji's bar under exactly the label this computes, with a
    `script:` command instead — so having it written down is what lets that ticket compare
    rather than guess. And an absence with a citation is this repo's shape for a line ij1
    runs and PyFiji does not; an untranscribed method could not carry the argument.
    """
    if _macro_files is None:                                         # :658-659
        return
    for name in _macro_files:                                        # :660-661
        install_macro(name)                                          # :662


def install_macro(name):
    """`Menus.installMacro`, `Menus.java:668-699` — one macro file becomes one row.

        Menu menu = pluginsMenu; String dir = null;
        int slashIndex = name.indexOf('/');
        if (slashIndex>0) { dir = name.substring(0,slashIndex); name = name.substring(slashIndex+1);
            menu = getPluginsSubmenu(dir);
            slashIndex = name.indexOf('/');
            if (slashIndex>0) { ... menu = getMenu("Plugins>"+dir+">"+dir2); dir += File.separator+dir2; } }
        String command = name.replace('_',' ');
        if (command.endsWith(".js")||command.endsWith(".py")) command = command.substring(0,len-3);
        else command = command.substring(0,len-4);
        command = command.trim();
        if (pluginsTable.get(command)!=null) command = command + " Macro";
        addOrdered(menu, new MenuItem(command));
        pluginsTable.put(command, "ij.plugin.Macro_Runner(<path>)");
        nMacros++;

    **THE EXTENSION STRIP IS BY LENGTH, NOT BY DOT.** `.js` and `.py` are three characters
    and everything else is assumed to be four — so a `.txt`, `.ijm` or `.bsh` loses four
    and nothing checks that the four it loses are the extension. It is transcribed as
    arithmetic on the length because that is what it is; a name short enough for it to bite
    could not have reached here, since `valid_macro_name` already required an extension.

    **Exactly two directory levels, and the third is not reachable.** One `/` names a
    `Plugins ▸ <dir>` submenu; two name `Plugins ▸ <dir> ▸ <dir2>`; a third `/` is left
    inside the *label*, because nothing looks for it. The scan can produce a two-slash name
    — `install_subdirector_macros` appends `dir + "/" + name` to an already-slashed `dir` —
    so this is the depth ij1 stops at rather than the depth it can be handed.

    **`slashIndex>0`, not `>=0`** — a name beginning with `/` is treated as having no
    directory at all. The scan cannot produce one, so the difference is unobservable here
    and is kept as ij1 spells it.

    `" Macro"` on a duplicate is the same rule `install_user_plugin` spells with
    `" Plugin"`, and both test `pluginsTable` rather than the menu — so a label already
    taken by a *props* row collides too.
    """
    from pyfiji.ij1 import ij

    global _n_macros
    menu = _plugins_menu                                             # :669
    dir_ = None                                                      # :670
    slash_index = name.find("/")                                     # :671
    if slash_index > 0:                                              # :672
        dir_ = name[:slash_index]                                    # :673
        name = name[slash_index + 1:]                                # :674
        menu = get_plugins_submenu(dir_)                             # :675
        slash_index = name.find("/")                                 # :676
        if slash_index > 0:                                          # :677
            dir2 = name[:slash_index]                                # :678
            name = name[slash_index + 1:]                            # :679
            menu = get_menu("Plugins>" + dir_ + ">" + dir2)          # :680-681
            dir_ += ij.FILE_SEPARATOR + dir2                          # :682
    command = name.replace("_", " ")                                 # :685
    if command.endswith(".js") or command.endswith(".py"):           # :686
        command = command[:-3]                                       # :687
    else:
        command = command[:-4]                                       # :689
    command = command.strip()                                        # :690
    if _plugins_table.get(command) is not None:                      # :691
        command = command + " Macro"                                 # :692
    item = MenuItem(command)                                         # :693
    add_ordered(menu, item)                                          # :694
    path = (dir_ + ij.FILE_SEPARATOR if dir_ is not None else "") + name   # :696
    _plugins_table[command] = 'ij.plugin.Macro_Runner("' + path + '")'     # :697
    _n_macros += 1                                                   # :698
    return item


def install_user_plugin(class_name, force=False):
    """`Menus.installUserPlugin`, `Menus.java:1158-1187` — a bare `.class` in `plugins/`.

        String menuName = slashIndex<0 ? "Plugins" : "Plugins>"+className.substring(0,slashIndex).replace('/','>');
        Menu menu = getMenu(menuName);
        String command = slashIndex>0 ? className.substring(slashIndex+1) : className;
        command = command.replace('_',' ');
        boolean itemExists = (pluginsTable.get(command)!=null);
        if (force && itemExists) return;
        if (!force && itemExists) command = command + " Plugin";
        if (force) addItemSorted(menu,item,0); else addOrdered(menu, item);
        pluginsTable.put(command, className.replace('/','.'));
        nPlugins++;

    **`force` inverts the duplicate rule rather than tightening it**: without it a
    duplicate gets `" Plugin"` appended and is added anyway; with it a duplicate is
    *skipped*. So the flag means *"this is the canonical row, do not add a second"* — it is
    the `public` overload, for a caller installing a plugin after startup, and nothing
    inside `Menus` passes true.

    **`className.substring(0, slashIndex).replace('/', '>')` builds a two-level path in one
    step** where `install_macro` needed two nested tests for the same shape. ij1's two
    folder-derived installers do not share their path construction, and neither is derived
    from the other here.

    **`.replace('/', '.')` at `:1185` is what makes the entry look like a props one.** The
    command table holds a class name rather than a path, which is exactly what `executer`'s
    whole-table refusal loop expects — so a row installed here refuses by name for free.
    """
    global _n_plugins
    slash_index = class_name.find("/")                               # :1163
    menu_name = "Plugins" if slash_index < 0 else (
        "Plugins>" + class_name[:slash_index].replace("/", ">"))      # :1164-1165
    menu = get_menu(menu_name)                                       # :1166
    command = class_name                                             # :1167
    if slash_index > 0:                                              # :1168
        command = class_name[slash_index + 1:]                       # :1169
    command = command.replace("_", " ")                              # :1171
    item_exists = _plugins_table.get(command) is not None            # :1173
    if force and item_exists:                                        # :1174
        return None                                                  # :1175
    if not force and item_exists:                                    # :1177
        command = command + " Plugin"                                # :1178
    item = MenuItem(command)                                         # :1179
    if force:
        add_item_sorted(menu, item, 0)                               # :1180-1181
    else:
        add_ordered(menu, item)                                      # :1183
    _plugins_table[command] = class_name.replace("/", ".")           # :1185
    _n_plugins += 1                                                  # :1186
    return item


def install_startup_macro_set():
    """`Menus.installStartupMacroSet`, `Menus.java:1595-1621` — the macro set, and **the
    one generator on this map whose ij1 path cannot find the file Fiji ships**.

        if (macrosPath==null) { MacroInstaller.installFromJar("/macros/StartupMacros.txt"); return; }
        String path = macrosPath + "StartupMacros.txt";
        File f = new File(path);
        if (!f.exists()) {
            path = macrosPath + "StartupMacros.ijm";
            f = new File(path);
            if (!f.exists()) { (new MacroInstaller()).installFromIJJar("/macros/StartupMacros.txt"); return; }
        } else {
            if ("StartupMacros.fiji.ijm".equals(f.getName())) path = f.getPath();
        }
        ... mi.installStartupMacros(path); nMacros += mi.getMacroCount();

    **Called from `ImageJ.java:193`, not from `addMenuBar`** — *"add custom tools"*, after
    `IJ.init` and before the frame is packed. That is why #68 could not place it and why
    #70 gains a fifth seam: every other generator on this map runs inside the build.

    `:1610` IS UNREACHABLE, AND IT IS THE LINE THAT LOOKS LIKE FIJI SUPPORT
    ======================================================================
    `f` on that branch was constructed from `macrosPath + "StartupMacros.txt"`, so
    `f.getName()` is `StartupMacros.txt` and can never equal `StartupMacros.fiji.ijm`. The
    test is dead, and it is dead in the one direction that matters: **Fiji's install holds
    `macros/StartupMacros.fiji.ijm` and neither of the two names this method looks for**,
    so on the team's machine both `exists()` calls fail and the fallback rung runs.

    That fallback adds **no menu row**, which is why the dead line has stayed invisible:
    `installFromIJJar` reads ij1's own bundled `macros/StartupMacros.txt`, whose four
    macros are `Developer Menu Built-in Tool`, `Brush Built-in Tool`,
    `Flood Filler Built-in Tool` and `Arrow Built-in Tool` — every one a *tool* by
    `is_tool`, because the hyphen that predicate wants is the one in **`Built-in`**. So
    stock ij1 code, given Fiji's install, puts nothing in `Plugins ▸ Macros`.

    **What does put Fiji's five items there is `toolbar.restore_tools`**, which reaches
    `Toolbar.installStartupMacros` (`Toolbar.java:1606-1620`) — a ladder with a *working*
    third rung for `StartupMacros.fiji.ijm`. `restoreTools` (`:1597-1604`) is public,
    static, and has **no caller anywhere in `ij/`**, so Fiji's legacy layer is what calls
    it. See `docs/wayfinder/fiji-vs-imagej1.md`; the rows themselves are generated by ij1
    code out of the install's own file, which is ADR 0017's read-the-install rung and not a
    table.

    WHY `nMacros` IS 17 AND THE SUBMENU GAINS FIVE ITEMS
    ===================================================
    `getMacroCount()` is `macroNames.size()` (`MacroInstaller.java:526-528`) — every
    declaration, tools and `AutoRun` included — and it accumulates across
    `installLibrary` and `installStartupMacros` on the **same** installer (`:1617-1619`).
    Fiji's file declares 14. `docs/wayfinder/startup-line-reference.tsv` measures 17, so
    three more arrive from `install_macros`' plugins-folder scan, which is #69's to
    explain. Five of the 14 become items: four rows and one separator, the separator being
    a macro literally named `-`.

    `Library.txt` (`:1613-1615`) is absent from the team's install, so `installLibrary` does
    not run; it adds no row in any case.
    """
    from pyfiji.ij1 import macro_installer

    global _n_macros
    macros = macros_path()
    if macros is None:                                               # :1596
        # `:1597` — `installFromJar("/macros/StartupMacros.txt")`, ij1's own bundled copy.
        # Not shipped: its four macros are all tools by `is_tool`, so it adds no row on any
        # path, and vendoring a macro file that produces nothing on screen would be a
        # sixth source with no observable.
        return None
    path = macros + "StartupMacros.txt"                              # :1600
    if not os.path.exists(path):                                     # :1602
        path = macros + "StartupMacros.ijm"                          # :1603
        if not os.path.exists(path):                                 # :1605
            # `:1606` — `installFromIJJar`, the same bundled copy and the same nothing.
            # **This is the rung Fiji's install takes**, every launch: see above.
            return None
    else:
        # `:1609-1610` — `if ("StartupMacros.fiji.ijm".equals(f.getName())) path = f.getPath();`
        # Transcribed as a comment and not as code, because `f` here is the `.txt` path and
        # the test can never pass. Writing it out as an `if` would put a line in this
        # module that a reader could believe was what finds Fiji's file, which is the
        # mistake `CONTEXT.md`'s twelfth caution is about — and unlike the two redundant
        # lines #68 found, this one is not merely inert: it is why `Toolbar.restoreTools`
        # has to exist.
        pass
    # `MacroInstaller:246`'s `open(path)`, whose `:404` is a `FileReader` and therefore the
    # **JVM's default charset** rather than ISO-8859-1. The `latin-1` here was cited to that
    # line until [#320](https://github.com/aseeber/PyFiji/issues/320) read it; the charset was
    # lifted from the other door onto the same kind of file,
    # `Macro_Runner.runMacroFile:135`, which does spell `ISO8859_1`.
    # `macro_installer.open_file` carries the whole of the note and reads `latin-1` too, so
    # the two doors agree with each other where ij1's disagree.
    with open(path, encoding="latin-1") as f:                        # MacroInstaller:245-246
        text = f.read()
    rows, _ = macro_installer.install(text)                          # :1618-1619
    _n_macros += len(_macro_names)                                   # :1620
    return rows


def add_plugins_menu():
    """`Menus.addPluginsMenu`, `Menus.java:563-590` — the `plug-in<NN>` family.

        pluginsMenu = getMenu("Plugins");
        for (int count=1; count<100; count++) {
            value = Prefs.getString("plug-in" + (count/10)%10 + count%10);
            if (value==null) break;
            char firstChar = value.charAt(0);
            if (firstChar=='-') pluginsMenu.addSeparator();
            else if (firstChar=='>') {
                String submenu = value.substring(2,value.length()-1);
                Menu menu = addSubMenu(pluginsMenu, submenu);
                if (submenu.equals("Shortcuts")) shortcutsMenu = menu;
                else if (submenu.equals("Utilities")) utilitiesMenu = menu;
                else if (submenu.equals("Macros")) macrosMenu = menu;
            } else addPluginItem(pluginsMenu, value);
        }
        userPluginsIndex = pluginsMenu.getItemCount();

    **The `>` form is a submenu declared in the props file rather than in source**, which
    is why the Plugins menu is the one top-level menu whose *shape* is data:
    `plug-in01`-`plug-in04` are `>"Macros"`, `>"Shortcuts"`, `>"Utilities"` and `>"New_"`,
    and `plug-in05`-`plug-in06` are two ordinary rows. `substring(2, len-1)` strips the
    `>` and the quotes.

    Note it calls `addSubMenu` **directly**, not `getMenu(path, true)` — so these four
    submenus never enter the `menus` cache, and `getPluginsSubmenu("Utilities")` (`:892`)
    would miss them. That is why ij1 keeps a field for three of the four. `New ` gets no
    field and nothing needs one.

    `userPluginsIndex` is where #69's alphabetical insert starts, recorded here because
    this is the line that fixes it.
    """
    global _plugins_menu, _shortcuts_menu, _utilities_menu, _macros_menu
    global _user_plugins_index
    from pyfiji.ij1 import prefs

    _plugins_menu = get_menu("Plugins")                              # :566
    for count in range(1, 100):                                      # :567
        value = prefs.get_string(f"plug-in{(count // 10) % 10}{count % 10}")   # :568
        if value is None:
            break                                                    # :569-570
        first_char = value[0]                                        # :571
        if first_char == "-":
            _plugins_menu.add_separator()                            # :572-573
        elif first_char == ">":                                      # :574
            submenu_name = value[2:-1]                               # :575
            menu = add_sub_menu(_plugins_menu, submenu_name)         # :577
            if submenu_name == "Shortcuts":
                _shortcuts_menu = menu                               # :578-579
            elif submenu_name == "Utilities":
                _utilities_menu = menu                               # :580-581
            elif submenu_name == "Macros":
                _macros_menu = menu                                  # :582-583
        else:
            add_plugin_item(_plugins_menu, value)                     # :585
    _user_plugins_index = _plugins_menu.item_count                    # :587-589


def add_menu_bar():
    """`Menus.addMenuBar`, `Menus.java:96-283` — every row, in ij1's own order.

    Line for line, so the citations in the body are the whole documentation of *what* is
    here. What the docstring is for is the four things a reader cannot see from the lines.

    **The order is the point, and it is not the order of the screen.** `File`'s rows are
    added at `:112`-`:137` and then `Quit` at `:264-265`, after every other menu and after
    `installPlugins` — because the comment at `:263` says *"make sure Quit is the last
    item in the File menu"* and the plugins pass can append to `File ▸ Import` and
    `File ▸ Save As`. So a port that built the File menu in one block would put `Quit`
    above rows Fiji puts below it.

    **`Analyze ▸ Histogram` is the one platform branch in the whole method** (`:220-224`):
    on macOS the row is added with no accelerator and `Ctrl+H` is registered in the
    shortcut table by hand, everywhere else the row carries it. ADR 0001 pins the Windows
    branch, so `else` is transcribed and the Mac arm is a comment — the same rule
    `menu_font_size`'s Windows ceiling follows.

    **`Window ▸ Main Window [enter]`'s label is computed** (`:235-236`):
    `IJ.isWindows()?"enter":"return"`, and the bracket is part of the *label* rather than
    a shortcut, because `convertShortcutToCode` returns 0 for a five-letter token and
    `addPlugInItem` is given `0` anyway. So the row really is called
    `Main Window [enter]`, brackets and all, and `Put Behind [tab]` likewise.

    **Two commands are registered with no row at all** (`:275-277`): `Lena (68K)` and
    `Bridge (174K)`, sample images ij1 removed from the menu and left in the table so a
    macro that names them still works. Transcribed, because they are the precedent for
    every label `executer` knows and the menu does not — and because a test that
    compared `get_commands()` against the tree would otherwise call them a bug.

    Returns the `MenuBar`. `mbar.setFont` (`:269`), `ij.setMenuBar` (`:270-273`) and the
    `error`/`pluginError`/`jarError` accumulation (`:279-282`) are AWT and #69's; the font
    is applied by `ui/main_window` from `menu_font_size`.
    """
    # Imported here rather than at module scope, as every other reader of `ij` in this file is:
    # `ij1/ij.py` imports `menus` for `IJ.getDirectory`'s plugins and macros arms. One entry —
    # `IJ.URL2`, for the `Help ▸ Dev. Resources...` argument ij1 concatenates at `:245`.
    from pyfiji.ij1 import ij

    global _menu_separators
    reset_menu_bar()                                                 # :100-108
    setup_plugins_and_macros_paths()                                 # :109

    file = get_menu("File")                                          # :110
    get_menu("File>New", True)                                       # :111
    add_plug_in_item(file, "Open...", 'ij.plugin.Commands("open")',
                     VK_O, False)                                    # :112
    add_plug_in_item(file, "Open Next", "ij.plugin.NextImageOpener",
                     VK_O, True)                                     # :113
    open_samples = get_menu("File>Open Samples", True)                # :114
    open_samples.add_separator()                                     # :115
    add_plug_in_item(open_samples, "Cache Sample Images ",
                     'ij.plugin.URLOpener("cache")', 0, False)        # :116
    add_open_recent_sub_menu(file)                                   # :117
    get_menu("File>Import", True)                                    # :118
    # `:119-121` — the one submenu `addMenuBar` builds with `new Menu` rather than
    # through `getMenu`, so it is **not** in the `menus` cache and no props family
    # backs it. Its seven rows are `SimpleCommands` at seven arguments.
    show_folder_menu = Menu("Show Folder")                           # :119
    file.add(show_folder_menu)                                       # :121
    for label, arg in (("Image", "showdirImage"),                    # :122-128
                       ("Plugins", "showdirPlugins"),
                       ("Macros", "showdirMacros"),
                       ("LUTs", "showdirLuts"),
                       ("ImageJ", "showdirImageJ"),
                       ("temp", "showdirTemp"),
                       ("Home", "showdirHome")):
        add_plug_in_item(show_folder_menu, label,
                         f'ij.plugin.SimpleCommands("{arg}")', 0, False)
    file.add_separator()                                             # :129
    add_plug_in_item(file, "Close", 'ij.plugin.Commands("close")',
                     VK_W, False)                                    # :130
    add_plug_in_item(file, "Close All", 'ij.plugin.Commands("close-all")',
                     VK_W, True)                                     # :131
    add_plug_in_item(file, "Save", 'ij.plugin.Commands("save")',
                     VK_S, False)                                    # :132
    get_menu("File>Save As", True)                                   # :133
    add_plug_in_item(file, "Revert", 'ij.plugin.Commands("revert")',
                     VK_R, True)                                     # :134
    file.add_separator()                                             # :135
    add_plug_in_item(file, "Page Setup...",
                     'ij.plugin.filter.Printer("setup")', 0, False)   # :136
    add_plug_in_item(file, "Print...", 'ij.plugin.filter.Printer("print")',
                     VK_P, False)                                    # :137

    edit = get_menu("Edit")                                          # :139
    add_plug_in_item(edit, "Undo", 'ij.plugin.Commands("undo")',
                     VK_Z, False)                                    # :140
    edit.add_separator()                                             # :141
    add_plug_in_item(edit, "Cut", 'ij.plugin.Clipboard("cut")', VK_X, False)    # :142
    add_plug_in_item(edit, "Copy", 'ij.plugin.Clipboard("copy")', VK_C, False)  # :143
    add_plug_in_item(edit, "Copy to System", 'ij.plugin.Clipboard("scopy")',
                     0, False)                                       # :144
    add_plug_in_item(edit, "Paste", 'ij.plugin.Clipboard("paste")',
                     VK_V, False)                                    # :145
    add_plug_in_item(edit, "Paste Control...", "ij.plugin.frame.PasteController",
                     0, False)                                       # :146
    edit.add_separator()                                             # :147
    add_plug_in_item(edit, "Clear", 'ij.plugin.filter.Filler("clear")',
                     0, False)                                       # :148
    add_plug_in_item(edit, "Clear Outside", 'ij.plugin.filter.Filler("outside")',
                     0, False)                                       # :149
    add_plug_in_item(edit, "Fill", 'ij.plugin.filter.Filler("fill")',
                     VK_F, False)                                    # :150
    add_plug_in_item(edit, "Draw", 'ij.plugin.filter.Filler("draw")',
                     VK_D, False)                                    # :151
    add_plug_in_item(edit, "Invert", 'ij.plugin.filter.Filters("invert")',
                     VK_I, True)                                     # :152
    edit.add_separator()                                             # :153
    get_menu("Edit>Selection", True)                                 # :154
    get_menu("Edit>Options", True)                                   # :155

    image = get_menu("Image")                                        # :157
    image_type = get_menu("Image>Type")                              # :158
    # `:159-163` and `:165-168` assign **nine named fields** — `gray8Item` through
    # `HSB32Item` — and `updateMenus` (`:1234-1290`) is the only reader: it clears all
    # nine and sets one from the current image's type. `_type_items` is those fields, and
    # keeping them is what stops the *tenth* checkbox from being caught up in it. #70's
    # `Autorun Examples` is that tenth, and until it existed "every checkbox in the tree"
    # and "the nine type rows" were the same set — so `ui/` could read `item.checkbox`
    # and be accidentally right.
    for label in ("8-bit", "16-bit", "32-bit", "8-bit Color", "RGB Color"):
        _type_items[label] = add_checkbox_item(
            image_type, label, f'ij.plugin.Converter("{label}")')      # :159-163
    # `:164` — `imageType.add(new MenuItem("-"))`, not `addSeparator()`. The tenth row
    # of `Image ▸ Type`, and #22's finding: the inventory counts nine checkboxes as ten
    # and so loses it, which made this submenu 240 px against Fiji's 269.
    image_type.add(MenuItem("-"))                                    # :164
    for label in ("RGB Stack", "HSB Stack", "HSB (32-bit)", "Lab Stack"):
        _type_items[label] = add_checkbox_item(
            image_type, label, f'ij.plugin.Converter("{label}")')      # :165-168
    image.add(image_type)                                            # :169
    image.add_separator()                                            # :171
    get_menu("Image>Adjust", True)                                    # :172
    add_plug_in_item(image, "Show Info...", "ij.plugin.ImageInfo", VK_I, False)  # :173
    add_plug_in_item(image, "Properties...",
                     "ij.plugin.filter.ImageProperties", VK_P, True)  # :174
    get_menu("Image>Color", True)                                     # :175
    get_menu("Image>Stacks", True)                                    # :176
    get_menu("Image>Stacks>Animation_", True)                         # :177
    get_menu("Image>Stacks>Tools_", True)                             # :178
    get_menu("Image>Hyperstacks", True)                               # :179
    image.add_separator()                                             # :180
    add_plug_in_item(image, "Crop", 'ij.plugin.Resizer("crop")', VK_X, True)    # :181
    add_plug_in_item(image, "Duplicate...", "ij.plugin.Duplicator", VK_D, True)  # :182
    add_plug_in_item(image, "Rename...", 'ij.plugin.SimpleCommands("rename")',
                     0, False)                                        # :183
    add_plug_in_item(image, "Scale...", "ij.plugin.Scaler", VK_E, False)        # :184
    get_menu("Image>Transform", True)                                 # :185
    get_menu("Image>Zoom", True)                                      # :186
    get_menu("Image>Overlay", True)                                   # :187
    image.add_separator()                                             # :188
    get_menu("Image>Lookup Tables", True)                             # :189

    process = get_menu("Process")                                     # :191
    add_plug_in_item(process, "Smooth", 'ij.plugin.filter.Filters("smooth")',
                     VK_S, True)                                      # :192
    add_plug_in_item(process, "Sharpen", 'ij.plugin.filter.Filters("sharpen")',
                     0, False)                                        # :193
    add_plug_in_item(process, "Find Edges", 'ij.plugin.filter.Filters("edge")',
                     0, False)                                        # :194
    add_plug_in_item(process, "Find Maxima...",
                     "ij.plugin.filter.MaximumFinder", 0, False)      # :195
    add_plug_in_item(process, "Enhance Contrast...",
                     "ij.plugin.ContrastEnhancer", 0, False)          # :196
    get_menu("Process>Noise", True)                                   # :197
    get_menu("Process>Shadows", True)                                 # :198
    get_menu("Process>Binary", True)                                  # :199
    get_menu("Process>Math", True)                                    # :200
    get_menu("Process>FFT", True)                                     # :201
    get_menu("Process>Filters", True)                                 # :202
    process.add_separator()                                           # :203
    get_menu("Process>Batch", True)                                   # :204
    add_plug_in_item(process, "Image Calculator...",
                     "ij.plugin.ImageCalculator", 0, False)           # :205
    add_plug_in_item(process, "Subtract Background...",
                     "ij.plugin.filter.BackgroundSubtracter", 0, False)   # :206
    # `:207` — `addItem`, not `addPlugInItem`: **the one row in the whole tree ij1 adds
    # without registering a class for it**, which is why the inventory has no command-table
    # entry for this label and why that is not a hole.
    #
    # What answers it is `Executer`'s **click constructor** (`Executer.java:37-44`), which
    # swaps the label for the previous one before `runCommand` is reached — not the
    # `repeatingCommand` rung of the ladder, which is what this comment used to say and what
    # [#113](https://github.com/aseeber/PyFiji/issues/113) measured to be false. The rung is
    # the Script Editor's case; see `ij1/executer.py`'s `Executer.start`.
    #
    # And `startsWith("Repeat")` is a **prefix**, so this is not the only row that reaches
    # that branch: `Plugins ▸ Utilities ▸ Repeat a Recent Command` — a Fiji jar row, added
    # much later and by a different mechanism — does too, and its own class never runs from
    # a click. Two rows, one branch, and only one of them is here.
    add_item(process, "Repeat Command", VK_R, False)                  # :207

    analyze_menu = get_menu("Analyze")                                # :209
    add_plug_in_item(analyze_menu, "Measure", "ij.plugin.filter.Analyzer",
                     VK_M, False)                                     # :210
    add_plug_in_item(analyze_menu, "Analyze Particles...",
                     "ij.plugin.filter.ParticleAnalyzer", 0, False)   # :211
    add_plug_in_item(analyze_menu, "Summarize",
                     'ij.plugin.filter.Analyzer("sum")', 0, False)    # :212
    add_plug_in_item(analyze_menu, "Distribution...",
                     "ij.plugin.Distribution", 0, False)              # :213
    add_plug_in_item(analyze_menu, "Label",
                     'ij.plugin.filter.Filler("label")', 0, False)    # :214
    add_plug_in_item(analyze_menu, "Clear Results",
                     'ij.plugin.filter.Analyzer("clear")', 0, False)  # :215
    add_plug_in_item(analyze_menu, "Set Measurements...",
                     'ij.plugin.filter.Analyzer("set")', 0, False)    # :216
    analyze_menu.add_separator()                                      # :217
    add_plug_in_item(analyze_menu, "Set Scale...",
                     "ij.plugin.filter.ScaleDialog", 0, False)        # :218
    add_plug_in_item(analyze_menu, "Calibrate...",
                     "ij.plugin.filter.Calibrator", 0, False)         # :219
    # `:220-224` — the macOS arm adds the row with no accelerator and puts `Ctrl+H` in
    # the shortcut table by hand. ADR 0001 pins Windows, so this is the `else` arm at `:223-224`.
    add_plug_in_item(analyze_menu, "Histogram", "ij.plugin.Histogram",
                     VK_H, False)                                     # :224
    add_plug_in_item(analyze_menu, "Plot Profile", 'ij.plugin.Profiler("plot")',
                     VK_K, False)                                     # :225
    add_plug_in_item(analyze_menu, "Surface Plot...",
                     "ij.plugin.SurfacePlotter", 0, False)            # :226
    get_menu("Analyze>Gels", True)                                    # :227
    get_menu("Analyze>Tools", True)                                   # :228

    # `:230-231` — ij1's own comment: *"the plugins will be added later, after a
    # separator"*. So the Plugins menu exists and holds its props-declared shape before
    # `installPlugins` runs, which is what `userPluginsIndex` records.
    add_plugins_menu()                                                # :231

    window = get_menu("Window")                                       # :233
    add_plug_in_item(window, "Show All", 'ij.plugin.WindowOrganizer("show")',
                     VK_CLOSE_BRACKET, False)                         # :234
    # `:235-236` — the label is computed and the bracket is part of it; see the docstring.
    key = "enter"                                                     # IJ.isWindows()
    add_plug_in_item(window, f"Main Window [{key}]",
                     'ij.plugin.WindowOrganizer("imagej")', 0, False)  # :236
    add_plug_in_item(window, "Put Behind [tab]", 'ij.plugin.Commands("tab")',
                     0, False)                                        # :237
    add_plug_in_item(window, "Cascade", 'ij.plugin.WindowOrganizer("cascade")',
                     0, False)                                        # :238
    add_plug_in_item(window, "Tile", 'ij.plugin.WindowOrganizer("tile")',
                     0, False)                                        # :239
    # `:240` — the trailing separator, with the runtime window list inserted after it.
    # #27 made it a drawn row; what PyFiji lists there is still open (map #64's fog).
    window.add_separator()                                            # :240

    help_menu = get_menu("Help")                                      # :242
    add_plug_in_item(help_menu, "ImageJ Website...",
                     "ij.plugin.BrowserLauncher", 0, False)           # :243
    help_menu.add_separator()                                         # :244
    # **`IJ.URL2` is `http://imagej.net/ij` (`IJ.java:48`), and this line said
    # `https://wsr.imagej.net` at `IJ.java:99` until
    # [#158](https://github.com/aseeber/PyFiji/issues/158).** Wrong host, wrong scheme, wrong
    # path, wrong citation — and `ij1/ij.py`'s `URL2` had every one of them right the whole time.
    # So the argument is now the concatenation ij1 builds, out of the constant ij1 builds it
    # from, which is what the comment already claimed to be doing. What let it stand is that the
    # row was unbuilt: #156's rule for a row that leaves the JVM is that the argument *is* the
    # observable, and this one was never read by anything.
    add_plug_in_item(help_menu, "Dev. Resources...",
                     'ij.plugin.BrowserLauncher'
                     f'("{ij.URL2}/developer/index.html")',
                     0, False)                                        # :245
    add_plug_in_item(help_menu, "Macro Functions...",
                     'ij.plugin.BrowserLauncher'
                     '("https://wsr.imagej.net/developer/macro/functions.html")',
                     0, False)                                        # :246
    examples_menu = get_examples_menu()                               # :247
    add_plug_in_item(examples_menu, "Open as Panel",
                     'ij.plugin.SimpleCommands("opencp")', 0, False)   # :248
    help_menu.add(examples_menu)                                      # :249
    help_menu.add_separator()                                         # :250
    add_plug_in_item(help_menu, "Update ImageJ...", "ij.plugin.ImageJ_Updater",
                     0, False)                                        # :251
    add_plug_in_item(help_menu, "Release Notes...",
                     'ij.plugin.BrowserLauncher("https://wsr.imagej.net/notes.html")',
                     0, False)                                        # :252
    add_plug_in_item(help_menu, "Refresh Menus",
                     'ij.plugin.ImageJ_Updater("menus")', 0, False)   # :253
    help_menu.add_separator()                                         # :254
    get_menu("Help>About Plugins", True)                              # :255
    add_plug_in_item(help_menu, "About ImageJ...", "ij.plugin.AboutBox",
                     0, False)                                        # :256

    # `:258-261` — `if (applet==null)`, and there is no applet. **`menuSeparators` is
    # created here and nowhere else**, which is what turns `addPluginSeparatorIfNeeded`
    # from inert to live for everything below this line.
    _menu_separators = {}                                             # :259
    install_plugins()                                                 # :260

    # `:263-265` — ij1's own comment: *"make sure Quit is the last item in the File
    # menu"*. See the docstring: this is why File is not built in one block.
    file.add_separator()                                              # :264
    add_plug_in_item(file, "Quit", 'ij.plugin.Commands("quit")', 0, False)      # :265

    # `:270-273` — `if (ij!=null) { ij.setMenuBar(mbar); Menus.setMenuBarCount++; }`, **the
    # statement that turns a tree of `Menu` objects into a bar somebody is wearing**, and the
    # one `Help ▸ Refresh Menus` was waiting on
    # ([#529](https://github.com/aseeber/PyFiji/issues/529)). Until this line the peer named
    # the *previous* `MenuBar` object, so every `add` above it answered `showing` with `False`
    # and wrote nothing but a list — which is what AWT does for an unpeered `Menu` and is why
    # `update_imagej_menus` below needs no statement of its own to be a rebuild.
    #
    # **`ij!=null` is spelled as `_menu_bar_peer is not None`, and the two are not the same
    # question at startup.** In ij1 the frame exists while its own constructor is running, so
    # this adopts mid-build; in PyFiji `ui/main_window._build_menus` peers *after* it has
    # walked the tree, so the first build reaches this line with no peer and nothing happens.
    # That divergence was declared by #515 and argued at `set_menu_bar_peer` above — it is
    # observable only to a mechanism that adds a row and then reads the widget back, and none
    # of `_build_menus`' eight does — and this is the ticket that makes it load-bearing rather
    # than merely harmless: the same `None` that makes the first build quiet is what makes
    # every *later* build adopt.
    #
    # `Menus.setMenuBarCount++` (`:272`) has no counterpart and is not a shortfall. It has
    # three writers — here, `ImageJ.java:680` and `ImageWindow.java:762` — and exactly **one**
    # live reader, `ImageInfo.java:383`, which is inside `if (IJ.isMacOSX())`; the other two
    # reads in the tree (`ImageInfo.java:55`, `ImageJ.java:681`) are commented out. ADR 0001
    # pins the Windows branch, so a field here would be a write no reader on this platform can
    # reach, which is `CONTEXT.md`'s twelfth caution.
    # `tools/menu_census.py`'s `mbgen` term is **not** that counter: it reads the bar's object
    # identity, which is the thing `set_menu_bar` below is asserted on.
    if _menu_bar_peer is not None:                                    # :270
        _menu_bar_peer.set_menu_bar(_mbar)                            # :271

    # `:275-277` — two commands, no rows. Deleted sample images, kept in the table.
    _plugins_table["Lena (68K)"] = 'ij.plugin.URLOpener("lena-std.tif")'
    _plugins_table["Bridge (174K)"] = 'ij.plugin.URLOpener("bridge.gif")'

    return _mbar


def update_imagej_menus():
    """`Menus.updateImageJMenus`, `Menus.java:1705-1714` — the whole of `Help ▸ Refresh
    Menus`, and the one caller in ij1 that throws a built menu bar away.

        jarFiles = macroFiles = null;
        Menus m = new Menus(IJ.getInstance(), IJ.getApplet());
        String err = m.addMenuBar();
        if (err!=null) IJ.error(err);
        m.installStartupMacroSet();
        IJ.resetClassLoader();
        IJ.showStatus("Menus updated: "+m.nPlugins + " commands, " + m.nMacros + " macros");

    **The rebuild is not a method of its own: it is `addMenuBar` called a second time**, and
    everything that makes the second call different from the first is already above — the
    reset block at `:100-108` and the adoption at `:270-273`. So this function is six
    statements with no machinery, which is what
    [#529](https://github.com/aseeber/PyFiji/issues/529) found the row had been waiting on:
    `imagej_updater`'s refusal said *"the model is genuinely rebuilt and there is nowhere for
    the result to go"*, and the place for it to go was one line of `addMenuBar`.

    `new Menus(...)` (`:1707`) has no counterpart because this module **is** the statics ij1
    keeps on that class: constructing a second `Menus` in Java gives the new instance the same
    static tables, and `reset_menu_bar` is what re-initialises them. The two instance fields
    ij1 reads back off `m` at `:1713` are `nPlugins` and `nMacros`, and `plugin_count()` and
    `macro_count()` read the counters the rebuild just wrote — the same values, by the same
    argument `imagej_updater.menus_updated_status` makes for taking them as arguments.

    **What a PyFiji rebuild loses is what Fiji's loses, and that is a measurement rather than
    a decision.** `ui/main_window._build_menus` runs eight mechanisms between `menu_bar()` and
    its walk — the legacy bridge's 103 rows, `fiji_hooks`' five, the LUT and jar scans, the
    plugin rows — and `updateImageJMenus` calls none of them. `docs/wayfinder/the-menu-census.md`
    §5 records Fiji doing exactly that: `Menus.getCommands()` 917 → 812 and 126 menu leaves
    gone until the next restart, with the `Window` menu no longer listing open windows. A
    version of this that re-ran the bridge would be *better* than Fiji and therefore wrong.

    `:1711`'s `IJ.resetClassLoader()` is the one statement with no counterpart here, and that
    is `imagej_updater.UPDATE_IMAGEJ_MENUS`' entry rather than a silence: a JVM classloader
    this package has no analogue for and does not want one.
    """
    from pyfiji.ij1 import imagej_updater
    from pyfiji.ij1.ij import IJ

    global _jar_files, _macro_files
    # `:1706` — the two scan caches, so `get_plugins` rescans the plugins directory rather
    # than answering out of the previous build. `reset_menu_bar` nulls them too; ij1 writes it
    # here *as well* because `addMenuBar` does not, and the duplication is transcribed rather
    # than collapsed so that both citations resolve.
    _jar_files = _macro_files = None                          # :1706
    add_menu_bar()                                            # :1707-1708
    # `:1709` — `if (err!=null) IJ.error(err)`. `addMenuBar` returns the accumulated
    # `error`/`pluginError`/`jarError` string (`Menus.java:279-282`), which is #69's and not
    # built: `add_menu_bar` returns the bar, so there is never a string to report and the arm
    # is a comment rather than an `if` over a value that cannot be one. `IJ.error` itself is
    # here — `UPDATE_IMAGEJ_MENUS` pairs the statement with it — and what is missing is the
    # *guard's* input, which is the narrower claim and the honest one.
    install_startup_macro_set()                               # :1710
    # `:1711` — `IJ.resetClassLoader()`. No counterpart; see this function's docstring and
    # `imagej_updater.UNANSWERED_STATEMENTS`, which is derived from the pairing rather than
    # written down.
    IJ.show_status(                                           # :1713
        imagej_updater.menus_updated_status(plugin_count(), macro_count()))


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

    **The stack pseudo-types are transcribed as of
    [#365](https://github.com/aseeber/PyFiji/issues/365)**, and this paragraph used to say
    they could not be: *"`ImageStack.isRGB`/`isHSB`/`isLab`/`isHSB32` read slice labels
    PyFiji's `PlaneSource` does not carry."* Two things had moved out from under that.
    #91 gave `image_stack.Stack` a `labels` list because `Concatenator` needed one, and #365
    added the four predicates because `Converter.convert:60-71` dispatches on them — so the
    labels are carried and the four questions can be asked. `tools/claim_audit.py` is what
    caught the sentence still standing.

    **What is still true is narrower and it is about a producer, not a store.** All four
    predicates answer `False` for every stack PyFiji can currently make: the only writers of
    the labels they test are `ImageConverter.convertToRGBStack` (`"Red"`) and
    `ColorProcessor.getHSBStack` (`"Hue"`), both named absences, and `ColorSpaceConverter`
    (`"L*"`), which is untranscribed. So the four lines below are unreachable today for want
    of something to label a stack — which is a different claim from *cannot be written*, and
    the difference is why they are written.
    """
    from pyfiji.ij1 import image_stack
    from pyfiji.ij1.image_plus import COLOR_256, COLOR_RGB, GRAY8, GRAY16, GRAY32
    from pyfiji.ij1.window_manager import WindowManager

    imp = WindowManager.current_image
    if imp is None:
        return None
    if imp.stack_size() > 1:                                 # :1249
        stack = image_stack.stack_of(imp)                    # :1250
        if stack.is_rgb():                                   # :1251-1252
            return "RGB Stack"
        if stack.is_hsb():                                   # :1253-1254
            return "HSB Stack"
        if stack.is_lab():                                   # :1255-1256
            return "Lab Stack"
        if stack.is_hsb32():                                 # :1257-1258
            return "HSB (32-bit)"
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
