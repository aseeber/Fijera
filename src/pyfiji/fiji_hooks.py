"""NOT A TRANSCRIPTION — the four Fiji-side mechanisms that edit the bar after `Menus` has finished.

[The seven rows that are neither ij1's nor the bridge's, five of them from a plugins.config
in jars/](https://github.com/aseeber/PyFiji/issues/76), and
[Find Commands... keeps ij1's Ctrl+L where Fiji
drops it](https://github.com/aseeber/PyFiji/issues/109).

**Three of the four add rows and the fourth takes an accelerator away**, which is why the
summary line says *edits* rather than *puts rows on*. The fourth is
`add_search_bar` / `null_shortcut`, `net.imagej.legacy.search.SearchBarHacker` — see
`docs/wayfinder/fiji-vs-imagej1.md` §6a, and note that it was a measured *observation* from
#15 for four tickets before anybody read the code: a row with no accelerator looks the same
whether nobody bound it or something unbound it (`CONTEXT.md`'s fifty-second caution).

WHAT THE SEVEN ROWS TURNED OUT TO BE, AND WHAT THEY ARE NOT
===========================================================
#68, #71 and #76's own body all recorded the five `jars/` rows as arriving through
`ij1-patcher`'s **`LegacyExtensions.addExtraPlugins`**, whose injected loop over
`ij.IJ._hooks.handleExtraPluginJars()` appends jars to the Vector `installJarPlugins`
walks. That loop exists — the javassist source is a string constant in
`net/imagej/patcher/LegacyExtensions.class` and reads

    for (java.util.Iterator iter = ij.IJ._hooks.handleExtraPluginJars().iterator();
         iter.hasNext(); ) {
        java.io.File file = (java.io.File)iter.next();
        if (jarFiles == null) jarFiles = new java.util.Vector();
        jarFiles.addElement(file.getAbsolutePath());
        _extraJars.add(file.getAbsolutePath());
    }

— and **on the team's install it returns nothing**. Two independent readings say so and
neither needs a launch: `command-inventory-env.tsv` records `Menus.jarFiles size` as
**100**, and `menus.get_plugins()` run against `C:\\Utility\\Fiji.app` fills `_jar_files`
with exactly **100** jars out of `plugins/` alone. The base `LegacyHooks` implementation
reads the `ij1.plugin.dirs` system property and otherwise `$HOME/.plugins`; nothing in the
install overrides `handleExtraPluginJars`, and `~/.plugins` does not exist. So there is no
extra jar, `getJarFileForMenuEntry` is null for all five rows — which is exactly what the
inventory records, and the reason their `generator` fell through to the `ij1-source`
residue rule that started this chain.

**Three mechanisms produce the seven, and all three are Fiji's rather than ij1's.**

1. **`net.imagej.legacy.DefaultLegacyHooks.addMenuItem`** — the patcher tells the hooks
   about every row ij1 adds, and when it hears about **`File>Quit`** it sweeps
   `ClassLoader.getResources("plugins.config")` and hands each line to
   `IJ1Helper.addCommand`. `File ▸ Quit` is ij1's *last* row by design
   (`Menus.java:265-267`, *"make sure Quit is the last item in the File menu"*), so the
   sweep runs against a finished tree. That is the five rows, and it is why every one of
   them sits immediately after the last jar row of its submenu and before the bridge's
   own `command:`/`script:` block.
2. **`sc.fiji.compat.MenuRefresher.overrideCommands`** — `Plugins ▸ Install PlugIn...`,
   inserted in front of the `Plugins` menu's first separator, plus two command-table
   overrides the committed inventory already measures.
3. **`fiji.Main.installRecentCommands`** — `FijiTools.runPlugInGently
   ("fiji.util.Recent_Commands", "install")`, which calls ij1's own
   `Menus.installPlugin`. That is `Plugins ▸ Shortcuts ▸ *recent commands` and its
   `Ctrl+9`.

2 and 3 are one call: `MenuRefresher.run()` does both, and Fiji reaches it through
`DefaultLegacyPostRefreshMenus`, a `LegacyPostRefreshMenus` service that
`DefaultLegacyHooks.runAfterRefreshMenus()` iterates.

WHICH KIND OF EVIDENCE THIS IS
==============================
`CONTEXT.md`'s three positive provenances are **transcription**, **scaffolding** and
**measured**, and this file is none of them. It is a **derivation from another project's
bytecode** — the same standing as `menus._listing`'s patched sort, which
`docs/wayfinder/fiji-vs-imagej1.md` records as a Fiji divergence declared where it
happens. Every rule below cites the class and the method it was read from, and
`tools/command_survey.py --check --ijpath` is what says the reading was right.

Which is why the first word is the **negative**. `NOT A TRANSCRIPTION` rules out the one
thing a reader would otherwise assume of a module full of cited class names — that the
citations are ij1's — and leaves this section to say what they are instead
([#116](https://github.com/aseeber/PyFiji/issues/116)). The alternative was a fifth word
for a class of one, which is a vocabulary growing to fit its instances.

It is **not** `fiji_bridge`'s kind of thing: that file is an inventory of one install on
one day and can go stale without being wrong. These are rules, so they hold for any
install — and an install with TrackMate removed from `jars/` simply loses four rows, which
is ADR 0017 §4 rather than a failure.

WHY THE COST IS 85 MS AND NOT 800
=================================
`getResources` is nearly free in Fiji because the class loader already holds every jar
open for class loading. PyFiji has no class loader, so the same question costs it a file
open per jar, and the install has **546** of them.

Three shapes, measured warm on the team's install, all returning the identical set — the
same 2 jars in `jars/`, the same 94 in `plugins/`:

  * `zipfile.ZipFile(jar).namelist()`, which builds a `ZipInfo` per entry: **800 ms** for
    `jars/` alone.
  * the central directory's records walked in Python: **178 ms**.
  * a `bytes.find` pre-test over the directory, then the exact walk only where it hits:
    **85 ms**.

Against **46 ms** for `menus.add_menu_bar()` — the whole rest of the tree, and ADR 0017's
budget for it to the millisecond. Reading the 96 configs the scan finds adds **38 ms**, so
the mechanism costs **123 ms** all told and roughly triples the read. ADR 0017's #76
addendum has the decision and why nothing here was cached *at the time*. Since then each
jar's answer (and its `plugins.config` text) is cached by `(path, mtime_ns, size)`: the
directory walk and the returned `ClassPath` are still fresh on every call, so the
invalidation rule §5 feared is the jar's own stat.
"""
from __future__ import annotations

