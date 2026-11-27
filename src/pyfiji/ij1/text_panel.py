"""TRANSCRIPTION — ij/text/TextPanel.java, the table model behind every `ij.text.TextWindow`.

[#483](https://github.com/aseeber/PyFiji/issues/483). 1,231 lines of Java, of which **this
module is the ~260 that hold data**: the headings, the rows, the selection and the three
accessors a row reads. Everything else in that file is a widget — a `TextCanvas`, two
`Scrollbar`s, a `PopupMenu`, a find dialog, a sorter and a saver — and ij1's own class
comment says which half is which: *"an unlimited size text panel with tab-delimited, labeled
and resizable columns"* (`:19-21`). The columns are the model; *resizable* is not.

Findings: `docs/wayfinder/text-window.md`.

WHY THE MODEL IS A MODULE OF ITS OWN AND NOT A FIELD OF THE WINDOW
==================================================================
`ij.text.TextWindow` holds exactly one of these (`TextWindow.java:28`) and hands it out with
`getTextPanel()` (`:255-257`), so the two could have been one class here. They are not, for
a reason this port has already had to make twice: **the rows read the model and never the
window.** `TextWriter.saveText:20` is `((TextWindow)frame).getTextPanel()` and then
`tp.saveAs("")`; `ResultsTable.show` reaches `IJ.getTextPanel()`; `TextPanel.getResultsTable`
is what `Analyze ▸ Summarize` asks. A model in `ij1/` is testable with no Qt at all, which is
what `tests/test_text_window.py` does for all but three of its assertions, and it is the same
split `ij1/line_width_adjuster.py` and `ui/line_width_adjuster.py` make for a window whose
model is two numbers.

`vData` IS A `Vector<char[]>` AND THAT IS OBSERVABLE, ONCE
==========================================================
`:34` is `Vector vData` and every element put in it is a `char[]` — `:184`, `:228`, `:1120`
all call `toCharArray()`, and `:1110` calls `new String(...)` to get one back out. A Python
list of `str` is the same thing for every reader **except `getChars`**, which walks the
array looking for tabs (`:248-289`) and has three answers a `String.split("\t")` does not
have:

* an **empty field** — two adjacent tabs — is `null` (`:275-276`), not `""`;
* a column index past the line's last tab is `null` (`:268-269`), not an IndexError;
* a line whose last character is a tab has no final column at all, by the same `:268` exit.

So `get_chars` below is transcribed as the walk rather than as a split, and `get_cell`
keeps ij1's `null` by answering `None`. `tests/test_text_window.py` §2 is those three cases.

WHAT IS HERE AND WHAT IS A WIDGET
=================================
    :124-148   setColumnHeadings        the headings, and the clear that comes with them
    :151-169   getColumnHeadings, updateColumnHeadings
    :181-232   appendLine, append, append(ArrayList), appendWithoutUpdate
    :242-289   getCell, getChars
    :898-954   clear, selectAll, resetSelection, setSelection
    :1078-1136 getText, setTitle, getLineCount, getLine, setLine, getSelection{Start,End}
    :1138-1149 setResultsTable, getResultsTable
    :1201-1205 flush

Not here, and each for one reason:

* **`tc`, `sbHoriz`, `sbVert`, `iColWidth`, `iRowHeight`, `iX`, `iY`, `iFirstRow`** — the
  canvas, the two scrollbars and the pixel geometry they need. `ui/text_window.py` draws the
  rows with a `QTableWidget` and lets Qt own all of it; §WHAT `isShowing()` GUARDS below is
  where that costs something.
* **`pm` and the two `Menu`s** (`:100-117`, `:1174-1190`) — a popup and the *File*/*Edit*
  menus `TextWindow.addMenuBar` hands down. Every item on them is a row of its own or a
  command this port has not built, and `ui/text_window.py` says which.
* ~~**`saveAs`, `save`**~~ — **built by
  [#528](https://github.com/aseeber/PyFiji/issues/528)**, which is the ticket that made
  `File ▸ Save As ▸ Text...` run. §THE FILE below is the pair; `find`, `sort`, `duplicate`,
  `rename`, `copySelection` and `doCommand` are the six that remain, and each is still
  somebody's command.
* **`getOrCreateResultsTable`** (`:1153-1172`), which writes a CSV to the temp directory and
  reads it back to *invent* a table. Named rather than built: its caller is `sort()` and
  `Table ▸ Sort...` is not a row this ticket touches.

WHAT `isShowing()` GUARDS, AND WHY EVERY GUARD IS TAKEN HERE
=============================================================
Four methods end with `if (isShowing()) { updateDisplay(); unsavedLines = true; }` —
`:187-194`, `:207-210`, `:219-222` and `setFont`'s `:177`. Two different things sit behind
that one test:

1. `updateDisplay()` and `adjustHScroll()`, which are repaints. Those are the widget's and
   have no counterpart here.
2. **`unsavedLines = true`**, which is *model state*: `TextWindow.saveContents:348` reads it
   to decide whether closing the Results window offers to save, and a panel appended to while
   it was off screen claims nothing needs saving.

So the flag cannot be dropped with the repaint it shares a guard with. `append_line`,
`append` and `append_list` below set it **unconditionally**, and that is a stated divergence
rather than a transcription: ij1's panel is always showing by the time a row appends to it
(`TextWindow.create` calls `show()` at `:131`, before any caller has the object), so the
guard has no false arm any row can reach. `appendWithoutUpdate` (`:226-232`) does **not**
set it in ij1 and does not here — which is why `TextWindow`'s constructors, which append
through `append`, arm the flag and `CommandLister`'s do too.

TWO METHODS THAT DIFFER BY ONE STATEMENT, AND THE STATEMENT IS THE ROWS
=======================================================================
`setColumnHeadings` (`:124`) and `updateColumnHeadings` (`:155`) are the same fifteen lines
twice, and the difference is that the first one **throws the table away**: `flush()`,
`vData = new Vector()`, `iRowCount = 0`, `resetSelection()` (`:138-145`). ij1's javadoc says
so in as many words — *"Clears this TextPanel and sets the column headings"* — and the second
has no javadoc at all.

The other difference is the column-width cache, and it is the reason `sameLabels` exists:
`:140`'s `if (!(iColWidth!=null && iColWidth.length==iColCount && sameLabels && iColCount!=1))`
keeps the user's dragged column widths across a `setColumnHeadings` that does not change the
headings, and only then. `updateColumnHeadings` always resets them (`:166`). Neither cache
exists here, so both conditions are recorded and neither is evaluated; the *observable* half
of the pair — one clears the rows and one does not — is transcribed in full.

THE FILE, AND THE `try` COVERS THE STREAM AND NOT THE WRITE
===========================================================
[#528](https://github.com/aseeber/PyFiji/issues/528) built `save` (`:986-1004`) and `saveAs`
(`:1010-1075`), which is what `TextWriter.saveText:21` reaches and what
`MeasurementsWriter.save:20,35` named as an absence from the other side. Three findings came
out of the pair and none of them is about a file chooser:

* **`:1048-1052`'s `catch (IOException)` wraps the three stream constructors and nothing
  else.** `save(pw)` and `pw.close()` are *outside* it (`:1058`, `:1060`), so a path that
  cannot be opened is `IJ.error("Save As>Text", …)` **and `return true`** — ij1 reports a
  failure and tells its caller the save succeeded — while a disk that fills mid-write
  propagates. That asymmetry is only transcribable if the writer is an object of its own,
  which is why `_PrintWriter` below exists rather than the stream being folded into `save`.
  `grep -rn "\\.save(pw)" ij/` finds **one** call site in the whole of ij1 — `:1058` — so the
  `PrintWriter` parameter costs nothing and buys the shape.
* **`:1019` null-guards `path` and `:1037` does not.** The table arm asks
  `path==null||path.equals("")` and the text arm asks `path.equals("")`, so `saveAs(null)` on
  a panel with no `ResultsTable` is a `NullPointerException` in ij1 and an `AttributeError`
  here. Transcribed, not repaired: the two arms of one method disagreeing about null is the
  kind of thing a reader is entitled to find.
* **`saveAsCSV` is a field, set at `:1057` and cleared at `:1059`,** so `save(pw)` called
  directly — which is what the one other caller of the writer form would be — writes tabs
  whatever the path ends in. The flag is the only thing that makes the delimiter a property
  of the *path* rather than of the panel, and it is live for exactly two statements.

`Recorder.record` (`:1064-1071`) is three arms writing the same two strings and is not
transcribed: PyFiji has no macro recorder, which is `open_dialog.get_file_name`'s ruling.
`Menus.updateWindowMenuItem` (`:1033`) is not here either, for the reason
`ui/editor.set_window_title` already states — the `Window` menu is not built.
"""
from __future__ import annotations

