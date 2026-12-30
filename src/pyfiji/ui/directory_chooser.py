"""SCAFFOLDING — the Qt half of `DirectoryChooser`, and **the one chooser that diverges.**

`ij1/directory_chooser.py` decides which dialog and reads the answer back. This module puts
it on screen, and it is `ui/open_dialog.py`'s shape with one paragraph that module does not
have: what appears here is **not** the window ij1 shows.

THE DIVERGENCE, STATED WHERE A ROW CAN SEE IT
=============================================
`ui/open_dialog.py`'s fidelity result is a convergence: `java.awt.FileDialog` and
`QFileDialog.getOpenFileName` both end in the shell's `#32770` common dialog, so *"the two
toolkits converge on one window because neither of them is drawing it"*, measured from the
Win32 side in `docs/wayfinder/open-dialog-win32.tsv`.

**That measurement does not transfer, and the reason is in ij1's own source.**
`DirectoryChooser.java:39` and `:71` call `Java2.setSystemLookAndFeel()` and then construct a
`javax.swing.JFileChooser` — Swing painting its own widgets in a Windows theme, which is the
case `ui/open_dialog.py` names as the one that *would* have cost a whole surface: the same
launch forced that way produced a `SunAwtDialog` with **zero child windows**
(`docs/wayfinder/open-dialog-arm.tsv`), and `ij1/open_dialog.j_open` refuses the Swing arm by
name on exactly that evidence.

So this port shows the shell's folder picker where ij1 shows Swing's, and the difference is
a whole window rather than a detail. It is built rather than refused because of what the
committed cell actually grades: `command-effects.tsv:341`'s only dialog term is
`dlg=JDialog[Choose a Folder]` — **a modal window carrying that title**, which is what this
reproduces — and because the alternative is four dead rows waiting on a Swing widget set
this port has ruled out everywhere else it appears. The pixels have no reference and could
not be given one: a folder picker draws this machine's own listing and its address bar
spells the default directory, so a capture would be a redaction leak arriving in the shape
of a reference asset — `ui/open_dialog.py` says the same under **platform**, adding that
*"`tools/redaction_sweep.py` cannot read a PNG"*.

`APPROVE_BUTTON_TEXT` goes unwritten for the same reason in miniature: `JFileChooser`'s
approve button says *Select* (`:55`, `:85`) and Qt's native picker says what the shell says.
Relabelling it means constructing a `QFileDialog` with `DontUseNativeDialog`, which trades
one word for the non-native window this module just declined.

**`ij1/batch_measure.py` is where this question was first written down** — *"nothing
measured settles the difference"*, #340 — and that is still true. What has changed is that
the difference is now a declared divergence on a row that runs rather than a reason four
rows do not, which is ADR 0018 §2's trade made deliberately.

THE HOP, AND WHY THERE IS ONE SIGNAL AND NOT A MODE FLAG ON ANOTHER
====================================================================
`Marshal.directory_dialog` is the sixth backwards seam and the third chooser. It is its own
signal rather than a flag on `file_dialog` for the reason `save_file_dialog` is: Qt's three
static convenience calls are three different functions, and `getExistingDirectory` returns
**one string** where the other two return a path and a selected filter. A slot branching on
the box's keys is the shape `dialog` and `file_dialog` were deliberately not folded into.

`run_choose` is factored out for `ui/open_dialog.run_open`'s reason: **the test suite must
not show windows**, and a modal picker waits for a person, so a test that reached it would
hang rather than fail. Behind a name, a test drives the whole hop — the emit, the Event, the
read-back, `IJ.getDirectory`'s `Macro.abort()` on a cancel — with nothing on screen.
"""
from __future__ import annotations

import os
import threading

import shiboken6
from PySide6.QtWidgets import QFileDialog

from pyfiji.ij1 import directory_chooser
from pyfiji.ui.command_thread import marshal, marshal_thread_is_current

#: Set by `install`; the main window. `JFileChooser.showOpenDialog(null)` (`:56`, `:86`)
#: passes a **null** parent, so Swing uses a shared hidden frame — which is the second of the
#: two cases `ui/open_dialog._parent` describes, and the one PyFiji's `None` already is.
_parent = None

#: The `Marshal` whose `directory_dialog` signal `_open` is connected to, or `None`. **The
#: object and not a boolean** — `ui/open_dialog.install`'s comment is the whole argument, and
#: it was learned by a suite that hung at 57% with no error.
_connected_to = None


