"""Naming the ImageJ directory: `--ijpath`, the plugins scan, and the fixture install.

Issue #75, the prefactor every read-live ticket on map #64 waits on. Three subjects
that only make sense together, so they are asserted together:

  1. **`prefs.set_home_dir`** — `Prefs.setHomeDir`'s one-separator strip, and the fact
     that the assignment is *unguarded*, which is where the ticket's own premise was
     backwards.
  2. **`menus.setup_plugins_and_macros_paths`** — every arm that can fire on this
     platform, including the one that answers `None` and is what a checkout with no
     install takes.
  3. **the fixture install** — `docs/wayfinder/ij-fixture/`, read through `--ijpath` on
     a machine that has never seen Fiji, with exact counts.

Tiers, in the sense ADR 0014 asks for:

  2. **against ij1's source**, which is all of it. There is no measurement to make: the
     subject is a path-building method, and `<fiji>` is the one thing
     `docs/wayfinder/command-effects.tsv` redacted by construction. `test_prefs.py`'s
     `test_the_effect_reference_measured_this_very_function` is the nearest tier 0
     claim in the repo and it asserts the trailing-separator *convention*, not a value.
  3. **against arithmetic**, for the identity this ticket discovered: rungs 1 and 2 of
     `Prefs.getImageJDir` cannot disagree on this platform, because every arm that
     assigns `Menus.ImageJPath` derives it from `Prefs.getHomeDir()` except the one
     the `plugins.dir` system property gates.

WHAT NONE OF THIS WITNESSES: a row. No jar row, LUT row or macro row is built yet —
that is what this ticket unblocks, not what it delivers. So `EXPECTED`'s
`config_leaves` is asserted here as a property of the *fixture's bytes* and not as a
count of anything on screen, and the test that does count rows belongs to the ticket
that builds them.
"""
import os
import pathlib
import sys
import zipfile

import pytest

from pyfiji.ij1 import ij, menus, prefs

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import ij_fixture as fx                                            # noqa: E402

SEP = ij.FILE_SEPARATOR


@pytest.fixture(autouse=True)
def fresh_launch():
    """`prefs.reset()` either side — a launch, which is the only unit ij1 has.

    Both ends, and not only after: the ImageJ directory is process-wide state, and a
    test that inherited a `--ijpath` from whatever ran before it would be asserting
    about a directory it never named. `reset` clears `menus`' three paths as well as
    of #75, which is exactly what makes this fixture sufficient.
    """
    prefs.reset()
    yield
    prefs.reset()


# -- Prefs.setHomeDir, Prefs.java:444-448 ---------------------------------------------


def test_the_flag_moves_the_imagej_directory():
    """TIER 2. `:447` is `ImageJDir = path`, and `:389` appends one separator, so
    `--ijpath X` makes `imagej_dir()` answer `X` plus a separator rather than the
    working directory's."""
    prefs.set_home_dir(r"D:\somewhere\Fiji.app")
    assert prefs.imagej_dir() == r"D:\somewhere\Fiji.app" + SEP
    assert prefs.imagej_dir() != os.getcwd() + SEP


def test_one_trailing_separator_comes_off_and_only_one():
    """TIER 2. `:445-446` is
    `if (path.endsWith(File.separator) || path.endsWith("/")) path =
    path.substring(0, path.length()-1)` — a single character, from the end.

    **A `rstrip` would strip both**, and the doubled case is the one
    `imagej_dir`'s drive-root note is about: ij1 answers `C:\\\\` from a launch at a
    drive root, and ADR 0005 reproduces that rather than tidying it. So this asserts
    the arithmetic, not the intent.
    """
    prefs.set_home_dir("D:" + SEP + "Fiji" + SEP)
    assert prefs.imagej_dir() == "D:" + SEP + "Fiji" + SEP
    prefs.reset()
    prefs.set_home_dir("D:" + SEP + "Fiji" + SEP + SEP)            # two
    assert prefs.imagej_dir() == "D:" + SEP + "Fiji" + SEP + SEP    # one left, plus :389


def test_a_forward_slash_path_is_stripped_too():
    """TIER 2. `:445`'s second test is `path.endsWith("/")`, which on Windows is not
    `File.separator` — it is there so a caller may hand over a forward-slash path, and
    a shell, a Makefile or a CI file all will."""
    prefs.set_home_dir("D:/Fiji.app/")
    assert prefs.imagej_dir() == "D:/Fiji.app" + SEP