import os
import re
import struct
import zipfile

#: The roots Fiji's launcher puts on the class path, in the order it passes them
#: (`net.imagej.launcher.ClassLauncher`'s `-jarpath`). **The order cannot change an answer
#: on any install where ij1's own scan has already run**, because `add_command` skips a
#: label the command table holds and `installJarPlugins` has by then claimed every label
#: `plugins/` declares. It is spelled in the launcher's order anyway, so a collision
#: between two *new* labels would resolve the way Fiji resolves it.
CLASS_PATH_ROOTS = ("jars", "plugins")

#: The resource name `DefaultLegacyHooks.addMenuItem` asks the class loader for. **Not
#: `Menus.getConfigurationFile`'s test**, which is `endsWith("plugins.config")` and so
#: takes an entry at any depth (`Menus.java:939`). A class-loader resource is named from
#: the jar's root, so `nested/plugins.config` is a config to ij1 and not to the bridge —
#: two readers, two rules, over the same jars.
CONFIG_RESOURCE = "plugins.config"

#: `DefaultLegacyHooks.addMenuItem`'s own pattern, read off the class file's constant pool
#: verbatim. Used with `Matcher.matches()`, so the **whole line** has to be consumed —
#: `fullmatch` here, never `match`.
#:
#: Three groups: the menu path, the quoted label, and the class with an optional
#: `("arg")`. It is a **different grammar from `parse_plugin_item`'s**: no `[shortcut]`
#: bracket, no `_`-to-space translation, and a `"-"` separator line does not match at all
#: for want of a third field. On this install no config line carries a bracket
#: accelerator (`docs/wayfinder/jar-plugins.md`), so the two readings agree on every label
#: — which is what makes the sweep's `containsKey` skip land on exactly the rows ij1 has.
CONFIG_LINE = re.compile(r'^\s*([^,]*),\s*"([^"]*)",\s*([^\s]*(\(.*\))?)\s*')

