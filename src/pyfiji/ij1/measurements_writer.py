"""TRANSCRIPTION — ij/plugin/MeasurementsWriter.java, and `File ▸ Save As ▸ Results...`.

Forty-nine lines, one menu row, **three arms and one file**, and the arm a click takes is
decided by a window rather than by the table it writes.

| ij1 | here |
| --- | --- |
| `MeasurementsWriter` (`:10-49`) | `MeasurementsWriter` |
| `run(String)` (`:12-14`) | `MeasurementsWriter.run` |
| `save(String)` (`:16-47`) | `MeasurementsWriter.save` |
| `ResultsTable.save` (`ResultsTable.java:1341-1350`) | `results_table.ResultsTable.save` |
| `ResultsTable.saveAndRename` (`:1352-1358`) | `results_table.ResultsTable.save_and_rename` |

WHERE THE ROW STOPS, AND WHY IT IS THE CHOOSER AND NOT THE WINDOW
==================================================================
`:39`'s `new SaveDialog("Save as Text", "Results", Prefs.defaultResultsExtension())` is the
first statement a click cannot execute, and it is the **fourth** statement of the third arm.
That makes this row a sibling of `roi_writer` (`save14`) and `xy_writer` (`save15`) two and
one props lines above it, and **not** of `text_writer` (`save17`) one line below, which
refuses at a window.

The reading is worth setting down, because `text_writer.py` is the same submenu, the same
first two statements — `WindowManager.getFrontWindow()` then `instanceof ij.text.TextWindow`
— and a different answer. Three things separate them:

* **This class has an arm that is not a window and not an error.** `TextWriter.saveText:25-29`
  falls through to `IJ.error`, so every arm of it that writes a file is behind a class this
  port has no line of; transcribing its `else` would reproduce a measured cell by coincidence,
  and `docs/wayfinder/save-as-rows.md` §3 is that ruling. `MeasurementsWriter.save:27-45`
  falls through to **`ResultsTable`**, a class this port builds eleven hundred lines of, and
  reaches it for the same reason ij1 does: there is no text window to save the text of.
* **The premise is the same premise this time.** `text_writer`'s objection was that ij1 took
  its `else` with a non-null frame of the wrong class and PyFiji takes it with no frame at
  all. Here the condition that decides the arm is `IJ.isResultsWindow()` (`:21`,
  `IJ.java:639-641`, `textPanel!=null`), and it is false in ij1 on every session where the
  user has not measured yet and false here always — one statement, one reason, *no results
  window exists*.
* **Every arm ends at a `SaveDialog` anyway.** `:20` and `:35` both call
  `TextPanel.saveAs(path)`, which opens `new SaveDialog("Save Table", name, ...)` at
  `TextPanel.java:1022` or `new SaveDialog("Save as Text", title, ...)` at `:1041`; `:39` is
  the third. So the window does not decide *whether* a click meets the chooser, only **which**
  of three it meets — and naming the window would price a gate that is not the near one.

AND THE PATH PARAMETER HAS NO NON-EMPTY CALLER IN IJ1'S OWN TREE
=================================================================
`save(String path)` reads `path` twice — `:38`'s `path.equals("")` and `:42`'s
`sd.getDirectory() + file` — and ij1 calls it from exactly two places, both with `""`:
`run:13`, whose argument is `IJ_Props.txt`'s `save16` and therefore always empty, and
`Analyzer.resetCounter:950`'s *"Save N measurements?"* dialog. So `:38` is true at every
call site ij1 has, and `:39` is not one arm of a fork but the only way the arm that works
ever gets a path at all. `docs/wayfinder/macro-fork.tsv:85` records it as
`structural:save-dialog@MeasurementsWriter.save:39`, *one arm of two*, and the two arms are
`SaveDialog`'s own — a macro's `path=` option against a chooser on somebody's screen.

A caller that already has a path is a different thing, and `save` below is written so that
such a caller is served: hand it a non-empty path and the whole third arm runs, which is what
`tools/measurements_writer_survey.py` drives and what
`docs/wayfinder/measurements-writer-reference.tsv` grades.

THE EMPTIEST SESSION IS THE ONE THIS ROW ANSWERS COMPLETELY
============================================================
`:29-37` is reached before `:38`, and it returns `false` outright when the accumulator is
empty and no `"Results"` frame is up. Both of those are built here — `analyzer.get_results_table`
and `window_manager.WindowManagerState.get_frame` — so on a session that has measured nothing
this method runs end to end, touches no chooser, and answers exactly what ij1 answers:
nothing was written, and `false` says so. The row still declares its gap, because
`executer` routes the label and not the state, and because the session where the answer
matters is the one with measurements in it.

`:30-36`'s `WindowManager.getFrame("Results")` is the third window test and the only one of
the three whose *object* this port can produce — `get_frame` walks `_non_image`, which
`PlugInFrame` populates. It answers None here for the reason it answers null in ij1 with the
Results window closed, and the `instanceof TextWindow` beneath it (`:31`) is the same
statically-false test as `:18`.
"""
from __future__ import annotations

