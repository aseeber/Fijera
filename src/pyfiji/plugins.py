"""NOT A TRANSCRIPTION — the arm that puts a **third-party Python plugin**'s rows on the
bar and runs them.

[ADR 0020](../../docs/adr/0020-python-plugin-contract.md) is the contract and
[#99](https://github.com/aseeber/PyFiji/issues/99) is this build. The unit is a plugin
**directory** under `<imagej dir>/plugins/`, declared by a `pyfiji.config` inside it whose
*format* is `plugins.config`'s; discovery reads bytes and never executes; the rows are
ordinary registered commands under their own entry shape; **any** menu path is permitted;
and none of it ever sits in the install `tools/command_survey.py --check` measures.

A BESIDE, NOT A REVIVAL
=======================
ij1 already finds the `.py`: `valid_macro_name` accepts it and `get_plugins` collects it
into `_macro_files` (`menus.py:2185`, `:2242`). What is missing is not the walk — it is
that `install_macros()` is deliberately never called, because
`LegacyExtensions.suppressIJ1ScriptDiscovery` rewrites `validMacroName` to `return false`
under the running Fiji. **This module adds an arm beside that suppressed one and touches
none of it.** `install_macros()` stays uncalled, `valid_macro_name` is unchanged, and the
16 Jython `.py` rows keep refusing by name — which is what map
[#77](https://github.com/aseeber/PyFiji/issues/77)'s Out-of-scope promises, and what
ADR 0020 §2 means by *the declaration's absence is the discriminator*.

WHERE IT RUNS, AND WHY THAT IS THE WHOLE OF THE REGISTRY STORY
==============================================================
`ui/main_window` calls `install` **after** every Fiji mechanism and immediately **before**
`executer.register_menu_rows()`. Two things fall out of the position and neither needs
code:

  * `register_menu_rows` registers only into gaps (`if label in COMMANDS: continue`) — so
    a plugin that has already registered is untouched by every refusal branch. ADR 0020
    §5's *"the guard written to make a second call safe turns out to be the whole
    protection"*, and `tests/test_plugins.py` pins it in both directions.
  * running last means the arm cannot perturb a **measured** row order. `fiji_bridge`'s
    103 rows and `fiji_hooks`' five are readings of one install on one day; a plugin's are
    nobody's measurement, so they go after.

`ij1/` is transcription and may not import this file — the same one-way rule
`fiji_bridge.install` obeys from the same caller, which is why `menus` arrives as a
parameter rather than as an import.

HOW A ROW IS ADDED, AND THE ONE THING `installJarPlugin` DOES THAT THIS DOES NOT
===============================================================================
The three routing arms are `Menus.installJarPlugin`'s (`menus.py:2578`) and the row goes
on through `menus.add_plug_in_item` — ij1's own `addPlugInItem`, the function that writes
a row **and** its command — so the accelerator bookkeeping, the plugin count and the
command table are ij1's rather than reimplemented. The only thing that differs is the
string in the table, which is §5's fifth entry shape.

**What is not reproduced is `addSorted`**, and it is named rather than hidden.
`installJarPlugin`'s middle arm sets it so a pathless jar row is *inserted* in
alphanumeric order; that flag is `Menus.addItem`'s insertion policy rather than part of
the routing §6 names, it is module-private to `menus`, and reaching it from here would
mean writing another module's private — which nothing in `src/` does. For a plugin the
cost is close to nil: `get_submenu_name` on a declaration one level down always names the
directory, so arms 1 and 2 land in the **same** submenu and differ only in order, which an
author sets by line order. `tests/test_plugins.py` asserts the never-`None` half.

THE IMPORT, AND THE NAME NOTHING MAY COLLIDE WITH
=================================================
A plugin's modules import each other — §1's reason for choosing a directory — so the
directory has to be a package. It is imported as `pyfiji._plugins.<directory>` under a
synthetic parent this module owns, which makes every `sys.modules` key a plugin creates
start with that prefix: **a third party's module name can never collide with PyFiji's own
or with another plugin's.** Intra-plugin imports are relative (`from . import helper`);
no `__init__.py` is needed, because a directory with none is a namespace package.

**The directory name is unconstrained except for a dot, and that was measured rather than
assumed.** `importlib.import_module` does a filesystem lookup on the name, so `my plugin`
and even `import` work, and a relative import inside them works too — because a plugin
never writes an `import` statement naming its own directory. A **dot** is the one
exception: Python reads it as a package boundary, so `plugins/smFRET-1.0.0` would be asked
for as `pyfiji._plugins.smFRET-1`. That directory is reported at discovery and gets no
row, rather than a row that fails confusingly on the click. All **7** subdirectories of
this desktop's `plugins/` are plain identifiers, so it is a constraint Fiji's own install
has never needed; mangling the name instead would cost the thing the private parent is
*for*, which is a traceback that says which plugin.
"""
from __future__ import annotations

