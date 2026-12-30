"""SCAFFOLDING — the Qt half of `OpenDialog`'s AWT arm, the one surface PyFiji does not draw.

`ij1/open_dialog.py` decides *which* dialog and reads the answer back. This module puts
the dialog on screen, and the whole of it is fourteen lines because of what the measured
arm turns out to be.

WHY THIS MODULE IS SMALL, WHICH IS THE TICKET'S MAIN FIDELITY RESULT
===================================================================
#61 measured which of `OpenDialog`'s two arms Fiji shows, through the click path, and it
is the **AWT** one (`OpenDialog.java:159-188`): `Prefs.useJFileChooser` reads false at
the fork, and `IJ.doCommand("Open...")` — the identical `Executer(cmd, imp)` constructor
`ImageJ.actionPerformed` (`:383`) uses — produced a `java.awt.FileDialog`. Windows named it from
the other side: class **`#32770`** with a **`SHELLDLL_DefView`** descendant and twelve
child window classes, which is the shell's own common dialog
(`docs/wayfinder/open-dialog-win32.tsv`).

A `java.awt.FileDialog` on Windows is not Java drawing a dialog. AWT owns a handle and
the **shell** draws everything inside it. So does Qt's `QFileDialog` with native dialogs
left on — the same `#32770`, from the same `GetOpenFileName`-family call. **The two
toolkits converge on one window because neither of them is drawing it**, which is why
this arm's appearance is free where `GenericDialog`'s took a whole ticket of measured
peer metrics.

Had the measurement said Swing, none of that would hold: `JFileChooser` is Java painting
its own widgets, and the same launch forced the other way produced a `SunAwtDialog` with
**zero child windows** — a whole surface to reproduce, in the class of the native menu
bar. `ij1/open_dialog.j_open` refuses it by name for that reason.

WHAT HAS NO REFERENCE PIXEL, STATED PLAINLY
===========================================
`CONTEXT.md` names three kinds of reference pixel — widget, renderer, platform. For this
dialog:

  * **widget**: none. No ij1 component paints it; `FileDialog` has no component tree at
    all, and Java's own report on its geometry is `java.awt.Dimension[width=0,height=0]`
    (`docs/wayfinder/open-dialog-arm.tsv`, and that zero is the evidence rather than a
    failed read).
  * **renderer**: none. Java2D is not involved, so `jjs` has nothing to drive.
  * **platform**: reachable, and **declined**. `tools/menuband.py` proves any GDI-drawn
    window can be captured, but a shell file dialog draws this machine's own folder
    listing and its address bar spells the default directory — so the capture would be a
    redaction leak arriving in the shape of a reference asset, and
    `tools/redaction_sweep.py` cannot read a PNG.

So the reference for this window is its **class, its child classes and its geometry**,
and its appearance has none. That is the same shape `fiji-vs-imagej1.md` §3 records for
the native menu bar, with one difference worth stating: there, Win32 was the only way to
*get* the numbers; here, Win32 is the only authority that can say the two toolkits agree,
and the numbers stop at the frame.

THE HOP IS THE ONE ADR 0009 ALREADY DECIDED
===========================================
A modal window opened from a command's worker thread is `ui/generic_dialog`'s problem
solved: emit on the `Marshal` and wait on a `threading.Event`, with `AutoConnection`
making one code path serve both of ADR 0009's entry points. That module's docstring
carries the measurement; this one carries the seam and nothing new.

`run_open` is factored out for the reason `generic_dialog.run_modal` is: **the test suite
must not show windows.** A native file dialog waits for a person, so a test that reached
it would hang rather than fail — the failure `CONTEXT.md` has met three times, and every
time the durable fix was upstream in the tests. Behind a name, a test drives the whole
hop — the emit, the Event, the read-back, `Opener.open`'s cancel guard — with nothing on
screen.
"""
from __future__ import annotations

import os
import threading

import shiboken6
from PySide6.QtWidgets import QApplication, QFileDialog

from pyfiji.ij1 import open_dialog
from pyfiji.ui.command_thread import marshal, marshal_thread_is_current

#: Set by `install`; the main window. The dialog's Qt parent, which is what
#: `OpenDialog.open`'s `:160-171` picks for AWT — `IJ.getInstance()`, or a lazily made
#: shared `Frame` when there is none. PyFiji's `None` is that second case, and Qt handles
#: a parentless native dialog the same way AWT handles a `sharedFrame`.
_parent = None

#: The `Marshal` whose `file_dialog` signal `_open` is connected to, or `None`. **The
#: object and not a boolean**, for the reason `install` gives.
_connected_to = None

