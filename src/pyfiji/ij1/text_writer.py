"""TRANSCRIPTION — ij/plugin/TextWriter.java, `File > Save As > Text...`.

**The whole class is 23 lines and it is one three-armed question about a window.**

    void saveText() {
        Frame frame = WindowManager.getFrontWindow();                             :18
        if (frame!=null && (frame instanceof TextWindow)) {                       :19
            TextPanel tp = ((TextWindow)frame).getTextPanel();                    :20
            tp.saveAs("");                                                        :21
        } else if (frame!=null && (frame instanceof Editor)) {                    :22
            Editor ed = (Editor)frame;                                            :23
            ed.saveAs();                                                          :24
        } else {                                                                  :25
            IJ.error("Save As Text", "This command requires a TextWindow, ...");  :26-29
        }
    }

`WindowManager.getFrontWindow` is built (`ij1/window_manager.py`'s `front_window`). **Both
arms that do the command's work are still not**, and neither is a transcription gap: `ij.text.
TextWindow` (`TextWindow.java:17`, a `Frame`) and `ij.plugin.frame.Editor` (`Editor.java:19`,
a `PlugInFrame`) were two classes this port had no line of when
[#333](https://github.com/aseeber/PyFiji/issues/333) wrote this file, and
`window_manager.set_window`'s docstring had already named the first as *the other half of the*
non-image top-level window *mechanism*. So this row joins a queue it did not lengthen and
costs no new name.

WHAT [#483](https://github.com/aseeber/PyFiji/issues/483) CHANGED, AND WHY THE ROW STILL
REFUSES
=========================================================================================
#483 built `ij.text.TextWindow` — `ui/text_window.py` and `ij1/text_panel.py` — so **`:19`'s
`instanceof` is answerable for the first time**. The row is still refused, and the reason has
moved one statement:

* `:19` can now be **true**, and when it is, `:20-21` is `getTextPanel()` and then
  `TextPanel.saveAs("")` — 68 lines (`TextPanel.java:1010-1077`) ending in a
  `new SaveDialog("Save Table"/"Save as Text", ...)` and a `ResultsTable.save` fork. That
  method is not built. `ui/text_window.MENU_CENSUS`' *File ▸ Save As...* is the same debt
  from the window's side.
* `:22`'s `instanceof Editor` is still **statically false**, because `ij.plugin.frame.Editor`
  is a class this port has no line of. It is also **unobservable**: nothing here can put an
  `Editor` in front, so the arm could not be taken even if the test were written.

THE `else` IS REACHABLE, AND UNTIL #483 TRANSCRIBING IT WOULD HAVE BEEN A COINCIDENCE
======================================================================================
This is the ruling, and the half of it that has changed is worth reading in both directions.

**Before #483** PyFiji had neither class, so both `instanceof` tests were statically false; a
transcription of the `else` alone would have compiled, run, and reproduced the measured cell
on both specimens. It would also have been a row that agrees with ij1 on one observation and
disagrees with it on the only condition the method tests. **The premise was not even the same
premise**: ij1 reached the `else` with `frame` non-null and of the wrong class — the
reference's front window on both preconditions is an `ImageWindow` — while PyFiji's
`_front_window` had exactly one writer in the whole port, `PlugInFrame`'s activation and
focus-gained paths, so `front_window` was `None` and `:19`'s **first** conjunct was what
failed. Same statement, a different reason, and nothing in the cell can tell the two apart.

**After #483 the premise is ij1's**, because `ui/text_window.TextWindow` writes
`_front_window` from `changeEvent` and a `Keyboard Shortcuts` window really is a non-null
front window of the wrong class for `:22`. What stops the row is no longer the condition: it
is `TextPanel.saveAs`, the work the *true* arm does. Transcribing the `else` now would give
a user with a text window in front an error dialog saying the command *"requires a
TextWindow"* while one is in front of them, which is a worse lie than the one this ruling was
written to avoid. That is
[ADR 0018](../../../docs/adr/0018-refusal-classes.md)'s question exactly: the promise a row
makes to a user.

ONE SUBMENU, TWO GATES, AND THIS ROW IS IN FRONT OF BOTH
=========================================================
`File ▸ Save As` has **17** ij1-backed rows. Eleven of them are one class at eleven
arguments — `ij.plugin.filter.Writer`, whose refusal names `ij.io.SaveDialog` (`writer.py`) —
so the submenu's characteristic wall is the file chooser.

Both of this row's working arms end at that same wall: `TextPanel.saveAs` opens
`new SaveDialog("Save Table", ...)` at `TextPanel.java:1022` and `new SaveDialog("Save as
Text", ...)` at `:1041`, and `Editor.saveAs` opens `new SaveDialog("Save As...", ...)` at
`Editor.java:1327`. **The window is simply the nearer gate.** Its sibling in this ticket,
`Image Sequence... `, is the one row of the seventeen that meets neither: `StackWriter.java`
does not contain the string `SaveDialog` at all, because it asks for a *folder* with
`GenericDialog.addDirectoryField` and stops one statement earlier still, on the directory
that field defaults to.

THE CELL
========
`docs/wayfinder/command-effects.tsv:86`, both specimens, 51 ms and 48 ms:

    outcome=THREW   wins=Results>Results|Log
    log=none>Save As Text: This command requires a TextWindow, such
        as the "Log" window, or an Editor window. Use
        File>Save>Text Image to save an image as text.
    threw=java.lang.RuntimeException: Macro canceled

`macro-fork.tsv:86` is the shortest row in that file — every column but the verdict is `-`,
because there is no dialog, no checkbox and no `Macro.getOptions` call anywhere in the class,
so the two arms of `docs/wayfinder/the-macro-fork.md` cannot differ here. An invariant cell
with nothing to be invariant *about*.

**ij1's message points at a row one submenu up that is not the one it names.** *"Use
File>Save>Text Image"* — the label in 1.54p's props is `save04`, `"Text Image..."` under
`File ▸ Save As`, not under `File ▸ Save`; `File ▸ Save` is a single row
(`ij.plugin.Commands("save")`). Read, not repaired: the string is ij1's and a transcription
that corrected it would be inventing a sentence ij1 never wrote.
"""
from __future__ import annotations