import locale
import os
import pathlib

#: `:45` — `String title = ""`. The panel's own copy of the window's title, which
#: `TextWindow.create:103` writes a second time when it strips a `(Results)` suffix. Two
#: fields for one string, and `ij1/text_window.py` is where they are kept in step.
DEFAULT_TITLE = ""

#: `:33-36`'s empty-headings shape, spelled once because `setColumnHeadings` and
#: `updateColumnHeadings` both build it (`:128-131`, `:157-160`): one column whose heading is
#: the empty string. That is ij1's *"Set 'headings' to "" to use a single column with no
#: headings"* (`:121-122`), and it is what every single-column window — `Threads`,
#: `Info for ...`, a text file — runs on.
NO_HEADINGS_COLUMNS = ("",)

#: `:50` — `int selStart=-1, selEnd=-1, selOrigin=-1, selLine=-1`. Four fields, one sentinel,
#: and `resetSelection` (`:923-930`) writes it back into all four.
NO_SELECTION = -1

#: The tab `getChars` walks and `getText` never inserts. Declared because this module tests
#: for it in three places and a bare `"\t"` in a comparison is the kind of literal that gets
#: silently widened to `str.split()`'s any-whitespace default.
TAB = "\t"

#: `:991` and `:1000` — what `saveAsCSV` replaces every tab with. One character, declared
#: beside the tab it replaces so the pair cannot drift.
COMMA = ","

#: `:1057` — `saveAsCSV = path.endsWith(".csv")`, and **lower case only**.
#: `ResultsTable.saveAs:1369` asks `.csv` *or* `.CSV`; this one does not, so a panel written
#: to `TABLE.CSV` is tab-delimited and the same table written through
#: `File ▸ Save As ▸ Results...` is comma-delimited. ij1's, transcribed rather than widened.
CSV_SUFFIX = ".csv"

#: `:1040` — the extension the text arm offers when the panel is neither the Results window
#: nor a table with headings. `Prefs.defaultResultsExtension()` is the other arm and is
#: `prefs.RESULTS_EXTENSION`.
TEXT_EXTENSION = ".txt"

#: `:1015` — `lastLine.startsWith("Max")`, the test that decides whether a Results window
#: already carries `Analyzer.summarize`'s four-row block. A summarized table is written as
#: **text** rather than through `ResultsTable.saveAndRename`, because the summary rows are in
#: the panel and not in the table.
SUMMARY_PREFIX = "Max"

#: `:1022` and `:1041` — the two `SaveDialog` captions this method opens, which are two
#: different strings and **one** macro key: `SaveDialog.is_macro` trims a title at its first
#: space and lower-cases it — `Macro.trimKey` (`Macro.java:159-168`), which
#: `Macro.getValue:116` calls first — so both look up `save`.
SAVE_TABLE_TITLE = "Save Table"
SAVE_AS_TEXT_TITLE = "Save as Text"

#: `:1054` — `IJ.error`'s title on the one arm of `saveAs` that fails. Not a menu path and
#: not this class's name: it is the *row*'s label with the submenu folded in, the same shape
#: `text_writer.ERROR_TITLE` has one class away.
OPEN_FAILED_TITLE = "Save As>Text"

#: `:1021` and `:1031` — the title the Results window carries, asked twice in one method for
#: two purposes. Spelled once here rather than twice in the body.
RESULTS_TITLE = "Results"

#: `new PrintWriter(OutputStream)` writes the **platform** charset, windows-1252 on this
#: desktop — the dependency `results_table.PLATFORM_CHARSET` and `dicom.PLATFORM_CHARSET`
#: both record, and `docs/agents/measuring.md` for `FileWriter`. Unmappable characters are
#: replaced, as Java's encoder replaces them.
PLATFORM_CHARSET = locale.getpreferredencoding(False)


