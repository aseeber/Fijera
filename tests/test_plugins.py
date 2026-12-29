"""`pyfiji.plugins` — the third-party Python plugin arm, at the fixture tier.

[ADR 0020](../docs/adr/0020-python-plugin-contract.md) is the contract and
[#99](https://github.com/aseeber/PyFiji/issues/99) is the build. §7 costs this arm its
**tier-3 rung** under [ADR 0014](../docs/adr/0014-evidence-tiers.md): the running Fiji
cannot be the oracle for a row Fiji does not have, so every assertion here is against
bytes this repo wrote — a temporary install per test, and the committed synthetic one in
`tests/test_ij_path.py`.

**A plugin built here is a fixture, not the map's proof.** Map
[#77](https://github.com/aseeber/PyFiji/issues/77)'s Notes are explicit that a mechanism
proven by a toy plugin would have exercised nothing; what these prove is the **reader**,
which is ADR 0017 §6's middle claim and a different one.
"""
import pathlib
import sys
import textwrap

import pytest

from pyfiji import plugins
from pyfiji.ij1 import executer, menus, prefs
from pyfiji.ij1.ij import IJ


def _write(root, tree):
    """`{relative path: text}` under `root`, creating directories."""
    for rel, text in tree.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")
    return root


def _install(tmp_path, tree):
    """Build a menu tree against an ImageJ directory holding `tree`, then run the arm.

    Returns `(rows added, the plugins module)`. `menu_bar()` first, because the arm
    appends to what ij1 built — the same order `ui/main_window` uses, and the reason the
    arm needs no branch in `register_menu_rows`.
    """
    _write(tmp_path, tree)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    return plugins.install(menus)


#: One plugin, three modules, exercising a relative intra-plugin import. `spot` imports
#: `helper`, which is the case ADR 0020 §1 chose a *directory* for — "the port is several
#: modules that import each other".
SMFRET = {
    "plugins/smFRET/pyfiji.config": """\
        # smFRET — a fixture. Names nothing real.
        Plugins>smFRET, "Channel Mapper", stages.ChannelMapper
        Plugins>smFRET, "Spot Finder[Q]", stages.SpotFinder
        Plugins>smFRET, "-"
        File>Import, "smFRET Traces...", stages.Traces
        "Loose Row", stages.ChannelMapper
        """,
    "plugins/smFRET/helper.py": "VALUE = 41\n",
    "plugins/smFRET/stages.py": """\
        from . import helper

        class ChannelMapper:
            ran = []
            def run(self, arg):
                ChannelMapper.ran.append(arg)
                return helper.VALUE + 1

        class SpotFinder:
            def run(self, arg):
                return "spots"

        class Traces:
            def run(self, arg):
                return "traces"
        """,
}


# ---------------------------------------------------------------------------
# discovery
# ---------------------------------------------------------------------------

def test_a_declaration_one_level_down_is_found_and_the_top_level_one_is_not(tmp_path):
    """Exactly one level, which is where `check_subdirectory` already walks.

    A `pyfiji.config` directly in `plugins/` is the **one shared file per install** that
    ADR 0020 §1 forbids — *"that is the thing config-inside-the-jar exists to prevent"* —
    so it is ignored rather than read. It is *logged*, because a misplaced declaration
    produces no row: §4 puts every other failure on the click, and this one has nothing
    to click, so silence would make it invisible.
    """
    IJ.logs.clear()
    _install(tmp_path, {**SMFRET,
                        "plugins/pyfiji.config": '"Shared", stages.ChannelMapper\n'})
    found = dict(plugins.discover(menus))
    assert set(found) == {"smFRET"}, "one level down, and the top-level file is not a plugin"
    assert "Shared" not in menus.get_commands()
    assert any("pyfiji.config" in line and "plugins" in line for line in IJ.logs), (
        f"the misplaced declaration is reported: {IJ.logs}")


def test_a_declaration_two_levels_down_is_invisible(tmp_path):
    """`install_subdirector_macros` is macros-only, so ij1's walk never classifies a file
    two levels down as anything else. The plugin arm stops where that walk does."""
    _install(tmp_path, {**SMFRET,
                        "plugins/outer/inner/pyfiji.config": '"Deep", m.C\n'})
    assert set(dict(plugins.discover(menus))) == {"smFRET"}
    assert "Deep" not in menus.get_commands()


def test_a_dotted_directory_name_is_reported_rather_than_left_to_fail_on_the_click(tmp_path):
    """**The one constraint on a plugin directory's name, and it was measured.**

    A probe established that `importlib.import_module` needs no identifier: a directory
    called `my plugin`, or one called `import`, imports fine under the private parent, and
    a relative import inside it works. A **dot** is the single exception, because Python
    reads it as a package boundary — `plugins/smFRET-1.0.0` becomes
    `pyfiji._plugins.smFRET-1`, which is not a directory.

    That constraint is one Fiji's own install has never needed: all **7** subdirectories of
    `C:\\Utility\\Fiji.app\\plugins` are plain identifiers. So the answer is to state it
    and report it, rather than to mangle the name — mangling would cost the thing the
    private parent is *for*, which is a traceback that names the plugin.
    """
    IJ.logs.clear()
    _install(tmp_path, {"plugins/smFRET-1.0.0/pyfiji.config": '"Dotted", m.C\n',
                        "plugins/smFRET-1.0.0/m.py": "class C:\n    def run(self, a): pass\n"})
    assert "Dotted" not in menus.get_commands(), "no row, rather than one that cannot import"
    assert any("smFRET-1.0.0" in line and "." in line for line in IJ.logs), IJ.logs


def test_a_directory_name_that_is_not_an_identifier_still_works(tmp_path):
    """The converse of the test above, because the constraint is *only* the dot.

    A space and a Python keyword both work, and this is what says the contract may promise
    it rather than hedging: `import_module` does a filesystem lookup on the name, and a
    plugin's own modules reach each other **relatively**, so no `import` statement ever has
    to spell the directory.
    """
    for name in ("my plugin", "import"):
        added = _install(tmp_path / name.replace(" ", "_"), {
            f"plugins/{name}/pyfiji.config": '"Odd Name", m.C\n',
            f"plugins/{name}/helper.py": "VALUE = 3\n",
            f"plugins/{name}/m.py": """\
                from . import helper

                class C:
                    def run(self, arg):
                        return helper.VALUE
                """})
        assert added == 1, name
        factory, arg = executer.COMMANDS["Odd Name"]
        assert factory().run(arg) == 3, name