#: `MenuRefresher.overrideCommands`' three label-to-class pairs, in the order the bytecode
#: puts them. The first gets a **row**; the other two only retarget a row ij1 already drew,
#: which is why the method is called `overrideCommands` and not `addCommands`.
PLUG_IN_INSTALLER = ("Install PlugIn...", "sc.fiji.compat.PlugInInstaller")
OVERRIDES = (
    ("Compile and Run...", "sc.fiji.compat.Compile_and_Run"),
    ("Memory & Threads...", "sc.fiji.compat.Memory"),
)

#: `fiji.Main.installRecentCommands`' argument, and the four `Menus.installPlugin`
#: arguments `fiji.util.Recent_Commands.run("install")` passes — read off
#: `plugins/Fiji_Plugins-3.1.3.jar`.
RECENT_COMMANDS = "fiji.util.Recent_Commands"
RECENT_COMMANDS_ROW = ("*recent commands", "9")

#: `SearchBarHacker.addSearchBar`'s three arguments to `nullShortcut`, in the order the
#: bytecode pushes them: a top-level menu, a submenu, a row. Spelled as one tuple because
#: they are one argument list and the only call site passes all three
#: ([#109](https://github.com/aseeber/PyFiji/issues/109)).
NULLED_SHORTCUT = ("Plugins", "Utilities", "Find Commands...")

#: The key `addSearchBar` writes into `Menus.getShortcuts()`, and the label it writes there.
#: **`bipush 76` is a literal in the method** — not read from the row, not derived from
#: `Focus Search Bar`'s own accelerator, which is none. So the two halves of the mechanism
#: agree about key 76 by coincidence of authorship, and the table is right because the value
#: was overwritten rather than because anything maintains it.
SEARCH_BAR_SHORTCUT = 76
SEARCH_BAR_LABEL = "Focus Search Bar"

#: The class each mechanism's gate asks for. `runPlugInGently` is a `loadClass` and a
#: `newInstance`, so *"is this class on the class path"* really is Fiji's own test, and an
#: install missing the jar that carries it loses the rows without anything being wrong.
MENU_REFRESHER_CLASS = "sc/fiji/compat/MenuRefresher.class"
LEGACY_HOOKS_CLASS = "net/imagej/legacy/DefaultLegacyHooks.class"
RECENT_COMMANDS_CLASS = "fiji/util/Recent_Commands.class"
SEARCH_BAR_HACKER_CLASS = "net/imagej/legacy/search/SearchBarHacker.class"


class ClassPath:
    """What one pass over the install's jar roots found: configs, and marker classes.

    `config_jars` is the path of every jar with a root `plugins.config`, in
    `CLASS_PATH_ROOTS` order and sorted within each root — `os.walk` promises no order, and
    a reproducible one is what makes a failure message the same twice.
    """

    __slots__ = ("_classes", "config_jars")

    def __init__(self, config_jars, classes):
        self.config_jars = config_jars
        self._classes = classes

    def has(self, entry) -> bool:
        """Is `entry` — a `/`-separated class-file name — inside any jar on the path?"""
        return entry in self._classes


def _central_directory(path):
    """A jar's central directory as raw bytes, `b""` for *"ask `zipfile`"*, or `None`.

    The End Of Central Directory record is at most 22 bytes plus a 65535-byte comment, so
    the tail is bounded and `rfind` takes the last signature — the same search
    `zipfile._EndRecData` does.

    **The comment length is checked, and the check is what makes the search safe.** A
    signature can occur twice: the record's own comment is arbitrary bytes and may contain
    one. `rfind` would then take the fake, and four garbage words would come back as the
    directory's size and offset. So the candidate's comment-length field has to account for
    exactly the bytes after it, which a fake cannot; when it does not, this returns `b""` and
    the caller falls back to `zipfile`, which is always right and is asked for perhaps one
    jar in an install. Same answer, three times slower, on a jar nobody has.

    Zip64 takes the same fallback rather than being parsed: nothing in the install needs it,
    and guessing wrong would cost an answer where this costs one open.
    """
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            tail = min(size, 65557 + 22)
            f.seek(size - tail)
            buf = f.read(tail)
            at = buf.rfind(b"PK\x05\x06")
            if at < 0:
                return None
            comment_len = struct.unpack("<H", buf[at + 20:at + 22])[0]
            if at + 22 + comment_len != len(buf):
                return b""                      # a signature in the comment: ask zipfile
            cd_size, cd_off = struct.unpack("<II", buf[at + 12:at + 20])
            if cd_size == 0xFFFFFFFF or cd_off == 0xFFFFFFFF:
                return b""                      # zip64: unread, and read as a maybe
            f.seek(cd_off)
            return f.read(cd_size)
    except OSError:
        # A jar the process cannot open is a jar the class loader could not either. ij1
        # takes the same position at `Menus.java:944-946`, logging and carrying on.
        return None


