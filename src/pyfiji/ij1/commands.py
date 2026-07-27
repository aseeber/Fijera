"""TRANSCRIPTION — ij/plugin/Commands.java, `Edit ▸ Undo` (and 30 rows besides).

`Commands` is ij1's catch-all plugin for menu rows that need a few lines each:
`Menus.java:140` registers `Edit ▸ Undo` as `ij.plugin.Commands("undo")`, which is
exactly the shape ADR 0008 fixed — a class named after its ij1 source file, reached
by menu label, dispatching on the argument string. So `Edit ▸ Undo` needs no new
kind of thing; it needs a row in `executer.COMMANDS`.

**Only `"undo"` is built.** The other arguments — `new`, `open`, `close`, `save`,
`revert`, `startup`, `about`, `search`, `tab`, `quit` and the rest of
`Commands.java:23-63` — raise `NotTranscribed`, because a class named after a file
is only as transcribed as the branch you reach. Each one is a separate command with
its own behaviour, and several (`open`, `save`, `quit`) touch things this map has
not decided.

The one thing worth noticing about `Commands.undo` (`:72-78`) is what it adds over
calling `Undo.undo()` directly: the **`IJ.noImage()`** when nothing is open. That is
the only feedback `Edit ▸ Undo` ever gives — with an image open and nothing to undo,
ij1 is silent, and the menu row is never greyed out. Reproduced by doing nothing.
"""
from __future__ import annotations

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_converter import NotTranscribed
from pyfiji.ij1.undo import Undo
from pyfiji.ij1.window_manager import WindowManager


class Commands:
    """Commands, Commands.java:14-63. `run(arg)` dispatches on the argument."""

    def run(self, arg):
        """Commands.run, Commands.java:23-63 — one `equals` chain on the argument."""
        if arg == "undo":
            self.undo()                                  # :26
        else:
            raise NotTranscribed(
                f"Commands.run's {arg!r} branch (Commands.java:23-63)")

    def undo(self):
        """Commands.undo, Commands.java:72-78.

        The image check is ij1's and it is the only visible difference between
        this and `Undo.undo()`: with no image open you get the *"There are no
        images open"* dialog, and with an image open but an empty slot you get
        nothing at all.
        """
        imp = WindowManager.current_image
        if imp is not None:                              # :74
            Undo.undo()                                  # :75
        else:
            IJ.no_image()                                # :77