# ---------------------------------------------------------------------------
# the three routing arms, and the label
# ---------------------------------------------------------------------------

def test_all_three_of_install_jar_plugins_arms_route_a_declared_row(tmp_path):
    """ADR 0020 §6 — *any* menu path, all three arms, and the middle one is the one a
    directory changes.

    `getSubmenuName` takes the **jar's** path; the plugin arm hands it the **declaration's**
    path, because config-inside-the-artifact is what the two have in common. For
    `plugins/smFRET/pyfiji.config` that yields `smFRET` — the directory's own name, which
    is exactly what the ticket asks arm 2 to do — and it is never `None`, so a plugin's
    pathless row can never reach the `Plugins` menu itself.
    """
    added = _install(tmp_path, SMFRET)
    assert added == 4, "three named rows plus the pathless one; the separator is not a row"
    smfret = [item.label for item in menus.find_menu("Plugins > smFRET").items]
    assert smfret == ["Channel Mapper", "Spot Finder", "-", "Loose Row"], smfret
    assert "smFRET Traces..." in [i.label for i in menus.find_menu("File > Import").items]


def test_the_pathless_arm_cannot_reach_the_plugins_menu_itself(tmp_path):
    """Why the plugin arm needs no `addSorted`.

    `add_item`'s sorted branch splits on `menu is _plugins_menu`, and for a declaration one
    level under `plugins/` `getSubmenuName` always names the directory — so the
    `addItemSorted` half is unreachable and the row lands in `Plugins > <dir>`. Asserted
    rather than argued, because it is the fact that makes appending complete.
    """
    _install(tmp_path, SMFRET)
    assert menus.get_submenu_name(
        str(tmp_path / "plugins" / "smFRET" / plugins.CONFIG_NAME)) == "smFRET"
    assert "Loose Row" not in [i.label for i in menus.find_menu("Plugins").items]


def test_a_subdirectory_with_no_declaration_is_passed_over_in_silence(tmp_path):
    """**Six of this install's seven `plugins/` subdirectories have no `pyfiji.config`**, so
    the quiet path is the common one and a mutation pass is what said so.

    Deleting the `isfile` guard survived every other test here, because a temporary install
    holds nothing but plugins — and it survived *harmlessly*, into the unreadable-declaration
    arm, which would then log a line per `Examples/`, `Scripts/`, `Macros/`, `Analyze/`,
    `JRuby/` and `Utilities/` on a real install. A reporting arm that fires six times at every
    launch is worse than no reporting at all, which is why this is the fortieth caution's
    inversion again: the mutant survived because the tests were thin, not because the line
    was dead.
    """
    IJ.logs.clear()
    added = _install(tmp_path, {**SMFRET,
                                "plugins/Examples/chess_.py": "from java.lang import Math\n",
                                "plugins/Scripts/readme.txt": "not a plugin\n"})
    assert added == 4, "only the declared directory contributes"
    assert set(dict(plugins.discover(menus))) == {"smFRET"}
    assert IJ.logs == [], f"nothing to report about a directory that is not a plugin: {IJ.logs}"


def test_a_row_declared_into_an_existing_menu_gets_a_separator_ahead_of_it(tmp_path):
    """`addPluginSeparatorIfNeeded` (`Menus.java:697-708`), and it is live here where it is
    inert for everything `add_menu_bar` builds.

    `menuSeparators` is created one line before `installPlugins` (`:261`), so every call
    above that line answers 0 — which is why the props-built tree has no separator anybody
    has to account for. The plugin arm runs long after it, so the map is live: a row going
    into a menu that already has items gets **a separator first**, and a row opening a fresh
    submenu does not, because `getItemCount() > 0` is the test.

    Which is what a jar row does in `File ▸ Import` today, so a plugin's row sitting below
    the same line is fidelity rather than decoration. Found by a mutation pass — deleting
    the call survived, because the arm test only asked whether the row arrived.
    """
    before = [i.label for i in menus.find_menu("File > Import").items] if menus.find_menu(
        "File > Import") else []
    _install(tmp_path, SMFRET)
    after = [i.label for i in menus.find_menu("File > Import").items]
    assert after[-2:] == ["-", "smFRET Traces..."], after[-4:]
    assert len(after) == len(before) + 2 or "-" in after, (
        "the separator is added because the menu already had items")
    # And the converse, on the submenu this plugin brings into being: no leading separator,
    # because `getItemCount() > 0` is false the first time.
    assert next(i.label for i in menus.find_menu("Plugins > smFRET").items) == "Channel Mapper"


def test_the_help_about_rewrite_is_ij1s_and_a_plugin_can_reach_it(tmp_path):
    """`installJarPlugin`'s `:789-790` — `Help>About` becomes `Help>About Plugins`.

    ij1's own backward-compatibility rewrite, for configs written before the submenu was
    renamed. Nothing in the fixtures takes it and a mutant deleting it survived, so it is
    asserted here rather than named as redundant: a third party really can write
    `Help>About` in a `pyfiji.config`, and it has to land where ij1 would put it.
    """
    _install(tmp_path, {
        "plugins/about/pyfiji.config": 'Help>About, "About This Plugin...", m.C\n',
        "plugins/about/m.py": "class C:\n    def run(self, a): pass\n"})
    about = menus.find_menu("Help > About Plugins")
    assert about is not None and "About This Plugin..." in [i.label for i in about.items]
    assert menus.find_menu("Help > About") is None, "the unrewritten path is not created"


def test_the_label_is_taken_verbatim_because_it_is_declared_rather_than_derived(tmp_path):
    """**#71's label rule does not apply here, and that is the answer rather than an
    omission.**

    #71 measured what Fiji does to a *script path*: `_` to a space on every component, the
    real extension stripped, and no trim — which is why `Examples/chess_.py` is on Fiji's
    bar as `chess ` with a trailing space. A `pyfiji.config` label is **quoted text**, so
    `parse_plugin_item` takes what is between the quotes and nothing rewrites it. The
    neighbouring `.py` rows on the bar were labelled by the other rule, which is why this
    needs saying.
    """
    _install(tmp_path, {
        "plugins/odd/pyfiji.config": '"keeps_its_underscore.py ", m.C\n',
        "plugins/odd/m.py": "class C:\n    def run(self, a): pass\n"})
    labels = [i.label for i in menus.find_menu("Plugins > odd").items]
    assert labels == ["keeps_its_underscore.py "], (
        "verbatim: no underscore rewrite, no extension strip, no trim")


