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

WHY THE ROW IS FILED UNDER THE WINDOW AND NOT UNDER THE DIALOG
==============================================================
The constructor's first statement is `super("")` and its second `new TextPanel()`
(`TextWindow.java:142-144`), both before `openFile` ever runs — so the window exists before
the path is asked for, and a `TextWindow` PyFiji cannot build is what the click meets first.
`ij1/open_dialog.py` has the dialog ([#61](https://github.com/aseeber/PyFiji/issues/61)),
and paying for it a second time would name a mechanism PyFiji already has.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `new ij.text.TextWindow(arg, 400, 450)`, `:15` — the two numbers the row passes, which
#: are the whole of what it decides. Declared even though the refusal is above them, for
#: `thread_lister.WINDOW_TITLE`'s reason.
WINDOW_WIDTH = 400
WINDOW_HEIGHT = 450

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `MECHANISM_NAMES` entry to match a live refusal — so the comparison
#: with `Table... `'s gap is in this module's docstring and never inside the refusal, which
#: is `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule.
NOT_TRANSCRIBED_SENTENCE = (
    "file constructor for the non-image top-level window ij.text.TextWindow, which is the "
    "whole of TextFileReader.run:15 -- new TextWindow(arg, 400, 450) is the FOURTH of that "
    "class's four constructors (TextWindow.java:141-154) and the one #483 did not build: it "
    "builds the frame and its TextPanel before it reads anything, opens the file through "
    "ij.io.OpenDialog and disposes the window if TextWindow.openFile answers false; the "
    "file is read there and not here")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `thread_lister._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`,
    which wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method
    body is how the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


class TextFileReader:
    """TextFileReader, TextFileReader.java:12-18. `PlugIn`, one row, one statement."""

    def run(self, arg):
        """run(String), TextFileReader.java:14-16.

        `arg` is the window's path in ij1's signature and is `""` from every menu row, so
        the dialog inside `TextWindow.openFile` is what answers it. Nothing reads the
        argument here because nothing can: the statement it is passed to does not exist.
        """
        _refuse()                                             # :15


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers — **trailing space included**, `IJ_Props.txt`'s own
#: spelling of `import05`.
MENU_GAPS = {
    "Text File... ": NOT_TRANSCRIBED_SENTENCE,                # IJ_Props.txt import05
}
