"""The three Fiji-side mechanisms that add rows after `Menus.addMenuBar` has finished.

[The seven rows that are neither ij1's nor the bridge's, five of them from a plugins.config
in jars/](https://github.com/aseeber/PyFiji/issues/76).

WHAT THESE TESTS ARE FOR, AND WHY THE FIRST TIER CAN CARRY MOST OF IT
=====================================================================
Unlike [#71](https://github.com/aseeber/PyFiji/issues/71)'s table, nothing here is an
inventory: all three mechanisms are **derivations**, read off the bytecode of
`jars/imagej-legacy-1.2.0.jar` and `jars/fiji-2.14.0.jar` and off `ij/Menus.java`. So the
grammar, the gate and the insertion rule can each be exercised against a jar this test
writes, at ADR 0017's first tier, with no install anywhere.

What needs the install is only *which rows come out* — and that is
`tests/test_menus.py`'s section 9, beside the rest of the tree's install-tier assertions,
so a reader looking for "does PyFiji show Fiji's rows" finds one place rather than two.
"""
from __future__ import annotations

import os
import pathlib
import zipfile

import pytest

from pyfiji import fiji_hooks
from pyfiji.ij1 import executer, menus, prefs


# --------------------------------------------------------------- 1. the class-path scan


def _found(*classes):
    """A `ClassPath` that reports `classes` present and no configs at all.

    The three mechanisms take the class path as an argument rather than scanning per call,
    because Fiji asks one class loader — see `fiji_hooks.add_menu_items`. So a test that is
    about the *insert* rather than about the gate says so by handing over the gate's answer.
    """
    return fiji_hooks.ClassPath([], set(classes))


def jar(path, entries):
    """A jar with `entries` — `{name: text}` — and nothing else in it."""
    with zipfile.ZipFile(path, "w") as z:
        for name, text in entries.items():
            z.writestr(name, text)
    return str(path)


def test_the_scan_finds_a_root_config_and_ignores_one_a_directory_deep(tmp_path):
    """`ClassLoader.getResources("plugins.config")` is not `Menus`' `endsWith` test.

    `Menus.getConfigurationFile` takes an entry at **any** depth (`:939`, `endsWith`), so
    `foo/plugins.config` is a config to ij1. The class loader answers for the resource
    *name*, so only an entry at the jar's root is one to Fiji's bridge. Two readers, two
    rules, over the same jars — which is `CONTEXT.md`'s forty-third caution again.
    """
    root = tmp_path / "jars"
    root.mkdir()
    jar(root / "at_root.jar", {"plugins.config": 'Plugins, "A", a.A\n'})
    jar(root / "one_deep.jar", {"nested/plugins.config": 'Plugins, "B", b.B\n'})
    found = fiji_hooks.class_path(str(tmp_path))
    assert [os.path.basename(p) for p in found.config_jars] == ["at_root.jar"]


def test_the_scan_reports_a_marker_class_and_walks_both_roots(tmp_path):
    """The gate each mechanism asks: is the class that runs it on the class path?

    One pass answers both questions, because opening a jar to read its central directory
    is the whole cost — see `fiji_hooks.class_path` on the 800 ms this avoids.
    """
    (tmp_path / "jars").mkdir()
    (tmp_path / "plugins").mkdir()
    jar(tmp_path / "jars" / "hooks.jar",
        {"net/imagej/legacy/DefaultLegacyHooks.class": "not really a class"})
    jar(tmp_path / "plugins" / "fiji_plugins.jar",
        {"fiji/util/Recent_Commands.class": "nor this"})
    found = fiji_hooks.class_path(str(tmp_path))
    assert found.has("net/imagej/legacy/DefaultLegacyHooks.class")
    assert found.has("fiji/util/Recent_Commands.class")
    assert not found.has("sc/fiji/compat/MenuRefresher.class")


def test_the_scan_of_an_install_with_neither_root_finds_nothing(tmp_path):
    """ADR 0017 §4: a row an install does not supply is absent, not an error."""
    found = fiji_hooks.class_path(str(tmp_path))
    assert found.config_jars == [] and not found.has("anything/at/all.class")
    assert fiji_hooks.class_path(None).config_jars == []


# ------------------------------------------------------- 2. the config line's own grammar


@pytest.mark.parametrize("line, want", [
    # The three shapes the install's two extra configs use.
    ('Plugins>Tracking, "TrackMate", fiji.plugin.trackmate.TrackMateRunner',
     ("Plugins>Tracking", "TrackMate", "fiji.plugin.trackmate.TrackMateRunner")),
    ('File>Import, "N5", org.janelia.saalfeldlab.n5.ij.N5Importer',
     ("File>Import", "N5", "org.janelia.saalfeldlab.n5.ij.N5Importer")),
    # `(\(.*\))?` is why an argument survives, and `.` matching a space is why an argument
    # *with* a space does too — the group backtracks where `[^\s]*` cannot.
    ('File>Open Samples, "Tracks for TrackMate (807K)", ij.plugin.URLOpener("http://x/y.tif")',
     ("File>Open Samples", "Tracks for TrackMate (807K)",
      'ij.plugin.URLOpener("http://x/y.tif")')),
    ('Plugins, "Spaced", a.B("two words")', ("Plugins", "Spaced", 'a.B("two words")')),
    # `matches()` and not `find()`: the whole line has to be consumed, and only `\s*` is
    # allowed after the class.
    ('Plugins, "Trailing", a.B   ', ("Plugins", "Trailing", "a.B")),
])
def test_the_bridges_regex_takes_the_lines_ij1_would(line, want):
    m = fiji_hooks.CONFIG_LINE.fullmatch(line)
    assert m is not None and (m.group(1), m.group(2), m.group(3)) == want