def test_a_path_with_no_trailing_separator_is_untouched():
    """TIER 2. `:445`'s `if` has no `else`, so the ordinary case is a bare
    assignment and the strip must not fire on a name that merely contains a
    separator."""
    prefs.set_home_dir("D:" + SEP + "Fiji.app")
    assert prefs.imagej_dir() == "D:" + SEP + "Fiji.app" + SEP


def test_the_assignment_is_unguarded_so_it_beats_a_capture(tmp_path):
    """TIER 2, and **the ticket's own premise, corrected.** #75 said the flag
    *"has to be applied before the first ask or the capture wins"*. It cannot: the
    guard in ij1 is `Prefs.java:304`'s `if (ImageJDir==null)`, which guards the
    **capture**, and `setHomeDir`'s `:447` is a bare assignment that overwrites
    whatever is there.

    Asserted rather than merely written down, because the wrong version is the one a
    reader would implement — an `if _imagej_dir is None` around the assignment passes
    every other test in this file and fails only this one.
    """
    first = prefs.imagej_dir()                       # the capture happens here
    assert first == os.getcwd() + SEP
    prefs.set_home_dir(str(tmp_path))                # ...and is overwritten anyway
    assert prefs.imagej_dir() == str(tmp_path) + SEP


def test_what_the_ordering_actually_buys_is_where_the_prefs_file_is_found(tmp_path):
    """TIER 2, and **the real ordering claim**, since the capture one is false.

    `prefs.prefs_path`'s middle rung is the ImageJ directory (`Prefs.java:420-429`), so
    a `load` that ran *before* the flag would search the wrong directory for
    `IJ_Prefs.txt` and silently serve defaults. That is the observable, and it is why
    `__main__` applies `--ijpath` immediately after importing `prefs` and before
    `load` — where ij1 has it, `-ijpath` in `main` against `Prefs.load` in the
    constructor.

    The file is put somewhere the *first* rung cannot see, so the middle rung is the
    only one that can find it.
    """
    (tmp_path / prefs.PREFS_NAME).write_text(".menu.size=20\n", encoding="utf-8")
    assert prefs.prefs_path() != tmp_path / prefs.PREFS_NAME       # nothing said yet
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    assert prefs.prefs_path() == tmp_path / prefs.PREFS_NAME
    assert prefs.load() == tmp_path / prefs.PREFS_NAME


# -- Menus.setupPluginsAndMacrosPaths, Menus.java:1001-1060 ---------------------------


def _install(root, plugins=True, macros=True):
    """A directory shaped like an ImageJ install, to whatever depth the test wants."""
    if plugins:
        (root / "plugins").mkdir()
    if macros:
        (root / "macros").mkdir()
    return root


def test_the_ordinary_arm_gives_all_three_paths(tmp_path):
    """TIER 2. `:1021-1023` — `<dir>/plugins/`, `<dir>/macros/`, `<dir>/`, each ending
    in a separator, which is the convention every one of these three carries."""
    _install(tmp_path)
    prefs.set_home_dir(str(tmp_path))
    menus.setup_plugins_and_macros_paths()
    assert menus.plugins_path() == str(tmp_path) + SEP + "plugins" + SEP
    assert menus.macros_path() == str(tmp_path) + SEP + "macros" + SEP
    assert menus.imagej_path() == str(tmp_path) + SEP


def test_no_plugins_directory_leaves_two_of_the_three_none(tmp_path):
    """TIER 2, and **the branch a checkout with no install takes** — the ticket's
    fifth criterion.

    `:1025-1043`: the plugins path is not a directory, the fallback under `currentDir`
    is the same string and so is not either, the `plugins.dir` property is unreachable
    here, and `:1043` sets `ImageJPath = pluginsPath = null`. ij1's answer to a machine
    with no install is the short menu, not an error — so this is the state
    `--ijpath`-less PyFiji is in on any checkout, and no row may be built from it.
    """
    _install(tmp_path, plugins=False, macros=False)
    prefs.set_home_dir(str(tmp_path))
    menus.setup_plugins_and_macros_paths()
    assert menus.plugins_path() is None
    assert menus.imagej_path() is None
    assert menus.macros_path() is None