import importlib
import os
import sys
import types
from typing import Any, cast

from pyfiji.ij1 import executer
from pyfiji.ij1.ij import IJ

#: The declaration's file name — ADR 0020 §3. *The format is what a third party reuses;
#: the filename is not.* A name that says which host reads the file is what keeps
#: `plugins.config` meaning exactly one thing in this codebase.
CONFIG_NAME = "pyfiji.config"

#: §5's fifth command-table entry shape, beside `ij.*` class, any other class, `command:`,
#: `script:` and nothing at all — **and the first one that means _runs_**. Spelled
#: `plugin:<directory>/<dotted target>`, mirroring `script:<path inside the install>`:
#: relative, so no home directory can leak into a refusal pasted into an issue, and
#: carrying both halves the click needs.
ENTRY_PREFIX = "plugin:"

#: The private parent every plugin's modules are imported under. Private because it is
#: PyFiji's own namespace administration and no plugin ever spells it: §1's directory is
#: a package, and a package's own modules reach each other relatively.
PACKAGE = "pyfiji._plugins"


def entry(directory, target) -> str:
    """The command-table entry for one declared row. See `ENTRY_PREFIX`."""
    return f"{ENTRY_PREFIX}{directory}/{target}"


def parse_entry(text):
    """`(directory, target, argument)` for a `plugin:` entry, or `None` for any other.

    **The argument split is ij1's own**, not a convenience: `Menus.installPlugins`
    (`:634-637`) and `Executer.runCommand` (`:129-137`) both test `endsWith("\\")")` and then
    `lastIndexOf("(\\"")`, which is how one class serves nine labels — `Converter("8-bit")`
    and its eight siblings. §3 promises the format is `plugins.config`'s and 383 of this
    install's jar rows use it, so a plugin gets the same grammar rather than a subset of it.

    **The second site was cited as `IJ.runPlugIn` and is not**, corrected by
    [#181](https://github.com/aseeber/PyFiji/issues/181) while transcribing it: both
    `runPlugIn` overloads (`IJ.java:198`, `:203`) take `arg` already separated, so neither
    contains the comparison — and the `IJ.java:214` this function used to cite for the
    substring is `c.newInstance()`. `executer.split_entry` is the real one, and this delegates
    to it.

    Returning `None` for a non-`plugin:` entry is what lets a caller ask *"is this row a
    plugin's?"* of the one table that knows.
    """
    if not text.startswith(ENTRY_PREFIX):
        return None
    directory, sep, target = text[len(ENTRY_PREFIX):].partition("/")
    if not sep:
        return None
    # `executer.split_entry` is the split, and it stopped being three lines here when
    # [#181](https://github.com/aseeber/PyFiji/issues/181) gave the registry a row whose
    # argument is only in its entry. It carries the `arg_start > 0` note with it — ij1's own
    # comparison, the third line in this family that cannot decide an answer, transcribed as
    # ij1 spells it rather than asserted (`CONTEXT.md`'s thirty-ninth caution; see
    # `install`'s docstring for the other two).
    target, argument = executer.split_entry(target)
    return directory, target, argument


