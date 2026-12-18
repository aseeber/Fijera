"""`ij.plugin.BrowserLauncher`: four rows, one method, and an argument that was wrong — #158.

These four rows have exactly one observable and #156 is what established that: the effect is
outside the JVM and unmeasurable, so *"the rows close on the argument they hand the boundary,
resolved at build time, plus a citation"*. This file asserts that argument three ways — against
ij1's source, against the measured inventory, and as the argument vector the door is actually
handed — because for a row like this there is nothing else to assert.

**And one of the four was wrong.** `Dev. Resources...` was registered on
`https://wsr.imagej.net/developer/index.html`; ij1 builds `IJ.URL2+"/developer/index.html"` and
`IJ.URL2` is `http://imagej.net/ij`. Nothing was red, because the row was unbuilt and an unbuilt
row's argument is read by nothing. `tests/test_command_registry.py`'s entry-for-entry comparison
is the check that would have caught it and now does.
"""
from __future__ import annotations

import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs

from pyfiji.ij1 import browser_launcher, executer, outside
from pyfiji.ij1.ij import IJ, URL2

JAVA = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
        / "ImageJ-1.54p" / "ij" / "plugin"
        / "BrowserLauncher.java").read_text(encoding="utf-8")

#: `openURL`'s body alone, so a pattern cannot match the class javadoc above it.
OPEN_URL = JAVA.split("public static void openURL(String url)")[1]

#: What the measured menu recorded for each of the four labels — `arg`, not `entry`, so the
#: comparison is against the string ij1 handed `run` rather than against the props text.
MEASURED = {r["label"]: r["arg"] for r in cs.leaves()
            if r["klass"] == "ij.plugin.BrowserLauncher"}


@pytest.fixture(autouse=True)
def _windows(monkeypatch):
    """Every test here drives the Windows arm unless it says otherwise.

    ADR 0001 pins a Windows Fiji, so this is the arm PyFiji is measured against — but pinning it
    rather than inheriting `sys.platform` is what lets the other two arms be tested at all, and
    it keeps the argument-vector assertions the same on a CI box that is not Windows.
    """
    monkeypatch.setattr(IJ, "is_windows", lambda: True)
    monkeypatch.setattr(IJ, "is_macintosh", lambda: False)
    monkeypatch.setattr(IJ, "is_linux", lambda: False)


# ------------------------------------------------------ tier 1: the argument, three ways

def test_the_four_arguments_are_ij1s_own_and_the_inventory_says_so():
    """The row-level fact these four rows *are*, checked against the measured menu.

    `Dev. Resources...` is the one that was wrong, and the assertion that catches it is not the
    literal — it is that PyFiji's declared argument equals what Fiji's own menu carries. A test
    written against a string copied out of `menus.py` would have passed on the wrong URL, which
    is how the wrong URL survived.
    """
    assert MEASURED, "no measured BrowserLauncher rows, so this asserts nothing"
    # **The fifth row is named rather than filtered.** `Plugins ▸ Bio-Formats ▸ Help` is in the
    # measured inventory because the inventory was taken with an install, and it is not in
    # `MENU_ROWS` because both halves of it belong to that install — `MENU_ANY_ARGUMENT` is what
    # answers it, and the two tests below are its own
    # ([#181](https://github.com/aseeber/PyFiji/issues/181)). A `!=` that silently dropped it
    # would be this file quietly agreeing that the class has four rows.
    assert len(MEASURED) == 5
    jar_row = {"Help": "https://docs.openmicroscopy.org/latest/bio-formats/users/index.html"}
    assert {k: v for k, v in MEASURED.items() if k in jar_row} == jar_row
    assert browser_launcher.MENU_ROWS == {k: v for k, v in MEASURED.items() if k not in jar_row}
    assert browser_launcher.MENU_ROWS["Dev. Resources..."] == \
        "http://imagej.net/ij/developer/index.html"


def test_the_built_url_is_built_from_the_constant_and_not_from_a_copy_of_it():
    """`Menus.java:245` is `IJ.URL2+"/developer/index.html"`, so the module concatenates.

    The point is not the value; it is that there is one place the host lives. `IJ.URL2` is
    `IJ.java:48` and `ij1/ij.py` had it right while `menus.py` carried a hand-copied string with
    a citation to `IJ.java:99` — a line that holds nothing of the kind. Reading the constant is
    what makes the two impossible to disagree.
    """
    assert URL2 == "http://imagej.net/ij"
    assert browser_launcher.MENU_ROWS["Dev. Resources..."] == URL2 + "/developer/index.html"
    assert "wsr.imagej.net" not in browser_launcher.MENU_ROWS["Dev. Resources..."]
    # The other two are literals in ij1's own source, so they are asserted as such: `IJ.URL2` is
    # *not* the root of every help row, which is the fact a tidier port would flatten.
    for label in ("Macro Functions...", "Release Notes..."):
        assert browser_launcher.MENU_ROWS[label].startswith("https://wsr.imagej.net/")