def test_that_is_the_state_of_a_plain_checkout(tmp_path, monkeypatch):
    """TIER 2. The same branch reached the way a real launch reaches it — no
    `--ijpath` at all, so the directory is `user.dir` and there is no `plugins/`
    beside it. The repo root has none either, which is what makes the assertion
    about PyFiji rather than about `tmp_path`.
    """
    monkeypatch.chdir(tmp_path)
    prefs.reset()                                    # a launch from here
    menus.setup_plugins_and_macros_paths()
    assert menus.plugins_path() is None
    assert not (pathlib.Path(fx.REPO) / "plugins").is_dir(), (
        "the repo root has grown a plugins/ directory, and this ticket's fifth "
        "criterion is about a checkout that has not")


def test_launching_from_inside_plugins_makes_that_the_tree(tmp_path):
    """TIER 2. `:1006-1007` — `currentDir.endsWith("plugins")` sets
    `ImageJPath = pluginsPath = currentDir + separator` and **leaves `macrosPath`
    unset**. The one arm of the four where the three fields do not share a parent
    directory, and the reason `macros_path` is documented as independently `None`-able.
    """
    inside = tmp_path / "plugins"
    inside.mkdir()
    prefs.set_home_dir(str(inside))
    menus.setup_plugins_and_macros_paths()
    assert menus.plugins_path() == str(inside) + SEP
    assert menus.imagej_path() == str(inside) + SEP
    assert menus.macros_path() is None


def test_a_plugins_tree_with_no_macros_folder_loses_only_the_macros_path(tmp_path):
    """TIER 2. `:1046-1051`, the macros fallback, ending in `macrosPath = null`. The
    plugins path is untouched by it, which is what makes the two fields independent
    rather than a pair."""
    _install(tmp_path, macros=False)
    prefs.set_home_dir(str(tmp_path))
    menus.setup_plugins_and_macros_paths()
    assert menus.macros_path() is None
    assert menus.plugins_path() == str(tmp_path) + SEP + "plugins" + SEP


def test_a_second_call_recomputes_rather_than_patching(tmp_path):
    """TIER 2. `:1002` nulls all three before any arm runs, so `addMenuBar` running
    again — `Help ▸ Refresh Menus` does — cannot leave a stale path behind. Modelled by
    moving the directory out from under it."""
    _install(tmp_path)
    prefs.set_home_dir(str(tmp_path))
    menus.setup_plugins_and_macros_paths()
    assert menus.plugins_path() is not None
    empty = tmp_path / "empty"
    empty.mkdir()
    prefs.set_home_dir(str(empty))
    menus.setup_plugins_and_macros_paths()
    assert menus.plugins_path() is None


def test_the_second_call_clears_the_macros_path_the_first_one_set(tmp_path):
    """TIER 2, and **`:1002` is only load-bearing on one path** — which the test above
    could not see, because in its arrangement every field is reassigned anyway.

    The exception is the `endsWith("plugins")` arm (`:1006-1007`): it sets `ImageJPath`
    and `pluginsPath` and never touches `macrosPath`, so with `:1002` deleted a rebuild
    that takes this arm keeps the **previous** launch's macros directory. Found by
    mutation — deleting `:1002` left the suite green until this existed, which is
    `CONTEXT.md`'s twelfth caution in reverse: the line does something, on exactly one
    of four paths.
    """
    _install(tmp_path)                               # has plugins/ and macros/
    prefs.set_home_dir(str(tmp_path))
    menus.setup_plugins_and_macros_paths()
    assert menus.macros_path() is not None
    inside = tmp_path / "plugins"                    # the arm that skips macrosPath
    prefs.set_home_dir(str(inside))
    menus.setup_plugins_and_macros_paths()
    assert menus.macros_path() is None, (
        "Menus.java:1002's nulling was skipped, so the previous launch's macros "
        "directory survived a rebuild")


def test_clear_paths_is_the_static_default_and_not_a_recompute(tmp_path):
    """TIER 2. `menus.clear_paths` is PyFiji's own — ij1's three fields start `null` on
    a fresh JVM and it has no process that outlives a launch. It must not be confused
    with `setup_plugins_and_macros_paths`, which also nulls them and then fills them
    in again from the current directory."""
    _install(tmp_path)
    prefs.set_home_dir(str(tmp_path))
    menus.setup_plugins_and_macros_paths()
    assert menus.imagej_path() is not None
    menus.clear_paths()
    assert (menus.imagej_path(), menus.plugins_path(), menus.macros_path()) == (
        None, None, None)