@pytest.mark.parametrize("line", [
    "",                                     # no comma
    'Plugins>Image5D, "-"',                 # a separator: no third field, so no match
    "# a comment reaches the regex only if the caller forgets to skip it",
    'Plugins, "Unclosed, a.B',              # the label's second quote is missing
    'Plugins, "Junk", a.B and then words',  # `matches()` refuses the tail
])
def test_the_bridges_regex_refuses_a_line_that_is_not_three_fields(line):
    assert fiji_hooks.CONFIG_LINE.fullmatch(line) is None


# ------------------------------------------------------------ 3. `IJ1Helper.addCommand`


@pytest.fixture
def tree():
    """A built menu tree with no install behind it — ADR 0017's vendored floor."""
    prefs.reset()
    prefs.load()
    menus.reset_menu_bar()
    menus.add_menu_bar()
    return menus


#: #75's synthetic install, every byte written by `tools/ij_fixture.py`. It has a
#: `plugins/` and **no `jars/`**, which is the shape that exercises `class_path` finding one
#: root and not the other.
FIXTURE = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder" / "ij-fixture"


@pytest.fixture
def fixture_tree():
    """A tree built against the fixture install — ADR 0017's middle tier.

    Needed wherever the assertion is about a `Plugins` menu that *has* a separator: ij1
    adds one with the first user plugin, so the vendored floor has none and the fixture's
    three jars are the cheapest way to reach the state every real install is in.
    """
    prefs.reset()
    prefs.set_home_dir(str(FIXTURE))
    prefs.load()
    menus.reset_menu_bar()
    menus.setup_plugins_and_macros_paths()
    menus.add_menu_bar()
    return menus


def test_add_command_appends_a_row_and_registers_its_class(tree):
    """`IJ1Helper.addCommand`: `getCommands().put`, `nPlugins++`, `addItem(menu, label, 0, false)`.

    Appended with **no accelerator**, which is why none of these five rows contributes to
    `Menus.getShortcuts()` — the third argument is a literal `0`.
    """
    before = tree.plugin_count()
    assert fiji_hooks.add_command(tree, "File>Import", "Zebra", "z.Zebra") is True
    added = tree.find_menu("File > Import").items[-1]
    assert added.label == "Zebra" and added.shortcut == 0
    assert tree.get_commands()["Zebra"] == "z.Zebra"
    assert tree.plugin_count() == before + 1


def test_add_command_skips_a_label_ij1_already_has(tree):
    """`if (getCommands().containsKey(label)) return;` — the line that makes the sweep
    over all 96 of the install's root configs add exactly the 5 rows ij1 did not.

    Without it every `plugins.config` under `plugins/` would put its rows on the bar a
    second time, and `tools/command_survey.py --check` would report 383 invented rows.
    """
    before = len(tree.menu_rows("File > Import"))
    assert fiji_hooks.add_command(tree, "File>Import", "Raw...", "somebody.Else") is False
    assert len(tree.menu_rows("File > Import")) == before
    assert tree.get_commands()["Raw..."] == "ij.plugin.Raw"


def test_add_command_creates_a_submenu_the_install_has_not_got(tree):
    """`Menus.getMenu(menuPath)` **creates**, so a config naming a menu nothing else
    declares brings it into being — which is how `Plugins ▸ Tracking` would appear on an
    install with TrackMate in `jars/` and no tracking plugins in `plugins/`."""
    assert tree.find_menu("Plugins > Nowhere") is None
    assert fiji_hooks.add_command(tree, "Plugins>Nowhere", "Only Row", "n.One") is True
    assert [i.label for i in tree.find_menu("Plugins > Nowhere").items] == ["Only Row"]


# --------------------------------------------------- 3b. the sweep over a whole install


def with_extra_jar(tmp_path, config, gate=True):
    """A `ClassPath` naming a synthetic `jars/` config plus the fixture's own two."""
    fake = tmp_path / "jars"
    fake.mkdir()
    entries = {"plugins.config": config}
    if gate:
        entries[fiji_hooks.LEGACY_HOOKS_CLASS] = ""
    jar(fake / "extra.jar", entries)
    extra = fiji_hooks.class_path(str(fake.parent))
    return fiji_hooks.ClassPath(
        extra.config_jars + fiji_hooks.class_path(str(FIXTURE)).config_jars,
        {fiji_hooks.LEGACY_HOOKS_CLASS} if gate else set())