def _entry_names(cd):
    """Every file name in a central directory's bytes, without building an object each.

    Each record is `PK\\x01\\x02` plus a 46-byte header whose name length is at offset 28.
    Walking the records is exact where a substring search would not be: `plugins.config`
    appears in `nested/plugins.config` too, and that is a different question.
    """
    at = 0
    while True:
        at = cd.find(b"PK\x01\x02", at)
        if at < 0:
            return
        name_len, extra_len, comment_len = struct.unpack("<HHH", cd[at + 28:at + 34])
        yield cd[at + 46:at + 46 + name_len]
        # **Past the whole record, not past the signature.** An entry's extra field or its
        # comment is arbitrary bytes and may contain `PK\x01\x02`; advancing four would then
        # read a length out of the middle of one and yield a name that is not a name. It
        # could not produce a *wrong* answer here — the comparison downstream is exact, so a
        # garbage name matches nothing — but a reader has to be able to see that without
        # working it out.
        at += 46 + name_len + extra_len + comment_len


#: Every class this module gates a mechanism on, so one pass answers all of them.
#: (Said *"all three"* while the tuple held four, which is #152's class of defect found by
#: #152's own failed probe rather than by its ticket body.)
WANTED_CLASSES = (MENU_REFRESHER_CLASS, LEGACY_HOOKS_CLASS, RECENT_COMMANDS_CLASS,
                  SEARCH_BAR_HACKER_CLASS)


#: Per-jar answers, keyed by what a jar *is* on disk: `(path, mtime_ns, size, wanted)`.
#: A jar whose stat is unchanged has the same central directory, so its answer is reused;
#: **the directory walk is never cached**, so an added or removed jar is always seen, and
#: only answers that were actually *read* are stored — an unreadable jar (a transient
#: `OSError`) is re-tried on the next call, exactly as uncached. Values are immutable
#: `(has_config, found_wanted)` tuples, and `class_path` still builds a fresh `ClassPath`
#: per call, so no caller can mutate cached state. Bounded: cleared when it reaches the cap.
_JAR_CACHE_MAX = 4096
_jar_cache: dict = {}

#: The same, for the text of a jar's root `plugins.config`: `(path, mtime_ns, size)` -> str.
_CONFIG_TEXT_CACHE: dict = {}


def _stat_key(path):
    """`(path, mtime_ns, size)`, or `None` when the file cannot be stat'ed (never cached)."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return (path, st.st_mtime_ns, st.st_size)


def _remember(cache, key, value) -> None:
    """Store `value` under `key`, clearing the whole cache first if it is at its cap."""
    if len(cache) >= _JAR_CACHE_MAX:
        cache.clear()
    cache[key] = value


def clear_caches() -> None:
    """Forget every cached jar answer (for tests and anyone who must force a re-read)."""
    _jar_cache.clear()
    _CONFIG_TEXT_CACHE.clear()


def _scan_jar(path, needles, config_bytes, wanted_bytes):
    """One jar's `(has_config, found_wanted)`, or `None` when it could not be read."""
    cd = _central_directory(path)
    if cd is None:
        return None
    if cd == b"":
        # Zip64, or a signature in the comment: fall back to the reader that is
        # always right and is only ever asked here.
        try:
            with zipfile.ZipFile(path) as z:
                names = [n.encode() for n in z.namelist()]
        except (OSError, zipfile.BadZipFile):
            return None
    elif any(n in cd for n in needles):
        names = _entry_names(cd)
    else:
        return (False, ())
    has_config, found = False, set()
    for entry in names:
        if entry == config_bytes:
            has_config = True
        elif entry in wanted_bytes:
            found.add(wanted_bytes[entry])
    return (has_config, tuple(sorted(found)))


