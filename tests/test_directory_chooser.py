"""`ij.io.DirectoryChooser`, both arms — [#561](https://github.com/aseeber/PyFiji/issues/561).

WHAT EACH SECTION GRADES

    §1  the constructor's fork, and which arm a title takes   DirectoryChooser.java:17-34
    §2  the chooser body ij1 writes twice and this writes once :37-66 and :69-94
    §3  the five statements of IJ.getDirectory's else arm      IJ.java:1904-1910
    §4  the statics, and which of the two getters writes       :118-130
    §5  the Qt half: the hop, the substitution, the separators ui/directory_chooser.py

**No refusal sentence is spelled in this file.** Each is read off the module that declares it,
which is `tests/test_batch_rows.py`'s rule and
[#241](https://github.com/aseeber/PyFiji/issues/241)'s and
[#235](https://github.com/aseeber/PyFiji/issues/235)'s finding: a tool whose corpus is
`git ls-files` cannot tell a fixture from a document, so a test that spells the thing it tests
becomes a site of it the moment it is committed.

**WHAT NO TEST HERE CAN WITNESS**, named at the top as `tests/test_open_dialog.py`'s `picks`
names it: no window appears, so nothing below says the chooser would have opened, been modal,
been positioned, or looked like ij1's. The last of those is **known false** and is the
ticket's declared divergence — ij1 shows a `javax.swing.JFileChooser` under
`Java2.setSystemLookAndFeel()` (`DirectoryChooser.java:39`, `:71`) and this shows the shell's
folder picker. `ui/directory_chooser.py` is where that is argued; the committed cell's only
term is a title on a modal window (`command-effects.tsv:341`), and that is what §3 grades.
"""
from __future__ import annotations

