"""TRANSCRIPTION — ij/plugin/TextFileReader.java, `File > Import > Text File... `.

**18 lines, and 15 of them are imports and comments.** The whole class is

    public void run(String arg) {
        new ij.text.TextWindow(arg,400,450);
    }

so the row is a window and nothing else, and [#331](https://github.com/aseeber/PyFiji/issues/331)
files it under that window. There is no reader here at all: the file is read by
`TextWindow.openFile` (`TextWindow.java:147`, one call into the constructor), and if that
answers false the window is disposed and the row does nothing.

WHAT THE COMMITTED CELL SAYS, AND IT IS ONE WINDOW TITLE
========================================================
`docs/wayfinder/command-effects.tsv:52`, both specimens:

    outcome=OK   wins=Results>Results|o.tif

A top-level window named `o.tif` appeared and **nothing else moved** — no image, no Log
line, no ResultsTable. `arg` is `""` here (the props entry is a bare class name), so the
path came from `TextWindow`'s own `OpenDialog`, which is why the window carries the file's
name rather than a title of the plugin's choosing.

`File ▸ Import ▸ Table... ` records the *same* observable (`command-effects.tsv:53`,
`wins=Results>Results|o.tif`) and refuses on a different mechanism —
`simple_commands.MENU_GAPS` names a live `ResultsTable` and its window. The two windows are
`ij.text.TextWindow` and `ij.text.TextWindow` with `isResultsTable` set, one class and two
gaps, which is `command_survey.MECHANISM_NAMES`' distinction between *a displayed
ResultsTable* and *a non-image top-level window* holding for a pair that differ by one
boolean.

WHY THE ROW WAS FILED UNDER THE WINDOW AND NOT UNDER THE DIALOG
================================================================
The constructor's first statement is `super("")` and its second `new TextPanel()`
(`TextWindow.java:142-144`), both before `openFile` ever runs — so the window exists before
the path is asked for, and a `TextWindow` PyFiji could not build is what the click met first.
`ij1/open_dialog.py` has had the dialog since
[#61](https://github.com/aseeber/PyFiji/issues/61), and paying for it a second time would
have named a mechanism PyFiji already had.

AND THE WINDOW IT WAITED ON WAS ONE OF FOUR, NOT THE CLASS
===========================================================
[#528](https://github.com/aseeber/PyFiji/issues/528). [#483](https://github.com/aseeber/PyFiji/issues/483)
built `ij.text.TextWindow` and this row did not move, because the sentence below named the
**fourth** constructor rather than the class — and the fourth is the one that does not call
`create`. `ij1/text_window.py`'s §THE FOURTH CONSTRUCTOR IS NOT `create` is the nine
statements that separates it from the three #483 built, and the sharpest of them is that this
window has **no menu bar**: `File ▸ Save As...` is on every other `TextWindow` in ij1 and is
not on the one this row opens.

What the row now runs is `open_file_window` → `ui/text_window.TextWindow.from_file` →
`text_window.open_file`, and the file is read by the last of those, not here. The cell is
reproduced through the macro arm of `ij.io.OpenDialog`, which is the only reason a row whose
whole job is to ask a person for a file has a committed cell at all.
"""
from __future__ import annotations

from pyfiji.ij1 import text_window

#: `new ij.text.TextWindow(arg, 400, 450)`, `:15` — the two numbers the row passes, which
#: are the whole of what it decides. On this constructor they are the window's size and
#: nothing else: `:149`'s `setSize(width, height)` has no `Prefs.getLocation` arm in front of
#: it, unlike `create:123`, so unlike `Results` and `Log` these two are never discarded.
WINDOW_WIDTH = 400
WINDOW_HEIGHT = 450


class TextFileReader:
    """TextFileReader, TextFileReader.java:12-18. `PlugIn`, one row, one statement."""

    def run(self, arg):
        """run(String), TextFileReader.java:14-16 — `new TextWindow(arg, 400, 450)`.

        `arg` is the window's path in ij1's signature and is `""` from every menu row
        (`IJ_Props.txt`'s `import05` is a bare class name), so the dialog inside
        `TextWindow.openFile` is what answers it — and under a macro that dialog answers from
        `path=` without opening. The argument is passed through unread here because ij1
        passes it through unread: there is no branch on it in this class.

        The window is **dropped on the floor**, which is ij1's: the constructor's effects are
        the registration and the title, and `run` returns void. A cancelled chooser answers
        `None` and that is not an error either — `:153`'s `dispose()`.
        """
        text_window.open_file_window(arg, WINDOW_WIDTH, WINDOW_HEIGHT)   # :15


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — **trailing space included**, `IJ_Props.txt`'s own
#: spelling of `import05`. `MENU_ROWS` since
#: [#528](https://github.com/aseeber/PyFiji/issues/528); it was `MENU_GAPS` naming the fourth
#: constructor, and the constructor is built.
MENU_ROWS = {
    "Text File... ": "",                                      # IJ_Props.txt import05
}

MENU_COMMAND = TextFileReader

#: The one row, because it is built.
BUILT_LABELS = tuple(MENU_ROWS)