# -- Prefs.getImageJDir's rung 1, live for the first time -----------------------------


def test_rung_one_answers_ahead_of_rung_two(monkeypatch):
    """TIER 2, **and the assertion that the rung is really consulted.**
    `Prefs.java:382-391` is `String path = Menus.getImageJPath(); if (path==null) {…}
    else return path;` — so a non-`None` `ImageJPath` short-circuits the whole ladder,
    separator and all.

    The value is planted rather than produced, deliberately: every arm that produces
    one derives it from `getHomeDir()`, so a produced value could not tell rung 1 from
    rung 2. A planted one can, and that is what distinguishes *the rung is wired* from
    *the two happen to agree*.
    """
    monkeypatch.setattr(menus, "_imagej_path", "Z:" + SEP + "planted" + SEP)
    assert prefs.imagej_dir() == "Z:" + SEP + "planted" + SEP
    assert prefs.imagej_dir() != prefs.home_dir() + SEP


def test_rung_one_returns_the_path_verbatim_without_appending(monkeypatch):
    """TIER 2. `:391`'s `return path` is outside the `if`, so the separator is **not**
    appended on this rung — `ImageJPath` already carries one, from whichever arm of
    `setupPluginsAndMacrosPaths` set it. An implementation that appended anyway would
    double it, and only a planted value without one can catch that."""
    monkeypatch.setattr(menus, "_imagej_path", "Z:" + SEP + "no-separator")
    assert prefs.imagej_dir() == "Z:" + SEP + "no-separator"


@pytest.mark.parametrize("plugins,macros,inside", [
    (True, True, False),          # the ordinary arm, :1021-1023
    (True, False, False),         # the macros fallback, :1046-1051
    (False, False, False),        # ImageJPath = null, :1043 — rung 1 declines
    (False, False, True),         # launched from inside plugins, :1006-1007
])
def test_the_two_rungs_cannot_disagree_on_this_platform(tmp_path, plugins, macros,
                                                        inside):
    """TIER 3 — the identity this ticket found, over every arm that can fire.

    Rung 1 is live now, and it still cannot change the answer: **every arm of
    `setupPluginsAndMacrosPaths` that assigns `ImageJPath` derives it from
    `Prefs.getHomeDir()`** (`:1007`, `:1023`, `:1027`), the field rung 2 reads, and
    `:1043` sets it to `null` so rung 1 declines. The only arm that would differ is
    `:1037`'s `f.getParent()`, reached solely through the `plugins.dir` system
    property, which Python has no equivalent of.

    So this is a **property**, not a coincidence, and it is the reason `imagej_dir`'s
    docstring says making the rung live buys an honest ladder rather than a different
    answer. An arm added later that broke it would fail here — which is the point of
    asserting a property one believes cannot break.
    """
    root = tmp_path / "plugins" if inside else tmp_path
    root.mkdir(exist_ok=True)
    _install(root, plugins=plugins, macros=macros)
    prefs.set_home_dir(str(root))
    before = prefs.imagej_dir()                      # rung 2: Menus has not run
    menus.setup_plugins_and_macros_paths()
    assert prefs.imagej_dir() == before              # rung 1, or rung 2 again


def test_home_dir_has_no_trailing_separator_and_imagej_dir_does(tmp_path):
    """TIER 2. The whole of `Prefs.getHomeDir`'s javadoc (`:374-375`): the two methods
    differ in exactly this, which is why `setupPluginsAndMacrosPaths` can concatenate
    `+ File.separator + "plugins"` onto the one it reads."""
    prefs.set_home_dir(str(tmp_path))
    assert prefs.home_dir() == str(tmp_path)
    assert prefs.imagej_dir() == str(tmp_path) + SEP