def test_the_empty_argument_is_a_value_and_becomes_the_home_page():
    """`ImageJ Website...` carries no argument, and `:62-63` is where that becomes a URL.

    A port treating `""` as *unset* would open nothing for this row and look correct on the
    other three — which is why the substitution is asserted at the door rather than on the
    declaration.
    """
    assert browser_launcher.MENU_ROWS["ImageJ Website..."] == ""
    executer.run("ImageJ Website...")
    handoff, = outside.HANDOFFS
    assert handoff.argv == ("rundll32", "url.dll,FileProtocolHandler", URL2)


@pytest.mark.parametrize("label", browser_launcher.BUILT_LABELS)
def test_every_row_hands_the_process_door_ij1s_own_command(label):
    """The whole of what a `NO INSTRUMENT` row can be asserted on, per row.

    `rundll32 url.dll,FileProtocolHandler <url>` (`:92`), tokenised the way
    `Runtime.exec(String)` tokenises it, waited on the way `:98-100` waits, and citing the lines
    that do both.
    """
    executer.run(label)
    handoff, = outside.HANDOFFS
    expected = browser_launcher.MENU_ROWS[label] or URL2
    assert handoff.door == "process"
    assert handoff.argv == ("rundll32", "url.dll,FileProtocolHandler", expected)
    assert handoff.waits is True, "ij1 waits here, and its reason is a comment above :98"
    assert handoff.cite == "BrowserLauncher.java:95,98-100"


# ------------------------------------------------------------- tier 2: the arms of openURL

def test_the_two_static_entry_points_report_failure_differently():
    """`run` swallows the `IOException` (`:64-65`) and `open` returns its message (`:76-77`).

    Both are ij1's, and the pair is why `HANDOFFS` exists: with the exception thrown away there
    is no other evidence that `run` asked for anything at all. So the swallow is asserted *and*
    the request is still visible, which a `pytest.raises` could not do.
    """
    def refuse(handoff):
        raise OSError("no browser")

    outside.PERFORM = refuse
    try:
        browser_launcher.BrowserLauncher().run("http://x")          # :64-65, no raise
        assert len(outside.HANDOFFS) == 1, "swallowed, and still recorded"
        assert browser_launcher.BrowserLauncher.open("http://x") == "no browser"
    finally:
        outside.PERFORM = lambda handoff: 0
    assert browser_launcher.BrowserLauncher.open("http://x") == "", "`:79`, on success"


def test_the_static_error_flag_is_read_and_never_written():
    """`private static boolean error` (`:56`) and `if (error) return` (`:61`).

    Nothing in 1.54p assigns it, which is asserted off the Java rather than claimed: a field
    with a reader and no writer is exactly the shape a port drops, and dropping it would leave
    `:61` uncited. Set here to prove the branch is the one ij1 wrote.
    """
    assert re.search(r"private static boolean error;", JAVA)
    assert len(re.findall(r"\berror\s*=", JAVA)) == 0, "no writer anywhere in the class"
    browser_launcher.error = True
    try:
        browser_launcher.BrowserLauncher().run("http://x")
        assert outside.HANDOFFS == [], ":61 returns before the door"
    finally:
        browser_launcher.error = False


def test_the_mac_arm_delegates_through_run_macro_exec_open(monkeypatch):
    """`:89-90` is `IJ.runMacro("exec('open', getArgument())", url)` via the interpreter."""
    monkeypatch.setattr(IJ, "is_windows", lambda: False)
    monkeypatch.setattr(IJ, "is_mac_osx", lambda: True)
    browser_launcher.open_url("http://x")
    assert outside.HANDOFFS == [
        outside.Handoff("process", ("open", "http://x"), False, "Functions.java:5210"),
    ]


def test_functions_do_exec_guards_open_rewrite_by_windows(monkeypatch):
    """`Functions.java:5195-5215`: `exec("open", url)` rewrites only when `IJ.is_windows()`."""
    from pyfiji.ij1.interpreter import Interpreter

    # Default fixture sets IJ.is_windows() -> True
    Interpreter().run('exec("open", "http://example.com");')
    # Non-Windows path preserves ["open", url]
    monkeypatch.setattr(IJ, "is_windows", lambda: False)
    Interpreter().run('exec("open", "http://example.com");')

    assert outside.HANDOFFS == [
        outside.Handoff(
            "process",
            ("cmd", "/c", "start", "http://example.com"),
            False,
            "Functions.java:5210",
        ),
        outside.Handoff(
            "process",
            ("open", "http://example.com"),
            False,
            "Functions.java:5210",
        ),
    ]