def test_the_sweep_adds_a_jars_row_and_re_adds_the_plugins_rows_it_can_read(
        fixture_tree, tmp_path):
    """TIER 2, and **the shape of the real finding**: a config in `jars/` lands a row, and
    a config in `plugins/` lands one only where ij1 read its line *differently*.

    Both halves matter. The `containsKey` skip is what makes the mechanism self-checking
    rather than a hand-picked jar list — on the team's install the 94 `plugins/` configs
    contribute **nothing**, because ij1 has claimed every label they declare. The fixture
    is deliberately harder: `Fixture_Alpha`'s second line carries a **bracket
    accelerator**, `Alpha Two[Q]`, which `parse_plugin_item` strips and `CONFIG_LINE` does
    not — so the two readers disagree about the label and Fiji's bridge adds a *second*
    row, drawn literally as `Alpha Two[Q]`.

    That is Fiji's behaviour and not a bug to fix here: `IJ1Helper.addCommand` is handed
    `m.group(2)` verbatim. The reason nobody sees it is that **no line in the install's 96
    configs carries a bracket** (`docs/wayfinder/jar-plugins.md`), so the collision is
    latent everywhere except in a fixture built to exercise the bracket.
    """
    found = with_extra_jar(tmp_path, 'File>Import, "Zebra", z.Zebra\n'
                                     '# a comment\n'
                                     'File>Import, "Beta Import...", somebody.Else\n')
    added = fiji_hooks.add_menu_items(fixture_tree, found)
    assert added == 2                       # `Zebra`, and Alpha's bracket row
    imports = fixture_tree.menu_rows("File > Import")
    assert imports[-1] == "Zebra" and imports.count("Beta Import...") == 1
    assert fixture_tree.menu_rows("Plugins > Fixture Alpha") == [
        "Alpha One", "Alpha Two", "-", "Alpha Three", "Alpha Two[Q]"]


def test_the_sweep_cannot_read_a_pathless_line_at_all(fixture_tree, tmp_path):
    """`"Label", class` — `installJarPlugin`'s middle arm, the only one that sorts — has no
    menu path, and `CONFIG_LINE`'s first group is `[^,]*` before a comma *then* a quote. So
    the bridge never matches it and those rows are ij1's alone.

    `Fixture_Beta`'s `"Beta Loose", fixture.beta.Loose` is that shape, and it is on the bar
    once. Four of the install's 397 lines take the same arm.
    """
    assert fixture_tree.menu_rows("Plugins").count("Beta Loose") == 1
    fiji_hooks.add_menu_items(fixture_tree, with_extra_jar(tmp_path, "# nothing\n"))
    assert fixture_tree.menu_rows("Plugins").count("Beta Loose") == 1


def test_the_sweep_does_nothing_without_imagej_legacy_on_the_path(fixture_tree, tmp_path):
    """The gate, and it is imagej-legacy's own presence rather than *"is there an
    install"*: the sweep is `DefaultLegacyHooks.addMenuItem`'s, so an install with no
    bridge adds no rows. ADR 0017 §4."""
    found = with_extra_jar(tmp_path, 'File>Import, "Zebra", z.Zebra\n', gate=False)
    before = fixture_tree.menu_rows("File > Import")
    assert fiji_hooks.add_menu_items(fixture_tree, found) == 0
    assert fixture_tree.menu_rows("File > Import") == before


# ------------------------------------------------- 4. `MenuRefresher.overrideCommands`


def test_install_plug_in_lands_before_the_plugins_menus_first_separator(fixture_tree):
    """`for (i…) if (getItem(i).getLabel().equals("-")) { insert("Install PlugIn...", i); break; }`

    A **search**, not an index, which is why the row is at 6 on the team's install and
    wherever the separator happens to be here: ij1 puts one in front of the first user
    plugin (`addPluginSeparatorIfNeeded`), so everything an install adds sits below it and
    the position holds without being pinned.

    TIER 2 — the fixture install, because a bare checkout has **no separator in `Plugins`
    at all**; see the test below.
    """
    labels = [i.label for i in fixture_tree.find_menu("Plugins").items]
    assert "Install PlugIn..." not in labels
    first_separator = labels.index("-")
    fiji_hooks.override_commands(fixture_tree)
    after = [i.label for i in fixture_tree.find_menu("Plugins").items]
    assert after[first_separator] == "Install PlugIn..."
    assert after[first_separator + 1] == "-"
    assert fixture_tree.get_commands()["Install PlugIn..."] \
        == "sc.fiji.compat.PlugInInstaller"