from pyfiji.ij1 import prefs
from pyfiji.ij1.save_dialog import SaveDialog

#: The mechanism the row waits on. One sentence, spelled once, so the class door and the row
#: door cannot drift — `avi_writer.NOT_TRANSCRIBED_SENTENCE`'s contract.
#:
#: `ij.io.SaveDialog` is first because that is what `command_survey.MECHANISM_NAMES` matches
#: on, and a sentence that buried it would drop the row out of the mechanism queue silently.
#: The two window arms above the chooser stay in the module docstring and **not** in here:
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires exactly one entry of that
#: table to match a live refusal, and *non-image top-level window* is an entry — which is
#: `text_writer.NOT_TRANSCRIBED_SENTENCE`'s rule read from the other side.
#: **Deleted by [#482](https://github.com/aseeber/PyFiji/issues/482), with `_refuse` under
#: it.** It read *"ij.io.SaveDialog, which MeasurementsWriter.save:39 opens as
#: SaveDialog("Save as Text", "Results", Prefs.defaultResultsExtension()) as the fourth
#: statement of the one arm of three a click here can reach"*, and that chooser is built.
#:
#: **The clause after it is the one worth keeping, because it turned out to be the whole
#: reason this row is quiet.** *"ij1 calls this method from two places and both pass the
#: empty path, so `:38` is true at every call site"* — true, and it is `:29`'s `size()==0`
#: that a click reaches first here. `tools/command_survey.py:4266-4269` names `rt=2` as the
#: one precondition term `precondition` cannot answer, so PyFiji's accumulator is empty where
#: the reference's held two rows: ij1 fell through to `:38`'s chooser and wrote 21 bytes, and
#: PyFiji returns `False` at `:31-32` nine statements above it. The row **runs** and the cell
#: is still ungradeable, for a reason that has nothing to do with the chooser.