class TextPanel:
    """TextPanel, TextPanel.java:24-1231 — the data half.

    `extends Panel implements AdjustmentListener, MouseListener, MouseMotionListener,
    KeyListener, ClipboardOwner, ActionListener, MouseWheelListener, Runnable` (`:24-26`):
    eight interfaces, of which this class implements **none** — every one of them is an input
    path into the widget, and the widget is `ui/text_window.py`.

    `vData==null` is a real state in ij1 and it is kept here as `self.rows is None`. Three
    methods test for it (`:182`, `:200`, `:249`) and two of them repair it by calling
    `setColumnHeadings("")`, so a panel built by `TextPanel()` and appended to grows its one
    nameless column on first use. `flush()` (`:1201-1205`) puts it back, and
    `TextWindow.close:339` calls `flush` on every close — so a closed window's panel answers
    `get_text()` with `""` and `get_line_count()` with the row count it kept, which is ij1's
    own inconsistency and is transcribed as one.
    """

    def __init__(self, title=None):
        """`TextPanel()` / `TextPanel(String title)`, TextPanel.java:65-98.

        The no-argument constructor is the widget — a `TextCanvas`, two `Scrollbar`s and a
        `PopupMenu` (`:66-84`) — and the one-argument one is `this()` plus a title and, for
        the two Results spellings, four more popup items (`:91-97`). What survives into the
        model is the title and the `vData==null` the widget constructor leaves behind, so
        both are one signature here with `title=None` standing for the no-argument form.

        **The four extra popup items are a title test that is made twice.**
        `title.equals("Results") || title.endsWith("(Results)")` (`:91`) is the panel's, and
        `TextWindow.create:98-104` asks a *different* pair of questions about the same string
        four lines later — and rewrites the title if the second one answers. `ij1/text_window.
        is_results_title` is that second test; this one is recorded on `self.results_popup`
        and drawn by nothing, because the popup is not built.
        """
        #: `:45`, and `:90`'s `this.title = title`. `TextPanel()` leaves it `""`.
        self.title = DEFAULT_TITLE if title is None else title
        #: `:46` — `String labels`, **null until the first `setColumnHeadings`**, which is why
        #: `getColumnHeadings` has to answer `""` for it (`:152`).
        self.labels = None
        #: `:33` — `String[] sColHead`. A tuple here; ij1 rebuilds the array on every call.
        self.col_head = ()
        #: `:36` — `int iColCount`. Kept as its own field rather than `len(self.col_head)`
        #: because ij1 keeps it as its own field and the two can differ for one statement in
        #: `updateColumnHeadings`'s empty arm.
        self.col_count = 0
        #: `:34` — `Vector vData`, **null** and not empty until something appends. See the
        #: class docstring.
        self.rows = None
        #: `:36` — `int iRowCount`. Not `len(self.rows)`: `flush()` nulls the vector and
        #: leaves this alone (`:1201-1205`), so they come apart on every close.
        self.row_count = 0
        #: `:50`'s four.
        self.sel_start = NO_SELECTION
        self.sel_end = NO_SELECTION
        self.sel_origin = NO_SELECTION
        self.sel_line = NO_SELECTION
        #: `:56` — `ResultsTable rt`. Written by `set_results_table`, read by
        #: `TextWindow.close:333` to decide whether closing has to offer a save.
        self.rt = None
        #: `:57` — `boolean unsavedLines`. See §WHAT `isShowing()` GUARDS.
        self.unsaved_lines = False
        #: `:61` — `boolean saveAsCSV`, **live for two statements**: `saveAs:1057` sets it
        #: from the path's suffix and `:1059` clears it, with `save(pw)` between them. Read
        #: nowhere else in the class, so a direct `save(pw)` always writes tabs.
        self.save_as_csv = False
        #: `java.awt.Component.getParent()`, which `add("Center", textPanel)` writes
        #: (`TextWindow.java:85` in `create` and `:146` in the file constructor). Not a field
        #: of ij1's class at all — AWT keeps it — and an assignment here for the reason
        #: `get_text_window` gives.
        self.parent = None
        #: `:91`'s answer, recorded and not drawn. See `__init__`.
        self.results_popup = (
            self.title == "Results" or self.title.endswith("(Results)"))

    # -- the headings, TextPanel.java:124-169 ------------------------------
    def set_column_headings(self, labels):
        """setColumnHeadings, TextPanel.java:124-148 — **and it clears the table.**

            boolean sameLabels = labels.equals(this.labels);
            this.labels = labels;
            if (labels.equals("")) { iColCount=1; sColHead=new String[1]; sColHead[0]=""; }
            else { if (labels.endsWith("\\t")) this.labels = labels.substring(...);
                   sColHead = this.labels.split("\\t"); iColCount = sColHead.length; }
            flush(); vData = new Vector(); ... iRowCount=0; resetSelection();

        `sameLabels` (`:126`) is computed against the **unstripped** argument and consumed
        only by the column-width cache at `:140`, which has no counterpart here — so the
        first statement of the method is recorded and dead, and it is recorded because a
        reader looking for why ij1 compares before assigning deserves the answer.

        **The trailing tab is stripped from the field and not from the split** (`:133-134`):
        `this.labels` loses it, `sColHead` is made from the stripped copy, and
        `getColumnHeadings` therefore answers a string one character shorter than the caller
        passed. `CommandLister.showList` passes `"Shortcut\\tCommand"` with no trailing tab
        and `ResultsTable.show` passes one that has been through `getColumnHeadings`, so no
        live caller in this port takes the arm — it is transcribed because `Analyze ▸ Set
        Measurements...` changes the headings of a displayed table and is the row that would.

        `flush()` before `vData = new Vector()` (`:138-139`) is ij1 emptying the old vector
        it is about to drop, which matters to a garbage collector and to nothing else; both
        statements are made here because the pair is what puts `self.rows` back to a list
        after a close had nulled it.
        """
        same_labels = labels == self.labels                      # :126
        self.labels = labels                                     # :127
        if labels == "":                                         # :128
            self.col_count = 1                                   # :129
            self.col_head = NO_HEADINGS_COLUMNS                  # :130-131
        else:
            if labels.endswith(TAB):                             # :133
                self.labels = labels[:-1]                        # :134
            self.col_head = tuple(_java_split(self.labels, TAB))  # :135
            self.col_count = len(self.col_head)                  # :136
        self.flush()                                             # :138
        self.rows = []                                           # :139
        # `:140-143` — the `iColWidth` cache and `columnsManuallyAdjusted`, both pixel
        # geometry. `same_labels` is its only reader and it is read here so that a linter
        # cannot delete the statement the docstring explains.
        del same_labels                                          # :140-143
        self.row_count = 0                                       # :144
        self.reset_selection()                                   # :145
        # `:146-147` — adjustHScroll() and tc.repaint(), the widget's.

    def get_column_headings(self):
        """getColumnHeadings, TextPanel.java:151-153 — `labels==null?"":labels`.

        The null-coalesce is the whole method and it is load-bearing:
        `ResultsTable.show` hands this string back into `setColumnHeadings` on a table that
        has never had headings set, and `"".equals(null)` would have thrown.
        """
        return "" if self.labels is None else self.labels        # :152

    def update_column_headings(self, labels):
        """updateColumnHeadings, TextPanel.java:155-169 — the same method **without the clear**.

        No `flush`, no new vector, no `iRowCount=0`, no `resetSelection` — so the rows stay
        and are reinterpreted under new headings, which is what a table whose column set grew
        needs. See the module docstring on the pair.

        The empty arm here does **not** rebuild `iColWidth` (`:157-160` against `:166`), so a
        table that goes from three columns to none keeps a three-element width array. That is
        an ij1 bug of the harmless kind — `setFont:176` writes `iColWidth[0]` and nothing
        reads past `iColCount` — and it is named rather than fixed.
        """
        self.labels = labels                                     # :156
        if labels == "":                                         # :157
            self.col_count = 1                                   # :158
            self.col_head = NO_HEADINGS_COLUMNS                  # :159-160
        else:
            if labels.endswith(TAB):                             # :162
                self.labels = labels[:-1]                        # :163
            self.col_head = tuple(_java_split(self.labels, TAB))  # :164
            self.col_count = len(self.col_head)                  # :165
            # `:166-167` — iColWidth and columnsManuallyAdjusted, the widget's.

    # -- appending, TextPanel.java:181-232 ---------------------------------
    def append_line(self, text):
        """appendLine, TextPanel.java:181-195 — one line, no splitting.

            if (vData==null) setColumnHeadings("");
            char[] chars = text.toCharArray();
            vData.addElement(chars);
            iRowCount++;

        **A newline inside `text` is not a row separator here**, which is the difference
        between this method and `append` below: `TextWindow.load` (`:266-273`) reads a file a
        line at a time and calls this one, so a file containing a lone `\\n` gets a row that
        holds it. `append` splits.

        `unsaved_lines` is set unconditionally — §WHAT `isShowing()` GUARDS.
        """
        if self.rows is None:                                    # :182
            self.set_column_headings("")                         # :183
        self.rows.append(text)                                   # :184-185
        self.row_count += 1                                      # :186
        self.unsaved_lines = True                                # :193
        # `:188-192` — the single-column width recompute and updateDisplay(), the widget's.

    def append(self, text):
        """append(String), TextPanel.java:198-211 — ij1's *"one or more lines"*.

            if (text==null) text="null";
            if (vData==null) setColumnHeadings("");
            if (text.length()==1 && text.equals("\\n")) text = "";
            String[] lines = text.split("\\n");
            for (...) appendWithoutUpdate(lines[i]);

        Three literals in four statements and each is a decision:

        * **`null` becomes the four-character string `null`** (`:199`). Java's string
          concatenation would have done it anyway; ij1 does it early so the `length()` test
          below cannot throw. `None` reaches the same place here.
        * **A lone newline becomes the empty string** (`:202-203`), which then splits to a
          one-element array holding `""` — so `append("\\n")` adds **one** blank row, where
          `append("\\n\\n")` falls through to the split and adds one as well, because Java's
          `split` drops trailing empty fields. Python's `str.split` does not, so the split
          below is written as `_split_lines` and that is the one place this method is not a
          character-for-character transcription. The difference is real and measurable:
          `"a\\n".split("\\n")` is `["a"]` in Java and `["a", ""]` in Python.
        * **`appendWithoutUpdate` and not `appendLine`** (`:206`), so the `vData==null`
          repair happens once at `:200-201` rather than once per line.

        `:199`, `:202-203` and `:204` are `append_rows` below, because
        `ij1/text_window.open_string_window` needs the same three statements and a panel it
        has not got — see that function. The two that stay here are the two about `vData`.
        """
        if self.rows is None:                                    # :200
            self.set_column_headings("")                         # :201
        for line in append_rows(text):                           # :199, :202-206
            self.append_without_update(line)
        self.unsaved_lines = True                                # :209
        # `:207-208` — updateDisplay(), the widget's.

    def append_list(self, lines):
        """append(ArrayList), TextPanel.java:214-223 — **the constructor `CommandLister` uses.**

            if (list==null) return;
            if (vData==null) setColumnHeadings("");
            for (...) appendWithoutUpdate((String)list.get(i));

        No split and no null-repair per element: an `ArrayList` entry containing a newline
        becomes one row holding it, exactly as `appendLine` would. `CommandLister.showList:83`
        reaches this through `TextWindow(title, headings, ArrayList, w, h)` and its lines
        never contain one, so the divergence from `append` is unobservable **for that row**
        and is the reason the two methods cannot be folded.

        Named `append_list` because Python has no overloading; ij1's two are both `append`.
        """
        if lines is None:                                        # :215
            return
        if self.rows is None:                                    # :216
            self.set_column_headings("")
        for line in lines:                                       # :217-218
            self.append_without_update(line)
        self.unsaved_lines = True                                # :221
        # `:219-220` — updateDisplay(), the widget's.

    def append_without_update(self, data):
        """appendWithoutUpdate, TextPanel.java:226-232 — and it is a **silent no-op** on null.

            if (vData!=null) { vData.addElement(data.toCharArray()); iRowCount++; }

        The three callers above all repair `vData` first, so the guard never fires from
        inside this class. A caller reaching it directly on a flushed panel — which is what
        a `TextWindow` appended to after `close()` is — loses the line and the row count with
        it, and neither `getLineCount()` nor anything else says so. Transcribed, not guarded.

        **This one does not set `unsavedLines`**, which is ij1's and is the whole difference
        between it and `appendLine`. §WHAT `isShowing()` GUARDS says why that matters.
        """
        if self.rows is not None:                                # :227
            self.rows.append(data)                               # :228-229
            self.row_count += 1                                  # :230

    # -- reading cells, TextPanel.java:242-289 -----------------------------
    def get_cell(self, column, row):
        """getCell, TextPanel.java:242-246 — bounds, then `getChars`.

            if (column<0||column>=iColCount||row<0||row>=iRowCount) return null;
            return new String(getChars(column, row));

        **`:245` throws on a null from `getChars`.** `new String((char[])null)` is a
        `NullPointerException`, and `getChars` answers null for an empty field, for a column
        past the line's last tab and for an empty line — all three of which pass `:243`'s
        bounds test. So ij1's own `getCell` can throw where its callers
        (`TextCanvas.paint`, `handleDoubleClick:344`) do not expect it to, and this method
        answers `None` instead of reproducing a NullPointerException nothing here would
        catch. That is a divergence and it is the honest one: the alternative is a Python
        `TypeError` at a different line with a worse message.
        """
        if column < 0 or column >= self.col_count:               # :243
            return None
        if row < 0 or row >= self.row_count:                     # :243
            return None
        return self.get_chars(column, row)                       # :245

    def get_chars(self, column, row):
        """getChars, TextPanel.java:248-289 — the tab walk, transcribed as a walk.

        See the module docstring for why this is not `line.split("\\t")[column]`. Five exits
        answer `null`, and they are the whole of what makes the two different:

            :249-250   vData==null          — a flushed or never-appended panel
            :251-253   row>=vData.size()    — iRowCount can exceed it after flush()
            :254-255   chars.length==0      — an empty line has no column 0
            :268-269   start>=length        — asking past the last tab, trailing tab included
            :275-276   chars[start]=='\\t'   — an EMPTY FIELD, which a split gives as ""

        `:257-258`'s single-column shortcut returns the whole line, tabs and all, so a
        one-column panel holding tab-delimited text hands it back undivided — which is what
        `Threads` and `Info for ...` do and is why neither has columns.

        **`:271-274` is dead and prints to stdout if it ever is not.** `start<0` is
        impossible (it only increments) and `start>=chars.length` was answered at `:268`
        inside the loop and cannot be true at `:271` when the loop did not run, because
        `:254` has already rejected a zero-length line. The `System.out.println` is left in
        the Java and named here rather than transcribed: there is no branch to take.

        `:279-282`'s bound is `length-1` and not `length`, and it is the reason the last
        column works: the walk stops one short and `:281`'s `chars[end]=='\\t'` test then
        trims a tab only when one was actually reached.
        """
        if self.rows is None:                                    # :249-250
            return None
        if row >= len(self.rows):                                # :251-252
            return None
        chars = self.rows[row] if 0 <= row < len(self.rows) else None   # :253
        if chars is None or len(chars) == 0:                     # :254-255
            return None
        if self.col_count == 1:                                  # :257-258
            return chars
        start = 0                                                # :260
        tabs = 0                                                 # :261
        length = len(chars)                                      # :262
        while column > tabs:                                     # :264
            if chars[start] == TAB:                              # :265
                tabs += 1                                        # :266
            start += 1                                           # :267
            if start >= length:                                  # :268
                return None                                      # :269
        # `:271-274` — dead, and it prints. See the docstring.
        if chars[start] == TAB:                                  # :275
            return None                                          # :276
        end = start                                              # :278
        while chars[end] != TAB and end < (length - 1):           # :279-280
            end += 1
        if chars[end] == TAB:                                    # :281
            end -= 1                                             # :282
        return chars[start:end + 1]                              # :284-288

    # -- the selection, TextPanel.java:898-954 -----------------------------
    def clear(self):
        """clear, TextPanel.java:898-905 — *"Deletes all the lines."*

        `vData.removeAllElements()` and **not** `vData=null`, so a cleared panel is still
        appendable where a flushed one is not. `Edit ▸ Clear` on a text window and
        `Results ▸ Clear Results` both end here.
        """
        if self.rows is None:                                    # :899
            return
        self.rows.clear()                                        # :900
        self.row_count = 0                                       # :901
        self.sel_start = NO_SELECTION                            # :902
        self.sel_end = NO_SELECTION
        self.sel_origin = NO_SELECTION
        self.sel_line = NO_SELECTION
        # `:903-904` — adjustVScroll() and tc.repaint(), the widget's.

    def select_all(self):
        """selectAll, TextPanel.java:908-920 — **a toggle, not a select.**

            if (selStart==0 && selEnd==iRowCount-1) { resetSelection(); IJ.showStatus(""); return; }

        `Edit ▸ Select All` on a text window whose every row is already selected *deselects*,
        which no other Select All in the menu bar does. Transcribed because it is the kind of
        behaviour a reimplementation quietly loses.

        `selLine=-1` is assigned **after** the repaint at `:917-918`, which is ij1's order and
        makes no difference; kept in ij1's order anyway.
        """
        if self.sel_start == 0 and self.sel_end == self.row_count - 1:   # :909
            self.reset_selection()                               # :910
            return                                               # :911-912
        self.sel_start = 0                                       # :914
        self.sel_end = self.row_count - 1                        # :915
        self.sel_origin = 0                                      # :916
        self.sel_line = NO_SELECTION                             # :918
        # `:917` tc.repaint() and `:919` showLinePos(), the widget's.

    def reset_selection(self):
        """resetSelection, TextPanel.java:923-930 — all four fields back to -1."""
        self.sel_start = NO_SELECTION                            # :924
        self.sel_end = NO_SELECTION                              # :925
        self.sel_origin = NO_SELECTION                           # :926
        self.sel_line = NO_SELECTION                             # :927
        # `:928-929` — the repaint, and it is guarded on iRowCount>0. The widget's.

    def set_selection(self, start_line, end_line):
        """setSelection, TextPanel.java:933-954 — four clamps, then the scroll.

            if (startLine>endLine) endLine = startLine;
            if (startLine<0) startLine = 0;
            if (endLine<0) endLine = 0;
            if (startLine>=iRowCount) startLine = iRowCount-1;
            if (endLine>=iRowCount) endLine = iRowCount-1;

        Five, not four, and the order matters: an inverted range is *collapsed to its start*
        before either end is clamped, so `setSelection(9, 2)` on a three-row panel selects
        row 2 twice and not rows 2 to 9. **On an empty panel every clamp lands on -1**, which
        is `NO_SELECTION` — so `setSelection` on a panel with no rows answers "no selection"
        by arithmetic rather than by a guard, and `getSelectionStart()` cannot tell that from
        a `resetSelection`.

        `:942-952`'s scrollbar arithmetic is the widget's and is not made here; the model
        half is the three assignments at `:939-941`.
        """
        if start_line > end_line:                                # :934
            end_line = start_line
        if start_line < 0:                                       # :935
            start_line = 0
        if end_line < 0:                                         # :936
            end_line = 0
        if start_line >= self.row_count:                         # :937
            start_line = self.row_count - 1
        if end_line >= self.row_count:                           # :938
            end_line = self.row_count - 1
        self.sel_origin = start_line                             # :939
        self.sel_start = start_line                              # :940
        self.sel_end = end_line                                  # :941

    def get_selection_start(self):
        """getSelectionStart, TextPanel.java:1127-1129 — `selStart`, -1 for none."""
        return self.sel_start                                    # :1128

    def get_selection_end(self):
        """getSelectionEnd, TextPanel.java:1133-1135 — `selEnd`, -1 for none."""
        return self.sel_end                                      # :1134

    # -- the text, TextPanel.java:1078-1123 --------------------------------
    def get_text(self):
        """getText, TextPanel.java:1078-1093 — headings, then every row, each with a newline.

            if (vData==null) return "";
            if (labels!=null && !labels.equals("")) { sb.append(labels); sb.append('\\n'); }
            for (i<iRowCount) { sb.append(chars); sb.append('\\n'); }

        **Trailing newline on the last row**, and a headings line only when there are
        headings — so a single-column window's text is the rows alone and a table's is one
        line longer than its row count. `TextPanel.save` (`:986`) writes the same two halves
        through a `PrintWriter` and is the method `Text...` would reach.

        `:1087`'s `if (vData==null) break;` inside the loop is ij1 re-testing a field it
        checked four lines earlier, because `flush()` can run on another thread between the
        two — the method is `synchronized` and `flush` is not. Python's loop holds a
        reference to the list, so the race has a different shape and no break to make; named
        rather than transcribed.
        """
        if self.rows is None:                                    # :1079-1080
            return ""
        out = []
        if self.labels is not None and self.labels != "":        # :1082
            out.append(self.labels)                              # :1083-1084
        out.extend(self.rows[:self.row_count])                   # :1086-1090
        return "".join(line + "\n" for line in out)              # :1092

    def set_title(self, title):
        """setTitle, TextPanel.java:1095-1097 — the field, and nothing else.

        `TextWindow.rename` (`:342-344`) goes through `TextPanel.rename`, which does more;
        this one is the assignment `TextWindow.create:103` makes directly when it strips a
        `(Results)` suffix off the window's title.
        """
        self.title = title                                       # :1096

    def get_line_count(self):
        """getLineCount, TextPanel.java:1100-1102 — `iRowCount`, **not** the vector's size.

        The two differ after `flush()`, which empties and nulls the vector and leaves this
        field standing. See the class docstring.
        """
        return self.row_count                                    # :1101

    def get_line(self, index):
        """getLine, TextPanel.java:1104-1111 — and it **throws** out of range.

            if (index<0 || index>=iRowCount) throw new IllegalArgumentException("index out of range: "+index);

        `IndexError` and not `ValueError`, because the caller's mistake is an index; ij1's
        `IllegalArgumentException` has no single Python counterpart and `IndexError` is the
        one a Python caller will already be catching. The message is ij1's, word for word,
        so a test can tell this raise from a bare list index.

        **On a flushed panel this throws a different error**: `iRowCount` still passes the
        bound and `vData` is null, so ij1 gets a NullPointerException at `:1110` and this
        gets a `TypeError`. Neither is a designed behaviour; the guard is transcribed and the
        state behind it is the class docstring's.
        """
        if index < 0 or index >= self.row_count:                 # :1108
            raise IndexError(f"index out of range: {index}")     # :1109
        return self.rows[index]                                  # :1110

    def set_line(self, index, s):
        """setLine, TextPanel.java:1113-1123 — the same guard, then one element.

        The `vData!=null` test at `:1119` is *after* the bounds test that reads `iRowCount`,
        so a flushed panel raises nothing at all here and silently drops the write — where
        `getLine` on the same panel throws. Two methods, one state, two answers.
        """
        if index < 0 or index >= self.row_count:                 # :1117
            raise IndexError(f"index out of range: {index}")     # :1118
        if self.rows is not None:                                # :1119
            self.rows[index] = s                                 # :1120
        # `:1121` tc.repaint(), the widget's.

    # -- the window above the panel, TextPanel.java:634-640 ----------------
    def get_text_window(self):
        """getTextWindow, TextPanel.java:634-640 — `getParent()`, narrowed by `instanceof`.

            Component comp = getParent();
            if (comp==null || !(comp instanceof TextWindow))
                return null;
            else
                return (TextWindow)comp;

        **The parent is a one-statement fact in AWT and has to be an assignment here.**
        `TextWindow.create:85` and the file constructor's `:146` are both
        `add("Center", textPanel)`, which is the statement that makes `getParent()` answer —
        so `ui/text_window.py` writes `self.text_panel.parent` at exactly those two points and
        nowhere else. A panel built by `TextPanel()` and never added to anything answers
        `None` here, which is ij1's `getParent()==null` for the same reason.

        The `instanceof` is `text_window.is_text_window`, the protocol test
        [#493](https://github.com/aseeber/PyFiji/issues/493) wrote for
        `ResultsTable.show:1100`, and its docstring is where the argument that it is no weaker
        than `instanceof` lives. It is reached here because `ij1/` may not import `ui/`
        (ADR 0009), and the import is local because `ij1/text_window.py`'s own docstring
        points back at this module.

        **Its one reader is `saveAs:1029`**, which renames the window after
        `ResultsTable.saveAndRename` has renamed the table. ij1 has three other readers —
        `find:601`, `rename:648` and `:1029` — and the first two are commands this port has
        not built.
        """
        from pyfiji.ij1 import text_window

        comp = self.parent                                       # :635
        if comp is None or not text_window.is_text_window(comp):  # :636
            return None                                          # :637
        return comp                                              # :639

    # -- the file, TextPanel.java:986-1075 ---------------------------------
    def save(self, pw):
        """save(PrintWriter), TextPanel.java:986-1004 — the headings, then every row.

            resetSelection();
            if (labels!=null && !labels.equals("")) {
                String labels2 = labels;
                if (saveAsCSV) labels2 = labels2.replaceAll("\\t",",");
                pw.println(labels2);
            }
            for (int i=0; i<iRowCount; i++) {
                String s = new String((char[])vData.elementAt(i));
                if (s.endsWith("\\t")) s = s.substring(0, s.length()-1);
                if (saveAsCSV) s = s.replaceAll("\\t",",");
                pw.println(s);
            }
            unsavedLines = false;

        Four things this method does that `getText` (`:1078-1093`) does not, and the two are
        otherwise the same two halves:

        * **it clears the selection first** (`:987`), so saving a table deselects it;
        * **it strips one trailing tab per row** (`:997-998`) where `getText` keeps it — and
          it strips it from the *row* and not from the headings, which `:988-993` leaves
          whole;
        * **it substitutes commas for tabs when `saveAsCSV` is set**, on the headings and on
          the rows, and `String.replaceAll` replaces **every** tab rather than the first;
        * **it clears `unsavedLines`** (`:1003`), which is the flag
          `TextWindow.saveContents:348` reads to decide whether closing the Results window
          offers to save. §WHAT `isShowing()` GUARDS is where that field's arming lives.

        `:995`'s `new String(chars)` on a flushed panel is a `NullPointerException` in ij1 and
        a `TypeError` here, by the class docstring's `vData==null` route; the loop is bounded
        by `iRowCount` and `flush()` does not move it.

        The argument is `_PrintWriter` below rather than a path, because the `try` in `saveAs`
        does not reach this call. The module docstring's §THE FILE says why that matters and
        grep says it costs nothing.
        """
        self.reset_selection()                                   # :987
        if self.labels is not None and self.labels != "":        # :988
            labels2 = self.labels                                # :989
            if self.save_as_csv:                                 # :990
                labels2 = labels2.replace(TAB, COMMA)            # :991
            pw.println(labels2)                                  # :992
        for i in range(self.row_count):                          # :994
            s = self.rows[i]                                     # :995-996
            if s.endswith(TAB):                                  # :997
                s = s[:-1]                                       # :998
            if self.save_as_csv:                                 # :999
                s = s.replace(TAB, COMMA)                        # :1000
            pw.println(s)                                        # :1001
        self.unsaved_lines = False                               # :1003

    def save_as(self, path):
        """saveAs(String), TextPanel.java:1010-1075 — **two ways to write, and a table picks**.

        Returns ij1's own three answers: `False` for a cancelled chooser (`:1025`, `:1044`),
        `True` for a write that happened **and** for a file that could not be opened
        (`:1055`), and `True` at `:1074` otherwise. The module docstring's §THE FILE is the
        reading of the second of those.

        **Which arm runs is decided by the panel's `ResultsTable` and not by the path**
        (`:1018`). A panel carrying a non-empty table goes through
        `ResultsTable.saveAndRename`, which writes the *table's* rows with the table's own
        delimiter rules (`results_table.save_as`) and then renames both the table and the
        window; a panel without one goes through `save(pw)` above, which writes the *panel's*
        lines. Those are not the same bytes for a table something has edited in the window,
        and `MeasurementsWriter.save`'s body is where that divergence was declared from the
        other side before this method existed.

        **`summarized` makes the first arm fall to the second** (`:1013-1015`). A Results
        window that `Analyzer.summarize` has appended to holds four rows the table does not,
        and the last-but-one of them starts `Max` — so ij1 notices and writes the panel's text
        rather than the table's. `SUMMARY_PREFIX` is that literal; the window that would
        produce it is `Analyze ▸ Summarize`, which is not a row this port answers, so the test
        is transcribed and answers `False` on every panel this tree can build.

        **The chooser's caption differs between the arms and its macro key does not.**
        `"Save Table"` at `:1022` and `"Save as Text"` at `:1041`, both of which
        `SaveDialog.is_macro` trims to `save` — so a macro driving this method with `path=`
        steers whichever arm it lands in, and that is what `Text...`'s harness does.

        `:1064-1071`'s three `Recorder.record` arms are one string chosen three ways and are
        not transcribed; `:1033`'s `Menus.updateWindowMenuItem` is the `Window` menu, which is
        not built. Both are named in the module docstring.
        """
        from pyfiji.ij1 import analyzer, prefs
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.save_dialog import SaveDialog

        is_results = (IJ.is_results_window()                      # :1011
                      and IJ.get_text_panel() is self)
        summarized = False                                        # :1012
        if is_results:                                            # :1013
            last_line = (self.get_line(self.row_count - 2)        # :1014
                         if self.row_count >= 2 else None)
            summarized = (last_line is not None                   # :1015
                          and last_line.startswith(SUMMARY_PREFIX))
        # `:1017` — `String fileName = null`, declared outside both arms and read by neither
        # once the table arm has used it. Not kept: the one statement that would read it
        # across a block boundary is `:1026`, which is inside the block that writes it.
        if self.rt is not None and self.rt.size() > 0 and not summarized:    # :1018
            if path is None or path == "":                        # :1019
                IJ.wait(10)                                       # :1020
                name = RESULTS_TITLE if is_results else self.title    # :1021
                sd = SaveDialog(SAVE_TABLE_TITLE, name,           # :1022
                                prefs.get(prefs.RESULTS_EXTENSION))
                file_name = sd.get_file_name()                    # :1023
                if file_name is None:                             # :1024
                    return False                                  # :1025
                path = sd.get_directory() + file_name             # :1026
            self.rt.save_and_rename(path)                         # :1028
            tw = self.get_text_window()                           # :1029
            title2 = self.rt.get_title()                          # :1030
            if tw is not None and self.title != RESULTS_TITLE:    # :1031
                tw.set_title(title2)                              # :1032
                # `:1033` Menus.updateWindowMenuItem(title, title2) — the `Window` menu, and
                # `ij1/menus.py` has no such method. `ui/editor.set_window_title` is where the
                # same absence is ruled on, and the reason is the same: `ui/main_window.py`
                # builds that menu from the registry and not from a per-window update.
                self.title = title2                               # :1034
        else:
            if path == "":                                        # :1037 — and no null guard
                IJ.wait(10)                                       # :1038
                has_headings = self.get_column_headings() != ""   # :1039
                ext = (prefs.get(prefs.RESULTS_EXTENSION)         # :1040
                       if is_results or has_headings else TEXT_EXTENSION)
                sd = SaveDialog(SAVE_AS_TEXT_TITLE, self.title, ext)   # :1041
                file = sd.get_file_name()                         # :1042
                if file is None:                                  # :1043
                    return False                                  # :1044
                path = sd.get_directory() + file                  # :1045
            try:                                                  # :1048
                pw = _PrintWriter(path)                           # :1049-1051
            except OSError as e:                                  # :1053
                IJ.error(OPEN_FAILED_TITLE, str(e))               # :1054
                return True                                       # :1055
            self.save_as_csv = path.endswith(CSV_SUFFIX)          # :1057
            self.save(pw)                                         # :1058
            self.save_as_csv = False                              # :1059
            pw.close()                                            # :1060
        if is_results:                                            # :1062
            analyzer.set_unsaved_measurements(False)              # :1063
        # `:1064-1071` — three `Recorder.record` arms, two labels, no recorder here.
        IJ.show_status("")                                        # :1073
        return True                                               # :1074

    # -- the ResultsTable, TextPanel.java:1138-1149 ------------------------
    def set_results_table(self, rt):
        """setResultsTable, TextPanel.java:1138-1143 — the field, and a menu extension.

            this.rt = rt;
            if (!menusExtended) extendMenus();

        `extendMenus` (`:1174-1190`) adds *Rename...*, *Duplicate...*, *Apply Macro...*,
        *Sort...* and *Plot...* to the popup and two of them to the *File* menu — **so a
        panel that has been given a table grows five commands it did not have.** Not built:
        every one of those five is a row this port has not answered, and
        `ui/text_window.py`'s menu census is where they are listed. The flag is kept so the
        absence has somewhere to be read off.
        """
        self.rt = rt                                             # :1140
        if not self.menus_extended:                              # :1141
            self.menus_extended = True                           # :1189, extendMenus's last

    def get_results_table(self):
        """getResultsTable, TextPanel.java:1146-1149 — the field, null included.

        `TextWindow.getResultsTable` (`:260-262`) is this with a null-check on the panel, and
        `TextWindow.close:333` is the reader that decides whether closing offers to save.
        """
        return self.rt                                           # :1148

    #: `:60` — `boolean menusExtended`. A class attribute so `set_results_table` can read it
    #: on a panel built before this field existed; the instance shadows it on first write.
    menus_extended = False

    # -- flush, TextPanel.java:1201-1205 -----------------------------------
    def flush(self):
        """flush, TextPanel.java:1201-1205 — empty the vector, then null it.

            if (vData!=null) vData.removeAllElements();
            vData = null;

        **`iRowCount` is not touched**, which is the whole of the class docstring's
        inconsistency: after `TextWindow.close:339` calls this, `getLineCount()` answers the
        number of rows the window had and `getText()` answers `""`.
        """
        if self.rows is not None:                                # :1202
            self.rows.clear()                                    # :1203
        self.rows = None                                         # :1204