import os
import pathlib
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from pyfiji.ij1 import (
    directory_chooser,
    ij as ij_module,
    macro,
    open_dialog,
    prefs,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ui import directory_chooser as dc_ui

TITLE = "Choose a Folder"


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`sample_row_state`, plus the two module-level slots this class can move.

    `open_dialog`'s statics are process-wide because ij1's are `static`, and
    `DirectoryChooser._choose` **writes** one of them on a successful pick (`:60`, `:90`).
    Leaving it behind would let this file decide `test_drag_and_drop.py`'s outcome, which is
    the cross-file pollution `tests/test_open_dialog.py`'s `open_dialog_state` was written
    for. The listener is `conftest._no_leaked_file_chooser_door`'s third door and is cleared
    there too; cleared here as well so a test can read it mid-file.
    """
    saved = directory_chooser.show_listener
    saved_open = open_dialog.show_listener
    open_dialog.reset()
    yield
    directory_chooser.show_listener = saved
    open_dialog.show_listener = saved_open
    open_dialog.reset()
    IJ.statuses.clear()


@pytest.fixture
def asked():
    """Install a listener that records what it was handed and answers what it is told.

    Returns a dict with `calls` (one `(title, start_directory)` per invocation) and a
    settable `answer`, so the same code path can cancel or succeed — `picks`' arrangement one
    chooser over, with two arguments instead of three because a `DIRECTORIES_ONLY` chooser
    has no file name to seed.
    """
    state: dict = {"calls": [], "answer": None}

    def listener(title, start):
        state["calls"].append((title, start))
        answer = state["answer"]
        return answer() if callable(answer) else answer

    directory_chooser.show_listener = listener
    return state


# ===========================================================================
# 1. The constructor's fork
# ===========================================================================

def test_the_macro_arm_reads_the_title_as_a_key_and_skips_the_dialog(asked):
    """`:22-24`. The options string is searched for the **title**, not for `path=`.

    That is the whole of what separates this class's macro arm from `OpenDialog`'s and
    `SaveDialog`'s: both of those have a fallback, and a recorded macro that forgot the key
    still answers them. This one hands `null` as the default, so a macro that names the title
    skips the dialog entirely and one that does not falls straight through to it.

    **And the key is not the title** — `Macro.getValue` trims at the first space and colon
    and lower-cases (`Macro.java:159-168`), so `"Choose a Folder"` looks up `choose`. That is
    the general rule arriving at a title rather than at a label, and it is why a chooser's
    macro key is its title's *first word*: `Input Folder` and `Output Folder` are `input` and
    `output`, which are distinct, and two chooser titles sharing a first word would collide
    the way ij1's javadoc warns two dialog labels do.
    """
    assert macro.trim_key(TITLE) == "choose"
    macro.set_options("choose=[C:\\some\\folder] ")
    try:
        chooser = directory_chooser.DirectoryChooser(TITLE)
    finally:
        macro.set_options(None)
    assert chooser.get_directory() == "C:\\some\\folder"
    assert asked["calls"] == [], "a macro that names the title shows no dialog"


def test_a_macro_that_does_not_name_the_title_falls_through_to_the_dialog(asked):
    """`:25`'s `if (directory==null)`, which is tested **after** the macro read rather than
    inside it — so the fall-through costs nothing and loses nothing."""
    macro.set_options("something=else ")
    try:
        directory_chooser.DirectoryChooser(TITLE)
    finally:
        macro.set_options(None)
    assert asked["calls"] == [(TITLE, None)]


def test_the_status_bar_is_set_and_cleared_around_the_dialog_on_every_path(asked):
    """`:26` and `:31` — the one piece of application state this class writes whatever the
    user does.

    Both calls run on a cancel as well as on a pick, so a cancelled
    `Process ▸ Batch ▸ Measure...` leaves the status bar **empty** rather than holding what
    was there before the click. Asserted as the pair in order, because the second call is
    what makes the first harmless.
    """
    IJ.statuses.clear()
    directory_chooser.DirectoryChooser(TITLE)
    assert IJ.statuses == [TITLE, ""]


def test_the_mac_file_dialog_arm_reads_macro_options_and_updates_default_dir(monkeypatch):
    """`:97-115` via macro options — 3-arg `OpenDialog(title, dir, null)` (`:105`).

    `OpenDialog.with_default_dir` looks up the title key only (no `path=` fallback),
    decodes the path into `(dir, name)`, and `_get_directory_using_file_dialog` writes
    `odDir + od.getFileName() + "/"` into both `self.directory` and
    `OpenDialog.setDefaultDirectory` (`:110-111`). An empty file name (from a trailing
    slash) concatenates as `""`, never `"null"`.
    """
    calls = []

    def listener(title, path, file_name):
        calls.append((title, path, file_name))
        return ("/fallback/", "picked")

    monkeypatch.setattr(open_dialog, "show_listener", listener)
    chooser = directory_chooser.DirectoryChooser.__new__(
        directory_chooser.DirectoryChooser)
    chooser.directory = None
    chooser.title = TITLE

    macro.set_options("choose=[/Users/alice/projects] ")
    try:
        chooser._get_directory_using_file_dialog(TITLE)
    finally:
        macro.set_options(None)
    assert calls == [], "matching macro title key skips OpenDialog listener"
    assert chooser.get_directory() == "/Users/alice/projects/"
    assert open_dialog.get_default_directory() == "/Users/alice/projects/"

    # Trailing slash decodes to name="" (not None): Java concatenates "" rather than "null".
    macro.set_options("choose=[/Users/alice/projects/] ")
    try:
        chooser._get_directory_using_file_dialog(TITLE)
    finally:
        macro.set_options(None)
    assert calls == []
    assert chooser.get_directory() == "/Users/alice/projects//"
    assert open_dialog.get_default_directory() == "/Users/alice/projects//"

    # 3-arg OpenDialog has no `path=` fallback, so `path=` falls through to the listener.
    open_dialog.reset()
    macro.set_options("path=/Users/alice/ignored ")
    try:
        chooser._get_directory_using_file_dialog(TITLE)
    finally:
        macro.set_options(None)
    assert calls == [(TITLE, None, None)]
    assert chooser.get_directory() == "/fallback/picked/"
    assert open_dialog.get_default_directory() == "/fallback/picked/"


def test_the_mac_file_dialog_arm_handles_accept_cancel_and_null_file(monkeypatch):
    """`:101-112` via `open_dialog.show_listener`: accept, cancel, and null file name.

    On accept, `self.directory` is `odDir + od.getFileName() + "/"` and
    `OpenDialog.setDefaultDirectory` stores it (`:110-111`). On cancel (`odDir is None`),
    `self.directory` becomes `None` and the stored default directory is untouched (`:107-108`).
    When `odDir` is non-null and `od.getFileName()` is `None`, Java string concatenation
    writes `"null"` (`:110`).
    """
    calls = []
    answer: dict = {"value": ("/Users/alice/", "images")}

    def listener(title, path, file_name):
        calls.append((title, path, file_name))
        return answer["value"]

    monkeypatch.setattr(open_dialog, "show_listener", listener)
    chooser = directory_chooser.DirectoryChooser.__new__(
        directory_chooser.DirectoryChooser)
    chooser.directory = None
    chooser.title = TITLE

    # Accept: passes current default directory into 3-arg OpenDialog and updates statics.
    open_dialog.set_default_directory(str(ROOT))
    expected_start = open_dialog.get_default_directory()
    chooser._get_directory_using_file_dialog(TITLE)
    assert calls == [(TITLE, expected_start, None)]
    assert chooser.get_directory() == "/Users/alice/images/"
    assert open_dialog.get_default_directory() == "/Users/alice/images/"
    assert open_dialog.get_last_directory() == "/Users/alice/"
    assert open_dialog.get_last_name() == "images"

    # Cancel: clears self.directory to None and leaves default directory untouched.
    open_dialog.set_default_directory(str(ROOT))
    before_cancel = open_dialog.get_default_directory()
    answer["value"] = None
    chooser._get_directory_using_file_dialog(TITLE)
    assert chooser.get_directory() is None
    assert open_dialog.get_default_directory() == before_cancel

    # Non-null dir with None file name: Java `odDir + null + "/"` -> `"null"`.
    answer["value"] = ("/Users/alice/", None)
    chooser._get_directory_using_file_dialog(TITLE)
    assert chooser.get_directory() == "/Users/alice/null/"
    assert open_dialog.get_default_directory() == "/Users/alice/null/"


def test_the_mac_file_dialog_arm_clears_and_restores_jfile_chooser_bit(monkeypatch):
    """`:98-99` and `:114` — `Prefs.useJFileChooser` is cleared for `OpenDialog` and
    restored in `finally`, even when the dialog raises.

    Clearing bit 5 is load-bearing: with `JFILE_CHOOSER_BIT` set before the call,
    `OpenDialog.with_default_dir` would otherwise take `j_open` (`OpenDialog.java:74-75`)
    instead of `_open`. Both `True` and `False` starting states are restored verbatim
    without disturbing any other bit in `prefs.OPTIONS`.
    """
    saved_options = prefs.get(prefs.OPTIONS)
    chooser = directory_chooser.DirectoryChooser.__new__(
        directory_chooser.DirectoryChooser)
    chooser.directory = None
    chooser.title = TITLE

    try:
        # 1. Starting True: cleared during OpenDialog, restored to True on success.
        with_jfc = saved_options | prefs.JFILE_CHOOSER_BIT.mask
        prefs.set(prefs.OPTIONS, with_jfc)
        assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is True

        seen_bits = []

        def accept_listener(title, path, file_name):
            seen_bits.append(prefs.bit(prefs.JFILE_CHOOSER_BIT))
            return ("/tmp/", "ok")

        monkeypatch.setattr(open_dialog, "show_listener", accept_listener)
        chooser._get_directory_using_file_dialog(TITLE)
        assert seen_bits == [False]
        assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is True
        assert prefs.get(prefs.OPTIONS) == with_jfc
        assert chooser.get_directory() == "/tmp/ok/"

        # 2. Starting True: restored to True even when the listener raises.
        def explode_listener(title, path, file_name):
            seen_bits.append(prefs.bit(prefs.JFILE_CHOOSER_BIT))
            raise RuntimeError("dialog failed")

        monkeypatch.setattr(open_dialog, "show_listener", explode_listener)
        with pytest.raises(RuntimeError, match="dialog failed"):
            chooser._get_directory_using_file_dialog(TITLE)
        assert seen_bits == [False, False]
        assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is True
        assert prefs.get(prefs.OPTIONS) == with_jfc

        # 3. Starting True with no listener installed: hits OpenDialog._open (not j_open)
        #    and still restores bit 5 on NotTranscribed.
        monkeypatch.setattr(open_dialog, "show_listener", None)
        with pytest.raises(NotTranscribed) as caught:
            chooser._get_directory_using_file_dialog(TITLE)
        assert "jOpen" not in str(caught.value)
        assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is True
        assert prefs.get(prefs.OPTIONS) == with_jfc

        # 4. Starting False: restored to False even if the listener flips the bit on.
        without_jfc = saved_options & ~prefs.JFILE_CHOOSER_BIT.mask
        prefs.set(prefs.OPTIONS, without_jfc)
        assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is False

        def flip_listener(title, path, file_name):
            prefs.set(
                prefs.OPTIONS,
                prefs.get(prefs.OPTIONS) | prefs.JFILE_CHOOSER_BIT.mask,
            )
            return ("/tmp/", "flipped")

        monkeypatch.setattr(open_dialog, "show_listener", flip_listener)
        chooser._get_directory_using_file_dialog(TITLE)
        assert prefs.bit(prefs.JFILE_CHOOSER_BIT) is False
        assert prefs.get(prefs.OPTIONS) == without_jfc
    finally:
        prefs.set(prefs.OPTIONS, saved_options)


# ===========================================================================
# 2. The chooser body — one here, two in ij1
# ===========================================================================

def test_the_pick_gets_a_separator_and_is_stored_as_the_default_directory(asked):
    """`:58-60` and `:88-90` — `getAbsolutePath()`, then `IJ.addSeparator`, then the static.

    The separator is what makes `dir + list[i]` at `BatchMeasure.java:19` a path rather than a
    concatenation, and the static is what the **next** dialog of any kind starts in.
    """
    asked["answer"] = str(ROOT)
    chooser = directory_chooser.DirectoryChooser(TITLE)
    assert chooser.get_directory() == str(ROOT) + os.sep
    assert open_dialog.get_default_directory() == str(ROOT) + os.sep


def test_the_dialog_starts_where_the_last_one_left_off(asked):
    """`:48-53` and `:78-83` — `OpenDialog.getDefaultDirectory()` into
    `chooser.setCurrentDirectory`, under ij1's own `if (defaultDir!=null)` guard.

    Two constructions, and the second is handed what the first stored. `None` on the first is
    the guard's false arm, which `ui/directory_chooser.run_choose` turns into `""` — *wherever
    the platform would have started*.
    """
    asked["answer"] = str(ROOT)
    directory_chooser.DirectoryChooser(TITLE)
    directory_chooser.DirectoryChooser("Second")
    assert [start for _title, start in asked["calls"]] == [None, str(ROOT) + os.sep]


def test_a_cancel_leaves_the_directory_null_and_writes_no_static(asked):
    """`:56`/`:86`'s `if (... == APPROVE_OPTION)` — everything inside it is skipped."""
    asked["answer"] = None
    chooser = directory_chooser.DirectoryChooser(TITLE)
    assert chooser.get_directory() is None
    assert open_dialog.get_default_directory() is None


def test_the_swallow_turns_a_throw_into_a_cancel_and_lets_a_refusal_through(asked):
    """`:64` and `:92`'s `catch (Exception e) {}` — transcribed, and narrowed by exactly one.

    ij1 wraps the whole chooser in a bare catch, so a `JFileChooser` that fails leaves
    `directory` null and the caller reads a **cancel**. That is observable one frame up, where
    `IJ.getDirectory` turns it into `Macro.abort()`, and it is reproduced.

    **`NotTranscribed` is re-raised through it**, which is the deliberate departure: a refusal
    swallowed here would come back as a cancelled dialog, the row would return quietly, and
    the ratchet that exists to catch exactly that would read green. ADR 0018 §2 met from
    inside a `try`.
    """
    def explode():
        raise RuntimeError("the chooser failed")

    asked["answer"] = explode
    assert directory_chooser.DirectoryChooser(TITLE).get_directory() is None

    def refuse():
        raise NotTranscribed("something this port has not built")

    asked["answer"] = refuse
    with pytest.raises(NotTranscribed):
        directory_chooser.DirectoryChooser(TITLE)


def test_with_no_listener_the_chooser_refuses_by_name_instead_of_failing_inside_qt():
    """The seam's own guard, which is `open_dialog._open`'s and `generic_dialog`'s.

    `conftest._no_leaked_file_chooser_door` leaves this `None` after every test, so the
    refusal is what a suite that forgot to install one gets — a failure a reader can act on
    rather than a `QFileDialog` on somebody's screen.
    """
    directory_chooser.show_listener = None
    with pytest.raises(NotTranscribed) as caught:
        directory_chooser.DirectoryChooser(TITLE)
    assert "ui/directory_chooser.install" in str(caught.value)


# ===========================================================================
# 3. IJ.getDirectory's else arm — five statements, and the order is one of them
# ===========================================================================

def test_an_unrecognised_title_takes_the_else_arm_and_a_named_one_never_does(asked):
    """`IJ.java:1867-1903` against `:1904-1910`.

    **Fourteen titles answer without a dialog and everything else is a window**, which is why
    `batch_converter`'s two button labels matter: a button whose title happened to be
    `"image"` would silently return the current image's folder and never show anything.
    Driven over all fourteen plus the one this row uses.
    """
    asked["answer"] = str(ROOT)
    for title in ij_module.NAMED_DIRECTORY_TITLES:
        ij_module.get_directory(title)
    assert asked["calls"] == [], "no named title opens a chooser"
    ij_module.get_directory(TITLE)
    assert [title for title, _start in asked["calls"]] == [TITLE]


def test_the_static_this_arm_restores_is_read_before_the_chooser_and_written_after(asked):
    """`:1905` and `:1908`, and **the statement order is the whole of it.**

    The chooser writes `OpenDialog.defaultDirectory` on a successful pick (`:60`, `:90`) and
    this arm puts the old value back — *after* reading the answer out at `:1907`. So a row
    that goes through `IJ.getDirectory` sees the static unchanged while one of ij1's sixteen
    direct constructions does not, and a transcription that restored first would be the same
    five statements with one observable difference.

    This is the one thing about the arm a test can see from outside, and it is the piece
    `ij1/batch_measure.py` priced in #340 as *"a chooser built to make one row green would
    skip all three"*.
    """
    open_dialog.set_default_directory(str(ROOT))
    before = open_dialog.get_default_directory()
    asked["answer"] = str(ROOT / "tests")
    assert ij_module.get_directory(TITLE) == str(ROOT / "tests") + os.sep
    assert open_dialog.get_default_directory() == before


def test_a_cancelled_chooser_sets_the_abort_flag_and_does_not_throw(asked):
    """`:1909`'s `Macro.abort()`, and **the divergence `command-effects.tsv:341` records.**

    `Macro.abort` throws `RuntimeException(MACRO_CANCELED)` only on a thread whose name ends
    `Macro$` (`Macro.java:73-77`). The reference harness drove `Process ▸ Batch ▸ Measure...`
    from one, which is why that cell reads `threw=java.lang.RuntimeException: Macro canceled`;
    PyFiji names a command thread after its command (`executer.start`), so no thread here can
    end `Macro$` and the flag is the whole of what is reachable. `ij1/macro.py`'s `abort` is
    the ruling and this is the one row in the tree that makes it observable.
    """
    asked["answer"] = None
    macro.reset_abort()
    assert ij_module.get_directory(TITLE) is None
    assert macro.aborted() is True
    assert macro.MACRO_CANCELED == "Macro canceled"


# ===========================================================================
# 4. The statics, and which of the two getters writes
# ===========================================================================

def test_get_directory_is_a_plain_getter_where_open_dialogs_writes():
    """`:118-124` against `OpenDialog.java:204-207`.

    The two classes read alike and are not alike: `OpenDialog.getDirectory` sets the static
    `lastDir` on **every** call including a null one, and this one sets nothing. So reading
    this twice is free and reading that twice is not.
    """
    chooser = directory_chooser.DirectoryChooser.__new__(
        directory_chooser.DirectoryChooser)
    chooser.directory = "C:\\x\\"
    chooser.title = TITLE
    before = open_dialog.get_last_directory()
    assert chooser.get_directory() == "C:\\x\\"
    assert chooser.get_directory() == "C:\\x\\"
    assert open_dialog.get_last_directory() == before


def test_the_static_setter_drops_a_path_that_is_not_a_folder_where_open_dialogs_keeps_it():
    """`:127-130` against `OpenDialog.java:244-247` — **a guard where the other has none.**

    `DirectoryChooser.setDefaultDirectory` tests `dir==null || isDirectory(dir)` and stores
    nothing otherwise; `OpenDialog.setDefaultDirectory` stores whatever it is given. So the
    two statics that look like one are not, and which of them a caller reaches decides whether
    a bad string survives.

    ij1 has **no caller** for this method in all of 1.54p, which is `ij1/sync_windows.py`'s
    shape at #552 — transcribed because it is the class's only public surface besides the
    constructor and the getter.
    """
    missing = str(ROOT / "no-such-folder-561")
    directory_chooser.set_default_directory(missing)
    assert open_dialog.get_default_directory() is None
    directory_chooser.set_default_directory(str(ROOT))
    assert open_dialog.get_default_directory() == str(ROOT) + os.sep
    directory_chooser.set_default_directory(None)
    assert open_dialog.get_default_directory() is None
    # `batch_converter.is_directory`'s `ValueError` guard, reused: a name the filesystem
    # cannot hold is `false` in Java and a traceback in Python.
    open_dialog.set_default_directory(str(ROOT))
    directory_chooser.set_default_directory("x\x00y")
    assert open_dialog.get_default_directory() == str(ROOT) + os.sep


def test_ij1_has_no_caller_for_the_static_setter():
    """The claim above, re-grepped rather than restated — `tests/test_sync_windows.py`'s rule.

    Declined when the tarball is not unpacked, which is `tools/mechanism_reach.py`'s
    `DECLINES` arrangement: a ratchet whose verdict is a property of an untracked directory is
    not a ratchet.
    """
    tree = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
    if not tree.is_dir():
        pytest.skip("build/ij1src not unpacked")
    needle = "DirectoryChooser." + "setDefaultDirectory"
    hits = [path for path in tree.rglob("*.java")
            if needle in path.read_text(encoding="utf-8", errors="replace")]
    assert hits == [], hits


# ===========================================================================
# 5. The Qt half
# ===========================================================================

def test_the_hop_hands_two_strings_out_and_one_back(monkeypatch):
    """`ui/directory_chooser._show` over the `Marshal`, with `run_choose` substituted.

    `QFileDialog.getExistingDirectory` returns **one string** where the other two choosers
    return a path and a selected filter, which is why this is its own signal rather than a
    mode on `file_dialog`. The substitution is `tests/test_open_dialog.py`'s `picks`: it
    witnesses everything on both sides of the window and nothing about the window.
    """
    calls = []

    def stub(parent, title, directory):
        calls.append((parent, title, directory))
        return "C:/picked/folder"

    monkeypatch.setattr(dc_ui, "run_choose", stub)
    dc_ui.install(None)
    assert directory_chooser.show_listener is dc_ui._show
    assert directory_chooser.show_listener(TITLE, "C:\\start\\") == os.path.join(
        "C:", os.sep, "picked", "folder").replace(os.sep + os.sep, os.sep)
    assert calls == [(None, TITLE, "C:\\start\\")]


def test_a_cancelled_qt_chooser_is_an_empty_string_and_becomes_none(monkeypatch):
    """`QFileDialog.getExistingDirectory` answers `""` on a cancel, where
    `JFileChooser.showOpenDialog` answers a status code that is not `APPROVE_OPTION`.

    `_open`'s `if picked:` is the translation, and the `finally` is what guarantees the
    `Event` is set however the dialog ends — `ui/open_dialog._open`'s reason, which is that a
    throw while building the dialog would otherwise park the command thread for the session.
    """
    monkeypatch.setattr(dc_ui, "run_choose", lambda parent, title, directory: "")
    dc_ui.install(None)
    assert directory_chooser.show_listener(TITLE, None) is None

    def explode(parent, title, directory):
        raise RuntimeError("Qt said no")

    monkeypatch.setattr(dc_ui, "run_choose", explode)
    box: dict = {"done": threading.Event(), "picked": "stale"}
    with pytest.raises(RuntimeError):
        dc_ui._open((TITLE, None, box))
    assert box["done"].is_set(), "the finally is load-bearing, not hygiene"


def test_qts_forward_slashes_become_the_platforms_before_anything_stores_them():
    """`ui/directory_chooser.normalise`, and it is not tidiness.

    Qt returns forward slashes on Windows where `java.io.File` returns backslashes, and this
    string goes to `IJ.addSeparator` — which appends `File.separator` **only** when the path
    does not already end in one (`IJ.java:1917-1921`) — and then to
    `OpenDialog.setDefaultDirectory`, which the next dialog of any kind reads back. A PyFiji
    that stored Qt's separators would make ij1's own `OpenDialog.open:174-175` slash
    workaround fire on every second open, which is a behaviour difference invented by the
    port rather than inherited from it. `ui/open_dialog.split_picked`'s argument on a path
    with no file name on the end of it.
    """
    assert dc_ui.normalise("C:/a/b") == "C:" + os.sep + "a" + os.sep + "b"
    assert "/" not in dc_ui.normalise("C:/a/b") or os.sep == "/"
    # The round trip the two functions make together: a normalised path gets exactly one
    # separator on the end, and a second pass adds none.
    once = ij_module.add_separator(dc_ui.normalise("C:/a/b"))
    assert once == ij_module.add_separator(once)


def test_the_install_guard_remembers_the_marshal_object_and_not_a_boolean(monkeypatch):
    """`ui/open_dialog.install`'s comment, which cost a session and is copied here verbatim
    in effect: a flag reading *connected* about an object that no longer exists means the
    next emit reaches nobody and `_show` waits forever.

    Asserted on the one observable the guard has: installing twice against the same `Marshal`
    connects once, so one emit produces one call.
    """
    calls = []
    monkeypatch.setattr(dc_ui, "run_choose",
                        lambda parent, title, directory: calls.append(title) or "")
    dc_ui.install(None)
    dc_ui.install(None)
    directory_chooser.show_listener(TITLE, None)
    assert calls == [TITLE]