def test_a_declared_accelerator_reaches_the_shortcut_table(tmp_path):
    """The `[Q]` in `"Spot Finder[Q]"`, which is the format's own grammar.

    The row is added through `menus.add_plug_in_item` — ij1's own `addPlugInItem`, the
    function that writes a row *and* its command — so the accelerator bookkeeping is ij1's
    rather than reimplemented, and a declared shortcut is live rather than only drawn.
    """
    _install(tmp_path, SMFRET)
    # **281, not 81** — an uppercase letter is a *shifted* key, so `shortcut_code` returns
    # `81 + 200`, `decoded_code` hands `add_item` the 81 with `shift=True`, and `add_item`
    # puts the offset back. One key space, surviving the round trip `add_item` documents,
    # reached here through the plugin arm rather than through a `plugins.config`.
    assert menus.shortcut_code("Q") == 281
    assert menus.shortcuts()[menus.shortcut_code("Q")] == "Spot Finder"
    assert [i.label for i in menus.find_menu("Plugins > smFRET").items][1] == "Spot Finder"


# ---------------------------------------------------------------------------
# the entry shape, and the registration ordering
# ---------------------------------------------------------------------------

def test_the_entry_shape_is_the_fifth_and_it_names_the_directory(tmp_path):
    """ADR 0020 §5's fifth entry shape — *"the first shape that means runs"*.

    `plugin:<directory>/<dotted target>`, mirroring `script:<path inside the install>`:
    **relative**, so no home directory can leak into a refusal pasted into an issue, and
    carrying both halves the click needs. Two plugins declaring the same dotted target stay
    distinct because the directory is in the key.
    """
    _install(tmp_path, SMFRET)
    assert menus.get_commands()["Channel Mapper"] == "plugin:smFRET/stages.ChannelMapper"
    assert plugins.parse_entry("plugin:smFRET/stages.ChannelMapper") == (
        "smFRET", "stages.ChannelMapper", "")
    assert plugins.parse_entry("ij.plugin.Converter") is None
    assert plugins.parse_entry('script:Examples/chess_.py') is None


def test_the_parenthesised_argument_is_the_formats_own_and_reaches_run(tmp_path):
    """`mod.Cls("arg")`, which is why `Converter` is registered nine times in ij1.

    §3's promise is that the format is `plugins.config`'s, and 383 of the install's jar rows
    use the parenthesised argument. So the reader splits it off and it arrives as
    `run`'s argument, exactly as a built row's does.
    """
    _install(tmp_path, {
        "plugins/args/pyfiji.config": (
            'Plugins>Args, "One", m.C("first")\n'
            'Plugins>Args, "Two", m.C("second")\n'),
        "plugins/args/m.py": """\
            class C:
                def run(self, arg):
                    return arg
            """})
    assert menus.get_commands()["One"] == 'plugin:args/m.C("first")'
    assert plugins.parse_entry('plugin:args/m.C("first")') == ("args", "m.C", "first")
    for label, want in (("One", "first"), ("Two", "second")):
        factory, arg = executer.COMMANDS[label]
        assert factory().run(arg) == want, label


def test_a_plugin_registers_before_register_menu_rows_and_so_is_never_refused(tmp_path):
    """**The ordering assertion the ticket asks for**, so the day it changes a test says so
    rather than a row starting to refuse.

    `register_menu_rows` registers only into gaps (`if label in COMMANDS: continue`,
    `executer.py:892`) — *"the guard written to make a second call safe turns out to be the
    whole protection"*. Run it after the arm and every declared row keeps its `Declared`
    factory; run it before and each would take `NotIj1`, because a `plugin:` entry does not
    start with `ij.`.
    """
    _install(tmp_path, SMFRET)
    before = executer.COMMANDS["Channel Mapper"]
    executer.register_menu_rows()
    assert executer.COMMANDS["Channel Mapper"] == before, (
        "the label-in-COMMANDS guard leaves a declared row alone")
    assert before[0].__name__ == "Declared"
    # And the converse, which is the failure the ordering prevents: a row the arm has
    # *not* registered is what `NotIj1` would answer, and the sentence names the entry.
    executer.COMMANDS.pop("Channel Mapper")
    executer.register_menu_rows()
    assert executer.COMMANDS["Channel Mapper"][0].__name__ == "NotIj1"


def test_a_declared_row_counts_as_built_rather_than_as_a_refusal(tmp_path):
    """ADR 0018 §5's partition — every leaf is built, or refuses, or is silent.

    `command_survey.is_built` tests `factory.__name__ not in REFUSALS`, so the factory has
    to carry a `__name__` and it has to not be one of the three. A plugin row *runs*, which
    is what §5 means by the first shape that means runs.
    """
    _install(tmp_path, SMFRET)
    factory = executer.COMMANDS["Channel Mapper"][0]
    assert factory.__name__ == "Declared"
    assert factory.__name__ not in ("NotBuilt", "NeedsMechanism", "NotIj1")


def test_a_label_a_command_already_holds_leaves_the_first_writer_alone(tmp_path):
    """First writer wins, which is `installJarPlugin`'s own `duplicateCommand` answer —
    *"the first jar to claim an entry keeps it"* — and `IJ1Helper.addCommand`'s `containsKey`
    guard reached from outside.

    Because the arm runs **last**, every host row wins, so a plugin cannot shadow
    `File ▸ Open...`. One log line, because unlike ij1's case there is a third-party author
    to tell and §4 means this is the only moment PyFiji can tell them.
    """
    IJ.logs.clear()
    added = _install(tmp_path, {
        "plugins/greedy/pyfiji.config": (
            'Plugins>Greedy, "Open...", m.C\n'
            'Plugins>Greedy, "Mine", m.C\n'),
        "plugins/greedy/m.py": "class C:\n    def run(self, a): return 'plugin'\n"})
    assert added == 1, "the colliding row is skipped, the other lands"
    assert menus.get_commands()["Open..."].startswith("ij."), "ij1's entry survives"
    assert [i.label for i in menus.find_menu("Plugins > Greedy").items] == ["Mine"]
    assert any("Open..." in line for line in IJ.logs), IJ.logs