def _line_separator(value):
    """`PrintWriter.println`'s separator — `System.lineSeparator()`, or the caller's override.

    A function rather than a default argument for `xy_writer._line_separator`'s reason, word
    for word: `os.linesep` read at **import** time is a different claim from `os.linesep` read
    at call time, and ij1 asks the system for it on every `println`.

    The override exists so that a test comparing bytes is a statement about ij1 rather than
    about the platform it runs on. On this desktop it is CRLF, and `docs/wayfinder/
    text-window.md` §8 is where that is written down.
    """
    return os.linesep if value is None else value


class _PrintWriter:
    """`new PrintWriter(new BufferedOutputStream(new FileOutputStream(path)))`,
    TextPanel.java:1049-1051, and the `close()` at `:1060`.

    **An object rather than a path parameter on `save`,** because `saveAs`'s `try` covers
    these three constructors and stops: `save(pw)` and `pw.close()` are outside it, so an
    unopenable path and an unwritable disk take different exits. Folding the stream into
    `save` would make the two one failure, which is the module docstring's §THE FILE.

    Binary, never `open(..., "w")`: Python's universal-newline translation would rewrite the
    separator chosen a line above. `xy_writer._write_bytes` says the same thing for the same
    reason, and this class is that function with the handle kept open between lines — which
    is `println`'s whole difference from a payload built in memory.

    **`FileOutputStream` truncates**, so an existing file is emptied by the constructor and
    not by the first write; a `saveAs` that opens a file and writes nothing leaves it empty
    rather than leaving it alone.
    """

    def __init__(self, path, *, line_separator=None):
        self.path = str(path)                                    # :1049
        self.separator = _line_separator(line_separator)
        self._handle = pathlib.Path(self.path).open("wb")        # :1049-1051

    def println(self, s):
        """`PrintWriter.println(String)` — the string, then the platform's separator."""
        self._handle.write(
            (s + self.separator).encode(PLATFORM_CHARSET, errors="replace"))

    def close(self):
        """`pw.close()`, `:1060` — the only flush this writer gets."""
        self._handle.close()