def test_home_dir_captures_rather_than_answering_none(monkeypatch, tmp_path):
    """TIER 2, and the **declared divergence** `home_dir`'s docstring names. ij1
    returns the raw field and could return `null`; `Prefs.load` fills it at `:304-305`
    before `Menus` exists, so ij1 never sees that. PyFiji can — `--no-prefs` skips
    `load` — so the capture is here.

    The consequence is the point of the test: without it,
    `setup_plugins_and_macros_paths` would take `:1004-1005`'s early return and
    `python -m pyfiji --no-prefs` would answer every jar, LUT and macro row with
    silence.
    """
    monkeypatch.chdir(tmp_path)
    prefs.reset()                                    # nothing loaded, nothing asked
    assert prefs.home_dir() == str(tmp_path)         # not None
    _install(tmp_path)
    menus.setup_plugins_and_macros_paths()
    assert menus.plugins_path() is not None, (
        "the early return at Menus.java:1004-1005 fired, which it must not: "
        "--no-prefs would then empty the menu")


# -- IJ.getDirectory's two new arms ---------------------------------------------------


def test_the_facade_answers_plugins_and_macros_from_the_scan(tmp_path):
    """TIER 2. `IJ.java:1868-1871` — `Menus.getPlugInsPath()` and
    `Menus.getMacrosPath()`, through `addSeparator` at `:1911` which leaves an
    already-separated path alone."""
    _install(tmp_path)
    prefs.set_home_dir(str(tmp_path))
    menus.setup_plugins_and_macros_paths()
    assert ij.get_directory("plugins") == str(tmp_path) + SEP + "plugins" + SEP
    assert ij.get_directory("MACROS") == str(tmp_path) + SEP + "macros" + SEP


def test_those_arms_return_none_for_ij1s_own_null(tmp_path):
    """TIER 2, and the distinction `get_directory`'s docstring keeps `NotTranscribed`
    for: **`None` here is ij1's answer**, not *"PyFiji has not built this"*.
    `addSeparator`'s `if (path==null) return null` (`:1918-1919`) passes the null
    straight through, and these are the first arms in this function that can reach it.
    """
    _install(tmp_path, plugins=False, macros=False)
    prefs.set_home_dir(str(tmp_path))
    menus.setup_plugins_and_macros_paths()
    assert ij.get_directory("plugins") is None
    assert ij.get_directory("macros") is None


def test_the_luts_arm_is_built_now_and_answers_off_the_shared_directory(tmp_path):
    """TIER 2, and **the test that had to move when #70 took the arm.**

    This asserted a refusal through #46 and #75, both of which declined `"luts"` on the
    same rule — *an arm taken for free is how a scope grows a rung nobody measured*. #70
    is the ticket that needs it: `Menus.addLuts` is its only ij1 caller (`:493`), and 36
    `Image ▸ Lookup Tables` rows come out of the directory it returns. A refusal that says
    *"deliberately not taken"* is honest only while nobody has taken it, so the test says
    so out loud rather than being quietly deleted.

    `:1872-1877` is `Prefs.getImageJDir() + "luts" + File.separator`, so this asserts the
    two things that reading gives: it is built on the **shared** directory notion rather
    than on its own, and its `None` is ij1's own for an ImageJ directory that was not
    found.
    """
    _install(tmp_path)
    prefs.set_home_dir(str(tmp_path))
    menus.setup_plugins_and_macros_paths()
    assert ij.get_directory("luts") == str(tmp_path) + ij.FILE_SEPARATOR + "luts" \
        + ij.FILE_SEPARATOR
    # Built on the shared notion, not on a second one: moving `prefs.imagej_dir` moves
    # this. Equality against the literal above alone cannot tell those apart, which is
    # the argument `test_the_facade_really_delegates_rather_than_recomputing` makes for
    # the `"imagej"` arm.
    assert ij.get_directory("luts").startswith(prefs.imagej_dir())


def test_the_luts_arm_is_none_when_there_is_no_imagej_directory(monkeypatch):
    """TIER 2. `:1874` and `:1876-1877` — `if (ijdir!=null) … else dir = null`.

    **A third shape of `None` in this method**, beside `"plugins"` and `"macros"`, and all
    three mean *ij1 has no such directory* rather than *PyFiji has not built this*. That
    distinction is the whole reason the ten unbuilt arms raise instead."""
    monkeypatch.setattr(prefs, "imagej_dir", lambda: None)
    assert ij.get_directory("luts") is None


# -- the fixture install, docs/wayfinder/ij-fixture/ ----------------------------------