# ---------------------------------------------------------------------------
# the click
# ---------------------------------------------------------------------------

def test_discovery_reads_bytes_and_imports_nothing(tmp_path):
    """ADR 0020 §4, asserted rather than described.

    *"Executing arbitrary third-party Python there is a startup cost and a fragility PyFiji
    has nowhere else"* — and it is not even possible for the file the reader most needs to
    **not** run, since a Jython script cannot be imported to find out it is not ours. So a
    module that raises at import must not stop the menu build, and nothing may be in
    `sys.modules` until something is clicked.
    """
    added = _install(tmp_path, {
        "plugins/bad/pyfiji.config": 'Plugins>Bad, "Boom", m.C\n',
        "plugins/bad/m.py": "raise ValueError('the author has a bug')\n"})
    assert added == 1, "the row is on the bar; §4 forces the failure onto the click"
    assert not [k for k in sys.modules if k.startswith(plugins.PACKAGE + ".")], (
        "discovery imported something")


def test_the_import_happens_on_the_click_and_intra_plugin_imports_work(tmp_path):
    """The whole path, and the reason §1 chose a directory.

    `stages` reaches `helper` with `from . import helper`, which works because the plugin
    directory is a package under the private parent. `41 + 1` is the assertion: the sibling
    module really was imported and really was read.
    """
    _install(tmp_path, SMFRET)
    factory, arg = executer.COMMANDS["Channel Mapper"]
    assert factory().run(arg) == 42
    assert f"{plugins.PACKAGE}.smFRET.helper" in sys.modules


def test_nothing_a_third_party_names_reaches_sys_modules_unscoped(tmp_path):
    """The constraint the ticket states outright, and the reason the parent is private.

    Two plugins each holding a module called `stages` must not be one module, and neither
    may collide with PyFiji's own names. Every key sits under `pyfiji._plugins.`.
    """
    _install(tmp_path, {
        "plugins/one/pyfiji.config": 'Plugins>One, "First", stages.C\n',
        "plugins/one/stages.py": "class C:\n    def run(self, a): return 'one'\n",
        "plugins/two/pyfiji.config": 'Plugins>Two, "Second", stages.C\n',
        "plugins/two/stages.py": "class C:\n    def run(self, a): return 'two'\n"})
    got = [executer.COMMANDS[label][0]().run("") for label in ("First", "Second")]
    assert got == ["one", "two"], "two plugins, two modules called stages, no cross-talk"
    assert "stages" not in sys.modules
    assert all(k.startswith(plugins.PACKAGE) for k in sys.modules
               if "one" == k.split(".")[-2:-1] or k.endswith(".stages"))


def test_a_declared_module_that_will_not_import_gets_ij1s_sentence(tmp_path):
    """ADR 0020's third Consequence — **the one new sentence the mechanism owes.**

    *"A declared module that will not import is an **accident** a reader should go and fix,
    so [ADR 0018 §3's] reasoning does not apply and this sentence is not a refusal class."*
    So it is `Plugin or class not found`, ij1's own words through `IJ.error`, and it can
    only be reported here because §4 does not execute at discovery.
    """
    _install(tmp_path, {
        "plugins/absent/pyfiji.config": 'Plugins>Absent, "Gone", nosuch.C\n'})
    IJ.logs.clear()
    IJ.last_error_message = None
    executer.run("Gone")
    assert IJ.last_error_message is not None
    assert 'Plugin or class not found: "nosuch.C"' in IJ.last_error_message, (
        IJ.last_error_message)
    assert not any("Exception" in line for line in IJ.logs), (
        f"an accident, not a crash — no traceback: {IJ.logs}")


def test_a_module_that_imports_but_has_no_such_attribute_gets_the_same_sentence(tmp_path):
    """The other half of ij1's `ClassNotFoundException`, which Python splits in two.

    `import_module` raising and `getattr` raising are one situation to a reader — the
    declaration names something that is not there — so they get one sentence.
    """
    _install(tmp_path, {
        "plugins/typo/pyfiji.config": 'Plugins>Typo, "Typo", m.Absnet\n',
        "plugins/typo/m.py": "class Absent:\n    def run(self, a): pass\n"})
    IJ.last_error_message = None
    executer.run("Typo")
    assert 'Plugin or class not found: "m.Absnet"' in IJ.last_error_message


def test_a_plugin_that_raises_at_import_reaches_the_recovery_and_not_stderr(tmp_path):
    """A plugin's **own** bug is a crash, and gets ij1's `catch (Throwable)` recovery.

    Distinct from the sentence above on purpose: a module that will not be *found* is a
    declaration a reader should fix, and a module that raises while *executing* is the
    plugin failing. ij1's recovery is at `Executer.java:74-118` and the prize is in ADR
    0020's #100 addendum — *"a plugin that dies halfway through has the half-drawn bar
    finished for it"*.
    """
    _install(tmp_path, {
        "plugins/bad/pyfiji.config": 'Plugins>Bad, "Boom", m.C\n',
        "plugins/bad/m.py": "raise ValueError('the author has a bug')\n"})
    IJ.logs.clear()
    executer.run("Boom")
    assert any("the author has a bug" in line for line in IJ.logs), IJ.logs
    assert any(line.startswith("Exception") for line in IJ.logs), (
        "the traceback shape, because this one really is a crash")


def test_a_plugin_whose_own_import_fails_is_not_reported_as_a_missing_class(tmp_path):
    """**`ModuleNotFoundError` is only ours when it names the module we asked for.**

    A plugin whose own `import scipy` fails raises the same class a misspelled declaration
    does, and reporting *that* as `Plugin or class not found` would send a reader looking
    for their own class instead of for the library they have not installed — a refusal
    naming the wrong gap, which is precisely what ADR 0018 §3 refuses. `exc.name` is what
    tells the two apart, and this is the test that says so.
    """
    _install(tmp_path, {
        "plugins/needs/pyfiji.config": 'Plugins>Needs, "Needs A Library", m.C\n',
        "plugins/needs/m.py": """\
            import a_library_nobody_has

            class C:
                def run(self, arg):
                    pass
            """})
    IJ.logs.clear()
    IJ.last_error_message = None
    executer.run("Needs A Library")
    assert IJ.last_error_message is None, (
        "not `Plugin or class not found` — the declared class is fine, the plugin is not")
    assert any("a_library_nobody_has" in line for line in IJ.logs), IJ.logs
    assert any(line.startswith("Exception") for line in IJ.logs), (
        "the plugin's own failure, through ij1's recovery")