def test_the_linux_arm_probes_ij1s_eight_browsers_in_ij1s_order(monkeypatch):
    """`:109-120` — eight `which` probes that wait for a status, then the browser, which does not.

    The list is read out of the Java rather than typed here, so an ij1 upgrade that adds a
    browser fails this test instead of leaving it asserting a stale order. Two exits on one arm,
    which is the reason `runtime_exec` takes a `waits` at all.
    """
    monkeypatch.setattr(IJ, "is_windows", lambda: False)
    ij1_browsers = re.search(r"String\[\] browsers = \{([^}]*)\}", OPEN_URL).group(1)
    expected = tuple(re.findall(r'"([^"]+)"', ij1_browsers))
    assert len(expected) == 8

    # `which` answers non-zero until the third, so the loop's stop condition is exercised rather
    # than assumed: a `break` that never fired would look identical on a first-hit stand-in.
    outside.PERFORM = lambda handoff: 0 if handoff.argv[1] == expected[2] else 1
    try:
        browser_launcher.open_url("http://x")
    finally:
        outside.PERFORM = lambda handoff: 0
    probes = [h.argv for h in outside.HANDOFFS if h.argv[0] == "which"]
    assert probes == [("which", b) for b in expected[:3]], "stops at the first that answers 0"
    assert all(h.waits for h in outside.HANDOFFS if h.argv[0] == "which")
    launch, = [h for h in outside.HANDOFFS if h.argv[0] != "which"]
    assert launch.argv == (expected[2], "http://x")
    assert launch.waits is False, ":120 does not wait, and :113-115 does"


def test_the_linux_arm_with_no_browser_at_all_is_an_error_and_no_launch(monkeypatch):
    """`:117-118` — `IJ.error("BrowserLauncher", "Could not find a browser")`.

    ij1's own words, and the title is what makes it abort a macro (`IJ.error`'s `:843`), so the
    two-argument form is transcribed rather than collapsed.
    """
    monkeypatch.setattr(IJ, "is_windows", lambda: False)
    outside.PERFORM = lambda handoff: 1
    before = len(IJ.logs)
    try:
        browser_launcher.open_url("http://x")
    finally:
        outside.PERFORM = lambda handoff: 0
    assert IJ.logs[before:] == ["<<error>> BrowserLauncher: Could not find a browser"]
    assert [h for h in outside.HANDOFFS if h.argv[0] != "which"] == []


def test_the_windows_2000_branch_is_dead_here_and_transcribed_anyway(monkeypatch):
    """`:93-94` — a different DLL for `Windows 2000`, and a divergence that cannot bite.

    Java 8's `os.name` on this Windows 11 box is **"Windows 10"**, measured under the bundled
    JRE, because Windows 11 reports major version 10; Python's `platform.release()` says `"11"`.
    So `_os_name()` cannot reproduce Java's string — and the only test ij1 makes of it is a
    `"Windows 2000"` prefix, false for both, which is what makes the divergence declarable
    instead of a defect. The branch is driven here so that the transcription is exercised rather
    than merely present.
    """
    assert not browser_launcher._os_name().startswith("Windows 2000")
    browser_launcher.open_url("http://x")
    monkeypatch.setattr(browser_launcher, "_os_name", lambda: "Windows 2000 Professional")
    browser_launcher.open_url("http://x")
    modern, legacy = outside.HANDOFFS
    assert modern.argv[1] == "url.dll,FileProtocolHandler"
    assert legacy.argv[1] == "shell32.dll,ShellExec_RunDLL"


def test_the_parameter_is_named_theurl_which_is_why_157_exists():
    """One of the nine spellings #157 measured across the 155 classes that back a row.

    Read off the Java, because the claim is about ij1 and not about this module: a dispatch gate
    hardcoded to the name `arg` read this class as having no argument test at all, and this is
    the class that shape is easiest to see on — `run(String theURL)` with one caller per row.
    """
    assert "public void run(String theURL)" in JAVA


# ------------------------------- the fifth row: declared by its class, tiers 1 and 3

#: ADR 0017 §6's third tier. Same constant and same spelling as `tests/test_menus.py`'s.
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")

#: The label the install's `plugins.config` draws, and it is generic on purpose — a row whose
#: label is `Help` is exactly the shape no module can safely claim by label.
INSTALL_ROW = "Help"


def _jars_own_url():
    """The URL out of the jar's own `plugins.config`, parsed with nothing of PyFiji's.

    An independent oracle, which is the whole point: `menus.get_commands()` is PyFiji's
    reading of this file, so asserting the registry against it would be the registry checked
    against itself. `zipfile` and `str.partition` are the only readers here.
    """
    import zipfile

    for jar in sorted((FIJI_APP / "plugins").glob("*.jar")):
        try:
            text = zipfile.ZipFile(jar).read("plugins.config").decode("utf-8", "replace")
        except (KeyError, zipfile.BadZipFile, OSError):
            continue
        for line in text.splitlines():
            if "ij.plugin.BrowserLauncher(" not in line:
                continue
            return jar.name, line.partition('BrowserLauncher("')[2].rpartition('")')[0]
    return None, None