def test_with_no_separator_in_plugins_the_row_is_registered_and_not_drawn(tree):
    """**The loop's `break` is inside the `if`**, so a `Plugins` menu with no separator
    leaves the command in the table and no row on screen.

    That state is reachable: `addPluginSeparatorIfNeeded` adds the separator with the
    *first* user plugin, so a bare checkout has none. It cannot happen in production —
    `run` is gated on `MenuRefresher` being in the install, and an install has plugins —
    but it is what the transcription does and asserting it is cheaper than arguing that it
    is unreachable.
    """
    assert "-" not in tree.menu_rows("Plugins")
    fiji_hooks.override_commands(tree)
    assert "Install PlugIn..." not in tree.menu_rows("Plugins")
    assert tree.get_commands()["Install PlugIn..."] == "sc.fiji.compat.PlugInInstaller"


def test_override_commands_retargets_the_two_rows_ij1_already_drew(tree):
    """The other half of `overrideCommands`, and it is **measured in the inventory**:
    `IJ_Props.txt` declares `Compile and Run...,ij.plugin.Compiler` and
    `Memory & Threads...,ij.plugin.Memory`, and the running instance's command table holds
    `sc.fiji.compat.Compile_and_Run` and `sc.fiji.compat.Memory` instead.

    Nobody had connected the two until #76; the rows were never in doubt, only what a
    click on them reaches. Porting the row insert without these two `put`s would be half a
    method.
    """
    assert tree.get_commands()["Compile and Run..."] == "ij.plugin.Compiler"
    assert tree.get_commands()["Memory & Threads..."] == "ij.plugin.Memory"
    fiji_hooks.override_commands(tree)
    assert tree.get_commands()["Compile and Run..."] == "sc.fiji.compat.Compile_and_Run"
    assert tree.get_commands()["Memory & Threads..."] == "sc.fiji.compat.Memory"


def test_the_registry_follows_the_two_retargeted_rows_and_not_only_the_tree(tree):
    """The other other half, and it was missing until
    [#151](https://github.com/aseeber/PyFiji/issues/151): `overrideCommands` wrote the
    **table** and PyFiji's registry went on answering both rows in **ij1's** name.

    The test above asserts the two `put`s land. That is the tree, and ADR 0018's #76 addendum
    says of these rows that they *"changed a class rather than adding one"* — true of the tree
    and false of the registry, because `executer.register_menu_rows` had already refused all
    416 of ij1's vendored props entries at import and its guard was `label in COMMANDS` alone.
    So a click on `Plugins ▸ Compile and Run...` said *"ij1 answers this row with
    ij.plugin.Compiler"* about a row this install answers from `fiji-2.14.0.jar` — a promise
    of a ticket for a row map #140 delegates to the plugin arm.

    **`NotIj1` with the jar named is the right answer**, and it is the answer the namespace
    branch already gives: the entry no longer starts with `ij.`. Nothing was needed but for
    the guard to notice the entry had changed.

    At the vendored floor because both labels are ij1's own — the retarget is what needs an
    install, and `override_commands` is being called directly here, so the tier is ADR 0017's
    cheapest.
    """
    from pyfiji.ij1 import memory

    assert executer.COMMANDS["Compile and Run..."][0] is executer.NotBuilt
    assert executer.COMMANDS["Compile and Run..."][1].startswith("ij.plugin.")
    # Batch 11 (`B11-3`) built `ij.plugin.Memory` (`Memory & Threads...`), so `MENU_ROWS`
    # owns that label (absent from `DERIVED_FROM`) and protects it from re-derivation.
    assert executer.COMMANDS["Memory & Threads..."][0] is memory.Memory
    fiji_hooks.override_commands(tree)
    executer.register_menu_rows()
    factory, arg = executer.COMMANDS["Compile and Run..."]
    assert factory is executer.NotIj1
    assert arg[0] == "sc.fiji.compat.Compile_and_Run"
    assert executer.COMMANDS["Memory & Threads..."][0] is memory.Memory
    prefs.reset()


def test_override_commands_twice_leaves_one_row(fixture_tree):
    """`if (!commands.containsKey("Install PlugIn..."))` guards the insert, so Fiji
    calling `runAfterRefreshMenus` again — which `Plugins ▸ Utilities ▸ Refresh Menus`
    does — does not stack rows up."""
    fiji_hooks.override_commands(fixture_tree)
    fiji_hooks.override_commands(fixture_tree)
    labels = [i.label for i in fixture_tree.find_menu("Plugins").items]
    assert labels.count("Install PlugIn...") == 1


# ----------------------------------------------------------- 5. `Menus.installPlugin`


def test_install_recent_commands_appends_the_row_with_ctrl_9(tree):
    """`Recent_Commands.run("install")` is
    `Menus.installPlugin("fiji.util.Recent_Commands", 'h', "*recent commands", "9", ij)`,
    and `installPlugin` is ij1's own — so the accelerator, the `+200` shift encoding and
    the `pluginsPrefs` line all come from `Menus.java:1479-1526`.

    **The `plugin03` line in the team's `IJ_Prefs.txt` is this call's own record**, written
    back by `Menus.savePlugins` after some earlier launch — not the reason the row exists.
    That is why the row is on a fresh install too, and why `installPlugins` reading
    `plugin03` cannot produce it: `fiji.util.Recent_Commands` is not an `ij.` class and is
    in a jar rather than a loose `.class`, so `:621`'s `found` is false either way.
    """
    fiji_hooks.install_recent_commands(tree, _found(fiji_hooks.RECENT_COMMANDS_CLASS))
    row = tree.find_menu("Plugins > Shortcuts").items[-1]
    assert row.label == "*recent commands"
    assert row.shortcut == 57 and row.shift is False
    assert tree.shortcuts()[57] == "*recent commands"
    assert tree.get_commands()["*recent commands"] == "fiji.util.Recent_Commands"