def discover(menus) -> list[tuple[str, str]]:
    """`(directory name, declaration text)` per plugin, in the listing's sorted order.

    **Exactly one level down**, which is where `check_subdirectory` already walks
    (`menus.py:2334`) and where handing `get_submenu_name` the declaration's path yields
    the directory's own name. Two levels down is invisible because
    `install_subdirector_macros` is macros-only, so ij1's walk never classifies anything
    else at that depth.

    Two things are reported rather than ignored, and the reason is §4: *discovery reads
    bytes and never executes*, which forces every other failure onto the click. These two
    produce **no row at all**, so there is nothing to click and silence would make them
    invisible.

      * a `pyfiji.config` in `plugins/` itself — §1's *one declaration per plugin, inside
        the plugin*, never one shared file per install, *"that is the thing
        config-inside-the-jar exists to prevent"*;
      * a directory whose name holds a `.` — see the module docstring.

    Reads bytes and nothing more. A declaration that cannot be read at all is skipped the
    way `get_configuration_file` skips a broken jar: reported and stepped over, never
    raised, because one bad plugin must not cost the menu bar.
    """
    path = menus.plugins_path()
    if path is None or not os.path.isdir(path):                  # ADR 0017 §4
        return []
    try:
        listing = sorted(os.listdir(path))
    except OSError:
        return []
    found = []
    for name in listing:
        if name == CONFIG_NAME:
            IJ.log(f"<<PyFiji: {CONFIG_NAME} directly in plugins/ declares nothing — "
                   f"one declaration per plugin, inside the plugin's own directory>>")
            continue
        directory = os.path.join(path, name)
        if not os.path.isdir(directory):
            continue
        config = os.path.join(directory, CONFIG_NAME)
        if not os.path.isfile(config):
            continue
        if "." in name:
            IJ.log(f"<<PyFiji: the plugin directory {name!r} has a '.' in its name, which "
                   f"Python reads as a package boundary, so its modules cannot be "
                   f"imported. Rename it and its rows appear.>>")
            continue
        try:
            with open(config, encoding="utf-8", errors="replace") as f:
                found.append((name, f.read()))
        except OSError as exc:
            IJ.log(f"<<PyFiji: {name}/{CONFIG_NAME}: {exc}>>")
    return found


def install(menus) -> int:
    """Read every declaration, put its rows on the tree, register its commands.

    Returns how many rows landed, for the caller's count — the same shape
    `fiji_bridge.install` and `fiji_hooks.add_menu_items` have.

    **The line filter is `installJarPlugins`' own** (`Menus.java:749`):
    `s.length()>=3 && !s.startsWith("#")`. It is not a blank-line test — it drops a bare
    `#` and any two-character line, and the shortest line that can mean anything is `"-"`,
    which is exactly three. Kept because §3's promise is the whole format, comments
    included: 86 of this install's 94 `plugins.config` files carry a `#` block and 43 a
    copyright line, which is where ADR 0020's #98 addendum sends a plugin's provenance.

    **The `>= 3` half is unfalsifiable and the `#` half is not**, which a mutation pass
    confirmed on this copy after `test_menus.py` had already found it on ij1's: a line that
    produces a row needs a quote *and* a comma, so the shortest one is `"",` at three
    characters and the floor can never decide an answer. It is transcribed as ij1 spells it
    and named redundant rather than asserted (`CONTEXT.md`'s thirty-ninth caution), beside
    `install_jar_plugin`'s third `addSorted = false` and `auto_generate_config_file`'s
    `indexOf("_")>0`. The comment half **is** falsifiable — by a commented-out row, which is
    how an author disables one — and `tests/test_plugins.py` uses exactly that input.

    **The package is rebuilt first**, so a rebuilt menu bar re-reads the install rather
    than serving the previous one's modules. The import is per-click anyway, so the cost
    of dropping them is one re-import.
    """
    _reset_package(menus.plugins_path())
    added = 0
    for directory, text in discover(menus):
        for line in text.split("\n"):
            line = line.rstrip("\r")                             # readLine drops \r\n
            if len(line) >= 3 and not line.startswith("#"):      # :749
                added += _install_row(menus, directory, line)
    return added