def class_path(home) -> ClassPath:
    """One pass over `home`'s jar roots: root configs, and which `WANTED_CLASSES` are there.

    Both questions in one pass because the pass *is* the cost — see the module docstring's
    800-versus-85 ms.

    `home` may be `None` — ADR 0017's no-install tier, where `Prefs.getImageJDir` has
    nothing to return — and either root may be missing, which is how the synthetic fixture
    install (`docs/wayfinder/ij-fixture/`, no `jars/`) reaches this with one.

    Each jar's answer is cached by `(path, mtime_ns, size)` — see `_jar_cache`. The walk is
    not, and the returned `ClassPath` is always new.
    """
    if home is None:
        return ClassPath([], set())
    configs, found = [], set()
    wanted = tuple(WANTED_CLASSES)
    wanted_bytes = {w.encode(): w for w in wanted}
    config_bytes = CONFIG_RESOURCE.encode()
    # **A substring pre-test, then an exact one**, and the two-stage shape is the whole
    # 85 ms: `bytes.find` over a directory is one C loop, while slicing a name out of every
    # record is a Python object per entry and the install's big library jars hold thousands
    # each. Measured — the exact walk alone is 178 ms and this is 85, on the same answer,
    # because a jar whose directory does not *contain* a name cannot hold it as one. **A
    # mutant that turns the pre-test off survives, and that is the evidence**: it is a pure
    # optimisation, so the mutation *is* the answer, three times slower.
    needles = (config_bytes, *tuple(wanted_bytes))
    for root in CLASS_PATH_ROOTS:
        for dirpath, dirnames, filenames in os.walk(os.path.join(home, root)):
            dirnames.sort()
            for name in sorted(filenames):
                if not name.endswith(".jar"):
                    continue
                path = os.path.join(dirpath, name)
                sk = _stat_key(path)
                key = None if sk is None else (*sk, wanted)
                result = _jar_cache.get(key) if key is not None else None
                if result is None:
                    result = _scan_jar(path, needles, config_bytes, wanted_bytes)
                    if result is None:
                        continue                # unreadable: skipped, and never cached
                    if key is not None:
                        _remember(_jar_cache, key, result)
                has_config, jar_found = result
                if has_config:
                    configs.append(path)
                found.update(jar_found)
    return ClassPath(configs, found)


def add_command(menus, menu_path, label, class_name) -> bool:
    """`net.imagej.legacy.IJ1Helper.addCommand`, read off `imagej-legacy-1.2.0.jar`.

        if (getCommands().containsKey(label)) return;
        getCommands().put(label, className);
        Menu menu = (Menu) Menus.getMenu(menuPath);          // reflection, one-arg
        Menus.nPlugins = Menus.nPlugins + 1;
        Menus.addItem(menu, label, 0, false);                // reflection

    Four statements, and three of them are load-bearing:

      * **`containsKey` is what makes the sweep safe over all 96 of the install's root
        configs.** 94 of them belong to `plugins/` jars whose lines `installJarPlugins`
        has already installed, so every label is claimed and every line is skipped. Take
        the guard out and `--check` reports 383 invented rows.
      * **`getMenu(menuPath)` creates**, so a config naming a menu nothing else declares
        brings the submenu into being. That is not hypothetical on some install: it is how
        `Plugins ▸ Tracking` would appear if TrackMate were in `jars/` and no tracking
        plugin in `plugins/`.
      * **`addItem(menu, label, 0, false)` — a literal `0`.** So none of these rows
        carries an accelerator, which is why the five add nothing to
        `Menus.getShortcuts()` and the shortcut table stays at 56 until #76's *other*
        mechanism lands the 57th.

    It does **not** write `menuEntry2jarFile`, which `Menus.installJarPlugin` does at
    `:821` — and that absence is the observable that unpicked this whole ticket: the
    inventory's `jar` column is empty for exactly these five rows.

    Returns whether a row was added, for the caller's count.
    """
    if label in menus.get_commands():
        return False
    menus.get_commands()[label] = class_name
    menu = menus.get_menu(menu_path)
    menus.bump_plugin_count(1)
    menus.add_item(menu, label, 0, False)
    return True


