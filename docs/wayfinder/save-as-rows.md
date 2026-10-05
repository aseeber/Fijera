# `File > Save As`'s two invariant rows

[#333](https://github.com/aseeber/PyFiji/issues/333). Two rows, two classes, two refusals and
**no new mechanism name** — both wait on a name the vocabulary already declared and both are
`NeedsMechanism`.

| row | class | stops at | mechanism |
| --- | --- | --- | --- |
| `File ▸ Save As ▸ Image Sequence... ` | `ij.plugin.StackWriter` | **nothing — the row runs as of [#500](https://github.com/aseeber/PyFiji/issues/500)** | — (`IJ.getDirectory's unbuilt arms` until then) |
| `File ▸ Save As ▸ Text...` | `ij.plugin.TextWriter` | `saveText:19`, an `instanceof` against a class this port has none of | `a non-image top-level window` |

`src/pyfiji/ij1/stack_writer.py` and `src/pyfiji/ij1/text_writer.py` are the modules;
`tests/test_save_as_rows.py` is the evidence. No Fiji was launched, no `jjs` was run, and no
purpose-built reference was taken — an invariant row's evidence is already committed in
`docs/wayfinder/command-effects.tsv`.

## 1. `IJ.getDir("downloads")` is never asked for directly, in all of 1.54p

`StackWriter.showDialog`'s third statement is

```java
directory = Prefs.get(DIR_KEY, IJ.getDir("downloads")+"stack2/");            // :189
```

and Java evaluates that second argument **before** it calls `Prefs.get`, so the arm runs on
every click whether `save.sequence.dir` is in the preferences file or not. That is
`ij1/avi_reader.py`'s finding at `AVI_Reader.showDialog:513`
([#331](https://github.com/aseeber/PyFiji/issues/331)) — and it is not a coincidence between
two rows, because **every** site of the arm in the pinned tree has the same shape:

| site | call |
| --- | --- |
| `AVI_Reader.java:513` | `Prefs.get(PATH_KEY, IJ.getDir("downloads")+"movie.avi")` |
| `FolderOpener.java:569` | `Prefs.get(DIR_KEY, IJ.getDir("downloads")+"stack/")` |
| `RoiManager.java:1344` | `Prefs.get(MULTI_CROP_DIR, IJ.getDir("downloads")+"stack/")` |
| `StackWriter.java:189` | `Prefs.get(DIR_KEY, IJ.getDir("downloads")+"stack2/")` |

Four of four, and `tests/test_save_as_rows.py` re-derives the population from `build/ij1src`
rather than trusting this table — a count in prose about ij1 has no oracle
(`CONTEXT.md`'s hundred-and-first caution) unless the count is a grep, and this one is.

**So the arm is asked for exactly where the preference it backs makes it irrelevant.** On a
machine that has used any of these rows before, the stored value wins and the default is
computed anyway; the arm is the cost of *reading a remembered directory*, not the cost of
answering with one.

The four sites are four different answers in this port, and the spread is the reason
`stack_writer.py` names the arm rather than closing it:

* **`File ▸ Import ▸ Image Sequence...`** is **built**. `ij1/folder_opener.py` transcribes the
  reader and declares the default a divergence — `prefs.IMPORT_SEQUENCE_DIR`'s default is `""`
  where ij1's is `IJ.getDir("downloads")+"stack/"` — because the row behind the dialog works.
* **`File ▸ Import ▸ AVI...`** refuses on the arm: the 1,634-line demuxer behind it is out of
  reach, so the arm is honestly the first absence.
* **`RoiManager.multiCrop` (`:1338`)** is not a menu row at all. It is a button inside the ROI
  Manager window, reached only once that window exists, so no row in the survey waits on it —
  **three rows and one button**, which is why this arm has never had a ticket of its own.
* **`File ▸ Save As ▸ Image Sequence... `** is this ticket's, and it takes `AVI_Reader`'s
  answer rather than `FolderOpener`'s.

### Why it takes `AVI_Reader`'s answer

Because the arm is not the only absence and closing it would not make the row run. `:178` is
`IJ.saveAs(imp2, format, path)`, once per slice, and **`IJ.saveAs` has no Python side at
all**; `ij1/file_saver.py` builds `FileSaver`'s TIFF arm and refuses every other writing
method of it by name — ten of them reachable from an `ij.plugin.filter.Writer` argument —
while this class's *Format:* choice offers ten of its own (`:19`). Taking `downloads` here
would move the row one statement.

It would also move four rows from inside one module. `ij.get_directory`'s standing rule is
that *an arm taken for free is how a scope grows a rung nobody measured*, and each of the four
arms it does build arrived with a ticket that owned it ([#46](
https://github.com/aseeber/PyFiji/issues/46), [#70](
https://github.com/aseeber/PyFiji/issues/70), [#75](
https://github.com/aseeber/PyFiji/issues/75)). Three of the four rows above are not this
ticket's.

## 2. The cell's only observable is the answer to the question PyFiji cannot ask

`command-effects.tsv:76`, both specimens, 63 ms and 59 ms:

```
outcome=THREW   wins=Results>Results|Log
log=none>File>Save As>Image Sequence: Directory not found: <home>/...
prefs=96:8c932e80>97:3883a016(+.save.sequence.dir=<home>/...)
```

**`showDialog` returns `true` and the row still fails.** The macro arm of `gd.showDialog()`
shows nothing, `wasCanceled()` is false, `:207`'s `getNextString` finds no `dir=` in the
options and hands back the default, `:208` runs it through `IJ.addSeparator` — a no-op on this
path, because `:189` ends in the literal `"stack2/"` and the separator `IJ.getDirectory`
appends at `IJ.java:1911` goes on the *parent* — and `:209` writes it back with
`Prefs.set(DIR_KEY, directory)`. Only then does `run` reach `:78-82`, where
`new File(directory).isDirectory()` is false (the measuring machine has no such folder) and
the row errors out.

So the row's entire recorded effect is **one preference key whose value is the default it was
about to fail on** — the same statement PyFiji cannot execute, arriving back in the
preferences file. Unlike `File ▸ Import ▸ AVI...`, whose cell carries two JVM stack frames and
is unanswerable in principle, every term of this cell is a string ij1 composes.

### The dialog is not the wall, and neither is the second absence

Two calls in `showDialog` have no Python side. The other is `gd.setSmartRecording(true)` at
`:210`, reached **after** `:209` has already written the key: `smartRecording` is a private
flag read at `GenericDialog.java:1205`, `:1330` and `:1428`, and all three sites gate
`Recorder` output, which `ij1/recorder.py` refuses whole. It cannot change what this cell
records.

Every one of the seven widgets `showDialog` asks for is already in `ij1/generic_dialog.py` —
`addDirectoryField` (`:194`), `addMessage` with a font and a colour (`:196`), `addChoice`
(`:197`), `addStringField` (`:198`), two `addNumericField`s (`:200`, `:201`) and `addCheckbox`
(`:203`), plus both `setInsets`. That is the difference between this row and the dialog-shaped
refusals elsewhere in the tree (`GenericDialog.addSlider`, `addCheckboxGroup`,
`addToSameRow`): **nothing here is a widget nobody built.**

### What `macro-fork.tsv:76` names, and the statement between the two that it does not

The reference files the row as `checkbox+get-options`, sited at `StackWriter.showDialog:203`
and `:186`. `:189` sits between them and is not a fork site, because **both arms reach it** —
it is the statement that stops PyFiji and the statement whose write at `:209` is the whole of
the cell.

The one checkbox is *Use slice labels as file names* (`:203`), reading `useLabels`, an
**instance** field declared with no initialiser (`:23`). No class in 1.54p mentions
`StackWriter` except itself, so every door to it constructs a fresh instance and `useLabels`
is `false` at dialog time on every invocation: the reference's *all unticked* arm and a
click's *shipped defaults* arm agree here **by construction rather than by luck**, and
`docs/wayfinder/the-macro-fork.md` §3's blind spot does not bite this row.

The one field that does outlive a click is `staticFileType` (`:20`), written at `:214` under
`if (!IJ.isMacro())` — so *Format:* is remembered across clicks and the checkbox beside it is
not, and the reference's macro arm skipped even that write.

## 3. `Text...`: the `else` is reachable and transcribing it would be a coincidence

The whole class is 23 lines and one three-armed question:

```java
Frame frame = WindowManager.getFrontWindow();                                 // :18
if (frame!=null && (frame instanceof TextWindow)) { ... tp.saveAs(""); }      // :19-21
else if (frame!=null && (frame instanceof Editor)) { ... ed.saveAs(); }       // :22-24
else IJ.error("Save As Text", "This command requires a TextWindow, ...");     // :25-29
```

`WindowManager.getFrontWindow` is **built** (`ij1/window_manager.py`'s `front_window`). Both
arms that do the command's work are not, and neither is a transcription gap: `ij.text.
TextWindow` (`TextWindow.java:17`, a `Frame`) and `ij.plugin.frame.Editor` (`Editor.java:19`,
a `PlugInFrame`) are two classes this port has no line of — `window_manager.set_window`'s
docstring had already named the first as *the other half of the* non-image top-level window
*mechanism*.

**The tempting alternative is obvious and wrong.** PyFiji has neither class, so both
`instanceof` tests are statically false; a transcription of the `else` alone would compile,
run, and reproduce the measured cell on both specimens. It would also be a row that agrees
with ij1 on one observation, disagrees with it on the only condition the method tests, and
leaves the backlog reading *built*.

The premise is not even the same premise. **ij1 reached the `else` with `frame` non-null and
of the wrong class** — the reference's front window on both preconditions is an `ImageWindow`.
PyFiji's `_front_window` has exactly one writer in the whole port, `PlugInFrame`'s activation
and focus-gained paths (`PlugInFrame.java:45-51`), and no image window writes it, so
`front_window` is `None` and `:19`'s **first** conjunct is what fails. Same statement, a
different reason, and nothing in the cell can tell the two apart. ADR 0018's question is the
promise a row makes to a user: *"PyFiji has no non-image top-level window yet"* is true; a
silent error dialog claiming the front window is of the wrong kind, on a port where there is
no right kind, is not.

### The cell, and the shortest row in `macro-fork.tsv`

`command-effects.tsv:86`, both specimens, 51 ms and 48 ms:

```
outcome=THREW   wins=Results>Results|Log
log=none>Save As Text: This command requires a TextWindow, such
    as the "Log" window, or an Editor window. Use
    File>Save>Text Image to save an image as text.
threw=java.lang.RuntimeException: Macro canceled
```

`macro-fork.tsv:86` has `-` in every column but the verdict, because there is no dialog, no
checkbox and no `Macro.getOptions` call anywhere in the class: an invariant cell with nothing
to be invariant *about*.

**ij1's message points at a row that is not where it says it is.** *"Use File>Save>Text
Image"* — in 1.54p the label is `save04`, `"Text Image..."`, under `File ▸ Save As`, and
`File ▸ Save` is a **single** row (`ij.plugin.Commands("save")`) with no submenu at all. Read,
not repaired: the string is ij1's, and a transcription that corrected it would be inventing a
sentence ij1 never wrote.

## 4. One submenu, one wall, and these two rows are in front of it

`File ▸ Save As` has **40** leaves, **17** of them ij1-backed. Eleven of the seventeen are one
class at eleven arguments — `ij.plugin.filter.Writer`, whose refusal names `ij.io.SaveDialog`
(`ij1/writer.py`) — so the submenu's characteristic wall is the file chooser.

Both of `Text...`'s working arms end at that same wall: `TextPanel.saveAs` opens
`new SaveDialog("Save Table", ...)` at `TextPanel.java:1022` and `new SaveDialog("Save as
Text", ...)` at `:1041`, and `Editor.saveAs` opens `new SaveDialog("Save As...", ...)` at
`Editor.java:1327`. **The window is simply the nearer gate.**

`Image Sequence... ` is the one row of the seventeen that meets neither: `StackWriter.java`
does not contain the string `SaveDialog` at all, because it asks for a *folder* with
`addDirectoryField` and stops one statement earlier still, on the directory that field
defaults to. So the submenu's two invariant rows are its two rows that the file chooser does
not explain — one in front of it, one beside it.

**And [#373](https://github.com/aseeber/PyFiji/issues/373) put the neighbouring row on the
other side of this exact question.** `Results...` is `save16`, one props line above `Text...`,
and `MeasurementsWriter.save` opens with the same two statements as `TextWriter.saveText` —
`WindowManager.getFrontWindow()` then `instanceof ij.text.TextWindow` — and names
`ij.io.SaveDialog` rather than the window. The difference is that its fall-through is not an
error dialog: `:27-45` reaches `ij.measure.ResultsTable`, which this port builds, and reaches
it for the *same reason ij1 does* — `IJ.isResultsWindow()` is false on any session that has
not displayed a table. Where §3 above argues that transcribing `TextWriter`'s `else` would
reproduce a cell by coincidence, that argument has no purchase one row up. Two rows, two
statements apart, two mechanisms; `docs/wayfinder/measurements-writer-rows.md` §1 is the
ruling and this paragraph is the pointer to it.

## 5. What is read here and deliberately not transcribed

Neither module transcribes anything a click cannot reach; ADR 0012's rule is that a
transcription with no specimen is a guess wearing a citation. The readings that would
otherwise be taken twice — once here and once by whoever builds the class:

* **`firstTime` is a flag that can never be false.** `:67-70` reads
  `if (firstTime && ndigits==4) { ndigits = 3; firstTime = false; }`, and `firstTime` is an
  **instance** field initialised to `true` at `:24`. No class in 1.54p mentions `StackWriter`
  except itself, so every door constructs a fresh instance and the guard reduces to
  `ndigits==4`: a hyperstack always writes three digits, never four, and the flag remembers
  nothing.
* **`getDigits` numbers its files in the reverse of the order it counts them.**
  `:260` returns `ts+zs+cs` — time, then z, then channel — while the loop's `number` (`:136`)
  walks *channel* fastest, because `:244-246` take `c` from `number%dim[2]`. `dim` is
  `getDimensions()`, so `dim[2]` is channels, `dim[3]` slices, `dim[4]` frames.
* **And it truncates rather than pads.** `:249-250` is `cs = "00000000"+c` then
  `cs.substring(cs.length()-ndigits)`, so an index wider than `ndigits` loses its **high**
  digits and two slices can be given the same name. The non-hyperstack arm (`:262-263`) has
  the same shape, and the `maxImages` guard at `:86-91` protects **only** that one — its
  condition is `stackSize>maxImages && !useLabels && !hyperstack` — so the arm whose digits
  are computed three at a time is the arm with no guard at all.
* **The write loop's overlay fork (`:101-104`, `:116-118`, `:165-177`)** flattens per slice
  for `jpeg` and `png` — `isOverlay` is forced false for every other format at `:103-104` —
  and duplicates-and-crops the overlay for `tiff` instead. So three of the ten formats treat
  an overlay in three different ways and the other seven drop it.
* **The `Overwrite files?` prompt (`:150-161`)** is asked for slice 1 only, and only when not
  in a macro, so the reference's arm could never have reached it.

### What [#528](https://github.com/aseeber/PyFiji/issues/528) settled, and the half of §3 that was wrong

**The row runs.** `ij1/text_panel.py`'s `saveAs`/`save` and `ui/editor.Editor.saveAs`/`save`
are the two arms the paragraphs above said were *"not a transcription gap"*, and they were
right about that: what was missing was never a class, it was two methods on classes #483 and
#495 built. So §3's ruling held for four tickets and is discharged rather than overturned —
transcribing the `else` alone would still have been a coincidence on the day it was written.

**One clause of the refusal sentence was wrong and is corrected here rather than quietly
deleted.** It called the two writers *"the same file writing reached from the other class"*.
They are not the same writing. `TextPanel.saveAs` forks on the panel's `ResultsTable` and
otherwise writes `println` over the panel's rows, stripping **one** trailing tab per row and
substituting commas for tabs when the path ends `.csv`; `Editor.saveAs` picks its directory
from the **title's suffix** (`.txt`/`.ijm` → `Menus.getMacrosPath()`, else `getPlugInsPath()`),
opens the **four-argument** `SaveDialog`, and writes `newLine()` over a `BufferedReader`
re-split of `ta.getText()` — which **normalises the text area's line endings whatever it
held**. One menu row, two file formats, chosen by which window is in front.

**The three captions are three strings and one macro key.** `"Save Table"` (`:1022`),
`"Save as Text"` (`:1041`) and `"Save As..."` (`Editor.java:1327`) all trim to `save` under
`Macro.trimKey` (`Macro.java:159-168`), which `Macro.getValue:116` calls first — so a macro
cannot steer one of this row's arms without steering whichever of the three it lands in, and
`path=` is the key every committed cell in this file was driven with.

**The divergence that is left is below the row and is ij1's absence rather than this method's.**
PyFiji's `front_window` is `None` where the reference's was an `ImageWindow`, so `:19` still
fails on its *first* conjunct. `tests/test_save_as_rows.py` §9 therefore drives the `else`
**both ways** — with no front window, and with a registered frame of the wrong class — so the
cell is graded against ij1's premise as well as against this port's.

`docs/wayfinder/text-window.md` §10 is the write-up; §4 there is the table of the two writers
and §5 the reading of `saveAs`' `try`, which covers the three stream constructors and stops.

## 6. What is owed next

* **The `downloads` arm**, one line of `System.getProperty("user.home")` plus `File.separator`
  plus ij1's own folder name (`IJ.java:1881` — spelled there and not here, because
  `tools/redaction_sweep.py` reads that word as a pointer at somebody's machine and it is
  right to). It is desk work with no lock and no launch, it belongs
  to `ij1/ij.py` rather than to any row, and it would move three rows and one button at once —
  which is why it wants its own ticket rather than a paragraph in this one. It does **not**
  make `Image Sequence... ` run: `IJ.saveAs` is the next absence.
* ~~**`ij.text.TextWindow`**, which `Text...` now joins a queue for.~~ **Paid: #483 built the class and [#528](https://github.com/aseeber/PyFiji/issues/528) the two writers behind this row's arms, so this row runs.** The sentence's other waiters are the reading worth keeping — `window_manager.set_window`,
  `ij1/text_file_reader.py` and the nine `New` rows of
  [#294](https://github.com/aseeber/PyFiji/issues/294) are the other waiters, and
  `WindowManager.setWindow(Frame)`'s extra arm is the write that becomes possible with it.