def test_install_plugin_refuses_a_command_already_in_the_table(tree):
    """`if (commandInUse(command)) return COMMAND_IN_USE;` — `Menus.java:1482`."""
    assert menus.install_plugin("a.B", menus.SHORTCUTS_MENU, "List Commands", "", None) \
        == menus.COMMAND_IN_USE


def test_install_plugin_refuses_a_shortcut_that_is_neither_one_char_nor_a_function_key(tree):
    """`validShortcut` (`:1550-1560`): empty, one character, or `F` plus one or two
    digits. Everything else is `INVALID_SHORTCUT` — and the *name* is checked before the
    code, so `"zz"` never reaches `convertShortcutToCode`."""
    assert menus.install_plugin("a.B", menus.SHORTCUTS_MENU, "Zebra", "zz", None) \
        == menus.INVALID_SHORTCUT
    assert menus.install_plugin("a.B", menus.SHORTCUTS_MENU, "Zebra", "F13", None) \
        == menus.NORMAL_RETURN


def test_install_plugin_refuses_a_shortcut_another_row_holds(tree):
    """`if (shortcutInUse(shortcut)) return SHORTCUT_IN_USE;` — and `Plugins ▸ Shortcuts`
    on a bare checkout already holds three `*` rows out of `IJ_Props.txt`, so there is a
    key in use without any install."""
    taken = sorted(tree.shortcuts())[0]
    assert menus.install_plugin("a.B", menus.SHORTCUTS_MENU, "Zebra",
                                chr(taken).lower(), None) == menus.SHORTCUT_IN_USE


def test_install_plugin_spells_a_function_key_into_the_label(tree):
    """`command += " [F"+(code-VK_F1+1)+"]"` (`:1507`) — the label ij1 draws for a function
    key carries the key, and the plain-letter arm does not. No row on Fiji's bar takes this
    arm, so it is transcribed and exercised here rather than measured."""
    assert menus.install_plugin("a.B", menus.SHORTCUTS_MENU, "Zebra", "F5", None) \
        == menus.NORMAL_RETURN
    row = tree.find_menu("Plugins > Shortcuts").items[-1]
    assert row.label == "Zebra [F5]" and row.shortcut == 0


# ---------------------------------------------- 6. What the mutation pass found missing
#
# Ten mutants survived the sections above. Two could not change an answer — the
# `bytes.find` pre-test is a pure optimisation, and #74's rule is that a no-op mutation is
# not a survivor. The other eight were gaps, and these are the tests that close them. Each
# names the mutant it kills, because a test whose reason is *"a mutant lived"* is unreadable
# a year later without it.


def test_the_scan_skips_a_file_that_is_not_a_zip_at_all(tmp_path):
    """A `.jar` that is not a zip has no End Of Central Directory signature, so the search
    returns nothing and the file is skipped — **without reaching the `OSError` arm**, which
    is the test below.

    Not a hypothetical: `plugins/` is a folder users drop files into, and ij1 takes the same
    position at `Menus.java:944-946`, logging a broken jar and carrying on.
    """
    root = tmp_path / "plugins"
    root.mkdir()
    (root / "not-a-zip.jar").write_bytes(b"this is not a zip file at all")
    jar(root / "real.jar", {"plugins.config": 'Plugins, "A", a.A\n'})
    found = fiji_hooks.class_path(str(tmp_path))
    assert [os.path.basename(p) for p in found.config_jars] == ["real.jar"]


def test_the_scan_skips_a_jar_it_cannot_open(tmp_path, monkeypatch):
    """MUTANT: `except OSError: return None` → `raise`. Survived twice.

    The first attempt at this used a file that was not a zip, which the test above shows
    takes a *different* arm — no signature, so no exception. Reaching the `OSError` arm needs
    the **open** to fail, and there is no portable way to arrange that on this platform: a
    directory named `x.jar` never appears in `os.walk`'s file list, and Windows ACLs are not
    something a test should be editing.

    So the failure is injected at the boundary rather than staged in the filesystem. That is
    the honest form here: the claim is *"a jar this process cannot read is skipped, not
    raised"*, and what makes it true is the `except`, not the reason for the failure.
    """
    root = tmp_path / "plugins"
    root.mkdir()
    jar(root / "locked.jar", {"plugins.config": 'Plugins, "A", a.A\n'})
    jar(root / "readable.jar", {"plugins.config": 'Plugins, "B", b.B\n'})
    real_open = open

    def refuse(path, *args, **kwargs):
        if str(path).endswith("locked.jar"):
            raise OSError(13, "denied")
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr("builtins.open", refuse)
    found = fiji_hooks.class_path(str(tmp_path))
    assert [os.path.basename(p) for p in found.config_jars] == ["readable.jar"]