def add_menu_items(menus, found) -> int:
    """`DefaultLegacyHooks.addMenuItem`'s `File>Quit` arm — the class-path config sweep.

        if ("File>Quit".equals(menuPath)) {
            Pattern pattern = Pattern.compile("^\\\\s*([^,]*),\\\\s*\\"([^\\"]*)\\",…");
            ClassLoader cl = Context.getClassLoader();
            Enumeration<URL> pluginsConfigs = cl.getResources("plugins.config");
            while (pluginsConfigs.hasMoreElements()) { … if (line.startsWith("#")) continue;
                Matcher m = pattern.matcher(line); if (!m.matches()) continue;
                helper.addCommand(m.group(1), m.group(2), m.group(3)); }
        }

    **Called after the tree is built rather than from inside `add_menu_bar`**, and the two
    are observably the same. Fiji fires this the moment ij1 adds `File ▸ Quit`, which is
    ij1's own last row (`Menus.java:265-267`); nothing PyFiji does between `menu_bar()`
    returning and this call touches the three menus these rows land in. The direction of
    the dependency decides it: `ij1/` is transcription and may not import a module that is
    a reading of somebody else's bytecode, which is the same rule `fiji_bridge.install`
    obeys from the same caller.

    Gated on `DefaultLegacyHooks` itself being on the class path, because the sweep is
    imagej-legacy's — so with no install, or an install without the bridge, the five rows
    are simply absent. ADR 0017 §4.

    `found` is a `ClassPath` the caller made, **not** one made here: all three mechanisms
    ask the same question of the same jars, and Fiji asks it of one class loader. Scanning
    per mechanism would pay the 85 ms three times over for one answer.

    Returns how many rows landed.
    """
    if not found.has(LEGACY_HOOKS_CLASS):
        return 0
    added = 0
    for jar in found.config_jars:
        key = _stat_key(jar)
        text = _CONFIG_TEXT_CACHE.get(key) if key is not None else None
        if text is None:
            try:
                with zipfile.ZipFile(jar) as z:
                    text = z.read(CONFIG_RESOURCE).decode("utf-8", "replace")
            except (OSError, KeyError, zipfile.BadZipFile):
                continue
            if key is not None:
                _remember(_CONFIG_TEXT_CACHE, key, text)
        for line in text.split("\n"):
            line = line.rstrip("\r")
            if line.startswith("#"):
                continue
            m = CONFIG_LINE.fullmatch(line)
            if m is None:
                continue
            if add_command(menus, m.group(1), m.group(2), m.group(3)):
                added += 1
    return added