def _install_row(menus, directory, s) -> int:
    """One declaration line. Returns 1 if a row landed, 0 otherwise.

    The three arms are `Menus.installJarPlugin`'s (`:768-792`), with the **declaration's**
    path standing where the jar's does — config-inside-the-artifact is what the two have
    in common, and it is what makes the middle arm name the directory.
    """
    s = s.strip()                                                # :767
    if s.startswith("Plugins>"):                                 # :768
        first_comma = s.find(",")                                # :769
        if first_comma == -1 or first_comma <= 8:                # :770
            menu = None                                          # :771
        else:
            menu = menus.get_plugins_submenu(s[8:first_comma])   # :773-774
    elif s.startswith('"') or s.startswith("Plugins"):           # :776
        name = menus.get_submenu_name(_config_path(menus, directory))    # :777
        # `:778-781` — **`None` needs a plugin directory literally called `plugins`**,
        # because `getSubmenuName`'s `equals("plugins")` guard is the only arm a
        # declaration one level down can reach it by. Absurd and reachable, which is why
        # it is written rather than argued away; the row lands in the `Plugins` menu, as
        # ij1's does.
        menu = menus.get_plugins_submenu(name) if name is not None \
            else menus.find_menu("Plugins")
    else:
        first_quote = s.find('"')                                # :784
        name = s if first_quote < 0 else s[:first_quote].strip()  # :785
        comma = name.find(",")                                   # :786
        if comma >= 0:
            name = name[:comma]                                  # :787-788
        if name.startswith("Help>About"):                        # :789
            name = "Help>About Plugins"                          # :790
        menu = menus.get_menu(name)                              # :791
    first_quote = s.find('"')                                    # :793
    if first_quote == -1:
        return 0                                                 # :794-795
    s = s[first_quote:]                                          # :796, remove the menu
    if menu is None:                                             # :797
        return 0
    item = menus.parse_plugin_item(s)
    if item is None:
        return 0
    label, token, shift, target = item
    if label == "-":
        menus.add_separator(menu)                                # add_plugin_item's :518
        return 0
    if label in menus.get_commands():
        # **First writer wins**, which is `installJarPlugin`'s `duplicateCommand` answer —
        # the first claimant keeps the entry — reached from outside the way
        # `IJ1Helper.addCommand`'s `containsKey` guard is. Because this arm runs last,
        # every host row wins and a plugin cannot shadow `File ▸ Open...`. One log line,
        # because unlike ij1's case there is a third-party author to tell and §4 means
        # this is the only moment PyFiji can tell them.
        IJ.log(f"<<PyFiji: {directory}/{CONFIG_NAME} declares {label!r}, which is already "
               f"a command — the first claimant keeps it, so this row is not added>>")
        return 0
    menus.add_plugin_separator_if_needed(menu)                   # :798
    text = entry(directory, target)
    menus.add_plug_in_item(menu, label, text, menus.decoded_code(token), shift)
    _directory, target, argument = parse_entry(text)
    executer.register(label, Declared(directory, target), argument)
    return 1


def _config_path(menus, directory) -> str:
    return os.path.join(menus.plugins_path(), directory, CONFIG_NAME)


# ---------------------------------------------------------------------------
# the click
# ---------------------------------------------------------------------------

class Declared:
    """The factory `executer.COMMANDS` holds for a declared row — **the import, deferred
    to the click**, which is ADR 0020 §4.

    An *instance* rather than a class, because `executer.register` takes a zero-argument
    callable and the two halves of the declaration have to ride somewhere. That costs one
    line and buys the thing that matters: `__call__` returns the plugin's **own** class
    instance, so `executer.is_filter` sees the real object and a plugin may supply a
    `PlugInFilter` for free — duck-typed on `setup`, exactly as a built row is.

    `__name__` is declared explicitly because `command_survey.is_built` reads
    `factory.__name__` and an instance does not inherit its class's: `__name__` lives on
    the metaclass, so `Declared().__name__` would be an `AttributeError` without this
    line. A declared row is **built** — it runs — which is what §5 means by the first
    entry shape that does.

    `is_built` also reads `factory.__module__` since
    [#141](https://github.com/aseeber/PyFiji/issues/141), to ask the owning module's
    `BUILT_LABELS`. An instance *does* inherit that one, and it names the plugin's own module,
    which declares no `MENU_ROWS` — so the lookup falls through to **built**, which is right and
    is the arm this line's `__name__` was already relying on. A third-party plugin declaring one
    label per entry has no arms to distinguish; if the contract ever grows a multi-label entry
    shape, this is where the per-arm question arrives.
    """

    __name__ = "Declared"

    def __init__(self, directory, target):
        self.directory = directory
        self.target = target

    def __call__(self):
        """The import, and the one sentence ADR 0020 says the mechanism owes.

        Only the **lookup** is caught. A module that will not be found and an attribute
        that is not there are one situation to a reader — the declaration names something
        that is not present — so they get one sentence. A module that raises while
        *executing*, or a constructor that does, is the plugin's own bug and belongs in
        ij1's `catch (Throwable)` recovery, which `Executer.run` reaches.
        """
        try:
            target = _load(self.directory, self.target)
        except _Absent as exc:
            return _Missing(self.target, exc.__cause__)
        return target()

    def __repr__(self):                                          # pragma: no cover
        return f"Declared({self.directory!r}, {self.target!r})"