def _java_split(text, sep):
    """`java.lang.String.split(String)` over a one-character separator — **not `str.split`.**

    Java's no-limit `split` is `Pattern.split(input, 0)`, which **drops trailing empty
    strings**; Python's keeps them. Both of this module's split sites feel it:

    * `append`'s `:204` — `"a\\nb\\n"` is two elements in Java and three in Python, so the row
      count would be one too high on every text ending in a newline, which is every text
      `TextWindow(title, text, w, h)` is given by `ThreadLister` and by `ImageInfo`;
    * `setColumnHeadings`' `:135` — `:133-134` strips **one** trailing tab, so headings of
      `"a\\t\\t"` arrive here as `"a\\t"` and Java answers **one** column where Python's
      answers two, which is a column ij1 does not draw.

    `""` gives `[""]` in **both**, which is why `:202-203`'s lone-newline special case
    produces one blank row rather than none, and why the trailing-empty loop is guarded on
    `len(parts) > 1`.

    Written as a scan rather than as a library call plus a fix-up, and the second reason is
    about this repo's instruments rather than about ij1: `tools/port_barrier.py` resolves an
    unqualified call by name where it cannot resolve it by module, and a bare `.split(` in
    this file resolves to `ij1/channel_splitter.split`, which refuses. `ij.text.TextPanel`'s
    method names are the commonest identifiers in Python, so `TextPanel.append` inheriting
    that refusal put **every `.append(` in `src/pyfiji`** behind a refusal and dissolved the
    `sealed` walk's boundary — `tests/test_mechanism_reach.py`'s `sealed-keeps` positive
    control is what caught it. A scan has no such edge, and here it is also the more faithful
    of the two.
    """
    parts = []
    start = 0
    for i, ch in enumerate(text):
        if ch == sep:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    while len(parts) > 1 and parts[-1] == "":
        parts.pop()
    return parts