def test_a_comment_line_is_dropped_even_when_it_holds_a_quoted_label(tmp_path):
    """`!s.startsWith("#")` made falsifiable, which took a deliberate input.

    Every `#` line in this repo's own fixtures happens to hold no `"`, so it would be
    dropped by `firstQuote == -1` whether or not the comment filter existed — the filter
    was unfalsifiable and a mutant deleting it survived. A commented-out row is the input
    that separates them, and it is the realistic one: an author disables a row by putting a
    `#` in front of it.
    """
    added = _install(tmp_path, {
        "plugins/commented/pyfiji.config": (
            '# Plugins>Commented, "Disabled Row", m.C\n'
            'Plugins>Commented, "Live Row", m.C\n'),
        "plugins/commented/m.py": "class C:\n    def run(self, a): return 1\n"})
    assert added == 1, "the commented-out row is a comment, not a row"
    assert "Disabled Row" not in menus.get_commands()
    assert [i.label for i in menus.find_menu("Plugins > Commented").items] == ["Live Row"]


def test_a_requires_line_is_read_by_nobody_and_gates_nothing(tmp_path):
    """[#119](https://github.com/aseeber/PyFiji/issues/119)'s decision, made falsifiable.

    `# Requires:` is the convention `docs/plugins.md` now documents — **19 of this
    install's 94 `plugins.config` files already carry one**, and two of them name other
    plugins rather than a host version. The decision is that PyFiji reads none of it, and
    the only way to say that in a test is to declare a dependency that is *definitely*
    absent and watch the rows go on the bar anyway.

    The alternative — decline the plugin at discovery — is not rejected here so much as
    **unreachable**: nothing parses the line, so there is no branch that could refuse. That
    matters because declining would mean PyFiji refusing to show something Fiji would have
    run, which is [ADR 0005](../docs/adr/0005-fiji-window-target.md)'s forbidden direction,
    and *not reading the claim* is a stronger guarantee than deciding not to act on it.
    """
    IJ.logs.clear()
    added = _install(tmp_path, {
        "plugins/needy/pyfiji.config": """\
            # Requires: ImageJ 1.54p, TurboReg, a_library_nobody_has
            Plugins>Needy, "Row One", m.C
            Plugins>Needy, "Row Two", m.C
            """,
        "plugins/needy/m.py": "class C:\n    def run(self, a): return 1\n"})

    assert added == 2, "both rows, with three unsatisfiable dependencies declared"
    assert [i.label for i in menus.find_menu("Plugins > Needy").items] == \
        ["Row One", "Row Two"]
    assert IJ.logs == [], (
        "silent: a `Requires:` line is a comment, and the reader has no opinion about it")
    # And the line did not become a row, which is what separates *ignored as a comment*
    # from *parsed and found harmless*.
    assert not any("Requires" in label for label in menus.get_commands())


def test_a_dependency_imported_inside_run_fails_at_the_same_place(tmp_path):
    """The deferred half of the same surface, and it is a different line of `Executer.run`.

    `docs/plugins.md`'s table promises one answer for *you import something that is not
    installed*, but a plugin can do that at either of two moments: while its module is
    imported (`factory()`, `:354`) or inside `run` (`plugin.run(arg)`, `:363`). #99 pinned
    the first. Both land in ij1's `catch (Throwable)` and both name the missing module,
    which is what makes the table's single row honest.
    """
    _install(tmp_path, {
        "plugins/late/pyfiji.config": """\
            # Requires: a_library_nobody_has
            Plugins>Late, "Late Import", m.C
            """,
        "plugins/late/m.py": """\
            class C:
                def run(self, arg):
                    import a_library_nobody_has
                    return a_library_nobody_has.thing()
            """})
    IJ.logs.clear()
    IJ.last_error_message = None
    executer.run("Late Import")

    assert IJ.last_error_message is None, "still not `Plugin or class not found`"
    assert any("a_library_nobody_has" in line for line in IJ.logs), IJ.logs
    assert any(line.startswith("Exception") for line in IJ.logs), IJ.logs


def test_a_plugin_may_be_a_plug_in_filter_and_the_runner_takes_it(tmp_path):
    """A consequence of the entry shape rather than a decision.

    `executer.is_filter` duck-types on `setup` because Python cannot tell
    `PlugIn.run(String)` from `PlugInFilter.run(ImageProcessor)` — so a plugin declaring a
    class with `setup` reaches `PlugInFilterRunner` for free, exactly as a built row does.
    Nothing in the plugin arm decides this and nothing in it needs to.
    """
    _install(tmp_path, {
        "plugins/filt/pyfiji.config": 'Plugins>Filt, "Filter Row", m.F\n',
        "plugins/filt/m.py": """\
            DONE = 4048

            class F:
                def setup(self, arg, imp):
                    return DONE
                def run(self, ip):
                    pass
            """})
    factory, _arg = executer.COMMANDS["Filter Row"]
    assert executer.is_filter(factory())


# ---------------------------------------------------------------------------
# what the arm must not move
# ---------------------------------------------------------------------------

def test_the_jython_rows_still_refuse_and_ij1s_macro_scan_is_still_uncalled(tmp_path):
    """ADR 0020 §2 — **the declaration's absence is the discriminator.**

    A `.py` with no `pyfiji.config` above it is a Jython script and keeps refusing by name,
    which is what makes map #77's Out-of-scope promise survive contact with a live reader.
    Asserted on a `.py` sitting where ij1's own scan finds it: `valid_macro_name` accepts
    it into `_macro_files`, and `install_macros` is still never called, so it has no row at
    all — and it is certainly not a plugin.
    """
    added = _install(tmp_path, {**SMFRET,
                                "plugins/Examples/chess_.py": "from java.lang import Math\n"})
    assert added == 4
    menus.get_plugins()
    assert "Examples/chess_.py" in menus._macro_files, "ij1's scan still finds it"
    assert "chess" not in menus.get_commands() and "chess " not in menus.get_commands()
    assert menus.macro_count() == 0, "install_macros stays uncalled"


def test_the_arm_is_a_no_op_with_no_plugins_directory(tmp_path):
    """ADR 0017 §4 — a row an install does not supply is simply absent.

    The same gate the jar scan, the LUT rows and the legacy bridge use, and the reason a
    checkout with no install still gets ij1's own short menu rather than an error.
    """
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    assert plugins.install(menus) == 0
    assert plugins.discover(menus) == []