def test_the_committed_fixture_is_this_repos_own_bytes():
    """TIER 2, and **the provenance proof, not a staleness guard.** Every byte under
    `docs/wayfinder/ij-fixture/` is written by `tools/ij_fixture.py`, so rebuilding it
    and comparing digests is what "no third-party bytes" *means* here — the ticket's
    fourth criterion. `ZIP_STORED` and a fixed 1980 timestamp are what make the
    comparison possible at all; deflate's output is a property of the installed zlib.
    """
    assert fx.check() == []


def test_the_fixture_holds_exactly_what_the_reader_will_be_asked_to_find():
    """TIER 2. The counts, off the tree rather than off a comment — `EXPECTED` has one
    home and a test that read the numbers out of a docstring would be an expectation
    moving with its subject (`CONTEXT.md`'s twenty-ninth caution).

    Counted here because the reader does not exist yet: no jar row is built until the
    ticket that builds it, and these are the numbers that ticket will assert on screen.
    """
    tree = fx.tree()
    jars = [p for p in tree if p.startswith("plugins/") and p.endswith(".jar")]
    assert len(jars) == fx.EXPECTED["jars"]

    with_config, leaves, separators, skipped = 0, 0, 0, 0
    for jar in jars:
        with zipfile.ZipFile(fx.ROOT / jar) as z:
            names = z.namelist()
            if "plugins.config" not in names:
                continue                             # installJarPlugins' `is==null`
            with_config += 1
            text = z.read("plugins.config").decode()
        for line in text.splitlines():
            if len(line) < 3 or line.startswith("#"):        # Menus.java:749
                skipped += 1
            elif '"-"' in line:                             # addPluginItem, :516-518
                separators += 1
            else:
                leaves += 1
    assert with_config == fx.EXPECTED["jars_with_config"]
    assert leaves == fx.EXPECTED["config_leaves"]
    assert separators == fx.EXPECTED["config_separators"]
    assert skipped == fx.EXPECTED["config_skipped"]

    luts = [p for p in tree if p.startswith("luts/") and p.endswith(".lut")]
    assert len(luts) == fx.EXPECTED["luts"]
    assert all(len(tree[p]) == 768 for p in luts), "a .lut is 256 reds, greens, blues"
    assert len([p for p in tree if p.startswith("macros/")]) == fx.EXPECTED[
        "macro_files"]


def test_the_plugin_directory_holds_what_the_plugin_reader_will_be_asked_to_find():
    """TIER 2, and the same argument one artifact along —
    [#99](https://github.com/aseeber/PyFiji/issues/99)'s plugin directory as **bytes**.

    Counted here beside the jars because this file owns the fixture's shape and
    `tests/test_plugins.py` owns the reader; the numbers have one home either way, which is
    `EXPECTED`. `plugin_skipped` is the same `Menus.java:749` floor the jar configs meet —
    §3's promise is the whole format, `#` comments included, which is where ADR 0020's #98
    addendum sends a plugin's provenance.
    """
    tree = fx.tree()
    under = [p for p in tree if p.startswith(f"plugins/{fx.PLUGIN_DIR}/")]
    modules = [p for p in under if p.endswith(".py")]
    assert len(modules) == fx.EXPECTED["plugin_modules"]
    assert len(under) == fx.EXPECTED["plugin_modules"] + 1, "the modules and one declaration"

    text = tree[f"plugins/{fx.PLUGIN_DIR}/pyfiji.config"].decode()
    leaves, separators, skipped = 0, 0, 0
    for line in text.splitlines():
        if len(line) < 3 or line.startswith("#"):                  # Menus.java:749
            skipped += 1
        elif '"-"' in line:
            separators += 1
        else:
            leaves += 1
    assert leaves == fx.EXPECTED["plugin_leaves"]
    assert separators == fx.EXPECTED["plugin_separators"]
    assert skipped == fx.EXPECTED["plugin_skipped"]
    assert sum("NoSuchClass" in line for line in text.splitlines()) == fx.EXPECTED[
        "plugin_absent"], "one declaration names a class that is not there, on purpose"

    # **The modules import each other relatively**, which is the case ADR 0020 §1 chose a
    # directory for and the one thing a single-module fixture could not witness.
    assert "from . import helper" in tree[f"plugins/{fx.PLUGIN_DIR}/rows.py"].decode()

    # **And the declaration names a dependency nobody has**, per ADR 0020's #119 addendum.
    # It is here to be *ignored*: `plugin_leaves` above is unconditional, so this file
    # asserts in the same breath that the line exists and that it changes nothing. The
    # reader's side is `tests/test_plugins.py`, where all five rows install regardless.
    assert "# Requires: ImageJ 1.54p, a_plugin_nobody_has" in text