#: Captured originals so `run_open_multiple` can stay headless-safe when Qt is not
#: running while still honouring monkeypatched `QFileDialog.getOpenFileNames` in tests.
_REAL_QFILE_DIALOG = QFileDialog
_REAL_GET_OPEN_FILE_NAMES = QFileDialog.getOpenFileNames


def install(main_window=None):
    """Point `ij1/open_dialog.show_listener` and `open_multiple_listener` at this module.

    Called once, by the main window, alongside `Marshal.install_ij` and
    `ui.generic_dialog.install`. A test that wants no dialog on screen simply never
    calls it, and `OpenDialog._open` then refuses by name instead of failing inside Qt.
    """
    global _parent, _connected_to
    _parent = main_window
    open_dialog.show_listener = _show
    open_dialog.open_multiple_listener = _marshal_open_multiple
    # **Idempotent per Marshal, and both halves of that were learned by getting it wrong.**
    #
    # A Qt signal keeps every receiver it is given, so calling `install` twice would run
    # `_open` twice per emit — two dialogs for one command, and in the suite it showed up as
    # a `calls` list twelve entries long where one was expected. So a guard is needed.
    #
    # A **boolean** guard is worse than none. `command_thread._marshal` is a module global
    # that `tests/test_command_marshal.py` deliberately resets, so `marshal()` can return a
    # *different* object than the one this connected to — and a flag reading "connected"
    # about an object that no longer exists means the next emit reaches nobody. `_show`
    # then waits on its `threading.Event` **forever**, which is how a test that passes alone
    # hangs a suite. Remembering the object is what makes the guard true rather than
    # merely present.
    #
    # `ui/generic_dialog.install` connects unconditionally and is out of #61's scope; it is
    # called once by the application, so the double-connect is only reachable from a test
    # that builds two main windows. Named here rather than changed, because the next person
    # to touch that module should know this one has the guard and it does not.
    current = marshal()
    if _connected_to is not current:
        current.file_dialog.connect(_open)
        _connected_to = current


def uninstall():
    """Clear `ij1/open_dialog` listeners installed by `install` and disconnect the Marshal."""
    global _parent, _connected_to
    if open_dialog.show_listener is _show:
        open_dialog.show_listener = None
    if open_dialog.open_multiple_listener is _marshal_open_multiple:
        open_dialog.open_multiple_listener = None
    if _connected_to is not None:
        try:
            _connected_to.file_dialog.disconnect(_open)
        except (RuntimeError, TypeError):
            pass
        _connected_to = None
    _parent = None


def _show(title, directory, file_name):
    """`FileDialog.show()`'s contract, over the Marshal. Blocks until dismissed.

    Returns `(directory, name)` or `None`, which is `OpenDialog.open`'s `:181-187`: a
    null `getFile()` is the cancel and the caller reads it as one. Not a timeout — a
    modal dialog waits for a person, and a wait that gave up would hand a command a
    half-answered dialog.
    """
    box: dict = {"done": threading.Event(), "picked": None}
    marshal().file_dialog.emit((title, directory, file_name, box))
    # **An undeliverable emit becomes an error here rather than a wait forever.**
    # `AutoConnection` delivers a same-thread emit *directly*, so on this thread the
    # `Event` must already be set by the time `emit` returns — that is the measured
    # behaviour `ui/generic_dialog`'s docstring records. If it is not, nothing received the
    # signal, and waiting would block for the rest of the session with no window on screen
    # to explain why. #61 spent a session on exactly that: a stale connection guard, a test
    # that passed alone, and a suite that stopped at 57% with no error.
    #
    # A cross-thread emit is queued and genuinely has to be waited for, so the check is
    # only made where it is sound. Not a timeout: a modal dialog waits for a person, and a
    # wait that gave up would hand a command a half-answered dialog.
    if marshal_thread_is_current() and not box["done"].is_set():
        raise RuntimeError(
            "Marshal.file_dialog was emitted on its own thread and nothing received it, "
            "so the dialog can never answer. ui/open_dialog.install has not run against "
            "this Marshal — see its connection guard")
    box["done"].wait()
    return box["picked"]


def _marshal_open_multiple(
    title: str = "Open...", default_dir: str | None = None
) -> list[str]:
    """`Opener.openMultiple()`'s dialog hop over the Marshal. Blocks until dismissed."""
    if not marshal_thread_is_current() and QApplication.instance() is None:
        return run_open_multiple(title, default_dir)
    box: dict = {"done": threading.Event(), "picked": [], "multi": True}
    marshal().file_dialog.emit((title, default_dir, None, box))
    if marshal_thread_is_current() and not box["done"].is_set():
        raise RuntimeError(
            "Marshal.file_dialog was emitted on its own thread and nothing received it, "
            "so the dialog can never answer. ui/open_dialog.install has not run against "
            "this Marshal — see its connection guard")
    box["done"].wait()
    return list(box["picked"])