def test_a_second_install_rereads_rather_than_serving_a_stale_module(tmp_path):
    """`Refresh Menus` rebuilds the tree, so the arm has to be re-runnable.

    Every plugin module is dropped from `sys.modules` on install, because a rebuild means a
    fresh read of the install — and the import is per-click anyway, so the cost is one
    re-import. Without it a test or a refresh that moved `--ijpath` would serve the previous
    install's code under the new install's row.
    """
    _install(tmp_path / "first", {
        "plugins/p/pyfiji.config": 'Plugins>P, "Row", m.C\n',
        "plugins/p/m.py": "class C:\n    def run(self, a): return 'first'\n"})
    assert executer.COMMANDS["Row"][0]().run("") == "first"
    _install(tmp_path / "second", {
        "plugins/p/pyfiji.config": 'Plugins>P, "Row", m.C\n',
        "plugins/p/m.py": "class C:\n    def run(self, a): return 'second'\n"})
    assert executer.COMMANDS["Row"][0]().run("") == "second"


# ---------------------------------------------------------------------------
# the shortfall sentence — ADR 0020's #100 addendum §5, whose code is #99's
# ---------------------------------------------------------------------------

def test_a_refusal_row_still_says_not_built_yet_and_names_itself():
    """Unchanged, and it is the majority case: for every row PyFiji has not built, the
    clicked label **is** the raiser.

    **The example was `Fractal Box Count...` until
    [#428](https://github.com/aseeber/PyFiji/issues/428) built it**, which is this test's own
    shape working as intended and is worth a line rather than a silent substitution: a named
    row is a row a ticket can retire, and the suite says so by going red on the commit that
    retires it.

    **It was `Save XY Coordinates...` until
    [#516](https://github.com/aseeber/PyFiji/issues/516)**, and that substitution is the
    second time this paragraph has been written and the first time the row left for a reason
    other than being built: #516 measured the eleven bytes its refusal rested on, found them
    to be a preference the sweep's own `Edit > Options > Input/Output...` row had left set
    232 rows upstream, and retired the sentence. So the assertion caught a row leaving by
    **refutation**, which is the case the previous paragraph did not imagine, and the
    substitute is named for the same reason the last one was.

    **And it was `Fonts...` until [#623](https://github.com/aseeber/PyFiji/issues/623)**,
    which is the **third** substitution and the first by a row leaving because its refusal
    named the wrong *kind* of thing: that sentence said *a non-image top-level window for
    `ij.plugin.Text`*, and `Text.showDialog:49` builds an `ij.gui.GenericDialog` subclass
    that had been in the tree since #536. Three substitutions, three different ways for a
    named row to stop being one — built, refuted, mis-filed — and the assertion caught all
    three the same way, by going red on the commit.

    **And it was `Open as Panel` until
    [#649](https://github.com/aseeber/PyFiji/issues/649)**, the **fourth** substitution and
    the first where the row left because a **ruling** moved rather than because anything was
    built, refuted or mis-filed. `a preference write` named `Prefs.set`, which the port has
    had since #30; what held the row was ADR 0011 declining to write a preferences file, and
    [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversed it. Four
    substitutions, four different ways for a named row to stop being one, and the assertion
    caught every one of them the same way — by going red on the commit.

    **And it was `Remove Shortcut...` until
    [#655](https://github.com/aseeber/PyFiji/issues/655)**, the **fifth** substitution — and
    the paragraph that chose it is the one worth keeping, because it was wrong in a way the
    four before it could not be. It read: *its mechanism is `Menus.uninstallPlugin`, a public
    method of `ij.Menus` this port has **no line of**, so it cannot leave by a reading or by
    a ruling. It leaves by somebody writing that method.* Somebody did write that method —
    and the reason they could is that #646's R3 let PyFiji keep `Menus.pluginsPrefs`, which
    is a **ruling**, the one exit the sentence had ruled out. So the fifth way a named row
    stops being one is *both at once*: the method really was absent and the ruling really
    was what held it, and a specimen chosen for being immune to one of the four earlier
    exits was taken by two of them in one commit.

    The substitute is `Print...`, `File`'s own, on `java.awt.print.PrinterJob` — and it is
    deliberately **not** chosen for being immune to anything. Five substitutions have now
    taught that immunity is not a property anybody here can establish in advance; what this
    one has instead is that its ruling is already taken (#646's R5) and still unbuilt, so
    when it goes it will go by the ordinary route and this paragraph will say so.

    **And `Print...` went by that ordinary route at Batch 22 (`B22-2`)**: `Printer` +
    `ui/printer_qt.py` built it. The sixth substitute was `Threads`, on `a non-image top-level window`.

    **And `Threads` ran at [#652](https://github.com/aseeber/PyFiji/issues/652) (PR #660)**:
    `ThreadLister` built it under ADR 0018 R1. The seventh substitute is `Compile and Run...`,
    the sole remaining `NotBuilt` menu row in `command_survey`.
    """
    label = "Compile and Run..."
    assert not executer.is_built(executer.COMMANDS[label][0], label), (
        f"{label} is built now; point this test at another NotBuilt row and say which ticket "
        f"moved it")
    IJ.logs.clear()
    IJ.statuses.clear()
    executer.Executer(label)._run_reporting()
    assert IJ.statuses[-1] == f"Not built yet: {label}"