def override_commands(menus) -> None:
    """`sc.fiji.compat.MenuRefresher.overrideCommands`, read off `fiji-2.14.0.jar`.

        if (!commands.containsKey("Install PlugIn...")) {
            commands.put("Install PlugIn...", "sc.fiji.compat.PlugInInstaller");
            Menu plugins = FijiTools.getMenu("Plugins");
            for (int i = 0; i < plugins.getItemCount(); i++)
                if (plugins.getItem(i).getLabel().equals("-")) {
                    plugins.insert("Install PlugIn...", i);
                    plugins.getItem(i).addActionListener(IJ.getInstance());
                    break;
                }
        }
        commands.put("Compile and Run...", "sc.fiji.compat.Compile_and_Run");
        commands.put("Memory & Threads...", "sc.fiji.compat.Memory");
        Prefs.set("bioformats.upgradeCheck", false);

    **The position is a search, not an index.** The row goes in front of the `Plugins`
    menu's *first separator*, which is why the measurement puts it at 6 on the team's
    install — after ij1's four props rows, its two submenu titles and `Install... ` — and
    at 6 on a bare checkout too. Anything an install adds sits below that separator, so the
    index holds without being asserted.

    **The two other `put`s retarget rows ij1 already drew, and the inventory measures
    them.** `IJ_Props.txt` declares `plug-in05=Compile and Run...,ij.plugin.Compiler` and
    `options10=Memory & Threads...,ij.plugin.Memory`; the running instance's command table
    holds `sc.fiji.compat.Compile_and_Run` and `sc.fiji.compat.Memory`. Both facts have
    been in `command-inventory.tsv` since #65 and nothing had connected them to a
    mechanism. Porting the insert without them would be half a method, and it would leave
    two rows refusing in ij1's name where Fiji answers in its own.

    `FijiTools.getMenu` walks `Menus.getMenuBar()` and does **not** create — hence
    `find_menu` and not `get_menu`. `Prefs.set("bioformats.upgradeCheck", false)` is
    Bio-Formats' business and moves no row; it is named here and not written, the position
    `install_plugins` takes on `pluginsPrefs`.
    """
    label, class_name = PLUG_IN_INSTALLER
    if label not in menus.get_commands():
        menus.get_commands()[label] = class_name
        plugins = menus.find_menu("Plugins")
        if plugins is not None:
            for index, item in enumerate(plugins.items):
                if item.label == "-":
                    plugins.insert(menus.MenuItem(label), index)
                    break
    for label, class_name in OVERRIDES:
        menus.get_commands()[label] = class_name


def install_recent_commands(menus, found) -> None:
    """`fiji.Main.installRecentCommands` — `FijiTools.runPlugInGently
    ("fiji.util.Recent_Commands", "install")`, and what that plugin does with `"install"`.

        // fiji.util.Recent_Commands.run(String arg):
        if ("install".equals(arg)) {
            Menus.installPlugin(getClass().getName(), 'h', "*recent commands", "9",
                                IJ.getInstance());
            Executer.addCommandListener(this);
            return;
        }

    Read off `plugins/Fiji_Plugins-3.1.3.jar`. The row and its `Ctrl+9` are therefore
    **ij1's own `installPlugin`**, and the only Fiji part is the call — so
    `menus.install_plugin` carries the transcription and this carries the arguments.

    `Executer.addCommandListener` is a click-history hook with no row of its own and no
    bearing on the tree; the preference family it fills (`.recent.command*`, 101 keys in
    `docs/wayfinder/ij-prefs-audit.md`) is what `Plugins ▸ Utilities ▸ Repeat a Recent
    Command` reads. Named and not built.

    Gated on the class being loadable, which is `runPlugInGently`'s own test — hence an
    install with no `Fiji_Plugins` jar loses this row and nothing else.
    """
    if not found.has(RECENT_COMMANDS_CLASS):
        return
    command, shortcut = RECENT_COMMANDS_ROW
    menus.install_plugin(RECENT_COMMANDS, menus.SHORTCUTS_MENU, command, shortcut, None)


def run(menus, found) -> None:
    """`MenuRefresher.run()` — `overrideCommands(); Main.installRecentCommands();`

    Fiji reaches this through `sc.fiji.compat.DefaultLegacyPostRefreshMenus`, a
    `LegacyPostRefreshMenus` service that `DefaultLegacyHooks.runAfterRefreshMenus()`
    iterates — so it runs once at startup and again whenever `Menus.updateImageJMenus()`
    does, which is `Plugins ▸ Utilities ▸ Refresh Menus`. Both halves are idempotent for
    that reason, and `MenuRefresher` is an `ij.plugin.PlugIn` as well as a `Runnable`
    because it is also reachable as a command.

    Gated on `MenuRefresher` itself: it ships in `jars/fiji-2.14.0.jar`, so a checkout with
    no install runs none of this and shows neither row.
    """
    if not found.has(MENU_REFRESHER_CLASS):
        return
    override_commands(menus)
    install_recent_commands(menus, found)