class MeasurementsWriter:
    """MeasurementsWriter, MeasurementsWriter.java:10-49. `PlugIn`.

    ij1's own javadoc (`:9`): *"Saves a table as a csv or tab-delimited text file."* — a
    sentence about `ResultsTable.saveAs`, which is where every arm of the class ends up, and
    which has been here since [#327](https://github.com/aseeber/PyFiji/issues/327).
    """

    def run(self, path):
        """run(String), MeasurementsWriter.java:12-14 — `save(path)`, and the result dropped.

        `PlugIn.run` returns void, so `save`'s boolean has nowhere to go from here. That
        matters for one caller and it is not this one: `Analyzer.resetCounter:950` calls
        `save` directly *because* it needs the answer — a `false` there aborts the reset and
        keeps the measurements. Through the menu the same `false` is silent.
        """
        self.save(path)                                       # :13

    def save(self, path):
        """save(String), MeasurementsWriter.java:16-47 — the three arms, and the chooser.

        Returns `True`, `False`, or raises `shortfall.NotTranscribed` at `:39`. The three
        answers are ij1's two plus this port's gap, and which one a caller gets is decided in
        this order:

        * `:17-20` — a front window that is an `ij.text.TextWindow` not called `"Log"`.
          `window_manager.front_window` is built and answers None unless a `PlugInFrame` has
          been activated. **The `"Log"` guard is this class's own and `TextWriter.saveText:19`
          has no equivalent**: the row two lines below in the props table will happily write
          the Log window to a file and this one refuses to call it results.
        * `:21-26` — `IJ.isResultsWindow()`, which is `textPanel!=null` at `IJ.java:639-641`.
          Note what the arm does **not** do: unlike `:20` and `:35` it discards `saveAs`'s
          answer unless it is false, so a cancelled chooser on this arm returns `false` and a
          successful one falls out of the `if` to `:46`'s `return true`.

        **BOTH WINDOW ARMS WERE STATICALLY FALSE UNTIL
        [#493](https://github.com/aseeber/PyFiji/issues/493) AND ARE NOW MERELY NOT TAKEN.**
        This docstring said they could not fire because `ij.text.TextWindow` was *"a class this
        port has no line of"* and `IJ.textPanel` was a field it had no counterpart for; #483
        built the class and #493 built the field, so what makes the arms false today is the
        **state** — no Results window is up when this row is clicked — and not the port.

        Three lines away, and they are the same line twice: both arms end in
        `TextPanel.saveAs(path)` (`:20`, `:24`). ~~*"which is one of the eight `TextPanel`
        methods `ij1/text_panel.py`'s header names and does not build"*~~ —
        **[#528](https://github.com/aseeber/PyFiji/issues/528) built it**, so all three of this
        method's reaches for a `TextPanel` are transcribed and the declared divergence under
        the `:17-26` comment is discharged rather than narrowed. What still decides the arm is
        the state: no Results window is up when this row is clicked, here or in the reference,
        so `:28` is where a click lands and the committed cell does not move.
        * `:27-45` — the accumulator. `ResultsTable.getResultsTable()` is
          `analyzer.get_results_table` (`ResultsTable.java:98-100` is a one-line delegate),
          the `"Results"` frame lookup under it is `window_manager`'s, and the tail is
          `:44`'s `rt.save(path)`.

        **`:29`'s `rt==null` is unreachable from here and is transcribed as the `size()==0`
        half only.** `analyzer.set_results_table(None)` installs a fresh table rather than
        None — ij1's `:1047-1058` does the same — so the accumulator is never absent and the
        `or` has one live operand. `CONTEXT.md`'s twelfth caution: say which half is narrow.
        """
        from pyfiji.ij1 import analyzer, text_window
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.window_manager import WindowManager

        # `:17-26` — **built by [#528](https://github.com/aseeber/PyFiji/issues/528)**, which
        # is the ticket that built `TextPanel.saveAs`. This span was a declared walk-past from
        # #493 until then, and the sentence it was declared under was *"each arm's body is
        # `TextPanel.saveAs(path)`, which `ij1/text_panel.py` names among the eight methods it
        # does not build"* — so the divergence it stated (ij1 saves the panel's lines, PyFiji
        # fell through and saved the table) is gone rather than narrowed. Nothing about this
        # row's committed cell moves: both arms are false in the suite's state and in the
        # reference's, and `:28` is still where a click lands.
        frame = WindowManager.front_window                     # :17
        if (frame is not None and text_window.is_text_window(frame)    # :18
                and frame.get_title() != "Log"):
            tw = frame                                         # :19
            return tw.get_text_panel().save_as(path)           # :20
        if IJ.is_results_window():                             # :21
            tp = IJ.get_text_panel()                           # :22
            if tp is not None:                                 # :23
                if not tp.save_as(path):                       # :24
                    return False                               # :25
            return True                                        # :46
        rt = analyzer.get_results_table()                      # :28
        if rt.size() == 0:                                     # :29 (`rt==null`: see above)
            # `:30` looks the frame up by title and `:31` asks whether it is a `TextWindow`.
            # `get_frame` is built and answers None with no Results window up, so `:31`'s
            # **first** disjunct is what fires and `:33-36` — the third and last reach for a
            # `TextPanel` — is reachable as of #528 and still not taken.
            frame = WindowManager.get_frame("Results")         # :30
            if frame is None or not text_window.is_text_window(frame):   # :31
                return False                                   # :32
            tw = frame                                         # :34
            return tw.get_text_panel().save_as(path)           # :35
        if path == "":                                         # :38
            sd = SaveDialog("Save as Text", "Results",          # :39
                            prefs.get(prefs.RESULTS_EXTENSION))
            file = sd.get_file_name()                          # :40
            if file is None:                                   # :41
                return False                                   # :41
            path = sd.get_directory() + file                   # :42
        return rt.save(path)                                   # :44


# ---------------------------------------------------------------------------

#: `File ▸ Save As ▸ Results...`, and it **is** an `IJ_Props.txt` row:
#: `src/pyfiji/ij1/IJ_Props.txt:65` is `save16="Results...",ij.plugin.MeasurementsWriter`, so
#: the label reaches the menu through the props table `menus.py` already reads and this file
#: adds no item to it. `save14` and `save15` above it are `roi_writer`'s and `xy_writer`'s,
#: which name the same mechanism; `save17` below it is `text_writer`'s, which does not.
#:
#: **`MENU_ROWS` and no `MENU_GAPS` since #482**: the chooser at `:39` was this row's only
#: named gap and it is built, so a click runs the method whole. What a click *does* is still
#: `return False` at `:31-32`, because PyFiji's accumulator is empty where the reference's
#: held two rows — the deleted sentence's paragraph above says why, and it is a precondition
#: this port cannot set rather than a statement it has not transcribed.
MENU_ROWS = {
    "Results...": "",                                         # IJ_Props.txt save16
}

MENU_COMMAND = MeasurementsWriter

#: The one row, because it is built.
BUILT_LABELS = tuple(MENU_ROWS)