def test_a_built_row_refusing_on_something_elses_behalf_names_the_gap(tmp_path):
    """**The identity a third-party row breaks for the first time**, and the reason the
    change is ADR 0020's #100 addendum §5 rather than a tidy-up.

    Until now the raiser was always the clicked row's own code. A plugin's row is built and
    can refuse on behalf of one ij1 function that is not, so `Not built yet: smFRET Channel
    Mapper` would name a row that **is** built. The wrong clause was *"Not built yet"*
    applied to the row, not the naming of the row, so both halves stay and the false one
    goes.

    **The specimen changed with [#500](https://github.com/aseeber/PyFiji/issues/500) and
    that is worth a sentence, because it changed for the best reason.** This test used
    `IJ.getDirectory("temp")` — *"which smFRET needs twice for TurboReg's scratch files"* —
    and that arm is **built** now, so the fixture stopped refusing and the test went red
    with an `IndexError` on an empty status list. The plugin gained a function it had been
    waiting on; the test needed a different unbuilt one.

    The replacement is the `else` arm of the same method, which is a `DirectoryChooser` and
    is the one part of `IJ.getDirectory` that is not an arm at all. It is chosen rather than
    found at random because it is the specimen least likely to be paid by accident: an
    unrecognised title cannot become recognised, so this fixture breaks only when somebody
    builds the chooser, which is a ticket rather than a side effect.

    **[#561](https://github.com/aseeber/PyFiji/issues/561) is that ticket, and the paragraph
    above is the only prediction in this file that has been watched coming true.** The row
    still refuses and the sentence is a different one: `IJ.getDirectory`'s `else` is built, so
    what a plugin now reaches is `DirectoryChooser._choose`'s **seam** refusal — *no dialog
    installed* — which is a shortfall of `ui/` rather than of the transcription.

    **That makes the specimen sharper and more dangerous at once, and the second assertion is
    the price.** Sharper, because a seam refusal is the most honest thing a hosted plugin can
    meet under ADR 0020: the function exists, the application has not supplied its window.
    Dangerous, because the seam is a *process-wide* slot and `ui/directory_chooser.install`
    fills it — so a leaked listener would make this test open a **real folder chooser** on
    somebody's screen and wait for a person. `tests/conftest.py`'s
    `_no_leaked_file_chooser_door` is what clears it, and the assertion below turns a
    regression there into a failed test instead of a hung suite, which is the thirty-fifth
    caution's whole point.
    """
    _install(tmp_path, {
        "plugins/needy/pyfiji.config": 'Plugins>Needy, "Needy Row", m.C\n',
        "plugins/needy/m.py": """\
            from pyfiji.ij1 import ij

            class C:
                def run(self, arg):
                    ij.get_directory("Scratch Folder")
            """})
    from pyfiji.ij1 import directory_chooser

    assert directory_chooser.show_listener is None, (
        "a leaked chooser door would put a real QFileDialog on screen here and wait for a "
        "person — conftest._no_leaked_file_chooser_door is what keeps this a test")
    IJ.logs.clear()
    IJ.statuses.clear()
    executer.Executer("Needy Row")._run_reporting()
    status = IJ.statuses[-1]
    assert status.startswith(
        "Needy Row: DirectoryChooser('Scratch Folder') reached the chooser"), status
    assert "ui/directory_chooser.install" in status
    assert "DirectoryChooser" in status
    assert "Not built yet" not in status, "the row is built; only the gap is not"
    assert any("Needy Row" in line and "reached" in line for line in IJ.logs), IJ.logs


def test_a_label_with_no_table_entry_keeps_the_old_wording():
    """The popup path, which is `report_shortfall`'s second caller.

    `ui/main_window` reports a `<popup>` row's refusal with no `Executer` in the path, so
    the label is not in `COMMANDS` at all. That row's own mechanism *is* the gap — there is
    no interpreter — so *"not in the table"* has to read as **the row is the gap** rather
    than as a built row reaching one.
    """
    IJ.logs.clear()
    IJ.statuses.clear()
    executer.report_shortfall("Fixture Popup One", RuntimeError("no macro interpreter"))
    assert IJ.statuses[-1] == "Not built yet: Fixture Popup One"