def _split_lines(text):
    """`text.split("\\n")`, TextPanel.java:204. See `_java_split` for both halves of why."""
    return _java_split(text, "\n")


def append_rows(text):
    """The rows `append(String)` adds, TextPanel.java:199-206 — three statements, no panel.

        if (text==null) text="null";                              :199
        if (text.length()==1 && text.equals("\\n")) text = "";     :202-203
        String[] lines = text.split("\\n");                        :204

    Public and module-level because **two callers need the same three statements and only
    one of them has a panel**: `TextPanel.append` above, and
    `ij1/text_window.open_string_window`, which is `TextWindow(String,String,String,int,int)`
    (`TextWindow.java:56-63`) and has to decide what the window's rows will be *before* the
    listener builds the widget that holds them. Splitting in two places is how the two
    overloads drift, which is the whole subject of `append_list`'s last paragraph above —
    [#652](https://github.com/aseeber/PyFiji/issues/652) is the ticket that gained the second
    caller and moved the statements here rather than copying them.

    The `vData==null` repair (`:200-201`) is **not** here: it is about the panel's own field
    and both callers do it their own way — `append` by calling `set_column_headings`, the
    window by `:59`'s `textPanel.setColumnHeadings(headings)` one statement earlier.
    """
    if text is None:                                             # :199
        text = "null"
    if len(text) == 1 and text == "\n":                          # :202
        text = ""                                                # :203
    return _split_lines(text)                                    # :204