def install(main_window=None):
    """Point `ij1/directory_chooser.show_listener` at this module.

    Called once, by the main window, alongside `ui.open_dialog.install` and
    `ui.save_dialog.install`. A test that wants no dialog on screen simply never calls it,
    and `DirectoryChooser._choose` then refuses by name instead of failing inside Qt.
    """
    global _parent, _connected_to
    _parent = main_window
    directory_chooser.show_listener = _show
    current = marshal()
    if _connected_to is not current:
        current.directory_dialog.connect(_open)
        _connected_to = current


def _show(title, directory):
    """`chooser.showOpenDialog(null)`'s contract, over the Marshal. Blocks until dismissed.

    Returns the chosen folder, or `None` for anything that is not `APPROVE_OPTION` (`:56`,
    `:86`) — which the caller reads as a cancel and `IJ.getDirectory` turns into
    `Macro.abort()`.

    **Two arguments where `ui/open_dialog._show` takes three**, and that is the class's one
    idea arriving at the seam: a `DIRECTORIES_ONLY` chooser has no file name to seed.
    """
    box: dict = {"done": threading.Event(), "picked": None}
    marshal().directory_dialog.emit((title, directory, box))
    # An undeliverable same-thread emit becomes an error here rather than a wait forever —
    # `ui/open_dialog._show` carries the measurement and the session it cost.
    if marshal_thread_is_current() and not box["done"].is_set():
        raise RuntimeError(
            "Marshal.directory_dialog was emitted on its own thread and nothing received "
            "it, so the chooser can never answer. ui/directory_chooser.install has not run "
            "against this Marshal — see its connection guard")
    box["done"].wait()
    return box["picked"]


def run_choose(parent, title, directory):
    """`new JFileChooser(); … showOpenDialog(null)` — the only line that shows a window.

    `QFileDialog.getExistingDirectory` and **not** a constructed `QFileDialog`, for
    `ui/open_dialog.run_open`'s reason: the static convenience function is the one that asks
    the platform for its own dialog. Here that choice is also the divergence — see the module
    docstring — because the platform's answer is not what Swing draws.

    `chooser.setCurrentDirectory(new File(defaultDir))` (`:53`, `:83`) is the `directory`
    argument, and ij1's `if (defaultDir!=null)` guard (`:49`, `:79`) is the `or ""`: Qt reads
    an empty start directory as *"wherever the platform would have started"*, which is what a
    `JFileChooser` with no `setCurrentDirectory` call does.

    No filter and no options, because `JFileChooser` here sets none beyond the selection mode
    — and the selection mode is this function rather than a flag.
    """
    return QFileDialog.getExistingDirectory(parent, title, directory or "")


def _open(payload):
    """The GUI-thread end. Always sets the Event, however the dialog ends.

    The `finally` is load-bearing rather than hygiene, for `ui/open_dialog._open`'s reason: a
    throw while building the dialog would otherwise park the command thread on `wait()` for
    the rest of the session with no window on screen to explain why. Leaving `picked` at
    `None` is what a cancel looks like, and `DirectoryChooser._choose` already handles it —
    as, one frame further out, does ij1's own `catch (Exception e) {}` at `:64` and `:92`,
    which this reproduces from the other side.
    """
    title, directory, box = payload
    try:
        parent = _parent if _parent is not None and shiboken6.isValid(_parent) else None
        picked = run_choose(parent, title, directory)
        if picked:
            box["picked"] = normalise(picked)
    finally:
        box["done"].set()


def normalise(path: str) -> str:
    """One chosen folder, with the separators `File.getAbsolutePath()` would have used.

    **Qt returns forward slashes on Windows**, where `java.io.File` returns backslashes, and
    the difference is not cosmetic here: `DirectoryChooser._choose` hands this string to
    `IJ.addSeparator`, which appends `File.separator` *only* when the path does not already
    end in one (`IJ.java:1917-1921`), and then to `OpenDialog.setDefaultDirectory`, which the
    next dialog of any kind reads back. A PyFiji that stored Qt's separators would make
    ij1's own `OpenDialog.open:174-175` slash workaround fire on every second open — the
    behaviour `ui/open_dialog.split_picked` exists to prevent, met here on a path with no
    file name on the end of it.

    **No split**, which is the whole difference from that function: `getDirectory()` returns
    one string and nothing downstream wants a name.
    """
    return path.replace("/", os.sep)