def test_the_two_spellings_of_the_refusal_set_name_the_same_classes():
    """`executer.REFUSALS` holds the classes; `command_survey.REFUSALS` holds their names.

    Two spellings of one set is exactly the drift `CONTEXT.md` argues against, and the tool
    keeps its own because it reports on a registry it did not build. So the agreement is
    asserted instead of assumed — which is what makes `report_shortfall`'s discriminator
    and `is_built`'s the same test.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
    import tools.command_survey as survey

    assert tuple(sorted(c.__name__ for c in executer.REFUSALS)) == tuple(
        sorted(survey.REFUSALS))


# ---------------------------------------------------------------------------
# the committed fixture install — ADR 0017 §6's middle tier
# ---------------------------------------------------------------------------

FIXTURE = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder" / "ij-fixture"


def _fixture_install():
    """The committed synthetic install, read through the flag, with the arm run.

    Not a temporary tree: bytes `tools/ij_fixture.py` writes and `--check` re-derives, so a
    failure here is either the reader or the fixture and never the machine. ADR 0020's #98
    addendum §2 put the plugin directory there — *"the fixture proves the **reader**"* — and
    `tests/test_ij_path.py` owns its shape while this owns what the reader makes of it.
    """
    prefs.reset()
    prefs.set_home_dir(str(FIXTURE))
    menus.reset_menu_bar()
    menus.menu_bar()
    return plugins.install(menus)


def test_the_fixture_installs_five_rows_across_all_three_arms():
    """The count, and it is the tool's number rather than this test's."""
    sys.path.insert(0, str(FIXTURE.parent.parent.parent / "tools"))
    import ij_fixture as fx

    assert _fixture_install() == fx.EXPECTED["plugin_leaves"]
    assert menus.get_commands()["Plugin One"] == "plugin:Fixture_Plugin/rows.One"
    assert "Plugin Adjust..." in [i.label for i in menus.find_menu("Image > Adjust").items]


def test_the_declared_submenu_and_the_derived_one_are_two_different_menus():
    """**The fixture's discriminating property, and it is about a rule that does not fire.**

    `getSubmenuName` returns the directory's name **verbatim**, where `addLuts` and
    `autoGenerateConfigFile` both rewrite `_` to a space. So arm 1's declared
    `Plugins>Fixture Plugin` and arm 2's derived `Plugins>Fixture_Plugin` are two submenus,
    and the fixture's directory name carries an underscore precisely so one artifact can
    witness both. A reader who assumed the rewrite applies everywhere would have merged
    them.
    """
    sys.path.insert(0, str(FIXTURE.parent.parent.parent / "tools"))
    import ij_fixture as fx

    _fixture_install()
    declared = menus.find_menu("Plugins > Fixture Plugin")
    derived = menus.find_menu("Plugins > Fixture_Plugin")
    assert declared is not None and derived is not None
    assert declared is not derived
    assert len([m for m in (declared, derived) if m is not None]) == fx.EXPECTED[
        "plugin_submenus"]
    assert [i.label for i in declared.items] == [
        "Plugin One", "Plugin Two", "-", "Plugin Absent"]
    assert [i.label for i in derived.items] == ["Plugin Loose"]


def test_the_fixture_plugin_runs_on_a_click_and_reads_its_own_sibling_module():
    """End to end against committed bytes: the import on click, the relative import inside
    it, and the parenthesised argument all in one assertion.

    `42 + 1` is `helper.VALUE` having really been read, and `"adjust"` is the argument
    having survived `parse_entry`. Three labels, one class — which is what the grammar is
    for.
    """
    _fixture_install()
    assert executer.COMMANDS["Plugin One"][0]().run(
        executer.COMMANDS["Plugin One"][1]) == (43, "")
    factory, arg = executer.COMMANDS["Plugin Adjust..."]
    assert factory().run(arg) == (43, "adjust")
    assert f"{plugins.PACKAGE}.Fixture_Plugin.helper" in sys.modules


def test_the_fixtures_absent_declaration_is_the_evidence_for_ij1s_sentence():
    """The one declaration that names nothing, so the sentence has fixture evidence too.

    A row that reports `Plugin or class not found` is exactly what §4 forces to exist — a
    broken plugin cannot be detected at discovery — so the fixture carries one on purpose
    rather than only well-formed rows. Same argument the config-less jar makes one artifact
    over: *a fixture with only well-formed inputs cannot witness the arm being taken*.
    """
    _fixture_install()
    IJ.last_error_message = None
    executer.run("Plugin Absent")
    assert 'Plugin or class not found: "rows.NoSuchClass"' in IJ.last_error_message


def test_the_fixture_plugins_rows_move_neither_ratchet():
    """ADR 0020 §7, at this tier: the plugin's rows are **built**, so the silent-row count
    is untouched and nothing needs a new survey category.

    The install `--check` measures is this desktop's and never has a plugin in it; what this
    asserts is the property that makes that safe — every declared row is registered and
    runs, so ADR 0018 §5's partition covers all five without `invented` or the silent count
    hearing about them.
    """
    _fixture_install()
    declared = {label: entry for label, entry in menus.get_commands().items()
                if plugins.parse_entry(entry) is not None}
    assert len(declared) == 5
    for label in declared:
        factory = executer.COMMANDS[label][0]
        assert factory.__name__ == "Declared", label
        assert factory not in executer.REFUSALS, label


# ---------------------------------------------------------------------------
# the contract document
# ---------------------------------------------------------------------------

def test_every_name_docs_plugins_md_tells_a_third_party_to_use_exists():
    """**`docs/plugins.md` is the contract, so a name in it that does not exist is the
    defect, not a typo** — ADR 0020 §3 chose the file's name so a third party could read
    the format *without reading PyFiji*, which means they cannot check it against the
    source the way a teammate would.

    This caught one on the first draft: the display-free example said `IJ.run(...)`, which
    is ImageJ's spelling and **not a method on PyFiji's `IJ`** — the entry point is
    `executer.run`. Every ADR that discusses it writes `IJ.run`, correctly, about the Java;
    a document telling somebody what to type needs the other one.

    Scoped to `pyfiji.` qualified names in fenced blocks, because that is the part a reader
    copies. Prose about ImageJ's own API is not this test's business.
    """
    text = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "plugins.md"
            ).read_text(encoding="utf-8")
    import importlib
    import re

    imported = re.findall(r"from ((?:fijera|pyfiji)[\w.]*) import ([\w, ]+)", text)
    assert imported, "the document should show a third party what to import"
    names = {}                                                # attribute -> module
    for module_path, targets in imported:
        module = importlib.import_module(module_path)
        for target in (t.strip() for t in targets.split(",")):
            obj = getattr(module, target, None)
            assert obj is not None, f"{module_path}.{target} does not exist"
            names[target] = obj

    # Every `Thing.attribute(` the document tells the reader to call, for a `Thing` it also
    # told them to import.
    missing = []
    for owner, attribute in re.findall(r"\b([A-Za-z_]\w*)\.(\w+)\(", text):
        if owner in names and not hasattr(names[owner], attribute):
            missing.append(f"{owner}.{attribute}")
    assert not missing, f"docs/plugins.md names what does not exist: {sorted(set(missing))}"


def test_docs_plugins_md_never_calls_a_property():
    """**The first real customer copied the example and got `'bool' object is not callable`.**

    The test above only sees `Thing.attribute(` for a `Thing` the document told the reader to
    *import*. `dialog` is an **instance** — `dialog = GenericDialog("Count Blobs")` — so
    `dialog.was_canceled()` was outside its reach, and `was_canceled` is a `@property` here
    because ij1's getter has a side effect worth marking (reading it aborts the macro). The
    document said `dialog.was_canceled()`, which returns a `bool` and then calls it.

    Found by [#128](https://github.com/aseeber/PyFiji/issues/128) writing the port's dialog
    from this page, which is the thing a contract document cannot be checked by until
    somebody outside the repository reads it. Existing at all is the point: a name that
    exists but is spelled with the wrong *kind* of access is a class of defect a
    `hasattr` check cannot see, which is `CONTEXT.md`'s sixty-ninth caution — a control is
    only a control if something checks it.
    """
    import importlib
    import inspect
    import re

    text = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "plugins.md"
            ).read_text(encoding="utf-8")

    types = {}                                                # imported name -> class
    for module_path, targets in re.findall(r"from ((?:fijera|pyfiji)[\w.]*) import ([\w, ]+)", text):
        module = importlib.import_module(module_path)
        for target in (t.strip() for t in targets.split(",")):
            types[target] = getattr(module, target, None)

    # `name = SomeImportedClass(...)` — the instances the document builds for the reader.
    instances = {name: types[cls] for name, cls in
                 re.findall(r"^\s*(\w+)\s*=\s*(\w+)\(", text, re.M)
                 if cls in types and inspect.isclass(types[cls])}
    assert instances, "the document should show a third party building something"

    called = []
    for owner, attribute in re.findall(r"\b([A-Za-z_]\w*)\.(\w+)\(", text):
        cls = instances.get(owner)
        if cls is not None and isinstance(getattr(cls, attribute, None), property):
            called.append(f"{owner}.{attribute}()")
    assert not called, (
        f"docs/plugins.md calls a property, which returns its value and then calls that: "
        f"{sorted(set(called))}")


if __name__ == "__main__":                                   # pragma: no cover
    raise SystemExit(pytest.main([__file__, "-q"]))