from pyfiji.ij1.shortfall import NotTranscribed

#: `IJ.error`'s title, `:26`. Not the class's name and not a menu path — the only row in
#: this submenu whose error title is the label with the submenu's word folded in.
ERROR_TITLE = "Save As Text"

#: `:27-29`, the three literals ij1 concatenates, joined by the newlines it writes between
#: them. The reference's `log=` term renders each `\n` as ` \n ` (`command-effects.md`), so
#: this is the string before that rendering, which is what a later transcription would have
#: to produce.
ERROR_MESSAGE = ('This command requires a TextWindow, such\n'
                 'as the "Log" window, or an Editor window. Use\n'
                 'File>Save>Text Image to save an image as text.')

#: The mechanism this row waits on. One sentence, because
#: `tests/test_command_registry.py`'s `test_the_patterns_are_disjoint_over_every_live_refusal`
#: requires exactly one `MECHANISM_NAMES` entry to match a live refusal — so the reading about
#: `ij.io.SaveDialog` behind both arms stays in this module's docstring and never inside the
#: refusal, which is `thread_lister.NOT_TRANSCRIBED_SENTENCE`'s rule.
NOT_TRANSCRIBED_SENTENCE = (
    "non-image top-level window whose text is written to a file -- TextWriter.saveText:19 "
    "asks whether the front window is an ij.text.TextWindow and :22 whether it is an "
    "ij.plugin.frame.Editor, #483 built the first and #495 the second, and neither arm "
    "writes anything: :20 is TextPanel.saveAs (TextPanel.java:1010-1077) and :24 is "
    "Editor.saveAs (Editor.java:1315-1344), which is the same file writing reached from the "
    "other class. So both instanceof tests are answerable for the first time and the row is "
    "stopped one statement past each of them")


def _refuse():
    """One raiser, so the class door and the row door say the same sentence.

    `avi_reader._refuse`'s contract: `MENU_GAPS` hands its value to `NeedsMechanism`, which
    wraps it in *"PyFiji has no ... yet"*, and a second spelling inside the method body is how
    the two drift.
    """
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED_SENTENCE} yet")


class TextWriter:
    """TextWriter, TextWriter.java:11-33. `PlugIn`.

    ij1's own javadoc (`:9-10`): *"This plugin implements the File/Save As/Text command,
    which saves the contents of Editor windows and TextWindows (e.g., "Log" and
    "Results")."* — so the class's whole subject is the two window kinds PyFiji has not got,
    and `run`'s argument is never read.
    """

    def run(self, arg):
        """run(String), TextWriter.java:13-15 — `saveText()`, and nothing else.

        The parameter is declared and unused, which is `PlugIn`'s interface rather than this
        class's choice: `IJ_Props.txt`'s `save17` is a bare class name, so the argument is
        `""` on every click and there is no branch that could read it.
        """
        self.save_text()

    def save_text(self):
        """saveText(), TextWriter.java:17-31 — the three-armed question, refused.

        The refusal is `:19`, not `:18`: `WindowManager.getFrontWindow` is built, and as of
        [#483](https://github.com/aseeber/PyFiji/issues/483) it can answer with a real
        `ij.text.TextWindow` rather than only with `None`. See the module docstring on why
        the `else` at `:25-29` is still not transcribed — and on why the reason changed when
        the window landed.
        """
        _refuse()                                             # :19


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `save17` has none,
#: unlike `save07` and `save08` two rows above it.
MENU_GAPS = {
    "Text...": NOT_TRANSCRIBED_SENTENCE,                      # IJ_Props.txt save17
}
