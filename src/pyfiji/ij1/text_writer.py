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

THE THREE ARMS, AND WHAT EACH TICKET PAID FOR
==============================================
#483 built `ij.text.TextWindow` — `ui/text_window.py` and `ij1/text_panel.py` — so **`:19`'s
`instanceof` became answerable**, and #495 built `ij.plugin.frame.Editor`, so **`:22`'s did
too**. Neither made the row run, because the work is one statement past each test.
[#528](https://github.com/aseeber/PyFiji/issues/528) built those two statements:

* `:20-21` is `getTextPanel()` and then `TextPanel.saveAs("")` — 66 lines
  (`TextPanel.java:1010-1075`) that fork on the panel's `ResultsTable` and end in either
  `ResultsTable.saveAndRename` or a `PrintWriter` over `TextPanel.save`.
  `ij1/text_panel.py`'s §THE FILE is the pair.
* `:24` is `Editor.saveAs()` (`Editor.java:1315-1344`), which picks a default directory from
  the title's suffix, opens the **four-argument** `SaveDialog` and then calls
  `Editor.save:442-470` — the one that normalises the text area's line endings through a
  `BufferedReader` round trip. `ui/editor.Editor.save` is that method and its docstring is the
  finding.

So the two arms that do the work write through **two different writers that do not agree
about anything**: the panel writes `println` over its rows, strips one trailing tab per row
and can substitute commas; the editor writes `newLine()` over a re-split of one string and
can substitute nothing. One menu row, two file formats, chosen by which window is in front.

THE `else` WAS REACHABLE ALL ALONG AND TRANSCRIBING IT WOULD HAVE BEEN A COINCIDENCE
=====================================================================================
This is the ruling that kept the row refusing for four tickets, and it is worth reading in
all three of its states.

**Before #483** PyFiji had neither class, so both `instanceof` tests were statically false; a
transcription of the `else` alone would have compiled, run, and reproduced the measured cell
on both specimens. It would also have been a row that agrees with ij1 on one observation and
disagrees with it on the only condition the method tests. **The premise was not even the same
premise**: ij1 reached the `else` with `frame` non-null and of the wrong class — the
reference's front window on both preconditions is an `ImageWindow` — while PyFiji's
`_front_window` had exactly one writer in the whole port, `PlugInFrame`'s activation and
focus-gained paths, so `front_window` was `None` and `:19`'s **first** conjunct was what
failed. Same statement, a different reason, and nothing in the cell can tell the two apart.

**After #483 the premise was ij1's** for `:19`, because `ui/text_window.TextWindow` writes
`_front_window` from `changeEvent` and a `Keyboard Shortcuts` window really is a non-null
front window of the wrong class for `:22`. What stopped the row was no longer the condition:
it was `TextPanel.saveAs`, the work the *true* arm does. Transcribing the `else` then would
have given a user with a text window in front an error dialog saying the command *"requires a
TextWindow"* while one was in front of them, which is a worse lie than the one this ruling was
written to avoid. That is
[ADR 0018](../../../docs/adr/0018-refusal-classes.md)'s question exactly: the promise a row
makes to a user.

**After #528 the `else` is the arm this port takes on the reference's preconditions and the
two true arms are both live**, so none of that is a coincidence any more. The one divergence
left is the one the first paragraph named and it is *below* the row: PyFiji's `front_window`
is `None` where the reference's was an `ImageWindow`, so `:19` still fails on its first
conjunct rather than on its `instanceof`. That is `ij.gui.ImageWindow`'s absence from the
registry and not this class's, it is stated here rather than guarded, and the test asserts the
`else` **both ways** — with no front window and with a front window of the wrong class — so
the cell is graded against the premise ij1 had as well as against the one this port has.

ONE SUBMENU, TWO GATES, AND THIS ROW WAS BEHIND BOTH
=====================================================
`File ▸ Save As` has **17** ij1-backed rows. Eleven of them are one class at eleven
arguments — `ij.plugin.filter.Writer`, whose refusal names `ij.io.SaveDialog` (`writer.py`) —
so the submenu's characteristic wall is the file chooser.

Both of this row's working arms end at that same wall: `TextPanel.saveAs` opens
`new SaveDialog("Save Table", ...)` at `TextPanel.java:1022` and `new SaveDialog("Save as
Text", ...)` at `:1041`, and `Editor.saveAs` opens `new SaveDialog("Save As...", ...)` at
`Editor.java:1327`. **The window was simply the nearer gate**, and
[#482](https://github.com/aseeber/PyFiji/issues/482) had already taken the far one down —
which is why #528 could pay the near one and reach a built chooser on all three. Its sibling
in this ticket, `Image Sequence... `, is the one row of the seventeen that meets neither:
`StackWriter.java` does not contain the string `SaveDialog` at all, because it asks for a
*folder* with `GenericDialog.addDirectoryField` and stops one statement earlier still, on the
directory that field defaults to.

**The three captions are three strings and one macro key.** `"Save Table"`, `"Save as Text"`
and `"Save As..."` all trim to `save` under `Macro.trimKey` (`Macro.java:159-168`), which
`Macro.getValue:116` calls first and which
`save_dialog.is_macro`'s docstring already records — so a macro cannot steer one of this row's
arms without steering whichever of the three it lands in, and `path=` is the key every
committed cell in this file was driven with.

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

# ~~`NOT_TRANSCRIBED_SENTENCE`~~ — **deleted by
# [#528](https://github.com/aseeber/PyFiji/issues/528)**, with `_refuse` under it. It read
# *"non-image top-level window whose text is written to a file -- TextWriter.saveText:19 asks
# whether the front window is an ij.text.TextWindow and :22 whether it is an
# ij.plugin.frame.Editor, #483 built the first and #495 the second, and neither arm writes
# anything: :20 is TextPanel.saveAs (TextPanel.java:1010-1077) and :24 is Editor.saveAs
# (Editor.java:1315-1344), which is the same file writing reached from the other class. So
# both instanceof tests are answerable for the first time and the row is stopped one
# statement past each of them"*.
#
# **One clause of it was wrong and the correction is the ticket's.** *"the same file writing
# reached from the other class"* — the two are not the same writing and are not reached from
# one place: `TextPanel.saveAs` forks on a `ResultsTable` and writes `println` over the
# panel's rows with a tab strip and an optional comma substitution, and `Editor.saveAs` picks
# a directory from the title's suffix and writes `newLine()` over a re-split of the text
# area. Same menu row, two formats. The module docstring's §THE THREE ARMS is the reading;
# the sentence's own word *"same"* is what a sentence written from a refusal rather than from
# a transcription looks like.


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
        """saveText(), TextWriter.java:17-31 — the three-armed question, whole.

            Frame frame = WindowManager.getFrontWindow();
            if (frame!=null && (frame instanceof TextWindow)) { ... tp.saveAs(""); }
            else if (frame!=null && (frame instanceof Editor)) { ... ed.saveAs(); }
            else IJ.error("Save As Text", "...");

        **The two `instanceof` tests are protocol tests here**, for the reason
        `text_window.is_text_window` argues at length: `ij1/` may not import `ui/` (ADR 0009),
        the registry holds every non-image window there is, and a `getTextPanel` among frames
        is a `TextWindow` in both languages. `editor.is_editor` is the second of the pair and
        its docstring carries the same grep.

        **`frame!=null` is asked twice** (`:19`, `:22`) where one test above the `if` would
        have done, and both are kept: a reader comparing this with ij1 will count three null
        tests in seven lines and is entitled to find them.

        **`:21` passes `""` and `:24` passes nothing**, which is the whole of how the two arms
        differ at this level — `TextPanel.saveAs("")` means *ask*, and `Editor.saveAs()` has
        no path parameter to ask with. What each then does is two different file formats; the
        module docstring's §THE THREE ARMS is the reading.

        `IJ.error` at `:26` aborts a running macro (`ij1/ij.py`'s `error`), which is the cell's
        `threw=java.lang.RuntimeException: Macro canceled`.
        """
        from pyfiji.ij1 import editor, text_window
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        frame = WindowManager.front_window                    # :18
        if frame is not None and text_window.is_text_window(frame):     # :19
            tp = frame.get_text_panel()                       # :20
            tp.save_as("")                                    # :21
        elif frame is not None and editor.is_editor(frame):   # :22
            ed = frame                                        # :23
            ed.save_as()                                      # :24
        else:
            IJ.error(ERROR_TITLE, ERROR_MESSAGE)              # :26-29


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. No trailing space — `IJ_Props.txt`'s `save17` has none,
#: unlike `save07` and `save08` two rows above it. `MENU_ROWS` since
#: [#528](https://github.com/aseeber/PyFiji/issues/528); it was `MENU_GAPS` naming a window
#: whose text is written to a file, and both writers are built.
MENU_ROWS = {
    "Text...": "",                                            # IJ_Props.txt save17
}

MENU_COMMAND = TextWriter

#: The one row, because it is built.
BUILT_LABELS = tuple(MENU_ROWS)