def test_the_label_group_stops_at_the_first_closing_quote():
    """MUTANT: `"([^"]*)"` → `"(.*)"`. Survived.

    Greedy `.*` gives the same answer on every line with one quoted field, because the
    following `",` forces it to back off. It differs the moment a line has **two** quoted
    fields, where `.*` swallows the first closing quote and takes the label as
    `a", "b`. No line in the install has two, so the pass had nothing to fail on.
    """
    line = 'Plugins, "a", x.Y("b", "c")'
    m = fiji_hooks.CONFIG_LINE.fullmatch(line)
    assert m is not None and (m.group(2), m.group(3)) == ("a", 'x.Y("b", "c")')


def test_the_sweep_refuses_a_line_with_words_after_the_class(fixture_tree, tmp_path):
    """MUTANT: `CONFIG_LINE.fullmatch(line)` → `.match(line)`. Survived.

    Section 2 asserts the pattern refuses a trailing tail, but nothing drove such a line
    through `add_menu_items`, so the *caller's* choice of `matches()` over `find()` was
    untested. `Matcher.matches()` is what `DefaultLegacyHooks` uses, and it is the difference
    between ignoring a malformed line and installing a row from half of it.
    """
    found = with_extra_jar(tmp_path, 'File>Import, "Zebra", z.Zebra and then words\n')
    assert fiji_hooks.add_menu_items(fixture_tree, found) == 1  # Alpha's bracket row alone
    assert "Zebra" not in fixture_tree.menu_rows("File > Import")


def test_install_plugin_encodes_an_uppercase_shortcut_as_shift_plus_the_letter(tree):
    """MUTANTS: `265 <= key_code <= 290` → `266 <=`, and `key_code -= 200` → `-= 100`. Both
    survived.

    `convertShortcutToCode` returns **code + 200** for an uppercase letter
    (`Menus.java:1587`), and `installPlugin` unpacks it by subtracting 200 and setting the
    shift flag. Nothing exercised that arm: `installPlugin`'s only caller on any install is
    `*recent commands` with `"9"`, whose code is 57.

    `"Q"` is the only uppercase letter free on a bare tree — ij1's own props rows hold every
    other shifted code from 265 to 290 bar 281 — so `shortcut_in_use` decides the choice, not
    taste. And it is enough for both mutants: `266 <=` would leave code 281 unshifted, and
    `-= 100` would put 181 on the item.
    """
    assert menus.install_plugin("a.B", menus.SHORTCUTS_MENU, "Zebra", "Q", None) \
        == menus.NORMAL_RETURN
    row = tree.find_menu("Plugins > Shortcuts").items[-1]
    assert (row.label, row.shortcut, row.shift) == ("Zebra", 81, True)
    # **The two tables disagree by 200 on purpose.** `installPlugin` puts the *shifted* code
    # in `shortcuts` (`:1511`, before the subtraction) and the unshifted one in the item
    # (`:1518`), which is the same encoding `add_item` writes from the other direction.
    assert tree.shortcuts()[281] == "Zebra"

    # **And the range's lower bound, which `Q` cannot reach.** 265 is `"A"`, and on a bare
    # tree `Edit ▸ Selection ▸ Select None` already holds it — so `shortcut_in_use` refuses
    # the install and the boundary goes untested, which is how `266 <=` survived a first pass.
    # Freeing the key is the smallest way to reach the state an install where `Ctrl+Shift+A`
    # is unbound would be in, and the arithmetic is what is under test rather than the
    # collision.
    del tree.shortcuts()[265]
    assert menus.install_plugin("a.B", menus.SHORTCUTS_MENU, "Aardvark", "A", None) \
        == menus.NORMAL_RETURN
    row = tree.find_menu("Plugins > Shortcuts").items[-1]
    assert (row.label, row.shortcut, row.shift) == ("Aardvark", 65, True)


def test_install_plugin_spells_f1_into_the_label_too(tree):
    """MUTANT: `112 <= code <= 123` → `113 <=`. Survived.

    `F5` is 116 and sits well inside the range, so the test above could not see the bound
    move. `F1` is `VK_F1` itself — the lower one — and with `113 <=` it stops being a
    function key: the row would draw a `Ctrl+F1` accelerator and read `Zebra` instead of
    carrying the key in its label.
    """
    assert menus.install_plugin("a.B", menus.SHORTCUTS_MENU, "Zebra", "F1", None) \
        == menus.NORMAL_RETURN
    row = tree.find_menu("Plugins > Shortcuts").items[-1]
    assert (row.label, row.shortcut) == ("Zebra [F1]", 0)
    assert tree.shortcuts()[112] == "Zebra [F1]"