def null_shortcut(menus, menu_label, sub_label, item_label) -> None:
    """`net.imagej.legacy.search.SearchBarHacker.nullShortcut`, read off
    `jars/imagej-legacy-1.2.0.jar`.

        MenuBar bar = ij1Helper.getMenuBar();
        for (int i = 0; i < bar.getMenuCount(); i++) {
            Menu menu = bar.getMenu(i);
            if (!menuLabel.equals(menu.getLabel())) continue;
            for (int j = 0; j < menu.getItemCount(); j++) {
                MenuItem item = menu.getItem(j);
                if (!(item instanceof Menu)) continue;
                Menu sub = (Menu) item;
                if (!subLabel.equals(sub.getLabel())) continue;
                for (int k = 0; k < sub.getItemCount(); k++) {
                    MenuItem row = sub.getItem(k);
                    if (!itemLabel.equals(row.getLabel())) continue;
                    sub.remove(k);
                    row.deleteShortcut();
                    sub.insert(row, k);
                }
            }
        }

    **The remove/insert pair is not a reorder.** Both use the same `k`, so the row goes back
    exactly where it was — which is why the measurement finds `Find Commands...` still
    between `Control Panel...` and `Commands...`. AWT needs it because
    `MenuItem.deleteShortcut` writes the field and does not tell the peer, so a live row
    keeps drawing the accelerator until it is re-created. PyFiji has no peer and would be
    correct without the dance; it is transcribed because leaving it out would make the file
    a summary of the mechanism rather than the mechanism.

    **It does not touch `Menus.getShortcuts()`** — see `add_search_bar`, which does, in a
    separate statement that happens to name the same key.

    **No `break` at any of the three levels.** Unobservable on any real install, where the
    path is unique; transcribed because a `break` would be a claim about the install.

    The `instanceof Menu` guard is what lets the middle loop walk past a leaf, so asking for
    a submenu that is really a row does nothing rather than raising.
    """
    for menu in menus.menu_bar().menus:
        if menu_label != menu.label:
            continue
        for item in menu.items:
            if not isinstance(item, menus.Menu):
                continue
            if sub_label != item.label:
                continue
            # The live list, by index, because that is what `getItemCount()` and
            # `getItem(k)` read and this is the loop that mutates. The remove/insert pair
            # is index-neutral so a snapshot would agree — but only by arithmetic that
            # holds for these three statements and not for the loop's shape.
            for at in range(item.item_count):
                row = item.items[at]
                if item_label != row.label:
                    continue
                item.remove(at)
                row.delete_shortcut()
                item.insert(row, at)


def add_search_bar(menus, found) -> None:
    """The two statements of `SearchBarHacker.addSearchBar` that move a row's accelerator.

        if (overrideShortcut) {
            nullShortcut(ij1Helper, "Plugins", "Utilities", "Find Commands...");
            ij1Helper.getShortcuts().put(Integer.valueOf(76), "Focus Search Bar");
        }

    `IJ1Helper.initialize()` runs `new SearchBarHacker(getContext()).addSearchBar
    (IJ.getInstance(), this)` inside a try/catch that only logs, so the whole mechanism is
    best-effort in Fiji too. The rest of that method is the search field itself — a
    `MigLayout` over the ImageJ window and two buttons — which is ADR 0013's subject and
    already built; what lands here is only the part that edits ij1's tree.

    **`overrideShortcut` is a preference and its default is `true`.**
    `PrefService.getBoolean(SearchOptions.class, "overrideShortcut", true)`, the `iconst_1`
    the local is initialised with. The team's install has a
    `net/imagej/legacy/search//Search/Options` registry node with **no values in it**, so
    every `SearchOptions` preference here is at its default and the drop is stock
    imagej-legacy rather than a local setting. Not transcribed as a parameter: ADR 0001's
    target is the window a teammate sees, and reading a Java `Preferences` node to decide a
    menu row would be a second preferences reader for one boolean nobody has set.

    The same method returns early — before this, so with ij1's `Ctrl+L` intact — when
    `style` is `"None"`, i.e. when the search bar is switched off. Named for the same reason.

    Gated on `SearchBarHacker` itself, which ships in `jars/imagej-legacy-1.2.0.jar`: an
    install without the legacy bridge keeps ij1's accelerator, and PyFiji's `Ctrl+L` on the
    search field then has nobody to disagree with.
    """
    if not found.has(SEARCH_BAR_HACKER_CLASS):
        return
    null_shortcut(menus, *NULLED_SHORTCUT)
    menus.shortcuts()[SEARCH_BAR_SHORTCUT] = SEARCH_BAR_LABEL