class _Absent(Exception):
    """The lookup failed — raised by `_load`, caught one frame up, never seen elsewhere."""


class _Missing:
    """What a declared row runs when its target is not there: **ij1's sentence, not a
    refusal class.**

    ADR 0018 §3 diverged from `Plugin or class not found` because *"in ij1 it means a jar
    is absent … PyFiji's is a **ruling** — permanent"*. A declared module that will not
    import is an **accident** a reader should go and fix, so that reasoning does not apply
    and this is not `NotTranscribed`. ADR 0020's third Consequence: *"A broken plugin gets
    ij1's sentence, not PyFiji's. … Its home is the plugin arm."*

    `IJ.error` with one argument, as `IJ.runUserPlugIn` calls it (`IJ.java:248-252`), so
    no title and therefore no macro abort. **ij1's underscore gate is not transcribed** —
    it reports only `if (className.contains("_"))` — for ADR 0018 §3's reason, which is
    that a row enabled, clickable and completely silent is worse than a row that is not
    there.
    """

    def __init__(self, target, cause):
        self.target = target
        self.cause = cause

    def run(self, arg):
        IJ.error(f'Plugin or class not found: "{self.target}"\n \n{self.cause}')


def _load(directory, target):
    """Import the declared target. Raises `_Absent` when it is not there.

    **The last dot splits module from attribute** — documented rather than guessed at, and
    the reason a target with no dot at all is looked for on the plugin package itself.
    ij1's `Class.forName` has the same shape and the same limit; a nested class needs the
    same spelling gymnastics there.

    **`ModuleNotFoundError` is only ours when it names the module we asked for.** A plugin
    whose own `import numpy` fails raises the same class, and reporting *that* as
    `Plugin or class not found` would send a reader looking for the wrong thing — which is
    the exact defect ADR 0018 §3 refuses. `exc.name` is what tells them apart.
    """
    module_path, _, attribute = target.rpartition(".")
    name = f"{PACKAGE}.{directory}"
    if module_path:
        name += f".{module_path}"
    try:
        module = importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name == name or (exc.name and name.startswith(exc.name + ".")):
            raise _Absent(target) from exc
        raise
    try:
        return getattr(module, attribute)
    except AttributeError as exc:
        raise _Absent(target) from exc


def _reset_package(plugins_path) -> None:
    """(Re)create the synthetic parent, dropping every module a previous install left.

    A rebuilt menu bar — `Refresh Menus`, or a test moving `--ijpath` — means a fresh read
    of the install, so serving the previous one's code under the new one's row would be a
    stale answer nobody asked for. Dropping the keys costs one re-import on the next
    click, because §4 imports there anyway.
    """
    for key in [k for k in sys.modules if k == PACKAGE or k.startswith(PACKAGE + ".")]:
        del sys.modules[key]
    module = types.ModuleType(PACKAGE)
    module.__package__ = PACKAGE
    module.__path__ = [plugins_path] if plugins_path else []
    sys.modules[PACKAGE] = module
    cast(Any, sys.modules["pyfiji"])._plugins = module