def test_install_plugin_with_an_empty_command_is_ij1s_uninstall_and_adds_nothing(tree):
    """MUTANT: `if command == "": return NORMAL_RETURN` → never taken. Survived.

    `installPlugin`'s javadoc says *"set to `""` to uninstall"*, and the body returns
    immediately without uninstalling anything — the actual removal is `uninstallPlugin`.
    So the arm is a no-op that has to stay a no-op: without it an empty label falls through
    and `menu.add` puts a **blank row** on `Plugins ▸ Shortcuts`.
    """
    before = tree.menu_rows("Plugins > Shortcuts")
    assert menus.install_plugin("a.B", menus.SHORTCUTS_MENU, "", "9", None) \
        == menus.NORMAL_RETURN
    assert tree.menu_rows("Plugins > Shortcuts") == before
    assert "" not in tree.get_commands()


@pytest.mark.parametrize("shortcut, valid", [
    ("", True), ("y", True), ("Y", True), ("F1", True), ("F12", True), ("F99", True),
    ("zz", False), ("F1234", False), ("Fabc", False), ("ctrl", False),
])
def test_valid_shortcut_wants_an_f_and_one_or_two_digits(shortcut, valid):
    """MUTANT: `startswith("F") and len(shortcut) in (2, 3)` → `startswith("F")`. Survived.

    The length half had no counterexample: section 5 used `"zz"`, which fails on the `F`, and
    `"F13"`, which passes both. `"F1234"` is what separates them.

    **`F99` is valid and installs no accelerator**, which is not a contradiction: this
    method checks the *spelling*, and `convertShortcutToCode` then returns 0 for anything
    past `F12`. ij1 validates the name and the code separately, and both are transcribed.
    """
    assert menus.valid_shortcut(shortcut) is valid


# ----------------------------------------------- 7. `SearchBarHacker`, and the key it takes
#
# [#109](https://github.com/aseeber/PyFiji/issues/109). The fourth Fiji-side mechanism, and
# the only one that *removes* something ij1 drew. Read off
# `jars/imagej-legacy-1.2.0.jar!net/imagej/legacy/search/SearchBarHacker.class` the same way
# #76 read the other three; `docs/wayfinder/fiji-vs-imagej1.md` §6 has the disassembly.
#
# Its two statements are **independent**, which is the finding these tests exist to pin:
# `nullShortcut` clears the row's `MenuShortcut` and never touches `Menus.getShortcuts()`,
# and the raw `getShortcuts().put(76, "Focus Search Bar")` overwrites ij1's entry without
# consulting the row. The table comes out right because both name key 76, not because
# anything maintains it.


def test_null_shortcut_clears_the_accelerator_and_keeps_the_row_where_it_was(tree):
    """`nullShortcut`'s three statements: `remove(i)`, `deleteShortcut()`, `insert(item, i)`.

    The remove/insert pair is AWT's requirement, not a reorder — the index is the same `i`
    both times, so the row's **place** is the thing being preserved. Asserted as the whole
    row list rather than an index, because that is what a reader of the ticket wants to see.
    """
    before = tree.menu_rows("Plugins > Utilities")
    row = next(i for i in tree.find_menu("Plugins > Utilities").items
               if i.label == "Find Commands...")
    assert row.shortcut == menus.shortcut_code("l"), "ij1 gave it a plain Ctrl+L"

    fiji_hooks.null_shortcut(tree, *fiji_hooks.NULLED_SHORTCUT)

    assert tree.menu_rows("Plugins > Utilities") == before
    assert row.shortcut == 0 and row.shift is False
    assert tree.find_menu("Plugins > Utilities").items[before.index(row.label)] is row


def test_the_table_entry_is_overwritten_and_not_maintained(tree):
    """The two statements are independent, and this is the observable that says so.

    `deleteShortcut()` leaves `getShortcuts()` still naming `Find Commands...` for key 76;
    only the explicit `put` changes it. So Fiji's table is 57 entries because one value was
    **replaced**, not because a row was added — and had Fiji nulled some *other* row's
    accelerator, its table would carry a stale label for a row that draws nothing.
    """
    fiji_hooks.null_shortcut(tree, *fiji_hooks.NULLED_SHORTCUT)
    assert tree.shortcuts()[76] == "Find Commands...", "nullShortcut does not touch it"

    fiji_hooks.add_search_bar(tree, _found(fiji_hooks.SEARCH_BAR_HACKER_CLASS))
    assert tree.shortcuts()[76] == fiji_hooks.SEARCH_BAR_LABEL
    assert 76 in tree.shortcuts(), "overwritten in place, so the count does not move"


def test_add_search_bar_does_both_and_the_gate_is_the_hackers_own_class(tree):
    """`IJ1Helper.initialize` builds a `SearchBarHacker` from the class path, so an install
    without `imagej-legacy` keeps ij1's `Ctrl+L` — the same per-mechanism gate the other
    three take (ADR 0017 §4)."""
    row = next(i for i in tree.find_menu("Plugins > Utilities").items
               if i.label == "Find Commands...")

    fiji_hooks.add_search_bar(tree, _found())
    assert row.shortcut != 0 and tree.shortcuts()[76] == "Find Commands..."

    fiji_hooks.add_search_bar(tree, _found(fiji_hooks.SEARCH_BAR_HACKER_CLASS))
    assert row.shortcut == 0 and tree.shortcuts()[76] == fiji_hooks.SEARCH_BAR_LABEL


