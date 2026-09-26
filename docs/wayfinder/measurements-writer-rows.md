# `ij.plugin.MeasurementsWriter` — one row, three arms, two writers and one file

[#373](https://github.com/aseeber/PyFiji/issues/373). `File ▸ Save As ▸ Results...`
(`IJ_Props.txt`'s `save16`), measured by ij1 under `jjs -cp ij-1.54p.jar` with no Fiji
running, no window shown and no preference file read.

    .venv/Scripts/python.exe tools/measurements_writer_survey.py --write-synth
    .venv/Scripts/python.exe tools/measurements_writer_survey.py --measure
    .venv/Scripts/python.exe tools/measurements_writer_survey.py --compare

**35 cases, 420 graded cells, nothing gated, and every cell agrees.** The reference is
`docs/wayfinder/measurements-writer-reference.tsv`; the eleven mirrored table recipes, the six
private fields the oracle opened and the three window tests it asked are
`docs/wayfinder/measurements-writer-env.tsv`. The port is
`src/pyfiji/ij1/measurements_writer.py` and the tests are `tests/test_measurements_writer.py`.

## 1. The row's answer

**`ij.io.SaveDialog`**, at `MeasurementsWriter.save:39`, which is the fourth statement of the
one arm of three a click here can reach:

    public boolean save(String path) {
        Frame frame = WindowManager.getFrontWindow();                              :17
        if (frame!=null && (frame instanceof TextWindow)                           :18
                && !"Log".equals(frame.getTitle())) {
            TextWindow tw = (TextWindow)frame;                                     :19
            return tw.getTextPanel().saveAs(path);                                 :20
        } else if (IJ.isResultsWindow()) {                                         :21
            TextPanel tp = IJ.getTextPanel();                                      :22
            ...
        } else {                                                                   :27
            ResultsTable rt = ResultsTable.getResultsTable();                      :28
            if (rt==null || rt.size()==0) {                                        :29
                frame = WindowManager.getFrame("Results");                         :30
                if (frame==null || !(frame instanceof TextWindow))                 :31
                    return false;                                                  :32
                ...
            }
            if (path.equals("")) {                                                 :38
                SaveDialog sd = new SaveDialog("Save as Text", "Results",           :39
                                    Prefs.defaultResultsExtension());
                ...
            }
            return rt.save(path);                                                  :44
        }
    }

That entry of the mechanism queue now holds **eighteen** labels, **fifteen** of them
`File ▸ Save As` — both read off `command_survey.live_refusals()` by
`tests/test_measurements_writer.py` and never recited.

**The ruling worth setting down is that it could have gone the other way and did not.**
`:18` and `:21` ask for `ij.text.TextWindow` and `ij.text.TextPanel`, two classes this port
has no line of, and *a non-image top-level window* is a declared mechanism with 32 labels on
it already — `text_writer`, one props line down at `save17`, is one of them, and
`docs/wayfinder/save-as-rows.md` §3 is that ruling. Three things put this row on the chooser
instead:

* **`TextWriter`'s fall-through is an error dialog and this one's is not.** Every arm of
  `TextWriter.saveText` that writes a file is behind a missing class, so transcribing its
  `else` would reproduce a measured cell by coincidence. `MeasurementsWriter.save:27-45` falls
  through to `ij.measure.ResultsTable`, of which this port builds eleven hundred lines.
* **The premise is the same premise this time.** `text_writer`'s objection was that ij1
  reached its `else` with a non-null frame of the *wrong class* while PyFiji reaches it with
  no frame at all. Here the condition that picks the arm is `IJ.isResultsWindow()`
  (`IJ.java:639-641`, `textPanel!=null`), and it is false in ij1 on every session that has not
  displayed a table and false here always. One statement, one reason: *no results window
  exists*. `env.is.results.window` is `false` and `--measure` refuses the run if it is not.
* **Every arm ends at a `SaveDialog` anyway.** `:20` and `:35` both call
  `TextPanel.saveAs(path)`, which opens `new SaveDialog("Save Table", …)` at
  `TextPanel.java:1022` or `new SaveDialog("Save as Text", …)` at `:1041`. So the window does
  not decide *whether* a click meets a chooser, only **which** of three — and naming it would
  price a gate that is not the near one.

**And the path parameter has no non-empty caller in ij1's own tree.** `save(String)` is
called twice: `run:13`, whose argument is `IJ_Props.txt`'s `save16` and therefore `""`, and
`Analyzer.resetCounter:950`'s *"Save N measurements?"* arm, which passes the literal. So `:38`
is true at every call site ij1 has, and `:39` is not one arm of a fork — it is the only way
the arm that writes ever gets a path at all.

## 2. Two writers, one file, and the difference is the table

`MeasurementsWriter`'s three arms end at **two** methods of `ResultsTable`:

| arm | ends at | writer |
| --- | --- | --- |
| `:17-20`, a `TextWindow` in front | `TextPanel.java:1028` | `ResultsTable.saveAndRename` |
| `:21-26`, the Results window up | `TextPanel.java:1028` | `ResultsTable.saveAndRename` |
| `:27-45`, neither | `MeasurementsWriter.java:44` | `ResultsTable.save` |

And those two differ by exactly one private field:

    public boolean saveAndRename(String path) {                    ResultsTable.java:1352
        if (title!=null && !title.equals("Results"))                                 :1353
            renameWhenSaving = true;                                                 :1354
        boolean ok = save(path);                                                     :1355
        renameWhenSaving = false;                                                    :1356
        return ok;                                                                   :1357
    }

whose only effect is the last four lines of `saveAs`:

    if (renameWhenSaving) {                                                          :1389
        File f = new File(path);                                                     :1390
        title =  f.getName();                                                        :1391
    }

**It changes no byte of the file.** `titled`, `rename-titled` and `writer-titled` are the same
two rows written to the same path through three different doors; all three have md5
`f0c18cd5…` and 31 bytes, and afterwards the table is called `My Data`, `out.csv` and
`My Data` respectively. Which one a user gets is decided at `:18` and `:21`, by whether a text
window happens to be in front.

That is why every case here records the **subject** as well as the file — `title2`, `delim2`,
`rownums2`, `quote2`, `size2`, `headings2`, six of the twelve graded columns. It is
[#430](https://github.com/aseeber/PyFiji/issues/430)'s lesson read forward: that row's
reference could not see `RoiEncoder.java:82-83` mutating the selection it was handed, because
every column graded the blob. *If a class takes an object and writes bytes, record the object
too.*

**The guard at `:1353` is not decoration.** ij1 writes `title` in exactly two statements —
`show:1070`, which needs a window, and `:1391`, which is this — so a table ij1 has never
displayed has `title==null` and `saveAndRename` **is** `save`. And the accumulator, the one
table this row is actually about, is either untitled or called `"Results"`. So the fork is
real, is reachable, and on the specimen a click most often meets is invisible. `rename-plain`
and `rename-results` are the two halves of that guard.

## 3. A failed save leaves the table comma-delimited, and only one of the two repairs it

`save` is `saveAs` wrapped in a `catch`, and the catch does two things:

    public boolean save(String path) {                             ResultsTable.java:1341
        try {
            saveAs(path);                                                            :1343
            return true;                                                             :1344
        } catch (IOException e) {                                                    :1345
            delimiter = '\t';                                                        :1346
            IJ.error("Save As>Results", ""+"Error saving results:\n   "+e...);       :1347
            return false;                                                            :1348
        }
    }

`:1347` is the visible half. `:1346` is the one a reader skips, and it is the whole of this
section. `saveAs` sets `delimiter` at `:1370`, opens the stream at `:1372` and only puts the
delimiter back at `:1388` — so a throw between them leaves the table comma-delimited, and
`getColumnHeadings` and `getRowAsString` both render from that field:

| case | door | `delim2` | `headings2` | `errhead` |
| --- | --- | --- | --- | --- |
| `saveas-bad` | `saveAs` | `,` | `Area,Mean` | `<null>` |
| `save-bad` | `save` | `\t` | `Area\tMean` | `Error saving results:` |
| `rename-bad` | `saveAndRename` | `\t` | `Area\tMean` | `Error saving results:` |
| `writer-bad` | the row | `\t` | `Area\tMean` | `Error saving results:` |

The consequence is not about the file, which is absent on all four rows. It is that after a
failed raw `saveAs` the table's own headings come back comma-joined **for every later reader**
— a mutation of the subject by a method whose declared job is to write one. `save` is the only
statement in the class that repairs it, and the row reaches `save` on all three arms, so a
user clicking `Results...` never sees the damaged state. A *caller* reaching `saveAs`
directly does.

`errhead` is the first line of `IJ.error`'s message and nothing else, on both sides:
ij1 concatenates the exception's message, which is the absolute path it could not open, and
`tools/redaction_sweep.py` sweeps every tracked file for those.

## 4. `title` is private, has no setter, and that is why this reference uses reflection

`ResultsTable.java:67` is `private String title;`. There is no `setTitle`. Its two writers are
`show(String)` at `:1070`, which returns immediately when the JVM is headless and otherwise
builds an `ij.text.TextWindow`, and `saveAs`'s rename at `:1391`.

So the one specimen §2 is about — a table called something other than `"Results"` — cannot be
built through ij1's public API without putting a window on somebody's screen. The oracle
builds it with `Field.setAccessible(true)` instead, and records in `env.reflect.<field>` every
field it opened: `title`, `delimiter`, `quoteCommas`, `saveColumnHeaders`, `precision`,
`renameWhenSaving`. [#338](https://github.com/aseeber/PyFiji/issues/338) reached a
package-private *method* that way and
[#432](https://github.com/aseeber/PyFiji/issues/432) a package-private *field*; this is the
same axis on a private one, and `docs/wayfinder/fiji-locks.md` records it as the first
`neither` entry whose classification depends on it — the public route to this specimen would
have held `desktop`.

**PyFiji's `title` is a plain attribute**, so this port can build the specimen with an
assignment. That is a door ij1 keeps shut, and the reference is where it is said out loud:
`make_table("titled")` writes `rt.title = "My Data"` where `makeTable("titled")` has to poke
the field.

The mirror is ten facts a table and six of them are those private fields, which is not
tidiness. A mirror built from the public API would have been size, headings and rows — and
`noheads` differs from `two` in none of the three while writing a file one line shorter.

## 5. The emptiest session is the one this row answers completely

`:29-37` is reached before `:38`, and it returns `false` outright when the accumulator is
empty and no `"Results"` frame is up. Both of those are built here —
`analyzer.get_results_table` and `window_manager.WindowManagerState.get_frame` — so on a
session that has measured nothing the method runs end to end, touches no chooser, and answers
exactly what ij1 answers. `writer-empty` and `writer-cols` are both `returned=false` with no
file written.

The row still declares its gap, because `executer` routes the label and not the state, and
because the session where the answer matters is the one with measurements in it. But it is
worth one section: *nothing to save* is not a mechanism this port is missing, and a refusal
class that said it was would be pricing a window that is not in the way.

`:30-36`'s `WindowManager.getFrame("Results")` is the **third** window test and the only one
of the three whose object this port can produce — `get_frame` walks `_non_image`, which
`PlugInFrame` populates. It answers None here for the reason it answers null in ij1 with the
Results window closed, and `env.frame.results` is `<null>` on the run that produced this
reference.

## 6. What this reference cannot grade, and says so

* **The two window arms.** `:19-20`, `:22-26` and `:33-36` all end at
  `TextPanel.saveAs(path)`, which needs `ij.text.TextPanel`. What is recorded instead is what
  the arms *would* reach — `TextPanel.java:1028` is `rt.saveAndRename(path)`, which is graded
  whole under the `rename` door — and the three tests that pick between them, which
  `window_check()` asks of both sides. A file this reference cannot write is not the same as a
  writer it cannot grade.
* **The chooser.** `:39-42` is the refusal. Unlike
  [#430](https://github.com/aseeber/PyFiji/issues/430)'s row there is no `sdname.*` group
  here, because nothing in this row reads the chooser's answer for anything but a path:
  `:42` is `sd.getDirectory() + file` and no statement below it looks at either again.
* **`Analyzer.setUnsavedMeasurements(false)`**, `TextPanel.java:1063`, which is on the
  results-window arm alone. The port has `analyzer.set_unsaved_measurements` and this row
  never calls it, which is correct for the arm it takes and is a difference a user could
  notice: after a successful save through ij1's `:21` arm, `Analyze ▸ Clear Results` stops
  asking. Named rather than measured, because measuring it needs the window.
* **`Recorder`.** `TextPanel.saveAs:1062-1072` records `saveAs("Results", path)` or
  `saveAs("Text", path)` depending on which of three shapes the panel is in.
  `MeasurementsWriter`'s own arm records nothing at all, which is one more thing the fork
  decides and one more that needs the window to see.
* **`threw`** is recorded and not graded: it is the exception's class, and
  `FileNotFoundException` has no Python counterpart. `outcome` is the same fact graded and
  `errhead` is ij1's own message with the path taken off it.

## 7. Six mutants, and five move

| mutant | cells | where |
| --- | --: | --- |
| the catch does not put the delimiter back | 6 | `ResultsTable.java:1346` |
| the row does not stop at an empty table | 8 | `MeasurementsWriter.java:29-37` |
| the catch says it saved | 3 | `:1348` |
| the rename has no guard | 2 | `:1353` |
| the rename writes the path it was given | 2 | `:1391` |
| the rename stays armed | **0** | `:1356` |

Read off `tests/test_measurements_writer.py`'s `MUTANTS_WORTH`, which patches the shipped
modules and reads the count off the shipped `grade()` — #195's rule, and #338's restatement of
it. The metric is the 420 row cells plus both instrument groups.

**The zero is the one worth reading.** `:1356` clears `renameWhenSaving` after the write, and
the flag can only be observed by a *second* write through a door that does not set it. Every
case in this reference writes once. #430's reference drove each case **twice** on purpose,
because `RoiWriter.saveRoi:51` renames the selection and the row has no fixed point until the
third click; this row's two writers differ on the *first* call, so a second adds nothing —
and the cost of that choice is exactly this mutant. Two references one props line apart, two
answers to *how many times is a case driven*, and this is where the second one is paid for.

**The 6 and the 3 are the same statement pair at two depths.** Both mutants break `save`'s
catch; one drops `:1346` and one flips `:1348`. The first moves two cells on each of three
cases because a moved delimiter is visible twice — in `delim2` and in the `headings2` that
re-renders from it — and the second moves one, because the file is absent either way and
`returned` is the only column that can tell. That ratio is the argument for grading `returned`
at all: without it the catch's `return false` would be an unmeasured decision on a row where
nothing else changes.

**The 8 is the largest and it is the only one in `MeasurementsWriter` itself.** Dropping
`:29-37` makes the row write a file for a table with no rows: `writer-empty` gains a
zero-length file and `writer-cols` a one-line one, four cells each — `returned`, `bytes`,
`md5` and `text`. Forty-nine lines, one of them a menu row's whole behaviour on an empty
session.

**And the two 2s are the rename measured from its two sides.** Dropping `:1353`'s guard
renames `rename-results` and `rename-plain`; replacing `:1391`'s `f.getName()` with the path
renames `rename-titled` and `rename-titled-txt` differently. `rename-bad` is in neither count,
because the rename is the last statement of `saveAs` and a save that throws never reaches it —
so the one case that arms the flag and fails is the one case both mutants are invisible in.