def run_open_multiple(
    title: str = "Open...", default_dir: str | None = None
) -> list[str]:
    """Multi-select file chooser backed by `QFileDialog.getOpenFileNames`.

    Headless-safe: returns `[]` when no `QApplication` is running and `getOpenFileNames`
    has not been substituted by a test.
    """
    if (
        QApplication.instance() is None
        and QFileDialog is _REAL_QFILE_DIALOG
        and QFileDialog.getOpenFileNames is _REAL_GET_OPEN_FILE_NAMES
    ):
        return []
    start = default_dir or ""
    parent = _parent if _parent is not None and shiboken6.isValid(_parent) else None
    paths, _selected_filter = QFileDialog.getOpenFileNames(parent, title, start)
    return [p.replace("/", os.sep) for p in paths if p] if paths else []


def run_open(parent, title, directory, file_name):
    """`fd.show()` — the only line that puts a window on screen. Substituted by tests.

    `QFileDialog.getOpenFileName` and **not** a constructed `QFileDialog`: the static
    convenience function is the one that asks the platform for its own dialog, which is
    what makes this the same `#32770` window AWT's `FileDialog` produces. Constructing a
    `QFileDialog` and calling `exec()` gets Qt's own widget-drawn dialog unless
    `DontUseNativeDialog` is left off *and* no non-native option is set — a distinction
    with no visible edge, so the static call is used deliberately rather than by habit.

    Single selection, no filter and no default suffix, because `FileDialog` in its LOAD
    mode has none of those: `OpenDialog.open` sets a directory and optionally a file name
    (`:173-179`) and nothing else.
    """
    start = directory or ""
    if file_name:
        start = start + file_name
    path, _selected_filter = QFileDialog.getOpenFileName(parent, title, start)
    return path


def _open(payload):
    """The GUI-thread end. Always sets the Event, however the dialog ends.

    The `finally` is load-bearing rather than hygiene, for the reason
    `ui/generic_dialog._open` gives: a throw while building the dialog would otherwise
    park the command thread on `wait()` for the rest of the session with no window on
    screen to explain why — indistinguishable from a command that is merely slow.
    Leaving `picked` at `None` on the way out is what a cancel looks like, which is the
    outcome `Opener.open`'s `:71` already handles.
    """
    title, directory, file_name, box = payload
    try:
        if box.get("multi"):
            paths = run_open_multiple(title, directory)
            box["picked"] = [p.replace("/", os.sep) for p in paths if p] if paths else []
        else:
            parent = _parent if _parent is not None and shiboken6.isValid(_parent) else None
            path = run_open(parent, title, directory, file_name)
            if path:
                box["picked"] = split_picked(path)
    finally:
        box["done"].set()


def split_picked(path: str):
    """One chosen path, as the `(directory, name)` pair `FileDialog` reports separately.

    `FileDialog.getDirectory()` returns a string **ending in the separator** and
    `getFile()` the bare name (`OpenDialog.java:181`, `:187`), and `Opener.open`
    concatenates them with nothing between (`:72`). Qt hands back one joined path, so the
    split happens here — and it happens with the **platform** separator, because that
    trailing character is what `set_default_directory` and `set_last_directory` disagree
    about on purpose (see their docstrings) and what `OpenDialog.open`'s `:174-175` slash
    rewrite exists to keep consistent.

    **Qt returns forward slashes on Windows, where `FileDialog` returns backslashes**, so
    the separator is normalised to `os.sep` — the platform's, which is what AWT reports on
    each platform too. That is not tidiness. `OpenDialog.open`'s `:174-175` rewrites `/`
    to `\\` before handing a directory to the dialog, *because* `FileDialog.setDirectory`
    mishandles forward slashes; on the team's install that workaround never fires, since
    both sources of a directory — a previous dialog and `dir.image` — hold backslashes. A
    PyFiji that stored Qt's forward slashes would make ij1's workaround fire on every
    second open, which is a behaviour difference invented by the port rather than
    inherited from it.
    """
    normalised = path.replace("/", os.sep)
    cut = normalised.rfind(os.sep)
    if cut == -1:
        return "", normalised
    return normalised[:cut + 1], normalised[cut + 1:]