@pytest.mark.parametrize("path", [
    ("Plugins", "Utilities", "Find Commands"),      # the item label, one character short
    ("Plugins", "Utilties", "Find Commands..."),    # the submenu
    ("Plugin", "Utilities", "Find Commands..."),    # the top-level menu
])
def test_null_shortcut_needs_all_three_labels_to_match(tree, path):
    """Three nested `String.equals` calls, and every one of them is load-bearing.

    `String.equals`, not a prefix or a contains — so a row that merely starts with the
    argument keeps its accelerator, which is what makes `Find Commands...`'s trailing
    ellipsis part of the mechanism rather than decoration.
    """
    before = dict(tree.shortcuts())
    fiji_hooks.null_shortcut(tree, *path)
    row = next(i for i in tree.find_menu("Plugins > Utilities").items
               if i.label == "Find Commands...")
    assert row.shortcut == menus.shortcut_code("l")
    assert tree.shortcuts() == before


def test_null_shortcut_skips_a_leaf_where_it_wanted_a_submenu(tree):
    """`if (item instanceof Menu)` — the guard before the cast, and the reason a top-level
    menu holding a *leaf* of the wanted label is walked past rather than crashed on.

    `File ▸ Quit` is a leaf, so asking for `File ▸ Quit ▸ anything` reaches the cast site
    with a `MenuItem` and must come back having done nothing.
    """
    before = dict(tree.shortcuts())
    fiji_hooks.null_shortcut(tree, "File", "Quit", "Quit")
    assert tree.shortcuts() == before


def test_null_shortcut_sweeps_rather_than_stopping_at_the_first_match(tree):
    """No `break` at any of the three levels — the loops run to the end.

    Unobservable on any real install, where the path is unique, and the reason to transcribe
    it anyway is that the alternative is a claim about the install rather than about Fiji.
    """
    utilities = tree.find_menu("Plugins > Utilities")
    twin = tree.MenuItem("Find Commands...", menus.shortcut_code("k"))
    utilities.add(twin)

    fiji_hooks.null_shortcut(tree, *fiji_hooks.NULLED_SHORTCUT)

    assert [i.shortcut for i in utilities.items if i.label == "Find Commands..."] == [0, 0]


# ------------------------------- 8. What #109's mutation pass found missing


def test_the_gate_is_the_hackers_class_and_not_just_its_jars(tree):
    """MUTANT: `SEARCH_BAR_HACKER_CLASS` → `LEGACY_HOOKS_CLASS`. Survived.

    Both classes ship in `jars/imagej-legacy-1.2.0.jar`, so on the team's install the gate
    opens either way and no tier-3 assertion can tell them apart — which is precisely why the
    gate has to be checked against a synthetic class path that carries one and not the other.

    The distinction is not academic: `DefaultLegacyHooks` gates the **five config rows** and
    `SearchBarHacker` gates this accelerator, so a build with one and not the other is a
    perfectly ordinary state for an install part-way through an update.
    """
    row = next(i for i in tree.find_menu("Plugins > Utilities").items
               if i.label == "Find Commands...")
    fiji_hooks.add_search_bar(tree, _found(fiji_hooks.LEGACY_HOOKS_CLASS,
                                          fiji_hooks.MENU_REFRESHER_CLASS,
                                          fiji_hooks.RECENT_COMMANDS_CLASS))
    assert row.shortcut != 0, "no other mechanism's class opens this gate"
    assert tree.shortcuts()[76] == "Find Commands..."


def test_delete_shortcut_clears_the_shift_flag_as_well_as_the_code(tree):
    """MUTANT: `row.shortcut, row.shift = 0, False` → `row.shortcut = 0`. Survived.

    `Find Commands...` carries a *plain* `Ctrl+L` — `IJ_Props.txt` says `[l]`, lower case —
    so its `shift` is already false and dropping half the assignment changes nothing about
    it. `MenuItem.deleteShortcut()` clears the whole `MenuShortcut`, and a row whose
    accelerator was `Ctrl+Shift+`something is what separates the two.

    Driven through a synthetic row rather than a real one because no shifted row in the tree
    is a `nullShortcut` target: the mechanism names one row and that row is unshifted. The
    transcription still has to be the method's, not the row's.
    """
    utilities = tree.find_menu("Plugins > Utilities")
    shifted = tree.MenuItem("Shifted Row", menus.shortcut_code("l"), shift=True)
    utilities.add(shifted)

    fiji_hooks.null_shortcut(tree, "Plugins", "Utilities", "Shifted Row")

    assert (shifted.shortcut, shifted.shift) == (0, False)
