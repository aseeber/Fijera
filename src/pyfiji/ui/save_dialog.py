"""SCAFFOLDING — the Qt half of `SaveDialog`'s AWT arm, the writing twin of `ui/open_dialog`.

`ij1/save_dialog.py` decides *which* dialog and reads the answer back; this module puts the
dialog on screen. It is short for the reason its sibling's docstring gives in full and which
is not repeated here: on Windows a `java.awt.FileDialog` is not Java drawing a dialog — AWT
owns a handle and the **shell** draws everything inside it, and Qt's static
`QFileDialog.getSaveFileName` reaches the same `#32770` common dialog from the same
`GetSaveFileName` family. The two toolkits converge because neither is drawing it.
[#61](https://github.com/aseeber/PyFiji/issues/61) measured the arm and
`docs/wayfinder/open-dialog-win32.tsv` is the Win32 side of that reading.

WHAT IS DIFFERENT FROM THE READING SIDE, AND IT IS ONE ARGUMENT
==============================================================
`FileDialog.SAVE` (`SaveDialog.java:192`) is a constructor argument on ij1's side and a
different static on Qt's. What the mode buys is the **shell's own overwrite prompt**: a
SAVE-mode common dialog asks *"…already exists. Do you want to replace it?"* before it
returns, so `SaveDialog` has nothing to ask. That is why ij1's only overwrite dialog on this
path is the macOS one at `:217-227` — the platform has already asked everywhere else — and
why `ij1/save_dialog._replace_file_dialog` is named rather than built.

`QFileDialog.getSaveFileName` asks the same prompt for the same reason, so PyFiji inherits
the behaviour rather than reproducing it. Nothing here suppresses it: a port that passed
`QFileDialog.DontConfirmOverwrite` would be quieter than both ij1 and the platform.

WHAT HAS NO REFERENCE PIXEL
===========================
The same three readings `ui/open_dialog` records, with the same answers: no **widget**
reference, because no ij1 component paints this and `FileDialog` has no component tree; no
**renderer** reference, because Java2D is not involved; and a **platform** reading that is
reachable and declined, because a shell file dialog draws this machine's own folder listing
and its address bar spells the default directory, so a capture would be a redaction leak
arriving in the shape of a reference asset and `tools/redaction_sweep.py` cannot read a PNG.

THE HOP IS ADR 0009's, ALREADY DECIDED
======================================
Emit on the `Marshal`, wait on a `threading.Event`, `AutoConnection` making one code path
serve both entry points. `run_save` is factored out for the reason `run_open` and
`generic_dialog.run_modal` are: **the suite must not show windows**, and a native file dialog
waits for a person, so a test that reached one would hang rather than fail.
"""
from __future__ import annotations

import os
import threading

import shiboken6
from PySide6.QtWidgets import QFileDialog

from pyfiji.ij1 import save_dialog
from pyfiji.ui.command_thread import marshal, marshal_thread_is_current

#: Set by `install`; the main window. `SaveDialog.save`'s `:190-191` picks
#: `IJ.getInstance()` or a lazily made `Frame`, and PyFiji's `None` is that second case.
_parent = None

#: The `Marshal` whose `save_file_dialog` signal `_save` is connected to, or `None`. **The
#: object and not a boolean**, for the reason `ui/open_dialog.install` gives at length: a
#: flag reading "connected" about a `Marshal` a test has since replaced means the next emit
#: reaches nobody and `_show` waits forever.
_connected_to = None


def install(main_window=None):
    """Point `ij1/save_dialog.show_listener` at this module.

    Called once, by the main window, next to `ui.open_dialog.install`. A test that wants no
    dialog on screen simply never calls it, and `SaveDialog._save` then refuses by name
    instead of failing inside Qt.
    """
    global _parent, _connected_to
    _parent = main_window
    save_dialog.show_listener = _show
    current = marshal()
    if _connected_to is not current:
        current.save_file_dialog.connect(_save)
        _connected_to = current


def _show(title, directory, file_name):
    """`FileDialog.show()`'s contract for the SAVE mode. Blocks until dismissed.

    Returns `(directory, name)` or `None`. The `None` is `SaveDialog.save`'s `:206` null
    `getFile()`, which `:231` reads as the cancel — and which, unlike the reading side's,
    reaches `:230` first, so the *directory* is read back off the dialog even on a cancel.
    PyFiji's pair is `(None, None)` there for the reason `ij1/save_dialog._save` states: a
    Qt cancel hands back no path at all, so there is no directory to have read.
    """
    box: dict = {"done": threading.Event(), "picked": None}
    marshal().save_file_dialog.emit((title, directory, file_name, box))
    # An undeliverable same-thread emit becomes an error here rather than a wait forever —
    # `ui/open_dialog._show` carries the account of the session that cost.
    if marshal_thread_is_current() and not box["done"].is_set():
        raise RuntimeError(
            "Marshal.save_file_dialog was emitted on its own thread and nothing received "
            "it, so the dialog can never answer. ui/save_dialog.install has not run "
            "against this Marshal — see its connection guard")
    box["done"].wait()
    return box["picked"]


def run_save(parent, title, directory, file_name):
    """`fd.show()` — the only line that puts a window on screen. Substituted by tests.

    `QFileDialog.getSaveFileName` and **not** a constructed `QFileDialog`, for
    `ui/open_dialog.run_open`'s reason: the static convenience function is the one that asks
    the platform for its own dialog, which is what makes this the same `#32770` window AWT's
    `FileDialog` produces.

    No filter and no default suffix. `SaveDialog.save` sets a file and a directory
    (`:193-204`) and nothing else, and the extension repair is `ij1/save_dialog`'s `:208-211`
    — which runs on whatever the dialog returns. A `defaultSuffix` here would do that repair
    a second time, in Qt's spelling rather than ij1's, and the two disagree: ij1 replaces a
    short extension and Qt appends only when there is none.
    """
    start = directory or ""
    if file_name:
        start = start + file_name
    path, _selected_filter = QFileDialog.getSaveFileName(parent, title, start)
    return path


def _save(payload):
    """The GUI-thread end. Always sets the Event, however the dialog ends.

    The `finally` is load-bearing rather than hygiene, for `ui/generic_dialog._open`'s
    reason: a throw while building the dialog would otherwise park the command thread on
    `wait()` for the rest of the session with no window on screen to explain why.
    """
    title, directory, file_name, box = payload
    try:
        parent = _parent if _parent is not None and shiboken6.isValid(_parent) else None
        path = run_save(parent, title, directory, file_name)
        if path:
            box["picked"] = split_picked(path)
    finally:
        box["done"].set()


def split_picked(path: str):
    """One chosen path, as the `(directory, name)` pair `FileDialog` reports separately.

    `ui/open_dialog.split_picked`'s body and its whole argument: `getDirectory()` ends in
    the separator and `getFile()` is the bare name, Qt returns one joined path with forward
    slashes on Windows, and the separator is normalised to `os.sep` because a PyFiji that
    stored Qt's spelling would make ij1's own Windows repair fire on every second save.

    It is a **second function rather than an import** because the two sides do not repair
    the same way and a reader who found one shared helper would conclude they do:
    `OpenDialog.open:174-175` rewrites `/` to `\\` unconditionally, and
    `SaveDialog.save:196-202` asks for `getCanonicalPath()` and only when the directory
    exists. This end of the seam agrees; the other end does not.
    """
    normalised = path.replace("/", os.sep)
    cut = normalised.rfind(os.sep)
    if cut == -1:
        return "", normalised
    return normalised[:cut + 1], normalised[cut + 1:]