def test_the_plugins_own_py_files_are_also_in_ij1s_macro_scan():
    """TIER 2. **ADR 0020 §2's discriminator, with both readings of the same bytes
    present at once.**

    `validMacroName` accepts a `.py` outright (`Menus.java:1151-1154`) and
    `checkSubdirectory` collects one level down — so the plugin's two modules land in
    `Menus.macroFiles` exactly as Fiji's `Examples/chess_.py` does. They have no row,
    because `installMacros()` is never called; and they *do* have rows, through the
    declaration above them. Which is the whole of §2: *"A `.py` named by a `pyfiji.config`
    is a PyFiji plugin. A `.py` with no declaration above it is a Jython script."*

    Asserted rather than argued because it looks like a defect until it is read twice.
    """
    prefs.set_home_dir(str(fx.ROOT))
    menus.reset_menu_bar()
    menus.setup_plugins_and_macros_paths()
    menus.get_plugins()
    found = sorted(n for n in (menus._macro_files or []) if n.endswith(".py"))
    assert found == [f"{fx.PLUGIN_DIR}/helper.py", f"{fx.PLUGIN_DIR}/rows.py"], found
    assert menus.macro_count() == 0, "installMacros stays uncalled, so no row comes of it"


def test_the_two_lut_names_exercise_both_sides_of_addLuts_underscore_rule():
    """TIER 2. `Menus.addLuts`, `Menus.java:505-506`:
    `if (name.contains("_") && !name.contains(" ")) name = name.replace("_", " ")`.
    Two `.lut` files rather than one because a single name cannot be on both sides of
    an `&&`, and the fixture exists to make a reader's branches reachable."""
    names = [p[len("luts/"):-len(".lut")] for p in fx.tree()
             if p.startswith("luts/") and p.endswith(".lut")]
    underscore = [n for n in names if "_" in n and " " not in n]
    spaced = [n for n in names if " " in n]
    assert len(underscore) == 1 and len(spaced) == 1, names


def test_the_fixture_reads_as_an_install_through_the_flag():
    """TIER 2, **and the ticket's fourth criterion end to end**: a machine that has
    never seen Fiji points `--ijpath` at committed bytes and gets a plugins path, a
    macros path and a non-`None` `ImageJPath`.

    Which is the middle tier ADR 0017 split out. The vendored floor cannot do this —
    it has no jars — and this desktop's install can only do it on this desktop.
    """
    prefs.set_home_dir(str(fx.ROOT))
    menus.setup_plugins_and_macros_paths()
    assert menus.plugins_path() == str(fx.ROOT) + SEP + "plugins" + SEP
    assert menus.macros_path() == str(fx.ROOT) + SEP + "macros" + SEP
    assert menus.imagej_path() == str(fx.ROOT) + SEP
    assert ij.get_directory("imagej") == str(fx.ROOT) + SEP
    found = sorted(p.name for p in pathlib.Path(menus.plugins_path()).iterdir())
    # **The three jars plus one plugin directory**, which is what
    # [#99](https://github.com/aseeber/PyFiji/issues/99) added. Spelled as the two sources
    # rather than as a literal list, so a fixture that gained a second plugin would move
    # this expectation by moving the tool it comes from.
    assert found == sorted([*fx.JARS, fx.PLUGIN_DIR]), found


def test_git_is_told_not_to_rewrite_the_fixtures_line_endings():
    """TIER 2, and a **tripwire on somebody else's clone.**

    The comparison above is byte-for-byte, and this repo is developed with
    `core.autocrlf=true`. Without a `.gitattributes` rule the tree's text files — the
    `README.md`, the macro, the notes beside the LUTs — are checked out with CRLF, so
    `--check` fails on every fresh clone while passing on the machine that built the
    fixture. Caught before it could bite, and asserted here because deleting the rule
    is silent: the working tree of whoever deletes it still holds the LF bytes.
    """
    rules = (pathlib.Path(fx.REPO) / ".gitattributes").read_text(encoding="utf-8")
    assert "docs/wayfinder/ij-fixture/** -text" in rules


