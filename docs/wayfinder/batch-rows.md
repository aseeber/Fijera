# `Process > Batch`'s four rows — [#340](https://github.com/aseeber/PyFiji/issues/340)

One submenu at one tier, which is [ADR 0014](../adr/0014-evidence-tiers.md):156-159's ticket
unit: at the invariant tier the class is scattered and the submenu is the only coherent unit.
Here the scattering is mild — three classes over four rows — and the unit still earns itself,
because what the four rows have in common is not a class.

> **Four rows, three classes, three mechanisms, and no two of the four stop at the same
> statement.** Two of them are one class and they stop at the same line for two different
> reasons; the other two each open a `GenericDialog` and stop at two different widgets of it.
> Not one of the four reaches the work it is named for.

| row | class | props | first absence | mechanism |
| --- | --- | --- | --- | --- |
| `Measure...` | `ij.plugin.BatchMeasure` | `batch01` | `IJ.getDirectory("Choose a Folder")`, `BatchMeasure.java:12` | `ij.io.DirectoryChooser` ([#500](https://github.com/aseeber/PyFiji/issues/500); `IJ.getDirectory's unbuilt arms` until then, and **misfiled**: this title is not one of the fourteen, so the row was never waiting on an arm) |
| `Convert...` | `ij.plugin.BatchConverter` | `batch02` | `gd.addPanel(p)`, `BatchConverter.java:132` | `GenericDialog.addPanel` |
| `Macro... ` | `ij.plugin.BatchProcessor` | `batch03` | `gd.addPanel(p)`, `BatchProcessor.java:282` | `GenericDialog.addPanel` ([#536](https://github.com/aseeber/PyFiji/issues/536); `ij.gui.NonBlockingGenericDialog` at `:124` until then, and **paid**: that factory is built, so the row walks one statement further) |
| `Virtual Stack...` | `ij.plugin.BatchProcessor` | `batch04` | the same method, at `:291` — `addPanels:276` sends this row past the first panel | the same name |

**As of [#561](https://github.com/aseeber/PyFiji/issues/561) the table above is history.**
`Measure...` and `Convert...` **run**; `Macro... ` and `Virtual Stack...` stop at
`BatchProcessor.java:134`'s `gd.addTextAreas` under `GenericDialog.addTextAreas`, which is
one mechanism for two rows where #340's reading was *no two of the four stop at the same
statement*. It is kept as written because every row of it was true when it was taken and §8
is where the four-ticket sequence is read.

**And as of [#562](https://github.com/aseeber/PyFiji/issues/562) the two rows stop one
statement later, at `:135`'s `addButtons`, under `ij.macro.Interpreter`** — which is this
module's **own** `PROCESSING_ABSENT`, declared at #340 and unreachable until now.

Read the figures off `tools/command_survey.py --pane mechanism`; the table above is what each
row's own module declared at #340, and `tests/test_batch_rows.py` derives the live tally from
the registry rather than from this file.

## 1. Four rows, and the label keys are `IJ_Props.txt`'s own spelling

`src/pyfiji/ij1/IJ_Props.txt:342-346`:

```
# Plugins installed in the File/Batch submenu
batch01="Measure...",ij.plugin.BatchMeasure
batch02="Convert...",ij.plugin.BatchConverter
batch03="Macro... ",ij.plugin.BatchProcessor
batch04="Virtual Stack...",ij.plugin.BatchProcessor("stack")
```

**`Macro... ` carries a trailing space and the other three do not**, which is the trap
`tests/test_import_rows.py:127` pins for three of `File ▸ Import`'s seven. The key
`executer.COMMANDS` holds is the key `Menus.getCommands()` holds, so a module that tidied the
spelling would register a row Fiji does not have — which is one half of what
`command_survey --check` asserts.

`batch04` is the only one of the four with an argument, and the argument is the whole of what
makes `ij.plugin.BatchProcessor` two rows: `run`'s first statement is `arg.equals("stack")`
(`BatchProcessor.java:66`) and its four branches after that are all tests on the field that
test set.

The submenu's other two rows — `Run Script from File` and `Run Script from Menu` — are
`org.scijava.batch`'s and are not this map's; `command-inventory.tsv:620-621` records them
with `generator=scijava`.

## 2. `Measure...` is the only one of the four that put a window on the screen, and the reference measured it in milliseconds

`command-effects.tsv:341-344` is the four cells. Three of them carry a `log=` term and one
carries a `dlg=` term, and the split is not subtle:

| row | ms (a / b) | what the observation holds |
| --- | --- | --- |
| `Measure...` | **1208 / 1193** | `threw=…Macro canceled; dlg=JDialog[Choose a Folder]` |
| `Convert...` | 53 / 60 | `wins=Results>Results\|Log; log=Batch Converter: Please choose an input folder` |
| `Macro... ` | 52 / 54 | `log=Batch Processor: Please choose an input folder` |
| `Virtual Stack...` | 60 / 58 | `log=Batch Processor: There is no macro code in the text area` |

**Twenty times the wall clock, on a harness arm that does the same thing to every row.** The
invariant arm accepts a `GenericDialog`'s defaults and answers *No* to *Process Stack?*
(`the-macro-fork.md`), and three of these four rows were answered inside one frame. The
fourth was not, because `BatchMeasure.run`'s first statement is a Swing `JFileChooser` in
`DIRECTORIES_ONLY` mode (`DirectoryChooser.java:36-64`) and something had to dismiss it.

So the milliseconds are evidence and not noise: they are how this table says *a native modal
chooser reached the screen*, and they are the reason `Measure...`'s refusal is not the same as
its three siblings'. The throw is not this class's either — `IJ.java:1909` is
`if (dir==null) Macro.abort()`, so the cancel aborts one frame below `BatchMeasure`.

**What is behind that chooser is shallower than the class list suggests**, and it is worth
saying so because it would otherwise read as a deep row: of the four calls in the loop,
`Analyzer.setMeasurement(LABELS, true)` (`:16`) is `analyzer.set_measurement` and
`IJ.openImage(path)` (`:22`) is `IJ.open_image`. What is not here is `IJ.run(imp, "Measure",
"")` at `:25` — the three-argument static, which this port has no door for at all.
~~*"That is two statements below the chooser on a path no click reaches, so it is not this
row's mechanism."*~~ — **[#561](https://github.com/aseeber/PyFiji/issues/561) built the
chooser and a click reaches it now**, so it is this row's one exposed arm rather than
something behind a wall. `batch_measure.MEASURE_ABSENT` is the declaration and
`tools/silent_arms.py`'s `ROW_EXPOSURE` is what counts it; it is deliberately **not** a
`MECHANISM_GAPS` entry, because the row runs and a queue name with no refusing row behind it
is dead vocabulary.

**And a second arm went with it, one the chooser's landing could not have predicted.** `:28`
logs for any entry `openImage` returns null for, which in ij1 is every unreadable file and
every subdirectory. `ij1/opener.py` transcribes five of `Opener.openImage`'s twenty types
(`Opener.java:333-386`) and **raises** for the rest, so `NULL_IMAGE_LOG_PREFIX` is a string
nothing in this port can produce: a folder with one `.txt` in it gives ij1 a log line and
gives this row an `opener.NotTranscribed`. That absence belongs to `ij1/opener.py` and not to
this row, and `tests/test_batch_rows.py` §8 drives it so it is measured rather than described.

## 3. `Convert...`: the dialog is the gap, and the four errors behind it are not

The reference's arm **accepted** this dialog. What `command-effects.tsv:342` records is
`run`'s third statement: `inputDir.getText()` answered `""`, because
`Prefs.get("batch.input", "")` had nothing to give it, and `:30` reported
`Batch Converter: Please choose an input folder`. `IJ.error` with a title aborts
(`IJ.java:852-853`), which is the `Macro canceled`.

`showDialog` (`:101-122`) makes nine calls and `ij1/generic_dialog.py` has seven of them —
the constructor, `setInsets`, two `addChoice`s, `addNumericField`, `addCheckbox`,
`showDialog`, and the four `getNext*` readers that take the answers back. The two it does not
have are `addPanel`, reached second, and `setOKLabel`, which would be reached nine lines
later. **So this dialog would refuse twice over and the refusal is placed at the earlier
one**, which is `frame_commands.py:65`'s reading of `ij.plugin.frame.Recorder`'s `Edit`
dialog arriving on a different class.

`addPanels` (`:124-141`) is the method, and **not one statement of it is transcribable**:

```java
Panel p = new Panel();
p.setLayout(new FlowLayout(FlowLayout.CENTER, 5, 0));
input = new Button("Input...");
input.addActionListener(this);
p.add(input);
inputDir = new TextField(Prefs.get("batch.input", ""), 45);
p.add(inputDir);
gd.addPanel(p);
```

Three `java.awt` classes and a listener, and PyFiji has a counterpart for none of them — not
because a button is hard, but because nothing in this project ever needs to *hold* an AWT
component. `ij1/generic_dialog.py` declares fields and `ui/generic_dialog.py` makes a Qt
widget for each one inside the call that declared it; the two buttons this method adds are
the same shape as the `Browse` button `add_directory_field` already builds
(`generic_dialog.py:1136`). What has no counterpart is the seam that lets a *caller* put one
there, and that seam is `addPanel`.

**The four `IJ.error` arms behind the dialog are transcribed**, in
`batch_converter.BatchConverter.convert`, and no click of this row can reach them. That is
stated here rather than left to be discovered: the row refuses, and the arm the reference
actually measured is reproducible anyway, so `tests/test_batch_rows.py` §3 drives
`convert("", "")` and compares the Log to `command-effects.tsv:342` to the byte. A refusal
that also grades its own committed cell is worth more than a refusal that does not, and it is
available here because the gap is the *form* rather than the arithmetic behind it.

## 4. `Macro... ` and `Virtual Stack...`: #145's overload, and the other one

`showDialog`'s second statement is `gd = GUI.newNonBlockingDialog("Batch Process")`
(`BatchProcessor.java:124`), and reading that as #145's factory is the mistake this section
exists to prevent.

[#145](https://github.com/aseeber/PyFiji/issues/145) lifted three rows out of
`MECHANISM_GAPS` by reading `GUI.newNonBlockingDialog(String,ImagePlus)` whole
(`non-blocking-dialogs.md` §1): its guard's first conjunct is `Prefs.nonBlockingFilterDialogs`
— clear in the field's declaration, in ij1's `defaultOptions`, in the team's `IJ_Prefs.txt`
and on the running Fiji — and its else-arm is the plain `GenericDialog` PyFiji has built since
[#86](https://github.com/aseeber/PyFiji/issues/86). *The gap was a reading.*

**`GUI.java:273-278` is a different method.**

```java
public static GenericDialog newNonBlockingDialog(String title) {
    if (GraphicsEnvironment.isHeadless())
        return new GenericDialog(title);
    else
        return new NonBlockingGenericDialog(title);
}
```

One conjunct, and it is not a preference. On a desktop the else-arm runs, and the else-arm is
the class PyFiji does not have. The arm PyFiji *does* have is the **headless** one — so
building this factory by returning a plain dialog would be
`command_survey.MECHANISM_NAMES`' `GenericDialog.addSlider` rejected move, *transcribing the
branch this machine does not take*, one factory over.

> **[#536](https://github.com/aseeber/PyFiji/issues/536) built the else-arm instead.**
> `ij1/non_blocking_generic_dialog.py` is the class and
> `gui.new_non_blocking_dialog_without_image` is this factory, with **no headless arm written**
> — for exactly the reason the paragraph above gives, applied to the other branch. So `:124`
> runs here now, both rows walk to `:125`, and the mechanism retired from
> `MECHANISM_NAMES` **without freeing a label**: the first such retirement in that table. The
> cost of the whole class was four statements of constructor, because nothing that waited on
> it ever reached `showDialog`.

Everything above that line runs, which is why the refusal is placed there and not earlier.
A click of either row reaches `:79` having already done four of ij1's nine statements:

* `:66-72`, the stack arm — `IJ.getImage`, `ImagePlus.getStackSize`, and the
  `This command requires a stack or virtual stack.` error, all built.
* `:73`, `IJ.getDirectory("macros")+MACRO_FILE_NAME` — the `macros` arm is one of the four
  `ij1/ij.py` builds. **And it is `null` in this tree**, which Java concatenates as the four
  characters `null`: `batch_processor.macro_path()` answers `'nullBatchMacro.ijm'`, exactly as
  ij1 would. Python's `+` would have raised instead, which is
  `list_virtual_stack.file_exists`' finding on a different operator, and a transcription that
  let it raise would turn one of ij1's status lines into a traceback.
* `:74`, `IJ.openAsString(macroPath)` — built, in `ij1/results_table.py`, because
  `ResultsTable.open` was its first caller and the *one shape that module transcribed* (a path
  that is not empty) is the shape this one asks for. **This is that function's second caller
  and the first outside its own file**, which is the cheapest evidence a seam can give that it
  was cut in the right place.
* `:75-78`, the `"Error: "` test and `IJ.showStatus` — built, and reached, because the file
  the line above asked for does not exist.

## 5. One conjunct, live in one class and dead in the other, and it is the whole difference between two log lines

The two `BatchProcessor` rows are one class and one dialog, and their committed cells say
different sentences. The difference is four lines of `run`:

```java
:97    if (!outputPath.equals("") && (!f2.exists() || !f2.isDirectory())) {
:98        error("Output does not exist or is not a folder\n \n"+outputPath);
```

`Macro... ` never gets there: `virtualStack==null`, so `:81-93` runs, `inputDir.getText()` is
`""`, and `:84` reports `Please choose an input folder`. `Virtual Stack...` skips that block
entirely, arrives at `:97` with an empty output path, and **passes the guard** — because the
first conjunct is false — landing on `:101`'s empty-macro test and reporting
`There is no macro code in the text area`.

**`ij.plugin.BatchConverter` writes the identical guard at `BatchConverter.java:44` and there
it is unreachable.** That class returns for an empty output path four lines earlier
(`:34-37`), so `!outputPath.equals("")` cannot be false when `:44` reads it. One conjunct,
live in one class and dead in the other, and the reason is a real difference between the two
commands rather than an oversight: an empty output folder is legal for a batch macro —
`processFolder` (`:188-236`) simply saves nothing — and is not legal for a batch convert,
whose whole purpose is the write.

The dead half is recorded as a comment in `batch_converter.convert` and not as a branch, for
`ij.get_directory`'s reason: a line credited with a mechanism it does not implement is
`CONTEXT.md`'s twelfth caution.

Both of these arms are transcribed in `batch_processor.BatchProcessor.process`, and
`tests/test_batch_rows.py` §3 grades both cells against `command-effects.tsv:343-344`.

## 6. What the four cost, and the one number that does not move

`destination_check.py 340` is green: four rows owned, **four discharged, none of them by
running**. Whether any earlier ticket posted that split is not claimed here — nothing derives
it — but the split is what makes the next paragraph's count sit still. (**Two of the four run
as of [#561](https://github.com/aseeber/PyFiji/issues/561)**, which is four tickets and 221
issue numbers after the split was recorded as *none of them*.)

`tests/test_menus.py`'s `BACKLOG_ROWS` does not move at all — 250 before and 250 after —
because a `NeedsMechanism` row stays in the backlog by
[#147](https://github.com/aseeber/PyFiji/issues/147)'s precedent. The constant's own comment
block records four earlier entries whose two numbers disagreed: #331 discharged seven and
moved three, #388 three and two, #335 six and three, #370 two and two. **This is the first
where the count moves by zero**, and the gap of four ties #331's rather than beating it.

The number that *does* move is the queue this map is made of:
`.claude/ralph/destination_check.py --undischarged` falls by four, because that reading —
unlike `BACKLOG_ROWS` — subtracts the bucket a ticket may honestly leave a row in. Two
readings of one tree, and #321's body asked for exactly this comparison from the end where
they disagree.

`BACKLOG_GROUPS` does not move either: `Process > Batch @ invariant` still keys a group,
because all four of its rows are still waiting. A group empties when nothing in it is unbuilt
*or* waiting.

**Both paragraphs are #340's reading and both held until
[#561](https://github.com/aseeber/PyFiji/issues/561)**, which built the chooser: `BACKLOG_ROWS`
97 → 95 by the two rows that run, and `BACKLOG_GROUPS` **still** at 34, because the two rows
that re-filed onto `GenericDialog.addTextAreas` keep this submenu's key occupied. So the
group-emptying rule above is what a *partial* landing tests, and this is the first time it has
been tested by rows the same ticket moved: a re-file is invisible to the backlog query, which
is exactly why the count of groups can sit still while the count of rows falls by two.

Two new names in `command_survey.MECHANISM_NAMES`, taking it from 29 to 31, and two new nodes
in `mechanism_reach.SITES`. **`GenericDialog.addPanel` was a sentence in this tree long before
it was vocabulary**: `channel_arranger.PANEL_ABSENT` has spelled it since
[#335](https://github.com/aseeber/PyFiji/issues/335) and says in as many words why it was not
a `MENU_GAPS` entry there — that row is built, its measured click is a type guard, and a name
in the queue with no refused row behind it is dead vocabulary. What changed is a row, not a
reading.

No launch, no capture, and no reference taken. Every one of the four cells was committed
before this ticket opened.

## 7. What this ticket found in a file it does not own

`ij1/gui.py`'s header has carried a `NOT`-`TRANSCRIBED` block since
[#145](https://github.com/aseeber/PyFiji/issues/145), and its reason beside the one-argument
overload read *"whose five callers are all tool-options dialogs PyFiji has no tools for"*.
Both halves were wrong by the time this ticket read them, and `grep -rn
"newNonBlockingDialog(" ij/` is the whole check: **seven** callers outside `GUI` itself, plus
one obsolete forwarder at `NonBlockingGenericDialog.java:91`. Five are tool options
(`ArrowToolOptions:27`, `PointToolOptions:65`, `RectToolOptions:42`, `BrushTool:257`,
`OverlayBrushTool:203`), the sixth is `Text.java:49`'s `Fonts` dialog, and the seventh is
`BatchProcessor.java:124` — a menu row, and two of them.

The sentence is corrected in the same commit rather than left for the next reader, which is
[#331](https://github.com/aseeber/PyFiji/issues/331)'s handling of
`lut_loader._open_text_lut` — there a stated reason went false and the answer was to build the
arm; here the arm cannot be built and the answer is to say what it is.

**No instrument in this tree could have caught it.** `tools/claim_audit.py` reads refusal
sentences for names that turn out to be *built*, and this is a claim about ij1's own call
graph; `tools/silent_arms.py` reads the named call and not the clause beside it. It was found
by writing a row that calls the thing.

## 8. What is not done

* ~~**`ij.gui.NonBlockingGenericDialog` and `GenericDialog.addPanel` are both queued and
  neither makes a row run on its own.**~~ The first was paid at
  [#536](https://github.com/aseeber/PyFiji/issues/536) and the sentence held exactly: both
  rows wanted the panel next, and `Convert...` a third thing after it —
  `GenericDialog.setOKLabel`, which `gel_analyzer.py:283` carried as an internal absence
  from #290 to #561 — and then `addTextAreas`, `getNextText` and `getTextArea1` for the
  macro editor.
  #324's *"this entry's row will not run the day this mechanism lands"* was true of all three
  names here, and **has now been watched coming true** on one of them rather than only
  predicted: a mechanism can be paid in full and move the queue by zero.

  **And a second time, on the second of the two names.**
  [#553](https://github.com/aseeber/PyFiji/issues/553) built `GenericDialog.addPanel` and not
  one of this submenu's three rows moved a statement. What the method actually is turned out
  to be nine lines of `GridBagConstraints`; what stops these rows is the statement *inside*
  the panel — `BatchConverter.java:128` and `:136`, `BatchProcessor.java:278` and `:287`, each
  an `addActionListener(this)` on a `Button` whose `actionPerformed` is
  `IJ.getDirectory("Input Folder")`. So all three re-filed onto **`ij.io.DirectoryChooser`**,
  the name `Measure...` has carried alone since #500, and this submenu is now four rows on one
  mechanism where #340 found four rows on three.

  That is the sharpest thing this submenu has to say about a mechanism queue. Its four rows
  have never moved; the vocabulary over them has gone three names, two, one, and each
  reduction was a ticket paying something real. **A name is a guess about which absence a row
  reaches first, and three guesses in a row were one call too shallow.** The sentence that
  survived all of it is `ij1/batch_processor.py`'s *"the first widget of the first panel"*,
  written at #536 — which named a position rather than a class and so could not go stale.

  **And the fourth guess was right.** [#561](https://github.com/aseeber/PyFiji/issues/561)
  built `ij.io.DirectoryChooser`, and this time the rows moved: `Measure...` and `Convert...`
  **run**, and `Macro... ` and `Virtual Stack...` walked nine statements further to
  `BatchProcessor.java:134`'s `gd.addTextAreas` — a name `Convolve...` and `Calibrate...`
  were already paying. So the submenu that converged on a mechanism of its own has left it
  entirely: two rows out of the queue and two onto somebody else's entry, and the vocabulary
  over it has gone three, two, one, **zero**.

  **And the fifth guess was the module's own sentence, which had been sitting out of reach
  the whole time.** [#562](https://github.com/aseeber/PyFiji/issues/562) built
  `addTextAreas`, and these two rows walked exactly **one** statement further — to `:135`'s
  `addButtons`, whose middle button is *Test* and whose listener
  (`BatchProcessor.java:379-382`) starts a thread that re-enters `run` and therefore
  `process`. `generic_dialog.new_button` will not build a button with no door, so the panel
  cannot be assembled around the two that have one, and what the rows now name is
  `PROCESSING_ABSENT` — `ij.macro.Interpreter`, declared at
  [#70](https://github.com/aseeber/PyFiji/issues/70) and written into this module at #340
  with the note *"Not a `MENU_GAPS` entry and therefore not a `MECHANISM_NAMES` name: no
  click reaches it."*

  So the submenu's vocabulary has gone three names, two, one, zero and back to **one**, and
  the one is the one it started with. The sentence #561 wrote — *the submenu that converged
  on a mechanism of its own has left it entirely* — is exactly inverted: it had converged on
  a mechanism of its own at #340 and the queue could not see it, because the sentence sat
  fifteen statements below a wall and **a refusal is only in the queue if something can
  execute it.** That is a sixth reading of the same four unmoved rows, and the first one
  that is about the *instrument* rather than about the guess.

  What the three wrong guesses have in common, read backwards, is that each named a
  *container* and the thing that was missing was a *binding* — `addPanel` is a panel,
  `Cell.action` is a listener, and the chooser is what the listener calls. The fourth guess
  was the first that named something with no object inside it to be mistaken for the work.
  ~~*"this submenu is now four rows on one mechanism"*~~ ends here.

  `GenericDialog.setOKLabel` was the one statement nobody had counted — the clause above says
  `Convert...` *"wants a third after it"* and it was right. It is a single assignment
  (`GenericDialog.java:1101-1103`), built by #561, and it would have left the row dead if the
  ticket had stopped at the chooser.
* **`IJ.saveAs(ImagePlus,String,String)`** is `batch_converter.CONVERSION_ABSENT` — the write
  at the end of the conversion loop (`:91`). `ij1/file_saver.py` saves a TIFF and
  `ij1/writer.py` is `ij.plugin.filter.Writer`; the static that dispatches eleven format names
  onto them is not here. Not a `MENU_GAPS` entry, because no click reaches it.
* **`ij.macro.Interpreter`** is what `BatchProcessor.runMacro` (`:238-253`) needs, and it has
  been declared vocabulary since [#70](https://github.com/aseeber/PyFiji/issues/70). It is
  named here rather than in a refusal for that table's own rule: every sentence that reaches
  the interpreter reaches the dialog first.
* **The three `IJ_Prefs.txt` keys this submenu reads have no `prefs.Key`** — `batch.input`,
  `batch.output` and `batch.format`. `ij1/prefs.py` is a registry of declared keys rather than
  a string map, and these three are recorded as names in `ij1/batch_converter.py` because the
  empty default is what decides two of the four committed cells.
* **`ij.plugin.BatchProcessor`'s fifteen canned macro snippets** (`:309-346`) are transcribed
  only as their fourteen names (`batch_processor.CODE`). The bodies are behind two absences at
  once — the text area they are inserted into, and the `ItemListener` on a `Choice` — and a
  list of strings nothing can insert would be a store pretending to be a mechanism.
  **Half of that is now wrong and the conclusion survives**
  ([#605](https://github.com/aseeber/PyFiji/issues/605)): the `ItemListener` is built and
  registered, and what is left is `TextArea.insert` and a caret position, which
  `batch_processor.SNIPPET_ABSENT` names. One absence instead of two, and a list of
  strings nothing can insert is still a store.

## 9. All four rows run — [#605](https://github.com/aseeber/PyFiji/issues/605)

`Macro... ` and `Virtual Stack...` reproduce `command-effects.tsv:343-344` through a
click: *Batch Processor: Please choose an input folder* and *Batch Processor: There is no
macro code in the text area*, both with `Macro.abort`, on both specimens. The submenu that
#340 measured as four rows, three classes, three mechanisms and *not one of the four
reaches the work it is named for* is four rows that run, 265 tickets later.

> **The wall was never a mechanism. It was a sentence in `ij1/batch_processor.py` that
> said the *Test* button's listener runs `process`.** It runs `BatchProcessor.run()` —
> the `Runnable` at `:412-447` — which is a different method from `run(String)` whose
> tail `process` is, and whose first guard returns on an empty text area. The batch is
> two statements below that.

### 9.1 Why two methods became one

ij1 separates `run(String arg)` (`PlugIn`, `:65-120`) from `run()` (`Runnable`, `:412-447`)
by arity. Python cannot, so this port has `run` and `run_test`, the second named off
`:380`'s own thread name `"BatchTest"` — #597's rename rule a fifth time and its **second
kind of collision**: the four before it were a field against a method, and this is a
method against a method.

And the two were easy to confuse for a reason that is ij1's rather than this port's:
`:417` and `:102` call `error` with the **same string**. So the one observable either
method had from outside was *Batch Processor: There is no macro code in the text area*,
which is also one of the two committed cells. A port that fused them had no way to notice
from its own tests.

### 9.2 The rule that was quoted against the button says something else

`generic_dialog.new_button` requires `action` not to be `None`, because a button that
draws and does nothing is worse than a refusal under ADR 0018 §2. `addButtons` read that
as *a caller whose listener has no door may not build the button* and refused a panel of
three because one third of it was thought to have none. **A callable that raises
`NotTranscribed` by name is the refusal that rule prefers**, not an exception to it.

What made the strong reading look prudent was real and is now paid:
`ui/generic_dialog._caller_action` had no handler, so a refusing listener would have
unwound into Qt's C++ event loop. AWT does not allow that either —
`EventDispatchThread.processException` catches every `Throwable` a listener throws and
pumps the next event — so the handler is ij1's own behaviour and the report is
`executer.report_shortfall`, the third click path that function was split out for.

The command it names is `Executer.getCommand()` (`Executer.java:44`, `:256-258`) and not
the dialog's title: `report_shortfall` branches on whether the name is a row, and
*"Batch Process"* is not one.

### 9.3 Four refusals inside a row that runs

| widget | what a click says |
| --- | --- |
| *Process* | the row — both committed cells are arms of `process` |
| *Test* | empty text area logs and returns; otherwise `PROCESSING_ABSENT` |
| *Open...* | `IJ.openAsString`'s empty-path chooser — **`ij1/ij.py`'s sentence** |
| *Save...* | reads the text area, then `SAVE_STRING_ABSENT` |
| *Add macro code:* | `SNIPPET_ABSENT`, except `[Select from list]`, which ij1 ignores |

#599's shape (`image_canvas.hide_zoom_indicator`) at four times the width, and none of
them is a `MENU_GAPS` entry because no click of the row reaches any of them.

**`Open...` is the one worth watching.** #604 built `IJ.open_as_string` and named its
empty-path arm absent with the clause *"no caller in this tree reaches it"*. This button
is that caller, so the clause was corrected in `ij.py` in the same commit rather than left
to rot — and the arm is still unpaid, which makes it a declared debt where it used to be a
reading. `batch_processor.open` calls the method instead of restating the absence, so
there is exactly one sentence to retire when somebody pays it.

### 9.4 What the instruments said, and what none of them could have said

The queue falls 31 → 29 and `ij.macro.Interpreter` 3 → 1, with the vocabulary flat at 19:
`Display LUTs` keeps the name. `BACKLOG_ROWS` 71 → 69, `BACKLOG_GROUPS` 26 → **25** —
`Process > Batch @ invariant` is the key, and it did **not** move at #561 when two of the
four rows ran, which is the first time a submenu clearing in two halves has tested that
rule. `TICKETS` 21 → 20 off the submenu half (12 → 11) with the class half flat at 9,
because a two-row class at the invariant tier owes no purpose-built reference and so never
had a class key.

`port_barrier` goes 858/1172/1 → 859/1179/1 over 2031 → 2039 methods — eight arrived, none
left, none flipped — and `add_buttons` still reads `refuses` with 313 refusals behind it,
which is the fifth reading of *reachable in the call graph, unreachable in the product*.
`silent_arms.ROW_EXPOSURE` 208 → 210, an eleventh consecutive landing whose arriving rows
are the rows it made run, over a corpus that **fell** 557 → 552 — the first fall this pin
has recorded, and the five sites that went are the five that were false or paid.

`mechanism-reach.tsv` re-derived **byte-identical**, the first zero-move re-derivation it
has had. Every column there is measured over ij1's graph from ij1 seeds, and this landing
added no ij1 node: what moved was PyFiji's reading of where the mechanism stood relative
to a click, which that file has no column for and cannot have one.

**And no instrument here could have caught the defect.** `claim_audit` reads a refusal
sentence for a name that turns out to be built, and `runBatchMacro` is not built;
`silent_arms` reads the named call and not the clause beside it; the mechanism queue asks
what a sentence names and never where it stands. The false clause was *which method calls
it*, and the only instrument for that is reading `BatchProcessor.java` twice.