def test_the_fifth_rows_url_is_in_no_source_file_because_nothing_may_declare_it():
    """Tier 1, and it is the assertion that keeps #158 from being re-committed.

    #158's defect was an argument *written out from a reading* on a row nothing could check,
    and for a row that crosses out of the JVM the argument is the whole of the observable. The
    install's URL is another project's to change, so the only safe place for it is the entry —
    and the way to say that as a test is that the string appears nowhere in `src/`. Asserting
    `"Help" not in MENU_ROWS` would not say it: nothing stops an edit adding the pair somewhere
    else and passing.
    """
    url = MEASURED[INSTALL_ROW]
    assert url.startswith("https://docs.openmicroscopy.org/"), "the measured row moved"
    src = pathlib.Path(__file__).resolve().parent.parent / "src"
    holding = [p.relative_to(src).as_posix() for p in src.rglob("*.py")
               if url in p.read_text(encoding="utf-8")]
    assert holding == [], f"{url} is declared in {holding}; it belongs to the install"
    assert INSTALL_ROW not in browser_launcher.MENU_ROWS
    assert INSTALL_ROW not in browser_launcher.BUILT_LABELS
    # And the declaration that answers it instead names the class all five measured rows carry.
    assert browser_launcher.MENU_ANY_ARGUMENT == "ij.plugin.BrowserLauncher"
    assert executer.ANY_ARGUMENT[browser_launcher.MENU_ANY_ARGUMENT] is \
        browser_launcher.MENU_COMMAND


def test_the_install_only_row_hands_the_door_the_jars_own_url():
    """Tier 3: the row runs, and the URL it carries came from the jar rather than from here.

    Skips and says why with no install, which is `tools/fixture.py`'s rule — a green tick that
    measured nothing is worse than a skip. The registry has to be rebuilt because the label
    does not exist on the vendored floor at all: `register_menu_rows` is callable more than
    once for exactly this reason, and `conftest.py` restores what this perturbs.
    """
    from pyfiji.ij1 import prefs

    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6 needs one, and this "
                    f"row exists only when a jar's plugins.config has been read")
    jar, url = _jars_own_url()
    assert url, f"no ij.plugin.BrowserLauncher row in any plugins.config under {FIJI_APP}"
    prefs.set_home_dir(str(FIJI_APP))
    prefs.load()
    executer.register_menu_rows()
    factory, arg = executer.COMMANDS[INSTALL_ROW]
    assert factory is browser_launcher.MENU_COMMAND, \
        f"{INSTALL_ROW} answers {factory.__name__}, so the MENU_ANY_ARGUMENT rule did not fire"
    assert arg == url, f"registered {arg!r}; {jar} carries {url!r}"
    # The measured menu agrees, which is the third reading of the same fact and the one that
    # says PyFiji read the file the way Fiji did.
    assert MEASURED[INSTALL_ROW] == url
    # And the survey counts it, which is the ticket's second question answered by the code
    # that was already there: `is_built`'s `label not in rows` fallthrough covers a row no
    # module declared, exactly as it covers `register_open_samples`' 36.
    assert cs.is_built(factory, INSTALL_ROW)
    executer.run(INSTALL_ROW)
    handoff, = outside.HANDOFFS
    assert handoff.door == "process"
    assert handoff.argv == ("rundll32", "url.dll,FileProtocolHandler", url)
    assert handoff.cite == "BrowserLauncher.java:95,98-100"


def test_the_rule_answers_off_the_entry_so_the_jar_changing_its_url_is_followed():
    """The other half of taking the argument from the entry, and it needs no install.

    #158's argument was stale because it was *written*. This asserts the opposite property
    directly: change the entry and the registered argument changes with it, which is what
    `executer.DERIVED_FROM` exists to make possible and is the reason the record's name had to
    stop saying `REFUSED`.
    """
    from pyfiji.ij1 import menus

    table = menus.get_commands()
    label, moved = "PyFiji test row \u2014 181", "https://example.invalid/first"
    try:
        table[label] = f'ij.plugin.BrowserLauncher("{moved}")'
        executer.register_menu_rows()
        assert executer.COMMANDS[label] == (browser_launcher.MENU_COMMAND, moved)
        table[label] = 'ij.plugin.BrowserLauncher("https://example.invalid/second")'
        executer.register_menu_rows()
        assert executer.COMMANDS[label] == (browser_launcher.MENU_COMMAND,
                                            "https://example.invalid/second")
    finally:
        table.pop(label, None)