def test_the_fixture_is_not_the_other_thing_called_a_fixture():
    """TIER 2, and the one word doing two jobs — `CONTEXT.md`'s **Fixture** entry.

    `tools/fixture.py` points at 1.6 GB that is deliberately **not** committed and
    whose callers skip and say why when it is absent. This one is committed and may
    never be skipped over. Asserted because the two are one import away from each
    other and the failure mode of confusing them is a test that quietly measures
    nothing.
    """
    import fixture
    assert fx.ROOT.is_dir(), "the synthetic install is committed and must be present"
    assert fixture.LOCAL_FILE.name == "fixture.local"
    assert not (fx.ROOT / "fixture.local").exists()
    gitignore = (pathlib.Path(fx.REPO) / ".gitignore").read_text(encoding="utf-8")
    assert "fixture.local" in gitignore
    assert "ij-fixture" not in gitignore, (
        "the synthetic install must be committed — that is the whole difference "
        "between it and tools/fixture.py's pointer")


# -- the entry point ------------------------------------------------------------------


def test_the_entry_point_parses_the_flag():
    """TIER 2. `--ijpath` is on the parser, so `python -m pyfiji --ijpath DIR` is a
    launch and not a usage error. One dash in ij1 (`ImageJ.java:741`), two here for
    consistency with every other option on this parser — see `__main__`'s docstring.
    """
    from pyfiji import __main__ as entry
    with pytest.raises(SystemExit):                  # --help, so no window opens
        entry.main(["--help"])
    src = pathlib.Path(entry.__file__).read_text(encoding="utf-8")
    assert '"--ijpath"' in src


def test_building_the_menu_bar_runs_the_scan(app):
    """TIER 2, and **the other half of the wiring** — a flag nothing acts on moves
    nothing.

    `Menus.java:109` calls `setupPluginsAndMacrosPaths()` as the opening statement of
    `addMenuBar`, before a single row is added, so PyFiji's `_build_menus` calls it in
    the same position. Asserted by building a real main window with the flag already
    applied and nothing else having run the scan: the paths exist afterwards, which they
    could not if the call site were missing.

    Not shown — `conftest.py`'s rule: widgets are constructed and never `show()`n.
    """
    from pyfiji.ui.main_window import MainWindow
    prefs.set_home_dir(str(fx.ROOT))
    menus.clear_paths()
    assert menus.plugins_path() is None              # nothing has scanned yet
    MainWindow()
    assert menus.plugins_path() == str(fx.ROOT) + SEP + "plugins" + SEP
    assert menus.imagej_path() == str(fx.ROOT) + SEP


def test_the_entry_point_applies_the_flag_before_loading_the_preferences():
    """TIER 2, the ordering claim, **asserted on the two call sites and not on prose.**

    A SOURCE-ORDER TEST, which needs its reason: `main` ends in `app.exec()`, so a test
    cannot run it and then look at what happened — the observable is the *order of two
    statements*, and the honest way to check that is to read them.

    It is the exact call expressions and not the function names, which is the whole
    correction mutation found: the first version searched for `set_home_dir`, matched
    the **comment** four lines above the call, and stayed green with the two statements
    swapped. An identifier that appears in prose as well as in code cannot order
    anything (`CONTEXT.md`'s twenty-ninth caution, on an expectation moving with its
    subject).

    What breaks if the order goes: `prefs.load` asks `prefs_path`, whose middle rung is
    the ImageJ directory, so a `load` that ran first would search the *working*
    directory for `IJ_Prefs.txt` and silently serve defaults — the observable
    `test_what_the_ordering_actually_buys_is_where_the_prefs_file_is_found` asserts
    directly, one layer down.
    """
    from pyfiji import __main__ as entry
    src = pathlib.Path(entry.__file__).read_text(encoding="utf-8")
    flag = src.index("prefs.set_home_dir(args.ijpath)")
    load = src.index("loaded = prefs.load()")
    assert flag < load, (
        "the flag is applied after load — prefs_path's middle rung would search the "
        "wrong directory for IJ_Prefs.txt")
